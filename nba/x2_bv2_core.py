#!/usr/bin/env python3
"""
X2 BASELINE V2 - the ONE code path (features, monthly model bundle, prediction, pricing) used by the history rebuild AND the daily live job.

CORE = box scores + schedule + weekly roster snapshot. DAY = CORE + official injury report published at or before the fixed cut-off.
No posted line, price, spread, total or same-day outcome enters any feature, target, dispersion or calibration.
As-of rule: a row for date d reads only games with date < d (strict). The models used for date d are the bundle of d's month, fitted on games before the
first day of that month. Documentation: nba/research/X2_BASELINE_V2.md. Tables: nba_research.x2_baseline_v2*.
"""
import glob, io, json, lzma, os, re, time, unicodedata
import numpy as np, pandas as pd
import lightgbm as lgb
from numba import njit
from scipy import stats as st

VERSION = "v2.2"
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)

# ------------------------------------------------------------------ props
BASE = ["pts", "reb", "ast", "fg3m", "fg3a", "stl", "blk", "tov", "fga", "fgm", "fta", "ftm", "fg2a", "fg2m", "oreb", "dreb", "pf"]
FULL = BASE + ["dunks"]
CW = {"pra": {"pts": 1, "reb": 1, "ast": 1}, "pr": {"pts": 1, "reb": 1}, "pa": {"pts": 1, "ast": 1}, "ra": {"reb": 1, "ast": 1},
      "stocks": {"stl": 1, "blk": 1}, "fantasy": {"pts": 1, "reb": 1.2, "ast": 1.5, "stl": 3, "blk": 3, "tov": -1}}
PERIODS = ["q1", "q2", "q3", "q4", "h1", "h2"]     # h2 = full game minus first half = overtime INCLUDED; q4 = fourth quarter only, overtime EXCLUDED
FPROPS = FULL + list(CW)                            # 24 full-game props with their own dispersion model
XPROPS = ["dd", "td", "qtr3", "qtr5"]               # Bernoulli, Bernoulli, beta-binomial(4), beta-binomial(4)
PPROPS = [f"{s}_{q}" for q in PERIODS for s in BASE + list(CW)]
PROPS = FPROPS + XPROPS + PPROPS; PID = {p: i for i, p in enumerate(PROPS)}
DIST = {p: "gamma" if p.startswith("fantasy") else "bern" if p in ("dd", "td") else "bb4" if p in ("qtr3", "qtr5") else "nb" for p in PROPS}
# rate half-life (games) and shrinkage (minutes): chosen on games before 2025-10-01 (X2_BASE2_R1, section rate_halflife_choice)
RCFG = {"pts": (10, 25), "reb": (40, 75), "ast": (20, 75), "fg3m": (20, 25), "fg3a": (20, 25), "stl": (80, 300), "blk": (80, 150), "tov": (80, 150), "fga": (10, 25),
        "fgm": (20, 75), "fta": (20, 75), "ftm": (40, 75), "fg2a": (10, 25), "fg2m": (10, 25), "oreb": (80, 75), "dreb": (40, 75), "pf": (80, 75), "dunks": (40, 150)}
HL = [5, 10, 20, 40, 80]; WINDOW = 41                # a player stays a candidate for 41 team games after his last appearance
UG = np.linspace(0, 1, 51); NQ = 5
OPT = dict(minfeat="ext", ratefeat="ext", w_l1=0.5, min_rounds=600, rate_rounds=300, period="minshare", dayfeat="ext")


# ------------------------------------------------------------------ data
def conn():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout='600s'"); return c

def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(bytes(x))
    b.seek(0); return pd.read_csv(b, low_memory=False)

def load(c, datadir="nba/data"):
    """raw inputs, no as-of filtering here"""
    cols = "nba_player_id pid, game_id::bigint gid, right(team_id,10)::bigint tid, season, game_date d, min, pts, reb, ast, fg3m, fg3a, stl, blk, tov, fga, fgm, fta, ftm, oreb, dreb, pf"
    h = pd.concat([q(c, f"SELECT {cols} FROM nba_stats.player_game_log{s} WHERE min>0") for s in ("", "_postseason")], ignore_index=True).drop_duplicates(["pid", "gid"])
    ss = pd.concat([q(c, f"SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, max(is_starter) starter FROM nba_stats.player_game_starter_status{s} GROUP BY 1,2") for s in ("", "_postseason")]).drop_duplicates(["pid", "gid"])
    dk = q(c, "SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, max(dunks_made) dunks FROM nba_stats.player_dunks GROUP BY 1,2")
    h = h.merge(ss, on=["pid", "gid"], how="left").merge(dk, on=["pid", "gid"], how="left")
    h.loc[h.dunks.isna() & h.gid.isin(set(dk.gid)), "dunks"] = 0.
    t = pd.concat([q(c, f"SELECT nba_team_id tid, game_id::bigint gid, season, game_date d, matchup, plus_minus pm, fga, fta, oreb, tov FROM nba_team.team_game_log{s}") for s in ("", "_postseason")], ignore_index=True).drop_duplicates(["tid", "gid"])
    pc = "pts, reb, ast, fg3m, fg3a, stl, blk, tov, fga, fgm, fta, ftm, oreb, dreb, pf"
    p = q(c, f"""SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, period, min, {pc} FROM nba_stats.player_period_log WHERE period<=4
        UNION ALL SELECT replace(player_id,'nba_','')::bigint, game_id::bigint, period, sec/60.0, pts, oreb+dreb, ast, fg3m, fg3a, stl, blk, tov, fga, fgm, fta, ftm, oreb, dreb, pf FROM nba_research.x2_raw_player_period WHERE period<=4""")
    have = set(p.gid); add = []                     # nightly quarter files committed by P2A, only for games the database does not hold yet
    for f in sorted(glob.glob(os.path.join(datadir, "nba_player_game_log_q[1-4]_20[0-9][0-9]_[0-9][0-9].json"))):
        z = pd.DataFrame(json.load(open(f))["records"]); z.columns = [x.lower() for x in z.columns]; z["period"] = int(re.search(r"_q(\d)_", f).group(1))
        z["pid"] = z.player_id.astype("int64"); z["gid"] = z.game_id.astype("int64"); add.append(z.loc[~z.gid.isin(have), ["pid", "gid", "period", "min"] + pc.split(", ")])
    if add: p = pd.concat([p] + add, ignore_index=True)
    p = p.drop_duplicates(["pid", "gid", "period"])
    pos = pd.concat([q(c, "SELECT nba_player_id pid, position pos FROM nba_ref.players WHERE position IS NOT NULL AND nba_player_id IS NOT NULL"),
                     q(c, "SELECT player_id::bigint pid, max(position) pos FROM nba_research.x2_signals_player WHERE position IS NOT NULL GROUP BY 1")]).drop_duplicates("pid", keep="last")
    s = q(c, "SELECT game_id::bigint gid, season, game_date d, game_datetime_utc tip, right(home_team_id,10)::bigint home, right(away_team_id,10)::bigint away FROM nba_calendar.slate_games")
    sg = q(c, "SELECT game_id::bigint gid, tip_utc tip FROM nba_research.x2_signals_game WHERE tip_utc IS NOT NULL")
    ro = q(c, "SELECT as_of_date d, nba_player_id pid, right(team_id,10)::bigint tid FROM nba_ref.players_asof WHERE nba_player_id IS NOT NULL AND team_id IS NOT NULL")
    for f in (h, t, s, ro): f["d"] = pd.to_datetime(f["d"])
    num = [x for x in h.columns if x not in ("season", "d")]; h[num] = h[num].apply(pd.to_numeric)
    return dict(h=h, t=t, p=p, pos=pos, s=s, sg=sg, ro=ro)

