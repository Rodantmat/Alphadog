#!/usr/bin/env python3
"""
SLOLD10 (research only). Rebuild the old Sleeper slip strategies over every settled 2026-27 slate with their own production code,
settle with the official x2 settlement, price with research_x2_pricing (central / conservative) and the production formula,
run random-leg nulls, and build the same structures from the x2 rankers. Production modules are called on a READ ONLY session;
the only table written is nba_research.x2_slold10_out.  Env: DATABASE_URL, SL_END (last slate), SL_START.
"""
import datetime as dt
import json
import math
import os
import random
import subprocess
import sys
import time
import traceback

PHASE = os.environ.get("SL_PHASE", "")             # parent runs x2, rules, ns as separate processes (clean imports, as production does)
if PHASE == "ns":
    os.environ["FL_APP"] = "sleeper"; os.environ["FL_NOSTART"] = "1"; os.environ.setdefault("ST_APP", "sleeper")
elif not PHASE:
    for pkg in ("lightgbm", "scikit-learn"):
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", pkg], check=False)
import numpy as np
import pandas as pd
import psycopg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
T0 = time.time()
START = os.environ.get("SL_START", "2026-10-20"); END = os.environ.get("SL_END", "2026-12-26")
NREP = 2000
RNG = random.Random(10)


def log(*a):
    print("SLOLD|[%5.0fs]" % (time.time() - T0), *a, flush=True)


# ---------------------------------------------------------------- read cache for the month models' history pulls
_orig_read_sql = pd.read_sql
_CACHE = {}


def _cached(sql, con, *a, **kw):
    key = (str(sql), repr(kw.get("params")), repr(a))
    if key not in _CACHE:
        _CACHE[key] = _orig_read_sql(sql, con, *a, **kw)
    return _CACHE[key].copy()


pd.read_sql = _cached

import research_x2_pricing as PR
if PHASE == "ns":                                    # production order: final_live first (it sets the model env), then the engines
    import final_live as FL
    import final_live_slip_engine as FE
import sleeper_live_slip_engine as SL


def connect(ro):
    c = psycopg.connect(os.environ["DATABASE_URL"])
    c.execute("SET statement_timeout = '900s'")
    c.execute("SET max_parallel_workers_per_gather = 0")
    if ro:
        c.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    c.commit()
    return c


W = connect(False)
C = connect(True)
W.execute("""CREATE TABLE IF NOT EXISTS nba_research.x2_slold10_out (src text, strategy text, game_date date, n int, k int, st text,
             legs jsonb, hits int, voids int, pay_c float8, pay_cons float8, pay_prod float8, extra jsonb)""")
W.commit()
if not PHASE:
    W.execute("DELETE FROM nba_research.x2_slold10_out WHERE src IN ('prod_code','x2rank','null','err','prog')"); W.commit()
    for ph in ("x2", "rules", "ns"):
        r = subprocess.run([sys.executable, "-u", os.path.abspath(__file__)], env=dict(os.environ, SL_PHASE=ph))
        print("SLOLD|phase", ph, "exit", r.returncode, flush=True)
        W.execute("INSERT INTO nba_research.x2_slold10_out (src,strategy,k) VALUES ('prog',%s,%s)", ("exit_" + ph, r.returncode)); W.commit()
    sys.exit(0)
_bonus, FEV, FRAT = SL.pricing(C)                    # loads the current Flex share model (FLEX_SHARE)
C.rollback()

# ---------------------------------------------------------------- official settlement
SET = {}
rows = W.execute("""SELECT l.game_date, l.player_id, l.prop, l.line::float8, upper(left(l.side,1)), s.status::text
                    FROM nba_research.x2_legs l JOIN nba_research.x2_settle_legs s ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key
                      AND s.prop=l.prop AND s.line=l.line AND s.side=l.side
                    WHERE l.app='sleeper' AND s.app='sleeper' AND l.game_date BETWEEN %s AND %s""", (START, END)).fetchall()
for d, p, prop, line, sd, stt in rows:
    SET[(str(d), str(p), prop, round(float(line), 3), sd)] = stt
log("official legs", len(SET))
BOX = {}
for d, pid, mn, pts, reb, ast, fg3m, stl, blk, tov in W.execute("""SELECT game_date, nba_player_id::text, min::float8, pts::float8, reb::float8, ast::float8, fg3m::float8, stl::float8, blk::float8, tov::float8
        FROM nba_stats.player_game_log WHERE game_date BETWEEN %s AND %s""", (START, END)).fetchall():
    BOX[(str(d), pid)] = None if not mn else dict(points=pts, rebounds=reb, assists=ast, threes_made=fg3m, steals=stl, blocks=blk, turnovers=tov,
                                                   pra=pts + reb + ast, pts_ast=pts + ast, pts_reb=pts + reb, reb_ast=reb + ast, stocks=stl + blk)
