#!/usr/bin/env python3
"""Start a voice satellite client."""

import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from shared.config import load_satellite_config
from satellite.state_machine import SatelliteStateMachine


async def main():
    config_path = sys.argv[1] if len(sys.argv) > 1 else "config/satellite.yaml"
    config = load_satellite_config(config_path)

    logging.basicConfig(
        level=getattr(logging, config.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    sm = SatelliteStateMachine(config)
    await sm.startup()
    try:
        await sm.run()
    except KeyboardInterrupt:
        pass
    finally:
        await sm.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
