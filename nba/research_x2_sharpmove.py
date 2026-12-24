#!/usr/bin/env python3
"""
X2 SHARPMOVE: the books' de-vigged probability / main line moves between the WINDOW and CLOSE captures while the pick'em app's
line does not; bet the direction of the books' move at the app line offered at CLOSE.
Reads nba_market.board_snapshots (labels window, close), nba_stats logs (research_x2_legs_build.Logs). No API calls.
Writes ONLY nba_research.x2_sharpmove_out and nba_research.x2_sharpmove_legs, when X2_WRITE=1.
As-of: the decision uses only rows stamped at the window and close captures of the leg's own event, both before tip.
Env: X2_FROM X2_TO (sample), X2_WRITE=1, X2_RUN (tag), X2_PERM (placebo draws, default 300).
"""
import json
import os
import time
from datetime import date, timedelta

import numpy as np
import pandas as pd
import psycopg

import nba_names as NN
import research_x2_legs_build as B
import research_x2_pricing as PR

T0 = time.time()
BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "bovada", "betonlineag", "fanatics", "pinnacle"]
APPS_RAW = ["prizepicks", "underdog", "betr_us_dfs"]
PROPS = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes_made": ("fg3m",), "steals": ("stl",),
         "blocks": ("blk",), "turnovers": ("tov",), "stocks": ("stl", "blk"), "pts_reb": ("pts", "reb"),
         "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast"), "pra": ("pts", "reb", "ast")}
MK = {"player_" + k: v for k, v in B.PROP.items() if v in PROPS}
FAM = {"points": "points", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo", "reb_ast": "combo", "rebounds": "rebounds",
       "assists": "assists"}
STRUCT = {"prizepicks": ("prizepicks", "power"), "underdog": ("underdog", "standard"), "underdog_incl_default": ("underdog", "standard"),
          "betr": ("betr", "perfect")}
APPS = list(STRUCT)
DEC137 = 1 + 100 / 137
PERM = int(os.environ.get("X2_PERM", "300"))
RUN = os.environ.get("X2_RUN", "all")


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def season(d):
    return "2024-25" if d < date(2025, 9, 1) else "2025-26"


def be(app, n):
    a, s = STRUCT[app]
    return PR.breakeven(a, s, n)


BE_MAIN = {a: be(a, 3) for a in APPS}                     # headline: 3-pick all-or-nothing on every app
BE_ALL = {"prizepicks": {"power2": PR.breakeven("pp", "power", 2), "power3": PR.breakeven("pp", "power", 3),
                         "flex4": PR.breakeven("pp", "flex", 4), "flex5": PR.breakeven("pp", "flex", 5), "flex6": PR.breakeven("pp", "flex", 6)},
          "underdog": {"std2": PR.breakeven("ud", "standard", 2), "std3": PR.breakeven("ud", "standard", 3),
                       "flex3": PR.breakeven("ud", "flex", 3), "flex5": PR.breakeven("ud", "flex", 5), "old_2pick_3x": 3 ** -0.5},
          "betr": {"perfect2": PR.breakeven("betr", "perfect", 2), "perfect3": PR.breakeven("betr", "perfect", 3),
                   "dynamic5": PR.breakeven("betr", "dynamic", 5)}}


# ------------------------------------------------------------------ build
KE = ["game_date", "event_id", "prop", "nk"]


def implied(price):
    p = price.astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return pd.Series(np.where(p > 0, 100 / (p + 100), np.where(p < 0, -p / (-p + 100), np.nan)), index=price.index)


