import sys
import os
import json
import random
import time
import argparse
import math

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from torch.cuda.amp import autocast, GradScaler

from model import CharSeq2SeqTransformer, TinyConfig, SmallConfig
from tokenizer import create_tokenizer, PAD_IDX, BOS_IDX, EOS_IDX

sys.stdout.reconfigure(encoding='utf-8')

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-size', type=str, choices=['tiny', 'small'], default='tiny')
    parser.add_argument('--tokenizer', type=str, choices=['char', 'subword'], default='char')
    parser.add_argument('--epochs', type=int, default=200)
    parser.add_argument('--batch-size', type=int, default=32)
    parser.add_argument('--lr', type=float, default=1e-3)
    parser.add_argument('--patience', type=int, default=20)
    parser.add_argument('--label-smoothing', type=float, default=0.15)
    parser.add_argument('--direction', type=str, choices=['en2toto_roman', 'en2toto_bengali', 'toto_roman2en'], default='en2toto_roman')
    parser.add_argument('--data-file', type=str, default='data/toto_english_2col.jsonl')
    parser.add_argument('--checkpoint-dir', type=str, default='data/')
    return parser.parse_args()

class TranslationDataset(Dataset):
    def __init__(self, pairs, src_tokenizer, tgt_tokenizer):
        self.pairs = pairs
        self.src_tokenizer = src_tokenizer
        self.tgt_tokenizer = tgt_tokenizer

    def __len__(self):
        return len(self.pairs)

    def __getitem__(self, idx):
        src_text, tgt_text = self.pairs[idx]
        src_ids = self.src_tokenizer.encode(src_text)
        tgt_ids = self.tgt_tokenizer.encode(tgt_text)
        return torch.tensor(src_ids, dtype=torch.long), torch.tensor(tgt_ids, dtype=torch.long)

def collate_fn(batch):
    src_batch, tgt_batch = zip(*batch)
    src_batch = nn.utils.rnn.pad_sequence(src_batch, padding_value=PAD_IDX)
    tgt_batch = nn.utils.rnn.pad_sequence(tgt_batch, padding_value=PAD_IDX)
    return src_batch, tgt_batch

def get_lr_scheduler(optimizer, total_steps, warmup_steps):
    def lr_lambda(current_step: int):
        if current_step < warmup_steps:
            return float(current_step) / float(max(1, warmup_steps))
        progress = float(current_step - warmup_steps) / float(max(1, total_steps - warmup_steps))
        return max(0.0, 0.5 * (1.0 + math.cos(math.pi * progress)))
    return optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)

def generate_sample(model, src_tensor, tgt_tokenizer, device, max_len=100):
    model.eval()
    src_mask = torch.zeros((src_tensor.shape[0], src_tensor.shape[0]), device=device).type(torch.bool)
    
    with torch.no_grad():
        memory = model.encode(src_tensor, src_mask)
        
    ys = torch.ones(1, 1).fill_(BOS_IDX).type(torch.long).to(device)
    
    for i in range(max_len - 1):
        with torch.no_grad():
            tgt_mask = model.generate_square_subsequent_mask(ys.size(0), device)
            out = model.decode(ys, memory, tgt_mask)
            prob = model.generator(out[-1])
            _, next_word = torch.max(prob, dim=1)
            next_word = next_word.item()
            ys = torch.cat([ys, torch.ones(1, 1).type_as(src_tensor.data).fill_(next_word)], dim=0)
            if next_word == EOS_IDX:
                break
                
    return tgt_tokenizer.decode(ys.squeeze().tolist())

