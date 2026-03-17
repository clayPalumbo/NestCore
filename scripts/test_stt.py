#!/usr/bin/env python3
"""Test STT by transcribing a WAV file."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, ".")

from shared.config import STTConfig
from server.providers.stt_faster_whisper import FasterWhisperSTT


async def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/test_stt.py <audio.wav>")
        sys.exit(1)

    audio_path = Path(sys.argv[1])
    audio_bytes = audio_path.read_bytes()

    # Skip WAV header if present (44 bytes)
    if audio_bytes[:4] == b"RIFF":
        audio_bytes = audio_bytes[44:]

    config = STTConfig()
    stt = FasterWhisperSTT(config)
    await stt.startup()
    result = await stt.transcribe(audio_bytes)
    print(f"Transcript: {result.text}")
    print(f"Language: {result.language} (confidence: {result.confidence:.2f})")
    print(f"Duration: {result.duration_seconds:.1f}s")
    await stt.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
