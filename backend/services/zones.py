"""Zone figures: every one is an aggregate of customer_scores (the customer is the unit)."""
import csv
from dataclasses import replace
from datetime import date, timedelta

from ..deps import DATA_MODE, ROOT, available_tables, query, query_one
from .common import AGG, LEVELS, Filters, bucket, grid_label

VERDICTS = ["network", "device", "customer_side", "low_usage", "undetermined"]
# Below 65 with a good QoE (>= 65): triage does not apply, the score is low because the line is little used.
VERDICT_LABEL = {"network": "network", "device": "device", "customer_side": "customer side",
                 "low_usage": "low usage, not experience", "undetermined": "undetermined"}


def _decorate(row):
    row["bucket"] = bucket(row["share_below_65"])
    row["grid_label"] = grid_label(row["mean_score"])
    if row.get("mean_score") is not None and row.get("mean_prev") is not None:
        row["trend"] = round(row["mean_score"] - row["mean_prev"], 1)
    return row


def list_zones(level, f: Filters):
    id_col, name_col = LEVELS[level]
    where, params = f.where()
    rows = query(f"""
        SELECT {id_col} AS id, any_value({name_col}) AS name, any_value(gouvernorat) AS gouvernorat, {AGG}
        FROM customer_scores WHERE {where}
        GROUP BY {id_col} ORDER BY share_below_65 DESC NULLS LAST, {id_col}""", params)
    if level in ("region", "district", "imada"):  # sites with no location have none of these
        rows = [r for r in rows if r["id"] is not None]
    if level == "site":  # coordinates for the map
        pos = {r["site_code"]: r for r in query("""
            SELECT d.site_code, d.ville, d.deleg_id, d.imada_id, d.latitude, d.longitude, k.prb_load, k.cqi, k.throughput_kbps, k.active_users, k.band, k.tilt
            FROM dim_site d LEFT JOIN kpi_site k USING (site_code)""")}
        for r in rows:
            p = pos.get(r["id"], {})
            for k in ("ville", "deleg_id", "imada_id", "latitude", "longitude", "prb_load", "cqi", "throughput_kbps", "active_users", "band", "tilt"):
                r[k] = p.get(k)
    _site_layers(level, rows)
    _contact_layer(id_col, rows, where, params)
    if level == "imada":
        rows = _fill_from_serving_sites(rows, f)
    return [_decorate(r) for r in rows]


def _fill_from_serving_sites(rows, f: Filters):
    """Imadas with no measured customer of their own get the figures of the customers of the nearest sites that
    cover them (imada_served), flagged `served` so the map and the panel say where the numbers come from.
    Place filters pick which imadas to show; the serving sites themselves may lie across the border."""
    own = {r["id"]: r for r in rows if r.get("measured")}
    place = []
    if f.deleg:
        place.append(("m.served_deleg = ?", f.deleg))
    elif f.gov:
        place.append(("m.served_deleg LIKE ?", f"{f.gov}%"))
    if f.imada:
        place.append(("m.served_imada = ?", f.imada))
    g = replace(f, gov=None, deleg=None, imada=None, region=None, district=None, site=None)
    where, params = g.where(" AND ".join(c for c, _ in place) if place else None)
    params = params + [v for _, v in place]
    served = query(f"""
        SELECT m.served_imada AS id, any_value(m.served_name) AS name, any_value(m.served_gov_name) AS gouvernorat, {AGG},
               min(m.served_km) AS served_km, string_agg(DISTINCT m.served_site, ', ' ORDER BY m.served_site) AS served_by
        FROM customer_scores JOIN imada_served m ON customer_scores.home_site = m.served_site
        WHERE {where} GROUP BY m.served_imada""", params)
    by_id = {r["id"]: r for r in rows}
    for s in served:
        if s["id"] in own or not s["measured"]:
            continue
        base = by_id.get(s["id"], {})
        s["served"] = True
        s["own_customers"] = base.get("customers") or 0
        for k in ("technical_share", "typed_contacts", "top_typology", "forecast_p50", "forecast_p10_min", "share_5g",
                  "incidents", "incidents_per_site", "incident_min", "incidents_major"):
            s.setdefault(k, base.get(k))
        by_id[s["id"]] = s
    return list(by_id.values())


