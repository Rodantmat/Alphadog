#!/usr/bin/env python3
"""X2 SLATE7: the election slate. Research only, paper only, NBA. Reads nba_research only; writes only nba_research.x2_slate7_out.
Official settlement = research_x2_settle.settle_slip (imported, not edited). Metrics (path, bootstrap) follow research_x2_risk7.
Run: nba-research-run.yml script=research_x2_slate7.py (DATABASE_URL). Local replay: env DATA_DIR = folder with <key>.txt extracts."""
import hashlib, json, math, os, sys, time
from functools import lru_cache
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_settle as SE  # noqa: E402

T0 = time.time()
END = "2026-12-22"                 # x2_port2_legs / x2_fs_picks end here; one common last date for every set
NOV = "2026-11-08"
UD_35_FROM = "2026-02-20"          # Underdog's own post 2026-02-20 16:59 UTC: 2 picks 3x -> 3.5x
G1, GP = int(os.environ.get("G1", "100")), int(os.environ.get("GP", "30"))
STAKE = {"prizepicks": 5., "underdog": 2., "fliff": 10., "sleeper": 5., "betr": 2.}
APP = {"p": "prizepicks", "u": "underdog", "b": "betr", "f": "fliff", "s": "sleeper"}
OUT = []


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float):
        return round(v, 5) if math.isfinite(v) else None
    return v


def emit(section, **r):
    OUT.append((section, json.dumps(clean(r))))


