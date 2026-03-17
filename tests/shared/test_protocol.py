"""Tests for shared protocol message parsing."""

import pytest

from shared.protocol import (
    Ping,
    Pong,
    SatelliteAudioChunk,
    SatelliteEndOfSpeech,
    SatelliteHello,
    ServerAck,
    ServerDone,
    ServerError,
    ServerTTSChunk,
    parse_message,
)


def test_satellite_hello_roundtrip():
    msg = SatelliteHello(satellite_id="sat-1", room="kitchen", capabilities=["audio"])
    data = msg.model_dump()
    parsed = parse_message(data)
    assert isinstance(parsed, SatelliteHello)
    assert parsed.satellite_id == "sat-1"
    assert parsed.room == "kitchen"
    assert parsed.capabilities == ["audio"]


def test_audio_chunk_roundtrip():
    msg = SatelliteAudioChunk(request_id="abc123", sequence=0, audio_data="AQID")
    data = msg.model_dump()
    parsed = parse_message(data)
    assert isinstance(parsed, SatelliteAudioChunk)
    assert parsed.request_id == "abc123"
    assert parsed.sequence == 0


def test_end_of_speech():
    msg = SatelliteEndOfSpeech(request_id="abc123")
    parsed = parse_message(msg.model_dump())
    assert isinstance(parsed, SatelliteEndOfSpeech)


def test_server_ack():
    parsed = parse_message({"type": "server.ack", "request_id": "r1"})
    assert isinstance(parsed, ServerAck)
    assert parsed.request_id == "r1"


def test_server_tts_chunk():
    parsed = parse_message({
        "type": "server.tts_chunk",
        "request_id": "r1",
        "sequence": 0,
        "audio_data": "AQID",
        "is_final": True,
    })
    assert isinstance(parsed, ServerTTSChunk)
    assert parsed.is_final is True


def test_server_error():
    parsed = parse_message({
        "type": "server.error",
        "request_id": "r1",
        "code": "NO_AUDIO",
        "message": "No audio received",
    })
    assert isinstance(parsed, ServerError)
    assert parsed.code == "NO_AUDIO"


def test_server_done():
    parsed = parse_message({"type": "server.done", "request_id": "r1"})
    assert isinstance(parsed, ServerDone)


def test_ping_pong():
    ping = parse_message({"type": "ping"})
    assert isinstance(ping, Ping)
    pong = parse_message({"type": "pong"})
    assert isinstance(pong, Pong)


def test_unknown_type_raises():
    with pytest.raises(ValueError, match="Unknown message type"):
        parse_message({"type": "invalid.type"})


def test_missing_type_raises():
    with pytest.raises(ValueError):
        parse_message({"no_type": True})