def _served_sites(zone_id):
    return query("SELECT served_site AS site_code, served_km AS km FROM imada_served WHERE served_imada = ? ORDER BY served_rank", [zone_id])


def _contact_layer(id_col, rows, where, params):
    """Contact types per zone (T2): share of technical contacts among the typed ones, and the most frequent typology."""
    by = {r["id"]: r for r in query(f"""
        SELECT s.{id_col} AS id,
               count(*) FILTER (WHERE c.family = 'technical') AS tech,
               count(*) FILTER (WHERE c.family IN ('technical', 'commercial', 'termination')) AS typed,
               mode(c.typology) FILTER (WHERE c.family IN ('technical', 'commercial', 'termination') AND c.typology <> '') AS top_typology
        FROM complaints c JOIN customer_scores s USING (msisdn) WHERE {where} GROUP BY 1""", params)}
    for r in rows:
        x = by.get(r["id"], {})
        typed = x.get("typed") or 0
        r["technical_share"] = round(100 * x["tech"] / typed, 1) if typed >= 20 else None
        r["typed_contacts"] = typed
        r["top_typology"] = x.get("top_typology")


def site_sectors():
    """Real 4G sectors from the inventory: one per (site, azimuth, band), with the mean electrical tilt."""
    if "m_inv_cells" not in available_tables():
        return []
    return query("""SELECT site_code, azimut AS azimuth, TRY_CAST(bande AS INTEGER) AS band,
                           round(avg(tilt_elec))::INT AS tilt, count(*) AS cells
                    FROM m_inv_cells WHERE techno = '4G' AND azimut IS NOT NULL AND active = 1 GROUP BY 1, 2, 3""")


def _site_layers(level, rows):
    """Per-zone figures that come from sites, not customers: M8 forecast and 5G coverage (real mode)."""
    key = {"region": "d.region_id", "district": "d.district_id", "governorate": "d.gov_id",
           "delegation": "d.deleg_id", "imada": "d.imada_id", "site": "d.site_code"}[level]
    extra = {}
    if "m_forecast_site_day" in available_tables():
        for r in query(f"""SELECT {key} AS id, round(avg(f.p50), 1) AS forecast_p50, round(min(f.p10), 1) AS forecast_p10_min
                             FROM m_forecast_site_day f JOIN dim_site d USING (site_code) GROUP BY 1"""):
            extra.setdefault(r["id"], {}).update(r)
    if DATA_MODE == "real":
        for r in query(f"""SELECT {key} AS id, round(100.0 * avg((technos LIKE '%5G%')::INT), 1) AS share_5g
                             FROM dim_site d GROUP BY 1"""):
            extra.setdefault(r["id"], {}).update(r)
    if "m_incidents_sites" in available_tables():  # network incidents of 2026 on the zone's sites
        for r in query(f"""
            WITH s AS (SELECT {key} AS id, count(*) AS sites FROM dim_site d GROUP BY 1)
            SELECT s.id, s.sites, count(DISTINCT i.incident_id) AS incidents, round(sum(inc.duree_min)) AS incident_min,
                   count(DISTINCT i.incident_id) FILTER (WHERE inc.criticite IN ('Majeur', 'Critique')) AS incidents_major
            FROM s LEFT JOIN dim_site d ON {key} = s.id
            LEFT JOIN m_incidents_sites i ON i.site_code = d.site_code
            LEFT JOIN m_incidents inc ON inc.incident_id = i.incident_id
            GROUP BY 1, 2"""):
            r["incidents_per_site"] = round(r["incidents"] / r["sites"], 2) if r["sites"] else None
            extra.setdefault(r["id"], {}).update(r)
    if DATA_MODE == "real" and "kpi_site" in available_tables():  # radio KPIs of the zone's 4G sites, means over the KPI window
        for r in query(f"""SELECT {key} AS id, round(avg(k.m_dl_prb_load_pct), 1) AS prb_load, round(avg(k.m_dl_user_thr_mbps), 1) AS dl_thr_mbps,
                                  round(avg(k.m_drop_rate_pct), 2) AS drop_rate
                           FROM kpi_site k JOIN dim_site d USING (site_code) GROUP BY 1"""):
            extra.setdefault(r["id"], {}).update(r)
    for r in rows:
        e = extra.get(r["id"], {})
        for k in ("forecast_p50", "forecast_p10_min", "share_5g", "incidents", "incidents_per_site", "incident_min", "incidents_major",
                  "prb_load", "dl_thr_mbps", "drop_rate"):
            r[k] = e.get(k)


