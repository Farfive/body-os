"""BodyOS with real Anthropic brain.

Requires: ANTHROPIC_API_KEY environment variable
Run: python -m examples.anthropic_body
"""

import asyncio
import json
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.organism import Organism
from src.cortex.brain import Brain
from src.organs.heart import Heart
from src.organs.mouth import Mouth

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)


async def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set ANTHROPIC_API_KEY to use this example.")
        print("For testing without an API key, run: python examples/minimal_body.py")
        return

    body = Organism(name="anthropic-agent")

    body.attach(Brain(provider="anthropic", model="claude-sonnet-4-20250514"))
    body.attach(Heart(interval_ms=5000))
    body.attach(Mouth())

    await body.wake_up()

    response = await body.process("Explain BodyOS in one sentence — you ARE a BodyOS agent.")
    print(f"\nResponse: {response}\n")

    print(f"Vitals:\n{json.dumps(body.get_vitals(), indent=2)}\n")

    await body.sleep()


if __name__ == "__main__":
    asyncio.run(main())
