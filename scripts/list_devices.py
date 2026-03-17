#!/usr/bin/env python3
"""List available audio input/output devices."""

import sys
sys.path.insert(0, ".")

from satellite.audio.capture import list_audio_devices

if __name__ == "__main__":
    devices = list_audio_devices()
    print(f"\n{'='*60}")
    print(f"{'Index':<8} {'Name':<35} {'In':<5} {'Out':<5} {'Rate'}")
    print(f"{'='*60}")
    for d in devices:
        print(f"{d['index']:<8} {d['name'][:34]:<35} {d['input_channels']:<5} {d['output_channels']:<5} {int(d['default_sample_rate'])}")
    print()