def verdict_split(f: Filters, extra=None, extra_params=()):
    where, params = f.where(extra)
    params = params + list(extra_params)
    rows = query(f"""SELECT CASE WHEN verdict IS NULL AND qoe >= 65 THEN 'low_usage' ELSE verdict END AS verdict, count(*) AS n
                     FROM customer_scores WHERE {where} AND state = 'measured' AND global < 65 GROUP BY 1""", params)
    counts = {}
    for r in rows:  # NULL and 'undetermined' are the same verdict: add them, don't let one overwrite the other
        k = r["verdict"] or "undetermined"
        counts[k] = counts.get(k, 0) + r["n"]
    total = sum(counts.values()) or 1
    return [{"verdict": v, "n": counts.get(v, 0), "share": round(100 * counts.get(v, 0) / total, 1)} for v in VERDICTS]


OWNER_SPLITS = {  # what "Who owns the problem?" counts, for each card of the overview
    "below": ("count(*)", "state = 'measured' AND global < 65", "customers"),
    "behaviour": ("count(*)", "state = 'measured' AND behaviour < 65", "customers"),
    "qos": ("count(*)", "state = 'measured' AND qos < 65", "customers"),
    "qoe": ("count(*)", "state = 'measured' AND qoe < 65", "customers"),
    "churn": ("sum(churn_p)", "churn_p IS NOT NULL", "expected churners"),
    "value": ("sum(priority_tnd)", "priority_tnd > 0", "TND at risk"),
}


def owner_split(f: Filters, by="below"):
    """The owners of the problem for one card of the overview: below 65 on the score or on one of its parts (customers),
    or weighted by expected churners or by money at risk. Churn and value also fall on customers with no quality
    problem (score 65 or more, no triage verdict): they get their own group instead of being hidden."""
    if by not in OWNER_SPLITS:
        by = "below"
    measure, cond, unit = OWNER_SPLITS[by]
    where, params = f.where(cond)
    weighted = by in ("churn", "value")
    rows = query(f"""SELECT CASE WHEN verdict IS NOT NULL THEN verdict
                                 {"WHEN state = 'measured' AND global >= 65 THEN 'no_problem'" if weighted else ""}
                                 WHEN qoe >= 65 THEN 'low_usage' ELSE 'undetermined' END AS verdict, {measure} AS n
                     FROM customer_scores WHERE {where} GROUP BY 1""", params)
    counts = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + (r["n"] or 0)
    total = sum(counts.values()) or 1
    keys = list(VERDICTS) + (["no_problem"] if weighted else [])
    return {"by": by, "unit": unit, "total": round(sum(counts.values()), 1),
            "rows": [{"verdict": v, "n": round(counts.get(v, 0), 1), "share": round(100 * counts.get(v, 0) / total, 1)} for v in keys]}


