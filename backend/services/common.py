"""Filters, grid labels and buckets shared by every service."""
from dataclasses import dataclass, field, asdict
from typing import Optional

from ..deps import config

LEVELS = {  # level -> (id column, name column) in customer_scores; Map Tunisia's nesting, 2024 census
    "region": ("region_id", "region_name"),        # 7 economic regions
    "district": ("district_id", "district_name"),  # 5 districts (2023)
    "governorate": ("gov_id", "gouvernorat"),
    "delegation": ("deleg_id", "ville"),
    "imada": ("imada_id", "imada_name"),           # 2,083 imadas (sectors)
    "site": ("home_site", "home_site"),
}

PRESETS = {
    "high_value_device": {
        "name": "High-value customers, QoE below 65, device verdict",
        "sql": "verdict = 'device' AND qoe < 65 AND value_month >= (SELECT quantile_cont(value_month, 2/3) FROM customer_scores c2 WHERE c2.product = customer_scores.product)",
        "action": "Device or box replacement campaign",
    },
    "half_speed": {
        "name": "Receiving less than half of their plan speed",
        "sql": "promise_gap < 0.5",
        "action": "Proactive compensation or plan change",
    },
    "score_drop": {
        "name": "Global score fell by 15 points or more in a month",
        "sql": "global_prev - global >= 15",
        "action": "Retention call",
    },
    "bad_start": {
        "name": "New customers with a bad start",
        "sql": "bad_start",  # M10 detection in real mode (reasons on the card); new and below 65 on mock data
        "action": "Onboarding follow-up",
    },
    "silent": {
        "name": "Silent sufferers: QoE below 65, no complaint in 3 months, high churn risk",
        "sql": "is_silent",  # D15 flag in real mode; on mock data the same rule computed in the view
        "action": "Proactive care call before they leave",
    },
}


@dataclass
class Filters:
    product: Optional[str] = None
    gov: Optional[str] = None
    deleg: Optional[str] = None
    site: Optional[str] = None
    offer: Optional[str] = None
    verdict: Optional[str] = None
    state: Optional[str] = None
    score_min: Optional[float] = None
    score_max: Optional[float] = None
    is_new: Optional[bool] = None
    preset: Optional[str] = None
    q: Optional[str] = None
    # Same definitions as the agent's population filters (backend/agent/data.py), so an export the
    # agent previews is the export the user approves.
    value: Optional[str] = None        # "high": top third of monthly value within the product line
    churn_risk: Optional[str] = None   # "high": top 10 % of the churn ranking
    silent: Optional[bool] = None      # silent sufferers (D15)
    max_qoe: Optional[float] = None
    segment: Optional[str] = None      # M5 segment (S1_silent_line ... S8_open_case)
    imada: Optional[str] = None        # imada (sector) inside a delegation
    region: Optional[str] = None       # economic region (centre-est ...)
    district: Optional[str] = None     # district (district-1 ...)

    def __post_init__(self):
        # Filters arrive from query strings and JSON bodies: "" means unset, "true"/"false" are booleans.
        for k in self.__dataclass_fields__:
            if getattr(self, k) == "":
                setattr(self, k, None)
        for k in ("is_new", "silent"):
            if isinstance(getattr(self, k), str):
                setattr(self, k, getattr(self, k).lower() in ("true", "1", "yes"))
        for k in ("score_min", "score_max", "max_qoe"):
            v = getattr(self, k)
            if isinstance(v, str):
                setattr(self, k, float(v))

    def where(self, extra=None):
        """WHERE clause and parameters over customer_scores."""
        parts, params = ["1=1"], []
        for col, val in [("product", self.product), ("gov_id", self.gov), ("deleg_id", self.deleg),
                         ("imada_id", self.imada), ("region_id", self.region), ("district_id", self.district),
                         ("home_site", self.site), ("offer_name", self.offer), ("verdict", self.verdict),
                         ("state", self.state), ("segment", self.segment)]:
            if val:
                parts.append(f"{col} = ?")
                params.append(val)
        if self.score_min is not None:
            parts.append("global >= ?")
            params.append(self.score_min)
        if self.score_max is not None:
            parts.append("global < ?")
            params.append(self.score_max)
        if self.is_new is not None:
            parts.append("is_new = ?")
            params.append(self.is_new)
        if self.preset in PRESETS:
            parts.append(f"({PRESETS[self.preset]['sql']})")
        if self.max_qoe is not None:
            parts.append("qoe < ?")
            params.append(self.max_qoe)
        if self.value == "high":
            parts.append("""value_month >= (SELECT quantile_cont(v.value_month, 0.6667) FROM customer_scores v
                             WHERE v.product = customer_scores.product AND v.customer_ref IS NOT NULL)""")
        if self.churn_risk == "high":
            parts.append("churn_rank_pct >= 0.9")
        if self.silent:
            parts.append("is_silent")
        if self.q:
            parts.append("(customer_ref ILIKE ? OR home_site ILIKE ?)")
            params += [f"%{self.q}%", f"%{self.q}%"]
        if extra:
            parts.append(extra)
        return " AND ".join(parts), params

    def as_dict(self):
        return {k: v for k, v in asdict(self).items() if v not in (None, "")}


def grid_label(score):
    if score is None:
        return "Not evaluated"
    for lvl in config("thresholds")["grid"]["levels"]:
        if score >= lvl["min"]:
            return lvl["label"]
    return "Critical"


def bucket(share_pct):
    """Map colour bucket for a share (0–100) of measured customers below 65."""
    if share_pct is None:
        return "not_evaluated"
    for i, b in enumerate(config("thresholds")["map_buckets"]["buckets"]):
        if share_pct < b["max"] or i == 3:
            return ["lt10", "10to20", "20to35", "ge35"][i]


# SQL fragment: aggregate figures over a set of customers (measured only in averages)
AGG = """
    count(*)                                                        AS customers,
    count(*) FILTER (WHERE state = 'measured')                      AS measured,
    count(*) FILTER (WHERE state = 'measured' AND global < 65)      AS below_65,
    round(100.0 * count(*) FILTER (WHERE state = 'measured' AND global < 65)
          / nullif(count(*) FILTER (WHERE state = 'measured'), 0), 1) AS share_below_65,
    round(avg(global) FILTER (WHERE state = 'measured'), 1)         AS mean_score,
    round(avg(global_prev) FILTER (WHERE state = 'measured'), 1)    AS mean_prev,
    round(avg(qoe) FILTER (WHERE state = 'measured'), 1)            AS mean_qoe,
    round(avg(qos), 1)                                              AS mean_qos,
    round(avg(behaviour), 1)                                        AS mean_behaviour,
    -- the same two parts over the measured customers only, as the overview's cards count them
    round(avg(qos) FILTER (WHERE state = 'measured'), 1)            AS mean_qos_measured,
    round(avg(behaviour) FILTER (WHERE state = 'measured'), 1)      AS mean_behaviour_measured,
    round(100.0 * count(*) FILTER (WHERE state = 'measured') / nullif(count(*), 0), 1) AS coverage,
    round(sum(churn_p), 1)                                          AS churn_expected,
    round(100.0 * avg(churn_p), 2)                                  AS churn_rate,
    round(1000.0 * sum(complaints_3m) / nullif(count(*), 0), 1)     AS complaints_per_1000,
    round(1000.0 * count(*) FILTER (WHERE is_silent) / nullif(count(*), 0), 1) AS silent_per_1000,
    round(sum(priority_tnd), 0)                                     AS priority_tnd
"""
