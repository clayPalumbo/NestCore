# Server Setup

## Requirements

- Python 3.11+
- 2GB+ RAM (4GB+ recommended for larger Whisper models)
- CUDA GPU optional but recommended for `medium.en` / `large-v3` models

## Installation

```bash
pip install -e ".[server]"
```

## Configuration

### `config/server.yaml`

#### STT (Speech-to-Text)

```yaml
stt:
  provider: faster_whisper
  model_size: base.en      # Options: tiny.en, base.en, small.en, medium.en, large-v3
  device: cpu              # cpu or cuda
  compute_type: int8       # int8 (CPU), float16 (GPU), float32
  language: en
  beam_size: 5
```

| Model | Size | Speed (CPU) | Accuracy |
|-------|------|-------------|----------|
| tiny.en | 75MB | Very fast | Good for simple commands |
| base.en | 150MB | Fast | Good balance |
| small.en | 500MB | Medium | Better accuracy |
| medium.en | 1.5GB | Slow (use GPU) | High accuracy |
| large-v3 | 3GB | GPU only | Best accuracy |

#### TTS (Text-to-Speech)

```yaml
tts:
  provider: piper
  model: en_US-lessac-medium    # Piper voice model
  output_sample_rate: 22050
  piper_data_dir: ./piper_data
```

Install Piper: `pip install piper-tts` or download the binary from [piper releases](https://github.com/rhasspy/piper/releases).

Download voice models from [Piper voices](https://rhasspy.github.io/piper-samples/).

#### OpenClaw / Piper Agent

```yaml
openclaw:
  enabled: true
  endpoint: http://localhost:3000
  agent_id: voice-satellite     # Routes to the Piper agent
  timeout: 30.0
```

Set `OPENCLAW_API_KEY` in `.env`. The Piper agent (agentId: `voice-satellite`) handles all non-home-automation requests with its own personality and memory.

#### Transport

```yaml
transport:
  host: "0.0.0.0"
  port: 8786
  ping_interval: 30.0
  ping_timeout: 10.0
  max_connections: 50
```

### Environment Variables (`.env`)

```bash
HA_TOKEN=your_home_assistant_long_lived_access_token
OPENCLAW_API_KEY=your_openclaw_api_key
```

## HTTP API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/metrics` | GET | Connection and request metrics |
| `/v1/audio/request` | POST | Send base64 audio, get response |
| `/v1/audio/upload` | POST | Upload WAV file for processing |

## Running

```bash
# Direct
python run_server.py

# Docker
docker compose up -d server

# With custom config
VOICE_CONFIG=config/server-prod.yaml python run_server.py
```
