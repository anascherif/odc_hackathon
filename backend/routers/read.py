"""Read endpoints: meta, health, dashboard, zones, sites, customers, priorities, insights, trust."""
import threading
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import audit, store
from ..deps import DATA_MODE, available_tables, config, query
from ..services import compare as compare_svc
from ..services import customers, drift as drift_svc, insights, model_cards, proofs, zones
from ..services import formulas as formulas_svc
from ..services.common import LEVELS, PRESETS, Filters

router = APIRouter(prefix="/api")


def filters(product: Optional[str] = None, gov: Optional[str] = None, deleg: Optional[str] = None,
            site: Optional[str] = None, offer: Optional[str] = None, verdict: Optional[str] = None,
            state: Optional[str] = None, score_min: Optional[float] = None, score_max: Optional[float] = None,
            is_new: Optional[bool] = None, preset: Optional[str] = None, q: Optional[str] = Query(None, max_length=80),
            value: Optional[str] = None, churn_risk: Optional[str] = None, silent: Optional[bool] = None,
            max_qoe: Optional[float] = None, segment: Optional[str] = None,
            imada: Optional[str] = Query(None, max_length=40), region: Optional[str] = Query(None, max_length=40),
            district: Optional[str] = Query(None, max_length=40)) -> Filters:
    return Filters(product, gov, deleg, site, offer, verdict, state, score_min, score_max, is_new, preset, q,
                   value, churn_risk, silent, max_qoe, segment, imada=imada, region=region, district=district)


@router.get("/health")
def health():
    return {"status": "ok", "data_mode": DATA_MODE, "tables": available_tables(), "db": store.ping()}


def _segments():
    """M5 segments with their description and action (config/ai/segments.yaml), when the model has run."""
    from ..deps import ROOT
    f = ROOT / "config" / "ai" / "segments.yaml"
    if DATA_MODE != "real" or not f.exists():
        return []
    import yaml
    segs = yaml.safe_load(f.read_text(encoding="utf-8")).get("segments", {})
    return [{"id": k, "name": k.split("_", 1)[1].replace("_", " ").capitalize(), **v} for k, v in segs.items()]


@router.get("/meta")
def meta():
    return {
        "data_mode": DATA_MODE,
        "period": "SmartCare 22 Nov – 10 Dec" if DATA_MODE == "real" else "Mock period",
        "products": [{"id": "mobile", "label": "Mobile"}, {"id": "maxbox", "label": "Maxbox"}],
        "offers": [r["offer_name"] for r in query("SELECT DISTINCT offer_name FROM customer_scores ORDER BY 1")],
        "governorates": query("""SELECT DISTINCT gov_id AS id, gouvernorat AS name
                                 FROM customer_scores ORDER BY name"""),
        "verdicts": ["network", "device", "customer_side", "undetermined"],
        "presets": [{"id": k, "name": v["name"], "action": v["action"]} for k, v in PRESETS.items()],
        "grid": config("thresholds")["grid"],
        "segments": _segments(),
    }


@router.get("/dashboard")
def dashboard(f: Filters = Depends(filters)):
    return zones.dashboard(f)


@router.get("/sites/sectors")
def site_sectors():
    return {"rows": zones.site_sectors()}


@router.get("/sites/{site_code}")
def site(site_code: str, f: Filters = Depends(filters)):
    """The site panel (architecture section 5); the same as /zones/site/{site_code}."""
    panel = zones.site_panel(site_code, f)
    if not panel:
        raise HTTPException(404, "No customer on this site for these filters")
    return panel


