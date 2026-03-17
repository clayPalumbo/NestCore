"""faster-whisper STT provider."""

from __future__ import annotations

import asyncio
import io
import logging
import struct
import time
import wave
from functools import partial

from shared.config import STTConfig

from .stt_base import STTProvider, TranscriptionResult

logger = logging.getLogger(__name__)


class FasterWhisperSTT(STTProvider):
    """Speech-to-text using faster-whisper (CTranslate2 Whisper)."""

    def __init__(self, config: STTConfig) -> None:
        self._config = config
        self._model = None

    async def startup(self) -> None:
        logger.info(
            "Loading faster-whisper model=%s device=%s compute=%s",
            self._config.model_size,
            self._config.device,
            self._config.compute_type,
        )
        loop = asyncio.get_running_loop()
        self._model = await loop.run_in_executor(None, self._load_model)
        logger.info("faster-whisper model loaded")

    def _load_model(self):
        from faster_whisper import WhisperModel

        return WhisperModel(
            self._config.model_size,
            device=self._config.device,
            compute_type=self._config.compute_type,
        )

    async def shutdown(self) -> None:
        self._model = None
        logger.info("faster-whisper model unloaded")

    async def transcribe(self, audio_bytes: bytes, sample_rate: int = 16000) -> TranscriptionResult:
        if self._model is None:
            raise RuntimeError("STT model not loaded — call startup() first")

        # Convert raw PCM to WAV in-memory for faster-whisper
        wav_buf = self._pcm_to_wav(audio_bytes, sample_rate)

        loop = asyncio.get_running_loop()
        t0 = time.monotonic()
        segments, info = await loop.run_in_executor(
            None,
            partial(
                self._model.transcribe,
                wav_buf,
                language=self._config.language if self._config.language != "auto" else None,
                beam_size=self._config.beam_size,
                vad_filter=True,
            ),
        )
        # Materialise segments
        text_parts = []
        for seg in segments:
            text_parts.append(seg.text.strip())

        elapsed = time.monotonic() - t0
        text = " ".join(text_parts).strip()
        logger.info("Transcribed in %.2fs: %r", elapsed, text[:120])

        return TranscriptionResult(
            text=text,
            language=info.language if info.language else "en",
            confidence=info.language_probability if info.language_probability else 0.0,
            duration_seconds=info.duration if info.duration else 0.0,
        )

    @staticmethod
    def _pcm_to_wav(pcm_bytes: bytes, sample_rate: int) -> io.BytesIO:
        """Wrap raw 16-bit PCM in a WAV container."""
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm_bytes)
        buf.seek(0)
        return buf
