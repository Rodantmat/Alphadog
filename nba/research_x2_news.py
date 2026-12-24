#!/usr/bin/env python3
"""
X2 NEWS: is there a time-stamped information edge after an injury-report change?
Research only. Reads nba_daily.injury_report_snapshots, nba_research.x2_timing_legs, x2_base2_v, x2_signals_player,
nba_market.board_snapshots (PrizePicks 2026-27 update stamps), x_board_hourly, box scores.
Writes ONLY nba_research.x2_news_out and nba_research.x2_news_events.
Env: STAGE=sample|all, FROM=YYYY-MM-DD, TO=YYYY-MM-DD (sample window).

TIME ZONE. nba/scrape_nba_injury_report.py stamps the report's ET WALL TIME with a FIXED -05:00 label all year.
So the true instant = (stored_utc - 5h) read as America/New_York wall time (1h earlier than stored in daylight time).
"""
import os
import time
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
import pandas as pd
import psycopg

import nba_names as NN
import research_x2_legs_build as B
import research_x2_timing as TM

T0 = time.time()
ET = "America/New_York"
P_STAT = {"Out": 0.0, "Doubtful": 0.1, "Questionable": 0.5, "Probable": 0.95, "Available": 1.0}
BE = {"prizepicks": .5503, "underdog": .5345, "underdog_priced": .5345, "betr": .5425}
APPS = ["prizepicks", "underdog", "underdog_priced", "betr", "sleeper", "fliff"]
SEASONS = ["2024-25", "2025-26", "2026-27"]
OUT = []
SECTION = "head"


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def sec(name):
    global SECTION
    SECTION = name
    emit(f"## {name}")


def emit(s):
    print(s, flush=True)
    OUT.append((SECTION, len(OUT), s))


def true_utc(stored):
    wall = (stored - pd.Timedelta(hours=5)).dt.tz_localize(None)
    return wall.dt.tz_localize(ET, ambiguous=False, nonexistent="shift_forward").dt.tz_convert("UTC")


# ------------------------------------------------------------------ loads
def load_timing(conn, a, b):
    t = B.q(conn, "SELECT * FROM nba_research.x2_timing_legs WHERE game_date BETWEEN %s AND %s", (a, b))
    for x in "mwc":
        t[f"cap_{x}"] = pd.to_datetime(t[f"cap_{x}"], utc=True)
        t[f"sec_{x}"] = (t[f"cap_{x}"] - pd.Timestamp("2024-01-01", tz="UTC")).dt.total_seconds()
        for c in (f"line_{x}", f"mu_o_{x}", f"mu_u_{x}", f"mtt_{x}", f"pm_{x}"):
            t[c] = pd.to_numeric(t[c], errors="coerce").astype(float)
    t["stat"] = pd.to_numeric(t.stat, errors="coerce").astype(float)
    t["pid"] = t.pid.astype(int)
    return t


def load_injury(conn, a, b):
    parts = []
    d = a
    while d <= b:
        e = min(b, d + timedelta(days=20))
        x = B.q(conn, "SELECT game_date, snapshot_ts, team, player_name, status FROM nba_daily.injury_report_snapshots "
                      "WHERE game_date BETWEEN %s AND %s", (d, e))
        if len(x):
            parts.append(x)
        d = e + timedelta(days=1)
        time.sleep(0.2)
    x = pd.concat(parts, ignore_index=True)
    x["stored"] = pd.to_datetime(x.snapshot_ts, utc=True)
    x["ts"] = true_utc(x.stored)
    return x.drop(columns="snapshot_ts")


class Players:
    """as-of minutes / usage / freshness from box scores strictly before d."""

    def __init__(self, L):
        self.L = L
        self.team_dates = defaultdict(list)
        for (tm, d) in L.team_day:
            self.team_dates[tm].append(d)
        self.c = {}

    def prof(self, pid, team, d):
        k = (pid, team, d)
        if k not in self.c:
            hist = [(dd, r) for dd, r in self.L.by_player.get(pid, []) if dd < d and r["played"]]
            if not hist:
                self.c[k] = (0.0, 0.0, 99, False)
            else:
                last = hist[-10:]
                em = float(np.mean([r["MIN"] for _, r in last]))
                usg = float(np.mean([r["FGA"] + .44 * r["FTA"] + r["TOV"] for _, r in last]))
                ld, lr = hist[-1]
                missed = sum(1 for x in self.team_dates.get(team, []) if ld < x < d)
                fresh = bool(lr["team"] == team and missed <= 4 and (d - ld).days <= 30)
                self.c[k] = (em, usg, missed, fresh)
        return self.c[k]


def build_reports(inj, names, L):
    """(game_date, team) -> [(ts, stored, {pid: status})], submitted reports only; plus name match stats."""
    ids = {}
    rows = inj[inj.player_name.notna()]
    for d, nm in set(zip(rows.game_date, rows.player_name)):
        p = [s.strip() for s in str(nm).split(",", 1)]
        full = (p[1] + " " + p[0]) if len(p) == 2 else str(nm)
        ids[(d, nm)] = L.resolve(NN.norm_name(full), B.season_of(d))
    matched = sum(1 for v in ids.values() if v is not None)
    R = {}
    for (d, team), g in inj.groupby(["game_date", "team"], sort=False):
        ab = names.get(team)
        if not ab:
            continue
        out = []
        for ts, s in g.groupby("ts", sort=True):
            if (s.status == "NOT_YET_SUBMITTED").all():
                continue
            st = {}
            for nm, status in zip(s.player_name, s.status):
                pid = ids.get((d, nm)) if isinstance(nm, str) else None
                if pid is not None and status in P_STAT:
                    st[int(pid)] = status
            out.append((ts, s.stored.iloc[0], st))
        R[(d, ab)] = out
    return R, matched, len(ids)


def state(reports, t):
    """latest submitted report at or before t (None = team had filed nothing)."""
    last = None
    for r in reports:
        if r[0] <= t:
            last = r
        else:
            break
    return last


