#!/usr/bin/env python3
"""X2 VERIFY R2: independent attempt to break X2_UNDER_R1, X2_SLIPSIM_R1 and X2_BETR_UNDER_R1.
Own loader, features, rules, grading, composer. Imports only research_x2_pricing (certified payouts) and nba_names.
Reads only; writes only nba_research.x2_verify2_out. env PART=A|BC"""
import io, os, sys, json, time
import numpy as np, pandas as pd, psycopg
from scipy.special import betainc, gammainc
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_pricing as PR
import nba_names as NN

PART = os.environ.get("PART", "A")
T0 = time.time(); OUT = []; RNG = np.random.default_rng(7052)
C = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); C.execute("SET statement_timeout='600s'")
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def q(sql):
    b = io.BytesIO()
    with C.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(x)
    b.seek(0); return pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=[""])
def cl(v):
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float): return None if v != v else round(v, 4)
    return v
def emit(sec, **r):
    s = json.dumps({k: cl(v) for k, v in r.items()}, default=str)
    OUT.append((f"{PART}:{sec}", len(OUT), s)); print("OUT", sec, s, flush=True)
def save():
    with C.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_verify2_out (section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_verify2_out WHERE section LIKE %s", (PART + ":%",))
        with cur.copy("COPY nba_research.x2_verify2_out FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)

BE = 6 ** (-1 / 3)
def months(a="2024-10", b="2026-12"): return [str(p) for p in pd.period_range(a, b, freq="M")]
def mrange(m): return f"game_date>='{m}-01' AND game_date<'{pd.Period(m,'M')+1}-01'"
def season(d): return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))
def tf(s): return s.astype(str).str.lower().isin(["t", "true", "1"])
def ts(s): return pd.to_datetime(s, utc=True, format="ISO8601")

PM = dict(points="pts", rebounds="reb", assists="ast", threes_made="fg3m", threes_attempted="fg3a", steals="stl", blocks="blk", turnovers="tov",
          fga="fga", fgm="fgm", fta="fta", ftm="ftm", two_pointers_attempted="fg2a", two_pointers_attempts="fg2a", two_pointers_made="fg2m",
          oreb="oreb", dreb="dreb", personal_fouls="pf", pra="pra", pts_reb="pr", pts_ast="pa", reb_ast="ra", stocks="stocks", fantasy_points="fantasy")
for k, v in (("points", "pts"), ("rebounds", "reb"), ("assists", "ast"), ("threes_made", "fg3m")):
    for p in ("q1", "q2", "q3", "q4", "h1", "h2"): PM[f"{k}_{p}"] = f"{v}_{p}"
for p in ("q1", "h1"): PM[f"pra_{p}"] = f"pra_{p}"
PM["1h_pts_+_rebs_+_asts"] = "pra_h1"
NEW5 = ["dreb", "threes_attempted", "two_pointers_attempted", "two_pointers_attempts", "two_pointers_made", "fgm"]
AV = dict(pts="x_pts", reb="x_reb", ast="x_ast", fg3m="x_fg3m", fga="x_fga", fta="x_fta", tov="x_tov")
def parts_of(bp):
    c = dict(pra=dict(pts=1, reb=1, ast=1), pr=dict(pts=1, reb=1), pa=dict(pts=1, ast=1), ra=dict(reb=1, ast=1), stocks=dict(stl=1, blk=1),
             fantasy=dict(pts=1, reb=1.2, ast=1.5, stl=3, blk=3, tov=-1))
    if bp in c: return c[bp]
    if bp.startswith("pra_"): return {f"{k}_{bp[4:]}": 1 for k in ("pts", "reb", "ast")}
    return {bp: 1}

def load_legs():
    cols = ("game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, p_mkt, won, void_reason, "
            "snapshot_ts snap, commence_time tip, mins_to_tip, late_capture late, game_id, team")
    out = []
    for m in months():
        x = q(f"SELECT {cols} FROM nba_research.x2_legs WHERE {mrange(m)} AND playable AND app IN ('prizepicks','underdog','sleeper','betr','fliff') "
              "AND line_type IN ('regular','higher','lower','higher_payout','lower_payout')")
        if len(x): out.append(x)
    L = pd.concat(out, ignore_index=True)
    L["is_alt"] = tf(L.is_alt); L["late"] = tf(L.late); L["pid"] = L.pid.astype(float)
    return L

def base_tables():
    P = q("SELECT prop_id, prop, dist FROM nba_research.x2_base2_props")
    cal = q("SELECT prop_id, month, mu_from, g::text g FROM nba_research.x2_base2_cal")
    maps = {}
    for k, v in cal.groupby(["prop_id", "month"]):
        v = v.sort_values("mu_from")
        maps[(int(k[0]), str(k[1])[:7])] = (v.mu_from.values.astype(float), np.array([np.fromstring(s.strip("{}"), sep=",") for s in v.g]))
    B = []
    for m in months():
        x = q(f"SELECT game_date d, player_id pid, prop bp, mean, phi, exp_min, asof_universe asof FROM nba_research.x2_base2_v WHERE {mrange(m)}")
        if len(x): B.append(x)
    B = pd.concat(B, ignore_index=True).drop_duplicates(["d", "pid", "bp"]); B["pid"] = B.pid.astype(float); B["asof"] = tf(B["asof"])
    log("base rows", len(B))
    return P, maps, B

def cdf(gam, mu, phi, k):
    mu = np.maximum(mu, .01); out = np.zeros(len(mu))
    if gam.any(): out[gam] = gammainc(mu[gam] / phi[gam], np.maximum(k[gam], 1e-6) / phi[gam])
    n = ~gam
    if n.any():
        m, f, kk = mu[n], np.maximum(phi[n], 1.02), np.floor(k[n] + 1e-9)
        out[n] = np.where(kk < 0, 0., betainc(m / (f - 1), np.maximum(kk, 0) + 1, 1 / f))
    return out
def pover(gam, mu, phi, line, G):
    def g(u):
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; r = np.arange(len(u))
        return G[r, i] * (1 - f) + G[r, i + 1] * f
    integ = (np.abs(line - np.round(line)) < 1e-6) & ~gam
    hi = g(cdf(gam, mu, phi, line)); lo = np.where(integ, g(cdf(gam, mu, phi, line - 1)), hi)
    return np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)

