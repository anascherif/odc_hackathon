"""No number without a tool result.

Every number in the answer must appear in what the tools returned (as written, rounded, or as a
percentage of a returned share). Numbers that are part of the fixed rules (weights, thresholds,
the grid) are allowed. Anything else is reported and the answer is sent back for a rewrite.
"""
from __future__ import annotations

import json
import re

ALLOWED = {0, 0.2, 0.4, 0.5, 1, 2, 3, 4, 5, 7, 10, 12, 20, 35, 50, 65, 80, 90, 100, 2026}
# a minus sign counts only at the start of a token, so "10-20 %" reads as 10 and 20, not 10 and -20
NUM = re.compile(r"(?:(?<=\s)|(?<=^)|(?<=[(=:]))-\d[\d,]*(?:\.\d+)?|(?<![A-Za-z_\d.,])\d[\d,]*(?:\.\d+)?")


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


# optional filters the model may add on its own; each is kept only if the question mentions it
GROUNDING = {
    "product": {"mobile": ("mobile", "prepaid", "prepaye", "hybrid"), "maxbox": ("maxbox", "box", "fwa", "fixed")},
    "verdict": {"network": ("network", "reseau"), "device": ("device", "handset", "terminal", "phone"),
                "customer_side": ("customer side", "customer-side", "cote client"), "undetermined": ("undetermined",)},
    "value": {"high": ("high-value", "high value", "valuable", "forte valeur", "haute valeur", "top value")},
    "churn_risk": {"high": ("churn", "risk", "risque", "leave", "depart", "partir")},
    "silent_sufferers": {True: ("silent", "silencieu", "never complained", "did not complain")},
}


def ground_args(question: str, args: dict) -> tuple[dict, dict]:
    """Drop optional filter arguments that the question does not mention. Returns (kept, dropped)."""
    import unicodedata
    q = unicodedata.normalize("NFKD", question).encode("ascii", "ignore").decode().lower()
    kept, dropped = {}, {}
    fixes = ("load rebalancing", "neighbour optimisation", "neighbor optimization", "tilt", "add band", "add sector")
    for k, v in (args or {}).items():
        if k == "fix":          # only a fix from the catalog, and only if the user named it
            if isinstance(v, str) and v.lower() in fixes and v.lower() in q:
                kept[k] = v
            else:
                dropped[k] = v
            continue
        if k == "note":         # the model does not write notes for the user
            dropped[k] = v
            continue
        rule = GROUNDING.get(k)
        if rule is None:
            kept[k] = v
            continue
        key = v if not isinstance(v, str) else v.lower()
        if key in ("all", "", None, False):
            continue
        words = rule.get(key)
        if words and any(w in q for w in words):
            kept[k] = v
        else:
            dropped[k] = v
    return kept, dropped


def complete_args(question: str, tool: str, args: dict) -> tuple[dict, dict]:
    """Add the filters the question clearly asks for when the model forgot them. Returns (args, added)."""
    import unicodedata
    if tool not in ("export_population", "rank_customers"):
        return args, {}
    q = unicodedata.normalize("NFKD", question).encode("ascii", "ignore").decode().lower()
    added = {}
    for key, rule in GROUNDING.items():
        if key in args:
            continue
        for value, words in rule.items():
            hit = any(w in q for w in words)
            if key == "churn_risk":     # "churn" alone is not enough in a question about value; ask for a risk word too
                hit = any(w in q for w in ("churn risk", "risk of churn", "risque de churn", "at churn risk", "a risque", "at risk", "likely to leave"))
            if key == "verdict" and value == "network":
                hit = any(w in q for w in ("network verdict", "network problem", "verdict reseau"))
            if hit:
                added[key] = value
                break
    return {**args, **added}, added
