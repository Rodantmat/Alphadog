#!/usr/bin/env python3
"""X2 UNTESTED IDEA FAMILIES (research only). Ten families, rules fixed before outcomes, choose-earlier / measure-later.

Reads nba_research.x2_legs, x2_signals_player, x2_signals_game, nba_stats.player_game_log. Writes ONLY
nba_research.x2_untested_cells and nba_research.x2_untested_out. No simulated pulls. Rules: nba/research/X2_UNTESTED_R1.md.
"""
import json
import os
import time
import zlib

import numpy as np
import pandas as pd

import research_x2_pricing as PR

T0 = time.time()
APPS = ("prizepicks", "underdog", "sleeper", "betr", "fliff")
HIST = ("prizepicks", "underdog", "betr")            # have an earlier season to choose on
BASE_DEC = {"prizepicks": 1.845, "underdog": 3.5 ** 0.5, "betr": 1.843, "sleeper": 1.0, "fliff": 1.0}
REG = {"2024-25": ("2024-10-22", "2025-04-13"), "2025-26": ("2025-10-21", "2026-04-12"), "2026-27": ("2026-10-20", "2027-04-11")}
CUR_SEL_END = "2026-11-20"
A_END = "2026-11-08"
NSHUF, NBOOT = 200, 2000
MIN_SEL_N, MIN_SEL_DAYS = 150, 15
CORE = ["points", "rebounds", "assists", "pra", "pts_reb", "pts_ast", "reb_ast", "threes_made"]
COMBO = ["pra", "pts_reb", "pts_ast", "reb_ast", "stocks"]
SCORING = ["points", "pts_reb", "pts_ast", "pra"]
STRUCT = {"prizepicks": (("power", 2), ("power", 3), ("flex", 3), ("flex", 4)),
          "underdog": (("standard", 2), ("flex", 3), ("flex", 4)),
          "sleeper": (("max", 2), ("max", 3), ("flex", 3), ("flex", 4)),
          "fliff": (("max", 2), ("max", 3)),
          "betr": (("perfect", 2), ("perfect", 3), ("dynamic", 3), ("dynamic", 4))}
OUT, CELLS = [], []


def log(m):
    print(f"[{time.time() - T0:5.0f}s] {m}", flush=True)


def emit(section, line):
    OUT.append((section, len(OUT), line))
    print(f"{section}| {line}", flush=True)


def pc(x, d=1):
    return "-" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}"


# ------------------------------------------------------------------ load
def load():
    import psycopg
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)

    def q(sql, p=None):
        with conn.cursor() as cur:
            cur.execute(sql, p)
            return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])

    cols = """game_date::text d, season, app, player_id, name_key, prop, line::float8 line, side, line_type, mult::float8 mult,
              team, game_id, stat_actual::float8 actual, won, void, p_mkt::float8 p_mkt, n_books, mean10::float8 mean10, sd10::float8 sd10"""
    where = """app = %s AND season = %s AND game_date BETWEEN %s AND %s AND playable AND line_type <> 'promo'
               AND (won IS NOT NULL OR void)
               AND (line_type = 'regular' OR (app <> 'prizepicks' AND prop ~ '(_q[1-4]$|_h[12]$|^1[hq]_)'))"""
    parts = []
    for app in APPS:
        for s, (a, b) in REG.items():
            x = q(f"SELECT {cols} FROM nba_research.x2_legs WHERE {where}", (app, s, a, b))
            log(f"legs {app} {s}: {len(x):,}")
            if len(x):
                parts.append(x)
    legs = pd.concat(parts, ignore_index=True)
    props = ",".join(f"{p}_l10_mean::float8 AS {p}_m10" for p in ("points", "rebounds", "assists", "threes_made"))
    sig = q(f"""SELECT game_date::text d, player_id::text pid, season, game_id, team_id::text team_id, position, is_home,
                  tm_vac_min_new::float8 vnew, tm_vac_min_new_w::float8 vnew_w, tm_vac_usg::float8 vusg, inj_status,
                  games_since_return::float8 gsr, b2b_played, team_three_in_4, team_four_in_6, travel_east, high_alt_venue,
                  days_rest::float8 days_rest, starter_share_l10::float8 share, started_last::float8 started_last,
                  min_l3::float8 min_l3, min_l10::float8 min_l10, role_up::int role_up, role_down::int role_down,
                  usg_l10::float8 usg_l10, fta_l10::float8 fta_l10, team_season_game_no::float8 gno, {props}
                FROM nba_research.x2_signals_player""")
    game = q("""SELECT game_date::text d, game_id, spread_home::float8 spread_home, total::float8 total, crew_fta_vs_lg::float8 crew_fta,
                  crew_pf_vs_lg::float8 crew_pf, env_pts_ratio::float8 env_pts FROM nba_research.x2_signals_game""")
    logs = q("""SELECT replace(player_id::text, 'nba_', '') pid, game_date::text d, min::float8 mins, pts::float8 pts, reb::float8 reb,
                  ast::float8 ast, fg3m::float8 fg3m FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01'""")
    conn.close()
    return legs, sig, game, logs


def season_of(d):
    y, m = int(d[:4]), int(d[5:7])
    s = y if m >= 8 else y - 1
    return f"{s}-{str(s + 1)[2:]}"


def norm_prop(p):
    if p.startswith("1h_") or p.startswith("1q_"):
        suf = "_h1" if p[1] == "h" else "_q1"
        base = p[3:]
        base = {"pts_+_rebs_+_asts": "pra"}.get(base, base)
        return base + suf
    return p


