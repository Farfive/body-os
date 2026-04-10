"""Minimal BodyOS example — brain + heart + mouth.

Run: python -m examples.minimal_body
"""

import asyncio
import logging
import sys
import os

# Add project root to path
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
    # Build a minimal organism — echo mode (no API key needed)
    body = Organism(name="minimal-agent")

    body.attach(Brain(provider="echo"))
    body.attach(Heart(interval_ms=5000))
    body.attach(Mouth())

    # Boot
    await body.wake_up()

    # Process a request
    response = await body.process("What is the capital of France?")
    print(f"\nResponse: {response}\n")

    # Check vitals
    import json
    vitals = body.get_vitals()
    print(f"Vitals:\n{json.dumps(vitals, indent=2)}\n")

    # Let the heart beat a couple times
    print("Listening to heartbeat for 6 seconds...")
    await asyncio.sleep(6)

    # Check vitals again — should show heartbeat count
    vitals = body.get_vitals()
    print(f"Vitals after heartbeat:\n{json.dumps(vitals, indent=2)}\n")

    # Shutdown
    await body.sleep()
    print("Organism asleep. Goodbye.")


if __name__ == "__main__":
    asyncio.run(main())
