#!/usr/bin/env python3
"""RESEARCH (read-only on production; writes ONLY nba_research.x_atlas_*) - PHASE-1 BAND ATLAS + PHASE-2 bottom-up composition.
Owner directive 2026-12-17 (+additions): every rank x every prop line evaluated INDIVIDUALLY, find each prop line's 'top', KEEP all positive / near-breakeven bands.
Env: APP=underdog|prizepicks|sleeper|fliff|betr  STAGE=atlas,compose  PERM=1 (also run label-shuffled null for false-positive rates)  SYNTH=1 (offline self-test, no DB)
Table nba_research.x_atlas_bands (one row per app x prop x side x line_type x family x rank_key x band x trailing bucket), x_atlas_summary, x_atlas_strategies, x_atlas_null.
Definitions (all real legs from nba_research.legs_graded, playoffs/play-in skipped by date window, voids are absent from legs_graded):
  leg value = won*mult ; leg ROI = mean(value)-1 ; be = mean(1/mult) ; blocks: s0=2024-25, s1=2025-26, pre=2026-27 before 2026-11-07 (W_PRE), post=on/after 2026-11-07 (W_POST), s2=pre+post.
  season weights W: post 1, pre .25, last(s1) .25, old(s0) .1 -> roi_w.  shrink: (S+K*parent_mean)/(N+K), parent = same cell, all legs, same block, K=40.
  as-of (walk-forward) = day t band-cell is kept iff prior cumulative n>=30 and prior ROI>margin, and for t in 2026-27 also full 2025-26 ROI>margin (both-seasons rule); wf_* = realised ROI of kept legs.
  flags: POSITIVE-BOTH-SEASONS (roi_s1>0 & roi_s2>0, n_s1>=30, n_s2>=10) | POSITIVE-CURRENT (roi_s2>0,n_s2>=12) | NEAR-BREAKEVEN (pooled s1+s2 ROI within [-1.96se,0), n>=30).
"""
import os, sys, re, time, math, unicodedata, datetime as dt, collections, json
import numpy as np, pandas as pd

APP = os.environ.get("APP", "underdog"); STAGES = os.environ.get("STAGE", "atlas,compose").split(","); DOPERM = os.environ.get("PERM", "1") == "1"
SYNTH = bool(os.environ.get("SYNTH")); NSEED = int(os.environ.get("SEED", "7")); MARG_LIST = [0.0, 0.05]
D = dt.date
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:7.0f}s]", *a, flush=True)

LAD = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30, 50]
SLC = [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 8), (9, 12), (13, 20), (21, 35), (36, 60), (61, 120)]
RANK_KEYS = ["hre", "hp", "sc", "hrd", "roi", "rfl", "sroi", "mmw", "edge", "cal", "calmm", "hpmm"]
TRAIL_KEYS = ["tr3", "tr5", "tr10", "tr20", "trsw", "gl3", "gl5", "gl10", "gl20"]
THR = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
XKEYS = ["hre", "mmw", "sroi", "hp", "cal"]; XLAD = [3, 5, 10, 20]; XTR = [("tr10", [0.6, 0.8]), ("gl10", [0.6, 0.8])]
COMP_KEYS = ["hre", "mmw", "sroi", "hp", "sc", "cal", "tr10", "gl10"]
WB = np.array([0.1, 0.25, 0.25, 1.0])  # blocks s0, s1, pre, post
N0, K_SHR, MINROW = 30, 40.0, 10
CP, SLB, BETR = 1.788, {2: 1.0, 3: 1.0797, 4: 1.102}, {2: 3.0, 3: 6.0, 4: 10.0}
DER_MULT = {"sleeper": CP, "fliff": CP, "betr": math.sqrt(3.0)}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
UDF = {3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}, 5: {5: 10.0, 4: 2.5}, 6: {6: 25.0, 5: 2.6, 4: 0.25}}
PROP2MKT = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes", "steals": "player_steals",
            "blocks": "player_blocks", "stocks": "player_blocks_steals", "pra": "player_points_rebounds_assists", "pts_reb": "player_points_rebounds",
            "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists", "points_q1": "player_points_q1", "rebounds_q1": "player_rebounds_q1",
            "assists_q1": "player_assists_q1", "points_h1": "player_points_h1", "pra_h1": "player_1h_pts_+_rebs_+_asts", "fantasy_score": "player_fantasy_points",
            "double_double": "player_to_record_a_double_double", "triple_double": "player_to_record_a_triple_double"}
STATF = {"points": lambda g: g.pts, "rebounds": lambda g: g.reb, "assists": lambda g: g.ast, "threes_made": lambda g: g.fg3m, "steals": lambda g: g.stl,
         "blocks": lambda g: g.blk, "turnovers": lambda g: g.tov, "stocks": lambda g: g.stl + g.blk, "pra": lambda g: g.pts + g.reb + g.ast,
         "pts_reb": lambda g: g.pts + g.reb, "pts_ast": lambda g: g.pts + g.ast, "reb_ast": lambda g: g.reb + g.ast}

def norm(n):
    n = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", n)
    return re.sub(r"[^a-z0-9]", "", n)

# ---------------------------------------------------------------- data
COLS = "game_date, player_id, prop, line, side, line_type, hit_prob, score_certified, hit_rate_est, hit_rate_d, roi, roi_floor, score_roi, breakeven, mult, won"
def fetch(conn, app):
    cur = conn.execute(f"select {COLS} from nba_research.legs_graded where app=%s and hit_rate_est is not null and won is not null and mult is not null", (app,))
    df = pd.DataFrame(cur.fetchall(), columns=[c.strip() for c in COLS.split(",")])
    for c in df.columns:
        if c not in ("game_date", "player_id", "prop", "side", "line_type"): df[c] = pd.to_numeric(df[c], errors="coerce").astype("float64")
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.date
    df["player_id"] = df["player_id"].astype(str).str.replace("nba_", "", regex=False)
    return df

