#!/usr/bin/env python3
"""STATE HASH (read-only). One md5 per day per layer of the one-formula shadow store, so a replay can be compared with the snapshot before it:
rerun identity = the hash lines of the same day are identical before and after replaying that day with the same code and inputs.
Layers: final_hp_v2 (final_hp, cal_shift, confidence, score, edge, conf_tier), board_scored_v2 (final_hp, confidence, score, edge, kind, tier),
board_roi_v2 (hit_prob, hit_rate_est, roi, roi_floor, mult, breakeven, score_certified, score_roi, sample_n). Values rounded to 6 decimals.
Env: DATABASE_URL, AH_DATES (comma list), AH_TAG (label printed on every line). Prints AH|<tag>|<day>|<layer>|rows=N|md5=...
"""
import os
import psycopg

dates = [d for d in os.environ.get("AH_DATES", "").split(",") if d]
tag = os.environ.get("AH_TAG", "snap")
conn = psycopg.connect(os.environ["DATABASE_URL"])
conn.execute("SET statement_timeout = 0")
if os.environ.get("AH_ALL"):   # every day of final_hp_v2 (optionally AH_FROM / AH_TO), final_hp layer only, conf_tier excluded
    lo, hi = os.environ.get("AH_FROM", "2000-01-01"), os.environ.get("AH_TO", "2999-01-01")
    dates = [str(r[0]) for r in conn.execute("SELECT DISTINCT game_date FROM nba_score.final_hp_v2 WHERE game_date BETWEEN %s AND %s ORDER BY 1", (lo, hi)).fetchall()]
    ONLY_CORE = True
else:
    ONLY_CORE = False
R = lambda c: f"coalesce(round({c}::numeric,6)::text,'~')"
Q = {
    "final_hp": ("nba_score.final_hp_v2", "player_id::text||'|'||prop||'|'||line::text||'|'||side",
                 "||'|'||".join(R(c) for c in ["final_hp", "cal_shift", "confidence", "score", "edge"]) + "||'|'||coalesce(conf_tier::text,'~')||'|'||coalesce(cal_chain,'~')"),
    "board_scored": ("nba_score.board_scored_v2", "app||'|'||player_id::text||'|'||prop||'|'||line::text||'|'||side",
                     "||'|'||".join(R(c) for c in ["final_hp", "confidence", "score", "edge"]) + "||'|'||coalesce(kind::text,'~')||'|'||coalesce(tier::text,'~')"),
    "board_roi": ("nba_score.board_roi_v2", "app||'|'||player_id::text||'|'||prop||'|'||line::text||'|'||side",
                  "||'|'||".join(R(c) for c in ["hit_prob", "hit_rate_est", "roi", "roi_floor", "mult", "breakeven", "score_certified", "score_roi", "sample_n"])),
}
import hashlib
MONTH = {}
if ONLY_CORE:   # core columns only: conf_tier excluded (its cutpoints are a separate, fixed input)
    Q = {"final_hp": (Q["final_hp"][0], Q["final_hp"][1], "||'|'||".join(R(c) for c in ["final_hp", "cal_shift", "confidence", "score", "edge"]) + "||'|'||coalesce(cal_chain,'~')")}
for d in dates:
    for layer, (tab, key, val) in Q.items():
        n, h = conn.execute(f"SELECT count(*), md5(coalesce(string_agg(({key})||'='||({val}), ';' ORDER BY ({key}), ({val})),'')) FROM {tab} WHERE game_date=%s", (d,)).fetchone()
        if ONLY_CORE:
            MONTH.setdefault(d[:7], []).append((d, n, h))
        else:
            print(f"AH|{tag}|{d}|{layer}|rows={n}|md5={h}", flush=True)
if os.environ.get("AH_COLS"):
    for d in dates:
        for c in ["final_hp", "cal_shift", "confidence", "score", "edge", "conf_tier", "cal_chain", "baseline_hp"]:
            e = R(c) if c not in ("conf_tier", "cal_chain") else f"coalesce({c}::text,'~')"
            n, h = conn.execute(f"SELECT count(*), md5(coalesce(string_agg(({Q['final_hp'][1]})||'='||({e}), ';' ORDER BY ({Q['final_hp'][1]})),'')) FROM nba_score.final_hp_v2 WHERE game_date=%s", (d,)).fetchone()
            print(f"AH|{tag}|{d}|col:{c}|rows={n}|md5={h}", flush=True)
for m, v in sorted(MONTH.items()):
    print(f"AH|{tag}|month={m}|days={len(v)}|rows={sum(x[1] for x in v)}|md5={hashlib.md5(';'.join(f'{x[0]}:{x[1]}:{x[2]}' for x in v).encode()).hexdigest()}", flush=True)
    if os.environ.get("AH_VERBOSE"):
        for x in v:
            print(f"AH|{tag}|day={x[0]}|rows={x[1]}|md5={x[2]}", flush=True)
print("AH|DONE", flush=True)
