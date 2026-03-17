# Wake Words

## openWakeWord

Voice Satellite uses [openWakeWord](https://github.com/dscripka/openWakeWord) for local wake word detection on the satellite.

### Built-in Models

| Model | Wake Phrase |
|-------|------------|
| `hey_jarvis` | "Hey Jarvis" |
| `alexa` | "Alexa" |
| `hey_mycroft` | "Hey Mycroft" |
| `ok_nabu` | "OK Nabu" |

### Configuration

```yaml
# config/satellite.yaml
wake_word:
  engine: openwakeword
  model_name: hey_jarvis
  sensitivity: 0.5          # 0.0–1.0, lower = more sensitive
  cooldown_seconds: 2.0     # Prevent rapid re-triggers
```

### Tuning Sensitivity

- **Too many false activations**: Increase sensitivity (e.g., 0.7)
- **Not detecting**: Decrease sensitivity (e.g., 0.3)
- **Noisy environment**: Increase `vad_aggressiveness` in audio config

### Custom Wake Words

openWakeWord supports training custom models. See the [openWakeWord training guide](https://github.com/dscripka/openWakeWord#training-new-models).

Place custom `.onnx` model files where openWakeWord can find them, then reference by name:

```yaml
wake_word:
  model_name: my_custom_wakeword
```

## Push-to-Talk Fallback

For development or when wake word detection isn't needed:

```yaml
push_to_talk: true
```

Press Enter in the terminal to start recording. Useful for testing without a wake word model installed.
