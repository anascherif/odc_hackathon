"""Model cards: one JSON per model, shown as-is on the Trust screen."""
from __future__ import annotations

import json
import time

from pipeline.common import paths


def write_card(name: str, card: dict) -> None:
    out = paths.MODELS / "cards"
    out.mkdir(parents=True, exist_ok=True)
    card = {"model": name, "written_at": time.strftime("%Y-%m-%d %H:%M:%S"), **card}
    (out / f"{name}.json").write_text(json.dumps(card, indent=2, default=str))
    print(f"card: {out / (name + '.json')}")
