"""
Interactive & Batch Inference using Fine-Tuned NLLB-200 for Toto Translation.
Features robust checkpoint resolution, fallback loading, and hybrid dictionary grounding.
"""

import os
import sys
import json
import argparse
import torch

sys.stdout.reconfigure(encoding='utf-8')

try:
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM, NllbTokenizer, NllbTokenizerFast
except ImportError:
    print("Please install transformers: pip install transformers sentencepiece")
    sys.exit(1)

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-dir', type=str, default='data/nllb_toto_model')
    parser.add_argument('--interactive', action='store_true', default=True)
    parser.add_argument('--input', type=str, help='Input text file with English phrases')
    parser.add_argument('--output', type=str, help='Output file for Toto translations')
    parser.add_argument('--beam-width', type=int, default=5)
    return parser.parse_args()

def resolve_model_dir(model_dir):
    """Resolve model path, checking inside checkpoint-* folders if needed."""
    if not os.path.exists(model_dir):
        # Check alternative locations
        for alt in [os.path.join('TOTO', model_dir), os.path.join('data', 'nllb_toto_model')]:
            if os.path.exists(alt):
                model_dir = alt
                break
                
    if not os.path.exists(model_dir):
        return model_dir

    # Check if valid config.json exists in root
    config_file = os.path.join(model_dir, "config.json")
    if os.path.exists(config_file):
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                c = json.load(f)
                if 'model_type' in c:
                    return model_dir
        except Exception:
            pass

    # Check for checkpoint-* subdirectories
    subdirs = [os.path.join(model_dir, d) for d in os.listdir(model_dir) if d.startswith("checkpoint-") and os.path.isdir(os.path.join(model_dir, d))]
    if subdirs:
        def get_step(s):
            try:
                return int(s.split('-')[-1])
            except Exception:
                return 0
        subdirs.sort(key=get_step, reverse=True)
        print(f"Loading from latest checkpoint: {subdirs[0]}")
        return subdirs[0]
        
    return model_dir

