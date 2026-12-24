#!/usr/bin/env python3
"""X2 PORT: slip PORTFOLIO from frozen leg selections; trade-off between number of slips and ROI. Research only, paper only.
EVERY configuration's headline is the AVERAGE OVER MANY RANDOM GROUPINGS of the same leg pool under the same exposure limits
(X2_VERIFY_R2: one grouping of 4-pick Flex swings ROI by 20+ points). block / snake / maxmin single groupings are shown apart.
App variants: prizepicks = half-point lines only (owner's rule, headline); prizepicks_w = whole lines allowed (tie drops a size);
underdog_h / betr_h = half-point-only reported cuts of those apps; prizepicks_c = the prizepicks_w top N with whole lines
dropped and NOT refilled; *_t = whole lines allowed and ranked tie-aware. Leg results come from nba_research.x2_settle_legs.
PRE-REGISTRATION: the block FROZEN below was chosen by STEP=dev (data <= 2026-01-31) and committed before STEP=oos was run.
Writes ONLY nba_research.x2_port_legs / x2_port_out / x2_port_prereg.
Run: nba-research-run.yml script=research_x2_port.py env STEP=dev | oos
  dev : builds the ranked leg pools (all seasons), evaluates data <= 2026-01-31 ONLY, chooses the configurations, stores them.
  oos : reads the stored pre-registration and evaluates it once on validation (2026-02..06), 2025-26 full, 2024-25 and 2026-27.
"""
import io, json, math, os, sys, time, zlib
from datetime import date
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_pricing as PR
import research_x2_settle as SE          # official win / loss / void / tie statuses and certified settle_slip (X2_SETTLE_R1)

T0 = time.time()
STEP = os.environ.get("STEP", "dev")
DRAWS = int(os.environ.get("DRAWS", "100"))
LEGS_T, OUT_T, PRE_T = "nba_research.x2_port_legs", "nba_research.x2_port_out", "nba_research.x2_port_prereg"
STAKE = {"prizepicks": 5., "underdog": 2., "fliff": 10., "sleeper": 5., "betr": 2.}
AB = {"PP": "prizepicks", "UD": "underdog", "BE": "betr", "SL": "sleeper", "FL": "fliff"}
NGRID = [3, 5, 8, 10, 15, 20, 30, 40, 60, 0]          # 0 = every leg clearing its break-even
TARGETS = [5, 10, 15, 20, 25, 30, 40]
DEV_END = "2026-01-31"
PERIODS = {"dev": lambda d: d <= DEV_END,
           "2024-25": lambda d: d < "2025-07-01",
           "2025-26 to 01-31": lambda d: (d >= "2025-07-01") & (d <= DEV_END),
           "val 2025-26 02..06": lambda d: (d > DEV_END) & (d < "2026-07-01"),
           "2025-26 full": lambda d: (d >= "2025-07-01") & (d < "2026-07-01"),
           "2026-27": lambda d: d >= "2026-10-01"}

TIE_APPS = {"prizepicks": "prizepicks_t", "underdog": "underdog_t", "betr": "betr_t"}

def log(*a): print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)
def base_app(a): return a.split("_")[0]
TAG = {"prizepicks": "PP(half)", "prizepicks_w": "PP(whole)", "underdog": "UD", "underdog_h": "UD(half)", "betr": "BE",
       "betr_h": "BE(half)", "prizepicks_c": "PP(drop)", "prizepicks_t": "PP(tie)", "underdog_t": "UD(tie)",
       "betr_t": "BE(tie)", "sleeper": "SL", "fliff": "FL"}

