#!/usr/bin/env python3
"""X2 SLATE8: the rebuilt election slate and volume ladder after round 8, one build on one footing. Research only, paper only, NBA.
Base = research_x2_slate7.py (extracts, pools, Leg, risk metrics, exposure) - imported, not edited. Added here:
 - settlement status = coalesce(x2_settle_legs.combo_status, status): period-combo legs as backfilled by the daily-chain stream (the 454 legs
   research_x2_udflex8 graded from the period log agree exactly); legs still ungraded are DROPPED (mode 'drop') or paid as void (sensitivity);
 - UV = every non-alternate Underdog main line, Lower, ranked by f2.1 p_win x multiplier, three seasons;
 - Underdog paid by date (2-pick 3x before 2026-02-20; 3-flex 3/1 before; 4-flex 6/1.5 before 2026-10-20) and at today's tables;
 - builder = slate7 caps plus a per-app player limit and a max-slips limit per set.
Reads nba_research / nba_stats only; writes only nba_research.x2_slate8_out.
Run: nba-research-run.yml script=research_x2_slate8.py. Local replay: DATA_DIR (slate7 extracts), UDV_DIR (udflex8 json), NAMES (json), COMBO (json), DUMP."""
import glob, json, math, os, sys, time
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as S7  # noqa: E402

END = S7.END                                   # 2026-12-22: last day of x2_port2_legs / x2_fs_picks
PART = os.environ.get("PARTS", "single,grid,port,hand").split(",")
G1, GP, GG = int(os.environ.get("G1", "100")), int(os.environ.get("GP", "100")), int(os.environ.get("GG", "30"))
OUT = []
T0 = time.time()
S = "nba_research."

SQL_UDV = """WITH l AS (SELECT game_date,name_key,prop,line,side,line_type,mult,team,game_id FROM nba_research.x2_legs WHERE app='underdog' AND side='U'
 AND game_date>='{a}' AND game_date<'{b}' AND playable IS NOT FALSE AND is_alt IS NOT TRUE AND line_type IN ('regular','lower_payout','higher_payout')
 AND line>0 AND (game_date<'2026-07-01' OR (side_status=1 AND special=0 AND prediction_market IS NOT TRUE)))
SELECT concat_ws('|',l.game_date,l.name_key,l.prop,l.line,coalesce(l.mult,1),coalesce(l.team,''),coalesce(l.game_id,''),coalesce(s.combo_status,s.status),coalesce(round(f.p_win::numeric,6)::text,''))
 FROM l JOIN nba_research.x2_settle_legs s ON s.game_date=l.game_date AND s.app='underdog' AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line
 AND s.side=l.side JOIN nba_research.x2_final2_names n ON n.name_key=l.name_key JOIN nba_research.x2_final2_props p ON p.prop=l.prop
 JOIN nba_research.x2_final2_scores f ON f.app=1 AND f.game_date=l.game_date AND f.nk_id=n.nk_id AND f.prop_id=p.prop_id AND f.line=l.line AND f.side=l.side"""
SQL_NG = """SELECT concat_ws('|',game_date,app,name_key,prop,line,side,combo_status) FROM nba_research.x2_settle_legs
 WHERE game_date BETWEEN '2026-10-20' AND '2026-12-23' AND combo_status IS NOT NULL"""


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    OUT.append((section, json.dumps(S7.clean(r))))


# ------------------------------------------------------------------ extracts
def month_starts():
    ms = [str(x)[:10] for x in pd.date_range("2024-10-01", "2027-01-01", freq="MS")]
    return [(a, b) for a, b in zip(ms, ms[1:]) if not ("2026-07-01" <= a < "2026-10-01")]


def read_lines(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)
        return [r[0] for r in cur.fetchall()]


