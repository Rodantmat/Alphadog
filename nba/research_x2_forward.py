#!/usr/bin/env python3
"""
X2 FORWARD tracker (paper only, never places an entry). Frozen rules: nba/research/X2_FORWARD_REGISTRY.md (rule definitions there and in
RULES below must stay identical; a changed rule is a NEW rule id).
Writes ONLY nba_research.x2_fwd_picks / x2_fwd_days / x2_fwd_log. Everything else is read.
Run: nba-research-run.yml, script=research_x2_forward.py
  env: MODE=all (default: check + run) | run | check ; FROM=YYYY-MM-DD TO=YYYY-MM-DD (run; default 2026-12-22 .. today)
       BASE_SRC=auto (default) | x2_base2 | x2_baseline_v2 ; CHECK_DATES=d1,d2,... ; WRITE=0 dry run
Legs of a day are assembled by research_x2_legs_build.process (window board snapshot, in memory; nothing written to x2_legs).
Selections are stored BEFORE grading and a (rule, date) that has a selection is never selected again.
"""
import hashlib, io, math, os, time, warnings
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import psycopg
from scipy import stats as st

import grade_board_outcomes as G
import research_x2_legs_build as LB
import research_x2_pricing as PR

warnings.filterwarnings("ignore")
T0 = time.time()
ENV = os.environ
MODE = ENV.get("MODE", "all")
WRITE = ENV.get("WRITE", "1") == "1"
START = "2026-12-22"
UG = np.linspace(0, 1, 51)

THIN = ["blocks", "steals", "stocks", "turnovers", "oreb", "dreb", "personal_fouls", "fta", "ftm", "two_pointers_attempted",
        "two_pointers_attempts", "two_pointers_made", "threes_attempted", "fga", "fgm", "fantasy_points"]
# x2_legs prop -> x2_base2 prop
B2 = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_attempted": "fg3a", "steals": "stl", "blocks": "blk",
      "turnovers": "tov", "fga": "fga", "fgm": "fgm", "fta": "fta", "ftm": "ftm", "two_pointers_attempted": "fg2a",
      "two_pointers_attempts": "fg2a", "two_pointers_made": "fg2m", "oreb": "oreb", "dreb": "dreb", "personal_fouls": "pf",
      "stocks": "stocks", "fantasy_points": "fantasy", "points_h1": "pts_h1", "pra_h1": "pra_h1", "rebounds_q1": "reb_q1"}
# x2_legs prop -> grader key (grade_board_outcomes.BASE)
GKEY = {p: "player_" + p for p in B2}
GKEY.update({"stocks": "player_blocks_steals", "pra": "player_points_rebounds_assists"})


# app, side, props, rank key, top N, line filter, per-leg break-even at multiplier 1 (None = 1/stored decimal price)
def R(app, side, props, key, n, flt, be):
    return dict(app=app, side=side, props=props, key=key, n=n, flt=flt, be=be)


RULES = {
    "R1": R("underdog", "U", ["pra"], "mkt", 5, "ud_regular", .5345),
    "R2": R("underdog", "U", ["rebounds"], "mkt", 5, "ud_regular", .5345),
    "R3": R("underdog", "U", ["points"], "mkt", 5, "ud_regular", .5345),
    "R4": R("prizepicks", "U", THIN, "base", 5, "pp_standard", .542),
    "R5": R("prizepicks", "U", ["blocks"], "base", 2, "pp_standard", .542),
    "R6": R("prizepicks", "O", ["rebounds"], "base", 3, "pp_standard", .542),
    "R7": R("underdog", "U", ["points_h1"], "base", 5, "main", .5345),
    "R8": R("betr", "U", ["pra_h1"], "base", 10, "main", .5425),
    "R9": R("fliff_sb", "U", ["rebounds_q1"], "base", 10, "any_rung", None),
    "R11a": R("prizepicks", "U", ["rebounds"], "base", 7, "pp_standard", .542),
    "R11b": R("prizepicks", "U", ["rebounds"], "base", 10, "pp_standard", .542),
    # X2_ALT_R1: threshold rule, n=None = EVERY leg with raw baseline P(Under) > its own break-even (no top-N, no per-player cap)
    "R12": R("fliff", "U", ["steals", "blocks", "stocks"], "base", None, "fliff_pickem", None),
}
NOT_SCORED = {"R10": "X2_AVAIL availability projection has no as-of daily output (its script only walks completed games)",
              "R13": "no as-of daily scorer: needs final-HP inputs (x2_base2 and x2_avail_minutes rows for the date), which end 2026-12-22",
              "R14": "no as-of daily scorer: needs final-HP inputs (x2_base2 and x2_avail_minutes rows for the date), which end 2026-12-22; also needs the exact-line price stamped at or before the board snapshot",
              "R15": "no as-of daily scorer: needs final-HP inputs (x2_base2 and x2_avail_minutes rows for the date), which end 2026-12-22",
              **{f"R{i}": "no as-of daily scorer: needs final-HP inputs (x2_base2 and x2_avail_minutes rows for the date), which end 2026-12-22; rule code is research_x2_apps3 (R16-R22) / research_x2_newmkt (R23-R25)" for i in range(16, 26)}}
