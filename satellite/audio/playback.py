"""Audio playback for TTS responses and acknowledgment sounds."""

from __future__ import annotations

import asyncio
import io
import logging
import wave
from pathlib import Path

import pyaudio

from shared.config import AudioConfig

logger = logging.getLogger(__name__)


class AudioPlayer:
    """Play audio through speakers."""

    def __init__(self, config: AudioConfig) -> None:
        self._config = config
        self._pa: pyaudio.PyAudio | None = None
        self._playing = False

    def _get_output_device_index(self) -> int | None:
        if self._config.output_device is None:
            return None
        if isinstance(self._config.output_device, int):
            return self._config.output_device
        # Search by name
        pa = pyaudio.PyAudio()
        for i in range(pa.get_device_count()):
            info = pa.get_device_info_by_index(i)
            if str(self._config.output_device).lower() in info["name"].lower():
                pa.terminate()
                return i
        pa.terminate()
        return None

    async def play_wav_bytes(self, wav_bytes: bytes) -> None:
        """Play WAV audio bytes."""
        if not wav_bytes:
            return
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._play_wav_sync, wav_bytes)

    def _play_wav_sync(self, wav_bytes: bytes) -> None:
        """Synchronous WAV playback."""
        self._playing = True
        pa = pyaudio.PyAudio()
        try:
            buf = io.BytesIO(wav_bytes)
            try:
                wf = wave.open(buf, "rb")
            except wave.Error:
                # Assume raw PCM 16-bit mono
                logger.debug("Not a WAV file, treating as raw PCM")
                stream = pa.open(
                    format=pyaudio.paInt16,
                    channels=1,
                    rate=self._config.sample_rate,
                    output=True,
                    output_device_index=self._get_output_device_index(),
                )
                chunk_size = 4096
                for i in range(0, len(wav_bytes), chunk_size):
                    if not self._playing:
                        break
                    stream.write(wav_bytes[i:i + chunk_size])
                stream.stop_stream()
                stream.close()
                return

            stream = pa.open(
                format=pa.get_format_from_width(wf.getsampwidth()),
                channels=wf.getnchannels(),
                rate=wf.getframerate(),
                output=True,
                output_device_index=self._get_output_device_index(),
            )

            chunk_size = 4096
            data = wf.readframes(chunk_size)
            while data and self._playing:
                stream.write(data)
                data = wf.readframes(chunk_size)

            stream.stop_stream()
            stream.close()
            wf.close()
        finally:
            pa.terminate()
            self._playing = False

    async def play_file(self, path: str | Path) -> None:
        """Play a WAV file from disk."""
        p = Path(path)
        if not p.exists():
            logger.warning("Audio file not found: %s", p)
            return
        wav_bytes = p.read_bytes()
        await self.play_wav_bytes(wav_bytes)

    def stop(self) -> None:
        """Interrupt current playback."""
        self._playing = False
