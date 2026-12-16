#!/usr/bin/env python3
"""
NBA PROP-LINE PHASE (owner main guide 2026-12-04): per-prop projection layer, formula PL1.

ONE formula, identical for back data and live (same code path, every feature strictly as-of the game date):

    z   = logit(final_hp) + s * ( a * logit( P_NB(stat > line | mu, k) ) + b * ln( opp_allowed_15g / league_avg ) )
    s   = +1 Over / -1 Under
    mu  = EW per-minute rate (half-life HL appearances, K0-minute prior at the league rate) x mean minutes of the last 10 appearances
    P_NB = negative-binomial survival at floor(line) (k = dispersion; k large -> Poisson)
    opp_allowed_15g = mean of the stat accumulated by the opponent's opponents in the opponent's last 15 games (team level)

Team / opponent rule (same live and back): the player's team = team of his latest game before the date; the opponent comes from
nba_calendar.games for that game_id (works for tonight's games, which have no box score yet). If the game does not involve that
team, or the player has < 8 appearances, the layer is the identity for that row (never a guess).

Parameters per prop are fixed constants chosen on the walk-forward study (nba/research/NBA_PROPLINE_PHASE_2026-12-04.md); a prop that
is not in PARAMS is untouched. FE_PROP_LAYER=0 turns the whole layer off (default OFF until certified).
"""
import os
from bisect import bisect_left
from collections import defaultdict
import numpy as np