# frozen market classes: regular-line props each app had in x2_legs before 2026-07-01; any other prop is new in 2026-27
OLD_MARKETS = {"prizepicks": "assists blocks points pra pts_ast pts_reb reb_ast rebounds steals stocks threes_made turnovers".split(),
               "betr": "assists blocks double_double points pra pts_ast pts_reb reb_ast rebounds steals stocks threes_made turnovers".split()}
OLD_MARKETS["underdog"] = OLD_MARKETS["betr"]
for _a in ("sleeper", "fliff", "fliff_sb"):      # no history before 2026-07-01: old = some app offered it (X2_NEWMKT u3)
    OLD_MARKETS[_a] = OLD_MARKETS["betr"]


def market_class(app, prop):
    return None if app not in OLD_MARKETS else ("old" if prop in OLD_MARKETS[app] else "new")


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def md(line=""):
    print("MD|" + line, flush=True)


conn = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
conn.execute("SET statement_timeout = '300s'")


def qc(sql):
    buf = io.BytesIO()
    with conn.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER true)") as cp:
        for c in cp:
            buf.write(bytes(c))
    buf.seek(0)
    return pd.read_csv(buf, low_memory=False)


def truthy(s):
    return s.map(lambda v: str(v).lower() in ("t", "true", "1", "1.0")).astype(bool)   # astype: an empty mask must stay a mask


# ====================================================================== baseline (parameter)
class Baseline:
    """src = x2_base2, or x2_baseline_v2 if it exists with the same layout (mean[], phi[], _props, _cal)."""

    def __init__(self, src, all_rows=False):
        self.src = src
        self.all_rows = all_rows          # True only for the check of X2_ALT, which did not filter asof_universe
        p = qc(f"SELECT prop_id, prop FROM nba_research.{src}_props")
        self.pid_of = dict(zip(p["prop"], p.prop_id))
        cal = qc(f"SELECT prop_id, month, mu_bin, mu_from, g FROM nba_research.{src}_cal")
        self.cal = {}
        for (pi, mo), g in cal.groupby(["prop_id", "month"]):
            g = g.sort_values("mu_bin")
            self.cal[(pi, str(mo)[:7])] = (g.mu_from.values[1:], np.array([[float(v) for v in s.strip("{}").split(",")] for s in g.g]))
        self.cache = {}

    @staticmethod
    def parse(s):
        return np.array([[np.nan if v == "NULL" else float(v) for v in x.strip("{}").split(",")] for x in s])

    def month(self, a, b):
        k = (a, b)
        if k not in self.cache:
            f = qc(f"SELECT game_date, player_id, mean, phi FROM nba_research.{self.src} "
                   f"WHERE game_date BETWEEN '{a}' AND '{b}'" + ("" if self.all_rows else " AND asof_universe"))
            f = f.drop_duplicates(["game_date", "player_id"])
            ix = {(str(d)[:10], int(p)): i for i, (d, p) in enumerate(zip(f.game_date, f.player_id))}
            self.cache[k] = (ix, self.parse(f["mean"].values) if len(f) else None, self.parse(f.phi.values) if len(f) else None)
        return self.cache[k]

    def has_day(self, d):
        return conn.execute(f"SELECT 1 FROM nba_research.{self.src} WHERE game_date = %s LIMIT 1", (d,)).fetchone() is not None

    def p_over(self, legs):
        """legs: game_date (str), player_id, prop, line -> P(over | no push), nan where the baseline has no row."""
        out = pd.Series(np.nan, index=legs.index)
        mon = legs.game_date.str[:7]
        for m, g in legs.groupby(mon):
            first = date.fromisoformat(m + "-01")
            last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            a, b = max(first.isoformat(), g.game_date.min()), min(last.isoformat(), g.game_date.max())
            ix, MEAN, PHI = self.month(a, b)
            if MEAN is None:
                continue
            for prop, h in g.groupby("prop"):
                name = B2.get(prop)
                if name not in self.pid_of:
                    continue
                pi = self.pid_of[name]
                ri = np.array([ix.get((d, int(p)), -1) if p is not None and p == p else -1 for d, p in zip(h.game_date, h.player_id)])
                ok = ri >= 0
                if not ok.any():
                    continue
                mu, phi, line = MEAN[ri[ok], pi], PHI[ri[ok], pi], h.line.values[ok].astype(float)
                tab = np.tile(UG, (int(ok.sum()), 1))
                if (pi, m) in self.cal:
                    cuts, t = self.cal[(pi, m)]
                    tab = t[np.searchsorted(cuts, mu)]

                def cdf(k):
                    mm = np.maximum(mu, .01)
                    if name == "fantasy":
                        return st.gamma.cdf(np.maximum(k, 1e-6), mm / phi, scale=phi)
                    ph = np.maximum(phi, 1.02)
                    return np.where(k < 0, 0., st.nbinom.cdf(np.floor(k + 1e-9), mm / (ph - 1), 1 / ph))

                def gmap(u):
                    x = np.clip(u, 0, 1) * 50
                    i = np.minimum(np.nan_to_num(x).astype(int), 49)
                    f = x - i
                    r = np.arange(len(u))
                    return tab[r, i] * (1 - f) + tab[r, i + 1] * f

                integ = np.abs(line - np.round(line)) < 1e-6
                hi = gmap(cdf(line))
                lo = np.where(integ & (name != "fantasy"), gmap(cdf(line - 1)), hi)
                out.loc[h.index[ok]] = np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)
        return out


