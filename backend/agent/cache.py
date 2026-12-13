"""Recorded answers for the demo prompts, replayed when no LLM can be reached."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

DIR = Path(__file__).parent / "recorded"


def key(question: str) -> str:
    s = unicodedata.normalize("NFKD", question).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:80]


def save(question: str, response: dict) -> None:
    DIR.mkdir(exist_ok=True)
    import time
    # recorded answers carry figures: they are re-recorded after every rebuild of the tables (see `cli --demo --record`)
    (DIR / f"{key(question)}.json").write_text(json.dumps({"question": question, "recorded_at": time.strftime("%Y-%m-%d %H:%M"), **response}, indent=2, default=str))


def load(question: str) -> dict | None:
    f = DIR / f"{key(question)}.json"
    if not f.exists():
        return None
    out = json.loads(f.read_text())
    out["recorded"] = True
    return out
