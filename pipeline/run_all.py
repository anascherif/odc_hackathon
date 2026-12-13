"""D18 · Run the pipeline stages in order, one process at a time (the instance has 3.7 GB of RAM).

    python -m pipeline.run_all                 # every stage after the raw extracts
    python -m pipeline.run_all --from qoe      # resume from one stage
    python -m pipeline.run_all --only zones    # one stage
    python -m pipeline.run_all --extracts      # also the heavy raw extracts (KPI, user plane, voice)

Each stage is a module with ``main()``; it runs in its own subprocess so DuckDB memory is
returned to the system between stages.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time

EXTRACTS = [
    ("small_tables", "pipeline.extract.small_tables"),
    ("kpi_daily", "pipeline.extract.kpi_daily"),
    ("userplane", "pipeline.extract.userplane"),
    ("voice", "pipeline.extract.voice"),
]
STAGES = [
    ("dims", "pipeline.joins.dims"),
    ("complaints", "pipeline.insights.complaints"),
    ("behaviour", "pipeline.scores.behaviour"),
    ("calibrate", "pipeline.scores.calibrate"),
    ("qos", "pipeline.scores.qos"),
    ("customer_cells", "pipeline.joins.customer_cells"),
    ("qoe", "pipeline.scores.qoe"),
    ("global_score", "pipeline.scores.global_score"),
    ("triage", "pipeline.insights.triage"),
    ("complaint_check", "pipeline.insights.complaint_check"),
    ("priority", "pipeline.scores.priority"),
    ("site_kpis", "pipeline.aggregate.site_kpis"),
    ("customer_history", "pipeline.aggregate.customer_history"),
    ("zones", "pipeline.aggregate.zones"),
    ("quality", "pipeline.quality.report"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start")
    ap.add_argument("--only")
    ap.add_argument("--extracts", action="store_true")
    a = ap.parse_args()
    plan = (EXTRACTS if a.extracts else []) + STAGES
    names = [n for n, _ in plan]
    if a.only:
        plan = [p for p in plan if p[0] == a.only]
    elif a.start:
        if a.start not in names:
            print(f"unknown stage {a.start}; stages: {', '.join(names)}")
            return 2
        plan = plan[names.index(a.start):]
    for name, module in plan:
        t = time.time()
        print(f"=== {name} ({module})", flush=True)
        r = subprocess.run([sys.executable, "-m", module])
        if r.returncode != 0:
            print(f"=== {name} failed with exit code {r.returncode}")
            return r.returncode
        print(f"=== {name} done in {time.time() - t:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
