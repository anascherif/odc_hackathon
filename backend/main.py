"""NetVision API. Run: uvicorn backend.main:app --port 8000"""
import logging

from fastapi import FastAPI

from . import store
from .routers import read, twin, write

log = logging.getLogger("netvision")

app = FastAPI(title="NetVision CX Pulse API")
app.include_router(read.router)
app.include_router(write.router)
app.include_router(twin.router)


@app.on_event("startup")
def startup():
    try:
        store.init()
    except Exception as e:  # the read endpoints still work without Postgres
        log.warning("Postgres unavailable, actions and exports disabled: %s", e)
