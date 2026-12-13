"""NetVision API. Run with ``python -m backend`` (see backend/__main__.py).

Every route lives under ``/api``. The frontend runs on a laptop and reaches
this process through an SSH tunnel on port 8000; Next.js rewrites ``/api/*``
here, so the browser sees one origin.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.deps import init_state, shutdown_state
from backend.routers import actions, customers, dashboard, health, meta, priorities, trust, zones


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_state()
    yield
    shutdown_state()


def create_app() -> FastAPI:
    app = FastAPI(title="NetVision CX Pulse API", version="0.1.0", lifespan=lifespan)
    # Only needed when the UI calls the API directly instead of via the Next.js rewrite.
    origins = os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])
    for module in (health, meta, zones, customers, dashboard, priorities, actions, trust):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
