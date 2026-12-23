#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 10, task: NEW TRAILINGS FROM ONLINE RESEARCH (player form vs THIS line).
Writes only nba_research.x_rank_lines (tag r10t). Nothing production is touched.
Online grounding (WebSearch 2026-12-22): steezanomics (8/10 clears -> 52.5% vs 57.0% needed; only 9/10, 10/10 reach price), koogaprops (L10 8+/10 NBA streak side hit 57.5% vs books 55.2%;
 3PM 8-10/10 hit 48.4% vs 57.8%), goatedbets (streak vanishes vs a moving line), darimarket (last-5 better than last-10 +2.9 pts NBA, same last-10 record), prizepicks-ml paper (L3 momentum underpriced, UNDER > OVER),
 fourthandvalue (pseudo-line floor/median framing, calibration slopes ~0.75-1.08 by market), betbank (hit rate CI wide).
Features, all strictly as-of (games strictly before the leg date), side-signed (success = side wins vs THIS leg line; push = miss):
  f5 f10 f20  trailing share of games clearing the leg line      fl5   all of last 5 clear (floor)     f10_90 f10>=.9 (9-10 of 10)
  z10  side-signed (mean10-line)/max(sd10,.5)                    med10 side-signed (median10-line)/max(sd10,.5)     st  current run of consecutive clears
  m3   side-signed (mean3-mean10)/max(sd10,.5) (L3 momentum)
Tests per app x season (25/26 = date<2026-08-01, 26/27 later): bucket tables (n, hit, mean hd, resid=hit-hd, leg ROI = mean(won*mult-1)), corr(won-hd, feature) with day-block bootstrap,
 and a selection test: among the day's K-top-N legs (K=hd*mult rank within app x day), compare leg ROI of  base | veto (drop f10<.5) | require (f10>=.8) | fl5 only | z10 tilt.
