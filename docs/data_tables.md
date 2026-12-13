# Data tables

Real tables built by the `ai` branch. They live on the workspace `odc-data` under `/home/ubuntu/nv_data/marts/` (Parquet). Read them with DuckDB, read-only. This page is generated from the files by `scripts/describe_tables.py`.

Rules for every screen and every agent tool:

- Show `customer_ref`, never `msisdn`.
- Only rows with `state = 'measured'` enter averages and map colours.
- Mobile is a sample: show rates, not totals.
- Maxbox value uses an assumed monthly price (`config/offers.yaml`): label it as an assumption.
- Thresholds and weights are in `config/thresholds.yaml`.

## `agg_zone`

Map aggregates per level (national, governorate, delegation, site) and product (mobile, maxbox, all). Rows: 7,997.

| Column | Type |
|---|---|
| `level` | VARCHAR |
| `zone_id` | VARCHAR |
| `zone_name` | VARCHAR |
| `parent_id` | VARCHAR |
| `product` | VARCHAR |
| `customers` | BIGINT |
| `measured` | BIGINT |
| `partial` | BIGINT |
| `below_65` | BIGINT |
| `share_below_65` | DOUBLE |
| `mean_score` | DOUBLE |
| `qoe_measured` | BIGINT |
| `qoe_below_65` | BIGINT |
| `qoe_share_below_65` | DOUBLE |
| `mean_qoe` | DOUBLE |
| `mean_qos` | DOUBLE |
| `mean_behaviour` | DOUBLE |
| `mean_qoe_data` | DOUBLE |
| `mean_qoe_video` | DOUBLE |
| `mean_qoe_voice` | DOUBLE |
| `mean_qoe_access` | DOUBLE |
| `verdict_network` | BIGINT |
| `verdict_device` | BIGINT |
| `verdict_customer_side` | BIGINT |
| `verdict_undetermined` | BIGINT |
| `coverage` | DOUBLE |
| `bucket` | VARCHAR |

## `behaviour_month`

Behaviour score and its components per customer and month. Rows: 1,593,012.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `month` | BIGINT |
| `mi` | BIGINT |
| `ligne_pdt` | VARCHAR |
| `months_3` | BIGINT |
| `b_activity` | DECIMAL(4,1) |
| `b_usage` | DECIMAL(4,1) |
| `b_recharge` | DECIMAL(4,1) |
| `b_sos` | DECIMAL(4,1) |
| `b_options` | DECIMAL(4,1) |
| `b_complaints` | DECIMAL(4,1) |
| `multi_complainer` | INTEGER |
| `repeat_months` | INTEGER |
| `break_data` | INTEGER |
| `contacts_3` | DOUBLE |
| `behaviour` | DOUBLE |

## `churn_scores`

Churn probability for December per customer, with the top reasons (JSON). Rows: 109,465.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `at_risk` | BIGINT |
| `churn_p` | DOUBLE |
| `churn_reasons` | VARCHAR |
| `churn_rank_pct` | DOUBLE |

## `complaint_check`

Each technical contact against the measurements of the 7 days before. Rows: 13,179.

| Column | Type |
|---|---|
| `contact_id` | VARCHAR |
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `creation_date` | TIMESTAMP |
| `family_source` | VARCHAR |
| `qoe_7d` | DOUBLE |
| `sessions_7d` | DOUBLE |
| `qos_7d` | DOUBLE |
| `qos_min_7d` | DOUBLE |
| `incident_min_7d` | DOUBLE |
| `check_result` | VARCHAR |
| `confirmed_by` | VARCHAR |

## `customer_cell_sessions`

Cells each customer really used, with session counts. Rows: 1,752,592.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `cell` | VARCHAR |
| `sessions` | BIGINT |
| `dl_kb` | DOUBLE |
| `days` | BIGINT |

## `customer_device`

Most frequent device per customer. Rows: 150,281.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `device_brand` | VARCHAR |
| `device_model` | VARCHAR |
| `device_os` | VARCHAR |
| `device_models` | BIGINT |

## `customer_qoe`