def build_chunk(conn, a, b, nkc):
    df = B.q(conn, """SELECT game_date, event_id, snapshot_label label, bookmaker book, market_key, player, side, line::float8 line,
                             price::float8 price, multiplier::float8 mult, snapshot_ts, commence_time
                      FROM nba_market.board_snapshots
                      WHERE game_date BETWEEN %s AND %s AND bookmaker = ANY(%s) AND snapshot_label IN ('window','close')
                        AND market_key = ANY(%s) AND line IS NOT NULL AND line >= 0 AND length(event_id) = 32""",
             (a, b, BOOKS + APPS_RAW, list(MK) + [k + "_alternate" for k in MK]))
    if not len(df):
        return None
    df = df[df.snapshot_ts.notna() & df.commence_time.notna()]
    df = df[df.snapshot_ts < df.commence_time].copy()
    df["alt"] = df.market_key.str.endswith("_alternate")
    df["prop"] = df.market_key.str.replace("_alternate", "", regex=False).map(MK)
    for p in df.player.unique():
        if p not in nkc:
            nkc[p] = NN.norm_name(p)
    df["nk"] = df.player.map(nkc)
    df["s"] = np.where(df.side.astype(str).str.lower().str[0] == "o", "o", "u")
    # event level capture times: both captures must exist, close at least 15 min after window
    evt = df.groupby(["game_date", "event_id", "label"]).agg(ts=("snapshot_ts", "max"), tip=("commence_time", "min")).reset_index()
    ev = evt[evt.label == "window"].merge(evt[evt.label == "close"], on=["game_date", "event_id"], suffixes=("0", "1"))
    ev = ev[(ev.ts1 - ev.ts0) >= pd.Timedelta(minutes=15)]
    ev = ev.assign(gap=(ev.ts1 - ev.ts0).dt.total_seconds() / 60, mtt1=(ev.tip1 - ev.ts1).dt.total_seconds() / 60,
                   mtt0=(ev.tip0 - ev.ts0).dt.total_seconds() / 60)
    ev = ev[["game_date", "event_id", "ts1", "gap", "mtt0", "mtt1"]]
    df = df.merge(ev[["game_date", "event_id"]], on=["game_date", "event_id"])
    if not len(df):
        return None

    # ---- books: two-way devig per (book, line, label)
    bk = df[df.book.isin(BOOKS)].copy()
    bk["ip"] = implied(bk.price)
    bk = bk[bk.ip.notna()]
    K = KE + ["label", "book", "line"]
    bk = bk.sort_values("alt").drop_duplicates(K + ["s"])            # base market wins over alternate
    o = bk[bk.s == "o"][K + ["ip", "alt"]]
    u = bk[bk.s == "u"][K + ["ip"]]
    w = o.merge(u, on=K, suffixes=("_o", "_u"))
    w = w[(w.ip_o + w.ip_u).between(0.98, 1.20)]                     # reject crossed / non-matching pairs
    w["p"] = w.ip_o / (w.ip_o + w.ip_u)
    # book main line
    m = w[~w.alt].copy()
    m["bal"] = (m.p - 0.5).abs()
    m = m.sort_values("bal").drop_duplicates(KE + ["label", "book"])
    m0 = m[m.label == "window"][KE + ["book", "line"]].rename(columns={"line": "bl0"})
    m1 = m[m.label == "close"][KE + ["book", "line"]].rename(columns={"line": "bl1"})
    ml = m0.merge(m1, on=KE + ["book"])
    ml["sh"] = ml.bl1 - ml.bl0

    # ---- apps: main line per label
    d = df[~df.book.isin(BOOKS)].copy()
    d["app"] = d.book.replace({"betr_us_dfs": "betr"})
    d = d[(d.app == "underdog") | ~d.alt]                            # PrizePicks goblins / demons and Betr alternates never count
    ud = d.app == "underdog"
    mu = d["mult"].astype(float)
    mu = mu.where(~(ud & mu.isna() & (d.price == -137)), 1.0)
    dec = pd.Series(np.where(d.price > 0, 1 + d.price / 100, 1 + 100 / (-d.price)), index=d.index)
    mu = mu.where(~(ud & mu.isna()), (dec / DEC137).round(3))
    mu = mu.where(ud, 1.0)
    d["mult"] = mu
    d["dflt"] = ud & ~d.alt & (d["mult"] == 1.0) & (d.price == -137)
    d = d[d["mult"].between(0.75, 1.25)]
    KA = KE + ["app", "label"]
    d = d.sort_values("alt").drop_duplicates(KA + ["line", "s"])
    g = d.groupby(KA + ["line"]).agg(alt=("alt", "min"), ns=("s", "size"), dflt=("dflt", "max")).reset_index()
    for side in ("o", "u"):
        g = g.merge(d[d.s == side][KA + ["line", "mult"]].rename(columns={"mult": "mu_" + side}), on=KA + ["line"], how="left")
    g["bal"] = (g.mu_o.fillna(9) - 1).abs() + (g.mu_u.fillna(9) - 1).abs()
    g = g.sort_values(["alt", "ns", "bal", "line"], ascending=[True, False, True, True]).drop_duplicates(KA)
    a0 = g[g.label == "window"][KE + ["app", "line", "mu_o", "mu_u"]].rename(columns={"line": "l0", "mu_o": "mo0", "mu_u": "mu0"})
    a1 = g[g.label == "close"][KE + ["app", "line", "mu_o", "mu_u", "dflt"]].rename(columns={"line": "l1", "mu_o": "mo1", "mu_u": "mu1"})
    x = a0.merge(a1, on=KE + ["app"], how="left")                    # keeps legs whose line is gone at close
    if not len(x):
        return None
    x["lid"] = np.arange(len(x))

    # ---- probability move at the app's line (close line if offered, else window line), paired books only
    x["ref"] = x.l1.fillna(x.l0)
    w0 = w[w.label == "window"][KE + ["book", "line", "p"]].rename(columns={"line": "ref", "p": "p0"})
    w1 = w[w.label == "close"][KE + ["book", "line", "p"]].rename(columns={"line": "ref", "p": "p1"})
    j = x[["lid", "ref"] + KE].merge(w1, on=KE + ["ref"])
    fair = j.groupby("lid").agg(fair=("p1", "mean"), nfair=("p1", "size"))
    j = j.merge(w0, on=KE + ["ref", "book"])
    j["dp"] = j.p1 - j.p0
    agg = j.groupby("lid").agg(dp=("dp", "mean"), nb=("dp", "size"))
    agg["up2"] = j[j.dp >= 0.02].groupby("lid").size()
    agg["dn2"] = j[j.dp <= -0.02].groupby("lid").size()
    for bkn, col in (("draftkings", "dp_dk"), ("fanduel", "dp_fd")):
        agg[col] = j[j.book == bkn].set_index("lid").dp
    agg["dp_dkfd"] = j[j.book.isin(["draftkings", "fanduel"])].groupby("lid").dp.mean()
    for bkn in BOOKS[:8]:
        agg["no_" + bkn] = j[j.book != bkn].groupby("lid").dp.mean()
    x = x.join(agg, on="lid").join(fair, on="lid")
    # main-line shift, paired books
    k = x[["lid"] + KE].merge(ml, on=KE)
    s = k.groupby("lid").agg(sh=("sh", "mean"), nl=("sh", "size"))
    s["lup"] = k[k.sh >= 0.5].groupby("lid").size()
    s["ldn"] = k[k.sh <= -0.5].groupby("lid").size()
    for bkn in BOOKS[:8]:
        s["shno_" + bkn] = k[k.book != bkn].groupby("lid").sh.mean()
    x = x.join(s, on="lid")
    for c in ("up2", "dn2", "lup", "ldn"):
        x[c] = x[c].fillna(0).astype(int)
    x = x.merge(ev, on=["game_date", "event_id"])
    return x.drop(columns=["lid", "ref"])


