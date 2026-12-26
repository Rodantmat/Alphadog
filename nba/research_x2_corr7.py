#!/usr/bin/env python3
"""X2 CORR7: measured leg correlation and an expected-value slip builder. Research only, read only on every input.
Writes only nba_research.x2_corr7_out (aggregates). Imports the reference settlement / pricing modules unchanged.

Selection: calibrated p (logistic recalibration of f2.1 p_win, fitted on development only) + pair correlation by class
(same team / opponents x prop-group pair, fitted on development only) -> joint probabilities (second order Bahadur)
-> EV under each app's table incl. same-game price cuts -> greedy top K slips a day with exposure caps.
env: BOOT (2000), RREP (10), POOL (30)
"""
import itertools
import json
import math
import os
import re
import sys
import time
import unicodedata

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import research_x2_settle as ST  # noqa: E402

try:
    pd.set_option("future.infer_string", False)   # plain object strings (numpy semantics)
except Exception:
    pass

T0 = time.time()
BOOT = int(os.environ.get("BOOT", "2000"))
RREP = int(os.environ.get("RREP", "10"))
POOL = int(os.environ.get("POOL", "30"))
OUTTAB = "nba_research.x2_corr7_out"
DEV_END, S26 = "2026-01-31", "2026-07-01"
APPS = ("prizepicks", "underdog", "betr", "sleeper", "fliff")
STAKE = {"prizepicks": 5.0, "underdog": 2.0, "fliff": 10.0, "sleeper": 5.0, "betr": 2.0}
STRUCTS = ("p2", "p3", "f3", "f4")
SNAME = {"prizepicks": {"p": "power", "f": "flex"}, "underdog": {"p": "standard", "f": "flex"}, "betr": {"p": "perfect", "f": "flex"},
         "sleeper": {"p": "max", "f": "flex"}, "fliff": {"p": "max"}}
KS = (3, 5, 10, 15)
OPTS = {"fliff_same_game": True, "ud_same_team_2pick": True}
OUT = []


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def clean(v):
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float):
        return None if (v != v or math.isinf(v)) else round(v, 5)
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    return v


def emit(section, **r):
    OUT.append((section, len(OUT), json.dumps(clean(r), default=str)))


# ================================================================================================= load
def conn():
    import psycopg
    return psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)


def q(c, sql):
    with c.cursor() as cur:
        cur.execute(sql)
        cols = [d[0] for d in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)


KEY = ["d", "nk", "prop", "line", "side"]


def load(c, app):
    special = "(0,3)" if app == "prizepicks" else "(0)"
    L = q(c, f"""select game_date::text d, name_key nk, prop, round(line::numeric,2)::float8 line, side, mult::float8 mult, team, opp,
        game_id, spread::float8 spread, total::float8 total, coalesce(b2b,false) b2b, min10::float8 min10, mean10::float8 mean10,
        stat_actual::float8 stat
        from nba_research.x2_legs where app='{app}' and coalesce(side_status,1)=1 and coalesce(special,0) in {special}
        and not coalesce(prediction_market,false) and not coalesce(is_alt,false) and coalesce(playable,true)
        and coalesce(line_type,'regular') not in ('goblin','demon','alternate','promo')""")
    F = q(c, f"""select game_date::text d, name_key nk, prop, round(line::numeric,2)::float8 line, side, p_win::float8 p_win,
        p_base::float8 p_base, break_even::float8 be from nba_research.x2_final2_v where app='{app}'""")
    S = q(c, f"""select game_date::text d, name_key nk, prop, round(line::numeric,2)::float8 line, side, status
        from nba_research.x2_settle_legs where app='{app}'""")
    L = L.merge(F.drop_duplicates(KEY), on=KEY, how="inner").merge(S.drop_duplicates(KEY), on=KEY, how="inner")
    return L.drop_duplicates(KEY).reset_index(drop=True)