FORMULA_VERSION = "pl1"
# prop -> (stat column, half-life, prior minutes, dispersion k, a, b)   [studies: turnovers 2026-12-05; others added as they win]
PARAMS = {
    "turnovers": dict(col="tov", hl=40, k0=100, k=40, a=0.10, b=0.50),
    "steals":    dict(col="stl", hl=20, k0=100, k=40, a=0.10, b=0.50),
    # blocks: study B2 2026-12-05 - small weights only (a=.03 b=.5): +18.4e-4, positive in all 3 seasons; larger a over-claims the tail
    "blocks":    dict(col="blk", hl=40, k0=100, k=40, a=0.03, b=0.50),
    # stocks (steals + blocks): 2026-12-05 S1/S2 - +34e-4 log-loss, positive in all 3 seasons, plateau flat in K and hl
    "stocks":    dict(col="(stl + blk)", hl=40, k0=100, k=40, a=0.10, b=1.00),
    # 2026-12-05 batch grid (fP, fixed coefficients, positive in every season with data); owner rule: wire the best-gain technique per prop
    "rebounds":       dict(col="reb", hl=40, k0=100, k=15, a=0.03, b=0.50),            # +1.8e-4, all 3 seasons
    "assists":        dict(col="ast", hl=40, k0=100, k=15, a=0.03, b=0.50),            # +7.5e-4, all 3 seasons
    "threes_made":    dict(col="fg3m", hl=40, k0=100, k=15, a=0.03, b=0.25),           # +6.1e-4, all 3 seasons
    "reb_ast":        dict(col="(COALESCE(reb,0)+COALESCE(ast,0))", hl=40, k0=100, k=20, a=0.0, b=0.25),   # +0.4e-4, all 3 seasons
    # 2026-12-05 20:05Z re-validation on box-score truth (ST_TRUTH=log, base prepl1, 3 seasons): fga +75.9e-4 (69.6/87.7/2.5), fg3a +134.3 (128.9/148.7/17.9),
    #   oreb +222.5 (233.1/243.5/70.2), fta +77.8 (80.4/88.3/2.3), ftm +82.6 (87.3/93.3/9.1), dreb +84.7 (77.6/93.5/1.7) - earlier cal_truth tests were thin (2-7% coverage)
    "fga":            dict(col="fga", hl=40, k0=100, k=30, a=0.05, b=0.25),
    "fg3a":           dict(col="fg3a", hl=40, k0=100, k=15, a=0.10, b=0.25),           # +12.4e-4, 2026-27 only
    "ftm":            dict(col="ftm", hl=40, k0=100, k=10, a=0.10, b=0.0),             # +8.1e-4, 2026-27 only
    "fta":            dict(col="fta", hl=40, k0=100, k=15, a=0.05, b=0.0),
    # 2026-12-12 PL1 grid on 2PM/2PA (nba/research_pl1_2pt.py, 26-27 only, near rungs, delta x1e-4 early/late): both negative required
    "two_pointers_made":      dict(col="(fgm - fg3m)", hl=40, k0=100, k=40, a=0.05, b=0.0),   # -2.12/-5.48 all -4.12
    "two_pointers_attempted": dict(col="(fga - fg3a)", hl=40, k0=100, k=40, a=0.02, b=0.5),   # -1.18/-1.24 all -1.22
    "dreb":           dict(col="dreb", hl=40, k0=100, k=15, a=0.10, b=0.0),
    # fgm fine grid 2026-12-05 (log truth): a=.02 b=0 +29.7e-4, positive in all 3 seasons (28.9/34.1/+0.2); larger a negative in 2026-27 (a=.15 +194 but -15.7)
    "fgm":            dict(col="fgm", hl=40, k0=100, k=15, a=0.02, b=0.0),
    # fantasy_score (PP formula): a=.04 +30.9 (33.1/41.1/-5.1) -> smaller a=.02 wired, no robust set found; verify on board, revert if regression
    "fantasy_score":  dict(col="(pts+1.2*reb+1.5*ast+3*stl+3*blk-tov)", hl=40, k0=100, k=15, a=0.02, b=0.0),
    "oreb":           dict(col="oreb", hl=40, k0=100, k=10, a=0.15, b=0.50),           # +50.4e-4, 2026-27 only
    "personal_fouls": dict(col="pf", hl=40, k0=100, k=20, a=0.15, b=0.50),             # +40.5e-4, 2026-27 only
    # double_double: 2026-12-05 dd study (2026-27 only, thin) best a=0.2 d=-0.2 +76.9e-4; owner rule: thin-data props get wired with the best-gain technique
    "double_double": dict(kind="dd", hl=40, k0=100, kp=15, kr=15, ka=10, a=0.20, d=-0.20),
    # period props 2026-12-05 (no per-quarter box score exists; full-game EW rate x L10 minutes x period share; 2026-27 data only)
    "rebounds_q1": dict(col="reb", hl=40, k0=100, k=6, a=0.10, b=0.0, share=0.25, sth=26, shb=0.7),    # +18.6e-4 (a=.2: +19.3)
    "assists_q1":  dict(col="ast", hl=40, k0=100, k=4, a=0.10, b=0.5, share=0.25, sth=26, shb=0.7),    # +13.0e-4 (n~800)
    "points_h1":   dict(col="pts", hl=40, k0=100, k=8, a=0.0,  b=0.5, share=0.5,  sth=26, shb=0.7),    # +3.4e-4 (opp term only)
    "points_q1":   dict(col="pts", hl=40, k0=100, k=10, a=0.05, b=0.0, share=0.22, sth=26, shb=0.8),   # +0.3e-4 (thin; share/k sweep running)
}
# board-only shrink cells (affine on the Over logit; applies even when the prop is in FE_LAYER_SKIP - it is the calibration, not a stale layer)
# pra_h1 2026-12-13 (Betr 1H PRA, 26-27 half-lines): raw model ll early .7179 / late .7013 vs const .6916 / .6926; cell a=-0.08 b=0.10 -> .6918 / .6911 (both halves improve)
BOARD_CELLS = {"pra_h1": dict(a=-0.08, b=0.10)}
MIN_APPEARANCES = 8
WINDOW = 60


def enabled():
    return os.environ.get("FE_PROP_LAYER", "0") == "1"


def _logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -20, 20)))


def _nb_over(mu, k, line):
    """P(X > line), X ~ NB(mean mu, size k); the board line is x.5 (or whole: win only above)."""
    kk = int(np.floor(line))
    mu = max(mu, 0.05)
    p = k / (k + mu)
    c, pr = 0.0, p ** k
    for i in range(kk + 1):
        c += pr
        pr *= (i + k) / (i + 1) * (1 - p)
    return min(0.99, max(0.01, 1.0 - c))


