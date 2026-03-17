"""Satellite state machine — manages the lifecycle of voice interactions."""

from __future__ import annotations

import asyncio
import base64
import logging
import time
from enum import Enum, auto

from shared.config import SatelliteConfig
from shared.protocol import (
    ServerAck,
    ServerDone,
    ServerError,
    ServerIntent,
    ServerMessage,
    ServerPartialTranscript,
    ServerTTSChunk,
    new_request_id,
)

from .audio.capture import AudioCapture
from .audio.playback import AudioPlayer
from .transport.client import TransportClient
from .wakeword.detector import WakeWordDetector

logger = logging.getLogger(__name__)


class SatelliteState(Enum):
    IDLE_LISTENING = auto()
    WAKE_DETECTED = auto()
    ACK_PLAYING = auto()
    CAPTURING = auto()
    SENDING = auto()
    WAITING = auto()
    PLAYING_RESPONSE = auto()


class SatelliteStateMachine:
    """Core satellite loop: wake → capture → send → receive → play."""

    def __init__(self, config: SatelliteConfig) -> None:
        self._config = config
        self._state = SatelliteState.IDLE_LISTENING
        self._capture = AudioCapture(config.audio)
        self._player = AudioPlayer(config.audio)
        self._detector: WakeWordDetector | None = None
        self._transport: TransportClient | None = None

        self._current_request_id: str | None = None
        self._response_audio: bytearray = bytearray()
        self._response_text: str = ""
        self._request_done = asyncio.Event()

    @property
    def state(self) -> SatelliteState:
        return self._state

    def _set_state(self, new_state: SatelliteState) -> None:
        logger.info("State: %s -> %s", self._state.name, new_state.name)
        self._state = new_state

    async def startup(self) -> None:
        """Initialize all components."""
        # Wake word
        if not self._config.push_to_talk:
            self._detector = WakeWordDetector(self._config.wake_word)
            await self._detector.startup()

        # Transport
        self._transport = TransportClient(
            config=self._config.transport,
            satellite_id=self._config.satellite_id,
            room=self._config.room,
            on_message=self._handle_server_message,
        )

        # Start audio
        self._capture.start()

    async def shutdown(self) -> None:
        self._capture.stop()
        if self._transport:
            await self._transport.disconnect()
        if self._detector:
            await self._detector.shutdown()

    async def run(self) -> None:
        """Main loop — run until cancelled."""
        # Connect to server in background
        connect_task = asyncio.create_task(self._transport.connect())

        try:
            # Wait for connection
            connected = await self._transport.wait_connected(timeout=30)
            if not connected:
                logger.error("Could not connect to server within 30s")
                return

            logger.info("Satellite %s ready in room %s", self._config.satellite_id, self._config.room)

            while True:
                if self._state == SatelliteState.IDLE_LISTENING:
                    await self._idle_listening()
                elif self._state == SatelliteState.WAKE_DETECTED:
                    await self._wake_detected()
                elif self._state == SatelliteState.ACK_PLAYING:
                    await self._ack_playing()
                elif self._state == SatelliteState.CAPTURING:
                    await self._capturing()
                elif self._state == SatelliteState.SENDING:
                    await self._sending()
                elif self._state == SatelliteState.WAITING:
                    await self._waiting()
                elif self._state == SatelliteState.PLAYING_RESPONSE:
                    await self._playing_response()

        except asyncio.CancelledError:
            logger.info("Satellite loop cancelled")
        finally:
            connect_task.cancel()

    # ------------------------------------------------------------------
    # State handlers
    # ------------------------------------------------------------------

    async def _idle_listening(self) -> None:
        """Listen for wake word or push-to-talk trigger."""
        if self._config.push_to_talk:
            # In PTT mode, wait for stdin input
            logger.info("Push-to-talk mode: press Enter to start recording")
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, input)
            self._set_state(SatelliteState.WAKE_DETECTED)
            return

        # Normal wake word detection
        loop = asyncio.get_running_loop()
        chunk = await loop.run_in_executor(None, self._capture.read_chunk)
        detection = self._detector.process_audio(chunk)
        if detection:
            self._set_state(SatelliteState.WAKE_DETECTED)

    async def _wake_detected(self) -> None:
        """Play acknowledgment sound and prepare for capture."""
        self._current_request_id = new_request_id()
        self._response_audio.clear()
        self._response_text = ""
        self._request_done.clear()
        self._set_state(SatelliteState.ACK_PLAYING)

    async def _ack_playing(self) -> None:
        """Play the wake acknowledgment sound."""
        await self._player.play_file(self._config.ack_sound_path)
        self._set_state(SatelliteState.CAPTURING)

    async def _capturing(self) -> None:
        """Capture speech until silence detected."""
        logger.info("Capturing speech (request_id=%s)...", self._current_request_id)
        audio_bytes = await self._capture.capture_until_silence()

        if len(audio_bytes) < 1600:  # Less than 0.05s at 16kHz — skip
            logger.info("Too short, ignoring")
            self._set_state(SatelliteState.IDLE_LISTENING)
            return

        # Encode and send
        audio_b64 = base64.b64encode(audio_bytes).decode()

        # Send in chunks (max ~64KB per WS message for compatibility)
        chunk_size = 65536
        sequence = 0
        for i in range(0, len(audio_b64), chunk_size):
            await self._transport.send_audio_chunk(
                self._current_request_id,
                sequence,
                audio_b64[i:i + chunk_size],
            )
            sequence += 1

        await self._transport.send_end_of_speech(self._current_request_id)
        self._set_state(SatelliteState.WAITING)

    async def _sending(self) -> None:
        """Placeholder — sending is done inline in _capturing."""
        self._set_state(SatelliteState.WAITING)

    async def _waiting(self) -> None:
        """Wait for server response."""
        try:
            await asyncio.wait_for(self._request_done.wait(), timeout=30.0)
        except asyncio.TimeoutError:
            logger.warning("Response timeout for request %s", self._current_request_id)

        if self._response_audio:
            self._set_state(SatelliteState.PLAYING_RESPONSE)
        else:
            self._set_state(SatelliteState.IDLE_LISTENING)

    async def _playing_response(self) -> None:
        """Play TTS response audio."""
        await self._player.play_wav_bytes(bytes(self._response_audio))
        self._set_state(SatelliteState.IDLE_LISTENING)

    # ------------------------------------------------------------------
    # Server message handler
    # ------------------------------------------------------------------

    async def _handle_server_message(self, msg: ServerMessage) -> None:
        """Process messages from the server."""
        if isinstance(msg, ServerAck):
            logger.info("Server acknowledged request %s", msg.request_id)

        elif isinstance(msg, ServerPartialTranscript):
            logger.info("Transcript: %s", msg.text)
            self._response_text = msg.text

        elif isinstance(msg, ServerIntent):
            logger.info("Intent: %s entities=%s", msg.intent_type, msg.entities)

        elif isinstance(msg, ServerTTSChunk):
            audio = base64.b64decode(msg.audio_data)
            self._response_audio.extend(audio)
            if msg.is_final:
                logger.info("Received final TTS chunk (%d bytes total)", len(self._response_audio))

        elif isinstance(msg, ServerError):
            logger.error("Server error: [%s] %s", msg.code, msg.message)
            self._request_done.set()

        elif isinstance(msg, ServerDone):
            logger.info("Request %s complete", msg.request_id)
            self._request_done.set()