def grade(x, L):
    ids = {}
    for gd, k in set(zip(x.game_date, x.nk)):
        ids[(gd, k)] = L.resolve(k, B.season_of(gd))
    x["pid"] = [ids[(d, k)] for d, k in zip(x.game_date, x.nk)]
    x = x[x.pid.notna()].copy()
    x["pid"] = x.pid.astype(int)
    stat, team = [], []
    for gd, pid, prop in zip(x.game_date, x.pid, x["prop"]):
        r = L.rec.get((pid, gd))
        stat.append(float(sum(r[c.upper()] for c in PROPS[prop])) if r is not None and r["played"] else np.nan)
        team.append((r["team"] if r is not None else L.last_team(pid, gd)) or f"?{pid}")
    x["stat"], x["team"] = stat, team
    return x[x.game_date.isin(L.dates)]


# ------------------------------------------------------------------ rules: name -> direction (+1 over, -1 under, 0 no bet)
def sgn(v, thr):
    v = v.to_numpy(float)
    return np.where(v >= thr - 1e-9, 1, np.where(v <= -thr + 1e-9, -1, 0))


def rules(z):
    same = (z.l1 - z.l0).abs().to_numpy() < 1e-6
    sh = z.sh.fillna(0).to_numpy(float)
    moved = z.l1.notna().to_numpy() & ~same
    am = np.where(moved, (z.l1 - z.l0).fillna(0).to_numpy(float), 0.0)
    R = {}
    for t in (2, 3, 5):
        R[f"PROB{t}"] = sgn(z.dp, t / 100) * same
    for nb in (2, 3, 4):
        R[f"PROB3_{nb}books"] = sgn(z.dp, .03) * same * (z.nb.fillna(0).to_numpy() >= nb)
    R["AGREE2"] = np.where((z.up2 >= 2) & (z.dn2 == 0), 1, np.where((z.dn2 >= 2) & (z.up2 == 0), -1, 0)) * same
    R["AGREE3"] = np.where((z.up2 >= 3) & (z.dn2 == 0), 1, np.where((z.dn2 >= 3) & (z.up2 == 0), -1, 0)) * same
    R["DKFD3"] = sgn(z.dp_dkfd, .03) * same
    R["DKonly3"] = sgn(z.dp_dk, .03) * same
    R["FDonly3"] = sgn(z.dp_fd, .03) * same
    for t in (0.25, 0.5, 1.0):
        R[f"LINE{t}"] = sgn(z.sh, t) * same
    R["LINE0.5_2books"] = sgn(z.sh, .5) * same * np.where(sh > 0, z.lup >= 2, z.ldn >= 2)
    R["PROB3_or_LINE0.5"] = np.sign(R["PROB3"] + sgn(z.sh, .5) * same)
    for t in (0.5, 1.0):
        sg = np.sign(sh)
        lag = moved & (np.abs(sh) - am * sg >= t - 1e-9) & (sg != 0)
        R[f"APPLAG{t}"] = (sg * lag).astype(int)
    dp = z.dp.fillna(9).to_numpy(float)
    R["MIRROR_app_moved_books_quiet"] = np.where(moved & (np.abs(z.sh.fillna(9).to_numpy(float)) < 0.25) & (np.abs(dp) < 0.01), -np.sign(am), 0)
    for bkn in BOOKS[:8]:
        R[f"PROB3_without_{bkn}"] = sgn(z["no_" + bkn], .03) * same
        R[f"LINE0.5_without_{bkn}"] = sgn(z["shno_" + bkn], .5) * same
    quiet = same & (np.abs(dp) < 0.01) & (np.abs(z.sh.fillna(0).to_numpy(float)) < 1e-9)
    return {k: np.asarray(v).astype(int) for k, v in R.items()}, quiet, same