def nkey(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    if "," in s:
        a, b = s.split(",", 1)
        s = b + a
    return re.sub("[^a-z]", "", s)


def load_injury(c):
    I = q(c, "select d::text d, team, player_name, status_at_pick from nba_score.injury_asof_pick where status_at_pick='Questionable'")
    M = q(c, "select distinct team, tricode from nba_score.availability_training where tricode is not null")
    tm = dict(zip(M.team, M.tricode))
    return {(r.d, tm.get(r.team, r.team), nkey(r.player_name)) for r in I.itertuples()}


GROUPS = {"points": "PTS", "rebounds": "REB", "oreb": "REB", "dreb": "REB", "assists": "AST", "pra": "PRA", "pts_reb": "PR",
          "pts_ast": "PA", "reb_ast": "RA", "threes_made": "3PT", "threes_attempted": "3PT", "steals": "DEF", "blocks": "DEF",
          "stocks": "DEF", "turnovers": "TO", "fantasy_points": "FS", "fga": "FG", "fgm": "FG", "fta": "FG", "ftm": "FG"}


def grp(p):
    if ST.periods_of(p) or "quarter" in p or "first" in p:
        return "PERIOD"
    if p in GROUPS:
        return GROUPS[p]
    if "two_pointers" in p:
        return "FG"
    return "OTHER"


def prep(L, app=""):
    L = L[~L.prop.str.contains("combo", regex=False)]
    if app == "underdog":                                   # 1.0x lines only, comparable with 2024-26 (no modifiers stored there)
        L = L[L.mult.isna() | ((L.mult - 1).abs() < 0.005)]
    L = L[L.team.notna() & L.game_id.notna() & (L.team.astype(str) != "")]
    L = L[L.status.isin(["W", "L", "V", "T"]) & L.p_win.notna()].copy()
    L["game_id"] = L.game_id.astype(str)
    L["side"] = L.side.astype(str).str.upper().str[0]
    L["season"] = np.where(L.d < "2025-07-01", "2024-25", np.where(L.d < S26, "2025-26", "2026-27"))
    L["g"] = L.prop.map({p: grp(p) for p in L.prop.unique()})
    L["won"] = np.where(L.status == "W", 1.0, np.where(L.status == "L", 0.0, np.nan))
    return L.reset_index(drop=True)


def period_of(d):
    return "2024-25" if d < "2025-07-01" else ("dev25" if d <= DEV_END else ("val" if d < S26 else "2026-27"))


PERIODS = {"2024-25": ("2024-25",), "25-26dev": ("dev25",), "val": ("val",), "2025-26": ("dev25", "val"), "2026-27": ("2026-27",),
           "dev": ("2024-25", "dev25"), "all": ("2024-25", "dev25", "val", "2026-27")}


# ================================================================================================= part 1: correlation
class Acc:
    """per (dimension, label, day): n, sum r_i r_j, sum sqrt(v_i v_j), sum joint, sum q_i q_j."""

    def __init__(self):
        self.D = {}

    def add(self, dim, labels, day, ri, rj, vi, vj, wi, wj, qi, qj):
        u, inv = np.unique(labels, return_inverse=True)
        M = np.stack([np.bincount(inv, minlength=len(u)),
                      np.bincount(inv, ri * rj, len(u)), np.bincount(inv, np.sqrt(vi * vj), len(u)),
                      np.bincount(inv, wi * wj, len(u)), np.bincount(inv, qi * qj, len(u))], 1)
        for k, lab in enumerate(u):
            dd = self.D.setdefault((dim, str(lab)), {})
            dd[day] = dd.get(day, 0) + M[k]


def measure(L, A, tlo, thi):
    """pairs of UNDER legs of one app. Overs mirror: corr(O,O)=corr(U,U), corr(U,O)=-corr(U,U) on half lines."""
    U = L[(L.side == "U") & L.won.notna()].drop_duplicates(["d", "nk", "prop"]).copy()
    U["q"] = U.groupby(["season", "prop"]).won.transform("mean")
    U = U[(U.q > 0.02) & (U.q < 0.98)]
    for day, D in U.groupby("d", sort=True):
        r = (D.won - D.q).values
        v = (D.q * (1 - D.q)).values
        w, qq = D.won.values, D.q.values
        games = D.game_id.values
        for gm in np.unique(games):
            ix = np.flatnonzero(games == gm)
            if len(ix) < 2:
                continue
            a, b = np.triu_indices(len(ix), 1)
            i, j = ix[a], ix[b]
            nk, tm, g = D.nk.values, D.team.values, D.g.values
            samep = nk[i] == nk[j]
            samet = (tm[i] == tm[j]) & ~samep
            opp = tm[i] != tm[j]
            gp = np.where(g[i].astype(str) <= g[j].astype(str), g[i].astype(str) + "+" + g[j].astype(str),
                          g[j].astype(str) + "+" + g[i].astype(str))
            tot = D.total.values[i]
            tb = np.where(~np.isfinite(tot), "na", np.where(tot <= tlo, "low", np.where(tot >= thi, "high", "mid")))
            sp = D.spread.values
            spa = sp[i]
            fav = np.where(spa <= -12, "fav12", np.where(spa <= -8, "fav8", np.where(spa >= 8, "dog8", "close")))
            start = (np.nan_to_num(D.min10.values) >= 26)
            role = np.where(start[i] & start[j], "starters", np.where(start[i] | start[j], "start+bench", "bench"))
            blow = np.where(np.abs(spa) >= 8, "spread8+", "spread<8")

            def add(dim, mask, lab):
                if mask.any():
                    ii, jj = i[mask], j[mask]
                    A.add(dim, lab[mask], day, r[ii], r[jj], v[ii], v[jj], w[ii], w[jj], qq[ii], qq[jj])
            allsg = np.full(len(i), "all")
            add("sameplayer", samep, allsg)
            add("sameplayer_grp", samep, gp)
            add("sameteam", samet, allsg)
            add("sameteam_grp", samet, gp)
            add("sameteam_role", samet, role)
            add("sameteam_fav", samet, fav)
            add("sameteam_total", samet, tb)
            add("opp", opp, allsg)
            add("opp_grp", opp, gp)
            add("opp_total", opp, tb)
            add("opp_spread", opp, blow)
            add("samegame_any", ~samep, allsg)
        # cross game control, by sums (all pairs minus within-game pairs)
        gi = pd.factorize(games)[0]

        def cross(x, y=None):
            y = x if y is None else y
            return (x.sum() * y.sum() - (np.bincount(gi, x) * np.bincount(gi, y)).sum()) / 2.0
        n = cross(np.ones(len(r)))
        if n > 0:
            M = np.array([n, cross(r), cross(np.sqrt(v)), cross(w), cross(qq)])
            dd = A.D.setdefault(("crossgame", "all"), {})
            dd[day] = dd.get(day, 0) + M


def summarise(A, app, rng):
    for (dim, lab), dd in sorted(A.D.items()):
        days = sorted(dd)
        M = np.array([dd[d] for d in days])
        per = np.array([period_of(d) for d in days])
        for pname in ("2024-25", "2025-26", "2026-27", "dev", "val", "all"):
            m = np.isin(per, PERIODS[pname])
            if not m.any():
                continue
            X = M[m]
            n, rr, sv, joint, prod = X.sum(0)
            if n < 200:
                continue
            ix = rng.integers(0, len(X), (BOOT, len(X)))
            boot = X[:, 1][ix].sum(1) / np.maximum(X[:, 0][ix].sum(1), 1)
            emit("corr", app=app, dim=dim, label=lab, period=pname, n=int(n), days=len(X), joint=joint / n, product=prod / n,
                 excess=rr / n, lo=np.quantile(boot, .025), hi=np.quantile(boot, .975), phi=rr / sv if sv else None,
                 lift=1 + (rr / n) / (prod / n) if prod > 0 else None, se=boot.std())


def fit_rho(accs):
    """frozen pair correlation from development days of prizepicks+underdog+betr pooled."""
    S = {}
    for A in accs:
        for (dim, lab), dd in A.D.items():
            if dim in ("sameteam", "sameteam_grp", "opp", "opp_grp", "sameplayer"):
                for d, v in dd.items():
                    if d <= DEV_END:
                        x = S.setdefault((dim, lab), {})
                        x[d] = x.get(d, 0) + v
    rho = {}
    for k, dd in S.items():
        X = np.array(list(dd.values()))
        n, rr, sv = X[:, 0].sum(), X[:, 1].sum(), X[:, 2].sum()
        if n < 2000 or sv <= 0:
            continue
        # day-clustered se of the ratio rr/sv
        phi = rr / sv
        e = X[:, 1] - phi * X[:, 2]
        se = math.sqrt((e ** 2).sum()) / sv
        t2 = (phi / se) ** 2 if se > 0 else 0
        rho[k] = phi * t2 / (t2 + 4.0)
        emit("rho", cls=k[0], label=k[1], n=int(n), phi=phi, se=se, frozen=rho[k])
    return rho


def rho_of(rho, same_team, g1, g2):
    base = "sameteam" if same_team else "opp"
    lab = "+".join(sorted((g1, g2)))
    return rho.get((base + "_grp", lab), rho.get((base, "all"), 0.0))


# ================================================================================================= calibration
def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def calp(c, p, be):
    """calibrated leg probability: the claimed edge over break-even (logit scale) shrunk as fitted on development."""
    return 1 / (1 + np.exp(-(logit(be) + c[0] + c[1] * (logit(p) - logit(be)))))


def fit_logit(x, y, off):
    X = np.stack([np.ones_like(x), x], 1)
    b = np.array([0.0, 1.0])
    for _ in range(50):
        p = 1 / (1 + np.exp(-(off + X @ b)))
        H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-6 * np.eye(2)
        step = np.linalg.solve(H, X.T @ (y - p))
        b = b + step
        if np.abs(step).max() < 1e-8:
            break
    return b


# ================================================================================================= part 2/3: builder
def paycalc(app, struct, sides, pairs, n, cache):
    """payout for every hit pattern (mult 1 per leg). pairs codes per i<j: 0 other game, 1 same game opp, 2 same team."""
    key = (app, struct, sides, pairs)
    if key in cache:
        return cache[key]
    team, game = list(range(n)), list(range(n))
    for code, (i, j) in zip(pairs, itertools.combinations(range(n), 2)):
        if code in (1, 2):
            game[j] = game[i]
            if code == 2:
                team[j] = team[i]
    out = np.zeros(2 ** n)
    for m in range(2 ** n):
        legs = [{"status": "W" if (m >> i) & 1 else "L", "team": "T%d" % team[i], "game_id": "g%d" % game[i],
                 "side": "less" if sides[i] else "more", "line_type": "standard", "mult": 1.0, "player": "p%d" % i} for i in range(n)]
        try:
            out[m] = ST.settle_slip(app, SNAME[app][struct[0]], legs, opts=OPTS)
        except Exception:
            out[m] = np.nan
    cache[key] = out
    return out


def evaluate(app, struct, C, P, R, idx, cache):
    """EV (multiple of stake - 1) of each slip in idx (K, n) for probabilities P (pool) and signed correlation R (pool x pool)."""
    n = idx.shape[1]
    p = P[idx]
    pr = list(itertools.combinations(range(n), 2))
    pats = ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1).astype(float)          # (2^n, n)
    prob = np.ones((len(idx), 2 ** n))
    for i in range(n):
        prob *= np.where(pats[None, :, i] == 1, p[:, i:i + 1], 1 - p[:, i:i + 1])
    corr = np.ones((len(idx), 2 ** n))
    sd = np.sqrt(p * (1 - p))
    for i, j in pr:
        r = R[idx[:, i], idx[:, j]]
        if not r.any():
            continue
        zi = (pats[None, :, i] - p[:, i:i + 1]) / sd[:, i:i + 1]
        zj = (pats[None, :, j] - p[:, j:j + 1]) / sd[:, j:j + 1]
        corr += r[:, None] * zi * zj
    prob = np.clip(prob * corr, 0, None)
    prob /= prob.sum(1, keepdims=True)
    # payout table by signature
    code = C["code"]
    sig = np.zeros(len(idx), dtype=np.int64)
    for i, j in pr:
        sig = sig * 3 + code[idx[:, i], idx[:, j]]
    for i in range(n):
        sig = sig * 2 + C["under"][idx[:, i]]
    u, first, inv = np.unique(sig, return_index=True, return_inverse=True)
    T = np.zeros((len(u), 2 ** n))
    for k, f in enumerate(first):
        row = idx[f]
        T[k] = paycalc(app, struct, tuple(int(C["under"][x]) for x in row), tuple(int(code[row[i], row[j]]) for i, j in pr), n, cache)
    pay = T[inv]
    if app == "sleeper" and struct[0] == "f":
        pay = np.zeros((len(idx), 2 ** n))
        for k, row in enumerate(idx):
            for m in range(2 ** n):
                pay[k, m] = settle(app, struct, C, row, ["W" if (m >> i) & 1 else "L" for i in range(n)])
    else:
        mult = C["mult"][idx]
        mf = np.ones((len(idx), 2 ** n))
        for i in range(n):
            mf *= np.where(pats[None, :, i] == 1, mult[:, i:i + 1], 1.0)
        pay = pay * mf
    return np.nansum(prob * pay, 1) - 1


