#!/usr/bin/env python3
"""BASELINE IDENTITY (read-only): baseline_history (production) vs baseline_history_v2 (shadow), every day. The baseline/classification layer is upstream of
calibration and must be the same in both stores. Per day: row count and md5 over the full key and every value column (numerics rounded to 6 d.p.).
Prints only days that differ (BI|DIFF|...), then per-season totals and BI|OVERALL PASS/FAIL. Env: DATABASE_URL, BI_FROM, BI_TO (default 2024-10-22 .. 2026-12-02)."""
import os
import psycopg

A, B = os.environ.get("BI_FROM", "2024-10-22"), os.environ.get("BI_TO", "2026-12-02")
conn = psycopg.connect(os.environ["DATABASE_URL"])
conn.execute("SET statement_timeout = 0")
N = lambda c: f"coalesce(round({c}::numeric,6)::text,'~')"
T = lambda c: f"coalesce({c}::text,'~')"
KEY = "||'|'||".join([T("player_id"), T("game_id"), T("prop"), T("period"), N("line"), T("ladder_offset")])
VAL = "||'|'||".join([N("anchor"), N("p_more"), N("p_less"), N("p_raw"), T("role_tier"), T("var_band"), T("used_emp"), T("ladder_steps"), T("recipe"), N("proj_min"), N("rate36"), T("season")])
SQL = "SELECT game_date, count(*), md5(string_agg(({k})||'='||({v}), ';' ORDER BY ({k}), ({v}))) FROM nba_score.{t} WHERE game_date BETWEEN %s AND %s GROUP BY 1"
p = {r[0]: (r[1], r[2]) for r in conn.execute(SQL.format(k=KEY, v=VAL, t="baseline_history"), (A, B)).fetchall()}
s = {r[0]: (r[1], r[2]) for r in conn.execute(SQL.format(k=KEY, v=VAL, t="baseline_history_v2"), (A, B)).fetchall()}
days = sorted(set(p) | set(s))
bad = 0
for d in days:
    if p.get(d) != s.get(d):
        bad += 1
        print(f"BI|DIFF|{d}|production={p.get(d)}|shadow={s.get(d)}", flush=True)
print(f"BI|days production={len(p)} shadow={len(s)} union={len(days)}|rows production={sum(x[0] for x in p.values()):,} shadow={sum(x[0] for x in s.values()):,}")
print(f"BI|OVERALL|{'PASS' if bad == 0 else 'FAIL'}|differing days={bad}")
