#!/usr/bin/env python3
"""X2 THINLINE: does the thin/period projection (x2_thin_proj) rank posted lines better than x2_baseline_v2? Research only.
STAGE=dev   development windows only (no validation/test outcome is read) + coverage counts for every date.
STAGE=test  validation / test windows + the selections pre-registered in nba/research/X2_THINLINE_R1.md (json block).
Writes ONLY nba_research.x2_thinline_out."""
import os, re, sys, json, time
import numpy as np, pandas as pd
from scipy.stats import nbinom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research_x2_pricing as PR

T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)

STAGE = os.environ.get("STAGE", "dev")
DOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "research", "X2_THINLINE_R1.md")

# app prop -> projection prop name (same names in x2_thin_props and x2_baseline_v2_props)
PMAP = {"points_h1": "pts_h1", "points_q1": "pts_q1", "rebounds_q1": "reb_q1", "rebounds_h1": "reb_h1", "assists_q1": "ast_q1",
        "assists_h1": "ast_h1", "threes_made_q1": "fg3m_q1", "threes_made_h1": "fg3m_h1", "threes_made": "fg3m",
        "threes_attempted": "fg3a", "two_pointers_made": "fg2m", "oreb": "oreb", "steals": "stl", "blocks": "blk"}
PER_AD = ["points_h1", "rebounds_q1", "rebounds_h1", "assists_q1", "assists_h1", "threes_made_q1", "threes_made_h1"]
GROUPS = {
    "points_h1": ["points_h1"], "points_q1(not adopted)": ["points_q1"],
    "period_reb": ["rebounds_q1", "rebounds_h1"], "period_ast": ["assists_q1", "assists_h1"],
    "period_3pm": ["threes_made_q1", "threes_made_h1"], "period_adopted": PER_AD,
    "threes_made": ["threes_made"], "threes_attempted": ["threes_attempted"], "two_pointers_made": ["two_pointers_made"],
    "shooting_fg": ["threes_made", "threes_attempted", "two_pointers_made"], "improved_all": PER_AD + ["threes_made", "threes_attempted", "two_pointers_made"],
    "steals": ["steals"], "blocks": ["blocks"], "oreb": ["oreb"],
}
RANKERS = ["v2", "thin", "avg", "v2core"]
NS = [3, 5, 10, 20]
WINDOWS = {"A_dev": ("2024-10-01", "2026-01-31"), "A_val": ("2026-02-01", "2026-06-30"),
           "B_dev": ("2026-10-20", "2026-11-30"), "B_test": ("2026-12-01", "2026-12-31")}
STAGE_WINDOWS = {"dev": ["A_dev", "B_dev"], "test": ["A_val", "B_test"]}
OUT = []   # (section, dict)

BE_PP = PR.breakeven("prizepicks", "power3")
BE_BT = PR.breakeven("betr", "perfect3")
BE_UD = PR.breakeven("underdog", "standard3")


def q(c, sql, args=None):
    with c.cursor() as cur:
        cur.execute(sql, args)
        return pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])


WHERE_LEGS = """NOT coalesce(is_alt,false) AND coalesce(playable,true) AND player_id IS NOT NULL AND app<>'pick6' AND prop = ANY(%s)
 AND (line_type='regular' OR (app='underdog' AND line_type IN ('higher_payout','lower_payout')))"""


def coverage(c):
    d = q(c, f"""SELECT CASE WHEN game_date<=date '2026-01-31' THEN '1 A_dev' WHEN game_date<=date '2026-06-30' THEN '2 A_val'
                        WHEN game_date<date '2026-10-20' THEN '0 preseason' WHEN game_date<=date '2026-11-30' THEN '3 B_dev' ELSE '4 B_test' END period,
                 season, app, prop, side, line_type='regular' AS regular_type, count(*) legs, count(DISTINCT game_date) days,
                 count(DISTINCT (game_date,player_id)) player_days, count(*) FILTER (WHERE p_mkt IS NOT NULL) priced,
                 count(*) FILTER (WHERE line=floor(line)) whole FROM nba_research.x2_legs WHERE {WHERE_LEGS}
                 GROUP BY 1,2,3,4,5,6""", (list(PMAP),))
    for r in d.to_dict("records"): OUT.append(("coverage", r))
    log("coverage rows", len(d))