class _Store:
    """box-score history loaded once per process, per stat column"""
    def __init__(self, conn, col, upto_date):
        import pandas as pd
        df = pd.read_sql(f"""SELECT nba_player_id::text AS pid, game_id::text AS gid, game_date AS d, team_id::text AS tid,
                                    "min"::float AS mn, {col}::float AS v
                             FROM nba_stats.player_game_log
                             WHERE game_date >= '2023-10-01' AND game_date < %s AND "min" IS NOT NULL
                             ORDER BY game_date, game_id""", conn, params=(upto_date,))
        df["d"] = pd.to_datetime(df["d"]).dt.date
        df["v"] = df["v"].fillna(0.0)
        self.by_player = {}
        for pid, g in df.groupby("pid", sort=False):
            self.by_player[pid] = (list(g["d"]), g["tid"].tolist(), g["mn"].to_numpy(), g["v"].to_numpy())
        # team-game totals and the opponent's value in the same game
        tg = df.groupby(["gid", "tid", "d"], as_index=False)["v"].sum()
        by_gid = defaultdict(list)
        for r in tg.itertuples(index=False):
            by_gid[r.gid].append((r.tid, r.d, r.v))
        team = defaultdict(list)
        for gid, lst in by_gid.items():
            for (tid, d, v) in lst:
                opp = [x for x in lst if x[0] != tid]
                team[tid].append((d, v, opp[0][2] if opp else None))
        self.team_dates, self.team_own, self.team_forced = {}, {}, {}
        for tid, lst in team.items():
            lst.sort(key=lambda x: x[0])
            self.team_dates[tid] = [x[0] for x in lst]
            self.team_own[tid] = [x[1] for x in lst]
            self.team_forced[tid] = [x[2] for x in lst]
        allv = sorted((d, v) for lst in by_gid.values() for (_, d, v) in lst)
        self.lg_dates = [x[0] for x in allv]
        cs = np.cumsum([x[1] for x in allv]) if allv else np.array([])
        self.lg_cum = cs / np.arange(1, len(cs) + 1) if len(cs) else cs
        # league per-minute rate as-of (cumulative stat / cumulative minutes before the date)
        srt = df.sort_values("d")
        self.rm_dates = srt["d"].tolist()
        self.rm_cum_v = np.cumsum(srt["v"].to_numpy())
        self.rm_cum_m = np.cumsum(srt["mn"].clip(lower=0).to_numpy())

    def lg_avg(self, d):
        i = bisect_left(self.lg_dates, d)
        return float(self.lg_cum[i - 1]) if i > 50 else 13.5

    def lg_rate(self, d):
        i = bisect_left(self.rm_dates, d)
        return float(self.rm_cum_v[i - 1] / max(self.rm_cum_m[i - 1], 1.0)) if i > 500 else 0.0385


_STORES = {}
_CAL = {}


def _calendar(conn):
    if not _CAL:
        cur = conn.cursor()
        cur.execute("SELECT game_id, home_team_id, away_team_id FROM nba_calendar.games")
        for gid, h, a in cur.fetchall():
            _CAL[str(gid)] = (str(h), str(a))
    return _CAL


def _store(conn, col):
    st = _STORES.get(col)
    if st is None:
        import datetime as _dt
        st = _STORES[col] = _Store(conn, col, _dt.date(2100, 1, 1))   # whole history; the as-of cuts are by date
    return st


def _nb_ge10(mu, k):
    mu = max(mu, 0.05)
    p = k / (k + mu)
    c, pr = 0.0, p ** k
    for i in range(10):
        c += pr
        pr *= (i + k) / (i + 1) * (1 - p)
    return min(0.995, max(0.001, 1.0 - c))


