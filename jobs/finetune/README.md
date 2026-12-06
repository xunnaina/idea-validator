# M10t Fine-tuning Pipeline

1. **Generate dataset** (360 examples, split 80/20 by idea -> 288 train / 72 hand-checked test):
   ```bash
   python jobs/finetune/prepare_dataset.py
   ```
2. **Train QLoRA adapter** (on Colab/Kaggle GPU with `peft`, `trl`, `transformers`, `datasets`):
   ```bash
   python jobs/finetune/train_lora.py --train-file jobs/finetune/data/train.jsonl --output-dir jobs/finetune/artifacts/scorer-lora
   ```
   Hyperparameters: `Qwen/Qwen2.5-1.5B-Instruct`, LoRA `r=16`, `alpha=32`, `lr=2e-4`, `epochs=3`, `batch_size=4`.
3. **Evaluate & compare** Base vs Fine-tuned vs Hosted:
   ```bash
   python jobs/finetune/eval_compare.py
   ```
