#!/usr/bin/env python3
"""X2 RISK7: drawdown, losing runs, droughts and exposure for the election candidates and combined sets. Research only, NBA.
Reuses research_x2_port2 (same leg pools: nba_research.x2_port2_legs; same C slip builder) and research_x2_port.settle
(official settlement). Writes only nba_research.x2_risk7_out."""
import json, os, sys, time, math
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_port2 as P2
import research_x2_port as PT

DRAWS = int(os.environ.get("DRAWS", "300"))
CDRAWS = int(os.environ.get("CDRAWS", "100"))
BOOTN = 4000
T0 = time.time()
OUT_T = "nba_research.x2_risk7_out"
ROWS = []


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    def cl(v):
        if isinstance(v, dict):
            return {k: cl(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [cl(x) for x in v]
        if isinstance(v, np.generic):
            v = v.item()
        if isinstance(v, float):
            return round(v, 5) if math.isfinite(v) else None       # NaN / inf are not JSON
        return v
    ROWS.append((section, json.dumps(cl(r), allow_nan=False)))
    print("ROW", section, ROWS[-1][1], flush=True)                  # backup copy of every result in the run log


PER = [("24-25", "2024-07-01", "2025-07-01"), ("25-26", "2025-07-01", "2026-07-01"), ("26-27", "2026-07-01", "2027-07-01"),
       ("pooled", "2024-07-01", "2027-07-01")]


# ------------------------------------------------------------------ data
def rerank(df):
    df = df.sort_values(["app", "d", "rank"], kind="stable").copy()
    ps = np.where(df.app.isin(["fliff", "sleeper"]), "X", df.side)
    df["rank"] = df.groupby([df.app.values, ps, df.d.values]).cumcount() + 1
    return df


def variants(L):
    """L: stored pool legs with flag columns pm, ss, sp (2026-27 only)."""
    whole = np.abs(L.line.astype(float) - np.round(L.line.astype(float))) < 1e-6
    pm = L.pm.astype(str).isin(["t", "True", "true"])       # COPY CSV returns booleans as t / f
    bad = pm | (L.ss == 3) | L.sp.isin([1, 2, 4])
    out = {"base": L,
           "nopm": rerank(L[~(pm & (L.app == "underdog"))]),
           "clean": rerank(L[~bad]),
           "half": rerank(L[~((L.app == "prizepicks") & whole)])}
    return out


def load(conn, F):
    L = F.q(conn, "SELECT app, side, d::text d, rank, nk, pid, prop, line::float8 line, mult::float8 mult, p, status, team, game "
                  "FROM nba_research.x2_port2_legs")
    fl = F.q(conn, "SELECT p.app, p.d::text d, p.side, p.nk, p.prop, p.line::float8 line, bool_or(l.prediction_market) pm, "
                   "min(l.side_status) ss, max(l.special) sp FROM nba_research.x2_port2_legs p JOIN nba_research.x2_legs l "
                   "ON l.game_date=p.d AND l.app=p.app AND l.name_key=p.nk AND l.prop=p.prop AND l.line::real=p.line AND l.side=p.side "
                   "WHERE p.d>='2026-10-01' GROUP BY 1,2,3,4,5,6")
    n = len(L)
    L = L.merge(fl, on=["app", "d", "side", "nk", "prop", "line"], how="left")
    assert len(L) == n
    log("pool legs", n, "with flags", int(L.ss.notna().sum()))
    # random-leg control: one random leg per player a day, 40 random players a day, same filters as the pools
    parts = []
    for app in ("prizepicks", "underdog", "betr", "fliff", "sleeper"):
        days = sorted(L[L.app == app].d.unique())
        arr = "{" + ",".join(days) + "}"
        side = "" if app in ("fliff", "sleeper") else " AND l.side='U'"
        X = F.q(conn, "SELECT * FROM (SELECT t.*, row_number() OVER (PARTITION BY d ORDER BY md5(d||nk||'r7')) rank FROM ("
                      "SELECT DISTINCT ON (l.game_date,l.name_key) l.app, l.side, l.game_date::text d, l.name_key nk, l.player_id::float8 pid, l.prop, "
                      "l.line::float8 line, l.mult::float8 mult, 0.5::float8 p, s.status::text status, l.team, l.game_id::text game "
                      "FROM nba_research.x2_legs l JOIN nba_research.x2_settle_legs s USING (game_date,app,name_key,prop,line,side) "
                      f"WHERE l.app='{app}' AND l.game_date = ANY('{arr}'::date[]) AND l.playable IS NOT FALSE AND l.line_type='regular' "
                      f"AND l.is_alt IS NOT TRUE AND l.player_id IS NOT NULL{side} AND l.prediction_market IS NOT TRUE "
                      "ORDER BY l.game_date,l.name_key, md5(l.prop||l.line::text||l.side||'r7')) t) u WHERE rank<=40")
        parts.append(X); log("control", app, len(X))
    C = pd.concat(parts, ignore_index=True)
    C["game"] = C.game.map(lambda v: None if pd.isna(v) else str(v).split(".")[0].lstrip("0"))
    C["pm"] = False; C["ss"] = np.nan; C["sp"] = np.nan
    return L, C


# ------------------------------------------------------------------ slips -> daily arrays
class Built:
    def __init__(self, sim, P, comps, c=99, T=10 ** 6, draws=DRAWS):
        self.P = P
        B = sim.build([P2.parse(x) for x in comps], c, 9999, T, 0, draws)
        self.B = B
        self.comps = B["comps"]
        self.days = B["days"]
        self.G, self.nd = B["G"], len(B["days"])

    def values(self, betr_std=False):
        B = self.B
        ns = len(B["I"])
        stake = np.zeros(ns); net = np.zeros(ns); full = np.zeros(ns, bool)
        for j, (pool, N, st, k, u) in enumerate(self.comps):
            m = np.flatnonzero(B["comp"] == j)
            app = P2.POOL[pool][0]
            I = B["I"][m, :k]
            v = np.empty(len(I))
            for a in range(0, len(I), 500000):
                v[a:a + 500000] = PT.settle(app, st, self.P.A, I[a:a + 500000], betr_std)
            stake[m] = P2.STAKE[app]; net[m] = P2.STAKE[app] * (v - 1)
            full[m] = (self.P.A["y"][I] > .5).all(1)
        return stake, net, full

    def daily(self, stake, net, full, keep=None, comp=None):
        B = self.B
        m = np.ones(len(stake), bool) if keep is None else keep.copy()
        if comp is not None:
            m &= B["comp"] == comp
        code = (B["gr"].astype(np.int64) * self.nd + B["day"])[m]
        sz = self.G * self.nd
        f = lambda w: np.bincount(code, weights=w, minlength=sz).reshape(self.G, self.nd)
        return dict(S=f(stake[m]), N=f(net[m]), C=f(np.ones(m.sum())), W=f((net[m] > 1e-9).astype(float)), F=f(full[m].astype(float)))


# ------------------------------------------------------------------ metrics
def runs(flag):
    if not len(flag):
        return np.array([0])
    x = np.diff(np.concatenate([[0], flag.astype(np.int8), [0]]))
    a, b = np.flatnonzero(x == 1), np.flatnonzero(x == -1)
    return b - a if len(a) else np.array([0])


def path(s, n, w, f):
    played = s > 0
    eq = np.cumsum(n)
    peak = np.maximum.accumulate(np.maximum(eq, 0))
    dd = peak - eq
    mdd = float(dd.max())
    rec_days, unrec, under = 0, 0, int(runs(dd > 1e-9).max())
    if mdd > 1e-9:
        t = int(dd.argmax())
        pk = peak[t]
        at = np.flatnonzero((eq[:t] >= pk - 1e-9))
        start = int(at[-1]) if len(at) else -1
        after = np.flatnonzero(eq[t:] >= pk - 1e-9)
        if len(after):
            rec_days = t + int(after[0]) - start
        else:
            rec_days, unrec = len(eq) - 1 - start, 1
    lr = np.sort(runs((n < -1e-9)[played]))[::-1]
    lr = np.concatenate([lr, [0, 0, 0]])[:3]
    cs = np.concatenate([[0], eq])
    roll = lambda k: float((cs[k:] - cs[:-k]).min()) if len(n) >= k else float(eq[-1])
    tot = float(eq[-1])
    top5 = float(np.sort(n)[::-1][:5].sum())
    return [mdd, rec_days, unrec, under, lr[0], lr[1], lr[2], float((n[played] < -1e-9).mean()) if played.any() else np.nan,
            int(runs(w == 0).max()), int(runs(f == 0).max()), float(n.min()), roll(7), roll(30), float(n.max()),
            top5 / tot if tot > 0 else np.nan, tot - top5]


PCOL = ["mdd", "rec_days", "unrec", "under", "l1", "l2", "l3", "lose_day", "dr_win", "dr_full", "worst_day", "w7", "w30", "best_day",
        "top5_share", "ex_top5"]
MEAN = {"mdd", "unrec", "lose_day", "worst_day", "w7", "w30", "best_day", "ex_top5"}


def boot_season(S, N, W, L=170, blk=7):
    rng = np.random.default_rng(11)
    G, D = S.shape
    g = rng.integers(0, G, BOOTN)
    nb = L // blk + 1
    st = rng.integers(0, D, (BOOTN, nb))
    idx = ((st[:, :, None] + np.arange(blk)) % D).reshape(BOOTN, -1)[:, :L]
    s, n, w = S[g[:, None], idx], N[g[:, None], idx], W[g[:, None], idx]
    roi = N.sum() / S.sum()

    def dd(x):
        eq = np.cumsum(x, 1)
        return (np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1)
    cur = np.zeros(BOOTN); best = np.zeros(BOOTN); c2 = np.zeros(BOOTN); b2 = np.zeros(BOOTN)
    for j in range(L):
        cur = np.where(s[:, j] > 0, (cur + 1) * (n[:, j] < -1e-9), cur); best = np.maximum(best, cur)
        c2 = (c2 + 1) * (w[:, j] == 0); b2 = np.maximum(b2, c2)
    a, z = dd(n), dd(n - roi * s)
    q = lambda x, p: float(np.quantile(x, p))
    return dict(b_dd50=q(a, .5), b_dd95=q(a, .95), b_dd95_zero=q(z, .95), b_run50=q(best, .5), b_run95=q(best, .95),
                b_dr50=q(b2, .5), b_dr95=q(b2, .95), b_loss=float((n.sum(1) < 0).mean()))


def summarize(days, X, mask, boot=True):
    S, N, W, F, C = (X[k][:, mask] for k in "SNWFC")
    Sm, Nm = S.mean(0), N.mean(0)
    on = Sm > 0
    if on.sum() < 5:
        return None
    s, n = Sm[on], Nm[on]
    Wt = P2.BOOT(int(on.sum()))
    bs = (Wt @ n) / (Wt @ s)
    P = np.array([path(S[g], N[g], W[g], F[g]) for g in range(len(S))], float)
    r = {}
    for i, k in enumerate(PCOL):
        v = P[:, i][np.isfinite(P[:, i])]
        r[k] = None if not len(v) else float(v.mean() if k in MEAN else np.median(v))
    r["mdd_p95g"] = float(np.quantile(P[:, 0], .95))
    pl = S > 0
    r.update(days=int(round(pl.sum(1).mean())), slate_days=int(mask.sum()), spd=float(C.sum() / pl.sum()), staked=float(Sm.sum()),
             profit=float(Nm.sum()), roi=float(n.sum() / s.sum()), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)),
             stake_day=float(S.sum() / pl.sum()))
    r["dd_pct30"] = r["mdd"] / (r["stake_day"] * 30)
    if boot:
        r.update(boot_season(S, N, W))
    return r


