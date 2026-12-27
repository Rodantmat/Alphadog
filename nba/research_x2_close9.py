#!/usr/bin/env python3
"""X2 CLOSE9: close the leftovers of the final slate. Research only, paper only, NBA. Base = research_x2_slate8.py (loaders, sets, options,
settlement; imported, not edited). STAGE list:
 base    reproduce the six options with period-combo legs graded as now stored
 control random-portfolio control, NDRAW draws, same slip counts from the same eligible pools
 null    shuffle null (outcomes permuted within app x day x side x multiplier band) for the options and the structure grid
 caps    game-cap and player-cap alternatives
 void    void / tie / injury-status rules as selection
 stake   set weights, fractional Kelly, inverse variance, daily caps, slip caps (walk-forward)
 corr    set and app dependence, combined drawdown
 struct8 reproduce research_x2_struct8 on the runner (control extract split per app) + shuffle null of the ladder portfolios
Reads nba_research / nba_daily only. Writes only nba_research.x2_close9_out / x2_close9_struct8.
Runner: nba-research-run.yml script=research_x2_close9.py env="STAGE=struct8". Local: DATA_DIR (slate8 extracts + univ.txt, inj.txt), UDV_DIR, NAMES, COMBO."""
import json, math, os, re, sys, time, unicodedata
import multiprocessing as mp
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as S7      # noqa: E402
import research_x2_slate8 as S8      # noqa: E402
import research_x2_struct8 as ST     # noqa: E402  (settle_vec, ladder)

