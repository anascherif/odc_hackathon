"""Rebuild every table from the slim extracts, in dependency order.

    python -m pipeline.run_all            # everything after the raw extraction
    python -m pipeline.run_all --from scores

Model trainings are listed for completeness but not run here (they take much longer and are run on their own):
    models.features.site_month, site_day, customer_month -> models.features.contact_context -> models.contact_reason.train
    -> models.features.customer_month (again, with contact families) -> models.churn.train -> models.churn.predict
    -> models.typology.train -> models.segmentation.train -> models.transfer.train -> models.forecast.train
    -> models.profiles.build -> models.cx_kpi.build
"""
from __future__ import annotations

import importlib
import sys
import time

STAGES = [
    ("joins", ["pipeline.joins.geo", "pipeline.joins.dims"]),
    ("scores", ["pipeline.scores.qoe", "pipeline.scores.qos", "pipeline.scores.behaviour", "pipeline.scores.global_score"]),
    ("insights", ["pipeline.insights.triage", "pipeline.scores.priority", "pipeline.insights.insights", "pipeline.insights.complaints"]),
    ("aggregate", ["pipeline.aggregate.zones", "pipeline.aggregate.timeline", "pipeline.scores.customer_card", "pipeline.joins.quality_report"]),
]


def main(argv: list[str]) -> None:
    start = argv[argv.index("--from") + 1] if "--from" in argv else STAGES[0][0]
    names = [s for s, _ in STAGES]
    for stage, modules in STAGES[names.index(start):]:
        for mod in modules:
            t0 = time.time()
            print(f"\n===== {mod}", flush=True)
            saved, sys.argv = sys.argv, [mod]
            try:
                importlib.import_module(mod).main() if mod != "pipeline.scores.qoe" else _qoe()
            finally:
                sys.argv = saved
            print(f"===== {mod} done in {time.time() - t0:,.0f}s", flush=True)


def _qoe() -> None:
    from pipeline.scores import qoe
    qoe.counts(); qoe.cells(); qoe.promise(); qoe.score(); qoe.score("2026-11-30", "customer_qoe_to_nov30")


if __name__ == "__main__":
    main(sys.argv[1:])
