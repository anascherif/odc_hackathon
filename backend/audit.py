"""JSON-lines audit log of every confirmed export and action."""
import json
from collections import deque
from datetime import datetime, timezone

from .deps import AUDIT_FILE


def write(event, **detail):
    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
    line = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event, **detail}
    with AUDIT_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, default=str) + "\n")


def tail(n=200):
    if not AUDIT_FILE.exists():
        return []
    with AUDIT_FILE.open(encoding="utf-8") as f:  # stream: the log only grows
        lines = deque(f, maxlen=n)
    return [json.loads(l) for l in reversed(lines) if l.strip()]