def load_legs(c, windows):
    parts = []
    for w in windows:
        a, b = WINDOWS[w]
        d = q(c, f"""SELECT game_date, season, app, player_id, prop, line::float8 AS line, side, line_type, mult::float8 AS mult,
                            p_mkt::float8 AS p_mkt, won, coalesce(void,false) AS void, stat_actual::float8 AS actual
                     FROM nba_research.x2_legs WHERE {WHERE_LEGS} AND game_date BETWEEN %s AND %s""", (list(PMAP), a, b))
        d["period"] = w
        parts.append(d)
    L = pd.concat(parts, ignore_index=True)
    L["d"] = L.game_date.astype(str)
    L = L.drop_duplicates(["d", "app", "player_id", "prop", "side", "line"]).reset_index(drop=True)
    log("legs", len(L))
    return L


# ------------------------------------------------------------------ probabilities
def over_prob(cdf_at, line, G):
    """cdf_at(k) -> raw P(X<=k) per row; G (n,51) calibration rows. push removed."""
    fl = np.floor(line + 1e-6); integ = np.abs(line - np.round(line)) < 1e-6
    def gm(u):
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; r = np.arange(len(u))
        return G[r, i] * (1 - f) + G[r, i + 1] * f
    hi = gm(cdf_at(fl))
    lo = np.where(integ, gm(cdf_at(fl - 1)), hi)
    return np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-9), 1e-4, 1 - 1e-4)


def nbc(k, mu, phi):
    return np.where(k < 0, 0.0, nbinom.cdf(np.maximum(k, 0), mu / (phi - 1), 1 / phi))


UG = np.linspace(0, 1, 51)


def thin_probs(c, L):
    props = q(c, "SELECT prop_id, prop, method FROM nba_research.x2_thin_props")
    info = {r.prop: (int(r.prop_id), r.method) for r in props.itertuples()}
    need = sorted({PMAP[p] for p in L["prop"].unique()})
    cols = ", ".join(f"mean[{info[s][0]+1}]::float8 AS mu_{s}, phi[{info[s][0]+1}]::float8 AS ph_{s}, pi[{info[s][0]+1}]::float8 AS pi_{s}" for s in need)
    T = q(c, f"SELECT game_date, player_id, min_cell, {cols} FROM nba_research.x2_thin_proj WHERE game_date = ANY(%s::date[])", (sorted(L.d.unique()),))
    T["d"] = T.game_date.astype(str); T = T.drop(columns=["game_date"]).drop_duplicates(["d", "player_id"])
    nodes = {(k, int(cell)): np.array(v, float) for k, cell, v in q(c, "SELECT key, cell, data FROM nba_research.x2_thin_params WHERE kind='minute_nodes'").itertuples(index=False)}
    cal = {}
    for r in q(c, "SELECT prop_id, month, mu_bin, mu_from::float8 AS mu_from, g::float8[] AS g FROM nba_research.x2_thin_cal").itertuples():
        cal.setdefault((int(r.prop_id), r.month), {})[int(r.mu_bin)] = (float(r.mu_from), np.array(r.g, float))
    m = L[["d", "player_id", "prop", "line"]].merge(T, on=["d", "player_id"], how="left")
    assert len(m) == len(L)
    out = np.full(len(L), np.nan)
    month = L.d.str[:7].values
    for ap, idx in L.groupby("prop").indices.items():
        s = PMAP[ap]; pid, method = info[s]
        mu = m[f"mu_{s}"].values[idx].astype(float); phi = m[f"ph_{s}"].values[idx].astype(float)
        pi = np.nan_to_num(m[f"pi_{s}"].values[idx].astype(float)); line = m.line.values[idx].astype(float)
        ok = np.isfinite(mu) & np.isfinite(phi)
        if not ok.any(): continue
        ii = idx[ok]; mu, phi, pi, line = mu[ok], phi[ok], pi[ok], line[ok]
        muc = np.maximum(mu, .01); phc = np.maximum(phi, 1.001)
        G = np.tile(UG, (len(ii), 1))
        if method.endswith("+pit"):
            for mo in np.unique(month[ii]):
                e = cal.get((pid, mo))
                if not e: continue
                cuts = np.array([e[k][0] for k in range(1, 5)]); gs = np.array([e[k][1] for k in range(5)])
                sel = month[ii] == mo
                G[sel] = gs[(mu[sel][:, None] > cuts[None, :]).sum(1)]
        base = method.replace("+pit", "")
        if base == "minutes_mix":
            cell = np.nan_to_num(m.min_cell.values[ii].astype(float)).astype(int)
            N = np.array([nodes.get((mo, int(cc)), np.ones(9)) for mo, cc in zip(month[ii], cell)])
            cdf = lambda k, muc=muc, phc=phc, N=N: sum(nbc(k, muc * N[:, j], phc) for j in range(9)) / 9
        elif base == "zinb_level":
            cdf = lambda k, muc=muc, phc=phc, pi=pi: np.where(k < 0, 0.0, pi + (1 - pi) * nbc(k, muc / (1 - pi), phc))
        elif base in ("nb_gbm", "nb_level"):
            cdf = lambda k, muc=muc, phc=phc: nbc(k, muc, phc)
        else:
            raise SystemExit("unknown method " + method)
        out[ii] = over_prob(cdf, line, G)
        log("thin", ap, method, len(ii))
    return out


