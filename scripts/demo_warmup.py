"""Warm the running API before a demo: first calls of each screen, and the twin of the top sites.

    python scripts/demo_warmup.py [http://127.0.0.1:8000]

The twin plan of a site takes a few seconds the first time (five fixes through the per-cell engine);
after this it answers at once. Also tells whether the assistant reaches its language model.
"""
import json
import sys
import time
import urllib.request

API = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")


def get(path):
    t = time.time()
    with urllib.request.urlopen(API + path, timeout=120) as r:
        data = json.loads(r.read())
    return data, time.time() - t


for path in ["/api/meta", "/api/dashboard", "/api/timeline", "/api/zones?level=governorate", "/api/zones?level=site",
             "/api/priorities/sites", "/api/quadrant", "/api/insights/complaints", "/api/quality", "/api/models", "/api/formulas"]:
    _, s = get(path)
    print(f"{s:5.1f}s  {path}")

sites = get("/api/priorities/sites?limit=5")[0]["rows"]
for s in sites:
    plan, t = get(f"/api/twin/{s['site_code']}")
    print(f"{t:5.1f}s  twin {s['site_code']} ({s['ville']}): recommended {plan.get('recommended')}")

req = urllib.request.Request(API + "/api/agent/chat", data=json.dumps({"question": "Which governorate is worst?"}).encode(),
                             headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=120) as r:
    a = json.loads(r.read())
live = a.get("provider") and not a.get("recorded")
print("assistant:", "live (" + a["provider"] + ")" if live else "recorded answers only: open the relay tunnel for live answers")