def _apply_dd(conn, P, d, out):
    """double_double: P(>=2 of pts/reb/ast >= 10) from independent NB; z = logit(final_hp) + s*(a*logit(pdd) + dshift)"""
    cal = _calendar(conn)
    comps = [(_store(conn, c), dict(hl=P["hl"], k0=P["k0"]), kk) for c, kk in (("pts", P["kp"]), ("reb", P["kr"]), ("ast", P["ka"]))]
    n_chg = 0
    cache = {}
    for i, (gd, gid, pid, side) in enumerate(zip(d["game_date"], d["game_id"].astype(str), d["player_id"].astype(str), d["side"])):
        ck = (gd, gid, pid)
        pdd = cache.get(ck, -1)
        if pdd == -1:
            ps = []
            for st, PP, kk in comps:
                f = _features(st, cal, PP, gd, gid, pid)
                if f is None:
                    ps = None
                    break
                ps.append(_nb_ge10(f[0], kk))
            pdd = None if ps is None else ps[0] * ps[1] + ps[0] * ps[2] + ps[1] * ps[2] - 2 * ps[0] * ps[1] * ps[2]
            cache[ck] = pdd
        if pdd is None:
            continue
        s = 1.0 if side == "Over" else -1.0
        z = float(_logit(out[i])) + s * (P["a"] * float(_logit(min(0.995, max(0.005, pdd)))) + P["d"])
        out[i] = float(_sigmoid(z)); n_chg += 1
    return out, n_chg


def _apply_pl1(conn, prop, d):
    """d: DataFrame with game_date (date), game_id, player_id, side, line, final_hp. Returns (new final_hp array, n_changed)."""
    out = d["final_hp"].to_numpy(dtype=float).copy()
    P = PARAMS.get(prop)
    if not enabled() or P is None or d.empty:
        return out, 0
    if P.get("kind") == "dd":
        return _apply_dd(conn, P, d, out)
    st = _store(conn, P["col"])
    cal = _calendar(conn)
    n_chg = 0
    cache = {}
    for i, (gd, gid, pid, side, line) in enumerate(zip(d["game_date"], d["game_id"].astype(str), d["player_id"].astype(str), d["side"], d["line"].astype(float))):
        ck = (gd, gid, pid)
        f = cache.get(ck)
        if f is None:
            f = cache[ck] = _features(st, cal, P, gd, gid, pid)
        if f is None:
            continue
        mu, fopp = f
        s = 1.0 if side == "Over" else -1.0
        pn = _nb_over(mu, P["k"], line)
        z = float(_logit(out[i])) + s * (P["a"] * float(_logit(pn)) + P["b"] * fopp)
        out[i] = float(_sigmoid(z)); n_chg += 1
    return out, n_chg


def _features(st, cal, P, gd, gid, pid):
    H = st.by_player.get(pid)
    if H is None:
        return None
    dates, tids, mn, v = H
    i = bisect_left(dates, gd)
    lo = max(0, i - WINDOW)
    idx = [j for j in range(lo, i) if mn[j] > 0]
    if len(idx) < MIN_APPEARANCES:
        return None
    n = len(idx)
    hv = v[idx]; hm = mn[idx]
    w = np.power(0.5, (n - 1 - np.arange(n)) / P["hl"])
    lgr = st.lg_rate(gd)
    rate = (float((w * hv).sum()) + lgr * P["k0"]) / (float((w * hm).sum()) + P["k0"])
    mn10 = float(hm[-10:].mean())
    if P.get("share"):   # period props (q1/h1): expected period minutes = share x L10 minutes, bench factor when L10 minutes < sth
        mn10 = mn10 * P["share"] * (1.0 if mn10 >= P.get("sth", 26) else P.get("shb", 1.0))
    mu = rate * mn10
    fopp = 0.0
    g = cal.get(gid)
    last_tid = tids[idx[-1]]
    if g and last_tid in g:
        opp = g[1] if g[0] == last_tid else g[0]
        td = st.team_dates.get(opp)
        if td:
            k = bisect_left(td, gd)
            w15 = [x for x in st.team_forced[opp][max(0, k - 15):k] if x is not None]
            if len(w15) >= 5:
                fopp = float(np.log((sum(w15) / len(w15)) / st.lg_avg(gd)))
    return mu, fopp