def v2_probs(c, L, layer):
    props = q(c, "SELECT prop_id, prop, dist FROM nba_research.x2_baseline_v2_props")
    info = {r.prop: (int(r.prop_id), r.dist) for r in props.itertuples()}
    need = sorted({PMAP[p] for p in L["prop"].unique()})
    assert all(info[s][1] == "nb" for s in need)
    cols = ", ".join(f"mean[{info[s][0]+1}]::float8 AS mu_{s}, (phi[{info[s][0]+1}]/1000.0)::float8 AS ph_{s}" for s in need)
    T = q(c, f"SELECT game_date, player_id, {cols} FROM nba_research.x2_baseline_v2_rows WHERE layer=%s AND game_date = ANY(%s::date[])", (layer, sorted(L.d.unique())))
    T["d"] = T.game_date.astype(str); T = T.drop(columns=["game_date"]).drop_duplicates(["d", "player_id"])
    maps = {(int(r.prop_id), str(r.month)[:7]): (np.array(r.cuts, float), np.array(r.g, float).reshape(5, 51)) for r in q(c,
            "SELECT prop_id, month, cuts::float8[] AS cuts, g::float8[] AS g FROM nba_research.x2_baseline_v2_maps WHERE layer=%s AND prop_id = ANY(%s) AND formula_version=(SELECT formula_version FROM nba_research.x2_baseline_v2_rows LIMIT 1)",
            (layer, [info[s][0] for s in need])).itertuples()}
    m = L[["d", "player_id", "prop", "line"]].merge(T, on=["d", "player_id"], how="left")
    assert len(m) == len(L)
    out = np.full(len(L), np.nan)
    month = L.d.str[:7].values
    for ap, idx in L.groupby("prop").indices.items():
        s = PMAP[ap]; pid = info[s][0]
        mu = m[f"mu_{s}"].values[idx].astype(float); phi = m[f"ph_{s}"].values[idx].astype(float); line = m.line.values[idx].astype(float)
        ok = np.isfinite(mu) & np.isfinite(phi)
        if not ok.any(): continue
        ii = idx[ok]; mu, phi, line = mu[ok], phi[ok], line[ok]
        G = np.tile(UG, (len(ii), 1))
        for mo in np.unique(month[ii]):
            e = maps.get((pid, mo))
            if e is None: continue
            sel = month[ii] == mo
            G[sel] = e[1][(mu[sel][:, None] > e[0][None, :]).sum(1)]
        muc = np.maximum(mu, .003); phc = np.maximum(phi, 1.02)
        out[ii] = over_prob(lambda k, muc=muc, phc=phc: nbc(k, muc, phc), line, G)
    log("v2", layer, int(np.isfinite(out).sum()), "maps", len(maps))
    return out