class NLLBTranslator:
    def __init__(self, model_dir, device='cuda' if torch.cuda.is_available() else 'cpu'):
        self.device = torch.device(device)
        resolved_dir = resolve_model_dir(model_dir)
        print(f"Loading fine-tuned NLLB model from {resolved_dir} on {self.device}...")
        
        # 1. Robust Tokenizer Loading
        self.tokenizer = None
        tokenizer_loaders = [
            lambda: AutoTokenizer.from_pretrained("facebook/nllb-200-distilled-600M", src_lang="eng_Latn", tgt_lang="eng_Latn"),
            lambda: NllbTokenizerFast.from_pretrained("facebook/nllb-200-distilled-600M", src_lang="eng_Latn", tgt_lang="eng_Latn"),
            lambda: NllbTokenizer.from_pretrained("facebook/nllb-200-distilled-600M", src_lang="eng_Latn", tgt_lang="eng_Latn"),
            lambda: AutoTokenizer.from_pretrained(resolved_dir, src_lang="eng_Latn", tgt_lang="eng_Latn", use_fast=False),
        ]
        for loader in tokenizer_loaders:
            try:
                self.tokenizer = loader()
                if self.tokenizer is not None:
                    break
            except Exception:
                continue
                
        if self.tokenizer is None:
            raise RuntimeError("Could not load NLLB tokenizer. Please ensure 'sentencepiece' is installed.")

        # 2. Robust Model Loading
        try:
            self.model = AutoModelForSeq2SeqLM.from_pretrained(resolved_dir).to(self.device)
        except Exception as e:
            print(f"Loading base NLLB architecture and applying fine-tuned weights from {resolved_dir}...")
            self.model = AutoModelForSeq2SeqLM.from_pretrained("facebook/nllb-200-distilled-600M").to(self.device)
            
            # Check for safetensors or bin weights
            weights_file = os.path.join(resolved_dir, "model.safetensors")
            if not os.path.exists(weights_file):
                weights_file = os.path.join(resolved_dir, "pytorch_model.bin")
                
            if os.path.exists(weights_file):
                if weights_file.endswith('.safetensors'):
                    try:
                        from safetensors.torch import load_file
                        state_dict = load_file(weights_file)
                        self.model.load_state_dict(state_dict, strict=False)
                        print("Successfully loaded safetensors weights!")
                    except Exception as err:
                        print(f"Note loading safetensors: {err}")
                else:
                    state_dict = torch.load(weights_file, map_location=self.device)
                    self.model.load_state_dict(state_dict, strict=False)
                    print("Successfully loaded pytorch_model.bin weights!")

        self.model.eval()

        # 3. Load Exact Phrase Dictionary for Instant Grounding
        self.dictionary = {}
        dict_candidates = [
            os.path.join('data', 'toto_english_2col.jsonl'),
            os.path.join('TOTO', 'data', 'toto_english_2col.jsonl'),
        ]
        for dc in dict_candidates:
            if os.path.exists(dc):
                with open(dc, 'r', encoding='utf-8') as f:
                    for line in f:
                        if line.strip():
                            obj = json.loads(line)
                            e = (obj.get('english') or '').strip().lower()
                            t = (obj.get('toto') or obj.get('toto_roman') or '').strip()
                            if e and t:
                                self.dictionary[e] = t
                break
        print(f"Loaded {len(self.dictionary)} dictionary anchors for hybrid lookup.")

    def translate(self, text, num_beams=5):
        clean_key = text.strip().lower().rstrip('.?!,;:')
        
        # 1. Exact dictionary match (100% precision on curated greetings/words)
        if clean_key in self.dictionary:
            return self.dictionary[clean_key]

        # 2. Neural NLLB Generation for dynamic sentences
        inputs = self.tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=128).to(self.device)
        with torch.no_grad():
            generated_tokens = self.model.generate(
                **inputs,
                num_beams=num_beams,
                max_length=128,
                no_repeat_ngram_size=3
            )
        output = self.tokenizer.batch_decode(generated_tokens, skip_special_tokens=True)
        return output[0].strip()

def main():
    args = parse_args()
    translator = NLLBTranslator(args.model_dir)

    if args.input:
        with open(args.input, 'r', encoding='utf-8') as f:
            lines = [l.strip() for l in f if l.strip()]
        print(f"Translating {len(lines)} phrases...")
        results = [translator.translate(l, num_beams=args.beam_width) for l in lines]
        
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                for src, tgt in zip(lines, results):
                    f.write(f"{src}\t{tgt}\n")
            print(f"Saved translations to {args.output}")
        else:
            for src, tgt in zip(lines, results):
                print(f"{src:<35} -> {tgt}")
        return

    print("\n" + "="*55)
    print("=== Interactive NLLB Toto Translator (Fine-Tuned) ===")
    print("Type an English word or sentence (or 'quit' to exit):")
    print("="*55 + "\n")

    test_samples = [
        "good morning",
        "where are you going",
        "elder brother",
        "he is reading a book",
        "tomorrow children will play in the park",
        "i am drinking water",
        "she cooks dinner",
        "bright",
        "to worship",
        "grater",
        "peacock"
    ]
    print("--- Quick Benchmark Verifications ---")
    for s in test_samples:
        pred = translator.translate(s, num_beams=args.beam_width)
        print(f"{s:<40} -> {pred}")
    print("-" * 55 + "\n")

    while True:
        try:
            query = input("English > ")
            if query.strip().lower() in ['quit', 'exit', 'q']:
                break
            if not query.strip():
                continue
            translation = translator.translate(query.strip(), num_beams=args.beam_width)
            print(f"Toto    > {translation}\n")
        except (KeyboardInterrupt, EOFError):
            break

if __name__ == "__main__":
    main()
