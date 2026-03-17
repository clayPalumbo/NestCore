"""Tests for configuration loading."""

import tempfile
from pathlib import Path

import yaml

from shared.config import ServerConfig, SatelliteConfig, load_server_config, load_satellite_config


def test_server_config_defaults():
    cfg = ServerConfig()
    assert cfg.stt.provider == "faster_whisper"
    assert cfg.tts.provider == "piper"
    assert cfg.transport.port == 8786


def test_satellite_config_defaults():
    cfg = SatelliteConfig()
    assert cfg.satellite_id == "satellite-01"
    assert cfg.audio.sample_rate == 16000
    assert cfg.wake_word.engine == "openwakeword"


def test_load_server_config_from_yaml():
    data = {"stt": {"model_size": "tiny.en"}, "log_level": "DEBUG"}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(data, f)
        f.flush()
        cfg = load_server_config(f.name)
    assert cfg.stt.model_size == "tiny.en"
    assert cfg.log_level == "DEBUG"


def test_load_satellite_config_from_yaml():
    data = {"satellite_id": "test-sat", "room": "office"}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(data, f)
        f.flush()
        cfg = load_satellite_config(f.name)
    assert cfg.satellite_id == "test-sat"
    assert cfg.room == "office"


def test_load_config_missing_file():
    cfg = load_server_config("/nonexistent/path.yaml")
    assert cfg.stt.provider == "faster_whisper"  # defaults
