#!/usr/bin/env python3
"""RESEARCH stage-2 band atlas (read-only on production; writes ONLY nba_research.x_atlas2_*).
Imports the stage-1 engine nba/research_atlas.py (unchanged) and adds:
 (1) enriched rank x trailing bands (minutes trend, role, rest/b2b, opponent rest, opponent pace, opponent defence vs the prop stat, line distance, player volatility)
 (2) per-prop-line top-depth tables + candidate shadow gates (from stage-1 x_atlas_bands + enriched bands)
 (3) UD placeable filter versions: A = stage-1 (flags only >= 2026-10-20), B = A + documented simulated rule for earlier legs (cell flag-rate rule learned on 2026-27 flags)
 (4) as-of walk-forward composition from the as-of surviving bands (weighted by W_OLD/W_LAST/W_PRE/W_POST), deflated against label-shuffle placebo runs of the SAME search.
Env: APP=underdog|prizepicks|sleeper|fliff|betr  STAGE2=enrich,compose (default both)  NSEEDS=2  RULE_THR=0.5  SYNTH=1 (offline self test)
All features use strictly prior games/days. Bucket edges for volatility are global tertiles per prop (edge-only look-ahead, stated).
"""
import os, sys, math, json, re, time, gc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, datetime as dt
import research_atlas as ra

