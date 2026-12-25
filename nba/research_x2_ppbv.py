#!/usr/bin/env python3
"""X2 PPBV: independent attempt to break the PrizePicks and Betr LESS results (research only, NBA).
Own loader, probability code, selection, grouping (C, compiled at run time) and payout/settlement.
Reads nba_research.x2_legs / x2_settle_legs / x2_base2* / x2_avail_* / x2_baseline_v2* / x2_betr_under_legs (hp only) /
x2_strict_price / x2_timing_legs and nba_market.board_snapshots. research_x2_pricing / research_x2_settle are imported ONLY to
cross-check the payout function. Writes ONLY nba_research.x2_ppbv_out. Run: nba-research-run.yml script=research_x2_ppbv.py"""
import ctypes, io, json, os, subprocess, sys, tempfile, time, traceback
import numpy as np
import pandas as pd
import psycopg
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
T0 = time.time()
DRAWS = int(os.environ.get("DRAWS", "300"))
RUNTAG = os.environ.get("RUNTAG", "r1")
BE = 6 ** (-1 / 3)                      # .5503, the 3-pick Power break-even the earlier studies used
STAKE = {"prizepicks": 5.0, "betr": 2.0}
S3 = ["2024-25", "2025-26", "2026-27"]
PERIODS = ["2024-25", "2025-26", "VAL", "2026-27", "all"]


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
CONN.execute("SET statement_timeout='900s'")
CONN.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_ppbv_out (id bigserial PRIMARY KEY, run text, section text, data jsonb)")
BUF = []


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 5)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def emit(section, **r):
    BUF.append((RUNTAG, section, json.dumps(clean(r))))
    if len(BUF) >= 200:
        flush()


def flush():
    if BUF:
        with CONN.cursor() as cur:
            cur.executemany("INSERT INTO nba_research.x2_ppbv_out(run,section,data) VALUES (%s,%s,%s::jsonb)", BUF)
        BUF.clear()


def q(sql, name=""):
    buf = io.BytesIO()
    with CONN.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER true)") as cp:
        for c in cp:
            buf.write(bytes(c))
    buf.seek(0)
    df = pd.read_csv(buf, low_memory=False, keep_default_na=False, na_values=[""])
    if name:
        log("loaded", name, len(df))
    return df


def tb(s):
    return s.astype(str).str.lower().isin(["t", "true", "1", "1.0"]).to_numpy(bool)


def arr(s, n):
    return np.array([np.fromstring(str(x)[1:-1].replace("NULL", "nan"), sep=",") for x in s], dtype=float).reshape(len(s), n)


def season_of(d):
    d = np.asarray(d, dtype=str)
    return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))


def lk(s):
    return np.round(s.astype(float) * 100).astype(np.int64)


# ===================================================================== probability
LEG2 = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "threes_attempted": "fg3a", "steals": "stl",
        "blocks": "blk", "turnovers": "tov", "fga": "fga", "fgm": "fgm", "fta": "fta", "ftm": "ftm", "two_pointers_attempted": "fg2a",
        "two_pointers_attempts": "fg2a", "two_pointers_made": "fg2m", "oreb": "oreb", "dreb": "dreb", "personal_fouls": "pf",
        "pra": "pra", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra", "stocks": "stocks", "fantasy_points": "fantasy",
        "points_q1": "pts_q1", "rebounds_q1": "reb_q1", "assists_q1": "ast_q1", "threes_made_q1": "fg3m_q1", "points_h1": "pts_h1",
        "rebounds_h1": "reb_h1", "assists_h1": "ast_h1", "pra_h1": "pra_h1", "pra_q1": "pra_q1", "1h_pts_+_rebs_+_asts": "pra_h1"}
COMBO = {"pra": {"pts": 1, "reb": 1, "ast": 1}, "pr": {"pts": 1, "reb": 1}, "pa": {"pts": 1, "ast": 1}, "ra": {"reb": 1, "ast": 1},
         "stocks": {"stl": 1, "blk": 1}, "fantasy": {"pts": 1, "reb": 1.2, "ast": 1.5, "stl": 3, "blk": 3, "tov": -1}}
AVX = {"pts": "x_pts", "reb": "x_reb", "ast": "x_ast", "fg3m": "x_fg3m", "fga": "x_fga", "fta": "x_fta", "tov": "x_tov"}


def cdf(isg, mu, phi, k):
    out = np.zeros(len(mu))
    g = isg
    if g.any():
        out[g] = np.where(k[g] <= 0, 0., st.gamma.cdf(np.maximum(k[g], 0), np.maximum(mu[g], .003) / phi[g], scale=phi[g]))
    n = ~g
    if n.any():
        ph = np.maximum(phi[n], 1.02)
        m = np.maximum(mu[n], .01)
        out[n] = np.where(k[n] < 0, 0., st.nbinom.cdf(np.floor(np.maximum(k[n], 0) + 1e-9), m / (ph - 1), 1 / ph))
    return out


def gmap(u, G):
    x = np.clip(u, 0, 1) * 50
    i = np.minimum(x.astype(int), 49)
    f = x - i
    r = np.arange(len(u))
    return G[r, i] * (1 - f) + G[r, i + 1] * f


def probs(isg, mu, phi, line, G):
    """(P(under | no push), P(push))."""
    k = np.floor(line + 1e-6)
    Fk = gmap(cdf(isg, mu, phi, k), G)
    whole = (np.abs(line - np.round(line)) < 1e-6) & ~isg
    Fl = np.where(whole, gmap(cdf(isg, mu, phi, k - 1), G), Fk)
    over = 1 - Fk
    pu = 1 - np.clip(over / np.maximum(over + Fl, 1e-6), .001, .999)
    return pu, np.clip(Fk - Fl, 0, 1)


