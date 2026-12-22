"""Round 10 (extra-methods/ops). READ-ONLY replay of the builder v3.7 plan() on board_roi dates + empty-pool diagnostics + stake summary.
Env: DATES=2026-12-22,2026-12-21,...  (default = DEFAULT list)   DIAG=1 (per-stage pool diagnostics)   NOHIER=1 (skip hier model sets SHXH/SHXN)
Uses nba/final_slips_build.py as is (plan() = the exact live logic). History caveats printed in the header: qualify() reads ALL legs_graded (incl. days after the replayed date,
so qualified-bucket sets are in-sample), x_online_avail has no rows for old dates (availability veto not replayed), pp_run needs a pp_board_row run before the board build.
"""
import os, sys, collections, datetime, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg
import final_slips_build as B

DEFAULT = "2026-12-22,2026-12-21,2026-12-20,2026-12-18,2026-12-16,2026-12-14,2026-12-02,2026-11-29,2026-11-27,2026-11-18,2026-11-04,2026-11-02,2026-10-28,2026-10-23"
DATES = [datetime.date.fromisoformat(x) for x in os.environ.get("DATES", DEFAULT).split(",") if x]
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
conn.execute("SET default_transaction_read_only = on"); conn.execute("SET statement_timeout = 0")
if os.environ.get("NOHIER"):
    B.hier_model = lambda conn, d, k=150.0: (_ for _ in ()).throw(RuntimeError("NOHIER"))
NAMES = [sp["name"] for sp in B.SPECS]
print("R10|header|qualify() history = all legs_graded (+live) incl. later days => qualified buckets in-sample; availability veto not replayed for old dates; PP needs a pp_board_row run <= board build")
res = {}
for d in DATES:
    bt = conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
    games = conn.execute("select count(*) from nba_calendar.games where game_date=%s", (d,)).fetchone()[0]
    logs = []
    rows, st = B.plan(conn, d, bt, log=logs.append)
    cnt = collections.Counter(r[0] for r in rows)
    res[d] = (games, cnt, st, logs)
    ud_all = sum(len(L) for L in B.board_legs(conn, d, "underdog", None).values())
    ud_reg = sum(len(L) for L in B.board_legs(conn, d, "underdog", B.RL).values())
    print(f"R10|day|{d}|games={games}|board_built={bt}|ud_legs_all={ud_all}|ud_legs_reg_lower={ud_reg}|slips_total={len(rows)}|" + "|".join(f"{n}={cnt.get(n, 0)}" for n in NAMES))
    pr = {k: v for k, v in st.items() if k.startswith("UDBR_") or k in ("avail_vetoed_unique_legs",)}
    print(f"R10|counters|{d}|{dict(pr)}")
    for s in logs:
        if "|UDBR|" in s or "|UDHR|" in s or "|UD2|" in s or "|UD4|" in s:
            print(f"R10|stage|{d}|{s}")
    if os.environ.get("DIAG"):
        # UDBR stage-1 pool anatomy: board -> placeable -> qualified rank cut -> distinct players/teams -> slips
        team = B.team_map(conn, d); names = B.names_map(conn); flags = B.ud_flags(conn, d)
        raw = B.board_legs(conn, d, "underdog", B.RL)
        raw_n = sum(len(L) for L in raw.values()); raw_pl = {c["pid"] for L in raw.values() for c in L}
        cl = collections.Counter(); unv = 0; kept = {}
        for b, L in raw.items():
            for c in L:
                r = B.ud_reason(flags, names.get(c["pid"]), c["prop"], c["line"])
                if r: cl[r] += 1
                else:
                    if r is None: unv += 1
                    kept.setdefault(b, []).append(c)
        kept_n = sum(len(v) for v in kept.values()); kept_pl = {c["pid"] for v in kept.values() for c in v}
        print(f"R10|diag|{d}|UD regular+lower legs={raw_n} players={len(raw_pl)} | removed prediction={cl['prediction']} hide={cl['hide']} | placeable={kept_n} (unverified kept {unv}) players={len(kept_pl)} teams={len({team.get(p) for p in kept_pl})}")
        for size, ns, T, RK, key in B.SPECS[0]["stages"]:
            qb, pv = B.qualify_full(conn, "underdog", B.RL, T, RK, False)
            cands = []
            for b, L in B.board_legs(conn, d, "underdog", B.RL, lambda pid, prop, line: not B.ud_reason(flags, names.get(pid), prop, line)).items():
                r = qb.get(b)
                if r: cands += L[:r]
            pl = {c["pid"] for c in cands}; tm = {team.get(p) for p in pl}
            print(f"R10|diag|{d}|UDBR stage {size}x{ns} T={T} RK={RK}: qualified_buckets={len(qb)} placeable_cands={len(cands)} distinct_players={len(pl)} distinct_teams={len(tm)}")

# ---- summary tables ----
print("R10|summary|slips per set per day")
hdr = "date|games|" + "|".join(NAMES)
print("R10|tbl|" + hdr)
for d, (g, cnt, st, logs) in res.items():
    print(f"R10|tbl|{d}|{g}|" + "|".join(str(cnt.get(n, 0)) for n in NAMES))
full = [d for d, v in res.items() if v[0] >= 10]
mx = {sp["name"]: sum(ns for _, ns, *_ in sp["stages"]) for sp in B.SPECS}
print(f"R10|full-slate days (>=10 games): {len(full)} {[str(x) for x in full]}")
print("R10|tbl2|set|app|role|stake|max_slips|mean_slips_full|median|min|max|days_zero|mean_fill_pct|max_exposure_u|expected_exposure_u")
tot_max = tot_exp = 0.0; prim_exp = prim_max = 0.0
for sp in B.SPECS:
    n = sp["name"]; xs = [res[d][1].get(n, 0) for d in full] or [0]
    m = statistics.mean(xs); stake = sp["stake"]
    me = mx[n] * stake; ee = m * stake
    tot_max += me; tot_exp += ee
    if sp["role"] == "PRIMARY": prim_max += me; prim_exp += ee
    print(f"R10|tbl2|{n}|{sp['app']}|{sp['role']}|{stake}|{mx[n]}|{m:.2f}|{statistics.median(xs):.1f}|{min(xs)}|{max(xs)}|{sum(1 for x in xs if x == 0)}|{100 * m / mx[n]:.0f}|{me:.2f}|{ee:.2f}")
print(f"R10|exposure|primary max={prim_max:.2f}u expected={prim_exp:.2f}u | all sets max={tot_max:.2f}u expected={tot_exp:.2f}u (stake>0 sets only count; SL5/FL5 stake 0)")
