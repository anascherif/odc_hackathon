"""Monthly BSS history of each customer for the scorecard (the backend reads marts only)."""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.db import connect, step, write


def main() -> dict[str, int]:
    con = connect()
    with step("marts/customer_history"):
        n = write(con, f"""
            SELECT msisdn, month, product, contract_status, offer_name, revenu_total, total_recharge, total_usage_data, usage_voix,
                   total_option, total_sos, flag_30, life_time
            FROM read_parquet('{paths.slim('bss_month')}') ORDER BY msisdn, month""", paths.mart("customer_history"))
    return {"customer_history": n}


if __name__ == "__main__":
    main()