def baselines():
    want = ENV.get("BASE_SRC", "auto")
    srcs = ["x2_baseline_v2", "x2_base2"] if want == "auto" else [want]
    out = []
    for s in srcs:
        cols = {r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' AND table_name=%s", (s,))}
        have_aux = all(conn.execute("SELECT to_regclass(%s) IS NOT NULL", (f"nba_research.{s}_{x}",)).fetchone()[0] for x in ("props", "cal"))
        if {"game_date", "player_id", "mean", "phi", "asof_universe"} <= cols and have_aux:
            out.append(Baseline(s))
        elif cols:
            log(f"baseline {s} exists but its layout is not the x2_base2 one: NOT USED")
    return out


# ====================================================================== the frozen selector
def tie(d, pid, prop, line, side):
    return hashlib.md5(f"{d}|{pid}|{prop}|{float(line):.2f}|{side}".encode()).hexdigest()


def pool_of(legs, r):
    """rows of one rule. legs columns = x2_legs columns (game_date as str)."""
    x = legs[(legs.app == r["app"]) & (legs.side == r["side"]) & legs["prop"].isin(r["props"])]
    x = x[x.player_id.notna() & (x.playable.isna() | truthy(x.playable)) & (x.line_type != "promo")]
    alt = truthy(x.is_alt)
    if r["flt"] == "ud_regular":
        x = x[(x.line_type == "regular")]
    elif r["flt"] == "pp_standard":
        x = x[~alt & ~x.line_type.isin(["goblin", "demon"])]
    elif r["flt"] == "main":
        x = x[~alt]
    elif r["flt"] == "fliff_pickem":
        x = x[x.line_type.isin(["regular", "alternate"]) & (pd.to_numeric(x.mult, errors="coerce") > 0) & (x.mult_src != "default")
              & truthy(x.playable)]
    if r["app"] == "prizepicks":          # any PrizePicks goblin/demon leg needs a CAPTURED quote, never a modelled one (X2_ALT_R1)
        x = x[~x.line_type.isin(["goblin", "demon", "alternate"]) | (x.mult_src == "captured")]
    if r["app"] in ("underdog", "fliff_sb"):
        x = x[x.mult.notna()]
    return x.copy()


_FBE = {}


def fliff_be(m):
    """frozen copy of research_x2_alt.be_grid for Fliff pick'em: one leg with n-1 neutral 1.80 legs, best of Max 2..6 (about 1/mult)."""
    m = max(round(float(m), 2), .05)
    if m not in _FBE:
        best = 1.0
        for n in range(2, 7):
            p = PR.breakeven("fliff", "max", n, 1.80)
            legs = [{"line_type": "standard", "mult": m, "side": "more", "game_id": "t", "player": "t"}] + \
                   [{"line_type": "standard", "mult": 1.80, "side": "more" if i % 2 else "less", "game_id": "f%d" % i, "player": "f%d" % i}
                    for i in range(n - 1)]
            ev = {tr: sum(math.comb(n - 1, h) * p ** h * (1 - p) ** (n - 1 - h) *
                          PR.slip_payout("fliff", "max", legs, [tr] + ["hit"] * h + ["miss"] * (n - 1 - h)) for h in range(n))
                  for tr in ("hit", "miss")}
            be = 1.0 if ev["hit"] <= 1 or ev["hit"] <= ev["miss"] else min(1.0, max(0.0, (1 - ev["miss"]) / (ev["hit"] - ev["miss"])))
            best = min(best, be)
        _FBE[m] = best
    return _FBE[m]


def be_of(x, r):
    m = pd.to_numeric(x.mult, errors="coerce")
    if r["app"] == "fliff_sb":
        return 1 / m
    if r["app"] == "fliff":
        return m.map(fliff_be)
    if r["app"] == "underdog":
        return r["be"] / m.fillna(1.0)
    return pd.Series(r["be"], index=x.index)


def select(pool, r, base, dedupe=True):
    """pool may span many dates. -> top-N per date (n=None: all legs beating break-even) with score, rank, breakeven."""
    if not len(pool):
        return pool.assign(score=[], rank=[], breakeven=[])
    if r["key"] == "mkt":
        pool["score"] = pd.to_numeric(pool.p_mkt, errors="coerce")          # p_mkt is already the leg side's de-vigged probability
    else:
        po = base.p_over(pool)
        pool["score"] = np.where(pool.side == "O", po, 1 - po)
    pool = pool[pool.score.notna()].copy()
    if not len(pool):
        return pool.assign(rank=[], breakeven=[])
    pool["tie"] = [tie(d, p, pr, l, s) for d, p, pr, l, s in zip(pool.game_date, pool.player_id, pool["prop"], pool.line, pool.side)]
    if r["n"] is None:
        pool["breakeven"] = be_of(pool, r)
        pool["edge"] = pool.score - pool.breakeven
        pool = pool[pool.edge > 0].sort_values(["game_date", "edge", "tie"], ascending=[True, False, True]).copy()
        pool["rank"] = pool.groupby("game_date").cumcount() + 1
        return pool
    pool = pool.sort_values(["game_date", "score", "tie"], ascending=[True, False, True])
    if dedupe:
        pool = pool.drop_duplicates(["game_date", "player_id"])
    pool["rank"] = pool.groupby("game_date").cumcount() + 1
    pool = pool[pool["rank"] <= r["n"]].copy()
    pool["breakeven"] = be_of(pool, r)
    return pool


def stats_row(won, be, day):
    """won 0/1, be per leg, day -> (n, hits, hit, be, roi, z, p_one_sided, day-clustered p)"""
    n = len(won)
    if not n:
        return 0, 0, None, None, None, None, None, None
    won, be = np.asarray(won, float), np.asarray(be, float)
    ret = np.where(won == 1, 1 / be - 1, -1.0)
    res = won - be
    z = res.sum() / np.sqrt((be * (1 - be)).sum())
    s = pd.Series(res - res.mean()).groupby(np.asarray(day)).sum()
    pdc = None
    if len(s) >= 10:
        se = np.sqrt((s ** 2).sum() * len(s) / (len(s) - 1)) / n
        pdc = float(st.t.sf(res.mean() / se, len(s) - 1)) if se > 0 else None
    return n, int(won.sum()), float(won.mean()), float(be.mean()), float(ret.mean()), float(z), float(st.norm.sf(z)), pdc


# ====================================================================== check mode (no writes)
LEGCOLS = "game_date, season, app, player_id, name_key, prop, line, side, line_type, is_alt, playable, mult, mult_src, p_mkt, won, void, late_capture"
ALLPROPS = sorted({p for r in RULES.values() for p in r["props"]})


def stored_legs(a, b):
    inl = ",".join("'" + p + "'" for p in ALLPROPS)
    f = qc(f"SELECT {LEGCOLS} FROM nba_research.x2_legs WHERE app IN ('prizepicks','underdog','betr','fliff_sb','fliff') "
           f"AND game_date BETWEEN '{a}' AND '{b}' AND prop IN ({inl}) AND player_id IS NOT NULL AND line_type <> 'promo'")
    f["game_date"] = f.game_date.astype(str).str[:10]
    return f


class Days:
    """fresh assembly of one day with the legs builder (the forward path)."""

    def __init__(self):
        tm = LB.q(conn, "SELECT full_name, abbreviation FROM nba_ref.teams")
        self.teams = dict(zip(tm.full_name, tm.abbreviation))
        self.teams.update({"Los Angeles Clippers": "LAC", "LA Clippers": "LAC"})
        self.L = LB.Logs(conn)
        self.cache = {}

    def get(self, d):
        if d not in self.cache:
            dd = date.fromisoformat(d)
            f = LB.process(conn, self.L, self.teams, dd, dd, defaultdict(int))
            if len(f):
                f["game_date"] = d
                f = f[f["prop"].isin(ALLPROPS)].reset_index(drop=True)
            self.cache[d] = f
        return self.cache[d]


def key_set(x):
    return {(d, int(p), pr, round(float(l), 2), s) for d, p, pr, l, s in zip(x.game_date, x.player_id, x["prop"], x.line, x.side)}


def check(days, bases):
    base = next(b for b in bases if b.src == "x2_base2")
    md("## Back-data reproduction (x2_legs + x2_base2, all dates)")
    md("`study` = how the source study ranked (no one-leg-per-player cap; BASE2/PERIOD rank graded legs only, RESID ranks all then grades). `frozen` = the registered rule (all legs, one per player, voids not counted).")
    md("| rule | season | study n | study hit % | frozen n | frozen hit % | frozen break-even % | frozen ROI % | frozen legs/day | frozen days |")
    md("|---|---|---|---|---|---|---|---|---|---|")
    months = pd.period_range("2024-10", "2026-12", freq="M")
    got = defaultdict(lambda: {"study": [], "frozen": []})
    alt_base, alt = Baseline("x2_base2", all_rows=True), []
    for m in months:
        f = stored_legs(m.start_time.date(), m.end_time.date())
        if not len(f):
            continue
        f = f[~((f.game_date >= "2026-09-01") & (f.game_date < "2026-10-20"))]
        for rid, r in RULES.items():
            pool = pool_of(f, r)
            if not len(pool):
                continue
            # X2_RESID (mkt key) ranked every leg and then graded; BASE2 / PERIOD ranked graded legs only
            if r["key"] == "mkt":
                a = select(pool.copy(), r, base, dedupe=False)
                a = a[a.won.notna()]
            else:
                a = select(pool[pool.won.notna()].copy(), r, base, dedupe=False)
            b = select(pool.copy(), r, base, dedupe=True)
            got[rid]["study"].append(a)
            got[rid]["frozen"].append(b)
            if rid == "R12" and m >= pd.Period("2026-10", freq="M"):
                alt.append(select(pool[pool.won.notna()].copy(), r, alt_base))
        base.cache.clear()
        alt_base.cache.clear()
        log(f"checked {m}")
    for rid in RULES:
        if not got[rid]["study"]:
            continue
        a, b = pd.concat(got[rid]["study"]), pd.concat(got[rid]["frozen"])
        for sea in ("2024-25", "2025-26", "2026-27"):
            aa, bb = a[a.season == sea], b[b.season == sea]
            bg = bb[bb.won.notna()]
            if not len(aa) and not len(bb):
                continue
            s = stats_row(bg.won.values, bg.breakeven.values, bg.game_date.values)
            nd = bb.game_date.nunique()
            pc = lambda v: "-" if v is None else f"{100 * v:.1f}"
            md(f"| {rid} | {sea} | {len(aa)} | {pc(aa.won.mean() if len(aa) else None)} | {s[0]} | {pc(s[2])} | {pc(s[3])} | {pc(s[4])} | {len(bb) / max(nd, 1):.1f} | {nd} |")

    if alt:
        md("")
        md("## R12 against X2_ALT_R1 (study: +4.6% on 637 legs, 25 days, 10-20..11-20; +4.9% on 719 legs, 28 days, 11-21..12-22)")
        md("| baseline rows | half | legs | days | hit % | flat ROI at multiplier % |")
        md("|---|---|---|---|---|---|")
        for name, x in (("all rows (as the study)", pd.concat(alt)), ("asof_universe (frozen)", pd.concat(got["R12"]["study"]))):
            x = x[x.season == "2026-27"]
            for half, h in (("10-20..11-20", x[x.game_date <= "2026-11-20"]), ("11-21..", x[x.game_date > "2026-11-20"])):
                if len(h):
                    roi = (h.won.astype(float) * pd.to_numeric(h.mult)).mean() - 1
                    md(f"| {name} | {half} | {len(h)} | {h.game_date.nunique()} | {100 * h.won.mean():.1f} | {100 * roi:.1f} |")

    dates = (ENV.get("CHECK_DATES") or "2026-10-28,2026-11-14,2026-12-05,2026-12-18,2026-12-21").split(",")
    md("")
    md(f"## Forward path v stored path on {', '.join(dates)}")
    md("Forward path = legs_build.process assembled now; stored path = nba_research.x2_legs. Both through the frozen rule.")
    md("| rule | stored picks | forward-path picks | same | match % |")
    md("|---|---|---|---|---|")
    tot = defaultdict(lambda: [0, 0, 0])
    for d in dates:
        fs = stored_legs(d, d)
        ff = days.get(d)
        for rid, r in RULES.items():
            a = select(pool_of(fs, r), r, base)
            b = select(pool_of(ff, r), r, base) if len(ff) else ff
            ka, kb = key_set(a) if len(a) else set(), key_set(b) if len(b) else set()
            tot[rid][0] += len(ka)
            tot[rid][1] += len(kb)
            tot[rid][2] += len(ka & kb)
        log(f"matched {d}")
    for rid in RULES:
        a, b, c = tot[rid]
        md(f"| {rid} | {a} | {b} | {c} | {'-' if not max(a, b) else f'{100 * c / max(a, b):.1f}'} |")


# ====================================================================== run mode
DDL = [
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_picks (rule_id text, game_date date, rank int, player_id int, name_key text,
       prop text, line real, side text, line_type text, mult real, mult_src text, breakeven real, score real, baseline_src text,
       snapshot_ts timestamptz, first_tip timestamptz, late_capture boolean, evidence text, stat_actual real, result text,
       created_at timestamptz NOT NULL default now(), graded_at timestamptz, PRIMARY KEY (rule_id, game_date, rank))""",
    "ALTER TABLE nba_research.x2_fwd_picks ADD COLUMN IF NOT EXISTS market_class text, ADD COLUMN IF NOT EXISTS sharp_price boolean",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_days (rule_id text, game_date date, status text, n_pool int, n_picks int,
       baseline_src text, note text, updated_at timestamptz default now(), PRIMARY KEY (rule_id, game_date))""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_log (rule_id text, game_date date, baseline_src text, evidence text, legs int,
       hits int, voids int, profit real, roi real, mean_be real, cum_n int, cum_hits int, cum_hit_rate real, cum_roi real, cum_be real,
       z real, p_one_sided real, p_day_clustered real, updated_at timestamptz default now(), PRIMARY KEY (rule_id, game_date))""",
]


def evidence(d, first_tip, now):
    if first_tip is not None and now < first_tip:
        return "forward"                      # stored before the day's first tip
    if d == "2026-12-22":
        return "pre_freeze_maybe_seen"        # not in x2_legs, but inside several studies' stated windows
    if d == "2026-12-23":
        return "pre_freeze_unseen_by_studies"
    return "stored_after_tip"


def run(days, bases):
    if WRITE:
        for s in DDL:
            conn.execute(s)
    has = conn.execute("SELECT to_regclass('nba_research.x2_fwd_days') IS NOT NULL").fetchone()[0]
    a = ENV.get("FROM") or START
    b = ENV.get("TO") or datetime.now(timezone(timedelta(hours=-8))).date().isoformat()
    a = max(a, START)
    board = [r[0].isoformat() for r in conn.execute(
        "SELECT DISTINCT game_date FROM nba_market.board_snapshots WHERE bookmaker IN ('prizepicks','underdog','betr','fliff') "
        "AND snapshot_label='window' AND game_date BETWEEN %s AND %s ORDER BY 1", (a, b))]
    log(f"run {a}..{b}: window boards {board}; baselines {[x.src for x in bases]}")
    done = {}
    if has:
        for rid, gd, s in conn.execute("SELECT rule_id, game_date, status FROM nba_research.x2_fwd_days WHERE game_date BETWEEN %s AND %s", (a, b)):
            done[(rid, gd.isoformat())] = s
    for d in board:
        todo = [rid for rid in RULES if done.get((rid, d)) != "selected"]
        if not todo:
            log(f"{d}: already selected for every rule")
            continue
        legs = days.get(d)
        base = next((x for x in bases if x.has_day(d)), None)
        cal = conn.execute("SELECT min(game_datetime_utc) FROM nba_calendar.games WHERE game_date=%s", (d,)).fetchone()[0]
        for rid in todo:
            r = RULES[rid]
            pool = pool_of(legs, r) if len(legs) else legs
            src = base.src if base else None
            sel = None
            if r["key"] == "base" and base is None:
                status, note = "no_baseline", "no baseline has this date"
            elif not len(pool):
                status, note = "no_legs", "no eligible leg on the window board (retried next run)"
            else:
                sel = select(pool.copy(), r, base)
                if r["key"] == "mkt":
                    src = "none_price_ranked"
                status, note = "selected", ""
                if not len(sel):
                    status, note = "no_score", "legs exist but none has a ranking score (retried next run)"
            n = 0 if sel is None else len(sel)
            log(f"{d} {rid}: pool {len(pool)} picks {n} {status}")
            if not WRITE:
                if n:
                    print(sel[["rank", "name_key", "prop", "line", "side", "mult", "score", "breakeven"]].to_string(index=False), flush=True)
                continue
            now = datetime.now(timezone.utc)
            with conn.transaction():
                if status == "selected":
                    for x in sel.itertuples(index=False):
                        snap = None if pd.isna(x.snapshot_ts) else pd.Timestamp(x.snapshot_ts).to_pydatetime()
                        conn.execute(
                            "INSERT INTO nba_research.x2_fwd_picks (rule_id, game_date, rank, player_id, name_key, prop, line, side, line_type, "
                            "mult, mult_src, breakeven, score, baseline_src, snapshot_ts, first_tip, late_capture, evidence) "
                            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                            (rid, d, int(x.rank), int(x.player_id), x.name_key, x.prop, float(x.line), x.side, x.line_type,
                             None if pd.isna(x.mult) else float(x.mult), x.mult_src, float(x.breakeven), float(x.score), src, snap, cal,
                             bool(x.late_capture), evidence(d, cal, now)))
                        if r["app"] in OLD_MARKETS:       # sharp_price = a sportsbook two-way price existed at this exact line
                            conn.execute("UPDATE nba_research.x2_fwd_picks SET market_class=%s, sharp_price=%s "
                                         "WHERE rule_id=%s AND game_date=%s AND rank=%s",
                                         (market_class(r["app"], x.prop), not pd.isna(x.p_mkt), rid, d, int(x.rank)))
                conn.execute("INSERT INTO nba_research.x2_fwd_days (rule_id, game_date, status, n_pool, n_picks, baseline_src, note) "
                             "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (rule_id, game_date) DO UPDATE SET status=excluded.status, "
                             "n_pool=excluded.n_pool, n_picks=excluded.n_picks, baseline_src=excluded.baseline_src, note=excluded.note, updated_at=now()",
                             (rid, d, status, int(len(pool)), int(n), src, note))
    if WRITE:
        grade(days)
        report()


def grade(days):
    pend = conn.execute("SELECT rule_id, game_date, rank, player_id, prop, line, side FROM nba_research.x2_fwd_picks WHERE result IS NULL ORDER BY 2").fetchall()
    if not pend:
        return
    ds = sorted({r[1] for r in pend})
    complete = {r[0] for r in conn.execute("""
      WITH t AS (SELECT game_date, home_team_tricode tm FROM nba_calendar.games WHERE game_date = ANY(%s)
                 UNION SELECT game_date, away_team_tricode FROM nba_calendar.games WHERE game_date = ANY(%s)),
           g AS (SELECT DISTINCT game_date, split_part(matchup, ' ', 1) tm FROM nba_stats.player_game_log WHERE game_date = ANY(%s)
                 UNION SELECT DISTINCT game_date, split_part(matchup, ' ', 1) FROM nba_stats.player_game_log_postseason WHERE game_date = ANY(%s))
      SELECT t.game_date FROM t LEFT JOIN g USING (game_date, tm) GROUP BY 1 HAVING count(*) = count(g.tm)""", (ds, ds, ds, ds))}
    log(f"ungraded picks {len(pend)}; complete dates {sorted(x.isoformat() for x in complete)}")
    skipped = defaultdict(int)
    for rid, d, rank, pid, prop, line, side in pend:
        if d not in complete:
            continue
        rec = days.L.rec.get((pid, d))
        act, res = None, "void"
        if rec is not None and rec["played"]:
            try:
                act = float(G.BASE[GKEY[prop]](rec))
            except (KeyError, TypeError):
                skipped[(d.isoformat(), prop)] += 1      # stat not loaded yet (e.g. quarter file): stays pending
                continue
            if abs(act - float(line)) > 1e-6:
                res = "hit" if (act > float(line)) == (side == "O") else "miss"
        conn.execute("UPDATE nba_research.x2_fwd_picks SET stat_actual=%s, result=%s, graded_at=now() WHERE rule_id=%s AND game_date=%s AND rank=%s",
                     (act, res, rid, d, rank))
    if skipped:
        log(f"left pending (stat unavailable): {dict(skipped)}")


def report():
    for rid, r in RULES.items():          # annotate picks stored before the column existed (selection is not touched)
        if r["app"] in OLD_MARKETS:
            conn.execute("UPDATE nba_research.x2_fwd_picks SET market_class = CASE WHEN prop = ANY(%s) THEN 'old' ELSE 'new' END "
                         "WHERE rule_id=%s AND market_class IS NULL", (OLD_MARKETS[r["app"]], rid))
    p = qc("SELECT * FROM nba_research.x2_fwd_picks ORDER BY rule_id, game_date, rank")
    p["game_date"] = p.game_date.astype(str).str[:10]
    pc = lambda v: "-" if v is None else f"{100 * v:.1f}"
    fm = lambda v: "-" if v is None else f"{v:.3f}"
    with conn.transaction():
        conn.execute("DELETE FROM nba_research.x2_fwd_log")
        for rid, g in p.groupby("rule_id"):
            for d in sorted(g.game_date.unique()):
                day = g[g.game_date == d]
                if day.result.isna().any():
                    continue
                gd_ = day[day.result.isin(["hit", "miss"])]
                cum = g[(g.game_date <= d) & g.result.isin(["hit", "miss"])]
                s = stats_row((cum.result == "hit").astype(float).values, cum.breakeven.values, cum.game_date.values)
                ret = np.where(gd_.result == "hit", 1 / gd_.breakeven - 1, -1.0)
                conn.execute("INSERT INTO nba_research.x2_fwd_log (rule_id, game_date, baseline_src, evidence, legs, hits, voids, profit, roi, mean_be, "
                             "cum_n, cum_hits, cum_hit_rate, cum_roi, cum_be, z, p_one_sided, p_day_clustered) "
                             "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                             (rid, d, day.baseline_src.iloc[0], day.evidence.iloc[0], len(gd_), int((gd_.result == "hit").sum()),
                              int((day.result == "void").sum()), float(ret.sum()), float(ret.mean()) if len(gd_) else None,
                              float(gd_.breakeven.mean()) if len(gd_) else None, s[0], s[1], s[2], s[4], s[3], s[5], s[6], s[7]))
    md("")
    md("## Forward results by rule (cumulative, graded picks)")
    md("| rule | evidence | baseline | days | legs | hits | hit % | break-even % | flat ROI % | voids | p one-sided |")
    md("|---|---|---|---|---|---|---|---|---|---|---|")
    for (rid, ev, src), g in p[p.result.notna()].groupby(["rule_id", "evidence", "baseline_src"]):
        x = g[g.result.isin(["hit", "miss"])]
        s = stats_row((x.result == "hit").astype(float).values, x.breakeven.values, x.game_date.values)
        md(f"| {rid} | {ev} | {src} | {g.game_date.nunique()} | {s[0]} | {s[1]} | {pc(s[2])} | {pc(s[3])} | {pc(s[4])} | {int((g.result == 'void').sum())} | {fm(s[6])} |")
    md("")
    md("## PrizePicks and Betr picks by market class (old = existed before 2026-27) and sharp price")
    md("| rule | evidence | market class | sharp price | legs | hits |")
    md("|---|---|---|---|---|---|")
    for (rid, ev, mc, sp), g in p[p.market_class.notna()].fillna({"sharp_price": "unknown"}).groupby(["rule_id", "evidence", "market_class", "sharp_price"]):
        md(f"| {rid} | {ev} | {mc} | {sp} | {int(g.result.isin(['hit', 'miss']).sum())} | {int((g.result == 'hit').sum())} |")
    md("")
    md("## Day status (selected / waiting)")
    md("| rule | date | status | eligible legs | picks | baseline | note |")
    md("|---|---|---|---|---|---|---|")
    for x in conn.execute("SELECT rule_id, game_date, status, n_pool, n_picks, baseline_src, note FROM nba_research.x2_fwd_days ORDER BY 2, 1"):
        md(f"| {x[0]} | {x[1]} | {x[2]} | {x[3]} | {x[4]} | {x[5] or '-'} | {x[6] or ''} |")
    md("")
    md("## Picks")
    md("| date | rule | # | player | prop | line | side | mult | break-even % | score | actual | result | evidence |")
    md("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for x in p.sort_values(["game_date", "rule_id", "rank"]).itertuples(index=False):
        md(f"| {x.game_date} | {x.rule_id} | {x.rank} | {x.name_key} | {x.prop} | {x.line:g} | {x.side} | {'-' if pd.isna(x.mult) else f'{x.mult:g}'} | "
           f"{100 * x.breakeven:.1f} | {x.score:.3f} | {'-' if pd.isna(x.stat_actual) else f'{x.stat_actual:g}'} | "
           f"{'pending' if pd.isna(x.result) else x.result} | {x.evidence} |")


if __name__ == "__main__":
    bs = baselines()
    days = Days()
    if MODE in ("all", "check"):
        check(days, bs)
    if MODE in ("all", "run"):
        run(days, bs)
    for k, v in NOT_SCORED.items():
        log(f"{k} not scored: {v}")
    log("DONE")
