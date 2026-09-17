"""
Fine-tuning Meta's NLLB-200 (600M) for English -> Toto Machine Translation
Optimized for NVIDIA L40S GPU (48GB VRAM) on HPC node.
"""

import os
import sys
import json
import random
import argparse
import torch
from torch.utils.data import Dataset

sys.stdout.reconfigure(encoding='utf-8')

try:
    from transformers import (
        AutoTokenizer,
        AutoModelForSeq2SeqLM,
        Seq2SeqTrainer,
        Seq2SeqTrainingArguments,
        DataCollatorForSeq2Seq
    )
    import sacrebleu
except ImportError:
    print("Please install requirements: pip install transformers datasets accelerate sacrebleu")
    sys.exit(1)

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-name', type=str, default='facebook/nllb-200-distilled-600M')
    parser.add_argument('--data-file', type=str, default='data/toto_english_2col.jsonl')
    parser.add_argument('--direction', type=str, default='en2toto_roman', choices=['en2toto_roman', 'en2toto_bengali'])
    parser.add_argument('--output-dir', type=str, default='data/nllb_toto_model')
    parser.add_argument('--epochs', type=int, default=30)
    parser.add_argument('--batch-size', type=int, default=32)
    parser.add_argument('--lr', type=float, default=5e-5)
    parser.add_argument('--max-length', type=int, default=128)
    return parser.parse_args()

class NLLBTranslationDataset(Dataset):
    def __init__(self, pairs, tokenizer, max_length=128):
        self.pairs = pairs
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self):
        return len(self.pairs)

    def __getitem__(self, idx):
        src, tgt = self.pairs[idx]
        
        inputs = self.tokenizer(
            src,
            text_target=tgt,
            max_length=self.max_length,
            truncation=True,
            padding=False
        )
        return inputs

def load_data(filepath, direction):
    pairs = []
    candidates = [
        filepath,
        os.path.join('data', 'toto_english_2col.jsonl'),
        os.path.join('TOTO', 'data', 'toto_english_2col.jsonl'),
        os.path.join('data', 'clean_corpus.jsonl'),
        os.path.join('TOTO', 'data', 'clean_corpus.jsonl')
    ]
    resolved_path = None
    for c in candidates:
        if os.path.exists(c):
            resolved_path = c
            break
            
    if not resolved_path:
        print(f"Error: Could not find parallel data file at any of: {candidates}")
        sys.exit(1)
        
    print(f"Reading parallel data from: {resolved_path}")
    with open(resolved_path, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            obj = json.loads(line)
            if direction == 'en2toto_roman':
                src = (obj.get('english') or '').strip()
                tgt = (obj.get('toto') or obj.get('toto_roman') or '').strip()
            else:
                src = (obj.get('english') or '').strip()
                tgt = (obj.get('toto_bengali') or '').strip()
                
            if src and tgt and len(src) >= 2 and len(tgt) >= 2:
                pairs.append((src, tgt))
                
    random.seed(42)
    random.shuffle(pairs)
    
    n = len(pairs)
    train_end = int(0.85 * n)
    return pairs[:train_end], pairs[train_end:]

def compute_metrics(eval_preds, tokenizer):
    preds, labels = eval_preds
    if isinstance(preds, tuple):
        preds = preds[0]
        
    decoded_preds = tokenizer.batch_decode(preds, skip_special_tokens=True)
    labels = [[l for l in label if l != -100] for label in labels]
    decoded_labels = tokenizer.batch_decode(labels, skip_special_tokens=True)
    
    # Strip whitespace
    decoded_preds = [p.strip() for p in decoded_preds]
    decoded_labels = [l.strip() for l in decoded_labels]
    
    bleu = sacrebleu.corpus_bleu(decoded_preds, [[l] for l in decoded_labels])
    chrf = sacrebleu.corpus_chrf(decoded_preds, [[l] for l in decoded_labels])
    
    return {
        "bleu": round(bleu.score, 2),
        "chrf": round(chrf.score, 2)
    }

def main():
    args = parse_args()
    print(f"=== Fine-tuning NLLB-200 ({args.model_name}) for Toto Translation ===")
    
    train_pairs, val_pairs = load_data(args.data_file, args.direction)
    print(f"Loaded {len(train_pairs)} training pairs and {len(val_pairs)} validation pairs from {args.data_file}")
    
    tgt_lang = "eng_Latn" if args.direction == 'en2toto_roman' else "ben_Beng"
    
    print("Loading tokenizer and pretrained NLLB-200...")
    tokenizer = AutoTokenizer.from_pretrained(args.model_name, src_lang="eng_Latn", tgt_lang=tgt_lang)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model_name)
    
    tgt_token_id = tokenizer.convert_tokens_to_ids(tgt_lang) if hasattr(tokenizer, 'convert_tokens_to_ids') else None
    if hasattr(model, 'generation_config') and model.generation_config is not None:
        model.generation_config.forced_bos_token_id = tgt_token_id
    
    train_dataset = NLLBTranslationDataset(train_pairs, tokenizer, args.max_length)
    val_dataset = NLLBTranslationDataset(val_pairs, tokenizer, args.max_length)
    
    data_collator = DataCollatorForSeq2Seq(tokenizer, model=model, padding=True)
    
    # Check if transformers version supports eval_strategy or evaluation_strategy
    train_args_kwargs = {
        "output_dir": args.output_dir,
        "learning_rate": args.lr,
        "per_device_train_batch_size": args.batch_size,
        "per_device_eval_batch_size": args.batch_size,
        "weight_decay": 0.01,
        "save_total_limit": 2,
        "num_train_epochs": args.epochs,
        "predict_with_generate": True,
        "fp16": torch.cuda.is_available(),
        "logging_steps": 25,
        "load_best_model_at_end": True,
        "metric_for_best_model": "chrf",
        "greater_is_better": True,
        "report_to": "none",
        "save_strategy": "epoch"
    }
    
    try:
        training_args = Seq2SeqTrainingArguments(eval_strategy="epoch", **train_args_kwargs)
    except TypeError:
        training_args = Seq2SeqTrainingArguments(evaluation_strategy="epoch", **train_args_kwargs)
    
    try:
        trainer = Seq2SeqTrainer(
            model=model,
            args=training_args,
            train_dataset=train_dataset,
            eval_dataset=val_dataset,
            processing_class=tokenizer,
            data_collator=data_collator,
            compute_metrics=lambda p: compute_metrics(p, tokenizer)
        )
    except TypeError:
        trainer = Seq2SeqTrainer(
            model=model,
            args=training_args,
            train_dataset=train_dataset,
            eval_dataset=val_dataset,
            tokenizer=tokenizer,
            data_collator=data_collator,
            compute_metrics=lambda p: compute_metrics(p, tokenizer)
        )
    
    print(f"Starting NLLB-200 fine-tuning on {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'}...")
    trainer.train()
    
    print(f"Saving fine-tuned NLLB model to {args.output_dir}...")
    trainer.save_model(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    print("Fine-tuning completed successfully!")

if __name__ == "__main__":
    main()
