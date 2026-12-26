#!/usr/bin/env python3
"""X2 STRUCT8: every structure 2-6, leg reuse, rank depth and the slips-per-day ladder for the pools already held.
Research only, paper only, NBA. Base = research_x2_slate7.py (loaders, caps idea, risk table) - imported, not edited.
Reads nba_research only; writes only nba_research.x2_struct8_out. Vectorised payouts are checked against research_x2_settle.settle_slip
before anything is computed. Run: nba-research-run.yml script=research_x2_struct8.py (DATABASE_URL). Local: DATA_DIR=<extract folder>."""
import itertools, json, os, sys, time
import multiprocessing as mp
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as S7  # noqa: E402
import research_x2_settle as SE  # noqa: E402

T0 = time.time()
G = int(os.environ.get("G", "200"))
GL = int(os.environ.get("GL", "50"))          # seeds for ladder portfolios
NNULL = int(os.environ.get("NNULL", "300"))
END = S7.END
OUT = []
STAKE = S7.STAKE
UD_STD, UD_FLEX = SE.PR.UD_STD, SE.PR.UD_FLEX
PER = S7.PER + [("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"),
                ("h1", "2026-07-01", "2026-11-24"), ("h2", "2026-11-25", "2027-06-30")]


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    OUT.append((section, json.dumps(S7.clean(r))))


# ---------------------------------------------------------------- vectorised official settlement (different teams and games)
def fl2(x):
    return np.floor(x * 100 + 1e-6) / 100


def settle_vec(app, kind, n, ST, M):
    """ST (rows,n): 0 loss, 1 win, 2 void/tie. M multipliers. kind: 'P' power/standard/perfect/max, 'X' flex, 'X15' UD 4-flex 1.5.
    app: prizepicks, underdog, fliff, sleeper, betr (reduced all-LESS table), betrs (standard table). -> payout multiple of stake."""
    out = np.ones(len(ST))
    live = ST != 2
    r_all = live.sum(1)
    order = np.argsort(~live, axis=1, kind="stable")
    st = np.take_along_axis(ST, order, 1); m = np.take_along_axis(M, order, 1)
    for r in range(1, n + 1):
        ix = np.flatnonzero(r_all == r)
        if not len(ix):
            continue
        H = st[ix, :r] == 1; F = m[ix, :r]
        hits = H.sum(1); miss = r - hits
        if app == "fliff":
            if r == 1:
                out[ix] = np.where((n == 2) & H[:, 0], fl2(F[:, 0]), 1.0)
            else:
                out[ix] = np.where(miss == 0, fl2(F.prod(1)), 0.0)
            continue
        if r < 2:
            continue                                   # one live pick: refund
        if app == "prizepicks":
            flex = kind == "X" and not (r < 3 <= n)
            if flex:
                tab = np.zeros(r + 1)
                for h, v in SE.PR.PP_FLEX[r].items():
                    tab[h] = v
                out[ix] = tab[hits]
            else:
                out[ix] = np.where(miss == 0, SE.PR.PP_POWER[r], 0.0)
        elif app in ("betr", "betrs"):
            less = app == "betr"
            if kind == "P":
                out[ix] = np.where(miss == 0, (SE.PR.BT_PERFECT_LESS if less else SE.PR.BT_PERFECT)[r], 0.0)
            else:
                tab = np.zeros(r + 1)
                for h, v in (SE.PR.BT_DYN_LESS if less else SE.PR.BT_DYN)[r].items():
                    tab[h] = v
                out[ix] = tab[hits]
        elif app == "underdog":
            if kind != "P" and r >= 3:
                t = list(UD_FLEX[r])
                if kind == "X15" and r == 4:
                    t[1] = 1.5
                tab = np.zeros(r + 1)
                for k_, v in enumerate(t):
                    tab[k_] = v
                prod = np.where(H, F, 1.0).prod(1)
                out[ix] = np.minimum(SE.PR.UD_CAP, fl2(tab[miss] * prod))
            else:
                out[ix] = np.where(miss == 0, np.minimum(SE.PR.UD_CAP, fl2(UD_STD[r] * F.prod(1))), 0.0)
        elif app == "sleeper":
            if kind == "P" or r < 3:
                out[ix] = np.where(miss == 0, fl2(F.prod(1)), 0.0)
            else:
                out[ix] = sleeper_flex(F, H)
    return out


