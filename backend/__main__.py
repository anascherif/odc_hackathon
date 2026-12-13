"""Start the API: ``python -m backend [--port 8000]``.

Binds to 127.0.0.1 only: the API is reached through the SSH tunnel
(``ssh -L 8000:localhost:8000 odc-hackathon``), never exposed on the network.
"""

from __future__ import annotations

import argparse
import os

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="NetVision API")
    parser.add_argument("--host", default=os.environ.get("API_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("API_PORT", "8000")))
    parser.add_argument("--reload", action="store_true", help="auto-reload on code change (dev only)")
    args = parser.parse_args()
    uvicorn.run("backend.main:app", host=args.host, port=args.port, reload=args.reload, workers=1)


if __name__ == "__main__":
    main()
