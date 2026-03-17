# 🎙️ Voice Satellite

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)

**An open-source voice satellite architecture for Home Assistant + AI assistants, using Raspberry Pi as the room audio bridge and a server for transcription, orchestration, and speech synthesis.**

Deploy voice control in every room without cloud dependencies. A Raspberry Pi handles wake word detection, audio capture, and playback. Your server does the heavy lifting — speech-to-text, intent routing, Home Assistant control, and text-to-speech. Everything connected over WebSocket.

```
┌─────────────────────────────────────────────────────────────────────┐
│                        YOUR NETWORK                                 │
│                                                                     │
│  ┌──────────────────┐    WebSocket     ┌──────────────────────────┐ │
│  │  🔊 Satellite     │◄──────────────►│  🧠 Server                │ │
│  │  (Raspberry Pi)   │    typed msgs   │  (Your Server/PC)        │ │
│  │                   │                 │                          │ │
│  │  • Wake word      │                 │  • faster-whisper (STT)  │ │
│  │  • Mic capture    │                 │  • Intent router         │ │
│  │  • VAD / silence  │                 │  • Piper TTS             │ │
│  │  • Speaker output │                 │  • HA adapter ──► 🏠 HA  │ │
│  │  • State machine  │                 │  • Piper agent ──► 🤖 OC  │ │
│  └──────────────────┘                 └──────────────────────────┘ │
│                                                                     │
│  ┌──────────────────┐                 ┌──────────────────────────┐ │
│  │  🔊 Satellite 2   │◄─────────────►│  🏠 Home Assistant        │ │
│  │  (Kitchen Pi)     │                │  REST API                │ │
│  └──────────────────┘                └──────────────────────────┘ │
│                                                                     │
│  ┌──────────────────┐                 ┌──────────────────────────┐ │
│  │  🔊 Satellite 3   │◄─────────────►│  🤖 OpenClaw (Piper Agent) │ │
│  │  (Bedroom Pi)     │                │  Agentic AI tasks        │ │
│  └──────────────────┘                └──────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

## ✨ Features

- **🎤 Wake word detection** — openWakeWord runs locally on the Pi, zero cloud latency
- **🗣️ Speech-to-text** — faster-whisper (CTranslate2 Whisper) on your server, CPU or GPU
- **🔊 Text-to-speech** — Piper TTS, fast open-source neural voices
- **🏠 Home Assistant** — direct REST API integration with entity allowlist and safety checks
- **🤖 Piper Agent** — dedicated OpenClaw AI agent with its own personality, tools, and memory
- **🏘️ Multi-room** — deploy satellites in every room, each with its own config
- **🔌 WebSocket transport** — typed protocol, auto-reconnect with exponential backoff
- **🎯 Intent routing** — fast path for home commands, agentic path for complex tasks
- **🛡️ Safety** — entity allowlists, confirmation for sensitive domains (locks, covers)
- **🐳 Docker ready** — docker-compose for the server, native install for Pi satellites
- **🔧 Push-to-talk** — development mode, no wake word needed
- **📱 Bluetooth** — headset support for development/testing

## 🚀 Quickstart

### 1. Clone & install

```bash
git clone https://github.com/youruser/voice-satellite.git
cd voice-satellite

# Server dependencies
pip install -e ".[server]"

# Satellite dependencies (on your Pi)
pip install -e ".[satellite]"
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your Home Assistant token

# Edit server config
vim config/server.yaml

# Edit satellite config (on each Pi)
vim config/satellite.yaml
```

### 3. Run

```bash
# Start the server
python run_server.py

# Start a satellite (on each Pi)
python run_satellite.py
```

### 4. Docker (server only)

```bash
cp .env.example .env
docker compose up -d
```

See [docs/quickstart.md](docs/quickstart.md) for the full walkthrough.

## 🤖 The Piper Agent

Voice Satellite uses a dedicated OpenClaw agent called **Piper** (`agentId: voice-satellite`) as its AI brain. Piper has:

- **Its own personality** defined in `SOUL.md`
- **Its own memory** — conversations and context persist across sessions
- **Its own tools** — can be extended with custom skills
- **Agent-to-agent communication** with your main OpenClaw assistant

When a voice command doesn't match a home-automation pattern, it's routed to Piper for intelligent processing. Configure the connection in `config/server.yaml`:

```yaml
openclaw:
  enabled: true
  endpoint: http://localhost:3000
  agent_id: voice-satellite  # The Piper agent
```

See [docs/architecture.md](docs/architecture.md) for the full pipeline.

## 📂 Project Structure

```
voice-satellite/
├── server/                  # Server-side code
│   ├── providers/           # STT & TTS provider interfaces
│   │   ├── stt_base.py      # Abstract STT interface
│   │   ├── stt_faster_whisper.py
│   │   ├── tts_base.py      # Abstract TTS interface
│   │   └── tts_piper.py
│   ├── adapters/            # External service adapters
│   │   ├── homeassistant.py # HA REST API adapter
│   │   └── openclaw.py      # Piper agent adapter
│   ├── routers/
│   │   └── intent_router.py # fast_home / openclaw / fallback_chat
│   ├── pipeline.py          # STT → Route → Execute → TTS
│   ├── session.py           # WebSocket session manager
│   └── app.py               # FastAPI application
├── satellite/               # Satellite (Pi) code
│   ├── audio/
│   │   ├── capture.py       # Mic input with VAD
│   │   └── playback.py      # Speaker output
│   ├── wakeword/
│   │   └── detector.py      # openWakeWord integration
│   ├── transport/
│   │   └── client.py        # WebSocket client with reconnect
│   └── state_machine.py     # IDLE → WAKE → CAPTURE → SEND → PLAY
├── shared/                  # Shared between server & satellite
│   ├── protocol.py          # Typed WebSocket message definitions
│   └── config.py            # Pydantic config models
├── config/                  # YAML configuration files
├── tests/                   # pytest test suite
├── scripts/                 # Dev utilities
├── docker/                  # Dockerfiles
├── docs/                    # Documentation
└── assets/                  # Audio assets (ack sound)
```

## 📖 Documentation

| Doc | Description |
|-----|-------------|
| [Architecture](docs/architecture.md) | System design, data flow, protocol spec |
| [Quickstart](docs/quickstart.md) | Get running in 15 minutes |
| [Server Setup](docs/server-setup.md) | Server installation & configuration |
| [Satellite Setup](docs/satellite-setup.md) | Raspberry Pi setup guide |
| [Home Assistant](docs/home-assistant.md) | HA integration & entity config |
| [Wake Words](docs/wakewords.md) | Wake word models & tuning |
| [Roadmap](docs/roadmap.md) | What's next |

## 🧪 Development

```bash
# Install dev dependencies
pip install -e ".[all]"

# Run tests
pytest

# Lint
ruff check .

# List audio devices
python scripts/list_devices.py

# Test STT
python scripts/test_stt.py recording.wav

# Test TTS
python scripts/test_tts.py "Hello from Voice Satellite"
```

## ⚡ Latency Targets

| Action | Target | How |
|--------|--------|-----|
| Wake acknowledgment | Instant (<100ms) | Local sound on Pi |
| Home commands | 1–2.5s | Direct HA REST calls, keyword routing |
| General/agentic | 2.5–5s | Piper agent processing |

## 📄 License

MIT — see [LICENSE](LICENSE).
