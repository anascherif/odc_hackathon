"""JSON-lines audit log of every confirmed export and action."""
import json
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
    lines = AUDIT_FILE.read_text(encoding="utf-8").splitlines()[-n:]
    return [json.loads(l) for l in reversed(lines)]
