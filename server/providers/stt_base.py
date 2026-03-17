"""Abstract base for speech-to-text providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class TranscriptionResult:
    text: str
    language: str = "en"
    confidence: float = 0.0
    duration_seconds: float = 0.0


class STTProvider(ABC):
    """Interface all STT backends must implement."""

    @abstractmethod
    async def transcribe(self, audio_bytes: bytes, sample_rate: int = 16000) -> TranscriptionResult:
        """Transcribe raw PCM 16-bit audio bytes to text."""
        ...

    @abstractmethod
    async def startup(self) -> None:
        """Load model / warm up."""
        ...

    @abstractmethod
    async def shutdown(self) -> None:
        """Release resources."""
        ...