def zone_panel(level, zone_id, f: Filters):
    id_col, name_col = LEVELS[level]
    where, params = f.where(f"{id_col} = ?")
    params = params + [zone_id]
    row = query_one(f"SELECT any_value({name_col}) AS name, {AGG} FROM customer_scores WHERE {where}", params)
    zone_cond, zone_params, served = f"{id_col} = ?", [zone_id], None
    if level == "imada" and (not row or not row["measured"]):
        sites = _served_sites(zone_id)
        if sites:  # no measured customer of its own: read it from the sites that cover it
            served = sites
            zone_cond = f"home_site IN ({', '.join('?' for _ in sites)})"
            zone_params = [s["site_code"] for s in sites]
            # the serving sites may sit in the next imada or delegation: drop the place filters, keep the others
            f = replace(f, gov=None, deleg=None, imada=None, region=None, district=None, site=None)
            where, params = f.where(zone_cond)
            params = params + zone_params
            name = query_one("SELECT any_value(served_name) AS n FROM imada_served WHERE served_imada = ?", [zone_id])
            own = row["customers"] if row else 0
            row = query_one(f"SELECT {AGG} FROM customer_scores WHERE {where}", params)
            if row:
                row["name"] = name["n"] if name else zone_id
                row["own_customers"] = own
    if not row or not row["customers"]:
        return None
    row = _decorate(row)
    row.update(level=level, id=zone_id)
    if served:
        row["served"] = {"sites": served, "nearest_km": served[0]["km"]}
    national = query_one(f"SELECT {AGG} FROM customer_scores WHERE {f.where()[0]}", f.where()[1])
    split = verdict_split(f, zone_cond, zone_params)
    worst_sites = query(f"""
        SELECT home_site AS site_code, any_value(ville) AS ville, {AGG}
        FROM customer_scores WHERE {where}
        GROUP BY home_site HAVING count(*) FILTER (WHERE state = 'measured') >= 3
        ORDER BY share_below_65 DESC NULLS LAST, home_site LIMIT 5""", params)
    row["verdicts"] = split
    row["worst_sites"] = [_decorate(s) for s in worst_sites]
    row["why"] = why_critical(row, national, split)
    row["source"] = "customer_scores · measured customers only in averages"
    if served:
        row["source"] += f" · no measured customer inside this imada: customers of the {len(served)} nearest site(s) that cover it"
    return row


def why_critical(zone, national, split):
    """Plain-language bullets, each tied to a figure (ported idea of buildWhyCritical)."""
    out = []
    if zone["share_below_65"] is not None and national["share_below_65"]:
        ratio = zone["share_below_65"] / national["share_below_65"]
        if ratio >= 1.3:
            out.append(f"{zone['share_below_65']} % of measured customers are below 65, "
                       f"{ratio:.1f}× the national rate ({national['share_below_65']} %).")
    top = max(split, key=lambda s: s["n"])
    if top["n"]:
        if top["verdict"] == "low_usage":
            out.append(f"Most customers below 65 here have a good experience but a little-used line "
                       f"({top['share']} %): a usage and offer matter, not a network one.")
        else:
            out.append(f"Probable cause for most unhappy customers: {VERDICT_LABEL[top['verdict']]} "
                       f"({top['share']} % of those below 65).")
    if zone.get("trend") is not None and zone["trend"] <= -2:
        out.append(f"Mean score fell {abs(zone['trend'])} points against the previous period.")
    if zone["coverage"] is not None and zone["coverage"] < 60:
        out.append(f"Only {zone['coverage']} % of customers are measured: read with care.")
    if not out:
        out.append("No figure stands out against the national level.")
    return out


def site_panel(site_code, f: Filters):
    panel = zone_panel("site", site_code, f)
    if not panel:
        return None
    site = query_one("SELECT * FROM dim_site WHERE site_code = ?", [site_code]) or {}
    panel.update(site=site, name=site_code)
    # Device concentration among unhappy customers: the "green but angry" signal
    panel["devices"] = query("""
        SELECT device_model, count(*) AS n FROM customer_scores
        WHERE home_site = ? AND state = 'measured' AND global < 65
        GROUP BY 1 ORDER BY n DESC, 1 LIMIT 3""", [site_code])
    return panel


USAGES = [("voice", "Voice", ["mobile"]), ("data", "Data", ["mobile", "maxbox"]),
          ("video", "Video", ["mobile", "maxbox"]), ("access", "Access", ["maxbox"])]