STAGE = os.environ.get("STAGE", "base,control,null,caps,void,stake,corr").split(",")
NDRAW = int(os.environ.get("NDRAW", "1000"))
NPERM = int(os.environ.get("NPERM", "1000"))
G0 = int(os.environ.get("G0", "100"))
PROCS = int(os.environ.get("PROCS", os.cpu_count() or 2))
OUT = []
T0 = time.time()
OPTS = ["CORE", "CORE+", "PREF", "V13", "V25", "V30"]
HON = {"UV2": 5., "UVF4r": 10., "F2": 8., "F15": 7., "F20": 6., "F3": 5.5, "P5a": 4., "P5b": 4., "S1": 0.}
HON_OPT = {"CORE": 7, "CORE+": 7, "PREF": 6, "V13": 6, "V25": 4, "V30": 4}
PERIODS = [("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"),
           ("to Nov 8", "2026-07-01", "2026-11-08"), ("from Nov 9", "2026-11-09", "2027-06-30"), ("H1", "2026-07-01", "2026-11-19"),
           ("H2", "2026-11-20", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")]


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    OUT.append((section, json.dumps(S7.clean(r))))


# ------------------------------------------------------------------ extra extracts
def q_univ(app, a, b, sides):
    return f"""WITH l AS (SELECT app, game_date d, name_key nk, prop, line, side, round(mult::numeric,3) m, team, game_id g,
 row_number() OVER (PARTITION BY app,game_date,name_key,side ORDER BY md5(prop||line::text)) rn FROM nba_research.x2_legs
 WHERE app='{app}' AND side IN ({sides}) AND game_date>='{a}' AND game_date<='{b}' AND line_type='regular' AND is_alt IS NOT TRUE
 AND playable IS NOT FALSE AND coalesce(side_status,1)=1 AND coalesce(special,0)=0 AND line>0 AND mult IS NOT NULL)
 SELECT concat_ws('|',left(l.app,1),l.d,l.nk,l.prop,l.line,l.side,l.m,coalesce(l.team,''),coalesce(l.g,''),s.status) FROM l
 JOIN nba_research.x2_settle_legs s ON s.game_date=l.d AND s.app=l.app AND s.name_key=l.nk AND s.prop=l.prop AND s.line=l.line AND s.side=l.side
 WHERE l.rn<=3 AND s.game_date>='{a}' AND s.game_date<='{b}' AND s.app='{app}'"""


Q_INJ = """WITH s AS (SELECT game_date, team, max(snapshot_ts) ts FROM nba_daily.injury_report_snapshots WHERE game_date>='{a}'
 AND game_date<'{b}' AND snapshot_ts <= (game_date + time '14:00') AT TIME ZONE 'America/Los_Angeles' GROUP BY 1,2)
 SELECT DISTINCT concat_ws('|',i.game_date,left(i.status,1),i.player_name) FROM nba_daily.injury_report_snapshots i JOIN s
 ON s.game_date=i.game_date AND s.team=i.team AND s.ts=i.snapshot_ts WHERE i.status IN ('Questionable','Doubtful','Probable','Available')"""


def nkey(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z]", "", s)
    return re.sub(r"(jr|sr|iii|ii|iv)$", "", s)


def inj_key(name):
    p = [x.strip() for x in name.split(",", 1)]
    if len(p) == 2:
        last = re.sub(r"\b(Jr|Sr|III|II|IV)\b\.?", "", p[0])
        return nkey(p[1] + last)
    return nkey(name)


def read_extra(conn):
    d = os.environ.get("DATA_DIR")
    if d:
        univ = open(os.path.join(d, "univ.txt")).read().split("\n")
        inj = open(os.path.join(d, "inj.txt")).read().split("\n")
    else:
        univ, inj = [], []
        for app, sides in (("fliff", "'O','U'"), ("sleeper", "'U'")):
            for a, b in (("2026-10-01", "2026-10-31"), ("2026-11-01", "2026-11-30"), ("2026-12-01", "2026-12-22")):
                univ += S8.read_lines(conn, q_univ(app, a, b, sides))
        for a, b in S8.month_starts():
            inj += S8.read_lines(conn, Q_INJ.format(a=a, b=b))
    I = {}
    for x in inj:
        if x:
            day, st, name = x.split("|", 2)
            I[(day, inj_key(name))] = st
    return [x.split("|") for x in univ if x], I


# ------------------------------------------------------------------ data
DATA = {}


def mk(app, d, nk, prop, line, side, m, team, game, st):
    L = S7.Leg(app, d, nk, prop, line, side, m, team, game, st)
    L.game = S8.norm_game(L.game)
    return L


def load_all():
    conn = None
    if not os.environ.get("DATA_DIR"):
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        conn.execute("SET statement_timeout = '900s'")
        conn.execute("SET max_parallel_workers_per_gather = 0")
    udv = S8.raw_udv(conn)
    S8.GR.update(S8.raw_grades(conn))
    pools, slate = S8.load("drop", conn, udv)
    days = S7.season_days(slate)
    univ, inj = read_extra(conn)
    U = {k: {} for k in ("UV", "FL_pub", "FL_both", "FF", "ANH", "SL_strict")}

    def put(u, L):
        U[u].setdefault(L.d, {}).setdefault(L.nk, []).append(L)

    for d, nk, prop, line, m, team, game, st, pw in udv:
        if d > S8.END or pw == "" or float(line) <= 0:
            continue
        st = S8.GR.get(("underdog", d, nk, prop, float(line), "U"), st)
        if st != "N":
            put("UV", mk("underdog", d, nk, prop, line, "U", float(m or 1), team, game, st))
    for a, d, nk, prop, line, side, m, team, game, st in univ:
        if d > S8.END or st == "N":
            continue
        L = mk(S7.APP[a], d, nk, prop, line, side, m, team, game, st)
        if a == "f":
            put("FL_both", L)
            if side == "U":
                put("FL_pub", L)
        else:
            put("SL_strict", L)
    for r in S8.extract("flfav", conn):
        d, nk, prop, line, m, team, game, st, pu, pp = r
        if st != "N":
            put("FF", mk("fliff", d, nk, prop, line, "U", m, team, game, st))
    disc = {(r[0], r[1], r[2], float(r[3])) for r in S8.extract("disc", conn)}
    for r in S8.extract("anchor", conn):
        d, nk, prop, line, side, sp, team, game, sl, fl, st = r
        line = float(line)
        if line <= 0 or st in ("", "N") or (d, nk, prop, line) in disc or sp not in ("", "0", "3") or abs(line - round(line)) < 1e-6:
            continue
        put("ANH", mk("prizepicks", d, nk, prop, line, side, 1.0, team, game, st))
    DATA.update(pools=pools, slate=slate, days=days, U=U, inj=inj, conn=conn)
    log("loaded: days", len(days), "universe legs", {k: sum(len(x) for v in U[k].values() for x in v.values()) for k in U}, "injury", len(inj))


# ------------------------------------------------------------------ builder (slate8 build_app with the cap made a parameter)
def build(app, sets, d, games, pools, rng, state, app_pl0, capn, player_cap):
    """slate8.build_app; capn = fixed max slips per game in this scope (10**9 = none). Returns slips and the new total player counts."""
    app_pl, game_n, tot, out = dict(app_pl0), {}, dict(state), []
    cap = capn(games)
    for name, sd in sets:
        legs = pools[sd.pool].get(d, [])
        free = [l for l in legs if app_pl.get(l.nk, 0) < sd.app_uses and tot.get(l.nk, 0) < player_cap]
        core, res = free[:sd.n], free[sd.n:2 * sd.n]
        target = S8.intended_of(sd, len(core))
        order = core if sd.pair == "rank" else [core[i] for i in rng.permutation(len(core))]
        used, seen, made = {}, set(), 0

        def ok(l, slip):
            if used.get(l.nk, 0) >= sd.uses or app_pl.get(l.nk, 0) >= sd.app_uses or tot.get(l.nk, 0) >= player_cap:
                return False
            for x in slip:
                if x.nk == l.nk or x.team == l.team:
                    return False
            return game_n.get(l.game, 0) < cap or any(x.game == l.game for x in slip)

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
                    if all(c.game != x.game for x in slip) and ok(c, slip):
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
    return out, tot


def scoped(app, sets, d, games, pools, rng, state, app_pl0, scope_intended, mode, val, player_cap):
    """one cap scope. mode 'pct' = max(1,int(val x intended)) then shrunk to val x built (slate8); 'n' = fixed; 'none'."""
    if mode == "none" or games < 3:
        return build(app, sets, d, games, pools, rng, state, app_pl0, lambda g: 10 ** 9, player_cap)
    if mode == "n":
        return build(app, sets, d, games, pools, rng, state, app_pl0, lambda g: val, player_cap)
    cap = max(1, int(val * scope_intended))
    while True:
        out, tot = build(app, sets, d, games, pools, rng, state, app_pl0, lambda g: cap, player_cap)
        if not out:
            return out, tot
        want = max(1, int(val * len(out)))
        if want >= cap:
            return out, tot
        cap = want


def day_slips(ps, pools, d, games, rng, scope="set", mode="pct", val=.34, player_cap=2):
    """-> [(set name, app, Set, legs)] for one day. scope set | app | all (one cap across every app)."""
    live = [(n, sd) for n, sd in ps if d in pools.get(sd.pool, {})]
    if not live:
        return []
    SD = dict(ps)
    if scope == "all" and mode == "pct" and games >= 3:
        total = sum(S8.intended_of(sd, len(pools[sd.pool][d])) for _, sd in live)
        cap = max(1, int(val * total))
        while True:
            got = _day_all(live, pools, d, games, np.random.default_rng(rng.bit_generator.seed_seq), cap, player_cap)
            want = max(1, int(val * len(got)))
            if not got or want >= cap:
                return [(n, SD[n].app, SD[n], legs) for n, legs in got]
            cap = want
    state, out = {}, []
    for app in S7.PRIORITY:
        mine = [(n, sd) for n, sd in live if sd.app == app]
        if not mine:
            continue
        if scope == "app":
            intended = sum(S8.intended_of(sd, len(pools[sd.pool][d])) for _, sd in mine)
            got, state = scoped(app, mine, d, games, pools, rng, state, {}, intended, mode, val, player_cap) if intended else ([], state)
        else:
            got, app_pl = [], {}
            for one in mine:
                intended = S8.intended_of(one[1], len(pools[one[1].pool][d]))
                if not intended:
                    continue
                g1, state = scoped(app, [one], d, games, pools, rng, state, app_pl, intended, mode, val, player_cap)
                for _, legs in g1:
                    for x in legs:
                        app_pl[x.nk] = app_pl.get(x.nk, 0) + 1
                got += g1
        out += got
    return [(n, SD[n].app, SD[n], legs) for n, legs in out]


def _day_all(live, pools, d, games, rng, cap, player_cap):
    """one game counter across all apps and sets."""
    ordered = [x for app in S7.PRIORITY for x in live if x[1].app == app]
    state, out, counts, app_pl = {}, [], {}, {}
    for one in ordered:
        app = one[1].app
        used_games = dict(counts)
        g1, state = build(app, [one], d, games, pools, rng, state, app_pl.get(app, {}), lambda g: 10 ** 9 if not used_games else cap, player_cap)
        # apply the shared counter: keep slips in order while every game is still under the cap
        kept = []
        for n, legs in g1:
            gs = {x.game for x in legs}
            if all(counts.get(gm, 0) < cap for gm in gs):
                kept.append((n, legs))
                for gm in gs:
                    counts[gm] = counts.get(gm, 0) + 1
                for x in legs:
                    app_pl.setdefault(app, {})[x.nk] = app_pl.get(app, {}).get(x.nk, 0) + 1
        out += kept
    return out


def collect(ps, pools, G, days, scope="set", mode="pct", val=.34, player_cap=2, skip_under=0, seed=7):
    """all slips of a portfolio: list of (g, j, set index, app, Set, legs)."""
    slate = DATA["slate"]
    names = [n for n, _ in ps]
    ix = {n: i for i, n in enumerate(names)}
    out = []
    for j, d in enumerate(days):
        games = slate.get(d, 0)
        if games < skip_under:
            continue
        dk = int(d.replace("-", ""))
        for g in range(G):
            rng = np.random.default_rng([seed, g, dk])
            for name, app, sd, legs in day_slips(ps, pools, d, games, rng, scope, mode, val, player_cap):
                out.append((g, j, ix[name], app, sd, legs))
    return out


# ------------------------------------------------------------------ vectorised settlement of a slip list
class Slips:
    def __init__(s, slips, names, G, days, reg=None):
        s.names, s.G, s.days = names, G, days
        n = len(slips)
        s.g = np.fromiter((x[0] for x in slips), np.int64, n)
        s.j = np.fromiter((x[1] for x in slips), np.int64, n)
        s.i = np.fromiter((x[2] for x in slips), np.int64, n)
        s.reg = reg if reg is not None else Reg()
        groups = {}
        for r, (g, j, i, app, sd, legs) in enumerate(slips):
            a = "betrs" if (app == "betr" and sd.std) else app
            kind = "X" if sd.structure == "flex" else "P"
            groups.setdefault((a, kind, sd.k), [[], []])
            groups[(a, kind, sd.k)][0].append(r); groups[(a, kind, sd.k)][1].append([s.reg.add(l) for l in legs])
        s.groups = {k: (np.array(v[0]), np.array(v[1], np.int64)) for k, v in groups.items()}
        s.stake = np.zeros(n); s.apps = [x[3] for x in slips]
        for r, x in enumerate(slips):
            s.stake[r] = S7.STAKE[x[3]]
        early = np.array([d for d in days])[s.j] if n else np.array([], dtype="<U10")
        s.date = early

    def payout(s, status=None, era="today"):
        st = s.reg.status() if status is None else status
        mult = s.reg.mult()
        v = np.zeros(len(s.g))
        for (app, kind, k), (rows_, ids) in s.groups.items():
            S = st[ids]
            p = ST.settle_vec(app, kind, k, S, mult[ids])
            if era == "paid" and app == "underdog":
                p = paid_adjust(p, k, S, s.date[rows_])
            v[rows_] = p
        return v

    def mats(s, v=None, stake=None, status=None, era="today"):
        """(S,N,C,W) each sets x G x days."""
        if v is None:
            v = s.payout(status, era)
        stake = s.stake if stake is None else stake
        ns, G, nd = len(s.names), s.G, len(s.days)
        ix = (s.i * G + s.g) * nd + s.j
        f = lambda w: np.bincount(ix, weights=w, minlength=ns * G * nd).reshape(ns, G, nd)
        return f(stake), f(stake * (v - 1)), f((stake > 0).astype(float)), f(((v > 1 + 1e-9) & (stake > 0)).astype(float))


def paid_adjust(p, n, S, dates):
    """Underdog as paid: older 2-pick and flex tables (same factors as slate8.settle)."""
    live = (S != 2).sum(1); miss = (S == 0).sum(1)
    old2 = dates < S7.UD_35_FROM
    f = np.ones(len(p))
    two = (n == 2) | (live == 2)
    f[two & old2] = 3.0 / 3.5
    three = ~two & (live == 3) & old2
    f[three & (miss == 0)] = 3.0 / 3.25; f[three & (miss == 1)] = 1.0 / 1.09
    four = ~two & (live == 4) & (dates < "2026-10-20")
    f[four & (miss == 0)] = S8.OLD_FLEX4[0] / 7.2; f[four & (miss == 1)] = S8.OLD_FLEX4[1] / 1.4
    ch = (p > 0) & (live >= 2) & (f != 1.0)
    return np.where(ch, np.floor(p * f * 100 + 0.5) / 100, p)


class Reg:
    """registry of distinct legs -> status / multiplier arrays."""

    def __init__(s):
        s.ids, s.st, s.m, s.grp = {}, [], [], []
        s.gc = {}
        s._a = None

    def add(s, l):
        k = (l.app, l.d, l.nk, l.prop, l.line, l.side)
        i = s.ids.get(k)
        if i is None:
            i = s.ids[k] = len(s.st)
            s.st.append({"W": 1, "L": 0}.get(l.st, 2)); s.m.append(l.m)
            band = int(round(l.m * 5)) if l.app in ("fliff", "sleeper") else (0 if l.app != "underdog" else int(l.m > 1.05) - int(l.m < .95))
            s.grp.append(s.gc.setdefault((l.app, l.d, l.side, band), len(s.gc)))
            s._a = None
        return i

    def arrays(s):
        if s._a is None:
            s._a = (np.array(s.st, np.int8), np.array(s.m, float), np.array(s.grp, np.int64))
        return s._a

    def status(s):
        return s.arrays()[0]

    def mult(s):
        return s.arrays()[1]


def shuffled(reg, rng, order0):
    """statuses permuted within group. order0 = indices sorted by group."""
    st, _, grp = reg.arrays()
    o = np.lexsort((rng.random(len(grp)), grp))
    out = np.empty_like(st)
    out[order0] = st[o]
    return out


# ------------------------------------------------------------------ metrics
def onegame(days):
    return np.array([DATA["slate"].get(d, 0) <= 1 for d in days])


def summ(Z, days, which=None, periods=("24-25", "25-26", "26-27", "to Nov 8", "from Nov 9", "H1", "H2", "pooled")):
    idx = slice(None) if which is None else which
    S_, N_, C, W = (z[idx].sum(0) if z[idx].ndim == 3 else z[idx] for z in Z)
    d = np.array(days)
    og = onegame(days)
    act = np.flatnonzero((S_ > 0).any(0))
    out = {}
    if not len(act):
        return out
    rng_ix = np.zeros(len(d), bool); rng_ix[act[0]:act[-1] + 1] = True
    for per, a, b in PERIODS:
        if per not in periods:
            continue
        m = (d >= a) & (d <= b) & rng_ix
        if not m.any() or not (S_[:, m] > 0).any():
            continue
        r = S7.summarize(d[m], og[m], S_[:, m], N_[:, m], C[:, m], W[:, m])
        if r:
            out[per] = r
    return out


def row(r):
    return dict(roi=round(100 * r["roi"], 1), lo=round(100 * r["lo"], 1), hi=round(100 * r["hi"], 1), spd=round(r["spd"], 2),
                usd=round(r["stake_day"], 1), profit=round(r["profit"]), mdd=round(r["mdd"]), l1=r["l1"], l2=r["l2"], lose=round(100 * r["lose_day"]),
                dr=r["drought"], dra=r["drought_all"], worst=round(r["worst_day"]), bank=round(r["bank"]), days=r["days"])


def fmt(label, o, pers=("26-27", "pooled")):
    s = label
    for p in pers:
        if p in o:
            r = o[p]
            s += (f" | {p}: roi {100*r['roi']:.1f} [{100*r['lo']:.0f},{100*r['hi']:.0f}] spd {r['spd']:.1f} $ {r['profit']:.0f} dd {r['mdd']:.0f} "
                  f"run {r['l1']:.0f}/{r['l2']:.0f} lose {100*r['lose_day']:.0f} dr {r['drought']:.0f}/{r['drought_all']:.0f} worst {r['worst_day']:.0f} bank {r['bank']:.0f}")
    print(s, flush=True)


def ports():
    P = S8.portfolios()
    return {k: P[k] for k in OPTS}


def base_slips(label, G=None, **kw):
    ps = ports()[label]
    G = G or G0
    days = DATA["days"]
    sl = collect(ps, kw.pop("pools", DATA["pools"]), G, days, **kw)
    return Slips(sl, [n for n, _ in ps], G, days), sl


def stage_base():
    for label in OPTS:
        X, sl = base_slips(label)
        Z = X.mats()
        o = summ(Z, X.days)
        for p, r in o.items():
            emit("base", opt=label, era="today", period=p, **row(r))
        fmt("BASE " + label, o, ("26-27", "pooled", "to Nov 8", "from Nov 9"))
        op = summ(X.mats(era="paid"), X.days, periods=("24-25", "25-26", "pooled"))
        for p, r in op.items():
            emit("base", opt=label, era="paid", period=p, **row(r))
        fmt("BASE paid " + label, op, ("24-25", "25-26", "pooled"))
        for i, n in enumerate(X.names):
            oo = summ(Z, X.days, which=[i], periods=("26-27", "pooled"))
            for p, r in oo.items():
                emit("base_set", opt=label, set=n, period=p, **row(r))
        # check the vector settlement against slate8.settle on every slip
        bad = 0
        v = X.payout(); vp = X.payout(era="paid")
        for r_, (g, j, i, app, sd, legs) in enumerate(sl[::7]):
            k = r_ * 7
            a = S8.settle(app, sd.structure, legs, X.days[j], "today", sd.std); b = S8.settle(app, sd.structure, legs, X.days[j], "paid", sd.std)
            bad += abs(a - v[k]) > 1e-6 or abs(b - vp[k]) > 1e-6
        log("settlement check", label, len(sl[::7]), "slips,", bad, "mismatches")
        emit("check", opt=label, checked=len(sl[::7]), mismatch=int(bad))


# ------------------------------------------------------------------ random-portfolio control
def draw_pools(seed, universe_map):
    """random ranking of each eligible universe, one leg per player, cut to the elected pool's size that day."""
    pools, U = DATA["pools"], DATA["U"]
    R = {}
    for pi, (p, u) in enumerate(universe_map.items()):
        rng = np.random.default_rng([99, seed, pi])
        out = {}
        for d, elected in pools[p].items():
            by = U[u].get(d)
            if not by:
                continue
            players = list(by.values())
            take = min(len(players), len(elected), 60)
            perm = rng.permutation(len(players))[:take]
            out[d] = [players[x][int(rng.integers(len(players[x])))] for x in perm]
        R[p] = out
    return R


UMAP = {"UV": "UV", "FL_pub": "FL_pub", "FF": "FF", "ANH": "ANH", "SL_strict": "SL_strict"}
CPER = ("24-25", "25-26", "26-27", "to Nov 8", "from Nov 9", "pooled")


def quick(Z, days):
    """one-draw statistics of a portfolio (G=1): roi per period, maxDD and losing run 26-27."""
    S_, N_ = Z[0].sum(0)[0], Z[1].sum(0)[0]
    d = np.array(days)
    res = {}
    for per, a, b in PERIODS:
        m = (d >= a) & (d <= b)
        s = S_[m].sum()
        res[per] = N_[m].sum() / s if s else np.nan
    m = d >= "2026-07-01"
    x = N_[m][S_[m] > 0]
    eq = np.cumsum(x)
    res["mdd"] = float((np.maximum.accumulate(np.maximum(eq, 0)) - eq).max()) if len(x) else 0
    res["run"] = float(S7.runs(x < -1e-9).max()) if len(x) else 0
    res["profit"] = float(x.sum())
    return res


def control_job(a):
    seed, both = a
    um = dict(UMAP, FL_pub="FL_both") if both else UMAP
    R = draw_pools(seed, um)
    days = DATA["days"]
    out = {}
    for label, ps in ports().items():
        sl = collect(ps, R, 1, days, seed=1000 + seed)
        X = Slips(sl, [n for n, _ in ps], 1, days)
        Z = X.mats()
        q = quick(Z, days)
        d = np.array(days)
        m = d >= "2026-07-01"
        for i, n in enumerate(X.names):
            s = Z[0][i][:, m].sum()
            q["set:" + n] = Z[1][i][:, m].sum() / s if s else np.nan
            sp = Z[0][i].sum()
            q["setp:" + n] = Z[1][i].sum() / sp if sp else np.nan
        q["n26"] = float(Z[2][:, :, m].sum()); q["n"] = float(Z[2].sum())
        out[label] = q
    return out


def stage_control():
    days = DATA["days"]
    obs = {}
    for label in OPTS:
        X, sl = base_slips(label)
        Z = X.mats()
        o = {}
        d = np.array(days)
        for per, a, b in PERIODS:
            m = (d >= a) & (d <= b)
            s = Z[0][:, :, m].sum()
            o[per] = Z[1][:, :, m].sum() / s if s else np.nan
        m = d >= "2026-07-01"
        S_, N_ = Z[0].sum(0)[:, m], Z[1].sum(0)[:, m]
        seed_roi = N_.sum(1) / S_.sum(1)
        o["pair_q05"], o["pair_q95"] = np.quantile(seed_roi, [.05, .95])
        o["n26"] = Z[2][:, :, m].sum() / X.G; o["n"] = Z[2].sum() / X.G
        o["mdd"] = summ(Z, days, periods=("26-27",))["26-27"]["mdd"]
        for i, n in enumerate(X.names):
            s = Z[0][i][:, m].sum()
            o["set:" + n] = Z[1][i][:, m].sum() / s if s else np.nan
            sp = Z[0][i].sum(); o["setp:" + n] = Z[1][i].sum() / sp if sp else np.nan
        obs[label] = o
    log("control: observed ready")
    for both, nd in ((False, NDRAW), (True, max(100, NDRAW // 4))):
        with mp.get_context("fork").Pool(PROCS) as pool:
            res = []
            for k, r in enumerate(pool.imap(control_job, [(s, both) for s in range(nd)], chunksize=5)):
                res.append(r)
                if k % 100 == 0:
                    log("control draw", k, "both" if both else "same-side")
        tag = "fliff_both_sides" if both else "same_side"
        for label in OPTS:
            o = obs[label]
            for per in CPER:
                v = np.array([r[label][per] for r in res], float)
                v = v[~np.isnan(v)]
                if not len(v) or np.isnan(o[per]):
                    continue
                emit("control", universe=tag, opt=label, period=per, draws=len(v), obs=100 * o[per], rnd_mean=100 * v.mean(),
                     q05=100 * np.quantile(v, .05), q95=100 * np.quantile(v, .95), max=100 * v.max(), p=float((v >= o[per]).mean()),
                     p_pos=float((v > 0).mean()), selection=100 * (o[per] - v.mean()))
                if per in ("26-27", "pooled"):
                    print(f"CTL {tag} {label} {per}: obs {100*o[per]:.1f} random mean {100*v.mean():.1f} q05..q95 {100*np.quantile(v,.05):.1f}..{100*np.quantile(v,.95):.1f}"
                          f" max {100*v.max():.1f} p {(v>=o[per]).mean():.3f} P(rnd>0) {(v>0).mean():.2f} selection {100*(o[per]-v.mean()):.1f}")
            mdd = np.array([r[label]["mdd"] for r in res]); n26 = np.array([r[label]["n26"] for r in res])
            emit("control_risk", universe=tag, opt=label, obs_mdd=o["mdd"], rnd_mdd=float(mdd.mean()), rnd_run=float(np.median([r[label]["run"] for r in res])),
                 obs_slips26=o["n26"], rnd_slips26=float(n26.mean()), pair_q05=100 * o["pair_q05"], pair_q95=100 * o["pair_q95"],
                 rnd_profit=float(np.mean([r[label]["profit"] for r in res])))
            print(f"CTL {tag} {label}: maxDD obs {o['mdd']:.0f} random {mdd.mean():.0f}; slips 26-27 obs {o['n26']:.0f} random {n26.mean():.0f}; "
                  f"single-pairing 5-95% {100*o['pair_q05']:.1f}..{100*o['pair_q95']:.1f}")
            for key in [k for k in o if k.startswith("set")]:
                v = np.array([r[label].get(key, np.nan) for r in res], float); v = v[~np.isnan(v)]
                if len(v) and not np.isnan(o[key]):
                    emit("control_set", universe=tag, opt=label, set=key, obs=100 * o[key], rnd_mean=100 * v.mean(), q95=100 * np.quantile(v, .95),
                         p=float((v >= o[key]).mean()))
                    if label in ("PREF", "V30"):
                        print(f"CTLSET {tag} {label} {key}: obs {100*o[key]:.1f} random {100*v.mean():.1f} q95 {100*np.quantile(v,.95):.1f} p {(v>=o[key]).mean():.3f}")


# ------------------------------------------------------------------ shuffle null
def register_universe(reg):
    for u, days_ in DATA["U"].items():
        for by in days_.values():
            for ls in by.values():
                for l in ls:
                    reg.add(l)
    for p, days_ in DATA["pools"].items():
        for ls in days_.values():
            for l in ls:
                reg.add(l)


NULLCTX = {}


def null_job(t):
    reg, order0, items = NULLCTX["reg"], NULLCTX["order0"], NULLCTX["items"]
    st = shuffled(reg, np.random.default_rng([5, t]), order0)
    out = []
    for X, masks in items:
        v = X.payout(st)
        out.append([float((X.stake[m] * (v[m] - 1)).sum() / X.stake[m].sum()) if m.any() else np.nan for m in masks])
    return out


def run_null(items, reg, nperm):
    st, m, grp = reg.arrays()
    NULLCTX.update(reg=reg, order0=np.argsort(grp, kind="stable"), items=items)
    with mp.get_context("fork").Pool(PROCS) as pool:
        res = pool.map(null_job, range(nperm), chunksize=5)
    return np.array(res, float)


def stage_null():
    days = DATA["days"]
    pers = ("26-27", "from Nov 9", "pooled", "H1", "H2")

    def masks(X):
        out = []
        for per in pers:
            a, b = [(x, y) for p, x, y in PERIODS if p == per][0]
            out.append((X.date >= a) & (X.date <= b))
        return out

    # 1. options
    reg = Reg(); register_universe(reg)
    items = []
    for label in OPTS:
        ps = ports()[label]
        X = Slips(collect(ps, DATA["pools"], 10, days), [n for n, _ in ps], 10, days, reg)
        items.append((X, masks(X)))
    obs = [[float((X.stake[m] * (X.payout()[m] - 1)).sum() / X.stake[m].sum()) for m in ms] for X, ms in items]
    res = run_null(items, reg, NPERM)
    for i, label in enumerate(OPTS):
        for j, per in enumerate(pers):
            v = res[:, i, j]
            emit("null_opt", opt=label, period=per, obs=100 * obs[i][j], null_mean=100 * v.mean(), q95=100 * np.quantile(v, .95), max=100 * v.max(),
                 p=float((1 + (v >= obs[i][j]).sum()) / (1 + len(v))))
            print(f"NULL {label} {per}: obs {100*obs[i][j]:.1f} null mean {100*v.mean():.1f} q95 {100*np.quantile(v,.95):.1f} max {100*v.max():.1f} p {(1+(v>=obs[i][j]).sum())/(1+len(v)):.4f}")
    log("option null done")
    # 2. the SLATE8 structure grid
    specs = [("UV", 10, "underdog", [(2, "standard")] + [(k, "flex") for k in (3, 4, 5, 6)], False),
             ("FL_pub", 5, "fliff", [(k, "max") for k in (2, 3, 4, 5, 6)], False),
             ("FL_pub", 10, "fliff", [(k, "max") for k in (2, 3, 4, 5, 6)], False),
             ("FF", 30, "fliff", [(k, "max") for k in (2, 3, 4, 5, 6)], False),
             ("SL_strict", 10, "sleeper", [(k, "max") for k in (2, 3, 4, 5, 6)] + [(k, "flex") for k in (3, 4, 5, 6)], False)]
    for p in ("PPH", "PPW", "ANH"):
        specs.append((p, 10, "prizepicks", [(k, t) for t in ("power", "flex") for k in (2, 3, 4, 5, 6)], False))
    for std in (False, True):
        specs.append(("BE", 10, "betr", [(k, t) for t in ("perfect", "flex") for k in (2, 3, 4, 5, 6)], std))
    reg = Reg(); register_universe(reg)
    items, names = [], []
    for pool, n, app, sts, std in specs:
        for k, t in sts:
            name = f"{pool}{n}{'std' if std else ''}|{k}|{t}"
            sd = S8.Set(pool, n, k, t, app, pair="rank" if pool == "FF" else "random", std=std)
            sl = collect([(name, sd)], DATA["pools"], 30, days)
            if not sl:
                continue
            X = Slips(sl, [name], 30, days, reg)
            ms = masks(X)
            if ms[0].sum() < 30 * 20:
                continue
            items.append((X, [ms[0], ms[2]])); names.append((name, k))
    obs = np.array([[float((X.stake[m] * (X.payout()[m] - 1)).sum() / X.stake[m].sum()) for m in ms] for X, ms in items])
    log("grid cells", len(items))
    res = run_null(items, reg, NPERM)
    small = np.array([k <= 3 for _, k in names]); own = np.array([(k <= 3) or ("flex" in n and k == 4) for n, k in names])
    for j, per in enumerate(("26-27", "pooled")):
        v = res[:, :, j]
        mu, sdv = v.mean(0), v.std(0) + 1e-9
        t_obs = (obs[:, j] - mu) / sdv; t_null = (v - mu) / sdv
        for lab, mask in (("all", np.ones(len(names), bool)), ("2-3 picks", small), ("2-3 picks and 4-flex", own)):
            best = int(np.where(mask, obs[:, j], -9).argmax()); tb = int(np.where(mask, t_obs, -9).argmax())
            emit("null_grid", period=per, family=lab, cells=int(mask.sum()), best=names[best][0], best_roi=100 * obs[best, j],
                 p_family_raw=float((v[:, mask].max(1) >= obs[best, j]).mean()), best_t=names[tb][0], best_t_roi=100 * obs[tb, j], t=float(t_obs[tb]),
                 p_family_t=float((t_null[:, mask].max(1) >= t_obs[tb]).mean()))
            print(f"GRIDNULL {per} {lab}: {mask.sum()} cells; best raw {names[best][0]} {100*obs[best,j]:.0f}% p_fam {(v[:,mask].max(1)>=obs[best,j]).mean():.3f}; "
                  f"best studentized {names[tb][0]} {100*obs[tb,j]:.1f}% t {t_obs[tb]:.2f} p_fam {(t_null[:,mask].max(1)>=t_obs[tb]).mean():.3f}")
        for c, (n, k) in enumerate(names):
            padj = float((t_null.max(1) >= t_obs[c]).mean())
            emit("null_cell", period=per, cell=n, obs=100 * obs[c, j], null_mean=100 * mu[c], p=float((1 + (v[:, c] >= obs[c, j]).sum()) / (1 + len(v))), p_fam=padj)
            if per == "26-27" or "UV" in n:
                print(f"CELL {per} {n:22s} obs {100*obs[c,j]:6.1f} null {100*mu[c]:6.1f} p {(1+(v[:,c]>=obs[c,j]).sum())/(1+len(v)):.3f} p_fam {padj:.3f}")


# ------------------------------------------------------------------ caps
def game_stats(X, sl, Z):
    """max share of an app's daily slips on one game, and worst one-game loss (slips that lost and contain a lost leg of the game)."""
    v = X.payout()
    loss, appg, appn = {}, {}, {}
    for r, (g, j, i, app, sd, legs) in enumerate(sl):
        net = X.stake[r] * (v[r] - 1)
        appn[(g, j, app)] = appn.get((g, j, app), 0) + 1
        for gm in {x.game for x in legs}:
            appg[(g, j, app, gm)] = appg.get((g, j, app, gm), 0) + 1
        if net < 0:
            for gm in {x.game for x in legs if x.st == "L"}:
                loss[(g, j, gm)] = loss.get((g, j, gm), 0) + net
    sh = [c / appn[k[:3]] for k, c in appg.items() if appn[k[:3]] >= 3 and DATA["slate"].get(X.days[k[1]], 0) >= 3 and X.days[k[1]] >= "2026-07-01"]
    l26 = [x for k, x in loss.items() if X.days[k[1]] >= "2026-07-01"]
    return dict(over34=float(np.mean([s > .34 + 1e-9 for s in sh])) if sh else 0, maxshare=max(sh) if sh else 0, worst_game=min(l26) if l26 else 0)


CAPS = [("base: per-set 34%", {}), ("no cap", dict(mode="none")), ("per-set max 1", dict(mode="n", val=1)), ("per-set max 2", dict(mode="n", val=2)),
        ("per-set max 3", dict(mode="n", val=3)), ("per-set 20%", dict(val=.20)), ("per-set 25%", dict(val=.25)), ("per-set 50%", dict(val=.50)),
        ("cross-set (per app) 34%", dict(scope="app")), ("cross-set (per app) max 3", dict(scope="app", mode="n", val=3)),
        ("cross-app 34%", dict(scope="all")), ("player once across apps", dict(player_cap=1)), ("skip 1-game slates", dict(skip_under=2)),
        ("skip 1-2 game slates", dict(skip_under=3)), ("once + skip 1-2", dict(player_cap=1, skip_under=3))]


def cap_job(a):
    label, ci = a
    name, kw = CAPS[ci]
    X, sl = base_slips(label, **dict(kw))
    Z = X.mats()
    o = summ(Z, X.days)
    op = summ(X.mats(era="paid"), X.days, periods=("pooled",))
    return label, name, {p: row(r) for p, r in o.items()}, game_stats(X, sl, Z), (row(op["pooled"]) if "pooled" in op else None)


def stage_caps():
    with mp.get_context("fork").Pool(PROCS) as pool:
        for label, name, o, gs, op in pool.imap(cap_job, [(l, c) for l in OPTS for c in range(len(CAPS))], chunksize=1):
            for p, r in o.items():
                emit("caps", opt=label, variant=name, period=p, **r, **(gs if p == "26-27" else {}))
            if op:
                emit("caps_paid", opt=label, variant=name, **op)
            r, q = o["26-27"], o["pooled"]
            print(f"CAP {label:5s} {name:26s} spd {r['spd']:5.2f} roi {r['roi']:5.1f} [{r['lo']:.0f},{r['hi']:.0f}] $ {r['profit']} dd {r['mdd']} run {r['l1']:.0f}/{r['l2']:.0f} lose {r['lose']} worst {r['worst']} "
                  f"bank {r['bank']} | H1 {o.get('H1',{}).get('roi')} H2 {o.get('H2',{}).get('roi')} from9 {o.get('from Nov 9',{}).get('roi')} | pooled {q['roi']} dd {q['mdd']} paid {op['roi'] if op else None} | "
                  f"game max {gs['maxshare']:.2f} over34 {100*gs['over34']:.0f}% worstgame {gs['worst_game']:.0f}", flush=True)


# ------------------------------------------------------------------ void / tie / injury selection
def status_of(l):
    return DATA["inj"].get((l.d, nkey(l.nk)), "-")


def is_whole(l):
    return abs(l.line - round(l.line)) < 1e-6


VOIDMODES = [("base", None, None), ("drop Q+D", lambda l: status_of(l) in ("Q", "D"), "drop"), ("drop Q", lambda l: status_of(l) == "Q", "drop"),
             ("drop Q+D+P", lambda l: status_of(l) in ("Q", "D", "P"), "drop"), ("drop any listed", lambda l: status_of(l) != "-", "drop"),
             ("prefer Q+D", lambda l: status_of(l) in ("Q", "D"), "prefer"), ("prefer any listed", lambda l: status_of(l) != "-", "prefer"),
             ("drop whole lines", is_whole, "drop"), ("prefer whole lines", is_whole, "prefer")]
VPOOLS = {"UV": 10, "FL_pub": 10, "FF": 30, "ANH": 10, "SL_strict": 10, "BE": 10}


def transform(mode):
    name, f, how = mode
    if f is None:
        return DATA["pools"]
    out = {}
    for p, days_ in DATA["pools"].items():
        n = VPOOLS.get(p, 10)
        res = {}
        for d, ls in days_.items():
            if how == "drop":
                res[d] = [l for l in ls if not f(l)]
            else:
                head = ls[:2 * n]
                res[d] = [l for l in head if f(l)] + [l for l in head if not f(l)] + ls[2 * n:]
        out[p] = res
    return out


def stage_void():
    pools, days = DATA["pools"], DATA["days"]
    # rates: elected top-N legs and the whole universe
    for scope in ("elected top N", "universe"):
        src = {p: {d: ls[:n] for d, ls in pools[p].items()} for p, n in VPOOLS.items()} if scope == "elected top N" else \
              {p: {d: [l for ls in by.values() for l in ls] for d, by in DATA["U"][p].items()} for p in ("UV", "FL_pub", "FF", "ANH", "SL_strict")}
        for p, dd in src.items():
            L = [l for ls in dd.values() for l in ls]
            for per, a, b in (PERIODS[0], PERIODS[1], PERIODS[2]):
                LL = [l for l in L if a <= l.d <= b]
                if not LL:
                    continue
                for grp, f in (("all", lambda l: True), ("Q", lambda l: status_of(l) == "Q"), ("D", lambda l: status_of(l) == "D"), ("P", lambda l: status_of(l) == "P"),
                               ("A", lambda l: status_of(l) == "A"), ("not listed", lambda l: status_of(l) == "-"), ("whole line", is_whole), ("half line", lambda l: not is_whole(l))):
                    g = [l for l in LL if f(l)]
                    if not g:
                        continue
                    n = len(g); v = sum(l.st == "V" for l in g); t = sum(l.st == "T" for l in g); w = sum(l.st == "W" for l in g); lo = sum(l.st == "L" for l in g)
                    m = float(np.mean([l.m for l in g]))
                    emit("void_rate", scope=scope, pool=p, period=per, group=grp, n=n, void=100 * v / n, tie=100 * t / n, win=100 * w / max(1, w + lo), mult=m,
                         leg_ev=100 * float(np.mean([(l.m * (1 if p in ("UV",) else 1) if l.st == "W" else 0) for l in g if l.st in "WL"] or [0])))
                    if per == "26-27" or p == "UV":
                        print(f"VOIDRATE {scope:13s} {p:9s} {per} {grp:10s} n {n:6d} void {100*v/n:5.1f}% tie {100*t/n:5.1f}% win {100*w/max(1,w+lo):5.1f} mult {m:.3f}")
    nvar = 0
    D = S8.sets()
    singles = ["UV2", "UVF4r", "F2", "F3", "S1", "P5a", "P5b", "B1r"]
    for mode in VOIDMODES:
        T = transform(mode)
        for k in singles:
            sd = D[k]
            sl = collect([(k, sd)], T, 60, days)
            if not sl:
                continue
            X = Slips(sl, [k], 60, days)
            o = summ(X.mats(), days)
            op = summ(X.mats(era="paid"), days, periods=("24-25", "25-26", "pooled")) if sd.app == "underdog" else {}
            st = X.reg.status()
            vs = np.zeros(len(X.g), bool)
            for _, (rows_, ids) in X.groups.items():
                vs[rows_] = (st[ids] == 2).any(1)
            nvar += 1
            for p, r in o.items():
                emit("void_single", set=k, mode=mode[0], period=p, slips_with_void=100 * float(vs.mean()), **row(r))
            for p, r in op.items():
                emit("void_single_paid", set=k, mode=mode[0], period=p, **row(r))
            fmt(f"VOID {k:6s} {mode[0]:18s} voidslips {100*vs.mean():4.1f}%", o, ("24-25", "25-26", "26-27", "H1", "H2", "pooled") if sd.pool in ("UV", "BE") else ("26-27", "H1", "H2"))
        for label in OPTS:
            X, sl = base_slips(label, G=60, pools=T)
            o = summ(X.mats(), days)
            nvar += 1
            for p, r in o.items():
                emit("void_opt", opt=label, mode=mode[0], period=p, **row(r))
            fmt(f"VOIDOPT {label:5s} {mode[0]:18s}", o, ("26-27", "H1", "H2", "pooled"))
    emit("meta", void_variants=nvar)


# ------------------------------------------------------------------ staking
def stake_eval(label, variant, X, Z_new, note=""):
    o = summ(Z_new, X.days, periods=("26-27", "pooled", "from Nov 9", "H1", "H2"))
    for p, r in o.items():
        emit("stake", opt=label, variant=variant, period=p, dd_per_profit=(r["mdd"] / r["profit"] if r["profit"] > 0 else None), note=note, **row(r))
    r, q = o["26-27"], o["pooled"]
    print(f"STAKE {label:5s} {variant:34s} $/d {r['stake_day']:6.1f} roi {100*r['roi']:5.1f} [{100*r['lo']:.0f},{100*r['hi']:.0f}] $ {r['profit']:6.0f} dd {r['mdd']:5.0f} dd/$ {r['mdd']/r['profit'] if r['profit']>0 else -1:.3f} "
          f"run {r['l1']:.0f}/{r['l2']:.0f} lose {100*r['lose_day']:.0f} worst {r['worst_day']:.0f} bank {r['bank']:.0f} | H1 {100*o['H1']['roi']:.1f} H2 {100*o['H2']['roi']:.1f} | pooled roi {100*q['roi']:.1f} $ {q['profit']:.0f} dd {q['mdd']:.0f}", flush=True)


def stake_job(label):
    X, sl = base_slips(label, G=30)
    v = X.payout()
    ret = v - 1                               # per unit stake
    n = len(sl)
    names = X.names; ns = len(names); G = X.G; nd = len(X.days)
    base = X.stake.copy()
    S0 = X.mats(v)
    day_flat = S0[0].sum(0)                   # G x days
    out = []
    OUT.clear()
    stake_eval(label, "flat (owner base stakes)", X, S0)
    ix = (X.g * nd + X.j)

    def renorm(w):                            # keep each day's total staked equal to flat
        s = base * w
        tot = np.bincount(ix, weights=s, minlength=G * nd)
        f = np.divide(day_flat.ravel(), tot, out=np.zeros(G * nd), where=tot > 0)
        return np.where(tot[ix] > 0, s * f[ix], base)

    # honest-expectation weights (judgement numbers; not walk-forward)
    h = np.array([HON.get(x, 4.) for x in names])
    stake_eval(label, "weight = honest expectation", X, X.mats(v, renorm(h[X.i])), "judgement weights, not walk-forward")
    stake_eval(label, "weight = honest, floor 2", X, X.mats(v, renorm(np.maximum(h, 2)[X.i])), "judgement weights, not walk-forward")
    # walk-forward per seed: stats of each set from earlier days only
    order = np.lexsort((X.j, X.i, X.g))
    cnt = np.zeros((G, ns, nd)); su = np.zeros((G, ns, nd)); sq = np.zeros((G, ns, nd))
    np.add.at(cnt, (X.g, X.i, X.j), 1); np.add.at(su, (X.g, X.i, X.j), ret); np.add.at(sq, (X.g, X.i, X.j), ret ** 2)
    pc, ps_, pq = (np.cumsum(a, 2) - a for a in (cnt, su, sq))                       # strictly before the day
    pooled_var = np.where(pc.sum(1) > 20, pq.sum(1) / np.maximum(pc.sum(1), 1) - (ps_.sum(1) / np.maximum(pc.sum(1), 1)) ** 2, 1.5)
    var = np.where(pc >= 30, pq / np.maximum(pc, 1) - (ps_ / np.maximum(pc, 1)) ** 2, pooled_var[:, None, :])
    var = np.maximum(var, .2)
    for n0 in (50, 200):
        mu = ps_ / (pc + n0)
        kel = np.maximum(mu, 0) / var
        if n0 == 50:
            stake_eval(label, "inverse variance (walk-forward)", X, X.mats(v, renorm((1 / var)[X.g, X.i, X.j])))
        w = np.where(pc >= 30, kel, .03)          # .03 = neutral share until a set has 30 earlier slips
        stake_eval(label, f"Kelly shares, shrink {n0} (same $/day)", X, X.mats(v, renorm((w + .002)[X.g, X.i, X.j])))
    # fractional Kelly, absolute and compounding, bankroll = flat bankroll of the option
    flat = summ(S0, X.days, periods=("26-27", "pooled"))
    B0 = float(round(flat["pooled"]["bank"]))
    by_day = {}
    for r in range(n):
        by_day.setdefault((int(X.g[r]), int(X.j[r])), []).append(r)
    mu200 = ps_ / (pc + 200)
    for frac, src in ((.25, "walk"), (.5, "walk"), (.25, "honest"), (.5, "honest"), (1.0, "walk")):
        for compound in (True, False):
            s = np.zeros(n)
            for g in range(G):
                B = B0
                for j in range(nd):
                    rows_ = by_day.get((g, j))
                    if not rows_:
                        continue
                    rr = np.array(rows_)
                    i = X.i[rr]
                    bank = B if compound else B0
                    if src == "walk":
                        f = np.where(pc[g, i, j] >= 30, frac * np.maximum(mu200[g, i, j], 0) / var[g, i, j], base[rr] / B0)
                    else:
                        f = frac * np.array([HON.get(names[k], 4.) / 100 for k in i]) / var[g, i, j]
                    st = np.minimum(f * bank, 3 * base[rr])
                    t = st.sum()
                    if t > .25 * bank:
                        st *= .25 * bank / t
                    s[rr] = np.maximum(st, 0)
                    B = max(0.0, B + float((st * ret[rr]).sum()))
            stake_eval(label, f"{frac:g}-Kelly {src}{' compounding' if compound else ''}", X, X.mats(v, s), f"bankroll {B0:.0f}; slip cap 3x base; day cap 25% of bankroll")
    mean26 = float(day_flat[:, np.array(X.days) >= "2026-07-01"][day_flat[:, np.array(X.days) >= "2026-07-01"] > 0].mean())
    for c in (.75, 1.0, 1.5):
        cap = c * mean26
        f = np.minimum(1, np.divide(cap, day_flat.ravel(), out=np.ones(G * nd), where=day_flat.ravel() > 0))
        stake_eval(label, f"day $ at risk <= {c:g} x mean (${cap:.0f})", X, X.mats(v, base * f[ix]))
    # stops that use only finished days
    day_net = S0[1].sum(0)
    for lab, rule in (("half stake after 2 losing days", ("run", 2, .5)), ("half stake after 3 losing days", ("run", 3, .5)), ("skip the day after 3 losing days", ("run", 3, 0)),
                      ("half while drawdown > 1x day stake", ("dd", 1, .5)), ("half while drawdown > 2x day stake", ("dd", 2, .5)),
                      ("stop for the day after 1 day loss > 0.75x mean", ("big", .75, 0)), ("half after a day loss > 0.75x mean", ("big", .75, .5))):
        mult = np.ones((G, nd))
        for g in range(G):
            run, eq, peak, last = 0, 0.0, 0.0, 0.0
            for j in range(nd):
                if day_flat[g, j] <= 0:
                    continue
                if rule[0] == "run" and run >= rule[1]:
                    mult[g, j] = rule[2]
                elif rule[0] == "dd" and peak - eq > rule[1] * mean26:
                    mult[g, j] = rule[2]
                elif rule[0] == "big" and last < -rule[1] * mean26:
                    mult[g, j] = rule[2]
                x = day_net[g, j]                  # the flat (paper) result drives the rule
                run = run + 1 if x < -1e-9 else 0
                last = x; eq += x; peak = max(peak, eq)
        stake_eval(label, lab, X, X.mats(v, base * mult.ravel()[ix]))
    # per-day slip cap
    hon_rank = np.array([HON.get(x, 4.) for x in names])[X.i]
    trail = np.where(pc >= 30, ps_ / np.maximum(pc, 1), 0.0)[X.g, X.i, X.j]
    rng = np.random.default_rng(4)
    jit = rng.random(n)
    for K in (3, 5, 8, 12, 18):
        for lab, key in (("honest order", hon_rank), ("trailing-ROI order", trail), ("random order", jit)):
            o_ = np.lexsort((jit, -key, ix))
            pos = np.arange(n) - np.maximum.accumulate(np.where(np.r_[True, ix[o_][1:] != ix[o_][:-1]], np.arange(n), 0))
            keep = np.zeros(n); keep[o_] = (pos < K)
            stake_eval(label, f"max {K} slips/day, {lab}", X, X.mats(v, base * keep))
    return list(OUT), label


def stage_stake():
    saved = list(OUT)
    with mp.get_context("fork").Pool(PROCS) as pool:
        res = pool.map(stake_job, OPTS, chunksize=1)
    OUT.clear(); OUT.extend(saved)
    for rows_, _ in res:
        OUT.extend(rows_)


# ------------------------------------------------------------------ dependence
def stage_corr():
    days = DATA["days"]
    d = np.array(days); m = d >= "2026-07-01"
    ps = S8.portfolios()["ALLPOS"]
    X = Slips(collect(ps, DATA["pools"], G0, days), [n for n, _ in ps], G0, days)
    Z = X.mats()
    names = X.names
    S_, N_ = Z[0][:, :, m], Z[1][:, :, m]
    dd = d[m]
    for level, keys in (("set", {n: [i] for i, n in enumerate(names)}),
                        ("app", {a: [i for i, (n, sd) in enumerate(ps) if sd.app == a] for a in ("fliff", "underdog", "sleeper", "prizepicks")})):
        ks = list(keys)
        for a in range(len(ks)):
            for b in range(a + 1, len(ks)):
                cs, both_lose, pa, pb = [], [], [], []
                for g in range(G0):
                    xs, ys = S_[keys[ks[a]], g].sum(0), S_[keys[ks[b]], g].sum(0)
                    x, y = N_[keys[ks[a]], g].sum(0), N_[keys[ks[b]], g].sum(0)
                    on = (xs > 0) & (ys > 0)
                    if on.sum() > 10:
                        cs.append(np.corrcoef(x[on], y[on])[0, 1])
                        both_lose.append(((x[on] < 0) & (y[on] < 0)).mean()); pa.append((x[on] < 0).mean()); pb.append((y[on] < 0).mean())
                if cs:
                    c = np.array(cs)
                    emit("corr", level=level, a=ks[a], b=ks[b], corr=float(c.mean()), q05=float(np.quantile(c, .05)), q95=float(np.quantile(c, .95)),
                         both_lose=float(np.mean(both_lose)), indep=float(np.mean(pa) * np.mean(pb)), days=int(on.sum()))
                    print(f"CORR {level} {ks[a]:10s} {ks[b]:10s} r {c.mean():+.2f} [{np.quantile(c,.05):+.2f},{np.quantile(c,.95):+.2f}] both lose {100*np.mean(both_lose):.0f}% indep {100*np.mean(pa)*np.mean(pb):.0f}% days {on.sum()}")
    # worst joint days (mean over pairings) for PREF and V30
    for label in ("PREF", "V30"):
        ps2 = S8.portfolios()[label]
        Y = Slips(collect(ps2, DATA["pools"], G0, days), [n for n, _ in ps2], G0, days)
        ZZ = Y.mats()
        by_set = ZZ[1][:, :, m].mean(1); tot = by_set.sum(0); st = ZZ[0][:, :, m].mean(1).sum(0)
        for j in np.argsort(tot)[:10]:
            apps = {}
            for i, (n, sd) in enumerate(ps2):
                apps[sd.app] = apps.get(sd.app, 0) + by_set[i, j]
            rec = dict(opt=label, d=str(dd[j]), games=DATA["slate"].get(str(dd[j])), net=float(tot[j]), stake=float(st[j]), apps_losing=sum(v < 0 for v in apps.values()),
                       apps={k: round(float(v), 1) for k, v in apps.items()}, sets={n: round(float(by_set[i, j]), 1) for i, (n, _) in enumerate(ps2)})
            emit("worst_day", **rec)
            print("WORST", json.dumps(S7.clean(rec)))
        n_apps = []
        for g in range(G0):
            A = {}
            for i, (n, sd) in enumerate(ps2):
                A[sd.app] = A.get(sd.app, 0) + ZZ[1][i, g, m]
            V = np.stack(list(A.values()))
            n_apps.append(np.bincount((V < 0).sum(0), minlength=5)[:5])
        dist = np.mean(n_apps, 0)
        emit("apps_losing", opt=label, days_with_0_1_2_3_4=[round(float(x), 1) for x in dist])
        print("APPSLOSING", label, [round(float(x), 1) for x in dist])
    # every subset of the seven sets: drawdown per dollar of expected (honest) profit and of backtest profit; chosen on H1, read on H2
    res = []
    h1 = (dd <= "2026-11-19"); h2 = ~h1

    def mdd(n):
        eq = np.cumsum(n, 1)
        return float((np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1).mean())

    for mask in range(1, 2 ** len(names)):
        ii = [i for i in range(len(names)) if mask >> i & 1]
        s, n = S_[ii].sum(0), N_[ii].sum(0)
        exp_day = float(sum(HON.get(names[i], 0) / 100 * S_[i].sum(0).mean() for i in ii) / len(dd))
        r = dict(sets=[names[i] for i in ii], spd=float(Z[2][ii][:, :, m].sum() / G0 / len(dd)), roi=float(n.sum() / s.sum()), mdd=mdd(n), profit=float(n.sum(1).mean()),
                 exp_day=exp_day, dd_per_exp=(mdd(n) / exp_day if exp_day > 0 else None),
                 h1=float(mdd(n[:, h1]) / max(1e-9, n[:, h1].sum(1).mean())), h2=float(mdd(n[:, h2]) / max(1e-9, n[:, h2].sum(1).mean())),
                 h1_profit=float(n[:, h1].sum(1).mean()), h2_profit=float(n[:, h2].sum(1).mean()), h2_roi=float(n[:, h2].sum() / s[:, h2].sum()))
        res.append(r)
    for key, lab in (("dd_per_exp", "maxDD per $ honest expected daily profit"), ("h1", "maxDD/profit on H1")):
        good = sorted([r for r in res if r[key] is not None and (key != "h1" or r["h1_profit"] > 0)], key=lambda r: r[key])
        for rank, r in enumerate(good[:6]):
            emit("subset", by=lab, rank=rank + 1, **r)
            print(f"SUBSET {lab} #{rank+1} {r['sets']} spd {r['spd']:.1f} roi {100*r['roi']:.1f} dd {r['mdd']:.0f} $ {r['profit']:.0f} exp/d {r['exp_day']:.2f} dd/exp {r['dd_per_exp']} H1 {r['h1']:.3f} H2 {r['h2']:.3f} H2roi {100*r['h2_roi']:.1f}")
    for label in OPTS:
        X2_, _ = base_slips(label)
        ZZ = X2_.mats()
        s, n, = ZZ[0].sum(0)[:, m], ZZ[1].sum(0)[:, m]
        exp_day = float(sum(HON.get(x, 0) / 100 * ZZ[0][i][:, m].sum(0).mean() for i, x in enumerate(X2_.names)) / len(dd))
        rec = dict(opt=label, exp_day=exp_day, exp_roi=100 * exp_day * len(dd) / s.sum(1).mean(), mdd=mdd(n), dd_per_exp=mdd(n) / exp_day, profit=float(n.sum(1).mean()),
                   dd_per_profit=mdd(n) / n.sum(1).mean(), h1=mdd(n[:, h1]) / n[:, h1].sum(1).mean(), h2=mdd(n[:, h2]) / n[:, h2].sum(1).mean())
        emit("opt_dd", **rec)
        print("OPTDD", json.dumps(S7.clean(rec)))


# ------------------------------------------------------------------ STRUCT8 on the runner + ladder shuffle null
def stage_struct8():
    orig = S7.extract
    # slate8 (imported first) renames S7.PER; give struct8 its own period list back
    base = [("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"),
            ("26a", "2026-07-01", S7.NOV), ("26b", "2026-11-09", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")]
    ST.PER = base + [x for x in ST.PER if x[0] in ("dev", "val", "h1", "h2")]
    S7.PER = base

    if os.environ.get("COMBO_GRADES", "1") == "1":           # period-combo legs graded, as slate8 does (STRUCT8 dropped them)
        if os.environ.get("COMBO"):
            S8.GR.update(S8.raw_grades(None))
        elif os.environ.get("DATABASE_URL"):
            import psycopg
            with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c0:
                S8.GR.update(S8.raw_grades(c0))
    log("period grades", len(S8.GR))

    def split(key, conn):
        if key == "ctl" and conn is not None:
            out = []
            for app in ("prizepicks", "betr", "fliff", "sleeper"):
                for a, b in S8.month_starts():
                    q = ST.CTL_Q.replace("l.app IN ('prizepicks','betr','fliff','sleeper')", f"l.app='{app}' AND s.app='{app}'").replace(
                        f"l.game_date<='{ST.END}'", f"l.game_date<='{ST.END}' AND l.game_date>='{a}' AND l.game_date<'{b}' AND s.game_date>='{a}' AND s.game_date<'{b}'")
                    q = q.replace("s.status st", "coalesce(s.combo_status,s.status) st")
                    w, cols = q, "a,d,nk,prop,line,coalesce(m::text,'1'),coalesce(team,''),coalesce(g::text,''),st"
                    with conn.cursor() as cur:
                        cur.execute("SET max_parallel_workers_per_gather = 0")
                        cur.execute(f"{w} SELECT concat_ws('|',{cols}) FROM t")
                        out += [r[0].split("|") for r in cur.fetchall()]
                log("ctl", app, len(out))
            return out
        return S8.extract(key, conn)

    # the extracts have to use the same connection settings
    S7.extract = split
    ST.check_settlement()
    ST.load()
    S7.extract = orig
    ST.arrays()
    ST.run_structures(); log("struct8 structures", len(ST.OUT))
    ST.bands()
    ST.ladder(); log("struct8 ladder", len(ST.OUT))
    ST.spots()
    ST.null_test()
    rows_ = list(ST.OUT)
    for sec, js in rows_:
        r = json.loads(js)
        if sec == "ladder" and r["mode"].startswith("sel|p2|all"):
            print("LADDER", r["name"], r["mode"], js[:400])
        if sec == "null":
            print("STRUCTNULL", js)
    OUT.extend(("s8_" + s, j) for s, j in rows_)
    save("x2_close9_struct8")
    # ladder shuffle null: rebuild each sel/full ladder's slips and permute outcomes within app x day x multiplier band
    st0 = ST.ST_.ast.copy()
    grp = {}
    g_ = np.zeros(len(st0), np.int64)
    for i, l in enumerate(ST.ST_.obj):
        band = int(round(l.m * 5)) if l.app in ("fliff", "sleeper") else (0 if l.app != "underdog" else int(l.m > 1.05) - int(l.m < .95))
        g_[i] = grp.setdefault((l.app, l.d, l.side, band), len(grp))
    order0 = np.argsort(g_, kind="stable")
    d26 = np.array([d >= "2026-07-01" for d in ST.DAYS])
    lad = []
    for mode in ("sel", "full"):
        for pc in (1, 2, 3):
            tasks, _ = ST.greedy_job((mode, pc))
            for lab, comps, kw, skip in tasks:
                if skip or kw["mode"].split("|")[-1] != "all":
                    continue
                slips = ST.joint(comps, 10, ST.DAYS, pc, pc)
                blocks = {}
                for g, j, c, sl in slips:
                    p, s, u = comps[c]
                    k, kind = ST.parse(s)
                    b = blocks.setdefault((ST.POOLS[p]["app"], kind, k), ([], []))
                    b[0].append(j); b[1].append(sl)
                blocks = {k: (np.array(v[0]), np.array(v[1])) for k, v in blocks.items()}
                lad.append((f"{mode} p{pc} {lab}", blocks))
    log("ladders for the null", len(lad))
    LCTX.update(lad=lad, st0=st0, g=g_, order0=order0, d26=d26)
    obs = ladder_eval(st0)
    with mp.get_context("fork").Pool(PROCS) as pool:
        res = np.array(pool.map(ladder_null_job, range(int(os.environ.get("NPERM_L", "500"))), chunksize=5))
    for i, (name, _) in enumerate(lad):
        for j, per in enumerate(("26-27", "pooled")):
            v = res[:, i, j]
            emit("null_ladder", name=name, period=per, obs=100 * obs[i][j], null_mean=100 * v.mean(), q95=100 * np.quantile(v, .95),
                 p=float((1 + (v >= obs[i][j]).sum()) / (1 + len(v))))
            print(f"LADNULL {name:14s} {per}: obs {100*obs[i][j]:.1f} null {100*v.mean():.1f} q95 {100*np.quantile(v,.95):.1f} p {(1+(v>=obs[i][j]).sum())/(1+len(v)):.4f}")
    mu, sd = res.mean(0), res.std(0) + 1e-9
    t_obs = (np.array(obs) - mu) / sd; t_null = (res - mu) / sd
    for j, per in enumerate(("26-27", "pooled")):
        sel = np.array([n.startswith("sel") for n, _ in lad])
        for lab, mask in (("sel", sel), ("full (in-sample)", ~sel)):
            b = int(np.where(mask, t_obs[:, j], -99).argmax())
            p = float((t_null[:, mask, j].max(1) >= t_obs[b, j]).mean())
            emit("null_ladder_family", period=per, family=lab, ladders=int(mask.sum()), best=lad[b][0], t=float(t_obs[b, j]), p_family=p)
            print(f"LADNULLFAM {per} {lab}: {mask.sum()} ladders best {lad[b][0]} t {t_obs[b,j]:.2f} p_family {p:.3f}")


LCTX = {}


def ladder_eval(st):
    d26 = LCTX["d26"]
    out = []
    for name, blocks in LCTX["lad"]:
        net = np.zeros(2); stake = np.zeros(2)
        for (app, kind, k), (j, ids) in blocks.items():
            s = ST.STAKE[ST.APPNAME.get(app, app)]
            v = ST.settle_vec(app, kind, k, st[ids], ST.ST_.am[ids])
            m = d26[j]
            net += [s * (v[m] - 1).sum(), s * (v - 1).sum()]
            stake += [s * m.sum(), s * len(v)]
        out.append((net / stake).tolist())
    return out


def ladder_null_job(t):
    g_, order0, st0 = LCTX["g"], LCTX["order0"], LCTX["st0"]
    o = np.lexsort((np.random.default_rng([6, t]).random(len(g_)), g_))
    st = np.empty_like(st0); st[order0] = st0[o]
    return ladder_eval(st)


def save(table="x2_close9_out"):
    if os.environ.get("DATABASE_URL") and not os.environ.get("DATA_DIR"):
        import psycopg
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c, c.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS nba_research.{table}")
            cur.execute(f"CREATE TABLE nba_research.{table} (id serial, section text, data jsonb)")
            with cur.copy(f"COPY nba_research.{table} (section, data) FROM STDIN") as cp:
                for r in OUT:
                    cp.write_row(r)
    if os.environ.get("DUMP"):
        with open(os.environ["DUMP"], "w") as f:
            for sec, js in OUT:
                f.write(sec + "\t" + js + "\n")


def main():
    if "struct8" in STAGE:
        stage_struct8()
        save("x2_close9_struct8")
        log("DONE", len(OUT))
        return
    load_all()
    for name, fn in (("base", stage_base), ("control", stage_control), ("null", stage_null), ("caps", stage_caps), ("void", stage_void),
                     ("stake", stage_stake), ("corr", stage_corr)):
        if name in STAGE:
            log("stage", name)
            fn()
            save()
    log("DONE", len(OUT))


if __name__ == "__main__":
    main()
