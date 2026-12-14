#!/usr/bin/env bash
# Prepare a workspace: Python packages and the shared data folder.
set -euo pipefail
PY="${PY:-$HOME/.venvs/odc-hackathon/bin/python}"
DATA="${NV_DATA_DIR:-$HOME/nv_data}"
# LightGBM needs the OpenMP runtime, which the workspace image does not ship.
dpkg -s libgomp1 >/dev/null 2>&1 || sudo apt-get install -y -q libgomp1
"$PY" -m pip install --quiet -r "$(dirname "$0")/../requirements.txt"
mkdir -p "$DATA"/{raw,slim,marts,mock,models,tmp,logs}
"$PY" - <<'PYEOF'
import importlib
for name in ("duckdb", "pandas", "pyarrow", "boto3", "yaml", "sklearn", "lightgbm"):
    m = importlib.import_module(name)
    print(f"{name:10s} {getattr(m, '__version__', '?')}")
PYEOF
echo "data folder: $DATA"
df -h "$DATA" | tail -1
