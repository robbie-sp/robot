import asyncio

from core.config import load_config
from core.wiring import build_core, run_core


def main() -> None:
    """Load the configuration, build Core and run it."""
    core = build_core(load_config())
    asyncio.run(run_core(core))


if __name__ == "__main__":
    main()
