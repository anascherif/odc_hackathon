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

## `agg_zone_day`

Governorate and delegation x day x product x usage: QoE counts that can be re-summed to any day, week or month. Rows: 11,062.

| Column | Type |
|---|---|
| `gov_id` | VARCHAR |
| `deleg_id` | VARCHAR |
| `date` | DATE |
| `product` | VARCHAR |
| `usage` | VARCHAR |
| `customers` | BIGINT |
| `sessions` | DOUBLE |
| `thr_g` | DOUBLE |
| `thr_d` | DOUBLE |
| `thr_e` | DOUBLE |
| `lat_g` | DOUBLE |
| `lat_d` | DOUBLE |
| `lat_e` | DOUBLE |
| `rel_g` | DOUBLE |
| `rel_d` | DOUBLE |
| `rel_e` | DOUBLE |
| `con_g` | DOUBLE |
| `con_d` | DOUBLE |
| `con_e` | DOUBLE |
| `vthr_g` | DOUBLE |
| `vthr_d` | DOUBLE |
| `vthr_e` | DOUBLE |

## `bad_starts`

Customers who joined during the year: first-three-month measures, an unusualness score, the bad-start flag and its reasons. Rows: 32,344.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `first_month` | BIGINT |
| `offer_name` | VARCHAR |
| `months_seen` | BIGINT |
| `active_share` | DOUBLE |
| `data_3m` | DOUBLE |
| `data_month_share` | DOUBLE |
| `data_m3_vs_m1` | DOUBLE |
| `recharge_3m` | DOUBLE |
| `recharge_month_share` | DOUBLE |
| `churned_in_3m` | BIGINT |
| `contacts_3m` | DOUBLE |
| `unusual_score` | DOUBLE |
| `reasons` | VARCHAR |
| `bad_start` | BIGINT |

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

Churn probability for November per customer (T1 panel model on the October row), with the top reasons (JSON). Rows: 111,312.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `at_risk` | BIGINT |
| `churn_p` | DOUBLE |
| `churn_reasons` | VARCHAR |
| `churn_rank_pct` | DOUBLE |

## `complaint_check`

Each technical contact against the measurements of the 7 days before. Rows: 13,231.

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

## `complaint_flags`

Customer x month: multi-complainer (3 or more contacts of one family) and unresolved (same family two months running). Rows: 9,866.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `month` | BIGINT |
| `multi_complainer` | INTEGER |
| `unresolved` | INTEGER |

## `complaint_kpi_month`

Product x month: contacts, typed complaints by family, rates per 1,000 customers, multi-complainers, unresolved. Rows: 23.

| Column | Type |
|---|---|
| `product` | VARCHAR |
| `month` | BIGINT |
| `contacts` | BIGINT |
| `typed_complaints` | BIGINT |
| `technical` | BIGINT |
| `commercial` | BIGINT |
| `termination` | BIGINT |
| `untyped` | BIGINT |
| `customers_contacting` | BIGINT |
| `customers` | BIGINT |
| `contacts_per_1000` | DOUBLE |
| `technical_per_1000` | DOUBLE |
| `multi_complainers` | DOUBLE |
| `unresolved` | DOUBLE |

## `complaints`

One row per contact: family, where the family comes from (organisers, CRM, our model, or untyped), typology when known, measurement check. Rows: 118,058.

| Column | Type |
|---|---|
| `contact_id` | VARCHAR |
| `customer_ref` | VARCHAR |
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `creation_date` | TIMESTAMP |
| `month` | BIGINT |
| `family` | VARCHAR |
| `family_source` | VARCHAR |
| `typology` | VARCHAR |
| `check_result` | VARCHAR |
| `confirmed_by` | VARCHAR |
| `site_code` | VARCHAR |
| `gov_id` | VARCHAR |
| `gov_name` | VARCHAR |
| `deleg_id` | VARCHAR |
| `deleg_name` | VARCHAR |

## `customer_card`

