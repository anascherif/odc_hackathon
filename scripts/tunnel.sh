#!/usr/bin/env bash
# Open the app served on the workspace at http://localhost:3000 (API on 8000).
exec ssh -N -L 3000:localhost:3000 -L 8000:localhost:8000 "${1:-odc-data}"