def _events():
    """Multi-day events of the M8 calendar (Ramadan, Eids, World Cup, summer); single days are too short to read weekly."""
    f = ROOT / "config" / "ai" / "events_calendar.csv"
    if not f.exists():
        return []
    out = []
    with f.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            a, b = date.fromisoformat(r["date_from"]), date.fromisoformat(r["date_to"])
            if b > a:
                out.append({"event": r["event"], "date_from": a, "date_to": b, "type": r["type"]})
    return out


def behaviour_timeline(f: Filters):
    """Mean behaviour score of the measured customers in scope, month by month, from behaviour_month. The score
    uses a 3-month window, so January and February (window still filling) are left out. Its last month is the
    behaviour the overview shows."""
    if "m_behaviour_month" not in available_tables():
        return {"rows": [], "note": "behaviour_month not built yet"}
    where, params = f.where("state = 'measured'")
    rows = query(f"""SELECT make_date(b.month // 100, b.month % 100, 1) AS week, round(avg(b.behaviour), 1) AS mean_score,
                            round(100.0 * avg((b.behaviour < 65)::INT), 1) AS share_below_65, count(*) AS measured, NULL AS event
                     FROM m_behaviour_month b JOIN (SELECT msisdn FROM customer_scores WHERE {where}) s USING (msisdn)
                     WHERE b.month >= 202603 GROUP BY 1 ORDER BY 1""", params)
    return {"rows": rows, "labels": {"score": "Behaviour", "share": "Customers below 65"}, "period": "month",
            "note": "Behaviour score of the measured customers each month (3-month window), March to November."}


def timeline(product=None):
    """National weekly series with event tags (timeline_national, D16). Empty until the table exists."""
    if "timeline_national" not in available_tables():
        return {"rows": [], "note": "timeline_national not built yet"}
    rows = query("""SELECT week, mean_score, share_below_65, measured, event FROM timeline_national
                    WHERE product = ? ORDER BY week""", ["all" if DATA_MODE == "real" else (product or "all")])
    if DATA_MODE == "real":
        # Flag the three lowest weeks of the network score found in the data (local minima).
        lows = sorted((r for i, r in enumerate(rows) if 0 < i < len(rows) - 1
                       and r["mean_score"] <= rows[i - 1]["mean_score"] and r["mean_score"] <= rows[i + 1]["mean_score"]),
                      key=lambda r: r["mean_score"])[:3]
        for r in lows:
            r["event"] = f"Low point: {r['mean_score']}"
        # dated events: D16's event_effects (official before / during / after), else the M8 calendar
        effects = query("SELECT * FROM m_event_effects ORDER BY date_from") if "m_event_effects" in available_tables() else []
        for e in (effects or _events()):
            for r in rows:
                if r["week"] <= e["date_from"] < r["week"] + timedelta(days=7):
                    r["event"] = e["event"] if not r["event"] else f"{e['event']} · {r['event']}"
                    break
        forecast = []
        if "m_timeline_national" in available_tables():  # D16: national forecast band, already averaged
            forecast = query("""SELECT date_trunc('week', date)::DATE AS week, round(avg(forecast_p10), 1) AS p10,
                                       round(avg(forecast_p50), 1) AS p50, round(avg(forecast_p90), 1) AS p90
                                FROM m_timeline_national WHERE is_forecast GROUP BY 1 ORDER BY 1""")
        elif "m_forecast_site_day" in available_tables():  # M8: P10 / P50 / P90 of each site, averaged per week
            forecast = query("""SELECT date_trunc('week', date)::DATE AS week, round(avg(p10), 1) AS p10,
                                       round(avg(p50), 1) AS p50, round(avg(p90), 1) AS p90, count(DISTINCT site_code) AS sites
                                FROM m_forecast_site_day GROUP BY 1 ORDER BY 1""")
        event_table = [{"event": e["event"], "date_from": e["date_from"], "date_to": e["date_to"],
                        "before": round(e["qos_before"], 1) if e["qos_before"] is not None else None,
                        "during": round(e["qos_during"], 1) if e["qos_during"] is not None else None,
                        "after": round(e["qos_after"], 1) if e["qos_after"] is not None else None,
                        "days_before": e["days_before_available"]} for e in effects]
        share_label = "Sites below 65" if "m_timeline_national" in available_tables() else "Sites below 80"
        return {"rows": rows, "events": event_table, "labels": {"score": "Network score", "share": share_label},
                "scope": "Network, all sites", "unit_share": "% of sites with a weekly network score under 80",
                "note": "Customer QoE exists only for the SmartCare window (22 Nov to 10 Dec); the year is shown with the network score of every site. Flags: dated events (approximate religious dates) and the worst weeks found in the data. A gap around an event is associated with it, not caused by it.",
                "forecast": forecast,
                "forecast_note": ("Dashed: M8 forecast of the network score for the next 4 weeks (P50), band P10 to P90. "
                                  "Backtest on 8 held-out weeks: error 1.5 to 1.7 points, below both simple references; "
                                  "about 85 % of days fall inside the band." if forecast
                                  else "The 4-week forecast band arrives with the degradation model (M8).")}
    return {"rows": rows, "labels": {"score": "Mean score", "share": "Below 65"}, "scope": "Measured customers",
            "forecast": [], "forecast_note": "The 4-week forecast band arrives with the degradation model (M8)."}