def project(U, BT):
    """U: unique (d, pid, prop, line). own version of the baseline + at-line availability probability of Under."""
    Pt, maps, B = BT
    U = U.copy().reset_index(drop=True); U["bp"] = U["prop"].map(PM)
    pid_of = dict(zip(Pt.prop, Pt.prop_id)); gam_of = dict(zip(Pt.prop, Pt.dist == "gamma"))
    U = U.merge(B, on=["d", "pid", "bp"], how="left")
    av = q(f"SELECT game_date d, player_id pid, p_play, e_min, x_pts, x_reb, x_ast, x_fg3m, x_fga, x_fta, x_tov FROM nba_research.x2_avail_minutes WHERE cut=2 AND game_date BETWEEN '{U.d.min()}' AND '{U.d.max()}'").drop_duplicates(["d", "pid"])
    av["pid"] = av.pid.astype(float); U = U.merge(av, on=["d", "pid"], how="left")
    mean_of = B.set_index(["d", "pid", "bp"])["mean"]
    x = np.ones(len(U))
    for bp, ix in U.groupby("bp").indices.items():
        g = U.iloc[ix]
        if bp in AV: x[ix] = g[AV[bp]].values; continue
        num = np.zeros(len(g)); den = np.zeros(len(g))
        for k, w in parts_of(bp).items():
            mk = mean_of.reindex(pd.MultiIndex.from_arrays([g.d.values, g.pid.values, np.full(len(g), k)])).values if k in pid_of else np.zeros(len(g))
            base = k.split("_")[0]; xx = g[AV[base]].values if base in AV else 1.
            num = num + w * mk * xx; den = den + w * mk
        x[ix] = np.where(np.abs(den) > 1e-6, num / np.where(den == 0, 1, den), 1.)
    mu = U["mean"].values.astype(float); phi = U.phi.values.astype(float)
    ratio = np.clip(U.e_min.values / np.maximum(U.exp_min.values, 1.), .5, 1.8)
    adj = mu * ratio * np.clip(np.nan_to_num(x, nan=1.), .7, 1.4); adj = np.where(np.isfinite(adj), adj, mu)
    has = np.isfinite(mu) & np.isfinite(phi)
    pi = U.bp.map(pid_of).fillna(-1).astype(int).values
    G = np.tile(np.linspace(0, 1, 51), (len(U), 1)); hidx = np.flatnonzero(has)
    for (p, m), ix in pd.DataFrame(dict(p=pi[has], m=U.d.str[:7].values[has])).groupby(["p", "m"]).indices.items():
        if (p, m) in maps:
            fr, mp = maps[(p, m)]; r = hidx[ix]; G[r] = mp[np.clip(np.searchsorted(fr, mu[r], side="right") - 1, 0, len(fr) - 1)]
    gam = U.bp.map(gam_of).eq(True).values; line = U.line.values.astype(float)
    for nm, m_ in (("p_u", adj), ("p_u_noav", mu)):
        v = np.full(len(U), np.nan)
        v[has] = 1 - pover(gam[has], m_[has], phi[has], line[has], G[has]); U[nm] = v
    U["phi_"] = phi; U["gam"] = gam
    return U

# ---- own rebuild of the exact-line sportsbook price, with a board-time cut
BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "bovada", "betonlineag", "fanatics", "pinnacle", "novig", "prophetx"]
BPROP = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks",
         "turnovers": "turnovers", "blocks_steals": "stocks", "points_rebounds": "pts_reb", "points_assists": "pts_ast",
         "rebounds_assists": "reb_ast", "points_rebounds_assists": "pra"}
def bprop(mk):
    s = mk.replace("_alternate", "").replace("_promo", "")
    s = s[7:] if s.startswith("player_") else s
    for suf in ("_q1", "_q2", "_q3", "_q4", "_h1", "_h2"):
        if s.endswith(suf): return BPROP.get(s[:-3], s[:-3]) + suf
    return BPROP.get(s, s)

def strict_prices(keys, a, b, pidmap):
    res = []; keys = keys.copy()
    keys["who"] = np.where(keys.pid.notna(), keys.pid.fillna(0).astype(np.int64).astype(str), keys.nk)
    keys["snap_t"] = ts(keys.snap); keys["tip_t"] = ts(keys.tip)
    names = {}
    for day, K in keys[(keys.d >= a) & (keys.d <= b)].groupby("d"):
        x = q("SELECT bookmaker book, market_key mk, player, side, line::float8 line, price, event_id, "
              "CASE WHEN event_id LIKE 'live-%' THEN fetched_at ELSE snapshot_ts END cap FROM nba_market.board_snapshots "
              f"WHERE game_date='{day}' AND snapshot_label='window' AND line IS NOT NULL AND price IS NOT NULL AND price<>0 AND price>-100000 "
              "AND bookmaker IN (" + ",".join(f"'{v}'" for v in BOOKS) + ")")
        if not len(x): continue
        elen = x.event_id.astype(str).str.len()
        if "2026-10-01" <= day <= "2026-11-04":
            x = x[~((x.book == "bovada") & (elen == 16) & x.mk.str.match(r"^player_(points|rebounds|assists)"))]
            elen = x.event_id.astype(str).str.len()
        x = x.assign(src=np.where(elen == 32, 0, np.where(elen == 16, 1, 2)))
        for p in x.player.unique():
            if p not in names:
                nk = NN.norm_name(p); names[p] = str(pidmap.get(nk, pidmap.get(NN.NAME_OVERRIDES.get(nk, ""), nk)))
        x["who"] = x.player.map(names)
        um = {m: bprop(m) for m in x.mk.unique()}; x["prop"] = x.mk.map(um)
        x["s"] = np.where(x.side.astype(str).str.lower().str[0].isin(["o", "y", "m", "h"]), "O", "U")
        x["cap_t"] = ts(x.cap); x["line"] = x.line.astype(float).round(2)
        K = K.assign(line=K.line.astype(float).round(2))
        first = K.tip_t.min()
        M = K.merge(x, on=["who", "prop", "line"], how="inner")
        for mode in ("strict", "pretip"):
            k4 = ["who", "prop", "line", "snap_t", "book"]
            if mode == "strict":
                Mm = M[M.cap_t <= M.snap_t]
            else:
                Mm = M[M.cap_t < M.tip_t]
                if len(Mm):
                    g4 = k4 + ["src", "s"]
                    pre1 = Mm.cap_t < first
                    has1 = pre1.groupby([Mm[c] for c in g4]).transform("any")
                    Mm = Mm[pre1 | ~has1]
            if not len(Mm): continue
            ns = Mm.groupby(k4 + ["src"]).s.nunique()
            best = ns[ns >= 2].reset_index().groupby(k4).src.min().rename("best")
            Mm = Mm.join(best, on=k4); Mm = Mm[Mm.src == Mm.best]
            if not len(Mm): continue
            order = k4 + ["s", "src", "mk", "cap_t", "event_id", "player", "price"]
            Mm = Mm.sort_values(order, ascending=[c != "cap_t" for c in order], kind="mergesort").drop_duplicates(k4 + ["s"])
            pr = Mm.price.astype(float)
            Mm = Mm.assign(ip=np.where(pr > 0, 100 / (pr + 100), -pr / (-pr + 100)), late=(Mm.cap_t > Mm.snap_t).astype(float))
            w = Mm.set_index(k4 + ["s"])[["ip", "late"]].unstack("s").dropna()
            if not len(w): continue
            w = pd.DataFrame(dict(po=w[("ip", "O")] / (w[("ip", "O")] + w[("ip", "U")]),
                                  late=((w[("late", "O")] + w[("late", "U")]) > 0).astype(float))).reset_index()
            agg = w.groupby(["who", "prop", "line", "snap_t"]).agg(po=("po", "mean"), late=("late", "mean")).reset_index()
            j = K[["d", "nk", "prop", "line", "who", "snap_t"]].merge(agg, on=["who", "prop", "line", "snap_t"], how="inner")
            res.append(j.assign(mode=mode)[["d", "nk", "prop", "line", "mode", "po", "late"]])
    return pd.concat(res, ignore_index=True)