def prepare(legs, sig, game, logs):
    a = legs
    for c in ("line", "mult", "won", "p_mkt", "mean10", "sd10", "actual", "n_books"):
        a[c] = pd.to_numeric(a[c], errors="coerce").astype(float)
    a["prop"] = a.prop.map({p: norm_prop(p) for p in a.prop.unique()})
    a["void"] = a.void.fillna(False).astype(bool)
    a.loc[a.void, "won"] = np.nan
    a.loc[(a.app == "betr") & (a.line_type == "regular"), "mult"] = 1.0
    a = a[a.mult.notna() & (a.mult > 0) & ~((a.app == "betr") & (a.line_type != "regular"))]
    a = a[~((a.app == "prizepicks") & (np.abs((a.line % 1) - 0.5) > 0.01))]           # PrizePicks: half-point lines only
    # known defect: wrong Bovada price on rebounds 2026-10-20..11-04 (X2_PMKT_AUDIT)
    a.loc[(a.prop == "rebounds") & (a.d >= "2026-10-20") & (a.d <= "2026-11-04") & (a.n_books <= 2), "p_mkt"] = np.nan
    a["dec"] = a.mult * a.app.map(BASE_DEC)
    a["pid"] = a.player_id.map(lambda v: "" if pd.isna(v) else str(int(v)))
    sig = sig.drop_duplicates(["d", "pid"]).copy()
    num = [c for c in sig.columns if c not in ("d", "pid", "season", "game_id", "team_id", "position", "inj_status")]
    for c in num:
        sig[c] = pd.to_numeric(sig[c].map(lambda v: np.nan if v is None else float(v)), errors="coerce")
    avail = sig[~sig.inj_status.isin(["Out", "Doubtful"]) & (sig.min_l10 >= 15)]
    sig["urank"] = avail.groupby(["d", "team_id"]).usg_l10.rank(ascending=False, method="first")
    a = a.merge(sig.drop(columns=["season", "game_id"]), on=["d", "pid"], how="left")
    game = game.drop_duplicates(["d", "game_id"])
    a = a.merge(game, on=["d", "game_id"], how="left")
    a["tspread"] = np.where(a.is_home == 1, a.spread_home, -a.spread_home)            # negative = this team favoured
    a.loc[a.is_home.isna(), "tspread"] = np.nan
    # game-log means: last 3 played games, and previous season average (strictly earlier data)
    lg = logs[logs.mins > 0].copy()
    lg["season"] = lg.d.map({d: season_of(d) for d in lg.d.unique()})
    lg = lg.sort_values(["pid", "d"])
    lg["points"], lg["rebounds"], lg["assists"], lg["threes_made"] = lg.pts, lg.reb, lg.ast, lg.fg3m
    lg["pra"] = lg.pts + lg.reb + lg.ast
    lg["pts_reb"], lg["pts_ast"], lg["reb_ast"] = lg.pts + lg.reb, lg.pts + lg.ast, lg.reb + lg.ast
    prev = lg.groupby(["pid", "season"])[CORE].mean()
    cnt = lg.groupby(["pid", "season"]).size()
    prev = prev[cnt >= 20].stack().rename("prev_avg").reset_index()
    prev.columns = ["pid", "prev_season", "prop", "prev_avg"]
    a["prev_season"] = a.season.map({"2024-25": "2023-24", "2025-26": "2024-25", "2026-27": "2025-26"})
    a = a.merge(prev, on=["pid", "prev_season", "prop"], how="left")
    days = {p: (g.d.values, {c: g[c].values.astype(float) for c in CORE}) for p, g in lg.groupby("pid")}
    keys = a[["pid", "prop", "d"]].drop_duplicates()
    keys = keys[keys.prop.isin(CORE)]
    l3 = []
    for p, pr, d in keys.itertuples(index=False):
        v = days.get(p)
        i = 0 if v is None else int(np.searchsorted(v[0], d))
        l3.append(float(v[1][pr][i - 3:i].mean()) if i >= 3 else np.nan)
    keys = keys.assign(mean3=l3)
    a = a.merge(keys, on=["pid", "prop", "d"], how="left")
    a["per"] = np.where(a.season == "2024-25", "2425", np.where(a.season == "2025-26", "2526",
                        np.where(a.d <= A_END, "26A", "26B")))
    # a prop with no earlier season on a history app (period props, some stat props) uses the current-season split
    h = a[a.app.isin(HIST) & (a.season != "2026-27") & a.won.notna()].groupby(["app", "prop"]).size()
    newp = a.app.isin(HIST) & ~pd.MultiIndex.from_arrays([a.app, a["prop"]]).isin(list(h[h >= MIN_SEL_N].index))
    emit("SPLIT", "current-season split for: " + ", ".join(sorted((a.app[newp] + ":" + a["prop"][newp]).unique())))
    cur = ~a.app.isin(HIST) | newp
    a["sel"] = np.where(cur, (a.season == "2026-27") & (a.d <= CUR_SEL_END), a.season != "2026-27")
    a["oos"] = np.where(cur, a.d > CUR_SEL_END, a.season == "2026-27")
    a["gkey"] = a.game_id.fillna(a.team).fillna(a.name_key)
    a["tie"] = [zlib.crc32(f"{d}|{n}|{p}|{s}".encode()) for d, n, p, s in zip(a.d, a.name_key, a.prop, a.side)]
    return a.reset_index(drop=True)