def dashboard(f: Filters):
    where, params = f.where()
    nat = _decorate(query_one(f"SELECT {AGG} FROM customer_scores WHERE {where}", params))
    parts = []
    for key, label in [("global", "Global"), ("qoe", "QoE"), ("qos", "QoS"), ("behaviour", "Behaviour")]:
        r = query_one(f"""
            SELECT round(avg({key}) FILTER (WHERE state = 'measured'), 1) AS score,
                   round(100.0 * count(*) FILTER (WHERE state = 'measured' AND {key} < 65)
                         / nullif(count(*) FILTER (WHERE state = 'measured'), 0), 1) AS share_below_65
            FROM customer_scores WHERE {where}""", params)
        parts.append({"key": key, "label": label, **r, "grid_label": grid_label(r["score"])})
    parts[0]["trend"] = nat.get("trend")
    matrix = query(f"""
        SELECT product,
               round(avg(global) FILTER (WHERE state = 'measured'), 1) AS global,
               round(avg(qoe) FILTER (WHERE state = 'measured'), 1) AS qoe,
               round(avg(qos), 1) AS qos, round(avg(behaviour), 1) AS behaviour,
               count(*) AS customers,
               round(100.0 * count(*) FILTER (WHERE state = 'measured') / nullif(count(*), 0), 1) AS coverage
        FROM customer_scores WHERE {where} GROUP BY product ORDER BY product""", params)
    # QoE per usage: a usage counts only where it was observed (never averaged as 0, never shown green).
    usages = []
    for u, label, lines in USAGES:
        r = query_one(f"""
            SELECT round(avg(qoe_{u}), 1) AS score, count(qoe_{u}) AS measured,
                   round(100.0 * count(*) FILTER (WHERE qoe_{u} < 65) / nullif(count(qoe_{u}), 0), 1) AS share_below_65,
                   count(*) FILTER (WHERE product IN ({",".join("'" + x + "'" for x in lines)})) AS eligible
            FROM customer_scores WHERE {where} AND state = 'measured'""", params)
        r["coverage"] = round(100 * r["measured"] / r["eligible"], 1) if r["eligible"] else None
        usages.append({"key": u, "label": label, "lines": lines, **r, "grid_label": grid_label(r["score"])})
    by_usage = query(f"""
        SELECT product, {", ".join(f"round(avg(qoe_{u}), 1) AS {u}, count(qoe_{u}) AS n_{u}" for u, _, _ in USAGES)}
        FROM customer_scores WHERE {where} AND state = 'measured' GROUP BY product ORDER BY product""", params)
    for m in matrix:
        m.update(next((b for b in by_usage if b["product"] == m["product"]), {}))
    return {
        "national": nat,
        "tiles": parts,
        "usages": usages,
        "matrix": matrix,
        "verdicts": verdict_split(f),
        "top_zones": list_zones("governorate", f)[:8],
    }