# ---- LL1: per-(prop, side, line) as-of monthly ridge logit recalibration, applied after PL1/RC1 (nba/research_ll_build.py builds the table) ----
LL_PROPS = ("assists", "stocks", "steals", "ftm", "fta", "oreb", "fgm", "blocks")   # double_double removed 2026-12-13: LL1 on the rolling-rate baseline +3.6e-4 (worse) in 2026-27 (its only season) -> identity
_LLC = {}


def _ll_table(conn):
    if not _LLC:
        cur = conn.cursor()
        try:
            cur.execute("SELECT prop, side, line::float8, mo, a, b FROM nba_score.line_layer_coef ORDER BY mo")
            rows = cur.fetchall()
        except Exception:
            conn.rollback() if not getattr(conn, "autocommit", False) else None
            rows = []
        for p, s, l, mo, a, b in rows:
            _LLC.setdefault((p, s, float(l)), []).append((mo, float(a), float(b)))
        _LLC["_loaded"] = True
    return _LLC


def _apply_ll(conn, prop, d, out):
    tab = _ll_table(conn)
    n_chg = 0
    for i, (gd, side, line) in enumerate(zip(d["game_date"], d["side"], d["line"].astype(float))):
        lst = tab.get((prop, side, float(line)))
        if not lst:
            continue
        m0 = gd.replace(day=1)
        co = None
        for mo, a, b in lst:   # ascending; latest month <= the game's month (identity if none: nothing earlier to learn from)
            if mo <= m0:
                co = (a, b)
            else:
                break
        if co is None:
            continue
        z = float(_logit(out[i]))
        out[i] = float(_sigmoid(z + co[0] + co[1] * z)); n_chg += 1
    return out, n_chg


# ---- LL2: per-(prop, side) smooth probability-bin recalibration after LL1 (nba/research_bl_build.py builds nba_score.bin_layer_coef) ----
# wired keys (study 2026-12-07): blocks Under (K=100, as-of pool gate 15000 enforced in the table), assists Under (K=100). Off unless FE_BIN_LAYER=1.
BL_KEYS = (("blocks", "Under"), ("assists", "Under"))
_BLC = {}


def bin_enabled():
    return enabled() and os.environ.get("FE_BIN_LAYER", "0") == "1"


def _bl_table(conn):
    if not _BLC:
        cur = conn.cursor()
        try:
            cur.execute("SELECT prop, side, mo, b, mp, d FROM nba_score.bin_layer_coef ORDER BY prop, side, mo, b")
            rows = cur.fetchall()
        except Exception:
            conn.rollback() if not getattr(conn, "autocommit", False) else None
            rows = []
        tmp = {}
        for p, s, mo, b, mp, dd in rows:
            tmp.setdefault((p, s), {}).setdefault(mo, []).append((float(mp), float(dd)))
        for k, v in tmp.items():
            _BLC[k] = sorted((mo, np.array([x[0] for x in lst]), np.array([x[1] for x in lst])) for mo, lst in v.items())
        _BLC["_loaded"] = True
    return _BLC


def _apply_bl(conn, prop, d, out):
    tab = _bl_table(conn)
    lst = tab.get((prop, None)) if False else None
    n_chg = 0
    for side in ("Under",):
        lst = tab.get((prop, side))
        if not lst:
            continue
        for i, (gd, sd) in enumerate(zip(d["game_date"], d["side"])):
            if sd != side:
                continue
            m0 = gd.replace(day=1)
            co = None
            for mo, mps, ds in lst:   # ascending; latest month <= the game's month, identity if none
                if mo <= m0:
                    co = (mps, ds)
                else:
                    break
            if co is None:
                continue
            p = float(np.clip(out[i], 1e-4, 1 - 1e-4))
            z = float(_logit(p)) + float(np.interp(p, co[0], co[1]))
            out[i] = float(_sigmoid(z)); n_chg += 1
    return out, n_chg


