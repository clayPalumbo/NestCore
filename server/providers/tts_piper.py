"""Piper TTS provider — fast, open-source neural TTS."""

from __future__ import annotations

import asyncio
import io
import logging
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

from shared.config import TTSConfig

from .tts_base import TTSProvider, TTSResult

logger = logging.getLogger(__name__)


class PiperTTS(TTSProvider):
    """Text-to-speech using Piper (https://github.com/rhasspy/piper)."""

    def __init__(self, config: TTSConfig) -> None:
        self._config = config
        self._piper_bin: str | None = None

    async def startup(self) -> None:
        self._piper_bin = shutil.which("piper") or shutil.which("piper-tts")
        if self._piper_bin is None:
            # Try the Python piper-tts package
            try:
                import piper  # noqa: F401
                self._piper_bin = "__python__"
                logger.info("Using piper-tts Python package")
            except ImportError:
                logger.warning(
                    "Piper binary not found in PATH and piper-tts package not installed. "
                    "TTS will fail until Piper is available."
                )
                return

        data_dir = Path(self._config.piper_data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Piper TTS ready — model=%s", self._config.model)

    async def shutdown(self) -> None:
        logger.info("Piper TTS shut down")

    async def synthesize(self, text: str) -> TTSResult:
        if not text.strip():
            return TTSResult(audio_bytes=b"", sample_rate=self._config.output_sample_rate)

        if self._piper_bin == "__python__":
            return await self._synthesize_python(text)
        elif self._piper_bin:
            return await self._synthesize_cli(text)
        else:
            raise RuntimeError("Piper TTS not available")

    async def _synthesize_cli(self, text: str) -> TTSResult:
        """Run Piper as a CLI subprocess."""
        loop = asyncio.get_running_loop()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            out_path = tmp.name

        cmd = [
            self._piper_bin,
            "--model", self._config.model,
            "--output_file", out_path,
        ]
        if self._config.speaker_id is not None:
            cmd.extend(["--speaker", str(self._config.speaker_id)])

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate(input=text.encode("utf-8"))

        if proc.returncode != 0:
            err = stderr.decode(errors="replace")
            logger.error("Piper failed: %s", err)
            raise RuntimeError(f"Piper TTS failed: {err}")

        audio_bytes = await loop.run_in_executor(None, Path(out_path).read_bytes)
        Path(out_path).unlink(missing_ok=True)

        logger.info("Piper synthesized %d bytes for %d chars", len(audio_bytes), len(text))
        return TTSResult(
            audio_bytes=audio_bytes,
            sample_rate=self._config.output_sample_rate,
            format="wav",
        )

    async def _synthesize_python(self, text: str) -> TTSResult:
        """Use the piper-tts Python package directly."""
        loop = asyncio.get_running_loop()

        def _run():
            from piper import PiperVoice

            data_dir = Path(self._config.piper_data_dir)
            model_path = data_dir / f"{self._config.model}.onnx"
            if not model_path.exists():
                raise FileNotFoundError(
                    f"Piper model not found at {model_path}. "
                    f"Download it from https://github.com/rhasspy/piper/releases"
                )
            voice = PiperVoice.load(str(model_path))
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                voice.synthesize(text, wf, speaker_id=self._config.speaker_id)
            return buf.getvalue()

        audio_bytes = await loop.run_in_executor(None, _run)
        return TTSResult(
            audio_bytes=audio_bytes,
            sample_rate=self._config.output_sample_rate,
            format="wav",
        )