def raw_udv(conn):
    """-> rows [d,nk,prop,line,mult,team,game,status,p_win]."""
    d = os.environ.get("UDV_DIR")
    if not d:
        out = []
        for a, b in month_starts():
            out += [x.split("|") for x in read_lines(conn, SQL_UDV.format(a=a, b=b))]
            log("udv month", a, len(out))
        return out
    nm = json.load(open(os.environ["NAMES"]))["rows"][0]
    names = {int(k): v for k, v in (x.split(":", 1) for x in nm["n"].split(";"))}
    props = {int(k): v for k, v in (x.split(":", 1) for x in nm["p"].split(";"))}
    out = []
    for f in sorted(glob.glob(os.path.join(d, "[0-9]*.json"))):
        for r in json.load(open(f))["rows"]:
            y = r["d"]; day = f"20{y[:2]}-{y[2:4]}-{y[4:]}"
            for s in r["t"].split(";"):
                x = s.split(",")
                pw = ""
                for v in x[9:-2]:
                    if len(v.split(".")[-1]) >= 5:
                        pw = v
                if x[3] != "U" or not x[0] or not x[1]:
                    continue
                if day >= "2026-07-01" and day < "2026-10-20":
                    continue
                out.append([day, names[int(x[0])], props[int(x[1])], x[2], x[5], x[6], x[7], x[8], pw])
    return out


def raw_grades(conn):
    """(app,d,nk,prop,line,side) -> W/L/T/V from the combo_status column."""
    f = os.environ.get("COMBO")
    if f:
        rows = [x.split("|") for x in json.load(open(f))["rows"][0]["s"].split(";")]
    else:
        rows = [x.split("|") for x in read_lines(conn, SQL_NG)]
    return {(r[1], r[0], r[2], r[3], float(r[4]), r[5]): r[6] for r in rows}


# position of (day, name, prop, line, status, app, side) in each slate7 extract
COLS = {"pool": (1, 3, 4, 5, 8, 0, None), "udmain": (0, 1, 2, 3, 8, "u", None), "fs": (2, 4, 5, 6, 9, 1, 7), "flfav": (0, 1, 2, 3, 7, "f", None),
        "anchor": (0, 1, 2, 3, 10, "p", 4)}
CACHE, GR, COUNTS = {}, {}, {}
UNGRADED = set()                     # (app, d, nk, prop, line, side) with no grade anywhere
MODE = ["drop"]
_extract = S7.extract


def extract(key, conn):
    if key not in CACHE:
        CACHE[key] = _extract(key, conn)
    rows = CACHE[key]
    if key not in COLS:
        return rows
    di, ni, pi, li, si, ai, sd = COLS[key]
    out = []
    for r in rows:
        app = S7.APP[ai if isinstance(ai, str) else r[ai]]
        side = "U" if sd is None else r[sd]
        k = (app, r[di], r[ni], r[pi], float(r[li]), side)
        g = GR.get(k)
        if g:
            r = list(r); r[si] = g
        elif r[si] == "N":
            UNGRADED.add(k)
            if MODE[0] == "drop":
                continue
            r = list(r); r[si] = "V"
        out.append(r)
    return out


def norm_game(g):
    return g if g.startswith("solo~") or not g[-5:].isdigit() else str(int(g[-5:]))


def load(mode, conn, udv):
    MODE[0] = mode
    S7.extract = extract
    orig_connect = None
    pools, slate, _ = load_s7(conn)
    seen = set()
    for days in pools.values():
        for legs in days.values():
            for l in legs:
                if id(l) not in seen:
                    seen.add(id(l)); l.game = norm_game(l.game)
    R = {}
    for d, nk, prop, line, m, team, game, st, pw in udv:
        if d > END or pw == "" or float(line) <= 0:
            continue
        line, m = float(line), float(m or 1)
        k = ("underdog", d, nk, prop, line, "U")
        st = GR.get(k, st)
        if st == "N":
            UNGRADED.add(k)
            if mode == "drop":
                continue
            st = "V"
        L = S7.Leg("underdog", d, nk, prop, line, "U", m, team, game, st)
        L.game = norm_game(L.game)
        R.setdefault(d, []).append((-float(pw) * m, L))
    pools["UV"] = {d: S7.one_per_player(v)[:60] for d, v in R.items()}
    return pools, slate


def load_s7(conn):
    """S7.load() opens its own connection when DATA_DIR is unset; reuse ours."""
    if os.environ.get("DATA_DIR") or conn is None:
        return S7.load()
    import psycopg
    real = psycopg.connect
    psycopg.connect = lambda *a, **k: conn
    try:
        return S7.load()
    finally:
        psycopg.connect = real


# ------------------------------------------------------------------ settlement (Underdog paid-by-date adds the older flex tables)
OLD_FLEX4 = (6.0, 1.5)