# ---- rule and statistics
def pick(P, N=20, key="p_u"):
    F = P.assign(_k=P[key].fillna(-1e9)).sort_values(["d", "_k", "nk", "line"], ascending=[True, False, True, True], kind="stable")
    F = F.drop_duplicates(["d", "nk"]); return F[F.groupby("d").cumcount() < N]
def orig(P, N=20): return pick(P, N)
def refined(P, N=10, col="mkt_u"): return pick(P[~(P[col] < .5 - 1e-9)], N)
def boot(t, q_=(.025, .975)):
    s, c = t["sum"].values, t["size"].values; ix = RNG.integers(0, len(s), (4000, len(s))); v = s[ix].sum(1) / c[ix].sum(1)
    return 100 * np.quantile(v, q_[0]), 100 * np.quantile(v, q_[1])
def st(S, ci=True):
    g = S[S.won.notna()]
    if not len(g): return dict(n=0)
    r = g.won.values / BE - 1
    d = dict(n=len(S), graded=len(g), days=S.d.nunique(), hit=g.won.mean(), roi=100 * r.mean(), void=1 - len(g) / len(S))
    t = pd.DataFrame(dict(d=g.d.values, r=r)).groupby("d").r.agg(["sum", "size"])
    if ci and len(t) > 5:
        d["lo"], d["hi"] = boot(t)
        wk = pd.to_datetime(pd.Series(t.index)).dt.strftime("%G-%V").values
        d["wlo"], d["whi"] = boot(t.groupby(wk).sum())
        best = t["sum"].sort_values(ascending=False).index
        for k in (3, 5): h = t.drop(best[:k]); d[f"drop{k}"] = 100 * h["sum"].sum() / h["size"].sum()
    return d
def by_season(sec, S, **kw):
    for s, g in S.groupby(season(S.d.values)): emit(sec, season=s, **kw, **st(g))

# ---- slips
def compose(rows, n, comp):
    rem = list(rows); out = []
    while len(rem) >= n:
        if comp == "chunk": seq = rem
        elif comp == "spread":
            cnt = {}
            for x in rem: cnt[x["game"]] = cnt.get(x["game"], 0) + 1
            seq = sorted(rem, key=lambda x: -cnt[x["game"]])
        elif comp == "hilo":
            seq = []; a, b = 0, len(rem) - 1
            while a <= b:
                seq.append(rem[a]); a += 1
                if a <= b: seq.append(rem[b]); b -= 1
        else:
            seq = [rem[i] for i in RNG.permutation(len(rem))]
        slip = []; used = set()
        for x in seq:
            if x["game"] not in used:
                slip.append(x); used.add(x["game"])
                if len(slip) == n: break
        if len(slip) == n:
            out.append(slip); ids = {id(x) for x in slip}; rem = [x for x in rem if id(x) not in ids]
        else:
            z = seq[0]; rem = [x for x in rem if x is not z]
    return out

_PAY = {}
def pay(struct, n, slip):
    res = tuple("void" if x["y"] != x["y"] else ("hit" if x["y"] == 1 else "miss") for x in slip)
    k = (struct, res)
    if k not in _PAY:
        legs = [dict(line_type="standard", mult=1.0, side="less", game_id=f"g{i}", team=f"t{i}", player=f"p{i}") for i in range(n)]
        _PAY[k] = PR.slip_payout("prizepicks", struct, legs, list(res), mode="conservative")
    return _PAY[k]

def slipsim(label, T):
    days = {d: g.to_dict("records") for d, g in T.groupby("d", sort=True)}
    sea_of = {d: str(season(np.array([d]))[0]) for d in days}
    for struct, n in (("flex", 4), ("flex", 5), ("power", 5), ("power", 3)):
        for comp in ("chunk", "spread", "hilo"):
            rows = [(d, pay(struct, n, s) - 1) for d, legs in days.items() for s in compose(legs, n, comp)]
            R = pd.DataFrame(rows, columns=["d", "r"])
            for sea, g in R.groupby(season(R.d.values)):
                nd = sum(1 for d in days if sea_of[d] == sea)
                t = g.groupby("d").r.agg(["sum", "size"]); s = t["sum"].values
                lo, hi = boot(t, (.05, .95)); streak = best = 0
                for z in (s < -1e-9):
                    streak = streak + 1 if z else 0; best = max(best, streak)
                h = t.sort_values("sum").iloc[:-3]
                emit("slips", set=label, struct=f"{struct}{n}", comp=comp, season=sea, slips=len(g), spd=len(g) / nd, roi=100 * g.r.mean(),
                     lo=lo, hi=hi, lose_days=int((s < -1e-9).sum()), days=len(t), streak=best, units=g.r.sum(), drop3=100 * h["sum"].sum() / h["size"].sum())
        if (struct, n) in (("flex", 4), ("power", 5)):
            acc = {}
            for rep in range(60):
                rows = [(d, pay(struct, n, s) - 1) for d, legs in days.items() for s in compose(legs, n, "random")]
                R = pd.DataFrame(rows, columns=["d", "r"])
                for sea, g in R.groupby(season(R.d.values)): acc.setdefault(sea, []).append(100 * g.r.mean())
            for sea, v in acc.items():
                emit("slips_random_grouping", set=label, struct=f"{struct}{n}", season=sea, mean=np.mean(v), p05=np.quantile(v, .05), p95=np.quantile(v, .95))