# ------------------------------------------------------------------ statistics
class Stats:
    """per app: shuffled outcomes (within day x prop x side x line_type x multiplier bucket) and matched base pnl."""

    def __init__(self, a, seed=11):
        rng = np.random.default_rng(seed)
        won = a.won.values
        ok = np.isfinite(won)
        self.pos = np.full(len(a), -1)
        self.W = {}
        self.app = a.app.values
        self.dec = a.dec.values
        for app in APPS:
            idx = np.flatnonzero(ok & (self.app == app))
            if not len(idx):
                continue
            self.pos[idx] = np.arange(len(idx))
            sub = a.iloc[idx]
            strata = pd.MultiIndex.from_arrays([sub.d, sub["prop"], sub.side, sub.line_type,
                                                np.floor(np.log(sub.mult.values) / np.log(1.05))]).factorize()[0]
            w = won[idx].astype(np.int8)
            order = np.argsort(strata, kind="stable")
            W = np.empty((NSHUF, len(idx)), np.int8)
            for k in range(NSHUF):
                W[k, order] = w[np.lexsort((rng.random(len(idx)), strata))]
            self.W[app] = W
            log(f"placebo {app}: {len(idx):,} legs")
        pnl = np.where(ok, np.nan_to_num(won) * a.dec.values - 1, np.nan)
        a["pnl"] = pnl
        a["base"] = a.groupby(["app", "per", "sel", "prop", "side", "line_type"]).pnl.transform("mean")
        self.d = a.d.values
        self.won, self.pnl, self.base = won, pnl, a.base.values

    def measure(self, idx, placebo=True):
        """idx: row numbers (may span apps). flat leg ROI with day-block bootstrap, placebo p, matched-base lift."""
        idx = idx[self.pos[idx] >= 0]
        n = len(idx)
        if not n:
            return dict(n=0, days=0, per_day=np.nan, hit=np.nan, roi=np.nan, lo=np.nan, hi=np.nan, p=np.nan, lift=np.nan, se=np.nan)
        pnl = self.pnl[idx]
        u, di = np.unique(self.d[idx], return_inverse=True)
        N = np.bincount(di, weights=pnl)
        D = np.bincount(di).astype(float)
        s = np.random.default_rng(7).integers(0, len(u), (NBOOT, len(u)))
        r = N[s].sum(1) / D[s].sum(1)
        roi = float(pnl.mean())
        p = np.nan
        if placebo:
            sh = np.zeros(NSHUF)
            apps = self.app[idx]
            for app in np.unique(apps):
                j = idx[apps == app]
                sh += (self.W[app][:, self.pos[j]] * self.dec[j]).sum(1) - len(j)
            p = float((1 + (sh / n >= roi - 1e-12).sum()) / (NSHUF + 1))
        return dict(n=n, days=len(u), per_day=n / len(u), hit=float(self.won[idx].mean()), roi=roi, lo=float(np.quantile(r, .025)),
                    hi=float(np.quantile(r, .975)), p=p, lift=float(roi - np.nanmean(self.base[idx])), se=float(r.std()))


# ------------------------------------------------------------------ cells
def q_(a, col, mask, q):
    v = a.loc[mask, col].dropna()
    return float(v.quantile(q)) if len(v) else np.nan