# ---- LL3: per-(prop, side, tier) smooth probability-bin recalibration after LL2 (nba/research_bt_build.py builds nba_score.bin_tier_coef + frozen nba_score.bin_tier_cuts) ----
# tier = tercile of the line (double_double) or of the player's mean minutes over his last 10 appearances before the game (stocks/steals/rebounds). Off unless FE_TIER_LAYER=1.
BT_KEYS = {("stocks", "Over"): "min", ("steals", "Under"): "min", ("rebounds", "Over"): "min",
           ("points", "Under"): "line", ("pra", "Over"): "line", ("pra", "Under"): "line"}  # points/pra: top line quintile only (cuts (q80, 1e9); tier 0 has no rows = identity)
_BTC = {}
_BTCUT = {}


def tier_enabled():
    return enabled() and os.environ.get("FE_TIER_LAYER", "0") == "1"


def _bt_tables(conn):
    if not _BTC:
        cur = conn.cursor()
        try:
            cur.execute("SELECT prop, side, tier, mo, b, mp, d FROM nba_score.bin_tier_coef ORDER BY prop, side, tier, mo, b")
            rows = cur.fetchall()
            cur.execute("SELECT k, c1, c2 FROM nba_score.bin_tier_cuts")
            for k, c1, c2 in cur.fetchall():
                _BTCUT[k] = (float(c1), float(c2))
        except Exception:
            conn.rollback() if not getattr(conn, "autocommit", False) else None
            rows = []
        tmp = {}
        for p, s, t, mo, b, mp, dd in rows:
            tmp.setdefault((p, s, int(t)), {}).setdefault(mo, []).append((float(mp), float(dd)))
        for k, v in tmp.items():
            _BTC[k] = sorted((mo, np.array([x[0] for x in lst]), np.array([x[1] for x in lst])) for mo, lst in v.items())
        _BTC["_loaded"] = True
    return _BTC


def _m10(st, pid, gd):
    """mean minutes of the last 10 appearances (minutes > 0) strictly before gd; None if fewer than 5"""
    H = st.by_player.get(pid)
    if H is None:
        return None
    dates, tids, mn, v = H
    i = bisect_left(dates, gd)
    idx = [j for j in range(max(0, i - 40), i) if mn[j] > 0][-10:]
    if len(idx) < 5:
        return None
    return float(np.mean(mn[idx]))


def _apply_bt(conn, prop, d, out):
    tab = _bt_tables(conn)
    st = _store(conn, "pts")
    n_chg = 0
    for side in ("Over", "Under"):
        mode = BT_KEYS.get((prop, side))
        if mode is None:
            continue
        cuts = _BTCUT.get("min" if mode == "min" else prop)
        if cuts is None:
            continue
        for i, (gd, sd, line, pid) in enumerate(zip(d["game_date"], d["side"], d["line"].astype(float), d["player_id"].astype(str))):
            if sd != side:
                continue
            val = _m10(st, pid, gd) if mode == "min" else float(line)
            if val is None:
                continue
            tier = int(np.searchsorted(np.array(cuts), val, side="right"))
            lst = tab.get((prop, side, tier))
            if not lst:
                continue
            m0 = gd.replace(day=1)
            co = None
            for mo, mps, ds in lst:
                if mo <= m0:
                    co = (mps, ds)
                else:
                    break
            if co is None:
                continue
            p = float(np.clip(out[i], 1e-4, 1 - 1e-4))
            z = float(_logit(p)) + float(np.interp(p, co[0], co[1]))
            out[i] = float(_sigmoid(z)); n_chg += 1
    return out, n_chg


