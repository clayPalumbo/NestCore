# Architecture

## Overview

Voice Satellite follows a **satellite-server** architecture. Satellites are lightweight audio I/O devices (Raspberry Pi) deployed in each room. The server handles all compute-intensive work: speech recognition, intent routing, service calls, and speech synthesis.

## Data Flow

```
User speaks "Turn on the kitchen light"
        │
        ▼
┌─────────────────────┐
│ Satellite (Pi)       │
│                      │
│ 1. Wake word detect  │  ← openWakeWord, runs locally
│ 2. Play ack sound    │  ← instant feedback
│ 3. Capture audio     │  ← VAD-based end-of-speech
│ 4. Send via WebSocket│
└─────────┬───────────┘
          │ satellite.audio_chunk (base64 PCM)
          │ satellite.end_of_speech
          ▼
┌─────────────────────┐
│ Server               │
│                      │
│ 5. STT (whisper)     │  ← "Turn on the kitchen light"
│ 6. Route intent      │  ← FAST_HOME (keyword match)
│ 7. Extract entities  │  ← domain=light, action=turn_on, target=kitchen
│ 8. HA service call   │  ← POST /api/services/light/turn_on
│ 9. TTS response      │  ← "Done. turn_on light.kitchen."
│10. Send audio back   │
└─────────┬───────────┘
          │ server.tts_chunk (base64 WAV)
          │ server.done
          ▼
┌─────────────────────┐
│ Satellite (Pi)       │
│                      │
│11. Play response     │  ← Speaker output
│12. Return to IDLE    │
└─────────────────────┘
```

## Intent Routing

The router classifies transcripts into three paths:

| Path | Trigger | Handler | Latency |
|------|---------|---------|---------|
| `fast_home` | Home-automation keywords | Home Assistant REST API | 1–2.5s |
| `openclaw` | Agentic keywords (remind, search, draft) | Piper agent via OpenClaw | 2.5–5s |
| `fallback_chat` | Everything else | Piper agent (conversational) | 2.5–5s |

## The Piper Agent

Non-home-automation requests route to **Piper** (`agentId: voice-satellite`), a dedicated OpenClaw agent. Piper has:

- Its own workspace at `~/.openclaw/workspace-voice-satellite/`
- Persistent memory across voice sessions
- Custom personality via `SOUL.md`
- Agent-to-agent messaging with the main OpenClaw assistant
- Extensible tools and skills

The server sends transcripts to Piper via OpenClaw's `POST /v1/sessions/send` API:

```json
{
  "agentId": "voice-satellite",
  "message": "What's the weather like tomorrow?",
  "context": {
    "channel": "voice",
    "satellite_id": "satellite-livingroom",
    "room": "living-room"
  }
}
```

Piper responds with text that gets synthesized to speech and played back.

## WebSocket Protocol

All messages are JSON with a `type` field. See `shared/protocol.py` for the full typed schema.

### Satellite → Server

| Type | Fields | Description |
|------|--------|-------------|
| `satellite.hello` | satellite_id, room, capabilities | Connection handshake |
| `satellite.audio_chunk` | request_id, sequence, audio_data | Base64 PCM audio |
| `satellite.end_of_speech` | request_id | VAD detected silence |
| `ping` | timestamp | Keepalive |

### Server → Satellite

| Type | Fields | Description |
|------|--------|-------------|
| `server.ack` | request_id | Request received |
| `server.partial_transcript` | request_id, text | STT result |
| `server.intent` | request_id, intent_type, entities | Routing decision |
| `server.tts_chunk` | request_id, sequence, audio_data, is_final | Response audio |
| `server.error` | request_id, code, message | Error |
| `server.done` | request_id | Request complete |
| `pong` | timestamp | Keepalive reply |

## Satellite State Machine

```
IDLE_LISTENING ──► WAKE_DETECTED ──► ACK_PLAYING ──► CAPTURING
      ▲                                                    │
      │                                                    ▼
PLAYING_RESPONSE ◄── WAITING ◄───────────────────── SENDING
```

## Provider Interfaces

All providers implement abstract base classes for swappability:

- **STTProvider** — `transcribe(audio_bytes) → TranscriptionResult`
- **TTSProvider** — `synthesize(text) → TTSResult`
- **OpenClawAdapterBase** — `process(request) → OpenClawResponse`

Add new providers by implementing the interface and updating config.
