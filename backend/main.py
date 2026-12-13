"""NetVision API. Run: uvicorn backend.main:app --port 8000"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import store
from .agent.router import router as agent_router
from .routers import read, twin, write

log = logging.getLogger("netvision")


@asynccontextmanager
async def lifespan(_app):
    try:
        store.init()
    except Exception as e:  # the read endpoints still work without Postgres
        log.warning("Postgres unavailable, actions and exports disabled: %s", e)
        store.close()
    yield
    store.close()


app = FastAPI(title="NetVision CX Pulse API", lifespan=lifespan)
app.include_router(read.router)
app.include_router(write.router)
app.include_router(twin.router)
app.include_router(agent_router, prefix="/api")  # B9/B10 agent from the ai branch