def prep(raw, before=None):
    """before = D: every result dated on or after D is removed first (live path). Schedule rows stay."""
    h, t, p, s = raw["h"].copy(), raw["t"].copy(), raw["p"], raw["s"]; ident = t[["gid", "tid", "d", "season", "matchup"]]     # who plays whom and when: schedule facts, no result
    if before is not None: h = h[h.d < before]; t = t[t.d < before]
    h["fg2a"] = h.fga - h.fg3a; h["fg2m"] = h.fgm - h.fg3m
    p = p.copy(); p["fg2a"] = p.fga - p.fg3a; p["fg2m"] = p.fgm - p.fg3m
    p = p[p.gid.isin(set(h.gid))]; have = set(p.gid)
    pv = p.pivot_table(index=["pid", "gid"], columns="period", values=["min"] + BASE, aggfunc="sum")
    pv.columns = [f"{a}_q{int(b)}" for a, b in pv.columns]; h = h.merge(pv.reset_index(), on=["pid", "gid"], how="left"); ok = h.gid.isin(have).values
    new = {}
    for k in ["min"] + BASE:
        for i in "1234":
            c_ = f"{k}_q{i}"; new[c_] = np.where(ok, (h[c_] if c_ in h else pd.Series(0., h.index)).fillna(0).astype(float), np.nan)
    h = h.drop(columns=[x for x in new if x in h]); h = pd.concat([h, pd.DataFrame(new, index=h.index)], axis=1)
    h["posg"] = h.pid.map(dict(zip(raw["pos"].pid, raw["pos"].pos.astype(str).str[0]))).fillna("F")
    t["home"] = t.matchup.str.contains("vs").astype(int); o = t[["gid", "tid"]].rename(columns={"tid": "opp"}); t = t.merge(o, on="gid"); t = t[t.tid != t.opp].copy()
    t["poss"] = t.fga + .44 * t.fta - t.oreb + t.tov; t["poss"] = t.groupby("gid").poss.transform("mean")
    h = h.merge(t[["gid", "tid", "opp", "home"]], on=["gid", "tid"], how="inner").sort_values(["pid", "d", "gid"]).reset_index(drop=True)
    t = t.sort_values(["tid", "d", "gid"]).reset_index(drop=True)
    # schedule = played team games + calendar rows not in them (upcoming)
    fut = s[~s.gid.isin(set(t.gid))]
    if before is not None: fut = fut[fut.d >= before]
    a = pd.concat([fut.assign(tid=fut.home, opp=fut.away, hm=1), fut.assign(tid=fut.away, opp=fut.home, hm=0)])[["tid", "gid", "d", "opp", "hm", "season"]].rename(columns={"hm": "home"})
    a = a[(a.tid > 0) & (a.opp > 0)] if len(a) else a
    z = ident[~ident.gid.isin(set(t.gid)) & ~ident.gid.isin(set(a.gid))]     # replayed dates of seasons that are not in the calendar table (2024-25)
    if len(z): z = z.assign(home=z.matchup.str.contains("vs").astype(int)).merge(z[["gid", "tid"]].rename(columns={"tid": "opp"}), on="gid"); a = pd.concat([a, z.loc[z.tid != z.opp, ["tid", "gid", "d", "opp", "home", "season"]]], ignore_index=True)
    S = pd.concat([t[["tid", "gid", "d", "opp", "home", "season"]], a], ignore_index=True).sort_values(["tid", "d", "gid"]).reset_index(drop=True)
    return h, t, S

def outcomes(h):
    """targets per appearance for every prop"""
    y = h[["pid", "gid", "min", "starter"] + FULL + [f"min_q{i}" for i in "1234"]].copy(); N = {}
    for s in BASE:
        for i in "1234": N[f"{s}_q{i}"] = h[f"{s}_q{i}"]
        N[f"{s}_h1"] = h[s + "_q1"] + h[s + "_q2"]; N[f"{s}_h2"] = (h[s] - N[f"{s}_h1"]).clip(lower=0)
    for x in [""] + ["_" + a for a in PERIODS]:
        for k, w in CW.items(): N[k + x] = sum((N[a + x] if x else h[a]) * v for a, v in w.items())
    ge = sum((h[k] >= 10).astype(int) for k in ("pts", "reb", "ast", "stl", "blk")); N["dd"] = (ge >= 2).astype(float); N["td"] = (ge >= 3).astype(float)
    for k in (3, 5): N[f"qtr{k}"] = sum((h[f"pts_q{i}"] >= k).astype(float) for i in "1234").where(h.pts_q1.notna())
    return pd.concat([y, pd.DataFrame(N)], axis=1)

def universe(h, S, ro, lst):
    """AS-OF row universe, the same rule for history and live. A player belongs to the team of the latest dated evidence STRICTLY before the game date: an appearance, his line on an
    injury report (as of that date's cut-off) or a weekly roster snapshot (ignored when it contradicts evidence of the 10 days before it). He stays a candidate for that team's next WINDOW games.
    src 1 = the team he last played for; 4 = another team by the injury report; 2 = another team (or never played) by the roster; 5 = first listed today, DAY layer only;
    9 = helper, never stored: he left this team less than 15 games ago, so his minutes there are vacated. Nobody is added because he played."""
    G = {k: (g.gid.values, g.d.values, g.opp.values, g.home.values, g.season.values) for k, g in S.groupby("tid", sort=True)}; cols = ["pid", "tid", "gid", "d", "opp", "home", "season", "src"]
    # a roster snapshot counts from the first slate on or after its date: CORE may be built days ahead (off days), and must not depend on a snapshot that lands in between
    sd = np.sort(S.d.unique()); j = np.searchsorted(sd, ro.d.values, side="left"); ro = ro[j < len(sd)].assign(d=sd[j[j < len(sd)]]) if len(ro) else ro
    a = pd.concat([h[["pid", "d", "tid"]].assign(k=3), lst.loc[lst.pid > 0, ["pid", "d", "tid"]].assign(k=2), ro[["pid", "d", "tid"]].assign(k=1)], ignore_index=True).sort_values(["pid", "d", "k"], kind="stable").reset_index(drop=True)
    if len(ro):       # stale snapshot: drop it when an appearance or listing of the previous 10 days names another team
        hard = a[a.k > 1]; i = lookup(hard.pid.values, dn(hard.d), a.pid.values, dn(a.d) + 1); J = np.maximum(i, 0); a = a[~((a.k.values == 1) & (i >= 0) & (hard.tid.values[J] != a.tid.values) & (dn(a.d) - dn(hard.d)[J] <= 10))]
    a = a.drop_duplicates(["pid", "d"], keep="last"); nx = a.groupby("pid").d.shift(-1).values; out = []
    for pid, d, tid, k, n in zip(a.pid.values, a.d.values, a.tid.values, a.k.values, nx):
        if tid not in G: continue
        gi, dd, op, hm, sn = G[tid]; lo = np.searchsorted(dd, d, side="right"); hi = len(dd) if np.isnat(n) else np.searchsorted(dd, n, side="right")
        for j in range(lo, min(hi, lo + WINDOW)): out.append((pid, tid, gi[j], dd[j], op[j], hm[j], sn[j], k))
    u = pd.DataFrame(out, columns=cols); i = lookup(h.pid.values, dn(h.d), u.pid.values, dn(u.d)); lt = np.where(i >= 0, h.tid.values[np.maximum(i, 0)], 0); u["src"] = np.where(lt == u.tid.values, 1, np.where(u.src.values == 1, 2, 4))
    have = set(zip(u.pid.values, u.gid.values)); L5 = lst[lst.pid > 0][["pid", "tid", "d"]].merge(S, on=["tid", "d"]).assign(src=5); L5 = L5[[k not in have for k in zip(L5.pid.values, L5.gid.values)]]; gh = []
    for pid, d, tid, n in zip(h.pid.values, h.d.values, h.tid.values, h.groupby("pid").d.shift(-1).values):
        gi, dd, op, hm, sn = G[tid]; lo = np.searchsorted(dd, d, side="right"); hi = len(dd) if np.isnat(n) else np.searchsorted(dd, n, side="right")
        for j in range(lo, min(hi, lo + 15)):
            if (pid, gi[j]) not in have: gh.append((pid, tid, gi[j], dd[j], op[j], hm[j], sn[j], 9))
    u = pd.concat([x for x in (u, L5[cols], pd.DataFrame(gh, columns=cols)) if len(x)], ignore_index=True)
    return u.sort_values(["d", "gid", "tid", "pid", "src"]).drop_duplicates(["pid", "gid"]).reset_index(drop=True)


# ------------------------------------------------------------------ features
@njit(cache=False)
def _ew(X, W, pid, sea, dec, sd):
    n, m = X.shape; H = len(dec); S = np.zeros((n, H, m)); V = np.zeros((n, H, m)); s = np.zeros((H, m)); v = np.zeros((H, m))
    for i in range(n):
        if i == 0 or pid[i] != pid[i - 1]: s[:] = 0; v[:] = 0
        elif sea[i] != sea[i - 1]: s *= sd; v *= sd
        for a in range(H):
            for j in range(m):
                s[a, j] = s[a, j] * dec[a] + X[i, j]; v[a, j] = v[a, j] * dec[a] + W[i, j]; S[i, a, j] = s[a, j]; V[i, a, j] = v[a, j]
    return S, V

def ew(h, cols, hls, by_game=False, sq=False, sd=.5):
    X = h[cols].values.astype(float); X = X * X if sq else X; ok = ~np.isnan(X); w = np.ones(len(h)) if by_game else h["min"].values.astype(float)
    return _ew(np.where(ok, X, 0.), ok * w[:, None], h.pid.values.astype(np.int64), pd.factorize(h.season, sort=True)[0].astype(np.int64), .5 ** (1 / np.array(hls, float)), sd)