def check_v2_sql(c, L, p, layer="D"):
    rng = np.random.default_rng(7); ii = rng.choice(np.flatnonzero(np.isfinite(p)), min(40, int(np.isfinite(p).sum())), replace=False)
    diff = []
    for i in ii:
        r = L.iloc[i]
        x = q(c, 'SELECT p_over, p_under FROM nba_research.x2_bv2_price(%s::date, %s::"char", %s, %s, %s::float8)', (r.d, layer, int(r.player_id), r["prop"], float(r.line)))
        if len(x) and x.p_over[0] is not None: diff.append(abs(x.p_over[0] / (x.p_over[0] + x.p_under[0]) - p[i]))
    OUT.append(("check_v2_vs_sql", {"n": len(diff), "max_abs_diff": float(max(diff)) if diff else None, "mean_abs_diff": float(np.mean(diff)) if diff else None}))
    log("v2 SQL check", OUT[-1][1])


def check_thin_appendix(c, L, pover):
    """replication of research_x2_thin appendix log loss (PrizePicks/Underdog, over side)"""
    A = q(c, "SELECT data FROM nba_research.x2_thin_eval WHERE section='appendix_posted_lines_by_prop (NOT A TEST)'")
    d = L[["d", "app", "season", "prop", "line", "side", "player_id", "won"]].copy(); d["p"] = pover
    d = d[d.app.isin(["prizepicks", "underdog"]) & d.won.notna() & np.isfinite(d.p)].sort_values("side").drop_duplicates(["d", "app", "player_id", "prop", "line"])
    d["over"] = np.where(d.side == "O", d.won.astype(float), 1 - d.won.astype(float))
    d["fam"] = d["prop"].map(lambda a: "period" if "_" in PMAP[a] else PMAP[a])
    p = d.p.clip(.001, .999); d["ll"] = -(d.over * np.log(p) + (1 - d.over) * np.log(1 - p)); d["conf"] = np.maximum(p, 1 - p)
    mine = d.groupby(["app", "season", "fam"]).agg(n=("ll", "size"), ll=("ll", "mean"), stated=("conf", "mean")).reset_index()
    for z in A.data:
        m = mine[(mine.app == z["app"]) & (mine.season == z["season"]) & (mine.fam == z["prop"])]
        if len(m):
            OUT.append(("check_thin_vs_appendix", {"app": z["app"], "season": z["season"], "fam": z["prop"], "n_appendix": z["n"], "n_here": int(m.n.iloc[0]),
                        "ll_appendix": z["ll_new"], "ll_here": float(m.ll.iloc[0]), "stated_appendix": z["stated_new"], "stated_here": float(m.stated.iloc[0])}))


# ------------------------------------------------------------------ metrics
def wauc(ids, y, w, K):
    pos = np.bincount(ids, w * y, K); neg = np.bincount(ids, w * (1 - y), K)
    P, N = pos.sum(), neg.sum()
    if P <= 0 or N <= 0: return np.nan
    return float((pos * (np.cumsum(neg) - neg / 2)).sum() / (P * N))


def slope(p, y):
    x = np.log(p / (1 - p)); X = np.column_stack([np.ones(len(x)), x]); b = np.zeros(2)
    for _ in range(40):
        pr = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30))); H = (X.T * np.maximum(pr * (1 - pr), 1e-9)) @ X + 1e-6 * np.eye(2)
        s = np.linalg.solve(H, X.T @ (y - pr) - 1e-6 * b); b += s
        if np.abs(s).max() < 1e-8: break
    return float(b[1])


def ci(x):
    x = x[np.isfinite(x)]
    return (float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))) if len(x) else (None, None)