# ------------------------------------------------------------------ extracts (same SQL on the runner and in the local replay)
S = "nba_research."
QUERIES = {
    "pool": (f"""WITH fl AS (SELECT p.app,p.d,p.nk,p.prop,p.line, bool_or(l.prediction_market) pm, min(l.side_status) ss, max(l.special) sp
 FROM {S}x2_port2_legs p JOIN {S}x2_legs l ON l.game_date=p.d AND l.app=p.app AND l.name_key=p.nk AND l.prop=p.prop AND l.line::real=p.line::real
 AND l.side=p.side WHERE p.d>='2026-10-01' AND p.app IN ('underdog','prizepicks','betr') AND p.side='U' GROUP BY 1,2,3,4,5),
 t AS (SELECT p.app,p.d,p.rank,p.nk,p.prop,p.line,p.team,p.game,p.status,f.pm::int pm,f.ss,f.sp,p.p::real pa FROM {S}x2_port2_legs p
 LEFT JOIN fl f ON f.app=p.app AND f.d=p.d AND f.nk=p.nk AND f.prop=p.prop AND f.line=p.line
 WHERE p.app IN ('underdog','prizepicks','betr') AND p.side='U' AND p.d<='{END}')""",
             "left(app,1),d,rank,nk,prop,line,coalesce(team,''),coalesce(game,''),status,coalesce(pm::text,''),coalesce(ss::text,''),coalesce(sp::text,''),round(pa::numeric,4)"),
    "slate": (f"""WITH t AS (SELECT game_date d, count(DISTINCT game_id) g FROM {S}x2_legs WHERE app IN ('underdog','prizepicks')
 AND game_date<='{END}' GROUP BY 1)""", "d,g"),
    "disc": (f"""WITH cons AS (SELECT game_date, name_key, prop, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) AS c FROM {S}x2_legs
 WHERE app NOT IN ('prizepicks','pick6') AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE AND coalesce(special,0)=0 AND line>0 GROUP BY 1,2,3),
 pp AS (SELECT game_date, name_key, prop, line, max(CASE WHEN side='O' THEN p_mkt ELSE 1-p_mkt END) AS po FROM {S}x2_legs WHERE app='prizepicks'
 AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE GROUP BY 1,2,3,4),
 r AS (SELECT pp.*, cons.c, max(line) OVER w - min(line) OVER w AS spread, min(abs(line-cons.c)) OVER w AS best FROM pp LEFT JOIN cons
 USING (game_date,name_key,prop) WINDOW w AS (PARTITION BY pp.game_date,pp.name_key,pp.prop)),
 t AS (SELECT game_date,name_key,prop,line FROM r WHERE po>=0.62 OR line-c<=-3 OR (spread>=1.5 AND abs(line-c)>best+1e-9 AND abs(line-c)>1.0))""",
             "game_date,name_key,prop,line"),
    "fs": (f"""WITH t AS (SELECT DISTINCT ON (f.variant,f.app,f.d,f.rk) f.variant, f.app, f.d, f.rk, f.name_key nk, f.prop, f.line, f.side,
 round(f.mult::numeric,3) m, f.status, f.game_id, l.team, l.side_status ss, l.special sp FROM {S}x2_fs_picks f LEFT JOIN {S}x2_legs l
 ON l.game_date=f.d AND l.app=f.app AND l.name_key=f.name_key AND l.prop=f.prop AND l.line=f.line AND l.side=f.side
 WHERE f.variant IN ('A_pub','A_pub_strict') AND f.rk<=30 ORDER BY f.variant,f.app,f.d,f.rk)""",
           "variant,left(app,1),d,rk,nk,prop,line,side,m,coalesce(status,''),coalesce(game_id,''),coalesce(team,''),coalesce(ss::text,''),coalesce(sp::text,'')"),
    "udmain": (f"""WITH t AS (SELECT l.game_date d, l.name_key nk, l.prop, l.line, l.line_type lt, round(l.mult::numeric,3) m, l.team, l.game_id, s.status,
 l.side_status ss, l.special sp FROM {S}x2_legs l JOIN {S}x2_settle_legs s ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key
 AND s.prop=l.prop AND s.line=l.line AND s.side=l.side WHERE l.game_date>='2026-10-01' AND l.game_date<='{END}' AND s.game_date>='2026-10-01'
 AND l.app='underdog' AND s.app='underdog' AND l.side='U' AND l.is_alt IS NOT TRUE AND l.line_type IN ('regular','lower_payout','higher_payout')
 AND l.playable IS NOT FALSE AND l.prediction_market IS NOT TRUE AND l.side_status=1 AND l.special=0 AND l.line>0)""",
               "d,nk,prop,line,lt,m,coalesce(team,''),coalesce(game_id,''),status,ss,sp"),
    "f21": (f"""WITH t AS (SELECT s.game_date d, n.name_key nk, p.prop, s.line, s.p_win pw, s.p_base pb FROM {S}x2_final2_scores s
 JOIN {S}x2_final2_names n USING (nk_id) JOIN {S}x2_final2_props p USING (prop_id)
 WHERE s.app=1 AND s.side='U' AND s.game_date>='2026-10-01' AND s.game_date<='{END}')""",
            "d,nk,prop,line,coalesce(round(pw::numeric,4)::text,''),coalesce(round(pb::numeric,4)::text,'')"),
    "flfav": (f"""WITH t AS (SELECT l.game_date d, l.name_key nk, l.prop, l.line, round(l.mult::numeric,3) m, l.team, l.game_id, s.status, b.p_under pu,
 b.p_push pp FROM {S}x2_legs l JOIN {S}x2_settle_legs s ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key AND s.prop=l.prop
 AND s.line=l.line AND s.side=l.side CROSS JOIN LATERAL {S}x2_bv2_price(l.game_date,'D'::"char",l.player_id,l.prop,l.line::float8) b
 WHERE l.game_date>='2026-10-01' AND l.game_date<='{END}' AND s.game_date>='2026-10-01' AND l.app='fliff' AND s.app='fliff' AND l.side='U'
 AND l.mult<1.5 AND l.mult>1 AND l.line_type='regular' AND l.is_alt IS NOT TRUE AND l.playable IS NOT FALSE AND coalesce(l.side_status,1)=1
 AND coalesce(l.special,0)=0 AND l.player_id IS NOT NULL)""",
              "d,nk,prop,line,m,coalesce(team,''),coalesce(game_id,''),status,coalesce(round(pu::numeric,4)::text,''),coalesce(round(pp::numeric,4)::text,'')"),
    "anchor": (f"""WITH t AS (SELECT game_date d, name_key nk, prop, line, side, special sp, team, game_id, round(sl::numeric,5) sl,
 round(fl::numeric,5) fl, status FROM {S}x2_online7_pp WHERE game_date<='{END}' AND (sl IS NOT NULL OR fl IS NOT NULL))""",
               "d,nk,prop,line,side,coalesce(sp::text,''),coalesce(team,''),coalesce(game_id,''),coalesce(sl::text,''),coalesce(fl::text,''),coalesce(status,'')"),
}


def rnd_key(d, s):
    return hashlib.md5((d + s + "r7").encode()).hexdigest()


def extract(key, conn):
    d = os.environ.get("DATA_DIR")
    if d:
        lines = open(os.path.join(d, key + ".txt")).read().split("\n")
    else:
        with_, cols = QUERIES[key]
        with conn.cursor() as cur:
            cur.execute(f"{with_} SELECT concat_ws('|',{cols}) FROM t")
            lines = [r[0] for r in cur.fetchall()]
    return [l.split("|") for l in lines if l]


def gid(x):
    return x.split(".")[0].lstrip("0") if x else ""


def num(x, d=None):
    return float(x) if x not in ("", None) else d


