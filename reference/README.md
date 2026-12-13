# Reference code (read-only)

Working code to read and port from. Do not edit or import from this folder: port what you need into `pipeline/`, `models/`, `simulation/`, `backend/` or `frontend/`.

| Folder | What it is |
|---|---|
| `cockpit/` | React cockpit with a drill-down map, FastAPI rule engine, Python simulator |
| `single_page/` | Single-page JavaScript app: drift monitor, timeline logic, exports |
| `forecast/` | A 6-day forecast script |

The map boundary files (`tunisia_governorates.geojson`, `tunisia_delegations.geojson`, `admin_registry.json`) are in `frontend/public/geo/`, where the app uses them.

`docs/tasks.md` and `docs/architecture.md` name the files to open for each task.