def events(R, PL, tips):
    ev = []
    for (d, team), reps in R.items():
        tip = tips.get((d, team))
        prev = None
        for ts, stored, st in reps:
            if tip is not None and ts >= tip:
                break
            keys = set(st) | (set(prev) if prev is not None else set())
            for pid in keys:
                a = "not_filed" if prev is None else prev.get(pid, "NotListed")
                b = st.get(pid, "NotListed")
                if a == b or (prev is None and b in ("Available", "Probable")):
                    continue
                em, usg, missed, fresh = PL.prof(pid, team, d)
                ev.append((d, team, pid, ts.to_pydatetime(), stored.to_pydatetime(), a, b, round(em, 1), round(usg, 1), missed,
                           fresh, None if tip is None else float(round((tip - ts).total_seconds() / 60.0))))
            prev = st
    return pd.DataFrame(ev, columns=["game_date", "team", "player_id", "ts_true_utc", "ts_stored", "from_status", "to_status",
                                     "e_min", "e_usg", "games_missed", "fresh", "mins_to_tip"])


def news(reports, PL, team, d, tp, te):
    """availability change for one team between instants tp (may be None) and te."""
    se = state(reports, te)
    sp = state(reports, tp) if tp is not None else None
    if se is None:
        return None
    st = se[2]
    o = dict(vac=0.0, out=0.0, ret=0.0, first_sub=False, ts1=None, absent=(), listed=st, gone=(), back=())
    absent = []
    for pid, s in st.items():
        em, usg, missed, fresh = PL.prof(pid, team, d)
        v = em * (1 - P_STAT[s]) if fresh else 0.0
        o["vac"] += v
        if v >= 8:
            absent.append((v, pid))
    o["absent"] = tuple(p for _, p in sorted(absent, reverse=True))
    if tp is None:
        return o
    stp = sp[2] if sp is not None else {}
    o["first_sub"] = sp is None
    gone, back = [], []
    for pid in set(st) | set(stp):
        pa, pb = P_STAT.get(stp.get(pid), 1.0), P_STAT.get(st.get(pid), 1.0)
        em, usg, missed, fresh = PL.prof(pid, team, d)
        if pa == pb or not fresh:
            continue
        if pb < pa:
            o["out"] += em * (pa - pb)
            gone.append((em * (pa - pb), pid))
        else:
            o["ret"] += em * (pb - pa)
            back.append((em * (pb - pa), pid))
    o["gone"] = tuple(p for _, p in sorted(gone, reverse=True))
    o["back"] = tuple(p for _, p in sorted(back, reverse=True))
    if gone or back:
        chg = set(o["gone"]) | set(o["back"])
        for ts, _, s in reports:
            if ts <= tp or ts > te:
                continue
            if any(P_STAT.get(s.get(p), 1.0) != P_STAT.get(stp.get(p), 1.0) for p in chg):
                o["ts1"] = ts
                break
    return o


# ------------------------------------------------------------------ legs
def _won(stat, line, sg):
    with np.errstate(invalid="ignore"):
        return np.where(np.isnan(stat) | np.isnan(line) | (np.abs(stat - line) < 1e-6), np.nan, ((stat - line) * sg > 0).astype(float))


def make_legs(t):
    """long form: one row per (date, app, player, prop, side, entry) with the previous snapshot's line beside it."""
    t = TM.add_consensus(t.reset_index(drop=True))
    t = t.sort_values(["app", "pid", "prop", "game_date"]).reset_index(drop=True)
    g = t.groupby(["app", "pid", "prop"], sort=False)
    gap_days = (pd.to_datetime(t.game_date) - pd.to_datetime(g.game_date.shift(1))).dt.days
    for x in "mwc":
        t[f"prev_{x}"] = g[f"line_{x}"].shift(1).where(gap_days <= 10)
    rows = []
    for P, E in ((None, "m"), ("m", "w"), ("w", "c")):
        base = t[t[f"line_{E}"].notna()]
        for side, sg in (("O", 1), ("U", -1)):
            s = side.lower()
            z = base[base[f"mu_{s}_{E}"].notna()]
            line, stat = z[f"line_{E}"].to_numpy(float), z.stat.to_numpy(float)
            lp = z[f"line_{P}"].to_numpy(float) if P else np.full(len(z), np.nan)
            mp = z[f"mu_{s}_{P}"].to_numpy(float) if P else np.full(len(z), np.nan)
            me = z[f"mu_{s}_{E}"].to_numpy(float)
            clv_ = (z.line_c.to_numpy(float) - line) * sg if E != "c" else np.full(len(z), np.nan)
            pm = z[f"pm_{E}"].to_numpy(float)
            pmp = z[f"pm_{P}"].to_numpy(float) if P else np.full(len(z), np.nan)
            r = pd.DataFrame({
                "d": z.game_date.values, "app": z.app.values, "pid": z.pid.values, "prop": z["prop"].values, "team": z.team.values,
                "E": E, "side": side, "line": line, "mult": me, "linep": lp, "multp": mp, "stat": stat,
                "won": _won(stat, line, sg), "wonp": _won(stat, lp, sg), "clv": clv_,
                "mtt": z[f"mtt_{E}"].values,
                "pm": pm if sg > 0 else 1 - pm, "pmp": pmp if sg > 0 else 1 - pmp,
                "cons": (z[f"cons_{E}"].to_numpy(float) - line) * sg,
                "prev": (z[f"prev_{E}"].to_numpy(float) - line) * sg})
            r["cap"] = z[f"cap_{E}"].array
            r["capp"] = z[f"cap_{P}"].array if P else pd.array([pd.NaT] * len(z), dtype=z[f"cap_{E}"].dtype)
            rows.append(r)
    d = pd.concat(rows, ignore_index=True)
    d["cap"] = pd.to_datetime(d.cap, utc=True)
    d["capp"] = pd.to_datetime(d.capp, utc=True)
    ud = d[d.app == "underdog"]
    pri = ud[(ud.mult >= .75) & (ud.mult <= 1.25)].assign(app="underdog_priced")
    d = d[(d.app != "underdog") | ((d.mult - 1).abs() < .005)]
    d = pd.concat([d, pri], ignore_index=True)
    be0 = d.app.map(BE).astype(float)
    d["be"] = np.where(d.app.isin(["sleeper", "fliff"]), 1.0 / d.mult,
                       np.where(d.app == "underdog_priced", be0 / d.mult, be0))
    d["season"] = [B.season_of(x) for x in d.d]
    d["unmoved"] = (d.linep.notna() & ((d.line - d.linep).abs() < 1e-6) & ((d.mult - d.multp).abs().fillna(0) < .021))
    d["mv"] = (d.line - d.linep) * np.where(d.side == "O", 1, -1)      # positive = line moved toward our side being confirmed
    return d