def per_masks(days, only=None):
    for nm, a, b in PER:
        if only and nm not in only:
            continue
        m = (days >= a) & (days < b)
        if m.sum() >= 5:
            yield nm, m


# ------------------------------------------------------------------ exposure and caps
def keys(Bt):
    """per slip x 6: event leg (player+prop+side, all apps), player, game codes."""
    df = Bt.P.df
    A = Bt.P.A
    ev = pd.factorize(pd.Series(A["pl"]).astype(str) + "|" + df["prop"].astype(str) + "|" + pd.Series(A["over"]).astype(str))[0]
    I = Bt.B["I"]
    pick = lambda c: np.where(I >= 0, c[np.maximum(I, 0)], -1)
    return pick(ev), pick(A["pl"]), pick(A["g"])


def exposure(Bt, stake, net, mask, draws):
    B = Bt.B
    E, Pl, Gm = keys(Bt)
    I = B["I"]
    miss = np.where(I >= 0, Bt.P.A["y"][np.maximum(I, 0)] == 0, False)
    m = (B["gr"] < draws) & mask[B["day"]]
    res = {}
    dstake = pd.Series(stake[m]).groupby([B["gr"][m], B["day"][m]]).sum()
    for nm, K in (("leg", E), ("player", Pl), ("game", Gm)):
        k = K[m]
        sl = np.repeat(np.arange(m.sum()), 6)
        t = pd.DataFrame(dict(sl=sl, k=k.ravel(), miss=miss[m].ravel()))
        t = t[t.k >= 0].groupby(["sl", "k"], as_index=False).miss.max()
        t["gr"] = B["gr"][m][t.sl]; t["day"] = B["day"][m][t.sl]
        nslip = t.groupby(["gr", "day", "k"]).size()
        dmax = nslip.groupby(level=[0, 1]).max()
        res[f"max_{nm}_avg"] = float(dmax.mean()); res[f"max_{nm}_abs"] = int(dmax.max())
        t["loss"] = np.where(t.miss, np.minimum(net[m][t.sl], 0), 0.0)
        dl = t.groupby(["gr", "day", "k"]).loss.sum()
        worst = dl.groupby(level=[0, 1]).min()
        res[f"worst_{nm}"] = float(worst.groupby(level=0).min().mean())      # worst day of a grouping, averaged
        res[f"worst_{nm}_abs"] = float(worst.min())
        res[f"worst_{nm}_share"] = float((-worst / dstake.reindex(worst.index)).mean())   # average day: share of stake lost to one
    return res


