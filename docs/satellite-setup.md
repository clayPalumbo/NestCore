# Satellite Setup (Raspberry Pi)

## Hardware

### Recommended
- Raspberry Pi 4 (2GB+) or Pi 5
- USB microphone (ReSpeaker, PlayStation Eye, or any USB mic)
- Speaker via 3.5mm jack, USB, or Bluetooth

### Minimum
- Raspberry Pi 3B+
- Any USB audio input
- Any audio output

## OS Setup

```bash
# Start with Raspberry Pi OS Lite (64-bit)
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-pip python3-venv portaudio19-dev libasound2-dev git
```

## Installation

```bash
git clone https://github.com/youruser/voice-satellite.git
cd voice-satellite
python3 -m venv venv
source venv/bin/activate
pip install -e ".[satellite]"
```

## Audio Device Configuration

```bash
# List devices
python scripts/list_devices.py

# Test recording (5 seconds)
arecord -d 5 -f S16_LE -r 16000 -c 1 test.wav

# Test playback
aplay test.wav
```

Set device indices in `config/satellite.yaml`:

```yaml
audio:
  input_device: 1       # From list_devices.py
  output_device: 0      # Or use device name: "USB Audio"
  sample_rate: 16000
  vad_aggressiveness: 2  # 0=least, 3=most aggressive silence detection
  silence_threshold_ms: 800
```

## Bluetooth Headset (Dev Mode)

```bash
# Pair Bluetooth device
bluetoothctl
> scan on
> pair XX:XX:XX:XX:XX:XX
> connect XX:XX:XX:XX:XX:XX
> trust XX:XX:XX:XX:XX:XX

# Find Bluetooth device index
python scripts/list_devices.py
```

## Configuration

### `config/satellite.yaml`

```yaml
satellite_id: satellite-bedroom    # Unique per satellite
room: bedroom                      # Room name for context

audio:
  input_device: 1
  output_device: 0
  vad_aggressiveness: 2
  silence_threshold_ms: 800
  max_speech_seconds: 30.0

wake_word:
  model_name: hey_jarvis
  sensitivity: 0.5
  cooldown_seconds: 2.0

transport:
  server_url: ws://192.168.1.100:8786/v1/stream
  reconnect_min_delay: 1.0
  reconnect_max_delay: 60.0

push_to_talk: false
```

## Running as a Service

```bash
sudo tee /etc/systemd/system/voice-satellite.service << 'EOF'
[Unit]
Description=Voice Satellite
After=network-online.target sound.target
Wants=network-online.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/voice-satellite
Environment=PATH=/home/pi/voice-satellite/venv/bin:/usr/bin
ExecStart=/home/pi/voice-satellite/venv/bin/python run_satellite.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl enable voice-satellite
sudo systemctl start voice-satellite
sudo journalctl -u voice-satellite -f
```

## Troubleshooting

| Issue | Fix |
|-------|-----|
| No audio input | Check `input_device` index, test with `arecord` |
| Wake word not detecting | Lower `sensitivity` (e.g., 0.3), check mic gain |
| Connection drops | Check WiFi signal, server URL, firewall |
| High CPU on Pi | Ensure `openwakeword` uses ONNX, not TFLite |
| Choppy playback | Increase `chunk_size`, check speaker connection |