def add_probs(L):
    pr = q("SELECT prop_id, prop, dist FROM nba_research.x2_base2_props ORDER BY prop_id")
    n = len(pr)
    b = q("SELECT game_date::text d, player_id pid, exp_min, mean, phi FROM nba_research.x2_base2", "base2")
    b = b.drop_duplicates(["d", "pid"]).reset_index(drop=True)
    cal = q("SELECT prop_id, month::text AS month, mu_bin, mu_from, g FROM nba_research.x2_base2_cal")
    av = q("SELECT game_date::text d, player_id pid, e_min, x_pts, x_reb, x_ast, x_fg3m, x_fga, x_fta, x_tov FROM nba_research.x2_avail_minutes WHERE cut=2", "avail")
    av = av.drop_duplicates(["d", "pid"]).reset_index(drop=True)
    M, P = arr(b["mean"], n), arr(b.phi, n)
    pc = {p: i for i, p in enumerate(pr.prop)}
    isg_of = np.array([d == "gamma" for d in pr.dist])
    bp = L.prop.map(LEG2)
    pi = bp.map(pc)
    bi = pd.MultiIndex.from_arrays([b.d, b.pid.astype(int)]).get_indexer(pd.MultiIndex.from_arrays([L.d, L.pid]))
    idx = np.flatnonzero((bi >= 0) & pi.notna().to_numpy())
    j = pi.to_numpy()[idx].astype(int)
    mu, phi = M[bi[idx], j], P[bi[idx], j]
    ok = np.isfinite(mu) & np.isfinite(phi)
    idx, j, mu, phi = idx[ok], j[ok], mu[ok], phi[ok]
    line = L.line.to_numpy(float)[idx]
    isg = isg_of[j]
    G = np.tile(np.linspace(0, 1, 51), (len(idx), 1))
    cg = {}
    for (a, m), v in cal.groupby(["prop_id", "month"]):
        v = v.sort_values("mu_bin")
        cg[(int(a), str(m)[:7])] = (v.mu_from.to_numpy(float), arr(v.g, 51))
    months = L.d.str[:7].to_numpy()[idx]
    for (a, m), ix in pd.DataFrame({"p": j, "m": months}).groupby(["p", "m"]).indices.items():
        if (a, m) in cg:
            fr, maps = cg[(a, m)]
            G[ix] = maps[np.clip(np.searchsorted(fr, mu[ix], side="right") - 1, 0, len(fr) - 1)]
    pu, push = probs(isg, mu, phi, line, G)
    ai = pd.MultiIndex.from_arrays([av.d, av.pid.astype(int)]).get_indexer(
        pd.MultiIndex.from_arrays([L.d.to_numpy()[idx], L.pid.to_numpy()[idx]]))
    adj = mu.copy()
    ha = np.flatnonzero(ai >= 0)
    rows = bi[idx[ha]]
    ratio = np.clip(av.e_min.to_numpy(float)[ai[ha]] / np.maximum(b.exp_min.to_numpy(float)[rows], 1.), .5, 1.8)
    x = np.ones(len(ha))
    bps = bp.to_numpy()[idx[ha]].astype(str)
    for p in np.unique(bps):
        s = bps == p
        if p in AVX:
            x[s] = av[AVX[p]].to_numpy(float)[ai[ha][s]]
            continue
        parts = COMBO.get(p)
        if parts is None and p.startswith("pra_"):
            parts = {f"{t}_{p[4:]}": 1 for t in ("pts", "reb", "ast")}
        parts = parts or {p: 1}
        num = den = 0.
        for t, w in parts.items():
            base = t.split("_")[0]
            mk = M[rows[s], pc[t]] if t in pc else 0.
            xx = av[AVX[base]].to_numpy(float)[ai[ha][s]] if base in AVX else 1.
            num = num + w * mk * xx
            den = den + w * mk
        x[s] = np.where(np.abs(den) > 1e-6, num / np.where(den == 0, 1, den), 1.)
    v = mu[ha] * ratio * np.clip(np.nan_to_num(x, nan=1.), .7, 1.4)
    adj[ha] = np.where(np.isfinite(v), v, mu[ha])
    pa, pusha = probs(isg, adj, phi, line, G)
    for c, val in (("p_core", pu), ("p_adj", pa), ("push", pusha), ("push_core", push), ("mu_adj", adj)):
        a = np.full(len(L), np.nan)
        a[idx] = val
        L[c] = a
    return L


def add_v2(L):
    pr = q("SELECT prop_id, prop, dist FROM nba_research.x2_baseline_v2_props ORDER BY prop_id")
    al = q("SELECT app_prop, prop FROM nba_research.x2_baseline_v2_alias")
    alias = dict(zip(al.app_prop, al.prop))
    pc = dict(zip(pr.prop, pr.prop_id.astype(int)))
    dist = dict(zip(pr.prop_id.astype(int), pr.dist))
    n = len(pr)
    need = sorted({pc[alias.get(p, LEG2.get(p, p))] for p in L.prop.unique() if alias.get(p, LEG2.get(p, p)) in pc})
    cols = ", ".join(f"mean[{i + 1}] m{i}, phi[{i + 1}] f{i}" for i in need)
    b = q(f"SELECT game_date::text d, layer::text layer, player_id pid, formula_version fv, coalesce(status::text,'') status, "
          f"extract(epoch FROM cut_at) cut, {cols} FROM nba_research.x2_baseline_v2_rows", "v2rows")
    mp = q("SELECT month::text AS month, layer::text layer, prop_id, cuts, g FROM nba_research.x2_baseline_v2_maps")
    emit("v2_meta", formula_versions=sorted(b.fv.astype(str).unique()), rows=len(b), first=b.d.min(), last=b.d.max())
    L["ap"] = L.prop.map(lambda p: alias.get(p, LEG2.get(p, p)))
    pi = L.ap.map(pc)
    months = L.d.str[:7].to_numpy()
    for layer, col in (("D", "p_v2"), ("C", "p_v2c")):
        B = b[b.layer == layer].assign(x=lambda t: (t.status == "X").astype(int)).sort_values(["d", "pid", "x"], kind="stable")
        B = B.drop_duplicates(["d", "pid"]).reset_index(drop=True)
        bi = pd.MultiIndex.from_arrays([B.d, B.pid.astype(int)]).get_indexer(pd.MultiIndex.from_arrays([L.d, L.pid]))
        out = np.full(len(L), np.nan)
        pushv = np.full(len(L), np.nan)
        if layer == "D":
            cut = np.full(len(L), np.nan)
            cut[bi >= 0] = B.cut.to_numpy(float)[bi[bi >= 0]]
            L["cut_at"] = cut
        maps = {(int(r.prop_id), str(r.month)[:7]): (arr([r.cuts], 4)[0], arr([r.g], 255)[0].reshape(5, 51))
                for r in mp[mp.layer == layer].itertuples()}
        for i in need:
            if dist[i] not in ("nb", "gamma"):
                continue
            ix = np.flatnonzero((bi >= 0) & (pi == i).to_numpy())
            if not len(ix):
                continue
            mu = B[f"m{i}"].to_numpy(float)[bi[ix]]
            phi = B[f"f{i}"].to_numpy(float)[bi[ix]] / 1000.
            ok = np.isfinite(mu) & np.isfinite(phi)
            ix, mu, phi = ix[ok], mu[ok], phi[ok]
            G = np.tile(np.linspace(0, 1, 51), (len(ix), 1))
            mm = months[ix]
            for m in np.unique(mm):
                if (i, m) in maps:
                    cuts, g = maps[(i, m)]
                    s = mm == m
                    G[s] = g[(mu[s][:, None] > cuts[None, :]).sum(1)]
            pu, push = probs(np.full(len(ix), dist[i] == "gamma"), mu, phi, L.line.to_numpy(float)[ix], G)
            out[ix] = pu
            pushv[ix] = push
        L[col] = out
        if layer == "D":
            # certify against the database function on a sample
            s = L[np.isfinite(L.p_v2)].sample(400, random_state=5)
            vals = ",".join(f"({k},'{r.d}'::date,{int(r.pid)},'{r.prop}',{float(r.line)})" for k, r in enumerate(s.itertuples()))
            z = q(f"SELECT t.k, x.p_under/nullif(x.p_over+x.p_under,0) p FROM (VALUES {vals}) t(k,d,pid,prop,line), "
                  f"LATERAL nba_research.x2_bv2_price(t.d,'D'::\"char\",t.pid,t.prop,t.line) x ORDER BY 1")
            mine = s.p_v2.to_numpy()[z.k.to_numpy()]
            diff = np.abs(np.clip(z.p.to_numpy(float), .001, .999) - mine)
            emit("v2_check", n=len(z), max_abs=float(np.nanmax(diff)), mean_abs=float(np.nanmean(diff)), over_1e3=int((diff > 1e-3).sum()))
    return L