W.commit()
NSRC = {"official": 0, "box": 0}


def outcome(d, pid, prop, line, side):
    sd = "O" if str(side).lower()[0] in "omh" else "U"
    s = SET.get((d, str(pid), prop, round(float(line), 3), sd))
    if s in ("W", "L", "V", "T"):
        NSRC["official"] += 1
        return {"W": "hit", "L": "miss", "V": "void", "T": "void"}[s]
    b = BOX.get((d, str(pid)))
    NSRC["box"] += 1
    if b is None or b.get(prop) is None:
        return "void"
    v = b[prop]
    if v == float(line):
        return "void"
    return "hit" if (v > float(line)) == (sd == "O") else "miss"


def price(legs, st):
    """legs: dicts mult, side, game_id, team, res -> (central, conservative, production formula)"""
    res = [l["res"] for l in legs]
    live = [l for l in legs if l["res"] != "void"]
    teams = {l.get("team") for l in live}
    if len(live) < 2 or (len(teams) < 2 and None not in teams):
        return 1.0, 1.0, 1.0
    a = PR.slip_payout("sleeper", st, legs, res, "central")
    b = PR.slip_payout("sleeper", st, legs, res, "conservative")
    ms = [float(l["mult"]) for l in live]; h = sum(l["res"] == "hit" for l in live); n = len(live)
    if st == "max" or n == 2:
        c = math.prod(ms) * PR.SL_MAX_BONUS.get(n, 1.0) if h == n else 0.0
    else:
        c = float(SL.flex_tiers(ms, FEV, FRAT).get(h, 0.0))
    return a, b, c


def norm(d, l, team=None):
    pid = l.get("pid") or l.get("player_id")
    m = l.get("m") if l.get("m") is not None else l.get("factor", l.get("mult"))
    out = dict(pid=str(pid), prop=l["prop"], side=l["side"], line=float(l["line"]), mult=float(m), team=team if team is not None else l.get("team"),
               game_id=l.get("game") or l.get("event_id") or l.get("game_id"))
    out["res"] = outcome(d, out["pid"], out["prop"], out["line"], out["side"])
    return out


OUT = []


def emit(src, name, d, k_, st, legs, extra=None):
    a, b, c = price(legs, st)
    OUT.append((src, name, d, len(legs), k_, st, json.dumps([[l["pid"], l["prop"], str(l["side"])[0].upper(), l["line"], round(l["mult"], 3), l["res"][0]] for l in legs]),
                sum(l["res"] == "hit" for l in legs), sum(l["res"] == "void" for l in legs), a, b, c, json.dumps(extra) if extra else None))


