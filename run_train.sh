#!/bin/bash
# ==============================================================================
# Toto-English Machine Translation Training Script
# ==============================================================================

set -e

# 1. Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# 2. Train on the 2-column clean dataset
echo "Training English -> Toto translation model on GPU..."
python train.py \
    --direction en2toto_roman \
    --data-file data/toto_english_2col.jsonl \
    --model-size tiny \
    --tokenizer subword \
    --epochs 150 \
    --batch-size 64 \
    --lr 5e-4 \
    --patience 25 \
    --checkpoint-dir data/checkpoints

# 3. Evaluate on held-out test split
echo "Evaluating model..."
python evaluate.py \
    --checkpoint data/checkpoints/best_model.pt \
    --test-set data/checkpoints/test_set.jsonl

echo "All done! Run interactive translations with:"
echo "python infer.py --checkpoint data/checkpoints/best_model.pt --interactive"