# ---- independent grading from box score logs
def make_regrade():
    base = ["pts", "reb", "ast", "fg3m", "fg3a", "stl", "blk", "tov", "fga", "fgm", "fta", "ftm", "oreb", "dreb", "pf"]
    cols = "min, " + ", ".join(base)
    G1 = pd.concat([q(f"SELECT game_date d, nba_player_id pid, {cols} FROM nba_stats.player_game_log{s} WHERE game_date>='2024-10-01'") for s in ("", "_postseason")], ignore_index=True)
    G2 = q(f"SELECT game_date d, replace(player_id::text,'nba_','') pid, period, {cols} FROM nba_stats.player_period_log WHERE game_date>='2026-07-01'")
    G1["pid"] = G1.pid.astype(float); G2["pid"] = G2.pid.astype(float)
    G1i = G1.drop_duplicates(["d", "pid"]).set_index(["d", "pid"])
    per = {nm: G2[G2.period.isin(ps)].groupby(["d", "pid"])[base].sum()
           for nm, ps in (("q1", [1]), ("q2", [2]), ("q3", [3]), ("q4", [4]), ("h1", [1, 2]), ("h2", [3, 4]))}
    def regrade(S, label):
        bad = []; n = 0; nostat = 0
        for r in S.itertuples(index=False):
            bp = PM.get(r.prop)
            if bp is None or r.pid != r.pid: nostat += 1; continue
            k = (r.d, r.pid)
            if k not in G1i.index or not (G1i.at[k, "min"] > 0):
                mine = None
            else:
                v = 0.; ok = True
                for part, w in parts_of(bp).items():
                    if "_" in part:
                        s_, p_ = part.split("_"); t = per[p_]
                        if k not in t.index: ok = False; break
                        v += w * t.at[k, s_]
                    elif part == "fg2a": v += w * (G1i.at[k, "fga"] - G1i.at[k, "fg3a"])
                    elif part == "fg2m": v += w * (G1i.at[k, "fgm"] - G1i.at[k, "fg3m"])
                    else: v += w * G1i.at[k, part]
                if not ok: nostat += 1; continue
                mine = None if abs(v - r.line) < 1e-6 else int((v > r.line) == (r.side == "O"))
            n += 1; stored = None if r.won != r.won else int(r.won)
            if mine != stored: bad.append((r.d, r.nk, r.prop, r.line, stored, mine))
        emit("regrade", set=label, checked=n, not_checkable=nostat, mismatches=len(bad), examples=str(bad[:6]))
    return regrade, G1

def pool_pp(L, par, BT):
    reg = (L["lt"] == "regular") & ~L.is_alt
    key = ["d", "nk", "prop", "line"]
    both = L[(L.app == "prizepicks") & reg].groupby(key).side.nunique()
    PP = L[(L.app == "prizepicks") & reg & (L.side == "U") & (L.d.str[:7] >= par)].copy()
    emit("dup_check", exact=int(PP.duplicated(key).sum()), by_pid=int(PP[PP.pid.notna()].duplicated(["d", "pid", "prop", "line"]).sum()))
    PP["n_reg_lines"] = PP.groupby(["d", "nk", "prop"]).line.transform("size")
    PP["min_line"] = PP.groupby(["d", "nk", "prop"]).line.transform("min")
    PP["two_sided"] = both.reindex(pd.MultiIndex.from_frame(PP[key])).values == 2
    U = project(PP[["d", "pid", "prop", "line"]].drop_duplicates(), BT)
    PP = PP.merge(U[["d", "pid", "prop", "line", "p_u", "p_u_noav", "asof"]], on=["d", "pid", "prop", "line"], how="left").reset_index(drop=True)
    PP["half"] = (np.abs((PP.line % 1) - .5) < 1e-6)
    emit("pool", n=len(PP), no_projection=int(PP.p_u.isna().sum()), combos=int(PP["prop"].str.contains("combo").sum()), not_asof=int(PP["asof"].eq(False).sum()))
    return PP