def build_cells(a):
    """-> list of (family, sub, cell, app, boolean row mask). Thresholds from that app's selection window only."""
    cells = []
    O, U = a.side == "O", a.side == "U"
    core = a["prop"].isin(CORE)
    reg = a.line_type == "regular"
    for app in APPS:
        A = a.app == app
        S = A & a.sel & reg
        def add(fam, sub, name, m):
            cells.append((fam, sub, name, app, (A & m).values))
        R = reg
        # 1 teammate out / return
        star = R & O & a["prop"].isin(["points", "assists", "rebounds", "pra"])
        v75 = q_(a, "vnew", S & (a.vnew > 0), .75)
        u75 = q_(a, "vusg", S & (a.vusg > 0), .75)
        add(1, "out_over", "new>=20_top2", star & (a.vnew >= 20) & (a.urank <= 2))
        add(1, "out_over", "new>=20_top4", star & (a.vnew >= 20) & (a.urank <= 4))
        add(1, "out_over", "new>=q75_top3", star & (a.vnew >= v75) & (a.urank <= 3))
        add(1, "out_over", "vacusg>=q75_top3", star & (a.vusg >= u75) & (a.urank <= 3))
        add(1, "out_over", "known_at_board>=20_top3", star & (a.vnew_w >= 20) & (a.urank <= 3))
        add(1, "out_over", "late_news>=20_top3", star & (a.vnew - a.vnew_w >= 20) & (a.urank <= 3))
        ret = R & U & core
        add(1, "return_under", "games1-3", ret & a.gsr.between(0, 2))
        add(1, "return_under", "first_game", ret & (a.gsr == 0))
        add(1, "return_under", "games1-3_min>=24", ret & a.gsr.between(0, 2) & (a.min_l10 >= 24))
        # 2 blowout / spread (fixed thresholds)
        starter, bench = a.share >= .8, (a.share <= .2) & (a.min_l10 >= 12)
        hi_tot = q_(a, "total", S, .66)
        add(2, "fav10_starter_under", "fixed", R & U & core & starter & (a.tspread <= -10))
        add(2, "dog10_starter_under", "fixed", R & U & core & starter & (a.tspread >= 10))
        add(2, "tight3_hightotal_over", "fixed", R & O & core & (a.tspread.abs() <= 3) & (a.total >= hi_tot))
        add(2, "big10_bench_over", "fixed", R & O & core & bench & (a.tspread.abs() >= 10))
        # 3 rest and schedule
        heavy = R & U & core & (a.min_l10 >= 30)
        add(3, "b2b_under", "fixed", heavy & (a.b2b_played == 1))
        add(3, "3in4_under", "fixed", heavy & (a.team_three_in_4 == 1))
        add(3, "4in6_under", "fixed", heavy & (a.team_four_in_6 == 1))
        add(3, "east_travel_under", "fixed", heavy & (a.travel_east == 1))
        add(3, "altitude_under", "fixed", heavy & (a.high_alt_venue == 1) & (a.is_home == 0))
        add(3, "rest4_over", "fixed", R & O & core & a.days_rest.between(4, 30))
        # 4 referee crews
        fh, fl = q_(a, "crew_fta", S, .8), q_(a, "crew_fta", S, .2)
        ph, pl = q_(a, "crew_pf", S, .8), q_(a, "crew_pf", S, .2)
        ft75 = q_(a, "fta_l10", S & a["prop"].isin(SCORING), .75)
        pts = R & a["prop"].isin(SCORING) & (a.fta_l10 >= ft75)
        foul = R & a["prop"].isin(["personal_fouls", "turnovers", "fta", "ftm"])
        add(4, "crew_scoring", "hiFTA_highFTAplayer_over", pts & O & (a.crew_fta >= fh))
        add(4, "crew_scoring", "loFTA_highFTAplayer_under", pts & U & (a.crew_fta <= fl))
        add(4, "crew_fouls_tov_ft", "hiPF_over", foul & O & (a.crew_pf >= ph))
        add(4, "crew_fouls_tov_ft", "loPF_under", foul & U & (a.crew_pf <= pl))
        # 6 fantasy and combos
        for sub, plist in (("fantasy", ["fantasy_points"]), ("combos", COMBO)):
            P = R & a["prop"].isin(plist)
            t1 = a[S & P].groupby("prop").line.quantile(1 / 3).to_dict()
            t2 = a[S & P].groupby("prop").line.quantile(2 / 3).to_dict()
            lo, hi = a["prop"].map(t1).astype(float), a["prop"].map(t2).astype(float)
            z = (a.line - a.mean10) / a.sd10.where(a.sd10 > 0)
            zh, zl = z[S & P].quantile(.75), z[S & P].quantile(.25)
            for side, m in (("under", U), ("over", O)):
                add(6, sub, f"{side}_all", P & m)
                add(6, sub, f"{side}_lowline", P & m & (a.line <= lo))
                add(6, sub, f"{side}_midline", P & m & (a.line > lo) & (a.line <= hi))
                add(6, sub, f"{side}_highline", P & m & (a.line > hi))
            add(6, sub, "under_line_far_above_mean", P & U & (z >= zh))
            add(6, sub, "over_line_far_below_mean", P & O & (z <= zl))
        # 7 role change
        gap = a.min_l3 - a.min_l10
        g90, g10 = gap[S].quantile(.9), gap[S].quantile(.1)
        add(7, "role_up_over", "role_up_flag", R & O & core & (a.role_up == 1))
        add(7, "role_up_over", "min_gap>=q90", R & O & core & (gap >= g90))
        add(7, "role_up_over", "new_starter", R & O & core & (a.started_last == 1) & (a.share <= .3))
        add(7, "role_down_under", "role_down_flag", R & U & core & (a.role_down == 1))
        add(7, "role_down_under", "min_gap<=q10", R & U & core & (gap <= g10))
        add(7, "role_down_under", "benched_last", R & U & core & (a.started_last == 0) & (a.share >= .7))
    # 5 period props (all priced line types)
    per = a["prop"].str.contains(r"_(?:q[1-4]|h[12])$")
    base = a["prop"].str.replace(r"_(?:q[1-4]|h[12])$", "", regex=True)
    full = pd.Series(np.nan, index=a.index)
    for b in ("points", "rebounds", "assists", "threes_made"):
        full[base == b] = a.loc[base == b, f"{b}_m10"]
    full[base == "pra"] = a.points_m10 + a.rebounds_m10 + a.assists_m10
    for app in APPS:
        A = a.app == app
        S = A & a.sel & per
        if not (A & per).sum():
            continue
        t = pd.DataFrame(dict(p=a.loc[S, "prop"], x=a.loc[S, "actual"], f=full[S])).dropna()
        share = (t.groupby("p").x.sum() / t.groupby("p").f.sum()).to_dict()   # period share from the earlier window
        edge = (a["prop"].map(share).astype(float) * full - a.line) / np.sqrt(a.line + .5)
        hi, lo = edge[S].quantile(.75), edge[S].quantile(.25)
        for name, m in (("all_over", O), ("all_under", U), ("over_line_low_vs_share", O & (edge >= hi)),
                        ("under_line_high_vs_share", U & (edge <= lo))):
            cells.append((5, "period_props", name, app, (A & per & m).values))
        emit("F5share", f"{app} shares " + " ".join(f"{k}={v:.3f}" for k, v in share.items() if np.isfinite(v)))
    # 8 early season: thresholds from PP+UD history openings for every app (current-only apps have no later early games)
    early = reg & core & (a.gno <= 15)
    diff = (a.line - a.prev_avg * a.env_pts.fillna(1.0)) / np.sqrt(a.line + .5)
    H = early & a.app.isin(["prizepicks", "underdog"]) & (a.season != "2026-27")
    hi, lo = diff[H].quantile(.75), diff[H].quantile(.25)
    emit("F8thr", f"line minus lastavg*env (z) q25={lo:.3f} q75={hi:.3f}")
    for app in APPS:
        A = a.app == app
        for name, m in (("under_all", U), ("under_all_env<1", U & (a.env_pts < 1)), ("under_line_above_lastyr", U & (diff >= hi)),
                        ("under_line_above_lastyr_env<1", U & (diff >= hi) & (a.env_pts < 1)),
                        ("over_line_below_lastyr", O & (diff <= lo))):
            cells.append((8, "early_season", name, app, (A & early & m).values))
    # 9 cross-app line agreement (regular lines, one line per app = the one nearest that app's median)
    r = a[reg & (a.pid != "")]
    k = ["d", "pid", "prop", "side"]
    med = r.groupby(k + ["app"]).line.transform("median")
    one = r.assign(gapm=(r.line - med).abs()).sort_values("gapm", kind="stable").drop_duplicates(k + ["app"])
    wide = one.pivot_table(index=k, columns="app", values="line", aggfunc="first")
    j = one[k + ["app", "line"]].join(wide, on=k)
    sign = np.where(j.side == "O", 1.0, -1.0)
    for thr in (0.5, 1.0):
        cnt = np.zeros(len(j))
        for other in wide.columns:
            d = (j[other].values - j.line.values) * sign
            cnt += np.where((j.app != other).values & (d >= thr - 1e-6), 1, 0)
        pick = pd.Series(False, index=a.index)
        pick.loc[j.index[cnt >= 2]] = True
        for app in APPS:
            A = a.app == app
            tag = "0.5" if thr == .5 else "1.0"
            cells.append((9, "softest_line", f"over_{tag}", app, (A & pick & O).values))
            cells.append((9, "softest_line", f"under_{tag}", app, (A & pick & U).values))
            cells.append((9, "softest_line", f"both_{tag}", app, (A & pick).values))
    return cells


