"""BodyOS with local Ollama brain + full body systems.

Demonstrates all four systems working together:
- Nervous system: fast signal routing between organs
- Circulatory system: shared context (bloodstream)
- Lymphatic system: background audit trail, failed signal retry
- Skeleton: infrastructure monitoring, auto-restart

Requires: Ollama running locally (ollama serve)
Run: python3 examples/ollama_body.py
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
from src.organs.skeleton import Skeleton

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)


async def main():
    body = Organism(name="ollama-agent")

    # Attach organs — skeleton holds everything, heart pumps blood, brain thinks, mouth speaks
    body.attach(Skeleton(monitor_interval_s=10.0))
    body.attach(Brain(
        provider="ollama",
        model="llama3.2:3b",
    ))
    body.attach(Heart(interval_ms=5000))
    body.attach(Mouth())

    await body.wake_up()

    # Ask something — flows through all systems
    print("\n--- Sending signal to brain ---")
    response = await body.process(
        "Explain what BodyOS is in one sentence. "
        "You ARE a BodyOS agent — your heart is beating, your blood is flowing, "
        "your skeleton holds you together."
    )
    print(f"\nResponse: {response}\n")

    # Full vitals — now includes all four systems
    vitals = body.get_vitals()
    print(f"Vitals:\n{json.dumps(vitals, indent=2)}\n")

    # Let heartbeat pump blood a couple times
    print("Listening to heartbeat + blood circulation for 6 seconds...")
    await asyncio.sleep(6)

    vitals = body.get_vitals()
    print(f"Vitals after heartbeat:\n{json.dumps(vitals, indent=2)}\n")

    # Check audit trail from lymphatic system
    audit = body.lymph.get_audit_log()
    print(f"Lymphatic audit log ({len(audit)} entries):")
    for entry in audit:
        print(f"  [{entry['source']}] {entry['payload'].get('event', '?')}")
    print()

    # Check bloodstream context
    ctx = body.blood.get_context()
    print(f"Bloodstream context:")
    print(f"  Conversation turns: {len(ctx.conversation_history)}")
    print(f"  Current task: {ctx.current_task}")
    print(f"  Stress level: {ctx.stress_level}")
    print()

    await body.sleep()
    print("Organism asleep.")


if __name__ == "__main__":
    asyncio.run(main())
