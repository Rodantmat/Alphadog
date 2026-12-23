#!/usr/bin/env python3
"""X2 LEAKAGE AUDIT (research only, 2026-12-23). Reads board_roi-derived legs, the live legs, the originally-live 11-24..29 copy
(nba_score._pf_board_roi) and board_snapshots; writes ONLY nba_research.x2_leak_lines (its own table) and stdout.
Sections: DIST (board shape), WB (within multiplier bucket corr / slope), TOP (top-N per day), PAIR (same legs, original live values
vs 12-16 rebuild), SNAP (window vs close-only legs), PX (which snapshot the multiplier matches)."""
import os, datetime as dt
import numpy as np, pandas as pd, psycopg

conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
conn.execute("SET statement_timeout='600s'")
RNG = np.random.default_rng(7)
NB = 1000
OUT = []


def emit(sec, *parts):
    line = "|".join(str(x) for x in parts)
    OUT.append((sec, len(OUT), line))
    print(f"X2|{sec}|{line}", flush=True)


def q(sql, args=None):
    with conn.cursor() as c:
        c.execute(sql, args)
        return pd.DataFrame(c.fetchall(), columns=[d[0] for d in c.description])


COLS = ["hit_prob", "hit_rate_est", "hit_rate_d", "score_certified", "roi", "roi_floor", "score_roi"]
KEY = ["game_date", "app", "player_id", "prop", "line", "side"]
BASE = ("game_date, app, player_id, prop, line::float8 line, side, line_type, mult::float8 mult, sample_n, "
        + ", ".join(f"{c}::float8 {c}" for c in COLS))