**Read this for the scorecard.** `customer_scores` plus verdict, owner and action, December churn risk and reasons, priority in dinars, segment with its description and action, trajectory profile, bad-start flag, silent-sufferer flag. Rows: 229,593.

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
| `promise_gap` | DOUBLE |
| `received_median_kbps` | DOUBLE |
| `reference_kbps` | DOUBLE |
| `state` | VARCHAR |
| `global` | DOUBLE |
| `grid_label` | VARCHAR |
| `site_code` | VARCHAR |
| `gov_id` | VARCHAR |
| `gov_name` | VARCHAR |
| `deleg_id` | VARCHAR |
| `deleg_name` | VARCHAR |
| `verdict` | VARCHAR |
| `peer_qoe` | DOUBLE |
| `peers` | DOUBLE |
| `gap_to_peers` | DOUBLE |
| `device_brand` | VARCHAR |
| `device_model` | VARCHAR |
| `device_flagged` | INTEGER |
| `owner` | VARCHAR |
| `recommended_action` | VARCHAR |
| `churn_p` | DOUBLE |
| `can_churn_next_month` | BIGINT |
| `churn_reasons` | VARCHAR |
| `churn_rank_pct` | DOUBLE |
| `value_month_tnd` | DOUBLE |
| `value_is_assumed` | INTEGER |
| `gravity` | DECIMAL(2,1) |
| `priority_tnd` | DOUBLE |
| `segment` | VARCHAR |
| `segment_who` | VARCHAR |
| `segment_action` | VARCHAR |
| `complaint_risk_rank` | DOUBLE |
| `trajectory` | VARCHAR |
| `break_month` | BIGINT |
| `bad_start` | BIGINT |
| `bad_start_reasons` | VARCHAR |
| `silent_sufferer` | INTEGER |

## `customer_cell_rat`

Sessions of each customer per cell and technology (the twin uses it to know which sessions a 4G fix reaches). Rows: 1,906,166.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `cell` | VARCHAR |
| `rat` | VARCHAR |
| `sessions` | BIGINT |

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

## `customer_promise`

Promise gap per customer: median of (session throughput / reference). 1.0 = receives what customers on the same offer or technology typically receive. Rows: 146,610.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `speed_sessions` | BIGINT |
| `median_kbps` | DOUBLE |
| `reference_kbps` | DOUBLE |
| `promise_ratio` | DOUBLE |

## `customer_qoe`

QoE per customer over the whole session window, with every dimension note. Rows: 162,301.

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
| `promise_gap` | DOUBLE |
| `received_median_kbps` | DOUBLE |
| `reference_kbps` | DOUBLE |
| `state` | VARCHAR |
| `global` | DOUBLE |
| `grid_label` | VARCHAR |
| `site_code` | VARCHAR |

## `cx_kpi_pred`

Predictive CX KPIs per governorate and product: churn rate, technical complaints per 1,000, repeat rate. `kind` says whether a row is 'predicted against observed' or 'forecast'. Rows: 300.

| Column | Type |
|---|---|
| `kpi` | VARCHAR |
| `level` | VARCHAR |
| `zone` | VARCHAR |
| `product` | VARCHAR |
| `period` | VARCHAR |
| `kind` | VARCHAR |
| `customers` | DOUBLE |
| `predicted_value` | DOUBLE |
| `observed_value` | DOUBLE |
| `range_low` | DOUBLE |
| `range_high` | DOUBLE |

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

## `event_effects`

Each calendar event: mean network score in the 14 days before, during, and the 14 days after. An observed gap, not a learned effect. Rows: 15.

| Column | Type |
|---|---|
| `event` | VARCHAR |
| `type` | VARCHAR |
| `date_from` | DATE |
| `date_to` | DATE |
| `qos_during` | DOUBLE |
| `qos_before` | DOUBLE |
| `qos_after` | DOUBLE |
| `days_before_available` | BIGINT |

## `forecast_backtest`

Test weeks: national predicted against observed network score, per day and lead time. Rows: 224.

| Column | Type |
|---|---|
| `date` | TIMESTAMP |
| `lead` | INTEGER |
| `observed` | DOUBLE |
| `p10` | DOUBLE |
| `p50` | DOUBLE |
| `p90` | DOUBLE |
| `sites` | BIGINT |

## `forecast_backtest_site`

Test weeks: predicted against observed per site, day and lead time. Rows: 586,519.

| Column | Type |
|---|---|
| `site_code` | VARCHAR |
| `date` | TIMESTAMP |
| `lead` | INTEGER |
| `observed` | DOUBLE |
| `p10` | DOUBLE |
| `p50` | DOUBLE |
| `p90` | DOUBLE |

## `forecast_site_day`

Forecast of each site's network score for the next 28 days: low (P10), expected (P50), high (P90), and `at_risk` when the low end is under 65. Rows: 73,668.

