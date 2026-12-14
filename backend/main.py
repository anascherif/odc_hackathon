"""NetVision API. Run: uvicorn backend.main:app --port 8000"""
import logging
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from . import store
from .agent.router import router as agent_router
from .routers import read, twin, write

log = logging.getLogger("netvision")


def _warm_priorities():
    """Run the digital twin for the sites the Priorities page opens on (both rankings), once, in the background:
    a cold twin takes about 2 s a site, so the first visitor would otherwise wait a minute. Results are cached."""
    try:
        from .services import insights
        from .services.common import Filters
        for by in ("p", "tnd"):
            read._with_actions(insights.priority_sites(Filters(), 30, by))
        log.info("Priorities warmed: twin plans cached for the top sites")
    except Exception as e:  # warming is a convenience: the page still works, only slower on the first visit
        log.warning("Priorities warm-up skipped: %s", e)


@asynccontextmanager
async def lifespan(_app):
    try:
        store.init()
    except Exception as e:  # the read endpoints still work without Postgres
        log.warning("Postgres unavailable, actions and exports disabled: %s", e)
        store.close()
    if os.getenv("NV_WARM", "1") == "1" and "PYTEST_CURRENT_TEST" not in os.environ:
        threading.Thread(target=_warm_priorities, name="warm-priorities", daemon=True).start()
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

# The API has no login and relies on being reached only from this machine. A page on another site can
# point its own host name at 127.0.0.1 (DNS rebinding) and then read the answers as same-origin, so only
# answer requests addressed to a host we know. NV_ALLOWED_HOSTS adds names for another deployment.
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "::1"] + [
    h.strip() for h in os.environ.get("NV_ALLOWED_HOSTS", "").split(",") if h.strip()]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

app.include_router(read.router)
app.include_router(write.router)
app.include_router(twin.router)
app.include_router(agent_router, prefix="/api")  # B9/B10 agent from the ai branch