def metrics(L):
    for (per, app, side), g0 in L.groupby(["period", "app", "side"]):
        for gname, plist in GROUPS.items():
            g1 = g0[g0["prop"].isin(plist) & g0.won.notna() & ~g0.void]
            for lf in ("all", "half", "whole"):
                g = g1 if lf == "all" else g1[g1.whole == (lf == "whole")]
                if len(g) < 100 or g.won.nunique() < 2: continue
                y = g.won.values.astype(float); days, di = np.unique(g.d.values, return_inverse=True); D = len(days)
                rec = dict(period=per, app=app, side=side, group=gname, lines=lf, n=int(len(g)), days=int(D), hit_all=float(y.mean()))
                S = {}
                for r in RANKERS:
                    p = g["p_" + r].values.astype(float)
                    _, ids = np.unique(p, return_inverse=True)
                    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
                    S[r] = (ids, int(ids.max()) + 1, ll)
                    rec.update({f"auc_{r}": wauc(ids, y, np.ones(len(y)), ids.max() + 1), f"ll_{r}": float(ll.mean()), f"slope_{r}": slope(p, y)})
                if D >= 8:
                    rng = np.random.default_rng(11); B = 300
                    W = rng.multinomial(D, np.ones(D) / D, size=B)
                    nd = np.bincount(di, minlength=D)
                    for a, b in (("thin", "v2"), ("avg", "v2"), ("thin", "v2core")):
                        dll = np.bincount(di, S[a][2] - S[b][2], D)
                        rec[f"dll_{a}_{b}_lo"], rec[f"dll_{a}_{b}_hi"] = ci((W @ dll) / (W @ nd))
                        dauc = np.array([wauc(S[a][0], y, W[k][di], S[a][1]) - wauc(S[b][0], y, W[k][di], S[b][1]) for k in range(B)])
                        rec[f"dauc_{a}_{b}_lo"], rec[f"dauc_{a}_{b}_hi"] = ci(dauc)
                OUT.append(("metrics", rec))
        log("metrics", per, app, side)


def pick_top(pool_idx, order_rank, day, player, n):
    """one leg per player-day (best ranked), then top n per day. order_rank = global rank, sorted by day then score"""
    o = pool_idx[np.argsort(order_rank[pool_idx], kind="stable")]
    key = day[o].astype(np.int64) * 10_000_000_000 + player[o]
    _, first = np.unique(key, return_index=True)
    o = o[np.sort(first)]
    dd = day[o]
    start = np.r_[True, dd[1:] != dd[:-1]]
    pos = np.arange(len(o)) - np.maximum.accumulate(np.where(start, np.arange(len(o)), 0))
    return o[pos < n], pos[pos < n]


