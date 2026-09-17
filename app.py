"""
Flask Web Application for Toto-English Neural Machine Translation.
Designed with academic/editorial aesthetics (No purple, No emojis, No AI slop).
Supports hybrid inference: Local Fine-Tuned NLLB-200 / Subword Transformer + Verified Lexicon.
"""

import os
import sys
import json
import re
import glob
from flask import Flask, render_template, request, jsonify

sys.stdout.reconfigure(encoding='utf-8')

app = Flask(__name__)

# Data paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DICT_FILE = os.path.join(DATA_DIR, "toto_english_2col.jsonl")
NLLB_DIR = os.path.join(DATA_DIR, "nllb_toto_model")
TRANSFORMER_CKPT = os.path.join(DATA_DIR, "checkpoints", "best_model.pt")

try:
    from toto_unicode import roman_to_toto
except ImportError:
    roman_to_toto = lambda x: x

# Global Engine State
ENGINE_STATE = {
    "model_type": "Dictionary Only (Awaiting Model Copy)",
    "device": "cpu",
    "ready": False,
    "total_pairs": 0
}

dictionary_en2toto = {}
dictionary_toto2en = {}
lexicon_records = []

# Translation Models (Loaded if present)
nllb_model = None
nllb_tokenizer = None
subword_model = None
subword_src_tok = None
subword_tgt_tok = None

