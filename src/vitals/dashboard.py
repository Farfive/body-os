"""Terminal vitals dashboard for BodyOS.

Renders a real-time terminal UI showing all organ status,
system metrics, consciousness, and audit log.
"""

from __future__ import annotations

import os
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.organism import Organism

# Box drawing characters
H = "─"
V = "│"
TL = "┌"
TR = "┐"
BL = "└"
BR = "┘"
TJ = "┬"
BJ = "┴"
LJ = "├"
RJ = "┤"
CJ = "┼"

# Colors
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"
WHITE = "\033[37m"
BG_RED = "\033[41m"
BG_GREEN = "\033[42m"


def _bar(value: float, width: int = 20, fill: str = "█", empty: str = "░") -> str:
    filled = int(value * width)
    return fill * filled + empty * (width - filled)


def _status_color(status: str) -> str:
    return {
        "active": GREEN,
        "dormant": DIM,
        "stressed": YELLOW,
        "failing": RED,
        "dead": BG_RED + WHITE,
    }.get(status, RESET)


def _mood_color(mood: str) -> str:
    return {
        "calm": GREEN,
        "healthy": GREEN,
        "satisfied": CYAN,
        "alert": YELLOW,
        "stressed": YELLOW,
        "fight-or-flight": RED,
        "sleepy": MAGENTA,
    }.get(mood, RESET)


def _box(title: str, lines: list[str], width: int = 40) -> list[str]:
    inner = width - 2
    result = []
    label = f" {title} "
    pad = inner - len(label)
    result.append(f"{TL}{H}{label}{H * pad}{TR}")
    for line in lines:
        visible_len = len(line.replace(RESET, "").replace(BOLD, "").replace(DIM, "")
                          .replace(RED, "").replace(GREEN, "").replace(YELLOW, "")
                          .replace(BLUE, "").replace(MAGENTA, "").replace(CYAN, "")
                          .replace(WHITE, "").replace(BG_RED, "").replace(BG_GREEN, ""))
        padding = inner - visible_len
        if padding < 0:
            padding = 0
        result.append(f"{V}{line}{' ' * padding}{V}")
    result.append(f"{BL}{H * inner}{BR}")
    return result