def team_caps(t):
    """(date, app, team, label) -> capture instant; only where that app captured the team's game at that label."""
    out = {}
    for x in "mwc":
        z = t[t[f"line_{x}"].notna()]
        for k, v in z.groupby(["game_date", "app", "team"])[f"sec_{x}"].median().items():
            out[(k[0], k[1], k[2], x)] = pd.Timestamp("2024-01-01", tz="UTC") + pd.Timedelta(seconds=float(v))
    return out


def attach_news(d, t, R, PL):
    caps = team_caps(t)
    cache = {}
    cols = ["known", "vac", "nout", "nret", "first_sub", "age", "me_p", "a1"]
    res = {c: np.full(len(d), np.nan) for c in cols}
    cap_app = d.app.where(d.app != "underdog_priced", "underdog").to_numpy()
    prevlab = {"m": None, "w": "m", "c": "w"}
    for i, (gd, app, team, E, pid) in enumerate(zip(d.d, cap_app, d.team, d.E, d.pid)):
        k = (gd, app, team, E)
        if k not in cache:
            te = caps.get(k)
            P = prevlab[E]
            tp = caps.get((gd, app, team, P)) if P else None
            reps = R.get((gd, team))
            cache[k] = None if (te is None or reps is None) else (news(reps, PL, team, gd, tp, te), tp, te)
        c = cache[k]
        if c is None or c[0] is None:
            continue
        n, tp, te = c
        res["known"][i] = 1
        res["vac"][i] = n["vac"]
        if tp is not None:
            res["nout"][i], res["nret"][i] = n["out"], n["ret"]
        res["first_sub"][i] = float(n["first_sub"])
        if n["ts1"] is not None:
            res["age"][i] = (te - n["ts1"]).total_seconds() / 60.0
        res["me_p"][i] = P_STAT.get(n["listed"].get(int(pid)), 1.0)
        main = (n["gone"] or n["absent"])
        res["a1"][i] = main[0] if main else -1
    for c in cols:
        d[c] = res[c]
    return d


def add_roles(d, L, PL, pos):
    """roles: top-3 by minutes among unlisted teammates, same position as main absentee, positive with/without."""
    keys = d[["d", "team", "pid"]].drop_duplicates()
    em = {(a, b, c): PL.prof(int(c), b, a)[0] for a, b, c in zip(keys.d, keys.team, keys.pid)}
    d["emin"] = [em[(a, b, c)] for a, b, c in zip(d.d, d.team, d.pid)]
    ok = d[d.me_p >= .95][["d", "team", "pid", "emin"]].drop_duplicates(["d", "team", "pid"]).sort_values("emin", ascending=False)
    top = set()
    for (gd, tm), g in ok.groupby(["d", "team"], sort=False):
        top |= {(gd, tm, p) for p in g.pid.head(3)}
    d["top3"] = [float((a, b, c) in top) for a, b, c in zip(d.d, d.team, d.pid)]
    news_rows = d.a1.notna() & (d.a1 >= 0) & ((d.vac >= 10) | (d.nout >= 10))
    cache = {}
    sp, wy = np.zeros(len(d)), np.zeros(len(d))
    gds, tms, pids, props, a1s = d.d.to_numpy(), d.team.to_numpy(), d.pid.to_numpy(), d["prop"].to_numpy(), d.a1.to_numpy()
    for i in np.flatnonzero(news_rows.to_numpy()):
        gd, tm, pid, prop, a1 = gds[i], tms[i], int(pids[i]), props[i], int(a1s[i])
        sp[i] = float(pos.get(str(pid)) is not None and pos.get(str(pid)) == pos.get(str(a1)))
        k = (gd, tm, pid, prop, a1)
        if k not in cache:
            lo = gd - timedelta(days=500)
            together = {dd for dd, r in L.by_player.get(a1, []) if lo < dd < gd and r["played"]}
            w, wo = [], []
            for dd, r in L.by_player.get(pid, []):
                if lo < dd < gd and r["played"] and r["team"] == tm:
                    v = sum(r[c.upper()] for c in TM.PROPS[prop])
                    (w if dd in together else wo).append(v)
            cache[k] = float(np.mean(wo) - np.mean(w)) if len(w) >= 3 and len(wo) >= 3 else np.nan
        wy[i] = float(cache[k] > 0) if cache[k] == cache[k] else 0.0
    d["samepos"], d["wowy"] = sp, wy
    return d


def add_base2(conn, d, spans):
    parts = []
    for a, b in spans:
        x = B.q(conn, "SELECT game_date d, player_id pid, prop, mean, phi, abs_mean FROM nba_research.x2_base2_v "
                      "WHERE game_date BETWEEN %s AND %s AND prop = ANY(%s)", (a, b, list(TM.PROPS)))
        if len(x):
            parts.append(x)
    if not parts:
        d["bz"] = np.nan
        d["bgap"] = np.nan
        return d
    x = pd.concat(parts).drop_duplicates(["d", "pid", "prop"])
    x["pid"] = x.pid.astype(int)
    for c in ("mean", "phi", "abs_mean"):
        x[c] = pd.to_numeric(x[c], errors="coerce").astype(float)
    x["bz0"] = (x.abs_mean - x["mean"]) / np.sqrt(np.maximum(x["mean"] * np.maximum(x.phi, 1.0), .05))
    d = d.merge(x[["d", "pid", "prop", "bz0", "abs_mean"]], on=["d", "pid", "prop"], how="left")
    sg = np.where(d.side == "O", 1, -1)
    d["bz"] = d.bz0 * sg
    d["bgap"] = (d.abs_mean - d.line) * sg
    return d.drop(columns=["bz0", "abs_mean"])


