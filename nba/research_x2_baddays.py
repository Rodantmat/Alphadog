#!/usr/bin/env python3
"""X2 BADDAYS: anatomy of bad days, pre-tip day predictors, day-level policies, portfolio variance. Research only.
Reads x2_legs / x2_base2* / x2_avail_minutes / x2_final_out (through research_x2_final, imported unchanged),
x2_betr_under_legs, x2_slipsim_legs (reproduction check only), x2_signals_game / x2_signals_player, nba_stats game logs.
Writes only nba_research.x2_baddays_legs and nba_research.x2_baddays_out.
env: STEP = build | dev | final.   dev never reads a row after 2026-06-30. final = once, pre-registered policies only."""
import os, sys, json, time, math, signal
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_final as F
import research_x2_pricing as PR

STEP = os.environ.get("STEP", "build")
T0 = time.time(); OUT = []; RNG = np.random.default_rng(20261224)
LT, OT = "nba_research.x2_baddays_legs", "nba_research.x2_baddays_out"
DEV_END, VAL_END = "2026-01-31", "2026-06-30"
STAKE = dict(prizepicks=5., underdog=2., betr=2., sleeper=5., fliff=10.)
BE3 = 6 ** (-1 / 3)
DEFP = ("steals", "blocks", "stocks", "dreb", "oreb")

def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def cl(v):
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float): return None if (v != v or abs(v) == float("inf")) else round(v, 4)
    return v
def emit(sec, show=True, **r):
    r = {k: cl(v) for k, v in r.items()}
    OUT.append((STEP, sec, len(OUT), json.dumps(r, default=str)))
    if show: print("R|" + sec + "|" + "|".join(f"{k}={v}" for k, v in r.items()), flush=True)

# ================================================================= build
def build_legs():
    c = F.conn()
    P = {}
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params' ORDER BY data->>'month'")
        for (d,) in cur.fetchall(): P[d["month"]] = d
    PHID = P[max(P)]["phid"]
    months = F.q(c, "SELECT DISTINCT to_char(game_date,'YYYY-MM') m FROM nba_research.x2_base2 ORDER BY 1").m.tolist()
    log("param months", min(P), max(P), "base months", len(months))
    cols = ("game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, mult, mult_src, mult_model, p_mkt, n_books, "
            "won, game_id, team, mins_to_tip")
    keep = []
    for m in months:
        first_def_only = m < min(P)      # no stored scoring parameters yet: only the defensive rule
        a = m + "-01"; b = str((pd.Timestamp(a) + pd.offsets.MonthEnd(0)).date())
        where = f"game_date BETWEEN '{a}' AND '{b}'"
        raw = F.q(c, f"SELECT {cols} FROM {F.LEGS} WHERE {where} AND playable AND line_type<>'promo'")
        if not len(raw): continue
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
        B = F.load_base(c, where)
        L = F.build(raw, B, PHID); del raw
        L["y"] = pd.to_numeric(L.won, errors="coerce").astype(float)
        L["be"] = F.breakevens(L)
        use = max([k for k in P if k <= m], default=min(P))
        hp, _, _ = F.final_of(L, F.deser(P[use]["c"]), F.deser(P[use]["r"]), P[use]["design"])
        L["hp"] = hp
        over = (L.side == "O").values
        L["pb"] = np.where(L.has, np.where(over, L.p_adj, 1 - L.p_adj), np.nan)          # availability-adjusted baseline, leg side
        xm = L.xm.values.astype(float)
        pm = 1 / (1 + np.exp(-xm))
        L["mkt"] = np.where(L["at"].values == 0, np.where(over, pm, 1 - pm), np.nan)      # exact-line price, leg side
        alt = L.is_alt.astype(str).isin(["t", "True", "true"])
        def take(S, sel, key, n, scol="pb"):
            S = S[np.isfinite(S[key])]
            S = S.sort_values(["d", key, "nk", "line"], ascending=[True, False, True, True], kind="stable").drop_duplicates(["d", "nk"])
            S = S.assign(rnk=S.groupby("d").cumcount()); S = S[S.rnk < n]
            keep.append(pd.DataFrame(dict(sel=sel, d=S.d.values, rnk=S.rnk.values, app=S.app.values, nk=S.nk.values, pid=S.pid.values, prop=S["prop"].values,
                line=S.line.values, side=S.side.values, be=S.be.values, p=S[scol].values, sc=S[key].values, y=S.y.values, mult=S.mult.values,
                team=S.team.values, mkt=S.mkt.values, mtt=S.mins_to_tip.values)))
        if not first_def_only:
            main = L.ltype.isin(["regular", "higher", "lower"]) & L.hp_ok & np.isfinite(L.be)
            pp = L[(L.app == "prizepicks") & main]
            take(pp[pp.side == "U"], "PP", "pb", 60)
            U = pp[pp.side == "U"]; take(U[~(U.mkt < .50)], "PPA", "pb", 60)
            take(pp[pp.side == "O"], "PPO", "pb", 10)
            ud = L[(L.app == "underdog") & (L.ltype == "regular") & (L.side == "U") & L.hp_ok & np.isfinite(L.be) & np.isfinite(L.hp)].copy()
            ud["score"] = ud.hp / ud.be - 1
            take(ud, "UD", "score", 60, scol="hp")
        d = L[L["prop"].isin(DEFP) & L.has & L.p_mkt.isna() & (L.side == "U") & np.isfinite(L.be) & (L.be > 0) & (L.be < 1.0001) & (
            ((L.app == "prizepicks") & (L["lt"] == "regular") & ~alt)
            | ((L.app == "underdog") & L["lt"].isin(["regular", "higher_payout", "lower_payout"]) & ~alt & (L.mult_src != "default") & L.mult.notna())
            | ((L.app == "betr") & (L["lt"] == "regular"))
            | (L.app.isin(["sleeper", "fliff"]) & (L["lt"] == "regular") & ~alt & L.mult.notna()))].copy()
        if len(d):
            d["ev"] = d.pb / d.be - 1
            take(d, "DEF", "ev", 40)
        log(m, "legs", len(L), "params", use)
        del L, B
    K = pd.concat(keep, ignore_index=True)
    # Betr: the frozen rule's stored scored legs (final HP), one leg per player, top 60
    X = F.q(c, "SELECT d, nk, pid, team, prop, line, side, won, hp, p_mktonly, mins_to_tip FROM nba_research.x2_betr_under_legs WHERE hp IS NOT NULL")
    for sel, side, n in (("BETR", "U", 60), ("BETRO", "O", 10)):
        S = X[X.side == side].sort_values(["d", "hp", "nk", "line"], ascending=[True, False, True, True], kind="stable").drop_duplicates(["d", "nk"])
        S = S.assign(rnk=S.groupby("d").cumcount()); S = S[S.rnk < n]
        K = pd.concat([K, pd.DataFrame(dict(sel=sel, d=S.d.values, rnk=S.rnk.values, app="betr", nk=S.nk.values, pid=S.pid.values, prop=S["prop"].values, line=S.line.values,
            side=S.side.values, be=BE3, p=S.hp.values, sc=S.hp.values, y=pd.to_numeric(S.won, errors="coerce").values, mult=np.nan, team=S.team.values,
            mkt=S.p_mktonly.values, mtt=S.mins_to_tip.values))], ignore_index=True)
    K["pid"] = pd.to_numeric(K.pid, errors="coerce").astype("Int64"); K["rnk"] = K.rnk.astype(int)
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {LT}")
        cur.execute(f"CREATE TABLE {LT} (sel text, d date, rnk int, app text, nk text, pid int, prop text, line real, side text, be real, p real, sc real, y real, mult real, team text, mkt real, mtt real)")
        names = "sel,d,rnk,app,nk,pid,prop,line,side,be,p,sc,y,mult,team,mkt,mtt"
        with cur.copy(f"COPY {LT} ({names}) FROM STDIN (FORMAT csv)") as cp:
            cp.write(K[names.split(",")].to_csv(index=False, header=False))
        cur.execute(f"SELECT count(*), pg_total_relation_size('{LT}')/1048576 FROM {LT}"); log("stored rows, MB", cur.fetchone())
    # reproduction against the slip study's UD top 15 (leg identity only, no outcomes)
    R = F.q(c, "SELECT game_date d, name_key nk, prop, line FROM nba_research.x2_slipsim_legs WHERE band='UD15D' AND game_date<='2026-06-30'")
    mine = K[(K.sel == "UD") & (K.rnk < 15) & (K.d <= "2026-06-30")]
    j = R.merge(mine[["d", "nk", "prop", "line"]], on=["d", "nk", "prop", "line"])
    log("UD15 overlap with x2_slipsim_legs UD15D", len(j), "of", len(R), "mine", len(mine))
    log("selection days", K.groupby("sel").d.nunique().to_dict())