def settle(app, structure, legs, d, era, std):
    v = S7.settle(app, structure, legs, d, "today", std)
    if era != "paid" or app != "underdog" or v <= 0:
        return v
    n = len(legs)
    live = sum(l.st in ("W", "L") for l in legs)
    if live < 2:
        return v
    miss = sum(l.st == "L" for l in legs)
    old2 = d < S7.UD_35_FROM
    f = 1.0
    if n == 2 or live == 2:
        f = 3.0 / 3.5 if old2 else 1.0
    elif live == 3 and old2:
        f = (3.0 / 3.25, 1.0 / 1.09)[miss]
    elif live == 4 and d < "2026-10-20":
        f = (OLD_FLEX4[0] / 7.2, OLD_FLEX4[1] / 1.4)[miss]
    return math.floor(v * f * 100 + 0.5) / 100 if f != 1.0 else v


# ------------------------------------------------------------------ builder: slate7 caps + per-app player limit + max slips per set
class Set:
    def __init__(s, pool, n, k, structure, app, uses=1, pair="random", maxslips=None, app_uses=None, std=False):
        s.pool, s.n, s.k, s.structure, s.app, s.uses, s.pair = pool, n, k, structure, app, uses, pair
        s.maxslips, s.app_uses, s.std = maxslips, app_uses or uses, std

    def but(s, **kw):
        a = dict(pool=s.pool, n=s.n, k=s.k, structure=s.structure, app=s.app, uses=s.uses, pair=s.pair, maxslips=s.maxslips, app_uses=s.app_uses, std=s.std)
        if "uses" in kw and "app_uses" not in kw:
            a["app_uses"] = kw["uses"]
        a.update(kw)
        return Set(**a)


def intended_of(sd, m):
    x = min(sd.n, m) * sd.uses // sd.k
    return min(x, sd.maxslips) if sd.maxslips else x


def build_app(app, sets, d, games, pools, rng, state, share, player_cap, app_pl0=None):
    intended = sum(intended_of(sd, len(pools[sd.pool].get(d, []))) for _, sd in sets)
    if not intended:
        return []
    cap = max(1, int(share * intended)) if (share and games >= 3) else 10 ** 9
    while True:
        app_pl, game_n, tot, out = dict(app_pl0 or {}), {}, dict(state), []
        for name, sd in sets:
            legs = pools[sd.pool].get(d, [])
            free = [l for l in legs if app_pl.get(l.nk, 0) < sd.app_uses and tot.get(l.nk, 0) < player_cap]
            core, res = free[:sd.n], free[sd.n:2 * sd.n]
            target = intended_of(sd, len(core))
            order = core if sd.pair == "rank" else [core[i] for i in rng.permutation(len(core))]
            used, seen, made = {}, set(), 0

            def ok(l, slip):
                if used.get(l.nk, 0) >= sd.uses or app_pl.get(l.nk, 0) >= sd.app_uses or tot.get(l.nk, 0) >= player_cap:
                    return False
                if any(x.nk == l.nk or x.team == l.team for x in slip):
                    return False
                return l.game in {x.game for x in slip} or game_n.get(l.game, 0) < cap

            for _ in range(sd.uses):
                for a in sorted(order, key=lambda l: used.get(l.nk, 0)):
                    if made >= target:
                        break
                    if not ok(a, []):
                        continue
                    slip = [a]
                    capped = any(game_n.get(c.game, 0) >= cap and used.get(c.nk, 0) < sd.uses for c in core)
                    for c in order + (res if capped else []):
                        if len(slip) == sd.k:
                            break
                        if c.game not in {x.game for x in slip} and ok(c, slip):
                            slip.append(c)
                    if len(slip) < sd.k:
                        continue
                    key = frozenset(x.key for x in slip)
                    if key in seen:
                        continue
                    seen.add(key); made += 1
                    out.append((name, slip))
                    for x in slip:
                        used[x.nk] = used.get(x.nk, 0) + 1
                        app_pl[x.nk] = app_pl.get(x.nk, 0) + 1
                        tot[x.nk] = tot.get(x.nk, 0) + 1
                    for g in {x.game for x in slip}:
                        game_n[g] = game_n.get(g, 0) + 1
        if not out or cap == 10 ** 9:
            break
        want = max(1, int(share * len(out)))
        if want >= cap:
            break
        cap = want
    state.clear(); state.update(tot)
    return out