def skip_window(d):
    return (D(2025, 4, 14) <= d < D(2025, 10, 1)) or (D(2026, 4, 13) <= d < D(2026, 10, 1))

def synth():
    rng = np.random.default_rng(1); rows = []
    days = [D(2024, 10, 22) + dt.timedelta(days=i) for i in range(0, 760)]
    days = [d for d in days if not (D(2025, 4, 1) <= d < D(2025, 10, 20)) and not (D(2026, 4, 1) <= d < D(2026, 10, 20)) and d < D(2026, 12, 17) and d.day % 3]
    for d in days:
        for pid in range(60):
            for prop in ("points", "rebounds", "assists"):
                for side in ("Over", "Under"):
                    lt = "regular" if (pid % 3) else "lower_payout"
                    h = rng.uniform(0.35, 0.75); mult = 1.7857 if lt == "regular" else 1.6
                    rows.append((d, str(pid), prop, 10.5, side, lt, h + rng.normal(0, .02), h * 10, h, h, 0.0, 0.0, h * mult - 1, 1 / mult, mult, int(rng.random() < h - 0.03)))
    df = pd.DataFrame(rows, columns=[c.strip() for c in COLS.split(",")])
    return df

def prep_universe(conn):
    if SYNTH:
        df = synth(); df["src"] = "native"; return df
    df = fetch(conn, APP if APP in ("underdog", "prizepicks", "sleeper", "fliff") else "__none__")
    df["src"] = "native"
    if APP in DER_MULT:
        pp = fetch(conn, "prizepicks"); pp = pp[pp.line_type == "regular"].copy()
        nat0 = df.game_date.min() if len(df) else None
        if nat0 is not None: pp = pp[pp.game_date < nat0]
        pp["mult"] = DER_MULT[APP]; pp["breakeven"] = 1.0 / DER_MULT[APP]; pp["src"] = "derived"
        df = pd.concat([df, pp], ignore_index=True)
    df = df[[not skip_window(d) for d in df.game_date]].copy()
    df = df.drop_duplicates(["game_date", "player_id", "prop", "line", "side", "line_type"])
    if APP == "underdog":  # placeable-only (2026-27 only: nba_market.ud_line_flags starts 2026-10-20; earlier seasons cannot be verified)
        names = {pid.replace("nba_", ""): nm for pid, nm in conn.execute("select player_id, full_name from nba_ref.players")}
        fl = pd.DataFrame(conn.execute("""select game_date, player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
            select game_date, player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by game_date, player, base_market, line) mx
            from nba_market.ud_line_flags) t where fetched_at=mx group by 1,2,3,4""").fetchall(), columns=["game_date", "pl", "bm", "line", "pm", "hide"])
        fl["nm"] = fl.pl.map(norm); fl["lr"] = pd.to_numeric(fl.line).round(2); fl["flag"] = fl.pm | fl.hide
        fl = fl.groupby(["game_date", "nm", "bm", "lr"], as_index=False).flag.max()
        fl["game_date"] = pd.to_datetime(fl.game_date).dt.date
        df["nm"] = df.player_id.map(lambda p: norm(names.get(p, ""))); df["bm"] = df.prop.map(PROP2MKT); df["lr"] = df.line.round(2)
        df = df.merge(fl, on=["game_date", "nm", "bm", "lr"], how="left")
        nflag = int((df.flag == True).sum()); nunv = int(((df.flag.isna()) & (df.game_date >= D(2026, 10, 20))).sum())
        log(f"UD placeable: removed {nflag} prediction/hidden legs (2026-27 only); unverifiable 2026-27 legs kept: {nunv}; pre-2026-10-20 legs cannot be verified (no flag history)")
        df = df[df.flag != True].drop(columns=["nm", "bm", "lr", "flag"])
    return df.reset_index(drop=True)