# ===================================================================== grouping (C) and payouts
CSRC = r"""
#include <stdint.h>
static uint64_t S;
static inline uint32_t rnd(uint32_t n){S^=S<<13;S^=S>>7;S^=S<<17;return (uint32_t)((S>>11)%n);}
/* legs of one day: pl[], gm[]. returns number of slips written; out holds k indices per slip, dr the draw. */
int group_day(int n,const int*pl,const int*gm,int u,int k,int draws,int cap,int gcap,uint64_t seed,int*out,int*dr){
  S=seed*2654435761u+88172645463325252ULL; for(int i=0;i<8;i++)rnd(7);
  int ns=0, rest[2048], slip[16], pos[16];
  int m0=n*u; if(m0>2048) return -1;
  for(int d=0;d<draws;d++){
    int m=m0; for(int i=0;i<m;i++)rest[i]=i%n;
    for(int i=m-1;i>0;i--){int j=rnd(i+1);int t=rest[i];rest[i]=rest[j];rest[j]=t;}
    int made=0, used_g[256]={0};
    while(m>=k && (cap==0||made<cap)){
      int c0=rest[0]; int cnt=0;
      if(gcap==0 || used_g[gm[c0]&255]<gcap){ slip[0]=c0;pos[0]=0;cnt=1;
        for(int p=1;p<m && cnt<k;p++){int c=rest[p]; int ok=1;
          if(gcap && used_g[gm[c]&255]>=gcap) ok=0;
          for(int o=0;o<cnt && ok;o++){ if(pl[c]==pl[slip[o]]||gm[c]==gm[slip[o]]) ok=0; }
          if(ok){slip[cnt]=c;pos[cnt]=p;cnt++;} } }
      if(cnt==k){ for(int i=0;i<k;i++){out[ns*k+i]=slip[i]; used_g[gm[slip[i]]&255]++;} dr[ns]=d; ns++; made++;
        for(int i=k-1;i>=0;i--){ for(int p=pos[i];p<m-1;p++)rest[p]=rest[p+1]; m--; } }
      else { for(int p=0;p<m-1;p++)rest[p]=rest[p+1]; m--; }
    }
  }
  return ns;
}
"""
_tmp = tempfile.mkdtemp()
open(os.path.join(_tmp, "g.c"), "w").write(CSRC)
subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-o", os.path.join(_tmp, "g.so"), os.path.join(_tmp, "g.c")], check=True)
LIB = ctypes.CDLL(os.path.join(_tmp, "g.so"))
LIB.group_day.restype = ctypes.c_int
IP = ctypes.POINTER(ctypes.c_int)


class Pool:
    def __init__(self, X):
        X = X.sort_values(["d", "rk"], kind="stable").reset_index(drop=True)
        self.X = X
        self.status = X.status.map({"W": 1, "L": 0}).fillna(-1).to_numpy(np.int8)
        game = np.where(X.game_id.notna(), X.game_id.astype(str), "solo~" + X.nk.astype(str))
        self.pl = pd.factorize(X.nk)[0].astype(np.int32)
        self.gm = np.zeros(len(X), np.int32)
        self.days, self.start = np.unique(X.d.to_numpy(str), return_index=True)
        self.end = np.append(self.start[1:], len(X))
        for a, b in zip(self.start, self.end):
            self.gm[a:b] = pd.factorize(game[a:b])[0]
        s = season_of(self.days)
        self.per = {"2024-25": s == "2024-25", "2025-26": s == "2025-26", "2026-27": s == "2026-27",
                    "VAL": (self.days >= "2026-02-01") & (self.days < "2026-07-01"), "all": np.ones(len(self.days), bool)}


