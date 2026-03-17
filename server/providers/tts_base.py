"""Abstract base for text-to-speech providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class TTSResult:
    audio_bytes: bytes  # raw PCM or WAV
    sample_rate: int = 22050
    format: str = "wav"  # wav | pcm


class TTSProvider(ABC):
    """Interface all TTS backends must implement."""

    @abstractmethod
    async def synthesize(self, text: str) -> TTSResult:
        """Convert text to audio bytes."""
        ...

    @abstractmethod
    async def startup(self) -> None:
        ...

    @abstractmethod
    async def shutdown(self) -> None:
        ...
