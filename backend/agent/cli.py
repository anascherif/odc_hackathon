"""Ask the agent from a terminal.

    python -m backend.agent.cli "Why is Kasserine red?"
    python -m backend.agent.cli --record --demo        # run and record every demo prompt
"""
from __future__ import annotations

import sys

from .loop import ask

DEMO = [
    "Pourquoi Kasserine est rouge ?",
    "Why is Kasserine red?",
    "Compare Sfax and Sousse.",
    "Which sites should we fix first in Monastir?",
    "Export high-value customers at churn risk in Sfax.",
    "What exactly will churn be in January?",
    "How many silent sufferers do we have, and what are they worth?",
    "Which governorate has the highest share of customers below 65?",
    "Which delegation of Kasserine is worst?",
    "What is the network forecast for the next four weeks?",
    "Simulate adding capacity on the worst site in Kasserine.",
    "Simulate load rebalancing on site Z55_0055.",
    "Create a curative action for site Z55_0055.",
]


def show(q: str, r: dict) -> None:
    print("=" * 100, f"\nQ: {q}\nA: {r['answer']}\n")
    for t in r["trace"]:
        print(f"   tool {t['tool']}({t['args']}) ok={t['ok']} {t['ms']} ms {t.get('error') or ''}")
    if r.get("pending_action"):
        print("   PENDING APPROVAL:", r["pending_action"])
    if r.get("unsupported_numbers"):
        print("   UNSUPPORTED NUMBERS:", r["unsupported_numbers"])
    print(f"   provider={r.get('provider')} written_by={r.get('written_by')} recorded={r.get('recorded')} {r.get('seconds')}s {r.get('error') or ''}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    record = "--record" in sys.argv
    for q in ((DEMO if "--demo" in sys.argv else []) + args):
        show(q, ask(q, record=record))
