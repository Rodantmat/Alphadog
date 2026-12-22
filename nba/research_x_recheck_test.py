#!/usr/bin/env python3
"""TEST (extra round 5) - final_slips_build.grade() after final_slips_recheck, on a SEPARATE table nba_research.x_final_slips_test (never nba_score.final_slips).
Part G: grade() payout grid on synthetic slips built from real player_game_log rows (2026-12-14): every (structure, voids, hits) cell vs an independent expectation
        written from the app help pages (UD flex steps one entry down per void, PP drops one tier, <2 legs refund), + push, void_risk leg, unsupported prop.
Part A: AUTO gating (label_for windows, once-per-label idempotence) via NOW replay.
Part E: end-to-end: seed test table with the real 2026-12-21 builder rows, run final_slips_recheck.py (TBL=test, FORCEOUT test hook), then grade() through a shim
        that points the builder's table name to the test table; verifies legs updated, legs_orig preserved, constraints, grade uses the re-checked legs.
Prints TEST| lines; exit code 1 on any FAIL."""
import os, sys, json, subprocess, itertools, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg
import final_slips_build as B

TB = "nba_research.x_final_slips_test"
FAILS = []
def check(name, ok, detail=""):
    print(f"TEST|{'PASS' if ok else 'FAIL'}|{name}|{detail}", flush=True)
    if not ok: FAILS.append(name)

class Shim:
    """routes the builder's hard-coded table name to the test table (grade() only uses conn.execute)."""
    def __init__(self, c): self.c = c
    def execute(self, sql, params=None):
        sql = sql.replace("nba_score.final_slips", TB)
        return self.c.execute(sql) if params is None else self.c.execute(sql, params)

def ddl(conn):
    conn.execute(f"drop table if exists {TB}")
    conn.execute(f"create table {TB} (like nba_score.final_slips including all)")
    conn.execute(f"alter table {TB} add column if not exists legs_orig jsonb")
    conn.execute(f"alter table {TB} add column if not exists recheck jsonb")

M0, M1, M2 = 1.7857142857142856, 1.9464285714285714, 1.9285714285714286
UDF = {3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}}      # from help pages (round 3 T3)
PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}}

def expect(app, size, outs, ms):
    """outs: list of 'H','M','V' (void/push) per leg, ms: UD mult/1.7857 per leg. Independent of builder code."""
    live = [i for i, o in enumerate(outs) if o != "V"]; n = len(live); h = sum(1 for i in live if outs[i] == "H")
    if n < 2: return 0.0
    mm_all = 1.0; mm_hit = 1.0
    for i in live:
        mm_all *= ms[i]
        if outs[i] == "H": mm_hit *= ms[i]
    if app == "underdog":
        if n == 2: return (3.5 * mm_all if h == 2 else 0.0) - 1.0     # 2-pick Standard (also: 3F with one void / 4F with two voids)
        if size == 2: return -1.0
        tab = UDF[n]; return tab.get(h, 0.0) * (mm_all if h == n else mm_hit) - 1.0
    if n == 2: return (3.0 if h == 2 else 0.0) - 1.0                  # PP: 3F -> 2 Power
    return PPF[n].get(h, 0.0) - 1.0