QoE per customer over the whole SmartCare window, with every dimension note. Rows: 162,301.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `qoe_data` | DOUBLE |
| `qoe_video` | DOUBLE |
| `qoe_voice` | DOUBLE |
| `qoe_access` | DOUBLE |
| `data_throughput` | DOUBLE |
| `data_latency` | DOUBLE |
| `data_reliability` | DOUBLE |
| `data_continuity` | DOUBLE |
| `video_throughput` | DOUBLE |
| `video_no_stall` | DOUBLE |
| `voice_setup` | DOUBLE |
| `voice_delay` | DOUBLE |
| `voice_no_drop` | DOUBLE |
| `access_availability` | DOUBLE |
| `access_stability` | DOUBLE |
| `data_sessions` | DOUBLE |
| `video_sessions` | DOUBLE |
| `calls` | DOUBLE |
| `data_days` | BIGINT |
| `qoe` | DOUBLE |

## `customer_qoe_to_nov30`

Same, cut at 30 November (the segmentation task's rule). Rows: 29,705.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `qoe_data` | DOUBLE |
| `qoe_video` | DOUBLE |
| `qoe_voice` | DOUBLE |
| `qoe_access` | DOUBLE |
| `data_throughput` | DOUBLE |
| `data_latency` | DOUBLE |
| `data_reliability` | DOUBLE |
| `data_continuity` | DOUBLE |
| `video_throughput` | DOUBLE |
| `video_no_stall` | DOUBLE |
| `voice_setup` | DOUBLE |
| `voice_delay` | DOUBLE |
| `voice_no_drop` | DOUBLE |
| `access_availability` | DOUBLE |
| `access_stability` | DOUBLE |
| `data_sessions` | DOUBLE |
| `video_sessions` | DOUBLE |
| `calls` | DOUBLE |
| `data_days` | BIGINT |
| `qoe` | DOUBLE |

## `customer_scores`

**The central table.** One row per customer: behaviour, QoS, QoE, global score, state, grid label. Rows: 229,593.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `customer_ref` | VARCHAR |
| `product` | VARCHAR |
| `in_bss` | INTEGER |
| `type_offre` | VARCHAR |
| `offer_name` | VARCHAR |
| `prgname` | VARCHAR |
| `life_time` | DOUBLE |
| `is_new` | INTEGER |
| `contract_status` | VARCHAR |
| `last_month` | BIGINT |
| `home_site` | VARCHAR |
| `main_site` | VARCHAR |
| `sites_used` | BIGINT |
| `value_month` | DOUBLE |
| `behaviour` | DOUBLE |
| `b_activity` | DECIMAL(4,1) |
| `b_usage` | DECIMAL(4,1) |
| `b_recharge` | DECIMAL(4,1) |
| `b_sos` | DECIMAL(4,1) |
| `b_options` | DECIMAL(4,1) |
| `b_complaints` | DECIMAL(4,1) |
| `multi_complainer` | INTEGER |
| `repeat_months` | INTEGER |
| `contacts_3` | DOUBLE |
| `qos` | DOUBLE |
| `qos_source` | VARCHAR |
| `qoe` | DOUBLE |
| `qoe_data` | DOUBLE |
| `qoe_video` | DOUBLE |
| `qoe_voice` | DOUBLE |
| `qoe_access` | DOUBLE |
| `data_throughput` | DOUBLE |
| `data_latency` | DOUBLE |
| `data_reliability` | DOUBLE |
| `data_continuity` | DOUBLE |
| `video_throughput` | DOUBLE |
| `video_no_stall` | DOUBLE |
| `voice_setup` | DOUBLE |
| `voice_delay` | DOUBLE |
| `voice_no_drop` | DOUBLE |
| `access_availability` | DOUBLE |
| `access_stability` | DOUBLE |
| `data_sessions` | DOUBLE |
| `video_sessions` | DOUBLE |
| `calls` | DOUBLE |
| `data_days` | BIGINT |
| `state` | VARCHAR |
| `global` | DOUBLE |
| `grid_label` | VARCHAR |
| `site_code` | VARCHAR |

## `device_effects`

Device models: gap to same-cell peers, flagged or not. Rows: 1,478.

| Column | Type |
|---|---|
| `product` | VARCHAR |
| `device_model` | VARCHAR |
| `device_brand` | VARCHAR |
| `customers` | BIGINT |
| `sites` | BIGINT |
| `raw_gap` | DOUBLE |
| `effect` | DOUBLE |
| `flagged` | INTEGER |

## `dim_cell`

One row per cell, with its site. Rows: 59,127.

| Column | Type |
|---|---|
| `cell_name` | VARCHAR |
| `site_code` | VARCHAR |
| `techno` | VARCHAR |
| `bande` | VARCHAR |
| `active` | BIGINT |
| `site_from_name` | INTEGER |

## `dim_customer`

One row per BSS customer, latest month. `customer_ref` is the ID to show. Rows: 159,931.

| Column | Type |
|---|---|
| `customer_ref` | VARCHAR |
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `ligne_pdt` | VARCHAR |
| `type_offre` | VARCHAR |
| `offer_name` | VARCHAR |
| `prgname` | VARCHAR |
| `entity_type_name` | VARCHAR |
| `life_time` | DOUBLE |
| `contract_status` | VARCHAR |
| `flag_30` | DOUBLE |
| `home_site` | VARCHAR |
| `localisation` | VARCHAR |
| `first_month` | BIGINT |
| `last_month` | BIGINT |
| `months_observed` | BIGINT |
| `value_month` | DOUBLE |
| `is_new` | INTEGER |

## `dim_site`

One row per site, attached to a governorate and a delegation of the map. `geo_method` says how. `map_lon` / `map_lat` spread sites that share a point. Rows: 2,634.

| Column | Type |
|---|---|
| `site_code` | VARCHAR |
| `gouvernorat` | VARCHAR |
| `ville` | VARCHAR |
| `latitude` | DOUBLE |
| `longitude` | DOUBLE |
| `technos` | VARCHAR |
| `cellules_2g` | BIGINT |
| `cellules_3g` | BIGINT |
| `cellules_4g` | BIGINT |
| `cellules_5g` | BIGINT |
| `gov_id` | VARCHAR |
| `gov_name` | VARCHAR |
| `deleg_id` | VARCHAR |
| `deleg_name` | VARCHAR |
| `geo_method` | VARCHAR |
| `map_lon` | DOUBLE |
| `map_lat` | DOUBLE |

## `priority_customers`

Customer priority in dinars (displayed rule), with value, churn, gravity, verdict. Rows: 159,931.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `customer_ref` | VARCHAR |
| `product` | VARCHAR |
| `site_code` | VARCHAR |
| `offer_name` | VARCHAR |
| `state` | VARCHAR |
| `global` | DOUBLE |
| `qoe` | DOUBLE |
| `qos` | DOUBLE |
| `behaviour` | DOUBLE |
| `value_month_tnd` | DOUBLE |
| `value_is_assumed` | INTEGER |
| `churn_p` | DOUBLE |
| `at_risk` | BIGINT |
| `churn_reasons` | VARCHAR |
| `gravity` | DECIMAL(2,1) |
| `verdict` | VARCHAR |
| `priority_tnd` | DOUBLE |

## `priority_sites`

Site priority `P = N x G x (1 + Rec)`, cause, verdict counts, dinar view. Rows: 2,594.

| Column | Type |
|---|---|
| `site_code` | VARCHAR |
| `measured` | BIGINT |
| `n` | BIGINT |
| `g` | DOUBLE |
| `customers_priority_tnd` | DOUBLE |
| `qoe_below_65` | BIGINT |
| `verdict_network` | BIGINT |
| `verdict_customer_side` | BIGINT |
| `verdict_device` | BIGINT |
| `rec` | DOUBLE |
| `cause` | VARCHAR |
| `qos_window` | DOUBLE |
| `p` | DOUBLE |
| `p_tnd` | DOUBLE |
| `gov_name` | VARCHAR |
| `deleg_name` | VARCHAR |

## `qoe_access_daily`

Maxbox: hours seen and cells used per box and day. Rows: 854,584.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `day` | DATE |
| `hours_seen` | BIGINT |
| `cells` | BIGINT |
| `rats` | BIGINT |
| `sessions` | BIGINT |

## `qoe_data_daily`

Good / degraded / eligible counts per customer, day and usage (data, video). Any period is a re-sum. Rows: 1,933,295.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `day` | DATE |
| `usage` | VARCHAR |
| `sessions` | BIGINT |
| `dl_kb` | DOUBLE |
| `thr_e` | BIGINT |
| `thr_g` | BIGINT |
| `thr_d` | BIGINT |
| `vthr_e` | BIGINT |
| `vthr_g` | BIGINT |
| `vthr_d` | BIGINT |
| `lat_e` | BIGINT |
| `lat_g` | BIGINT |
| `lat_d` | BIGINT |
| `rel_e` | BIGINT |
| `rel_g` | BIGINT |
| `rel_d` | BIGINT |
| `con_e` | BIGINT |
| `con_g` | BIGINT |
| `con_d` | BIGINT |
| `stall_e` | BIGINT |
| `stall_g` | BIGINT |
| `stall_d` | BIGINT |

## `qoe_refs`

Frozen throughput references. Rows: 7.

| Column | Type |
|---|---|
| `product` | VARCHAR |
| `ref_key` | VARCHAR |
| `ref_kbps` | DOUBLE |
| `n` | BIGINT |

## `qoe_voice_daily`

Same for voice calls. Rows: 479,769.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `day` | DATE |
| `calls` | BIGINT |
| `setup_e` | BIGINT |
| `setup_g` | BIGINT |
| `delay_e` | BIGINT |
| `delay_g` | BIGINT |
| `delay_d` | BIGINT |
| `drop_e` | BIGINT |
| `drop_g` | BIGINT |

## `qos_cell_day`

Network score per cell and day, by family. Rows: 16,867,181.

| Column | Type |
|---|---|
| `cell` | VARCHAR |
| `date` | DATE |
| `techno` | VARCHAR |
| `site_code` | VARCHAR |
| `w` | DOUBLE |
| `availability` | DOUBLE |
| `saturation` | DOUBLE |
| `coverage` | DOUBLE |
| `qos` | DOUBLE |

## `qos_site_day`

Network score per site and day, probable cause, degraded KPIs, incident minutes. Rows: 777,152.

| Column | Type |
|---|---|
| `site_code` | VARCHAR |
| `date` | DATE |
| `users` | DOUBLE |
| `cells` | BIGINT |
| `incidents` | BIGINT |
| `incident_min` | DOUBLE |
| `availability` | DOUBLE |
| `saturation` | DOUBLE |
| `coverage` | DOUBLE |
| `qos` | DOUBLE |
| `probable_cause` | VARCHAR |
| `degraded_kpis` | VARCHAR |

## `qos_site_week`

Weekly site score, degraded flag and recurrence over 4 weeks. Rows: 114,024.

| Column | Type |
|---|---|
| `site_code` | VARCHAR |
| `week` | DATE |
| `qos` | DOUBLE |
| `bad_days` | BIGINT |
| `days` | BIGINT |
| `degraded` | INTEGER |
| `rec` | DOUBLE |

## `rca_site_day`

August to November: hours not normal per site and day, by family, from the hourly root-cause code. Rows: 299,432.

| Column | Type |
|---|---|
| `site_code` | VARCHAR |
| `date` | DATE |
| `bad_hours` | BIGINT |
| `saturation_hours` | BIGINT |
| `availability_hours` | BIGINT |
| `coverage_hours` | BIGINT |
| `main_rca` | VARCHAR |

## `silent_sufferers`

Bad QoE, no contact in 3 months, churn risk in the top third. Rows: 1,665.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `customer_ref` | VARCHAR |
| `product` | VARCHAR |
| `site_code` | VARCHAR |
| `qoe` | DOUBLE |
| `qos` | DOUBLE |
| `global` | DOUBLE |
| `offer_name` | VARCHAR |
| `value_month_tnd` | DOUBLE |
| `churn_p` | DOUBLE |
| `churn_rank_pct` | DOUBLE |
| `verdict` | VARCHAR |
| `priority_tnd` | DOUBLE |

## `site_quadrant`

Sites by network score and customer pain, with quadrant name. Rows: 2,595.

| Column | Type |
|---|---|
| `site_code` | VARCHAR |
| `measured` | BIGINT |
| `bad` | BIGINT |
| `pain_share` | DOUBLE |
| `mean_qoe` | DOUBLE |
| `v_network` | BIGINT |
| `v_customer_side` | BIGINT |
| `v_device` | BIGINT |
| `silent` | BIGINT |
| `qos` | DOUBLE |
| `cause` | VARCHAR |
| `gov_name` | VARCHAR |
| `deleg_name` | VARCHAR |
| `quadrant` | VARCHAR |

## `triage`

One row per customer with QoE below 65: probable verdict and its evidence. Rows: 10,637.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `customer_ref` | VARCHAR |
| `product` | VARCHAR |
| `site_code` | VARCHAR |
| `qoe` | DOUBLE |
| `qos` | DOUBLE |
| `qos_source` | VARCHAR |
| `contract_status` | VARCHAR |
| `b_activity` | DECIMAL(4,1) |
| `b_usage` | DECIMAL(4,1) |
| `peer_qoe` | DOUBLE |
| `peer_bad_share` | DOUBLE |
| `peers` | DOUBLE |
| `residual` | DOUBLE |
| `device_brand` | VARCHAR |
| `device_model` | VARCHAR |
| `device_effect` | DOUBLE |
| `device_customers` | BIGINT |
| `device_flagged` | INTEGER |
| `verdict` | VARCHAR |