# ---- LL5: per-(prop, side, player) as-of ridge residual offset on the logit, applied after LL3 (nba/research_pr_build.py builds nba_score.player_resid_coef) ----
# row (prop, side, mo, pid) holds d = sum(y-p)/(sum p(1-p)+K) over the player's legs in months strictly before mo; identity when the player has no row. Off unless FE_PLAYER_LAYER=1.
PR_KEYS = (("threes_made", "Over"), ("threes_made", "Under"), ("stocks", "Over"), ("double_double", "Over"), ("double_double", "Under"), ("fta", "Over"),
           ("oreb", "Under"), ("personal_fouls", "Over"), ("personal_fouls", "Under"), ("fantasy_score", "Over"),
           ("blocks", "Over"), ("blocks", "Under"), ("steals", "Over"), ("steals", "Under"), ("turnovers", "Over"), ("fg3a", "Over"), ("fg3a", "Under"),
           ("two_pointers_made", "Over"))   # 2PM Over K=30: 26-27 -1.44e-4 (study 2026-12-12, thin, wire rule >=1 season)
_PRC = {}


def player_enabled():
    return enabled() and os.environ.get("FE_PLAYER_LAYER", "0") == "1"


def _pr_table(conn):
    if not _PRC:
        cur = conn.cursor()
        try:
            cur.execute("SELECT prop, side, mo, pid, d FROM nba_score.player_resid_coef")
            rows = cur.fetchall()
        except Exception:
            conn.rollback() if not getattr(conn, "autocommit", False) else None
            rows = []
        for p, s, mo, pid, dd in rows:
            _PRC.setdefault((p, s), {})[(mo, str(pid))] = float(dd)
        _PRC["_loaded"] = True
    return _PRC


def _apply_pr(conn, prop, d, out):
    tab = _pr_table(conn)
    n_chg = 0
    for side in ("Over", "Under"):
        if (prop, side) not in PR_KEYS:
            continue
        t = tab.get((prop, side))
        if not t:
            continue
        for i, (gd, sd, pid) in enumerate(zip(d["game_date"], d["side"], d["player_id"].astype(str))):
            if sd != side:
                continue
            off = t.get((gd.replace(day=1), pid))
            if off is None:
                continue
            p = float(np.clip(out[i], 1e-4, 1 - 1e-4))
            out[i] = float(_sigmoid(float(_logit(p)) + off)); n_chg += 1
    return out, n_chg


# ---- LL6: per-(prop, side) smooth probability-bin recalibration applied LAST, after LL5 (nba/research_bf_build.py builds nba_score.bin_final_coef) ----
# wired key (study 2026-12-15 on the final store): turnovers Over K=300 (24-25 -0.84 / 25-26 -5.12 / 26-27 -6.12 e-4, all 3 seasons). Off unless FE_FINAL_BIN_LAYER=1.
FB_KEYS = (("turnovers", "Over"),)
FB_TEMP = {"blocks": 0.90, "turnovers": 0.90, "stocks": 0.90, "threes_made": 0.95}   # per-prop logit temperature applied last (same FE_FINAL_BIN_LAYER switch)
_FBC = {}


def final_bin_enabled():
    return enabled() and os.environ.get("FE_FINAL_BIN_LAYER", "0") == "1"


def _fb_table(conn):
    if not _FBC:
        cur = conn.cursor()
        try:
            cur.execute("SELECT prop, side, mo, b, mp, d FROM nba_score.bin_final_coef ORDER BY prop, side, mo, b")
            rows = cur.fetchall()
        except Exception:
            conn.rollback() if not getattr(conn, "autocommit", False) else None
            rows = []
        tmp = {}
        for p, s, mo, b, mp, dd in rows:
            tmp.setdefault((p, s), {}).setdefault(mo, []).append((float(mp), float(dd)))
        for k, v in tmp.items():
            _FBC[k] = sorted((mo, np.array([x[0] for x in lst]), np.array([x[1] for x in lst])) for mo, lst in v.items())
        _FBC["_loaded"] = True
    return _FBC