# ------------------------------------------------------------------ analysis
RNG = np.random.default_rng(5)


def boot(days, cols, nb=2000):
    """day-block bootstrap of ratio-of-sums means; cols = list of value arrays (same rows)."""
    u, inv = np.unique(days, return_inverse=True)
    n = np.bincount(inv).astype(float)
    S = np.stack([np.bincount(inv, weights=c) for c in cols])
    if len(u) < 3:
        return [(None, None)] * len(cols)
    W = RNG.multinomial(len(u), np.full(len(u), 1 / len(u)), size=nb).astype(float)
    den = W @ n
    out = []
    for s in S:
        v = (W @ s) / den
        out.append((float(np.quantile(v, .025)), float(np.quantile(v, .975))))
    return out


def leg_eval(z, direction, app, quiet_tab, level_tab):
    """z: one app, all legs; direction aligned. returns frame of graded bets."""
    i = np.flatnonzero(direction != 0)
    y = z.iloc[i]
    dr = direction[i]
    line = y.l1.to_numpy(float)
    stat = y.stat.to_numpy(float)
    mult = np.where(dr > 0, y.mo1.to_numpy(float), y.mu1.to_numpy(float))
    ok = np.isfinite(stat) & np.isfinite(mult) & (np.abs(stat - line) > 1e-6)
    y, dr, line, stat, mult = y[ok], dr[ok], line[ok], stat[ok], mult[ok]
    won = ((stat - line) * dr > 0).astype(float)
    fair = np.where(dr > 0, y.fair.to_numpy(float), 1 - y.fair.to_numpy(float))
    r = pd.DataFrame({"d": y.game_date.values, "side": np.where(dr > 0, "O", "U"), "prop": y["prop"].values, "won": won, "mult": mult,
                      "fair": fair, "bev": BE_MAIN[app] / mult, "mtt1": y.mtt1.values, "gap": y.gap.values, "nb": y.nb.values,
                      "dp": y.dp.values, "sh": y.sh.values, "idx": y.index.values})
    r["ret"] = r.won / r.bev - 1
    q = quiet_tab.reindex(pd.MultiIndex.from_arrays([r.d, r.side])).to_numpy()
    r["exq"] = r.won - q
    lv = level_tab.reindex((r.fair * 50).round()).to_numpy()
    r["exl"] = r.won - lv
    return r