APP = ra.APP; D = ra.D; log = ra.log; SYNTH = ra.SYNTH
DO = os.environ.get("STAGE2", "enrich,compose").split(",")
NSEEDS = int(os.environ.get("NSEEDS", "2")); RULE_THR = float(os.environ.get("RULE_THR", "0.5"))
HO0 = D(2026, 12, 10)
WSETS = {"W1": (0.1, 0.25, 0.25, 1.0), "W2": (0.25, 0.5, 0.5, 1.0), "W3": (0.05, 0.1, 0.1, 1.0), "W4": (1.0, 1.0, 1.0, 1.0)}  # (W_OLD, W_LAST, W_PRE, W_POST) = blocks s0,s1,pre,post
MARGS = [-0.03, 0.0, 0.03]; KSH = 20.0; N0 = 30
PLAIN_KEYS = ["hre", "mmw", "sroi", "hp", "sc", "cal", "edge", "calmm"]; PLAIN_K = [1, 2, 3, 5, 8, 12, 20, 30, 50]
XK = ["hre", "mmw", "sroi", "hp", "cal"]; XTK = ["tr10", "gl10"]; XTH = [0.6, 0.7, 0.8, 0.9]; XKK = [3, 5, 10, 20]
NSL = [1, 2, 3, 5, 8, 12, 20, 30]
PROPSTATS = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes_made": ["fg3m"], "steals": ["stl"], "blocks": ["blk"], "turnovers": ["tov"],
             "stocks": ["stl", "blk"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"]}
STATS = ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fga", "fta", "oreb"]

# ------------------------------------------------------------------ game log + team tables
def load_log2(conn):
    if SYNTH:
        g = ra.load_gamelog(None).copy(); rng = np.random.default_rng(5)
        g["tm"] = "T" + g.team_id.str[1:].map(lambda x: chr(65 + int(x))); g["opp"] = "T" + g.team_id.str[1:].map(lambda x: chr(65 + (int(x) + 1) % 10))
        g["matchup"] = g.tm + " vs. " + g.opp
        for c in ("fga", "fta", "oreb"): g[c] = rng.integers(0, 12, len(g)).astype(float)
        g["game_date"] = g.game_date
        return g.drop(columns=["tm", "opp"])
    g = pd.DataFrame(conn.execute("""select replace(player_id,'nba_',''), game_date, team_id, matchup, min, pts, reb, ast, fg3m, stl, blk, tov, fga, fta, oreb
        from nba_stats.player_game_log where game_date>=date '2024-09-01' and min is not null and min>0""").fetchall(),
        columns=["pid", "game_date", "team_id", "matchup", "min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fga", "fta", "oreb"])
    g["game_date"] = pd.to_datetime(g.game_date).dt.date
    for c in ["min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fga", "fta", "oreb"]: g[c] = pd.to_numeric(g[c], errors="coerce").astype("float64")
    return g.drop_duplicates(["pid", "game_date"])

def team_tables(g):
    mt = g.matchup.astype(str).str.extract(r"^\s*([A-Z]{2,4})\s*(?:@|vs\.?)\s*([A-Z]{2,4})")
    g = g.assign(tm=mt[0].values, opp=mt[1].values).dropna(subset=["tm", "opp"])
    T = g.groupby(["tm", "game_date"], as_index=False).agg(opp=("opp", "first"), **{s: (s, "sum") for s in STATS})
    T["poss"] = T.fga + 0.44 * T.fta + T.tov - T.oreb
    O = T[["tm", "game_date"] + STATS].rename(columns={"tm": "opp", **{s: "a_" + s for s in STATS}})
    T = T.merge(O, on=["opp", "game_date"], how="left").sort_values(["tm", "game_date"]).reset_index(drop=True)
    for p, ss in PROPSTATS.items(): T["a_" + p] = sum(T["a_" + s] for s in ss)
    cols = ["poss"] + ["a_" + p for p in PROPSTATS]
    grp = T.groupby("tm")
    for c in cols: T["r_" + c] = grp[c].transform(lambda s: s.shift(1).rolling(15, min_periods=6).mean())
    prev = grp["game_date"].shift(1)
    T["rest"] = [float((a - b).days) if (b is not None and not pd.isna(b)) else np.nan for a, b in zip(T.game_date, prev)]
    T.loc[T.rest > 12, "rest"] = np.nan
    daily = T.groupby("game_date")[cols].sum(); cnt = T.groupby("game_date").size()
    cs = daily.cumsum() - daily; cc = cnt.cumsum() - cnt
    lg = cs.div(cc.replace(0, np.nan), axis=0); lg.columns = ["lg_" + c for c in cols]
    T = T.merge(lg, left_on="game_date", right_index=True, how="left")
    return T, g[["pid", "game_date", "tm", "opp"]].rename(columns={"pid": "player_id"})

# ------------------------------------------------------------------ features (strictly prior)
def cat(x, edges, labels):
    out = np.full(len(x), None, object); ok = np.isfinite(x)
    b = np.digitize(np.where(ok, x, 0), edges)
    lab = np.array(labels, object)
    out[ok] = lab[b[ok]]
    return out

def side_aware(z, hi, lo, nm, sg):
    out = np.full(len(z), None, object)
    for i in range(len(z)):
        v = z[i]
        if v is None: continue
        if v == "mid": out[i] = nm + "_mid"
        else: out[i] = nm + ("_fav" if ((v == hi and sg[i] > 0) or (v == lo and sg[i] < 0)) else "_unfav")
    return out

def features(u, g, T, gm):
    df = u.df; n = u.n
    gs = g.sort_values(["pid", "game_date"]).reset_index(drop=True)
    pcodes, pu = pd.factorize(gs.pid); gday = np.array([x.toordinal() for x in gs.game_date]); gkey = pcodes.astype(np.int64) * 100000 + (gday - 700000)
    pmap = {p: i for i, p in enumerate(pu)}
    dpid = df.player_id.map(pmap); okp = dpid.notna().values
    ldate = np.array([x.toordinal() for x in df.game_date]) - 700000
    base = np.where(okp, dpid.fillna(0).astype(np.int64).values, 0)
    lkey = np.where(okp, base * 100000 + ldate, 0)
    pos = np.searchsorted(gkey, lkey, side="left"); pst = np.searchsorted(gkey, base * 100000, side="left")
    NN = 20
    mat = pos[:, None] - np.arange(1, NN + 1)[None, :]; valid = (mat >= pst[:, None]) & okp[:, None]
    mi = np.clip(mat, 0, len(gs) - 1)
    mn = np.where(valid, gs["min"].values.astype(float)[mi], np.nan)
    def wm(a, k, mincnt):
        x = a[:, :k]; c = np.isfinite(x).sum(1); s = np.nansum(x, 1)
        return np.where(c >= mincnt, s / np.maximum(c, 1), np.nan)
    min3 = wm(mn, 3, 3); min10 = wm(mn, 10, 6)
    m10 = np.full(n, np.nan); s10 = np.full(n, np.nan)
    for prop in PROPSTATS:
        idx = np.nonzero(df.prop.values == prop)[0]
        if not len(idx): continue
        stat = sum(gs[s].values.astype(float) for s in PROPSTATS[prop])
        sv = np.where(valid[idx, :10], stat[mi[idx, :10]], np.nan); c = np.isfinite(sv).sum(1)
        mu = np.where(c >= 6, np.nansum(sv, 1) / np.maximum(c, 1), np.nan)
        var = np.where(c >= 6, np.nansum((sv - mu[:, None]) ** 2, 1) / np.maximum(c - 1, 1), np.nan)
        m10[idx] = mu; s10[idx] = np.sqrt(var)
    sg = np.where(df.side.values == "Over", 1.0, -1.0)
    line = df.line.values.astype(float)
    F = {}
    with np.errstate(all="ignore"):
        F["mtrend"] = cat(min3 / min10, [0.85, 1.12], ["mt_dn", "mt_flat", "mt_up"])
        F["role"] = cat(min10, [20, 27, 33], ["r_bench", "r_rot", "r_start", "r_star"])
        sgap = sg * (m10 - line) / np.maximum(s10, 0.5)
        F["linedist"] = cat(sgap, [-0.5, 0.0, 0.5], ["ld_hard", "ld_slightlyhard", "ld_slightlyeasy", "ld_easy"])
        cv = s10 / np.maximum(m10, 0.5); vol = np.full(n, None, object)
        for prop in PROPSTATS:
            ix = np.nonzero((df.prop.values == prop) & np.isfinite(cv))[0]
            if len(ix) < 30: continue
            e1, e2 = np.quantile(cv[ix], [1 / 3, 2 / 3]); vol[ix] = cat(cv[ix], [e1, e2], ["v_low", "v_mid", "v_high"])
        F["volatility"] = vol
    L = df[["player_id", "game_date"]].merge(gm, on=["player_id", "game_date"], how="left")
    own = L.merge(T[["tm", "game_date", "rest"]], on=["tm", "game_date"], how="left")
    oc = ["rest", "r_poss", "lg_poss"] + ["r_a_" + p for p in PROPSTATS] + ["lg_a_" + p for p in PROPSTATS]
    opp = L.merge(T[["tm", "game_date"] + oc].rename(columns={"tm": "opp"}), on=["opp", "game_date"], how="left")
    rest = own.rest.values
    F["rest"] = np.where(np.isfinite(rest), np.where(rest <= 1, "rest_b2b", np.where(rest == 2, "rest_1d", "rest_2d+")), None).astype(object)
    orest = opp.rest.values
    F["opp_rest"] = np.where(np.isfinite(orest), np.where(orest <= 1, "opp_b2b", "opp_fresh"), None).astype(object)
    with np.errstate(all="ignore"):
        pace = opp.r_poss.values / opp.lg_poss.values
        pz = cat(pace, [0.98, 1.02], ["slow", "mid", "fast"])
        F["opp_pace"] = side_aware(pz, "fast", "slow", "pace", sg)
        ratio = np.full(n, np.nan)
        for prop in PROPSTATS:
            ix = np.nonzero(df.prop.values == prop)[0]
            if len(ix): ratio[ix] = opp["r_a_" + prop].values[ix] / opp["lg_a_" + prop].values[ix]
        dz = cat(ratio, [0.97, 1.03], ["tough", "mid", "soft"])
        F["opp_def"] = side_aware(dz, "soft", "tough", "def", sg)
    team = L.tm.values
    return F, team

# ------------------------------------------------------------------ UD placeable filter versions
def prep_versions(conn):
    if SYNTH or APP != "underdog": return {"A": ra.prep_universe(conn)}, None
    df = ra.fetch(conn, "underdog"); df["src"] = "native"
    df = df[[not ra.skip_window(d) for d in df.game_date]].copy().drop_duplicates(["game_date", "player_id", "prop", "line", "side", "line_type"])
    names = {pid.replace("nba_", ""): nm for pid, nm in conn.execute("select player_id, full_name from nba_ref.players")}
    fl = pd.DataFrame(conn.execute("""select game_date, player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
        select game_date, player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by game_date, player, base_market, line) mx
        from nba_market.ud_line_flags) t where fetched_at=mx group by 1,2,3,4""").fetchall(), columns=["game_date", "pl", "bm", "line", "pm", "hide"])
    fl["nm"] = fl.pl.map(ra.norm); fl["lr"] = pd.to_numeric(fl.line).round(2); fl["flag"] = fl.pm | fl.hide
    fl = fl.groupby(["game_date", "nm", "bm", "lr"], as_index=False).flag.max(); fl["game_date"] = pd.to_datetime(fl.game_date).dt.date
    df["nm"] = df.player_id.map(lambda p: ra.norm(names.get(p, ""))); df["bm"] = df.prop.map(ra.PROP2MKT); df["lr"] = df.line.round(2)
    df = df.merge(fl, on=["game_date", "nm", "bm", "lr"], how="left")
    cut = D(2026, 10, 20); cur = df[df.game_date >= cut]
    cell = cur.assign(matched=cur.flag.notna(), fl=(cur.flag == True)).groupby(["prop", "side", "line_type"]).agg(n=("flag", "size"), nmatched=("matched", "sum"), nflag=("fl", "sum")).reset_index()
    cell["rate"] = cell.nflag / cell.nmatched.replace(0, np.nan)
    cell["rule_drop"] = ((cell.rate >= RULE_THR) & (cell.nmatched >= 20)).fillna(False)
    pre = df[df.game_date < cut]
    pc = pre.groupby(["prop", "side", "line_type"]).size().rename("pre_legs").reset_index()
    cell = cell.merge(pc, on=["prop", "side", "line_type"], how="outer")
    cell["app"] = APP
    drop = {(r.prop, r.side, r.line_type) for r in cell.itertuples() if bool(r.rule_drop)}
    cell["rule_drop"] = cell.rule_drop.astype(bool).astype(int)
    keyc = list(zip(df.prop, df.side, df.line_type))
    ind = np.array([k in drop for k in keyc])
    pred = ind & (df.game_date >= cut).values; truth = (df.flag == True).values & (df.game_date >= cut).values
    tp = int((pred & truth).sum()); log(f"UDFILTER|rule: drop cells with flag rate>={RULE_THR} (n_matched>=20), {len(drop)} cells | on 2026-27: truth flagged {int(truth.sum())}, rule-dropped {int(pred.sum())}, precision {tp/max(pred.sum(),1):.3f}, recall {tp/max(truth.sum(),1):.3f}")
    log(f"UDFILTER|pre-2026-10-20 legs {len(pre)}; removed by rule {int((ind & (df.game_date < cut).values).sum())}")
    A = df[df.flag != True].drop(columns=["nm", "bm", "lr", "flag"]).reset_index(drop=True)
    Bm = ~(ind & (df.game_date < cut).values) & (df.flag != True).values
    B = df[Bm].drop(columns=["nm", "bm", "lr", "flag"]).reset_index(drop=True)
    ra.write_table(conn, "x_atlas2_ud_filter", cell)
    for r in cell.sort_values("rate", ascending=False).head(25).itertuples():
        log(f"UDFILTER|cell {r.prop}|{r.side}|{r.line_type}|n={r.n} matched={r.nmatched} flagged={r.nflag} rate={r.rate} drop={r.rule_drop} pre_legs={r.pre_legs}")
    log(f"UDFILTER|legs A {len(A)} B {len(B)}")
    return {"A": A, "B": B}, cell

# ------------------------------------------------------------------ specs, weighted as-of qualification
def cum_excl(M): return np.cumsum(M, 1) - M

def spec_iter(u, ranks, F):
    def rk(key):
        if key not in ranks: ranks[key] = ra.rank_by(u, u.K[key], u.hre)
        return ranks[key]
    for key in PLAIN_KEYS:
        r = rk(key)
        for k in PLAIN_K: yield ("rank", key, f"top{k}", "all", "none", "", r <= k)
    fb = {}
    for fname, lab in F.items():
        for b in sorted({x for x in lab if x is not None}): fb[(fname, b)] = (lab == b)
    for key in XK:
        r = rk(key)
        for tkey in XTK:
            tr = np.nan_to_num(u.K[tkey], nan=-1.0)
            for th in XTH:
                for k in XKK:
                    base = (r <= k) & (tr >= th - 1e-9)
                    yield ("rankxtrail", key, f"top{k}", f"{tkey}>={th}", "none", "", base)
                    if th < 0.9:
                        for (fname, b), m in fb.items(): yield ("rankxtrail_enr", key, f"top{k}", f"{tkey}>={th}", fname, b, base & m)

class Comp:
    def __init__(s, u):
        s.u = u; s.bc = [(u.blk_day == b).astype(float) for b in range(4)]
        pst = ra.band_stats(u, np.ones(u.n, bool)); s.pst = pst
        s.PC = [cum_excl(pst["C"] * b[None, :]) for b in s.bc]; s.PS = [cum_excl(pst["S"] * b[None, :]) for b in s.bc]
        s.e1 = (u.blk_day == 1).astype(float)
        s.combos = [(w, m) for w in WSETS for m in MARGS]
        s.ls = {c: np.full(u.n, -np.inf) for c in s.combos}
    def update(s, st, mask, idx):
        u = s.u; C, S = st["C"], st["S"]
        ci = u.cellid[idx]; di = u.di[idx]
        Cb = [cum_excl(C * b[None, :])[ci, di] for b in s.bc]; Sb = [cum_excl(S * b[None, :])[ci, di] for b in s.bc]
        rawn = sum(Cb); n1 = (C @ s.e1)[ci]; s1 = (S @ s.e1)[ci]
        with np.errstate(all="ignore"): r1 = np.where(n1 > 0, s1 / n1 - 1, -9.0)
        bd = u.blk_day[di]
        PCi = [p[ci, di] for p in s.PC]; PSi = [p[ci, di] for p in s.PS]
        for wn, w in WSETS.items():
            wN = sum(w[b] * Cb[b] for b in range(4)); wS = sum(w[b] * Sb[b] for b in range(4))
            pN = sum(w[b] * PCi[b] for b in range(4)); pS = sum(w[b] * PSi[b] for b in range(4))
            with np.errstate(all="ignore"):
                pm = np.where(pN > 0, pS / pN, 1.0); sh = (wS + KSH * pm) / (wN + KSH) - 1.0
            for m in MARGS:
                q = (rawn >= N0) & (sh > m) & (bd >= 1) & ((bd < 2) | ((r1 > m) & (n1 >= N0)))
                cur = s.ls[(wn, m)][idx]; s.ls[(wn, m)][idx] = np.maximum(cur, np.where(q, sh, -np.inf))

def run_specs(u, F, do_rows, do_comp):
    pst = ra.band_stats(u, np.ones(u.n, bool)); parent = (pst["C"] @ u.BM, pst["S"] @ u.BM)
    ranks = {}; frames = []; agg = {}; comp = Comp(u) if do_comp else None; cells = np.array(u.cells)
    nspec = 0
    for fam, key, band, tb, feat, fbk, mask in spec_iter(u, ranks, F):
        idx = np.nonzero(mask)[0]
        if not len(idx): continue
        st = ra.band_stats(u, mask); nspec += 1
        if comp is not None: comp.update(st, mask, idx)
        if do_rows and fam != "rank":
            r = ra.band_rows(u, st, parent, 0.0)
            d = pd.DataFrame(r); d.insert(0, "cell", cells); d.insert(1, "family", fam); d.insert(2, "rank_key", key); d.insert(3, "band", band); d.insert(4, "tb", tb); d.insert(5, "feat", feat); d.insert(6, "fbucket", fbk)
            d = d[(d.n_s1.fillna(0) + d.n_s2.fillna(0)) >= ra.MINROW]
            if len(d):
                t = d[(d.n_s1 >= 30) & (d.n_s2 >= 10)]; a = agg.setdefault((fam, feat), [0, 0, 0]); a[0] += len(t); a[1] += int((t.flag == "POSITIVE-BOTH-SEASONS").sum()); a[2] += int((t.flag == "POSITIVE-CURRENT").sum())
                keep = d[d.flag != ""]
                if len(keep): frames.append(keep)
        if nspec % 500 == 0: log(f"specs {nspec} done")
    A = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if len(A):
        A.insert(0, "app", APP); A[["prop", "side", "line_type"]] = A.cell.str.split("|", expand=True); A = A.drop(columns=["cell"])
    return A, agg, comp

# ------------------------------------------------------------------ composition
def metrics2(pnl, cnt, u):
    test = u.blk_day >= 1; act = (cnt > 0) & test
    ho = act & (u.dord >= HO0.toordinal()); dev = act & ~ho
    d = {}
    def roi(m):
        m = m & act; c = cnt[m].sum(); return (pnl[m].sum() / c * 100) if c else np.nan
    d["slips_day"] = cnt[act].sum() / max(act.sum(), 1); d["days"] = int(act.sum())
    d["roi_all"] = roi(act); d["roi_dev"] = roi(dev); d["roi_ho"] = roi(ho); d["ho_days"] = int(ho.sum()); d["ho_slips"] = int(cnt[ho].sum())
    d["roi_s1"] = roi(dev & (u.blk_day == 1)); d["roi_s2"] = roi(dev & (u.blk_day >= 2)); d["roi_post"] = roi(dev & (u.blk_day == 3))
    d["days_s1"] = int((dev & (u.blk_day == 1)).sum()); d["days_s2"] = int((dev & (u.blk_day >= 2)).sum())
    x = pnl[act]
    if len(x):
        d["lose_day_pct"] = 100.0 * (x < 0).mean(); cs = np.cumsum(x); pk = np.maximum.accumulate(np.r_[0.0, cs])[1:]
        d["max_dd"] = float((pk - cs).max()); run = bst = 0; uw = uwb = 0
        for v, c, p in zip(x, cs, pk):
            run = run + 1 if v < 0 else 0; bst = max(bst, run)
            uw = uw + 1 if c < p - 1e-9 else 0; uwb = max(uwb, uw)
        d["lose_run"] = bst; d["drought"] = uwb; d["worst_day"] = float(x.min()); d["units"] = float(x.sum())
    return d

def compose2(u, comp, ver):
    team = u.team; ltarr = u.df.line_type.values; res = []
    ltsets = [("RL", ["regular", "lower_payout"]), ("ALL", None)] if APP == "underdog" else [("REG", ["regular"])]
    mm = (u.mult / 1.7857) if APP == "underdog" else ((u.mult / ra.CP) if APP in ("sleeper", "fliff") else np.ones(u.n))
    mmwk = u.K["hre"] * u.mult
    tday = u.blk_day[u.di] >= 1
    for (wn, mg), ls in comp.ls.items():
        for rv in ("sh", "mmw"):
            keyv = np.where(np.isfinite(ls), ls if rv == "sh" else mmwk, -1e9)
            for lname, lts in ltsets:
                m = np.isfinite(ls) & tday & u.has_team & (np.isin(ltarr, lts) if lts else True)
                nl = np.bincount(u.di[m], minlength=u.ND); avg = nl[nl > 0].mean() if (nl > 0).any() else 0
                if avg < 2: continue
                idx = np.nonzero(m)[0]; order = np.lexsort((u.pid[idx], -keyv[idx], u.di[idx])); idx = idx[order]
                dd = u.di[idx]; bounds = np.searchsorted(dd, np.arange(u.ND + 1))
                for size in (2, 3, 4, 5, 6):
                    H = np.full((u.ND, 30), np.nan); MA = np.ones((u.ND, 30)); MW = np.ones((u.ND, 30))
                    for d in range(u.ND):
                        if u.blk_day[d] < 1: continue
                        a, b = bounds[d], bounds[d + 1]
                        if b - a < size: continue
                        cands = [(int(u.pid[i]), team[i], u.won[i], mm[i]) for i in idx[a:b][:70]]
                        slips = ra.build_day(cands, size)
                        for j, s_ in enumerate(slips):
                            H[d, j] = sum(c[2] for c in s_); MA[d, j] = float(np.prod([c[3] for c in s_])); MW[d, j] = float(np.prod([c[3] for c in s_ if c[2] > 0]))
                    pres = ~np.isnan(H)
                    if pres.sum() < 50: continue
                    Hh = np.nan_to_num(H)
                    for struct in ("P", "F"):
                        if size == 2 and struct == "F": continue
                        if size >= 3 and struct == "P" and APP == "underdog": continue
                        if APP == "betr" and struct == "F": continue
                        pr = ra.pay_vec(APP, size, struct, Hh, MA, MW)
                        if pr is None: continue
                        pr = np.where(pres, pr, 0.0); cp = np.cumsum(pr, 1); cc = np.cumsum(pres, 1).astype(float)
                        for ns in NSL:
                            pnl = cp[:, ns - 1]; cnt = cc[:, ns - 1]
                            if (cnt > 0).sum() < 40: continue
                            r = metrics2(pnl, cnt, u); r.update(app=APP, ver=ver, wset=wn, marg=mg, rv=rv, lts=lname, size=size, struct=f"{struct}{size}", ns=ns); res.append(r)
        log(f"compose ver={ver} combo {wn}/{mg} done, configs {len(res)}")
    return pd.DataFrame(res)

BUCKETS = [(0, 2), (2, 6), (6, 12), (12, 31)]
def bucket_of(v):
    for lo, hi in BUCKETS:
        if lo <= v < hi: return f"{lo}-{hi}"
    return "31+"
def deflate(R, nulls):
    """Placebo = the SAME search (same weights/margins/rank variants/sizes/ns) run on label-shuffled results (cell-day shuffle, NSEEDS seeds), same slips/day bucket, same days_s2>=15 filter.
    null_mean = no-skill baseline (negative: house edge). defl_roi = roi_dev - (null_best - null_mean) = expected forward ROI if the whole edge were best-of-N luck (conservative).
    excess_best = roi_dev - null_best (>0 = beats the best placebo config). p_null = share of placebo configs with roi_dev >= this config."""
    if not len(R): return R
    R = R.copy(); R["bucket"] = [bucket_of(v) for v in R.slips_day]
    for c in ("null_best", "null_mean", "null_p95", "defl_roi", "excess_best", "p_null"): R[c] = np.nan
    R["n_null"] = 0
    ne = [n for n in nulls if len(n)]
    if not ne: return R
    N = pd.concat(ne, ignore_index=True); N = N[N.days_s2 >= 15].copy(); N["bucket"] = [bucket_of(v) for v in N.slips_day]
    for bk in R.bucket.unique():
        nb = N[N.bucket == bk]; m = (R.bucket == bk).values
        if not len(nb): continue
        srt = np.sort(nb.roi_dev.dropna().values)
        if not len(srt): continue
        best, mean = float(srt[-1]), float(srt.mean())
        R.loc[m, "null_best"] = best; R.loc[m, "null_mean"] = mean; R.loc[m, "null_p95"] = float(np.quantile(srt, 0.95)); R.loc[m, "n_null"] = len(srt)
        R.loc[m, "defl_roi"] = R.loc[m, "roi_dev"] - (best - mean); R.loc[m, "excess_best"] = R.loc[m, "roi_dev"] - best
        R.loc[m, "p_null"] = 1 - np.searchsorted(srt, R.loc[m, "roi_dev"].values, side="left") / len(srt)
    return R

# ------------------------------------------------------------------ depth + gates
def depth_gates(conn, Aenr):
    cols = "prop, side, line_type, family, rank_key, band, tb, n_s1, n_s2, n_post, n_p, roi_s1, roi_s2, roi_post, roi_p, roi_p_shr, roi_w, wf_n_s2, wf_roi_s2, flag"
    S = pd.DataFrame(conn.execute(f"select {cols} from nba_research.x_atlas_bands where app=%s and family in ('rank','trailrank','rankxtrail') and band like 'top%%'", (APP,)).fetchall(), columns=[c.strip() for c in cols.split(",")])
    S["feat"] = "none"; S["fbucket"] = ""
    for c in S.columns:
        if c not in ("prop", "side", "line_type", "family", "rank_key", "band", "tb", "flag", "feat", "fbucket"): S[c] = pd.to_numeric(S[c], errors="coerce")
    E = Aenr[[c for c in S.columns if c in Aenr.columns]].copy() if len(Aenr) else pd.DataFrame(columns=S.columns)
    B = pd.concat([S, E], ignore_index=True); B = B[B.band.str.startswith("top")].copy()
    B["k"] = B.band.str[3:].astype(int)
    rows = []
    for key, g in B.groupby(["prop", "side", "line_type", "family", "rank_key", "tb", "feat", "fbucket"], sort=False):
        g = g.sort_values("k"); ok = g[(g.roi_p > 0) & (g.n_p >= 50)]; both = g[g.flag == "POSITIVE-BOTH-SEASONS"]
        contig = 0 if key[6] == "none" else -1  # -1 = not defined (negative enriched rows are not stored)
        if key[6] == "none":
            for r in g.itertuples():
                if r.roi_p >= -0.02: contig = r.k
                else: break
        cand = g[g.n_p >= 60]
        if len(cand):
            b = cand.sort_values("roi_p_shr", ascending=False).iloc[0]
            bk, bn, b1, b2, bp, bs, bw, wfn, wfr = int(b.k), b.n_p, b.roi_s1, b.roi_s2, b.roi_post, b.roi_p_shr, b.roi_w, b.wf_n_s2, b.wf_roi_s2
        else: bk = bn = b1 = b2 = bp = bs = bw = wfn = wfr = np.nan
        rows.append(dict(app=APP, prop=key[0], side=key[1], line_type=key[2], family=key[3], rank_key=key[4], tb=key[5], feat=key[6], fbucket=key[7],
                         depth_pos=int(ok.k.max()) if len(ok) else 0, depth_both=int(both.k.max()) if len(both) else 0, depth_contig=int(contig),
                         best_k=bk, best_n=bn, best_roi_s1=b1, best_roi_s2=b2, best_roi_post=bp, best_roi_shr=bs, best_roi_w=bw, best_wf_n=wfn, best_wf_roi=wfr, n_bands=len(g)))
    DP = pd.DataFrame(rows)
    G = B[(B.flag == "POSITIVE-BOTH-SEASONS") & (B.n_p >= 60) & (B.roi_p_shr > 0)].copy()
    G["status"] = np.where((G.n_p >= 100) & (G.wf_roi_s2 > 0) & (G.wf_n_s2 >= 20) & ((G.roi_post > 0) | (G.n_post.fillna(0) < 10)), "SHADOW-A", "SHADOW-B")
    G = G.sort_values("roi_p_shr", ascending=False)
    G["rk_in_cell"] = G.groupby(["prop", "side", "line_type"]).cumcount() + 1
    G = G[G.rk_in_cell <= 5].copy(); G.insert(0, "app", APP)
    return DP, G.drop(columns=["k"])

# ------------------------------------------------------------------ main
def process(df, g, T, gm, seed=None, F=None, team=None, do_rows=True, do_comp=True):
    u = ra.build_universe(df, g, won_override=seed)
    if F is None:
        F, team = features(u, g, T, gm)
    u.team = team; u.has_team = pd.notna(team)
    u.dord = np.array([d.toordinal() for d in u.dates])
    log(f"universe {APP} seed={seed}: legs {u.n} cells {u.ncell} days {u.ND}")
    A, agg, comp = run_specs(u, F, do_rows, do_comp)
    return u, F, team, A, agg, comp

def main():
    conn = None
    if not SYNTH:
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    versions, _ = prep_versions(conn)
    g = load_log2(conn); log(f"gamelog rows {len(g)}")
    T, gm = team_tables(g); log(f"team table rows {len(T)}")
    allA = []; allR = []; allN = []; null_rows = []; strat_null = []
    for ver, df in versions.items():
        log(f"=== version {ver}: {len(df)} legs, {df.game_date.nunique()} days")
        u, F, team, A, agg, comp = process(df, g, T, gm, None, do_rows="enrich" in DO, do_comp="compose" in DO)
        for fn, lab in F.items():
            vc = pd.Series(lab).value_counts(); log(f"FEATURE|{ver}|{fn}|" + "|".join(f"{k}={v}" for k, v in vc.items()))
        nulls = []; nagg = []
        for sd in range(NSEEDS):
            un, _, _, _, ag, cn = process(df, g, T, gm, 7 + sd, F=F, team=team, do_rows="enrich" in DO, do_comp="compose" in DO)
            nagg.append(ag)
            if cn is not None: nulls.append(compose2(un, cn, ver))
            del un, cn; gc.collect()
        if "enrich" in DO and len(A):
            A.insert(1, "ver", ver); allA.append(A)
            for (fam, feat), (t, b, c) in sorted(agg.items()):
                nt = np.mean([a.get((fam, feat), [0, 0, 0])[0] for a in nagg]) if nagg else np.nan; nb = np.mean([a.get((fam, feat), [0, 0, 0])[1] for a in nagg]) if nagg else np.nan
                rr = b / max(t, 1); nr = nb / max(nt, 1) if nagg else np.nan
                null_rows.append(dict(app=APP, ver=ver, family=fam, feat=feat, tested_real=t, both_real=b, cur_real=c, rate_real=rr, tested_null=nt, both_null=nb, rate_null=nr, lift=(rr / nr if nr and nr > 0 else np.nan)))
                log(f"ENRICHNULL|{APP}|{ver}|{fam}|{feat}|tested {t} both {b} ({100*rr:.2f}%) | null tested {nt:.0f} both {nb:.1f} ({100*nr:.2f}%) lift {rr/nr if nr else float('nan'):.2f}")
            top = A[(A.flag == "POSITIVE-BOTH-SEASONS") & (A.n_p >= 100) & (A.roi_p_shr > 0.03)].sort_values("roi_p_shr", ascending=False).head(40)
            for r in top.itertuples():
                log(f"BAND2|{APP}|{ver}|{r.prop}|{r.side}|{r.line_type}|{r.rank_key}|{r.band}|{r.tb}|{r.feat}={r.fbucket}|n_s1={r.n_s1:.0f} roi_s1={r.roi_s1:+.3f}|n_s2={r.n_s2:.0f} roi_s2={r.roi_s2:+.3f} post={r.roi_post:+.3f}|shr={r.roi_p_shr:+.3f}|wf_s2 n={r.wf_n_s2:.0f} roi={r.wf_roi_s2:+.3f}")
        if "compose" in DO and comp is not None:
            R = compose2(u, comp, ver); R = deflate(R, nulls)
            allR.append(R)
            for i, n_ in enumerate(nulls):
                if len(n_):
                    n_ = n_.assign(ver=ver, seed=i); allN.append(n_[["app", "ver", "seed", "wset", "marg", "rv", "lts", "struct", "ns", "slips_day", "days_s2", "roi_all", "roi_dev", "roi_s1", "roi_s2", "lose_run", "max_dd"]])
            log(f"COMPOSE|{APP}|{ver}|configs {len(R)}")
    if allA:
        Aall = pd.concat(allA, ignore_index=True)
        ra.write_table(conn, "x_atlas2_bands", Aall); ra.write_table(conn, "x_atlas2_enrich_null", pd.DataFrame(null_rows))
        Aref = Aall[Aall.ver == ("B" if "B" in versions else "A")]
        DP, G = depth_gates(conn, Aref) if not SYNTH else (pd.DataFrame(), pd.DataFrame(columns=["status"]))
        ra.write_table(conn, "x_atlas2_depth", DP); ra.write_table(conn, "x_atlas2_gates", G)
        log(f"DEPTH|{APP}|rows {len(DP)} gates {len(G)} (SHADOW-A {int((G.status=='SHADOW-A').sum())})")
        for r in (G[G.status == "SHADOW-A"].sort_values("roi_p_shr", ascending=False).head(30).itertuples() if len(G) else []):
            log(f"GATE|{APP}|{r.prop}|{r.side}|{r.line_type}|{r.family}|{r.rank_key}|{r.band}|{r.tb}|{r.feat}={r.fbucket}|n={r.n_p:.0f} roi_s1={r.roi_s1:+.3f} roi_s2={r.roi_s2:+.3f} shr={r.roi_p_shr:+.3f} wf_s2 n={r.wf_n_s2:.0f} roi={r.wf_roi_s2:+.3f}")
    if allR:
        R = pd.concat(allR, ignore_index=True); ra.write_table(conn, "x_atlas2_strategies", R)
        if allN: ra.write_table(conn, "x_atlas2_strat_null", pd.concat(allN, ignore_index=True))
        R["both"] = (R.roi_s1 > 0) & (R.roi_s2 > 0)
        for ver, Rv in R.groupby("ver"):
            for bk, x in Rv.groupby("bucket"):
                y = x[x.both & (x.days_s2 >= 15)].sort_values("roi_dev", ascending=False).head(8)
                log(f"STRAT|{APP}|{ver}|slips/day {bk}: configs {len(x)} both-seasons-positive {int(x.both.sum())}")
                for r in y.itertuples():
                    log(f"STRATROW|{APP}|{ver}|{bk}|{r.wset}|m{r.marg}|{r.rv}|{r.lts}|{r.struct}|ns{r.ns}|sd={r.slips_day:.1f}|days={r.days}|roi_all={r.roi_all:+.1f}|dev={r.roi_dev:+.1f}|s1={r.roi_s1:+.1f}|s2={r.roi_s2:+.1f}|post={r.roi_post:+.1f}|ho={r.roi_ho:+.1f}({r.ho_days}d)|defl={getattr(r,'defl_roi',float('nan')):+.1f}|xs={getattr(r,'excess_best',float('nan')):+.1f}|p={getattr(r,'p_null',float('nan')):.3f}|lose%={r.lose_day_pct:.0f}|run={r.lose_run}|drought={r.drought}|dd={r.max_dd:.0f}")
    log("DONE")

if __name__ == "__main__":
    main()
