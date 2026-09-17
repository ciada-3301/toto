import sys
import os
import json
import argparse
import torch
from model import CharSeq2SeqTransformer, ModelConfig
from tokenizer import create_tokenizer, BOS_IDX, EOS_IDX
import random

try:
    import sacrebleu
except ImportError:
    sacrebleu = None

sys.stdout.reconfigure(encoding='utf-8')

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--checkpoint', type=str, default='data/best_model.pt')
    parser.add_argument('--test-set', type=str, default='data/test_set.jsonl')
    return parser.parse_args()

def generate_sample(model, src_tensor, tgt_tokenizer, device, max_len=150):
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

def calculate_cer(ref, hyp):
    try:
        import Levenshtein
        return Levenshtein.distance(ref, hyp) / max(len(ref), 1)
    except ImportError:
        return 0.0

def main():
    args = parse_args()
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    
    if not os.path.exists(args.checkpoint):
        print(f"Checkpoint {args.checkpoint} not found.")
        sys.exit(1)
        
    checkpoint = torch.load(args.checkpoint, map_location=device)
    
    config = ModelConfig(**checkpoint['model_config'])
    tokenizer_type = checkpoint.get('tokenizer_type', 'char')
    
    checkpoint_dir = os.path.dirname(args.checkpoint)
    
    if tokenizer_type == 'subword':
        src_tok = create_tokenizer('subword', model_prefix=os.path.join(checkpoint_dir, 'sp_src'))
        tgt_tok = create_tokenizer('subword', model_prefix=os.path.join(checkpoint_dir, 'sp_tgt'))
        src_tok.load(os.path.join(checkpoint_dir, 'sp_src.model'))
        tgt_tok.load(os.path.join(checkpoint_dir, 'sp_tgt.model'))
    else:
        src_tok = create_tokenizer('char')
        tgt_tok = create_tokenizer('char')
        src_tok.load(os.path.join(checkpoint_dir, 'src_vocab.json'))
        tgt_tok.load(os.path.join(checkpoint_dir, 'tgt_vocab.json'))
        
    model = CharSeq2SeqTransformer(
        num_encoder_tokens=checkpoint['src_vocab_size'],
        num_decoder_tokens=checkpoint['tgt_vocab_size'],
        config=config
    ).to(device)
    
    model.load_state_dict(checkpoint['model_state_dict'])
    model.eval()
    
    test_pairs = []
    if not os.path.exists(args.test_set):
        print(f"Test set {args.test_set} not found.")
        sys.exit(1)
        
    with open(args.test_set, 'r', encoding='utf-8') as f:
        for line in f:
            obj = json.loads(line)
            test_pairs.append((obj['src'], obj['tgt']))
            
    print(f"Loaded {len(test_pairs)} test pairs.")
    
    refs = []
    hyps = []
    exact_matches = 0
    total_cer = 0
    
    try:
        import Levenshtein
        has_levenshtein = True
    except ImportError:
        has_levenshtein = False
        print("python-Levenshtein not installed. CER calculation will be 0.")
        
    for i, (src, tgt) in enumerate(test_pairs):
        src_tensor = torch.tensor(src_tok.encode(src)).unsqueeze(1).to(device)
        pred = generate_sample(model, src_tensor, tgt_tok, device)
        refs.append(tgt)
        hyps.append(pred)
        
        if pred.strip() == tgt.strip():
            exact_matches += 1
            
        if has_levenshtein:
            total_cer += calculate_cer(tgt, pred)
            
        if (i+1) % 10 == 0:
            print(f"Processed {i+1}/{len(test_pairs)}...")
            
    if sacrebleu:
        bleu = sacrebleu.corpus_bleu(hyps, [[r] for r in refs])
        chrf = sacrebleu.corpus_chrf(hyps, [[r] for r in refs])
        print(f"BLEU: {bleu.score:.2f}")
        print(f"chrF: {chrf.score:.2f}")
    else:
        print("sacrebleu not installed. Skipping BLEU/chrF.")
        
    print(f"Exact Match: {exact_matches / len(test_pairs) * 100:.2f}%")
    if has_levenshtein:
        print(f"CER: {total_cer / len(test_pairs):.4f}")
        
    print("\n--- 20 Random Examples ---")
    print(f"{'Source':<30} | {'Reference':<30} | {'Prediction':<30}")
    print("-" * 95)
    
    indices = random.sample(range(len(test_pairs)), min(20, len(test_pairs)))
    for idx in indices:
        s = test_pairs[idx][0]
        r = refs[idx]
        p = hyps[idx]
        print(f"{s[:28]:<30} | {r[:28]:<30} | {p[:28]:<30}")

if __name__ == "__main__":
    main()
