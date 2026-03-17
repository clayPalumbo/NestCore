"""Typed WebSocket protocol messages for satellite <-> server communication."""

from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def ts() -> float:
    return time.time()


# ---------------------------------------------------------------------------
# Satellite -> Server messages
# ---------------------------------------------------------------------------

class SatelliteHello(BaseModel):
    type: Literal["satellite.hello"] = "satellite.hello"
    satellite_id: str
    room: str
    capabilities: list[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=ts)


class SatelliteAudioChunk(BaseModel):
    type: Literal["satellite.audio_chunk"] = "satellite.audio_chunk"
    request_id: str
    sequence: int
    audio_data: str  # base64-encoded PCM 16-bit 16kHz mono
    timestamp: float = Field(default_factory=ts)


class SatelliteEndOfSpeech(BaseModel):
    type: Literal["satellite.end_of_speech"] = "satellite.end_of_speech"
    request_id: str
    timestamp: float = Field(default_factory=ts)


class Ping(BaseModel):
    type: Literal["ping"] = "ping"
    timestamp: float = Field(default_factory=ts)


# ---------------------------------------------------------------------------
# Server -> Satellite messages
# ---------------------------------------------------------------------------

class ServerAck(BaseModel):
    type: Literal["server.ack"] = "server.ack"
    request_id: str
    timestamp: float = Field(default_factory=ts)


class ServerPartialTranscript(BaseModel):
    type: Literal["server.partial_transcript"] = "server.partial_transcript"
    request_id: str
    text: str
    timestamp: float = Field(default_factory=ts)


class ServerIntent(BaseModel):
    type: Literal["server.intent"] = "server.intent"
    request_id: str
    intent_type: str  # fast_home | openclaw | fallback_chat
    entities: dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=ts)


class ServerTTSChunk(BaseModel):
    type: Literal["server.tts_chunk"] = "server.tts_chunk"
    request_id: str
    sequence: int
    audio_data: str  # base64-encoded audio
    is_final: bool = False
    timestamp: float = Field(default_factory=ts)


class ServerError(BaseModel):
    type: Literal["server.error"] = "server.error"
    request_id: str
    code: str
    message: str
    timestamp: float = Field(default_factory=ts)


class ServerDone(BaseModel):
    type: Literal["server.done"] = "server.done"
    request_id: str
    timestamp: float = Field(default_factory=ts)


class Pong(BaseModel):
    type: Literal["pong"] = "pong"
    timestamp: float = Field(default_factory=ts)


# ---------------------------------------------------------------------------
# Union types for parsing
# ---------------------------------------------------------------------------

SatelliteMessage = SatelliteHello | SatelliteAudioChunk | SatelliteEndOfSpeech | Ping
ServerMessage = ServerAck | ServerPartialTranscript | ServerIntent | ServerTTSChunk | ServerError | ServerDone | Pong

AnyMessage = SatelliteMessage | ServerMessage

_TYPE_MAP: dict[str, type[BaseModel]] = {
    "satellite.hello": SatelliteHello,
    "satellite.audio_chunk": SatelliteAudioChunk,
    "satellite.end_of_speech": SatelliteEndOfSpeech,
    "server.ack": ServerAck,
    "server.partial_transcript": ServerPartialTranscript,
    "server.intent": ServerIntent,
    "server.tts_chunk": ServerTTSChunk,
    "server.error": ServerError,
    "server.done": ServerDone,
    "ping": Ping,
    "pong": Pong,
}


def parse_message(raw: dict[str, Any]) -> AnyMessage:
    """Parse a raw dict into a typed protocol message."""
    msg_type = raw.get("type")
    if msg_type not in _TYPE_MAP:
        raise ValueError(f"Unknown message type: {msg_type}")
    return _TYPE_MAP[msg_type].model_validate(raw)
