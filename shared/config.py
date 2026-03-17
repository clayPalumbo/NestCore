"""Configuration models loaded from YAML + environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Server configuration
# ---------------------------------------------------------------------------

class STTConfig(BaseModel):
    provider: str = "faster_whisper"
    model_size: str = "base.en"
    device: str = "cpu"  # cpu | cuda
    compute_type: str = "int8"
    language: str = "en"
    beam_size: int = 5


class TTSConfig(BaseModel):
    provider: str = "piper"
    model: str = "en_US-lessac-medium"
    speaker_id: int | None = None
    output_sample_rate: int = 22050
    piper_data_dir: str = "./piper_data"


class HAConfig(BaseModel):
    url: str = "http://homeassistant.local:8123"
    token: str = ""  # loaded from env HA_TOKEN
    entity_allowlist: list[str] = Field(default_factory=list)
    sensitive_domains: list[str] = Field(
        default_factory=lambda: ["lock", "cover", "alarm_control_panel"]
    )
    request_timeout: float = 10.0


class OpenClawConfig(BaseModel):
    enabled: bool = False
    endpoint: str = "http://localhost:3000"
    api_key: str = ""  # loaded from env OPENCLAW_API_KEY
    agent_id: str = "voice-satellite"  # OpenClaw agent id — routes to the Piper agent
    timeout: float = 30.0


class RouterConfig(BaseModel):
    home_keywords: list[str] = Field(
        default_factory=lambda: [
            "turn on", "turn off", "switch on", "switch off",
            "set", "dim", "brighten", "open", "close", "lock", "unlock",
            "start", "stop", "pause", "resume", "play", "temperature",
            "thermostat", "fan", "light", "lamp", "garage", "door",
            "vacuum", "clean", "what is the", "is the", "are the",
        ]
    )
    openclaw_keywords: list[str] = Field(
        default_factory=lambda: [
            "remind me", "schedule", "create", "search", "find",
            "email", "message", "send", "look up", "research",
            "help me", "write", "draft", "plan", "analyze",
        ]
    )


class TransportServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8786
    ping_interval: float = 30.0
    ping_timeout: float = 10.0
    max_connections: int = 50


class ServerConfig(BaseModel):
    stt: STTConfig = Field(default_factory=STTConfig)
    tts: TTSConfig = Field(default_factory=TTSConfig)
    homeassistant: HAConfig = Field(default_factory=HAConfig)
    openclaw: OpenClawConfig = Field(default_factory=OpenClawConfig)
    router: RouterConfig = Field(default_factory=RouterConfig)
    transport: TransportServerConfig = Field(default_factory=TransportServerConfig)
    log_level: str = "INFO"


# ---------------------------------------------------------------------------
# Satellite configuration
# ---------------------------------------------------------------------------

class AudioConfig(BaseModel):
    input_device: int | str | None = None  # None = system default
    output_device: int | str | None = None
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024
    vad_aggressiveness: int = 2  # 0-3 for webrtcvad
    silence_threshold_ms: int = 800
    max_speech_seconds: float = 30.0


class WakeWordConfig(BaseModel):
    engine: str = "openwakeword"
    model_name: str = "hey_jarvis"
    sensitivity: float = 0.5
    cooldown_seconds: float = 2.0


class TransportClientConfig(BaseModel):
    server_url: str = "ws://localhost:8786/v1/stream"
    reconnect_min_delay: float = 1.0
    reconnect_max_delay: float = 60.0
    reconnect_multiplier: float = 2.0
    ping_interval: float = 25.0


class SatelliteConfig(BaseModel):
    satellite_id: str = "satellite-01"
    room: str = "living-room"
    audio: AudioConfig = Field(default_factory=AudioConfig)
    wake_word: WakeWordConfig = Field(default_factory=WakeWordConfig)
    transport: TransportClientConfig = Field(default_factory=TransportClientConfig)
    push_to_talk: bool = False
    ack_sound_path: str = "assets/ack.wav"
    log_level: str = "INFO"


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------

def _deep_merge(base: dict, overlay: dict) -> dict:
    """Recursively merge overlay into base."""
    merged = base.copy()
    for k, v in overlay.items():
        if k in merged and isinstance(merged[k], dict) and isinstance(v, dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def load_server_config(path: str | Path = "config/server.yaml") -> ServerConfig:
    """Load server config from YAML, overlaying env vars for secrets."""
    data: dict[str, Any] = {}
    p = Path(path)
    if p.exists():
        with open(p) as f:
            data = yaml.safe_load(f) or {}

    cfg = ServerConfig.model_validate(data)

    # Overlay secrets from environment
    if token := os.getenv("HA_TOKEN"):
        cfg.homeassistant.token = token
    if key := os.getenv("OPENCLAW_API_KEY"):
        cfg.openclaw.api_key = key

    return cfg


def load_satellite_config(path: str | Path = "config/satellite.yaml") -> SatelliteConfig:
    """Load satellite config from YAML."""
    data: dict[str, Any] = {}
    p = Path(path)
    if p.exists():
        with open(p) as f:
            data = yaml.safe_load(f) or {}

    return SatelliteConfig.model_validate(data)