def part_g(conn):
    TD = "2026-12-14"
    pl = conn.execute("select replace(player_id,'nba_',''), pts from nba_stats.player_game_log where game_date=%s and min>=15 order by player_id limit 60", (TD,)).fetchall()
    check("G0 seed players", len(pl) >= 20, f"{len(pl)} players on {TD}")
    ddl(conn); cases = []; k = 0
    for app, size in [("underdog", 2), ("underdog", 4), ("prizepicks", 5), ("sleeper", 5), ("fliff", 5)]:
        for v in range(0, size + 1):
            for h in range(0, size - v + 1):
                outs = ["H"] * h + ["M"] * (size - v - h) + ["V"] * v
                # rotate so void/miss/hit positions vary, and give UD legs different multipliers
                rot = (k % size); outs = outs[rot:] + outs[:rot]
                ms = [([M0, M1, M2, M0][i % 4] / 1.7857) for i in range(size)] if app == "underdog" else [1.0] * size
                legs = []
                for i, o in enumerate(outs):
                    pid, pts = pl[(k * 5 + i) % len(pl)]; pts = float(pts)
                    mult = ([M0, M1, M2, M0][i % 4]) if app == "underdog" else None
                    if o == "H": line = pts - 0.5
                    elif o == "M": line = pts + 0.5
                    else: pid = f"99{k:03d}{i}"; line = 10.5      # no game-log row -> void (DNP / scratched)
                    legs.append(dict(pid=pid, prop="points", side="Over", line=float(line), mult=mult, lt="regular", hre=.55, sr=50.0, team=f"nba_{pid}"))
                    if o == "V" and i % 2 == 1: legs[-1]["void_risk"] = "out"
                cand = f"G_{app[:2]}{size}_v{v}h{h}"
                conn.execute(f"insert into {TB}(game_date,app,cand,structure,legs,stake,status) values(%s,%s,%s,%s,%s,1,'pending')",
                             (TD, app, cand, ("S" if (app == "underdog" and size == 2) else "F") + str(size), json.dumps(legs)))
                cases.append((cand, app, size, outs, ms)); k += 1
    # push (line == stat) must void; unsupported prop must go to void_review
    pid, pts = pl[0]; pts = float(pts); base = [dict(pid=pl[i][0], prop="points", side="Over", line=float(pl[i][1]) - 0.5, mult=M0, lt="regular", team=f"nba_{i}") for i in range(1, 5)]
    pushleg = dict(pid=pid, prop="points", side="Over", line=float(pts), mult=M0, lt="regular", team="nba_0")
    conn.execute(f"insert into {TB}(game_date,app,cand,structure,legs,stake,status) values(%s,'underdog','G_push','F4',%s,1,'pending')", (TD, json.dumps([pushleg] + base[:3])))
    cases.append(("G_push", "underdog", 4, ["V", "H", "H", "H"], [M0 / 1.7857] * 4))
    bad = dict(base[0], prop="dunks")
    conn.execute(f"insert into {TB}(game_date,app,cand,structure,legs,stake,status) values(%s,'underdog','G_badprop','F4',%s,1,'pending')", (TD, json.dumps([bad] + base[1:4])))
    B.grade(Shim(conn))
    bad_n = 0
    res = {c: (st, p, hh, vv) for c, st, p, hh, vv in conn.execute(f"select cand,status,profit,hits,voids from {TB}")}
    for cand, app, size, outs, ms in cases:
        st, p, hh, vv = res[cand]; e = expect(app, size, outs, ms)
        ok = st == "graded" and p is not None and abs(p - e) < 1e-9 and vv == outs.count("V") and hh == outs.count("H")
        if not ok: bad_n += 1; print(f"TEST|DETAIL|{cand}|status={st}|profit={p}|expected={e}|hits={hh}|voids={vv}|outs={''.join(outs)}")
    check("G1 payout grid (void x hit cells, 5 structures)", bad_n == 0, f"{len(cases)} cells, {bad_n} mismatches")
    check("G2 unsupported prop -> void_review", res["G_badprop"][0] == "void_review", str(res["G_badprop"]))

def part_a(conn):
    import final_slips_recheck as R
    exp = {None: None, 0: None, 7.9: None, 8: 30, 44.9: 30, 45: 60, 74.9: 60, 75: 120, 94.9: 120, 95: 120, 150: 120, 150.1: None, 400: None}
    bad = [(m, R.label_for(m), e) for m, e in exp.items() if R.label_for(m) != e]
    check("A1 label_for windows", not bad, str(bad))

