"""No number without a tool result.

Every number in the answer must appear in what the tools returned (as written, rounded, or as a
percentage of a returned share). Numbers that are part of the fixed rules (weights, thresholds,
the grid) are allowed. Anything else is reported and the answer is sent back for a rewrite.
"""
from __future__ import annotations

import json
import re

ALLOWED = {0, 0.2, 0.4, 0.5, 1, 2, 3, 4, 5, 7, 10, 12, 20, 35, 50, 65, 80, 90, 100, 2026}
NUM = re.compile(r"(?<![A-Za-z_\-])-?\d[\d,  ]*(?:\.\d+)?")


def _to_float(s: str) -> float | None:
    s = s.replace(",", "").replace(" ", "").replace(" ", "")
    try:
        return float(s)
    except ValueError:
        return None


def numbers_in_results(results: list[dict]) -> set[float]:
    found: set[float] = set()

    def walk(x):
        if isinstance(x, bool):
            return
        if isinstance(x, (int, float)):
            v = float(x)
            for nd in (0, 1, 2, 3):
                found.add(round(v, nd))
            found.add(round(v * 100, 1)); found.add(round(v * 100, 0))
        elif isinstance(x, str):
            for m in NUM.findall(x):
                v = _to_float(m)
                if v is not None:
                    found.add(v)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
    walk(results)
    return found


def unsupported_numbers(answer: str, results: list[dict]) -> list[str]:
    known = numbers_in_results(results)
    bad = []
    text = re.sub(r"\b[CZ]-?\d[\d_]*\b", " ", answer)          # customer references and site codes are identifiers, not figures
    text = re.sub(r"\bZ\d{2}_\d{4}\b", " ", text)
    for m in NUM.findall(text):
        v = _to_float(m)
        if v is None or v in ALLOWED:
            continue
        if any(abs(v - k) <= max(0.051, 0.0051 * abs(k)) for k in known):
            continue
        bad.append(m.strip())
    return bad


def to_json(results: list[dict]) -> str:
    return json.dumps(results, default=str)