def flush():
    global OUT
    if not OUT:
        return
    with W.cursor() as cur:
        with cur.copy("COPY nba_research.x2_slold10_out (src,strategy,game_date,n,k,st,legs,hits,voids,pay_c,pay_cons,pay_prod,extra) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)
    W.commit(); OUT = []


# ---------------------------------------------------------------- random-leg null: per strategy, per slip, 200 random payouts from the day's pool
NULL = {}


def null_draw(name, pool, k, st, gcap, d):
    if len(pool) < k:
        return
    vals = []
    for _ in range(200):
        idx = list(range(len(pool))); RNG.shuffle(idx)
        s, pl, gm = [], set(), {}
        for i in idx:
            l = pool[i]
            if l["pid"] in pl or gm.get(l["game_id"], 0) >= gcap:
                continue
            s.append(l); pl.add(l["pid"]); gm[l["game_id"]] = gm.get(l["game_id"], 0) + 1
            if len(s) == k:
                break
        if len(s) < k:
            continue
        vals.append(price(s, st)[0])
    if vals:
        NULL.setdefault(name, []).append(vals)


def day_list():
    r = W.execute("""SELECT DISTINCT game_date FROM nba_market.board_snapshots WHERE bookmaker='sleeper' AND snapshot_label='window' AND game_date BETWEEN %s AND %s ORDER BY 1""", (START, END)).fetchall()
    W.commit()
    return [x[0] for x in r]


DAYS = day_list()
log("days", len(DAYS), DAYS[0], DAYS[-1])
errs = {}


def guard(tag, d, fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        C.rollback()
        errs.setdefault(tag, []).append(str(d))
        if len(errs[tag]) <= 2:
            log("ERR", tag, d, type(e).__name__, str(e)[:200]); traceback.print_exc()
            W.rollback()
            W.execute("INSERT INTO nba_research.x2_slold10_out (src,strategy,game_date,extra) VALUES ('err',%s,%s,%s)",
                      (tag, str(d), json.dumps({"tb": traceback.format_exc()[-1800:]})))
            W.commit()
    else:
        C.rollback()


# ---------------------------------------------------------------- S_ALL, S_T1, S_C/B/D/F (the production builders)
if PHASE in ("rules", "ns"):
    import roi_app_live_slip_engine as RA


def do_all(day, d):
    slips, _ = SL.build_all(C, day, SL.ALL_RULE)
    cand = SL.LAST["ALL"]
    pool = [norm(d, l) for l in cand]
    for j, s in enumerate(slips):
        emit("prod_code", "S_ALL_5flex", d, j + 1, "flex", [norm(d, l) for l in s], {"pool": len(cand)})
        null_draw("S_ALL_5flex", pool, 5, "flex", 1, d)


def do_t1(day, d):
    out, note = SL.build(C, day)
    if out:
        for name, (k, structure, s) in out.items():
            tm = [norm(d, l) for l in s]
            emit("prod_code", name, d, 1, structure, tm)


def do_roi(day, d):
    legs = RA.load_legs(C, day, "sleeper")
    if not legs:
        return
    df = RA.score_legs(legs, "sleeper")
    tm = SL.teams_of(C, {str(x["player_id"]) for x in legs}, day)
    for name, rule in RA.RULES["sleeper"].items():
        top = RA.top_legs(df, rule)
        slips = RA.groups(top, rule[4], rule[5])
        for j, s in enumerate(slips):
            emit("prod_code", name, d, j + 1, rule[6], [norm(d, l, tm.get(str(l["player_id"]))) for l in s])
        dd = df[df["kind"].isin(RA.KINDS[rule[1]])]
        if RA.ROIMIN[rule[2]] is not None:
            dd = dd[dd["roi"] > RA.ROIMIN[rule[2]]]
        if rule[3] == "under":
            dd = dd[~dd["over"]]
        pool = [norm(d, l, tm.get(str(l["player_id"]))) for l in dd.to_dict("records")]
        for _ in slips:
            null_draw(name, pool, rule[5], rule[6], 1, d)


# ---------------------------------------------------------------- H_NS101..112 (the final-set live twin)
def do_ns(day, d):
    fr, ev = FE.live_frame(C, day, FL)
    if fr is None or not len(fr):
        return
    skip = FE.rule_filters(C, day, fr, "sleeper"); notes = []
    per, merged = FL.day_slips(fr, skip, notes)
    legd = FE.leg_dicts(C, day, "sleeper", fr, ev)
    tm = SL.teams_of(C, {str(x["player_id"]) for x in legd.values()}, day)

    def mk(rows_):
        out = []
        for r in rows_:
            i = r["_i"]
            if i not in legd:
                return None
            l = legd[i]
            out.append(norm(d, dict(pid=r["player_id"], prop=r["prop"], line=r["line"], side="Under" if r["under"] else "Over", m=l["m"], event_id=r["gid"]), tm.get(str(r["player_id"]))))
        return out

    kept = {}
    for m in merged:
        kept.setdefault(m["code"], set()).add(m["j"])
    SG = {s["code"]: s for s in FL.FINAL["set"] if s["app"] == "sleeper"}
    for code, slips in per.items():
        sg = SG[code]
        for j, rows_ in enumerate(slips):
            legs = mk(rows_)
            if legs is None:
                continue
            st = "max" if sg["st"] == "power" else sg["st"]
            in_set = j in kept.get(code, ())
            emit("prod_code", "H_" + code + "_%d%s" % (sg["k"], st[0]), d, j + 1, st, legs, {"merged": in_set})
        if not slips:
            continue
        v = FL.ranker(fr, sg["rk"]); m = FL.tier_mask(fr, sg["tier"]) & np.isfinite(v)
        if sg["side"] == "Under":
            m &= fr["under"].values
        pool = []
        for i, r in fr[m].iterrows():
            if i in legd:
                pool.append(norm(d, dict(pid=r["player_id"], prop=r["prop"], line=r["line"], side="Under" if r["under"] else "Over", m=legd[i]["m"], event_id=r["gid"]), tm.get(str(r["player_id"]))))
        name = "H_" + code + "_%d%s" % (sg["k"], "f" if sg["st"] == "flex" else "m")
        for j, rows_ in enumerate(slips):
            if j in kept.get(code, ()) and mk(rows_) is not None:
                null_draw(name, pool, sg["k"], sg["st"], sg["gcap"], d)


# ---------------------------------------------------------------- x2 rankers: same structures
def x2rank():
    cur = []
    months = sorted({str(x)[:7] for x in DAYS})
    for mo in months:
        ds = [x for x in DAYS if str(x).startswith(mo)]
        l = C.execute("""SELECT game_date::text, player_id::text, name_key, prop, line::float8, side, mult::float8, team, game_id FROM nba_research.x2_legs
                         WHERE app='sleeper' AND game_date BETWEEN %s AND %s AND side_status=1 AND coalesce(special,0)=0 AND mult > 1""", (ds[0], ds[-1])).fetchall()
        sc = C.execute("""SELECT s.game_date::text, n.name_key, p.prop, s.line::float8, s.side::text, s.p_win::float8 FROM nba_research.x2_final2_scores s
                          JOIN nba_research.x2_final2_names n USING (nk_id) JOIN nba_research.x2_final2_props p USING (prop_id)
                          WHERE s.app = 2 AND s.game_date BETWEEN %s AND %s AND s.p_win IS NOT NULL""", (ds[0], ds[-1])).fetchall()
        C.rollback()
        P = {(g, nk, pr, round(ln, 2), sd): pw for g, nk, pr, ln, sd, pw in sc}
        for g, pid, nk, pr, ln, sd, m, team, gid in l:
            pw = P.get((g, nk, pr, round(ln, 2), sd))
            if pw is not None:
                cur.append((g, pid, pr, ln, sd, m, team, gid, pw))
        log("x2", mo, "legs", len(l), "scores", len(sc), "joined so far", len(cur))
    by = {}
    for d, pid, prop, line, side, m, team, gid, p in cur:
        by.setdefault(d, []).append(dict(pid=pid, prop=prop, line=line, side=side, mult=m, team=team, game_id=gid, p=p))
    log("x2 rank days", len(by), "legs", len(cur))
    for d, legs in sorted(by.items()):
        for rk, key in (("pwin", lambda l: l["p"]), ("pwinxm", lambda l: l["p"] * l["mult"])):
            order = sorted(legs, key=lambda l: (-key(l), l["pid"], l["prop"], l["line"]))
            for st in ("max", "flex"):
                for k in range(2 if st == "max" else 3, 7):
                    used = set()
                    for j in range(2):
                        s, pl, gm = [], set(), set()
                        for l in order:
                            if l["pid"] in pl or l["pid"] in used or l["game_id"] in gm:
                                continue
                            s.append(l); pl.add(l["pid"]); gm.add(l["game_id"])
                            if len(s) == k:
                                break
                        if len(s) < k:
                            break
                        used |= pl
                        leg = [dict(l, res=outcome(d, l["pid"], l["prop"], l["line"], l["side"])) for l in s]
                        emit("x2rank", "%s_%d%s" % (rk, k, st), d, j + 1, st, leg)
        # null: random playable legs of the day, same structures
        pool = [dict(l, res=outcome(d, l["pid"], l["prop"], l["line"], l["side"])) for l in legs]
        for st, ks in (("max", (2, 3, 4, 5, 6)), ("flex", (3, 4, 5, 6))):
            for k in ks:
                null_draw("x2random_%d%s" % (k, st), pool, k, st, 1, d)
        flush()
    write_null(); NULL.clear()


def write_null():
    for name, lst in NULL.items():
        a = np.array([v[:] if len(v) == 200 else (v * 200)[:200] for v in lst], float)
        g = np.random.default_rng(5)
        reps = np.array([a[np.arange(len(a)), g.integers(0, 200, len(a))].mean() - 1 for _ in range(NREP)])
        OUT.append(("null", name, None, len(a), None, None, None, None, None, float(reps.mean()), float(np.percentile(reps, 95)), float(np.percentile(reps, 99)),
                    json.dumps({"q": [float(x) for x in np.percentile(reps, [5, 50, 75, 90, 95, 97.5, 99, 99.9])], "slips": len(a)})))
    flush()


def prog(tag, d):
    W.execute("INSERT INTO nba_research.x2_slold10_out (src,strategy,game_date) VALUES ('prog',%s,%s)", (tag, str(d))); W.commit()


def run_rules():
    for day in DAYS:
        d = str(day)
        guard("S_ALL", d, lambda: do_all(day, d))
        guard("S_T1", d, lambda: do_t1(day, d))
        guard("ROI", d, lambda: do_roi(day, d))
        flush(); prog("rules", d); log("rules done", d)
    write_null()


def run_ns():
    FL.HALF_ONLY = True
    for day in DAYS:
        d = str(day)
        guard("NS", d, lambda: do_ns(day, d))
        flush(); prog("ns", d); log("NS done", d)
    write_null()


{"x2": lambda: guard("X2RANK", END, x2rank), "rules": run_rules, "ns": run_ns}[PHASE]()
log("DONE", PHASE, "price source", NSRC, "errors", {k: (len(v), v[:8]) for k, v in errs.items()})