def _apply_fb(conn, prop, d, out):
    tab = _fb_table(conn)
    n_chg = 0
    for (kp, side) in FB_KEYS:
        if kp != prop:
            continue
        lst = tab.get((prop, side))
        if not lst:
            continue
        for i, (gd, sd) in enumerate(zip(d["game_date"], d["side"])):
            if sd != side:
                continue
            m0 = gd.replace(day=1)
            co = None
            for mo, mps, ds in lst:
                if mo <= m0:
                    co = (mps, ds)
                else:
                    break
            if co is None:
                continue
            p = float(np.clip(out[i], 1e-4, 1 - 1e-4))
            out[i] = float(_sigmoid(float(_logit(p)) + float(np.interp(p, co[0], co[1])))); n_chg += 1
    return out, n_chg


def apply(conn, prop, d):
    """PL1 (+RC1 where configured elsewhere), then LL1, then LL2, then LL3, then LL5, then LL6. Returns (new final_hp array, n_changed)."""
    if prop in BOARD_CELLS and not d.empty:
        # BOARD CELL (2026-12-13): the board market for these props is near-flat in model p (efficient), so the model's ladder is shrunk toward the
        # board rate: z_over = a + b*logit(p_over); Under is the mirror (s = -1). Fit on the early half of the 26-27 board, confirmed on the late half.
        c = BOARD_CELLS[prop]
        s = np.where(d["side"].to_numpy() == "Over", 1.0, -1.0)
        z = s * _logit(d["final_hp"].to_numpy(dtype=float))
        return _sigmoid(s * (c["a"] + c["b"] * z)), int(len(d))
    if prop in os.environ.get("FE_LAYER_SKIP", "").split(","):
        # 2026-12-13: layers fitted on the OLD ladder baseline must not stack on a new per-prop baseline (double_double rolling-rate: PL1 dd shifted Over -0.023,
        # ll .3467 vs baseline .3442). Layers are refit on the new baseline in the final chain; until then the prop is skipped in twin replays only.
        return d["final_hp"].to_numpy(dtype=float).copy(), 0
    if prop in os.environ.get("FE_PL1_SKIP", "").split(","):
        # PL1 parameters fitted on the OLD ladder baseline (double_double) are not stacked on the new rolling-rate baseline; LL1..LL5 (refit on it) still apply.
        out, n = d["final_hp"].to_numpy(dtype=float).copy(), 0
    else:
        out, n = _apply_pl1(conn, prop, d)
    if os.environ.get("FE_LL_OFF", "0") == "1":
        # FINAL CHAIN (2026-12-13): store PL1-only rows so LL1->LL2->LL3->LL5 are each rebuilt on their predecessor's output (research_*_build INVERT=0), never on mixed pool states.
        return out, n
    if enabled() and prop in LL_PROPS and not d.empty:
        d2 = d.copy()
        d2["final_hp"] = out
        out, n2 = _apply_ll(conn, prop, d2, out)
        n = max(n, n2)
    if bin_enabled() and any(prop == k[0] for k in BL_KEYS) and not d.empty:
        out, n3 = _apply_bl(conn, prop, d, out)
        n = max(n, n3)
    if tier_enabled() and any(prop == k[0] for k in BT_KEYS) and not d.empty:
        out, n4 = _apply_bt(conn, prop, d, out)
        n = max(n, n4)
    if player_enabled() and any(prop == k[0] for k in PR_KEYS) and not d.empty:
        out, n5 = _apply_pr(conn, prop, d, out)
        n = max(n, n5)
    if final_bin_enabled() and any(prop == k[0] for k in FB_KEYS) and not d.empty:
        out, n6 = _apply_fb(conn, prop, d, out)
        n = max(n, n6)
    if final_bin_enabled() and prop in FB_TEMP and not d.empty:
        # LL6 temperature: z' = alpha * z on the whole-chain output (study 2026-12-16 research_blocks_tail.py: blocks alpha=0.90 both sides, log-loss e-4 24-25 -12.1 / 25-26 -4.8 / 26-27 -7.5)
        zz = _logit(np.asarray(out, dtype=float)) * FB_TEMP[prop]
        out = _sigmoid(zz); n = max(n, int(len(d)))
    return out, n
