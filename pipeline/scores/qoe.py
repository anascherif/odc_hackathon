"""D8 · QoE per customer and usage over the SmartCare window (plan Part F0, F1).

note = 100 × (good + 0.5 × degraded) / eligible; usage = Σ note × weight over dimensions that
have eligible events (weights renormalised); customer QoE = weighted mean of evaluated usages
(mobile: data 50, voice 30, video 20; Maxbox: access 40, data 40, video 20).
A usage is evaluated only with enough evidence (20 data sessions, 5 calls, 5 video sessions);
otherwise it is "not evaluated" and does not enter the mean.

Latency uses round-trip time when the customer has ≥ 20 RTT sessions, else ``dl_delay_ms`` with
frozen cut-offs giving the same shares (plan F1 fallback).
Technology continuity: sessions on the best RAT this customer reached are good, one generation
below degraded, two or more below bad (Maxbox: NR good, EUTRAN degraded).
Maxbox access (proxy): availability = presence in the hours where the box is usually active
(sessions on at least half of its active days); stability = cell/RAT spread per day
(distinct cells + distinct RATs − 2 as a proxy for changes, ≤ 2 · 3–6 · > 6); relative
throughput = the data throughput note against the offer reference.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, step, write

UP = paths.SLIM / "up_agg"
VO = paths.SLIM / "voice_agg"
VIDEO_MIN_SESSIONS = 5


def note(g: str, d: str, e: str) -> str:
    return f"CASE WHEN {e} > 0 THEN 100.0 * ({g} + 0.5 * {d}) / {e} END"


def wmean(pairs: list[tuple[str, float]]) -> str:
    num = " + ".join(f"coalesce({w} * {x}, 0)" for x, w in pairs)
    den = " + ".join(f"{w} * ({x} IS NOT NULL)::INT" for x, w in pairs)
    return f"({num}) / nullif({den}, 0)"


def main() -> dict[str, int]:
    con = connect()
    q = thresholds()["qoe"]
    me = q["min_evidence"]
    wd, wv, wvo, wa = q["data"]["weights"], q["video_proxy"]["weights"], q["voice"]["weights"], q["access"]["weights"]
    uw = q["usage_weights"]
    st = q["access"]["changes_per_day"]
    out = {}
    with step("marts/qoe_customer"):
        out["qoe_customer"] = write(con, f"""
        WITH u AS (SELECT * FROM read_parquet('{UP}/up_counts/*/*.parquet', hive_partitioning = true)),
        agg AS (
            SELECT msisdn, product, usage, count(DISTINCT day) AS days, sum(sessions) AS sessions,
                   sum(thr_good) tg, sum(thr_degraded) td, sum(thr_eligible) te,
                   sum(lat_good) lg, sum(lat_degraded) ld, sum(lat_eligible) le,
                   sum(delay_good) dg, sum(delay_degraded) dd, sum(delay_eligible) de,
                   sum(rel_good) rg, sum(rel_degraded) rd, sum(rel_eligible) re,
                   sum(n_nr) nr, sum(n_eutran) eu, sum(n_utran) ut, sum(n_geran) ge,
                   sum(ratio_sum) / nullif(sum(thr_n), 0) AS mean_thr_ratio,
                   sum(thr_sum) / nullif(sum(thr_n), 0) AS mean_thr_kbps
            FROM u GROUP BY 1, 2, 3),
        dims AS (
            SELECT *,
              {note('tg', 'td', 'te')} AS n_thr,
              CASE WHEN le >= 20 THEN {note('lg', 'ld', 'le')} ELSE {note('dg', 'dd', 'de')} END AS n_lat,
              CASE WHEN le >= 20 THEN 'rtt' ELSE 'delay_fallback' END AS lat_source,
              {note('rg', 'rd', 're')} AS n_rel,
              CASE WHEN product = 'maxbox' THEN {note('nr', 'eu', 'sessions')}
                   WHEN nr > 0 THEN {note('nr', 'eu', 'sessions')}
                   WHEN eu > 0 THEN {note('eu', 'ut', 'sessions')}
                   WHEN ut > 0 THEN {note('ut', 'ge', 'sessions')} ELSE 100.0 END AS n_cont
            FROM agg),
        data AS (
            SELECT msisdn, product, sessions AS data_sessions, days AS data_days, n_thr, n_lat, lat_source, n_rel, n_cont,
                   mean_thr_ratio, mean_thr_kbps,
                   CASE WHEN sessions >= {me['data_sessions']} THEN
                     {wmean([('n_thr', wd['throughput']), ('n_lat', wd['latency']), ('n_rel', wd['reliability']), ('n_cont', wd['continuity'])])} END AS qoe_data
            FROM dims WHERE usage = 'data'),
        video AS (
            SELECT msisdn, sessions AS video_sessions, n_thr AS v_thr, n_rel AS v_rel, n_lat AS v_lat,
                   CASE WHEN sessions >= {VIDEO_MIN_SESSIONS} THEN
                     {wmean([('n_thr', wv['throughput']), ('n_rel', wv['reliability']), ('n_lat', wv['latency'])])} END AS qoe_video
            FROM dims WHERE usage = 'video'),
        voice AS (
            SELECT msisdn, sum(calls) AS calls,
                   {note('sum(setup_good)', 'sum(setup_degraded)', 'sum(setup_eligible)')} AS n_setup,
                   {note('sum(delay_good)', 'sum(delay_degraded)', 'sum(delay_eligible)')} AS n_delay,
                   {note('sum(drop_good)', 'sum(drop_degraded)', 'sum(drop_eligible)')} AS n_drop
            FROM read_parquet('{VO}/voice_counts.parquet') GROUP BY 1),
        voice_s AS (
            SELECT *, CASE WHEN calls >= {me['voice_calls']} THEN
                     {wmean([('n_setup', wvo['setup_success']), ('n_delay', wvo['setup_delay']), ('n_drop', wvo['no_drop'])])} END AS qoe_voice
            FROM voice),
        acc_h AS (SELECT msisdn, day, hour, cells, rats FROM read_parquet('{UP}/up_access/*/*.parquet', hive_partitioning = true)),
        box AS (SELECT msisdn, count(DISTINCT day) AS active_days FROM acc_h GROUP BY 1),
        hours AS (SELECT msisdn, hour, count(DISTINCT day) AS days_h FROM acc_h GROUP BY 1, 2),
        avail AS (
            SELECT h.msisdn, sum(h.days_h) AS av_good, sum(b.active_days) AS av_eligible
            FROM hours h JOIN box b USING (msisdn)
            WHERE b.active_days >= 2 AND h.days_h >= 0.5 * b.active_days GROUP BY 1),
        stab AS (
            SELECT msisdn,
                   count_if(ch <= {st['good']}) AS sg, count_if(ch > {st['good']} AND ch <= {st['bad']}) AS sd, count(*) AS se
            FROM (SELECT msisdn, day, greatest(0, max(cells) + max(rats) - 2) AS ch FROM acc_h GROUP BY 1, 2) GROUP BY 1),
        access AS (
            SELECT a.msisdn, a.av_good, a.av_eligible, {note('a.av_good', '0', 'a.av_eligible')} AS n_avail,
                   {note('s.sg', 's.sd', 's.se')} AS n_stab
            FROM avail a LEFT JOIN stab s USING (msisdn)),
        cust AS (
            SELECT coalesce(d.msisdn, v.msisdn) AS msisdn, coalesce(d.product, dc.product, 'mobile') AS product,
                   d.data_sessions, d.data_days, d.n_thr AS data_throughput, d.n_lat AS data_latency, d.lat_source,
                   d.n_rel AS data_reliability, d.n_cont AS data_continuity, d.mean_thr_ratio, d.mean_thr_kbps, d.qoe_data,
                   vi.video_sessions, vi.qoe_video,
                   v.calls, v.n_setup AS voice_setup, v.n_delay AS voice_delay, v.n_drop AS voice_drop, v.qoe_voice,
                   ac.av_eligible, ac.n_avail AS access_availability, ac.n_stab AS access_stability
            FROM data d
            FULL JOIN voice_s v USING (msisdn)
            LEFT JOIN video vi USING (msisdn)
            LEFT JOIN access ac USING (msisdn)
            LEFT JOIN read_parquet('{paths.mart('dim_customer')}') dc ON dc.msisdn = coalesce(d.msisdn, v.msisdn))
        SELECT *,
               CASE WHEN product = 'maxbox' AND data_sessions >= {me['data_sessions']} THEN
                 {wmean([('access_availability', wa['availability']), ('access_stability', wa['stability']), ('data_throughput', wa['throughput'])])} END AS qoe_access
        FROM cust""", paths.mart("qoe_customer"))
        # Customer QoE in a second step so it can use qoe_access.
        tmp = paths.MARTS / "qoe_customer_stage.parquet"
        paths.mart("qoe_customer").replace(tmp)
        out["qoe_customer"] = write(con, f"""
            SELECT *, round(CASE WHEN product = 'maxbox' THEN {wmean([('qoe_access', uw['maxbox']['access']), ('qoe_data', uw['maxbox']['data']), ('qoe_video', uw['maxbox']['video'])])}
                       ELSE {wmean([('qoe_data', uw['mobile']['data']), ('qoe_voice', uw['mobile']['voice']), ('qoe_video', uw['mobile']['video'])])} END, 1) AS qoe
            FROM read_parquet('{tmp}')""", paths.mart("qoe_customer"))
        tmp.unlink()
    print(con.execute(f"""SELECT product, count(*) n, count(qoe) evaluated, round(avg(qoe),1) mean, round(count_if(qoe < 65) / count(qoe), 3) below_65,
            round(avg(qoe_data),1) AS q_data, round(avg(qoe_voice),1) AS q_voice, round(avg(qoe_video),1) AS q_video, round(avg(qoe_access),1) AS q_access,
            count(qoe_video) n_video FROM read_parquet('{paths.mart('qoe_customer')}') GROUP BY 1""").df().to_string())
    return out


if __name__ == "__main__":
    main()