def settle(app, struct, C, row, statuses=None, mode="conservative"):
    legs = [{"status": statuses[k] if statuses else C["status"][i], "team": C["team"][i], "game_id": C["game"][i],
             "side": "less" if C["under"][i] else "more", "line_type": "standard", "mult": float(C["mult"][i]), "player": C["nk"][i]}
            for k, i in enumerate(row)]
    return ST.settle_slip(app, SNAME[app][struct[0]], legs, mode=mode, opts=OPTS)


def context(D):
    C = {"nk": D.nk.values, "team": D.team.values, "game": D.game_id.values, "status": D.status.values, "g": D.g.values,
         "under": (D.side.values == "U").astype(np.int64), "mult": D["m"].values.astype(float), "prop": D.prop.values,
         "line": D.line.values}
    same_g = D.game_id.values[:, None] == D.game_id.values[None, :]
    same_t = D.team.values[:, None] == D.team.values[None, :]
    C["code"] = np.where(same_t, 2, np.where(same_g, 1, 0))
    C["pid"] = pd.factorize(D.nk)[0]
    C["tid"] = pd.factorize(D.team)[0]
    C["gid"] = pd.factorize(D.game_id)[0]
    return C


def signed_rho(C, rho):
    m = len(C["nk"])
    R = np.zeros((m, m))
    for i in range(m):
        for j in range(i + 1, m):
            if C["code"][i, j] and C["pid"][i] != C["pid"][j]:
                v = rho_of(rho, C["code"][i, j] == 2, C["g"][i], C["g"][j])
                v *= (1 if C["under"][i] else -1) * (1 if C["under"][j] else -1)
                R[i, j] = R[j, i] = v
    return R