# ------------------------------------------------------------------ legs -> ranked pools per (set, day)
class Leg:
    __slots__ = ("app", "d", "nk", "prop", "line", "side", "m", "team", "game", "st", "key")

    def __init__(s, app, d, nk, prop, line, side, m, team, game, st):
        s.app, s.d, s.nk, s.prop, s.line, s.side, s.m, s.st = app, d, nk, prop, float(line), side, float(m), st
        s.team = team or "solo~" + nk
        s.game = gid(game) or "solo~" + s.team
        s.key = (nk, prop, s.line, side)


def one_per_player(rows):
    """rows: list of (sortkey, Leg) -> legs, best first, one per player."""
    seen, out = set(), []
    for _, l in sorted(rows, key=lambda r: (r[0], r[1].nk, r[1].prop, r[1].line)):
        if l.nk not in seen:
            seen.add(l.nk); out.append(l)
    return out


def load():
    conn = None
    if not os.environ.get("DATA_DIR"):
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        conn.execute("SET statement_timeout = '900s'")
    E = {k: extract(k, conn) for k in QUERIES}
    log("extracts", {k: len(v) for k, v in E.items()})
    slate = {r[0]: int(r[1]) for r in E["slate"] if r[0] <= END}
    disc = {(r[0], r[1], r[2], float(r[3])) for r in E["disc"]}
    R = {}

    def add(name, d, sk, leg):
        R.setdefault(name, {}).setdefault(d, []).append((sk, leg))

    n_disc = 0
    for a, d, rk, nk, prop, line, team, game, st, pm, ss, sp, pa in E["pool"]:
        app, rk, line = APP[a], int(rk), float(line)
        if line <= 0:
            continue
        L = Leg(app, d, nk, prop, line, "U", 1.0, team, game, st)
        new = d >= "2026-10-01"
        whole = abs(line - round(line)) < 1e-6
        if app == "underdog":
            if not (new and pm == "1"):
                add("U1_risk7", d, rk, L)
            if not new or (pm == "0" and ss == "1" and sp == "0"):
                add("U1", d, rk, L)
        elif app == "prizepicks":
            if (d, nk, prop, line) in disc:
                n_disc += 1
                continue
            if new and (ss in ("", "3") or sp not in ("0", "3")):
                continue
            add("PPW", d, rk, L)
            if not whole:
                add("PPH", d, rk, L)
        else:
            if not new or (ss == "1" and sp == "0" and pm != "1"):
                add("BE", d, rk, L)
    emit("meta", pp_discount_rows_removed_from_top40=n_disc, discount_keys=len(disc))

    for var, a, d, rk, nk, prop, line, side, m, st, game, team, ss, sp in E["fs"]:
        if d > END or st == "" or (ss not in ("", "1")) or (sp not in ("", "0")) or float(line) <= 0:
            continue
        L = Leg(APP[a], d, nk, prop, line, side, m, team, game, st)
        nm = {"f": "FL", "s": "SL"}[a] + ("_pub" if var == "A_pub" else "_strict")
        add(nm, d, int(rk), L)

    f21 = {(r[0], r[1], r[2], round(float(r[3]), 2)): (num(r[4]), num(r[5])) for r in E["f21"]}
    miss = 0
    for d, nk, prop, line, lt, m, team, game, st, ss, sp in E["udmain"]:
        if st == "N":          # market with no official grade (1Q/1H combos): not evaluable, dropped as in UDALT7
            continue
        pw, pb = f21.get((d, nk, prop, round(float(line), 2)), (None, None))
        if pw is None:
            miss += 1
        m = float(m)
        L = Leg("underdog", d, nk, prop, line, "U", m, team, game, st)
        if abs(m - 1) > 1e-9:
            add("RND_U2", d, rnd_key(d, nk), L)
        if pw is not None:
            add("UA_f21", d, -pw * m / .5345, L)          # every main line, ranked by f2.1 value
            if lt != "regular" and abs(m - 1) > 1e-9 and pw - .5345 / m > .03:
                add("U2", d, -(pw - .5345 / m), L)
        if pb is not None:
            add("UA_base", d, -pb * m / .5345, L)         # every main line, ranked by the value of f2.1's baseline input p_base
            if abs(m - 1) < 1e-9:
                add("U1_base_1x", d, -pb, L)
    emit("meta", ud_main_legs=len(E["udmain"]), ud_main_without_f21=miss)

    for d, nk, prop, line, m, team, game, st, pu, pp in E["flfav"]:
        if pu == "":
            continue
        add("RND_FF", d, rnd_key(d, nk), Leg("fliff", d, nk, prop, line, "U", m, team, game, st))
        e = float(pu) - 1 / float(m)
        if e > 0:
            add("FF", d, -e, Leg("fliff", d, nk, prop, line, "U", m, team, game, st))

    for d, nk, prop, line, side, sp, team, game, sl, fl, st in E["anchor"]:
        v = [float(x) for x in (sl, fl) if x != ""]
        xp = sum(v) / len(v)          # sl/fl in x2_online7_pp are already the probability of the row's own side (O + U = 1)
        line = float(line)
        if line <= 0 or st == "" or (d, nk, prop, line) in disc or sp not in ("", "0", "3"):
            continue
        L = Leg("prizepicks", d, nk, prop, line, side, 1.0, team, game, st)
        add("ANW", d, -xp, L)
        add("RND_ANW", d, rnd_key(d, nk + prop + side), L)
        if abs(line - round(line)) > 1e-6:
            add("RND_ANH", d, rnd_key(d, nk + prop + side), L)
        if abs(line - round(line)) > 1e-6:
            add("ANH", d, -xp, L)

    pools = {k: {d: one_per_player(v) for d, v in days.items()} for k, days in R.items()}
    return pools, slate, conn


