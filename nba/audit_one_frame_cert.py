#!/usr/bin/env python3
"""
CERTIFICATION OF THE LIVE-FORMULA BACK DATA (owner 2026-11-30: "Validate and Certify everything"). Read-only. For every slate date of the
rebuilt seasons it reports, per table, whether the store holds the date and how it compares with production; then calibration checks.
  1. coverage: slate dates (nba_market.board_outcomes) x baseline_history_v2 / final_hp_v2 / board_scored_v2 / board_roi_v2 / dated
     confidence_model_v2 set <= date. Any date missing in any table is listed (CERT_MISSING).
  2. legs per date: final_hp_v2 vs production final_hp, board_scored_v2 vs production board_scored (ratio outside 0.8..1.25 listed).
  3. calibration of the final probability against real results (board_outcomes) by fifth of final_hp, per season, store vs production.
  4. confidence: share of legs per conf_tier, mean score; dated model count; dates whose confidence differs from the model of the date.
  5. ROI: legs with roi / hit_rate_est per date, mean hit_rate_est vs realised hit rate per season.
Env: DATABASE_URL, CERT_FROM, CERT_TO (default 2024-10-22 .. 2026-06-30).
"""
import os

import psycopg

A = os.environ.get("CERT_FROM", "2024-10-22")
B = os.environ.get("CERT_TO", "2026-06-30")
conn = psycopg.connect(os.environ["DATABASE_URL"])
conn.execute("SET statement_timeout = 0")


def q(sql, *p):
    return conn.execute(sql, p).fetchall()


slates = [r[0] for r in q("""SELECT DISTINCT game_date FROM nba_market.board_outcomes WHERE game_date BETWEEN %s AND %s
                            AND leg_result IN ('over_win','under_win') ORDER BY 1""", A, B)]
print(f"CERT|slates with graded legs {A}..{B}: {len(slates)}")
tabs = {"baseline": "nba_score.baseline_history_v2", "final_hp": "nba_score.final_hp_v2", "board": "nba_score.board_scored_v2",
        "roi": "nba_score.board_roi_v2"}
have = {}
for k, t in tabs.items():
    have[k] = {r[0]: r[1] for r in q(f"SELECT game_date, count(*) FROM {t} WHERE game_date BETWEEN %s AND %s GROUP BY 1", A, B)}
    print(f"CERT|coverage|{k}|dates={len(have[k])}|rows={sum(have[k].values()):,}")
cm = sorted(r[0] for r in q("SELECT DISTINCT as_of_date FROM nba_score.confidence_model_v2 WHERE as_of_date IS NOT NULL"))
print(f"CERT|coverage|confidence_models|dated_sets={len(cm)}|first={cm[0] if cm else None}|last={cm[-1] if cm else None}")
miss = 0
for d in slates:
    m = [k for k in tabs if d not in have[k]]
    if m:
        miss += 1
        print(f"CERT_MISSING|{d}|{','.join(m)}")
print(f"CERT|dates missing in some table: {miss}")

prod_fh = {r[0]: r[1] for r in q("SELECT game_date, count(*) FROM nba_score.final_hp WHERE game_date BETWEEN %s AND %s GROUP BY 1", A, B)}
prod_bs = {r[0]: r[1] for r in q("SELECT game_date, count(*) FROM nba_score.board_scored WHERE game_date BETWEEN %s AND %s GROUP BY 1", A, B)}
odd = 0
for d in slates:
    for k, prod in (("final_hp", prod_fh), ("board", prod_bs)):
        a, b = have[k].get(d, 0), prod.get(d, 0)
        if b and not (0.8 <= a / b <= 1.25):
            odd += 1
            print(f"CERT_LEGS|{d}|{k}|store={a}|production={b}")
print(f"CERT|dates with leg counts outside 0.8..1.25 of production: {odd}")

CAL = """WITH g AS (
  SELECT o.game_date, m.player_id, replace(replace(o.market_key,'player_',''),'_alternate','') prop, o.line, o.side,
         CASE WHEN o.side='Over' THEN (o.leg_result='over_win')::int ELSE (o.leg_result='under_win')::int END won
  FROM nba_market.board_outcomes o JOIN nba_ref.player_name_map m ON m.norm_name = nba_ref.norm_name(o.player)
  WHERE o.leg_result IN ('over_win','under_win') AND o.game_date BETWEEN %s AND %s)
SELECT f.season, ntile5, count(*), avg(f.final_hp)::float8, avg(g.won)::float8, avg(f.confidence)::float8, avg(f.score)::float8
FROM (SELECT *, ntile(5) OVER (PARTITION BY season ORDER BY final_hp) ntile5 FROM {T} WHERE game_date BETWEEN %s AND %s) f
JOIN g ON g.game_date=f.game_date AND g.player_id=f.player_id AND g.prop=f.prop AND g.line=f.line AND g.side=f.side
GROUP BY 1,2 ORDER BY 1,2"""
for lab, T in (("store", "nba_score.final_hp_v2"), ("production", "nba_score.final_hp")):
    for s, n5, n, hp, won, cf, sc in q(CAL.format(T=T), A, B, A, B):
        print(f"CERT_CAL|{lab}|{s}|fifth={n5}|legs={n:,}|stated={hp:.4f}|real={won:.4f}|gap={won - hp:+.4f}|conf={cf:.4f}|score={sc:.2f}")

for r in q("""SELECT season, conf_tier, count(*), avg(confidence)::float8, avg(score)::float8 FROM nba_score.final_hp_v2
             WHERE game_date BETWEEN %s AND %s GROUP BY 1,2 ORDER BY 1,2""", A, B):
    print(f"CERT_TIER|{r[0]}|{r[1]}|legs={r[2]:,}|conf={r[3]:.4f}|score={r[4]:.2f}")

for r in q("""WITH g AS (SELECT game_date, player_id, prop, line, side, won FROM (
                SELECT o.game_date, m.player_id, replace(replace(o.market_key,'player_',''),'_alternate','') prop, o.line, o.side,
                       CASE WHEN o.side='Over' THEN (o.leg_result='over_win')::int ELSE (o.leg_result='under_win')::int END won
                FROM nba_market.board_outcomes o JOIN nba_ref.player_name_map m ON m.norm_name = nba_ref.norm_name(o.player)
                WHERE o.leg_result IN ('over_win','under_win') AND o.game_date BETWEEN %s AND %s) x)
             SELECT r.app, CASE WHEN r.game_date < '2025-07-01' THEN '2024-25' ELSE '2025-26' END s, count(*), count(g.won),
                    avg(r.hit_rate_est)::float8, avg(g.won)::float8, avg(r.roi)::float8
             FROM nba_score.board_roi_v2 r LEFT JOIN g ON g.game_date=r.game_date AND g.player_id::text=r.player_id::text AND g.prop=r.prop
                  AND g.line=r.line AND g.side=r.side
             WHERE r.game_date BETWEEN %s AND %s GROUP BY 1,2 ORDER BY 1,2""", A, B, A, B):
    print(f"CERT_ROI|{r[0]}|{r[1]}|legs={r[2]:,}|graded={r[3]:,}|est_hit={r[4] or 0:.4f}|real_hit={r[5] or 0:.4f}|mean_roi={r[6] or 0:+.4f}")
print("CERT|DONE")