# ------------------------------------------------------------------ scoring
def cell(x, won="won"):
    g = x[x[won].notna()]
    n = len(g)
    if not n:
        return None
    w = g[won].to_numpy(float)
    be = g.be.to_numpy(float)
    h = w.mean()
    day = pd.Series(w - h, index=g.index).groupby(g.d).sum()
    se = float(np.sqrt((day ** 2).sum()) / n) if len(day) > 1 else np.nan
    return dict(n=n, days=g.d.nunique(), hit=h, be=be.mean(), roi=float(np.mean(w / be - 1)), se=se)


def fmt(s):
    if s is None:
        return "n=0"
    return f"n={s['n']} d={s['days']} hit={100 * s['hit']:.1f}±{196 * s['se']:.1f} be={100 * s['be']:.1f} roi={100 * s['roi']:+.1f}"


class Ctx:
    """control pools."""

    def __init__(self, d):
        g = d[d.won.notna()]
        K = ["app", "E", "side", "pid", "prop", "season"]
        quiet = g[g.E.isin(["w", "c"]) & (g.nout < 1) & (g.nret < 1) & g.unmoved]
        self.ctrl = quiet.groupby(K).won.agg(["sum", "size"])
        self.calm = g[g.vac < 5].groupby(K).won.agg(["sum", "size"])
        self.pool = g.groupby(["season", "app", "E", "side", "prop"]).won.mean()
        self.days = d.groupby(["app", "E", "season"]).d.nunique()

    def controls(self, x, level):
        g = x[x.won.notna()]
        if not len(g):
            return ""
        tab = self.ctrl if level == "news" else self.calm
        m = tab.reindex(pd.MultiIndex.from_frame(g[["app", "E", "side", "pid", "prop", "season"]]))
        ok = (m["size"].to_numpy() >= 3)
        if ok.sum():
            c = (m["sum"].to_numpy()[ok] / m["size"].to_numpy()[ok]).mean()
            own = g.won.to_numpy(float)[ok].mean()
            s1 = f"same-player quiet-day hit={100 * c:.1f} (rule on same legs {100 * own:.1f}, cover {100 * ok.mean():.0f}%)"
        else:
            s1 = "quiet-day control=-"
        p = self.pool.reindex(pd.MultiIndex.from_frame(g[["season", "app", "E", "side", "prop"]])).to_numpy(float)
        n = len(g)
        pm = np.nanmean(p)
        p95 = pm + 1.645 * np.sqrt(np.nansum(p * (1 - p))) / n
        rd95 = .5 + 1.645 * np.sqrt(.25 / n)
        return f"{s1} | shuffle mean/p95={100 * pm:.1f}/{100 * p95:.1f} | random-side p95={100 * rd95:.1f}"

    def perday(self, x, app, E, season):
        nd = self.days.get((app, E, season), 0)
        g = x[x.won.notna()]
        return len(g) / nd if nd else np.nan


def clv(x):
    c = x.clv.dropna()
    if not len(c):
        return ""
    return f"clv for={100 * (c > 0).mean():.1f}% against={100 * (c < 0).mean():.1f}% mean={c.mean():+.3f} n={len(c)}"


def rule_table(ctx, d, name, mask, level="news", detail=True):
    x0 = d[mask.fillna(False)]
    for app in APPS:
        x = x0[x0.app == app]
        for E in ("m", "w", "c"):
            y = x[x.E == E]
            if not len(y):
                continue
            for s in SEASONS:
                z = y[y.season == s]
                c = cell(z)
                if c is None:
                    continue
                tail = f" | per-day={ctx.perday(z, app, E, s):.1f} mtt={z.mtt.median():.0f} | {clv(z)}"
                if detail and c["n"] >= 30:
                    tail += " | " + ctx.controls(z, level)
                emit(f"R|{name}|{app}|@{E}|{s}|{fmt(c)}{tail}")


def splits(d, name, mask):
    x = d[mask.fillna(False) & d.won.notna()].copy()
    if not len(x):
        return
    x["b_vac"] = pd.cut(x[["nout", "nret"]].max(axis=1), [0, 20, 30, 45, 1e9], labels=["10-20", "20-30", "30-45", "45+"], right=False)
    x["b_lead"] = pd.cut(x.mtt, [-1e9, 45, 120, 240, 1e9], labels=["<45m", "45-120m", "120-240m", "240m+"], right=False)
    x["b_age"] = pd.cut(x.age, [-1e9, 30, 60, 120, 240, 1e9], labels=["<30m", "30-60m", "60-120m", "120-240m", "240m+"], right=False)
    x["b_fs"] = np.where(x.first_sub == 1, "first_filing", "status_change")
    for by in ("prop", "b_vac", "b_lead", "b_age", "b_fs"):
        for app in APPS:
            for v, g in x[x.app == app].groupby(by, observed=True):
                a, b = cell(g[g.season == "2025-26"]), cell(g[g.season == "2026-27"])
                if (a and a["n"] >= 40) or (b and b["n"] >= 40):
                    emit(f"S|{name}|{by}={v}|{app}|2425 {fmt(cell(g[g.season == '2024-25']))}|2526 {fmt(a)}|2627 {fmt(b)}")


def both_positive(d, rules):
    """scan: every rule x app x entry x group with positive ROI in BOTH 2025-26 and 2026-27."""
    n_test = 0
    hits = []
    for name, mask in rules.items():
        x = d[mask.fillna(False) & d.won.notna()]
        for (app, E), y in x.groupby(["app", "E"]):
            gsets = [("all", y)] + [(f"prop={p}", g) for p, g in y.groupby("prop")] + [(f"side={p}", g) for p, g in y.groupby("side")]
            for gname, g in gsets:
                a, b = g[g.season == "2025-26"], g[g.season == "2026-27"]
                if len(a) < 100 or len(b) < 100:
                    continue
                n_test += 1
                ca, cb = cell(a), cell(b)
                if ca["roi"] > 0 and cb["roi"] > 0:
                    lo = min(ca["hit"] - ca["be"] - 1.645 * ca["se"], cb["hit"] - cb["be"] - 1.645 * cb["se"])
                    hits.append((lo, f"B|{name}|{app}|@{E}|{gname}|2425 {fmt(cell(g[g.season == '2024-25']))}|2526 {fmt(ca)}|2627 {fmt(cb)}"))
    emit(f"cells testable in both seasons (n>=100 each): {n_test}; positive ROI in both: {len(hits)}; "
         f"with one-sided 95% lower bound above break-even in both: {sum(1 for h in hits if h[0] > 0)}")
    for _, s in sorted(hits, reverse=True):
        emit(s)


