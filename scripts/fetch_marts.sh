#!/bin/sh
# Copy the real tables the app reads from the odc-data workspace into data/marts (git-ignored),
# then start the backend with DATA_MODE=real. Read-only on the workspace; bandwidth capped at 200 Mbit/s.
#
# Needs an SSH host "odc-data" (EC2 Instance Connect endpoint, like the other workspaces).
# kpi_site (the digital twin's input) is built on the workspace from slim/kpi_daily: see the note below.
set -e
cd "$(dirname "$0")/.."
mkdir -p data/marts data/models/cards
M=/home/ubuntu/nv_data/marts
FILES=""
for t in agg_zone behaviour_month churn_scores complaint_check customer_device customer_scores customer_qoe \
         device_effects dim_cell dim_customer dim_site priority_customers priority_sites qos_site_day \
         qos_site_week rca_site_day silent_sufferers site_quadrant triage qoe_refs; do
  FILES="$FILES odc-data:$M/$t.parquet"
done
scp -q -l 200000 $FILES data/marts/
scp -q -l 200000 odc-data:/home/ubuntu/nv_data/slim/complaints_meta.parquet data/marts/
scp -q 'odc-data:/home/ubuntu/nv_data/models/cards/*.json' data/models/cards/
echo "Copied to data/marts. Start the API with: DATA_MODE=real python -m uvicorn backend.main:app --port 8000"

# kpi_site: per site over the last 30 KPI days, 4G cells joined to sites through dim_cell
# (traffic-weighted PRB load and throughput, mean CQI, mean daily RRC users, most frequent band).
# Built with the workspace's DuckDB (/home/ubuntu/.venvs/odc-hackathon/bin/python) into /tmp, then copied:
#   scp odc-data:/tmp/kpi_site.parquet data/marts/kpi_site.parquet