# ------------------------------------------------------------------ slips
def ud_scale(date, structure, n, miss):
    """payout table in force on the date / today's."""
    old = date < "2026-02-20"
    if structure == "standard":
        return 3 / 3.5 if n == 2 and old else 1.0
    if n == 3 and old:
        return 3 / 3.25 if miss == 0 else 1 / 1.09
    if n == 4 and date < "2026-07-30":
        return 6 / 7.2 if miss == 0 else 1.5 / 1.4
    return 1.0


class Pricer:
    def __init__(self):
        self.cache = {}

    def pay(self, app, structure, mults, res, date, mode="conservative"):
        key = (app, structure, mults, res, mode)
        v = self.cache.get(key)
        if v is None:
            legs = [dict(line_type="standard", mult=m, side="over", game_id=f"g{i}", team=f"t{i}", player=f"p{i}", tier="REGULAR")
                    for i, m in enumerate(mults)]
            v = self.cache[key] = PR.slip_payout(app, structure, legs, list(res), mode=mode)
        if app == "underdog" and v:
            v *= ud_scale(date, structure, len(mults), res.count("miss"))
        return v


def risk(day, ret):
    pnl = ret - 1
    u, i = np.unique(day, return_inverse=True)
    dp = np.bincount(i, weights=pnl)
    cum = np.concatenate([[0.0], np.cumsum(dp)])
    peak = np.maximum.accumulate(cum)
    streak = bs = dr = bd = 0
    top = 0.0
    for k, x in enumerate(dp):
        streak = streak + 1 if x < -1e-9 else 0
        bs = max(bs, streak)
        if cum[k + 1] > top + 1e-9:
            top, dr = cum[k + 1], 0
        else:
            dr += 1
        bd = max(bd, dr)
    return dict(slips=len(ret), days=len(u), spd=len(ret) / len(u), roi=float(pnl.mean()), ld=int((dp < -1e-9).sum()), streak=bs,
                dd=float((peak - cum).max()), drought=bd)


def make_slips(a, mask, n):
    """one leg per game and per player, each leg once; order: market probability, then an outcome-independent hash."""
    s = a[mask].sort_values(["d", "p_mkt", "tie"], ascending=[True, False, True], na_position="last")
    out = []
    for d, g in s.groupby("d", sort=True):
        rows = list(zip(g.index, g.gkey, g.pid.where(g.pid != "", g.name_key)))
        while len(rows) >= n:
            cur, games, players, rest = [], set(), set(), []
            for row in rows:
                i, gm, pl = row
                if len(cur) < n and gm not in games and pl not in players:
                    cur.append(i); games.add(gm); players.add(pl)
                else:
                    rest.append(row)
            if len(cur) < n:
                break
            out.append((d, cur))
            rows = rest
    return out


def slip_report(a, fam, sub, name, app, mask, pricer, transfer=False):
    won, mult = a.won.values, a.mult.values
    is_oos = a.oos.values | (transfer & (a.season.values != "2024-25"))
    res = np.where(np.isnan(won), "void", np.where(won > .5, "hit", "miss"))
    for structure, n in STRUCT[app]:
        slips = make_slips(a, mask, n)
        if not slips:
            continue
        day = np.array([d for d, _ in slips])
        ret = np.array([pricer.pay(app, structure, tuple(round(float(mult[i]), 3) for i in l), tuple(res[i] for i in l), d)
                        for d, l in slips])
        per = np.array([a.per.values[l[0]] for _, l in slips])
        oos = np.array([is_oos[l[0]] for _, l in slips])
        if not oos.sum():
            continue
        m = risk(day[oos], ret[oos])
        by = {p: float(ret[per == p].mean() - 1) for p in ("2425", "2526", "26A", "26B") if (per == p).any()}
        emit("SLIP", f"F{fam} {sub}/{name} {app} {structure}{n}: OOS slips={m['slips']} /day={m['spd']:.1f} roi={pc(m['roi'])} "
                     f"losingdays={m['ld']}/{m['days']} streak={m['streak']} maxdd={m['dd']:.1f} drought={m['drought']} | "
             + " ".join(f"{p}={pc(v)}" for p, v in by.items()))


