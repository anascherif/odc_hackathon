"""Digital twin endpoints. Results are simulations: every response carries the label "Simulation, hypothesis"."""
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from simulation import twin

router = APIRouter(prefix="/api/twin")


class SimulateIn(BaseModel):
    site: str
    fix: str
    cost_tnd: Optional[float] = None


@router.get("/{site_code}")
def plan(site_code: str):
    return twin.plan(site_code)


@router.post("/simulate")
def simulate(s: SimulateIn):
    try:
        return twin.simulate(s.site, s.fix, s.cost_tnd)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