def reaction_tables(t, R, PL):
    sec("REACTION app lines between snapshots by news group (lines that existed at the earlier snapshot; team game captured at both)")
    caps = team_caps(t)
    cache = {}
    rows = []
    for P, E in (("m", "w"), ("w", "c")):
        z = t[t[f"line_{P}"].notna()]
        for gd, app, team, pid, prop, lp, le, mup, mue, pmp, pme in zip(
                z.game_date, z.app, z.team, z.pid, z["prop"], z[f"line_{P}"], z[f"line_{E}"], z[f"mu_o_{P}"], z[f"mu_o_{E}"],
                z[f"pm_{P}"], z[f"pm_{E}"]):
            k = (gd, app, team, P)
            if k not in cache:
                tp, te = caps.get((gd, app, team, P)), caps.get((gd, app, team, E))
                reps = R.get((gd, team))
                cache[k] = None if (tp is None or te is None or reps is None) else (news(reps, PL, team, gd, tp, te), te)
            c = cache[k]
            if c is None or c[0] is None:
                continue
            n, te = c
            pid = int(pid)
            me = P_STAT.get(n["listed"].get(pid), 1.0)
            if pid in n["gone"]:
                grp = "SELF status down" if me > 0 else "SELF ruled out"
            elif pid in n["back"]:
                grp = "SELF status up"
            elif me < .95:
                continue
            elif n["out"] >= 10 and n["ret"] < 10:
                grp = "TM out " + ("10-20" if n["out"] < 20 else "20-30" if n["out"] < 30 else "30+")
            elif n["ret"] >= 10 and n["out"] < 10:
                grp = "TM return 10+"
            elif n["out"] < 1 and n["ret"] < 1:
                grp = "quiet"
            else:
                continue
            sg = -1 if grp == "TM return 10+" else 1
            pulled = le != le
            age = (te - n["ts1"]).total_seconds() / 60.0 if n["ts1"] is not None else np.nan
            em = PL.prof(pid, team, gd)[0]
            rows.append((B.season_of(gd), app, f"{P}>{E}", grp, pulled, np.nan if pulled else (le - lp) * sg,
                         np.nan if (pulled or mup != mup or mue != mue) else float(abs(mue - mup) >= .021),
                         np.nan if (pulled or pmp != pmp or pme != pme or le != lp) else (pme - pmp) * sg, age, em, prop))
    r = pd.DataFrame(rows, columns=["season", "app", "tr", "grp", "pulled", "move", "multchg", "dp", "age", "emin", "prop"])
    if not len(r):
        emit("no rows")
        return

    def line(g):
        mv = g[~g.pulled].move.dropna()
        k = g[~g.pulled]
        s = (f"lines={len(g)} pulled={100 * g.pulled.mean():.1f}% moved={100 * (mv != 0).mean():.1f}% "
             f"with={100 * (mv > 0).mean():.1f}% against={100 * (mv < 0).mean():.1f}% mean={mv.mean():+.3f}")
        if k.multchg.notna().any():
            s += f" multchg={100 * k.multchg.mean():.1f}%"
        if k.dp.notna().sum() >= 30:
            s += f" sharp-p-shift-on-unmoved={100 * k.dp.mean():+.2f}pt(n={k.dp.notna().sum()})"
        return s
    for key, g in r.groupby(["app", "tr", "season", "grp"]):
        if len(g) >= 30:
            emit("X|" + "|".join(key) + "|" + line(g))
    sec("REACTION by role (teammates with 24+ recent minutes only)")
    for key, g in r[(r.emin >= 24) & (r.grp.str.startswith("TM") | (r.grp == "quiet"))].groupby(["app", "tr", "season", "grp"]):
        if len(g) >= 30:
            emit("XR|" + "|".join(key) + "|" + line(g))
    sec("REACTION speed: share moved/pulled by age of the news at the later snapshot")
    r["bage"] = pd.cut(r.age, [-1e9, 30, 60, 120, 240, 1e9], labels=["<30m", "30-60m", "60-120m", "120-240m", "240m+"], right=False)
    for kind, m in (("teammate_out", r.grp.str.startswith("TM out")), ("self", r.grp.str.startswith("SELF"))):
        for key, g in r[m].groupby(["app", "tr", "bage"], observed=True):
            if len(g) >= 30:
                emit(f"XA|{kind}|" + "|".join(map(str, key)) + "|" + line(g))


def tz_check(t, R, PL):
    sec("TIMEZONE check: fresh 20+ minute players first listed Out near the window capture: share that still had a line at window")
    wcap = {}
    z = t[t.line_w.notna()]
    for k, v in z.groupby(["game_date", "team"]).sec_w.median().items():
        wcap[k] = pd.Timestamp("2024-01-01", tz="UTC") + pd.Timedelta(seconds=float(v))
    have = set(zip(z.game_date, z.pid))
    rows = []
    for (gd, team), reps in R.items():
        c = wcap.get((gd, team))
        if c is None or not reps:
            continue
        done = set()
        for i, (ts, stored, st) in enumerate(reps):
            for pid, s in st.items():
                if s != "Out" or pid in done:
                    continue
                done.add(pid)
                em, _, _, fresh = PL.prof(pid, team, gd)
                if i == 0 or not fresh or em < 20:
                    continue          # already Out in the first filing: publish time is older than the sequence
                h = (stored - c).total_seconds() / 3600.0
                edt = (stored - ts).total_seconds() > 1800
                rows.append((("EDT" if edt else "EST"), h, (gd, pid) in have))
    r = pd.DataFrame(rows, columns=["tz", "h", "line"])
    if not len(r):
        emit("no rows")
        return
    r["b"] = pd.cut(r.h, [-1e9, -2, -1, 0, 1, 2, 1e9], labels=["a:<-2h", "b:-2..-1h", "c:-1..0h", "d:0..+1h", "e:+1..+2h", "f:>+2h"])
    for (tz, b), g in r.groupby(["tz", "b"], observed=True):
        emit(f"TZ|{tz}|stored stamp minus window capture {b}|players={len(g)}|had a line at window={100 * g.line.mean():.1f}%")