def run_rc(env):
    e = dict(os.environ); e.update(env); e["TBL"] = TB
    r = subprocess.run([sys.executable, "-u", os.path.join(os.path.dirname(os.path.abspath(__file__)), "final_slips_recheck.py")], env=e, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

def seed_real(conn, d="2026-12-21"):
    ddl(conn)
    conn.execute(f"""insert into {TB}(game_date,app,cand,structure,legs,stake,payout_note,board_built_at,status)
        select game_date,app,cand,structure,legs,stake,payout_note,board_built_at,'pending' from nba_score.final_slips
        where game_date=%s and cand ~ '^(UD2|UD4|PP5|SL5|FL5)_[0-9]+$'""", (d,))
    return conn.execute(f"select count(*) from {TB}").fetchone()[0]

def part_e(conn):
    D = "2026-12-21"
    n = seed_real(conn, D); check("E0 seeded real 12-21 builder rows into test table", n >= 8, f"{n} rows")
    orig = {c: l for c, l in conn.execute(f"select cand, legs from {TB}")}
    # --- AUTO gating
    rc, out = run_rc(dict(AUTO="1", NOW="2026-12-21T12:00:00Z")); check("A2 AUTO far before tip is a no-op", rc == 0 and "to_process=0" in out and "to_process=1" not in out, out.strip().splitlines()[-1] if out.strip() else "")
    rc, out = run_rc(dict(AUTO="1", NOW="2026-12-21T23:05:00Z", DRY="1")); lines = [l for l in out.splitlines() if "to_process=" in l]
    check("A3 AUTO 55 min before tip processes slips (dry)", rc == 0 and any("to_process=0" not in l for l in lines), "; ".join(lines)[:300])
    rc, out = run_rc(dict(AUTO="1", NOW="2026-12-21T23:05:00Z")); lines = [l for l in out.splitlines() if "to_process=" in l]
    processed = [int(l.split("to_process=")[1].split("|")[0]) for l in lines]
    check("A4 AUTO run writes recheck log", rc == 0 and sum(processed) > 0, "; ".join(lines)[:300])
    rc, out = run_rc(dict(AUTO="1", NOW="2026-12-21T23:07:00Z")); lines = [l for l in out.splitlines() if "to_process=" in l]
    check("A5 same label twice is skipped (idempotent)", rc == 0 and lines and all("to_process=0" in l for l in lines), "; ".join(lines)[:300])
    rc, out = run_rc(dict(AUTO="1", NOW="2026-12-22T04:00:00Z")); lines = [l for l in out.splitlines() if "to_process=" in l]
    check("A6 AUTO after all tips is a no-op", rc == 0 and lines and all("to_process=0" in l for l in lines), "; ".join(lines)[:300])
    # --- manual forced Out
    ud4 = orig.get("UD4_1"); ud2 = orig.get("UD2_1")
    f1 = ud4[0]["pid"] if ud4 else None; f2 = ud2[0]["pid"] if ud2 else None
    force = ",".join(x for x in (f1, f2) if x)
    rc, out = run_rc(dict(RECHECK_T="120", DATE=D, FORCEOUT=force)); print(out[-3500:])
    check("E1 recheck run ok", rc == 0, f"rc={rc}")
    now = {c: (l, lo, rcg) for c, l, lo, rcg in conn.execute(f"select cand, legs, legs_orig, recheck from {TB}")}
    changed = [c for c in now if now[c][0] != orig[c]]   # any leg change incl. void_risk flag (no replacement available)
    check("E2 forced-Out legs replaced (or flagged void_risk when no replacement exists) in every slip that held them", all(f not in [x["pid"] for x in now[c][0]] or any(x.get("void_risk") for x in now[c][0] if x["pid"] == f)
          for c in now for f in force.split(",") if f), f"changed slips={changed}")
    check("E3 legs_orig preserved only for changed slips and equal to the original legs", all((now[c][1] == orig[c]) if c in changed else (now[c][1] is None) for c in now), "")
    # constraints
    byapp = collections.defaultdict(list)
    for c, a, l in conn.execute(f"select cand, app, legs from {TB}"): byapp[a].append((c, l))
    okc = True; why = []
    for app, L in byapp.items():
        cnt = collections.Counter(x["pid"] for c, l in L for x in l)
        if any(v > B.CAP for v in cnt.values()): okc = False; why.append(f"{app} cap")
        for c, l in L:
            if len({x["pid"] for x in l}) != len(l) or len({x.get("team") for x in l}) != len(l): okc = False; why.append(f"{c} dup player/team")
        for (c1, l1), (c2, l2) in itertools.combinations(L, 2):
            if len({x["pid"] for x in l1} & {x["pid"] for x in l2}) > B.SHARE: okc = False; why.append(f"{c1}/{c2} share")
    check("E4 distinct player/team in slip, cap<=2 per app/day, shared players<=1 across slips of an app", okc, "; ".join(why))
    rc, out = run_rc(dict(RECHECK_T="60", DATE=D, FORCEOUT=force))
    now2 = {c: (l, lo) for c, l, lo in conn.execute(f"select cand, legs, legs_orig from {TB}")}
    check("E5 second run (T=60) changes nothing more and keeps legs_orig", all(now2[c][0] == now[c][0] and now2[c][1] == now[c][1] for c in now), "")
    # --- grade through the shim, independent expectation from the (re-checked) legs
    B.grade(Shim(conn))
    rows = conn.execute(f"select cand, app, legs, legs_orig, status, profit, voids, hits from {TB} order by cand").fetchall()
    bad = 0; diff = []
    for cand, app, legs, lo, st, p, vv, hh in rows:
        outs = []; ms = []
        for lg in legs:
            r = conn.execute("select pts,reb,ast,oreb,fg3m,stl,blk,tov from nba_stats.player_game_log where replace(player_id,'nba_','')=%s and game_date=%s", (lg["pid"], D)).fetchone()
            if r is None: outs.append("V"); ms.append(1.0); continue
            v = {"points": r[0], "rebounds": r[1], "assists": r[2], "reb_ast": (r[1] or 0) + (r[2] or 0), "oreb": r[3], "threes_made": r[4], "pra": (r[0] or 0) + (r[1] or 0) + (r[2] or 0),
                 "pts_reb": (r[0] or 0) + (r[1] or 0), "pts_ast": (r[0] or 0) + (r[2] or 0), "stocks": (r[5] or 0) + (r[6] or 0), "steals": r[5], "blocks": r[6], "turnovers": r[7]}[lg["prop"]]
            if v == lg["line"]: outs.append("V"); ms.append(1.0); continue
            outs.append("H" if (v > lg["line"] if lg["side"] == "Over" else v < lg["line"]) else "M")
            ms.append((lg["mult"] / 1.7857) if (app == "underdog" and lg.get("mult")) else 1.0)
        size = len(legs)
        e = expect(app, size, outs, ms)
        if not (st == "graded" and abs(p - e) < 1e-9): bad += 1; print(f"TEST|DETAIL|{cand}|status={st}|profit={p}|expected={e}|outs={''.join(outs)}")
        if lo is not None: diff.append(f"{cand}: {''.join(outs)} profit={p:+.2f}")
    check("E6 grade() uses the re-checked legs column (profit == expectation from current legs)", bad == 0, f"{len(rows)} slips, {bad} mismatches; changed slips: {'; '.join(diff)}")
    nvoid = conn.execute(f"select count(*) from {TB} where voids>0").fetchone()[0]
    print(f"TEST|INFO|slips with a void after re-check|{nvoid}")
    return

def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    part_g(conn); part_a(conn); part_e(conn)
    print(f"TEST|SUMMARY|fails={len(FAILS)}|{FAILS}")
    sys.exit(1 if FAILS else 0)

if __name__ == "__main__":
    main()