def valid_combos(C, n):
    m = len(C["nk"])
    if m < n:
        return np.zeros((0, n), dtype=int)
    idx = np.array(list(itertools.combinations(range(m), n)), dtype=int)
    ok = np.ones(len(idx), bool)
    for i, j in itertools.combinations(range(n), 2):
        ok &= C["pid"][idx[:, i]] != C["pid"][idx[:, j]]
    t = C["tid"][idx]
    ok &= (t != t[:, :1]).any(1)                       # every app: at least two teams
    return idx[ok]


def greedy(C, idx, order, K):
    legc, plc, gmc, out = {}, {}, {}, []
    gcap = max(1, math.ceil(0.4 * K))
    for s in order:
        row = idx[s]
        if any(legc.get(i, 0) >= 2 or plc.get(C["pid"][i], 0) >= 2 for i in row):
            continue
        gs = {C["gid"][i] for i in row}
        if any(gmc.get(g, 0) >= gcap for g in gs):
            continue
        out.append(row)
        for i in row:
            legc[i] = legc.get(i, 0) + 1
            plc[C["pid"][i]] = plc.get(C["pid"][i], 0) + 1
        for g in gs:
            gmc[g] = gmc.get(g, 0) + 1
        if len(out) >= K:
            break
    return out


class Book:
    """per (app, struct, K, builder, day): slips, returned (conservative), returned (central), winning slips."""

    def __init__(self):
        self.B = {}

    def add(self, app, struct, K, b, day, C, rows, weight=1.0, central=True):
        x = self.B.setdefault((app, struct, K, b), {}).setdefault(day, np.zeros(4))
        for row in rows:
            pay = settle(app, struct, C, row)
            payc = settle(app, struct, C, row, mode="central") if central else pay
            x += weight * np.array([1.0, pay, payc, float(pay > 1.0 + 1e-9)])


def build(app, L, rho, cal, calb, book, cache, spot, rng, sel):
    L = L.copy()
    L["pc"] = calp(cal, L.p_win.values, L.be.values)
    L["pb"] = calp(calb, L.p_base.values, L.be.values)
    mult = L.mult.where(L.mult > 0, 1.0).fillna(1.0)
    L["m"] = mult if app in ("underdog", "sleeper", "fliff") else 1.0
    L["v"] = L.pc / L.be
    L["vb"] = np.where(L.p_base.notna(), L.pb / L.be, -1)
    L["score"] = L.p_win / L.be
    if app == "prizepicks":                                   # live slips: half-point lines only
        L = L[np.abs(L.line - np.round(L.line)) > 0.01]
    structs = [s for s in STRUCTS if not (app == "fliff" and s[0] == "f")]
    for day, D in L.groupby("d", sort=True):
        D = D.reset_index(drop=True)
        if D.nk.nunique() < 4:
            continue
        for mode, col, pcol in (("main", "v", "pc"), ("base", "vb", "pb")):
            P_ = D[D[col] > 0].sort_values([col, "nk", "prop", "side"], ascending=[False, True, True, True])
            P_ = P_[P_.groupby("nk").cumcount() < 2].head(POOL).reset_index(drop=True)
            if P_.nk.nunique() < 4:
                continue
            C = context(P_)
            P = P_[pcol].values
            R = signed_rho(C, rho)
            R0 = np.zeros_like(R)
            for s in structs:
                n = int(s[1])
                if app == "sleeper" and s[0] == "f":                        # share model is not vectorised: smaller pool
                    idx = valid_combos(context(P_.head(14)), n)
                else:
                    idx = valid_combos(C, n)
                if not len(idx):
                    continue
                evc = evaluate(app, s, C, P, R, idx, cache)
                orderc = np.argsort(-evc, kind="stable")
                posc = orderc[evc[orderc] > 0]
                if mode == "base":
                    for K in KS:
                        book.add(app, s, K, "EVbase", day, C, greedy(C, idx, posc, K))
                    continue
                evi = evc if not R.any() else evaluate(app, s, C, P, R0, idx, cache)
                orderi = np.argsort(-evi, kind="stable")
                posi = orderi[evi[orderi] > 0]
                pr = list(itertools.combinations(range(n), 2))
                RR = np.stack([R[idx[:, i], idx[:, j]] for i, j in pr], 1)
                corr_o = posc[(RR[posc] > 0.01).any(1) & (RR[posc] >= -1e-9).all(1)]
                anti_o = posc[(RR[posc] < -0.01).any(1) & (RR[posc] <= 1e-9).all(1)]
                nosg = np.stack([C["code"][idx[:, i], idx[:, j]] for i, j in pr], 1).max(1) == 0
                nosg_o = posi[nosg[posi]]
                for K in KS:
                    for name, o in (("EVcorr", posc), ("EVindep", posi), ("CORRonly", corr_o), ("ANTIonly", anti_o), ("NOSGonly", nosg_o)):
                        rows = greedy(C, idx, o, K)
                        book.add(app, s, K, name, day, C, rows)
                        if name == "EVcorr" and K == 5:
                            sel.setdefault((app, s), []).extend(
                                [(int(any(C["code"][x[i], x[j]] == 2 for i, j in pr)), int(any(C["code"][x[i], x[j]] == 1 for i, j in pr)))
                                 for x in rows])
                            if rows and rng.random() < 0.01 and len(spot) < 60:
                                x = rows[0]
                                spot.append(dict(app=app, struct=s, day=day, pay=settle(app, s, C, x),
                                                 legs=[dict(nk=C["nk"][i], prop=C["prop"][i], line=float(C["line"][i]),
                                                            side="U" if C["under"][i] else "O", status=C["status"][i],
                                                            mult=float(C["mult"][i]), p=float(P[i])) for i in x]))
                    for rep in range(RREP):
                        o = rng.permutation(len(idx))
                        book.add(app, s, K, "RANDOM_POOL", day, C, greedy(C, idx, o, K), 1.0 / RREP, central=False)
        # current construction: top-10 legs by score, one per player, random grouping, each leg once
        T = D.sort_values(["score", "nk", "prop", "side"], ascending=[False, True, True, True]).drop_duplicates("nk").head(10)
        T = T.reset_index(drop=True)
        W = D.reset_index(drop=True)
        for name, X in (("TOP10", T), ("RANDOM_LEGS", None)):
            for rep in range(RREP):
                if name == "RANDOM_LEGS":
                    X = W.iloc[rng.permutation(len(W))].drop_duplicates("nk").head(10).reset_index(drop=True)
                if len(X) < 2:
                    continue
                C = context(X)
                for s in structs:
                    n = int(s[1])
                    o = list(rng.permutation(len(X)))
                    rows = []
                    while len(o) >= n:
                        row = o[:n]
                        if len({C["tid"][i] for i in row}) < 2:
                            alt = [k for k in o[n:] if C["tid"][k] != C["tid"][row[0]]]
                            if not alt:
                                break
                            row = row[:-1] + [alt[0]]
                        rows.append(np.array(row))
                        o = [k for k in o if k not in row]
                    book.add(app, s, 0, name, day, C, rows, 1.0 / RREP, central=False)