# ------------------------------------------------------------------ settlement
@lru_cache(maxsize=None)
def settle_c(app, structure, sig):
    legs = [dict(status={"N": "V"}.get(st, st), team=t, game_id=g, mult=m, side=side, player=i, line_type="standard")
            for i, (st, t, g, m, side) in enumerate(sig)]
    return float(SE.settle_slip(app, structure, legs, mode="conservative"))


def settle(app, structure, legs, d, era="today", betr_std=False):
    tm, gm = {}, {}
    sig = tuple((l.st, tm.setdefault(l.team, "t%d" % len(tm)), gm.setdefault(l.game, "g%d" % len(gm)), l.m,
                 "more" if (l.side == "O" or (betr_std and app == "betr")) else "less") for l in legs)
    v = settle_c(app, structure, sig)
    if era == "paid" and app == "underdog" and len(legs) == 2 and d < UD_35_FROM and v > 1.0 + 1e-9:
        v = math.floor(v * 3.0 / 3.5 * 100 + 0.5) / 100
    return v


# ------------------------------------------------------------------ builder with exposure caps (rebuild, never drop)
class SetDef:
    def __init__(s, pool, n, k, structure, app, uses=1, exclude=None, pair="random"):
        s.pool, s.n, s.k, s.structure, s.app, s.uses, s.exclude, s.pair = pool, n, k, structure, app, uses, exclude, pair


