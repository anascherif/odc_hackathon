"""M9. Predictive CX KPIs per governorate and product line, each shown against what was observed.

    python -m models.cx_kpi.build

Three KPIs (brief M8):
  churn rate                  sum of per-customer churn probabilities / customers
  technical complaint rate    sum of per-customer probabilities of a technical contact, per 1,000 customers
  repeat rate                 customers contacting us at least twice in the month / customers contacting us
Per-customer probabilities are summed per zone: a zone with few customers still gets a figure, with a range.

Predicted against observed (never the same data):
  churn      model fitted on labels up to September, compared with October
  complaints model fitted on labels up to October, compared with November
  repeat     mean of the three previous months, compared with November  (a projection, not a model)
The December figures are the forecast. Ranges are 90 % Poisson-binomial intervals on the sums.
"""
from __future__ import annotations

import time

import lightgbm as lgb
import numpy as np
import pandas as pd

from models.churn.train import DROP as CHURN_DROP, EXCLUDED, PARAMS as CHURN_PARAMS, load as load_churn
from models.common.cards import write_card
from models.segmentation.train import DROP as SEG_DROP, PARAMS as SEG_PARAMS, TYPED_COLS, TYPED_COLS_PREFIX, build_panel
from pipeline.common import paths
from pipeline.common.db import connect

LINES = {"mobile": "Mobile", "maxbox": "FWA 5G"}


def by_zone(d: pd.DataFrame, p: str, y: str | None, zone: str) -> pd.DataFrame:
    g = d.groupby([zone, "product"])
    out = g.agg(customers=(p, "size"), predicted=(p, "sum"), sd=(p, lambda v: float(np.sqrt((v * (1 - v)).sum())))).reset_index()
    if y:
        out["observed"] = g[y].sum().values
    return out.rename(columns={zone: "zone"})