# ------------------------------------------------------------------ diagnostics
def diagnostics(a, cells):
    reg = (a.line_type == "regular") & a["prop"].isin(["points", "assists", "rebounds", "pra"]) & (a.side == "O")
    gap = a.line - a.mean10
    for app in APPS:
        A = a.app == app
        for lab, m in (("teammate_new_out_top3", reg & (a.vnew >= 20) & (a.urank <= 3)),
                       ("normal_top3", reg & (a.vnew < 1) & (a.urank <= 3)),
                       ("returning_1-3", reg & a.gsr.between(0, 2))):
            g = gap[A & m].dropna()
            res = (a.actual - a.line)[A & m & a.won.notna()]
            if len(g):
                emit("F1line", f"{app} {lab}: n={len(g)} line-mean10={g.mean():+.3f} actual-line={res.mean():+.3f} "
                               f"over_rate={pc(a.won[A & m].mean())}")
    # role lag: 0 = line follows the 10-game mean, 1 = follows the last 3
    move = a.mean3 - a.mean10
    lam = (a.line - a.mean10) / move
    base = (a.line_type == "regular") & a["prop"].isin(CORE) & (a.side == "O") & (move.abs() >= 2)
    for app in APPS:
        A = a.app == app
        for lab, m in (("role_up", a.role_up == 1), ("role_down", a.role_down == 1), ("stable", (a.role_up == 0) & (a.role_down == 0))):
            x = lam[A & base & m].dropna()
            if len(x):
                emit("F7lag", f"{app} {lab}: n={len(x)} median_lambda={x.median():.3f}")
    # period props against the same stat over the full game
    per = a["prop"].str.contains(r"_(?:q[1-4]|h[12])$")
    basep = a["prop"].str.replace(r"_(?:q[1-4]|h[12])$", "", regex=True)
    for app in APPS:
        A = a.app == app
        P = A & per
        if not P.sum():
            continue
        same = A & ~per & (a.line_type == "regular") & a["prop"].isin(basep[P].unique()) & a.d.isin(a.d[P].unique())
        for side in ("O", "U"):
            emit("F5soft", f"{app} {side}: period n={int((P & (a.side == side)).sum())} roi={pc(a.pnl[P & (a.side == side)].mean())} | "
                           f"full game same stats/days n={int((same & (a.side == side)).sum())} roi={pc(a.pnl[same & (a.side == side)].mean())}")
        g = a[P & (a.side == "O")].groupby(["prop", "line_type"]).pnl.agg(["size", "mean"])
        emit("F5types", f"{app} over by prop/line_type: " + "; ".join(f"{i[0]}/{i[1]} n={int(r['size'])} {pc(r['mean'])}"
                                                                   for i, r in g.iterrows() if r["size"] >= 100))


# ------------------------------------------------------------------ 10 correlated pairs
def pos_group(p):
    s = str(p or "").upper()[:1]
    return s if s in ("G", "F", "C") else "?"


def pair_classes(x):
    x["pg"] = x.position.map(pos_group)
    x["role"] = np.where(x.urank <= 2, "P", "S")
    x["cls"] = [f"{p}|{g}|{r}" for p, g, r in zip(x["prop"], x.pg, x.role)]
    return x


def game_pairs(g):
    i, j = np.triu_indices(len(g), 1)
    pid = g.pid.values
    keep = pid[i] != pid[j]
    return i[keep], j[keep]


def phi_tables(a):
    """over-over correlation per (condition, relation, class pair) on 2024-26 PrizePicks regular lines (earlier window only)."""
    x = a[(a.app == "prizepicks") & (a.season != "2026-27") & (a.line_type == "regular") & (a.side == "O") & a["prop"].isin(CORE)
          & a.won.notna() & a.game_id.notna() & a.team.notna()]
    x = x.drop_duplicates(["d", "pid", "prop"]).copy()
    x = pair_classes(x)
    names = sorted(x.cls.unique())
    code = {c: k for k, c in enumerate(names)}
    x["c"] = x.cls.map(code)
    C = len(names)
    tq = x.drop_duplicates(["d", "game_id"]).total.dropna()
    thi, tlo = float(tq.quantile(.75)), float(tq.quantile(.25))
    acc = {k: np.zeros((4, 2 * C * C)) for k in ("all", "hi_total", "lo_total")}
    for _, g in x.groupby(["d", "game_id"]):
        i, j = game_pairs(g)
        c, team, w, t = g.c.values, g.team.values, g.won.values, g.total.iloc[0]
        swap = c[i] > c[j]
        i, j = np.where(swap, j, i), np.where(swap, i, j)
        rel = (team[i] != team[j]).astype(int)                       # 0 same team, 1 opposing
        key = rel * C * C + c[i] * C + c[j]
        conds = ["all"] + (["hi_total"] if t >= thi else []) + (["lo_total"] if t <= tlo else [])
        for row, v in enumerate((np.ones(len(i)), w[i], w[j], w[i] * w[j])):
            b = np.bincount(key, weights=v, minlength=2 * C * C)
            for k in conds:
                acc[k][row] += b
    out = {}
    for cond, m in acc.items():
        n, sa, sb, sab = m
        for key in np.flatnonzero(n >= 50):
            pa, pb = sa[key] / n[key], sb[key] / n[key]
            den = np.sqrt(pa * (1 - pa) * pb * (1 - pb))
            if den > 0:
                rel, rest = divmod(int(key), C * C)
                ca, cb = divmod(rest, C)
                out[(cond, rel, names[ca], names[cb])] = (float((sab[key] / n[key] - pa * pb) / den), int(n[key]))
    return out, thi, tlo