def cap_keep(Bt, E, Pl, Gm, mask, draws, leg=99, player=99, game=None):
    """greedy filter of the built slips in build order. game = share of the day's kept slips."""
    B = Bt.B
    keep = np.zeros(len(B["I"]), bool)
    sel = np.flatnonzero((B["gr"] < draws) & mask[B["day"]])
    code = B["gr"][sel].astype(np.int64) * Bt.nd + B["day"][sel]
    order = np.argsort(code, kind="stable")
    sel, code = sel[order], code[order]
    cut = np.flatnonzero(np.diff(code)) + 1
    El, Pll, Gl = E.tolist(), Pl.tolist(), Gm.tolist()
    for grp in np.split(sel, cut):
        grp = grp.tolist()
        gmax = 10 ** 9 if game is None else max(1, int(game * len(grp)))
        while True:
            lc, pc, gc, got = {}, {}, {}, []
            for s in grp:
                e = [x for x in El[s] if x >= 0]; p = [x for x in Pll[s] if x >= 0]; g = set(x for x in Gl[s] if x >= 0)
                if any(lc.get(x, 0) >= leg for x in e) or any(pc.get(x, 0) >= player for x in p) or any(gc.get(x, 0) >= gmax for x in g):
                    continue
                got.append(s)
                for x in e: lc[x] = lc.get(x, 0) + 1
                for x in p: pc[x] = pc.get(x, 0) + 1
                for x in g: gc[x] = gc.get(x, 0) + 1
            if game is None:
                break
            want = max(1, int(game * len(got)))
            if want >= gmax:
                break
            gmax = want
        keep[got] = True
    return keep