# ================================================================= analysis data
def load():
    c = F.conn()
    hi = VAL_END if STEP == "dev" else "2026-12-31"
    K = F.q(c, f"SELECT * FROM {LT} WHERE d<='{hi}'")
    G = F.q(c, f"""SELECT game_date d, game_id, home_abbr, away_abbr, total, spread_home, blowout_p15, spread_move, total_move, is_playoffs, home_b2b, away_b2b,
        home_out_rot_n_w, away_out_rot_n_w, home_q_n_w, away_q_n_w, home_vac_min_new_w, away_vac_min_new_w,
        env_pace_ratio FROM nba_research.x2_signals_game WHERE game_date<='{hi}'""")
    Pl = F.q(c, f"""SELECT game_date d, replace(player_id,'nba_','') pid, min_std, min_l10, starter_share_l10, role_up, b2b_played,
        inj_status_w, tm_vac_min_new_w FROM nba_research.x2_signals_player WHERE game_date<='{hi}'""")
    Pl["pid"] = pd.to_numeric(Pl.pid, errors="coerce"); Pl = Pl.dropna(subset=["pid"]).drop_duplicates(["d", "pid"])
    logs = " UNION ALL ".join(f"SELECT game_date d, player_id, matchup, min, pts, fga, fta, oreb, tov FROM nba_stats.{t} WHERE game_date BETWEEN '2024-10-01' AND '{hi}'"
                              for t in ("player_game_log", "player_game_log_postseason"))
    A = F.q(c, logs); A["team"] = A.matchup.str[:3]; A["pid"] = pd.to_numeric(A.player_id.astype(str).str.replace("nba_", ""), errors="coerce")
    T = A.groupby(["d", "team"]).agg(tpts=("pts", "sum"), tmin=("min", "sum"), fga=("fga", "sum"), fta=("fta", "sum"), oreb=("oreb", "sum"), tov=("tov", "sum")).reset_index()
    T["poss"] = T.fga + .44 * T.fta - T.oreb + T.tov
    log("legs", len(K), "games", len(G), "player rows", len(Pl), "logs", len(A))
    A = A[["d", "pid", "min"]].dropna(subset=["pid"]).drop_duplicates(["d", "pid"]).sort_values(["pid", "d"]).reset_index(drop=True)
    # minutes volatility = std of the last 10 played games (x2_signals_player.min_std is a season-to-date MEAN, not a std)
    A["min_vol"] = A.groupby("pid")["min"].transform(lambda s: s.astype(float).rolling(10, min_periods=5).std())
    return K, G, Pl, A, T

def season(d): return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))
def period(d): return np.where(d <= DEV_END, "dev", np.where(d <= VAL_END, "val", "fin"))

def prep(K, G, Pl, A, T):
    G = G.copy()
    G["absspread"] = G.spread_home.abs()
    G = G.sort_values(["d", "game_id"]).reset_index(drop=True)
    # "high total" = above the 67th percentile of the previous 300 games' market totals (as-of)
    tot = G.total.values.astype(float); thr = np.full(len(G), np.nan); d = G.d.values.astype(str)
    for day in np.unique(d):
        s = np.searchsorted(d, day); h = tot[max(0, s - 300):s]; h = h[np.isfinite(h)]
        if len(h) >= 50: thr[d == day] = np.quantile(h, .67)
    G["hightot"] = np.where(np.isfinite(thr) & G.total.notna(), (G.total > thr).astype(float), np.nan)
    side = []
    for ab, op, pre in (("home_abbr", "away_abbr", "home"), ("away_abbr", "home_abbr", "away")):
        side.append(pd.DataFrame(dict(d=G.d, team=G[ab], opp=G[op], gid=G.game_id, total=G.total, absspread=G.absspread, blowp=G.blowout_p15,
            b2b=G[pre + "_b2b"].astype(str).isin(["t", "True", "true"]).astype(float), hightot=G.hightot)))
    TG = pd.concat(side, ignore_index=True).drop_duplicates(["d", "team"])
    TG = TG.merge(T[["d", "team", "tpts", "tmin", "poss"]], on=["d", "team"], how="left")
    TG = TG.merge(T[["d", "team", "tpts", "poss"]].rename(columns=dict(team="opp", tpts="opts", poss="oposs")), on=["d", "opp"], how="left")
    TG["ot"] = np.where(TG.tmin.notna(), (TG.tmin > 250).astype(float), np.nan)
    TG["tot_surp"] = TG.tpts + TG.opts - TG.total
    TG["margin"] = (TG.tpts - TG.opts).abs()
    TG["blow"] = np.where(TG.margin.notna(), (TG.margin >= 15).astype(float), np.nan)
    TG["pace"] = (TG.poss + TG.oposs) / 2
    K = K.merge(TG[["d", "team", "gid", "total", "absspread", "blowp", "b2b", "hightot", "tot_surp", "margin", "blow", "ot", "pace"]], on=["d", "team"], how="left")
    K["gid"] = np.where(K.gid.notna(), K.gid.astype(str), K.team.astype(str) + "_" + K.d.astype(str))
    K["pid"] = pd.to_numeric(K.pid, errors="coerce").astype(float); Pl["pid"] = Pl.pid.astype(float); A["pid"] = A.pid.astype(float)
    K = K.merge(Pl, on=["d", "pid"], how="left").merge(A[["d", "pid", "min"]].rename(columns={"min": "amin"}), on=["d", "pid"], how="left")
    V = A.dropna(subset=["min_vol"])[["d", "pid", "min_vol"]].assign(dd=lambda x: pd.to_datetime(x.d)).drop(columns="d").sort_values("dd")
    K = pd.merge_asof(K.assign(dd=pd.to_datetime(K.d)).sort_values("dd"), V, on="dd", by="pid", allow_exact_matches=False).drop(columns="dd")   # strictly earlier games
    K["min_surp"] = K.amin - K.min_l10
    K["season"] = season(K.d.values); K["per"] = period(K.d.values)
    return K.sort_values(["sel", "d", "rnk"], kind="stable").reset_index(drop=True), G