def pp_stamps(conn, d, L, a, b):
    """2026-27 PrizePicks: board snapshot_ts is the line object's last update time."""
    sec("PRIZEPICKS 2026-27 update stamps: teammate lines after fresh-out news")
    a = max(a, date(2026, 10, 1))
    if a > b:
        emit("no 2026-27 dates in range")
        return
    parts = []
    x = a
    while x <= b:
        e = min(b, x + timedelta(days=6))
        parts.append(B.q(conn, "SELECT game_date d, snapshot_label lab, player, market_key, line::float8 line, snapshot_ts upd "
                               "FROM nba_market.board_snapshots WHERE game_date BETWEEN %s AND %s AND bookmaker='prizepicks' "
                               "AND snapshot_label = ANY(%s) AND market_key = ANY(%s) AND side='Over'",
                         (x, e, ["window", "close"], list(TM.MK))))
        x = e + timedelta(days=1)
        time.sleep(0.3)
    s = pd.concat(parts, ignore_index=True)
    if not len(s):
        emit("no rows")
        return
    nk = {(gd, p): L.resolve(NN.norm_name(p), B.season_of(gd)) for gd, p in set(zip(s.d, s.player))}
    s["pid"] = [nk[(a_, b_)] for a_, b_ in zip(s.d, s.player)]
    s = s.dropna(subset=["pid"]).copy()
    s["pid"] = s.pid.astype(int)
    s["prop"] = s.market_key.map(TM.MK)
    s["E"] = s.lab.str[0]
    s["upd"] = pd.to_datetime(s.upd, utc=True)
    s["line"] = s.line.astype(float)
    y = d[(d.app == "prizepicks") & (d.side == "O") & d.E.isin(["w", "c"]) & (d.me_p >= .95) & d.linep.notna()]
    y = y.merge(s[["d", "pid", "prop", "E", "line", "upd"]].drop_duplicates(["d", "pid", "prop", "E", "line"]),
                on=["d", "pid", "prop", "E", "line"])
    y["news_ts"] = y.cap - pd.to_timedelta(y.age, unit="m")
    for E in ("w", "c"):
        q = y[(y.E == E) & (y.nout < 1) & (y.nret < 1)]
        if len(q):
            emit(f"PP|@{E}|quiet teams|lines={len(q)}|re-stamped since previous snapshot={100 * (q.upd > q.capp).mean():.1f}%|"
                 f"moved={100 * (~q.unmoved).mean():.1f}%")
        n = y[(y.E == E) & (y.nout >= 10) & y.age.notna()]
        if not len(n):
            continue
        aft = n.upd >= n.news_ts
        emit(f"PP|@{E}|news teams (out>=10)|lines={len(n)}|re-stamped after the news={100 * aft.mean():.1f}%|"
             f"moved={100 * (~n.unmoved).mean():.1f}%|median news age at snapshot={n.age.median():.0f}m")
        mv = n[aft & ~n.unmoved]
        if len(mv):
            lag = (mv.upd - mv.news_ts).dt.total_seconds() / 60
            emit(f"PP|@{E}|moved lines, minutes from news to the line's LAST update (upper bound on reaction)|n={len(mv)}|"
                 f"p25={lag.quantile(.25):.0f}|p50={lag.quantile(.5):.0f}|p75={lag.quantile(.75):.0f}")
        for label, m in (("unmoved, not re-stamped since before the news", n.unmoved & ~aft),
                         ("unmoved, re-stamped after the news", n.unmoved & aft), ("moved", ~n.unmoved)):
            emit(f"PP|@{E}|Over, {label}|{fmt(cell(n[m]))}")


def hourly(conn, t, R, PL, L):
    sec("HOURLY board (few days only): teammate lines after a fresh-out report, by hours after publication")
    h = B.q(conn, "SELECT app, game_date d, ts, player, prop, line::float8 line FROM nba_research.x_board_hourly WHERE side = 'Over'")
    if not len(h):
        emit("empty")
        return
    h["ts"] = pd.to_datetime(h.ts, utc=True)
    nk = {(gd, p): L.resolve(NN.norm_name(p), B.season_of(gd)) for gd, p in set(zip(h.d, h.player))}
    h["pid"] = [nk[(a, b)] for a, b in zip(h.d, h.player)]
    h = h.dropna(subset=["pid"])
    team = {(a, int(b)): c for a, b, c in zip(t.game_date, t.pid, t.team)}
    res = defaultdict(list)
    used = set()
    for (app, gd, pid, prop), g in h.groupby(["app", "d", "pid", "prop"]):
        tm = team.get((gd, int(pid)))
        reps = R.get((gd, tm))
        if not reps:
            continue
        g = g.sort_values("ts").drop_duplicates("ts")
        prev = None
        for ts, _, st in reps:
            if prev is not None and P_STAT.get(st.get(int(pid)), 1.0) >= .95:
                out = 0.0
                for p in set(st) | set(prev):
                    pa, pb = P_STAT.get(prev.get(p), 1.0), P_STAT.get(st.get(p), 1.0)
                    em, _, _, fresh = PL.prof(p, tm, gd)
                    if fresh and pb < pa:
                        out += em * (pa - pb)
                if out >= 10:
                    before = g[(g.ts <= ts) & (g.ts >= ts - pd.Timedelta(hours=3))]
                    if len(before):
                        l0 = before.line.iloc[-1]
                        used.add((gd, tm, ts))
                        for hrs in (1, 2, 3, 5):
                            aft = g[(g.ts > ts + pd.Timedelta(hours=hrs - 1)) & (g.ts <= ts + pd.Timedelta(hours=hrs))]
                            if len(aft):
                                res[(app, hrs)].append(aft.line.iloc[-1] - l0)
                        break
            prev = st
    emit(f"news events used: {len(used)}")
    for (app, hrs), v in sorted(res.items()):
        v = np.array(v)
        emit(f"H|{app}|hour {hrs} after|lines={len(v)}|moved={100 * (v != 0).mean():.1f}%|up={100 * (v > 0).mean():.1f}%|"
             f"down={100 * (v < 0).mean():.1f}%")