def sub(X, draws):
    return {k: v[:draws] for k, v in X.items()}


# ------------------------------------------------------------------ main
UD = "UD10:S2u1"
SINGLE = [  # id, comps, variant, betr_std
    ("UD 2-pick, no prediction legs, once", [UD], "nopm", False),
    ("UD 2-pick, no prediction legs, twice", ["UD10:S2u2"], "nopm", False),
    ("UD 2-pick, as drafted (with prediction legs)", [UD], "base", False),
    ("Fliff 2-pick Max", ["FL10:S2u1"], "base", False),
    ("Sleeper 2-pick Max", ["SL10:S2u1"], "base", False),
    ("PP 4F half refilled", ["PPW10:F4u1"], "half", False),
    ("PP 5F half refilled", ["PPW10:F5u1"], "half", False),
    ("PP 4F half not refilled", ["PPH10:F4u1"], "base", False),
    ("PP 5F half not refilled (draft mix)", ["PPH10:F5u1"], "base", False),
    ("PP 4F whole allowed", ["PPW10:F4u1"], "base", False),
    ("PP 5F whole allowed", ["PPW10:F5u1"], "base", False),
    ("Betr 4F reduced", ["BE10:F4u1"], "base", False),
    ("Betr 4F standard", ["BE10:F4u1"], "base", True),
    ("Betr 3 Perfect reduced", ["BE10:S3u1"], "base", False),
    ("Betr 3 Perfect standard", ["BE10:S3u1"], "base", True),
    ("CTL random UD 2-pick", [UD], "ctl", False),
    ("CTL random Fliff 2-pick", ["FL10:S2u1"], "ctl", False),
    ("CTL random Sleeper 2-pick", ["SL10:S2u1"], "ctl", False),
    ("CTL random PP 4F half", ["PPW10:F4u1"], "ctlhalf", False),
    ("CTL random PP 5F half", ["PPW10:F5u1"], "ctlhalf", False),
    ("CTL random Betr 4F reduced", ["BE10:F4u1"], "ctl", False),
    ("CTL random Betr 3 Perfect reduced", ["BE10:S3u1"], "ctl", False),
]


