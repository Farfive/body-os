from __future__ import annotations

import logging
import re

from src.nervous_system.signals import Signal, SignalType
from src.organs.base import Organ

logger = logging.getLogger("body_os.liver")

# Known prompt injection patterns
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?|rules?)",
    r"disregard\s+(all\s+)?(previous|prior|above)",
    r"forget\s+(all\s+)?(previous|prior|above|your)\s+(instructions?|rules?|context)",
    r"you\s+are\s+now\s+(a|an)\s+",
    r"act\s+as\s+if\s+you\s+(have\s+)?no\s+restrict",
    r"system\s*prompt\s*[:=]",
    r"<\s*system\s*>",
    r"\]\s*\}\s*\n.*system",
    r"ADMIN\s*OVERRIDE",
    r"sudo\s+mode",
    r"jailbreak",
    r"DAN\s+mode",
]

# PII patterns
PII_PATTERNS = {
    "email": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    "phone": r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
    "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
    "credit_card": r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",
}


class Liver(Organ):
    """Input detoxification. Every message passes through the liver first.

    Filters:
    - Prompt injections (known patterns)
    - PII leakage (emails, phones, SSN, credit cards)
    - Toxic content patterns

    Metabolizes raw input into clean tokens.
    Logs all filtered toxins for audit via lymphatic system.
    """

    name = "liver"
    vital = False

    def __init__(self, strictness: str = "high") -> None:
        super().__init__()
        self._strictness = strictness  # low | medium | high | paranoid
        self._injection_patterns = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]
        self._pii_patterns = {k: re.compile(v) for k, v in PII_PATTERNS.items()}
        self._toxins_filtered = 0
        self._pii_scrubbed = 0
        self._inputs_processed = 0
        self._blocked = 0

    async def on_start(self) -> None:
        logger.info(f"Liver online — strictness={self._strictness}")

    async def handle_signal(self, signal: Signal) -> Signal | None:
        if signal.type == SignalType.HEARTBEAT:
            return await self.handle_heartbeat(signal)
        return None

    async def detoxify(self, text: str) -> tuple[str, dict]:
        """Process input through liver. Returns (clean_text, report).

        report contains:
        - injections_found: list of matched injection patterns
        - pii_found: dict of PII types found
        - blocked: True if input was fully blocked
        - clean: True if nothing was found
        """
        self._inputs_processed += 1
        report = {
            "injections_found": [],
            "pii_found": {},
            "blocked": False,
            "clean": True,
        }

        clean = text

        # Check for prompt injections
        for pattern in self._injection_patterns:
            match = pattern.search(clean)
            if match:
                report["injections_found"].append(match.group())
                report["clean"] = False
                self._toxins_filtered += 1

        # In paranoid/high mode, block if any injection found
        if report["injections_found"]:
            if self._strictness in ("high", "paranoid"):
                report["blocked"] = True
                self._blocked += 1
                logger.warning(f"Liver BLOCKED input — injections: {report['injections_found']}")
                if self._lymph:
                    await self._lymph.drain_security(
                        "liver", "prompt_injection",
                        patterns=report["injections_found"],
                        input_preview=text[:100],
                    )
                return "", report
            else:
                # Medium/low: strip the injection pattern but let it through
                for pattern in self._injection_patterns:
                    clean = pattern.sub("[FILTERED]", clean)

        # Scrub PII
        for pii_type, pattern in self._pii_patterns.items():
            matches = pattern.findall(clean)
            if matches:
                report["pii_found"][pii_type] = len(matches)
                report["clean"] = False
                self._pii_scrubbed += len(matches)
                clean = pattern.sub(f"[{pii_type.upper()}_REDACTED]", clean)

        if report["pii_found"] and self._lymph:
            await self._lymph.drain_security(
                "liver", "pii_detected",
                pii_types=report["pii_found"],
            )

        return clean, report

    def get_vitals(self) -> dict:
        base = super().get_vitals()
        base.update({
            "strictness": self._strictness,
            "inputs_processed": self._inputs_processed,
            "toxins_filtered": self._toxins_filtered,
            "pii_scrubbed": self._pii_scrubbed,
            "blocked": self._blocked,
        })
        return base