def minutes_check(d, L):
    sec("SANITY actual minutes minus recent average, teammates at window (one row per player-day)")
    x = d[(d.E == "w") & (d.me_p >= .95) & d.stat.notna()].drop_duplicates(["d", "pid"])
    dm = np.array([L.rec.get((int(p), g), {}).get("MIN", np.nan) for p, g in zip(x.pid, x.d)], dtype=float) - x.emin.to_numpy(float)
    for nm, m in (("fresh vacated <5", x.vac < 5), ("5-25", (x.vac >= 5) & (x.vac < 25)), ("25-50", (x.vac >= 25) & (x.vac < 50)),
                  ("50+", x.vac >= 50)):
        for nm2, m2 in (("all", x.vac >= 0), ("top3", x.top3 == 1), ("same position", x.samepos == 1), ("bench <20", x.emin < 20)):
            v = dm[(m & m2).to_numpy()]
            if len(v):
                emit(f"M|{nm}|{nm2}|n={len(v)}|mean={np.nanmean(v):+.2f}")


def write(conn, run, ev):
    with conn.transaction():
        conn.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_news_out (run text, section text, ord int, line text)")
        conn.execute("DELETE FROM nba_research.x2_news_out WHERE run=%s", (run,))
        with conn.cursor() as cur, cur.copy("COPY nba_research.x2_news_out (run,section,ord,line) FROM STDIN") as cp:
            for s, o, l in OUT:
                cp.write_row((run, s, o, l))
        if ev is not None:
            conn.execute("DROP TABLE IF EXISTS nba_research.x2_news_events")
            conn.execute("CREATE TABLE nba_research.x2_news_events (game_date date, team text, player_id int, ts_true_utc timestamptz, "
                         "ts_stored timestamptz, from_status text, to_status text, e_min real, e_usg real, games_missed int, "
                         "fresh boolean, mins_to_tip real)")
            with conn.cursor() as cur, cur.copy("COPY nba_research.x2_news_events FROM STDIN") as cp:
                for row in ev.itertuples(index=False, name=None):
                    cp.write_row([None if (v is None or v != v) else v for v in row])
    for tb in ("x2_news_out", "x2_news_events"):
        if conn.execute("SELECT to_regclass(%s)", (f"nba_research.{tb}",)).fetchone()[0]:
            log(tb + " size " + conn.execute("SELECT pg_size_pretty(pg_total_relation_size(%s::regclass))",
                                             (f"nba_research.{tb}",)).fetchone()[0])