def render(organism: Organism) -> str:
    """Render the full dashboard as a string."""
    v = organism.get_vitals()
    organs = v.get("organs", {})
    systems = v.get("systems", {})
    consciousness = v.get("consciousness", {})
    circ = systems.get("circulatory", {})
    lymph = systems.get("lymphatic", {})

    lines: list[str] = []

    # Header
    alive = v.get("alive", False)
    status_str = f"{BG_GREEN}{BOLD} ALIVE {RESET}" if alive else f"{BG_RED}{BOLD} DEAD {RESET}"
    lines.append("")
    lines.append(f"  {BOLD}{CYAN}╔══════════════════════════════════════════════════════════════╗{RESET}")
    lines.append(f"  {BOLD}{CYAN}║{RESET}  {BOLD}BodyOS{RESET} {DIM}v0.1{RESET}  {status_str}  {DIM}uptime {v.get('uptime_s', 0)}s{RESET}  {DIM}organism:{RESET} {v.get('organism', '?')}  {BOLD}{CYAN}║{RESET}")
    lines.append(f"  {BOLD}{CYAN}╚══════════════════════════════════════════════════════════════╝{RESET}")

    # Consciousness
    if consciousness:
        mood = consciousness.get("mood", "?")
        sentence = consciousness.get("sentence", "")
        energy = consciousness.get("energy", 0)
        mc = _mood_color(mood)
        lines.append("")
        lines.append(f"  {BOLD}🧠 CONSCIOUSNESS{RESET}")
        lines.append(f"  {mc}{BOLD}{sentence}{RESET}")
        lines.append(f"  Mood: {mc}{mood}{RESET}  Energy: {_bar(energy, 15)} {energy*100:.0f}%")
        feelings = consciousness.get("all_feelings", [])
        if feelings:
            lines.append(f"  Feelings: {DIM}{', '.join(feelings)}{RESET}")

    # Systems overview
    lines.append("")
    lines.append(f"  {BOLD}⚡ SYSTEMS{RESET}")
    lines.append(f"  {CYAN}Nervous{RESET}     queue: {systems.get('nervous', {}).get('queue_depth', 0)}")
    lines.append(f"  {RED}Circulatory{RESET} O₂: {_bar(circ.get('oxygen_level', 0), 10)} {circ.get('oxygen_level', 0)*100:.0f}%  "
                 f"pressure: {circ.get('pressure', 0):.3f}  "
                 f"stress: {circ.get('stress_level', 0):.2f}  "
                 f"turns: {circ.get('context_turns', 0)}")
    hormones_active = circ.get("active_hormones", [])
    if hormones_active:
        h_str = "  ".join(f"{YELLOW}{h}{RESET}" for h in hormones_active)
        lines.append(f"  {MAGENTA}Hormones{RESET}    {h_str}")
    lines.append(f"  {GREEN}Lymphatic{RESET}   drained: {lymph.get('total_drained', 0)}  "
                 f"queue: {lymph.get('queue_depth', 0)}  "
                 f"dead letters: {lymph.get('dead_letters', 0)}")

    # Organs table
    lines.append("")
    lines.append(f"  {BOLD}♥ ORGANS{RESET}")
    lines.append(f"  {DIM}{'Organ':<12} {'Status':<10} {'Signals':<9} {'Errors':<8} {'Details'}{RESET}")
    lines.append(f"  {DIM}{'─'*12} {'─'*10} {'─'*9} {'─'*8} {'─'*30}{RESET}")

    organ_icons = {
        "skeleton": "🦴",
        "brain": "🧠",
        "heart": "♥ ",
        "lungs": "🫁",
        "liver": "🫀",
        "kidneys": "🫘",
        "hormones": "🧪",
        "mouth": "💬",
    }

    for name, ov in organs.items():
        icon = organ_icons.get(name, "  ")
        status = ov.get("status", "?")
        sc = _status_color(status)
        signals = ov.get("signals_processed", 0)
        errors = ov.get("errors", 0)
        ec = RED if errors > 0 else DIM

        # Organ-specific details
        detail = ""
        if name == "heart":
            detail = f"beats: {ov.get('beat_count', 0)}  bpm: {ov.get('bpm', 0)}"
            lats = ov.get("organ_latencies", {})
            if lats:
                avg = sum(lats.values()) / len(lats)
                detail += f"  avg latency: {avg:.1f}ms"
        elif name == "lungs":
            breathing = "breathing" if ov.get("breathing") else f"{RED}HOLDING BREATH{RESET}"
            detail = f"{breathing}  {ov.get('inhales', 0)}↓ {ov.get('exhales', 0)}↑ {ov.get('rejected', 0)}✗"
        elif name == "liver":
            detail = f"toxins: {ov.get('toxins_filtered', 0)}  pii: {ov.get('pii_scrubbed', 0)}  blocked: {ov.get('blocked', 0)}"
        elif name == "kidneys":
            waste = ov.get("waste_level", 0)
            detail = f"waste: {_bar(waste, 10)} {waste*100:.0f}%  flushes: {ov.get('flushes', 0)}"
        elif name == "brain":
            detail = f"{ov.get('provider', '?')}:{ov.get('model', '?')}  thoughts: {ov.get('thoughts', 0)}"
        elif name == "hormones":
            mood_data = {k: v for k, v in ov.items() if k in ("mood", "hormones")}
            detail = f"mood: {ov.get('mood', '?')}  releases: {ov.get('releases', 0)}"
        elif name == "mouth":
            detail = f"spoken: {ov.get('messages_spoken', 0)}" + (f"  {RED}MUTED{RESET}" if ov.get("muted") else "")
        elif name == "skeleton":
            res = ov.get("resources", {})
            detail = f"PID: {res.get('pid', '?')}  RAM: {res.get('memory_mb', 0)}MB"

        lines.append(f"  {icon} {name:<10} {sc}{status:<10}{RESET} {signals:<9} {ec}{errors:<8}{RESET} {detail}")

    # Heart latencies
    heart = organs.get("heart", {})
    lats = heart.get("organ_latencies", {})
    if lats:
        lines.append("")
        lines.append(f"  {BOLD}📡 LATENCIES{RESET} {DIM}(ms){RESET}")
        for organ_name, lat_ms in sorted(lats.items(), key=lambda x: -x[1]):
            color = GREEN if lat_ms < 1.0 else YELLOW if lat_ms < 5.0 else RED
            lines.append(f"  {organ_name:<12} {color}{_bar(min(lat_ms / 10.0, 1.0), 15)}{RESET} {lat_ms:.1f}ms")

    # Footer
    lines.append("")
    lines.append(f"  {DIM}{'─'*62}{RESET}")
    lines.append(f"  {DIM}BodyOS — if AI is going to think, it should also feel{RESET}")
    lines.append("")

    return "\n".join(lines)


def clear_and_render(organism: Organism) -> None:
    """Clear terminal and render dashboard."""
    os.system("clear" if os.name != "nt" else "cls")
    print(render(organism))
