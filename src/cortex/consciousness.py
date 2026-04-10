from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.organism import Organism

logger = logging.getLogger("body_os.consciousness")


class Consciousness:
    """Self-awareness module. Reads vitals from all organs and
    generates a human-readable "feeling" — the organism's internal state.

    Not logic. Feeling.

    "I'm tired" = high latency across organs
    "I'm stressed" = cortisol active, high error rate
    "I'm sick" = immune fighting attack, adrenaline high
    "I'm overwhelmed" = lungs rate limiting, context near max
    "I'm healthy" = all organs green, low stress

    Brain receives this as context so it can communicate its state
    to the user: "Give me a moment, I'm under heavy load right now."
    """

    def __init__(self, organism: Organism) -> None:
        self._organism = organism

    def feel(self) -> dict:
        """Generate current feeling from organ vitals."""
        vitals = self._organism.get_vitals(include_consciousness=False)
        organs = vitals.get("organs", {})
        systems = vitals.get("systems", {})

        feelings: list[str] = []
        details: dict[str, str] = {}
        energy = 1.0  # 0.0 = exhausted, 1.0 = full energy

        # Check circulatory system
        circ = systems.get("circulatory", {})
        stress = circ.get("stress_level", 0.0)
        oxygen = circ.get("oxygen_level", 1.0)
        hormones = circ.get("active_hormones", [])

        if stress > 0.7:
            feelings.append("very stressed")
            energy -= 0.3
        elif stress > 0.3:
            feelings.append("tense")
            energy -= 0.15

        if oxygen < 0.3:
            feelings.append("suffocating")
            details["lungs"] = "rate limited, low oxygen"
            energy -= 0.3
        elif oxygen < 0.6:
            feelings.append("short of breath")
            energy -= 0.15

        # Check hormonal state
        if "adrenaline" in hormones:
            feelings.append("alert")
            details["threat"] = "adrenaline active, possible attack"
        if "cortisol" in hormones:
            feelings.append("fatigued")
            energy -= 0.2
        if "dopamine" in hormones:
            feelings.append("satisfied")
            energy += 0.1

        # Check lymphatic system for dead letters (unresolved failures)
        lymph = systems.get("lymphatic", {})
        dead = lymph.get("dead_letters", 0)
        if dead > 5:
            feelings.append("sick")
            details["lymphatic"] = f"{dead} unresolved failures"
            energy -= 0.2

        # Check individual organs
        errors_total = 0
        failing_organs = []
        for name, ov in organs.items():
            errors_total += ov.get("errors", 0)
            if ov.get("status") == "failing":
                failing_organs.append(name)

        if failing_organs:
            feelings.append("in pain")
            details["failing"] = ", ".join(failing_organs)
            energy -= 0.3

        if errors_total > 10:
            feelings.append("unwell")
            energy -= 0.1

        # Check heart for organ latency
        heart = organs.get("heart", {})
        latencies = heart.get("organ_latencies", {})
        if latencies:
            avg_latency = sum(latencies.values()) / len(latencies)
            if avg_latency > 5.0:
                feelings.append("sluggish")
                details["latency"] = f"avg {avg_latency:.0f}ms"
                energy -= 0.2
            elif avg_latency > 2.0:
                feelings.append("slow")
                energy -= 0.1

        # Check kidneys waste level
        kidneys = organs.get("kidneys", {})
        waste = kidneys.get("waste_level", 0.0)
        if waste > 0.8:
            feelings.append("foggy")
            details["context"] = "memory nearly full"
            energy -= 0.2

        # Check lungs
        lungs = organs.get("lungs", {})
        if lungs.get("breathing") is False:
            feelings.append("holding breath")
            details["circuit_breaker"] = "active"

        # Synthesize
        energy = max(0.0, min(1.0, energy))

        if not feelings:
            feelings.append("healthy")

        # Primary feeling = most impactful one
        primary = feelings[0] if feelings else "neutral"

        # Generate human sentence
        sentence = self._compose(primary, feelings, energy)

        return {
            "feeling": primary,
            "all_feelings": feelings,
            "energy": round(energy, 2),
            "details": details,
            "sentence": sentence,
        }

    def _compose(self, primary: str, feelings: list[str], energy: float) -> str:
        """Compose a human-readable sentence about how the organism feels."""
        if primary == "healthy" and energy > 0.8:
            return "I'm feeling good — all systems nominal."

        if energy < 0.2:
            return f"I'm exhausted. {', '.join(feelings)}. I need rest."

        if "alert" in feelings and "very stressed" in feelings:
            return "I'm under attack and highly stressed. All resources on defense."

        if "alert" in feelings:
            return "I'm on high alert — threat detected. Processing carefully."

        if "suffocating" in feelings:
            return "I'm overwhelmed — too many requests. Need a moment to breathe."

        if "foggy" in feelings:
            return "My memory is getting full — I might be forgetting things."

        if "in pain" in feelings:
            return "Something is wrong — some of my systems are failing."

        if "satisfied" in feelings:
            return "That went well. Feeling good about it."

        parts = ", ".join(feelings[:3])
        return f"I'm feeling {parts}. Energy at {energy*100:.0f}%."

    def get_self_prompt(self) -> str:
        """Generate a system prompt addition that gives the brain self-awareness."""
        state = self.feel()
        return (
            f"[INTERNAL STATE] {state['sentence']} "
            f"Feelings: {', '.join(state['all_feelings'])}. "
            f"Energy: {state['energy']*100:.0f}%."
        )