def months(a, b):
    d = a
    while d <= b:
        n = (d.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
        yield d, min(b, n - dt.timedelta(days=1))
        d = n


def load_graded(a, b):
    out = [q(f"SELECT {BASE}, won::int won FROM nba_research.legs_graded WHERE game_date BETWEEN %s AND %s AND won IS NOT NULL", (x, y)) for x, y in months(a, b)]
    return pd.concat(out, ignore_index=True)


D = dt.date
reb = load_graded(D(2026, 11, 9), D(2026, 12, 16))
emit("N", "rebuilt26B", len(reb), reb.game_date.nunique())
live = q(f"SELECT {BASE}, won::int won FROM nba_research.legs_graded_live WHERE won IS NOT NULL AND NOT coalesce(voided,false)")
emit("N", "live", len(live), live.game_date.nunique(), live.game_date.min(), live.game_date.max())

# ---------------------------------------------------------------- snapshot availability of each rebuilt leg
mk = q("SELECT key mk, value prop FROM nba_config.classification_config c, jsonb_each_text(c.config_json->'market_to_prop') WHERE c.config_key='nba_main_ui'")
mkmap = dict(zip(mk.mk, mk.prop))


def snap_day(d):
    s = q("""SELECT CASE WHEN bookmaker LIKE 'betr%%' THEN 'betr' ELSE bookmaker END app, player, regexp_replace(market_key,'_(alternate|promo)$','') mk,
                    line::float8 line, lower(left(side,1)) sd, snapshot_label lab, max(multiplier)::float8 m, max(price)::float8 px
             FROM nba_market.board_snapshots WHERE game_date=%s AND bookmaker IN ('prizepicks','underdog','sleeper','fliff')
             GROUP BY 1,2,3,4,5,6""", (d,))
    nm = q("SELECT DISTINCT player_id::text player_id, player FROM nba_score.board_scored WHERE game_date=%s", (d,))
    nm["player_id"] = nm.player_id.str.replace("^nba_", "", regex=True)
    s["prop"] = s.mk.map(mkmap)
    s = s.dropna(subset=["prop"]).merge(nm, on="player")
    k = ["app", "player_id", "prop", "line", "sd"]
    res = s[k].drop_duplicates()
    for lab, t in (("window", "w"), ("close", "c"), ("routine", "r"), ("morning", "o")):
        x = s[s.lab == lab].groupby(k, as_index=False).agg(**{t + "m": ("m", "max"), t + "px": ("px", "max"), t: ("sd", "size")})
        res = res.merge(x, on=k, how="left")
    res["game_date"] = d
    return res


def attach(leg, snaps):
    leg = leg.copy()
    leg["sd"] = leg.side.str[0].str.lower()
    leg["player_id"] = leg.player_id.astype(str).str.replace("^nba_", "", regex=True)
    j = leg.merge(snaps, on=["game_date", "app", "player_id", "prop", "line", "sd"], how="left")
    j["src"] = np.where(j.w.notna(), "window", np.where(j.r.notna() | j.o.notna(), "routine_morning", np.where(j.c.notna(), "close_only", "no_match")))
    return j


OTHER = {"25-26": [D(2025, 11, 12), D(2025, 12, 10), D(2026, 1, 15), D(2026, 2, 5), D(2026, 3, 20)],
         "24-25": [D(2024, 11, 12), D(2024, 12, 11), D(2025, 1, 15), D(2025, 2, 5), D(2025, 3, 19)]}
snaps = pd.concat([snap_day(d) for d in sorted(reb.game_date.unique())], ignore_index=True)
emit("N", "snap26", len(snaps))
reb = attach(reb, snaps)
lsn = pd.concat([snap_day(d) for d in sorted(live.game_date.unique())], ignore_index=True)
live = attach(live, lsn)
old = {}
for s, dates in OTHER.items():
    g = q(f"SELECT {BASE}, won::int won FROM nba_research.legs_graded WHERE game_date = ANY(%s) AND won IS NOT NULL", (dates,))
    old[s] = attach(g, pd.concat([snap_day(d) for d in dates], ignore_index=True))

for df in [reb, live] + list(old.values()):
    df["ev"] = df.hit_rate_est * df.mult

SETS = [("reb", reb), ("rebW", reb[reb.src == "window"]), ("live", live)]


# ---------------------------------------------------------------- DIST
def hist(x, edges):
    h = np.histogram(x.dropna(), bins=edges)[0]
    return ",".join(f"{v / max(1, h.sum()) * 100:.1f}" for v in h)


ME = [0, 1.0, 1.4, 1.7, 1.78, 1.8, 2.0, 2.5, 3.5, 99]
HE = [0, .3, .4, .45, .5, .55, .6, .65, .7, 1.01]
emit("DIST", "mult_edges", ME)
emit("DIST", "hre_edges", HE)
for name, df in SETS + [("25-26", old["25-26"]), ("24-25", old["24-25"])]:
    for app, g in df.groupby("app"):
        nd = g.game_date.nunique()
        lt = g.line_type.fillna("na").value_counts(normalize=True)
        emit("DIST", name, app, f"days={nd}", f"legs/day={len(g) / nd:.0f}", "lt=" + ",".join(f"{k}:{v * 100:.1f}" for k, v in lt.items()),
             "mult%=" + hist(g.mult, ME), "hre%=" + hist(g.hit_rate_est, HE), f"hre60={(g.hit_rate_est >= .6).mean() * 100:.2f}%",
             f"ev1/day={(g.ev >= 1).sum() / nd:.1f}", "src=" + ",".join(f"{k}:{v * 100:.1f}" for k, v in g.src.value_counts(normalize=True).items()),
             f"hit={g.won.mean():.4f}", f"est={g.hit_rate_est.mean():.4f}", f"hp={g.hit_prob.mean():.4f}")


# ---------------------------------------------------------------- WB: within multiplier bucket
def bucket(m):
    return np.where(m < 3, np.round(m * 20) / 20, np.round(m * 2) / 2)


def day_stats(g, col):
    g = g.dropna(subset=[col, "mult", "won"])
    if len(g) < 100:
        return None
    k = [g.app, g.line_type.fillna("na"), pd.Series(bucket(g.mult.values), index=g.index)]
    x = g[col] - g.groupby(k)[col].transform("mean")
    y = g.won - g.groupby(k).won.transform("mean")
    t = pd.DataFrame({"d": g.game_date, "xy": x * y, "xx": x * x, "yy": y * y, "n": 1.0}).groupby("d").sum()
    return t[["xy", "xx", "yy", "n"]].values


def boot(S):
    ix = RNG.integers(0, len(S), size=(NB, len(S)))
    return S[ix].sum(axis=1)


def stat(T):
    xy, xx, yy, n = T[..., 0], T[..., 1], T[..., 2], T[..., 3]
    xx = np.maximum(xx, 1e-12)
    return xy / np.sqrt(xx * np.maximum(yy, 1e-12)), xy / xx, xy / xx * np.sqrt(xx / n)


def fmt(v, b):
    return f"{v:.4f}[{np.quantile(b, .025):.4f},{np.quantile(b, .975):.4f}]"


def wb(tag, groups, sets):
    for gname, sel in groups:
        for col in COLS:
            res = {}
            for name, df in sets:
                S = day_stats(sel(df), col)
                if S is None:
                    continue
                c, sl, s1 = stat(S.sum(0))
                bc, bsl, bs1 = stat(boot(S))
                res[name] = (c, sl, bc, bsl, s1, bs1)
                emit(tag, gname, col, name, f"n={int(S[:, 3].sum())}", f"days={len(S)}", "corr=" + fmt(c, bc),
                     ("slope=" + fmt(sl, bsl)) if col.startswith("hit") else ("slope_per_sd=" + fmt(s1, bs1)))
            for a in ("reb", "rebW"):
                if a in res and "live" in res:
                    d = res[a][2] - res["live"][2]
                    emit(tag, gname, col, f"{a}-live", "dcorr=" + fmt(res[a][0] - res["live"][0], d))


groups = [("ALL", lambda d: d)]
for app in sorted(reb.app.unique()):
    groups.append((app, lambda d, a=app: d[d.app == a]))
    for lt, n in reb[reb.app == app].line_type.fillna("na").value_counts().items():
        if n > 3000 and reb[reb.app == app].line_type.nunique() > 1:
            groups.append((f"{app}/{lt}", lambda d, a=app, l=lt: d[(d.app == a) & (d.line_type.fillna("na") == l)]))
wb("WB", groups, SETS)
wb("WBold", [("ALL", lambda d: d)] + [(a, lambda d, a=a: d[d.app == a]) for a in ("prizepicks", "underdog")], list(old.items()))


# ---------------------------------------------------------------- TOP-N per day per app
def top_rows(df, col, n):
    g = df.dropna(subset=[col])
    g = g.assign(tb=RNG.random(len(g))).sort_values(["game_date", col, "tb"], ascending=[True, False, True])
    return g.groupby(["game_date", "app"]).head(n)


def top_stats(t):
    t = t.assign(pnl=t.won * t.mult - 1, gap=t.won - t.hit_rate_est, gaphp=t.won - t.hit_prob, co=(t.src == "close_only").astype(float), one=1.0)
    S = t.groupby("game_date")[["won", "hit_rate_est", "pnl", "gap", "gaphp", "one", "co"]].sum().values.astype(float)
    T = boot(S)
    tot = S.sum(0)
    n = tot[5]
    return (f"n={int(n)}", f"hit={tot[0] / n:.4f}", f"stated_est={tot[1] / n:.4f}", "hit-est=" + fmt(tot[3] / n, T[:, 3] / T[:, 5]),
            "hit-hp=" + fmt(tot[4] / n, T[:, 4] / T[:, 5]), "roi=" + fmt(tot[2] / n, T[:, 2] / T[:, 5]), f"close_only={tot[6] / n * 100:.1f}%")


for col in ["hit_prob", "hit_rate_est", "score_certified", "roi", "roi_floor", "score_roi", "ev"]:
    for n in (10, 20, 50):
        for name, df in SETS + [("25-26", old["25-26"]), ("24-25", old["24-25"])]:
            if name in ("25-26", "24-25") and col not in ("roi", "ev", "hit_rate_est"):
                continue
            t = top_rows(df, col, n)
            for app, g in t.groupby("app"):
                emit("TOP", app, col, n, name, *top_stats(g))

# ---------------------------------------------------------------- PAIR: same legs, original live values (11-24..29) vs rebuild
pcols = [c for c in COLS if c != "hit_rate_d"]
pf = q(f"SELECT {BASE.replace(', hit_rate_d::float8 hit_rate_d', '')} FROM nba_score._pf_board_roi")
pf["player_id"] = pf.player_id.astype(str).str.replace("^nba_", "", regex=True)
j = reb.merge(pf[KEY + pcols + ["mult"]], on=KEY, suffixes=("", "_orig"))
emit("PAIR", "common", len(j), j.game_date.nunique(), f"mult_diff_share={((j.mult - j.mult_orig).abs() > .005).mean():.5f}")
orig = j.copy()
for c in pcols:
    orig[c] = orig[c + "_orig"]
orig["mult"] = orig.mult_orig
orig["ev"] = orig.hit_rate_est * orig.mult
for app, g in j.groupby("app"):
    o = orig[orig.app == app]
    emit("PAIR", app, "n", len(g), f"hit={g.won.mean():.4f}", f"orig_est={o.hit_rate_est.mean():.4f}", f"reb_est={g.hit_rate_est.mean():.4f}",
         f"orig_hp={o.hit_prob.mean():.4f}", f"reb_hp={g.hit_prob.mean():.4f}",
         f"orig_hre60={(o.hit_rate_est >= .6).mean() * 100:.2f}%", f"reb_hre60={(g.hit_rate_est >= .6).mean() * 100:.2f}%")
    for col in pcols:
        A, B = day_stats(o, col), day_stats(g, col)
        if A is None or B is None:
            continue
        ix = RNG.integers(0, len(A), size=(NB, len(A)))
        ca, cb = stat(A.sum(0)), stat(B.sum(0))
        bd = stat(B[ix].sum(1))[0] - stat(A[ix].sum(1))[0]
        emit("PAIR", app, col, f"corr_orig={ca[0]:.4f}", f"corr_reb={cb[0]:.4f}", "reb-orig=" + fmt(cb[0] - ca[0], bd),
             f"slope_orig={ca[1]:.4f}", f"slope_reb={cb[1]:.4f}")
    for col in ("hit_rate_est", "roi", "score_roi", "score_certified", "ev"):
        for n in (10, 20, 50):
            for nm_, df in (("orig", o), ("reb", g)):
                emit("PAIRTOP", app, col, n, nm_, *top_stats(top_rows(df, col, n)))

# ---------------------------------------------------------------- SNAP: window vs close-only
for name, df in [("26B", reb), ("25-26s", old["25-26"]), ("24-25s", old["24-25"]), ("live", live)]:
    df = df.assign(pnl=df.won * df.mult - 1)
    for app, g in df.groupby("app"):
        ev = g[g.ev >= 1]
        for src, h in g.groupby("src"):
            e = h[h.ev >= 1]
            emit("SNAP", name, app, src, f"legs={len(h)}", f"share={len(h) / len(g) * 100:.1f}%", f"ev1={len(e)}", f"share_of_ev1={len(e) / max(1, len(ev)) * 100:.1f}%",
                 f"hit={h.won.mean():.4f}", f"est={h.hit_rate_est.mean():.4f}", f"roi={h.pnl.mean():.4f}",
                 f"ev1_hit={e.won.mean():.4f}", f"ev1_est={e.hit_rate_est.mean():.4f}", f"ev1_roi={e.pnl.mean():.4f}")
    for (lt, src), h in df[df.app == "underdog"].groupby(["line_type", "src"]):
        e = h[h.ev >= 1]
        emit("UDLT", name, lt, src, f"legs={len(h)}", f"def1.7857={((h.mult - 1 / .56).abs() < .001).sum()}", f"ev1={len(e)}",
             f"ev1_def={((e.mult - 1 / .56).abs() < .001).sum()}", f"hit={h.won.mean():.4f}", f"est={h.hit_rate_est.mean():.4f}", f"mult={h.mult.mean():.3f}",
             f"ev1_hit={e.won.mean():.4f}", f"ev1_est={e.hit_rate_est.mean():.4f}", f"ev1_mult={e.mult.mean():.3f}")


# ---------------------------------------------------------------- PX: which snapshot does mult match (underdog, sleeper, fliff)
def implied(app, m, px):
    if app == "underdog":
        return np.where(np.isfinite(m), m / .56, np.nan)
    if app == "sleeper":
        return m
    return np.where(px >= 100, 1 + px / 100, np.where(px <= -100, 1 + 100 / -px, np.nan))


for name, df in [("26B", reb), ("25-26s", old["25-26"]), ("24-25s", old["24-25"]), ("live", live)]:
    for app in ("underdog", "sleeper", "fliff"):
        g = df[(df.app == app) & (df.src == "window")]
        if not len(g):
            continue
        w = implied(app, g.wm.values.astype(float), g.wpx.values.astype(float))
        c = implied(app, g.cm.values.astype(float), g.cpx.values.astype(float))
        mm = g.mult.values.astype(float)
        mw, mc = np.abs(mm - w) < .006, np.abs(mm - c) < .006
        differ = np.isfinite(w) & np.isfinite(c) & (np.abs(w - c) >= .006)
        emit("PX", name, app, f"window_legs={len(g)}", f"matches_window={mw.mean() * 100:.2f}%", f"window!=close={differ.sum()}",
             f"of_those_mult=window={(mw & differ).sum()}", f"mult=close={(mc & differ).sum()}", f"window_mult_missing={(~np.isfinite(w)).sum()}")

with conn.cursor() as c:
    c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_leak_lines (sec text, i int, line text)")
    c.execute("DELETE FROM nba_research.x2_leak_lines")
    c.executemany("INSERT INTO nba_research.x2_leak_lines VALUES (%s,%s,%s)", OUT)
emit("DONE", len(OUT))