# =================================================================== structures
def structs(app):
    """(structure, size) allowed by the app."""
    app = base_app(app)
    if app == "underdog":
        return [("power", 2)] + [("flex", k) for k in (3, 4, 5, 6)]
    if app == "fliff":
        return [("power", k) for k in (2, 3, 4, 5, 6)]
    if app == "sleeper":
        return [("power", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (3, 4, 5, 6)]
    return [("power", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (2, 3, 4, 5, 6)]

def sname(app, st, k):
    n = {"prizepicks": ("Power", "Flex"), "underdog": ("Standard", "Flex"), "betr": ("Perfect", "Flex"),
         "sleeper": ("Max", "Flex*"), "fliff": ("Max", "-")}[base_app(app)]
    return f"{n[0] if st == 'power' else n[1]} {k}"

def C(app, st, k, N, u=1, G=1, T=1, S=99, m="rand"):
    return dict(app=app, st=st, k=int(k), N=int(N), u=int(u), G=int(G), T=int(T), S=int(S), m=m)

def bkey(c):
    return (c["app"], c["N"], c["k"], c["u"], c["G"], c["T"], c["S"], c["m"])

def cname(c):
    return (f"{TAG[c['app']]} {sname(c['app'], c['st'], c['k'])} "
            f"top{c['N'] or 'ALL'} u{c['u']}G{c['G']}T{c['T']}S{c['S'] if c['S'] < 99 else '-'} {c['m']}")

# =================================================================== slip building (leg assignment)
def day_pool(A, rows, N):
    """rows = global leg indices of one app-day in rank order -> the pool."""
    if N:
        return rows[A["rank"][rows] <= N]
    return rows[A["q"][rows]]

def build_block(P, G_, T_, player, p, k, u, G, T, S, order=None, counter=None, pc=99):
    """generator: rank-block (order=None) or random-within-pool (order = permutation) greedy slips. P = global indices."""
    M = len(P)
    if M < k or k < 2:
        return
    g = [G_[i] for i in P]; t = [T_[i] for i in P]; pl = [player[i] for i in P]
    base = list(range(M)) if order is None else [int(x) for x in order]
    seq = [base[l % M:] + base[:l % M] for l in range(u)]
    uses = [0] * M; touched = {}; seen = set()
    while True:
        cand = [i for l in range(u) for i in seq[l] if uses[i] == l and (counter is None or counter.get(pl[i], 0) < pc)]
        found = None
        for s in range(min(len(cand) - k + 1, 12)):
            slip, gc, tc = [], {}, {}
            for i in cand[s:]:
                gi, ti = g[i], t[i]
                c = gc.get(gi, 0)
                if c >= G or tc.get(ti, 0) >= T or (c == 0 and touched.get(gi, 0) >= S):
                    continue
                if len(slip) == k - 1 and (ti in tc) and len(tc) == 1:      # a slip needs two teams
                    continue
                slip.append(i); gc[gi] = c + 1; tc[ti] = tc.get(ti, 0) + 1
                if len(slip) == k:
                    break
            if len(slip) == k and frozenset(slip) not in seen:
                found = (slip, gc)
                break
        if not found:
            return
        slip, gc = found
        seen.add(frozenset(slip))
        for i in slip:
            uses[i] += 1
            if counter is not None:
                counter[pl[i]] = counter.get(pl[i], 0) + 1
        for gi in gc:
            touched[gi] = touched.get(gi, 0) + 1
        yield [P[i] for i in slip]

def build_buckets(P, G_, T_, player, p, k, u, G, T, S, mode):
    """rank-snake (serpentine) or maxmin (each leg to the currently weakest slip). only full slips are kept."""
    M = len(P); K = (M * u) // k
    if K < 1:
        return []
    g = [G_[i] for i in P]; t = [T_[i] for i in P]
    lp = [math.log(max(p[i], 1e-3)) for i in P]
    B = [[] for _ in range(K)]; gc = [{} for _ in range(K)]; tc = [{} for _ in range(K)]; st = [0.0] * K; touched = {}
    snake = list(range(K)) + list(range(K - 1, -1, -1))
    ptr = 0
    order = [i for l in range(u) for i in (list(range(l % M, M)) + list(range(l % M)))]
    if mode == "maxmin":
        order.sort(key=lambda i: -lp[i])
    for i in order:
        gi, ti = g[i], t[i]
        def ok(b):
            if len(B[b]) >= k or i in B[b]:
                return False
            c = gc[b].get(gi, 0)
            if c >= G or tc[b].get(ti, 0) >= T or (c == 0 and touched.get(gi, 0) >= S):
                return False
            return not (len(B[b]) == k - 1 and ti in tc[b] and len(tc[b]) == 1)
        target = None
        if mode == "snake":
            for step in range(len(snake)):
                b = snake[(ptr + step) % len(snake)]
                if ok(b):
                    target = b; ptr = (ptr + step + 1) % len(snake); break
        else:
            best = None
            for b in range(K):
                key = (len(B[b]), st[b])
                if (best is None or key < best) and ok(b):
                    best, target = key, b
        if target is None:
            continue
        if gc[target].get(gi, 0) == 0:
            touched[gi] = touched.get(gi, 0) + 1
        B[target].append(i); gc[target][gi] = gc[target].get(gi, 0) + 1; tc[target][ti] = tc[target].get(ti, 0) + 1
        st[target] += lp[i]
    seen, out = set(), []
    for b in B:
        if len(b) == k and frozenset(b) not in seen:
            seen.add(frozenset(b)); out.append([P[i] for i in b])
    return out

# =================================================================== settlement (vectorised; equals PR.slip_payout conservative)
def floor2(x): return np.floor(x * 100 + 1e-6) / 100

def _tab(d, nmax=7):
    T = np.zeros((nmax, nmax))
    for n, v in d.items():
        for h, x in v.items():
            if n < nmax and h < nmax:
                T[n, h] = x
    return T

def _pw(d, nmax=7):
    T = np.zeros((nmax, nmax))
    for n, x in d.items():
        if n < nmax:
            T[n, n] = x
    return T

PPP, PPPS = _pw(PR.PP_POWER), _pw(PR.PP_SG_POWER)
PPF, PPFS = _tab(PR.PP_FLEX), _tab(PR.PP_SG_FLEX)
BTP, BTPL = _pw(PR.BT_PERFECT), _pw(PR.BT_PERFECT_LESS)
BTD, BTDL = _tab(PR.BT_DYN), _tab(PR.BT_DYN_LESS)
UDS = np.array([PR.UD_STD.get(n, 0) for n in range(7)])
UDF = np.zeros((7, 7))
for _n in (3, 4, 5, 6):
    for _m, _v in enumerate(PR.UD_FLEX[_n]):
        UDF[_n, _m] = _v

def pay(app, st, A, I, betr_normal=False):
    """I: slips x k matrix of global leg indices -> multiple of stake returned."""
    n, k = I.shape
    if n == 0:
        return np.zeros(0)
    y = A["y"][I]; live = np.isfinite(y)
    g = A["g"][I]; t = A["t"][I]; mu = A["mult"][I]; over = A["over"][I]
    pairs = [(i, j) for i in range(k) for j in range(i + 1, k)]
    if app == "fliff":
        vg = np.zeros((n, k), bool)
        for i, j in pairs:
            s = g[:, i] == g[:, j]
            vg[:, i] |= s & ~live[:, j]; vg[:, j] |= s & ~live[:, i]
        live = live & ~vg
    r = live.sum(1); hit = live & (np.nan_to_num(y) > .5); h = hit.sum(1); miss = r - h
    sg = np.zeros(n, bool)
    for i, j in pairs:
        sg |= live[:, i] & live[:, j] & (g[:, i] == g[:, j])
    if app == "prizepicks":
        flex = (st == "flex") & ~((r < 3) & (k >= 3))
        T_full = np.where(flex, PPFS[r, h], PPPS[r, h])
        T_reg = np.where(flex, PPF[r, h], PPP[r, h])
        v = np.where(sg, T_full, T_reg)
        v = np.where(r == 1, np.where(h == 1, 1.5, 0.0), v)
        return np.where(r == 0, 1.0, v)
    if app == "betr":
        less = (~(live & over)).all(1) & (not betr_normal)
        if st == "power":
            v = np.where(less, BTPL[r, h], BTP[r, h])
        else:
            v = np.where(less, BTDL[r, h], BTD[r, h])
        return np.where(r < 2, 1.0, floor2(v))
    prod_all = np.prod(np.where(live, mu, 1.0), axis=1)
    if app == "underdog":
        stdf = np.ones(n); flexf = np.ones(n); samet = np.zeros(n, bool)
        for i, j in pairs:
            both = live[:, i] & live[:, j] & (g[:, i] == g[:, j])
            same_team = both & (t[:, i] == t[:, j])
            stdf = np.where(both & (t[:, i] != t[:, j]), stdf * PR.UD_SG_OPP_STD["conservative"], stdf)
            flexf = np.where(same_team, flexf * PR.UD_SAME_TEAM_FLEX, flexf)
            samet |= same_team
        stdf = np.where((r == 2) & samet, np.minimum(stdf, PR.UD_SAME_TEAM_2), stdf)
        prod_hit = np.prod(np.where(hit, mu, 1.0), axis=1)
        std = np.where(miss == 0, np.minimum(PR.UD_CAP, floor2(UDS[r] * prod_all * stdf)), 0.0)
        if st == "flex":
            fl = np.where(UDF[r, miss] > 0, np.minimum(PR.UD_CAP, floor2(UDF[r, miss] * prod_hit * flexf)), 0.0)
            std = np.where(r >= 3, fl, std)
        return np.where(r < 2, 1.0, std)
    if app == "fliff":
        games_sg = np.ones(n)          # G=1 is enforced for Fliff
        for i, j in pairs:
            games_sg = np.where(live[:, i] & live[:, j] & (g[:, i] == g[:, j]), games_sg * PR.FL_SG_STEP, games_sg)
        return np.where(r < 2, 1.0, np.where(miss > 0, 0.0, floor2(prod_all * games_sg)))
    # sleeper
    side_sg = np.zeros(n, bool)
    for i, j in pairs:
        side_sg |= live[:, i] & live[:, j] & (g[:, i] == g[:, j]) & (over[:, i] == over[:, j])
    mx = np.where(miss > 0, 0.0, floor2(prod_all * np.where(side_sg, PR.SL_SG_SAME_SIDE["conservative"], 1.0)))
    if st != "flex":
        return np.where(r < 2, 1.0, mx)
    out = np.where(r < 3, mx, 0.0)
    order = np.argsort(~live, axis=1, kind="stable")
    f = np.take_along_axis(mu, order, 1)
    for m in range(3, k + 1):
        ix = np.flatnonzero(r == m)
        if not len(ix):
            continue
        F_ = f[ix, :m]; q = 1 / F_; mm = miss[ix]
        pall = q.prod(1); e1 = (1 - q).sum(1); d1 = (F_ - 1).sum(1); e2 = 0; d2 = 0
        for i in range(m):
            for j in range(i + 1, m):
                e2 = e2 + (1 - q[:, i]) * (1 - q[:, j]); d2 = d2 + (F_[:, i] - 1) * (F_[:, j] - 1)
        a, b = PR.SL_FLEX_SHARE[m]
        s2 = b * e2; s1 = a * e1 - 2 * b * e2; s0 = PR.SL_FLEX_EV[m] - s1 - s2
        ok = (s0 > 0) & (s1 > 0) & (d1 > 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            share = np.where(mm == 0, s0 / pall, np.where(mm == 1, s1 / (pall * d1), np.where((mm == 2) & (b > 0) & (d2 > 0), s2 / (pall * d2), 0.0)))
        kk = np.array([PR.SL_SHARE_SAFE.get((m, int(x)), 1.0) for x in mm])
        if m == 5:
            kk = np.where(mm == 0, np.minimum(.96, np.maximum(.75, .96 - .15 * np.log(F_.prod(1) / 12.0))), kk)
        prod = F_.prod(1)
        hh = np.take_along_axis(hit, order, 1)[ix, :m]
        rr = np.where(mm == 0, (prod[:, None] / F_).sum(1) / m, np.where(mm == 1, np.prod(np.where(hh, F_, 1.0), 1) / m, 0.0))
        v = np.where(ok, share * kk, rr)
        out[ix] = floor2(v * np.where(side_sg[ix], PR.SL_SG_FLEX["conservative"], 1.0))
    return np.where(r < 2, 1.0, out)

def settle(app, st, A, I, betr_normal=False):
    """pay() plus the operators' published fallbacks (X2_APP_RULES_OFFICIAL) where the pricing module differs:
    PrizePicks under 2 live picks = refund; PrizePicks / Underdog / Betr / Sleeper only one team left = refund;
    Fliff 2-pick with one void pays the survivor if it won, otherwise refunds."""
    b = base_app(app)
    v = pay(b, st, A, I, betr_normal)
    if not len(I):
        return v
    n, k = I.shape
    y = A["y"][I]; live = np.isfinite(y); t = A["t"][I]; r = live.sum(1)
    if b == "fliff":
        if k == 2:
            win = (live & (np.nan_to_num(y) > .5)).any(1)
            m = np.where(live, A["mult"][I], 0).sum(1)
            v = np.where((r == 1) & win, floor2(m), v)
        return v
    first = t[np.arange(n), np.argmax(live, axis=1)]
    one_team = (r >= 2) & ((~live) | (t == first[:, None])).all(1)
    v = np.where(one_team, 1.0, v)
    if b == "prizepicks":
        v = np.where(r < 2, 1.0, v)
    return v

def check_pay(A, app, rng, nslips=400):
    """vectorised settlement against the certified module on random slips of this app's legs (voids forced in)."""
    idx = np.flatnonzero(A["app"] == app)
    if len(idx) < 50:
        return 0
    days = {}
    for i in idx:
        days.setdefault(A["d"][i], []).append(i)
    days = [v for v in days.values() if len(v) >= 12]
    if not days:
        return 0
    A2 = dict(A); A2["y"] = A["y"].copy()
    A2["y"][rng.choice(idx, size=len(idx) // 8, replace=False)] = np.nan
    done = 0
    base = base_app(app)
    for st, k in structs(app):
        I = []
        tries = 0
        while len(I) < nslips // 8 and tries < 20000:
            tries += 1
            v = days[rng.integers(len(days))]
            sl = list(rng.choice(v, size=k, replace=False))
            games = [A["g"][i] for i in sl]; teams = [A["t"][i] for i in sl]
            if base == "fliff" and len(set(games)) < k:
                continue
            if len(set(teams)) < 2 or max(games.count(x) for x in games) > 2:
                continue
            I.append(sl)
        if not I:
            continue
        I = np.array(I)
        got = pay(base, st, A2, I)
        for row, sl in enumerate(I):
            legs = [{"line_type": "standard", "mult": float(A2["mult"][i]), "side": "over" if A2["over"][i] else "under",
                     "game_id": int(A2["g"][i]), "team": int(A2["t"][i]), "player": int(A2["pl"][i])} for i in sl]
            res = ["void" if not np.isfinite(A2["y"][i]) else ("hit" if A2["y"][i] > .5 else "miss") for i in sl]
            want = PR.slip_payout(base, st, legs, res, mode="conservative")
            assert abs(want - got[row]) < 1e-6, (app, st, k, res, [l["mult"] for l in legs], [l["game_id"] for l in legs], want, got[row])
            sl2 = [dict(l, status={"void": "V", "hit": "W", "miss": "L"}[r], team=l["team"], game_id=l["game_id"]) for l, r in zip(legs, res)]
            got2 = settle(base, st, A2, I[row:row + 1])[0]
            want2 = SE.settle_slip(base, st, sl2, mode="conservative")
            assert abs(want2 - got2) < 1e-6, ("settle_slip", app, st, k, res, [l["team"] for l in legs], want2, got2)
            done += 1
    return done

# =================================================================== data structures
def arrays(df):
    """pool frame -> column arrays + per app list of (day, legs in rank order)."""
    w = df[df.app == "prizepicks_w"]
    if len(w):             # variant C: same ranks as whole-allowed, whole-number lines dropped, nothing refilled
        c = w[np.abs(w.line.astype(float) - np.round(w.line.astype(float))) > 1e-6].assign(app="prizepicks_c")
        df = pd.concat([df[df.app != "prizepicks_c"], c], ignore_index=True)
    df = df.sort_values(["app", "d", "rank"], kind="stable").reset_index(drop=True)
    codes = lambda s: pd.factorize(s)[0].astype(np.int64)
    game = df.game.where(df.game.notna(), df.team.fillna("?") + "~" + df.opp.fillna(df.nk))
    team = df.team.where(df.team.notna(), "solo~" + df.nk)
    A = dict(app=df.app.values, d=df.d.values.astype(str), rank=df["rank"].values.astype(int), p=df.p.values.astype(float),
             line=df.line.values.astype(float),
             q=(df.p.values.astype(float) > df.be.values.astype(float)), mult=df.mult.fillna(1.0).values.astype(float),
             y=df.y.values.astype(float), over=(df.side.values == "O"), g=codes(df.d + "|" + game), t=codes(df.d + "|" + team), pl=codes(df.nk))
    D = {}
    for app, sub in df.groupby("app", sort=False):
        ix = sub.index.values
        days, start = np.unique(A["d"][ix], return_index=True)
        D[app] = (list(days), np.split(ix, start[1:]))
    A["days"] = D
    A["G_"], A["T_"], A["PL_"], A["P_"] = A["g"].tolist(), A["t"].tolist(), A["pl"].tolist(), A["p"].tolist()
    return A

class Sim:
    """one set of days; per component a daily stake / net / slip-count matrix over `draws` groupings, cached."""
    def __init__(self, A, days_ok):
        self.A = A
        self.ok = days_ok
        self.cache = {}
        self.slips = {}

    def app_days(self, app):
        days, rows = self.A["days"][app]
        m = self.ok(np.array(days))
        return [d for d, x in zip(days, m) if x], [r for r, x in zip(rows, m) if x]

    def build(self, c, seed):
        """one grouping -> (slips x k legs, day position per slip). m='rand': random order within pool."""
        A = self.A
        days, rows = self.app_days(c["app"])
        G = 1 if base_app(c["app"]) == "fliff" else c["G"]
        rng = np.random.default_rng(seed)
        slips, pos = [], []
        for di, r in enumerate(rows):
            P = day_pool(A, r, c["N"]).tolist()
            if len(P) < c["k"]:
                continue
            args = (P, A["G_"], A["T_"], A["PL_"], A["P_"], c["k"], c["u"], G, c["T"], c["S"])
            if c["m"] == "rand":
                got = build_block(*args, order=rng.permutation(len(P)).tolist())
            elif c["m"] == "block":
                got = build_block(*args)
            else:
                got = build_buckets(*args, c["m"])
            n0 = len(slips)
            slips.extend(got)
            pos.extend([di] * (len(slips) - n0))
        return np.array(slips, dtype=np.int64).reshape(len(slips), c["k"]), np.array(pos, dtype=np.int64)

    def daily(self, c, draws, betr_normal=False):
        draws = draws if c["m"] == "rand" else 1
        key = (bkey(c), c["st"], draws, betr_normal)
        if key in self.cache:
            return self.cache[key]
        A = self.A
        days = self.app_days(c["app"])[0]
        n = len(days); stake = STAKE[base_app(c["app"])]
        S, N, Cn = np.zeros((draws, n)), np.zeros((draws, n)), np.zeros((draws, n))
        ids = None
        sk = (bkey(c), draws)
        if sk not in self.slips:
            seed = zlib.crc32(repr(bkey(c)).encode())
            self.slips[sk] = [self.build(c, seed + i) for i in range(draws)]
        for i, (I, pos) in enumerate(self.slips[sk]):
            v = settle(c["app"], c["st"], A, I, betr_normal)
            S[i] = stake * np.bincount(pos, minlength=n)
            N[i] = stake * np.bincount(pos, weights=v - 1, minlength=n)
            Cn[i] = np.bincount(pos, minlength=n)
            if i == 0:
                d = np.array(days)[np.repeat(pos, c["k"])] if len(I) else np.array([], dtype=str)
                flat = I.ravel()
                ids = (d, flat, A["pl"][flat], A["g"][flat])
        out = dict(app=c["app"], days=days, S=S, N=N, C=Cn, ids=ids, k=c["k"])
        self.cache[key] = out
        return out

    def joint(self, comps, pc, draws):
        """components built round-robin per day with a cap of pc slips per player across apps."""
        A = self.A
        parts = [(c,) + self.app_days(c["app"]) for c in comps]
        where = [{d: i for i, d in enumerate(p[1])} for p in parts]
        alld = sorted({d for p in parts for d in p[1]})
        outs = [dict(app=c["app"], days=days, S=np.zeros((draws, len(days))), N=np.zeros((draws, len(days))),
                     C=np.zeros((draws, len(days))), ids=None, k=c["k"]) for c, days, _ in parts]
        for i in range(draws):
            rng = np.random.default_rng(1000 + i)
            acc = [([], []) for _ in comps]
            for d in alld:
                counter, gens = {}, []
                for j, (c, days, rows) in enumerate(parts):
                    if d not in where[j]:
                        continue
                    P = day_pool(A, rows[where[j][d]], c["N"]).tolist()
                    G = 1 if base_app(c["app"]) == "fliff" else c["G"]
                    gens.append((j, build_block(P, A["G_"], A["T_"], A["PL_"], A["P_"], c["k"], c["u"], G, c["T"], c["S"],
                                                order=rng.permutation(len(P)).tolist(), counter=counter, pc=pc)))
                rng.shuffle(gens)
                while gens:
                    still = []
                    for j, gen in gens:
                        s = next(gen, None)
                        if s is not None:
                            acc[j][0].append(s); acc[j][1].append(where[j][d]); still.append((j, gen))
                    gens = still
            for j, (c, days, _) in enumerate(parts):
                I = np.array(acc[j][0], dtype=np.int64).reshape(len(acc[j][0]), c["k"]); pos = np.array(acc[j][1], dtype=np.int64)
                n = len(days); stake = STAKE[base_app(c["app"])]
                v = settle(c["app"], c["st"], A, I)
                o = outs[j]
                o["S"][i] = stake * np.bincount(pos, minlength=n); o["N"][i] = stake * np.bincount(pos, weights=v - 1, minlength=n)
                o["C"][i] = np.bincount(pos, minlength=n)
                if i == 0:
                    dd = np.array(days)[np.repeat(pos, c["k"])] if len(I) else np.array([], dtype=str)
                    flat = I.ravel()
                    o["ids"] = (dd, flat, A["pl"][flat], A["g"][flat])
        return outs

# =================================================================== metrics
def longest(flags):
    if not len(flags):
        return 0
    f = np.concatenate([[0], np.asarray(flags, int), [0]])
    d = np.diff(f)
    s, e = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return int((e - s).max()) if len(s) else 0

def path_stats(net):
    eq = np.cumsum(net)
    peak = np.maximum.accumulate(np.concatenate([[0], eq]))
    dd = peak[1:] - eq
    new_high = eq > peak[:-1] + 1e-9
    return float(dd.max()) if len(dd) else 0.0, longest(net < -1e-9), longest(~new_high)

def combine(parts, mask, rng, boot=True, analytic=False, full=True):
    """parts = daily matrices of the components; mask = period filter on a date array.
    ROI and interval use the daily stake / net averaged over groupings (day bootstrap); path figures are averaged per grouping."""
    sel = [mask(np.array(p["days"])) if p["days"] else np.zeros(0, bool) for p in parts]
    alld = sorted({d for p, m in zip(parts, sel) for d, x in zip(p["days"], m) if x})
    if not alld:
        return dict(slips=0, spd=0, days=0)
    at = {d: i for i, d in enumerate(alld)}
    D = max(p["S"].shape[0] for p in parts)
    S, N, Cn = np.zeros((D, len(alld))), np.zeros((D, len(alld))), np.zeros((D, len(alld)))
    spd = 0.0
    for p, m in zip(parts, sel):
        if not m.any():
            continue
        ix = [at[d] for d, x in zip(p["days"], m) if x]
        S[:, ix] += p["S"][:, m]; N[:, ix] += p["N"][:, m]; Cn[:, ix] += p["C"][:, m]
        spd += p["C"][:, m].sum(1).mean() / m.sum()
    Sm, Nm = S.mean(0), N.mean(0)
    on = Sm > 0
    if not on.any():
        return dict(slips=0, spd=0, days=0)
    s, n = Sm[on], Nm[on]; nd = len(s)
    roi = n.sum() / s.sum()
    slips = float(Cn.sum(1).mean())
    r = dict(slips=round(slips), spd=round(float(spd), 2), days=nd, board_days=len(alld), staked=round(float(s.sum())),
             profit=round(float(n.sum())), roi=round(float(roi), 4), stake_day=round(float(s.mean()), 1), groupings=D)
    if analytic and nd > 4:
        se = math.sqrt(((n - roi * s) ** 2).sum() * nd / (nd - 1)) / s.sum()
        r["lo"], r["hi"] = round(float(roi - 1.96 * se), 4), round(float(roi + 1.96 * se), 4)
    if boot and nd > 4:
        ix = rng.integers(0, nd, (2000, nd))
        bs = n[ix].sum(1) / s[ix].sum(1)
        r["lo"], r["hi"] = round(float(np.quantile(bs, .025)), 4), round(float(np.quantile(bs, .975)), 4)
    if full:
        rois, P = [], []
        for i in range(D):
            o = S[i] > 0
            if not o.any():
                continue
            dd, streak, drought = path_stats(N[i, o])
            rois.append(N[i].sum() / S[i].sum()); P.append((dd, float((N[i, o] < -1e-9).mean()), streak, drought))
        P = np.array(P)
        r.update(roi_p05=round(float(np.quantile(rois, .05)), 4), roi_p95=round(float(np.quantile(rois, .95)), 4),
                 maxdd=round(float(P[:, 0].mean())), maxdd_stakes=round(float(P[:, 0].mean() / (s.sum() / max(slips, 1e-9))), 1),
                 lose_share=round(float(P[:, 1].mean()), 3), streak=round(float(P[:, 2].mean()), 1),
                 drought=round(float(P[:, 3].mean()), 1))
        uniq = [[], [], []]
        for p, m in zip(parts, sel):
            if p["ids"] is None or not m.any():
                continue
            d, flat, pl, g = p["ids"]
            keep = mask(d) if len(d) else np.zeros(0, bool)
            for x, a in zip(uniq, (flat, pl, g)):
                x.extend(zip(d[keep].tolist(), a[keep].tolist()))
        r["legs_d"], r["players_d"], r["games_d"] = (round(len(set(x)) / nd, 1) for x in uniq)
    return r

# =================================================================== database
def db():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout = '600s'")
    return c

def load_pools_from_source():
    """ranked leg pools per app-day from the frozen rules (research_x2_forward / research_x2_apps3 code, imported unchanged)."""
    import research_x2_forward as FW
    import research_x2_final as FF
    import research_x2_apps3 as A3
    FW.B2.update({k: v for k, v in FF.LEG2.items() if k not in FW.B2})       # combos, threes made etc.: same probability formula
    base = FW.Baseline("x2_base2")
    props = list(FW.B2)
    rules = {"prizepicks": FW.R("prizepicks", "U", props, "base", 10 ** 6, "pp_standard", .542),
             "underdog": FW.R("underdog", "U", props, "base", 10 ** 6, "ud_regular", .5345),
             "betr": FW.R("betr", "U", props, "base", 10 ** 6, "main", .5425)}
    cols = FW.LEGCOLS + ", team, opp, game_id"

    class TieAware:
        """LESS side only. p_eff = P(win) + P(tie) * c, with P(tie) = P(over L-.5) - P(over L+.5) from the same baseline and
        c = break-even x M(2)/M(3) of the app (what a removed pick keeps of a winning pick, read at 3 picks)."""
        def __init__(self, c): self.c = c
        def p_over(self, legs):
            q = 1 - base.p_over(legs)                                        # P(under | no tie)
            line = legs.line.astype(float)
            w = (np.abs(line - np.round(line)) < 1e-6) & (legs["prop"] != "fantasy_points")
            if w.any():
                lo_, hi_ = legs[w].copy(), legs[w].copy()
                lo_["line"] = line[w] - .5; hi_["line"] = line[w] + .5
                pt = (base.p_over(lo_) - base.p_over(hi_)).clip(0, 1)
                q.loc[w] = (1 - pt) * q[w] + pt * self.c
            return 1 - q

    tie_c = {"prizepicks": .542 * PR.PP_POWER[2] / PR.PP_POWER[3], "underdog": .5345 * PR.UD_STD[2] / PR.UD_STD[3],
             "betr": .5425 * PR.BT_PERFECT_LESS[2] / PR.BT_PERFECT_LESS[3]}
    log("tie-aware constants", tie_c)
    out = []
    for m in pd.period_range("2024-10", "2026-12", freq="M"):
        a, b = m.start_time.date(), m.end_time.date()
        inl = ",".join("'" + p.replace("'", "") + "'" for p in props)
        f = FW.qc(f"SELECT {cols} FROM nba_research.x2_legs WHERE app IN ('prizepicks','underdog','betr') AND side='U' "
                  f"AND game_date BETWEEN '{a}' AND '{b}' AND prop IN ({inl}) AND player_id IS NOT NULL AND line_type <> 'promo'")
        if not len(f):
            continue
        f["game_date"] = f.game_date.astype(str).str[:10]
        f = f[~((f.game_date >= "2026-09-01") & (f.game_date < "2026-10-20"))]
        for app, src, half in (("prizepicks", "prizepicks", True), ("prizepicks_w", "prizepicks", False), ("underdog", "underdog", False),
                               ("underdog_h", "underdog", True), ("betr", "betr", False), ("betr_h", "betr", True),
                               ("prizepicks_t", "prizepicks", False), ("underdog_t", "underdog", False), ("betr_t", "betr", False)):
            r = rules[src]
            pool = FW.pool_of(f, r)
            if half and len(pool):
                pool = pool[(np.round(pool.line.astype(float) * 2).astype(int) % 2) == 1]      # half-point lines only
            if not len(pool):
                continue
            s = FW.select(pool.copy(), r, TieAware(tie_c[src]) if app.endswith("_t") else base)
            s = s[(s["rank"] <= 60) | (s.score > s.breakeven)]
            y = np.where(FW.truthy(s.void) | s.won.isna(), np.nan, pd.to_numeric(s.won, errors="coerce"))
            out.append(pd.DataFrame(dict(app=app, d=s.game_date.values, rank=s["rank"].values, nk=s.name_key.values, prop=s["prop"].values,
                                         line=s.line.values, side=s.side.values, mult=pd.to_numeric(s.mult, errors="coerce").values,
                                         be=s.breakeven.values, p=s.score.values, y=y, team=s.team.values, opp=s.opp.values,
                                         game=s.game_id.values)))
        base.cache.clear()
        log("pools", m, sum(len(x) for x in out))
    # Sleeper / Fliff pick'em: price-aware EV (apps3 p_r1, weekly refit on earlier dates only), both sides, one per player-day
    c = FF.conn()
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params'")
        PARAMS = {r[0]["month"]: r[0] for r in cur.fetchall()}
    PHID = PARAMS[max(PARAMS)]["phid"]
    K = A3.load(c, "2026-10-20", "2026-12-22", PHID, PARAMS, ["sleeper", "fliff"])
    K["p_r1"] = A3.recal(K, "r1")
    K = K[np.isfinite(K.p_r1)].copy()
    K["ev"] = K.p_r1 * K["mult"] - 1
    K = K.sort_values(["app", "d", "ev", "nk", "prop", "line"], ascending=[True, True, False, True, True, True], kind="stable")
    K = K.drop_duplicates(["app", "d", "nk"])
    K["rank"] = K.groupby(["app", "d"]).cumcount() + 1
    K = K[(K["rank"] <= 60) | (K.ev > 0)]
    opp = FW.qc("SELECT DISTINCT game_date::text d, app, name_key nk, opp FROM nba_research.x2_legs WHERE app IN ('sleeper','fliff') "
                "AND game_date BETWEEN '2026-10-20' AND '2026-12-22'").drop_duplicates(["d", "app", "nk"])
    K = K.merge(opp, on=["d", "app", "nk"], how="left")
    out.append(pd.DataFrame(dict(app=K.app.values, d=K.d.values, rank=K["rank"].values, nk=K.nk.values, prop=K["prop"].values,
                                 line=K.line.values, side=K.side.values, mult=K["mult"].values, be=1 / K["mult"].values, p=K.p_r1.values,
                                 y=K.won.values, team=K.team.values, opp=K.opp.values, game=K.game.values)))
    df = pd.concat(out, ignore_index=True)
    df["game"] = df.game.map(lambda v: None if pd.isna(v) else str(v).split(".")[0].lstrip("0"))     # one spelling per game id
    c.close()
    log("pools built", df.groupby("app").size().to_dict())
    return df

def apply_settle(conn, df):
    """replace leg results by the official statuses (W / L; V, T, N = removed), joined 1:1 on the leg key."""
    with conn.cursor() as cur:
        cur.execute("CREATE TEMP TABLE port_keys (app text, game_date date, name_key text, prop text, line real, side text)")
        k = df[["app", "d", "nk", "prop", "line", "side"]].copy()
        k["app"] = k.app.map(base_app)
        k = k.drop_duplicates()
        buf = io.StringIO()
        k.to_csv(buf, index=False, header=False)
        with cur.copy("COPY port_keys FROM STDIN (FORMAT csv)") as cp:
            cp.write(buf.getvalue())
        cur.execute("ANALYZE port_keys"); cur.execute("SET enable_nestloop = off")
        got = io.BytesIO()
        with cur.copy("COPY (SELECT k.app, k.game_date::text d, k.name_key nk, k.prop, k.line, k.side, s.status FROM port_keys k "
                      "JOIN nba_research.x2_settle_legs s ON s.app = k.app AND s.game_date = k.game_date AND s.name_key = k.name_key "
                      "AND s.prop = k.prop AND s.line = k.line AND s.side = k.side) TO STDOUT (FORMAT csv, HEADER true)") as cp:
            for c in cp:
                got.write(bytes(c))
        cur.execute("RESET enable_nestloop"); cur.execute("DROP TABLE port_keys")
    got.seek(0)
    S = pd.read_csv(got, dtype={"d": str, "nk": str})
    return merge_status(df, S)

def merge_status(df, S):
    key = ["app", "d", "nk", "prop", "lk", "side"]
    S = S.assign(lk=np.round(S.line.astype(float) * 100).astype(np.int64)).drop_duplicates(key)[key + ["status"]]
    x = df.assign(lk=np.round(df.line.astype(float) * 100).astype(np.int64), app_v=df.app, app=df.app.map(base_app))
    x = x.merge(S, on=key, how="left")
    assert len(x) == len(df)
    old = x.y.values.astype(float)
    new = np.where(x.status == "W", 1.0, np.where(x.status == "L", 0.0, np.nan))
    y = np.where(x.status.notna(), new, old)
    diff = x.status.notna().values & ~((y == old) | (np.isnan(y) & np.isnan(old)))
    for a in sorted(set(x.app_v)):
        m = (x.app_v == a).values
        log("settle status", a, "legs", int(m.sum()), "no status row", int(x.status[m].isna().sum()), "result changed", int(diff[m].sum()))
    x["y"] = y; x["app"] = x.app_v
    return x.drop(columns=["lk", "status", "app_v"])

POOL_COLS = ["app", "d", "rank", "nk", "prop", "line", "side", "mult", "be", "p", "y", "team", "opp", "game"]

def save_pools(conn, df):
    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {LEGS_T}")
        cur.execute(f"CREATE TABLE {LEGS_T} (app text, d date, rank int, nk text, prop text, line real, side text, mult real, be real, "
                    "p double precision, y real, team text, opp text, game text)")
        buf = io.StringIO()
        df[POOL_COLS].to_csv(buf, index=False, header=False, na_rep="")
        with cur.copy(f"COPY {LEGS_T} FROM STDIN (FORMAT csv)") as cp:
            cp.write(buf.getvalue())
        cur.execute(f"SELECT count(*), pg_total_relation_size('{LEGS_T}')/1048576.0 FROM {LEGS_T}")
        log("stored pool rows, MB", cur.fetchone())

def load_pools(conn):
    buf = io.BytesIO()
    with conn.cursor() as cur, cur.copy(f"COPY (SELECT {', '.join(POOL_COLS)} FROM {LEGS_T}) TO STDOUT (FORMAT csv, HEADER true)") as cp:
        for c in cp:
            buf.write(bytes(c))
    buf.seek(0)
    return pd.read_csv(buf, low_memory=False, dtype={"d": str, "game": str, "team": str, "opp": str, "nk": str})

class Out:
    def __init__(self, conn, step):
        self.conn, self.step, self.rows, self.i = conn, step, [], 0
        with conn.cursor() as cur:
            cur.execute(f"CREATE TABLE IF NOT EXISTS {OUT_T} (step text, section text, i int, data jsonb)")
            cur.execute(f"DELETE FROM {OUT_T} WHERE step=%s", (step,))
    def emit(self, section, **r):
        clean = {}
        for k, v in r.items():
            if isinstance(v, np.generic):
                v = v.item()
            if isinstance(v, float) and not math.isfinite(v):
                v = None
            clean[k] = v
        self.rows.append((self.step, section, self.i, json.dumps(clean))); self.i += 1
        if len(self.rows) >= 400:
            self.flush()
    def flush(self):
        if not self.rows:
            return
        with self.conn.cursor() as cur, cur.copy(f"COPY {OUT_T} (step, section, i, data) FROM STDIN") as cp:
            for r in self.rows:
                cp.write_row(r)
        self.rows = []

# =================================================================== dev: grid and choice
def ev_row(c, m):
    return dict(cfg=cname(c), app=c["app"], st=c["st"], k=c["k"], N=c["N"], u=c["u"], G=c["G"], T=c["T"], S=c["S"], m=c["m"],
                s=sname(c["app"], c["st"], c["k"]), **m)

def dev(A, out):
    sim = Sim(A, PERIODS["dev"])
    rng = np.random.default_rng(5)
    res = {}                                     # key -> (config, metrics, daily matrices)
    DD = int(os.environ.get("DEVDRAWS", "20"))

    def run(c):
        key = bkey(c) + (c["st"],)
        if key in res:
            return res[key][1]
        p = sim.daily(c, DD)
        m = combine([p], PERIODS["dev"], rng, boot=False, analytic=True, full=False)
        p = dict(app=p["app"], days=p["days"], S=p["S"].mean(0), N=p["N"].mean(0))
        sim.cache.clear()
        res[key] = (c, m, (p["days"], p["S"], p["N"]))
        return m

    apps = [a for a in ("prizepicks", "underdog", "betr") if a in A["days"]]
    for app in apps:                             # stage A: pool size x structure x leg reuse
        for N in NGRID:
            for u in (1, 2, 3):
                if N == 0 and u > 1:
                    continue
                for st, k in structs(app):
                    run(C(app, st, k, N, u=u))
            sim.slips.clear()
            log("stage A", app, N, len(res))
    def good(m):
        return m.get("lo") is not None and m.get("slips", 0) >= 150 and m.get("days", 0) >= 30
    for app in apps:                             # stage B: exposure factorial on the best two structure/pool pairs and N=20
        rank = sorted((v for v in res.values() if v[0]["app"] == app and good(v[1]) and v[0]["N"] != 0), key=lambda v: -v[1]["lo"])
        bases = []
        for c, m, _ in rank:
            b = (c["st"], c["k"], c["N"])
            if b not in bases:
                bases.append(b)
            if len(bases) == 2:
                break
        if bases:
            bases.append((bases[0][0], bases[0][1], 20))
        for st, k, N in bases:
            if time.time() - T0 > 1900:
                log("stage B time guard", app); break
            for u in (1, 2, 3):
                for G in (1, 2):
                    for T in (1, 2):
                        for S in (3, 8, 99):
                            run(C(app, st, k, N, u=u, G=G, T=T, S=S))
            sim.slips.clear()
        log("stage B", app, len(res))
    for c, m, _ in res.values():
        out.emit("grid", **ev_row(c, m))
    out.flush()

    # ---- per-app best
    best = {}
    for app in apps:
        cand = [v for v in res.values() if v[0]["app"] == app and good(v[1]) and v[1]["spd"] >= 1]
        if cand:
            c, m, _ = max(cand, key=lambda v: v[1]["lo"])
            best[app] = c
            out.emit("best_app", **ev_row(c, m))
    # ---- portfolios per slips/day target: at most one configuration per app, maximise pooled dev lower bound
    alld = sorted({d for v in res.values() for d in v[2][0]})
    at = {d: i for i, d in enumerate(alld)}
    menus = []
    for app in apps:
        bins = {}
        for c, m, fr in res.values():
            if c["app"] == app and good(m) and m["spd"] <= 44:
                bins.setdefault(int(m["spd"] // 2), []).append((m["lo"], c, m, fr))
        items = [None]
        for b in sorted(bins):
            items += sorted(bins[b], key=lambda x: -x[0])[:3]
        S = np.zeros((len(items), len(alld))); N = np.zeros_like(S); spd = np.zeros(len(items))
        for i, it in enumerate(items[1:], 1):
            days, st, nt = it[3]
            ix = [at[d] for d in days]
            S[i, ix] = st; N[i, ix] = nt; spd[i] = it[2]["spd"]
        menus.append((items, S, N, spd))
        log("menu", app, len(items))
    opt = {}
    n = len(alld)
    while len(menus) < 3:
        menus.append(([None], np.zeros((1, n)), np.zeros((1, n)), np.zeros(1)))
    (i1, S1, N1, p1), (i2, S2, N2, p2), (i3, S3, N3, p3) = menus
    S23 = (S2[:, None, :] + S3[None, :, :]).reshape(-1, n); N23 = (N2[:, None, :] + N3[None, :, :]).reshape(-1, n)
    p23 = (p2[:, None] + p3[None, :]).ravel()
    found = {T: (-9e9, None) for T in TARGETS}
    for a in range(len(i1)):
        tot = p1[a] + p23
        need = np.zeros(len(tot), bool)
        for T in TARGETS:
            need |= (tot >= .9 * T) & (tot <= 1.1 * T)
        ix = np.flatnonzero(need)
        if not len(ix):
            continue
        S = S23[ix] + S1[a]; N = N23[ix] + N1[a]
        roi = N.sum(1) / np.maximum(S.sum(1), 1e-9)
        nd = (S > 0).sum(1)
        se = np.sqrt(((N - roi[:, None] * S) ** 2).sum(1) * nd / np.maximum(nd - 1, 1)) / np.maximum(S.sum(1), 1e-9)
        lo = roi - 1.96 * se
        for T in TARGETS:
            m = np.flatnonzero((tot[ix] >= .9 * T) & (tot[ix] <= 1.1 * T))
            if len(m):
                j = m[np.argmax(lo[m])]
                if lo[j] > found[T][0]:
                    b, c_ = divmod(int(ix[j]), len(i3))
                    found[T] = (float(lo[j]), [x[1] for x in (i1[a], i2[b], i3[c_]) if x is not None])
    for T in TARGETS:
        if found[T][1]:
            opt[T] = found[T][1]
    return best, opt

def twin(comps, src, dst):
    return [dict(c, app=dst) if c["app"] == src else c for c in comps]

def plain_designs(best, opt):
    """the pre-registration: every named portfolio that validation and 2026-27 will be read for."""
    P = {}
    for app, c in best.items():
        P["best_" + app] = [c]
    if len(best) > 1:
        P["best_combined"] = list(best.values())
    for T, comps in opt.items():
        P[f"opt{T}"] = comps
    grid = [n for n in NGRID if n]
    for T in TARGETS:                             # plain ladders: no optimisation, widen N to reach the target
        for name, spec in (("ladderA", (("prizepicks", "flex", 4), ("underdog", "flex", 4), ("betr", "power", 3))),
                           ("ladderB", (("prizepicks", "power", 2), ("underdog", "power", 2), ("betr", "power", 2)))):
            comps = []
            for app, st, k in spec:
                need = T / 3 * k
                u = 1 if need <= 60 else 2
                N = next((n for n in grid if n * u >= need - 1e-9), 60)
                comps.append(C(app, st, k, N, u=u))
            P[f"{name}{T}"] = comps
    # Sleeper / Fliff have no development data: fixed a priori (apps3 primary rules S1 / F1: price-aware EV, both sides, top 10)
    P["SL_max2_top10"] = [C("sleeper", "power", 2, 10)]
    P["SL_max3_top10"] = [C("sleeper", "power", 3, 10)]
    P["FL_max2_top10"] = [C("fliff", "power", 2, 10)]
    P["FL_max3_top10"] = [C("fliff", "power", 3, 10)]
    if "opt20" in P:
        P["five_apps"] = P["opt20"] + [C("sleeper", "power", 2, 10), C("fliff", "power", 2, 10)]
    # (B) every PrizePicks configuration again with whole lines allowed; half-only cuts for Underdog / Betr
    for name, comps in list(P.items()):
        if any(c["app"] == "prizepicks" for c in comps):
            P[name + " [PP whole]"] = twin(comps, "prizepicks", "prizepicks_w")
    for name in ("best_underdog", "best_betr", "best_combined", "ladderA20", "ladderA30", "ladderB30", "opt30"):
        if name in P:
            P[name + " [UD,BE half]"] = twin(twin(P[name], "underdog", "underdog_h"), "betr", "betr_h")
    return P

def plain_struct(app):
    b = base_app(app)
    return ("flex", 4) if b in ("prizepicks", "underdog") else ("power", 3) if b == "betr" else ("power", 2)

# =================================================================== the frozen list and its mechanical twins
FROZEN = """
best_prizepicks|PP(half) Flex 5 top30 u2G1T2S3 rand
best_underdog|UD Standard 2 top5 u1G1T1S8 rand
best_betr|BE Perfect 5 top20 u2G1T2S3 rand
best_combined|PP(half) Flex 5 top30 u2G1T2S3 rand + UD Standard 2 top5 u1G1T1S8 rand + BE Perfect 5 top20 u2G1T2S3 rand
opt5|UD Standard 2 top5 u1G2T1S3 rand + BE Perfect 5 top20 u1G2T1S- rand
opt10|UD Standard 2 top5 u3G1T2S8 rand + BE Perfect 5 top20 u3G1T1S8 rand
opt15|UD Flex 4 top20 u3G1T2S8 rand + BE Perfect 5 top20 u3G1T1S- rand
opt20|UD Standard 2 top20 u2G1T1S8 rand + BE Perfect 5 top20 u3G1T1S8 rand
opt25|UD Standard 2 top20 u3G1T2S8 rand + BE Perfect 5 top20 u3G1T1S- rand
opt30|UD Standard 2 top20 u3G2T2S- rand + BE Perfect 5 top20 u3G1T1S8 rand
opt40|PP(half) Flex 6 top30 u1G1T1S- rand + UD Standard 2 top20 u3G2T2S- rand + BE Perfect 3 top20 u2G2T1S8 rand
ladderA5|PP(half) Flex 4 top8 u1G1T1S- rand + UD Flex 4 top8 u1G1T1S- rand + BE Perfect 3 top5 u1G1T1S- rand
ladderB5|PP(half) Power 2 top5 u1G1T1S- rand + UD Standard 2 top5 u1G1T1S- rand + BE Perfect 2 top5 u1G1T1S- rand
ladderA10|PP(half) Flex 4 top15 u1G1T1S- rand + UD Flex 4 top15 u1G1T1S- rand + BE Perfect 3 top10 u1G1T1S- rand
ladderB10|PP(half) Power 2 top8 u1G1T1S- rand + UD Standard 2 top8 u1G1T1S- rand + BE Perfect 2 top8 u1G1T1S- rand
ladderA15|PP(half) Flex 4 top20 u1G1T1S- rand + UD Flex 4 top20 u1G1T1S- rand + BE Perfect 3 top15 u1G1T1S- rand
ladderB15|PP(half) Power 2 top10 u1G1T1S- rand + UD Standard 2 top10 u1G1T1S- rand + BE Perfect 2 top10 u1G1T1S- rand
ladderA20|PP(half) Flex 4 top30 u1G1T1S- rand + UD Flex 4 top30 u1G1T1S- rand + BE Perfect 3 top20 u1G1T1S- rand
ladderB20|PP(half) Power 2 top15 u1G1T1S- rand + UD Standard 2 top15 u1G1T1S- rand + BE Perfect 2 top15 u1G1T1S- rand
ladderA25|PP(half) Flex 4 top40 u1G1T1S- rand + UD Flex 4 top40 u1G1T1S- rand + BE Perfect 3 top30 u1G1T1S- rand
ladderB25|PP(half) Power 2 top20 u1G1T1S- rand + UD Standard 2 top20 u1G1T1S- rand + BE Perfect 2 top20 u1G1T1S- rand
ladderA30|PP(half) Flex 4 top40 u1G1T1S- rand + UD Flex 4 top40 u1G1T1S- rand + BE Perfect 3 top30 u1G1T1S- rand
ladderB30|PP(half) Power 2 top20 u1G1T1S- rand + UD Standard 2 top20 u1G1T1S- rand + BE Perfect 2 top20 u1G1T1S- rand
ladderA40|PP(half) Flex 4 top60 u1G1T1S- rand + UD Flex 4 top60 u1G1T1S- rand + BE Perfect 3 top40 u1G1T1S- rand
ladderB40|PP(half) Power 2 top30 u1G1T1S- rand + UD Standard 2 top30 u1G1T1S- rand + BE Perfect 2 top30 u1G1T1S- rand
SL_max2_top10|SL Max 2 top10 u1G1T1S- rand
SL_max3_top10|SL Max 3 top10 u1G1T1S- rand
FL_max2_top10|FL Max 2 top10 u1G1T1S- rand
FL_max3_top10|FL Max 3 top10 u1G1T1S- rand
five_apps|UD Standard 2 top20 u2G1T1S8 rand + BE Perfect 5 top20 u3G1T1S8 rand + SL Max 2 top10 u1G1T1S- rand + FL Max 2 top10 u1G1T1S- rand
"""

def check_frozen(P):
    """the stored pre-registration must be the one written in this file."""
    want = dict(l.split("|", 1) for l in FROZEN.strip().splitlines())
    got = {n: " + ".join(cname(c) for c in comps) for n, comps in P.items() if "[" not in n}
    assert got == want, ("pre-registration differs from the committed block", {k for k in set(got) | set(want) if got.get(k) != want.get(k)})

def add_twins(P):
    """fixed rules, no choice from data: C = same configuration on prizepicks_c; tie-aware = same configuration on the *_t pools."""
    P = dict(P)
    tied = ("best_prizepicks", "best_underdog", "best_betr", "best_combined", "opt10", "opt20", "opt25", "opt30", "opt40",
            "ladderA20", "ladderA30", "ladderB30")
    for name, comps in list(P.items()):
        if "[" in name:
            continue
        if any(c["app"] == "prizepicks" for c in comps):
            P[name + " [PP C drop]"] = twin(comps, "prizepicks", "prizepicks_c")
        if name in tied:
            x = comps
            for src, dst in TIE_APPS.items():
                x = twin(x, src, dst)
            P[name + " [tie-aware whole]"] = x
    return P

# =================================================================== out of sample: one read of the frozen list
def oos(A, out, P, periods):
    rng = np.random.default_rng(7)
    sim = Sim(A, lambda d: np.ones(len(d), bool))      # build once over all days; periods are date masks
    have = {per: {app for app in A["days"] if PERIODS[per](np.array(A["days"][app][0])).sum() >= 10} for per in periods}
    base_apps = [a for a in ("prizepicks", "prizepicks_w", "prizepicks_c", "underdog", "underdog_h", "betr", "betr_h", "sleeper", "fliff")
                 if a in A["days"]]
    apps_all = base_apps + [a for a in TIE_APPS.values() if a in A["days"]]

    def rows(section, c, draws, **extra):
        p = sim.daily(c, draws)
        for per in periods:
            if c["app"] in have[per]:
                out.emit(section, period=per, **extra, **ev_row(c, combine([p], PERIODS[per], rng)))

    def budget(full, mid, low, t_mid, t_low):
        e = time.time() - T0
        return full if e < t_mid else mid if e < t_low else low

    # 1. the pre-registered portfolios, grouped by app and combined
    for name, comps in P.items():
        draws = budget(DRAWS, 60, 30, 1200, 1800)
        parts = [sim.daily(c, draws) for c in comps if c["app"] in A["days"]]
        bn = [sim.daily(c, draws, True) if base_app(c["app"]) == "betr" else sim.daily(c, draws) for c in comps if c["app"] in A["days"]]
        for per in periods:
            keep = [i for i, c in enumerate([c for c in comps if c["app"] in A["days"]]) if c["app"] in have[per]]
            if not keep:
                continue
            m = combine([parts[i] for i in keep], PERIODS[per], rng)
            out.emit("port", name=name, period=per, apps="+".join(parts[i]["app"] for i in keep), missing=len(comps) - len(keep), **m)
            if len(keep) > 1:
                for i in keep:
                    out.emit("port_app", name=name, period=per, app=parts[i]["app"], cfg=cname([c for c in comps if c["app"] in A["days"]][i]), **combine([parts[i]], PERIODS[per], rng))
            if any(base_app(parts[i]["app"]) == "betr" for i in keep):
                m2 = combine([bn[i] for i in keep], PERIODS[per], rng, full=False)
                out.emit("betr_normal", name=name, period=per, roi=m2.get("roi"), lo=m2.get("lo"), hi=m2.get("hi"), profit=m2.get("profit"))
        out.flush()
        sim.slips.clear()
        log("port", name, draws)
    # 2. every structure of every app, fixed pool top 20 (10 and 20 for Sleeper / Fliff)
    for app in apps_all:
        draws = budget(30, 20, 10, 1600, 2100) if not app.endswith("_t") else 10
        for N in ((10, 20) if app in ("sleeper", "fliff") else (20,)):
            for st, k in structs(app):
                rows("struct", C(app, st, k, N), draws)
        out.flush(); sim.cache.clear(); sim.slips.clear()
        log("structs", app, draws)
    # 3. pool widening with a fixed structure
    for app in apps_all:
        draws = budget(30, 20, 8, 1800, 2200)
        st, k = plain_struct(app)
        for N in NGRID:
            rows("nsweep", C(app, st, k, N), draws)
        out.flush(); sim.cache.clear(); sim.slips.clear()
        log("nsweep", app, draws)
    # 4. assignment methods (single groupings) against the average over groupings, same pools
    for app in base_apps:
        st, k = plain_struct(app)
        for N in (20, 40):
            for mth in ("rand", "block", "snake", "maxmin"):
                rows("method", C(app, st, k, N, m=mth), budget(30, 20, 8, 1900, 2300))
        out.flush(); sim.cache.clear(); sim.slips.clear()
        log("methods", app)
    # 5. exposure limits on the plain design, one change at a time from u1 G1 T1 S-
    variants = [dict(), dict(u=2), dict(u=3), dict(u=4), dict(G=2), dict(T=2), dict(G=2, T=2), dict(S=3), dict(S=5), dict(u=3, S=5)]
    for app in [a for a in ("prizepicks", "underdog", "betr", "prizepicks_c", "prizepicks_w", "sleeper", "fliff") if a in A["days"]]:
        st, k = plain_struct(app)
        for N in (20, 40):
            if time.time() - T0 > 2500:
                log("exposure time guard", app, N); break
            for v in variants:
                rows("expo", C(app, st, k, N, **v), budget(30, 15, 8, 2000, 2300))
        out.flush(); sim.cache.clear(); sim.slips.clear()
        log("expo", app)
    # 6. cap of slips per player across apps
    for name in ("opt25", "opt30", "ladderA30", "best_combined"):
        if name not in P or time.time() - T0 > 2600:
            continue
        comps = [c for c in P[name] if c["app"] in A["days"]]
        for pc in (1, 2, 3, 99):
            parts = sim.joint(comps, pc, budget(30, 15, 8, 2100, 2400))
            for per in periods:
                keep = [p for p in parts if p["app"] in have[per]]
                if keep:
                    out.emit("crosscap", name=name, period=per, pc=pc, **combine(keep, PERIODS[per], rng))
        out.flush()
        log("crosscap", name)

# ===================================================================
def main():
    rng = np.random.default_rng(3)
    conn = db()
    P = None
    if STEP != "dev":                                  # read and verify the frozen list before anything else
        with conn.cursor() as cur:
            cur.execute(f"SELECT data FROM {PRE_T} ORDER BY created_at DESC LIMIT 1")
            P = cur.fetchone()[0]
        check_frozen(P)
        P = add_twins(P)
    df = load_pools_from_source()                      # rebuilt in both steps: adds the tie-aware pools
    conn = db()
    df = apply_settle(conn, df)
    save_pools(conn, df)
    df = load_pools(conn)
    A = arrays(df)
    for app in sorted(A["days"]):
        log("settlement check", app, check_pay(A, app, rng), "slips equal")
    out = Out(conn, STEP)
    whole = np.abs(A["line"] - np.round(A["line"])) < 1e-6
    for app, (days, rows) in A["days"].items():
        d = np.array(days)
        for per, f in PERIODS.items():
            if STEP == "dev" and per not in ("dev", "2024-25", "2025-26 to 01-31"):
                continue
            ix = [r for r, x in zip(rows, f(d)) if x]
            if not ix:
                continue
            for N in NGRID:
                pool = np.concatenate([day_pool(A, r, N) for r in ix])
                y = A["y"][pool]; g = np.isfinite(y); w = whole[pool]
                hr = lambda m: round(float(y[m].mean()), 4) if m.any() else None
                out.emit("legs", app=app, period=per, N=N, days=len(ix), legs=len(pool), per_day=round(len(pool) / len(ix), 1),
                         hit=hr(g), void=round(float(1 - g.mean()), 4), whole_share=round(float(w.mean()), 4),
                         hit_whole=hr(g & w), hit_half=hr(g & ~w), void_whole=round(float((~g)[w].mean()), 4) if w.any() else None)
    out.flush()
    if STEP == "dev":
        best, opt = dev(A, out)
        P = plain_designs(best, opt)
        with conn.cursor() as cur:
            cur.execute(f"CREATE TABLE IF NOT EXISTS {PRE_T} (created_at timestamptz default now(), data jsonb)")
            cur.execute(f"INSERT INTO {PRE_T} (data) VALUES (%s)", (json.dumps(P),))
        sim = Sim(A, PERIODS["dev"])
        for name, comps in P.items():
            cc = [c for c in comps if c["app"] in A["days"] and sim.app_days(c["app"])[0]]
            if cc and time.time() - T0 < 2500:
                draws = 30 if time.time() - T0 < 2000 else 8
                m = combine([sim.daily(c, draws) for c in cc], PERIODS["dev"], rng)
                out.emit("port", name=name, period="dev", apps="+".join(c["app"] for c in cc), missing=len(comps) - len(cc), **m)
            out.emit("prereg", name=name, components=" + ".join(cname(c) for c in comps))
        out.flush()
        log("pre-registered", len(P), "portfolios")
    else:
        for name, comps in P.items():
            out.emit("prereg", name=name, components=" + ".join(cname(c) for c in comps))
        oos(A, out, P, ["2024-25", "2025-26 to 01-31", "val 2025-26 02..06", "2025-26 full", "2026-27"])
    out.flush()
    log("DONE")

if __name__ == "__main__":
    main()