class Cells:
    def __init__(self, L):
        self.L = L.reset_index(drop=True)
        L = self.L
        _, self.day = np.unique(L.d.values, return_inverse=True)
        self.player = L.player_id.values.astype(np.int64)
        graded = (L.won.notna() & ~L.void).values
        won = np.nan_to_num(L.won.values.astype(float))
        self.won = np.where(graded, won, 0.0)
        self.graded = graded.astype(float)
        self.profit = np.where(graded, np.where(won == 1, 1 / L.be.values - 1, -1.0), 0.0)
        self.push = (np.abs(L.actual.values.astype(float) - L.line.values) < 1e-6).astype(float)
        tie = pd.util.hash_pandas_object(L[["d", "player_id", "prop", "line", "side"]], index=False).values
        self.rank = {}
        for r in RANKERS:
            score = L["p_" + r].values / L.be.values       # identical order to the probability where break-even is constant
            o = np.lexsort((tie, -score, self.day))
            rk = np.empty(len(L), np.int64); rk[o] = np.arange(len(L)); self.rank[r] = rk

    def run(self, mask, n, B=2000, seed=5):
        """one selection cell for all rankers on an identical pool"""
        idx = np.flatnonzero(mask)
        if not len(idx): return None
        days, dmap = np.unique(self.day[idx], return_inverse=True); D = len(days)
        full = np.full(int(self.day.max()) + 1, -1); full[days] = np.arange(D)
        # random control: per day, mean over players of the player's mean leg
        pp = pd.DataFrame({"d": dmap, "p": self.player[idx], "pr": self.profit[idx], "gr": self.graded[idx], "w": self.won[idx]}).groupby(["d", "p"]).mean()
        rnd = pp.groupby(level=0).mean(); pool_players = pp.groupby(level=0).size().values
        rng = np.random.default_rng(seed); W = rng.multinomial(D, np.ones(D) / D, size=B).astype(float)
        res = {}; boot = {}; sets = {}
        for r in RANKERS:
            sel, pos = pick_top(idx, self.rank[r], self.day, self.player, n)
            sd = full[self.day[sel]]
            k = np.bincount(sd, minlength=D).astype(float)
            prof = np.bincount(sd, self.profit[sel], D); gr = np.bincount(sd, self.graded[sel], D); win = np.bincount(sd, self.won[sel], D)
            with np.errstate(invalid="ignore", divide="ignore"):
                broi = (W @ prof) / (W @ gr)
                brnd = (W @ (k * rnd.pr.values)) / (W @ (k * rnd.gr.values))
            ng = gr.sum()
            if ng == 0: return None
            roi = prof.sum() / ng; rroi = (k * rnd.pr.values).sum() / (k * rnd.gr.values).sum()
            sets[r] = set(sel.tolist()); boot[r] = broi
            z = self.L.iloc[sel]
            res[r] = dict(legs=int(len(sel)), graded=int(ng), days=int(D), legs_per_day=float(len(sel) / D), pool_players_per_day=float(pool_players.mean()),
                          distinct_players=int(z.player_id.nunique()), hit=float(win.sum() / ng),
                          be=float(z.be.mean()), roi=float(roi), tie_rate=float(self.push[sel].mean()), void_rate=float(1 - ng / len(sel)),
                          whole_share=float(z.whole.mean()), unpriced_share=float(z.p_mkt.isna().mean()), stated=float(z["p_" + r].mean()),
                          rand_roi=float(rroi), rand_hit=float((k * rnd.w.values).sum() / (k * rnd.gr.values).sum()))
            res[r]["roi_lo"], res[r]["roi_hi"] = ci(broi)
            res[r]["vs_rand"] = float(roi - rroi); res[r]["vs_rand_lo"], res[r]["vs_rand_hi"] = ci(broi - brnd)
            res[r]["p_roi_le0"] = float((np.sum(~(broi > 0)) + 1) / (B + 1))
            best = np.argsort(-prof)[:3]; keep = np.ones(D, bool); keep[best] = False
            res[r]["roi_wo_best3days"] = float(prof[keep].sum() / gr[keep].sum()) if gr[keep].sum() else None
        for r in RANKERS:
            if r == "v2": continue
            d = boot[r] - boot["v2"]
            res[r]["vs_v2"] = res[r]["roi"] - res["v2"]["roi"]; res[r]["vs_v2_lo"], res[r]["vs_v2_hi"] = ci(d)
            res[r]["p_vs_v2_le0"] = float((np.sum(~(d > 0)) + 1) / (B + 1))
            res[r]["overlap_v2"] = len(sets[r] & sets["v2"]) / max(len(sets[r]), 1)
        res["thin"]["vs_v2core"] = res["thin"]["roi"] - res["v2core"]["roi"]
        res["thin"]["vs_v2core_lo"], res["thin"]["vs_v2core_hi"] = ci(boot["thin"] - boot["v2core"])
        return res


def topn(L):
    C = Cells(L); L = C.L
    per = L.period.values; app = L.app.values; side = L.side.values; whole = L.whole.values
    gm = {g: L["prop"].isin(p).values for g, p in GROUPS.items()}
    for pe in sorted(set(per)):
        for ap in sorted(set(app[per == pe])):
            base = (per == pe) & (app == ap)
            for g, mg in gm.items():
                for s in ("U", "O"):
                    m0 = base & mg & (side == s)
                    if m0.sum() < 40: continue
                    for lf in ("all", "half", "whole"):
                        m = m0 if lf == "all" else m0 & (whole == (lf == "whole"))
                        if m.sum() < 40: continue
                        for n in NS:
                            res = C.run(m, n)
                            if res is None or res["v2"]["graded"] < 20: continue
                            for r, v in res.items():
                                OUT.append(("topn", dict(period=pe, app=ap, group=g, side=s, lines=lf, n=n, ranker=r, **v)))
            log("topn", pe, ap)
    return C