def part_a(L, par, BT):
    key = ["d", "nk", "prop", "line"]
    rp = q("SELECT game_date d, app, name_key nk, prop, line, side, p_mkt p_new, (array_to_string(diff_cols,',') LIKE '%p_mkt%') chg FROM nba_research.x2_legs_repair_new")
    rp["chg"] = tf(rp.chg); rp = rp[rp.chg].drop_duplicates(["d", "app", "nk", "prop", "line", "side"])
    L = L.merge(rp, on=["d", "app", "nk", "prop", "line", "side"], how="left"); L["chg"] = L.chg.eq(True)
    still = L.chg & ~((np.abs(L.p_mkt - L.p_new) < 1e-6) | (L.p_mkt.isna() & L.p_new.isna()))
    emit("repair_state", rows_changing_pmkt=int(L.chg.sum()), still_old_in_x2_legs=int(still.sum()))
    L["p_rep"] = np.where(L.chg, L.p_new, L.p_mkt)
    for col, src in (("mkt_u", "p_mkt"), ("mkt_u_rep", "p_rep")):
        po = np.where(L.side == "O", L[src], 1 - L[src])
        L[col] = 1 - pd.Series(po, index=L.index).groupby([L.d, L.nk, L["prop"], L.line]).transform("mean")
    PP = pool_pp(L, par, BT)
    pidmap = {nk: int(p) for nk, p in L[L.pid.notna()][["nk", "pid"]].drop_duplicates("nk").itertuples(index=False)}
    cand = PP[PP.p_u.notna()].sort_values(["d", "p_u"], ascending=[True, False])
    cand = cand[cand.groupby("d").cumcount() < 250]
    K = cand[["d", "nk", "pid", "prop", "line", "snap", "tip"]].drop_duplicates(key)
    SP = pd.concat([strict_prices(K, "2026-01-05", "2026-01-25", pidmap), strict_prices(K, "2026-07-01", "2026-12-31", pidmap)], ignore_index=True)
    log("strict prices", len(SP))
    for mode in ("strict", "pretip"):
        x = SP[SP["mode"] == mode].drop_duplicates(key)
        PP = PP.merge(x[key + ["po", "late"]].rename(columns=dict(po=f"po_{mode}", late=f"late_{mode}")), on=key, how="left")
    PP = PP.reset_index(drop=True)
    inK = pd.Series(pd.MultiIndex.from_frame(PP[key]).isin(pd.MultiIndex.from_frame(K[key])))
    inwin = ((PP.d >= "2026-07-01") | ((PP.d >= "2026-01-05") & (PP.d <= "2026-01-25"))) & inK
    PP["mkt_u_strict"] = np.where(inwin, 1 - PP.po_strict, PP.mkt_u)
    PP["mkt_u_pretip"] = np.where(inwin, 1 - PP.po_pretip, PP.mkt_u)
    W = PP[inwin]
    for sea, g in W.groupby(season(W.d.values)):
        rep, pt, s = g.mkt_u_rep, g.mkt_u_pretip, g.mkt_u_strict
        emit("price_check", season=sea, cand_legs=len(g), priced_repaired=int(rep.notna().sum()), priced_mine_pretip=int(pt.notna().sum()), priced_strict=int(s.notna().sum()),
             mine_vs_repaired_within_005=float((np.abs(pt - rep) < .005)[rep.notna() & pt.notna()].mean()),
             stored_vs_repaired_diff_share=float(((np.abs(g.mkt_u - rep) > 1e-4) | (g.mkt_u.notna() != rep.notna())).mean()),
             share_pretip_using_post_board_row=float(g.late_pretip.dropna().gt(0).mean()),
             strict_vs_pretip_mean_abs=float(np.abs(s - pt)[s.notna() & pt.notna()].mean()),
             flip_at_50=int(((pt < .5) != (s < .5)).sum()))

    VERS = dict(stored="mkt_u", repaired="mkt_u_rep", strict="mkt_u_strict", pretip_mine="mkt_u_pretip")
    O = orig(PP); by_season("A_orig", O); emit("A_orig_val", **st(O[(O.d >= "2026-02-01") & (O.d <= "2026-06-30")]))
    for v, c in VERS.items():
        R = refined(PP, 10, c); by_season("A_refined", R, price=v)
        emit("A_refined_val", price=v, **st(R[(R.d >= "2026-02-01") & (R.d <= "2026-06-30")]))
    emit("A_top10_no_price_filter_final", **st(orig(PP[PP.d >= "2026-07-01"], 10)))
    A1 = PP[PP.won.notna()].drop_duplicates(key)
    by_season("A_all_regular_unders", A1)
    by_season("A_all_regular_unders_nocombo_halfonly", A1[~A1["prop"].str.contains("combo") & A1.half])
    by_season("A_orig_voids_removed", orig(PP[PP.won.notna()]))
    by_season("A_orig_no_avail_adj", pick(PP, 20, "p_u_noav"))
    # market only: exact price, else transferred from the priced line nearest .5, else from the median regular line
    allp = L[L.p_mkt.notna()]
    allp = allp.assign(po=np.where(allp.side == "O", allp.p_mkt, 1 - allp.p_mkt))
    pl = allp.groupby(key).po.mean().reset_index(); pl["dist"] = (pl.po - .5).abs().round(6)
    anc = pl.sort_values(["d", "nk", "prop", "dist", "line"]).drop_duplicates(["d", "nk", "prop"]).rename(columns=dict(line="aline", po="apo"))
    cons = L[L["lt"] == "regular"].drop_duplicates(key).groupby(["d", "nk", "prop"]).line.median().rename("cline").reset_index()
    X = PP.merge(anc[["d", "nk", "prop", "aline", "apo"]], on=["d", "nk", "prop"], how="left").merge(cons, on=["d", "nk", "prop"], how="left")
    V = project(X[["d", "pid", "prop", "line"]].drop_duplicates(), BT)
    X = X.merge(V[["d", "pid", "prop", "line", "phi_", "gam"]], on=["d", "pid", "prop", "line"], how="left")
    al = X.aline.where(X.aline.notna(), X.cline).values.astype(float); ap = X.apo.where(X.aline.notna(), .5).values.astype(float)
    phu = np.where(np.isfinite(X.phi_), X.phi_, 2.0); gam = X.gam.eq(True).values
    idn = np.tile(np.linspace(0, 1, 51), (len(X), 1))
    lo = np.full(len(X), np.log(.01)); hi = np.full(len(X), np.log(300.))
    for _ in range(30):
        mid = (lo + hi) / 2; up = pover(gam, np.exp(mid), phu, al, idn) < ap; lo = np.where(up, mid, lo); hi = np.where(up, hi, mid)
    mk = 1 - pover(gam, np.exp((lo + hi) / 2), phu, X.line.values.astype(float), idn)
    X["mk_any"] = np.where(X.mkt_u.notna(), X.mkt_u, np.where(np.isfinite(al), mk, np.nan))
    by_season("A_market_only", pick(X[X.mk_any.notna()], 20, "mk_any"))
    by_season("A_market_only_nocombo", pick(X[X.mk_any.notna() & ~X["prop"].str.contains("combo")], 20, "mk_any"))
    by_season("A_market_only_exactprice", pick(X[X.mkt_u.notna()], 20, "mkt_u"))
    del X, V, idn
    log("headlines done"); save()

    F = PP[PP.d >= "2026-07-01"].copy()
    VAR = dict(orig=lambda P: orig(P), refined=lambda P: refined(P, 10, "mkt_u"), refined_strict=lambda P: refined(P, 10, "mkt_u_strict"))
    cal = q("SELECT game_date d, count(*) games FROM nba_calendar.games WHERE game_date>='2024-10-01' GROUP BY 1")
    gm = q("SELECT game_id gid, game_datetime_utc cal_tip FROM nba_calendar.games WHERE game_date>='2024-10-01'")
    tipmap = dict(zip(gm.gid.astype(str).str.lstrip("0"), ts(gm.cal_tip)))
    inj = q("SELECT game_id gid, report_ts FROM nba_research.x2_avail_team WHERE cut='atline' AND report_ts IS NOT NULL")
    inj["report_ts"] = ts(inj.report_ts); inj = inj.groupby(inj.gid.astype(str).str.lstrip("0")).report_ts.max()
    for name, fn in VAR.items():
        S0 = fn(PP)
        for sea, S in S0.groupby(season(S0.d.values)):
            gid = S.game_id.astype(str).str.replace(r"\.0$", "", regex=True).str.lstrip("0")
            ct = pd.to_datetime(gid.map(tipmap), utc=True); sn = ts(S.snap)
            rt = pd.to_datetime(gid.map(inj), utc=True)
            g = S[S.won.notna()]; na = g[g["asof"].eq(False)]
            emit("errors", rule=name, season=sea, legs=len(S), dup_player_day=int(S.duplicated(["d", "nk"]).sum()), dup_pid_day=int(S[S.pid.notna()].duplicated(["d", "pid"]).sum()),
                 board_at_or_after_leg_tip=int((S.mins_to_tip <= 0).sum()), board_after_calendar_tip=int((sn >= ct).sum()), no_calendar_tip=int(ct.isna().sum()),
                 late_capture=int(S.late.sum()), multi_regular_line=int((S.n_reg_lines > 1).sum()), more_only_counted_as_under=int((~S.two_sided).sum()),
                 combo=int(S["prop"].str.contains("combo").sum()), whole_line=int((~S.half).sum()), push=int((S.void_reason == "push").sum()),
                 dnp=int((S.void_reason == "dnp").sum()), other_void=int((S.won.isna() & ~S.void_reason.isin(["dnp", "push"])).sum()),
                 not_asof_universe=int(S["asof"].eq(False).sum()), not_asof_hit=float(na.won.mean()) if len(na) else None,
                 injury_report_after_board=int((rt > sn).sum()), no_projection=int(S.p_u.isna().sum()))
    regrade, G1 = make_regrade()
    E = G1[["d", "pid", "min"]].drop_duplicates(["d", "pid"])
    F = F.merge(E, on=["d", "pid"], how="left")
    for name, fn in VAR.items():
        for lab, P in (("base", F), ("asof_universe_only", F[~F["asof"].eq(False)]), ("drop_multi_line_players", F[F.n_reg_lines == 1]),
                       ("multi_line_use_lowest", F[F.line == F.min_line]), ("two_sided_only", F[F.two_sided]), ("no_late_capture", F[~F.late]),
                       ("halfpoint_only", F[F.half]), ("halfpoint_no_new5", F[F.half & ~F["prop"].isin(NEW5)]), ("no_new5", F[~F["prop"].isin(NEW5)]),
                       ("new5_only", F[F["prop"].isin(NEW5)]), ("halfpoint_new5_only", F[F.half & F["prop"].isin(NEW5)]),
                       ("halfpoint_asof_twosided", F[F.half & F.two_sided & ~F["asof"].eq(False)])):
            emit("sens", rule=name, case=lab, **st(fn(P)))
        S = fn(F); g = S[S.won.notna()]
        for thr in (5, 10, 15):
            early = g["min"] < thr
            h = g[~(early & (g.won == 1))]
            emit("early_exit", rule=name, minutes_below=thr, share_of_graded=float(early.mean()), hit_of_those=float(g[early].won.mean()),
                 hit_if_those_wins_voided=float(h.won.mean()), roi_if_voided=100 * (h.won / BE - 1).mean())
        g = g.assign(u=g.won / BE - 1, new=g["prop"].isin(NEW5))
        for new, h in g.groupby("new"): emit("new5_share", rule=name, is_new=bool(new), legs=len(h), share=len(h) / len(g), hit=h.won.mean(), roi=100 * h.u.mean(), units=h.u.sum())
        for pr, h in g.groupby("prop"): emit("by_prop", rule=name, prop=pr, n=len(h), hit=h.won.mean(), units=h.u.sum(), whole=int((~h.half).sum()))
    for sea, g in PP.groupby(season(PP.d.values)): emit("new5_exists", season=sea, rows_new5=int(g["prop"].isin(NEW5).sum()), rows=len(g))
    log("errors done"); save()

    calm = dict(zip(cal.d.astype(str), cal.games))
    for name, fn in VAR.items():
        S = fn(F)
        wk = pd.to_datetime(S.d).dt.strftime("%G-W%V")
        for w, g in S.groupby(wk.values): emit("week", rule=name, week=w, **st(g, ci=False))
        sl = pd.cut(S.d.map(calm), [0, 4, 7, 9, 30], labels=["1-4", "5-7", "8-9", "10+"]).astype(str)
        for b, g in S.groupby(sl.values): emit("slate", rule=name, games=b, **st(g))
        hf = np.where(S.d.str[8:10].astype(int) <= 15, "1st", "2nd")
        for b, g in S.groupby(hf): emit("month_half", rule=name, half=b, **st(g))
        for m, g in S.groupby(S.d.str[:7]): emit("month", rule=name, month=m, **st(g, ci=False))
        for pr in sorted(S["prop"].unique()): emit("drop_prop", rule=name, prop=pr, **st(fn(F[F["prop"] != pr]), ci=False))
        top5 = S.nk.value_counts().head(5)
        emit("drop_top5_players", rule=name, players=",".join(f"{a}:{b}" for a, b in top5.items()), **st(fn(F[~F.nk.isin(top5.index)])))
    for N in (5, 10, 15, 20, 30):
        for half in (False, True):
            P = F[F.half] if half else F
            emit("N", rule="orig", N=N, halfpoint=half, **st(orig(P, N)))
            for c in ("mkt_u", "mkt_u_strict"): emit("N", rule=f"refined[{c}]", N=N, halfpoint=half, **st(refined(P, N, c)))
    for name, fn in VAR.items():
        S = fn(PP[PP.half]); by_season("halfpoint", S, rule=name)
        emit("halfpoint_val", rule=name, **st(S[(S.d >= "2026-02-01") & (S.d <= "2026-06-30")]))
    log("robustness done"); save()

    for name, fn in VAR.items(): regrade(fn(PP[PP.d >= "2026-07-01"]).assign(side="U"), f"{name}_2627")
    regrade(orig(PP[PP.d < "2026-07-01"]).assign(side="U"), "orig_2426")
    save()
    # PrizePicks own payout-map boards: is the selected line a standard line there?
    pb = q("SELECT DISTINCT player, stat, line::float8 line, odds, start_time FROM nba_market.pp_board_row WHERE league=7 AND start_time>='2026-10-01'")
    pb["d"] = pd.to_datetime(pb.start_time, utc=True, format="ISO8601", errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    pb["nk"] = pb.player.map(NN.norm_name)
    SN = {"Points": "points", "Rebounds": "rebounds", "Assists": "assists", "3-PT Made": "threes_made", "3-PT Attempted": "threes_attempted", "Defensive Rebounds": "dreb",
          "Offensive Rebounds": "oreb", "FG Made": "fgm", "FG Attempted": "fga", "Two Pointers Made": "two_pointers_made", "Two Pointers Attempted": "two_pointers_attempted",
          "Pts+Rebs+Asts": "pra", "Pts+Rebs": "pts_reb", "Pts+Asts": "pts_ast", "Rebs+Asts": "reb_ast", "Fantasy Score": "fantasy_points", "Free Throws Made": "ftm",
          "Free Throws Attempted": "fta", "Turnovers": "turnovers", "Steals": "steals", "Blocked Shots": "blocks", "Blks+Stls": "stocks", "Personal Fouls": "personal_fouls"}
    emit("pp_board_stats", unmapped=",".join(sorted(set(pb.stat) - set(SN))[:30]), rows=len(pb))
    pb["prop"] = pb.stat.map(SN); pb = pb[pb["prop"].notna() & pb.d.notna()]
    std = pb[pb.odds == "standard"]; skeys = set(zip(std.d, std.nk, std["prop"], std.line.round(2)))
    anyk = set(zip(pb.d, pb.nk, pb["prop"])); stdk = set(zip(std.d, std.nk, std["prop"]))
    ods = {}
    for a, b_, c, e, o in zip(pb.d, pb.nk, pb["prop"], pb.line.round(2), pb.odds): ods.setdefault((a, b_, c, e), set()).add(o)
    for name, fn in VAR.items():
        S = fn(PP[PP.d >= "2026-07-01"]); S = S[S.d.isin(pb.d.unique())]
        k = list(zip(S.d, S.nk, S["prop"], S.line.round(2)))
        emit("pp_board", rule=name, days_with_board=S.d.nunique(), legs=len(S), player_prop_on_board=sum((a, b_, c) in anyk for a, b_, c, e in k),
             exact_standard_line_seen=sum(x in skeys for x in k), exact_line_only_goblin_demon=sum((x in ods) and ("standard" not in ods[x]) for x in k),
             standard_exists_at_other_line=sum(((a, b_, c) in stdk) and ((a, b_, c, e) not in skeys) for a, b_, c, e in k))

def part_bc(L, par, BT):
    key = ["d", "nk", "prop", "line"]
    reg = (L["lt"] == "regular") & ~L.is_alt
    regrade, _ = make_regrade()
    # B: slips
    SL = q("SELECT band, game_date d, rank, name_key nk, prop, line, side, game, team, res, mult FROM nba_research.x2_slipsim_legs WHERE band IN ('PP_ALL20','PP_ALL20_BASE','PP_ALL20_int')")
    SL["line"] = SL.line.astype(float)
    lk = L[(L.app == "prizepicks") & reg & (L.side == "U")].drop_duplicates(key)[key + ["won"]]
    for b, g in SL.groupby("band"):
        j = g.merge(lk, on=key, how="left", indicator=True)
        y = np.where(j.res >= 0, j.res, np.nan); found = j._merge == "both"
        emit("sl_audit", band=b, legs=len(g), not_found_in_x2_legs=int((~found).sum()), result_mismatch=int((~((y == j.won) | (np.isnan(y) & j.won.isna())))[found].sum()),
             whole_lines=int((np.abs((g.line % 1) - .5) > 1e-6).sum()), dup_player_day=int(g.duplicated(["d", "nk"]).sum()), max_per_day=int(g.groupby("d").size().max()),
             over_side=int((g.side != "U").sum()))
        gg = g[g.res >= 0]
        for sea, h in gg.groupby(season(gg.d.values)): emit("sl_leg", band=b, season=sea, n=len(h), hit=h.res.mean(), roi=100 * (h.res / BE - 1).mean())
        if b != "PP_ALL20_int":
            T = g.sort_values(["d", "rank"])
            T = T.assign(y=np.where(T.res >= 0, T.res, np.nan))[["d", "nk", "prop", "line", "game", "y"]]
            slipsim("theirs_" + b, T); save()
    PP = pool_pp(L, par, BT)
    po = np.where(L.side == "O", L.p_mkt, 1 - L.p_mkt)
    mu_ = 1 - pd.Series(po, index=L.index).groupby([L.d, L.nk, L["prop"], L.line]).transform("mean")
    PP = PP.merge(L.assign(mkt_u=mu_)[key + ["mkt_u"]].drop_duplicates(key), on=key, how="left")
    inj = q("SELECT game_id gid, report_ts FROM nba_research.x2_avail_team WHERE cut='atline' AND report_ts IS NOT NULL")
    inj["report_ts"] = ts(inj.report_ts); inj = inj.groupby(inj.gid.astype(str).str.lstrip("0")).report_ts.max()
    for name, S in (("orig", orig(PP)), ("refined", refined(PP, 10))):
        for sea, g in S.groupby(season(S.d.values)):
            for half, h in g.groupby("half"): emit("whole_split", rule=name, season=sea, halfpoint=bool(half), **st(h))
            gr = g[g.won.notna() | (g.void_reason == "push")]
            emit("push_as_loss", rule=name, season=sea, legs=len(gr), roi=100 * (gr.won.fillna(0) / BE - 1).mean())
            rt = pd.to_datetime(g.game_id.astype(str).str.replace(r"\.0$", "", regex=True).str.lstrip("0").map(inj), utc=True)
            late = (rt > ts(g.snap)).values
            emit("drop_late_injury_report", rule=name, season=sea, dropped=int(late.sum()), **st(g[~late]))
    A0 = PP[PP.won.notna()].drop_duplicates(key)
    for (sea, half), g in A0.groupby([season(A0.d.values), A0.half]):
        emit("all_unders_by_linetype", season=sea, halfpoint=bool(half), n=len(g), hit=g.won.mean(), roi=100 * (g.won / BE - 1).mean())
    save()
    mine = orig(PP[PP.half], 20)
    mine = mine.assign(y=mine.won, game=mine.game_id.astype(str))
    mine.loc[mine.game_id.isna(), "game"] = mine.team.astype(str)
    slipsim("mine_baseline_half", mine[["d", "game", "y"]])
    emit("sl_overlap", mine_in_BASE=len(mine.merge(SL[SL.band == "PP_ALL20_BASE"], on=key)) / len(mine),
         mine_in_ALL20=len(mine.merge(SL[SL.band == "PP_ALL20"], on=key)) / len(mine))
    log("slips done"); save()
    # correlation on random pairs
    A = L[(L.app == "prizepicks") & reg & (L.side == "U") & L.won.notna()].sort_values(["d", "nk", "prop", "line"]).drop_duplicates(["d", "nk", "prop"]).reset_index(drop=True)
    for sea, g in A.groupby(season(A.d.values)):
        g = g.reset_index(drop=True); y = g.won.values; d = pd.factorize(g.d)[0]
        starts = np.flatnonzero(np.r_[True, d[1:] != d[:-1]]); size = np.diff(np.r_[starts, len(g)])
        nk = pd.factorize(g.nk)[0]; team = pd.factorize(g.team.fillna("?" + g.nk))[0]; game = pd.factorize(g.game_id.fillna(-1).astype(str))[0]
        for label in ("random_pairs", "same_player_pairs"):
            if label == "random_pairs":
                w = size * (size - 1); di = RNG.choice(len(size), 50000, p=w / w.sum())
                i = starts[di] + (RNG.random(50000) * size[di]).astype(int); j = starts[di] + (RNG.random(50000) * (size[di] - 1)).astype(int); j = j + (j >= i)
            else:
                code = pd.factorize(g.d + "|" + g.nk)[0]; o = np.argsort(code, kind="stable"); s0 = np.flatnonzero(np.r_[True, code[o][1:] != code[o][:-1]]); sz = np.diff(np.r_[s0, len(o)])
                w = sz * (sz - 1); gi = RNG.choice(len(sz), 50000, p=w / w.sum())
                a_ = (RNG.random(50000) * sz[gi]).astype(int); b_ = (RNG.random(50000) * (sz[gi] - 1)).astype(int); b_ = b_ + (b_ >= a_)
                i = o[s0[gi] + a_]; j = o[s0[gi] + b_]
            cls = np.where(nk[i] == nk[j], "same_player", np.where(team[i] == team[j], "same_team", np.where(game[i] == game[j], "same_game_opp", "diff_game")))
            for c in np.unique(cls):
                m = cls == c
                if m.sum() < 200: continue
                a, b = y[i][m], y[j][m]
                emit("corr", season=sea, sample=label, cls=str(c), pairs=int(m.sum()), excess_pts=100 * ((a * b).mean() - a.mean() * b.mean()))
    log("corr done"); save()
    # C: Betr
    H = q("SELECT d, nk, pid, prop, line, side, won, hp, gid, team, mins_to_tip FROM nba_research.x2_betr_under_legs WHERE side='U'")
    B = L[(L.app == "betr") & reg & (L.side == "U")].copy()
    bothb = L[(L.app == "betr") & reg].groupby(key).side.nunique()
    H["line"] = H.line.astype(float); H["pid"] = H.pid.astype(float)
    bk = B.drop_duplicates(key)[key + ["won"]].rename(columns=dict(won="won_legs"))
    H = H.merge(bk, on=key, how="left", indicator=True)
    emit("betr_audit", hp_rows=len(H), dup=int(H.duplicated(key).sum()), not_in_x2_legs=int((H._merge != "both").sum()),
         result_mismatch=int((~((H.won == H.won_legs) | (H.won.isna() & H.won_legs.isna())))[H._merge == "both"].sum()), x2_legs_betr_under_rows=len(B))
    H["n_reg"] = H.groupby(["d", "nk", "prop"]).line.transform("size"); H["min_line"] = H.groupby(["d", "nk", "prop"]).line.transform("min")
    H["two_sided"] = bothb.reindex(pd.MultiIndex.from_frame(H[key])).values == 2
    H["half"] = np.abs((H.line % 1) - .5) < 1e-6
    H = H[np.isfinite(H.hp)].reset_index(drop=True)
    H["per"] = np.where(H.d < "2026-02-01", "1dev", np.where(H.d < "2026-07-01", "2val", "3test"))
    def bst(S, sec, **kw):
        for p, g in S.groupby("per"):
            x = st(g); gg = g[g.won.notna()]
            x["roi_reduced_5.5x"] = 100 * (gg.won / 5.5 ** (-1 / 3) - 1).mean()
            emit(sec, period=p, **kw, **x)
    S = pick(H, 5, "hp"); bst(S, "betr_orig")
    old = set(H[H.per.isin(["1dev", "2val"])]["prop"].unique())
    T = H[H.per == "3test"]
    emit("betr_props", old=",".join(sorted(old)), new_in_test=",".join(sorted(set(T["prop"]) - old)))
    for lab, P in (("old_props_only", T[T["prop"].isin(old)]), ("new_props_only", T[~T["prop"].isin(old)]), ("no_1st_half", T[~T["prop"].str.endswith("_h1")]),
                   ("no_period_props", T[~T["prop"].str.contains(r"_(?:q1|h1)$")]), ("halfpoint_only", T[T.half]), ("two_sided_only", T[T.two_sided]),
                   ("multi_line_use_lowest", T[T.line == T.min_line]), ("drop_multi_line", T[T.n_reg == 1]), ("no_fantasy", T[T["prop"] != "fantasy_points"])):
        bst(pick(P, 5, "hp"), "betr_sens", case=lab)
    for N in (3, 5, 10): bst(pick(T, N, "hp"), "betr_N", N=N)
    g = S[S.per == "3test"]
    emit("betr_errors", legs=len(g), multi_line=int((g.n_reg > 1).sum()), more_only=int((~g.two_sided).sum()), at_or_after_tip=int((g.mins_to_tip <= 0).sum()),
         dup_player_day=int(g.duplicated(["d", "nk"]).sum()), whole=int((~g.half).sum()), void=int(g.won.isna().sum()), days=int(g.d.nunique()))
    gg = g[g.won.notna()]
    for pr, h in gg.groupby("prop"): emit("betr_by_prop", prop=pr, n=len(h), hit=h.won.mean(), units=(h.won / BE - 1).sum(), old=bool(pr in old))
    wk = pd.to_datetime(g.d).dt.strftime("%G-W%V")
    for w, h in g.groupby(wk.values): emit("betr_week", week=w, **st(h, ci=False))
    for pr in sorted(g["prop"].unique()): emit("betr_drop_prop", prop=pr, **st(pick(T[T["prop"] != pr], 5, "hp"), ci=False))
    top5 = g.nk.value_counts().head(5)
    emit("betr_drop_top5_players", players=",".join(f"{a}:{b}" for a, b in top5.items()), **st(pick(T[~T.nk.isin(top5.index)], 5, "hp")))
    regrade(g.assign(side="U"), "betr_test_top5")
    Bm = B[B.d >= "2025-10-01"].copy()
    W = project(Bm[["d", "pid", "prop", "line"]].drop_duplicates(), BT)
    Bm = Bm.merge(W[["d", "pid", "prop", "line", "p_u"]], on=["d", "pid", "prop", "line"], how="left")
    Bm["per"] = np.where(Bm.d < "2026-02-01", "1dev", np.where(Bm.d < "2026-07-01", "2val", "3test"))
    Bm = Bm[Bm.p_u.notna()]
    bst(pick(Bm, 5, "p_u"), "betr_own_baseline")
    bst(pick(Bm[Bm["prop"].isin(old)], 5, "p_u"), "betr_own_baseline_oldprops")
    bst(Bm.drop_duplicates(key), "betr_all_unders")

def main():
    L = load_legs(); log("legs", len(L))
    BT = base_tables()
    par = q("SELECT min(data->>'month') m FROM nba_research.x2_final_out WHERE section='params'").m[0]
    emit("meta", first_param_month=par, legs=len(L), dmin=L.d.min(), dmax=L.d.max())
    (part_a if PART == "A" else part_bc)(L, par, BT)
    log("done")

if __name__ == "__main__":
    try: main()
    finally:
        if OUT: save()
