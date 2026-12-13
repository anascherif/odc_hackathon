"""NetVision API. Run: uvicorn backend.main:app --port 8000"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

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

WRITES = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def guard(request: Request, call_next):
    # A cross-site page can send a POST with no Content-Type (fetch + Blob, no preflight), and FastAPI
    # would read it as JSON. Writes must say application/json, which a browser only sends after CORS allows it.
    if request.method in WRITES:
        ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if ctype != "application/json":
            return JSONResponse({"detail": "Content-Type must be application/json"}, status_code=415)
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Cache-Control", "no-store")  # customer data must not sit in shared caches
    return response

# the map's site layer and sectors are ~2 MB of JSON each: gzip makes them ~10x smaller over the network
app.add_middleware(GZipMiddleware, minimum_size=2048)

app.include_router(read.router)
app.include_router(write.router)
app.include_router(twin.router)
app.include_router(agent_router, prefix="/api")  # B9/B10 agent from the ai branch