| Column | Type |
|---|---|
| `site_code` | VARCHAR |
| `date` | TIMESTAMP |
| `lead` | INTEGER |
| `p10` | DOUBLE |
| `p50` | DOUBLE |
| `p90` | DOUBLE |
| `at_risk` | BIGINT |
| `ev_holiday` | BIGINT |

## `model_cards`

One row per model: what it predicts, how it was split, headline result next to its reference, and the full card as JSON. Rows: 11.

| Column | Type |
|---|---|
| `model` | VARCHAR |
| `name` | VARCHAR |
| `predicts` | VARCHAR |
| `split` | VARCHAR |
| `metric` | VARCHAR |
| `value` | DOUBLE |
| `reference` | DOUBLE |
| `reference_meaning` | VARCHAR |
| `note` | VARCHAR |
| `written_at` | VARCHAR |
| `card_json` | VARCHAR |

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

## `qoe_cell_daily`

QoE counts per cell, day, product and technology (input of the twin's transfer model). Rows: 762,651.

| Column | Type |
|---|---|
| `cell` | VARCHAR |
| `day` | DATE |
| `product` | VARCHAR |
| `rat` | VARCHAR |
| `sessions` | BIGINT |
| `customers` | BIGINT |
| `thr_e` | BIGINT |
| `thr_g` | BIGINT |
| `thr_d` | BIGINT |
| `thr_median_kbps` | DOUBLE |
| `lat_e` | BIGINT |
| `lat_g` | BIGINT |
| `lat_d` | BIGINT |
| `rel_e` | BIGINT |
| `rel_g` | BIGINT |
| `rel_d` | BIGINT |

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

## `qoe_formula_score`

**T3 final QoE score.** One row per customer of the T3 list: the note of every term of `config/qoe_formula.yaml` and the final `score`. Method: `docs/qoe_formula.md`. Rows: 109,465.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `note_outgoing_calls_user_side` | DOUBLE |
| `note_outgoing_calls_network_side` | DOUBLE |
| `note_hours_that_deliver` | DOUBLE |
| `note_session_delivery` | DOUBLE |
| `note_download_answered` | DOUBLE |
| `note_session_duration` | DOUBLE |
| `note_cell_stability` | DOUBLE |
| `note_packet_loss` | DOUBLE |
| `note_volume_per_connected_hour` | DOUBLE |
| `note_days_between_first_and_last` | DOUBLE |
| `note_hours_seen_per_day` | DOUBLE |
| `note_share_of_days_seen` | DOUBLE |
| `note_calls_released_by_network_platform` | DOUBLE |
| `note_outgoing_calls_in_november` | DOUBLE |
| `note_calls_in_november` | DOUBLE |
| `note_first_outgoing_call_day` | DOUBLE |
| `note_sessions_in_november` | DOUBLE |
| `note_first_data_day` | DOUBLE |
| `note_box_days_seen` | DOUBLE |
| `note_risk_and_silent_calls` | DOUBLE |
| `note_risk_and_no_outgoing` | DOUBLE |
| `note_risk_and_no_calls` | DOUBLE |
| `note_risk_and_silent_data` | DOUBLE |
| `note_risk_and_late_box` | DOUBLE |
| `note_bss_mobile_active_months_6` | DOUBLE |
| `note_bss_mobile_churn_events_so_far` | DOUBLE |
| `note_bss_mobile_churn_events_6` | DOUBLE |
| `note_bss_mobile_flag_30_lag3` | DOUBLE |
| `note_bss_mobile_incoming_contacts` | DOUBLE |
| `note_bss_mobile_flag_30_lag2` | DOUBLE |
| `note_bss_mobile_incoming_messages` | DOUBLE |
| `note_bss_mobile_total_contacts` | DOUBLE |
| `note_bss_mobile_total_in` | DOUBLE |
| `note_bss_mobile_cs_active` | DOUBLE |
| `note_bss_mobile_flag_30_lag4` | DOUBLE |
| `note_bss_mobile_recharge_cv` | DOUBLE |
| `note_bss_mobile_total_recharge` | DOUBLE |
| `note_bss_maxbox_data_cv` | DOUBLE |
| `note_bss_maxbox_suspended_share` | DOUBLE |
| `note_bss_maxbox_status_switches` | DOUBLE |
| `note_bss_maxbox_churn_events_so_far` | DOUBLE |
| `note_bss_maxbox_billed_months_6` | DOUBLE |
| `note_bss_maxbox_suspended_months_6` | DOUBLE |
| `note_bss_maxbox_ms_data` | DOUBLE |
| `note_bss_maxbox_ms_active` | DOUBLE |
| `note_bss_maxbox_flag_30` | DOUBLE |
| `note_bss_maxbox_churn_events_6` | DOUBLE |
| `note_bss_maxbox_pdv_customers` | DOUBLE |
| `note_bss_maxbox_flag_fact_lag4` | DOUBLE |
| `note_bss_maxbox_data_months_3` | DOUBLE |
| `note_bss_maxbox_flag_fact_lag3` | DOUBLE |
| `note_bss_maxbox_suspended_lag3` | DOUBLE |
| `note_bss_maxbox_active_months_3` | DOUBLE |
| `note_bss_maxbox_data_vs_max6` | DOUBLE |
| `note_bss_maxbox_churn_lag3` | DOUBLE |
| `note_bss_maxbox_total_usage_data_mean6` | DOUBLE |
| `note_bss_maxbox_total_usage_data_lag1` | DOUBLE |
| `note_risk_inactive_november` | DOUBLE |
| `note_risk_inactive_november_graded` | DOUBLE |
| `note_risk_back_in_december` | DOUBLE |
| `weight_measured` | DOUBLE |
| `score_absolute` | DOUBLE |
| `score` | DOUBLE |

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

## `qos_zone_day`

Governorate and delegation x day: network score, share of sites under 65, incident minutes. Covers 14 February to 10 December. Rows: 79,200.

| Column | Type |
|---|---|
| `gov_id` | VARCHAR |
| `deleg_id` | VARCHAR |
| `date` | DATE |
| `qos` | DOUBLE |
| `share_sites_below_65` | DOUBLE |
| `sites` | BIGINT |
| `incident_min` | DOUBLE |

## `quality_report`

Volumes, missing keys, duplicates, every join rate in both directions, geography matching, score coverage. Rows: 50.

| Column | Type |
|---|---|
| `section` | VARCHAR |
| `check` | VARCHAR |
| `total` | BIGINT |
| `matched` | DOUBLE |
| `rate_pct` | DOUBLE |
| `note` | VARCHAR |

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

Bad QoE, no contact in 3 months, churn risk in the top third. Rows: 1,864.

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

## `threshold_calibration`

Each threshold in force and the share of real events it classes good, degraded and bad. Rows: 42.

| Column | Type |
|---|---|
| `score` | VARCHAR |
| `scope` | VARCHAR |
| `indicator` | VARCHAR |
| `good_threshold` | VARCHAR |
| `degraded_threshold` | VARCHAR |
| `source` | VARCHAR |
| `events` | BIGINT |
| `pct_good` | DOUBLE |
| `pct_degraded` | DOUBLE |
| `pct_bad` | DOUBLE |

## `timeline_national`

One row per day: national network score, share of sites under 65, incident minutes, events of the day, then the 4-week forecast with its range (`is_forecast = 1`). Rows: 328.

| Column | Type |
|---|---|
| `date` | TIMESTAMP |
| `qos` | DOUBLE |
| `qos_unweighted` | DOUBLE |
| `share_sites_below_65` | DOUBLE |
| `sites` | BIGINT |
| `incident_min` | DOUBLE |
| `availability` | DOUBLE |
| `saturation` | DOUBLE |
| `coverage` | DOUBLE |
| `forecast_p10` | DOUBLE |
| `forecast_p50` | DOUBLE |
| `forecast_p90` | DOUBLE |
| `forecast_sites_at_risk` | DOUBLE |
| `is_forecast` | INTEGER |
| `events` | VARCHAR |

## `trajectories`

Usage trajectory profile per customer (named from cluster centres) and the month their pattern broke. Rows: 159,835.

| Column | Type |
|---|---|
| `msisdn` | VARCHAR |
| `product` | VARCHAR |
| `profile` | VARCHAR |
| `trend` | DOUBLE |
| `end_vs_start` | DOUBLE |
| `zero_share` | DOUBLE |
| `volatility` | DOUBLE |
| `sos_share` | DOUBLE |
| `break_month` | BIGINT |

## `triage`

One row per customer with QoE below 65: probable verdict and its evidence. Rows: 11,915.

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