@router.get("/sites/{site_code}/customers")
def site_customers(site_code: str, f: Filters = Depends(filters), sort: str = "priority",
                   limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    """The site's customers, pseudonymised (customer_ref only, never the msisdn hash)."""
    f.site = site_code
    return customers.list_customers(f, sort, limit, offset)


@router.get("/compare")
def compare(a: str = Query(..., max_length=60), b: str = Query("national", max_length=60), f: Filters = Depends(filters)):
    """Two zones side by side: a and b are 'national' or '<level>:<id>', e.g. governorate:TN31."""
    res, err = compare_svc.compare(a, b, f)
    if err:
        raise HTTPException(400 if "must be" in err else 404, err)
    return res


@router.get("/drift")
def drift(f: Filters = Depends(filters), lead: Optional[int] = Query(None, ge=1, le=28), alerts_only: bool = False,
          limit: int = Query(50, ge=1, le=500)):
    """B11: predicted against observed network score per site, with its alert flag."""
    return drift_svc.drift(f, lead, alerts_only, limit)


@router.get("/predictive")
def predictive(f: Filters = Depends(filters)):
    return insights.predictive(f)


@router.get("/timeline")
def national_timeline(product: Optional[str] = None):
    return zones.timeline(product)


@router.get("/owners")
def owners(by: str = "below", f: Filters = Depends(filters)):
    """Who owns the problem, for one card of the overview (see zones.OWNER_SPLITS)."""
    return zones.owner_split(f, by)


@router.get("/timeline/behaviour")
def behaviour_timeline(f: Filters = Depends(filters)):
    """Behaviour of the measured customers, month by month (the overview's Behaviour card, over the year)."""
    return zones.behaviour_timeline(f)


@router.get("/proof/{metric}")
def proof(metric: str, f: Filters = Depends(filters)):
    p = proofs.proof(metric, f)
    if not p:
        raise HTTPException(404, f"No proof for {metric}")
    return p


@router.get("/zones")
def zone_list(level: str = "governorate", f: Filters = Depends(filters)):
    if level not in LEVELS:
        raise HTTPException(400, f"level must be one of {list(LEVELS)}")
    return {"level": level, "filters": f.as_dict(), "rows": zones.list_zones(level, f)}


@router.get("/zones/{level}/{zone_id}")
def zone_panel(level: str, zone_id: str, f: Filters = Depends(filters)):
    if level not in LEVELS:
        raise HTTPException(400, f"level must be one of {list(LEVELS)}")
    panel = zones.site_panel(zone_id, f) if level == "site" else zones.zone_panel(level, zone_id, f)
    if not panel:
        raise HTTPException(404, "No customer in this zone for these filters")
    return panel


@router.get("/customers")
def customer_list(f: Filters = Depends(filters), sort: str = "priority",
                  limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    return customers.list_customers(f, sort, limit, offset)


@router.get("/customers/{ref}")
def customer_card(ref: str):
    c = customers.card(ref)
    if not c:
        raise HTTPException(404, f"No customer {ref}")
    return c


ACTION_ROWS = 50  # the twin runs five fixes per site: the recommended action is attached to the top rows only


_TWIN_LOCK = threading.Lock()  # the startup warm-up and a request must not run the twin at the same time


def _with_actions(res):
    """B5: each top site carries the twin's cheapest working fix (simulation, hypothesis) and why."""
    from simulation import twin
    names = {x["id"]: x["name"] for x in config("fix_catalog")["fixes"]}
    for i, r in enumerate(res["rows"]):
        if i >= ACTION_ROWS:
            r["action"] = None
            continue
        try:
            with _TWIN_LOCK:
                p = twin.plan(r["site_code"])
        except Exception:  # a site the twin cannot read keeps its rank; its action stays unknown
            r["action"] = None
            continue
        rec = p.get("recommended")
        r["action"] = {"fix": rec, "name": names.get(rec, rec), "reason": p.get("reason")} if rec or p.get("reason") else None
        best = next((x for x in p.get("fixes", []) if x["fix"]["id"] == rec), None)
        if r["action"] and best:  # what the fix buys: customers back above 65 (mid case) out of those it targets, and its cost
            c = best["customers"]
            r["action"].update(helped=c["helped"]["mid"], helped_low=c["helped"]["low"], helped_high=c["helped"]["high"],
                               target=c.get("network_below_65"),
                               cost_tnd=best["cost_tnd"], capex=bool(best["fix"].get("capex")))
    res["action_note"] = (f"Recommended fix from the digital twin for the top {ACTION_ROWS} sites: the cheapest fix that lifts "
                          "half of the network-impacted customers above 65. Simulation, hypothesis.")
    return res


@router.get("/priorities/sites")
def priority_sites(f: Filters = Depends(filters), by: str = "p", limit: int = Query(20, ge=1, le=500),
                   actions: bool = True):
    res = insights.priority_sites(f, limit, by)
    return _with_actions(res) if actions else res


@router.get("/priorities/customers")
def priority_customers(f: Filters = Depends(filters), limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    """Customers ranked by the displayed rule, with each term of it so the rank can be checked by hand."""
    res = customers.list_customers(f, "priority", limit, offset)
    for r in res["rows"]:
        g = customers.gravity(r["qoe"])
        r["terms"] = {"value_12m": r["value_month"] and round(12 * r["value_month"], 1), "churn_p": r["churn_p"],
                      "gravity": g, "qoe": r["qoe"]}
    res["gravity_rule"] = "Gravity from QoE: 0 at 80 or more, 0.5 from 65, 1 from 50, 2 below 50 (the brief's grid)"
    return res


@router.get("/priorities/segments")
def priority_segments(f: Filters = Depends(filters)):
    """Which segment to target: the M5 segments with their numbers and their action."""
    names = {s["id"]: s for s in _segments()}
    rows = customers.segments_to_target(f)
    for r in rows:
        s = names.get(r["segment"], {})
        r.update(name=s.get("name") or r["segment"], who=s.get("who"), action=s.get("action"))
    return {"rows": rows, "rule": "Ranked by money at risk = sum over the segment of value over 12 months × churn probability × (1 + gravity)",
            "source": "customer_scores, segment_risk (M5), config/ai/segments.yaml"}


@router.get("/quadrant")
def quadrant(f: Filters = Depends(filters)):
    return insights.quadrant(f)


@router.get("/insights/complaints")
def complaint_insights(f: Filters = Depends(filters)):
    return insights.complaints(f)


@router.get("/fixes")
def fixes():
    return config("fix_catalog")["fixes"]


@router.get("/quality")
def quality():
    return insights.quality()


@router.get("/formulas")
def formulas():
    return formulas_svc.formulas()


@router.get("/models")
def models():
    """Model cards written by the AI track (data/models/cards/*.json), summarised for the Trust screen."""
    return {"models": model_cards.summaries(),
            "note": "Cards are written by the training scripts; figures are on held-out periods or folds, never on training rows."}


@router.get("/audit")
def audit_log(limit: int = Query(100, ge=1, le=1000)):
    return audit.tail(limit)
