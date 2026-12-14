"""D17. Calibration check: what each threshold does on the full data.

    python -m pipeline.scores.calibration

For every indicator: the thresholds in force and the share of events classed good, degraded and bad.
A threshold that classes nearly everything one way carries no information and must be revisited;
the table is shown on the Trust screen next to the formulas.
"""
from __future__ import annotations

import time

import pandas as pd

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, write_log


def main() -> None:
    T = thresholds()
    con = connect(threads=4)
    t0 = time.time()
    M, S = paths.MARTS, paths.SLIM
    rows = []

    def add(score, scope, indicator, good, degraded, source, events, g, d):
        rows.append({"score": score, "scope": scope, "indicator": indicator, "good_threshold": str(good), "degraded_threshold": str(degraded), "source": source,
                     "events": int(events or 0), "pct_good": round(100.0 * g / events, 1) if events else None,
                     "pct_degraded": round(100.0 * d / events, 1) if events else None,
                     "pct_bad": round(100.0 * (events - g - d) / events, 1) if events else None})

    d = T["qoe"]["data"]
    for product, usage in (("mobile", "data"), ("maxbox", "data"), ("mobile", "video"), ("maxbox", "video")):
        r = con.execute(f"""SELECT sum(thr_e), sum(thr_g), sum(thr_d), sum(lat_e), sum(lat_g), sum(lat_d), sum(rel_e), sum(rel_g), sum(rel_d),
                                   sum(con_e), sum(con_g), sum(con_d), sum(vthr_e), sum(vthr_g), sum(vthr_d), sum(stall_e), sum(stall_g), sum(stall_d)
                            FROM '{M}/qoe_data_daily.parquet' WHERE product = '{product}' AND usage = '{usage}'""").fetchone()
        scope = f"{product}, {usage}"
        if usage == "data":
            add("QoE", scope, "throughput / reference", f">= {d['throughput']['good_ratio']}", f">= {d['throughput']['degraded_ratio']}", "brief", r[0], r[1], r[2])
            add("QoE", scope, "technology continuity", "best technology reached", "one generation below", "team", r[9], r[10], r[11])
        else:
            v = T["qoe"]["video"]
            add("QoE", scope, "throughput (kbps)", f">= {v['throughput_kbps']['good']}", f">= {v['throughput_kbps']['degraded']}", "team", r[12], r[13], r[14])
            add("QoE", scope, "stalls in the session", f"<= {v['stalls']['good']}", f"<= {v['stalls']['degraded']}", "team", r[15], r[16], r[17])
        add("QoE", scope, "round-trip time (ms)", f"<= {d['latency_rtt_ms']['good']}", f"<= {d['latency_rtt_ms']['degraded']}", "brief", r[3], r[4], r[5])
        add("QoE", scope, "packet loss and retransmission", f"loss <= {d['reliability']['loss_pct']['good']} %, retransmission <= {d['reliability']['retrans_pct']['good']} %",
            f"loss <= {d['reliability']['loss_pct']['degraded']} %, retransmission <= {d['reliability']['retrans_pct']['degraded']} %", "team", r[6], r[7], r[8])
    r = con.execute(f"SELECT sum(setup_e), sum(setup_g), sum(delay_e), sum(delay_g), sum(delay_d), sum(drop_e), sum(drop_g) FROM '{M}/qoe_voice_daily.parquet'").fetchone()
    vo = T["qoe"]["voice"]["delay_ms"]
    add("QoE", "mobile, voice", "call set up", "success", "-", "brief", r[0], r[1], 0)
    add("QoE", "mobile, voice", "set-up delay (ms)", f"<= {vo['good']}", f"<= {vo['degraded']}", "brief", r[2], r[3], r[4])
    add("QoE", "mobile, voice", "call not dropped", "no drop", "-", "brief", r[5], r[6], 0)
    st = T["qoe"]["access"]["stability_cells_per_day"]
    r = con.execute(f"SELECT count(*), sum((cells <= {st['good']})::INT), sum((cells > {st['good']} AND cells <= {st['degraded']})::INT) FROM '{M}/qoe_access_daily.parquet'").fetchone()
    add("QoE", "maxbox, access", "cells used per day (stability)", f"<= {st['good']}", f"<= {st['degraded']}", "team", r[0], r[1], r[2])

    for techno, spec in T["qos"]["kpis"].items():
        f = f"'{S}/kpi_daily/kpi_radio_{techno}_daily.parquet'"
        for fam, col, good, deg, higher in spec["rules"]:
            g = f"{col} >= {good}" if higher else f"{col} <= {good}"
            dg = f"{col} >= {deg} AND {col} < {good}" if higher else f"{col} <= {deg} AND {col} > {good}"
            r = con.execute(f"SELECT count({col}), sum(({g})::INT), sum(({dg})::INT) FROM {f}").fetchone()
            add("QoS", f"{techno.upper()} cell-days, {fam}", col, (">= " if higher else "<= ") + str(good), (">= " if higher else "<= ") + str(deg), "team", r[0], r[1], r[2])

    df = pd.DataFrame(rows)
    df.to_parquet(paths.mart("threshold_calibration"), index=False)
    flat = df[(df["pct_good"] > 99) | (df["pct_bad"] > 60)]
    write_log("calibration", {"indicators": len(df), "nearly_constant": flat[["scope", "indicator", "pct_good", "pct_bad"]].to_dict("records"),
                              "seconds": round(time.time() - t0, 1)})
    pd.set_option("display.width", 230); pd.set_option("display.max_colwidth", 60); pd.set_option("display.max_rows", 200)
    print(df[["score", "scope", "indicator", "good_threshold", "source", "pct_good", "pct_degraded", "pct_bad"]].to_string(index=False))
    print("\nIndicators that are nearly constant (over 99 % good) or mostly bad (over 60 %):")
    print(flat[["scope", "indicator", "pct_good", "pct_bad"]].to_string(index=False) if len(flat) else "  none")


if __name__ == "__main__":
    main()