def main() -> None:
    t0 = time.time()
    con = connect(threads=4)
    geo = con.execute(f"""SELECT c.msisdn, c.product, coalesce(d.gov_name, 'unknown') AS gov
                          FROM '{paths.mart('dim_customer')}' c LEFT JOIN '{paths.mart('dim_site')}' d ON d.site_code = c.home_site""").df()
    rows, card = [], {}

    # ---- churn: fitted to September labels, compared with October
    df = load_churn()
    feats = [c for c in df.columns if c not in CHURN_DROP and not c.startswith(EXCLUDED)]
    train_ids = set(pd.read_parquet(paths.SLIM / "task_churn_train.parquet")["msisdn"])
    val = []
    for key, line in LINES.items():
        d = df[(df["ligne_pdt"] == line) & df["label_next"].notna()]
        m = lgb.train(CHURN_PARAMS, lgb.Dataset(d[d["as_of"] <= 202608][feats], d[d["as_of"] <= 202608]["label_next"]), 500 if key == "mobile" else 120)
        v = d[(d["as_of"] == 202609) & d["msisdn"].isin(train_ids)]
        val.append(pd.DataFrame({"msisdn": v["msisdn"].values, "p": np.where(v["at_risk"].fillna(0) == 1, m.predict(v[feats]), 0.0), "y": v["label_next"].values}))
    val = pd.concat(val).merge(geo, on="msisdn", how="left")
    for zone_col, level in (("gov", "governorate"),):
        z = by_zone(val, "p", "y", zone_col)
        z["kpi"], z["level"], z["period"], z["kind"] = "churn_rate_pct", level, "2026-10", "predicted against observed"
        z["predicted_value"], z["observed_value"] = 100 * z["predicted"] / z["customers"], 100 * z["observed"] / z["customers"]
        z["range_low"], z["range_high"] = 100 * (z["predicted"] - 1.645 * z["sd"]).clip(lower=0) / z["customers"], 100 * (z["predicted"] + 1.645 * z["sd"]) / z["customers"]
        rows.append(z)
        big = z[z["customers"] >= 500]
        card["churn_october"] = {"zones": int(len(big)), "mean_abs_error_points": float((big["predicted_value"] - big["observed_value"]).abs().mean()),
                                 "mean_observed_rate_pct": float(big["observed_value"].mean()),
                                 "share_of_zones_inside_range_pct": float(100 * ((big["observed_value"] >= big["range_low"]) & (big["observed_value"] <= big["range_high"])).mean()),
                                 "national_predicted_pct": float(100 * val["p"].sum() / len(val)), "national_observed_pct": float(100 * val["y"].mean())}
    dec = con.execute(f"SELECT msisdn, product, churn_p AS p FROM '{paths.mart('churn_scores')}'").df().merge(geo[["msisdn", "gov"]], on="msisdn", how="left")
    z = by_zone(dec, "p", None, "gov")
    z["kpi"], z["level"], z["period"], z["kind"] = "churn_rate_pct", "governorate", "2026-12", "forecast"
    z["predicted_value"] = 100 * z["predicted"] / z["customers"]
    z["range_low"], z["range_high"] = 100 * (z["predicted"] - 1.645 * z["sd"]).clip(lower=0) / z["customers"], 100 * (z["predicted"] + 1.645 * z["sd"]) / z["customers"]
    rows.append(z)

    # ---- technical complaints: fitted to October labels, compared with November; then December forecast
    panel, _ = build_panel()
    sfeats = [c for c in panel.columns if c not in SEG_DROP and not c.startswith(TYPED_COLS_PREFIX) and c not in TYPED_COLS]
    prm = {**SEG_PARAMS, "objective": "cross_entropy"}
    val, fut = [], []
    for key, line in LINES.items():
        d = panel[panel["ligne_pdt"] == line]
        m = lgb.train(prm, lgb.Dataset(d[(d["as_of"] >= 202603) & (d["as_of"] <= 202609)][sfeats], d[(d["as_of"] >= 202603) & (d["as_of"] <= 202609)]["label_tech"]), 200)
        v = d[d["as_of"] == 202610]
        val.append(pd.DataFrame({"msisdn": v["msisdn"].values, "p": m.predict(v[sfeats]), "y": v["label_tech"].values}))
        m2 = lgb.train(prm, lgb.Dataset(d[(d["as_of"] >= 202603) & (d["as_of"] <= 202610)][sfeats], d[(d["as_of"] >= 202603) & (d["as_of"] <= 202610)]["label_tech"]), 200)
        f = d[d["as_of"] == 202611]
        fut.append(pd.DataFrame({"msisdn": f["msisdn"].values, "p": m2.predict(f[sfeats])}))
    val = pd.concat(val).merge(geo, on="msisdn", how="left"); fut = pd.concat(fut).merge(geo, on="msisdn", how="left")
    z = by_zone(val, "p", "y", "gov")
    z["kpi"], z["level"], z["period"], z["kind"] = "technical_complaints_per_1000", "governorate", "2026-11", "predicted against observed"
    z["predicted_value"], z["observed_value"] = 1000 * z["predicted"] / z["customers"], 1000 * z["observed"] / z["customers"]
    z["range_low"], z["range_high"] = 1000 * (z["predicted"] - 1.645 * z["sd"]).clip(lower=0) / z["customers"], 1000 * (z["predicted"] + 1.645 * z["sd"]) / z["customers"]
    rows.append(z)
    big = z[z["customers"] >= 500]
    card["technical_complaints_november"] = {"zones": int(len(big)), "mean_abs_error_per_1000": float((big["predicted_value"] - big["observed_value"]).abs().mean()),
                                             "mean_observed_per_1000": float(big["observed_value"].mean()),
                                             "share_of_zones_inside_range_pct": float(100 * ((big["observed_value"] >= big["range_low"]) & (big["observed_value"] <= big["range_high"])).mean()),
                                             "national_predicted_per_1000": float(1000 * val["p"].sum() / len(val)), "national_observed_per_1000": float(1000 * val["y"].sum() / len(val)),
                                             "note": "observed = probability-weighted technical contacts (not every contact in the lot carries a type)"}
    z = by_zone(fut, "p", None, "gov")
    z["kpi"], z["level"], z["period"], z["kind"] = "technical_complaints_per_1000", "governorate", "2026-12", "forecast"
    z["predicted_value"] = 1000 * z["predicted"] / z["customers"]
    z["range_low"], z["range_high"] = 1000 * (z["predicted"] - 1.645 * z["sd"]).clip(lower=0) / z["customers"], 1000 * (z["predicted"] + 1.645 * z["sd"]) / z["customers"]
    rows.append(z)

    # ---- repeat rate: a projection from the three previous months
    rep = con.execute(f"""
      WITH m AS (SELECT c.product, coalesce(d.gov_name, 'unknown') AS zone, year(c.creation_date) * 100 + month(c.creation_date) AS month, c.msisdn, count(*) AS n
                 FROM '{paths.SLIM}/complaints_meta.parquet' c LEFT JOIN '{paths.mart('dim_customer')}' k USING (msisdn)
                 LEFT JOIN '{paths.mart('dim_site')}' d ON d.site_code = k.home_site WHERE c.creation_date IS NOT NULL GROUP BY 1, 2, 3, 4)
      SELECT product, zone, month, count(*) AS customers, sum((n >= 2)::INT) AS repeaters FROM m WHERE month BETWEEN 202608 AND 202611 GROUP BY 1, 2, 3""").df()
    piv_c = rep.pivot_table(index=["zone", "product"], columns="month", values="customers", fill_value=0)
    piv_r = rep.pivot_table(index=["zone", "product"], columns="month", values="repeaters", fill_value=0)
    r = pd.DataFrame({"customers": piv_c[202611],
                      "predicted_value": 100 * piv_r[[202608, 202609, 202610]].sum(axis=1) / piv_c[[202608, 202609, 202610]].sum(axis=1).replace(0, np.nan),
                      "observed_value": 100 * piv_r[202611] / piv_c[202611].replace(0, np.nan)}).reset_index()
    r["kpi"], r["level"], r["period"], r["kind"] = "repeat_rate_pct", "governorate", "2026-11", "predicted against observed (3-month projection)"
    rows.append(r)
    f = pd.DataFrame({"customers": piv_c[[202609, 202610, 202611]].sum(axis=1) / 3,
                      "predicted_value": 100 * piv_r[[202609, 202610, 202611]].sum(axis=1) / piv_c[[202609, 202610, 202611]].sum(axis=1).replace(0, np.nan)}).reset_index()
    f["kpi"], f["level"], f["period"], f["kind"] = "repeat_rate_pct", "governorate", "2026-12", "forecast (3-month projection)"
    rows.append(f)
    big = r[r["customers"] >= 50]
    card["repeat_rate_november"] = {"zones": int(len(big)), "mean_abs_error_points": float((big["predicted_value"] - big["observed_value"]).abs().mean()),
                                    "mean_observed_pct": float(big["observed_value"].mean()), "method": "mean of the three previous months"}

    out = pd.concat(rows, ignore_index=True)
    # national rows: sum of the zones
    keep = ["kpi", "level", "zone", "product", "period", "kind", "customers", "predicted_value", "observed_value", "range_low", "range_high"]
    for c in keep:
        if c not in out:
            out[c] = np.nan
    out[keep].to_parquet(paths.mart("cx_kpi_pred"), index=False)
    card["seconds"] = round(time.time() - t0, 1)
    write_card("cx_kpi", card)
    for k, v in card.items():
        print(k, v)


if __name__ == "__main__":
    main()
