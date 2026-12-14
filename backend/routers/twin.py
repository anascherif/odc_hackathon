"""Digital twin endpoints. Results are simulations: every response carries the label "Simulation, hypothesis"."""
from typing import Optional

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, Field

from simulation import twin

router = APIRouter(prefix="/api/twin")


class SimulateIn(BaseModel):
    site: str = Field(max_length=64)
    fix: str = Field(max_length=64)
    cost_tnd: Optional[float] = Field(None, ge=0, le=1e9)  # finite: inf would break the JSON answer


@router.get("/{site_code}")
def plan(site_code: str = Path(max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")):
    return twin.plan(site_code)


@router.post("/simulate")
def simulate(s: SimulateIn):
    try:
        return twin.simulate(s.site, s.fix, s.cost_tnd)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