Env: APPS (default underdog,prizepicks,sleeper,fliff) TOPN (default 15)"""
import os, sys, math, collections, datetime as dt
import numpy as np, pandas as pd, psycopg

TAG = os.environ.get("TAG", "r10t"); APPS = os.environ.get("APPS", "underdog,prizepicks,sleeper,fliff").split(","); TOPN = int(os.environ.get("TOPN", "15"))
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
OUT = []


def tee(s):
    print(s, flush=True); OUT.append(s)


def flush():
    if not OUT: return
    with conn.transaction():
        for s in OUT: conn.execute("insert into nba_research.x_rank_lines(tag, ts, line) values (%s, now(), %s)", (TAG, s[:3900]))
    conn.commit(); OUT.clear()


STATS = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes_made": ("fg3m",), "steals": ("stl",), "blocks": ("blk",), "turnovers": ("tov",),
         "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast"), "stocks": ("stl", "blk")}
COLS = ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]
rows = conn.execute("""select replace(player_id,'nba_',''), game_date, pts, reb, ast, fg3m, stl, blk, tov from nba_stats.player_game_log
    where game_date>=date '2023-10-01' and coalesce("min",0)>0 order by 1,2""").fetchall()
GL = {}
tmp = collections.defaultdict(list)
for r in rows: tmp[r[0]].append(r)
for pid, rs in tmp.items():
    GL[pid] = (np.array([x[1].toordinal() for x in rs]), np.array([[float(v or 0) for v in x[2:]] for x in rs]))
tee(f"R10T|gamelog players={len(GL)} rows={len(rows)}")

fr = {}
for app in APPS:
    q = conn.execute("""select game_date, replace(player_id,'nba_',''), prop, side, line::float, hit_rate_d, mult::float, won from nba_research.x_rank_r8_legs
        where app=%s and line_type='regular' and won is not null and hit_rate_d is not null and mult is not null and game_date>=date '2025-10-01'""", (app,)).fetchall()
    df = pd.DataFrame(q, columns=["d", "pid", "prop", "side", "line", "hd", "mult", "won"])
    df = df[df.prop.isin(STATS)].copy()
    df["dn"] = [x.toordinal() for x in df.d]
    df["K"] = df.hd * df.mult
    df["rk"] = df.groupby("dn")["K"].rank(ascending=False, method="first")
    df = df[df.rk <= max(TOPN * 4, 60)].copy()                 # top-60 per day is the analysis pool (top-N sub-slices below)
    n = len(df); F = {k: np.full(n, np.nan) for k in ("f5", "f10", "f20", "fl5", "z10", "med10", "st", "m3")}
    pid = df.pid.values; prop = df.prop.values; side = df.side.values; line = df.line.values; dn = df.dn.values
    for i in range(n):
        g = GL.get(pid[i])
        if g is None: continue
        idx = int(np.searchsorted(g[0], dn[i], side="left"))          # games strictly before
        if idx < 8: continue
        cols = [COLS.index(c) for c in STATS[prop[i]]]
        v = g[1][:idx][:, cols].sum(axis=1)
        s = 1.0 if side[i] == "Over" else -1.0
        ok = (v > line[i]) if s > 0 else (v < line[i])
        w10 = v[-10:]; sd = max(float(np.std(w10)), .5)
        F["f5"][i] = ok[-5:].mean(); F["f10"][i] = ok[-10:].mean(); F["f20"][i] = ok[-20:].mean() if idx >= 15 else np.nan
        F["fl5"][i] = float(ok[-5:].all()); F["z10"][i] = s * (w10.mean() - line[i]) / sd; F["med10"][i] = s * (np.median(w10) - line[i]) / sd
        F["m3"][i] = s * (v[-3:].mean() - w10.mean()) / sd
        k = 0
        for b in ok[::-1]:
            if b: k += 1
            else: break
        F["st"][i] = k
    for k, a in F.items(): df[k] = a
    df["season"] = np.where(df.dn < dt.date(2026, 8, 1).toordinal(), "25/26", "26/27")
    df["roi"] = df.won * df.mult - 1.0
    fr[app] = df
    tee(f"R10T|{app}|pool legs={n} with features={int(np.isfinite(df.f10).sum())} 25/26={int((df.season=='25/26').sum())} 26/27={int((df.season=='26/27').sum())}")
    flush()


def bk(x, edges): return pd.cut(x, edges, include_lowest=True, right=True)


def stats(d):
    return f"n={len(d)} hit={d.won.mean():.3f} hd={d.hd.mean():.3f} resid={d.won.mean()-d.hd.mean():+.3f} legROI={100*d.roi.mean():+.1f}"


def blockboot(d, f, reps=300, seed=7):
    """day-block bootstrap corr(won-hd, f)"""
    rng = np.random.default_rng(seed); days = d.dn.unique(); grp = {k: v for k, v in d.groupby("dn")}
    y = (d.won - d.hd).values; x = f.values
    def c(yy, xx): return np.corrcoef(yy, xx)[0, 1] if len(yy) > 30 and np.std(xx) > 0 else np.nan
    pt = c(y, x); bs = []
    for _ in range(reps):
        pick = rng.choice(days, len(days)); parts = [grp[k] for k in pick]
        dd = pd.concat(parts); bs.append(c((dd.won - dd.hd).values, dd[f.name].values))
    bs = np.array([b for b in bs if np.isfinite(b)])
    return pt, (np.percentile(bs, 5), np.percentile(bs, 95)) if len(bs) else (np.nan, np.nan)


for app, df in fr.items():
    df = df[np.isfinite(df.f10)]
    for sea in ("25/26", "26/27", "both"):
        d = df if sea == "both" else df[df.season == sea]
        if len(d) < 200: continue
        tee(f"R10T|{app}|{sea}|ALL pool|{stats(d)}")
        tops = d[d.rk <= TOPN]
        tee(f"R10T|{app}|{sea}|K-top{TOPN}|{stats(tops)}")
        for nm, pool in (("pool", d), (f"top{TOPN}", tops)):
            for feat, edges in (("f10", [-.01, .3, .5, .7, .8, .89, 1.0]), ("f5", [-.01, .2, .4, .6, .8, 1.0]), ("f20", [-.01, .3, .5, .7, .85, 1.0])):
                for b, g in pool.groupby(bk(pool[feat], edges), observed=True):
                    if len(g) >= 30: tee(f"R10T|{app}|{sea}|{nm}|bucket {feat} {b}|{stats(g)}")
            g = pool[pool.fl5 == 1]
            if len(g) >= 30: tee(f"R10T|{app}|{sea}|{nm}|floor5 (all 5 clear)|{stats(g)}")
            for lo in (.9, 1.0):
                g = pool[pool.f10 >= lo - 1e-9]
                if len(g) >= 20: tee(f"R10T|{app}|{sea}|{nm}|f10>={lo}|{stats(g)}")
            g = pool[(pool.f10 >= .9) & (pool.f5 >= 1)]
            if len(g) >= 20: tee(f"R10T|{app}|{sea}|{nm}|f10>=.9 & f5=1|{stats(g)}")
            for st_lo in (5, 8):
                g = pool[pool.st >= st_lo]
                if len(g) >= 20: tee(f"R10T|{app}|{sea}|{nm}|streak>={st_lo}|{stats(g)}")
        # correlations
        for feat in ("f5", "f10", "f20", "z10", "med10", "m3", "st"):
            x = d[feat]; pt, ci = blockboot(d.assign(**{feat: x}), x, reps=150)
            tee(f"R10T|{app}|{sea}|CORR pool corr(won-hd,{feat})={pt:+.4f} 90%CI [{ci[0]:+.4f},{ci[1]:+.4f}]")
        # side split of f10 >= .9
        for sd_ in ("Over", "Under"):
            g = d[(d.side == sd_) & (d.f10 >= .9)]
            if len(g) >= 20: tee(f"R10T|{app}|{sea}|pool|{sd_} f10>=.9|{stats(g)}")
    # selection test per day
    for sea in ("25/26", "26/27"):
        d = df[df.season == sea]
        if len(d) < 200: continue
        for N in (3, 5, 10, TOPN):
            base = d[d.rk <= N]
            variants = {"base": base, "veto f10<.5": base[base.f10 >= .5], "require f10>=.8": base[base.f10 >= .8], "require f5=1": base[base.fl5 == 1],
                        "veto z10<0": base[base.z10 >= 0], "veto f20<.4 or f10<.4": base[(base.f10 >= .4) & (base.f20.fillna(.5) >= .4)]}
            # z10 tilt: re-pick top-N by K * exp(0.15*z10) within day
            t = d.copy(); t["K2"] = t.K * np.exp(.15 * t.z10.clip(-3, 3)); t["rk2"] = t.groupby("dn")["K2"].rank(ascending=False, method="first")
            variants["tilt z10 re-rank"] = t[t.rk2 <= N]
            for nm, g in variants.items():
                if len(g) >= 30: tee(f"R10T|{app}|{sea}|SELECT N={N}|{nm}|{stats(g)}")
    flush()
tee("R10T|DONE")
flush()
