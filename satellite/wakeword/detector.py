"""Wake word detection using openWakeWord."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

from shared.config import WakeWordConfig

logger = logging.getLogger(__name__)


@dataclass
class WakeWordDetection:
    model_name: str
    confidence: float
    timestamp: float


class WakeWordDetector:
    """Detect wake words in audio streams using openWakeWord."""

    def __init__(self, config: WakeWordConfig) -> None:
        self._config = config
        self._model = None
        self._last_detection: float = 0.0

    async def startup(self) -> None:
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._load_model)

    def _load_model(self) -> None:
        try:
            from openwakeword.model import Model as OWWModel
            self._model = OWWModel(
                wakeword_models=[self._config.model_name],
                inference_framework="onnx",
            )
            logger.info("openWakeWord loaded model: %s", self._config.model_name)
        except ImportError:
            logger.error(
                "openwakeword not installed. Install with: pip install openwakeword"
            )
            raise
        except Exception as exc:
            logger.error("Failed to load wake word model: %s", exc)
            raise

    async def shutdown(self) -> None:
        self._model = None

    def process_audio(self, audio_chunk: bytes) -> WakeWordDetection | None:
        """Process a chunk of 16-bit 16kHz mono PCM audio.

        Returns a WakeWordDetection if the wake word was detected, else None.
        """
        if self._model is None:
            raise RuntimeError("Wake word detector not started")

        import numpy as np
        # Convert bytes to int16 numpy array
        audio_array = np.frombuffer(audio_chunk, dtype=np.int16)

        # Run prediction
        prediction = self._model.predict(audio_array)

        # Check all models for activation
        for model_name, score in prediction.items():
            if score >= self._config.sensitivity:
                now = time.time()
                if now - self._last_detection < self._config.cooldown_seconds:
                    logger.debug("Wake word cooldown active, ignoring detection")
                    return None

                self._last_detection = now
                logger.info("Wake word detected: %s (score=%.3f)", model_name, score)
                return WakeWordDetection(
                    model_name=model_name,
                    confidence=score,
                    timestamp=now,
                )

        return None

    def reset(self) -> None:
        """Reset the model's internal state."""
        if self._model:
            self._model.reset()
