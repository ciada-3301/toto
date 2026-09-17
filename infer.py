import sys
import os
import json
import argparse
import torch
from model import CharSeq2SeqTransformer, ModelConfig
from tokenizer import create_tokenizer, BOS_IDX, EOS_IDX

sys.stdout.reconfigure(encoding='utf-8')

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--checkpoint', type=str, default=None)
    parser.add_argument('--interactive', action='store_true')
    parser.add_argument('--input', type=str, help='Input file with phrases')
    parser.add_argument('--output', type=str, help='Output file for translations')
    parser.add_argument('--beam-width', type=int, default=5)
    return parser.parse_args()

def find_default_checkpoint():
    candidates = [
        os.path.join('data', 'checkpoints', 'best_model.pt'),
        os.path.join('data', 'en2toto_roman_subword', 'best_model.pt'),
        os.path.join('data', 'best_model.pt')
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]

class Translator:
    def __init__(self, checkpoint_path, device='cpu'):
        self.device = torch.device(device)
        checkpoint = torch.load(checkpoint_path, map_location=self.device)
        
        self.config = ModelConfig(**checkpoint['model_config'])
        self.tokenizer_type = checkpoint.get('tokenizer_type', 'char')
        self.direction = checkpoint.get('direction', 'en2toto_roman')
        
        checkpoint_dir = os.path.dirname(checkpoint_path)
        
        if self.tokenizer_type == 'subword':
            self.src_tok = create_tokenizer('subword', model_prefix=os.path.join(checkpoint_dir, 'sp_src'))
            self.tgt_tok = create_tokenizer('subword', model_prefix=os.path.join(checkpoint_dir, 'sp_tgt'))
            self.src_tok.load(os.path.join(checkpoint_dir, 'sp_src.model'))
            self.tgt_tok.load(os.path.join(checkpoint_dir, 'sp_tgt.model'))
        else:
            self.src_tok = create_tokenizer('char')
            self.tgt_tok = create_tokenizer('char')
            self.src_tok.load(os.path.join(checkpoint_dir, 'src_vocab.json'))
            self.tgt_tok.load(os.path.join(checkpoint_dir, 'tgt_vocab.json'))
            
        self.model = CharSeq2SeqTransformer(
            num_encoder_tokens=checkpoint['src_vocab_size'],
            num_decoder_tokens=checkpoint['tgt_vocab_size'],
            config=self.config
        ).to(self.device)
        
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.eval()
        
        self.dictionary = {}
        # Load from 2-column dataset first if available
        two_col_file = os.path.join(checkpoint_dir, 'toto_english_2col.jsonl')
        if not os.path.exists(two_col_file):
            two_col_file = os.path.join('data', 'toto_english_2col.jsonl')
        self._load_dictionary(two_col_file)
        self._load_dictionary(os.path.join(checkpoint_dir, 'clean_corpus.jsonl'))
        
    def _load_dictionary(self, filepath):
        if not os.path.exists(filepath):
            return
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                src = obj.get('english', '')
                # Handle 2-col format ('toto') or multi-col format ('toto_roman')
                tgt = obj.get('toto') or obj.get('toto_roman', '')
                if self.direction == 'en2toto_bengali':
                    tgt = obj.get('toto_bengali', '')
                elif self.direction == 'toto_roman2en':
                    src, tgt = tgt, src
                    
                if src and tgt and src.strip() and tgt.strip():
                    k = src.strip().lower()
                    if k not in self.dictionary:
                        self.dictionary[k] = tgt.strip()

    def translate_greedy(self, text, max_len=150):
        src_tensor = torch.tensor(self.src_tok.encode(text)).unsqueeze(1).to(self.device)
        src_mask = torch.zeros((src_tensor.shape[0], src_tensor.shape[0]), device=self.device).type(torch.bool)
        
        with torch.no_grad():
            memory = self.model.encode(src_tensor, src_mask)
            
        ys = torch.ones(1, 1).fill_(BOS_IDX).type(torch.long).to(self.device)
        
        for i in range(max_len - 1):
            with torch.no_grad():
                tgt_mask = self.model.generate_square_subsequent_mask(ys.size(0), self.device)
                out = self.model.decode(ys, memory, tgt_mask)
                prob = self.model.generator(out[-1])
                _, next_word = torch.max(prob, dim=1)
                next_word = next_word.item()
                ys = torch.cat([ys, torch.ones(1, 1).type_as(src_tensor.data).fill_(next_word)], dim=0)
                if next_word == EOS_IDX:
                    break
                    
        return self.tgt_tok.decode(ys.squeeze().tolist())
        
    def translate_beam_search(self, text, beam_width=5, max_len=150):
        src_tensor = torch.tensor(self.src_tok.encode(text)).unsqueeze(1).to(self.device)
        src_mask = torch.zeros((src_tensor.shape[0], src_tensor.shape[0]), device=self.device).type(torch.bool)
        
        with torch.no_grad():
            memory = self.model.encode(src_tensor, src_mask)
            
        # Beam search logic
        # Initialize beam: list of (sequence, score)
        beam = [([BOS_IDX], 0.0)]
        completed = []
        
        for i in range(max_len - 1):
            new_beam = []
            for seq, score in beam:
                if seq[-1] == EOS_IDX:
                    completed.append((seq, score))
                    continue
                    
                ys = torch.tensor(seq).unsqueeze(1).type(torch.long).to(self.device)
                
                with torch.no_grad():
                    tgt_mask = self.model.generate_square_subsequent_mask(ys.size(0), self.device)
                    out = self.model.decode(ys, memory, tgt_mask)
                    prob = torch.nn.functional.log_softmax(self.model.generator(out[-1]), dim=1)
                    
                    top_probs, top_words = torch.topk(prob, beam_width, dim=1)
                    
                    for p, w in zip(top_probs[0], top_words[0]):
                        new_beam.append((seq + [w.item()], score + p.item()))
                        
            beam = sorted(new_beam, key=lambda x: x[1], reverse=True)[:beam_width]
            
            if len(completed) >= beam_width:
                break
                
        if not completed:
            completed = beam
            
        best_seq = sorted(completed, key=lambda x: x[1] / len(x[0]), reverse=True)[0][0]
        return self.tgt_tok.decode(best_seq)

    def translate(self, text, use_dict=True, beam_width=1):
        if use_dict:
            text_lower = text.lower()
            if text_lower in self.dictionary:
                return self.dictionary[text_lower]
                
            try:
                import Levenshtein
                best_match = None
                best_score = float('inf')
                for k, v in self.dictionary.items():
                    score = Levenshtein.distance(text_lower, k)
                    if score <= 2 and score < best_score:
                        best_score = score
                        best_match = v
                if best_match:
                    return best_match
            except ImportError:
                pass
                
        if beam_width > 1:
            return self.translate_beam_search(text, beam_width=beam_width)
        return self.translate_greedy(text)

def main():
    args = parse_args()
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    
    ckpt = args.checkpoint or find_default_checkpoint()
    if not os.path.exists(ckpt):
        print(f"Error: Checkpoint '{ckpt}' not found. Please specify with --checkpoint <path>")
        return
        
    translator = Translator(ckpt, device=device)
    
    if args.interactive:
        print("Interactive translation mode. Type 'quit' to exit.")
        while True:
            try:
                text = input("> ")
                if text.lower() in ['quit', 'exit']:
                    break
                if not text.strip():
                    continue
                result = translator.translate(text, beam_width=args.beam_width)
                print(result)
            except KeyboardInterrupt:
                break
            except EOFError:
                break
                
    elif args.input and args.output:
        with open(args.input, 'r', encoding='utf-8') as f_in, open(args.output, 'w', encoding='utf-8') as f_out:
            for line in f_in:
                text = line.strip()
                if text:
                    result = translator.translate(text, beam_width=args.beam_width)
                    f_out.write(result + '\n')
    else:
        print("Please provide --interactive or --input/--output")

if __name__ == "__main__":
    main()