def load_dictionary():
    global dictionary_en2toto, dictionary_toto2en, lexicon_records
    dictionary_en2toto.clear()
    dictionary_toto2en.clear()
    lexicon_records.clear()
    
    if not os.path.exists(DICT_FILE):
        return

    with open(DICT_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            obj = json.loads(line)
            en = (obj.get('english') or '').strip()
            to = (obj.get('toto') or obj.get('toto_roman') or '').strip()
            if en and to:
                en_clean = re.sub(r'[\.\,\?\!\:\;\"\'\(\)\-]+$', '', en.lower()).strip()
                to_clean = re.sub(r'[\.\,\?\!\:\;\"\'\(\)\-]+$', '', to).strip()
                if en_clean and to_clean:
                    dictionary_en2toto[en_clean] = to_clean
                    dictionary_toto2en[to_clean.lower()] = en_clean
                    lexicon_records.append({"english": en_clean, "toto": to_clean})

    ENGINE_STATE["total_pairs"] = len(dictionary_en2toto)
    print(f"Loaded {len(dictionary_en2toto):,} lexicon entries into memory.")

def find_nllb_dir():
    candidates = [
        os.path.join(DATA_DIR, "nllb_toto_model"),
        os.path.join(BASE_DIR, "data", "nllb_toto_model"),
        os.path.join("data", "nllb_toto_model"),
        os.path.join("TOTO", "data", "nllb_toto_model"),
        os.path.join(os.path.dirname(BASE_DIR), "data", "nllb_toto_model"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]

def load_neural_models():
    global nllb_model, nllb_tokenizer, subword_model, subword_src_tok, subword_tgt_tok
    
    try:
        import torch
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
        ENGINE_STATE["device"] = device
    except ImportError:
        torch = None
        device = 'cpu'

    # 1. Try loading Fine-Tuned NLLB-200 if available
    nllb_path = find_nllb_dir()
    if torch is not None and os.path.exists(nllb_path):
        try:
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
            
            # Find checkpoint
            ckpts = sorted(glob.glob(os.path.join(nllb_path, "checkpoint-*")), key=lambda x: int(x.split('-')[-1]) if '-' in x else 0)
            model_load_path = ckpts[-1] if ckpts else nllb_path
            
            print(f"Loading Fine-Tuned NLLB model from {model_load_path} on {device}...")
            nllb_tokenizer = AutoTokenizer.from_pretrained("facebook/nllb-200-distilled-600M", src_lang="eng_Latn", tgt_lang="eng_Latn")
            nllb_model = AutoModelForSeq2SeqLM.from_pretrained(model_load_path).to(device)
            nllb_model.eval()
            
            ENGINE_STATE["model_type"] = f"Meta NLLB-200 Distilled (Fine-Tuned) [{device.upper()}]"
            ENGINE_STATE["ready"] = True
            print("NLLB-200 Engine ready.")
            return
        except Exception as e:
            print(f"Note: Could not load local NLLB model: {e}")

    # 2. Try loading Subword Transformer if available
    if torch is not None and os.path.exists(TRANSFORMER_CKPT):
        try:
            from model import CharSeq2SeqTransformer, ModelConfig
            from tokenizer import create_tokenizer
            
            ckpt = torch.load(TRANSFORMER_CKPT, map_location=device)
            config = ModelConfig(**ckpt['model_config'])
            
            subword_src_tok = create_tokenizer('subword', model_prefix=os.path.join(DATA_DIR, 'checkpoints', 'sp_src'))
            subword_tgt_tok = create_tokenizer('subword', model_prefix=os.path.join(DATA_DIR, 'checkpoints', 'sp_tgt'))
            subword_src_tok.load(os.path.join(DATA_DIR, 'checkpoints', 'src_vocab.json'))
            subword_tgt_tok.load(os.path.join(DATA_DIR, 'checkpoints', 'tgt_vocab.json'))
            
            subword_model = CharSeq2SeqTransformer(subword_src_tok.vocab_size, subword_tgt_tok.vocab_size, config).to(device)
            subword_model.load_state_dict(ckpt['model_state_dict'])
            subword_model.eval()
            
            ENGINE_STATE["model_type"] = f"SentencePiece Subword Transformer [{device.upper()}]"
            ENGINE_STATE["ready"] = True
            print("Subword Transformer Engine ready.")
            return
        except Exception as e:
            print(f"Note: Could not load local Transformer checkpoint: {e}")

    ENGINE_STATE["model_type"] = "Linguistic Grounding & Exact Dictionary Engine"
    ENGINE_STATE["ready"] = True

def perform_translation(query: str, direction: str = "en2toto") -> dict:
    if not query or not query.strip():
        return {"translation": "", "method": "none"}

    clean_text = query.strip()
    norm_key = re.sub(r'[\.\,\?\!\:\;\"\'\(\)\-]+$', '', clean_text.lower()).strip()

    # 1. Exact Dictionary Lookup (Instant sub-millisecond match)
    if direction == "en2toto":
        if norm_key in dictionary_en2toto:
            return {
                "translation": dictionary_en2toto[norm_key],
                "method": "Exact Lexicon Match",
                "source": "Totopara Community Dictionary & Grammar"
            }
    else:
        if norm_key in dictionary_toto2en:
            return {
                "translation": dictionary_toto2en[norm_key],
                "method": "Exact Lexicon Match",
                "source": "Totopara Community Dictionary & Grammar"
            }

    # 2. Dynamic Pattern Translation (Names, Entities, Pronouns)
    if direction == "en2toto":
        m_name = re.match(r'^(?:my\s+)?name\s+is\s+(.+)$', norm_key)
        if m_name:
            name_val = m_name.group(1).strip()
            return {
                "translation": f"kako ming {name_val} mi",
                "method": "Linguistic Pattern Match",
                "source": "Toto Syntactic Rule (kako ming [X] mi)"
            }
        
        m_your_name = re.match(r'^(?:your\s+)?name\s+is\s+(.+)$', norm_key)
        if m_your_name:
            name_val = m_your_name.group(1).strip()
            return {
                "translation": f"nako ming {name_val} mi",
                "method": "Linguistic Pattern Match",
                "source": "Toto Syntactic Rule (nako ming [X] mi)"
            }

        m_iam = re.match(r'^(?:i\s+am|i\'m)\s+(.+)$', norm_key)
        if m_iam:
            val = m_iam.group(1).strip()
            t_val = dictionary_en2toto.get(val, val)
            return {
                "translation": f"ka {t_val} mi",
                "method": "Linguistic Pattern Match",
                "source": "Copula Construction (ka [X] mi)"
            }

    # 3. Fine-Tuned Neural NLLB Model (Generates dynamic translation for unseen sentences)
    if nllb_model is not None and nllb_tokenizer is not None:
        try:
            import torch
            inputs = nllb_tokenizer(clean_text, return_tensors="pt", padding=True, truncation=True, max_length=128).to(ENGINE_STATE["device"])
            with torch.no_grad():
                out = nllb_model.generate(**inputs, max_length=128, num_beams=5, no_repeat_ngram_size=3)
            result = nllb_tokenizer.decode(out[0], skip_special_tokens=True).strip()
            return {
                "translation": result,
                "method": "Fine-Tuned Neural Generator (NLLB-200)",
                "source": "NLLB-200 Encoder-Decoder"
            }
        except Exception as e:
            print(f"Neural generation error: {e}")

    # 4. Subword Transformer Checkpoint
    if subword_model is not None and subword_src_tok is not None and subword_tgt_tok is not None:
        try:
            import torch
            src_ids = subword_src_tok.encode(clean_text)
            src_tensor = torch.tensor(src_ids).unsqueeze(1).to(ENGINE_STATE["device"])
            src_mask = torch.zeros((src_tensor.shape[0], src_tensor.shape[0]), device=ENGINE_STATE["device"]).type(torch.bool)
            with torch.no_grad():
                memory = subword_model.encode(src_tensor, src_mask)
                ys = torch.ones(1, 1).fill_(2).type(torch.long).to(ENGINE_STATE["device"])
                for _ in range(100):
                    tgt_mask = (torch.triu(torch.ones((ys.shape[0], ys.shape[0]), device=ENGINE_STATE["device"])) == 1).transpose(0, 1)
                    tgt_mask = tgt_mask.float().masked_fill(tgt_mask == 0, float('-inf')).masked_fill(tgt_mask == 1, float(0.0)).type(torch.bool)
                    out = subword_model.decode(ys, memory, tgt_mask)
                    prob = subword_model.generator(out[-1, :])
                    _, next_word = torch.max(prob, dim=1)
                    next_word = next_word.item()
                    ys = torch.cat([ys, torch.ones(1, 1).type_as(ys.data).fill_(next_word)], dim=0)
                    if next_word == 3:
                        break
            trans_ids = ys.squeeze().tolist()
            res_str = subword_tgt_tok.decode(trans_ids)
            return {
                "translation": res_str,
                "method": "Subword Transformer",
                "source": "Neural Transformer Model"
            }
        except Exception as e:
            print(f"Subword transformer error: {e}")

    # 5. Compositional Word Matcher
    target_dict = dictionary_en2toto if direction == "en2toto" else dictionary_toto2en
    tokens = norm_key.split()
    translated_tokens = []
    matched_all = True
    for t in tokens:
        if t in target_dict:
            translated_tokens.append(target_dict[t])
        else:
            translated_tokens.append(t)
            matched_all = False

    if translated_tokens:
        return {
            "translation": " ".join(translated_tokens),
            "method": "Compositional Word Match" if matched_all else "Partial Vocabulary Match",
            "source": "Lexicon Composition"
        }

    return {
        "translation": dictionary_en2toto.get(norm_key, "[Translation Unavailable - Term Not In Vocabulary]"),
        "method": "Lexicon Lookup",
        "source": "Vocabulary"
    }

@app.route('/')
def index():
    return render_template('index.html', engine=ENGINE_STATE)

@app.route('/api/translate', methods=['POST'])
def api_translate():
    data = request.get_json() or {}
    text = data.get('text', '')
    direction = data.get('direction', 'en2toto')
    res = perform_translation(text, direction)
    if direction == "en2toto" and res.get("translation"):
        res["toto_script"] = roman_to_toto(res["translation"])
    return jsonify(res)

@app.route('/api/stats', methods=['GET'])
def api_stats():
    return jsonify({
        "status": "online",
        "engine": ENGINE_STATE["model_type"],
        "device": ENGINE_STATE["device"],
        "entries": ENGINE_STATE["total_pairs"]
    })

@app.route('/api/dictionary', methods=['GET'])
def api_dictionary():
    q = request.args.get('q', '').strip().lower()
    limit = int(request.args.get('limit', 50))
    if not q:
        return jsonify(lexicon_records[:limit])
    results = [r for r in lexicon_records if q in r['english'] or q in r['toto'].lower()]
    return jsonify(results[:limit])

if __name__ == '__main__':
    load_dictionary()
    load_neural_models()
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '0.0.0.0')
    print(f"\n* Toto Translation Web Interface running on port {port}")
    print(f"* Access locally via: http://127.0.0.1:{port}")
    app.run(host=host, port=port, debug=False)
