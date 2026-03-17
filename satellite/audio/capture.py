"""Audio capture with VAD-based end-of-speech detection."""

from __future__ import annotations

import asyncio
import logging
import struct
from collections import deque
from typing import AsyncIterator

import pyaudio

from shared.config import AudioConfig

logger = logging.getLogger(__name__)


def list_audio_devices() -> list[dict]:
    """Enumerate available audio input/output devices."""
    pa = pyaudio.PyAudio()
    devices = []
    for i in range(pa.get_device_count()):
        info = pa.get_device_info_by_index(i)
        devices.append({
            "index": i,
            "name": info["name"],
            "input_channels": info["maxInputChannels"],
            "output_channels": info["maxOutputChannels"],
            "default_sample_rate": info["defaultSampleRate"],
        })
    pa.terminate()
    return devices


class AudioCapture:
    """Capture audio from microphone with webrtcvad-based silence detection."""

    def __init__(self, config: AudioConfig) -> None:
        self._config = config
        self._pa: pyaudio.PyAudio | None = None
        self._stream = None
        self._running = False

    def start(self) -> None:
        self._pa = pyaudio.PyAudio()
        device_index = self._config.input_device
        if isinstance(device_index, str):
            # Find device by name
            for i in range(self._pa.get_device_count()):
                info = self._pa.get_device_info_by_index(i)
                if device_index.lower() in info["name"].lower():
                    device_index = i
                    break
            else:
                device_index = None

        kwargs = {
            "format": pyaudio.paInt16,
            "channels": self._config.channels,
            "rate": self._config.sample_rate,
            "input": True,
            "frames_per_buffer": self._config.chunk_size,
        }
        if device_index is not None:
            kwargs["input_device_index"] = int(device_index)

        self._stream = self._pa.open(**kwargs)
        self._running = True
        logger.info("Audio capture started (rate=%d, chunk=%d)", self._config.sample_rate, self._config.chunk_size)

    def stop(self) -> None:
        self._running = False
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
            self._stream = None
        if self._pa:
            self._pa.terminate()
            self._pa = None
        logger.info("Audio capture stopped")

    def read_chunk(self) -> bytes:
        """Read a single chunk of audio. Blocking."""
        if not self._stream:
            raise RuntimeError("Audio capture not started")
        return self._stream.read(self._config.chunk_size, exception_on_overflow=False)

    async def capture_until_silence(self) -> bytes:
        """Capture audio until VAD detects end-of-speech. Returns raw PCM bytes."""
        try:
            import webrtcvad
            vad = webrtcvad.Vad(self._config.vad_aggressiveness)
        except ImportError:
            logger.warning("webrtcvad not installed — using fixed-duration capture")
            return await self._capture_fixed_duration()

        loop = asyncio.get_running_loop()
        frames: list[bytes] = []
        # VAD requires 10/20/30ms frames at 8/16/32/48kHz
        frame_duration_ms = 30
        frame_size = int(self._config.sample_rate * frame_duration_ms / 1000) * 2  # 16-bit = 2 bytes/sample

        silence_frames = 0
        silence_limit = int(self._config.silence_threshold_ms / frame_duration_ms)
        max_frames = int(self._config.max_speech_seconds * 1000 / frame_duration_ms)
        buffer = bytearray()

        for _ in range(max_frames):
            if not self._running:
                break

            chunk = await loop.run_in_executor(None, self.read_chunk)
            buffer.extend(chunk)

            # Process complete VAD frames from buffer
            while len(buffer) >= frame_size:
                frame = bytes(buffer[:frame_size])
                buffer = buffer[frame_size:]
                frames.append(frame)

                is_speech = vad.is_speech(frame, self._config.sample_rate)
                if is_speech:
                    silence_frames = 0
                else:
                    silence_frames += 1

                if silence_frames >= silence_limit and len(frames) > silence_limit:
                    logger.info("End of speech detected after %d frames", len(frames))
                    return b"".join(frames)

        logger.info("Max speech duration reached (%d frames)", len(frames))
        return b"".join(frames)

    async def _capture_fixed_duration(self, duration: float = 5.0) -> bytes:
        """Fallback: capture fixed duration."""
        loop = asyncio.get_running_loop()
        frames = []
        num_chunks = int(self._config.sample_rate * duration / self._config.chunk_size)
        for _ in range(num_chunks):
            chunk = await loop.run_in_executor(None, self.read_chunk)
            frames.append(chunk)
        return b"".join(frames)

    async def stream_chunks(self) -> AsyncIterator[bytes]:
        """Yield audio chunks as they're captured."""
        loop = asyncio.get_running_loop()
        while self._running:
            chunk = await loop.run_in_executor(None, self.read_chunk)
            yield chunk