# ================================================================================================= metrics
def run_len(flags):
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def metrics(days, M, stake, rng):
    """days sorted; M (n,4): slips, returned, returned central, winners. money in stake units x stake."""
    keep = M[:, 0] > 0
    M = M[keep]
    if not len(M):
        return None
    n = M[:, 0]
    prof = M[:, 1] - n
    ix = rng.integers(0, len(M), (BOOT, len(M)))
    boot = prof[ix].sum(1) / n[ix].sum(1)
    cum = np.cumsum(prof) * stake
    dd = float(np.max(np.maximum.accumulate(np.maximum(cum, 0)) - cum))
    return dict(slips=float(n.sum()), days=int(len(M)), spd=float(n.mean()), roi=float(prof.sum() / n.sum()),
                lo=float(np.quantile(boot, .025)), hi=float(np.quantile(boot, .975)), roi_central=float((M[:, 2] - n).sum() / n.sum()),
                profit=float(prof.sum() * stake), maxdd=dd, losing_run=run_len(prof < -1e-9), drought=run_len(M[:, 3] < 1e-9),
                losing_days=float((prof < -1e-9).mean()))


def report(book, rng):
    for (app, s, K, b), dd in sorted(book.B.items()):
        days = sorted(dd)
        M = np.array([dd[d] for d in days])
        per = np.array([period_of(d) for d in days])
        for pname, members in PERIODS.items():
            m = np.isin(per, members)
            if not m.any():
                continue
            r = metrics(days, M[m], STAKE[app], rng)
            if r:
                emit("bt", app=app, struct=s, K=K, builder=b, period=pname, app_days=int(m.sum()), **r)


def paired(book, rng):
    """EVcorr minus EVindep (and minus TOP10) ROI with a paired day bootstrap."""
    for (app, s, K, b), dd in sorted(book.B.items()):
        if b != "EVcorr":
            continue
        for other, ko in (("EVindep", K), ("TOP10", 0), ("RANDOM_POOL", K), ("NOSGonly", K)):
            oo = book.B.get((app, s, ko, other))
            if not oo:
                continue
            days = sorted(set(dd) | set(oo))
            A = np.array([dd.get(d, np.zeros(4)) for d in days])
            B = np.array([oo.get(d, np.zeros(4)) for d in days])
            per = np.array([period_of(d) for d in days])
            for pname in ("dev", "val", "2026-27", "all"):
                m = np.isin(per, PERIODS[pname])
                X, Y = A[m], B[m]
                if not m.any() or X[:, 0].sum() == 0 or Y[:, 0].sum() == 0:
                    continue
                ix = rng.integers(0, len(X), (BOOT, len(X)))

                def roi(Z):
                    return (Z[:, 1] - Z[:, 0])[ix].sum(1) / np.maximum(Z[:, 0][ix].sum(1), 1e-9)
                d = roi(X) - roi(Y)
                point = (X[:, 1] - X[:, 0]).sum() / X[:, 0].sum() - (Y[:, 1] - Y[:, 0]).sum() / Y[:, 0].sum()
                emit("paired", app=app, struct=s, K=K, vs=other, period=pname, diff=point, lo=np.quantile(d, .025), hi=np.quantile(d, .975))


