"""WebSocket client with auto-reconnect and exponential backoff."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Callable, Coroutine

import websockets

from shared.config import TransportClientConfig
from shared.protocol import (
    AnyMessage,
    Ping,
    SatelliteAudioChunk,
    SatelliteEndOfSpeech,
    SatelliteHello,
    ServerMessage,
    parse_message,
)

logger = logging.getLogger(__name__)


class TransportClient:
    """WebSocket client for satellite -> server communication."""

    def __init__(
        self,
        config: TransportClientConfig,
        satellite_id: str,
        room: str,
        on_message: Callable[[ServerMessage], Coroutine] | None = None,
    ) -> None:
        self._config = config
        self._satellite_id = satellite_id
        self._room = room
        self._on_message = on_message
        self._ws: websockets.WebSocketClientProtocol | None = None
        self._connected = asyncio.Event()
        self._running = False
        self._reconnect_delay = config.reconnect_min_delay

    @property
    def is_connected(self) -> bool:
        return self._ws is not None and self._ws.open

    async def connect(self) -> None:
        """Connect with auto-reconnect loop."""
        self._running = True
        while self._running:
            try:
                logger.info("Connecting to %s", self._config.server_url)
                async with websockets.connect(
                    self._config.server_url,
                    ping_interval=self._config.ping_interval,
                    max_size=10 * 1024 * 1024,
                ) as ws:
                    self._ws = ws
                    self._reconnect_delay = self._config.reconnect_min_delay
                    self._connected.set()

                    # Send hello
                    hello = SatelliteHello(
                        satellite_id=self._satellite_id,
                        room=self._room,
                        capabilities=["audio", "playback"],
                    )
                    await ws.send(hello.model_dump_json())
                    logger.info("Connected and sent hello")

                    # Receive loop
                    async for raw in ws:
                        try:
                            data = json.loads(raw)
                            msg = parse_message(data)
                            if self._on_message:
                                await self._on_message(msg)
                        except Exception as exc:
                            logger.warning("Error processing server message: %s", exc)

            except (websockets.exceptions.ConnectionClosed, OSError, ConnectionRefusedError) as exc:
                self._ws = None
                self._connected.clear()
                if not self._running:
                    break
                logger.warning(
                    "Connection lost (%s). Reconnecting in %.1fs",
                    exc,
                    self._reconnect_delay,
                )
                await asyncio.sleep(self._reconnect_delay)
                self._reconnect_delay = min(
                    self._reconnect_delay * self._config.reconnect_multiplier,
                    self._config.reconnect_max_delay,
                )

    async def disconnect(self) -> None:
        self._running = False
        if self._ws:
            await self._ws.close()
            self._ws = None
        self._connected.clear()

    async def wait_connected(self, timeout: float = 30.0) -> bool:
        try:
            await asyncio.wait_for(self._connected.wait(), timeout)
            return True
        except asyncio.TimeoutError:
            return False

    async def send_audio_chunk(self, request_id: str, sequence: int, audio_data_b64: str) -> None:
        if not self.is_connected:
            raise RuntimeError("Not connected")
        msg = SatelliteAudioChunk(
            request_id=request_id,
            sequence=sequence,
            audio_data=audio_data_b64,
        )
        await self._ws.send(msg.model_dump_json())

    async def send_end_of_speech(self, request_id: str) -> None:
        if not self.is_connected:
            raise RuntimeError("Not connected")
        msg = SatelliteEndOfSpeech(request_id=request_id)
        await self._ws.send(msg.model_dump_json())

    async def send_ping(self) -> None:
        if not self.is_connected:
            return
        await self._ws.send(Ping().model_dump_json())