def load_gamelog(conn):
    if SYNTH:
        rng = np.random.default_rng(2); rows = []
        for pid in range(60):
            for i in range(0, 760, 2):
                d = D(2024, 10, 22) + dt.timedelta(days=i)
                rows.append((str(pid), d, "T%d" % (pid % 10), 30.0, *rng.integers(0, 20, 7)))
        return pd.DataFrame(rows, columns=["pid", "game_date", "team_id", "min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"])
    g = pd.DataFrame(conn.execute("""select replace(player_id,'nba_',''), game_date, team_id, min, pts, reb, ast, fg3m, stl, blk, tov from nba_stats.player_game_log
        where game_date>=date '2024-09-01' and min is not null and min>0""").fetchall(), columns=["pid", "game_date", "team_id", "min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"])
    g["game_date"] = pd.to_datetime(g.game_date).dt.date
    for c in ["min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]: g[c] = pd.to_numeric(g[c], errors="coerce").astype("float64")
    return g.drop_duplicates(["pid", "game_date"])

# ---------------------------------------------------------------- features
def block_of(d):
    return 0 if d < D(2025, 7, 1) else (1 if d < D(2026, 7, 1) else (2 if d < D(2026, 11, 7) else 3))

def roll_prior(gcode, v, w, N, minp):
    """rolling mean of the previous N rows inside each group (rows sorted by group then time); w=None -> plain mean, else weighted by w."""
    n = len(v); i = np.arange(n)
    first = np.zeros(n, bool); first[0] = True; first[1:] = gcode[1:] != gcode[:-1]
    start = np.maximum.accumulate(np.where(first, i, 0))
    lo = np.maximum(start, i - N); cnt = i - lo
    ww = np.ones(n) if w is None else w
    cs = np.r_[0.0, np.cumsum(v * ww)]; cw = np.r_[0.0, np.cumsum(ww)]
    num = cs[i] - cs[lo]; den = cw[i] - cw[lo]
    out = np.where((cnt >= minp) & (den > 0), num / np.where(den > 0, den, 1), np.nan)
    return out

def add_trailing(df, won):
    """prior (strictly earlier days) on-board leg hit rate of the same player/prop/side (any line/line_type), last N appearance-days, plus season-weighted."""
    t = pd.DataFrame({"pid": df.player_id.values, "prop": df.prop.values, "side": df.side.values, "di": df.di.values, "won": won, "bw": WB[df.blk.values]})
    day = t.groupby(["pid", "prop", "side", "di"], sort=True).agg(w=("won", "mean"), bw=("bw", "first")).reset_index()
    gc = day.groupby(["pid", "prop", "side"], sort=False).ngroup().values
    # day is sorted by pid,prop,side,di so groups are contiguous
    v = day.w.values; bw = day.bw.values
    out = {"tr3": roll_prior(gc, v, None, 3, 3), "tr5": roll_prior(gc, v, None, 5, 5), "tr10": roll_prior(gc, v, None, 10, 6), "tr20": roll_prior(gc, v, None, 20, 10),
           "trsw": roll_prior(gc, v, bw, 20, 6)}
    m = pd.DataFrame(out); m["pid"] = day.pid.values; m["prop"] = day.prop.values; m["side"] = day.side.values; m["di"] = day.di.values
    r = t[["pid", "prop", "side", "di"]].merge(m, on=["pid", "prop", "side", "di"], how="left")
    return {k: r[k].values for k in out}

def add_gamelog_trail(df, g):
    """share of the player's previous N games (strictly before the leg date) that would have won this leg's side/line (pushes neutral); NaN if prop unsupported or <min games."""
    res = {k: np.full(len(df), np.nan) for k in ("gl3", "gl5", "gl10", "gl20")}
    if g is None or not len(g): return res
    g = g.sort_values(["pid", "game_date"]).reset_index(drop=True)
    pcodes, pu = pd.factorize(g.pid); gday = np.array([x.toordinal() for x in g.game_date]); gkey = pcodes.astype(np.int64) * 100000 + (gday - 700000)
    pmap = {p: i for i, p in enumerate(pu)}
    dpid = df.player_id.map(pmap); okp = dpid.notna().values
    ldate = np.array([x.toordinal() for x in df.game_date]) - 700000
    lkey = np.where(okp, dpid.fillna(0).astype(np.int64).values * 100000 + ldate, 0)
    pos_all = np.searchsorted(gkey, lkey, side="left"); pstart_all = np.searchsorted(gkey, np.where(okp, dpid.fillna(0).astype(np.int64).values * 100000, 0), side="left")
    for prop, fn in STATF.items():
        idx = np.nonzero((df.prop.values == prop) & okp)[0]
        if not len(idx): continue
        stat = fn(g).values.astype(np.float64); N = 20
        pos = pos_all[idx]; st = pstart_all[idx]
        mat = pos[:, None] - np.arange(1, N + 1)[None, :]; valid = mat >= st[:, None]
        sv = stat[np.clip(mat, 0, len(stat) - 1)]
        line = df.line.values[idx][:, None]; over = (df.side.values[idx] == "Over")[:, None]
        win = np.where(over, sv > line, sv < line) & valid; los = np.where(over, sv < line, sv > line) & valid
        for Nn, mn in ((3, 3), (5, 5), (10, 6), (20, 10)):
            w_ = win[:, :Nn].sum(1); l_ = los[:, :Nn].sum(1); v_ = valid[:, :Nn].sum(1)
            res[f"gl{Nn}"][idx] = np.where((v_ >= mn) & (w_ + l_ > 0), w_ / np.maximum(w_ + l_, 1), np.nan)
    return res

def add_cal(df, won, cellid):
    bn = np.floor(df.hit_rate_est.values / 0.025).astype(np.int64)
    t = pd.DataFrame({"g": cellid.astype(np.int64) * 1000 + bn + 100, "di": df.di.values, "won": won})
    a = t.groupby(["g", "di"]).won.agg(["size", "sum"]).reset_index()
    a["cn"] = a.groupby("g")["size"].cumsum() - a["size"]; a["cw"] = a.groupby("g")["sum"].cumsum() - a["sum"]
    m = t[["g", "di"]].merge(a[["g", "di", "cn", "cw"]], on=["g", "di"], how="left")
    center = (bn + 0.5) * 0.025; K = 25.0
    return ((m.cw.values + K * center) / (m.cn.values + K))

class U:  # universe arrays
    pass

def build_universe(df, g, won_override=None):
    u = U()
    dates = sorted(df.game_date.unique()); u.dates = dates; u.ND = len(dates); dmap = {d: i for i, d in enumerate(dates)}
    df = df.copy(); df["di"] = df.game_date.map(dmap).values; df["blk"] = [block_of(d) for d in df.game_date]
    cellkey = df.prop + "|" + df.side + "|" + df.line_type
    cnt = cellkey.value_counts(); keep = cnt[cnt >= 200].index
    df = df[cellkey.isin(keep)].reset_index(drop=True); cellkey = df.prop + "|" + df.side + "|" + df.line_type
    df = df.sort_values(["di", "player_id"], kind="stable").reset_index(drop=True); cellkey = df.prop + "|" + df.side + "|" + df.line_type
    u.cellid, u.cells = pd.factorize(cellkey); u.ncell = len(u.cells); u.cellid = u.cellid.astype(np.int64)
    u.df = df; u.n = len(df)
    u.di = df.di.values.astype(np.int64); u.blk = df.blk.values
    u.blk_day = np.array([block_of(d) for d in dates])
    u.cd = u.cellid * u.ND + u.di
    u.mult = df.mult.values; u.pid = pd.factorize(df.player_id)[0]
    u.won = df.won.values.astype(np.float64)
    if won_override is not None:
        o1 = np.argsort(u.cd, kind="stable"); rng = np.random.default_rng(won_override); o2 = np.lexsort((rng.random(u.n), u.cd))
        w2 = np.empty(u.n); w2[o1] = u.won[o2]; u.won = w2
    u.val = u.won * u.mult; u.val2 = u.won * u.mult ** 2; u.invm = 1.0 / u.mult
    u.BM = np.zeros((u.ND, 4)); u.BM[np.arange(u.ND), u.blk_day] = 1.0
    hre = df.hit_rate_est.values; K = {}
    K["hre"] = hre; K["hp"] = df.hit_prob.values; K["sc"] = df.score_certified.values; K["hrd"] = df.hit_rate_d.values; K["roi"] = df.roi.values
    K["rfl"] = df.roi_floor.values; K["sroi"] = df.score_roi.values; K["mmw"] = hre * u.mult; K["edge"] = hre - df.breakeven.values; K["hpmm"] = df.hit_prob.values * u.mult
    cal = add_cal(df, u.won, u.cellid); K["cal"] = cal; K["calmm"] = cal * u.mult
    tr = add_trailing(df, u.won); K.update(tr)
    gl = add_gamelog_trail(df, g); K.update(gl)
    u.K = K; u.hre = hre
    return u

def rank_by(u, key, tie):
    ok = ~np.isnan(key); k = np.where(ok, key, -np.inf)
    order = np.lexsort((u.pid, -np.where(np.isnan(tie), -1e9, tie), -k, u.cd))
    cds = u.cd[order]; start = np.ones(u.n, bool); start[1:] = cds[1:] != cds[:-1]
    first = np.maximum.accumulate(np.where(start, np.arange(u.n), 0))
    rk = np.empty(u.n, np.int64); rk[order] = np.arange(u.n) - first + 1
    rk[~ok] = 10 ** 6
    return rk

# ---------------------------------------------------------------- band statistics
def band_stats(u, mask, want_qual=None):
    idx = u.cd[mask]
    if idx.size == 0: return None
    L = u.ncell * u.ND
    C = np.bincount(idx, minlength=L).reshape(u.ncell, u.ND).astype(np.float64)
    W = np.bincount(idx, weights=u.won[mask], minlength=L).reshape(u.ncell, u.ND)
    S = np.bincount(idx, weights=u.val[mask], minlength=L).reshape(u.ncell, u.ND)
    S2 = np.bincount(idx, weights=u.val2[mask], minlength=L).reshape(u.ncell, u.ND)
    B = np.bincount(idx, weights=u.invm[mask], minlength=L).reshape(u.ncell, u.ND)
    return dict(C=C, W=W, S=S, S2=S2, B=B)

def asof_qual(u, st, marg):
    C, S = st["C"], st["S"]
    cumC = np.cumsum(C, 1) - C; cumS = np.cumsum(S, 1) - S
    with np.errstate(all="ignore"): pr = cumS / cumC - 1
    e1 = (u.blk_day == 1).astype(float); n1 = C @ e1; s1 = S @ e1
    with np.errstate(all="ignore"): r1 = s1 / n1 - 1
    q = (cumC >= N0) & (pr > marg) & (u.blk_day[None, :] >= 1)
    q &= ((u.blk_day[None, :] < 2) | ((r1 > marg) & (n1 >= N0))[:, None])
    return q

def band_rows(u, st, parent, marg=0.0):
    """-> dict of per-cell arrays."""
    BM = u.BM; out = {}
    CB = st["C"] @ BM; WBk = st["W"] @ BM; SB = st["S"] @ BM; S2B = st["S2"] @ BM; BB = st["B"] @ BM
    PC, PS = parent  # (ncell,4)
    names = ["s0", "s1", "pre", "post"]
    def comb(a, idxs): return a[:, idxs].sum(1)
    blocks = {"s0": [0], "s1": [1], "pre": [2], "post": [3], "s2": [2, 3]}
    for b, ix in blocks.items():
        n = comb(CB, ix); w = comb(WBk, ix); s = comb(SB, ix); bb = comb(BB, ix); pc = comb(PC, ix); ps = comb(PS, ix)
        with np.errstate(all="ignore"):
            out[f"n_{b}"] = n; out[f"hr_{b}"] = np.where(n > 0, w / n, np.nan); out[f"be_{b}"] = np.where(n > 0, bb / n, np.nan)
            out[f"roi_{b}"] = np.where(n > 0, s / n - 1, np.nan)
            if b in ("s1", "s2"):
                pm = np.where(pc > 0, ps / pc, 1.0)
                out[f"roi_shr_{b}"] = (s + K_SHR * pm) / (n + K_SHR) - 1
    n = comb(CB, [1, 2, 3]); s = comb(SB, [1, 2, 3]); s2 = comb(S2B, [1, 2, 3]); w = comb(WBk, [1, 2, 3]); bb = comb(BB, [1, 2, 3])
    with np.errstate(all="ignore"):
        mu = s / n; var = np.maximum(s2 / n - mu ** 2, 0) * n / np.maximum(n - 1, 1); se = np.sqrt(var / n)
        out["n_p"] = n; out["hr_p"] = w / n; out["be_p"] = bb / n; out["roi_p"] = mu - 1; out["se_p"] = se; out["hw_p"] = 1.96 * se
        pcs = comb(PC, [1, 2, 3]); pss = comb(PS, [1, 2, 3]); pm = np.where(pcs > 0, pss / pcs, 1.0)
        out["roi_p_shr"] = (s + K_SHR * pm) / (n + K_SHR) - 1
        wn = (CB * WB[None, :]).sum(1); ws = (SB * WB[None, :]).sum(1); out["roi_w"] = ws / wn - 1
    q = asof_qual(u, st, marg); Cq = st["C"] * q; Sq = st["S"] * q
    for nm, m in (("s1", u.blk_day == 1), ("s2", u.blk_day >= 2), ("post", u.blk_day == 3)):
        nq = Cq[:, m].sum(1); sq = Sq[:, m].sum(1)
        with np.errstate(all="ignore"): out[f"wf_n_{nm}"] = nq; out[f"wf_roi_{nm}"] = np.where(nq > 0, sq / nq - 1, np.nan)
    both = (out["roi_s1"] > 0) & (out["roi_s2"] > 0) & (out["n_s1"] >= 30) & (out["n_s2"] >= 10)
    cur = (out["roi_s2"] > 0) & (out["n_s2"] >= 12) & ~both
    near = (out["roi_p"] < 0) & (out["roi_p"] >= -out["hw_p"]) & (out["n_p"] >= 30) & ~both & ~cur
    out["flag"] = np.where(both, "POSITIVE-BOTH-SEASONS", np.where(cur, "POSITIVE-CURRENT", np.where(near, "NEAR-BREAKEVEN", "")))
    return out

def run_atlas(u, label="REAL"):
    """evaluate every band; returns DataFrame (rows = bands x cells with data) and rank arrays kept for composition."""
    allmask = np.ones(u.n, bool)
    pst = band_stats(u, allmask); PCm = pst["C"] @ u.BM; PSm = pst["S"] @ u.BM; parent = (PCm, PSm)
    frames = []; ranks = {}
    def emit(fam, key, band, tb, mask, marg=0.0):
        st = band_stats(u, mask)
        if st is None: return
        r = band_rows(u, st, parent, marg)
        df = pd.DataFrame(r); df.insert(0, "cell", u.cells[np.arange(u.ncell)]); df.insert(1, "family", fam); df.insert(2, "rank_key", key); df.insert(3, "band", band); df.insert(4, "tb", tb)
        df = df[(df.n_s1.fillna(0) + df.n_s2.fillna(0)) >= MINROW]
        if len(df): frames.append(df)
        return st
    def ladder(fam, key, rk, extra=None, tb="all", slices=True):
        for k in LAD: emit(fam, key, f"top{k}", tb, (rk <= k) if extra is None else ((rk <= k) & extra))
        if slices and extra is None:
            for lo, hi in SLC: emit(fam, key, f"r{lo}-{hi}" if lo != hi else f"r{lo}", tb, (rk >= lo) & (rk <= hi))
    for key in RANK_KEYS:
        rk = rank_by(u, u.K[key], u.hre if key != "hre" else u.K["hre"]); ranks[key] = rk
        ladder("rank", key, rk)
    for key in TRAIL_KEYS:
        rk = rank_by(u, u.K[key], u.hre); ranks[key] = rk
        ladder("trailrank", key, rk)
        tr = u.K[key]
        for th in THR: emit("trailthr", key, f"ge{th}", "all", np.nan_to_num(tr, nan=-1) >= th - 1e-9)
        emit("trailthr", key, "lt0.5", "all", np.nan_to_num(tr, nan=9) < 0.5)
        emit("trailthr", key, "lt0.4", "all", np.nan_to_num(tr, nan=9) < 0.4)
    for key in XKEYS:
        rk = ranks.get(key);
        if rk is None: rk = rank_by(u, u.K[key], u.hre); ranks[key] = rk
        for tkey, ths in XTR:
            tr = np.nan_to_num(u.K[tkey], nan=-1)
            for th in ths:
                for k in XLAD: emit("rankxtrail", key, f"top{k}", f"{tkey}>={th}", (rk <= k) & (tr >= th - 1e-9))
    if not frames: return pd.DataFrame(), ranks
    A = pd.concat(frames, ignore_index=True)
    A.insert(0, "app", APP); A[["prop", "side", "line_type"]] = A.cell.str.split("|", expand=True)
    A["src"] = "derived" if APP == "betr" else ("native+derived" if APP in DER_MULT else "native")
    return A.drop(columns=["cell"]), ranks

def summarize(A, null_rate):
    rows = []
    for (app, prop, side, lt), g in A.groupby(["app", "prop", "side", "line_type"]):
        tested = int((g.n_s1.fillna(0) >= 30).sum() + 0)
        nb = int((g.flag == "POSITIVE-BOTH-SEASONS").sum()); nc = int((g.flag == "POSITIVE-CURRENT").sum()); nn = int((g.flag == "NEAR-BREAKEVEN").sum())
        tests = int(((g.n_s1.fillna(0) >= 30) & (g.n_s2.fillna(0) >= 10)).sum())
        fp = tests * null_rate.get("both", 0.2)
        rk = g[(g.family == "rank") & g.band.str.startswith("top")]
        best = rk[(rk.flag == "POSITIVE-BOTH-SEASONS") & (rk.n_p >= 60)].sort_values("roi_w", ascending=False)
        depth = {}
        for key, gg in rk.groupby("rank_key"):
            gg = gg.assign(k=gg.band.str[3:].astype(int)).sort_values("k"); ok = gg[(gg.roi_p > 0) & (gg.n_p >= 50)]
            depth[key] = int(ok.k.max()) if len(ok) else 0
        tr = g[g.family.isin(["trailrank", "trailthr", "rankxtrail"])]
        bt = tr[(tr.flag == "POSITIVE-BOTH-SEASONS") & (tr.n_p >= 60)].sort_values("roi_w", ascending=False)
        rows.append(dict(app=app, prop=prop, side=side, line_type=lt, bands_tested=tests, n_pos_both=nb, n_pos_cur=nc, n_near=nn, fp_expected=round(fp, 1),
                         top_depth_json=json.dumps(depth), best_key=(f"{best.iloc[0].rank_key}.{best.iloc[0].band}" if len(best) else ""),
                         best_key_roi_w=(float(best.iloc[0].roi_w) if len(best) else np.nan), best_key_n=(float(best.iloc[0].n_p) if len(best) else np.nan),
                         best_trailing=(f"{bt.iloc[0].rank_key}.{bt.iloc[0].band}.{bt.iloc[0].tb}" if len(bt) else ""), best_trailing_roi_w=(float(bt.iloc[0].roi_w) if len(bt) else np.nan)))
    return pd.DataFrame(rows)

# ---------------------------------------------------------------- composition
def pay_vec(app, size, struct, hits, mmall, mmw):
    """profit per slip (stake 1) for arrays; struct 'P' power or 'F' flex."""
    h = hits
    if app == "underdog":
        if struct == "P": return np.where(h == size, 3.5 * mmall, 0.0) - 1.0 if size == 2 else None
        tab = UDF[size]; top = tab[size]; out = np.where(h == size, top * mmall, 0.0)
        for k, v in tab.items():
            if k != size: out = out + np.where(h == k, v * mmw, 0.0)
        return out - 1.0
    if struct == "P":
        if app == "prizepicks": return np.where(h == size, PPP[size], 0.0) - 1.0
        if app == "betr": return (np.where(h == size, BETR[size], 0.0) - 1.0) if size in BETR else None
        if app == "fliff": return np.where(h == size, CP ** size * mmall, 0.0) - 1.0   # mm = native leg mult / CP: real per-leg prices, no flat proxy
        if app == "sleeper": return np.where(h == size, CP ** size * mmall * SLB.get(size, 1.0), 0.0) - 1.0
    tab = PPF.get(size)
    if tab is None: return None
    out = np.zeros_like(h, dtype=float)
    scale_full = mmall if app in ("sleeper", "fliff") else 1.0; scale_part = mmw if app in ("sleeper", "fliff") else 1.0
    for k, v in tab.items(): out = out + np.where(h == k, v * (scale_full if k == size else scale_part), 0.0)
    return out - 1.0

def build_day(cands, size, CAP=2, SHARE=1, NSMAX=30):
    pid_slips = {}; pc = {}; slips = []
    for s in range(NSMAX):
        cur = []; ts = set(); ps = set(); shared = {}
        for c in cands:
            if len(cur) == size: break
            pid, team = c[0], c[1]
            if team in ts or pid in ps or pc.get(pid, 0) >= CAP: continue
            bad = False
            for sj in pid_slips.get(pid, ()):
                if shared.get(sj, 0) + 1 > SHARE: bad = True; break
            if bad: continue
            cur.append(c); ts.add(team); ps.add(pid)
            for sj in pid_slips.get(pid, ()): shared[sj] = shared.get(sj, 0) + 1
        if len(cur) < size: break
        sid = len(slips); slips.append(cur)
        for c in cur: pid_slips.setdefault(c[0], []).append(sid); pc[c[0]] = pc.get(c[0], 0) + 1
    return slips

def metrics(pnl, cnt, u, nsl):
    act = cnt > 0; test = u.blk_day >= 1; act = act & test
    d = {}
    def roi(m):
        m = m & act; c = cnt[m].sum(); return (pnl[m].sum() / c * 100) if c else np.nan
    d["slips_day"] = cnt[act].sum() / max(act.sum(), 1); d["days"] = int(act.sum())
    d["roi_all"] = roi(np.ones_like(act)); d["roi_s1"] = roi(u.blk_day == 1); d["roi_s2"] = roi(u.blk_day >= 2); d["roi_post"] = roi(u.blk_day == 3)
    d["days_s1"] = int((act & (u.blk_day == 1)).sum()); d["days_s2"] = int((act & (u.blk_day >= 2)).sum())
    x = pnl[act]
    if len(x):
        d["lose_day_pct"] = 100.0 * (x < 0).mean(); cs = np.cumsum(x); d["max_dd"] = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
        for v in x:
            run = run + 1 if v < 0 else 0; bst = max(bst, run)
        d["lose_run"] = bst; d["worst_day"] = float(x.min()); d["units"] = float(x.sum())
    return d

def compose(u, ranks, conn_team):
    """pools = (key, variant, lt-set); legs qualify through the loosest as-of-kept top-k band of their cell-day; slips built greedily, evaluated for every size/structure/NS prefix."""
    team = u.team
    res = []; capres = []
    ltsets = {"UD": [("RL", ["regular", "lower_payout"]), ("ALL", None)]}.get(("UD" if APP == "underdog" else "X"), [("REG", ["regular"])])  # PP goblin/demon slip payouts are not priced here (need the payout map): atlas only
    sizes = [2, 3, 4, 5, 6]; NSL = [1, 2, 3, 5, 8, 12, 20, 30]
    ltarr = u.df.line_type.values
    for key in COMP_KEYS:
        rk = ranks.get(key)
        if rk is None: rk = rank_by(u, u.K[key], u.hre); ranks[key] = rk
        bands = {k: band_stats(u, rk <= k) for k in LAD}
        keyv = np.where(np.isnan(u.K[key]), -1e9, u.K[key])
        for variant, marg in (("ASOF0", 0.0), ("ASOF5", 0.05), ("IS0", 0.0)):
            kq = np.zeros((u.ncell, u.ND), int)
            for k in LAD:
                st = bands[k]
                if st is None: continue
                if variant.startswith("ASOF"): q = asof_qual(u, st, marg)
                else:
                    C, S = st["C"], st["S"]; e1 = (u.blk_day == 1).astype(float); e2 = (u.blk_day >= 2).astype(float)
                    n1 = C @ e1; n2 = C @ e2
                    with np.errstate(all="ignore"): ok = ((S @ e1) / n1 - 1 > marg) & ((S @ e2) / n2 - 1 > marg) & (n1 >= 60) & (n2 >= 15)
                    q = np.repeat(ok[:, None], u.ND, 1) & (u.blk_day[None, :] >= 1)
                kq = np.where(q, k, kq)
            legq = rk <= kq[u.cellid, u.di]
            for lname, lts in ltsets:
                m = legq & (np.isin(ltarr, lts) if lts else True) & u.has_team
                nlegs = np.bincount(u.di[m], minlength=u.ND)
                tday = (u.blk_day >= 1)
                avg_legs = nlegs[tday & (nlegs > 0)].mean() if (nlegs[tday] > 0).any() else 0
                capres.append(dict(app=APP, key=key, variant=variant, lts=lname, avg_qual_legs_day=float(avg_legs), days_with_legs=int((nlegs[tday] > 0).sum())))
                if avg_legs < 2: continue
                idx = np.nonzero(m)[0]; order = np.lexsort((u.pid[idx], -keyv[idx], u.di[idx])); idx = idx[order]
                dd = u.di[idx]; bounds = np.searchsorted(dd, np.arange(u.ND + 1))
                mm = (u.mult / 1.7857) if APP == "underdog" else ((u.mult / CP) if APP in ("sleeper", "fliff") else np.ones(u.n))
                for size in sizes:
                    H = np.full((u.ND, 30), np.nan); MA = np.ones((u.ND, 30)); MW = np.ones((u.ND, 30))
                    for d in range(u.ND):
                        if u.blk_day[d] < 1: continue
                        a, b = bounds[d], bounds[d + 1]
                        if b - a < size: continue
                        cands = [(int(u.pid[i]), team[i], u.won[i], mm[i]) for i in idx[a:b][:70]]
                        slips = build_day(cands, size)
                        for j, s in enumerate(slips):
                            H[d, j] = sum(c[2] for c in s); MA[d, j] = float(np.prod([c[3] for c in s])); MW[d, j] = float(np.prod([c[3] for c in s if c[2] > 0]))
                    pres = ~np.isnan(H)
                    if pres.sum() < 50: continue
                    Hh = np.nan_to_num(H)
                    for struct in ("P", "F"):
                        if size == 2 and struct == "F": continue
                        if size >= 3 and struct == "P" and APP == "underdog": continue
                        pr = pay_vec(APP, size, struct, Hh, MA, MW)
                        if pr is None: continue
                        pr = np.where(pres, pr, 0.0); cp = np.cumsum(pr, 1); cc = np.cumsum(pres, 1).astype(float)
                        for ns in NSL:
                            pnl = cp[:, ns - 1]; cnt = cc[:, ns - 1]
                            if (cnt > 0).sum() < 40: continue
                            d = metrics(pnl, cnt, u, ns); d.update(app=APP, key=key, variant=variant, lts=lname, size=size, struct=f"{struct}{size}", ns=ns); res.append(d)
        log(f"compose key={key} done, strategies so far {len(res)}")
    return pd.DataFrame(res), pd.DataFrame(capres)

# ---------------------------------------------------------------- IO
def write_table(conn, name, df, app_col=True):
    if SYNTH or df is None or not len(df): return
    df = df.copy()
    cols = []
    for c, t in df.dtypes.items():
        typ = "double precision" if t.kind == "f" else ("bigint" if t.kind in "iu" else ("boolean" if t.kind == "b" else "text"))
        cols.append(f'"{c}" {typ}')
    conn.execute(f"create table if not exists nba_research.{name} ({', '.join(cols)})")
    have = {r[0] for r in conn.execute("select column_name from information_schema.columns where table_schema='nba_research' and table_name=%s", (name,))}
    for c, t in df.dtypes.items():
        if c not in have:
            typ = "double precision" if t.kind == "f" else ("bigint" if t.kind in "iu" else ("boolean" if t.kind == "b" else "text"))
            conn.execute(f'alter table nba_research.{name} add column "{c}" {typ}')
    conn.execute(f"delete from nba_research.{name} where app=%s", (APP,))
    clist = ", ".join(f'"{c}"' for c in df.columns)
    with conn.cursor().copy(f"COPY nba_research.{name} ({clist}) FROM STDIN") as cp:
        for row in df.itertuples(index=False, name=None):
            cp.write_row([None if (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else (v.item() if hasattr(v, "item") else v) for v in row])
    log(f"wrote nba_research.{name}: {len(df)} rows for {APP}")

def main():
    conn = None
    if not SYNTH:
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    df = prep_universe(conn); log(f"universe {APP}: {len(df)} legs, {df.game_date.nunique()} days, {df.game_date.min()}..{df.game_date.max()}, src {df.src.value_counts().to_dict()}")
    g = load_gamelog(conn); log(f"gamelog rows {len(g)}")
    u = build_universe(df, g); log(f"universe built: legs {u.n} cells {u.ncell} days {u.ND}")
    # teams for slips
    tm = g[["pid", "game_date", "team_id"]].rename(columns={"pid": "player_id"})
    tt = u.df[["player_id", "game_date"]].merge(tm, on=["player_id", "game_date"], how="left")
    u.team = tt.team_id.values; u.has_team = ~pd.isna(u.team)
    null_rate = {"both": 0.2}
    if "atlas" in STAGES:
        A, ranks = run_atlas(u); log(f"atlas rows {len(A)}")
        if DOPERM:
            up = build_universe(df, g, won_override=NSEED); Ap, _ = run_atlas(up, "PERM")
            t = Ap[(Ap.n_s1 >= 30) & (Ap.n_s2 >= 10)]; null_rate["both"] = float((t.flag == "POSITIVE-BOTH-SEASONS").mean()) if len(t) else 0.2
            nl = t.groupby("family").apply(lambda x: pd.Series(dict(tested=len(x), pos_both=int((x.flag == "POSITIVE-BOTH-SEASONS").sum()), pos_cur=int((x.flag == "POSITIVE-CURRENT").sum())))).reset_index()
            nl.insert(0, "app", APP); write_table(conn, "x_atlas_null", nl)
            real = A[(A.n_s1 >= 30) & (A.n_s2 >= 10)]
            log(f"NULL|{APP}|perm POS-BOTH rate {null_rate['both']:.3f} (tested {len(t)}) vs REAL POS-BOTH rate {(real.flag=='POSITIVE-BOTH-SEASONS').mean():.3f} (tested {len(real)})")
            for fam, x in real.groupby("family"):
                px = t[t.family == fam]
                log(f"NULL|{APP}|{fam}|real both {(x.flag=='POSITIVE-BOTH-SEASONS').mean():.3f} n={len(x)}|perm both {(px.flag=='POSITIVE-BOTH-SEASONS').mean() if len(px) else float('nan'):.3f} n={len(px)}")
        write_table(conn, "x_atlas_bands", A)
        S = summarize(A, null_rate); write_table(conn, "x_atlas_summary", S)
        # ---- print
        pb = A[(A.flag == "POSITIVE-BOTH-SEASONS") & (A.n_p >= 60)]
        log(f"ATLAS|{APP}|bands total {len(A)} | POS-BOTH {int((A.flag=='POSITIVE-BOTH-SEASONS').sum())} POS-CUR {int((A.flag=='POSITIVE-CURRENT').sum())} NEAR {int((A.flag=='NEAR-BREAKEVEN').sum())}")
        for fam, x in A.groupby("family"):
            log(f"ATLAS|{APP}|family {fam}|rows {len(x)}|pos_both {int((x.flag=='POSITIVE-BOTH-SEASONS').sum())}|pos_cur {int((x.flag=='POSITIVE-CURRENT').sum())}|near {int((x.flag=='NEAR-BREAKEVEN').sum())}")
        top = pb.sort_values("roi_w", ascending=False).head(40)
        for r in top.itertuples():
            log(f"BAND|{APP}|{r.prop}|{r.side}|{r.line_type}|{r.family}|{r.rank_key}|{r.band}|{r.tb}|n_s1={r.n_s1:.0f} hr_s1={r.hr_s1:.3f} roi_s1={r.roi_s1:+.3f}|n_s2={r.n_s2:.0f} hr_s2={r.hr_s2:.3f} roi_s2={r.roi_s2:+.3f}|roi_w={r.roi_w:+.3f}|shr_s2={r.roi_p_shr:+.3f}|wf_s2 n={r.wf_n_s2:.0f} roi={r.wf_roi_s2:+.3f}")
        log(f"SUMMARY|{APP}|prop lines {len(S)} | fp rate/test {null_rate['both']:.3f}")
        for r in S.sort_values("n_pos_both", ascending=False).head(60).itertuples():
            log(f"PROPLINE|{APP}|{r.prop}|{r.side}|{r.line_type}|tested={r.bands_tested}|both={r.n_pos_both}|cur={r.n_pos_cur}|near={r.n_near}|fp_exp={r.fp_expected}|depth={r.top_depth_json}|bestkey={r.best_key} roi_w={r.best_key_roi_w:+.3f} n={r.best_key_n:.0f}|besttrail={r.best_trailing} roi_w={r.best_trailing_roi_w:+.3f}")
    else:
        ranks = {}
    if "compose" in STAGES:
        R, cap = compose(u, ranks, None)
        if len(R):
            R["both"] = (R.roi_s1 > 0) & (R.roi_s2 > 0); write_table(conn, "x_atlas_strategies", R); write_table(conn, "x_atlas_capacity", cap)
            log(f"COMPOSE|{APP}|strategies {len(R)}|both-seasons-positive {int(R.both.sum())}|n_variants_tested {len(R)} (multiplicity warning: best-of-N)")
            cols = ["key", "variant", "lts", "struct", "ns", "slips_day", "days", "roi_all", "roi_s1", "roi_s2", "roi_post", "lose_day_pct", "lose_run", "max_dd", "worst_day"]
            for lo, hi in ((0, 2), (2, 6), (6, 12), (12, 31)):
                x = R[R.both & (R.slips_day >= lo) & (R.slips_day < hi) & (R.days_s2 >= 15)].sort_values("roi_all", ascending=False).head(14)
                log(f"COMPOSE|{APP}|slips/day [{lo},{hi}) top both-seasons-positive: {len(x)}")
                for r in x.itertuples(): log("STRAT|" + "|".join(f"{c}={getattr(r,c):.2f}" if isinstance(getattr(r, c), float) else f"{c}={getattr(r,c)}" for c in cols))
            # per-variant honesty: ASOF vs IS
            for v, x in R[R.both].groupby("variant"): log(f"COMPOSE|{APP}|variant {v}: both-positive strategies {len(x)}, best roi_all {x.roi_all.max():.1f}")
            # capacity: strategies with 6-30 slips/day
            x = R[(R.slips_day >= 6) & R.both & (R.days_s2 >= 15)]
            log(f"CAPACITY|{APP}|6-30 slips/day both-seasons positive strategies: {len(x)}" + (f" best roi {x.roi_all.max():.1f}% median {x.roi_all.median():.1f}%" if len(x) else ""))
        else:
            log(f"COMPOSE|{APP}|no strategies built")
    log("DONE")

if __name__ == "__main__":
    main()
