"""M10t Step 2: QLoRA fine-tuning script for 1B-3B rubric scoring model (Colab/Kaggle GPU)."""
from __future__ import annotations

import argparse
import json

LORA_CONFIG = {
    "base_model": "Qwen/Qwen2.5-1.5B-Instruct",
    "lora_r": 16,
    "lora_alpha": 32,
    "lora_dropout": 0.05,
    "learning_rate": 2e-4,
    "epochs": 3,
    "batch_size": 4,
    "max_seq_len": 512,
}


def train(train_file: str, output_dir: str, dry_run: bool = False) -> None:
    if dry_run:
        print(json.dumps({"status": "dry_run_ok", "config": LORA_CONFIG, "train_file": train_file, "output_dir": output_dir}))
        return

    from datasets import load_dataset  # type: ignore[import-not-found]
    from peft import LoraConfig  # type: ignore[import-not-found]
    from transformers import AutoModelForCausalLM, AutoTokenizer  # type: ignore[import-not-found]
    from trl import SFTConfig, SFTTrainer  # type: ignore[import-not-found]

    ds = load_dataset("json", data_files=train_file, split="train")
    tok = AutoTokenizer.from_pretrained(LORA_CONFIG["base_model"])
    model = AutoModelForCausalLM.from_pretrained(LORA_CONFIG["base_model"], device_map="auto")

    peft_cfg = LoraConfig(
        r=LORA_CONFIG["lora_r"],
        lora_alpha=LORA_CONFIG["lora_alpha"],
        lora_dropout=LORA_CONFIG["lora_dropout"],
        task_type="CAUSAL_LM",
    )
    trainer = SFTTrainer(
        model=model,
        train_dataset=ds,
        peft_config=peft_cfg,
        tokenizer=tok,
        args=SFTConfig(
            output_dir=output_dir,
            num_train_epochs=LORA_CONFIG["epochs"],
            per_device_train_batch_size=LORA_CONFIG["batch_size"],
            learning_rate=LORA_CONFIG["learning_rate"],
            max_seq_length=LORA_CONFIG["max_seq_len"],
        ),
    )
    trainer.train()
    merged = trainer.model.merge_and_unload()
    merged.save_pretrained(output_dir)
    tok.save_pretrained(output_dir)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--train-file", default="jobs/finetune/data/train.jsonl")
    p.add_argument("--output-dir", default="jobs/finetune/artifacts/scorer-lora")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    train(args.train_file, args.output_dir, args.dry_run)
