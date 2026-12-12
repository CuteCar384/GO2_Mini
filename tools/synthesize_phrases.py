#!/usr/bin/env python3
"""Synthesize the bundled Chinese phrases with a local CosyVoice3 GPU model."""

import argparse
import os
import sys
from pathlib import Path


PHRASES = (
    "您好，欢迎光临！请问您办理什么业务？",
    "办理养老金业务智慧柜员机就能办，不用排队，我带您过去。",
    "阿姨您慢点，请跟我到1号柜台办理。",
    "给您提个醒，记住‘三不一多’：未知链接不点击、陌生来电不轻信、个人信息不透露、转账汇款多核实。",
    "您的业务办好了吧？请带好随身物品，欢迎下次光临。您慢走，有问题随时来问我。",
)
PROMPT_TEXT = "You are a helpful assistant.<|endofprompt|>希望你以后能够做的比我还好呦。"


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--prompt-wav", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "sounds")
    parser.add_argument("--cosyvoice-repo", type=Path, default=os.environ.get("COSYVOICE_REPO"))
    return parser.parse_args()


def main():
    args = parse_args()
    if not args.cosyvoice_repo:
        raise SystemExit("Set COSYVOICE_REPO or pass --cosyvoice-repo")
    repo = args.cosyvoice_repo.resolve()
    sys.path[:0] = [str(repo), str(repo / "third_party/Matcha-TTS")]

    import torch
    import torchaudio
    from cosyvoice.cli.cosyvoice import AutoModel

    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    if not torch.cuda.is_available():
        raise SystemExit("CUDA GPU is required; refusing CPU-only synthesis")
    torch.cuda.set_per_process_memory_fraction(0.78, device=0)
    print(f"GPU: {torch.cuda.get_device_name(0)} / CUDA {torch.version.cuda}", flush=True)

    model = AutoModel(model_dir=str(args.model_dir), fp16=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    for index, text in enumerate(PHRASES, 1):
        chunks = [
            item["tts_speech"]
            for item in model.inference_zero_shot(text, PROMPT_TEXT, str(args.prompt_wav), stream=False)
        ]
        audio = torch.cat(chunks, dim=1) if len(chunks) > 1 else chunks[0]
        audio = audio.detach().cpu().float()
        if model.sample_rate != 22050:
            audio = torchaudio.functional.resample(audio, model.sample_rate, 22050)
        audio = audio.clamp(-1.0, 1.0)

        target = args.output_dir / f"phrase_{index}.wav"
        temporary = target.with_suffix(".tmp.wav")
        torchaudio.save(str(temporary), audio, 22050, encoding="PCM_S", bits_per_sample=16)
        temporary.replace(target)
        duration = audio.shape[-1] / 22050
        print(f"{target.name}: {duration:.2f}s, {target.stat().st_size} bytes", flush=True)


if __name__ == "__main__":
    main()