def prereg(C):
    txt = open(DOC, encoding="utf8").read()
    m = re.search(r"```json PREREG\s*(.*?)```", txt, re.S)
    if not m: raise SystemExit("no PREREG block in " + DOC)
    sels = json.loads(m.group(1)); assert len(sels) <= 12
    L = C.L; rows = []
    for z in sels:
        mask = (L.period.values == z["period"]) & (L.app.values == z["app"]) & L["prop"].isin(GROUPS[z["group"]]).values & (L.side.values == z["side"])
        if z["lines"] != "all": mask &= L.whole.values == (z["lines"] == "whole")
        res = C.run(mask, z["n"], B=20000, seed=23)
        v = dict(z, **(res[z["ranker"]] if res else {"legs": 0, "graded": 0}))
        if res: v.update(v2_roi=res["v2"]["roi"], v2_hit=res["v2"]["hit"], v2core_roi=res["v2core"]["roi"], thin_roi=res["thin"]["roi"], avg_roi=res["avg"]["roi"])
        rows.append(v)
    for key, name in (("p_roi_le0", "holm_roi"), ("p_vs_v2_le0", "holm_vs_v2")):   # Holm over every pre-registered selection
        K = len(rows); order = sorted(range(K), key=lambda i: rows[i].get(key, 1.0)); run = 0.0
        for j, i in enumerate(order):
            run = max(run, min(1.0, (K - j) * rows[i].get(key, 1.0))); rows[i][name] = run
    for v in rows: OUT.append(("selection", v)); log("SEL", json.dumps(v, default=float))


def save(c):
    def clean(v):
        if isinstance(v, (np.bool_, bool)): return bool(v)
        if isinstance(v, np.integer): return int(v)
        if isinstance(v, (float, np.floating)): return None if not np.isfinite(v) else round(float(v), 5)
        return v
    with c.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_thinline_out (stage text, section text, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_thinline_out WHERE stage=%s", (STAGE,))
        with cur.copy("COPY nba_research.x2_thinline_out (stage, section, data) FROM STDIN") as cp:
            for sec, r in OUT: cp.write_row((STAGE, sec, json.dumps({k: clean(v) for k, v in r.items()})))
    log("saved", len(OUT))


def prepare(c, L):
    pthin = thin_probs(c, L)
    pv2 = v2_probs(c, L, "D")
    pcore = v2_probs(c, L, "C")
    check_v2_sql(c, L, pv2)
    check_thin_appendix(c, L, pthin)
    L["whole"] = np.abs(L.line - np.round(L.line)) < 1e-6
    mult = L.mult.astype(float).fillna(1.0).values
    priced_app = L.app.isin(["sleeper", "fliff", "fliff_sb"]).values
    nom = priced_app & L.mult.isna().values
    L["be"] = np.select([L.app == "prizepicks", L.app == "betr", L.app == "underdog"], [BE_PP, BE_BT, BE_UD / mult], 1 / mult)
    over = L.side.values == "O"
    for name, p in (("v2", pv2), ("thin", pthin), ("v2core", pcore)):
        L["p_" + name] = np.where(over, p, 1 - p)
    L["p_avg"] = (L.p_v2 + L.p_thin) / 2
    ok = L.p_v2.notna() & L.p_thin.notna() & L.p_v2core.notna() & ~nom
    for (pe, ap), g in L.assign(ok=ok).groupby(["period", "app"]):
        OUT.append(("pool", dict(period=pe, app=ap, legs=int(len(g)), in_pool=int(g.ok.sum()), no_thin=int(g.p_thin.isna().sum()),
                                 no_v2=int(g.p_v2.isna().sum()), graded=int((g.ok & g.won.notna() & ~g.void).sum()))))
    return L[ok].reset_index(drop=True)


def main():
    import psycopg
    log("STAGE", STAGE, "be", BE_PP, BE_BT, BE_UD)
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c:
        if STAGE == "dev": coverage(c)
        L = prepare(c, load_legs(c, STAGE_WINDOWS[STAGE]))
        metrics(L)
        C = topn(L)
        if STAGE == "test": prereg(C)
        save(c)
    for sec, r in OUT:
        if sec.startswith(("check", "pool")): print(sec, json.dumps(r, default=float))
    log("DONE")


if __name__ == "__main__":
    main()
