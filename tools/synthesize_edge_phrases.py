#!/usr/bin/env python3
"""Synthesize the five fixed Chinese announcements with Edge TTS."""

import argparse
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import edge_tts

from synthesize_phrases import PHRASES


DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"


def verify_wav(path):
    with wave.open(str(path), "rb") as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() != 22050:
            raise ValueError("%s must be mono 16-bit 22050 Hz" % path.name)
        if wav.getnframes() < 1:
            raise ValueError("%s is empty" % path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voice", default=DEFAULT_VOICE)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "sounds_edge")
    args = parser.parse_args()

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg is required to convert Edge TTS audio to WAV")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    generated = []
    with tempfile.TemporaryDirectory(prefix="go2-mini-edge-tts-", dir=str(args.output_dir.parent)) as staging_dir:
        staging = Path(staging_dir)
        for index, text in enumerate(PHRASES, 1):
            mp3_path = staging / ("phrase_%d.mp3" % index)
            wav_path = staging / ("phrase_%d.wav" % index)
            edge_tts.Communicate(text, args.voice).save_sync(str(mp3_path))
            subprocess.run([
                ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(mp3_path), "-ac", "1", "-ar", "22050", "-c:a", "pcm_s16le", str(wav_path),
            ], check=True)
            verify_wav(wav_path)
            generated.append((wav_path, args.output_dir / wav_path.name))

        for staged_path, target in generated:
            staged_path.replace(target)
            print("%s: %d bytes" % (target.name, target.stat().st_size), flush=True)


if __name__ == "__main__":
    main()