def build_app(app, sets, d, games, pools, rng, state, game_share, player_cap):
    """sets: [(name, SetDef)] of one app, in priority order -> [(name, [legs])]."""
    intended = sum(min(sd.n, len(pools[sd.pool].get(d, []))) * sd.uses // sd.k for _, sd in sets)
    if not intended:
        return []
    cap = max(1, int(game_share * intended)) if (game_share and games >= 3) else 10 ** 9
    while True:
        app_pl, game_n, tot, out = {}, {}, dict(state), []
        for name, sd in sets:
            legs = pools[sd.pool].get(d, [])
            if sd.exclude:
                ex = {l.nk for l in pools[sd.exclude[0]].get(d, [])[:sd.exclude[1]]}
                legs = [l for l in legs if l.nk not in ex]
            # refill: a player already at a cap is skipped and the next rank moves up; the reserve is used only when a cap blocks
            free = [l for l in legs if app_pl.get(l.nk, 0) < sd.uses and tot.get(l.nk, 0) < player_cap]
            core, res = free[:sd.n], free[sd.n:2 * sd.n]
            target = len(core) * sd.uses // sd.k
            order = core if sd.pair == "rank" else [core[i] for i in rng.permutation(len(core))]
            used, seen, made = {}, set(), 0

            def ok(l, slip):
                if used.get(l.nk, 0) >= sd.uses or app_pl.get(l.nk, 0) >= sd.uses or tot.get(l.nk, 0) >= player_cap:
                    return False
                if any(x.nk == l.nk or x.team == l.team for x in slip):
                    return False
                return l.game in {x.game for x in slip} or game_n.get(l.game, 0) < cap

            for rnd in range(sd.uses):
                for a in sorted(order, key=lambda l: used.get(l.nk, 0)):
                    if made >= target:
                        break
                    if not ok(a, []):
                        continue
                    slip = [a]
                    # different games only (as PORT2/RISK7/UDALT7, G=1). The reserve (ranks N+1..2N) is opened only when the game cap blocks a top-N leg.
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
        want = max(1, int(game_share * len(out)))
        if want >= cap:
            break
        cap = want
    state.clear(); state.update(tot)
    return out


PRIORITY = ["fliff", "underdog", "sleeper", "prizepicks", "betr"]


def run(sets, pools, slate, G, days, game_share=.34, player_cap=2, seed=7, keep_slips=False, std=False):
    """sets: ordered [(name, SetDef)]. -> per set and total daily matrices (G x days), both era tables, and slips."""
    names = [n for n, _ in sets]
    nd, ns = len(days), len(names)
    Z = {e: dict(S=np.zeros((ns, G, nd)), N=np.zeros((ns, G, nd)), C=np.zeros((ns, G, nd)), W=np.zeros((ns, G, nd))) for e in ("today", "paid")}
    slips = []
    sg_n = tot_n = 0
    for j, d in enumerate(days):
        live = [(n, sd) for n, sd in sets if d in pools.get(sd.pool, {})]
        if not live:
            continue
        for g in range(G):
            rng = np.random.default_rng([seed, g, int(d.replace("-", ""))])
            state = {}
            for app in PRIORITY:
                mine = [(n, sd) for n, sd in live if sd.app == app]
                if not mine:
                    continue
                for name, legs in build_app(app, mine, d, slate.get(d, 0), pools, rng, state, game_share, player_cap):
                    i = names.index(name); stake = STAKE[app]
                    tot_n += 1; sg_n += len({l.game for l in legs}) < len(legs)
                    for e in ("today", "paid"):
                        v = settle(app, dict(sets)[name].structure, legs, d, e, std)
                        z = Z[e]
                        z["S"][i, g, j] += stake; z["N"][i, g, j] += stake * (v - 1); z["C"][i, g, j] += 1
                        z["W"][i, g, j] += v > 1 + 1e-9
                    if keep_slips:
                        slips.append((g, d, name, app, legs, stake * (settle(app, dict(sets)[name].structure, legs, d, "today", std) - 1)))
    return names, Z, slips, (sg_n / tot_n if tot_n else 0)


# ------------------------------------------------------------------ metrics
def runs(flag):
    if not len(flag):
        return np.array([0])
    x = np.diff(np.concatenate([[0], np.asarray(flag).astype(np.int8), [0]]))
    a, b = np.flatnonzero(x == 1), np.flatnonzero(x == -1)
    return b - a if len(a) else np.array([0])


def boot_dd95(S_, N_, L=170, blk=7, B=4000):
    rng = np.random.default_rng(11)
    G, D = S_.shape
    g = rng.integers(0, G, B)
    st = rng.integers(0, D, (B, L // blk + 1))
    idx = ((st[:, :, None] + np.arange(blk)) % D).reshape(B, -1)[:, :L]
    eq = np.cumsum(N_[g[:, None], idx], 1)
    return float(np.quantile((np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1), .95))


PER = [("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"),
       ("26a", "2026-07-01", NOV), ("26b", "2026-11-09", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")]


def summarize(days, onegame, S_, N_, C, W):
    pl = S_ > 0
    if pl.any(0).sum() < 3:
        return None
    Sm, Nm = S_.mean(0), N_.mean(0)
    on = Sm > 0
    s, n = Sm[on], Nm[on]
    rng = np.random.default_rng(3)
    ix = rng.integers(0, len(s), (3000, len(s)))
    bs = n[ix].sum(1) / s[ix].sum(1)
    P = []
    for g in range(len(S_)):
        eq = np.cumsum(N_[g])
        dd = np.maximum.accumulate(np.maximum(eq, 0)) - eq
        lr = np.concatenate([np.sort(runs((N_[g] < -1e-9)[pl[g]]))[::-1], [0, 0]])
        P.append([dd.max(), lr[0], lr[1], (N_[g][pl[g]] < -1e-9).mean() if pl[g].any() else np.nan,
                  runs(W[g][~onegame] == 0).max(), runs(W[g] == 0).max(), N_[g].min()])
    P = np.array(P, float)
    mdd = float(P[:, 0].mean())
    dd95 = boot_dd95(S_, N_)
    betting = float(pl.sum(1).mean())
    return dict(days=round(betting), slate_days=len(days), spd=float(C.sum() / pl.sum()), stake_day=float(S_.sum() / pl.sum()),
                roi=float(n.sum() / s.sum()), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)), profit=float(Nm.sum()),
                mdd=mdd, l1=float(np.median(P[:, 1])), l2=float(np.median(P[:, 2])), lose_day=float(np.nanmean(P[:, 3])),
                drought=float(np.median(P[:, 4])), drought_all=float(np.median(P[:, 5])), worst_day=float(P[:, 6].mean()),
                boot_dd95=dd95, bank=float(max(mdd, dd95) / .25), slips=float(C.sum(1).mean()))


def rows(section, label, names, Z, days, slate, which=None, eras=("today", "paid"), **tag):
    days = np.array(days)
    onegame = np.array([slate.get(d, 0) <= 1 for d in days])
    idx = list(range(len(names))) if which is None else [names.index(w) for w in which]
    out = {}
    for e in eras:
        z = Z[e]
        if e == "paid" and np.allclose(z["N"][idx], Z["today"]["N"][idx]):
            continue
        S_, N_, C, W = (z[k][idx].sum(0) for k in "SNCW")
        for per, a, b in PER:
            m = (days >= a) & (days <= b)
            if not m.any() or not (S_[:, m] > 0).any():
                continue
            act = np.flatnonzero((S_ > 0).any(0))
            m &= (np.arange(len(days)) >= act[0]) & (np.arange(len(days)) <= act[-1])
            r = summarize(days[m], onegame[m], S_[:, m], N_[:, m], C[:, m], W[:, m])
            if r:
                emit(section, name=label, era=e, period=per, **tag, **r)
                out[(e, per)] = r
    return out


def show(label, out):
    for (e, per), r in out.items():
        print(f"{label:34s} {e:5s} {per:6s} d={r['days']:3d} spd={r['spd']:5.2f} stk={r['stake_day']:6.1f} roi={100*r['roi']:6.1f} "
              f"[{100*r['lo']:.0f},{100*r['hi']:.0f}] $={r['profit']:.0f} dd={r['mdd']:.0f} run={r['l1']:.0f}/{r['l2']:.0f} "
              f"lose={100*r['lose_day']:.0f}% dr={r['drought']:.0f}/{r['drought_all']:.0f} worst={r['worst_day']:.0f} bank={r['bank']:.0f}", flush=True)


# ------------------------------------------------------------------ definitions
def defs(uses=1):
    u = uses
    return {
        "U1": SetDef("U1", 10, 2, "standard", "underdog", u),
        "U2": SetDef("U2", 10, 2, "standard", "underdog", u, exclude=("U1", 10), pair="rank"),
        "F1": SetDef("FL_pub", 5, 2, "max", "fliff", u),
        "F2": SetDef("FL_pub", 10, 2, "max", "fliff", u),
        "F3": SetDef("FF", 30, 2, "max", "fliff", u, pair="rank"),
        "S1": SetDef("SL_strict", 10, 2, "max", "sleeper", u),
        "P1": SetDef("PPH", 10, 4, "flex", "prizepicks", u),
        "P2": SetDef("PPH", 10, 5, "flex", "prizepicks", u),
        "P3": SetDef("PPW", 10, 4, "flex", "prizepicks", u),
        "P4": SetDef("PPW", 10, 5, "flex", "prizepicks", u),
        "P5a": SetDef("ANH", 10, 3, "power", "prizepicks", u),
        "P5b": SetDef("ANH", 10, 4, "flex", "prizepicks", u),
        "B1": SetDef("BE", 10, 4, "flex", "betr", u),
    }


EXTRA = {  # reconciliation and sensitivity rows, not election rows
    "U1 risk7 (prediction legs out only, side status ignored)": SetDef("U1_risk7", 10, 2, "standard", "underdog"),
    "U1 all main lines, f2.1 value rank, real m": SetDef("UA_f21", 10, 2, "standard", "underdog"),
    "U1 all main lines, p_base value rank, real m": SetDef("UA_base", 10, 2, "standard", "underdog"),
    "U1 1.0x only, p_base rank": SetDef("U1_base_1x", 10, 2, "standard", "underdog"),
    "U2 without excluding U1 players": SetDef("U2", 10, 2, "standard", "underdog", pair="rank"),
    "F1 strict-price picks": SetDef("FL_strict", 5, 2, "max", "fliff"),
    "F2 strict-price picks": SetDef("FL_strict", 10, 2, "max", "fliff"),
    "S1 published (non-strict) picks": SetDef("SL_pub", 10, 2, "max", "sleeper"),
    "P5 whole allowed, 3-Power": SetDef("ANW", 10, 3, "power", "prizepicks"),
    "P5 whole allowed, 4-Flex": SetDef("ANW", 10, 4, "flex", "prizepicks"),
    "CTL random multiplier Unders, 2-pick": SetDef("RND_U2", 10, 2, "standard", "underdog", pair="rank"),
    "CTL random Fliff favourites, 2-pick": SetDef("RND_FF", 10, 2, "max", "fliff"),
    "CTL random anchored PP half, 3-Power": SetDef("RND_ANH", 10, 3, "power", "prizepicks"),
    "CTL random anchored PP half, 4-Flex": SetDef("RND_ANH", 10, 4, "flex", "prizepicks"),
}

LABEL = {"U1": "U1 UD 2-pick top10 1.0x", "U2": "U2 UD multiplier-Unders 2-pick", "F1": "F1 Fliff top5 2-pick", "F2": "F2 Fliff top10 2-pick",
         "F3": "F3 Fliff favourites 2-pick", "S1": "S1 Sleeper 2-pick Max", "P1": "P1 PP 4F half", "P2": "P2 PP 5F half", "P3": "P3 PP 4F whole ok",
         "P4": "P4 PP 5F whole ok", "P5a": "P5 PP anchor 3-Power", "P5b": "P5 PP anchor 4-Flex", "B1": "B1 Betr 4F"}

# combined portfolios: (label, sets, uses)
# membership chosen AFTER the single-set results. One PrizePicks ranking per structure: P5a+P5b (or P1+P2) compete for the same players and the
# second one falls to weak ranks. MAXPOS = largest mix in which every component keeps a positive ROI of its own (checked in the "part" rows).
PORTS = [
    ("E6", ["F2", "U1"], 1),
    ("E10", ["F2", "F3", "U1", "U2"], 1),
    ("E14", ["F2", "F3", "U1", "U2", "S1", "P5a", "P2"], 1),
    ("E18", ["F2", "F3", "U1", "U2"], 2),
    ("E23", ["F2", "F3", "U1", "U2", "S1"], 2),
    ("MAXPOS", ["F2", "F3", "U1", "U2", "S1", "P5a"], 2),
]


def season_days(slate, a="2024-07-01"):
    return sorted(d for d in slate if a <= d <= END)


def main():
    pools, slate, conn = load()
    all_days = season_days(slate)
    D = defs()

    def one(name, sd, label, section="single", uses=1, share=.34, std=False, cap_tag="all caps", G=G1):
        sd = SetDef(sd.pool, sd.n, sd.k, sd.structure, sd.app, uses, sd.exclude, sd.pair)
        nm, Z, _, sg = run([(name, sd)], pools, slate, G, all_days, game_share=share, player_cap=2, std=std)
        eras = ("today", "paid") if sd.app == "underdog" else ("today",)
        out = rows(section, label, nm, Z, all_days, slate, eras=eras, cap=cap_tag, same_game_share=sg)
        show(f"{label} | {cap_tag}", out)
        return out

    for k, sd in D.items():
        tabs = [("reduced", False), ("standard", True)] if k == "B1" else [("", False)]
        for tab, std in tabs:
            lab = LABEL[k] + (" " + tab if tab else "")
            one(k, sd, lab, std=std, cap_tag="all caps")
            one(k, sd, lab, share=None, std=std, cap_tag="no game cap")
            one(k, sd, lab, uses=2, std=std, cap_tag="leg twice")
    for lab, sd in EXTRA.items():
        one("x", sd, lab, section="recon", cap_tag="all caps")
        one("x", sd, lab, section="recon", share=None, cap_tag="no game cap")

    # gate for "largest": own ROI positive in 2025-26 and 2026-27 (where they exist) and pooled, single set, leg in 2 slips, conservative tables
    own = {}
    for sec, js in OUT:
        r = json.loads(js)
        if sec == "single" and r["cap"] == "leg twice" and r["era"] == "today" and r["period"] in ("25-26", "26-27", "pooled"):
            own.setdefault(r["name"], {})[r["period"]] = r["roi"]
    pos = [k for k in D if all(v > 0 for v in own.get(LABEL[k] + (" reduced" if k == "B1" else ""), {"x": -1}).values())]
    pos = [k for k in pos if not (k == "F1" and "F2" in pos)]
    emit("meta", maxpos_sets=pos, own=own)
    print("positive components", pos)

    for label, keys, uses in PORTS:
        Du = defs(uses)
        for std in (False, True):
            if std and "B1" not in keys:
                continue
            for cap_tag, share in (("all caps", .34), ("no game cap", None)):
                if std and share is None:
                    continue
                sets = [(k, Du[k]) for k in keys]
                nm, Z, slips, sg = run(sets, pools, slate, GP, all_days, game_share=share, keep_slips=(not std), std=std)
                lab = label + (" betr-standard" if std else "")
                out = rows("port", lab, nm, Z, all_days, slate, sets=keys, uses=uses, cap=cap_tag, same_game_share=sg)
                show(f"{lab} {keys} | {cap_tag}", out)
                if std:
                    continue
                for k in keys:
                    o = rows("part", lab, nm, Z, all_days, slate, which=[k], eras=("today",), set=k, cap=cap_tag)
                    r = o.get(("today", "26-27"))
                    if r:
                        print(f"     part {k}: spd {r['spd']:.2f} roi26 {100*r['roi']:.1f} pooled {100*o.get(('today','pooled'), r)['roi']:.1f} $ {r['profit']:.0f}")
                exposure(lab, cap_tag, nm, Z, slips, all_days, slate)
    spots(pools, slate)
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {S}x2_slate7_out")
            cur.execute(f"CREATE TABLE {S}x2_slate7_out (id serial, section text, data jsonb)")
            with cur.copy(f"COPY {S}x2_slate7_out (section, data) FROM STDIN") as cp:
                for r in OUT:
                    cp.write_row(r)
    elif os.environ.get("DUMP"):
        with open(os.environ["DUMP"], "w") as f:
            for sec, js in OUT:
                f.write(sec + "\t" + js + "\n")
    log("DONE rows", len(OUT))


def exposure(label, cap_tag, names, Z, slips, days, slate):
    """max slips on one leg / player / game, worst day lost to one player / game, correlation of daily profit between sets."""
    for per, a, b in (("26-27", "2026-07-01", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")):
        cnt, loss, gstake = {}, {}, {}
        for g, d, name, app, legs, net in slips:
            if not a <= d <= b:
                continue
            for x in legs:
                for kind, key in (("leg", x.key), ("player", x.nk), ("game", x.game), ("app_game", (app, x.game))):
                    if kind == "game" and any(y.game == x.game for y in legs[:legs.index(x)]):
                        continue
                    if kind == "app_game" and any(y.game == x.game for y in legs[:legs.index(x)]):
                        continue
                    k = (kind, g, d, key)
                    cnt[k] = cnt.get(k, 0) + 1
                for kind, key in (("player", x.nk), ("game", x.game)):
                    if x.st == "L" and net < 0:
                        if kind == "game" and any(y.game == x.game and y.st == "L" for y in legs[:legs.index(x)]):
                            continue
                        k = (kind, g, d, key)
                        loss[k] = loss.get(k, 0) + net
            gstake[(g, d, app)] = gstake.get((g, d, app), 0) + 1
        res = {}
        for kind in ("leg", "player", "game"):
            v = [c for k, c in cnt.items() if k[0] == kind]
            res["max_" + kind] = max(v) if v else 0
        for kind in ("player", "game"):
            w = {}
            for k, v in loss.items():
                if k[0] == kind:
                    w[k[1]] = min(w.get(k[1], 0), v)
            res["worst_day_one_" + kind] = float(np.mean(list(w.values()))) if w else 0
            res["worst_day_one_%s_abs" % kind] = float(min(w.values())) if w else 0
        sh = [c / gstake[(k[1], k[2], k[3][0])] for k, c in cnt.items() if k[0] == "app_game" and slate.get(k[2], 0) >= 3 and gstake[(k[1], k[2], k[3][0])] >= 3]
        res["app_game_share_max"] = max(sh) if sh else 0
        res["app_game_share_over34"] = float(np.mean([s > .34 + 1e-9 for s in sh])) if sh else 0
        dd = np.array(days); m = (dd >= a) & (dd <= b)
        cor = {}
        z = Z["today"]
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                v = []
                for g in range(z["S"].shape[1]):
                    both = (z["S"][i, g] > 0) & (z["S"][j, g] > 0) & m
                    if both.sum() > 10:
                        x, y = z["N"][i, g, both], z["N"][j, g, both]
                        if x.std() and y.std():
                            v.append(np.corrcoef(x, y)[0, 1])
                if v:
                    cor[names[i] + "-" + names[j]] = round(float(np.mean(v)), 2)
        vals = list(cor.values())
        emit("expo", name=label, cap=cap_tag, period=per, corr=cor, corr_min=min(vals) if vals else None,
             corr_max=max(vals) if vals else None, **res)
        print(f"     expo {per}: " + " ".join(f"{k}={v:.2f}" if isinstance(v, float) else f"{k}={v}" for k, v in res.items()),
              "corr", (min(vals), max(vals)) if vals else None)


def spots(pools, slate):
    """5 slips with their raw legs, for the hand check."""
    D = defs()
    for i, (k, d) in enumerate((("U1", "2026-12-01"), ("U2", "2026-11-25"), ("F2", "2026-12-15"), ("P1", "2026-11-25"), ("B1", "2026-12-12"))):
        nm, Z, slips, _ = run([(k, D[k])], pools, slate, 1, [d], keep_slips=True)
        for g, dd, name, app, legs, net in slips[:1]:
            emit("spot", set=k, d=dd, net=net, legs=[[l.nk, l.prop, l.line, l.side, l.m, l.st] for l in legs])
            print("SPOT", k, dd, round(net, 2), [[l.nk, l.prop, l.line, l.side, l.m, l.st] for l in legs])


if __name__ == "__main__":
    main()