def dn(x): return ((pd.to_datetime(pd.Series(x)).values.astype("datetime64[D]") - np.datetime64("2020-01-01")).astype(np.int64))
def lookup(kp, kd, rp, rd):
    """last history row of the same entity with date STRICTLY before the row's date, else -1 (history sorted by entity, date)"""
    k = kp.astype(np.int64) * 100000 + kd; r = rp.astype(np.int64) * 100000 + rd; i = np.searchsorted(k, r, side="left") - 1
    return np.where((i >= 0) & (kp[np.maximum(i, 0)] == rp), i, -1)

def features(h, t, S, rows):
    n = len(h); hd = dn(h.d); td = dn(t.d); m = len(FULL); si = np.arange(m); pv = h.pid.values; tid = t.tid.values
    h = h.copy(); h["starter"] = h.starter.fillna(0).astype(float)
    Sm, Wm = ew(h, FULL, HL); gc = ["min", "starter"] + FULL; Sg, Wg = ew(h, gc, [1, 2, 3, 5, 10, 20], True); Q2, _ = ew(h, gc, [20], True, True); GI = {1: 0, 2: 1, 3: 2, 5: 3, 10: 4, 20: 5}
    pcode = {"G": 1, "F": 2, "C": 3}; pc_h = h.posg.map(pcode).fillna(2).astype(int).values
    # league per-minute rate by position, cumulative through the previous day
    A = h[FULL].values.astype(float); okA = ~np.isnan(A); MIN = h["min"].values.astype(float)
    dfp = pd.DataFrame(np.hstack([np.where(okA, A, 0.), okA * MIN[:, None]])); dfp["pos"] = pc_h; dfp["d"] = hd
    ds = dfp.groupby(["pos", "d"]).sum().sort_index(); pk = ds.index.get_level_values(0).values; pd_ = ds.index.get_level_values(1).values; V = ds.values; cs = np.zeros_like(V)
    for k in (1, 2, 3): cs[pk == k] = np.cumsum(V[pk == k], axis=0)
    PR = np.where(cs[:, m:] > 0, cs[:, :m] / np.maximum(cs[:, m:], 1), np.nan)
    def prior(pc, dd):
        i = lookup(pk, pd_, pc, dd); r = PR[np.maximum(i, 0)].copy(); r[i < 0] = np.nan; return r
    hli = np.array([HL.index(RCFG[s][0]) for s in FULL]); K = np.array([float(RCFG[s][1]) for s in FULL])
    def rates(ix, pr):
        J = np.maximum(ix, 0); a = Sm[J][:, hli, si]; b = Wm[J][:, hli, si]; a[ix < 0] = 0; b[ix < 0] = 0; pr0 = np.nan_to_num(pr); return np.where(b + K > 0, (a + K * pr0) / (b + K), np.nan)
    # opponent factor: decayed actual / expected (own as-of rate x actual minutes), overall and by position
    prh = prior(pc_h, hd); ixh = lookup(pv, hd, pv, hd); E = rates(ixh, prh) * MIN[:, None]; bad = np.isnan(E) | ~okA | np.isnan(prh); E = np.where(bad, 0., E); Ao = np.where(bad, 0., A)
    def tstate(mask):
        g = pd.DataFrame(np.hstack([Ao[mask], E[mask]])); g["o"] = h.opp.values[mask]; g["d"] = hd[mask]; g = g.groupby(["o", "d"]).sum().sort_index(); k = g.index.get_level_values(0).values
        X = g.values; out, _ = _ew(X, np.zeros_like(X), k.astype(np.int64), np.zeros(len(X), np.int64), np.array([.5 ** (1 / 25)]), 1.); return k, g.index.get_level_values(1).values, out[:, 0]
    TS = {0: tstate(np.ones(n, bool))}
    for k in (1, 2, 3): TS[k] = tstate(pc_h == k)
    e0 = hd < dn(["2023-12-01"])[0]; g0 = max(len(np.unique(h.opp.values[e0].astype(np.int64) * 100000 + hd[e0])), 1)   # fixed early window: a constant
    gE = np.maximum(E[e0].sum(0) / g0, .05)
    def oppf(opp, dd, pc=None):
        res = np.ones((len(opp), m))
        for c in ([0] if pc is None else [1, 2, 3]):
            k, d2, o = TS[c]; sel = np.ones(len(opp), bool) if c == 0 else pc == c
            if not sel.any() or not len(k): continue
            i = lookup(k, d2, opp[sel], dd[sel]); a = o[np.maximum(i, 0), :m].copy(); e = o[np.maximum(i, 0), m:].copy(); a[i < 0] = 0; e[i < 0] = 0; kk = gE * (8 if c == 0 else 6); res[sel] = (a + kk) / (e + kk + 1e-9)
        return res
    tv, _ = _ew(np.column_stack([t.pm.values.astype(float), t.poss.values.astype(float), np.ones(len(t))]), np.zeros((len(t), 3)), tid.astype(np.int64), pd.factorize(t.season, sort=True)[0].astype(np.int64), np.array([.5 ** (1 / 15)]), .4); tv = tv[:, 0]
    def ts2(x, dd): i = lookup(tid, td, x, dd); v = tv[np.maximum(i, 0)].copy(); v[i < 0] = 0; return v[:, 0] / (v[:, 2] + 5), (v[:, 1] + 5 * 99.) / (v[:, 2] + 5), i
    tgi = {k: i for i, k in enumerate(zip(tid, t.gid.values))}; hti = np.array([tgi[k] for k in zip(h.tid.values, h.gid.values)])
    sea = h.season.values; gap = np.zeros(n); since = np.zeros(n); sgn = np.zeros(n)
    for i in range(n):
        same = i > 0 and pv[i] == pv[i - 1]
        if same and sea[i] == sea[i - 1]:
            sgn[i] = sgn[i - 1] + 1; gap[i] = hti[i] - hti[i - 1] - 1 if h.tid.values[i] == h.tid.values[i - 1] else 0; since[i] = 0 if gap[i] >= 3 else since[i - 1] + 1
        else: since[i] = 50 if not same else 20
    career = h.groupby("pid").cumcount().values
    # ---- rows
    r = rows; rd = dn(r.d); ix = lookup(pv, hd, r.pid.values, rd); no = ix < 0; J = np.maximum(ix, 0); pc = r.posg.map(pcode).fillna(2).astype(int).values; pr = prior(pc, rd); F = {}
    def put(k, v): v = np.asarray(v, float).copy(); v[no] = np.nan; F[k] = v
    e = lambda hl, j: Sg[J, GI[hl], j] / np.maximum(Wg[J, GI[hl], j], 1e-9)
    for hl in (1, 2, 3, 5, 10, 20): put(f"min_ew{hl}", e(hl, 0))
    put("min_l1", MIN[J]); put("min_sd", np.sqrt(np.maximum(Q2[J, 0, 0] / np.maximum(Wg[J, 5, 0], 1e-9) - e(20, 0) ** 2, 0)))
    put("st_l1", h.starter.values[J]); put("st_ew2", e(2, 1)); put("st_ew5", e(5, 1)); put("st_ew20", e(20, 1))
    put("rest", np.minimum(rd - hd[J], 40)); put("career", np.minimum(career[J], 200)); put("since_gap", np.minimum(since[J], 30)); put("last_gap", np.minimum(gap[J], 30))
    put("sgames", np.where(sea[J] == r.season.values, sgn[J] + 1, 0)); put("newteam", (h.tid.values[J] != r.tid.values).astype(float))
    tm, tp, ti = ts2(r.tid.values, rd); om, op, _ = ts2(r.opp.values, rd); T_ = np.maximum(ti, 0)
    F["team_net"] = tm; F["opp_net"] = om; F["mis"] = np.abs(tm - om); F["edge"] = tm - om; F["pace_t"] = tp; F["pace_o"] = op
    F["b2b"] = ((ti >= 0) & (rd - td[T_] == 1)).astype(float); F["home"] = r.home.values.astype(float); F["posc"] = pc.astype(float)
    F["missed"] = np.where((ti >= 0) & ~no & (h.tid.values[J] == r.tid.values), ti - hti[J], np.nan)
    F["month"] = pd.to_datetime(r.d).dt.month.values.astype(float); F["post"] = np.isin(r.gid.values // 10000000, [4, 5]).astype(float); F["tgame"] = np.where(ti >= 0, (t.season.values[T_] == r.season.values).astype(float), 0.)
    # rates
    R = np.full((len(r), len(HL), m), np.nan)
    for a in range(len(HL)): x = np.where(Wm[J, a] > 0, Sm[J, a] / np.maximum(Wm[J, a], 1e-9), np.nan); x[no] = np.nan; R[:, a] = x * 36
    rs = rates(ix, pr); f_ = {s: j for j, s in enumerate(FULL)}
    # shooting regression: points per minute rebuilt from attempts and percentages shrunk to the league (position) percentage
    J80 = HL.index(80)
    def pct(mk, at, k0):
        a = Sm[J, J80, f_[mk]] * ~no; b = Sm[J, J80, f_[at]] * ~no; p0 = np.nan_to_num(pr[:, f_[mk]]) / np.maximum(np.nan_to_num(pr[:, f_[at]]), 1e-9); return (a + k0 * p0) / (b + k0)
    p2, p3, pf_ = pct("fg2m", "fg2a", 100.), pct("fg3m", "fg3a", 200.), pct("ftm", "fta", 40.)
    comp = {"pts": 2 * rs[:, f_["fg2a"]] * p2 + 3 * rs[:, f_["fg3a"]] * p3 + rs[:, f_["fta"]] * pf_, "fg3m": rs[:, f_["fg3a"]] * p3, "fg2m": rs[:, f_["fg2a"]] * p2, "ftm": rs[:, f_["fta"]] * pf_, "fgm": rs[:, f_["fg2a"]] * p2 + rs[:, f_["fg3a"]] * p3}
    vr = {}; mg = {}
    for j, c in enumerate(gc):
        mu = e(20, j); v = Q2[J, 0, j] / np.maximum(Wg[J, 5, j], 1e-9) - mu ** 2; x = np.maximum(v, 0) / np.maximum(mu, .2); x[no] = np.nan; vr[c] = x; y = e(3, j).copy(); y[no] = np.nan; mg[c] = y
    # quarter shares (half-life 20 games): stat share by quarter shrunk to the league share, and minutes by quarter
    qc = [f"{s}_q{i}" for s in ["min"] + BASE for i in "1234"]; hq = h[["pid", "season"] + qc].copy(); okq = h.min_q1.notna().values
    for s in ["min"] + BASE: hq["f_" + s] = np.where(okq, h[s], np.nan)
    Sq, _ = ew(hq, qc + ["f_" + s for s in ["min"] + BASE], [20], True); Sq = Sq[:, 0]; nq = len(qc)
    dl = pd.DataFrame(np.where(okq[:, None], hq[qc + ["f_" + s for s in ["min"] + BASE]].values, 0.).astype(float)); dl["d"] = hd; dl = dl.groupby("d").sum().sort_index(); lg = np.cumsum(dl.values, axis=0); ld = dl.index.values
    li = np.searchsorted(ld, rd, side="left") - 1; L_ = lg[np.maximum(li, 0)]; SH = {}; LS = {}
    for a, s in enumerate(["min"] + BASE):
        tot = Sq[J, nq + a] * ~no; lt = np.maximum(L_[:, nq + a], 1e-9); k0 = 60. if s == "min" else 25.
        for b in range(4): z = L_[:, 4 * a + b] / lt; LS[f"{s}_q{b+1}"] = np.where(li >= 0, z, .25); SH[f"{s}_q{b+1}"] = np.where(li >= 0, (Sq[J, 4 * a + b] * ~no + k0 * z) / (tot + k0), .25)
    return dict(F=pd.DataFrame(F), R=R, rs=np.where(np.isnan(rs), np.nan_to_num(pr), rs), of=oppf(r.opp.values, rd), ofp=oppf(r.opp.values, rd, pc), vr=vr, mg=mg, comp=comp, SH=SH, LS=LS, ix=ix, hti=hti, t_ix=ti)

MINF0 = ["min_ew3", "min_ew5", "min_ew10", "min_ew20", "min_l1", "min_sd", "st_l1", "st_ew5", "st_ew20", "rest", "career", "since_gap", "last_gap", "sgames", "newteam", "team_net", "opp_net", "mis", "edge", "b2b", "home", "posc", "missed", "month", "post", "pace_t", "pace_o"]
MINF1 = MINF0 + ["min_ew1", "min_ew2", "st_ew2", "tgame", "v_same_d", "v_oth_d", "v_tot", "trend"]
CTX = ["min_ew5", "min_ew20", "min_sd", "st_l1", "st_ew20", "rest", "career", "since_gap", "sgames", "newteam", "team_net", "opp_net", "edge", "b2b", "home", "posc", "missed", "month", "post", "pace_t", "pace_o"]


# ------------------------------------------------------------------ absences (used twice: last completed game for CORE, injury report for DAY)
VK = ["g", "f", "c", "fga", "ast", "reb", "fta"]
@njit(cache=False)
def _baked(V, hti, pid, tid, lam):
    n = len(hti); m = V.shape[1]; B = np.zeros((n, m)); s = np.zeros(m); w = 0.
    for i in range(n):
        if i == 0 or pid[i] != pid[i - 1] or tid[i] != tid[i - 1]: s[:] = 0; w = 0.
        w = w * lam + 1; s = s * lam + V[hti[i]]; B[i] = s / w
    return B

def fade(miss): return np.clip(1 - np.maximum(miss, 0.) / 15., 0., 1.)      # a long absence is already in everybody's recent games

def absent_vec(rows, FX, absent):
    """per row: his normal workload if absent (minutes by position group, shot/assist/rebound/free-throw volume)"""
    F = FX["F"]; m10 = np.nan_to_num(F.min_ew10.values); m10 = np.where(m10 >= 10, m10, 0.) * absent; pc = F.posc.values; f_ = {s: j for j, s in enumerate(FULL)}
    return np.column_stack([m10 * (pc == 1), m10 * (pc == 2), m10 * (pc == 3)] + [m10 * FX["rs"][:, f_[k]] for k in ("fga", "ast", "reb", "fta")])

def add_vacancy(h, t, rows, FX, played):
    """vacated workload of every completed game, what is already baked into each player's recent games, and what was missing in the team's latest game"""
    done = dict(zip(zip(t.tid.values, t.gid.values), range(len(t)))); ti = np.array([done.get(k, -1) for k in zip(rows.tid.values, rows.gid.values)])
    ab = (ti >= 0) & ~played & np.isin(rows.src.values, [1, 9]); ms = np.nan_to_num(FX["F"].missed.values); X = absent_vec(rows, FX, ab * fade(ms)); V = np.zeros((len(t), X.shape[1])); g = ti >= 0
    for j in range(X.shape[1]): V[:, j] = np.bincount(ti[g], X[g, j], len(t))
    B = _baked(V, FX["hti"].astype(np.int64), h.pid.values.astype(np.int64), h.tid.values.astype(np.int64), .5 ** (1 / 4)); ix = FX["ix"]; J = np.maximum(ix, 0)
    bk = np.where(((ix >= 0) & (h.tid.values[J] == rows.tid.values))[:, None], B[J], np.nan); lv = np.where((FX["t_ix"] >= 0)[:, None], V[np.maximum(FX["t_ix"], 0)], np.nan)
    own = absent_vec(rows, FX, (ms >= 1) * fade(ms - 1)); lv = lv - own     # his own absence is not vacated work for him
    pc = FX["F"].posc.values.astype(int) - 1; i = np.arange(len(rows)); F = FX["F"]
    F["v_same_d"] = lv[i, pc] - bk[i, pc]; F["v_oth_d"] = lv[:, :3].sum(1) - lv[i, pc] - bk[:, :3].sum(1) + bk[i, pc]; F["v_tot"] = lv[:, :3].sum(1); F["trend"] = F.min_ew2 - F.min_ew10
    FX["bk"] = bk; FX["lv"] = lv
    return FX

def day_features(rows, FX, status, mp):
    """status: per row 'O','D','Q','P','A','X' (listed by another team today),'' (not on the report) or 'N' (team not submitted by the cut-off: its last absentees are presumed at 0.7)."""
    F = FX["F"]; miss = np.nan_to_num(F.missed.values); gone = rows.src.values == 9; s1 = np.isin(rows.src.values, [1, 9]); pc = F.posc.values.astype(int) - 1; i = np.arange(len(rows)); m10 = np.nan_to_num(F.min_ew10.values)
    w = np.select([np.isin(status, ["O", "D", "X"]) | gone, (status == "N") & (miss >= 1), (status == "") & (miss >= 5)], [1., .7, .7], 0.) * s1; fd = fade(miss); wq = np.where(status == "Q", 1., 0.) * s1
    code = pd.factorize(rows.gid.values.astype(np.int64) * 100 + rows.tid.values % 100)[0]; ng = code.max() + 1
    def tot(x, by=None): k = code if by is None else code * 4 + by; return np.bincount(k, x, ng * (1 if by is None else 4))[k] - x
    X = absent_vec(rows, FX, w * fd); Vt = np.column_stack([tot(X[:, j]) for j in range(X.shape[1])]); XQ = absent_vec(rows, FX, wq); Vq = np.column_stack([tot(XQ[:, j]) for j in range(3)])
    bk = np.nan_to_num(FX["bk"]); act = (1 - w) * s1 * np.maximum(0, 1 - .1 * miss); stl = np.nan_to_num(F.st_l1.values) * (miss < 1); A = {}
    A["d_same"] = Vt[i, pc] - bk[i, pc]; A["d_oth"] = Vt[:, :3].sum(1) - Vt[i, pc] - bk[:, :3].sum(1) + bk[i, pc]; A["d_tot"] = A["d_same"] + A["d_oth"]
    for j, k in enumerate(VK[3:]): A["d_" + k] = Vt[:, 3 + j] - bk[:, 3 + j]
    A["vt"] = Vt[:, :3].sum(1); A["vsame"] = Vt[i, pc]; A["vq"] = Vq.sum(1); A["vq_same"] = Vq[i, pc]
    nw = w * (miss < 1); A["new_out"] = tot(nw * m10); A["new_same"] = tot(nw * m10, pc); rt = (1 - w) * (miss >= 1) * (miss < 15) * s1; A["ret"] = tot(rt * m10); A["ret_same"] = tot(rt * m10, pc)
    A["st_out"] = tot(w * stl); A["st_out_same"] = tot(w * stl, pc); A["act_min"] = tot(act * mp) + mp; A["act_same"] = tot(act * mp, pc)
    z = pd.DataFrame({"c": code, "p": pc, "v": np.where(~s1, -2., np.where(w >= .7, -1., mp * act))}); A["rk"] = z.groupby("c").v.rank(ascending=False, method="first").values; A["rk_same"] = z.groupby(["c", "p"]).v.rank(ascending=False, method="first").values
    A["q"] = (status == "Q") * 1.; A["pr"] = (status == "P") * 1.; A["av"] = (status == "A") * 1.; A["od"] = np.isin(status, ["O", "D", "X"]) * 1.; A["ns"] = (status == "N") * 1.; A["mis_"] = miss
    return pd.DataFrame(A)


# ------------------------------------------------------------------ model helpers
def fit(X, y, params, rounds, w=None, init=None):
    p = dict(verbosity=-1, num_leaves=10, learning_rate=.03, min_data_in_leaf=400, feature_fraction=.6, bagging_fraction=.8, bagging_freq=1, lambda_l2=5., seed=7, deterministic=True, force_col_wise=True, num_threads=os.cpu_count()); p.update(params)
    return lgb.train(p, lgb.Dataset(np.asarray(X, np.float32), np.asarray(y, float), weight=w, init_score=init), rounds).model_to_string(importance_type="gain")
_BC = {}
def pred(ms, X, raw=False):
    """always predicts from the stored text model, so history and live go through the same object"""
    k = hash(ms)
    if k not in _BC: _BC[k] = lgb.Booster(model_str=ms)
    return _BC[k].predict(np.asarray(X, np.float32), raw_score=raw, num_threads=os.cpu_count())
def dev(y, mu): mu = np.maximum(mu, 1e-3); return 2 * (np.where(y > 0, y * np.log(np.maximum(y, 1e-9) / mu), 0) - (y - mu))
def lgt(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(x): return 1 / (1 + np.exp(-x))
def logit_fit(X, y, l2=1., it=40):
    X = np.column_stack([np.ones(len(y)), X]); b = np.zeros(X.shape[1])
    for _ in range(it):
        p = sig(X @ b); s = np.linalg.solve((X.T * np.maximum(p * (1 - p), 1e-9)) @ X + l2 * np.eye(len(b)), X.T @ (y - p) - l2 * b); b += s
        if np.abs(s).max() < 1e-9: break
    return b

# ------------------------------------------------------------------ distributions and pricing
def cdf(kind, mu, phi, k):
    """raw P(X <= k)"""
    mu = np.maximum(np.asarray(mu, float), .003); phi = np.asarray(phi, float)
    if kind == "gamma": return np.where(k <= 0, 0., st.gamma.cdf(np.maximum(k, 0.), mu / phi, scale=phi))
    if kind == "bern": return np.where(k < 0, 0., np.where(k >= 1, 1., 1 - np.minimum(mu, .999)))
    if kind == "bb4":
        a = np.clip(mu / 4, .002, .998); s = 1 / np.clip(phi, .01, .95) - 1; return np.where(k < 0, 0., np.where(k >= 4, 1., st.betabinom.cdf(np.clip(np.floor(k + 1e-9), 0, 4), 4, a * s, (1 - a) * s)))
    ph = np.maximum(phi, 1.02); return np.where(k < 0, 0., st.nbinom.cdf(np.floor(np.maximum(k, 0) + 1e-9), mu / (ph - 1), 1 / ph))
def gmap(u, G): x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; r = np.arange(len(u)); return G[r, i] * (1 - f) + G[r, i + 1] * f
def price(prop, mu, phi, line, G):
    """-> P(over), P(under), P(push); G (n,51) calibration map rows. Same arithmetic as nba_research.x2_bv2_px()."""
    kind = DIST[prop]; line = np.asarray(line, float); integ = np.abs(line - np.round(line)) < 1e-6
    if kind == "gamma": u = gmap(cdf(kind, mu, phi, line), G); return 1 - u, u, np.zeros(len(u))
    hi = cdf(kind, mu, phi, np.floor(line + 1e-6)); lo = np.where(integ, cdf(kind, mu, phi, np.floor(line + 1e-6) - 1), hi)
    if kind != "bern": hi = gmap(hi, G); lo = np.where(integ, gmap(lo, G), hi)
    return 1 - hi, lo, hi - lo
def binof(mu, cuts): return (np.asarray(mu, float)[:, None] > np.asarray(cuts, float)[None, :]).sum(1)


# ------------------------------------------------------------------ one month: fit and predict
def age(D, m0): return .5 ** ((m0 - D).dt.days.values / 500.)
def xmin(FX): return FX["F"][MINF1 if OPT["minfeat"] == "ext" else MINF0].values
def xrate(FX, s, mu0, mp):
    j = FULL.index(s); f_ = [FULL.index(k) for k in BASE]
    L = [np.log(mu0), mp, FX["rs"][:, j] * 36, FX["of"][:, j], FX["ofp"][:, j], FX["R"][:, :, j], FX["mg"][s], FX["vr"][s], FX["R"][:, 2, f_], FX["F"][CTX].values]
    if OPT["ratefeat"] == "ext": L += [FX["comp"][s] * 36, FX["comp"][s] / np.maximum(FX["rs"][:, j], 1e-6)] if s in FX["comp"] else []; L += [FX["F"][["v_tot", "v_same_d", "v_oth_d", "min_ew2"]].values]
    X = np.column_stack(L); X[~np.isfinite(X)] = np.nan; return X
def mu_formula(FX, s, mp): j = FULL.index(s); return np.maximum(mp * FX["rs"][:, j] * (.5 * FX["of"][:, j] + .5 * FX["ofp"][:, j]), .003)
WG = {"reb": .5, "stl": .5, "fga": .5, "fg2a": .5, "dreb": .5}      # weight of the boosted correction against the plain formula (1 = all); chosen on 2024-25

def fit_means(FX, y, D, played, m0, layer, core=None):
    """layer 'C': minutes, play, quarter minutes, rates. layer 'D': corrections on top of the CORE out-of-fold numbers."""
    B = {}; w = age(D, m0)
    if layer == "C":
        tr = played & (D < m0).values; X = xmin(FX); ym = y["min"].values
        B["min"] = [fit(X[tr], ym[tr], {"objective": "regression"}, OPT["min_rounds"], w[tr]), fit(X[tr], ym[tr], {"objective": "l1"}, OPT["min_rounds"], w[tr])]
        a = (FX["src1"]) & (D < m0).values; B["play"] = fit(X[a], played[a].astype(float), {"objective": "binary"}, 150, w[a]); mp = pmin(B, FX); B["q"] = []
        for i in range(4):
            g = tr & ~np.isnan(y.min_q1.values); off = np.maximum(mp * FX["SH"][f"min_q{i+1}"], .1); B["q"].append(fit(np.column_stack([X[g], np.log(off[g]), FX["SH"][f"min_q{i+1}"][g]]), y[f"min_q{i+1}"].values[g] + 1e-6, {"objective": "poisson"}, 80, w[g], np.log(off[g])))
        B["r"] = {}
        for s in FULL:
            ys = y[s].values; g = tr & ~np.isnan(ys)
            if g.sum() < 3000: B["r"][s] = None; continue
            mu0 = mu_formula(FX, s, mp); B["r"][s] = fit(xrate(FX, s, mu0, mp)[g], ys[g], {"objective": "poisson"}, OPT["rate_rounds"], w[g], np.log(mu0[g]))
    else:
        # only dates that have real injury reports (2024-10 on). Until 1,500 such player-games exist DAY = CORE: actual absences of 2023-24 as a stand-in biased DAY minutes by -0.8
        mp, MU, AX, oof = core["mp"], core["MU"], core["AX"], core["oof"] & (D >= "2024-10-01").values; tr = played & oof & (D < m0).values & ~np.isin(core["status"], ["O", "X"]); ym = y["min"].values
        if tr.sum() < 1500: return None
        X = np.column_stack([mp, xmin(FX), AX.values]); B["min"] = fit(X[tr], ym[tr] - mp[tr], {"objective": "regression"}, 250, w[tr])
        a = FX["src1"] & oof & (D < m0).values; B["play"] = fit(np.column_stack([core["pp"], X])[a], played[a].astype(float), {"objective": "binary"}, 150, w[a]); mb = np.clip(mp + pred(B["min"], X), 1, 43); B["r"] = {}
        for s in FULL:
            ys = y[s].values; g = tr & ~np.isnan(ys) & np.isfinite(MU[s])
            if g.sum() < 1500: B["r"][s] = None; continue
            b0 = np.maximum(MU[s] * mb / mp, .003); B["r"][s] = fit(xday(FX, AX, s, b0, mb, mp)[g], ys[g], {"objective": "poisson"}, 80, w[g], np.log(b0[g]))
    return B

def pmin(B, FX): X = xmin(FX); return np.clip(OPT["w_l1"] * pred(B["min"][1], X) + (1 - OPT["w_l1"]) * pred(B["min"][0], X), 1, 42)
def xday(FX, AX, s, b0, mb, mp): return np.column_stack([np.log(b0), mb, mb / mp, FX["F"].posc.values, FX["rs"][:, FULL.index(s)] * 36, FX["R"][:, 2, [FULL.index(k) for k in ("fga", "ast", "reb", "fta")]], AX.values])

def pfit(Z, v, w, it=25):
    """weighted Poisson regression with log link, started at 'keep the forecast'"""
    b = np.zeros(Z.shape[1]); b[1] = 1.
    for _ in range(it):
        m = np.exp(np.clip(Z @ b, -8, 6)); s = np.linalg.solve((Z.T * (w * m)) @ Z + 1e-6 * np.eye(len(b)), Z.T @ (w * (v - m))); b += s
        if np.abs(s).max() < 1e-9: break
    return b
def qref(FX, s, i, mp):
    """long-run reference for a quarter: steadier minutes x slow own rate x the league's quarter share as of the day before"""
    j = FULL.index(s); r80 = np.where(np.isfinite(FX["R"][:, 4, j]), FX["R"][:, 4, j] / 36, FX["rs"][:, j]); m = .5 * np.nan_to_num(FX["F"].min_ew20.values, nan=12.) + .5 * mp
    return np.maximum(m * (.7 * r80 + .3 * FX["rs"][:, j]) * FX["LS"][f"{s}_q{i}"], .003)
def fit_quarters(FX, y, D, played, m0, C):
    """quarter forecasts were over-confident (lab 2): log E = a + b log(forecast) + c log(reference), from earlier months' out-of-fold forecasts"""
    past = played & C["oof"] & (D < m0).values & (C["mp"] >= 8) & ~np.isnan(y.min_q1.values)
    if past.sum() < 5000: return None
    w = age(D, m0)[past]; fx = sub(FX, past); return {f"{s}_q{i}": [float(v) for v in pfit(np.column_stack([np.ones(past.sum()), np.log(C["RQ"][f"{s}_q{i}"][past]), np.log(qref(fx, s, i, C["mp"][past]))]), y[f"{s}_q{i}"].values[past], w)] for s in BASE for i in "1234"}

def finish_means(MU, FX, mp, qm, qs=None, RQ=None):
    """combos and periods from the 18 full-game means: quarter mean = full mean x his shrunk quarter share x (expected / usual quarter minutes), then pulled to the reference"""
    adj = [qm[i] / np.maximum(mp * FX["SH"][f"min_q{i+1}"], .1) for i in range(4)]
    for s in BASE:
        z = [FX["SH"][f"{s}_q{i+1}"] * adj[i] for i in range(4)]; tot = sum(z); k = np.where(tot > 1, 1 / tot, 1.)
        if RQ is not None:
            for i in range(4): RQ[f"{s}_q{i+1}"] = np.maximum(MU[s] * z[i] * k, .003)
        if qs:
            z = [np.exp(np.clip(qs[f"{s}_q{i+1}"][0] + qs[f"{s}_q{i+1}"][1] * np.log(np.maximum(MU[s] * z[i] * k, .003)) + qs[f"{s}_q{i+1}"][2] * np.log(qref(FX, s, str(i + 1), mp)), -8, 6)) / MU[s] for i in range(4)]; tot = sum(z); k = np.where(tot > 1, 1 / tot, 1.)
        for i in range(4): MU[f"{s}_q{i+1}"] = np.maximum(MU[s] * z[i] * k, .003)
        MU[s + "_h1"] = MU[s + "_q1"] + MU[s + "_q2"]; MU[s + "_h2"] = np.maximum(MU[s] - MU[s + "_h1"], .003)
    for x in [""] + ["_" + a for a in PERIODS]:
        for k, w in CW.items(): MU[k + x] = np.maximum(sum(MU[a + x] * v for a, v in w.items()), .05 if not x else .01)
    return MU

def sub(FX, m):
    o = {k: FX[k][m] for k in ("R", "rs", "of", "ofp", "bk", "lv", "ix", "t_ix", "src1")}; o["F"] = FX["F"][m].reset_index(drop=True)
    for k in ("vr", "mg", "comp", "SH", "LS"): o[k] = {a: b[m] for a, b in FX[k].items()}
    return o

def predict_core(B, FX, qs=None):
    mp = pmin(B, FX); X = xmin(FX); MU = {}; RQ = {}
    qm = [np.maximum(mp * FX["SH"][f"min_q{i+1}"], .1) * np.exp(pred(B["q"][i], np.column_stack([X, np.log(np.maximum(mp * FX["SH"][f"min_q{i+1}"], .1)), FX["SH"][f"min_q{i+1}"]]), True)) for i in range(4)]
    for s in FULL:
        mu0 = mu_formula(FX, s, mp); m = mu0
        if B["r"][s]: g = mu0 * np.exp(pred(B["r"][s], xrate(FX, s, mu0, mp), True)); w = WG.get(s, 1.); m = w * g + (1 - w) * mu0
        MU[s] = np.maximum(m, .003)
    return dict(mp=mp, pp=pred(B["play"], X), qm=qm, MU=finish_means(MU, FX, mp, qm, qs, RQ), RQ=RQ)

def predict_day(B, FX, core, AX, qs=None):
    mp = core["mp"]
    if B is None: return dict(mp=mp.copy(), pp=core["pp"].copy(), qm=core["qm"], MU={k: v.copy() for k, v in core["MU"].items()})
    X = np.column_stack([mp, xmin(FX), AX.values]); mb = np.clip(mp + pred(B["min"], X), 1, 43); MU = {}
    for s in FULL:
        b0 = np.maximum(core["MU"][s] * mb / mp, .003); MU[s] = np.maximum(b0 * np.exp(pred(B["r"][s], xday(FX, AX, s, b0, mb, mp), True)), .003) if B["r"][s] else b0
    qm = [a * mb / mp for a in core["qm"]]
    return dict(mp=mb, pp=pred(B["play"], np.column_stack([core["pp"], X])), qm=qm, MU=finish_means(MU, FX, mb, qm, qs))

PHX = ["min_sd", "min_ew20", "st_ew20", "career", "since_gap", "missed", "posc", "mis", "newteam"]
def xphi(FX, s, mu, mp): return np.column_stack([np.log(np.maximum(mu, .003)), mp, mu / np.maximum(mp, 1), FX["vr"].get(s, FX["vr"]["pts"]), FX["vr"]["min"], FX["F"][PHX].values])

def fit_dist(FX, y, D, played, m0, P):
    """dispersion, tail props and calibration maps from earlier months' out-of-fold predictions only. P: dict(mp, MU, oof)"""
    B = {"phi": {}, "cal": {}, "x": {}, "mq": None}; mp, MU = P["mp"], P["MU"]; past = played & P["oof"] & (D < m0).values; rng = np.random.default_rng(1); u01 = rng.random(len(D)); recent = (D >= m0 - pd.Timedelta(days=800)).values
    for s in FPROPS + PPROPS:
        ys = y[s].values; g = past & ~np.isnan(ys); r2 = (ys - MU[s]) ** 2 / np.maximum(MU[s], .01)
        if g.sum() < 1500: B["phi"][s] = ("c", 3. if s in ("pts", "pra", "pr", "pa", "fantasy") else 1.4); continue
        cap = np.quantile(r2[g], .999)
        if s in FPROPS: B["phi"][s] = ("g", fit(xphi(FX, s, MU[s], mp)[g], np.minimum(r2[g], cap) + 1e-3, {"objective": "gamma", "num_leaves": 7}, 80))
        else:
            e = np.quantile(MU[s][g], [.2, .4, .6, .8, .93]); b = binof(MU[s], e); gm = np.minimum(r2[g], cap).mean(); v = [(np.minimum(r2[g & (b == k)], cap).sum() + 200 * gm) / ((g & (b == k)).sum() + 200) for k in range(6)]; B["phi"][s] = ("b", [float(x) for x in e], [float(x) for x in v])
    if past.sum() >= 1500:      # minutes if he plays: 10% / 90% points and spread around the expectation, by size of role and volatility
        z = y["min"].values[past] - mp[past]; b = mbin(FX, mp)[past]; B["mq"] = [[float(np.quantile(v, .1)), float(np.quantile(v, .9)), float(np.sqrt(np.mean(v ** 2)))] for v in ((z[b == j] if (b == j).sum() >= 100 else z) for j in range(18))]
    PH = phis(B, FX, MU, mp)
    # double-double / triple-double: logistic on the raw 10+ probabilities; quarters with N+ points: expected count from the four quarter distributions
    if past.sum() >= 5000:
        Z = xdd(MU, PH); B["x"]["dd"] = logit_fit(Z[past], y.dd.values[past]).tolist(); B["x"]["td"] = logit_fit(Z[past], y.td.values[past], 5.).tolist()
    for k in (3, 5):
        yq = y[f"qtr{k}"].values; g = past & ~np.isnan(yq)
        if g.sum() < 5000: continue
        e = xqt(MU, PH, k); b = logit_fit(np.repeat(lgt(e[g] / 4), 4), (np.arange(4)[None, :] < yq[g][:, None]).astype(float).ravel()); p = sig(b[0] + b[1] * lgt(e[g] / 4)); v = np.sum((yq[g] - 4 * p) ** 2) / np.sum(4 * p * (1 - p)); B["x"][f"qtr{k}"] = [float(b[0]), float(b[1]), float(np.clip((v - 1) / 3, .01, .9))]
    xtra(B, MU, PH)
    for s in PROPS:
        if DIST[s] == "bern": continue
        ys = y[s].values; g = past & recent & ~np.isnan(ys) & (mp >= 8)
        if g.sum() < 1500: B["cal"][s] = None; continue
        mu = f32(MU[s][g]); ph = q3(PH[s][g]); a = ys[g]; hi = cdf(DIST[s], mu, ph, a); lw = hi if DIST[s] == "gamma" else cdf(DIST[s], mu, ph, a - 1); u = lw + u01[g] * (hi - lw)
        cuts = f32(np.quantile(mu, [.25, .5, .75, .9])); b = binof(mu, cuts); G = np.zeros((NQ, 51))
        for k in range(NQ): z = np.sort(u[b == k]); G[k] = (np.searchsorted(z, UG, "right") + 150 * UG) / (len(z) + 150); G[k, 0] = 0; G[k, -1] = 1
        B["cal"][s] = [[float(x) for x in cuts], [[float(x) for x in f32(np.round(r, 5))] for r in G]]
    return B
def mbin(FX, mp): return np.searchsorted([10, 16, 22, 28, 33], mp) * 3 + np.searchsorted([5, 7.5], np.nan_to_num(FX["F"].min_sd.values, nan=6.))
def minq(B, FX, mp): a = np.array(B["mq"] or [[-9., 8., 7.]] * 18)[mbin(FX, mp)]; return np.clip(mp + a[:, 0], 0, 48), np.clip(mp + a[:, 1], 0, 53), a[:, 2]
def f32(x): return np.asarray(x, np.float32).astype(float)
def q3(x): return np.clip(np.round(np.asarray(x) * 1000), 1, 32000) / 1000
def xdd(MU, PH): p = [np.clip(1 - cdf("nb", MU[s], PH[s], np.full(len(MU[s]), 9.)), 1e-5, 1 - 1e-5) for s in ("pts", "reb", "ast")]; a, b, c = p; d = a * b + a * c + b * c - 2 * a * b * c; return np.column_stack([lgt(a), lgt(b), lgt(c), lgt(d), lgt(a * b * c)])
def xqt(MU, PH, k): return np.clip(sum(1 - cdf("nb", MU[f"pts_q{i}"], PH[f"pts_q{i}"], np.full(len(MU["pts"]), k - 1.)) for i in "1234"), .001, 3.999)
def phis(B, FX, MU, mp):
    PH = {}
    for s in FPROPS + PPROPS:
        z = B["phi"][s]; lo = 1.02 if DIST[s] == "nb" else .2
        PH[s] = np.clip(np.full(len(mp), z[1]) if z[0] == "c" else pred(z[1], xphi(FX, s, MU[s], mp)) if z[0] == "g" else np.array(z[2])[binof(MU[s], z[1])], lo, 30)
    return PH
def xtra(B, MU, PH):
    n = len(MU["pts"])
    for k in ("dd", "td"): z = xdd(MU, PH); b = B["x"].get(k); MU[k] = np.clip(sig(np.column_stack([np.ones(n), z]) @ np.array(b)) if b else sig(z[:, 3 if k == "dd" else 4]), 1e-4, .999); PH[k] = np.ones(n)
    for k in (3, 5): e = xqt(MU, PH, k); b = B["x"].get(f"qtr{k}") or [0., 1., .1]; MU[f"qtr{k}"] = 4 * sig(b[0] + b[1] * lgt(e / 4)); PH[f"qtr{k}"] = np.full(n, b[2])
def predict_dist(B, FX, P): PH = phis(B, FX, P["MU"], P["mp"]); xtra(B, P["MU"], PH); return PH
def calrows(B, prop, mu):
    c = B["cal"].get(prop)
    if not c: return np.tile(UG, (len(mu), 1))
    return np.array(c[1])[binof(f32(mu), c[0])]

def pack(B): return lzma.compress(json.dumps(B).encode(), preset=4)
def unpack(b): return json.loads(lzma.decompress(bytes(b)))


# ------------------------------------------------------------------ injury report, as of the cut-off
TEAMS = {"Atlanta Hawks": 1610612737, "Boston Celtics": 1610612738, "Cleveland Cavaliers": 1610612739, "New Orleans Pelicans": 1610612740, "Chicago Bulls": 1610612741, "Dallas Mavericks": 1610612742, "Denver Nuggets": 1610612743,
         "Golden State Warriors": 1610612744, "Houston Rockets": 1610612745, "LA Clippers": 1610612746, "Los Angeles Clippers": 1610612746, "Los Angeles Lakers": 1610612747, "Miami Heat": 1610612748, "Milwaukee Bucks": 1610612749,
         "Minnesota Timberwolves": 1610612750, "Brooklyn Nets": 1610612751, "New York Knicks": 1610612752, "Orlando Magic": 1610612753, "Indiana Pacers": 1610612754, "Philadelphia 76ers": 1610612755, "Phoenix Suns": 1610612756,
         "Portland Trail Blazers": 1610612757, "Sacramento Kings": 1610612758, "San Antonio Spurs": 1610612759, "Oklahoma City Thunder": 1610612760, "Toronto Raptors": 1610612761, "Utah Jazz": 1610612762, "Memphis Grizzlies": 1610612763,
         "Washington Wizards": 1610612764, "Detroit Pistons": 1610612765, "Charlotte Hornets": 1610612766}
def nkey(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower(); z = [re.sub(r"[^a-z]", "", x) for x in s.split()]; return "".join(x for x in z if x not in ("jr", "sr", "ii", "iii", "iv", "v", ""))
def publish_utc(files):
    """publish time from the PDF file name (ET with daylight saving; old hourly names are :30 reports). The stored snapshot_ts is NOT used."""
    m = pd.Series(files).str.extract(r"(\d{4}-\d\d-\d\d)_(\d\d)(?:_(\d\d))?([AP]M)"); hh = m[1].astype(float) % 12 + np.where(m[3] == "PM", 12, 0)
    z = pd.to_datetime(m[0]) + pd.to_timedelta(hh, unit="h") + pd.to_timedelta(np.where(m[2].isna(), 30, m[2].astype(float)), unit="m"); return z.dt.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward").dt.tz_convert("UTC")
def cutoffs(raw, dates):
    """one DAY cut-off per slate date: 15:20 ET, or 85 minutes before the slate's first tip when that is earlier. (P3 starts at 16:15 ET or first tip - 30 min.)"""
    s = raw["s"][["gid", "d", "tip"]]; t = raw["t"][["gid", "d"]].drop_duplicates("gid"); z = pd.concat([s, t[~t.gid.isin(set(s.gid))].merge(raw["sg"], on="gid", how="left")]); z["tip"] = pd.to_datetime(z.tip, utc=True, format="ISO8601"); f = z.groupby("d").tip.min(); o = {}
    for d in dates:
        c = (pd.Timestamp(d) + pd.Timedelta(hours=15, minutes=20)).tz_localize("America/New_York").tz_convert("UTC"); x = f.get(pd.Timestamp(d)); o[pd.Timestamp(d)] = c if x is None or pd.isna(x) else min(c, x - pd.Timedelta(minutes=85))
    return o
def load_reports(c, d0, d1, extra=None):
    L = []
    for a in pd.date_range(pd.Timestamp(d0).replace(day=1), d1, freq="MS"):
        x, y_ = max(a, pd.Timestamp(d0)), min(a + pd.offsets.MonthEnd(0), pd.Timestamp(d1))
        L.append(q(c, f"SELECT game_date d, team, player_name nm, left(status,1) s, split_part(source_url,'Report_',2) f FROM nba_daily.injury_report_snapshots WHERE game_date BETWEEN '{x.date()}' AND '{y_.date()}'"))
    L = [x for x in L if len(x)]
    if extra is not None and len(extra): L.append(extra)
    if not L: return pd.DataFrame(columns=["d", "nm", "s", "f", "tid", "ts"])
    z = pd.concat(L, ignore_index=True).drop_duplicates(); fs = pd.Series(z.f.unique()); z["ts"] = z.f.map(dict(zip(fs, publish_utc(fs)))); z = z[z.ts.notna()].copy(); z["d"] = pd.to_datetime(z.d); z["tid"] = z.team.map(TEAMS); return z[z.tid.notna()]
def load_names(c):
    z = pd.concat([q(c, "SELECT player_id::bigint pid, display_name nm FROM nba_ref.player_name_map WHERE player_id ~ '^[0-9]+$'"), q(c, "SELECT nba_player_id pid, alias_value nm FROM nba_ref.player_aliases WHERE nba_player_id IS NOT NULL"), q(c, "SELECT nba_player_id pid, full_name nm FROM nba_ref.players WHERE nba_player_id IS NOT NULL")])
    z = z[z.nm.notna()].copy(); z["k"] = z.nm.map(nkey); z = z.sort_values("pid", kind="stable"); return dict(zip(z.k, z.pid.astype(int)))    # two players with one name: the newer NBA id
def listings(rep, cuts, names):
    """every player line of the report in force at each date's cut-off: d, tid, pid, s, ts. A team that had not submitted by then uses its last submitted report of that date; if there is none it gets
    one line pid 0, s 'N'. Every date with a report also has one line tid 0, pid 0, s 'T' (the report's publish time)."""
    out = []; nm = {x: names.get(nkey(" ".join(reversed(x.split(",", 1))))) for x in rep.nm.dropna().unique() if "," in x} if len(rep) else {}
    for d, g in rep.groupby("d") if len(rep) else []:
        g = g[g.ts <= cuts[d]] if d in cuts else g.iloc[:0]
        if not len(g): continue
        lt = g.ts.max(); out.append((d, 0, 0, "T", lt)); ns = set(g.tid[(g.ts == lt) & (g.s == "N")])
        for tid, k in g.groupby("tid"):
            z = k[k.s != "N"]
            if tid in ns:
                if not len(z): out.append((d, int(tid), 0, "N", lt)); continue
                z = z[z.ts == z.ts.max()]
            else: z = z[z.ts == lt]
            out += [(d, int(tid), int(nm[a]), b, lt) for a, b in zip(z.nm, z.s) if nm.get(a)]
    o = pd.DataFrame(out, columns=["d", "tid", "pid", "s", "ts"]); o["d"] = pd.to_datetime(o.d); return o.sort_values(["d", "tid", "pid", "s"]).drop_duplicates(["d", "tid", "pid"]).reset_index(drop=True)
def statuses(rows, lst):
    """status letter per row. 'X' = today's report lists him with another team."""
    k = lst[lst.pid > 0].drop_duplicates(["d", "pid"], keep="last"); z = rows[["d", "tid", "pid"]].merge(k.rename(columns={"tid": "ltid"})[["d", "pid", "ltid", "s"]], on=["d", "pid"], how="left")
    ns = set(zip(lst.d[lst.s == "N"], lst.tid[lst.s == "N"])); T = set(lst.d[lst.s == "T"]); no = np.array([(a not in T) or ((a, b) in ns) for a, b in zip(rows.d, rows.tid)], bool)
    return np.where(z.ltid.notna().values, np.where(z.ltid.values == z.tid.values, z.s.fillna("").values.astype(str), "X"), np.where(no, "N", "")).astype("<U1")


# ------------------------------------------------------------------ assembled views
def assemble(raw, lst, before=None):
    """features for every candidate row; lst = listings(); before = D gives the live path (nothing dated >= D is visible except the schedule and D's own report as of the cut-off)"""
    h, t, S = prep(raw, before); ro = raw["ro"] if before is None else raw["ro"][raw["ro"].d < before]
    if before is not None: S = S[S.d <= before]
    else: S = S[S.d <= h.d.max()]
    lst = lst if before is None else lst[lst.d <= before]; rows = universe(h, S, ro, lst); rows["posg"] = rows.pid.map(dict(zip(raw["pos"].pid, raw["pos"].pos.astype(str).str[0]))).fillna("F")     # position: the static list, never his later games
    y = rows[["pid", "gid"]].merge(outcomes(h), on=["pid", "gid"], how="left"); played = y["min"].notna().values
    FX = features(h, t, S, rows); FX["src1"] = rows.src.values == 1; FX = add_vacancy(h, t, rows, FX, played); return h, t, rows, y, played, FX

def blank(n): return dict(mp=np.full(n, np.nan), pp=np.full(n, np.nan), qm=[np.full(n, np.nan) for _ in range(4)], MU={s: np.full(n, np.nan) for s in PROPS}, PH={s: np.full(n, np.nan) for s in PROPS}, RQ={f"{s}_q{i}": np.full(n, np.nan) for s in BASE for i in "1234"}, oof=np.zeros(n, bool))
def put(P, m, o, PH=None):
    for k in ("mp", "pp"): P[k][m] = o[k]
    for i in range(4): P["qm"][i][m] = o["qm"][i]
    for s, v in o["MU"].items(): P["MU"][s][m] = v
    for s, v in o.get("RQ", {}).items(): P["RQ"][s][m] = v
    if PH is not None:
        for s, v in PH.items(): P["PH"][s][m] = v

def walk(rows, y, played, FX, status, months, bundles, on_fit=None, on_month=None):
    """months in order; a missing bundle is fitted on everything before the month, then the month is predicted from the (stored) bundle"""
    N = len(rows); D = rows.d; ym = D.dt.to_period("M"); C = blank(N); Y = blank(N); AXc = None
    for mth in months:
        m0 = mth.start_time; te = (ym == mth).values
        if not te.any(): continue
        fx = sub(FX, te); rs_ = rows[te].reset_index(drop=True)
        if mth not in bundles:
            b = {"version": VERSION, "month": str(mth), "opt": OPT, "C": fit_means(FX, y, D, played, m0, "C"), "qs": fit_quarters(FX, y, D, played, m0, C)}
            if C["oof"].any():
                b["Cd"] = fit_dist(FX, y, D, played, m0, C); b["D"] = fit_means(FX, y, D, played, m0, "D", dict(mp=C["mp"], pp=C["pp"], MU=C["MU"], AX=AXc, oof=C["oof"], status=status))
                b["Dd"] = fit_dist(FX, y, D, played, m0, Y)
            else: b["Cd"] = b["Dd"] = fit_dist(FX, y, D, played, m0, C); b["D"] = None
            bundles[mth] = unpack(pack(b)); log("fitted", mth)
            if on_fit: on_fit(mth, b)
        o, ph, od, phd, ax = month_predict(bundles[mth], rs_, fx, status[te])
        put(C, te, o, ph); put(Y, te, od, phd); C["oof"] |= te; Y["oof"] |= te
        if AXc is None: AXc = pd.DataFrame(np.full((N, ax.shape[1]), np.nan), columns=ax.columns)
        AXc.loc[te, :] = ax.values
        if on_month: on_month(mth, te, C, Y)
    return C, Y

def month_predict(b, rows, fx, status, want="CD"):
    """rows must hold complete games. Returns core means, core dispersion, day means, day dispersion, day features"""
    o = predict_core(b["C"], fx, b["qs"]); ph = predict_dist(b["Cd"], fx, o)
    if "D" not in want: return o, ph, None, None, None
    ax = day_features(rows, fx, status, o["mp"]); od = predict_day(b["D"], fx, o, ax, b["qs"]); return o, ph, od, predict_dist(b["Dd"], fx, od), ax