def run(sets, pools, slate, G, days, player_cap=2, share=.34, skip_small=False, keep=False, seed=7, per_set=False):
    names = [n for n, _ in sets]
    nd, ns = len(days), len(names)
    SD = dict(sets)
    Z = {e: {k: np.zeros((ns, G, nd)) for k in "SNCW"} for e in ("today", "paid")}
    slips = []
    for j, d in enumerate(days):
        if skip_small and slate.get(d, 0) < 3:
            continue
        live = [(n, sd) for n, sd in sets if d in pools.get(sd.pool, {})]
        if not live:
            continue
        for g in range(G):
            rng = np.random.default_rng([seed, g, int(d.replace("-", ""))])
            state = {}
            for app in S7.PRIORITY:
                mine = [(n, sd) for n, sd in live if sd.app == app]
                if not mine:
                    continue
                if per_set:                      # every listed set built: the 34% game cap is applied set by set, player caps stay per app
                    built, app_pl = [], {}
                    for one in mine:
                        got = build_app(app, [one], d, slate.get(d, 0), pools, rng, state, share, player_cap, app_pl)
                        for _, legs in got:
                            for x in legs:
                                app_pl[x.nk] = app_pl.get(x.nk, 0) + 1
                        built += got
                else:                            # slate7 as wired: one game cap for the whole app, sets in listed order
                    built = build_app(app, mine, d, slate.get(d, 0), pools, rng, state, share, player_cap)
                for name, legs in built:
                    i = names.index(name); stake = S7.STAKE[app]; sd = SD[name]
                    for e in ("today", "paid"):
                        v = settle(app, sd.structure, legs, d, e, sd.std)
                        z = Z[e]
                        z["S"][i, g, j] += stake; z["N"][i, g, j] += stake * (v - 1); z["C"][i, g, j] += 1
                        z["W"][i, g, j] += v > 1 + 1e-9
                        if e == "today" and keep:
                            slips.append((g, d, name, app, legs, stake * (v - 1)))
    return names, Z, slips