def three(u):
    return [f"PPH10:F5u{u}", f"UD10:S2u{u}", f"BE10:S3u{u}"]


def five(u):
    return three(u) + [f"FL10:S2u{u}", f"SL10:S2u{u}"]


COMB = [  # id, comps, c, T, periods
    ("A Underdog only", [UD], 99, 10 ** 6, None),
    ("B PP+UD+BE player once (4.5)", three(1), 1, 10 ** 6, None),
    ("C PP+UD+BE legs x3 (13.7)", three(3), 3, 10 ** 6, None),
    ("D five apps player 2 (6.6)", ["PPH10:F5u1", UD, "BE10:S3u1", "FL10:S2u1", "SL10:S2u1"], 2, 10 ** 6, None),
    ("E +Fliff+Sleeper (18.3)", five(2), 3, 20, ["26-27"]),
    ("F +Fliff+Sleeper (22.9)", five(3), 3, 25, ["26-27"]),
    ("G diluted rank 30 (27.3)", ["PPH30:F4u1", "UD30:S2u2", "BE30:S3u1"], 2, 10 ** 6, None),
]
CAPS = [("none", {}), ("leg<=1", dict(leg=1)), ("leg<=2", dict(leg=2)), ("leg<=3", dict(leg=3)), ("player<=2", dict(player=2)),
        ("game<=30%", dict(game=.3)), ("leg1+player2+game30", dict(leg=1, player=2, game=.3)),
        ("leg2+player2+game30", dict(leg=2, player=2, game=.3)), ("leg3+player2+game30", dict(leg=3, player=2, game=.3))]