def sleeper_flex(F, H):
    n = F.shape[1]
    miss = n - H.sum(1)
    Q = 1 / F
    pall = Q.prod(1)
    pr = list(itertools.combinations(range(n), 2))
    e1 = (1 - Q).sum(1); d1 = (F - 1).sum(1)
    e2 = sum((1 - Q[:, i]) * (1 - Q[:, k]) for i, k in pr)
    d2 = sum((F[:, i] - 1) * (F[:, k] - 1) for i, k in pr)
    a, b = SE.PR.SL_FLEX_SHARE[n]
    s2 = b * e2; s1 = a * e1 - 2 * b * e2; s0 = SE.PR.SL_FLEX_EV[n] - s1 - s2
    ok = (s0 > 0) & (s1 > 0) & (d1 > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.where(miss == 0, s0 / pall, np.where(miss == 1, s1 / (pall * d1),
                     np.where((miss == 2) & (b > 0) & (d2 > 0), s2 / (pall * np.where(d2 > 0, d2, 1)), 0.0)))
    safe = np.ones(len(F))
    for ms in range(3):
        safe = np.where(miss == ms, SE.PR.SL_SHARE_SAFE.get((n, ms), 1.0), safe)
    if n == 5:
        safe = np.where(miss == 0, np.clip(0.96 - 0.15 * np.log(F.prod(1) / 12.0), 0.75, 0.96), safe)
    v = v * safe
    rr = np.where(miss == 0, (F.prod(1)[:, None] / F).sum(1) / n, np.where(miss == 1, np.where(H, F, 1.0).prod(1) / n, 0.0))
    return fl2(np.where(ok, v, rr))


APPNAME = {"betrs": "betr"}


def check_settlement(N=1500):
    rng = np.random.default_rng(5)
    bad = tot = 0
    for app, kind, n in [(a, k, n) for a, kk in (("prizepicks", "PX"), ("underdog", "PX"), ("fliff", "P"), ("sleeper", "PX"),
                                                 ("betr", "PX"), ("betrs", "PX")) for k in kk for n in range(2, 7)]:
        if kind == "X" and (n < 3 and app in ("underdog", "sleeper")):
            continue
        ST = rng.choice(3, (N // 5, n), p=[.4, .5, .1]).astype(np.int8)
        M = np.round(rng.uniform(0.8, 2.2, (N // 5, n)), 2) if app in ("underdog", "sleeper", "fliff") else np.ones((N // 5, n))
        v = settle_vec(app, kind, n, ST, M)
        for i in range(len(ST)):
            legs = [dict(status="LWV"[ST[i, j]], team="t%d" % j, game_id="g%d" % j, mult=float(M[i, j]),
                         side="more" if app == "betrs" else "less", player=j, line_type="standard") for j in range(n)]
            struct = {("prizepicks", "P"): "power", ("prizepicks", "X"): "flex", ("underdog", "P"): "standard",
                      ("underdog", "X"): "flex", ("fliff", "P"): "max", ("sleeper", "P"): "max", ("sleeper", "X"): "flex",
                      ("betr", "P"): "perfect", ("betr", "X"): "flex", ("betrs", "P"): "perfect", ("betrs", "X"): "flex"}[(app, kind)]
            w = float(SE.settle_slip(APPNAME.get(app, app), struct, legs, mode="conservative"))
            tot += 1
            if abs(w - v[i]) > 0.011:
                bad += 1
                if bad < 8:
                    print("MISMATCH", app, kind, n, ST[i], M[i], w, v[i])
    log("settlement check", tot, "cases,", bad, "mismatches")
    emit("meta", settle_cases=tot, settle_mismatch=bad)
    assert bad == 0, "vectorised payouts differ from settle_slip"


# ---------------------------------------------------------------- legs
class Store:
    """flat leg arrays; a pool is {day: [leg ids, best first, one per player]}."""

    def __init__(s):
        s.st, s.m, s.team, s.game, s.nk, s.key, s.d, s.obj = [], [], [], [], [], [], [], []
        s.codes = {}
        s.ids = {}

    def code(s, kind, v):
        d = s.codes.setdefault(kind, {})
        return d.setdefault(v, len(d))

    def add(s, l):
        k = (l.app, l.d, l.nk, l.prop, l.line, l.side)
        i = s.ids.get(k)
        if i is None:
            i = len(s.st)
            s.ids[k] = i
            s.st.append({"W": 1, "L": 0}.get(l.st, 2)); s.m.append(l.m)
            s.team.append(s.code("t", (l.d, l.team))); s.game.append(s.code("g", (l.d, l.game)))
            s.nk.append(s.code("p", l.nk)); s.key.append(s.code("k", (l.nk, l.prop, l.line, l.side)))
            s.d.append(l.d); s.obj.append(l)
        return i


ST_ = Store()
POOLS = {}      # name -> dict(app, days={d:[ids]}, n, control)
SLATE = {}
DAYS = []
DIX = {}

CTL_Q = (f"""WITH t AS (SELECT * FROM (SELECT l.app a, l.game_date d, l.name_key nk, l.prop, l.line, round(l.mult::numeric,3) m, l.team,
 l.game_id g, s.status st, row_number() OVER (PARTITION BY l.app,l.game_date ORDER BY md5(l.name_key||l.prop||l.line::text||l.game_date::text)) rn
 FROM nba_research.x2_legs l JOIN nba_research.x2_settle_legs s ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key
 AND s.prop=l.prop AND s.line=l.line AND s.side=l.side WHERE l.app IN ('prizepicks','betr','fliff','sleeper') AND l.side='U'
 AND l.line_type='regular' AND l.is_alt IS NOT TRUE AND l.playable IS NOT FALSE AND coalesce(l.side_status,1)=1 AND l.line>0
 AND l.prediction_market IS NOT TRUE AND l.game_date<='{END}' AND (CASE WHEN l.app='prizepicks' THEN coalesce(l.special,0) IN (0,3)
 AND l.line::numeric<>floor(l.line::numeric) ELSE coalesce(l.special,0)=0 END)) z WHERE rn<=40 AND st<>'N')""",
         "a,d,nk,prop,line,coalesce(m::text,'1'),coalesce(team,''),coalesce(g::text,''),st")


def load():
    pools, slate, conn = S7.load()
    SLATE.update(slate)
    DAYS.extend(sorted(d for d in slate if d <= END))
    DIX.update({d: i for i, d in enumerate(DAYS)})
    S7.QUERIES["ctl"] = CTL_Q
    ctl_rows = S7.extract("ctl", conn)

    def conv(src):
        return {d: [ST_.add(l) for l in ls] for d, ls in pools.get(src, {}).items() if d in DIX}

    def add(name, app, days, n, control=False):
        if days:
            POOLS[name] = dict(app=app, days=days, n=n, control=control)

    for name, app, src, n in [("UV10", "underdog", "UA_f21", 10), ("UV15", "underdog", "UA_f21", 15), ("UV20", "underdog", "UA_f21", 20),
                              ("U1", "underdog", "U1", 10), ("U1x20", "underdog", "U1", 20),
                              ("F5", "fliff", "FL_pub", 5), ("F10", "fliff", "FL_pub", 10), ("F15", "fliff", "FL_pub", 15),
                              ("F20", "fliff", "FL_pub", 20), ("FF", "fliff", "FF", 30),
                              ("S10", "sleeper", "SL_strict", 10), ("S20", "sleeper", "SL_strict", 20), ("S10pub", "sleeper", "SL_pub", 10),
                              ("PA10", "prizepicks", "ANH", 10), ("PA20", "prizepicks", "ANH", 20),
                              ("PH10", "prizepicks", "PPH", 10), ("PH20", "prizepicks", "PPH", 20), ("PW10", "prizepicks", "PPW", 10),
                              ("B10", "betr", "BE", 10), ("B20", "betr", "BE", 20)]:
        add(name, app, conv(src), n)
    for name in ("B10", "B20"):
        if name in POOLS:
            add(name + "std", "betrs", POOLS[name]["days"], POOLS[name]["n"])
    uv = conv("UA_f21")
    add("cUV", "underdog", uv, 10, True)
    add("cU1", "underdog", {d: [i for i in v if abs(ST_.m[i] - 1) < 1e-9] for d, v in uv.items()}, 10, True)
    add("cFF", "fliff", conv("RND_FF"), 10, True)
    add("cPA", "prizepicks", conv("RND_ANH"), 10, True)
    by = {}
    disc = {(r[0], r[1], r[2], float(r[3])) for r in S7.extract("disc", conn)}
    for a, d, nk, prop, line, m, team, g, st in ctl_rows:
        if d not in DIX or (a == "prizepicks" and (d, nk, prop, float(line)) in disc):
            continue
        L = S7.Leg(a, d, nk, prop, line, "U", float(m) if a in ("fliff", "sleeper") else 1.0, team, g, st)
        by.setdefault(a, {}).setdefault(d, []).append(ST_.add(L))
    for name, a in (("cF", "fliff"), ("cS", "sleeper"), ("cPH", "prizepicks"), ("cB", "betr")):
        add(name, a, by.get(a, {}), 10, True)
    if conn is not None:
        conn.close()


def arrays():
    ST_.ast = np.array(ST_.st, np.int8); ST_.am = np.array(ST_.m, float)


# ---------------------------------------------------------------- slip builder
def build_day(order, core_n, res, k, u, games, rng_order, game, team, nk, game_share=.34):
    """order: core ids in grouping order; res: reserve ids (opened only when the game cap blocks). Each leg <= u slips,
    slips share at most one leg, different games and teams, a game in <= max(1, floor(share x slips)) slips on 3+ game slates."""
    target = core_n * u // k
    if target < 1:
        return []
    cap = max(1, int(game_share * target)) if (game_share and games >= 3) else 10 ** 9
    core = order
    while True:
        used, gn, pairs, out = {}, {}, set(), []

        def ok(c, slip, gs, ts):
            if used.get(c, 0) >= u or game[c] in gs or team[c] in ts or gn.get(game[c], 0) >= cap:
                return False
            if u > 1:
                for x in slip:
                    for y in slip:
                        if x < y and frozenset((x, y)) in pairs:
                            return False
                    if frozenset((x, c)) in pairs:
                        return False
            return True

        for _ in range(target):
            made = None
            for a in sorted(core, key=lambda i: used.get(i, 0)):
                if not ok(a, [], set(), set()):
                    continue
                slip, gs, ts = [a], {game[a]}, {team[a]}
                pool = sorted(core, key=lambda i: used.get(i, 0))
                if res and any(gn.get(game[c], 0) >= cap and used.get(c, 0) < u for c in core):
                    pool = pool + res
                for c in pool:
                    if len(slip) == k:
                        break
                    if c not in slip and ok(c, slip, gs, ts):
                        slip.append(c); gs.add(game[c]); ts.add(team[c])
                if len(slip) == k:
                    made = slip
                    break
            if made is None:
                break
            out.append(made)
            for x in made:
                used[x] = used.get(x, 0) + 1
                gn[game[x]] = gn.get(game[x], 0) + 1
            if u > 1:
                for x, y in itertools.combinations(made, 2):
                    pairs.add(frozenset((x, y)))
        if not out or cap == 10 ** 9:
            return out
        want = max(1, int(game_share * len(out)))
        if want >= cap:
            return out
        cap = want


def build_pool(pname, k, u, seeds, rank=False, share=.34):
    """-> (seed idx, day idx, ids (rows,k))."""
    P = POOLS[pname]
    N = P["n"]
    gi, di, ids = [], [], []
    game, team, nk = ST_.game, ST_.team, ST_.nk
    for d, legs in P["days"].items():
        if not legs:
            continue
        j = DIX[d]; games = SLATE.get(d, 0)
        dk = int(d.replace("-", ""))
        fixed = None
        for g in range(seeds):
            rng = np.random.default_rng([7, g, dk, k, u])
            if P["control"]:
                perm = [legs[i] for i in rng.permutation(len(legs))]
                seen, one = set(), []
                for i in perm:
                    if nk[i] not in seen:
                        seen.add(nk[i]); one.append(i)
                core, res = one[:N], one[N:2 * N]
            else:
                core, res = legs[:N], legs[N:2 * N]
            if len(core) * u // k < 1:
                break
            if rank:
                if fixed is None:
                    fixed = build_day(core, len(core), res, k, u, games, None, game, team, nk, share)
                out = fixed
            else:
                out = build_day([core[i] for i in rng.permutation(len(core))], len(core), res, k, u, games, None, game, team, nk, share)
            for s in out:
                gi.append(g); di.append(j); ids.append(s)
    return (np.array(gi, np.int32), np.array(di, np.int32), np.array(ids, np.int64).reshape(len(ids), k))


def structures(app, k):
    if app == "fliff":
        return [("P", f"{k}-Max")]
    if app == "sleeper":
        return [("P", f"{k}-Max")] + ([("X", f"{k}-Flex")] if k >= 3 else [])
    if app == "underdog":
        if k == 2:
            return [("P", "2-Std")]
        return [("X", f"{k}-Flex")] + ([("X15", "4-Flex@1.5")] if k == 4 else [])
    if app == "prizepicks":
        return [("P", f"{k}-Power"), ("X", f"{k}-Flex")]
    return [("P", f"{k}-Perfect"), ("X", f"{k}-Flex")]


def matrices(app, kind, k, built, seeds, era="today"):
    gi, di, ids = built
    nd = len(DAYS)
    v = settle_vec(app, kind, k, ST_.ast[ids], ST_.am[ids]) if len(ids) else np.zeros(0)
    if era == "paid" and app == "underdog" and k == 2 and len(ids):
        early = np.array([d < S7.UD_35_FROM for d in DAYS])[di]
        v = np.where(early & (v > 1 + 1e-9), np.floor(v * 3.0 / 3.5 * 100 + 0.5) / 100, v)
    stake = STAKE[APPNAME.get(app, app)]
    ix = gi * nd + di
    f = lambda w: np.bincount(ix, weights=w, minlength=seeds * nd).reshape(seeds, nd)
    C = f(np.ones(len(ids)))
    return (C * stake, f(stake * (v - 1)), C, f((v > 1 + 1e-9).astype(float)))


def summarize(Z, periods=None):
    S_, N_, C, W = Z
    days = np.array(DAYS)
    onegame = np.array([SLATE.get(d, 0) <= 1 for d in DAYS])
    act = np.flatnonzero((S_ > 0).any(0))
    if not len(act):
        return {}
    span = (np.arange(len(days)) >= act[0]) & (np.arange(len(days)) <= act[-1])
    out = {}
    for per, a, b in PER:
        if periods and per not in periods:
            continue
        m = (days >= a) & (days <= b) & span
        if not m.any() or not (S_[:, m] > 0).any():
            continue
        r = S7.summarize(days[m], onegame[m], S_[:, m], N_[:, m], C[:, m], W[:, m])
        if r:
            s, n = S_[:, m], N_[:, m]
            r["day_sd"] = float(np.std(n[s > 0] / s[s > 0]))
            r["dd_stake"] = r["mdd"] / r["stake_day"]
            out[per] = r
    return out


def keyrow(o):
    """compact row kept for the report."""
    res = {}
    for per, r in o.items():
        res[per] = [round(r["spd"], 2), round(100 * r["roi"], 1), round(100 * r["lo"]), round(100 * r["hi"]), round(r["profit"]),
                    round(r["mdd"]), round(r["l1"]), round(r["l2"]), round(100 * r["lose_day"]), round(r["drought"]),
                    round(r["worst_day"]), round(r["bank"]), round(r["day_sd"], 2), round(r["dd_stake"], 1), round(r["stake_day"], 1)]
    return res


# ---------------------------------------------------------------- jobs
def job(args):
    pname, k, u = args
    P = POOLS[pname]
    app = P["app"]
    res, keep = [], {}
    seeds = G if u == 1 else max(1, G // 2)
    built = build_pool(pname, k, u, seeds)
    if not len(built[2]):
        return args, res, keep
    for kind, lab in structures(app, k):
        Z = matrices(app, kind, k, built, seeds)
        o = summarize(Z)
        res.append((pname, lab, u, "today", "random", keyrow(o)))
        if app == "underdog" and k == 2:
            res.append((pname, lab, u, "paid", "random", keyrow(summarize(matrices(app, kind, k, built, seeds, "paid")))))
        if u <= 2 and not P["control"]:
            keep[lab] = tuple(z.astype(np.float32) for z in Z)
    if u == 1 and not P["control"]:
        rb = build_pool(pname, k, u, 1, rank=True)
        if len(rb[2]):
            for kind, lab in structures(app, k):
                res.append((pname, lab, u, "today", "rank", keyrow(summarize(matrices(app, kind, k, rb, 1)))))
    if k == 2 and not P["control"]:
        nb = build_pool(pname, k, u, G, share=None)
        for kind, lab in structures(app, k):
            res.append((pname, lab, u, "today", "nocap", keyrow(summarize(matrices(app, kind, k, nb, G)))))
    return args, res, keep


MIXES = {"underdog": [("2-Std", "3-Flex"), ("2-Std", "4-Flex"), ("2-Std", "5-Flex"), ("3-Flex", "4-Flex")],
         "fliff": [("2-Max", "3-Max"), ("2-Max", "4-Max")],
         "sleeper": [("2-Max", "3-Flex"), ("2-Max", "3-Max"), ("2-Max", "4-Flex")],
         "prizepicks": [("2-Power", "3-Flex"), ("2-Power", "4-Flex"), ("3-Power", "4-Flex"), ("3-Flex", "4-Flex"), ("3-Power", "5-Flex")],
         "betr": [("2-Perfect", "3-Flex"), ("2-Perfect", "4-Flex"), ("3-Flex", "4-Flex")],
         "betrs": [("2-Perfect", "3-Flex"), ("2-Perfect", "4-Flex"), ("3-Flex", "4-Flex")]}
MAIN = ["UV10", "UV15", "UV20", "U1", "F5", "F10", "F15", "FF", "S10", "PA10", "PH10", "B10", "B10std"]


def run_structures():
    jobs = []
    for p, P in POOLS.items():
        for k in range(2, 7):
            for u in ((1,) if P["control"] else (1, 2, 3, 4)):
                jobs.append((p, k, u))
    log("jobs", len(jobs))
    M = {}
    with mp.get_context("fork").Pool(int(os.environ.get("PROCS", os.cpu_count() or 2))) as pool:
        for n, (args, res, keep) in enumerate(pool.imap_unordered(job, jobs, chunksize=1)):
            for r in res:
                emit("cell", pool=r[0], struct=r[1], u=r[2], era=r[3], grouping=r[4], per=r[5])
            for lab, z in keep.items():
                M[(args[0], lab, args[2])] = z
            if n % 50 == 0:
                log("done", n, args)
    # mixes: the same top-N legs in two structures (each structure uses a leg once, so a leg is in two slips)
    for p in MAIN:
        if p not in POOLS:
            continue
        for a, b in MIXES[POOLS[p]["app"]]:
            if (p, a, 1) in M and (p, b, 1) in M:
                Z = tuple(x + y for x, y in zip(M[(p, a, 1)], M[(p, b, 1)]))
                emit("mix", pool=p, mix=a + "+" + b, per=keyrow(summarize(Z)))
    return M


# ---------------------------------------------------------------- depth by rank band (all valid combinations, no grouping luck)
def bands():
    for p in ["UV20", "U1", "F20", "FF", "S20", "PA20", "PH20", "B20"]:
        if p not in POOLS:
            continue
        P = POOLS[p]; app = P["app"]
        for lo, hi in ((1, 5), (6, 10), (11, 15), (16, 20), (21, 30)):
            legs_by = {d: v[lo - 1:hi] for d, v in P["days"].items() if len(v) >= lo}
            if not legs_by:
                continue
            row = {}
            for per, a, b in PER[:6]:
                ids = [i for d, v in legs_by.items() if a <= d <= b for i in v]
                if not ids:
                    continue
                st = ST_.ast[ids]
                w, l = int((st == 1).sum()), int((st == 0).sum())
                m = ST_.am[ids][st == 1]
                row[per] = dict(n=len(ids), hit=w / max(1, w + l), leg_mult_win=float(m.mean()) if len(m) else None)
                for k, kind, lab in ((2, "P", "r2"), (3, "X" if app not in ("fliff",) else "P", "r3")):
                    S, W_, days_n = [], [], []
                    for d, v in legs_by.items():
                        if not a <= d <= b:
                            continue
                        c = [x for x in itertools.combinations(v, k) if len({ST_.game[i] for i in x}) == k and len({ST_.team[i] for i in x}) == k]
                        if not c:
                            continue
                        c = np.array(c)
                        pay = settle_vec(app, kind, k, ST_.ast[c], ST_.am[c])
                        wt = len(v) / k                        # slips a single-use grouping would make
                        S.append(wt); W_.append(wt * (pay.mean() - 1)); days_n.append(d)
                    if len(S) >= 3:
                        S, W_ = np.array(S), np.array(W_)
                        ix = np.random.default_rng(3).integers(0, len(S), (3000, len(S)))
                        bs = W_[ix].sum(1) / S[ix].sum(1)
                        row[per][lab] = [round(100 * W_.sum() / S.sum(), 1), round(100 * float(np.quantile(bs, .025))),
                                         round(100 * float(np.quantile(bs, .975))), len(S)]
            emit("band", pool=p, band=f"{lo}-{hi}", per=row)


# ---------------------------------------------------------------- zero-edge null for the best cell of the structure search
P0 = dict(underdog=lambda m: .5345 / m, fliff=lambda m: 1 / m, sleeper=lambda m: 1 / m,
          prizepicks=lambda m: .5434 + 0 * m, betr=lambda m: .55 + 0 * m, betrs=lambda m: .55 + 0 * m)


def null_test():
    cells = []
    d26 = np.array([d >= "2026-07-01" for d in DAYS])
    for p, P in POOLS.items():
        if P["control"]:
            continue
        for k in range(2, 7):
            for u in (1, 2):
                b = build_pool(p, k, u, 5)
                if not len(b[2]):
                    continue
                m = d26[b[1]]
                if m.sum() / 5 < 30:
                    continue
                for kind, lab in structures(P["app"], k):
                    cells.append((p, lab, u, P["app"], kind, k, b[2][m]))
    base = np.zeros(len(ST_.st))
    for p, P in POOLS.items():
        if P["control"]:
            continue
        for v in P["days"].values():
            for i in v:
                base[i] = min(.97, P0[P["app"]](ST_.am[i]))
    obs = np.array([settle_vec(a, kd, k, ST_.ast[ids], ST_.am[ids]).mean() - 1 for _, _, _, a, kd, k, ids in cells])
    rng = np.random.default_rng(17)
    mx = np.zeros(NNULL); mx2 = np.zeros(NNULL)
    two = np.array([c[5] <= 3 for c in cells])
    void = ST_.ast == 2
    for t in range(NNULL):
        st = (rng.random(len(base)) < base).astype(np.int8)
        st[void] = 2
        v = np.array([settle_vec(a, kd, k, st[ids], ST_.am[ids]).mean() - 1 for _, _, _, a, kd, k, ids in cells])
        mx[t] = v.max(); mx2[t] = v[two].max()
    best = int(obs.argmax()); b2 = int(np.where(two, obs, -9).argmax())
    emit("null", cells=len(cells), best=cells[best][:3], best_roi=float(obs[best]), p_family=float((mx >= obs[best]).mean()),
         null_q95=float(np.quantile(mx, .95)), best_small=cells[b2][:3], best_small_roi=float(obs[b2]),
         p_family_small=float((mx2 >= obs[b2]).mean()), null_small_q95=float(np.quantile(mx2, .95)), cells_small=int(two.sum()))
    log("null done", len(cells))


# ---------------------------------------------------------------- ladder
FAMILY = {"F5": "F", "F10": "F", "F15": "F", "F20": "F", "FF": "FF", "UV10": "UV", "UV15": "UV", "UV20": "UV", "U1": "U1",
          "S10": "S", "S20": "S", "PA10": "PA", "PA20": "PA", "PH10": "PH", "PH20": "PH", "B10": "B", "B20": "B"}
HONEST = {"F": 9, "FF": 5, "UV": 7, "U1": 2, "S": 0, "PA": 5, "PH": 0, "B": -5}     # judgement from the attack reports, per slip %
PREF = {"2-Std", "3-Flex", "4-Flex", "2-Max", "3-Max", "2-Power", "3-Power", "2-Flex", "2-Perfect", "3-Perfect"}
SELWIN = {"UV": "dev", "U1": "dev", "PH": "dev", "F": "h1", "FF": "h1", "S": "h1", "PA": "h1", "B": "25-26"}


def parse(lab):
    k = int(lab.split("-")[0])
    kind = "X15" if "@" in lab else ("X" if "Flex" in lab else "P")
    return k, kind


def candidates(mode):
    """mode 'sel' (chosen on development / first half) or 'full' (chosen on everything, in-sample)."""
    best = {}
    for sec, js in OUT:
        if sec != "cell":
            continue
        r = json.loads(js)
        if r["grouping"] != "random" or r["era"] != "today" or r["u"] != 1 or r["pool"] not in FAMILY or "@" in r["struct"]:
            continue
        fam = FAMILY[r["pool"]]
        per = r["per"]
        w = SELWIN[fam] if mode == "sel" else "pooled"
        if w not in per:
            continue
        gate = [w] if mode == "sel" else [x for x in ("24-25", "25-26", "26-27", "pooled") if x in per]
        if not all(per[x][1] > 0 for x in gate):
            continue
        roi, lo, hi = per[w][1] / 100, per[w][2] / 100, per[w][3] / 100
        score = roi - (hi - lo) / 3.92 + (.01 if r["struct"] in PREF else 0)   # lower bound; owner's structures break ties
        best[(r["pool"], r["struct"])] = (fam, score, roi)
    return best


def joint(comps, seeds, days, lcap=2, pcap=2, strict=False, seed=7):
    """comps: [(pool, struct, u)] in priority order. Caps shared by all apps. -> slips [(g, j, comp index, ids)]."""
    out = []
    game, team, nk, key = ST_.game, ST_.team, ST_.nk, ST_.key
    for d in days:
        j = DIX[d]; games = SLATE.get(d, 0); dk = int(d.replace("-", ""))
        live = [(c, x) for c, x in enumerate(comps) if d in POOLS[x[0]]["days"]]
        if not live:
            continue
        intended = sum(min(POOLS[p]["n"], len(POOLS[p]["days"][d])) * u // parse(s)[0] * STAKE[APPNAME.get(POOLS[p]["app"], POOLS[p]["app"])]
                       for _, (p, s, u) in live)
        for g in range(seeds):
            share = .34
            gcap_money = share * intended if (strict and games >= 3) else 1e18
            while True:
                pl, lg, gs_money, appg, tot, made = {}, {}, {}, {}, 0.0, []
                for c, (p, s, u) in live:
                    P = POOLS[p]; app = APPNAME.get(P["app"], P["app"]); stake = STAKE[app]
                    k = parse(s)[0]
                    rng = np.random.default_rng([seed, g, dk, c])
                    legs = P["days"][d]
                    if P["control"]:                       # random-leg control: the universe in random order, one per player
                        seen, one = set(), []
                        for i in (legs[x] for x in rng.permutation(len(legs))):
                            if nk[i] not in seen:
                                seen.add(nk[i]); one.append(i)
                        legs = one
                    free = [i for i in legs if pl.get(nk[i], 0) < pcap and lg.get(key[i], 0) < lcap]
                    core, res = free[:P["n"]], free[P["n"]:2 * P["n"]]
                    target = len(core) * u // k
                    if target < 1:
                        continue
                    order = [core[i] for i in rng.permutation(len(core))]
                    nslip = sum(1 for m in made if APPNAME.get(POOLS[comps[m[2]][0]]["app"], POOLS[comps[m[2]][0]]["app"]) == app)
                    cap = max(1, int(share * (nslip + target))) if games >= 3 else 10 ** 9
                    used, pairs = {}, set()
                    for _ in range(target):
                        slip = None
                        blocked = any(appg.get((app, game[x]), 0) >= cap for x in core)
                        cand = sorted(order, key=lambda i: used.get(i, 0)) + (res if blocked else [])
                        for a in cand:
                            sl, gs, ts = [], set(), set()
                            for x in [a] + cand:
                                if x in sl or used.get(x, 0) >= u or pl.get(nk[x], 0) >= pcap or lg.get(key[x], 0) >= lcap:
                                    continue
                                if game[x] in gs or team[x] in ts or appg.get((app, game[x]), 0) >= cap:
                                    continue
                                if gs_money.get(game[x], 0) + stake > max(gcap_money, stake) + 1e-9:
                                    continue
                                if u > 1 and any(frozenset((x, y)) in pairs for y in sl):
                                    continue
                                sl.append(x); gs.add(game[x]); ts.add(team[x])
                                if len(sl) == k:
                                    break
                            if len(sl) == k:
                                slip = sl
                                break
                        if slip is None:
                            break
                        made.append((g, j, c, slip)); tot += stake
                        for x in slip:
                            used[x] = used.get(x, 0) + 1
                            pl[nk[x]] = pl.get(nk[x], 0) + 1; lg[key[x]] = lg.get(key[x], 0) + 1
                            appg[(app, game[x])] = appg.get((app, game[x]), 0) + 1
                            gs_money[game[x]] = gs_money.get(game[x], 0) + stake
                        for x, y in itertools.combinations(slip, 2):
                            pairs.add(frozenset((x, y)))
                if not strict or games < 3 or not made:
                    break
                want = share * tot
                if want >= gcap_money - 1e-9 or gcap_money <= 2.0:
                    break
                gcap_money = max(want, 2.0)
            out.extend(made)
    return out


def port_mats(comps, slips, seeds, eras=("today", "paid")):
    """per component matrices for each era."""
    nd = len(DAYS)
    res = {e: {} for e in eras}
    by = {}
    for g, j, c, sl in slips:
        by.setdefault(c, ([], [], []))
        by[c][0].append(g); by[c][1].append(j); by[c][2].append(sl)
    for c, (gi, di, ids) in by.items():
        p, s, u = comps[c]
        k, kind = parse(s)
        built = (np.array(gi), np.array(di), np.array(ids).reshape(len(ids), k))
        for e in eras:
            res[e][c] = matrices(POOLS[p]["app"], kind, k, built, seeds, e)
    return res


def total(mats):
    vals = list(mats.values())
    return tuple(sum(v[i] for v in vals) for i in range(4))


def exposure(comps, slips, seeds):
    cnt, loss = {}, {}
    for g, j, c, sl in slips:
        p, s, u = comps[c]
        k, kind = parse(s)
        app = POOLS[p]["app"]
        ids = np.array([sl])
        net = STAKE[APPNAME.get(app, app)] * (float(settle_vec(app, kind, k, ST_.ast[ids], ST_.am[ids])[0]) - 1)
        for what, arr in (("game", ST_.game), ("player", ST_.nk)):
            for v in {arr[i] for i in sl}:
                q = (what, g, j, v)
                cnt[q] = cnt.get(q, 0) + 1
            if net < 0:
                for v in {arr[i] for i in sl if ST_.st[i] == 0}:
                    q = (what, g, j, v)
                    loss[q] = loss.get(q, 0) + net
    res = {}
    for what in ("game", "player"):
        res["max_slips_" + what] = max([v for q, v in cnt.items() if q[0] == what] or [0])
        w = {}
        for q, v in loss.items():
            if q[0] == what:
                w[q[1]] = min(w.get(q[1], 0), v)
        res["worst_day_%s_mean" % what] = float(np.mean(list(w.values()))) if w else 0
        res["worst_day_%s_max" % what] = float(min(w.values())) if w else 0
    return res


def report_port(label, comps, lcap=2, pcap=2, strict=False, mode=""):
    slips = joint(comps, GL, DAYS, lcap, pcap, strict)
    if not slips:
        return
    mats = port_mats(comps, slips, GL)
    Z = total(mats["today"])
    o = summarize(Z)
    op = summarize(total(mats["paid"]), ("24-25", "25-26", "pooled"))
    used = sorted(mats["today"])
    per_comp = []
    hon = st_all = 0.0
    for c in used:
        oc = summarize(mats["today"][c], ("26-27", "pooled", SELWIN.get(FAMILY.get(comps[c][0], "UV"), "h1"), "h2"))
        r = oc.get("26-27") or oc.get("pooled") or dict(spd=0, roi=0)
        S26 = mats["today"][c][0][:, [d >= "2026-07-01" for d in DAYS]].sum() / GL
        hon += HONEST.get(FAMILY.get(comps[c][0], ""), 0) * S26; st_all += S26
        per_comp.append([comps[c][0], comps[c][1], comps[c][2], STAKE[APPNAME.get(POOLS[comps[c][0]]["app"], POOLS[comps[c][0]]["app"])],
                         round(r["spd"], 2), round(100 * r["roi"], 1), {k: round(100 * v["roi"], 1) for k, v in oc.items()}])
    # equal-risk stakes: same total each day as the owner's stakes, split equally between the apps that have a slip that day
    apps = {}
    for c in used:
        a = APPNAME.get(POOLS[comps[c][0]]["app"], POOLS[comps[c][0]]["app"])
        z = mats["today"][c]
        apps[a] = z if a not in apps else tuple(x + y for x, y in zip(apps[a], z))
    S_tot = sum(z[0] for z in apps.values())
    nact = sum((z[0] > 0).astype(float) for z in apps.values())
    eqS = np.zeros_like(S_tot); eqN = np.zeros_like(S_tot)
    for z in apps.values():
        f = np.divide(S_tot, nact * z[0], out=np.zeros_like(S_tot), where=z[0] > 0)
        eqS += z[0] * f; eqN += z[1] * f
    oe = summarize((eqS, eqN, Z[2], Z[3]))
    emit("ladder", name=label, mode=mode, lcap=lcap, pcap=pcap, strict=strict, comps=per_comp, per=keyrow(o), paid=keyrow(op),
         equal=keyrow(oe), honest=(hon / st_all if st_all else 0), expo=exposure(comps, slips, GL))


def port_job(a):
    n0 = len(OUT)
    report_port(*a[:2], **a[2])
    return OUT[n0:]


def ladder():
    tasks = []
    d26 = [d for d in DAYS if d >= "2026-07-01"]
    for mode in ("sel", "full"):
        C = candidates(mode)
        emit("meta", ladder_mode=mode, candidates=len(C), list=[[p, s, round(100 * v[1], 1), round(100 * v[2], 1)] for (p, s), v in sorted(C.items(), key=lambda x: -x[1][1])])
        comps = []                                  # [(pool, struct, u)]

        def evaluate(cs):
            cs = sorted(cs, key=lambda x: (-C[(x[0], x[1])][1], parse(x[1])[0], x[0]))
            sl = joint(cs, 2, d26)
            money = val = 0.0
            for g, j, c, s in sl:
                p = cs[c][0]; a = POOLS[p]["app"]; st = STAKE[APPNAME.get(a, a)]
                money += st; val += st * C[(p, cs[c][1])][1]
            ndays = len({j for _, j, _, _ in sl}) or 1
            return cs, len(sl) / 2 / ndays, money / 2 / ndays, val / 2 / ndays

        spd = money = val = 0.0
        for rung in (5, 10, 15, 20, 25, 30, 35, 40):
            while spd < rung:
                moves = []
                have = {(FAMILY[p], s): i for i, (p, s, u) in enumerate(comps)}
                for (p, s), v in C.items():
                    fs = (v[0], s)
                    if fs in have:
                        cur = comps[have[fs]]
                        if cur[0] != p and POOLS[p]["n"] > POOLS[cur[0]]["n"]:
                            moves.append(comps[:have[fs]] + [(p, s, cur[2])] + comps[have[fs] + 1:])
                        elif cur[0] == p and cur[2] < 2:
                            moves.append(comps[:have[fs]] + [(p, s, 2)] + comps[have[fs] + 1:])
                    else:
                        moves.append(comps + [(p, s, 1)])
                best = None
                for mv in moves:
                    cs, s2, m2, v2 = evaluate(mv)
                    if s2 <= spd + 0.25 or m2 <= money:
                        continue
                    marg = (v2 - val) / (m2 - money)           # score of the money added
                    if best is None or marg > best[0]:
                        best = (marg, cs, s2, m2, v2)
                if best is None:
                    break
                _, comps, spd, money, val = best
                log(mode, "rung", rung, "slips/d", round(spd, 1), comps[-1])
            if not comps:
                break
            lab = f"L{rung}"
            for kw in (dict(), dict(lcap=3, pcap=3), dict(strict=True), dict(lcap=1, pcap=1)):
                tasks.append((lab, list(comps), dict(kw, mode=mode)))
            ctl = [("c" + ("UV" if FAMILY[p] == "UV" else FAMILY[p]), s_, u) for p, s_, u in comps]
            if all(c[0] in POOLS for c in ctl):
                tasks.append((lab, ctl, dict(mode=mode + "-random")))
            if spd < rung:
                emit("meta", ladder_mode=mode, stopped_at=rung, max_slips=spd)
                break


    log("ladder portfolios to price", len(tasks))
    with mp.get_context("fork").Pool(int(os.environ.get("PROCS", os.cpu_count() or 2))) as pool:
        for rows_ in pool.imap(port_job, tasks, chunksize=1):
            OUT.extend(rows_)


def spots():
    for p, k, kind, d in (("UV10", 3, "X", "2026-12-01"), ("F10", 2, "P", "2026-12-15"), ("PA10", 4, "X", "2026-12-12")):
        if p not in POOLS or d not in POOLS[p]["days"]:
            continue
        legs = POOLS[p]["days"][d][:POOLS[p]["n"]]
        sl = build_day(legs, len(legs), [], k, 1, SLATE.get(d, 0), None, ST_.game, ST_.team, ST_.nk)
        if not sl:
            continue
        ids = np.array([sl[0]])
        pay = float(settle_vec(POOLS[p]["app"], kind, k, ST_.ast[ids], ST_.am[ids])[0])
        emit("spot", pool=p, d=d, struct=f"{k}{kind}", payout=pay,
             legs=[[l.nk, l.prop, l.line, l.side, l.m, l.st] for l in (ST_.obj[i] for i in sl[0])])


def save():
    if os.environ.get("DATABASE_URL") and not os.environ.get("DATA_DIR"):
        import psycopg                                  # a fresh connection: the loading one can drop during the long compute
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c, c.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS nba_research.x2_struct8_out")
            cur.execute("CREATE TABLE nba_research.x2_struct8_out (id serial, section text, data jsonb)")
            with cur.copy("COPY nba_research.x2_struct8_out (section, data) FROM STDIN") as cp:
                for r in OUT:
                    cp.write_row(r)
    elif os.environ.get("DUMP"):
        with open(os.environ["DUMP"], "w") as f:
            for sec, js in OUT:
                f.write(sec + "\t" + js + "\n")


def main():
    check_settlement()
    load()
    arrays()
    emit("meta", pools={p: dict(app=P["app"], n=P["n"], days=len(P["days"]), legs_per_day=float(np.mean([len(v) for v in P["days"].values()]))) for p, P in POOLS.items()})
    log("pools", list(POOLS))
    run_structures(); save(); log("structures saved", len(OUT))
    bands(); save(); log("bands saved")
    ladder(); save(); log("ladder saved")
    spots()
    null_test(); save()
    log("DONE rows", len(OUT))


# ---------------------------------------------------------------- ladder v2 (X2_GCAP7): player once / twice / three times across apps,
# with and without entries on 1-2 game slates. Overrides ladder() above.
SKIP12 = [False]
_joint_all = joint


def joint(comps, seeds, days, lcap=2, pcap=2, strict=False, seed=7):
    if SKIP12[0]:
        days = [d for d in days if SLATE.get(d, 0) >= 3]
    return _joint_all(comps, seeds, days, lcap, pcap, strict, seed)


def greedy_job(a):
    mode, pc = a
    C = candidates(mode)
    d26 = [d for d in DAYS if d >= "2026-07-01"]
    tasks, rows_ = [], []
    comps = []

    def evaluate(cs):
        cs = sorted(cs, key=lambda x: (-C[(x[0], x[1])][1], parse(x[1])[0], x[0]))
        sl = _joint_all(cs, 2, d26, pc, pc)
        money = val = 0.0
        for g, j, c, s in sl:
            p = cs[c][0]; ap = POOLS[p]["app"]; st = STAKE[APPNAME.get(ap, ap)]
            money += st; val += st * C[(p, cs[c][1])][1]
        ndays = len({j for _, j, _, _ in sl}) or 1
        return cs, len(sl) / 2 / ndays, money / 2 / ndays, val / 2 / ndays

    spd = money = val = 0.0
    for rung in (5, 10, 15, 20, 25, 30, 35, 40):
        while spd < rung:
            moves = []
            have = {(FAMILY[p], s): i for i, (p, s, u) in enumerate(comps)}
            for (p, s), v in C.items():
                fs = (v[0], s)
                if fs in have:
                    i = have[fs]; cur = comps[i]
                    if cur[0] != p and POOLS[p]["n"] > POOLS[cur[0]]["n"]:
                        moves.append(comps[:i] + [(p, s, cur[2])] + comps[i + 1:])
                    elif cur[0] == p and cur[2] < min(2, pc):
                        moves.append(comps[:i] + [(p, s, 2)] + comps[i + 1:])
                else:
                    moves.append(comps + [(p, s, 1)])
            best = None
            for mv in moves:
                cs, s2, m2, v2 = evaluate(mv)
                if s2 <= spd + 0.25 or m2 <= money:
                    continue
                marg = (v2 - val) / (m2 - money)
                if best is None or marg > best[0]:
                    best = (marg, cs, s2, m2, v2)
            if best is None:
                break
            _, comps, spd, money, val = best
        if not comps:
            break
        log("greedy", mode, "player", pc, "rung", rung, "reached", round(spd, 1))
        lab = f"L{rung}"
        tag = f"{mode}|p{pc}"
        for skip in (False, True):
            tasks.append((lab, list(comps), dict(lcap=pc, pcap=pc, mode=tag + ("|skip12" if skip else "|all")), skip))
        if pc == 2:
            tasks.append((lab, list(comps), dict(strict=True, mode=tag + "|strict"), False))
        ctl = [("c" + FAMILY[p], s_, u) for p, s_, u in comps]
        if pc <= 2 and all(c[0] in POOLS for c in ctl):
            tasks.append((lab, ctl, dict(lcap=pc, pcap=pc, mode=tag + "|random"), False))
        rows_.append(("meta", json.dumps(dict(rung=rung, mode=mode, player=pc, search_slips_day=round(spd, 2)))))
        if spd < rung:
            break
    return tasks, rows_


def port_job(a):
    n0 = len(OUT)
    SKIP12[0] = a[3]
    report_port(*a[:2], **a[2])
    SKIP12[0] = False
    return OUT[n0:]


def ladder():
    for mode in ("sel", "full"):
        C = candidates(mode)
        emit("meta", ladder_mode=mode, candidates=len(C), list=[[p, s, round(100 * v[1], 1), round(100 * v[2], 1)] for (p, s), v in sorted(C.items(), key=lambda x: -x[1][1])])
    procs = int(os.environ.get("PROCS", os.cpu_count() or 2))
    tasks = []
    with mp.get_context("fork").Pool(procs) as pool:
        for t, rows_ in pool.imap(greedy_job, [(m, pc) for m in ("sel", "full") for pc in (1, 2, 3)], chunksize=1):
            tasks += t
            OUT.extend(rows_)
    log("ladder portfolios to price", len(tasks))
    with mp.get_context("fork").Pool(procs) as pool:
        for rows_ in pool.imap(port_job, tasks, chunksize=1):
            OUT.extend(rows_)


    log("DONE rows", len(OUT))


if __name__ == "__main__":
    main()
