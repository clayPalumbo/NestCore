"""WebSocket session manager — tracks connected satellites and handles protocol."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import time
from dataclasses import dataclass, field

import websockets

from shared.protocol import (
    Pong,
    SatelliteAudioChunk,
    SatelliteEndOfSpeech,
    SatelliteHello,
    ServerAck,
    ServerDone,
    ServerError,
    ServerIntent,
    ServerTTSChunk,
    parse_message,
)

from .pipeline import VoicePipeline

logger = logging.getLogger(__name__)


@dataclass
class SatelliteSession:
    """Tracks state for a connected satellite."""
    websocket: websockets.WebSocketServerProtocol
    satellite_id: str = ""
    room: str = ""
    capabilities: list[str] = field(default_factory=list)
    connected_at: float = field(default_factory=time.time)
    audio_buffers: dict[str, bytearray] = field(default_factory=dict)


class SessionManager:
    """Manages all satellite WebSocket connections."""

    def __init__(self, pipeline: VoicePipeline) -> None:
        self._pipeline = pipeline
        self._sessions: dict[str, SatelliteSession] = {}  # satellite_id -> session
        self._metrics = {
            "connections_total": 0,
            "requests_total": 0,
            "errors_total": 0,
        }

    @property
    def metrics(self) -> dict:
        return {
            **self._metrics,
            "active_connections": len(self._sessions),
        }

    async def handle_connection(self, websocket: websockets.WebSocketServerProtocol) -> None:
        """Handle a satellite WebSocket connection lifecycle."""
        session = SatelliteSession(websocket=websocket)
        self._metrics["connections_total"] += 1

        try:
            async for raw in websocket:
                try:
                    data = json.loads(raw)
                    msg = parse_message(data)
                except (json.JSONDecodeError, ValueError) as exc:
                    logger.warning("Invalid message: %s", exc)
                    continue

                if isinstance(msg, SatelliteHello):
                    await self._handle_hello(session, msg)
                elif isinstance(msg, SatelliteAudioChunk):
                    await self._handle_audio_chunk(session, msg)
                elif isinstance(msg, SatelliteEndOfSpeech):
                    await self._handle_end_of_speech(session, msg)
                elif msg.type == "ping":
                    await websocket.send(Pong().model_dump_json())
                else:
                    logger.debug("Unhandled message type: %s", msg.type)

        except websockets.exceptions.ConnectionClosed:
            logger.info("Satellite %s disconnected", session.satellite_id)
        finally:
            if session.satellite_id:
                self._sessions.pop(session.satellite_id, None)

    async def _handle_hello(self, session: SatelliteSession, msg: SatelliteHello) -> None:
        session.satellite_id = msg.satellite_id
        session.room = msg.room
        session.capabilities = msg.capabilities
        self._sessions[msg.satellite_id] = session
        logger.info("Satellite connected: id=%s room=%s", msg.satellite_id, msg.room)

    async def _handle_audio_chunk(self, session: SatelliteSession, msg: SatelliteAudioChunk) -> None:
        buf = session.audio_buffers.setdefault(msg.request_id, bytearray())
        buf.extend(base64.b64decode(msg.audio_data))

        # Send ack on first chunk
        if msg.sequence == 0:
            self._metrics["requests_total"] += 1
            ack = ServerAck(request_id=msg.request_id)
            await session.websocket.send(ack.model_dump_json())

    async def _handle_end_of_speech(self, session: SatelliteSession, msg: SatelliteEndOfSpeech) -> None:
        audio_buf = session.audio_buffers.pop(msg.request_id, None)
        if not audio_buf:
            err = ServerError(request_id=msg.request_id, code="NO_AUDIO", message="No audio received")
            await session.websocket.send(err.model_dump_json())
            return

        # Process in background to not block the connection
        asyncio.create_task(
            self._process_request(session, msg.request_id, bytes(audio_buf))
        )

    async def _process_request(
        self, session: SatelliteSession, request_id: str, audio_bytes: bytes
    ) -> None:
        """Run the full voice pipeline and stream results back."""
        try:
            result = await self._pipeline.process_audio(
                audio_bytes,
                satellite_id=session.satellite_id,
                room=session.room,
            )

            # Send partial transcript
            if result["transcript"]:
                from shared.protocol import ServerPartialTranscript
                pt = ServerPartialTranscript(request_id=request_id, text=result["transcript"])
                await session.websocket.send(pt.model_dump_json())

            # Send intent
            if result["intent"]:
                si = ServerIntent(
                    request_id=request_id,
                    intent_type=result["intent"]["type"],
                    entities=result["intent"]["entities"],
                )
                await session.websocket.send(si.model_dump_json())

            # Send TTS audio
            if result["audio_b64"]:
                chunk = ServerTTSChunk(
                    request_id=request_id,
                    sequence=0,
                    audio_data=result["audio_b64"],
                    is_final=True,
                )
                await session.websocket.send(chunk.model_dump_json())

            # Done
            done = ServerDone(request_id=request_id)
            await session.websocket.send(done.model_dump_json())

        except Exception as exc:
            self._metrics["errors_total"] += 1
            logger.exception("Pipeline error for request %s", request_id)
            err = ServerError(
                request_id=request_id,
                code="PIPELINE_ERROR",
                message=str(exc),
            )
            try:
                await session.websocket.send(err.model_dump_json())
            except Exception:
                pass