def summarize(r, scope_days, extra=None):
    n = len(r)
    if not n:
        return None
    days = r.d.to_numpy()
    exq, exf, exl = r.exq.fillna(0).to_numpy(), (r.won - r.fair).fillna(0).to_numpy(), r.exl.fillna(0).to_numpy()
    ci = boot(days, [r.won.to_numpy(), r.ret.to_numpy(), exq, exf, exl])
    o = dict(n=n, days=int(r.d.nunique()), legs_per_day=round(n / max(scope_days, 1), 2), hit=r.won.mean(), be=r.bev.mean(),
             mult=r["mult"].mean(), hit_lo=ci[0][0], hit_hi=ci[0][1], roi=r.ret.mean(), roi_lo=ci[1][0], roi_hi=ci[1][1],
             ex_quiet=r.exq.mean(), exq_lo=ci[2][0], exq_hi=ci[2][1], fair=r.fair.mean(),
             ex_fair=(r.won - r.fair).mean(), exf_lo=ci[3][0], exf_hi=ci[3][1], ex_level=r.exl.mean(), exl_lo=ci[4][0], exl_hi=ci[4][1])
    if extra:
        o.update(extra)
    return {k: (None if v is None or (isinstance(v, (float, np.floating)) and not np.isfinite(v)) else
                (float(v) if isinstance(v, np.floating) else v)) for k, v in o.items()}


def slips(r, z, app, size, same_capture, scope_days):
    a, st = STRUCT[app]
    y = r.assign(game=z.event_id.reindex(r.idx).values, team=z.team.reindex(r.idx).values, pid=z.pid.reindex(r.idx).values,
                 cap=z.ts1.reindex(r.idx).values, strength=r.dp.abs().fillna(0).values)
    out = []
    for d_, day in y.groupby("d", sort=True):
        used = set()
        slots = day.groupby(day.cap.dt.floor("5min")) if same_capture else [(0, day)]
        for _k, slot in slots:
            slot = slot.sort_values(["strength", "pid"], ascending=[False, True])
            while True:
                cur, games, teams = [], set(), set()
                for c in slot.itertuples():
                    if c.pid in used or c.game in games or c.team in teams or any(c.pid == q.pid for q in cur):
                        continue
                    cur.append(c)
                    games.add(c.game)
                    teams.add(c.team)
                    if len(cur) == size:
                        break
                if len(cur) < size:
                    break
                legs = [{"line_type": "standard", "mult": float(c.mult), "side": "over" if c.side == "O" else "under",
                         "game_id": c.game, "team": c.team, "player": c.pid} for c in cur]
                out.append((d_, PR.slip_payout(a, st, legs, ["hit" if c.won else "miss" for c in cur])))
                used |= {c.pid for c in cur}
    if not out:
        return {"n": 0}
    s = pd.DataFrame(out, columns=["d", "pay"])
    pl = (s.pay - 1).groupby(s.d).sum()
    cum = pl.cumsum().to_numpy()
    dd = float((np.maximum.accumulate(np.maximum(cum, 0)) - cum).max())
    streak = best = dry = bd = 0
    for v in pl:
        streak = streak + 1 if v < 0 else 0
        best = max(best, streak)
    for v in s.groupby("d").pay.max():
        dry = dry + 1 if v <= 1 else 0
        bd = max(bd, dry)
    ci = boot(s.d.to_numpy(), [(s.pay - 1).to_numpy()])[0]
    return dict(n=len(s), days=int(s.d.nunique()), slips_per_day=round(len(s) / max(scope_days, 1), 3), win=float((s.pay > 1).mean()),
                roi=float((s.pay - 1).mean()), roi_lo=ci[0], roi_hi=ci[1], losing_days=int((pl < 0).sum()), lose_streak=best,
                max_dd=dd, drought=bd, profit_units=float((s.pay - 1).sum()))