SELN = dict(PP20=("PP", 20), PP10=("PPA", 10), BETR5=("BETR", 5), UD15=("UD", 15), DEF10=("DEF", 10))
def selection(K, name):
    s, n = SELN[name]; return K[(K.sel == s) & (K.rnk < n)]

# ================================================================= slips
def make_slips(legs, k):
    """legs: list of dicts in rank order (one day, one app). disjoint slips, <=1 leg per game per slip."""
    rem = list(legs); out = []
    while len(rem) >= k:
        slip = []; games = set(); used = []
        for i, l in enumerate(rem):
            if l["gid"] in games: continue
            slip.append(l); games.add(l["gid"]); used.append(i)
            if len(slip) == k: break
        if len(slip) < k: break
        out.append(slip)
        for i in reversed(used): rem.pop(i)
    return out

_PAY = {}
def pay(app, struct, legs):
    res = tuple("void" if l["y"] != l["y"] else ("hit" if l["y"] == 1 else "miss") for l in legs)
    mu = tuple(None if l["mult"] != l["mult"] else round(float(l["mult"]), 3) for l in legs)
    key = (app, struct, res, mu, tuple(l["side"] for l in legs))
    v = _PAY.get(key)
    if v is None:
        L = [dict(line_type="standard", mult=mu[i] if mu[i] else 1.0, side="less" if l["side"] == "U" else "more", game_id=i, team="t%d" % i, player="p%d" % i) for i, l in enumerate(legs)]
        try: v = PR.slip_payout(app, struct[0], L, list(res), "central" if app == "betr" else "conservative")
        except ValueError: v = float("nan")
        _PAY[key] = v
    return v

def allowed(app, s, n):
    if app == "underdog": return (s == "flex" and n >= 3) or (s == "power" and n == 2)
    if app == "fliff": return s == "power"
    if app == "sleeper" and s == "flex": return n >= 3
    return True

def day_slips(S):
    out = {}
    cols = ["d", "app", "nk", "y", "mult", "side", "gid", "team", "p", "be", "rnk", "prop"]
    for r in S[cols].to_dict("records"):
        out.setdefault((r["d"], r["app"]), []).append(r)
    return out

def run_slips(DS, structf, mult_day=None, transform=None):
    """structf(d, app) -> (structure, size). returns per-day DataFrame stake / net / n / wins."""
    rows = {}
    for (d, app), legs in DS.items():
        w = 1.0 if mult_day is None else mult_day.get(d, 1.0)
        if w == 0: continue
        s, k = structf(d, app)
        if not allowed(app, s, k): continue
        slips = make_slips(legs, k)
        if transform: slips = [transform(d, sl) for sl in slips]
        for sl in slips:
            v = pay(app, (s, k), sl)
            if v != v: continue
            st = STAKE[app] * w
            a = rows.setdefault(d, [0., 0., 0, 0])
            a[0] += st; a[1] += st * (v - 1); a[2] += 1; a[3] += v > 1
    return pd.DataFrame([(d, *v) for d, v in sorted(rows.items())], columns=["d", "stake", "net", "n", "wins"])

def streak(flags):
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0; best = max(best, cur)
    return best
def maxdd(net):
    eq = np.concatenate([[0], np.cumsum(net)]); return float((np.maximum.accumulate(eq) - eq).max())

def metrics(D, days_all):
    """D per-day stake/net/n/wins; days_all = board days of the window (skipped days count as no bet)."""
    if not len(D): return dict(slips_d=0)
    net = D.net.values
    wk = D.assign(w=pd.to_datetime(D.d).dt.to_period("W-SUN").astype(str)).groupby("w").net.sum()
    ix = RNG.integers(0, len(D), (2000, len(D))); v = D.net.values[ix].sum(1) / D.stake.values[ix].sum(1)
    return dict(days=len(D), board_days=len(days_all), slips_d=D.n.sum() / len(days_all), staked=D.stake.sum(), profit=D.net.sum(), roi=D.net.sum() / D.stake.sum(),
                lo=np.quantile(v, .025), hi=np.quantile(v, .975), lose=int((net < 0).sum()), lose_sh=float((net < 0).mean()), streak=streak(net < 0),
                maxdd=maxdd(net), drought=streak(D.wins.values == 0), worstwk=float(wk.min()))

def paired(Dp, Db, block=1):
    """policy minus baseline over the union of days (no bet = 0). day (or week) bootstrap."""
    J = Db.set_index("d")[["net", "stake"]].join(Dp.set_index("d")[["net", "stake"]], how="outer", lsuffix="_b", rsuffix="_p").fillna(0.).sort_index()
    if block == 7:
        J = J.groupby(pd.to_datetime(J.index).to_period("W-SUN").astype(str)).sum()
    X = J[["net_p", "stake_p", "net_b", "stake_b"]].values
    ix = RNG.integers(0, len(X), (2000, len(X))); s = X[ix].sum(1)
    dprof = s[:, 0] - s[:, 2]; droi = s[:, 0] / np.maximum(s[:, 1], 1e-9) - s[:, 2] / np.maximum(s[:, 3], 1e-9)
    tot = X.sum(0)
    return dict(dprofit=tot[0] - tot[2], dprofit_lo=np.quantile(dprof, .025), dprofit_hi=np.quantile(dprof, .975),
                droi=tot[0] / max(tot[1], 1e-9) - tot[2] / max(tot[3], 1e-9), droi_lo=np.quantile(droi, .025), droi_hi=np.quantile(droi, .975))

def day_flat(S):
    g = S[S.y.notna()].copy(); g["r"] = g.y / g.be - 1
    D = g.groupby("d").agg(n=("y", "size"), hits=("y", "sum"), net=("r", "sum"), eb=("be", "mean")).reset_index()
    D["roi"] = D.net / D.n; D["season"] = season(D.d.values); D["per"] = period(D.d.values)
    return D