def combined(book, rng):
    """all apps together, stakes per app; and a dev-chosen structure per app."""
    def port(name, choice):
        tot = {}
        for app, (s, K, b) in choice.items():
            dd = book.B.get((app, s, K, b))
            if not dd:
                continue
            for d, x in dd.items():
                if x[0] <= 0:
                    continue
                st = STAKE[app]
                tot[d] = tot.get(d, np.zeros(4)) + np.array([x[0] * st, x[1] * st, x[2] * st, x[3]])
        days = sorted(tot)
        if not days:
            return
        M = np.array([tot[d] for d in days])
        per = np.array([period_of(d) for d in days])
        cnt = {d: 0.0 for d in days}
        for app, (s, K, b) in choice.items():
            for d, x in book.B.get((app, s, K, b), {}).items():
                if d in cnt:
                    cnt[d] += x[0]
        nsl = np.array([cnt[d] for d in days])
        for pname, members in PERIODS.items():
            m = np.isin(per, members)
            if not m.any():
                continue
            r = metrics(days, M[m], 1.0, rng)
            r["staked_per_day"] = r.pop("spd")
            r["slips_per_day"] = float(nsl[m].mean())
            r.pop("slips")
            emit("combined", name=name, period=pname, choice={a: list(v) for a, v in choice.items()}, **r)
    for s in STRUCTS:
        for b, K in (("EVcorr", 3), ("EVcorr", 5), ("EVcorr", 10), ("EVindep", 5), ("TOP10", 0)):
            port(f"{s} {b} K{K}", {a: (s, K, b) for a in APPS if not (a == "fliff" and s[0] == "f")})
    for b in ("EVcorr", "EVindep", "TOP10"):
        choice, pooled = {}, {}
        for app in APPS:
            best = None
            for (a, s, K, bb), dd in book.B.items():
                if a != app or bb != b:
                    continue
                X = np.array([v for d, v in dd.items() if d <= DEV_END])
                if len(X) < 60 or X[:, 0].sum() < 100:
                    continue
                roi = (X[:, 1] - X[:, 0]).sum() / X[:, 0].sum()
                p = pooled.setdefault((s, K), np.zeros(2))
                p += [X[:, 1].sum() - X[:, 0].sum(), X[:, 0].sum()]
                if best is None or roi > best[0]:
                    best = (roi, s, K)
            if best:
                choice[app] = (best[1], best[2], b)
        if pooled:
            s, K = max(pooled, key=lambda k: pooled[k][0] / pooled[k][1])
            for app in APPS:
                if app not in choice:
                    ss = s if not (app == "fliff" and s[0] == "f") else "p2"
                    choice[app] = (ss, K, b)
            port(f"devbest {b}", choice)