def main():
    stage = os.environ.get("STAGE", "sample")
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '600s'")
    if stage == "all":
        spans = [(date(2024, 10, 22), date(2025, 6, 30)), (date(2025, 10, 21), date(2026, 6, 30)),
                 (date(2026, 10, 20), date(2026, 12, 22))]
    else:
        spans = [(date.fromisoformat(os.environ.get("FROM", "2026-11-30")), date.fromisoformat(os.environ.get("TO", "2026-12-13")))]
    lo, hi = spans[0][0], spans[-1][1]
    tm = B.q(conn, "SELECT full_name, abbreviation FROM nba_ref.teams")
    names = dict(zip(tm.full_name, tm.abbreviation))
    names.update({"Los Angeles Clippers": "LAC", "LA Clippers": "LAC"})
    L = B.Logs(conn)
    PL = Players(L)
    pos_df = B.q(conn, "SELECT DISTINCT ON (player_id) player_id, position FROM nba_research.x2_signals_player "
                       "ORDER BY player_id, game_date DESC")
    pos = {str(p).replace("nba_", ""): q for p, q in zip(pos_df.player_id, pos_df.position)}
    t = pd.concat([load_timing(conn, a, b) for a, b in spans], ignore_index=True)
    log(f"timing rows {len(t):,}")
    inj = pd.concat([load_injury(conn, a, b) for a, b in spans], ignore_index=True)
    log(f"injury rows {len(inj):,}")
    R, matched, total = build_reports(inj, names, L)
    del inj
    log(f"team-game report sequences {len(R):,}; player-day names matched {matched}/{total}")
    tips = {}
    z = t[t.cap_w.notna() & t.mtt_w.notna()]
    for k, v in (z.sec_w + z.mtt_w * 60).groupby([z.game_date, z.team]).median().items():
        tips[k] = pd.Timestamp("2024-01-01", tz="UTC") + pd.Timedelta(seconds=float(v))
    ev = events(R, PL, tips)
    log(f"events {len(ev):,}")

    sec("META")
    emit(f"stage={stage} spans={[(str(a), str(b)) for a, b in spans]} injury player-day name match {matched}/{total}")
    for s in SEASONS:
        e = ev[[B.season_of(x) == s for x in ev.game_date]]
        if not len(e):
            continue
        f = e[e.fresh & (e.e_min >= 15)]
        days = e.game_date.nunique()
        down = f[f.to_status.isin(["Out", "Doubtful"]) & ~f.from_status.isin(["Out", "Doubtful", "not_filed"])]
        up = f[f.to_status.isin(["Available", "Probable", "NotListed"]) & f.from_status.isin(["Out", "Doubtful", "Questionable"])]
        emit(f"EV|{s}|all status changes={len(e)}|game days={days}|fresh 15+ min players: newly out/doubtful={len(down)} "
             f"({len(down) / days:.1f}/day), cleared={len(up)} ({len(up) / days:.1f}/day), median lead to tip out="
             f"{down.mins_to_tip.median():.0f}m cleared={up.mins_to_tip.median():.0f}m")
        m = down.mins_to_tip
        emit(f"EV|{s}|lead-time share for newly out/doubtful: <45m {100 * (m < 45).mean():.0f}%, 45-180m "
             f"{100 * ((m >= 45) & (m < 180)).mean():.0f}%, 180-360m {100 * ((m >= 180) & (m < 360)).mean():.0f}%, "
             f"360m+ {100 * (m >= 360).mean():.0f}%")

    tz_check(t, R, PL)
    d = make_legs(t)
    log(f"legs {len(d):,}")
    d = d[d.team.notna()].reset_index(drop=True)
    d = attach_news(d, t, R, PL)
    log("news attached")
    d = add_roles(d, L, PL, pos)
    log("roles")
    d = add_base2(conn, d, spans)
    log("base2")
    ctx = Ctx(d)
    minutes_check(d, L)
    reaction_tables(t, R, PL)
    log("reaction done")

    O, U = d.side == "O", d.side == "U"
    tmk = d.me_p >= .95
    trans = d.E.isin(["w", "c"]) & d.linep.notna() & tmk
    rules = {}
    for th in (10, 20, 30):
        rules[f"STALE_OVER out>={th} unmoved"] = O & trans & d.unmoved & (d.nout >= th) & (d.nret < 10)
        rules[f"STALE_UNDER return>={th} unmoved"] = U & trans & d.unmoved & (d.nret >= th) & (d.nout < 10)
    base_o = O & trans & d.unmoved & (d.nout >= 10) & (d.nret < 10)
    rules["STALE_OVER out>=10 top3 minutes"] = base_o & (d.top3 == 1)
    rules["STALE_OVER out>=10 same position"] = base_o & (d.samepos == 1)
    rules["STALE_OVER out>=10 with/without positive"] = base_o & (d.wowy == 1)
    rules["STALE_OVER out>=10 status change only"] = base_o & (d.first_sub == 0)
    rules["STALE_OVER out>=10 base2 absence delta>=0.15sd"] = base_o & (d.bz >= .15)
    rules["STALE_OVER out>=10 others higher by 0.5+"] = base_o & (d.cons >= .5)
    rules["STALE_OVER out>=10 sharp p>=be"] = base_o & (d.pm >= d.be)
    rules["STALE_OVER out>=10 bench<24min"] = base_o & (d.emin < 24)
    rules["LAG out>=10 unmoved sharp moved 3pt+"] = base_o & ((d.pm - d.pmp) >= .03)
    for th in (10, 20, 30):
        rules[f"ALL_OVER out>={th} at post-news line"] = O & trans & (d.nout >= th) & (d.nret < 10)
        rules[f"ALL_UNDER return>={th} at post-news line"] = U & trans & (d.nret >= th) & (d.nout < 10)
    rules["MOVED_UP out>=10 take Over"] = O & trans & (d.mv > 0) & (d.nout >= 10) & (d.nret < 10)
    rules["MOVED_DOWN out>=10 take Over"] = O & trans & (d.mv < 0) & (d.nout >= 10) & (d.nret < 10)

    atsnap = d.E.isin(["m", "w"]) & O & tmk
    lv = {}
    for th in (25, 45):
        base_w = atsnap & (d.vac >= th)
        lv[f"SNAP_OVER vac>={th} all"] = base_w
        lv[f"SNAP_OVER vac>={th} others higher 0.5+"] = base_w & (d.cons >= .5)
        lv[f"SNAP_OVER vac>={th} line<=prev game line"] = base_w & (d.prev >= 0)
        lv[f"SNAP_OVER vac>={th} line<=prev & base2 delta>=0.15sd"] = base_w & (d.prev >= 0) & (d.bz >= .15)
        lv[f"SNAP_OVER vac>={th} base2 abs mean over line & delta"] = base_w & (d.bgap > 0) & (d.bz >= .15)
        lv[f"SNAP_OVER vac>={th} top3 & sharp p>=be"] = base_w & (d.top3 == 1) & (d.pm >= d.be)
        lv[f"SNAP_OVER vac>={th} with/without positive & line<=prev"] = base_w & (d.wowy == 1) & (d.prev >= 0)

    sec("TRADABLE rules with an earlier snapshot (news published between the two; entry and grade at the later one)")
    for name, m in rules.items():
        rule_table(ctx, d, name, m, "news",
                   detail=name.startswith(("STALE_OVER out>=10", "STALE_OVER out>=20", "STALE_UNDER return>=10", "LAG", "ALL_OVER out>=20")))
    log("rules done")
    sec("AT-SNAPSHOT rules (fresh absences already published; control = same player-prop on days with <5 fresh vacated minutes)")
    for name, m in lv.items():
        rule_table(ctx, d, name, m, "calm")
    log("snapshot rules done")
    sec("SPLITS of the main stale rules")
    splits(d, "STALE_OVER out>=10", rules["STALE_OVER out>=10 unmoved"])
    splits(d, "STALE_UNDER return>=10", rules["STALE_UNDER return>=10 unmoved"])
    sec("CEILING: teammate legs with news between two snapshots, graded at the PRE-news line vs the later line")
    for th in (10, 20):
        for side, m in (("Over/out", O & (d.nout >= th) & (d.nret < 10)), ("Under/return", U & (d.nret >= th) & (d.nout < 10))):
            x = d[m & d.E.isin(["w", "c"]) & tmk & d.linep.notna() & d.wonp.notna()]
            for (app, E, s), g in x.groupby(["app", "E", "season"]):
                pre = cell(g.assign(be=np.where(g.app.isin(["sleeper", "fliff"]), 1 / g.multp, g.be)), "wonp")
                emit(f"C|{side}>={th}|{app}|news before @{E}|{s}|pre-news line: {fmt(pre)}|same legs at later line: {fmt(cell(g))}|"
                     f"moved toward the bet {100 * (g.mv > 0).mean():.1f}%, away {100 * (g.mv < 0).mean():.1f}%")
    q = d[O & d.E.isin(["w", "c"]) & tmk & d.linep.notna() & (d.nout < 1) & (d.nret < 1)]
    for (app, E, s), g in q.groupby(["app", "E", "season"]):
        emit(f"C|quiet teams, Over at earlier line|{app}|@{E}|{s}|{fmt(cell(g, 'wonp'))}")
    sec("SCAN positive ROI in both 2025-26 and 2026-27 (rule x app x entry x all/prop/side, n>=100 each season)")
    both_positive(d, {**rules, **lv})
    pp_stamps(conn, d, L, lo, hi)
    try:
        hourly(conn, t, R, PL, L)
    except Exception as e:  # small optional table
        emit(f"hourly skipped: {type(e).__name__}: {e}")
    write(conn, stage, ev if stage == "all" else None)
    log("DONE")


if __name__ == "__main__":
    main()