def main():
    args = parse_args()
    os.makedirs(args.checkpoint_dir, exist_ok=True)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Using device: {device}")

    # Data loading
    pairs = []
    data_file = args.data_file
    if not os.path.exists(data_file):
        data_file = os.path.join('data', 'clean_corpus.jsonl')
    if not os.path.exists(data_file):
        print(f"Error: Neither {args.data_file} nor data/clean_corpus.jsonl found.")
        sys.exit(1)
        
    print(f"Loading parallel data from: {data_file}")
    with open(data_file, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            obj = json.loads(line)
            
            if args.direction == 'en2toto_roman':
                src = obj.get('english', '')
                tgt = obj.get('toto') or obj.get('toto_roman', '')
            elif args.direction == 'en2toto_bengali':
                src = obj.get('english', '')
                tgt = obj.get('toto_bengali', '')
            elif args.direction == 'toto_roman2en':
                src = obj.get('toto') or obj.get('toto_roman', '')
                tgt = obj.get('english', '')
                
            if src and tgt and src.strip() and tgt.strip():
                pairs.append((src.strip(), tgt.strip()))
                
    print(f"Loaded {len(pairs)} valid pairs.")
    
    random.seed(42)
    random.shuffle(pairs)
    
    n = len(pairs)
    train_end = int(0.8 * n)
    val_end = int(0.9 * n)
    
    train_pairs = pairs[:train_end]
    val_pairs = pairs[train_end:val_end]
    test_pairs = pairs[val_end:]
    
    # Save test set
    test_file = os.path.join(args.checkpoint_dir, 'test_set.jsonl')
    with open(test_file, 'w', encoding='utf-8') as f:
        for src, tgt in test_pairs:
            json.dump({'src': src, 'tgt': tgt}, f, ensure_ascii=False)
            f.write('\n')
            
    # Tokenizers
    src_texts = [p[0] for p in train_pairs]
    tgt_texts = [p[1] for p in train_pairs]
    
    if args.tokenizer == 'subword':
        src_tok = create_tokenizer('subword', model_prefix=os.path.join(args.checkpoint_dir, 'sp_src'))
        tgt_tok = create_tokenizer('subword', model_prefix=os.path.join(args.checkpoint_dir, 'sp_tgt'))
    else:
        src_tok = create_tokenizer('char')
        tgt_tok = create_tokenizer('char')
        
    src_tok.train(src_texts)
    tgt_tok.train(tgt_texts)
    
    src_tok.save(os.path.join(args.checkpoint_dir, 'src_vocab.json'))
    tgt_tok.save(os.path.join(args.checkpoint_dir, 'tgt_vocab.json'))
    
    train_dataset = TranslationDataset(train_pairs, src_tok, tgt_tok)
    val_dataset = TranslationDataset(val_pairs, src_tok, tgt_tok)
    
    train_loader = DataLoader(train_dataset, batch_size=args.batch_size, shuffle=True, collate_fn=collate_fn)
    val_loader = DataLoader(val_dataset, batch_size=args.batch_size, shuffle=False, collate_fn=collate_fn)
    
    config = TinyConfig if args.model_size == 'tiny' else SmallConfig
    
    model = CharSeq2SeqTransformer(
        num_encoder_tokens=src_tok.vocab_size,
        num_decoder_tokens=tgt_tok.vocab_size,
        config=config
    ).to(device)
    
    print(f"Model parameters: {CharSeq2SeqTransformer.count_parameters(model)}")
    
    optimizer = optim.AdamW(model.parameters(), lr=args.lr, betas=(0.9, 0.98), eps=1e-9, weight_decay=1e-2)
    criterion = nn.CrossEntropyLoss(ignore_index=PAD_IDX, label_smoothing=args.label_smoothing)
    
    total_steps = len(train_loader) * args.epochs
    warmup_steps = int(0.1 * total_steps)
    scheduler = get_lr_scheduler(optimizer, total_steps, warmup_steps)
    
    scaler = GradScaler()
    
    best_val_loss = float('inf')
    patience_counter = 0
    
    for epoch in range(1, args.epochs + 1):
        start_time = time.time()
        
        model.train()
        train_loss = 0
        
        for src, tgt in train_loader:
            src, tgt = src.to(device), tgt.to(device)
            tgt_input = tgt[:-1, :]
            tgt_expected = tgt[1:, :]
            
            src_mask, tgt_mask, src_padding_mask, tgt_padding_mask = model.create_mask(src, tgt_input, device)
            
            optimizer.zero_grad()
            
            with autocast():
                logits = model(src, tgt_input, src_mask, tgt_mask, src_padding_mask, tgt_padding_mask, src_padding_mask)
                loss = criterion(logits.reshape(-1, logits.shape[-1]), tgt_expected.reshape(-1))
                
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            
            train_loss += loss.item()
            
        train_loss /= len(train_loader)
        
        model.eval()
        val_loss = 0
        with torch.no_grad():
            for src, tgt in val_loader:
                src, tgt = src.to(device), tgt.to(device)
                tgt_input = tgt[:-1, :]
                tgt_expected = tgt[1:, :]
                
                src_mask, tgt_mask, src_padding_mask, tgt_padding_mask = model.create_mask(src, tgt_input, device)
                
                with autocast():
                    logits = model(src, tgt_input, src_mask, tgt_mask, src_padding_mask, tgt_padding_mask, src_padding_mask)
                    loss = criterion(logits.reshape(-1, logits.shape[-1]), tgt_expected.reshape(-1))
                    
                val_loss += loss.item()
                
        val_loss /= len(val_loader)
        
        elapsed = time.time() - start_time
        current_lr = optimizer.param_groups[0]['lr']
        
        print(f"Epoch {epoch}/{args.epochs} | LR: {current_lr:.6f} | Train Loss: {train_loss:.4f} | Val Loss: {val_loss:.4f} | Time: {elapsed:.2f}s")
        
        if epoch % 5 == 0:
            print("--- Samples ---")
            sample_pairs = random.sample(val_pairs, min(3, len(val_pairs)))
            for s, t in sample_pairs:
                src_tensor = torch.tensor(src_tok.encode(s)).unsqueeze(1).to(device)
                pred = generate_sample(model, src_tensor, tgt_tok, device)
                print(f"SRC: {s}")
                print(f"REF: {t}")
                print(f"PRED: {pred}\n")
                
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            patience_counter = 0
            
            checkpoint_path = os.path.join(args.checkpoint_dir, 'best_model.pt')
            torch.save({
                'model_state_dict': model.state_dict(),
                'optimizer_state_dict': optimizer.state_dict(),
                'epoch': epoch,
                'best_val_loss': best_val_loss,
                'model_config': {'d_model': config.d_model, 'nhead': config.nhead, 
                                 'num_encoder_layers': config.num_encoder_layers,
                                 'num_decoder_layers': config.num_decoder_layers,
                                 'dim_feedforward': config.dim_feedforward,
                                 'dropout': config.dropout},
                'tokenizer_type': args.tokenizer,
                'direction': args.direction,
                'src_vocab_size': src_tok.vocab_size,
                'tgt_vocab_size': tgt_tok.vocab_size
            }, checkpoint_path)
            print("Saved new best model.")
        else:
            patience_counter += 1
            if patience_counter >= args.patience:
                print(f"Early stopping at epoch {epoch}")
                break

if __name__ == "__main__":
    main()