# ================================================================= anatomy
def anat_stats(y, ret, starts, n):
    net = np.add.reduceat(ret, starts); h = np.add.reduceat(y, starts); roi = net / n
    p = y.mean(); od = float(((h - n * p) ** 2).sum() / (n * p * (1 - p)).sum())
    k = max(1, len(n) // 10); worst = np.sort(net)[:k]; loss = -net[net < 0].sum()
    x = roi - roi.mean(); ac1 = float((x[1:] * x[:-1]).sum() / (x * x).sum())
    s = net > 0; n1 = s.sum(); n2 = len(s) - n1; runs = 1 + int((s[1:] != s[:-1]).sum())
    mu = 2 * n1 * n2 / len(s) + 1; var = (mu - 1) * (mu - 2) / (len(s) - 1)
    z = (runs - mu) / math.sqrt(var) if var > 0 else 0.
    return dict(overdisp=od, lose_sh=float((net < 0).mean()), worst10_loss_share=float(-worst.sum() / loss) if loss > 0 else np.nan, profit=float(net.sum()),
                worst10_sum=float(worst.sum()), ac1=ac1, runs_z=float(z), streak=streak(net < 0), maxdd=maxdd(net))

def anatomy(K, name, label, mask):
    S = selection(K, name); S = S[mask(S) & S.y.notna()].sort_values(["d", "rnk"], kind="stable")
    if S.d.nunique() < 20: return
    y = S.y.values.astype(float); be = S.be.values.astype(float); ret = y / be - 1
    n = S.groupby("d", sort=True).size().values; starts = np.r_[0, np.cumsum(n)[:-1]]
    obs = anat_stats(y, ret, starts, n)
    sim = []
    seas = pd.factorize(S.season)[0].astype(float); base_order = np.argsort(seas, kind="stable")
    for _ in range(1000):
        o = np.argsort(seas + RNG.random(len(y)) * .999, kind="stable")    # permute outcomes across days within season
        yy = np.empty(len(y)); yy[base_order] = y[o]
        sim.append(anat_stats(yy, yy / be - 1, starts, n))
    sim = pd.DataFrame(sim)
    roi = np.add.reduceat(ret, starts) / n
    emit("dist", sel=name, win=label, days=len(n), legs=len(y), hit=y.mean(), roi=ret.mean(), q10=np.quantile(roi, .1), q25=np.quantile(roi, .25),
         med=np.median(roi), q75=np.quantile(roi, .75), q90=np.quantile(roi, .9), lose_sh=obs["lose_sh"],
         worst10_loss_share=obs["worst10_loss_share"], worst10_sum=obs["worst10_sum"], profit_units=obs["profit"])
    for k in ("overdisp", "worst10_loss_share", "lose_sh", "streak", "maxdd", "ac1", "runs_z"):
        v = sim[k].values
        emit("null", sel=name, win=label, stat=k, obs=obs[k], null_mean=v.mean(), null_p05=np.quantile(v, .05), null_p95=np.quantile(v, .95),
             p_hi=(np.sum(v >= obs[k]) + 1) / 1001)
    net = np.add.reduceat(ret, starts); lost = net < 0
    hr = np.add.reduceat(y, starts) / n
    t7 = pd.Series(hr).rolling(7, min_periods=4).mean().shift(1).values
    emit("memory", sel=name, win=label, p_lose_after_loss=lost[1:][lost[:-1]].mean() if lost[:-1].any() else np.nan,
         p_lose_after_win=lost[1:][~lost[:-1]].mean() if (~lost[:-1]).any() else np.nan,
         p_lose_after_2losses=lost[2:][lost[1:-1] & lost[:-2]].mean() if (lost[1:-1] & lost[:-2]).any() else np.nan,
         corr_trail7=np.corrcoef(t7[np.isfinite(t7)], hr[np.isfinite(t7)])[0, 1])

def cross(K, names, label, mask):
    D = {}
    for nm in names:
        S = selection(K, nm); D[nm] = S[mask(S) & S.y.notna()]
    def corr(x, y):
        J2 = day_flat(x).set_index("d")[["roi"]].join(day_flat(y).set_index("d")[["roi"]], how="inner", lsuffix="_a", rsuffix="_b")
        return np.corrcoef(J2.roi_a, J2.roi_b)[0, 1] if len(J2) > 20 else np.nan
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, B = D[a], D[b]
            J = day_flat(A).set_index("d")[["roi"]].join(day_flat(B).set_index("d")[["roi"]], how="inner", lsuffix="_a", rsuffix="_b")
            if len(J) < 20: continue
            ka = set(zip(A.d, A.nk, A["prop"])); kb = set(zip(B.d, B.nk, B["prop"])); both = ka & kb
            A2 = A[[k not in both for k in zip(A.d, A.nk, A["prop"])]]; B2 = B[[k not in both for k in zip(B.d, B.nk, B["prop"])]]
            pl = set(zip(A.d, A.nk)) & set(zip(B.d, B.nk))
            A3 = A[[k not in pl for k in zip(A.d, A.nk)]]; B3 = B[[k not in pl for k in zip(B.d, B.nk)]]
            emit("cross", win=label, a=a, b=b, days=len(J), corr=np.corrcoef(J.roi_a, J.roi_b)[0, 1], share_a_in_b=len(both) / max(len(ka), 1),
                 corr_no_shared_bet=corr(A2, B2), corr_no_shared_player=corr(A3, B3), both_lose=float(((J.roi_a < 0) & (J.roi_b < 0)).mean()),
                 both_lose_if_indep=float((J.roi_a < 0).mean() * (J.roi_b < 0).mean()))

def after_fact(K, name, label, mask):
    S = selection(K, name); S = S[mask(S) & S.y.notna()]
    if not len(S): return
    def buckets(sec, dim, key, minn):
        for k, g in S.groupby(key):
            if k == "nan" or len(g) < minn: continue
            emit(sec, sel=name, win=label, dim=dim, bucket=k, n=len(g), share=len(g) / len(S), hit=g.y.mean(), roi=(g.y / g.be - 1).mean())
    for dim, (v, b) in dict(total_surprise=(S.tot_surp, [-999, -20, -8, 8, 20, 999]), margin=(S.margin, [-1, 5, 10, 17, 25, 999]),
                            minutes_surprise=(S.min_surp, [-99, -8, -3, 3, 8, 99]), pace=(S.pace, [0, 96, 100, 104, 108, 999])).items():
        buckets("after_leg", dim, pd.cut(v, b).astype(str), 50)
    buckets("after_leg", "overtime", S.ot.astype(str), 20)
    for dim, (v, b) in dict(total=(S.total, [0, 218, 226, 232, 238, 999]), absspread=(S.absspread, [-1, 3, 6, 9.5, 13, 99])).items():
        buckets("pre_leg", dim, pd.cut(v, b).astype(str), 50)
    for dim, key in (("b2b", S.b2b), ("questionable", S.inj_status_w.fillna("none")), ("starter", pd.cut(S.starter_share_l10, [-1, .2, .8, 2])),
                     ("min_vol", pd.cut(S.min_vol, [-1, 4, 6, 8, 99]))):
        buckets("pre_leg", dim, key.astype(str), 80)
    D = S.assign(res=S.y - S.y.mean()).groupby("d").agg(res=("res", "mean"), tot_surp=("tot_surp", "mean"), ot=("ot", "mean"), blow=("blow", "mean"),
                                                         min_surp=("min_surp", "mean"), pace=("pace", "mean"), total=("total", "mean"), absspread=("absspread", "mean"))
    bad = D.res <= D.res.quantile(.1); good = D.res >= D.res.quantile(.5)
    for f in ("tot_surp", "ot", "blow", "min_surp", "pace"):
        x = D[f].astype(float); k = x.notna()
        emit("after_day", sel=name, win=label, factor=f, corr=np.corrcoef(x[k], D.res[k])[0, 1], worst10=x[bad].mean(), rest_top_half=x[good].mean(), all=x.mean())
    # can the realised event be foreseen? leg level correlation of the pre-tip expectation with what happened
    for pre, real in (("total", "tot_surp"), ("blowp", "blow"), ("absspread", "margin"), ("absspread", "ot"), ("total", "ot"), ("min_vol", "min_surp")):
        x = S[[pre, real]].astype(float).dropna()
        if len(x) > 100: emit("foresee", sel=name, win=label, pre=pre, real=real, r=np.corrcoef(x[pre], x[real])[0, 1], n=len(x))

# ================================================================= pre-tip features
def slate_features(G):
    g = G.copy()
    g["close"] = (g.absspread <= 4).astype(float).where(g.absspread.notna()); g["blowl"] = (g.absspread >= 10).astype(float).where(g.absspread.notna())
    g["outrot"] = g.home_out_rot_n_w.fillna(0) + g.away_out_rot_n_w.fillna(0)
    g["qn"] = g.home_q_n_w.fillna(0) + g.away_q_n_w.fillna(0)
    g["vac"] = g.home_vac_min_new_w.fillna(0) + g.away_vac_min_new_w.fillna(0)
    g["b2bt"] = (g.home_b2b.astype(str).isin(["t", "True", "true"]).astype(float) + g.away_b2b.astype(str).isin(["t", "True", "true"]).astype(float)) / 2
    g["smove"] = g.spread_move.abs()
    g["po"] = g.is_playoffs.astype(str).isin(["t", "True", "true"]).astype(float)
    return g.groupby("d").agg(sl_games=("game_id", "size"), sl_total=("total", "mean"), sl_totmax=("total", "max"), sl_hightot=("hightot", "mean"),
        sl_spread=("absspread", "mean"), sl_close=("close", "mean"), sl_blow=("blowl", "mean"), sl_blowp=("blowout_p15", "mean"),
        sl_smove=("smove", "mean"), sl_tmove=("total_move", "mean"), sl_b2b=("b2bt", "mean"), sl_outrot=("outrot", "mean"), sl_q=("qn", "mean"), sl_vac=("vac", "mean"),
        playoffs=("po", "max"), sl_pace=("env_pace_ratio", "mean"))

def day_features(K, name, SF):
    s, n = SELN[name]; pool = K[K.sel == s]; S = pool[pool.rnk < n].copy()
    S["edge"] = S.p - S.be; S["lowplay"] = S.inj_status_w.isin(["Questionable", "Doubtful", "GTD"]).astype(float)
    S["priced"] = S.mkt.notna().astype(float); S["half"] = ((S.line % 1) != 0).astype(float)
    S["roleup"] = S.role_up.astype(str).isin(["t", "True", "true"]).astype(float); S["b2bp"] = S.b2b_played.astype(str).isin(["t", "True", "true"]).astype(float)
    g = S.groupby("d")
    D = g.agg(n=("nk", "size"), p_mean=("p", "mean"), p_min=("p", "min"), edge=("edge", "mean"), line=("line", "mean"), pk_total=("total", "mean"),
        pk_spread=("absspread", "mean"), pk_blowp=("blowp", "mean"), pk_hightot=("hightot", "mean"), pk_b2b=("b2bp", "mean"), pk_minstd=("min_vol", "mean"),
        pk_starter=("starter_share_l10", "mean"), pk_roleup=("roleup", "mean"), pk_q=("lowplay", "mean"), pk_vac=("tm_vac_min_new_w", "mean"),
        pk_priced=("priced", "mean"), pk_mkt=("mkt", "mean"), pk_half=("half", "mean"), pk_mtt=("mtt", "median"))
    D["game_share"] = S.groupby(["d", "gid"]).size().groupby("d").max() / D.n
    D["team_share"] = S.groupby(["d", "team"]).size().groupby("d").max() / D.n
    D["games_per_leg"] = g.gid.nunique() / D.n
    q = pool[pool.p >= pool.be + .03].groupby("d").size(); D["n_qual"] = q.reindex(D.index).fillna(0)
    D = D.join(SF)
    dd = pd.Series(pd.to_datetime(D.index), index=D.index)
    D["weekend"] = (dd.dt.dayofweek >= 5).astype(float); D["dow_mon"] = (dd.dt.dayofweek == 0).astype(float)
    ss = pd.Series(season(D.index.values.astype(str)), index=D.index)
    D["day_in"] = (dd - dd.groupby(ss).transform("min")).dt.days
    f = day_flat(S).set_index("d")                       # state features use only earlier days (shift)
    roi = f.roi.reindex(D.index); hr = (f.hits / f.n - f.eb).reindex(D.index)
    D["prev_res"] = hr.shift(1); D["trail7"] = hr.rolling(7, min_periods=3).mean().shift(1); D["prev_loss"] = (roi.shift(1) < 0).astype(float)
    eq = f.net.reindex(D.index).fillna(0).cumsum(); D["ddstate"] = (eq.cummax() - eq).shift(1)
    D["y_res"] = hr; D["y_w"] = f.n.reindex(D.index)
    D["sel"] = name; D["season"] = ss.values; D["per"] = period(D.index.values.astype(str)); D.index.name = "d"
    return D.reset_index()

FEATS = ["sl_games", "sl_total", "sl_totmax", "sl_hightot", "sl_spread", "sl_close", "sl_blow", "sl_blowp", "sl_smove", "sl_tmove", "sl_b2b", "sl_outrot", "sl_q", "sl_vac",
    "playoffs", "sl_pace", "n", "p_mean", "p_min", "edge", "line", "pk_total", "pk_spread", "pk_blowp", "pk_hightot", "pk_b2b", "pk_minstd", "pk_starter", "pk_roleup",
    "pk_q", "pk_vac", "pk_priced", "pk_mkt", "pk_half", "pk_mtt", "game_share", "team_share", "games_per_leg", "n_qual", "weekend", "dow_mon", "day_in",
    "prev_res", "trail7", "prev_loss", "ddstate"]

def standardise(DF, train):
    """z-score within selection using train rows; missing -> 0."""
    Z = DF.copy()
    for f in FEATS: Z[f] = 0.0
    for s, ix in DF.groupby("sel").indices.items():
        g = DF.iloc[ix]; tr = g[train.iloc[ix].values]
        for f in FEATS:
            m = tr[f].astype(float).mean(); sd = tr[f].astype(float).std()
            v = (g[f].astype(float) - m) / sd if sd and sd > 1e-9 else g[f].astype(float) * 0
            Z.loc[g.index, f] = v.fillna(0).clip(-4, 4).values
    return Z

def wcorr(x, y, w):
    if len(x) < 5: return np.nan
    mx = np.average(x, weights=w); my = np.average(y, weights=w)
    cov = np.average((x - mx) * (y - my), weights=w)
    vx = np.average((x - mx) ** 2, weights=w); vy = np.average((y - my) ** 2, weights=w)
    return float(cov / math.sqrt(vx * vy)) if vx > 0 and vy > 0 else 0.

def predictors(Z):
    Z = Z[Z.y_res.notna()].copy()
    Z["res"] = Z.y_res - Z.groupby(["sel", "season"]).y_res.transform("mean")
    dv = Z[Z.per == "dev"]
    dates = sorted(dv.d.unique()); didx = {d: i for i, d in enumerate(dates)}
    di = dv.d.map(didx).values; sea = season(np.array(dates).astype(str))
    w = dv.y_w.values.astype(float); res = dv.res.values
    wide = dv.pivot_table(index="d", columns="sel", values="res").reindex(dates)
    wm = wide.values; sc = {s: i for i, s in enumerate(wide.columns)}; col = dv.sel.map(sc).values
    perms = []                                   # move whole dates (all selections together) within a season
    for _ in range(600):
        o = np.arange(len(dates))
        for s in np.unique(sea):
            ix = np.flatnonzero(sea == s); o[ix] = RNG.permutation(ix)
        v = wm[o[di], col]; perms.append(np.where(np.isfinite(v), v, 0.))
    perms = np.array(perms)
    pv = np.average((perms - np.average(perms, axis=1, weights=w)[:, None]) ** 2, axis=1, weights=w)
    rows = []
    for f in FEATS:
        x = dv[f].values.astype(float)
        r = wcorr(x, res, w)
        xc = x - np.average(x, weights=w); vx = np.average(xc ** 2, weights=w)
        if vx <= 0: continue
        rn = (perms * (w * xc)).sum(1) / w.sum() / np.sqrt(vx * pv)
        rr = dict(f=f, r_dev=r, p=(np.sum(np.abs(rn) >= abs(r)) + 1) / (len(rn) + 1))
        for lab, m in (("r_2425", dv.season == "2024-25"), ("r_2526", dv.season == "2025-26")):
            rr[lab] = wcorr(dv[f][m].values.astype(float), dv.res[m].values, dv.y_w[m].values.astype(float))
        v = Z[Z.per == "val"]; rr["r_val"] = wcorr(v[f].values.astype(float), v.res.values, v.y_w.values.astype(float))
        rows.append(rr)
    R = pd.DataFrame(rows).sort_values("p")
    R["q"] = np.minimum.accumulate((R.p.values * len(R) / np.arange(1, len(R) + 1))[::-1])[::-1].clip(max=1)
    for r in R.to_dict("records"): emit("feature", **r)

def ridge(X, y, w, lam):
    A = X.T @ (X * w[:, None]) + lam * np.eye(X.shape[1]); A[0, 0] -= lam
    return np.linalg.solve(A, X.T @ (w * y))

def fit_score(Z):
    Z = Z.copy()
    Z["res"] = Z.y_res - Z.groupby(["sel", "season"]).y_res.transform("mean")
    tr = (Z.per == "dev") & Z.y_res.notna()
    X = np.column_stack([np.ones(len(Z))] + [Z[f].values.astype(float) for f in FEATS])
    mon = Z.d.astype(str).str[:7].values
    y = np.nan_to_num(Z.res.values.astype(float)); w = np.nan_to_num(Z.y_w.values.astype(float))
    best = None
    for lam in (30., 100., 300., 1000., 3000., 10000., 30000.):
        oos = np.full(len(Z), np.nan)
        for m in np.unique(mon[tr.values]):
            a = tr.values & (mon != m); t = tr.values & (mon == m)
            oos[t] = X[t] @ ridge(X[a], y[a], w[a], lam)
        k = tr.values
        mse = np.average((y[k] - oos[k]) ** 2, weights=w[k])
        emit("ridge", lam=lam, lomo_r=wcorr(oos[k], y[k], w[k]), mse=mse * 1000, mse_zero=np.average(y[k] ** 2, weights=w[k]) * 1000)
        if best is None or mse < best[0]: best = (mse, lam, oos.copy())
    lam = best[1]; b = ridge(X[tr.values], y[tr.values], w[tr.values], lam)
    pred = X @ b; pred[tr.values] = best[2][tr.values]     # dev = leave-one-month-out, later = dev fit
    Z["score"] = pred
    emit("ridge_chosen", lam=lam, top=" ".join(f"{FEATS[i]}:{b[i+1]:+.4f}" for i in np.argsort(-np.abs(b[1:]))[:10]))
    return Z

def score_skill(K, Z, label, dmask):
    for name in SELN:
        z = Z[(Z.sel == name) & dmask(Z) & Z.y_res.notna()]
        ref = Z[(Z.sel == name) & (Z.per == "dev")].score
        if len(z) < 20: continue
        lo = ref.quantile(.2); hi = ref.quantile(.8)
        S = selection(K, name); S = S[S.y.notna()]
        for lab, days in (("bottom20", z.d[z.score <= lo]), ("middle", z.d[(z.score > lo) & (z.score < hi)]), ("top20", z.d[z.score >= hi])):
            g = S[S.d.isin(set(days))]
            if not len(g): continue
            f = day_flat(g)
            ix = RNG.integers(0, len(f), (2000, len(f))); v = f.net.values[ix].sum(1) / f.n.values[ix].sum(1)
            emit("skill", sel=name, win=label, bucket=lab, days=len(f), legs=len(g), hit=g.y.mean(), roi=(g.y / g.be - 1).mean(),
                 lo=np.quantile(v, .025), hi=np.quantile(v, .975), lose_sh=(f.net < 0).mean())
        emit("skill_r", sel=name, win=label, r=wcorr(z.score.values, z.y_res.values - z.y_res.mean(), z.y_w.values.astype(float)), days=len(z))

# ================================================================= policies
BASE_STRUCT = dict(prizepicks=("flex", 4), underdog=("flex", 4), betr=("flex", 3), sleeper=("power", 2), fliff=("power", 2))
SELSTRUCT = dict(PP20=BASE_STRUCT, PP10=BASE_STRUCT, BETR5=BASE_STRUCT, UD15=BASE_STRUCT,
                 DEF10={a: ("power", 2) for a in BASE_STRUCT})

def flat_frame(S, mult=None):
    """flat per-leg bets as a per-day stake/net frame (stake = app stake)."""
    g = S[S.y.notna()]
    w = g.app.map(STAKE).values * (1 if mult is None else g.d.map(mult).fillna(1.).values)
    t = pd.DataFrame(dict(d=g.d.values, stake=w, net=w * (g.y.values / g.be.values - 1), n=1, wins=g.y.values))
    t = t[t.stake > 0]
    return t.groupby("d").sum().reset_index()

def capped(K, name, percap_game=None, percap_team=None):
    s, n = SELN[name]; P = K[K.sel == s].sort_values(["d", "rnk"], kind="stable")
    if percap_game: P = P[P.groupby(["d", "gid"]).cumcount() < percap_game]
    if percap_team: P = P[P.groupby(["d", "team"]).cumcount() < percap_team]
    return P[P.groupby("d").cumcount() < n]

def threshold(K, name, tau):
    s, n = SELN[name]; P = K[K.sel == s]
    return P[(P.p >= P.be + tau)]

def stop_days(days, base, k):
    """skip the next board day after k consecutive losing played days; the counter resets after the skipped day."""
    skip = set(); run = 0; cool = False; nm = dict(zip(base.d, base.net))
    for d in days:
        if cool: skip.add(d); cool = False; run = 0; continue
        v = nm.get(d)
        if v is None: continue
        run = run + 1 if v < 0 else 0
        if run >= k: cool = True
    return skip

def week_budget(days, base, lim):
    """stop for the rest of the calendar week once the week's loss reaches lim x the average daily stake of earlier days."""
    skip = set(); cum = 0.; wk = None; st = []; nm = dict(zip(base.d, zip(base.net, base.stake)))
    for d in days:
        w = str(pd.Timestamp(d).to_period("W-SUN"))
        if w != wk: wk = w; cum = 0.
        unit = np.mean(st) if st else None
        if unit and cum <= -lim * unit: skip.add(d); continue
        if d in nm: cum += nm[d][0]; st.append(nm[d][1])
    return skip

def policy_frames(K, Z, name, pid):
    """(flat per-day frame, slip per-day frame, board days) for one policy on one selection."""
    S = selection(K, name); days = sorted(S.d.unique()); ST = SELSTRUCT[name]
    structf = lambda d, app: ST[app]
    zz = Z[Z.sel == name].set_index("d")
    z = zz.score.to_dict()
    ref = Z[(Z.sel == name) & (Z.per == "dev")].score
    mult = None; tr = None
    if pid == "base": pass
    elif pid in ("skip20", "skip40"):
        t = ref.quantile(.2 if pid == "skip20" else .4); mult = {d: 0. for d in days if z.get(d, 0) <= t}
    elif pid == "scale":
        a, b = ref.quantile(1 / 3), ref.quantile(2 / 3); mult = {d: (.5 if z.get(d, 0) <= a else (1.5 if z.get(d, 0) >= b else 1.)) for d in days}
    elif pid.startswith("tau"):
        S = threshold(K, name, int(pid[3:]) / 100)
    elif pid == "switch":
        a, b = ref.quantile(1 / 3), ref.quantile(2 / 3)
        def structf(d, app):
            s, k = ST[app]
            if name == "DEF10": return s, k
            v = z.get(d, 0)
            return ("flex", 5 if app != "betr" else 3) if v <= a else (("power", 2) if v >= b else (s, k))
    elif pid == "capg2": S = capped(K, name, percap_game=2)
    elif pid == "capt1": S = capped(K, name, percap_team=1)
    elif pid == "hedge":
        os_ = dict(PP20="PPO", PP10="PPO", BETR5="BETRO").get(name)
        if os_ is None: return None
        O = day_slips(K[K.sel == os_]); used = {}
        def tr(d, sl):
            app = sl[0]["app"]; games = {l["gid"] for l in sl[:-1]}; names = {l["nk"] for l in sl[:-1]}
            for o in O.get((d, app), []):
                if o["gid"] not in games and o["nk"] not in names and o["nk"] not in used.setdefault(d, set()):
                    used[d].add(o["nk"]); return sl[:-1] + [o]
            return sl
    elif pid in ("stop1", "stop2", "stop3"):
        base = run_slips(day_slips(S), structf)
        mult = {d: 0. for d in stop_days(days, base, int(pid[4]))}
    elif pid == "weekbud":
        base = run_slips(day_slips(S), structf)
        mult = {d: 0. for d in week_budget(days, base, 2.0)}
    elif pid == "noHiTot":
        v = zz.raw_sl_hightot.to_dict(); mult = {d: 0. for d in days if v.get(d, 0) >= .6}
    elif pid == "noSmall":
        v = zz.raw_sl_games.to_dict(); mult = {d: 0. for d in days if v.get(d, 99) <= 3}
    elif pid.startswith("str_"):
        s, k = pid[4:-1], int(pid[-1]); structf = lambda d, app: (s, k)
    slips = run_slips(day_slips(S), structf, mult_day=mult, transform=tr)
    flat = None if pid == "hedge" else flat_frame(S, mult)
    return flat, slips, days

POL = ["base", "skip20", "skip40", "scale", "tau02", "tau05", "tau08", "switch", "capg2", "capt1", "hedge", "stop1", "stop2", "stop3", "weekbud", "noHiTot", "noSmall"]

def window(df, lo, hi): return df[(df.d >= lo) & (df.d <= hi)]
WINS = dict(dev=("2024-07-01", DEV_END), val=("2026-02-01", VAL_END), s2425=("2024-07-01", "2025-06-30"), s2526=("2025-07-01", VAL_END), dv=("2024-07-01", VAL_END), fin=("2026-07-01", "2026-12-31"))
KEYS = ("days", "slips_d", "profit", "roi", "lo", "hi", "lose", "streak", "maxdd", "drought", "worstwk", "dprofit", "dprofit_lo", "dprofit_hi", "droi", "droi_lo", "droi_hi")

def run_policies(K, Z, pols, wins):
    for name in SELN:
        base = policy_frames(K, Z, name, "base")
        for pid in pols:
            fr = base if pid == "base" else policy_frames(K, Z, name, pid)
            if fr is None: continue
            flat, slips, _ = fr
            for w in wins:
                lo, hi = WINS[w]
                days = [d for d in base[2] if lo <= d <= hi]
                if len(days) < 20: continue
                for kind, D, Db in (("flat", flat, base[0]), ("slip", slips, base[1])):
                    if D is None: continue
                    a, b = window(D, lo, hi), window(Db, lo, hi)
                    m = metrics(a, days)
                    if pid != "base" and len(a) and len(b): m.update(paired(a, b, 7 if pid.startswith(("stop", "week")) else 1))
                    emit("pol", show=False, sel=name, pid=pid, win=w, kind=kind, **m)
                    print("P|%s|%s|%s|%s|" % (name, pid, w, kind) + "|".join(str(cl(m.get(k))) for k in KEYS), flush=True)

def structures(K, wins):
    for name in SELN:
        S = selection(K, name); DS = day_slips(S); days0 = sorted(S.d.unique())
        for s in ("power", "flex"):
            for k in (2, 3, 4, 5, 6):
                D = run_slips(DS, lambda d, app: (s, k))
                for w in wins:
                    lo, hi = WINS[w]; days = [d for d in days0 if lo <= d <= hi]
                    a = window(D, lo, hi)
                    if len(days) < 20 or not len(a): continue
                    m = metrics(a, days); emit("struct", show=False, sel=name, s=f"{s}{k}", win=w, **m)
                    print("S|%s|%s%d|%s|" % (name, s, k, w) + "|".join(str(cl(m.get(x))) for x in ("days", "slips_d", "profit", "roi", "lo", "hi", "lose", "lose_sh", "streak", "maxdd", "drought", "worstwk")), flush=True)

def merge_frames(frames):
    frames = [f for f in frames if f is not None and len(f)]
    return pd.concat(frames).groupby("d")[["stake", "net", "n", "wins"]].sum().reset_index()

def portfolio(K, Z, wins):
    names = ["PP20", "BETR5", "UD15", "DEF10"]; three = ["PP20", "BETR5", "UD15"]
    fr = {n: policy_frames(K, Z, n, "base") for n in names}
    allS = pd.concat([selection(K, n).assign(src=n) for n in names])
    for w in wins:
        lo, hi = WINS[w]; A = window(allS, lo, hi)
        if not len(A): continue
        days = sorted(A.d.unique())
        g = A.groupby("d")
        per = pd.DataFrame(dict(legs=g.size(), bets=A.drop_duplicates(["d", "nk", "prop", "line", "side"]).groupby("d").size(),
                                players=g.nk.nunique(), games=g.gid.nunique()))
        # effective independent bets: same bet corr 1, same player other bet .42, else 0 (X2_SLIPSIM)
        neff = []
        for d, t in g:
            nk = t.nk.to_numpy(dtype=object); key = (t.nk.astype(str) + "|" + t["prop"].astype(str) + "|" + t.line.astype(str) + t.side.astype(str)).to_numpy(dtype=object); n = len(t)
            C = np.where(key[:, None] == key[None, :], 1., np.where(nk[:, None] == nk[None, :], .42, 0.))
            neff.append(n * n / C.sum())
        emit("expo", win=w, days=len(days), legs_d=per.legs.mean(), distinct_bets_d=per.bets.mean(), players_d=per.players.mean(), games_d=per.games.mean(), n_eff_d=float(np.mean(neff)),
             max_legs_one_player=A.groupby(["d", "nk"]).size().groupby("d").max().mean(), top_game_share=float((A.groupby(["d", "gid"]).size().groupby("d").max() / per.legs).mean()))
        for kind, i in (("flat", 0), ("slip", 1)):
            parts = [window(fr[n][i], lo, hi) for n in names]
            emit("port", win=w, kind=kind, set="all4", **metrics(merge_frames(parts), days))
            for n, p in zip(names, parts):
                if len(p): emit("port", win=w, kind=kind, set=n, **metrics(p, days))
        # best single app that day (highest mean predicted edge) vs spread over the three; total daily stake matched
        ed = {n: (selection(K, n).p - selection(K, n).be).groupby(selection(K, n).d).mean() for n in three}
        E = pd.DataFrame(ed).reindex(days)
        for kind, i in (("flat", 0), ("slip", 1)):
            spread = merge_frames([window(fr[n][i], lo, hi) for n in three])
            stake_d = spread.set_index("d").stake.to_dict()
            rows = []
            for d in days:
                if E.loc[d].isna().all() or d not in stake_d: continue
                b = E.loc[d].idxmax(); f = fr[b][i]; r = f[f.d == d]
                if not len(r): continue
                k = stake_d[d] / r.stake.iloc[0]
                rows.append((d, r.stake.iloc[0] * k, r.net.iloc[0] * k, r.n.iloc[0], r.wins.iloc[0]))
            one = pd.DataFrame(rows, columns=["d", "stake", "net", "n", "wins"])
            if len(one):
                emit("port", win=w, kind=kind, set="spread3", **metrics(spread, days))
                emit("port", win=w, kind=kind, set="bestapp", **metrics(one, days), **paired(one, spread))

def montecarlo():
    """independent legs, disjoint slips, 165 playing days a season. unit = one slip stake."""
    rng = np.random.default_rng(7)
    for p in (.55, .56, .58, .60):
        for s, k in (("power", 2), ("power", 3), ("power", 4), ("power", 5), ("power", 6), ("flex", 2), ("flex", 3), ("flex", 4), ("flex", 5), ("flex", 6)):
            tab = PR.payout_table("prizepicks", s, k)
            v = np.array([tab.get(h, 0.) for h in range(k + 1)]) - 1
            for m in (1, 3, 6, 12, 25):
                h = rng.binomial(k, p, (2000, 165, m)); day = v[h].sum(2)
                eq = np.concatenate([np.zeros((2000, 1)), day.cumsum(1)], 1); dd = (np.maximum.accumulate(eq, 1) - eq).max(1)
                lose = day < 0; run = np.zeros(2000); best = np.zeros(2000)
                for t in range(165): run = (run + 1) * lose[:, t]; best = np.maximum(best, run)
                emit("mc", show=False, p=p, s=f"{s}{k}", slips_d=m, legs_d=m * k, ev=day.mean() / m, lose_day=lose.mean(), season_loss=(day.sum(1) < 0).mean(),
                     dd_med=float(np.median(dd)), dd_p95=float(np.quantile(dd, .95)), dd_per_stake_day=float(np.median(dd) / m), streak_med=float(np.median(best)))
                print("M|%.2f|%s%d|%d|%.3f|%.3f|%.3f|%.1f|%.2f|%.0f" % (p, s, k, m, day.mean() / m, lose.mean(), (day.sum(1) < 0).mean(), np.median(dd), np.median(dd) / m, np.median(best)), flush=True)
    for p in (.56, .58):   # the same 12 legs: 3 disjoint 4-pick slips vs 12 overlapping slips (each leg in 4)
        tab = PR.payout_table("prizepicks", "flex", 4); v = np.array([tab.get(h, 0.) for h in range(5)]) - 1
        x = (rng.random((2000, 165, 12)) < p)
        dis = [list(range(i, i + 4)) for i in (0, 4, 8)]
        ov = [[(i + j * 3) % 12 for j in range(4)] for i in range(3)] + [[(i + j * 5) % 12 for j in range(4)] for i in range(9)]
        for lab, sl in (("disjoint3", dis), ("overlap12", ov)):
            day = sum(v[x[:, :, s].sum(2)] for s in sl) / len(sl)       # per unit of total daily stake
            emit("mc_overlap", p=p, set=lab, ev=day.mean(), sd_day=day.std(), lose_day=(day < 0).mean(), season_loss=(day.sum(1) < 0).mean())

def save():
    c = F.conn()
    with c.cursor() as cur:
        cur.execute(f"CREATE TABLE IF NOT EXISTS {OT} (stage text, section text, row_no int, data jsonb)")
        cur.execute(f"DELETE FROM {OT} WHERE stage=%s", (STEP,))
        with cur.copy(f"COPY {OT} FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)
        cur.execute(f"SELECT pg_total_relation_size('{OT}')/1048576"); log("out table MB", cur.fetchone()[0])

# pre-registered policies for the single 2026-27 run (filled after STEP=dev, committed before STEP=final)
PREREG = ["skip20", "scale", "tau02", "switch", "capg2", "capt1", "hedge", "stop1", "stop2", "noHiTot"]

def main():
    signal.alarm(int(os.environ.get("MAX_MIN", "25")) * 60)
    if STEP == "build":
        build_legs(); log("build done"); return
    K, G, Pl, A, T = load()
    K, G = prep(K, G, Pl, A, T)
    SF = slate_features(G)
    DF = pd.concat([day_features(K, n, SF) for n in SELN], ignore_index=True)
    Z = standardise(DF, DF.per == "dev")
    for f in ("sl_hightot", "sl_games"): Z["raw_" + f] = DF[f].values
    log("day table", len(DF))
    for n in SELN:
        S = selection(K, n)
        for s, g in S[S.y.notna()].groupby("season"):
            emit("legs", sel=n, season=s, days=g.d.nunique(), legs=len(g), hit=g.y.mean(), be=g.be.mean(), roi=(g.y / g.be - 1).mean(), pred=g.p.mean(),
                 no_game_match=float(g.total.isna().mean()))
    Z = fit_score(Z)
    if STEP == "dev":
        for n in SELN:
            anatomy(K, n, "dv", lambda S: S.d <= VAL_END)
            for s in ("2024-25", "2025-26"): anatomy(K, n, s, lambda S: S.season == s)
            after_fact(K, n, "dv", lambda S: S.d <= VAL_END)
        cross(K, ["PP20", "PP10", "BETR5", "UD15", "DEF10"], "dv", lambda S: S.d <= VAL_END)
        log("anatomy done")
        predictors(Z); log("predictors done")
        score_skill(K, Z, "dev", lambda z: z.per == "dev"); score_skill(K, Z, "val", lambda z: z.per == "val")
        structures(K, ["dev", "val", "s2425", "s2526"]); log("structures done")
        run_policies(K, Z, POL, ["dev", "val", "dv"]); log("policies done")
        portfolio(K, Z, ["dev", "val", "dv"]); montecarlo()
    else:
        assert PREREG, "policies must be committed before the final run"
        for n in SELN:
            anatomy(K, n, "fin", lambda S: S.season == "2026-27")
            after_fact(K, n, "fin", lambda S: S.season == "2026-27")
        cross(K, ["PP20", "PP10", "BETR5", "UD15", "DEF10"], "fin", lambda S: S.season == "2026-27")
        score_skill(K, Z, "fin", lambda z: z.season == "2026-27")
        run_policies(K, Z, ["base"] + PREREG, ["fin"])
        structures(K, ["fin"]); portfolio(K, Z, ["fin"])
    save(); log("done", len(OUT))

if __name__ == "__main__":
    main()
