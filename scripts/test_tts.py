#!/usr/bin/env python3
"""Test TTS by synthesizing a phrase and saving to a file."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, ".")

from shared.config import TTSConfig
from server.providers.tts_piper import PiperTTS


async def main():
    text = " ".join(sys.argv[1:]) or "Hello! The voice satellite system is working."
    config = TTSConfig()
    tts = PiperTTS(config)
    await tts.startup()
    result = await tts.synthesize(text)
    out = Path("test_output.wav")
    out.write_bytes(result.audio_bytes)
    print(f"Saved {len(result.audio_bytes)} bytes to {out}")
    await tts.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