# ================================================================================================= part 4: named stacks
def stacks(app, L, cal, inj, tlo, thi, res):
    L = L.copy()
    L["pc"] = calp(cal, L.p_win.values, L.be.values)
    L["v"] = L.pc / L.be
    mult = L.mult.where(L.mult > 0, 1.0).fillna(1.0)
    L["m"] = mult if app in ("underdog", "sleeper", "fliff") else 1.0
    if app == "prizepicks":
        L = L[np.abs(L.line - np.round(L.line)) > 0.01]

    def best(X):
        return X.sort_values(["v", "nk", "prop"], ascending=[False, True, True])

    def rec(name, day, legs):
        """legs: DataFrame rows, first two are the stack pair, a third (other game) is the filler."""
        pair = legs.iloc[:2]
        r = res.setdefault((app, name), {}).setdefault(day, np.zeros(13))
        if pair.won.notna().all():
            r[0] += 1
            r[1] += pair.won.prod()
            r[2] += pair.pc.prod()
        for off, struct, n in ((3, "p2", 2), (5, "p3", 3), (7, "f3", 3)):
            if len(legs) < n or (app == "fliff" and struct[0] == "f"):
                continue
            C = context(legs.iloc[:n].reset_index(drop=True))
            if len(set(C["tid"])) < 2 or len(set(C["pid"])) < n:
                continue
            row = np.arange(n)
            r[off] += 1
            r[off + 1] += settle(app, struct, C, row) - 1
            r[9 + (off - 3) // 2] += settle(app, struct, C, row, mode="central") - 1

    for day, D in L.groupby("d", sort=True):
        D = D.reset_index(drop=True)
        top = best(D)

        def filler(used_game, used_nk, side="U"):
            f = top[(~top.game_id.isin(used_game)) & (~top.nk.isin(used_nk)) & (top.side == side)]
            return f.head(1)
        U = D[(D.side == "U")]
        starters = U[U.min10.fillna(0) >= 26]
        for thr in (8, 10, 12):
            for (gm, tm), T in starters[starters.spread <= -thr].groupby(["game_id", "team"]):
                two = best(T).drop_duplicates("nk").head(2)
                if len(two) < 2:
                    continue
                rec(f"a_favstarters_{thr}", day, pd.concat([two, filler([gm], set(two.nk))]))
                # control: the first starter with the best starter Under of another game
                other = best(starters[(starters.game_id != gm)]).head(1)
                if len(other):
                    one = two.iloc[:1]
                    rec(f"a_control_{thr}", day, pd.concat([one, other, filler([gm, other.game_id.iloc[0]], set(one.nk) | set(other.nk))]))
        for gm, G in D.groupby("game_id"):
            tot = G.total.iloc[0]
            if not np.isfinite(tot):
                continue
            for name, cond, side in (("b_lowtotal_bothUnder", tot <= tlo, "U"), ("b_hightotal_bothOver", tot >= thi, "O"),
                                     ("b_control_midtotal_bothUnder", tlo < tot < thi, "U"), ("b_control_midtotal_bothOver", tlo < tot < thi, "O")):
                if not cond:
                    continue
                X = best(G[G.side == side]).drop_duplicates("team").head(2)
                if len(X) == 2:
                    rec(name, day, pd.concat([X, filler([gm], set(X.nk), side)]))
        for (gm, tm), T in D.groupby(["game_id", "team"]):
            pts = T[(T.prop == "points") & T.mean10.notna()]
            if not len(pts):
                continue
            star = pts.sort_values(["mean10", "nk"], ascending=[False, True]).nk.iloc[0]
            su = best(T[(T.nk == star) & (T.side == "U")]).head(1)
            ov = best(T[(T.nk != star) & (T.side == "O") & (T.min10.fillna(0) >= 15)]).head(1)
            if not len(su) or not len(ov):
                continue
            legs = pd.concat([su, ov, filler([gm], set(su.nk) | set(ov.nk))])
            isq = (day, tm, nkey(star)) in inj
            b2 = bool(su.b2b.iloc[0])
            if isq:
                rec("c_star_questionable", day, legs)
            if b2:
                rec("c_star_b2b", day, legs)
            if not isq and not b2:
                rec("c_control_star_normal", day, legs)


def report_stacks(res, rng):
    for (app, name), dd in sorted(res.items()):
        days = sorted(dd)
        M = np.array([dd[d] for d in days])
        per = np.array([period_of(d) for d in days])
        for pname in ("2024-25", "2025-26", "val", "2026-27", "all"):
            m = np.isin(per, PERIODS[pname])
            if not m.any():
                continue
            X = M[m]
            s = X.sum(0)
            ix = rng.integers(0, len(X), (BOOT, len(X)))
            r = dict(app=app, stack=name, period=pname, pairs=int(s[0]), joint=s[1] / s[0] if s[0] else None,
                     indep=s[2] / s[0] if s[0] else None)
            for off, lab, cj in ((3, "p2", 9), (5, "p3", 10), (7, "f3", 11)):
                if s[off]:
                    boot = X[:, off + 1][ix].sum(1) / np.maximum(X[:, off][ix].sum(1), 1)
                    r.update({f"{lab}_n": int(s[off]), f"{lab}_roi": s[off + 1] / s[off], f"{lab}_lo": np.quantile(boot, .025),
                              f"{lab}_hi": np.quantile(boot, .975), f"{lab}_central": s[cj] / s[off]})
            emit("stack", **r)


# ================================================================================================= main
def save(c):
    with c.cursor() as cur:
        cur.execute(f"create table if not exists {OUTTAB} (section text, i int, j jsonb)")
        cur.execute(f"truncate {OUTTAB}")
        with cur.copy(f"copy {OUTTAB} (section,i,j) from stdin") as cp:
            for row in OUT:
                cp.write_row(row)
    log(f"saved {len(OUT)} rows")


def run(data, inj, saver):
    rng = np.random.default_rng(7)
    ref = data.get("prizepicks", next(iter(data.values())))
    tots = ref[ref.d <= DEV_END].drop_duplicates("game_id").total.dropna()
    tlo, thi = (float(tots.quantile(.25)), float(tots.quantile(.75))) if len(tots) else (222.0, 236.0)
    emit("meta", total_low=tlo, total_high=thi, boot=BOOT, rrep=RREP, pool=POOL)
    accs = {}
    for app, L in data.items():
        A = Acc()
        measure(L, A, tlo, thi)
        accs[app] = A
        summarise(A, app, rng)
        # spread sign check: share of games where the team with spread<=-8 has the higher summed points
        X = L[(L.prop == "points") & (L.side == "U") & L.stat.notna()].drop_duplicates(["d", "nk"])
        g = X.groupby(["d", "game_id", "team"]).agg(s=("stat", "sum"), sp=("spread", "first")).reset_index()
        m = g.merge(g, on=["d", "game_id"], suffixes=("", "_o"))
        m = m[(m.team != m.team_o) & (m.sp <= -8)]
        emit("meta", app=app, legs=len(L), spread_check_fav_more_points=float((m.s > m.s_o).mean()) if len(m) else None, spread_games=len(m))
        log(f"corr {app} {len(L)}")
    rho = fit_rho([accs[a] for a in ("prizepicks", "underdog", "betr") if a in accs])
    # calibration on development legs near or above break-even
    cal, calb, pool_ = {}, {}, {"p_win": [], "p_base": []}
    for app, L in data.items():
        dv = L[(L.d <= DEV_END) & L.won.notna() & (L.p_win >= L.be - 0.04)]
        for col, store in (("p_win", cal), ("p_base", calb)):
            x = dv[dv[col].notna()]
            tr = (logit(x[col].values) - logit(x.be.values), x.won.values, logit(x.be.values))
            pool_[col].append(tr)
            if len(x) >= 2000:
                store[app] = fit_logit(*tr)
    for col, store in (("p_win", cal), ("p_base", calb)):
        X = np.concatenate([p[0] for p in pool_[col]])
        Y = np.concatenate([p[1] for p in pool_[col]])
        O = np.concatenate([p[2] for p in pool_[col]])
        pooled = fit_logit(X, Y, O) if len(X) > 500 else np.array([0.0, 1.0])
        for app in data:
            own = app in store
            store.setdefault(app, pooled)
            emit("cal", app=app, col=col, a=store[app][0], b=store[app][1], own_development=own)
    # calibration check out of development
    for app, L in data.items():
        for pname in ("dev", "val", "2026-27"):
            x = L[L.d.map(period_of).isin(PERIODS[pname]) & L.won.notna() & (L.p_win >= L.be)]
            if len(x):
                emit("calcheck", app=app, period=pname, n=len(x), hit=x.won.mean(), p_raw=x.p_win.mean(),
                     p_cal=float(calp(cal[app], x.p_win.values, x.be.values).mean()), be=x.be.mean())
    book, cache, spot, sel, res = Book(), {}, [], {}, {}
    for app, L in data.items():
        build(app, L, rho, cal[app], calb[app], book, cache, spot, rng, sel)
        log(f"built {app}")
        try:
            stacks(app, L, cal[app], inj, tlo, thi, res)
            log(f"stacks {app}")
        except Exception as e:  # keep the rest
            emit("error", where="stacks " + app, msg=repr(e))
            log(repr(e))
    report(book, rng)
    log("report")
    for name, fn in (("paired", paired), ("combined", combined)):
        try:
            fn(book, rng)
        except Exception as e:
            emit("error", where=name, msg=repr(e))
            log(repr(e))
    report_stacks(res, rng)
    for (app, s), v in sorted(sel.items()):
        v = np.array(v).reshape(-1, 2)
        if len(v):
            emit("selected_mix", app=app, struct=s, slips=len(v), with_teammates=v[:, 0].mean(), with_opponents=v[:, 1].mean())
    for x in spot:
        emit("spot", **x)
    saver()


def main():
    c = conn()
    data = {}
    for app in APPS:
        L = load(c, app)
        data[app] = prep(L, app)
        log(f"load {app} {len(L)} -> {len(data[app])}")
    inj = load_injury(c)
    log(f"questionable rows {len(inj)}")

    def saver():
        with conn() as c2:
            save(c2)
    run(data, inj, saver)


# ================================================================================================= v2 overrides
# 1) discounted / promo lines stored as 'regular' are removed (owner rule: do not count on them); no outcome is used.
#    One player-prop-date with regular lines 1.5+ apart: keep lines within 1.0 of the consensus line
#    (most books quoting, then closest to the 20-game mean).  2) probabilities clipped  3) diverged calibration = none.
_load0, _calp0, _fit0 = load, calp, fit_logit


def load(c, app):
    special = "(0,3)" if app == "prizepicks" else "(0)"
    A = q(c, f"""select game_date::text d, name_key nk, prop, round(line::numeric,2)::float8 line, max(n_books)::float8 nb,
        max(mean20)::float8 m20 from nba_research.x2_legs where app='{app}' and coalesce(side_status,1)=1
        and coalesce(special,0) in {special} and not coalesce(prediction_market,false) and not coalesce(is_alt,false)
        and coalesce(playable,true) and coalesce(line_type,'regular') not in ('goblin','demon','alternate','promo')
        group by 1,2,3,4""")
    k = ["d", "nk", "prop"]
    g = A.groupby(k).line
    W = A[(g.transform("max") - g.transform("min")) >= 1.5].copy()
    W["nb"] = W.nb.fillna(0)
    W["dist"] = (W.line - W.m20).abs().fillna(1e9)
    C = W.sort_values(k + ["nb", "dist", "line"], ascending=[True, True, True, False, True, False]).drop_duplicates(k)
    W = W.merge(C[k + ["line"]].rename(columns={"line": "cons"}), on=k)
    W = W[(W.line - W.cons).abs() > 1.0]
    bad = set(zip(W.d, W.nk, W.prop, W.line))
    L = _load0(c, app)
    off = np.array([t in bad for t in zip(L.d, L.nk, L.prop, L.line)], dtype=bool)
    log(f"discounted {app}: {int(off.sum())} of {len(L)} legs removed")
    emit("meta", app=app, discounted_removed=int(off.sum()), legs_before=len(L),
         removed_hit=float((L[off].status == "W").mean()) if off.sum() else None)
    return L[~off].reset_index(drop=True)


def calp(c, p, be):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.clip(_calp0(c, p, be), 1e-4, 1 - 1e-4)


def fit_logit(x, y, off):
    b = _fit0(x, y, off)
    if not np.isfinite(b).all() or abs(b[0]) > 3 or abs(b[1]) > 5:
        return np.array([0.0, 0.0])
    return b


# ================================================================================================= v3 overrides
# 4) line < 0 (double_double stored as -1): p_win is invalid there -> excluded.  5) PrizePicks regular line that the market
#    itself priced at >= .62 on a side (single discounted line with no twin) -> excluded (no outcome is used).
# 6) all structures: 4-6 Power and 5-6 Flex added (candidate pool 14 for 5-6 legs, Sleeper Flex 10).
_load2, _combos0, _settle0, _report0, _combined0 = load, valid_combos, settle, report, combined
STRUCTS = ("p2", "p3", "f3", "f4", "p4", "p5", "p6", "f5", "f6")
_FAIL, _SUP = {}, {}


def load(c, app):
    L = _load2(c, app)
    bad = (L.line < 0).values
    if app == "prizepicks":
        A = q(c, """select distinct game_date::text d, name_key nk, prop, round(line::numeric,2)::float8 line
            from nba_research.x2_legs where app='prizepicks' and p_mkt >= 0.62 and not coalesce(is_alt,false)
            and coalesce(line_type,'regular') not in ('goblin','demon','alternate','promo')""")
        keys = set(zip(A.d, A.nk, A.prop, A.line))
        bad = bad | np.array([t in keys for t in zip(L.d, L.nk, L.prop, L.line)], dtype=bool)
    log(f"v3 removed {app}: {int(bad.sum())}")
    emit("meta", app=app, v3_removed=int(bad.sum()),
         removed_hit=float((L[bad].status == "W").mean()) if bad.sum() else None)
    return L[~bad].reset_index(drop=True)


def valid_combos(C, n):
    if n >= 5:
        m = 14 if len(C["nk"]) > 14 else 10
        C = {k: v[:m] for k, v in C.items()}
    return _combos0(C, n)


def supported(app, struct):
    if (app, struct) not in _SUP:
        legs = [{"status": "W", "team": "T%d" % i, "game_id": "g%d" % i, "side": "more", "line_type": "standard",
                 "mult": 1.8, "player": "p%d" % i} for i in range(int(struct[1]))]
        try:
            ST.settle_slip(app, SNAME[app][struct[0]], legs, opts=OPTS)
            _SUP[(app, struct)] = True
        except Exception:
            _SUP[(app, struct)] = False
    return _SUP[(app, struct)]


def settle(app, struct, C, row, statuses=None, mode="conservative"):
    try:
        return _settle0(app, struct, C, row, statuses, mode)
    except Exception:
        _FAIL[(app, struct)] = _FAIL.get((app, struct), 0) + 1
        return 1.0


def report(book, rng):
    for k in list(book.B):
        if not supported(k[0], k[1]):
            del book.B[k]
    for a in APPS:
        for s in STRUCTS:
            emit("meta", app=a, struct=s, supported=supported(a, s), settle_refused=_FAIL.get((a, s), 0))
    _report0(book, rng)


def combined(book, rng):
    old, new = Book(), Book()
    old.B = {k: v for k, v in book.B.items() if k[1] in ("p2", "p3", "f3", "f4")}
    new.B = {k: v for k, v in book.B.items() if k not in old.B}
    _combined0(old, rng)
    i = len(OUT)
    _combined0(new, rng)
    for j in range(i, len(OUT)):
        OUT[j] = (OUT[j][0], OUT[j][1], OUT[j][2].replace('"devbest ', '"ext devbest '))


if __name__ == "__main__":
    main()
