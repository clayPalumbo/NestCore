# Roadmap

## ✅ v0.1 — Foundation (Current)

- [x] WebSocket protocol with typed messages
- [x] Satellite state machine with wake word detection
- [x] faster-whisper STT provider
- [x] Piper TTS provider
- [x] Intent router (fast_home / openclaw / fallback_chat)
- [x] Home Assistant REST adapter with safety checks
- [x] OpenClaw/Piper agent adapter
- [x] Auto-reconnect with exponential backoff
- [x] Push-to-talk development mode
- [x] Docker support for server
- [x] Basic test suite

## 🔜 v0.2 — Polish

- [ ] Streaming STT (partial transcripts during speech)
- [ ] Streaming TTS (start playback before full synthesis)
- [ ] Audio ducking (lower music volume during interaction)
- [ ] LED ring support (NeoPixel/ReSpeaker) for visual feedback
- [ ] Confirmation flow for sensitive HA commands
- [ ] Per-room entity defaults (e.g., "the light" in kitchen = kitchen light)
- [ ] Sound effects library (different ack sounds, errors)
- [ ] Prometheus metrics endpoint

## 🔮 v0.3 — Intelligence

- [ ] Conversation context (multi-turn dialogues via Piper memory)
- [ ] Speaker identification (who is talking?)
- [ ] Noise suppression preprocessing
- [ ] Custom intent training (beyond keyword matching)
- [ ] Piper agent tool extensions (calendar, weather, timers)
- [ ] Multi-language support
- [ ] Whisper word timestamps for barge-in detection

## 🌟 Future

- [ ] ESP32-S3 satellite (lower cost than Pi)
- [ ] Local LLM fallback (when OpenClaw is unavailable)
- [ ] Music/media voice control integration
- [ ] Intercom between satellites
- [ ] Wake word training UI
- [ ] Mobile app satellite (phone as mic/speaker)
- [ ] Home Assistant add-on packaging