def pairs_family(a, stats):
    allphi, thi, tlo = phi_tables(a)
    phi = {k: v for k, v in allphi.items() if v[1] >= 500}
    strong = {k: v for k, v in phi.items() if abs(v[0]) >= .10}
    emit("F10phi", f"pair types n>=500: {len(phi)}; |phi|>=0.10: {len(strong)} (same team {sum(k[1] == 0 for k in strong)}, "
                   f"opposing {sum(k[1] == 1 for k in strong)}); total cuts hi>={thi:.1f} lo<={tlo:.1f}")
    for rel in (0, 1):
        top = sorted([(k, v) for k, v in phi.items() if k[1] == rel], key=lambda kv: -abs(kv[1][0]))[:8]
        for k, v in top:
            emit("F10top", f"{'same' if rel == 0 else 'opp'} {k[0]} {k[2]} x {k[3]} phi={v[0]:+.3f} n={v[1]}")
    named = (("G_assists x teammate_points (O,O)", 0, "all", lambda u, v: u.startswith("assists|G|P") and v.startswith("points|")),
             ("opposing primary points hi_total (O,O)", 1, "hi_total", lambda u, v: u.startswith("points|") and v.startswith("points|")
              and u.endswith("P") and v.endswith("P")),
             ("opposing centre rebounds lo_total (U,U)", 1, "lo_total", lambda u, v: u.startswith("rebounds|C") and v.startswith("rebounds|C")))
    for lab, rel, cond, f in named:
        rows = [v for k, v in allphi.items() if k[0] == cond and k[1] == rel and (f(k[2], k[3]) or f(k[3], k[2]))]
        if rows:
            n = sum(r[1] for r in rows)
            emit("F10named", f"{lab}: history phi={sum(r[0] * r[1] for r in rows) / n:+.3f} joint_n={n} max={max(r[0] for r in rows):+.3f}")
        else:
            emit("F10named", f"{lab}: no class pair with n>=500")
    rng = np.random.default_rng(5)
    for app in ("prizepicks", "betr"):
        x = a[(a.app == app) & (a.season == "2026-27") & (a.line_type == "regular") & a["prop"].isin(CORE) & a.game_id.notna()
              & a.team.notna() & (a.p_mkt >= .5)]
        x = pair_classes(x.drop_duplicates(["d", "pid", "prop", "side"]).copy())
        for rel_want, lab in ((1, "opposing_placeable"), (0, "same_team_BLOCKED")):
            cand = []
            for (d, gm), g in x.groupby(["d", "game_id"]):
                i, j = game_pairs(g)
                team, cls, side, p = g.team.values, g.cls.values, g.side.values, g.p_mkt.values
                t, ix = g.total.iloc[0], g.index.values
                conds = ["all"] + (["hi_total"] if t >= thi else []) + (["lo_total"] if t <= tlo else [])
                for u, v in zip(i, j):
                    rel = int(team[u] != team[v])
                    if rel != rel_want:
                        continue
                    ca, cb = sorted((cls[u], cls[v]))
                    best = 0.0
                    for c in conds:
                        e = strong.get((c, rel, ca, cb))
                        if e:
                            corr = e[0] if side[u] == side[v] else -e[0]
                            best = max(best, corr)
                    if best >= .10:
                        cand.append((d, -best, -p[u] * p[v], gm, ix[u], ix[v]))
            cand.sort()
            chosen, used, pg = [], set(), {}
            for d, _, _, gm, u, v in cand:
                pu, pv = (d, a.pid.at[u]), (d, a.pid.at[v])
                if pu in used or pv in used or pg.get((d, gm), 0) >= 2:
                    continue
                used |= {pu, pv}
                pg[(d, gm)] = pg.get((d, gm), 0) + 1
                chosen.append((d, u, v))
            for per in ("26A", "26B", "both"):
                ch = [c for c in chosen if per == "both" or a.per.at[c[1]] == per]
                ch = [c for c in ch if np.isfinite(a.won.at[c[1]]) and np.isfinite(a.won.at[c[2]])]
                if not ch:
                    emit("F10slip", f"{app} {lab} {per}: no pairs")
                    continue
                U = np.array([c[1] for c in ch]); V = np.array([c[2] for c in ch])
                D = np.array([c[0] for c in ch])
                wu, wv = a.won.values[U], a.won.values[V]
                joint = float((wu * wv).mean())
                prod = float(wu.mean() * wv.mean())
                struct = "power" if app == "prizepicks" else "perfect"
                line = f"{app} {lab} {per}: pairs={len(ch)} /day={len(ch) / len(set(D)):.1f} hitA={pc(wu.mean())} hitB={pc(wv.mean())} " \
                       f"joint={pc(joint)} product={pc(prod)}"
                # re-paired control: the same legs, partners shuffled within the day
                ctl = []
                _, di = np.unique(D, return_inverse=True)
                order = np.argsort(di, kind="stable")
                for _k in range(200):
                    perm = np.lexsort((rng.random(len(V)), di))
                    z = np.empty(len(V)); z[order] = wv[perm]
                    ctl.append((wu * z).mean())
                line += f" repaired_joint={pc(np.mean(ctl))} p_vs_repaired={(1 + sum(c >= joint - 1e-12 for c in ctl)) / 201:.3f}"
                if rel_want == 1:
                    for mode in ("conservative", "central"):
                        legs = [dict(line_type="standard", mult=1.0, side="over", game_id="g", team="a", player="1", tier="REGULAR"),
                                dict(line_type="standard", mult=1.0, side="over", game_id="g", team="b", player="2", tier="REGULAR")]
                        pay = PR.slip_payout(app, struct, legs, ["hit", "hit"], mode=mode)
                        ret = wu * wv * pay
                        line += f" | {mode} pays {pay}x roi={pc(ret.mean() - 1)}"
                        if mode == "conservative":
                            r = risk(D, ret)
                            u_, i_ = np.unique(D, return_inverse=True)
                            N, Dn = np.bincount(i_, weights=ret - 1), np.bincount(i_).astype(float)
                            s = np.random.default_rng(7).integers(0, len(u_), (NBOOT, len(u_)))
                            b = N[s].sum(1) / Dn[s].sum(1)
                            W = stats.W[app]
                            sh = (W[:, stats.pos[U]] * W[:, stats.pos[V]]).mean(1) * pay - 1
                            line += f" CI[{pc(np.quantile(b, .025))},{pc(np.quantile(b, .975))}] se={b.std():.4f} placebo_p={(1 + (sh >= ret.mean() - 1 - 1e-12).sum()) / 201:.3f}" \
                                    f" losingdays={r['ld']}/{r['days']} streak={r['streak']} maxdd={r['dd']:.1f} drought={r['drought']}"
                emit("F10slip", line)


