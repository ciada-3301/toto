# Toto–English Machine Translation System

An end-to-end Machine Translation system tailored for low-resource translation between English and **Toto** (a critically endangered Tibeto-Burman language spoken in Totopara, West Bengal, India).

---

## 📁 Repository Structure

```
.
├── Module 1 .. Module 7          # Field linguistic data (Excel & Word documents)
├── Questionnaiire/               # Questionnaire data (Units 1 - 5)
├── data/
│   ├── clean_corpus.jsonl        # Clean parallel corpus (8,046 pairs)
│   ├── en2toto_roman_tiny/       # Checkpoints for English -> Toto (Romanized)
│   └── en2toto_bengali_tiny/     # Checkpoints for English -> Toto (Bengali script)
├── extract_corpus.py             # Column-aware raw OpenXML extraction engine
├── tokenizer.py                  # Character & SentencePiece Subword tokenizers
├── model.py                      # Configurable Transformer Seq2Seq architecture
├── train.py                      # Training script with LR scheduling, AMP, and early stopping
├── evaluate.py                   # Evaluation script (BLEU, chrF, CER, Exact Match)
├── infer.py                      # Inference script (Exact/Fuzzy Dictionary + Beam Search)
├── run_train.sh                  # Automation script for HPC L40S training
└── requirements.txt              # Project dependencies
```

---

## 🚀 Quickstart & Workflow

### 1. Data Extraction
To re-extract and clean parallel sentences from the Excel/Docx modules:
```bash
python extract_corpus.py
```
This produces `data/clean_corpus.jsonl` with 8,046 clean, deduplicated parallel entries containing:
- `english`: English prompt / sentence
- `toto_roman`: Romanized Toto transcription
- `toto_bengali`: Toto in Bengali script
- `bengali`: Standard Bengali gloss / translation
- `ipa`: Phonetic transcription (IPA)

---

### 2. Training on HPC Node (NVIDIA L40S)

When copying this entire folder to your HPC node, execute the all-in-one script:
```bash
chmod +x run_train.sh
./run_train.sh
```

Or run individual commands:

#### Train English $\to$ Toto (Romanized):
```bash
python train.py \
    --direction en2toto_roman \
    --model-size tiny \
    --tokenizer char \
    --epochs 150 \
    --batch-size 64 \
    --lr 1e-3 \
    --patience 25 \
    --checkpoint-dir data/en2toto_roman_tiny
```

#### Train English $\to$ Toto (Bengali script):
```bash
python train.py \
    --direction en2toto_bengali \
    --model-size tiny \
    --tokenizer char \
    --epochs 150 \
    --batch-size 64 \
    --lr 1e-3 \
    --patience 25 \
    --checkpoint-dir data/en2toto_bengali_tiny
```

---

### 3. Evaluation
Evaluate your trained checkpoint on the held-out test split:
```bash
python evaluate.py \
    --checkpoint data/en2toto_roman_tiny/best_model.pt \
    --test-set data/en2toto_roman_tiny/test_set.jsonl
```
This outputs:
- **BLEU & chrF scores**
- **Exact Match %**
- **Character Error Rate (CER)**
- A table of 20 random test predictions against reference targets.

---

### 4. Inference & Interactive Translation

#### Interactive Mode (Hybrid Dictionary + Neural Beam Search):
```bash
python infer.py --checkpoint data/en2toto_roman_tiny/best_model.pt --interactive --beam-width 5
```
Example interactive session:
```
> Good morning
ha'di / kiba
> The sky is blue
dingba ha bluish
> quit
```

#### Batch Translation:
```bash
python infer.py \
    --checkpoint data/en2toto_roman_tiny/best_model.pt \
    --input input_phrases.txt \
    --output output_translations.txt \
    --beam-width 5
```

---

## 🛠️ Key Improvements Over Previous Attempt
1. **Column-Aware Data Extraction**: Eliminated column swapping and category pollution that previously led to ~70% broken pairs. Extracted 8,046 clean pairs.
2. **Right-Sized Model**: Reduced the parameter footprint from an over-parameterized 22M model to a ~500K `TinyConfig` Transformer, preventing catastrophic overfitting.
3. **Hybrid Inference Engine**: Common phrases and greetings are instantly matched via exact/fuzzy lexicon lookups, while unseen sentences pass to neural beam-search autoregressive decoding.
4. **Standard Evaluation Metrics**: Implemented BLEU, chrF, and CER evaluation on a segregated test set.