def analyse(t, out):
    for app in APPS:
        if app == "underdog":
            z = t[(t.app == "underdog") & (t.dflt != True)]  # noqa: E712
        elif app == "underdog_incl_default":
            z = t[t.app == "underdog"]
        else:
            z = t[t.app == app]
        if not len(z):
            continue
        for seas in sorted(z.season.unique()) + ["pooled"]:
            s = z if seas == "pooled" else z[z.season == seas]
            s = s.reset_index(drop=True)
            scope_days = s.game_date.nunique()
            R, quiet, same = rules(s)
            # quiet controls: hit rate by (date, side) over quiet legs, and by fair-p bucket
            q = s[quiet & np.isfinite(s.stat) & (np.abs(s.stat - s.l1) > 1e-6)]
            over = (q.stat > q.l1).astype(float)
            qo = over.groupby(q.game_date).mean()
            quiet_tab = pd.concat([pd.Series(qo.values, index=pd.MultiIndex.from_arrays([qo.index, ["O"] * len(qo)])),
                                   pd.Series(1 - qo.values, index=pd.MultiIndex.from_arrays([qo.index, ["U"] * len(qo)]))]).sort_index()
            qq = q[q.fair.notna()]
            qov = (qq.stat > qq.l1).astype(float)
            lv = pd.DataFrame({"k": np.concatenate([(qq.fair * 50).round(), ((1 - qq.fair) * 50).round()]),
                               "w": np.concatenate([qov, 1 - qov])})
            level_tab = lv.groupby("k").w.mean()
            # funnel: what happens to app lines when the books move
            nbm = s.dp.abs() >= .03
            out.append(("funnel", app, seas, "books_prob_move3", "all", dict(
                legs=int(len(s)), days=int(scope_days), two_snap_books=int(s.nb.notna().sum()), quiet=int(quiet.sum()),
                moved3=int(nbm.sum()), app_same=int((nbm & same).sum()), app_moved=int((nbm & ~same & s.l1.notna()).sum()),
                app_gone=int((nbm & s.l1.isna()).sum()), app_same_share_all=float(same.mean()),
                mtt1_med=float(s.mtt1.median()), gap_med=float(s.gap.median()), mtt0_med=float(s.mtt0.median()))))
            out.append(("control", app, seas, "quiet_over_hit", "all", dict(n=int(len(q)), over_hit=float(over.mean()) if len(q) else None)))
            # placebo: shuffle the over-outcome among app-unchanged legs inside (date, prop)
            gm = same & np.isfinite(s.stat.to_numpy()) & (np.abs(s.stat - s.l1).to_numpy() > 1e-6)
            pool = np.flatnonzero(gm)
            codes = s.iloc[pool].groupby(["game_date", "prop"], sort=False).ngroup().to_numpy()
            order = np.argsort(codes, kind="stable")
            pool, codes = pool[order], codes[order]
            ov = (s.stat.to_numpy()[pool] > s.l1.to_numpy()[pool]).astype(float)
            mo, mu = s.mo1.to_numpy(float)[pool], s.mu1.to_numpy(float)[pool]
            prep = {}
            for name, dr in R.items():
                if name.startswith(("APPLAG", "MIRROR")):
                    continue
                d = dr[pool]
                mult = np.where(d > 0, mo, mu)
                sel = (d != 0) & np.isfinite(mult)
                if sel.sum():
                    prep[name] = (sel, d[sel] > 0, mult[sel])
            pl = {k: [] for k in prep}
            for _ in range(PERM):
                sh_ov = ov[np.lexsort((RNG.random(len(codes)), codes))]
                for name, (sel, isover, mult) in prep.items():
                    v = sh_ov[sel]
                    w = np.where(isover, v, 1 - v)
                    pl[name].append((w.mean(), (w * mult / BE_MAIN[app] - 1).mean()))
            for name, dr in R.items():
                r = leg_eval(s, dr, app, quiet_tab, level_tab)
                if not len(r):
                    continue
                extra = {}
                if name in pl:
                    a = np.array(pl[name])
                    extra = dict(plc_hit=float(a[:, 0].mean()), plc_hit95=float(np.quantile(a[:, 0], .95)), plc_roi=float(a[:, 1].mean()),
                                 plc_roi95=float(np.quantile(a[:, 1], .95)))
                # random direction: same legs, both sides weighted equally
                both = s.loc[r.idx]
                ov_ = (both.stat > both.l1).astype(float)
                extra["rand_roi"] = float((0.5 * (ov_ * both.mo1 / BE_MAIN[app] - 1) + 0.5 * ((1 - ov_) * both.mu1 / BE_MAIN[app] - 1)).mean())
                out.append(("rule", app, seas, name, "all", summarize(r, scope_days, extra)))
                if name not in ("PROB2", "PROB3", "LINE0.5", "AGREE2"):
                    continue
                fam = r["prop"].map(FAM).fillna("counting")
                splits = [("side=" + k, g) for k, g in r.groupby("side")]
                splits += [("family=" + k, g) for k, g in r.groupby(fam)]
                splits += [("prop=" + k, g) for k, g in r.groupby("prop")]
                splits += [("mtt_close=" + str(k), g) for k, g in r.groupby(pd.cut(r.mtt1, [0, 32, 36, 60, 1e9], labels=["<=32", "33-36", "37-60", ">60"]), observed=True)]
                splits += [("gap=" + str(k), g) for k, g in r.groupby(pd.cut(r.gap, [0, 90, 180, 360, 1e9], labels=["<=90m", "90-180m", "3-6h", ">6h"]), observed=True)]
                splits += [("size=" + str(k), g) for k, g in r.groupby(pd.cut(r.dp.abs(), [-1, .02, .03, .05, .08, 1], labels=["<2", "2-3", "3-5", "5-8", "8+"], right=False), observed=True)]
                splits += [("half=" + str(k), g) for k, g in r.groupby(r.d.map(lambda v: "Oct-Jan" if v.month >= 10 or v.month == 1 else "Feb-Jun"))]
                splits += [("fair=" + str(k), g) for k, g in r.groupby(pd.cut(r.fair, [0, .48, .52, .55, .58, 1]), observed=True)]
                for sp, g in splits:
                    out.append(("split", app, seas, name, sp, summarize(g, scope_days)))
                for size in (2, 3):
                    out.append(("slips", app, seas, name, f"{size}pick_same_capture", slips(r, s, app, size, True, scope_days)))
                    out.append(("slips", app, seas, name, f"{size}pick_any_time_UPPERBOUND", slips(r, s, app, size, False, scope_days)))
            log(f"analysed {app} {seas}: {len(s):,} legs")