PER = [("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"),
       ("to Nov 8", "2026-07-01", "2026-11-08"), ("from Nov 9", "2026-11-09", "2027-06-30"), ("H1", "2026-07-01", "2026-11-19"),
       ("H2", "2026-11-20", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")]
S7.PER = PER


def table(section, label, names, Z, days, slate, which=None, **tag):
    return S7.rows(section, label, names, Z, days, slate, which=which, eras=("today", "paid"), **tag)


# ------------------------------------------------------------------ definitions
def sets():
    U, F = "underdog", "fliff"
    D = {
        "UV2": Set("UV", 10, 2, "standard", U),
        "UVF4r": Set("UV", 10, 4, "flex", U, pair="rank", maxslips=2),
        "UVF4n": Set("UV", 10, 4, "flex", U, maxslips=2),
        "U1": Set("U1", 10, 2, "standard", U),
        "F1": Set("FL_pub", 5, 2, "max", F), "F2": Set("FL_pub", 10, 2, "max", F),
        "F1x3": Set("FL_pub", 5, 3, "max", F), "F2x3": Set("FL_pub", 10, 3, "max", F),
        "F2strict": Set("FL_strict", 10, 2, "max", F), "F1strict": Set("FL_strict", 5, 2, "max", F),
        "F3": Set("FF", 30, 2, "max", F, pair="rank"),
        "S1": Set("SL_strict", 10, 2, "max", "sleeper"),
        "P1": Set("PPH", 10, 4, "flex", "prizepicks"), "P2": Set("PPH", 10, 5, "flex", "prizepicks"),
        "P3": Set("PPW", 10, 4, "flex", "prizepicks"), "P4": Set("PPW", 10, 5, "flex", "prizepicks"),
        "P5a": Set("ANH", 10, 3, "power", "prizepicks"), "P5b": Set("ANH", 10, 4, "flex", "prizepicks"),
        "B1r": Set("BE", 10, 4, "flex", "betr"), "B1s": Set("BE", 10, 4, "flex", "betr", std=True),
    }
    return D


def portfolios():
    D = sets()
    uv2x2 = D["UV2"].but(uses=2)
    f4 = D["UVF4r"]
    f4re = D["UVF4r"].but(app_uses=2)             # reuses the top-10 legs already in a 2-pick
    p5b = D["P5b"].but(app_uses=2)                # same anchored legs as the 3-Power, second structure
    core = [("UV2", D["UV2"]), ("F2", D["F2"])]
    pref = core + [("F3", D["F3"]), ("UVF4r", f4re), ("P5a", D["P5a"]), ("P5b", p5b)]
    rung = [("UVF4r", f4), ("UV2", uv2x2)]
    F = lambda n: D["F2"].but(n=n, uses=2)
    return {
        "CORE": core,
        "CORE+": core + [("F3", D["F3"]), ("UVF4r", f4re)],
        "ALLPOS": pref + [("S1", D["S1"])],
        "PREF": pref,
        "V13": rung + [("F2", F(10)), ("F3", D["F3"].but(uses=2)), ("P5a", D["P5a"]), ("P5b", p5b)],
        "V18": rung + [("F15", F(15)), ("F3", D["F3"].but(uses=2)), ("P5a", D["P5a"]), ("P5b", p5b)],
        "V25": rung + [("F20", F(20)), ("F3", D["F3"].but(uses=2)), ("P5a", D["P5a"]), ("P5b", p5b), ("S1", D["S1"].but(uses=2))],
        "V30": rung + [("F20", F(20)), ("F3", D["F3"].but(uses=2)), ("P5a", D["P5a"]), ("P5b", p5b), ("S1", D["S1"].but(n=20, uses=2))],
    }


# ------------------------------------------------------------------ main
def main():
    conn = None
    if not os.environ.get("DATA_DIR"):
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        conn.execute("SET statement_timeout = '900s'")
        conn.execute("SET max_parallel_workers_per_gather = 0")
    udv = raw_udv(conn)
    GR.update(raw_grades(conn))
    log("udv rows", len(udv), "period grades", len(GR))
    for mode in os.environ.get("MODES", "drop,void").split(","):
        pools, slate = load(mode, conn, udv)
        days = S7.season_days(slate)
        D = sets()
        ungraded_report(mode, pools, D)
        gmul = 1 if mode == "drop" else 0.3
        if "single" in PART:
            for k, sd in D.items():
                nm, Z, slips = run([(k, sd)], pools, slate, max(10, int(G1 * gmul)), days, keep=(k in ("UV2", "F2")))
                o = table("single", k, nm, Z, days, slate, mode=mode)
                S7.show(f"{mode} {k}", o)
        if "port" in PART:
            for label, ps in portfolios().items():
                variants = [("main", 2, False, True), ("app-cap", 2, False, False), ("once+skip", 1, True, True)] if mode == "drop" else [("main", 2, False, True)]
                for var, pc, skip, ps_ in variants:
                    nm, Z, slips = run(ps, pools, slate, GP, days, player_cap=pc, skip_small=skip, keep=True, per_set=ps_)
                    fill(label, var, mode, ps, nm, Z, pools, slate, days, pc, skip)
                    o = table("port", label, nm, Z, days, slate, mode=mode, variant=var)
                    S7.show(f"{mode} {label} {var}", o)
                    if mode != "drop":
                        continue
                    for app in S7.PRIORITY:
                        w = [n for n, sd in ps if sd.app == app]
                        if w:
                            table("app", label, nm, Z, days, slate, which=w, app=app, variant=var, mode=mode)
                    for n, _ in ps:
                        table("part", label, nm, Z, days, slate, which=[n], set=n, variant=var, mode=mode)
                    before = len(S7.OUT)
                    S7.exposure(label, var, nm, Z, slips, days, slate)
                    for sec, js in S7.OUT[before:]:
                        OUT.append((sec, js))
        if mode == "drop" and "grid" in PART:
            grid(pools, slate, days)
    # rows from table() go to S7.OUT; merge them
    OUT.extend(x for x in S7.OUT if x[0] in ("single", "port", "app", "part", "grid"))
    if "hand" in PART:
        hand(conn, udv)
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {S}x2_slate8_out")
            cur.execute(f"CREATE TABLE {S}x2_slate8_out (id serial, section text, data jsonb)")
            with cur.copy(f"COPY {S}x2_slate8_out (section, data) FROM STDIN") as cp:
                for r in OUT:
                    cp.write_row(r)
    if os.environ.get("DUMP"):
        with open(os.environ["DUMP"], "w") as f:
            for sec, js in OUT:
                f.write(sec + "\t" + js + "\n")
    log("DONE rows", len(OUT))


def fill(label, var, mode, ps, names, Z, pools, slate, days, pc, skip):
    """does every listed set really get built? slips per slate day and share of days with >= 1 slip, in the portfolio and alone."""
    for name, sd in ps:
        i = names.index(name)
        _, Za, _ = run([(name, sd)], pools, slate, 6, days, player_cap=pc, skip_small=skip)
        for per, a, b in (PER[2], PER[7]):
            idx = [j for j, d in enumerate(days) if a <= d <= b and len(pools[sd.pool].get(d, [])) >= sd.k]
            if not idx:
                continue
            C, Ca = Z["today"]["C"][i][:, idx], Za["today"]["C"][0][:, idx]
            emit("fill", name=label, variant=var, mode=mode, set=name, period=per, days=len(idx), slips_day=float(C.mean()), alone=float(Ca.mean()),
                 days_built=float((C > 0).mean()), alone_built=float((Ca > 0).mean()))


def ungraded_report(mode, pools, D):
    """legs of each set's daily top N that have no grade (only visible in void mode; in drop mode they were removed before ranking)."""
    if mode != "void":
        return
    for k, sd in D.items():
        tot = bad = 0
        for d, legs in pools.get(sd.pool, {}).items():
            if d < "2026-10-01":
                continue
            for l in legs[:sd.n]:
                tot += 1
                bad += (l.app, d, l.nk, l.prop, l.line, l.side) in UNGRADED
        emit("ungraded", set=k, legs_top_n=tot, ungraded=bad)
        print("UNGRADED", k, bad, "of", tot)
    print("UNGRADED distinct legs in extracts and pools:", len(UNGRADED))
    emit("ungraded", set="all extracts", legs_top_n=None, ungraded=len(UNGRADED))


def grid(pools, slate, days):
    """every structure 2-6 per pool, single use, leg once."""
    specs = [("UV", 10, "underdog", [(2, "standard")] + [(k, "flex") for k in (3, 4, 5, 6)], False),
             ("FL_pub", 5, "fliff", [(k, "max") for k in (2, 3, 4, 5, 6)], False),
             ("FL_pub", 10, "fliff", [(k, "max") for k in (2, 3, 4, 5, 6)], False),
             ("FF", 30, "fliff", [(k, "max") for k in (2, 3, 4, 5, 6)], False),
             ("SL_strict", 10, "sleeper", [(k, "max") for k in (2, 3, 4, 5, 6)] + [(k, "flex") for k in (3, 4, 5, 6)], False)]
    for p in ("PPH", "PPW", "ANH"):
        specs.append((p, 10, "prizepicks", [(k, t) for t in ("power", "flex") for k in (2, 3, 4, 5, 6)], False))
    for std in (False, True):
        specs.append(("BE", 10, "betr", [(k, t) for t in ("perfect", "flex") for k in (2, 3, 4, 5, 6)], std))
    for pool, n, app, st, std in specs:
        for k, t in st:
            name = f"{pool}{n}{'std' if std else ''}|{k}|{t}"
            sd = Set(pool, n, k, t, app, pair="rank" if pool == "FF" else "random", std=std)
            try:
                nm, Z, _ = run([(name, sd)], pools, slate, GG, days)
                table("grid", name, nm, Z, days, slate, mode="drop")
            except Exception as ex:                                   # a structure the app does not offer
                emit("grid_na", name=name, why=str(ex)[:120])
        log("grid", pool, n)


def hand(conn, udv):
    """five slips with their legs, to be checked against raw rows."""
    pools, slate = load("drop", conn, udv)
    D = sets()
    for k, d in (("UV2", "2026-12-01"), ("UVF4r", "2026-11-17"), ("F2", "2026-12-15"), ("F3", "2026-11-25"), ("P5a", "2026-12-08")):
        nm, Z, slips = run([(k, D[k])], pools, slate, 1, [d], keep=True)
        for g, dd, name, app, legs, net in slips[:1]:
            r = dict(set=k, d=dd, net=round(net, 2), legs=[[l.nk, l.prop, l.line, l.side, l.m, l.st] for l in legs])
            emit("spot", **r)
            print("SPOT", json.dumps(r))


if __name__ == "__main__":
    main()
