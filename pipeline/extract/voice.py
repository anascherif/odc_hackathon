"""D3 + D8 (voice) · SmartCare voice call records → customer × day counts and cells used.

Plan F1, voice (rows with ``cdr_status = normal``):
- setup success (43 %): eligible = calls whose ``connection_status`` is not ``user_failure``
  (busy / no answer are not network faults); good = ``success``, bad = ``failure``;
- setup delay (21 %): eligible = calls with ``alerting_time_ms``; ≤ 3 s · 3–6 s · > 6 s (brief);
- no drop (36 %): eligible = connected calls; good when ``wireless_drop_time_ms`` is empty.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, step, write

OUT = paths.SLIM / "voice_agg"


def main() -> dict[str, int]:
    con = connect()
    d = thresholds()["qoe"]["voice"]["setup_delay_s"]
    src = paths.RAW_LOT / "smartcare" / "smartcare_voix_cdr.csv"
    out = {}
    with step("voice calls"):
        con.execute(f"""
            CREATE TEMP TABLE v AS
            SELECT msisdn, CAST(start_time AS DATE) AS day, connection_status, initial_cell, last_cell,
                   alerting_time_ms, wireless_drop_time_ms, device_brand, device_model
            FROM read_csv_auto('{src}', sample_size = 50000) WHERE cdr_status = 'normal'""")
        out["voice_counts"] = write(con, f"""
            SELECT msisdn, day, count(*) AS calls,
                   count_if(connection_status = 'success') AS setup_good, 0 AS setup_degraded,
                   count_if(connection_status IN ('success', 'failure')) AS setup_eligible,
                   count_if(alerting_time_ms <= {d['good'] * 1000}) AS delay_good,
                   count_if(alerting_time_ms > {d['good'] * 1000} AND alerting_time_ms <= {d['bad'] * 1000}) AS delay_degraded,
                   count(alerting_time_ms) AS delay_eligible,
                   count_if(connection_status = 'success' AND wireless_drop_time_ms IS NULL) AS drop_good, 0 AS drop_degraded,
                   count_if(connection_status = 'success') AS drop_eligible
            FROM v GROUP BY 1, 2""", OUT / "voice_counts.parquet")
        out["voice_cells"] = write(con, """
            SELECT msisdn, day, cell, count(*) AS calls FROM (
                SELECT msisdn, day, initial_cell AS cell FROM v WHERE initial_cell IS NOT NULL
                UNION ALL SELECT msisdn, day, last_cell FROM v WHERE last_cell IS NOT NULL AND last_cell <> initial_cell)
            GROUP BY 1, 2, 3""", OUT / "voice_cells.parquet")
        out["voice_device"] = write(con, """
            SELECT msisdn, device_brand, device_model, count(*) AS calls FROM v GROUP BY 1, 2, 3""", OUT / "voice_device.parquet")
    for k, v in out.items():
        print(f"    {k}: {v:,d}")
    return out


if __name__ == "__main__":
    main()
