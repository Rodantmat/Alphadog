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
R = lambda c: f"coalesce(round({c}::numeric,6)::text,'~')"
Q = {
    "final_hp": ("nba_score.final_hp_v2", "player_id::text||'|'||prop||'|'||line::text||'|'||side",
                 "||'|'||".join(R(c) for c in ["final_hp", "cal_shift", "confidence", "score", "edge"]) + "||'|'||coalesce(conf_tier::text,'~')||'|'||coalesce(cal_chain,'~')"),
    "board_scored": ("nba_score.board_scored_v2", "app||'|'||player_id::text||'|'||prop||'|'||line::text||'|'||side",
                     "||'|'||".join(R(c) for c in ["final_hp", "confidence", "score", "edge"]) + "||'|'||coalesce(kind::text,'~')||'|'||coalesce(tier::text,'~')"),
    "board_roi": ("nba_score.board_roi_v2", "app||'|'||player_id::text||'|'||prop||'|'||line::text||'|'||side",
                  "||'|'||".join(R(c) for c in ["hit_prob", "hit_rate_est", "roi", "roi_floor", "mult", "breakeven", "score_certified", "score_roi", "sample_n"])),
}
for d in dates:
    for layer, (tab, key, val) in Q.items():
        n, h = conn.execute(f"SELECT count(*), md5(coalesce(string_agg(({key})||'='||({val}), ';' ORDER BY ({key}), ({val})),'')) FROM {tab} WHERE game_date=%s", (d,)).fetchone()
        print(f"AH|{tag}|{d}|{layer}|rows={n}|md5={h}", flush=True)
if os.environ.get("AH_COLS"):
    for d in dates:
        for c in ["final_hp", "cal_shift", "confidence", "score", "edge", "conf_tier", "cal_chain", "baseline_hp"]:
            e = R(c) if c not in ("conf_tier", "cal_chain") else f"coalesce({c}::text,'~')"
            n, h = conn.execute(f"SELECT count(*), md5(coalesce(string_agg(({Q['final_hp'][1]})||'='||({e}), ';' ORDER BY ({Q['final_hp'][1]})),'')) FROM nba_score.final_hp_v2 WHERE game_date=%s", (d,)).fetchone()
            print(f"AH|{tag}|{d}|col:{c}|rows={n}|md5={h}", flush=True)
print("AH|DONE", flush=True)
