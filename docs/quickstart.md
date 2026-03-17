# Quickstart

Get voice satellite running in 15 minutes.

## Prerequisites

- Python 3.11+ on both server and satellite
- A Raspberry Pi (3B+ or newer) with a USB mic and speaker
- Home Assistant instance with a long-lived access token
- Network connectivity between Pi and server

## 1. Server Setup

```bash
# On your server
git clone https://github.com/youruser/voice-satellite.git
cd voice-satellite

# Install server dependencies
pip install -e ".[server]"

# Configure
cp .env.example .env
vim .env  # Add your HA_TOKEN

vim config/server.yaml  # Set your HA URL, model preferences
```

### Download Whisper model (first run does this automatically)

The `base.en` model (~150MB) downloads on first startup. For faster transcription on CPU, use `tiny.en`. For better accuracy with GPU, use `medium.en` or `large-v3`.

### Start the server

```bash
python run_server.py
```

The server starts:
- HTTP API on port 8080 (`/health`, `/metrics`, `/v1/audio/request`)
- WebSocket server on port 8786

## 2. Satellite Setup

```bash
# On your Raspberry Pi
git clone https://github.com/youruser/voice-satellite.git
cd voice-satellite

# Install satellite dependencies
sudo apt install portaudio19-dev python3-pyaudio
pip install -e ".[satellite]"

# Find your audio devices
python scripts/list_devices.py

# Configure
vim config/satellite.yaml
# Set: server_url, input_device, output_device, satellite_id, room
```

### Start the satellite

```bash
python run_satellite.py
```

## 3. Test

Say your wake word (default: "Hey Jarvis"), wait for the ack sound, then speak a command:

- "Turn on the living room light"
- "What's the temperature in the bedroom?"
- "Set the thermostat to 72 degrees"

## 4. Development Mode (Push-to-Talk)

No Pi? No wake word model? Use push-to-talk on your dev machine:

```yaml
# config/satellite.yaml
push_to_talk: true
```

Press Enter to start recording, speak, and wait for the response.

## Docker (Server)

```bash
cp .env.example .env
vim .env

docker compose up -d
# Server available at http://localhost:8080
# WebSocket at ws://localhost:8786
```

## Next Steps

- [Server Setup](server-setup.md) — detailed server configuration
- [Satellite Setup](satellite-setup.md) — Pi hardware and audio tuning
- [Home Assistant](home-assistant.md) — entity allowlists and safety
- [Wake Words](wakewords.md) — custom wake word models