# ------------------------------------------------------------------ main
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '120s'")
    L = B.Logs(conn)
    spans = [(date(2024, 10, 22), date(2025, 6, 30)), (date(2025, 10, 21), date(2026, 6, 30))]
    if os.environ.get("X2_FROM"):
        spans = [(date.fromisoformat(os.environ["X2_FROM"]), date.fromisoformat(os.environ["X2_TO"]))]
    nkc, parts = {}, []
    for a, b in spans:
        while a <= b:
            e = min(b, a + timedelta(days=2))
            x = build_chunk(conn, a, e, nkc)
            if x is not None and len(x):
                x = grade(x, L)
                parts.append(x)
                if len(parts) % 15 == 1:
                    log(f"{a}..{e}: {len(x):,} legs")
            a = e + timedelta(days=1)
            time.sleep(0.2)
    t = pd.concat(parts, ignore_index=True)
    t["season"] = [season(d) for d in t.game_date]
    t["ts1"] = pd.to_datetime(t.ts1, utc=True)
    log(f"legs {len(t):,}")
    out = []
    out.append(("breakeven", "-", "-", "BE_MAIN_3pick", "all", BE_MAIN))
    out.append(("breakeven", "-", "-", "BE_ALL", "all", BE_ALL))
    inv = t.groupby(["app", "season"]).agg(legs=("nk", "size"), days=("game_date", "nunique"), with_books=("nb", "count"),
                                           nb_med=("nb", "median"), events=("event_id", "nunique")).reset_index()
    for r in inv.itertuples(index=False):
        out.append(("coverage", r.app, r.season, "legs", "all", dict(legs=int(r.legs), days=int(r.days), events=int(r.events),
                                                                    with_books=int(r.with_books), nb_med=float(r.nb_med or 0))))
    analyse(t, out)
    out = [o for o in out if o[5] is not None]
    for o in out:
        if o[0] in ("coverage", "funnel", "control", "breakeven") or (o[0] == "rule" and o[3] in ("PROB3", "LINE0.5", "MIRROR_app_moved_books_quiet")):
            print("|".join(o[:5]) + " " + json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in o[5].items()}), flush=True)
    if os.environ.get("X2_WRITE") == "1":
        with conn.transaction():
            conn.execute("""CREATE TABLE IF NOT EXISTS nba_research.x2_sharpmove_out
                            (run text, section text, app text, season text, rule text, split text, res jsonb)""")
            conn.execute("DELETE FROM nba_research.x2_sharpmove_out WHERE run = %s", (RUN,))
            with conn.cursor() as cur:
                cur.executemany("INSERT INTO nba_research.x2_sharpmove_out VALUES (%s,%s,%s,%s,%s,%s,%s)",
                                [(RUN,) + tuple(o[:5]) + (json.dumps(o[5]),) for o in out])
            # signal legs only (app line unchanged and the books moved), for audit
            keep = t[((t.l1 - t.l0).abs() < 1e-6) & ((t.dp.abs() >= .02) | (t.sh.abs() >= .5))]
            cols = ["game_date", "season", "event_id", "app", "pid", "prop", "l1", "mo1", "mu1", "dflt", "dp", "nb", "sh", "nl", "fair",
                    "stat", "ts1", "mtt1", "gap"]
            conn.execute("DROP TABLE IF EXISTS nba_research.x2_sharpmove_legs")
            conn.execute("""CREATE TABLE nba_research.x2_sharpmove_legs (game_date date, season text, event_id text, app text, pid int,
                prop text, line real, mult_over real, mult_under real, ud_default boolean, dp real, n_books smallint, line_shift real,
                n_line_books smallint, fair_over real, stat real, close_ts timestamptz, mins_to_tip real, gap_min real)""")
            with conn.cursor() as cur, cur.copy("COPY nba_research.x2_sharpmove_legs FROM STDIN") as cp:
                for row in keep[cols].itertuples(index=False, name=None):
                    vals = []
                    for c, v in zip(cols, row):
                        if v is None or (not isinstance(v, str) and pd.isna(v)):
                            vals.append(None)
                        elif c in ("pid", "nb", "nl"):
                            vals.append(int(v))
                        elif c == "dflt":
                            vals.append(bool(v))
                        else:
                            vals.append(v)
                    cp.write_row(vals)
        log("written " + str(conn.execute("SELECT pg_size_pretty(pg_total_relation_size('nba_research.x2_sharpmove_legs')), "
                                          "pg_size_pretty(pg_total_relation_size('nba_research.x2_sharpmove_out'))").fetchone()))
    conn.close()
    log("DONE")


if __name__ == "__main__":
    main()