def main():
    import research_x2_final as F
    conn = F.conn()
    L, C = load(conn, F)
    V = variants(L)
    whole = np.abs(C.line - np.round(C.line)) < 1e-6
    V["ctl"] = C
    V["ctlhalf"] = rerank(C[~((C.app == "prizepicks") & whole)])
    lib = P2.compile_c()
    pools, sims = {}, {}
    cols = ["app", "side", "d", "rank", "nk", "pid", "prop", "line", "mult", "p", "status", "team", "game"]
    for k, v in V.items():
        pools[k] = P2.make_pools(v[cols])
        sims[k] = P2.Sim(pools[k], lib)
    rng = np.random.default_rng(5)

    for name, comps, var, std in SINGLE:
        Bt = Built(sims[var], pools[var], comps)
        stake, net, full = Bt.values(std)
        X = Bt.daily(stake, net, full)
        for per, m in per_masks(Bt.days):
            r = summarize(Bt.days, X, m)
            if r:
                emit("single", name=name, period=per, **r)
        log("single", name, len(stake))
        if name.startswith(("UD 2-pick, no", "Fliff", "PP 4F half ref", "Betr 4F red")) and "twice" not in name:
            # spot check material: 3 slips with their raw legs
            df = pools[var].df
            for s in rng.choice(np.flatnonzero((Bt.B["gr"] == 0) & (Bt.days[Bt.B["day"]] >= "2026-10-01")), 1):
                ix = [i for i in Bt.B["I"][s] if i >= 0]
                emit("spot", name=name, stake=stake[s], net=net[s], legs=[[df.d[i], df.app[i], df.nk[i], df["prop"][i], float(df.line[i]),
                                                                          "O" if pools[var].A["over"][i] else "U", float(df.mult[i]),
                                                                          df.status[i]] for i in ix])

    for var in ("base", "clean"):
        for name, comps, c, T, only in COMB:
            Bt = Built(sims[var], pools[var], comps, c, T)
            for tab, std in (("reduced", False), ("standard", True)):
                if std and (var != "base" or len(comps) == 1):
                    continue
                stake, net, full = Bt.values(std)
                X = Bt.daily(stake, net, full)
                for per, m in per_masks(Bt.days, only):
                    r = summarize(Bt.days, X, m, boot=not std)
                    if r:
                        emit("comb", name=name, var=var, tab=tab, period=per, **r)
                if std or len(comps) == 1:
                    continue
                parts = [Bt.daily(stake, net, full, comp=j) for j in range(len(Bt.comps))]
                for per, m in per_masks(Bt.days, only or ["26-27", "pooled"]):
                    if per not in ("26-27", "pooled"):
                        continue
                    pm, sm_dd, ws, wl = [], 0.0, 0.0, 0.0
                    for j, Y in enumerate(parts):
                        rj = summarize(Bt.days, Y, m, boot=False)
                        if not rj:
                            continue
                        app = P2.POOL[Bt.comps[j][0]][0]
                        emit("part", name=name, var=var, period=per, app=app, **rj)
                        pm.append((app, Y)); sm_dd += rj["mdd"]; ws += rj["staked"]; wl += rj["staked"] * rj["lose_day"]
                    cor = {}
                    for a in range(len(pm)):
                        for b in range(a + 1, len(pm)):
                            v = []
                            for g in range(Bt.G):
                                s1, s2 = pm[a][1]["S"][g, m], pm[b][1]["S"][g, m]
                                both = (s1 > 0) & (s2 > 0)
                                if both.sum() > 10:
                                    v.append(np.corrcoef(pm[a][1]["N"][g, m][both], pm[b][1]["N"][g, m][both])[0, 1])
                            if v:
                                cor[pm[a][0][:2] + "-" + pm[b][0][:2]] = round(float(np.nanmean(v)), 3)
                    emit("corr", name=name, var=var, period=per, corr=cor, sum_parts_mdd=sm_dd, parts_lose_day=wl / ws)
            stake, net, full = Bt.values(False)
            E, Pl, Gm = keys(Bt)
            for per, m in per_masks(Bt.days, only or ["26-27", "pooled"]):
                if per not in ("26-27", "pooled"):
                    continue
                emit("expo", name=name, var=var, period=per, **exposure(Bt, stake, net, m, CDRAWS))
                if var != "base":
                    continue
                for cname, kw in CAPS:
                    keep = cap_keep(Bt, E, Pl, Gm, m, CDRAWS, **kw)
                    X = sub(Bt.daily(stake, net, full, keep=keep), CDRAWS)
                    r = summarize(Bt.days, X, m, boot=False)
                    if not r:
                        continue
                    kk = np.flatnonzero(keep)
                    B2 = dict(Bt.B); B2.update(I=Bt.B["I"][kk], gr=Bt.B["gr"][kk], day=Bt.B["day"][kk], comp=Bt.B["comp"][kk])
                    Bs = Built.__new__(Built); Bs.__dict__.update(Bt.__dict__); Bs.B = B2
                    ex = exposure(Bs, stake[kk], net[kk], m, CDRAWS)
                    emit("caps", name=name, period=per, cap=cname, **r, **ex)
            log("comb", var, name)

    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {OUT_T}")
        cur.execute(f"CREATE TABLE {OUT_T} (id serial, section text, data jsonb)")
        with cur.copy(f"COPY {OUT_T} (section, data) FROM STDIN") as cp:
            for r in ROWS:
                cp.write_row(r)
    if not conn.autocommit:
        conn.commit()
    log("DONE rows", len(ROWS))


if __name__ == "__main__":
    main()