# ------------------------------------------------------------------ main
def run(a):
    stats = Stats(a)
    cells = build_cells(a)
    log(f"cells: {len(cells)}")
    sel, oos, per = a.sel.values.astype(bool), a.oos.values.astype(bool), a.per.values
    res = []
    for fam, sub, name, app, m in cells:
        idx = np.flatnonzero(m)
        if not len(idx):
            continue
        row = dict(family=fam, sub=sub, cell=name, app=app, mask=m)
        row["SEL"] = stats.measure(idx[sel[idx]])
        row["OOS"] = stats.measure(idx[oos[idx]])
        for p in ("2526", "26A", "26B"):
            row[p] = stats.measure(idx[per[idx] == p], placebo=p != "2526")
        res.append(row)
    # choose on the earlier window
    best = {}
    for r in res:
        s = r["SEL"]
        if s["n"] >= MIN_SEL_N and s["days"] >= MIN_SEL_DAYS:
            k = (r["family"], r["sub"], r["app"])
            if k not in best or s["roi"] > best[k]["SEL"]["roi"]:
                best[k] = r
    # family 8, current-only apps: rule transferred from the pooled PP + UD history choice
    pool = {}
    for r in res:
        if r["family"] == 8 and r["app"] in ("prizepicks", "underdog") and r["SEL"]["n"] >= MIN_SEL_N:
            x = pool.setdefault(r["cell"], [0.0, 0])
            x[0] += r["SEL"]["roi"] * r["SEL"]["n"]; x[1] += r["SEL"]["n"]
    if pool:
        pick = max(pool, key=lambda c: pool[c][0] / pool[c][1])
        emit("F8pick", f"transferred cell for sleeper/fliff: {pick} " + " ".join(f"{c}={pc(v[0] / v[1])}({v[1]})" for c, v in pool.items()))
        for r in res:
            if r["family"] == 8 and r["app"] in ("sleeper", "fliff") and r["cell"] == pick:
                ix = np.flatnonzero(r["mask"])
                r["OOS"] = stats.measure(ix[per[ix] != "2425"])
                r["transfer"] = True
                best[(8, "early_season", r["app"])] = r
    for r in res:
        r["chosen"] = best.get((r["family"], r["sub"], r["app"])) is r
    for r in res:
        def t(k):
            s = r[k]
            if not s["n"]:
                return "-"
            out = f"{s['n']}/{s['per_day']:.1f}d hit{pc(s['hit'])} roi{pc(s['roi'])}"
            if k != "2526":
                out += f"[{pc(s['lo'])},{pc(s['hi'])}] p{s['p']:.3f} lift{pc(s['lift'])}"
            return out
        r["text"] = f"F{r['family']} {r['sub']}/{r['cell']} {r['app']}{' *' if r['chosen'] else ''} | SEL {t('SEL')} | OOS {t('OOS')} | " \
                    f"26A {t('26A')} | 26B {t('26B')} | 2526 {t('2526')}"
        emit("CHOSEN" if r["chosen"] else "CELL", r["text"])
    # family level: the chosen cells of every sub-family and app, legs counted once
    pricer = Pricer()
    for fam in range(1, 10):
        groups = [("ALL", [r for r in res if r["family"] == fam and r["chosen"]])]
        for sub in sorted({r["sub"] for r in res if r["family"] == fam}):
            groups.append((sub, [r for r in res if r["family"] == fam and r["chosen"] and r["sub"] == sub]))
        for lab, rs in groups:
            if not rs:
                emit("FAMILY", f"F{fam} {lab}: no cell reached {MIN_SEL_N} selection legs")
                continue
            m = np.zeros(len(a), bool)
            for r in rs:
                if r.get("transfer"):
                    m |= r["mask"] & (per != "2425")
                else:
                    m |= r["mask"] & oos
            ix = np.flatnonzero(m)
            for p, j in (("OOS", ix), ("26A", ix[per[ix] == "26A"]), ("26B", ix[per[ix] == "26B"])):
                s = stats.measure(j)
                if not s["n"]:
                    emit("FAMILY", f"F{fam} {lab} {p}: no legs")
                    continue
                sd = s["se"] * np.sqrt(s["n"])
                emit("FAMILY", f"F{fam} {lab} {p}: n={s['n']} /day={s['per_day']:.1f} hit={pc(s['hit'])} roi={pc(s['roi'])} "
                               f"CI[{pc(s['lo'])},{pc(s['hi'])}] p={s['p']:.3f} lift={pc(s['lift'])} need5={int((2.8 * sd / .05) ** 2)} "
                               f"need10={int((2.8 * sd / .10) ** 2)}")
    # slips for every chosen cell that stayed positive out of sample
    for r in res:
        if r["chosen"] and r["OOS"]["n"] >= 100 and r["OOS"]["roi"] > 0:
            slip_report(a, r["family"], r["sub"], r["cell"], r["app"], r["mask"], pricer, r.get("transfer", False))
    diagnostics(a, cells)
    log("pairs")
    pairs_family(a, stats)
    return res


def store(res):
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_untested_out")
        cur.execute("CREATE TABLE nba_research.x2_untested_out (section text, seq int, line text)")
        cur.executemany("INSERT INTO nba_research.x2_untested_out VALUES (%s,%s,%s)", OUT)
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_untested_cells")
        cur.execute("CREATE TABLE nba_research.x2_untested_cells (family int, sub text, cell text, app text, chosen bool, stats jsonb)")
        cur.executemany("INSERT INTO nba_research.x2_untested_cells VALUES (%s,%s,%s,%s,%s,%s)",
                        [(r["family"], r["sub"], r["cell"], r["app"], bool(r["chosen"]),
                          json.dumps({k: {a: (None if isinstance(b, float) and not np.isfinite(b) else b) for a, b in r[k].items()}
                                      for k in ("SEL", "OOS", "2526", "26A", "26B")})) for r in res])


def main():
    a = prepare(*load())
    log(f"prepared {len(a):,}")
    for app, g in a.groupby("app"):
        won = g.won.notna()
        emit("DATA", f"{app}: legs={len(g)} sel={int(g.sel.sum())} oos={int(g.oos.sum())} signals_joined={pc(g.min_l10.notna().mean())} "
                     f"game_joined={pc(g.total.notna().mean())} flatROI_all={pc((g.won * g.dec - 1)[won].mean())}")
    res = run(a)
    store(res)
    log("done")


if __name__ == "__main__":
    main()