def group(P, k, u=1, cap=0, gcap=0, draws=DRAWS, seed=11):
    S, DI, DR = [], [], []
    for di, (a, b) in enumerate(zip(P.start, P.end)):
        n = int(b - a)
        if n < k:
            continue
        pl = np.ascontiguousarray(P.pl[a:b])
        gm = np.ascontiguousarray(P.gm[a:b])
        mx = draws * (n * u // k + 1)
        out = np.zeros(mx * k, np.int32)
        dr = np.zeros(mx, np.int32)
        ns = LIB.group_day(n, pl.ctypes.data_as(IP), gm.ctypes.data_as(IP), u, k, draws, cap, gcap,
                           ctypes.c_uint64(seed * 100003 + di), out.ctypes.data_as(IP), dr.ctypes.data_as(IP))
        assert ns >= 0
        if ns:
            S.append(out[:ns * k].reshape(ns, k) + a)
            DR.append(dr[:ns].copy())
            DI.append(np.full(ns, di))
    if not S:
        return np.zeros((0, k), int), np.zeros(0, int), np.zeros(0, int)
    return np.concatenate(S), np.concatenate(DI), np.concatenate(DR)


PPW = {2: 3., 3: 6., 4: 10., 5: 20., 6: 37.5}
PPF = {2: {2: 2., 1: .5}, 3: {3: 3., 2: 1.}, 4: {4: 6., 3: 1.5}, 5: {5: 10., 4: 2., 3: .4}, 6: {6: 25., 5: 2., 4: .4}}
BTP = {2: 3., 3: 6., 4: 10., 5: 20., 6: 35.}
BTF = {2: {2: 2., 1: .5}, 3: {3: 3., 2: 1.}, 4: {4: 6., 3: 1.5}, 5: {5: 10., 4: 2., 3: .4}, 6: {6: 20., 5: 1.5, 4: 1.}}
BTPL = {2: 2.75, 3: 5.5, 4: 9., 5: 18., 6: 31.5}
BTFL = {2: {2: 1.75, 1: .5}, 3: {3: 2.75, 2: 1.}, 4: {4: 5.5, 3: 1.25}, 5: {5: 9., 4: 1.75, 3: .25}, 6: {6: 18., 5: 1.25, 4: 1.}}


def tabs(app, struct, k, table):
    """matrix T[live, hits] = multiple of stake."""
    T = np.zeros((7, 7))
    T[0, :] = T[1, :] = 1.
    if app == "prizepicks":
        pw, fl = PPW, PPF
        if table == "adj6":            # the one adjusted all-Under 6-pick quote of 2026-12-10
            pw, fl = dict(PPW), dict(PPF)
            pw[6] = 33.5
            fl[6] = {6: 20., 5: 2.25, 4: .4}
    elif table == "reduced":
        pw, fl = BTPL, BTFL
    else:
        pw, fl = BTP, BTF
    for r in range(2, k + 1):
        if struct == "power":
            T[r, r] = pw[r]
        else:
            if app == "prizepicks" and r == 2 and k >= 3:
                T[2, 2] = 3.          # a Flex cut to 2 legs pays as 2-pick Power
                continue
            for h, v in fl[r].items():
                T[r, h] = v
    return T


def pay(P, S, app, struct, table="std"):
    if not len(S):
        return np.zeros(0)
    st_ = P.status[S]
    live = (st_ >= 0).sum(1)
    hits = (st_ == 1).sum(1)
    return tabs(app, struct, S.shape[1], table)[live, hits]


def boot_ci(num, den, B=4000, seed=1):
    rng = np.random.default_rng(seed)
    n = len(num)
    if n < 3:
        return None, None
    r = np.empty(B)
    for s in range(0, B, 500):
        ix = rng.integers(0, n, (min(500, B - s), n))
        r[s:s + len(ix)] = num[ix].sum(1) / np.maximum(den[ix].sum(1), 1e-9)
    return float(np.quantile(r, .025) * 100), float(np.quantile(r, .975) * 100)


def summ(P, S, DI, DR, ret, stake, risk=False, draws=DRAWS):
    res = {}
    if not len(S):
        return res
    nd = len(P.days)
    pnl = np.bincount(DR * nd + DI, weights=ret - 1, minlength=draws * nd).reshape(draws, nd)
    cnt = np.bincount(DR * nd + DI, minlength=draws * nd).reshape(draws, nd).astype(float)
    for name, m in P.per.items():
        if not m.any() or cnt[:, m].sum() == 0:
            continue
        a, c = pnl[:, m], cnt[:, m]
        per = a.sum(1) / np.maximum(c.sum(1), 1) * 100
        dn, dd = a.mean(0), c.mean(0)
        lo, hi = boot_ci(dn, dd)
        act = dd > 0
        r = dict(roi=float(a.sum() / c.sum() * 100), lo=lo, hi=hi, p5=float(np.percentile(per, 5)), p95=float(np.percentile(per, 95)),
                 slips=float(c.sum(1).mean()), days=int(act.sum()), slips_day=float(c.sum(1).mean() / max(act.sum(), 1)))
        if risk:
            a1 = a[:, act] * stake
            cum = np.concatenate([np.zeros((draws, 1)), np.cumsum(a1, 1)], 1)
            mdd = (np.maximum.accumulate(cum, 1) - cum).max(1)
            best = np.zeros(draws)
            cur = np.zeros(draws)
            for t in range(a1.shape[1]):
                cur = np.where(a1[:, t] < 0, cur + 1, 0)
                best = np.maximum(best, cur)
            r.update(profit=float(a1.sum(1).mean()), staked=float(c.sum(1).mean() * stake), lose_pct=float((a1 < 0).mean() * 100),
                     streak_med=float(np.median(best)), streak_p95=float(np.percentile(best, 95)),
                     dd_med=float(np.median(mdd)), dd_p95=float(np.percentile(mdd, 95)))
        res[name] = r
    return res


def slip_grid(section, P, app, ks, u=1, cap=0, gcap=0, risk=False, **tag):
    for k in ks:
        S, DI, DR = group(P, k, u=u, cap=cap, gcap=gcap)
        for struct in ("power", "flex"):
            tables = ["std"] + (["reduced"] if app == "betr" and tag.get("side", "U") == "U" else []) + (["adj6"] if app == "prizepicks" and k == 6 else [])
            for table in tables:
                r = summ(P, S, DI, DR, pay(P, S, app, struct, table), STAKE[app], risk=risk)
                for per, v in r.items():
                    emit(section, app=app, struct=struct, k=k, table=table, period=per, u=u, **tag, **v)


# ===================================================================== selection and flat
def select(X, key, N, one=True):
    X = X[np.isfinite(X[key].to_numpy(float))]
    X = X.sort_values(["d", key, "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
    if one:
        X = X.drop_duplicates(["d", "nk"])
    X = X.assign(rk=X.groupby("d").cumcount() + 1)
    return X[X.rk <= N] if N else X


def per_mask(X, per):
    if per == "all":
        return X
    if per == "VAL":
        return X[(X.d >= "2026-02-01") & (X.d < "2026-07-01")]
    return X[X.season == per]


def flat(X, ci=False, be=BE):
    G = X[X.status.isin(["W", "L"])]
    if not len(G):
        return dict(n=0)
    w = (G.status == "W").to_numpy(float)
    r = dict(n=len(G), legs=len(X), days=int(G.d.nunique()), hit=float(w.mean()), roi=float((w.mean() / be - 1) * 100),
             tie_void=float(1 - len(G) / len(X)))
    if ci:
        day = pd.DataFrame({"d": G.d.to_numpy(), "p": w / be - 1, "n": 1.}).groupby("d").sum()
        r["lo"], r["hi"] = boot_ci(day.p.to_numpy(), day.n.to_numpy())
        v = day.p.to_numpy() - (r["roi"] / 100) * day.n.to_numpy()
        nd = len(day)
        r["se"] = float(np.sqrt((v ** 2).sum() * nd / max(nd - 1, 1)) / day.n.sum() * 100)
    return r


def flat_all(section, X, ci=True, periods=PERIODS, **tag):
    for per in periods:
        Y = per_mask(X, per)
        if len(Y):
            emit(section, period=per, **tag, **flat(Y, ci=ci))


def risk_flat(X, stake):
    G = X[X.status.isin(["W", "L"])]
    if not len(G):
        return {}
    day = pd.Series(((G.status == "W").to_numpy(float) / BE - 1) * stake, index=G.d.to_numpy()).groupby(level=0).sum()
    v = day.to_numpy()
    cum = np.concatenate([[0], np.cumsum(v)])
    s = best = 0
    for x in v:
        s = s + 1 if x < 0 else 0
        best = max(best, s)
    return dict(days=len(v), lose_pct=float((v < 0).mean() * 100), streak=best, dd=float((np.maximum.accumulate(cum) - cum).max()), profit=float(cum[-1]))


# ===================================================================== main
def load():
    cols = ("game_date::text d, app, player_id pid, name_key nk, prop, line, side, line_type ltype, is_alt, team, opp, game_id, p_mkt, n_books, "
            "late_capture, extract(epoch FROM snapshot_ts) snap, mins_to_tip")
    A = q(f"SELECT {cols} FROM nba_research.x2_legs WHERE app IN ('prizepicks','betr') AND playable IS NOT FALSE AND line_type<>'promo' "
          "AND player_id IS NOT NULL", "legs")
    S = q("SELECT game_date::text d, app, name_key nk, prop, line, side, status::text status, flags FROM nba_research.x2_settle_legs "
          "WHERE app IN ('prizepicks','betr')", "status")
    for f in (A, S):
        f["lk"] = lk(f.line)
    key = ["d", "app", "nk", "prop", "lk", "side"]
    A = A.merge(S.drop_duplicates(key)[key + ["status"]], on=key, how="left")
    A["status"] = A.status.fillna("N")
    A["alt"] = tb(A.is_alt)
    A["late"] = tb(A.late_capture)
    A["pid"] = A.pid.astype(int)
    A["season"] = season_of(A.d)
    st_ = q("SELECT game_date::text d, app, name_key nk, prop, line, side FROM nba_research.x2_strict_price WHERE lost AND app IN ('prizepicks','betr')", "strict")
    st_["lk"] = lk(st_.line)
    st_["lost"] = True
    A = A.merge(st_.drop_duplicates(key)[key + ["lost"]], on=key, how="left")
    A["priced"] = A.p_mkt.notna() & A.lost.isna()
    return A.sort_values(["d", "app", "nk", "prop", "line", "side", "ltype"], kind="stable").reset_index(drop=True)


def old_new(U):
    """prop existence per app from regular Under legs (>=100 rows in a season)."""
    c = U.groupby(["app", "prop", "season"]).size()
    have = {(a, p, s) for (a, p, s), n in c.items() if n >= 100}
    def cls(a, p):
        s = [x for x in S3 if (a, p, x) in have]
        first = 0 if a == "prizepicks" else 1
        if (a, p, "2024-25" if first == 0 else "2025-26") in have and (a == "betr" or (a, p, "2025-26") in have):
            return "old"
        if s == ["2026-27"]:
            return "new2627"
        return "mid"
    m = {(a, p): cls(a, p) for a, p in U[["app", "prop"]].drop_duplicates().itertuples(index=False)}
    emit("prop_class", classes={f"{a}|{p}": v for (a, p), v in m.items()})
    return [m[(a, p)] for a, p in zip(U.app, U.prop)]


def crosscheck(P_app):
    import research_x2_settle as SE
    rng = np.random.default_rng(3)
    for app in ("prizepicks", "betr"):
        bad = n = 0
        ex = []
        for _ in range(3000):
            k = int(rng.integers(2, 7))
            struct = "power" if rng.random() < .5 else "flex"
            stat = rng.choice(["W", "L", "V", "T"], k, p=[.53, .38, .05, .04])

            class Q:
                pass
            P = Q()
            P.status = np.array([{"W": 1, "L": 0}.get(s, -1) for s in stat], np.int8)
            legs = [{"status": s, "team": "T%d" % i, "game_id": "G%d" % i, "side": "less", "player": "p%d" % i, "line_type": "standard"} for i, s in enumerate(stat)]
            mixed = [dict(x, side="more" if i == 0 else "less") for i, x in enumerate(legs)]
            name = struct if app == "prizepicks" else {"power": "perfect", "flex": "dynamic"}[struct]
            # Betr: the imported code always uses the reduced table for all-Less, so the standard table is checked on mixed slips
            checks = (("conservative", "reduced", legs), ("conservative", "std", mixed)) if app == "betr" else (("conservative", "std", legs), ("central", "std", legs))
            for mode, table, lg in checks:
                if app == "betr" and table == "std" and stat[0] in ("V", "T"):
                    continue
                try:
                    theirs = SE.settle_slip(app, name, lg, mode=mode)
                except Exception as e:
                    ex.append(str(e)[:120])
                    continue
                mine = float(pay(P, np.arange(k)[None, :], app, struct, table)[0])
                n += 1
                if abs(mine - theirs) > .011:
                    bad += 1
                    if len(ex) < 6:
                        ex.append(dict(struct=struct, k=k, stat=stat.tolist(), mode=mode, mine=mine, theirs=theirs))
        emit("paycheck", app=app, n=n, mismatches=bad, examples=ex[:6])


def main():
    A = load()
    A = add_probs(A)
    flush()
    A = add_v2(A)
    flush()
    log("probs done")
    hp = q("SELECT d::text d, nk, prop, line, hp FROM nba_research.x2_betr_under_legs WHERE side='U'", "betrhp")
    hp["lk"] = lk(hp.line)
    hp = hp.drop_duplicates(["d", "nk", "prop", "lk"])
    A = A.merge(hp[["d", "nk", "prop", "lk", "hp"]].assign(app="betr", side="U"), on=["d", "app", "nk", "prop", "lk", "side"], how="left")
    crosscheck(A)
    reg = (A.ltype == "regular") & ~A.alt
    U = A[reg & (A.side == "U")].copy()
    U["cls"] = old_new(U)
    U["half"] = np.abs(U.line.astype(float) - np.round(U.line.astype(float))) > 1e-6
    # tie-aware score (the port study's construction): (1-P(tie))q + P(tie)c
    c = BE * 3 / 6
    for k_, pk, tk in (("tie", "p_core", "push_core"), ("tie_adj", "p_adj", "push")):
        U[k_] = (1 - U[tk]) * U[pk] + U[tk] * c
    O = A[reg & (A.side == "O")].copy()
    for k_ in ("p_core", "p_adj", "p_v2", "p_v2c"):
        O[k_] = 1 - O[k_]
    for app in ("prizepicks", "betr"):
        V = U[U.app == app]
        emit("universe", app=app, rows=V.groupby("season").size().to_dict(), cover_core=float(V.p_core.notna().mean()),
             cover_adj=float(V.p_adj.notna().mean()), cover_v2=float(V.p_v2.notna().mean()),
             cover_hp=float(V.hp.notna().mean()) if app == "betr" else None,
             base_hit={s: flat(V[V.season == s]) for s in S3 if (V.season == s).any()})

    KEYS = {"prizepicks": ["p_adj", "p_core", "p_v2", "p_v2c"], "betr": ["p_adj", "p_core", "p_v2", "p_v2c", "hp"]}
    VARS = {"prizepicks": ["W", "H", "C", "T"], "betr": ["W", "H", "C"]}

    def variant(app, key, var, N):
        V = U[U.app == app]
        if var == "H":
            return select(V[V.half], key, N)
        if var == "C":
            X = select(V, key, N)
            return X[X.half]
        if var == "T":
            return select(V, "tie" if key == "p_core" else "tie_adj", N)
        return select(V, key, N)

    # ---- A1/A2/A4: flat by ranking, line rule and depth
    for app in ("prizepicks", "betr"):
        for key in KEYS[app]:
            for var in VARS[app]:
                if var == "T" and key not in ("p_core", "p_adj"):
                    continue
                for N in (3, 5, 10, 15, 20, 30):
                    X = variant(app, key, var, N)
                    flat_all("flat", X, app=app, key=key, var=var, N=N, side="U")
        for key in ("p_adj", "p_core", "p_v2"):
            for N in (3, 5, 10, 20):
                flat_all("flat", select(O[O.app == app], key, N), app=app, key=key, var="W", N=N, side="O")
    flush()
    log("flat done")
    # random legs, same days, same count
    rng = np.random.default_rng(9)
    for app, N in (("prizepicks", 10), ("betr", 5)):
        V = U[(U.app == app) & np.isfinite(U.p_adj)]
        V = V.assign(r=rng.random(len(V))).sort_values(["d", "r"]).drop_duplicates(["d", "nk"])
        V = V[V.status.isin(["W", "L"])]
        real = select(U[U.app == app], "p_adj", N)
        for per in PERIODS:
            Y = per_mask(V, per)
            if not len(Y):
                continue
            tot = np.zeros(500)
            cnt = 0
            for d, v in (Y.status == "W").astype(float).groupby(Y.d):
                v = v.to_numpy()
                n = min(N, len(v))
                tot += v[np.argsort(rng.random((500, len(v))), 1)[:, :n]].sum(1)
                cnt += n
            r = (tot / cnt / BE - 1) * 100
            rr = flat(per_mask(real, per)).get("roi")
            emit("random_leg", app=app, N=N, period=per, mean=float(r.mean()), p95=float(np.percentile(r, 95)), real=rr, p=float((1 + (r >= rr).sum()) / 501))

    # ---- A3/B: prop mix
    for app, N0 in (("prizepicks", 10), ("betr", 5)):
        V = U[U.app == app]
        for key in KEYS[app]:
            for N in (N0, 2 * N0):
                sel = select(V, key, N)
                for cl, Y in sel.groupby("cls"):
                    flat_all("mix_within", Y, app=app, key=key, N=N, cls=cl)
                for pr_, Y in sel.groupby(sel.priced.map({True: "priced", False: "unpriced"})):
                    flat_all("priced_within", Y, app=app, key=key, N=N, cls=pr_)
                for lab, m in (("old_only", V.cls == "old"), ("new_only", V.cls != "old"), ("priced_only", V.priced), ("unpriced_only", ~V.priced),
                               ("old_half", (V.cls == "old") & V.half)):
                    flat_all("reranked", select(V[m], key, N), app=app, key=key, N=N, cls=lab)
                # by prop
                for p, Y in sel.groupby("prop"):
                    for per in ("2024-25", "2025-26", "2026-27", "all"):
                        Z = per_mask(Y, per)
                        if len(Z) and key in ("p_adj", "p_core"):
                            emit("by_prop", app=app, key=key, N=N, prop=p, cls=Z.cls.iloc[0], period=per, **flat(Z))
                for hl, Y in sel.groupby(sel.half.map({True: "half", False: "whole"})):
                    flat_all("half_whole", Y, app=app, key=key, N=N, cls=hl)
        # monthly decay, 2026-27
        V26 = V[V.season == "2026-27"].assign(m=lambda t: t.d.str[:7])
        V26 = V26.assign(hm=V26.m + np.where(V26.d.str[8:10].astype(int) <= 15, "a", "b"))
        for gk in ("m", "hm"):
            for (mm, cl), Y in V26.groupby([gk, "cls"]):
                g = Y[Y.status.isin(["W", "L"])]
                gap = (Y.line.astype(float) - Y.mu_adj) / np.maximum(Y.mu_adj, .5)
                emit("month_base", app=app, month=mm, cls=cl, n=len(g), hit=float((g.status == "W").mean()), p_adj=float(g.p_adj.mean()),
                     rel_line_minus_mean=float(gap.median()), legs_per_day=float(len(Y) / Y.d.nunique()))
            for key in ("p_adj", "p_core", "p_v2"):
                for N in (N0, 2 * N0):
                    sel = select(V26, key, N)
                    for (mm, cl), Y in sel.groupby([gk, "cls"]):
                        emit("month_sel", app=app, key=key, N=N, month=mm, cls=cl, p_pred=float(Y[key].mean()), **flat(Y))
                    for mm, Y in sel.groupby(gk):
                        emit("month_sel", app=app, key=key, N=N, month=mm, cls="all", p_pred=float(Y[key].mean()), share_new=float((Y.cls != "old").mean()), **flat(Y))
        # is LESS being withdrawn: share of regular lines with More only
        B = A[(A.app == app) & reg & (A.season == "2026-27")]
        g = B.groupby(["d", "nk", "prop", "lk"]).side.agg(lambda s: "".join(sorted(set(s))))
        g = g.reset_index()
        cl = V[["prop", "cls"]].drop_duplicates().set_index("prop").cls
        g["cls"] = g.prop.map(cl).fillna("none")
        g["m"] = g.d.str[:7]
        for (mm, c_), Y in g.groupby(["m", "cls"]):
            emit("less_offered", app=app, month=mm, cls=c_, lines=len(Y), more_only=float((Y.side == "O").mean()), both=float((Y.side == "OU").mean()))
    flush()
    log("mix done")

    # ---- A4/B: contamination, line type
    other = q("SELECT game_date::text d, name_key nk, prop, app, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) oline FROM nba_research.x2_legs "
              "WHERE app IN ('prizepicks','underdog','betr') AND side='U' AND line_type='regular' AND NOT coalesce(is_alt,false) AND playable IS NOT FALSE "
              "GROUP BY 1,2,3,4", "otherlines")
    gd = A[(A.ltype.isin(["goblin", "demon"]) | A.alt)][["d", "app", "nk", "prop", "lk", "ltype"]].drop_duplicates(["d", "app", "nk", "prop", "lk"])
    nreg = U.groupby(["d", "app", "nk", "prop"]).lk.nunique().rename("nreg").reset_index()
    for app, N in (("prizepicks", 10), ("prizepicks", 20), ("prizepicks", 30), ("betr", 5), ("betr", 10)):
        sel = select(U[U.app == app], "p_adj", N)
        j = sel.merge(gd.rename(columns={"ltype": "gd_lt"}), on=["d", "app", "nk", "prop", "lk"], how="left").merge(nreg, on=["d", "app", "nk", "prop"], how="left")
        o = other[other.app != app].groupby(["d", "nk", "prop"]).oline.median().reset_index()
        j = j.merge(o, on=["d", "nk", "prop"], how="left")
        far = (j.line.astype(float) - j.oline >= np.maximum(2.0, .2 * j.oline))
        for per in PERIODS:
            Y = per_mask(j, per)
            if not len(Y):
                continue
            f = far.loc[Y.index]
            emit("contam", app=app, N=N, period=per, legs=len(Y), not_regular=int((Y.ltype != "regular").sum()), alt=int(Y.alt.sum()),
                 also_goblin_demon_row=int(Y.gd_lt.notna().sum()), multi_regular_lines=int((Y.nreg > 1).sum()),
                 line_far_above_other_apps=int(f.sum()), has_other_app=int(Y.oline.notna().sum()), roi=flat(Y).get("roi"),
                 roi_without_far=flat(Y[~f]).get("roi"), roi_without_multi=flat(Y[~(Y.nreg > 1)]).get("roi"))
    flush()

    # ---- A5/A6/B: depth, concentration, weeks, flat risk
    for app, N0 in (("prizepicks", 10), ("betr", 5)):
        for key in ("p_adj", "p_core", "p_v2") + (("hp",) if app == "betr" else ()):
            for var in ("W", "H"):
                for N in ((10, 20) if app == "prizepicks" else (5, 10)):
                    sel = variant(app, key, var, N)
                    for per in PERIODS:
                        Y = per_mask(sel, per)
                        if not len(Y):
                            continue
                        G = Y[Y.status.isin(["W", "L"])]
                        pnl = pd.Series((G.status == "W").to_numpy(float) / BE - 1, index=G.index)
                        tp = pnl.groupby(G.nk).sum().nlargest(5)
                        td = pnl.groupby(G.d).sum().nlargest(5)
                        emit("drop", app=app, key=key, var=var, N=N, period=per, no_top5_players=flat(G[~G.nk.isin(tp.index)], ci=True),
                             no_best5_days=flat(G[~G.d.isin(td.index)], ci=True), no_late=flat(Y[~Y.late], ci=True),
                             games_day=float(Y.groupby("d").game_id.nunique().mean()), players=int(Y.nk.nunique()),
                             risk=risk_flat(Y, STAKE[app]))
                    if key == "p_adj" and var == "H":
                        wk = pd.to_datetime(sel.d) - pd.to_timedelta(pd.to_datetime(sel.d).dt.weekday, unit="D")
                        for w, Y in sel.groupby(wk.dt.strftime("%Y-%m-%d")):
                            emit("week", app=app, key=key, N=N, week=w, **flat(Y))
    flush()
    log("depth done")

    # ---- A7: timing and price
    for app, N in (("prizepicks", 10), ("prizepicks", 30), ("betr", 5)):
        for key in ("p_adj", "p_core", "p_v2"):
            sel = select(U[U.app == app], key, N)
            before = (sel.snap < sel.cut_at)
            for per in PERIODS:
                Y = per_mask(sel, per)
                if not len(Y):
                    continue
                b_ = before.loc[Y.index]
                lag = (Y.snap - Y.cut_at) / 60
                emit("timing", app=app, key=key, N=N, period=per, legs=len(Y), share_before_cut=float(b_[Y.cut_at.notna()].mean()),
                     median_min_after_cut=float(lag.median()), med_mins_to_tip=float(Y.mins_to_tip.median()), late_capture=float(Y.late.mean()),
                     priced=float(Y.priced.mean()), lost_under_strict=float(Y.lost.notna().mean()), roi_before=flat(Y[b_]).get("roi"),
                     n_before=flat(Y[b_]).get("n"), roi_after=flat(Y[~b_ & Y.cut_at.notna()]).get("roi"), n_after=flat(Y[~b_ & Y.cut_at.notna()]).get("n"))
            flat_all("after_cut_only", select(U[(U.app == app) & (U.snap >= U.cut_at)], key, N), app=app, key=key, N=N)
    at = q("SELECT game_date::text d, team, min(extract(epoch FROM report_ts)) rep FROM nba_research.x2_avail_team WHERE cut='atline' "
           "AND report_ts IS NOT NULL GROUP BY 1,2", "availteam")
    for app, N in (("prizepicks", 10), ("betr", 5)):
        sel = select(U[U.app == app], "p_adj", N).merge(at, on=["d", "team"], how="left")
        lag = (sel.rep - sel.snap) / 60
        for per in PERIODS:
            Y = per_mask(sel, per)
            if len(Y):
                l = lag.loc[Y.index]
                emit("avail_report", app=app, N=N, period=per, with_report=int(l.notna().sum()), after_snapshot=float((l > 0).mean()),
                     roi_excl_after=flat(Y[~(l > 0)]).get("roi"))
    # later capture: PrizePicks close board, and x2_timing_legs closing consensus
    try:
        import nba_names
        close = q("SELECT game_date::text d, market_key, player, line, side FROM nba_market.board_snapshots WHERE bookmaker='prizepicks' "
                  "AND snapshot_label='close' AND player IS NOT NULL AND market_key NOT LIKE '%alternate%' AND market_key NOT LIKE '%promo%'", "close")
        PM = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks",
              "turnovers": "turnovers", "blocks_steals": "stocks", "points_rebounds": "pts_reb", "points_assists": "pts_ast",
              "rebounds_assists": "reb_ast", "points_rebounds_assists": "pra"}

        def prop_of(mk):
            s = mk.replace("player_", "", 1)
            for suf in ("_q1", "_q2", "_q3", "_q4", "_h1", "_h2"):
                if s.endswith(suf):
                    return PM.get(s[:-3], s[:-3]) + suf
            return PM.get(s, s)
        nm = {p: nba_names.norm_name(p) for p in close.player.unique()}
        close["nk"] = close.player.map(nm)
        close["prop"] = close.market_key.map({m: prop_of(m) for m in close.market_key.unique()})
        close["u"] = close.side.astype(str).str.lower().str[0].isin(["u", "l"])
        close["line"] = close.line.astype(float)
        cg = close.groupby(["d", "nk", "prop"])
        anyl = cg.line.first()
        ul = close[close.u].groupby(["d", "nk", "prop"]).line.first()
        for N in (10, 30):
            sel = select(U[U.app == "prizepicks"], "p_adj", N)
            ix = pd.MultiIndex.from_frame(sel[["d", "nk", "prop"]])
            sel = sel.assign(cl=ul.reindex(ix).to_numpy(), any_=anyl.reindex(ix).to_numpy())
            for per in PERIODS:
                Y = per_mask(sel, per)
                if not len(Y):
                    continue
                have = Y.cl.notna()
                d_ = Y.cl - Y.line.astype(float)
                emit("near_tip", app="prizepicks", N=N, period=per, legs=len(Y), found_close_under=float(have.mean()),
                     prop_listed_but_no_less=float((Y.cl.isna() & Y.any_.notna()).mean()), gone=float(Y.any_.isna().mean()),
                     same_line=float((d_[have].abs() < 1e-6).mean()), moved_down=float((d_[have] < -1e-6).mean()), moved_up=float((d_[have] > 1e-6).mean()),
                     mean_move=float(d_[have].mean()), roi_same=flat(Y[have & (d_.abs() < 1e-6)]).get("roi"),
                     roi_down=flat(Y[have & (d_ < -1e-6)]).get("roi"), roi_up=flat(Y[have & (d_ > 1e-6)]).get("roi"),
                     roi_missing=flat(Y[~have]).get("roi"))
        tl = q("SELECT game_date::text d, app, pid, prop, line_w, line_c, mtt_c FROM nba_research.x2_timing_legs WHERE app='betr'", "timing_betr")
        tl = tl.drop_duplicates(["d", "pid", "prop"])
        sel = select(U[U.app == "betr"], "p_adj", 5).merge(tl[["d", "pid", "prop", "line_w", "line_c"]], on=["d", "pid", "prop"], how="left")
        for per in PERIODS:
            Y = per_mask(sel, per)
            if not len(Y):
                continue
            have = Y.line_c.notna()
            d_ = Y.line_c - Y.line.astype(float)
            emit("near_tip", app="betr", N=5, period=per, legs=len(Y), found_close_under=float(have.mean()), same_line=float((d_[have].abs() < 1e-6).mean()) if have.any() else None,
                 moved_down=float((d_[have] < -1e-6).mean()) if have.any() else None, moved_up=float((d_[have] > 1e-6).mean()) if have.any() else None)
    except Exception:
        emit("error", where="near_tip", tb=traceback.format_exc()[-900:])
    flush()
    log("timing done")

    # ---- slips: every structure, one leg per player and game, each leg once
    for app in ("prizepicks", "betr"):
        keys = ["p_adj", "p_core", "p_v2"] + (["hp"] if app == "betr" else [])
        for key in keys:
            for var in (["H", "W"] if app == "prizepicks" else ["W", "H"]):
                for N in ((10, 20) if app == "prizepicks" else (5, 10, 20)):
                    if N == 20 and key == "p_v2":
                        continue
                    P = Pool(variant(app, key, var, N))
                    slip_grid("slips", P, app, range(2, 7), key=key, var=var, N=N, side="U")
            flush()
            log("slips", app, key)
    for N in (5, 10):
        slip_grid("slips", Pool(select(O[O.app == "betr"], "p_adj", N)), "betr", range(2, 7), key="p_adj", var="W", N=N, side="O")
    # the published Flex-5 construction: top 30, each leg up to 2 times, at most 3 slips touching a game
    for key in ("p_core", "p_adj", "p_v2"):
        for var in ("H", "W", "C", "T"):
            if var == "T" and key == "p_v2":
                continue
            P = Pool(variant("prizepicks", key, var, 30))
            slip_grid("port5", P, "prizepicks", [5], u=2, gcap=3, key=key, var=var, N=30)
            slip_grid("port5_u1", Pool(variant("prizepicks", key, var, 20)), "prizepicks", [5], key=key, var=var, N=20)
    flush()
    log("port5 done")
    # risk at the owner's stakes, S slips a day, each leg once
    for app in ("prizepicks", "betr"):
        var = "H" if app == "prizepicks" else "W"
        for S in (3, 5, 10):
            for k in range(2, 7):
                P = Pool(variant(app, "p_adj", var, S * k))
                slip_grid("risk", P, app, [k], cap=S, risk=True, key="p_adj", var=var, N=S * k, S=S)
        flush()
        log("risk", app)
    emit("done", secs=time.time() - T0, draws=DRAWS)
    flush()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        emit("error", where="main", tb=traceback.format_exc()[-1500:])
        flush()
        raise
