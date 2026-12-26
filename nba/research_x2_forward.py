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
    md("## Picks by market class (old = existed before 2026-27) and sharp price")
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


# ====================================================================== R26+ (added 2026-12-24; R1-R25 above are unchanged)
# A NEW rule writes a real forward pick only when it is stored BEFORE the day's first tip and the date is >= NEW_FIRST_DATE.
# Past dates are never written as picks: MODE=dry DRY_DATE=YYYY-MM-DD writes them to nba_research.x2_fwd_dryrun only.
import json

NEW_FROZEN_AT = "2026-12-24 19:30:00+00"
NEW_FIRST_DATE = "2026-12-25"
BE6 = 6 ** (-1 / 3)
_PP_BASE = ("PrizePicks Under, ltype regular, posted playable non-promo leg of nba_research.x2_daily_final (pre_tip rows) with player_id, hp, p_adj, "
            "break_even; rank p_adj (availability-adjusted baseline P(Under), ties counted out) high to low, ties name_key then line; "
            "one leg per player")
_GATE_SRC = ("gates applied to the pool before top N, a missing input leaves the leg in; feature code research_x2_layer2.py blob "
             "d9076e724ae5e58ab58a7fb6892f2435ada23b65, gate code research_x2_gates.py blob ee6dee4101e22753c9f344ee763e929f733c1d65, "
             "thresholds nba_research.x2_layer2_out section thr as of freeze. L = line harder than other apps' line by >=0.5 OR harder than "
             "the sportsbook main line by >=0.5; mkt = p_mkt<0.50; pb = p_adj<0.52; gap = adjusted-mean gap z<0; dvp = sign*(dvp_p/dvp_med-1)<=-0.05; "
             "allow = sign*(opp_allow/alw_med-1)<=-0.03")
_NEED_GATES = ("not produced daily: nba_research.x2_signals_player (dvp_*, opp_allow_*_std, mkt_*_line; ends 2026-12-22) and the availability-adjusted "
               "mean behind gap<0 (not stored in x2_daily_final)")


def NR(code, kind, app, n, source, why, text, needs=None, side="U", **par):
    return dict(code=code, kind=kind, app=app, side=side, n=n, source=source, why=why, text=text, needs=needs, par=par)


NEW_RULES = {
    "R26": NR("X2G-R13S", "gates", "prizepicks", 20, "X2_GATES_R1", "Gates study proposed strict vetoes on the R13 list.",
              "R13 (" + _PP_BASE + ", top 20) after PP strict gates: drop L, mkt, pb, gap, dvp, allow. " + _GATE_SRC, _NEED_GATES),
    "R27": NR("X2G-PPU10S", "gates", "prizepicks", 10, "X2_GATES_R1", "Same strict vetoes on the top 10 by baseline.",
              "(" + _PP_BASE + ", top 10) after PP strict gates: drop L, mkt, pb, gap, dvp, allow. " + _GATE_SRC, _NEED_GATES),
    "R28": NR("X2G-R15S", "gates", "betr", 5, "X2_GATES_R1", "Strict vetoes on the Betr Under top 5 (R15).",
              "Betr Under regular, rank final HP, one per player, top 5 (R15) after Betr strict gates: drop L, mkt, pb, gap. " + _GATE_SRC, _NEED_GATES),
    "R29": NR("X2G-HYG", "gates", "multi", None, "X2_GATES_R1", "Core do-not-use filter on unranked legs; expected near break-even.",
              "every unranked PrizePicks and Betr Under leg after core gates (drop L, mkt, pb) and every Underdog regular/higher/lower Under leg after "
              "UD core gates (drop L, pb). " + _GATE_SRC, _NEED_GATES, side="U"),
    "R30": NR("PP20-HALF-DROP", "rank", "prizepicks", 20, "X2_VERIFY_R2", "Within the same selection half-point legs ran below whole lines; measure it forward.",
              _PP_BASE + ", top 20; THEN drop whole-number lines, NO refill (half-point legs only)", half="drop"),
    "R31": NR("PP10-HALF-DROP", "rank", "prizepicks", 10, "X2_VERIFY_R2", "Same as R30 at rank depth 10.",
              _PP_BASE + ", top 10; THEN drop whole-number lines, NO refill (half-point legs only)", half="drop"),
    "R32": NR("PP10-HALF-REFILL", "rank", "prizepicks", 10, "X2_VERIFY_R2", "Control: half-point-only with refill was about zero in the studies.",
              _PP_BASE + "; half-point lines only (filter BEFORE ranking, refill), top 10", half="refill"),
    "R33": NR("PP20-HALF-REFILL", "rank", "prizepicks", 20, "X2_VERIFY_R2", "Control: half-point-only with refill was about zero in the studies.",
              _PP_BASE + "; half-point lines only (filter BEFORE ranking, refill), top 20", half="refill"),
    "R34": NR("PP10-MIX", "mix", "prizepicks", 10, "X2_DIST_R1", "Plain minutes-mixture distribution ranked the top 10 differently from the current baseline.",
              "PrizePicks Under window-board legs, line_type regular, playable, not alt, prop with x2_dist_params run final family mix; "
              "P(Under | no push) = minutes mixture (not calibrated): node ratios of real/expected minutes from all layer D x2_baseline_v2_rows of "
              "played games in months before the slate month (36 cells exp_min x min_sd, 13 quantile nodes, research_x2_dist.min_tables, with_mis "
              "False), layer D mean of the date, alpha / cond_var_a / cond_var_b of the latest x2_dist_params month <= slate month; rank P high to "
              "low, ties player_id % 997; one per player; top 10; break-even 6^(-1/3)"),
    "R35": NR("DERIVED-HIGH-U", "derived", "multi", 10, "X2_R5TEST_R1 (6A_child_high_U)", "Derived lines set high against the parent line; failed dev, passed December only.",
              "research_x2_r5test 6A: Under legs pooled over PrizePicks, Underdog, Betr, Sleeper, Fliff (its eligible() app conditions; baseline row "
              "x2_base2 else x2_daily_base for player and prop); child/parent pairs PAIRS; parent line = same app and side, else any app; share = "
              "sum child / sum parent over the player's last 20 appearances before the date (>=8 games); sd = max(std(child - parent*share), 0.5); "
              "keep line - parent_line*share >= 0.5; rank gap/sd high to low, ties name_key, app, prop, line; one per player; top 10. "
              "Differs from the study only in that no outcome-based filter on app x prop is applied"),
    "R36": NR("BETR5-HALF", "rank", "betr", 5, "X2_VERIFY_R2 (halfpoint_only, with refill)", "Betr Under top 5 restricted to half-point lines.",
              "Betr Under, ltype regular, x2_daily_final pre_tip rows with player_id, hp, break_even; half-point lines only (filter BEFORE ranking); "
              "rank hp high to low, ties name_key then line; one per player; top 5", key="hp", half="refill"),
    "R37": NR("UD15-TEAM1", "rank", "underdog", 15, "X2_BADDAYS_R1 (capt1)", "One leg per team reduces same-game correlation of a day's list.",
              "Underdog Under, ltype regular, x2_daily_final pre_tip rows with player_id, hp, break_even; rank hp/break_even-1 high to low, ties "
              "name_key then line; one per player; then one leg per team (team of the window-board leg; no team = one group); top 15", key="score", capt=1),
    "R38": NR("PP20-TEAM1", "rank", "prizepicks", 20, "X2_BADDAYS_R1 (capt1)", "Passed the bad-day study's pre-registered rule on history.",
              _PP_BASE + "; then one leg per team (team of the window-board leg; no team = one group), with refill; top 20", capt=1),
    "R39": NR("PP20-TIEAWARE", "tie", "prizepicks", 20, "X2_VERIFY_R2 (whole-line finding)", "Count pushes as non-wins when ranking; whole lines stay allowed.",
              _PP_BASE + " but ranked by P(win) = p_adj * (1 - P(push)), P(push) = 0 on half-point lines and on whole lines the layer D push "
              "probability of nba_research.x2_bv2_price (a whole-line leg without one is out); top 20"),
}


def def_hash(rid):
    r = NEW_RULES[rid]
    d = {k: r[k] for k in ("code", "kind", "app", "side", "n", "source", "text", "par")}
    return hashlib.sha256(json.dumps({"id": rid, **d}, sort_keys=True).encode()).hexdigest()


def old_hash(rid):
    v = RULES[rid] if rid in RULES else NOT_SCORED[rid]
    return hashlib.sha256(json.dumps({"id": rid, "def": v}, sort_keys=True).encode()).hexdigest()


NEW_DDL = [
    "ALTER TABLE nba_research.x2_fwd_picks ADD COLUMN IF NOT EXISTS app text, ADD COLUMN IF NOT EXISTS whole_or_half text, "
    "ADD COLUMN IF NOT EXISTS priced boolean, ADD COLUMN IF NOT EXISTS prop_group text, ADD COLUMN IF NOT EXISTS official_status text, "
    "ADD COLUMN IF NOT EXISTS official_flags int, ADD COLUMN IF NOT EXISTS official_src text",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_rules (rule_id text PRIMARY KEY, code text, def_hash text, frozen_at timestamptz,
       definition jsonb, source text, rationale text, computable boolean, registered_at timestamptz NOT NULL default now())""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_dryrun (rule_id text, game_date date, rank int, player_id int, name_key text,
       app text, prop text, line real, side text, line_type text, mult real, breakeven real, score real, baseline_src text, result text,
       stat_actual real, whole_or_half text, priced boolean, prop_group text, official_status text, official_flags int, official_src text,
       status text, n_pool int, created_at timestamptz NOT NULL default now(), graded_at timestamptz)""",
]
PERIODS = ("_q1", "_q2", "_q3", "_q4", "_h1", "_h2")
PGROUP = {"pts": "points", "pra": "combos", "pr": "combos", "pa": "combos", "ra": "combos", "fantasy": "fantasy", "reb": "reb_ast", "ast": "reb_ast",
          "fg3m": "threes", "fg3a": "threes", "stl": "defense", "blk": "defense", "stocks": "defense", "oreb": "oreb_dreb", "dreb": "oreb_dreb",
          "tov": "tov_pf", "pf": "tov_pf", "fga": "shot_volume", "fgm": "shot_volume", "fta": "shot_volume", "ftm": "shot_volume",
          "fg2a": "shot_volume", "fg2m": "shot_volume", "dunks": "dunks", "dd": "double_triple", "td": "double_triple"}
PROPMAP = dict(points="pts", rebounds="reb", assists="ast", threes_made="fg3m", threes_attempted="fg3a", steals="stl", blocks="blk",
               turnovers="tov", fga="fga", fgm="fgm", fta="fta", ftm="ftm", two_pointers_attempted="fg2a", two_pointers_attempts="fg2a",
               two_pointers_made="fg2m", oreb="oreb", dreb="dreb", personal_fouls="pf", pra="pra", pts_reb="pr", pts_ast="pa", reb_ast="ra",
               stocks="stocks", fantasy_points="fantasy", points_q1="pts_q1", rebounds_q1="reb_q1", assists_q1="ast_q1",
               threes_made_q1="fg3m_q1", points_h1="pts_h1", rebounds_h1="reb_h1", assists_h1="ast_h1", pra_h1="pra_h1", pra_q1="pra_q1")
PROPMAP["1h_pts_+_rebs_+_asts"] = "pra_h1"
# grader keys for props outside GKEY (GKEY, used by R1-R12, is unchanged)
XKEY = {"threes_made": "player_threes", "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists",
        "reb_ast": "player_rebounds_assists", "1h_pts_+_rebs_+_asts": "player_pra_h1"}


def prop_group(prop):
    if str(prop).endswith(PERIODS) or prop == "1h_pts_+_rebs_+_asts":
        return "period"
    b = PROPMAP.get(prop, {"double_double": "dd", "to_record_a_double_double": "dd", "triple_double": "td",
                           "to_record_a_triple_double": "td", "fantasy_score": "fantasy"}.get(prop, prop))
    return PGROUP.get(b, "other")


def _multi(k):
    return lambda r: float(sum(r[c] >= 10 for c in ("PTS", "REB", "AST", "STL", "BLK")) >= k)


# grade() reads G.BASE[GKEY[prop]]: add keys for props only R26+ can pick (setdefault: the R1-R12 entries are not touched)
G.BASE.setdefault("x2fwd_dd", _multi(2))
G.BASE.setdefault("x2fwd_td", _multi(3))
for _p in list(PROPMAP):
    GKEY.setdefault(_p, XKEY.get(_p, "player_" + _p))
for _p in ("double_double", "to_record_a_double_double"):
    GKEY.setdefault(_p, "x2fwd_dd")
for _p in ("triple_double", "to_record_a_triple_double"):
    GKEY.setdefault(_p, "x2fwd_td")


def stat_value(prop, rec):
    return float(G.BASE[GKEY.get(prop) or "player_" + prop](rec))


def whole_half(line):
    f = float(line) % 1
    return "half" if abs(f - .5) < 1e-4 else ("whole" if min(f, 1 - f) < 1e-4 else "other")


def annotate(table):
    """per-pick flags and official-app-rules settlement (nba_research.x2_settle_legs where the leg is there, else box score, flagged)."""
    if table == "x2_fwd_picks":
        for rid, r in RULES.items():
            conn.execute("UPDATE nba_research.x2_fwd_picks SET app=%s WHERE rule_id=%s AND app IS NULL", (r["app"], rid))
        conn.execute("UPDATE nba_research.x2_fwd_picks SET priced=sharp_price WHERE priced IS NULL AND sharp_price IS NOT NULL")
    for ln, pr in conn.execute(f"SELECT DISTINCT line, prop FROM nba_research.{table} WHERE (whole_or_half IS NULL OR prop_group IS NULL) AND prop IS NOT NULL").fetchall():
        conn.execute(f"UPDATE nba_research.{table} SET whole_or_half=%s, prop_group=%s WHERE line=%s AND prop=%s", (whole_half(ln), prop_group(pr), ln, pr))
    conn.execute(f"""UPDATE nba_research.{table} t SET official_status = s.status::text, official_flags = s.flags, official_src = 'x2_settle_legs'
                     FROM nba_research.x2_settle_legs s WHERE s.game_date = t.game_date AND s.app = t.app AND s.name_key = t.name_key
                     AND s.prop = t.prop AND s.line = t.line AND s.side::text = t.side AND t.result IS NOT NULL
                     AND t.official_src IS DISTINCT FROM 'x2_settle_legs'""")
    conn.execute(f"""UPDATE nba_research.{table} SET official_src = 'box_only', official_status = CASE
                     WHEN result = 'hit' THEN 'W' WHEN result = 'miss' THEN 'L' WHEN stat_actual IS NOT NULL THEN 'T' ELSE 'V' END
                     WHERE result IS NOT NULL AND official_src IS NULL""")


def register():
    for s in DDL + NEW_DDL:
        conn.execute(s)
    frozen_old = {**{f"R{i}": "2026-12-24 16:13+00" for i in range(1, 11)}, "R11a": "2026-12-24 16:13+00", "R11b": "2026-12-24 16:13+00",
                  "R12": "2026-12-24 16:28+00", **{f"R{i}": "2026-12-24 17:33+00" for i in (13, 14, 15)}, **{f"R{i}": "2026-12-24 18:01+00" for i in range(16, 26)}}
    rows = [(rid, None, old_hash(rid), frozen_old[rid], {"def": RULES.get(rid, NOT_SCORED.get(rid))}, "X2_FORWARD_REGISTRY", None, rid in RULES)
            for rid in list(RULES) + list(NOT_SCORED)]
    rows += [(rid, r["code"], def_hash(rid), NEW_FROZEN_AT, {k: r[k] for k in ("code", "kind", "app", "side", "n", "text", "par", "needs")},
              r["source"], r["why"], r["needs"] is None) for rid, r in NEW_RULES.items()]
    for x in rows:
        conn.execute("INSERT INTO nba_research.x2_fwd_rules (rule_id, code, def_hash, frozen_at, definition, source, rationale, computable) "
                     "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (rule_id) DO NOTHING",
                     (x[0], x[1], x[2], x[3], json.dumps(x[4]), x[5], x[6], x[7]))
    stored = {a: (b, c) for a, b, c in conn.execute("SELECT rule_id, def_hash, frozen_at FROM nba_research.x2_fwd_rules").fetchall()}
    md("")
    md("## Rule hashes (sha256 of the definition; stored = x2_fwd_rules)")
    md("| rule | frozen at (UTC) | hash in this code | same as stored |")
    md("|---|---|---|---|")
    bad = set()
    for x in rows:
        same = stored[x[0]][0] == x[2]
        if not same:
            bad.add(x[0])
        md(f"| {x[0]} | {stored[x[0]][1].astimezone(timezone.utc):%Y-%m-%d %H:%M} | {x[2]} | {'yes' if same else 'NO - DEFINITION CHANGED'} |")
    return bad


class InputMissing(Exception):
    pass


_FULL = {}


def full_legs(days, d):
    """the whole assembled day (every prop); Days.get keeps only the R1-R12 props."""
    if d not in _FULL:
        dd = date.fromisoformat(d)
        f = LB.process(conn, days.L, days.teams, dd, dd, defaultdict(int))
        if len(f):
            f["game_date"] = d
        _FULL[d] = f
    return _FULL[d]


def daily_rows(d, app, live):
    f = qc(f"SELECT game_date, app, player_id, name_key, prop, line, side, ltype AS line_type, mult, p_mkt, p_adj, hp, break_even, snapshot_ts, base_src, params_month, pre_tip "
           f"FROM nba_research.x2_daily_final WHERE game_date='{d}' AND app='{app}' AND side='U' AND ltype='regular'" + (" AND pre_tip" if live else ""))
    f = f[f.player_id.notna() & f.hp.notna() & np.isfinite(pd.to_numeric(f.break_even, errors="coerce"))].copy()
    if not len(f):
        raise InputMissing(f"nba_research.x2_daily_final has no {'pre-tip ' if live else ''}{app} Under rows for the date")
    f["game_date"] = d
    f["mult_src"], f["late_capture"] = None, False
    return f


def half_mask(x):
    return (np.abs(np.mod(x.line.astype(float), 1) - .5) < 1e-4)


def with_team(x, legs):
    t = legs.dropna(subset=["team"]).drop_duplicates("name_key").set_index("name_key").team if len(legs) else pd.Series(dtype=object)
    return x.assign(team=x.name_key.map(t).fillna("?"))


def head(x, n, cols, asc):
    x = x.sort_values(cols, ascending=asc, kind="stable").drop_duplicates(["player_id"]).copy()
    x["rank"] = np.arange(1, len(x) + 1)
    return x


def sel_rank(rid, d, days, live):
    r, par = NEW_RULES[rid], NEW_RULES[rid]["par"]
    f = daily_rows(d, r["app"], live)
    key = par.get("key", "p_adj")
    if key == "score":
        f["score"] = f.hp / f.break_even - 1
    else:
        f["score"] = f[key]
    f = f[f.score.notna()]
    if not len(f):
        raise InputMissing(f"no {key} value on any leg of the date")
    if par.get("half") == "refill":
        f = f[half_mask(f)]
    if par.get("capt"):
        legs = full_legs(days, d)
        if not len(legs):
            raise InputMissing("no window-board legs to take the team from")
        f = with_team(f, legs)
    x = head(f, r["n"], ["score", "name_key", "line"], [False, True, True])
    if par.get("capt"):
        x = x[x.groupby("team").cumcount() < par["capt"]].copy()
        x["rank"] = np.arange(1, len(x) + 1)
    x = x[x["rank"] <= r["n"]]
    n_pool = len(f)
    if par.get("half") == "drop":
        x = x[half_mask(x)]                  # rank numbers keep their gaps: no refill
    src = "daily_final:" + str(f.base_src.iloc[0])
    return x, n_pool, src


def sel_tie(rid, d, days, live):
    f = daily_rows(d, "prizepicks", live)
    f = f[f.p_adj.notna()].copy()
    if not conn.execute("SELECT 1 FROM nba_research.x2_baseline_v2_rows WHERE game_date=%s AND layer='D' LIMIT 1", (d,)).fetchone():
        raise InputMissing("x2_baseline_v2 layer D has no rows for the date (push probability)")
    whole = f[~half_mask(f)][["player_id", "prop", "line"]].drop_duplicates()
    push = {}
    if len(whole):
        for pid, pr, ln, pp in conn.execute(
                "SELECT u.pid, u.prop, u.line, x.p_push FROM unnest(%s::int[], %s::text[], %s::float8[]) u(pid, prop, line), "
                "LATERAL nba_research.x2_bv2_price(%s::date, 'D', u.pid, u.prop, u.line) x",
                ([int(v) for v in whole.player_id], list(whole["prop"]), [float(v) for v in whole.line], d)).fetchall():
            push[(int(pid), pr, round(float(ln), 2))] = pp
    pp = [0.0 if abs(float(l) % 1 - .5) < 1e-4 else push.get((int(p), pr, round(float(l), 2)), np.nan)
          for p, pr, l in zip(f.player_id, f["prop"], f.line)]
    f["score"] = f.p_adj * (1 - pd.to_numeric(pd.Series(pp, index=f.index), errors="coerce"))
    f = f[f.score.notna()]
    x = head(f, 20, ["score", "name_key", "line"], [False, True, True])
    return x[x["rank"] <= 20], len(f), "daily_final:" + str(f.base_src.iloc[0]) + "+bv2_push"


_MIX = {}
WSL = np.array([0, .02, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, 1.])
WW = np.diff(WSL)


def mix_cells(em, sd):
    return (np.searchsorted([10, 16, 22, 28, 33], em) * 3 + np.searchsorted([5, 7.5], np.where(np.isnan(sd), 6., sd))) * 2


def mix_table(month):
    """research_x2_dist.min_tables (with_mis False) for one month, from layer D rows of played games dated before it."""
    if month not in _MIX:
        h = " UNION ALL ".join(f"SELECT nba_player_id::bigint pid, game_id::bigint gid, min::float8 m FROM nba_stats.player_game_log{s} "
                               f"WHERE min>0 AND game_date>='2024-10-01' AND game_date<'{month}'" for s in ("", "_postseason"))
        f = qc(f"SELECT b.exp_min::float8 exp_min, b.min_sd::float8 min_sd, g.m FROM nba_research.x2_baseline_v2_rows b JOIN (SELECT DISTINCT ON (pid, gid) * FROM ({h}) z ORDER BY pid, gid) g "
               f"ON g.pid=b.player_id AND g.gid=b.game_id::bigint WHERE b.layer='D' AND b.game_date>='2024-10-01' AND b.game_date<'{month}'")
        if len(f) < 1500:
            raise InputMissing("fewer than 1500 earlier layer D player-games for the minutes nodes")
        z = np.clip(f.m.values / np.maximum(f.exp_min.values, 1), .02, 3.)
        c = mix_cells(f.exp_min.values, f.min_sd.values)

        def nodes(v):
            v = np.sort(v)
            e = np.round(WSL * len(v)).astype(int)
            return np.array([v[e[i]:max(e[i + 1], e[i] + 1)].mean() for i in range(len(WW))])
        T = np.zeros((36, len(WW)))
        for j in range(36):
            sel = c == j
            if sel.sum() < 200:
                sel = (c // 2) == (j // 2)
            if sel.sum() < 200:
                sel = (c // 6) == (j // 6)
            T[j] = nodes(z[sel] if sel.sum() >= 200 else z)
        _MIX[month] = (T, len(f))
    return _MIX[month][0]


def mix_p_under(bp, line, mu, nodes, al, a, b):
    """P(under | no push) of one leg under the minutes mixture."""
    g = nodes ** al
    mn = max(mu, .003) * g / (g * WW).sum()
    vn = a * np.maximum(mn, .02) ** b
    if bp.startswith("fantasy"):
        t = max(line - .5, -1.)
        i = math.floor(t)
        F = lambda k: 0. if k < 0 else float((WW * st.norm.cdf((k + .5 - mn) / np.sqrt(np.maximum(vn, 1.)))).sum())
        return F(i) * (1 - (t - i)) + F(i + 1) * (t - i)
    mm = np.maximum(mn, .003)
    ph = np.clip(np.maximum(vn / mm, 1.001), 1.001, 200.)
    F = lambda k: 0. if k < 0 else float((WW * st.nbinom.cdf(k, mm / (ph - 1), 1 / ph)).sum())
    fl = math.floor(line + 1e-6)
    over = 1 - F(fl)
    under = F(fl - 1 if abs(line - fl) < 1e-6 else fl)
    return 1 - over / max(over + under, 1e-9)


def window_under(legs, app):
    x = legs[(legs.app == app) & (legs.side == "U") & (legs.line_type == "regular") & legs.player_id.notna()]
    return x[(x.playable.isna() | truthy(x.playable)) & ~truthy(x.is_alt)].copy()


def sel_mix(rid, d, days, live):
    month = d[:7] + "-01"
    pm = conn.execute("SELECT max(month) FROM nba_research.x2_dist_params WHERE run='final' AND family='mix' AND month<=%s", (month,)).fetchone()[0]
    if pm is None:
        raise InputMissing("no x2_dist_params run final family mix for the month")
    par = {p: v for p, v in conn.execute("SELECT prop, params FROM nba_research.x2_dist_params WHERE run='final' AND family='mix' AND month=%s", (pm,)).fetchall()}
    ids = dict(conn.execute("SELECT prop, prop_id FROM nba_research.x2_baseline_v2_props").fetchall())
    alias = dict(conn.execute("SELECT app_prop, prop FROM nba_research.x2_baseline_v2_alias").fetchall())
    base = {r[0]: (r[1], r[2], r[3]) for r in conn.execute(
        "SELECT DISTINCT ON (player_id) player_id, exp_min, min_sd, mean FROM nba_research.x2_baseline_v2_rows WHERE game_date=%s AND layer='D' "
        "ORDER BY player_id, game_id", (d,)).fetchall()}
    if not base:
        raise InputMissing("x2_baseline_v2 layer D has no rows for the date")
    legs = full_legs(days, d)
    if not len(legs):
        raise InputMissing("no window-board legs")
    T = mix_table(month)
    f = window_under(legs, "prizepicks")
    score = []
    for pid, pr, line in zip(f.player_id, f["prop"], f.line):
        bp = alias.get(pr, pr)
        v = base.get(int(pid))
        mu = None if v is None or bp not in par or bp not in ids else v[2][ids[bp]]
        if mu is None or mu != mu:
            score.append(np.nan)
            continue
        em, sd = float(v[0]), np.nan if v[1] is None else float(v[1])
        q = par[bp]
        score.append(mix_p_under(bp, float(line), float(mu), T[int(mix_cells(em, sd))], q["alpha"], q["cond_var_a"], q["cond_var_b"]))
    f["score"] = score
    f = f[f.score.notna()].copy()
    f["m997"] = f.player_id.astype(int) % 997
    x = head(f, 10, ["score", "m997", "line"], [False, True, True])
    x = x[x["rank"] <= 10].assign(break_even=BE6)
    return x, len(f), f"mix:params{pm}"


PAIRS = [("dreb", "reb"), ("oreb", "reb"), ("fg2a", "fga"), ("fg3a", "fga"), ("fg2m", "fgm"), ("fgm", "fga"), ("ftm", "fta"), ("fg3m", "fg3a"),
         ("pts_q1", "pts"), ("reb_q1", "reb"), ("ast_q1", "ast"), ("pts_h1", "pts"), ("pra_h1", "pra")]


def box_history(pids, before):
    """appearances (mins>0) of these players before the date, with first-quarter / first-half columns, as research_x2_r5test.boxes."""
    inl = ",".join(str(int(p)) for p in pids)
    stats = ["pts", "reb", "ast", "fg3m", "fg3a", "fga", "fgm", "fta", "ftm", "oreb", "dreb"]
    cols = "replace(nba_player_id::text,'nba_','')::bigint pid, game_id::bigint gid, game_date::text d, " + ",".join(f"{c}::float8 {c}" for c in stats)
    g = qc(" UNION ALL ".join(f"SELECT {cols} FROM nba_stats.player_game_log{s} WHERE min>0 AND game_date>='2024-10-01' AND game_date<'{before}' "
                              f"AND replace(nba_player_id::text,'nba_','')::bigint IN ({inl})" for s in ("", "_postseason")))
    g = g.drop_duplicates(["pid", "d"]).sort_values(["pid", "d"]).reset_index(drop=True)
    w = f"replace(player_id::text,'nba_','')::bigint IN ({inl}) AND period<=2"
    Q = pd.concat([qc(f"SELECT replace(player_id::text,'nba_','')::bigint pid, game_id::bigint gid, period, pts::float8 pts, (oreb+dreb)::float8 reb, ast::float8 ast "
                      f"FROM nba_research.x2_raw_player_period WHERE game_date>='2024-10-01' AND {w}"),
                   qc(f"SELECT replace(player_id::text,'nba_','')::bigint pid, game_id::bigint gid, period, pts::float8 pts, reb::float8 reb, ast::float8 ast "
                      f"FROM nba_stats.player_period_log WHERE game_date>='2024-10-01' AND {w}")]).drop_duplicates(["pid", "gid", "period"])
    for nm, sel in (("q1", Q.period == 1), ("h1", Q.period <= 2)):
        s = Q[sel].groupby(["pid", "gid"])[["pts", "reb", "ast"]].sum().rename(columns={c: f"{c}_{nm}" for c in ("pts", "reb", "ast")}).reset_index()
        g = g.merge(s, on=["pid", "gid"], how="left")
    g["pra_h1"] = g.pts_h1 + g.reb_h1 + g.ast_h1
    g["fg2a"], g["fg2m"] = g.fga - g.fg3a, g.fgm - g.fg3m
    g["pra"] = g.pts + g.reb + g.ast
    return {int(k): v for k, v in g.groupby("pid")}


def sel_derived(rid, d, days, live):
    legs = full_legs(days, d)
    if not len(legs):
        raise InputMissing("no window-board legs")
    tab = "x2_base2" if conn.execute("SELECT 1 FROM nba_research.x2_base2 WHERE game_date=%s LIMIT 1", (d,)).fetchone() else "x2_daily_base"
    ids = dict(conn.execute("SELECT prop, prop_id FROM nba_research.x2_base2_props").fetchall())
    base = dict(conn.execute(f"SELECT DISTINCT ON (player_id) player_id, mean::text FROM nba_research.{tab} WHERE game_date=%s ORDER BY player_id", (d,)).fetchall())
    if not base:
        raise InputMissing("neither x2_base2 nor x2_daily_base has the date (eligibility needs a baseline row)")
    base = {p: v.strip("{}").split(",") for p, v in base.items()}
    E = legs[legs.player_id.notna() & (legs.playable.isna() | truthy(legs.playable))].copy()
    E["bp"] = E["prop"].map(PROPMAP).fillna(E["prop"])
    m = pd.to_numeric(E.mult, errors="coerce")
    E["be"] = np.where(E.app.isin(["prizepicks", "betr"]), BE6, np.where(E.app == "underdog", 6.5 ** (-1 / 3) / m,
                                                                        np.where(E.app.isin(["sleeper", "fliff"]), 1 / m, np.nan)))
    alt, lt = truthy(E.is_alt), E.line_type
    has = [int(p) in base and b in ids and base[int(p)][ids[b]] != "NULL" for p, b in zip(E.player_id, E.bp)]
    keep = np.array(has) & np.isfinite(E.be) & (E.be > 0) & (E.be < 1.0001) & (
        ((E.app == "prizepicks") & (lt == "regular") & ~alt)
        | ((E.app == "underdog") & lt.isin(["regular", "higher_payout", "lower_payout"]) & ~alt & (E.mult_src != "default") & E.mult.notna())
        | ((E.app == "betr") & (lt == "regular"))
        | (E.app.isin(["sleeper", "fliff"]) & (lt == "regular") & ~alt & E.mult.notna()))
    E = E[keep].sort_values(["app", "name_key", "bp", "line", "side"], kind="stable")
    J = []
    for ch, par in PAIRS:
        C = E[(E.bp == ch) & (E.side == "U")]
        P = E[E.bp == par]
        if not len(C) or not len(P):
            continue
        own = P.drop_duplicates(["app", "name_key", "side"])[["app", "name_key", "side", "line"]].rename(columns={"line": "pline"})
        anyl = P.drop_duplicates(["name_key"])[["name_key", "line"]].rename(columns={"line": "pline_any"})
        j = C.merge(own, on=["app", "name_key", "side"], how="left").merge(anyl, on="name_key", how="left")
        j["pline"] = j.pline.fillna(j.pline_any)
        J.append(j[j.pline > 0].assign(ch=ch, par=par))
    if not J:
        return E.iloc[:0].assign(rank=[], score=[], break_even=[]), 0, "box_share:" + tab
    J = pd.concat(J, ignore_index=True)
    hist = box_history(sorted({int(p) for p in J.player_id}), d)
    share, sd = [], []
    for pid, ch, par in zip(J.player_id, J.ch, J.par):
        s_, sd_ = np.nan, np.nan
        g = hist.get(int(pid))
        if g is not None:
            a, b = g[ch].values[-20:].astype(float), g[par].values[-20:].astype(float)
            ok = np.isfinite(a) & np.isfinite(b)
            if ok.sum() >= 8 and b[ok].sum() > 0:
                s_ = a[ok].sum() / b[ok].sum()
                sd_ = max(float((a[ok] - b[ok] * s_).std()), .5)
        share.append(s_)
        sd.append(sd_)
    J["mis"] = J.line.astype(float) - J.pline.astype(float) * np.array(share)
    J["score"] = J.mis / np.array(sd)
    S = J[(J.mis >= .5) & J.score.notna()]
    x = S.sort_values(["score", "name_key", "app", "bp", "line"], ascending=[False, True, True, True, True], kind="stable").drop_duplicates("name_key").head(10).copy()
    x["rank"] = np.arange(1, len(x) + 1)
    x["break_even"] = x.be
    return x, len(J), "box_share:" + tab


SELECTORS = {"rank": sel_rank, "tie": sel_tie, "mix": sel_mix, "derived": sel_derived}


def pick_values(x, d):
    snap = getattr(x, "snapshot_ts", None)
    snap = None if snap is None or pd.isna(snap) else pd.Timestamp(snap).to_pydatetime()
    mult = None if pd.isna(x.mult) else float(x.mult)
    src = getattr(x, "mult_src", None)
    return dict(player_id=int(x.player_id), name_key=x.name_key, prop=x.prop, line=float(x.line), side=x.side, line_type=x.line_type, mult=mult,
                mult_src=None if src is None or pd.isna(src) else src, breakeven=float(x.break_even), score=float(x.score), snap=snap,
                late=bool(getattr(x, "late_capture", False)), priced=not pd.isna(x.p_mkt), whole=whole_half(x.line), group=prop_group(x.prop))


def select_new(rid, d, days, live):
    r = NEW_RULES[rid]
    if r["needs"]:
        raise InputMissing(r["needs"])
    return SELECTORS[r["kind"]](rid, d, days, live)


def run_new(days, board, bad):
    """R26+ forward path. A failing rule is recorded and never stops the run."""
    for d in board:
        if d < NEW_FIRST_DATE:
            continue
        cal = conn.execute("SELECT min(game_datetime_utc) FROM nba_calendar.games WHERE game_date=%s", (d,)).fetchone()[0]
        done = {a: b for a, b in conn.execute("SELECT rule_id, status FROM nba_research.x2_fwd_days WHERE game_date=%s", (d,)).fetchall()}
        for rid, r in NEW_RULES.items():
            if done.get(rid) == "selected" or rid in bad:
                continue
            x, n_pool, src = None, 0, None
            try:
                if not r["needs"] and (cal is None or datetime.now(timezone.utc) >= cal):
                    status, note = "missed_pre_tip", "not selected before the first tip: no forward pick"
                else:
                    x, n_pool, src = select_new(rid, d, days, live=True)
                    status, note = ("selected", "") if len(x) else ("no_legs", "no leg qualifies (retried next run)")
            except InputMissing as e:
                status, note = "input_missing", f"not scored: input missing - {e}"
            except Exception as e:
                status, note = "error", f"{type(e).__name__}: {e}"[:300]
                log(f"{d} {rid} ERROR {note}")
            try:
                now = datetime.now(timezone.utc)
                if status == "selected" and now >= cal:
                    status, note = "missed_pre_tip", "selection finished after the first tip: not stored"
                log(f"{d} {rid}: pool {n_pool} picks {len(x) if x is not None else 0} {status} {note[:120]}")
                if not WRITE:
                    if status == "selected":
                        print(x[["rank", "name_key", "prop", "line", "score"]].to_string(index=False), flush=True)
                    continue
                with conn.transaction():
                    n = 0
                    if status == "selected":
                        for y in x.itertuples(index=False):
                            v = pick_values(y, d)
                            app = y.app
                            conn.execute(
                                "INSERT INTO nba_research.x2_fwd_picks (rule_id, game_date, rank, player_id, name_key, prop, line, side, line_type, mult, "
                                "mult_src, breakeven, score, baseline_src, snapshot_ts, first_tip, late_capture, evidence, app, priced, whole_or_half, "
                                "prop_group, market_class, sharp_price) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                                (rid, d, int(y.rank), v["player_id"], v["name_key"], v["prop"], v["line"], v["side"], v["line_type"], v["mult"],
                                 v["mult_src"], v["breakeven"], v["score"], src, v["snap"], cal, v["late"], "forward", app, v["priced"], v["whole"],
                                 v["group"], market_class(app, v["prop"]), v["priced"]))
                            n += 1
                    conn.execute("INSERT INTO nba_research.x2_fwd_days (rule_id, game_date, status, n_pool, n_picks, baseline_src, note) "
                                 "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (rule_id, game_date) DO UPDATE SET status=excluded.status, "
                                 "n_pool=excluded.n_pool, n_picks=excluded.n_picks, baseline_src=excluded.baseline_src, note=excluded.note, updated_at=now()",
                                 (rid, d, status, int(n_pool), int(n), src, note))
            except Exception as e:
                log(f"{d} {rid} ERROR while storing: {type(e).__name__}: {e}"[:300])


def dry(days, d):
    """self-test on a date already played: selections go to x2_fwd_dryrun only, then are graded there."""
    conn.execute("DELETE FROM nba_research.x2_fwd_dryrun WHERE game_date=%s", (d,))
    md("")
    md(f"## DRY RUN {d} (not forward evidence; table x2_fwd_dryrun)")
    md("| rule | code | status | pool | picks | hit | miss | void | half | whole | priced | official src | note |")
    md("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for rid, r in NEW_RULES.items():
        x, n_pool, src, status, note = None, 0, None, "selected", ""
        try:
            x, n_pool, src = select_new(rid, d, days, live=False)
            if not len(x):
                status = "no_legs"
        except InputMissing as e:
            status, note = "input_missing", f"not scored: input missing - {e}"
        except Exception as e:
            status, note = "error", f"{type(e).__name__}: {e}"[:300]
            log(f"DRY {rid} ERROR {note}")
        if status == "selected":
            for y in x.itertuples(index=False):
                v = pick_values(y, d)
                rec = days.L.rec.get((v["player_id"], date.fromisoformat(d)))
                act, res = None, "void"
                if rec is not None and rec["played"]:
                    try:
                        act = stat_value(v["prop"], rec)
                        if abs(act - v["line"]) > 1e-6:
                            res = "hit" if (act > v["line"]) == (v["side"] == "O") else "miss"
                    except (KeyError, TypeError):
                        res = None
                conn.execute("INSERT INTO nba_research.x2_fwd_dryrun (rule_id, game_date, rank, player_id, name_key, app, prop, line, side, line_type, "
                             "mult, breakeven, score, baseline_src, result, stat_actual, whole_or_half, priced, prop_group, status, n_pool, graded_at) "
                             "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())",
                             (rid, d, int(y.rank), v["player_id"], v["name_key"], y.app, v["prop"], v["line"], v["side"], v["line_type"], v["mult"],
                              v["breakeven"], v["score"], src, res, act, v["whole"], v["priced"], v["group"], status, int(n_pool)))
        else:
            conn.execute("INSERT INTO nba_research.x2_fwd_dryrun (rule_id, game_date, status, n_pool) VALUES (%s,%s,%s,%s)", (rid, d, status, int(n_pool)))
        annotate("x2_fwd_dryrun")
        c = conn.execute("SELECT count(rank), count(*) FILTER (WHERE result='hit'), count(*) FILTER (WHERE result='miss'), "
                         "count(*) FILTER (WHERE result='void'), count(*) FILTER (WHERE whole_or_half='half'), count(*) FILTER (WHERE whole_or_half='whole'), "
                         "count(*) FILTER (WHERE priced), coalesce(string_agg(DISTINCT official_src, ','), '-') FROM nba_research.x2_fwd_dryrun "
                         "WHERE rule_id=%s AND game_date=%s", (rid, d)).fetchone()
        md(f"| {rid} | {r['code']} | {status} | {n_pool} | " + " | ".join(str(v) for v in c) + f" | {note[:90]} |")
    md("")
    md("| rule | # | app | player | prop | line | score | break-even | result | official |")
    md("|---|---|---|---|---|---|---|---|---|---|")
    for q in conn.execute("SELECT rule_id, rank, app, name_key, prop, line, score, breakeven, result, official_status, official_src FROM nba_research.x2_fwd_dryrun "
                          "WHERE game_date=%s AND rank IS NOT NULL ORDER BY rule_id, rank", (d,)).fetchall():
        md(f"| {q[0]} | {q[1]} | {q[2]} | {q[3]} | {q[4]} | {q[5]:g} | {q[6]:.3f} | {q[7]:.3f} | {q[8]} | {q[9]} ({q[10]}) |")


def forward_new(days):
    """after run(): register, select R26+, grade, flag, rebuild the log. Nothing here changes an R1-R25 selection."""
    a = max(ENV.get("FROM") or START, NEW_FIRST_DATE)
    b = ENV.get("TO") or datetime.now(timezone(timedelta(hours=-8))).date().isoformat()
    board = [r[0].isoformat() for r in conn.execute(
        "SELECT DISTINCT game_date FROM nba_market.board_snapshots WHERE bookmaker IN ('prizepicks','underdog','betr','fliff') "
        "AND snapshot_label='window' AND game_date BETWEEN %s AND %s ORDER BY 1", (a, b))]
    bad = register() if WRITE else set()
    run_new(days, board, bad)
    if WRITE:
        grade(days)
        annotate("x2_fwd_picks")
        report()


# ====================================================================== R40+ (added 2026-12-24; R1-R39 above are unchanged)
# Freeze time of R40+ = the moment the rule row is first written to nba_research.x2_fwd_rules (database clock).
# This block is additive: it wraps register / run_new / dry / forward_new and leaves their R1-R39 code as it was. New tables: x2_fwd_fs_train,
# x2_fwd_fs_fits, x2_fwd_slips, x2_fwd_slip_days, x2_fwd_control. Env: MODE=fsprep builds the FS rules' training cache (once).
import zlib

NEW_DDL += [
    "ALTER TABLE nba_research.x2_fwd_picks ADD COLUMN IF NOT EXISTS price_variant text",
    "ALTER TABLE nba_research.x2_fwd_dryrun ADD COLUMN IF NOT EXISTS price_variant text",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_fs_train (app text, game_date date, n int, data bytea NOT NULL, PRIMARY KEY (app, game_date))""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_fs_fits (app text, week date, variant text, beta float8[] NOT NULL, n_train int,
       built_at timestamptz NOT NULL default now(), PRIMARY KEY (app, week, variant))""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_slips (rule_id text, game_date date, slip_no int, rank_a int, rank_b int, game_a text, game_b text,
       team_a text, team_b text, stake real, payout_mult real, profit real, created_at timestamptz NOT NULL default now(), graded_at timestamptz,
       PRIMARY KEY (rule_id, game_date, slip_no))""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_slip_days (rule_id text, game_date date, method text, slips real, staked real, profit real,
       updated_at timestamptz default now(), PRIMARY KEY (rule_id, game_date, method))""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_control (rule_id text, game_date date, rank int, k int, player_id int, name_key text, prop text,
       line real, side text, mult real, result text, stat_actual real, PRIMARY KEY (rule_id, game_date, rank, k))""",
]

_FS_COMMON = ("window board capture only; playable non-promo legs of nba_research.x2_daily_final (pre_tip rows) with player_id and multiplier > 0; "
              "probability = final HP (monthly parameters) then research_x2_apps3.recal version r1, lambda 30, one ridge logistic per app, refitted "
              "weekly on graded legs from 2026-10-20 up to (not including) the Monday of the scored week, at least 2000 legs, weekly warm start; "
              "EV = p x captured multiplier - 1; one leg per player (highest EV); rank EV high to low, ties name_key, prop, line; official "
              "settlement; no retuning")
_FS_STRICT = "STRICT price: sportsbook rows stamped at or before the leg's own board capture (hp, p_mkt_strict)"
_FS_LATEST = "LATEST price at scoring time (hp_hist, p_mkt); comparison list of the strict rule"
_FS_SLIPS = ("Slips: 2-pick Max, both legs from different games and different teams. Primary grouping rank-snake: take the best unused leg, pair it "
             "with the worst-ranked unused leg of another game and team, a leg with no partner stays out. Diagnostics: average over 200 random "
             "groupings (seeds from md5(rule|date)), and all cross-game pairs. A Fliff 2-pick with one void pays the winning survivor")
_FS_PASS = ("PASS BAR (forward picks only): at least 60 game days AND 500 graded legs, lower 95% day-bootstrap bound of flat leg ROI above 0, AND "
            "better than matched random same-day legs (same pool, multiplier within 0.05, seeded) at p < .01. A pass shows a positive edge only")
_H1 = ("From R13's selection (" + _PP_BASE + ", top 20): the 7 legs of the day with the highest p_up4 (nba_research.x2_minrisk_scores, cut_at before "
       "the first tip, ties name_key) against the other legs of the same list that have a p_up4; at least 14 of the 20 must have one")
_DEPTH = ("{app} {side}, ltype regular, x2_daily_final pre_tip rows with player_id and p_adj (availability-adjusted baseline probability of the leg "
          "side); rank p_adj high to low, ties name_key, prop, line (research_x2_depth ordering 'base'); one leg per player; top {n}. No price used")


def _add(rid, rule, computable=True, **extra):
    rule.update(frozen=None, computable=computable, **extra)
    NEW_RULES[rid] = rule


for _rid, _code, _n, _price, _app, _why in (
        ("R40", "FS-F2-STRICT", 10, "strict", "fliff", "The one Fliff candidate X2_FS_R1 found worth paper-tracking (2-pick, top 10)."),
        ("R41", "FS-F2-LATEST", 10, "latest", "fliff", "Same as R40 with the latest price at scoring time, to compare forward."),
        ("R42", "FS-F5-STRICT", 5, "strict", "fliff", "Secondary rule of X2_FS_R1: same as F2 at top 5."),
        ("R43", "FS-F5-LATEST", 5, "latest", "fliff", "Same as R42 with the latest price at scoring time."),
        ("R44", "FS-S5-STRICT", 5, "strict", "sleeper", "Sleeper fantasy Under mid-price: hypothesis only (model EV negative, realised positive)."),
        ("R45", "FS-S5-LATEST", 5, "latest", "sleeper", "Same as R44 with the latest price at scoring time.")):
    _cell = ("Fliff pick'em, both sides, every prop; top %d. " % _n if _app == "fliff" else
             "Sleeper, prop fantasy_points, side Under, 1.74 < multiplier <= 2.13; top %d. HYPOTHESIS ONLY. " % _n)
    _stake = 10 if _app == "fliff" else 5
    _add(_rid, NR(_code, "fs", _app, _n, "X2_FS_R1 section 9", _why,
                  _cell + _FS_COMMON + "; " + (_FS_STRICT if _price == "strict" else _FS_LATEST) + ". Tracked as flat legs and as slips at $%d. " % _stake
                  + _FS_SLIPS + ". " + _FS_PASS, side="OU" if _app == "fliff" else "U", price=_price, stake=_stake))
for _rid, _code, _n, _part in (("R46", "H1-PUP4-HI7", 7, "hi"), ("R47", "H1-PUP4-REST", 13, "lo")):
    _add(_rid, NR(_code, "h1", "prizepicks", _n, "X2_MINRISK_R1 section 8 (H1)",
                  "Post hoc reverse lead: inside the plain LESS top 20, high predicted-upside legs hit at least as well as the rest.",
                  _H1 + ("; this list = the 7 highest" if _part == "hi" else "; this list = the rest (13 when all 20 have a score)") +
                  ". Not evidence; no pass bar in the study", part=_part), computable=False)
for _rid, _code, _app, _side, _n, _why in (
        ("R48", "DEPTH-PP10-LESS", "prizepicks", "U", 10, "Depth study: the edge sits in about the first 10 legs a day."),
        ("R49", "DEPTH-UD10-LESS", "underdog", "U", 10, "Depth study: the edge sits in about the first 10 legs a day."),
        ("R50", "DEPTH-BETR10-LESS", "betr", "U", 10, "Depth study: the edge sits in about the first 10 legs a day."),
        ("R51", "DEPTH-BETR5-MORE", "betr", "O", 5, "Depth study: Betr MORE is the only MORE side that passed its depth rule, at N = 5.")):
    _add(_rid, NR(_code, "depth", _app, _n, "X2_DEPTH_R1", _why,
                  _DEPTH.format(app=_app, side="Under" if _side == "U" else "Over", n=_n) + ". The study gives no forward pass bar", side=_side))

FS_APPS = ["fliff", "sleeper"]
FS_HIST_END = "2026-12-22"        # last date of x2_base2 / x2_avail_minutes; later training days come from x2_daily_final
FS_COLS = ["mult", "over", "hp_s", "hp_l", "base", "mk_s", "mk_l", "won"]
EXTRA = {}                        # (rule, date) -> eligible pool of the selection, for the matched control
STASH = {}                        # (rule, date) -> selection made in this run


def monday(d):
    x = date.fromisoformat(d)
    return (x - timedelta(days=x.weekday())).isoformat()


def fs_put(d, app, m):
    conn.execute("INSERT INTO nba_research.x2_fwd_fs_train (app, game_date, n, data) VALUES (%s,%s,%s,%s) ON CONFLICT (app, game_date) "
                 "DO UPDATE SET n=excluded.n, data=excluded.data", (app, d, int(len(m)), zlib.compress(np.asarray(m, np.float32).tobytes())))


def fs_prep():
    """one-off: training rows 2026-10-20..FS_HIST_END (HP rebuilt with the research code, both price rules), then the current week's fits."""
    import research_x2_final as F
    for s in DDL + NEW_DDL:
        conn.execute(s)
    params = {r[0]["month"]: r[0] for r in conn.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params'").fetchall()}
    phid = params[max(params)]["phid"]
    a = date(2026, 10, 20)
    while a.isoformat() <= FS_HIST_END:
        b = min(a + timedelta(days=6), date.fromisoformat(FS_HIST_END))
        w = f"game_date BETWEEN '{a}' AND '{b}'"
        raw = qc(f"SELECT l.game_date d, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult, l.mult_src, "
                 f"l.mult_model, l.p_mkt, l.n_books, l.won, CASE WHEN s.name_key IS NULL THEN l.p_mkt ELSE s.p_strict END p_mkt_s "
                 f"FROM nba_research.x2_legs l LEFT JOIN (SELECT DISTINCT ON (game_date, app, name_key, prop, line, side) game_date, app, name_key, prop, "
                 f"line, side, p_strict FROM nba_research.x2_strict_price WHERE {w} ORDER BY game_date, app, name_key, prop, line, side) s "
                 f"ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line AND s.side=l.side "
                 f"WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.playable AND l.line_type<>'promo'")
        a = b + timedelta(days=1)
        if not len(raw):
            continue
        raw["d"] = raw.d.astype(str).str[:10]
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
        B = F.load_base(conn, w)
        res = {}
        for tag in ("s", "l"):
            x = raw.drop(columns=["p_mkt_s"])
            if tag == "s":
                x = x.assign(p_mkt=raw.p_mkt_s, n_books=np.where(np.isfinite(raw.p_mkt_s), raw.n_books, np.nan))
            L = F.build(x, B, phid)
            hp = np.full(len(L), np.nan)
            months = L.d.str[:7].values
            for m in sorted(set(months)):
                P = params[max(k for k in params if k <= m)]
                ix = np.flatnonzero(months == m)
                hp[ix] = F.final_of(L.iloc[ix], F.deser(P["c"]), F.deser(P["r"]), P["design"])[0]
            res["hp_" + tag] = hp
            res["mk_" + tag] = L.p_mkt.values.astype(float)
        o = (L.side == "O").values
        t = pd.DataFrame(dict(d=L.d.values, app=L.app.values, mult=L["mult"].values.astype(float), over=o.astype(float),
                              base=np.where(o, L.p_core.values, 1 - L.p_core.values), won=L.won.values.astype(float), **res))
        t = t[t.app.isin(FS_APPS) & np.isfinite(t.won) & np.isfinite(t["mult"]) & (t["mult"] > 0)]
        for (app, d), g in t.groupby(["app", "d"]):
            fs_put(d, app, g[FS_COLS].values)
        log(f"fsprep {b}: training rows {len(t)}")
    wk = monday(ENV.get("DRY_DATE") or "2026-12-23")
    for app in FS_APPS:
        for v in ("strict", "latest"):
            beta, n = fs_fit(app, wk, v, store=True)
            md(f"fs fit {app} week {wk} {v}: {n} training legs, coefficients {np.round(beta, 4).tolist()}")


def fs_train(app, week, store):
    """training matrix (FS_COLS) of dates before the week's Monday."""
    if conn.execute("SELECT to_regclass('nba_research.x2_fwd_fs_train') IS NULL").fetchone()[0]:
        raise InputMissing("FS training cache not built (run MODE=fsprep once)")
    have = {r[0].isoformat(): r[1] for r in conn.execute("SELECT game_date, data FROM nba_research.x2_fwd_fs_train WHERE app=%s AND game_date<%s",
                                                          (app, week)).fetchall()}
    if not have:
        raise InputMissing("FS training cache is empty (run MODE=fsprep once)")
    parts = {d: np.frombuffer(zlib.decompress(bytes(v)), np.float32).reshape(-1, len(FS_COLS)).astype(float) for d, v in have.items()}
    later = [r[0].isoformat() for r in conn.execute(
        "SELECT DISTINCT game_date FROM nba_research.x2_daily_final WHERE app=%s AND game_date>%s AND game_date<%s ORDER BY 1",
        (app, FS_HIST_END, week)).fetchall()]
    for d in later:
        if d in parts:
            continue
        t = qc(f"SELECT f.mult, (f.side::text='O')::int AS over, f.hp AS hp_s, f.hp_hist AS hp_l, f.p_core AS base, f.p_mkt_strict AS mk_s, "
               f"f.p_mkt AS mk_l, l.won FROM nba_research.x2_daily_final f JOIN nba_research.x2_legs l ON l.game_date=f.game_date AND l.app=f.app "
               f"AND l.name_key=f.name_key AND l.prop=f.prop AND l.line=f.line AND l.side=f.side::text "
               f"WHERE f.app='{app}' AND f.game_date='{d}' AND l.won IS NOT NULL AND f.mult>0")
        if not len(t):
            raise InputMissing(f"{d} is scored but not graded in x2_legs yet (needed for this week's FS fit)")
        parts[d] = t[FS_COLS].values.astype(float)
        if store:
            fs_put(d, app, parts[d])
    days_ = sorted(parts)
    M = np.vstack([parts[d] for d in days_])
    D = np.concatenate([[d] * len(parts[d]) for d in days_])
    return M, D


def fs_fit(app, week, variant, store):
    """coefficients used for every day of the week that starts on `week`; stored once, then reused."""
    if conn.execute("SELECT to_regclass('nba_research.x2_fwd_fs_fits') IS NOT NULL").fetchone()[0]:
        r = conn.execute("SELECT beta, n_train FROM nba_research.x2_fwd_fs_fits WHERE app=%s AND week=%s AND variant=%s", (app, week, variant)).fetchone()
        if r:
            return np.array(r[0], float), r[1]
    import research_x2_apps3 as A3
    M, D = fs_train(app, week, store)
    c = {k: M[:, i] for i, k in enumerate(FS_COLS)}
    tag = "s" if variant == "strict" else "l"
    K = pd.DataFrame(dict(q=np.clip(1 / c["mult"], .01, .98), side=np.where(c["over"] > .5, "O", "U"), hp=c["hp_" + tag], base=c["base"],
                          mk=c["mk_" + tag]))
    X, pri = A3.feats(K, "r1")
    y = c["won"]
    weeks = sorted({monday(d) for d in set(D)} | {week})
    beta, n = None, 0
    for w in weeks:
        tr = np.flatnonzero((D < w) & np.isfinite(y))
        if len(tr) < 2000 or w > week:
            continue
        beta = A3.F.newton(X[tr], y[tr], np.ones(len(tr)), pri, 30., beta)
        n = len(tr)
    if beta is None or n < 2000:
        raise InputMissing("fewer than 2000 graded training legs before the week")
    if store:
        conn.execute("INSERT INTO nba_research.x2_fwd_fs_fits (app, week, variant, beta, n_train) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                     (app, week, variant, [float(v) for v in beta], int(n)))
    return beta, n


def fs_prob(rows, beta):
    """rows: side, mult, hp, base, mk -> recalibrated P(leg wins)."""
    import research_x2_apps3 as A3
    K = pd.DataFrame(dict(q=np.clip(1 / rows.mult.values.astype(float), .01, .98), side=rows.side.values, hp=rows.hp.values.astype(float),
                          base=rows.base.values.astype(float), mk=rows.mk.values.astype(float)))
    X, _ = A3.feats(K, "r1")
    return 1 / (1 + np.exp(-(X @ beta)))


def day_frame(d, app, live, where=""):
    f = qc(f"SELECT game_date, app, player_id, name_key, prop, line, side::text AS side, ltype AS line_type, game_id, mult, p_mkt, p_mkt_strict, p_core, "
           f"p_adj, hp, hp_hist, snapshot_ts, base_src, pre_tip FROM nba_research.x2_daily_final WHERE game_date='{d}' AND app='{app}' "
           f"AND player_id IS NOT NULL{where}" + (" AND pre_tip" if live else ""))
    if not len(f):
        raise InputMissing(f"nba_research.x2_daily_final has no {'pre-tip ' if live else ''}{app} rows for the date")
    f["game_date"] = d
    f["line"] = f.line.astype(float).round(2)
    f["mult_src"], f["late_capture"] = None, False
    return f


def sel_fs(rid, d, days, live):
    r, par = NEW_RULES[rid], NEW_RULES[rid]["par"]
    app, strict = r["app"], par["price"] == "strict"
    f = day_frame(d, app, live)
    f = f[pd.to_numeric(f.mult, errors="coerce") > 0].copy()
    if app == "sleeper":
        m = f.mult.astype(float).round(4)
        f = f[(f["prop"] == "fantasy_points") & (f.side == "U") & (m > 1.74) & (m <= 2.1300001)].copy()
    if not len(f):
        raise InputMissing(f"no eligible {app} leg with a multiplier in x2_daily_final for the date")
    beta, _ = fs_fit(app, monday(d), par["price"], store=live and WRITE)
    f["p_mkt"] = f.p_mkt_strict if strict else f.p_mkt
    p = fs_prob(f.assign(hp=f.hp if strict else f.hp_hist, base=f.p_core, mk=f.p_mkt), beta)
    f["score"] = p * f.mult.astype(float) - 1
    f["break_even"] = 1 / f.mult.astype(float)
    f = f[f.score.notna()]
    x = f.sort_values(["score", "name_key", "prop", "line"], ascending=[False, True, True, True], kind="stable").drop_duplicates("name_key").head(r["n"]).copy()
    x["rank"] = np.arange(1, len(x) + 1)
    legs = full_legs(days, d)
    x = with_team(x, legs)
    EXTRA[(rid, d)], STASH[(rid, d)] = f, x
    return x, len(f), f"daily_final+recal_r1:{par['price']}:week{monday(d)}"


def sel_h1(rid, d, days, live):
    base = daily_rows(d, "prizepicks", live)
    base = base[base.p_adj.notna()].copy()
    base["score"] = base.p_adj
    top = head(base, 20, ["score", "name_key", "line"], [False, True, True])
    top = top[top["rank"] <= 20]
    if conn.execute("SELECT to_regclass('nba_research.x2_minrisk_scores') IS NULL").fetchone()[0]:
        raise InputMissing("nba_research.x2_minrisk_scores does not exist")
    first = conn.execute("SELECT min(game_datetime_utc) FROM nba_calendar.games WHERE game_date=%s", (d,)).fetchone()[0]
    q = "SELECT player_id, max(p_up4) FROM nba_research.x2_minrisk_scores WHERE game_date=%s AND p_up4 IS NOT NULL"
    args = [d]
    if live:
        q, args = q + " AND cut_at < %s", [d, first]
    pu = {int(a): float(b) for a, b in conn.execute(q + " GROUP BY 1", args).fetchall()}
    have = top[[int(p) in pu for p in top.player_id]].copy()
    if len(have) < 14:
        raise InputMissing(f"x2_minrisk_scores has p_up4 for {len(have)} of the {len(top)} legs (no daily job writes it: needs a minrisk day scorer)")
    have["p_up4"] = [pu[int(p)] for p in have.player_id]
    have = have.sort_values(["p_up4", "name_key"], ascending=[False, True], kind="stable")
    x = (have.head(7) if NEW_RULES[rid]["par"]["part"] == "hi" else have.iloc[7:]).sort_values("rank").copy()
    x["score"] = x.p_up4
    return x, len(top), "daily_final+minrisk_scores"


def sel_depth(rid, d, days, live):
    r = NEW_RULES[rid]
    f = day_frame(d, r["app"], live, f" AND side='{r['side']}' AND ltype='regular' AND p_adj IS NOT NULL")
    f["score"] = f.p_adj.astype(float)
    m = pd.to_numeric(f.mult, errors="coerce")
    m = m.where(m > 0, 1.0)
    f["break_even"] = 6.5 ** (-1 / 3) / m if r["app"] == "underdog" else BE6
    x = f.sort_values(["score", "name_key", "prop", "line"], ascending=[False, True, True, True], kind="stable").drop_duplicates("name_key").head(r["n"]).copy()
    x["rank"] = np.arange(1, len(x) + 1)
    return x, len(f), "daily_final:" + str(f.base_src.iloc[0])


SELECTORS.update(fs=sel_fs, h1=sel_h1, depth=sel_depth)


# ---------------------------------------------------------------------- FS slips and matched control
def fits_together(a, b):
    return a["game"] != b["game"] and not (a["team"] == b["team"] and a["team"] != "?")


def compose(legs, order):
    left, out = list(order), []
    while len(left) >= 2:
        i = left.pop(0)
        j = next((j for j in left if fits_together(legs[i], legs[j])), None)
        if j is not None:
            left.remove(j)
            out.append((i, j))
    return out


def snake(legs):
    left, out = list(range(len(legs))), []
    while len(left) >= 2:
        i = left.pop(0)
        j = next((j for j in reversed(left) if fits_together(legs[i], legs[j])), None)
        if j is not None:
            left.remove(j)
            out.append((i, j))
    return out


def all_pairs(legs):
    return [(i, j) for i in range(len(legs)) for j in range(i + 1, len(legs)) if fits_together(legs[i], legs[j])]


def pair_pay(app, a, b):
    """payout multiple of one 2-pick Max; a, b have mult, side, game, team and st in W/L/T/V/N."""
    res = [{"W": "hit", "L": "miss"}.get(x["st"], "void") for x in (a, b)]
    if app == "fliff" and res.count("void") == 1:
        s = a if res[0] != "void" else b
        return math.floor(s["mult"] * 100 + 1e-6) / 100 if s["st"] == "W" else 0.0
    legs = [{"line_type": "standard", "mult": x["mult"], "side": "more" if x["side"] == "O" else "less", "game_id": x["game"], "player": x["name"]}
            for x in (a, b)]
    return float(PR.slip_payout(app, "max", legs, res))


def rand_groupings(rid, d, legs, n=200):
    seed = int(hashlib.md5(f"{rid}|{d}".encode()).hexdigest()[:8], 16)
    return [compose(legs, [int(v) for v in np.random.default_rng([seed, s]).permutation(len(legs))]) for s in range(n)]


def control_rows(rid, d, x, pool, k=50):
    """for every pick: up to k random same-day legs of the rule's pool at a matched multiplier (other players), seeded."""
    other = pool[~pool.name_key.isin(set(x.name_key))].sort_values(["name_key", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    out = []
    if not len(other):
        return out
    om = other.mult.astype(float).values
    for y in x.itertuples(index=False):
        diff = np.abs(om - float(y.mult))
        near = np.flatnonzero(diff <= .05 + 1e-6)
        if len(near) < 10:
            near = np.argsort(diff, kind="stable")[:k]
        rng = np.random.default_rng(int(hashlib.md5(f"{rid}|{d}|{int(y.rank)}".encode()).hexdigest()[:8], 16))
        for n_, i in enumerate(rng.choice(near, size=min(k, len(near)), replace=False)):
            z = other.iloc[int(i)]
            out.append((rid, d, int(y.rank), n_, int(z.player_id), z.name_key, z["prop"], float(z.line), z.side, float(z.mult)))
    return out


def slip_rows(x):
    """legs of one selection, in rank order, in the form compose() / pair_pay() read."""
    return [dict(rank=int(y.rank), mult=float(y.mult), side=y.side, game=str(y.game_id), team=y.team, name=y.name_key) for y in x.itertuples(index=False)]


def store_fs(rid, d, x):
    """called inside the pick transaction (own savepoint): the frozen snake slips and the matched control legs."""
    legs = slip_rows(x)
    stake = NEW_RULES[rid]["par"]["stake"]
    for k, (i, j) in enumerate(snake(legs), 1):
        conn.execute("INSERT INTO nba_research.x2_fwd_slips (rule_id, game_date, slip_no, rank_a, rank_b, game_a, game_b, team_a, team_b, stake) "
                     "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                     (rid, d, k, legs[i]["rank"], legs[j]["rank"], legs[i]["game"], legs[j]["game"], legs[i]["team"], legs[j]["team"], stake))
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO nba_research.x2_fwd_control (rule_id, game_date, rank, k, player_id, name_key, prop, line, side, mult) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", control_rows(rid, d, x, EXTRA[(rid, d)]))


def fs_grade(days):
    """grades control legs and slips of FS rules; recomputed each run so late official settlement flows through."""
    pend = conn.execute("SELECT DISTINCT game_date, player_id, prop, line, side FROM nba_research.x2_fwd_control WHERE result IS NULL").fetchall()
    done = {r[0] for r in conn.execute("SELECT DISTINCT game_date FROM nba_research.x2_fwd_picks WHERE result IS NOT NULL").fetchall()}
    for d, pid, prop, line, side in pend:
        if d not in done:
            continue
        rec = days.L.rec.get((pid, d))
        act, res = None, "void"
        if rec is not None and rec["played"]:
            try:
                act = stat_value(prop, rec)
            except (KeyError, TypeError):
                continue
            if abs(act - float(line)) > 1e-6:
                res = "hit" if (act > float(line)) == (side == "O") else "miss"
        conn.execute("UPDATE nba_research.x2_fwd_control SET result=%s, stat_actual=%s WHERE game_date=%s AND player_id=%s AND prop=%s AND line=%s "
                     "AND side=%s AND result IS NULL", (res, act, d, pid, prop, line, side))
    slips = conn.execute("SELECT rule_id, game_date, slip_no, rank_a, rank_b, game_a, game_b, team_a, team_b, stake FROM nba_research.x2_fwd_slips").fetchall()
    picks = qc("SELECT rule_id, game_date, rank, name_key, mult, side, result, official_status FROM nba_research.x2_fwd_picks WHERE rule_id IN "
               "(SELECT DISTINCT rule_id FROM nba_research.x2_fwd_slips)")
    if not slips:
        return
    picks["game_date"] = picks.game_date.astype(str).str[:10]
    by = {k: g.sort_values("rank") for k, g in picks.groupby(["rule_id", "game_date"])}
    groups = defaultdict(list)
    for s in slips:
        groups[(s[0], s[1].isoformat())].append(s)
    for (rid, d), ss in groups.items():
        g = by.get((rid, d))
        if g is None or g.result.isna().any():
            continue
        app = NEW_RULES[rid]["app"]
        # game and team of every pick: the stored slips carry them; an unpaired pick is looked up in the day's scored legs
        info = {}
        for s in ss:
            info[s[3]], info[s[4]] = (s[5], s[7]), (s[6], s[8])
        miss = [y for y in g.itertuples(index=False) if y.rank not in info]
        if miss:
            gm = dict(conn.execute("SELECT DISTINCT name_key, game_id FROM nba_research.x2_daily_final WHERE game_date=%s AND app=%s", (d, app)).fetchall())
            for y in miss:
                info[y.rank] = (str(gm.get(y.name_key, y.name_key)), "?")
        legs = [dict(rank=int(y.rank), mult=float(y.mult), side=y.side, name=y.name_key, game=info[y.rank][0], team=info[y.rank][1],
                     st=y.official_status if isinstance(y.official_status, str) else {"hit": "W", "miss": "L"}.get(y.result, "V"))
                for y in g.itertuples(index=False)]
        at = {l["rank"]: l for l in legs}
        stake = float(ss[0][9])
        for s in ss:
            m = pair_pay(app, at[s[3]], at[s[4]])
            conn.execute("UPDATE nba_research.x2_fwd_slips SET payout_mult=%s, profit=%s, graded_at=now() WHERE rule_id=%s AND game_date=%s AND slip_no=%s",
                         (m, stake * (m - 1), rid, d, s[2]))
        for method, grp in (("snake", [[(at[s[3]], at[s[4]]) for s in ss]]),
                            ("random200", [[(legs[i], legs[j]) for i, j in c] for c in rand_groupings(rid, d, legs)]),
                            ("allpairs", [[(legs[i], legs[j]) for i, j in all_pairs(legs)]])):
            n = float(np.mean([len(c) for c in grp]))
            prof = float(np.mean([sum(pair_pay(app, a, b) - 1 for a, b in c) for c in grp])) * stake
            conn.execute("INSERT INTO nba_research.x2_fwd_slip_days (rule_id, game_date, method, slips, staked, profit) VALUES (%s,%s,%s,%s,%s,%s) "
                         "ON CONFLICT (rule_id, game_date, method) DO UPDATE SET slips=excluded.slips, staked=excluded.staked, profit=excluded.profit, "
                         "updated_at=now()", (rid, d, method, n, n * stake, prof))


def fs_report():
    """pass bar of the FS rules on forward picks, and slip results."""
    fs = [rid for rid, r in NEW_RULES.items() if r["kind"] == "fs"]
    inl = ",".join(f"'{v}'" for v in fs)
    p = qc(f"SELECT rule_id, game_date, rank, mult, result, official_status FROM nba_research.x2_fwd_picks WHERE rule_id IN ({inl}) "
           f"AND evidence='forward' AND result IS NOT NULL")
    c = qc(f"SELECT c.rule_id, c.game_date, c.rank, c.mult, c.result, s.status::text AS official_status FROM nba_research.x2_fwd_control c "
           f"LEFT JOIN nba_research.x2_settle_legs s ON s.game_date=c.game_date AND s.app = CASE WHEN c.rule_id IN ('R44','R45') THEN 'sleeper' ELSE 'fliff' END "
           f"AND s.name_key=c.name_key AND s.prop=c.prop AND s.line=c.line AND s.side::text=c.side WHERE c.rule_id IN ({inl}) AND c.result IS NOT NULL")
    md("")
    md("## FS rules: pass bar (forward picks only; official settlement where loaded)")
    md("| rule | game days | graded legs | flat ROI % | lower 95% | p vs matched random | pass |")
    md("|---|---|---|---|---|---|---|")

    def ret(t):
        st_ = t.official_status.where(t.official_status.notna(), t.result.map({"hit": "W", "miss": "L"}))
        return t.assign(ret=np.where(st_ == "W", t["mult"].astype(float) - 1, -1.0))[st_.isin(["W", "L"])]
    for rid in fs:
        g = ret(p[p.rule_id == rid]) if len(p) else p
        if not len(g):
            md(f"| {rid} | 0 | 0 | - | - | - | no |")
            continue
        rng = np.random.default_rng(7)
        a = g.groupby("game_date").ret.agg(["sum", "size"])
        bi = rng.integers(0, len(a), (4000, len(a)))
        lo = float(np.quantile(a["sum"].values[bi].sum(1) / a["size"].values[bi].sum(1), .025))
        cg = ret(c[c.rule_id == rid]) if len(c) else c
        pools = {k: v.ret.values for k, v in cg.groupby(["game_date", "rank"])} if len(cg) else {}
        pairs = [(r_.ret, pools[(r_.game_date, r_.rank)]) for r_ in g.itertuples(index=False) if (r_.game_date, r_.rank) in pools]
        pv = None
        if pairs:
            sim = np.zeros(4000)
            for _, v in pairs:
                sim += v[rng.integers(0, len(v), 4000)]
            obs = float(np.mean([v for v, _ in pairs]))
            pv = (1 + int((sim / len(pairs) >= obs).sum())) / 4001
        ok = len(a) >= 60 and len(g) >= 500 and lo > 0 and pv is not None and pv < .01
        md(f"| {rid} | {len(a)} | {len(g)} | {100 * g.ret.mean():.1f} | {100 * lo:.1f} | {'-' if pv is None else f'{pv:.4f}'} | {'YES' if ok else 'no'} |")
    md("")
    md("| rule | method | days | slips | staked $ | profit $ | ROI % |")
    md("|---|---|---|---|---|---|---|")
    for x in conn.execute("SELECT rule_id, method, count(*), sum(slips), sum(staked), sum(profit) FROM nba_research.x2_fwd_slip_days GROUP BY 1,2 ORDER BY 1,2"):
        md(f"| {x[0]} | {x[1]} | {x[2]} | {x[3]:.0f} | {x[4]:.0f} | {x[5]:.2f} | {100 * x[5] / x[4] if x[4] else 0:.1f} |")


# ---------------------------------------------------------------------- wrappers around the R1-R39 entry points
_register0, _run_new0, _dry0, _forward_new0 = register, run_new, dry, forward_new


def register():
    """R40+ rows go in first, frozen at the database clock of their first registration; then the unchanged registration (no-op for them)."""
    for s in DDL + NEW_DDL:
        conn.execute(s)
    for rid, r in NEW_RULES.items():
        if "computable" not in r:
            continue
        conn.execute("INSERT INTO nba_research.x2_fwd_rules (rule_id, code, def_hash, frozen_at, definition, source, rationale, computable) "
                     "VALUES (%s,%s,%s,now(),%s,%s,%s,%s) ON CONFLICT (rule_id) DO NOTHING",
                     (rid, r["code"], def_hash(rid), json.dumps({k: r[k] for k in ("code", "kind", "app", "side", "n", "text", "par", "needs")}),
                      r["source"], r["why"], r["computable"]))
    return _register0()


def run_new(days, board, bad):
    STASH.clear()
    _run_new0(days, board, bad)
    if not WRITE:
        return
    for rid, r in NEW_RULES.items():
        if r["par"].get("price"):
            conn.execute("UPDATE nba_research.x2_fwd_picks SET price_variant=%s WHERE rule_id=%s AND price_variant IS NULL", (r["par"]["price"], rid))
    for (rid, d), x in STASH.items():
        try:                              # only if this run stored the picks (not missed_pre_tip)
            if conn.execute("SELECT 1 FROM nba_research.x2_fwd_picks WHERE rule_id=%s AND game_date=%s LIMIT 1", (rid, d)).fetchone():
                with conn.transaction():
                    store_fs(rid, d, x)
        except Exception as e:
            log(f"{d} {rid} ERROR slips / control not stored: {type(e).__name__}: {e}"[:300])


def dry(days, d):
    STASH.clear()
    _dry0(days, d)
    for rid, r in NEW_RULES.items():
        if r["par"].get("price"):
            conn.execute("UPDATE nba_research.x2_fwd_dryrun SET price_variant=%s WHERE rule_id=%s AND game_date=%s", (r["par"]["price"], rid, d))
    md("")
    md("| FS rule | snake slips | pairs (ranks) | snake profit $ (box) | random-200 mean slips | all cross-game pairs | control legs |")
    md("|---|---|---|---|---|---|---|")
    for (rid, dd), x in STASH.items():
        r = NEW_RULES[rid]
        try:
            legs = slip_rows(x)
            for leg, y in zip(legs, x.itertuples(index=False)):
                q_ = conn.execute("SELECT result FROM nba_research.x2_fwd_dryrun WHERE rule_id=%s AND game_date=%s AND rank=%s",
                                  (rid, dd, int(y.rank))).fetchone()[0]
                leg["st"] = {"hit": "W", "miss": "L"}.get(q_, "V")
            sn = snake(legs)
            rnd = rand_groupings(rid, dd, legs)
            pairs = " ".join("%d+%d" % (legs[i]["rank"], legs[j]["rank"]) for i, j in sn)
            profit = sum(pair_pay(r["app"], legs[i], legs[j]) - 1 for i, j in sn) * r["par"]["stake"]
            md("| %s | %d | %s | %.2f | %.2f | %d | %d |" % (rid, len(sn), pairs, profit, np.mean([len(c_) for c_ in rnd]), len(all_pairs(legs)),
                                                             len(control_rows(rid, dd, x, EXTRA[(rid, dd)]))))
        except Exception as e:
            md(f"| {rid} | ERROR {type(e).__name__}: {e} |"[:300])


def forward_new(days):
    _forward_new0(days)
    if WRITE:
        try:
            fs_grade(days)
            fs_report()
        except Exception as e:
            log(f"FS grading / report failed: {type(e).__name__}: {e}"[:400])


# ====================================================================== R52-R56 selection and grading (added 2026-12-24; R1-R51 are unchanged)
# The definitions are those registered in nba_research.x2_fwd_rules (frozen 2026-12-24 23:52:10 UTC), copied word for word: def_hash of each
# equals the stored hash, so a changed definition is reported and not selected. Additive: nothing above is edited.
# New table x2_fwd_ud_slips (R54 slips). New columns (picks and dry run): pred_flag, and the log-only field X2UNPR-G (book_main_line, book_gap,
# unpr_g), filled for picks from NEW_FIRST_DATE only, so no earlier stored pick is touched.
_UNPR_TAIL = ("; window board capture; regular lines, playable, not alt, player id resolved; score = availability-adjusted baseline probability of "
              "the side (p_adj); ties name_key, prop, line; one leg per player a day; no outcome used to select; did-not-play or push = void, not "
              "replaced; sportsbook rows count only if stamped at or before the leg's board snapshot. Judge by the difference from the same-day "
              "control (R48 PrizePicks, R49 Underdog), not by ROI alone; the study gives no numeric pass bar. Log field X2UNPR-G (not a rule): app "
              "line minus sportsbook main consensus line at board time, flag if 1 or more for LESS")
_UD_TAIL = " Judge on per-leg ROI with day-clustered intervals (the study: about 600 slate days to detect +3%); no other pass bar"
_add("R52", NR("X2UNPR-P1", "unpr", "prizepicks", 10, "X2_UNPR_R1 section 10", "see x2_fwd_rules",
               "PrizePicks Under; only prop types with no row at any of the 11 sportsbooks for any player that day at or before the board; top 10"
               + _UNPR_TAIL))
_add("R53", NR("X2UNPR-B5", "unpr", "betr", 5, "X2_UNPR_R1 section 10", "see x2_fwd_rules",
               "Betr Under; only legs with no de-vigged two-way sportsbook price at the exact line at or before the board; top 5" + _UNPR_TAIL))
_add("R54", NR("UDV-UD10-STD2", "slips", "underdog", 10, "X2_UDV_R1 proposed rules", "see x2_fwd_rules",
               "Legs = R49's pick list (Underdog LESS, main lines showing 1.0x at entry; no alternates, ladders, boosted or discounted lines, no "
               "Prediction picks; record the multiplier; rank availability-adjusted baseline; one leg per player; top 10; one entry time a day after "
               "the injury report; a leg no longer at 1.0x at entry is dropped and the next rank taken). Slip layer: 2-pick Standard, $2, two teams, "
               "one leg per game, each leg once, random pairing with a logged seed (md5(rule|date)). Shadow, no stake: the same legs each used twice; "
               "4-pick Flex at the tier shown that day." + _UD_TAIL, size=2, stake=2))
_add("R55", NR("UDV-UD10-PLAIN", "shadow", "underdog", 10, "X2_UDV_R1 proposed rules", "see x2_fwd_rules",
               "Shadow, no stake. As R49's eligibility and the 1.0x entry rules, ranked by the plain baseline probability of the side (p_core, no "
               "availability step); one leg per player; top 10." + _UD_TAIL))
_add("R56", NR("UDV-UD10-V22", "shadow", "underdog", 10, "X2_UDV_R1 proposed rules", "see x2_fwd_rules",
               "Shadow, no stake. As R49's eligibility and the 1.0x entry rules, ranked by the nba_research.x2_baseline_v2 day layer (v2.2) "
               "probability of the side; one leg per player; top 10." + _UD_TAIL))

NEW_DDL += [
    "ALTER TABLE nba_research.x2_fwd_picks ADD COLUMN IF NOT EXISTS pred_flag text, ADD COLUMN IF NOT EXISTS book_main_line real, "
    "ADD COLUMN IF NOT EXISTS book_gap real, ADD COLUMN IF NOT EXISTS unpr_g boolean",
    "ALTER TABLE nba_research.x2_fwd_dryrun ADD COLUMN IF NOT EXISTS pred_flag text, ADD COLUMN IF NOT EXISTS snapshot_ts timestamptz, "
    "ADD COLUMN IF NOT EXISTS book_main_line real, ADD COLUMN IF NOT EXISTS book_gap real, ADD COLUMN IF NOT EXISTS unpr_g boolean",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_fwd_ud_slips (rule_id text, game_date date, variant text, slip_no int, ranks int[], games text[],
       teams text[], stake real, shadow boolean, seed text, top_mult real, miss1_mult real, tier_src text, payout_mult real, profit real,
       created_at timestamptz NOT NULL default now(), graded_at timestamptz, PRIMARY KEY (rule_id, game_date, variant, slip_no))""",
]

_BOOKS = {}           # date -> sportsbook rows of the window snapshot
UDSTASH = {}          # (rule, date) -> Underdog selection made in this run


def book_rows(days, d):
    """the 11 sportsbooks, window snapshot, with the capture stamp used by the legs builder."""
    if d not in _BOOKS:
        dd = date.fromisoformat(d)
        b = LB.pull_board(conn, dd, dd, LB.BOOKS)
        if len(b):
            b = b.copy()
            fetched, snap = LB.ts(b.fetched_at), LB.ts(b.snapshot_ts)
            b["cap"] = fetched.where(b.event_id.astype(str).str.startswith("live-"), snap)
            b["name_key"] = [LB.NN.norm_name(p) for p in b.player]
            season = LB.season_of(dd)
            pid = {k: days.L.resolve(k, season) for k in set(b.name_key) if k}
            b["who"] = [k if pid.get(k) is None or " + " in str(p) else str(int(pid[k])) for k, p in zip(b.name_key, b.player)]
            base = b.market_key.map(LB.base_market)
            b["prop"] = base.map(LB.prop_of)
            b["s"] = b.side.map(LB.side_of)
            b["line"] = b.line.astype(float).round(2)
            b["alt"] = b.market_key.str.endswith("_alternate")
            b = b[b.cap.notna()]
        _BOOKS[d] = b
    return _BOOKS[d]


def sel_unpr(rid, d, days, live):
    r = NEW_RULES[rid]
    f = day_frame(d, r["app"], live, " AND side='U' AND ltype='regular' AND p_adj IS NOT NULL")
    f["snap_"] = pd.to_datetime(f.snapshot_ts, utc=True, format="ISO8601")
    f = f[f.snap_.notna()]
    b = book_rows(days, d)
    if not len(b) or not len(f):
        raise InputMissing("no sportsbook rows or no stamped app leg for the date")
    f = f[f.snap_ >= b.cap.min()]          # with no book row yet at the leg's board, "unpriced" cannot be told from "books not captured"
    if not len(f):
        raise InputMissing("no sportsbook row is stamped at or before any leg's board snapshot")
    if rid == "R52":
        first = b.groupby("prop").cap.min().to_dict()
        keep = [not (p in first and first[p] <= t) for p, t in zip(f["prop"], f.snap_)]
    else:
        price = pd.to_numeric(b.price, errors="coerce")
        q_ = b[price.notna() & (price != 0) & (price > -100000)]
        side = q_.groupby(["who", "prop", "line", "book", "s"]).cap.min().unstack("s")
        two = {}
        if "O" in side and "U" in side:
            side = side.dropna(subset=["O", "U"])
            if len(side):
                two = side[["O", "U"]].max(axis=1).groupby(level=["who", "prop", "line"]).min().to_dict()
        keys = [(str(int(p)), pr, round(float(l), 2)) for p, pr, l in zip(f.player_id, f["prop"], f.line)]
        keep = [not (k in two and two[k] <= t) for k, t in zip(keys, f.snap_)]
    f = f[np.array(keep, dtype=bool)].copy()
    f["score"], f["break_even"] = f.p_adj.astype(float), BE6
    x = f.sort_values(["score", "name_key", "prop", "line"], ascending=[False, True, True, True], kind="stable").drop_duplicates("name_key").head(r["n"]).copy()
    x["rank"] = np.arange(1, len(x) + 1)
    return x, len(f), "daily_final:" + (str(f.base_src.iloc[0]) if len(f) else "-") + "+strict_books"


def ud_pred(d, first_tip):
    """(name_key, prop, line) -> Underdog prediction_market flag of the window capture; None = no flag row for the date (unavailable)."""
    q_ = ("SELECT player, market_key, line::float8, bool_or(prediction_market) FROM nba_market.ud_line_flags WHERE game_date=%s "
          "AND snapshot_label='window' AND NOT coalesce(is_alt, false) AND NOT coalesce(hide, false)")
    args = [d]
    if first_tip is not None:
        q_, args = q_ + " AND fetched_at < %s", [d, first_tip]
    rows = conn.execute(q_ + " GROUP BY 1,2,3", args).fetchall()
    if not rows:
        return None
    out = {}
    for player, mk, line, pm in rows:
        k = (LB.NN.norm_name(player), LB.prop_of(LB.base_market(mk)), round(float(line), 2))
        out[k] = bool(out.get(k)) or bool(pm)
    return out


def first_tip_of(d):
    return conn.execute("SELECT min(game_datetime_utc) FROM nba_calendar.games WHERE game_date=%s", (d,)).fetchone()[0]


def ud_pool(d, live):
    """R49's eligibility plus the entry rules: multiplier exactly 1.0x and no flagged Prediction pick."""
    f = day_frame(d, "underdog", live, " AND side='U' AND ltype='regular'")
    m = pd.to_numeric(f.mult, errors="coerce")
    f = f[(m - 1).abs() < 1e-3].copy()          # a missing multiplier is not "showing 1.0x"
    pm = ud_pred(d, first_tip_of(d) if live else None)
    if pm is None:
        f["pred_flag"] = "unavailable"
    else:
        flags = [pm.get((n, p, round(float(l), 2))) for n, p, l in zip(f.name_key, f["prop"], f.line)]
        f["pred_flag"] = ["no_flag_row" if v is None else ("true" if v else "false") for v in flags]
        f = f[f.pred_flag != "true"].copy()
    if not len(f):
        raise InputMissing("no Underdog Under leg showing 1.0x for the date")
    f["break_even"] = 6.5 ** (-1 / 3) / f.mult.astype(float)
    return f


def ud_top(f, n):
    f = f[f.score.notna()]
    x = f.sort_values(["score", "name_key", "prop", "line"], ascending=[False, True, True, True], kind="stable").drop_duplicates("name_key").head(n).copy()
    x["rank"] = np.arange(1, len(x) + 1)
    return x


def sel_udslips(rid, d, days, live):
    """R54: R49's pick list (the stored one when it exists); a leg that fails the entry rules is dropped and the next rank taken."""
    n = NEW_RULES[rid]["n"]
    f = ud_pool(d, live)
    f["score"] = f.p_adj.astype(float)
    ranked = ud_top(f, len(f))
    stored = []
    if live:
        stored = conn.execute("SELECT name_key, prop, line::float8 FROM nba_research.x2_fwd_picks WHERE rule_id='R49' AND game_date=%s ORDER BY rank",
                              (d,)).fetchall()
    at = {(a, b, round(float(c), 2)): i for i, a, b, c in zip(ranked.index, ranked.name_key, ranked["prop"], ranked.line)}
    idx = [at[(a, b, round(float(c), 2))] for a, b, c in stored if (a, b, round(float(c), 2)) in at]
    have = set(ranked.loc[idx].name_key)
    idx += [i for i, nk in zip(ranked.index, ranked.name_key) if nk not in have][:max(n - len(idx), 0)]
    x = ranked.loc[idx].head(n).copy()
    x["rank"] = np.arange(1, len(x) + 1)
    x = with_team(x, full_legs(days, d))
    UDSTASH[(rid, d)] = x
    return x, len(f), "daily_final:" + str(f.base_src.iloc[0]) + (":R49_list" if stored else "")


def v22_prob(f, d):
    """P(under | no push) from nba_research.x2_baseline_v2 with the layer D maps of the month, as X2_UDV_R1 computed it."""
    if not conn.execute("SELECT 1 FROM nba_research.x2_baseline_v2_maps WHERE layer='D' AND month=date_trunc('month', %s::date)::date LIMIT 1", (d,)).fetchone():
        raise InputMissing("x2_baseline_v2_maps has no layer D maps for the month")
    ver = [r[0] for r in conn.execute("SELECT DISTINCT formula_version FROM nba_research.x2_baseline_v2 WHERE game_date=%s", (d,)).fetchall()]
    if ver != ["v2.2"]:
        raise InputMissing(f"x2_baseline_v2 has no v2.2 rows for the date (found {ver})")
    rows = conn.execute(
        "SELECT u.i, nba_research.x2_bv2_px(p.dist, b.mean[p.prop_id+1]::float8, b.phi[p.prop_id+1]::float8, u.line, "
        "c.g[1 + 51 * k.bin : 51 * (k.bin + 1)]) "
        "FROM unnest(%s::int[], %s::int[], %s::text[], %s::float8[]) u(i, pid, prop, line) "
        "JOIN LATERAL (SELECT * FROM nba_research.x2_baseline_v2 v WHERE v.game_date=%s AND v.player_id=u.pid LIMIT 1) b ON true "
        "JOIN nba_research.x2_baseline_v2_props p ON p.prop = coalesce((SELECT a.prop FROM nba_research.x2_baseline_v2_alias a WHERE a.app_prop=u.prop), u.prop) "
        "LEFT JOIN nba_research.x2_baseline_v2_maps c ON c.formula_version=b.formula_version AND c.layer='D' AND c.prop_id=p.prop_id "
        "AND c.month=date_trunc('month', %s::date)::date "
        "CROSS JOIN LATERAL (SELECT count(*)::int AS bin FROM unnest(c.cuts) z WHERE b.mean[p.prop_id+1] > z) k "
        "WHERE p.dist IN ('nb','gamma') AND b.mean[p.prop_id+1] IS NOT NULL",
        (list(range(len(f))), [int(v) for v in f.player_id], list(f["prop"]), [float(v) for v in f.line], d, d)).fetchall()
    out = np.full(len(f), np.nan)
    for i, px in rows:
        if px is not None and px[0] is not None and px[1] is not None:
            out[i] = min(max(px[1] / max(px[0] + px[1], 1e-6), .001), .999)
    return out


def sel_udshadow(rid, d, days, live):
    f = ud_pool(d, live)
    if rid == "R55":
        f["score"] = pd.to_numeric(f.p_core, errors="coerce")
        src = "daily_final:" + str(f.base_src.iloc[0]) + ":p_core"
    else:
        f["score"] = v22_prob(f, d)
        src = "x2_baseline_v2:v2.2:maps_D"
    x = ud_top(f, NEW_RULES[rid]["n"])
    if not len(x):
        raise InputMissing("no eligible leg has a ranking probability")
    UDSTASH[(rid, d)] = x
    return x, int(f.score.notna().sum()), src


SELECTORS.update(unpr=sel_unpr, slips=sel_udslips, shadow=sel_udshadow)


# ---------------------------------------------------------------------- R54 slips
def ud_tier(d, first_tip):
    """Underdog 1.0x pay table of the day: a stored app quote of the slate (different games) if there is one, else the app read of 2026-12-23."""
    got = {}
    for n in (2, 4):
        q_ = ("SELECT standard_mult::float8, flex_mult::float8, flex_fallbacks->>'1', quoted_at FROM nba_market.ud_payout_quotes WHERE slate_date=%s "
              "AND n=%s AND abs(prod_modifier - 1) < 0.001 AND NOT same_game")
        args = [d, n]
        if first_tip is not None:
            q_, args = q_ + " AND quoted_at < %s", [d, n, first_tip]
        got[n] = conn.execute(q_ + " ORDER BY quoted_at DESC LIMIT 1", args).fetchone()
    std2 = got[2][0] if got[2] and got[2][0] else None
    top4, miss1 = (got[4][1], got[4][2]) if got[4] else (None, None)
    src2 = "quote" if std2 else "app_read_2026-12-23"
    src4 = "quote" if top4 and miss1 else "app_read_2026-12-23"
    if src4 != "quote":
        top4, miss1 = 7.2, 1.4
    return std2 or 3.5, float(top4), float(miss1), src2, src4


def ud_groups(legs, order, size, used):
    left, out = list(order), []
    while len(left) >= size:
        grp = [left.pop(0)]
        for j in left:
            if len(grp) < size and all(fits_together(legs[j], legs[i]) and frozenset((i, j)) not in used for i in grp):
                grp.append(j)
        if len(grp) == size:
            out.append(grp)
            left = [j for j in left if j not in grp]
    return out


def ud_slip_plan(rid, d, x):
    """[(variant, slip_no, leg positions)]: main 2-pick (each leg once), shadow each-leg-twice, shadow 4-pick Flex. Seeded md5(rule|date)."""
    legs = slip_rows(x)
    seed = hashlib.md5(f"{rid}|{d}".encode()).hexdigest()
    perm = lambda k: [int(v) for v in np.random.default_rng([int(seed[:8], 16), k]).permutation(len(legs))]
    once = ud_groups(legs, perm(0), 2, set())
    again = ud_groups(legs, perm(1), 2, {frozenset(g) for g in once})
    plan = [("std2", k, g) for k, g in enumerate(once, 1)]
    plan += [("std2_twice", k, g) for k, g in enumerate(once + again, 1)]
    plan += [("flex4", k, g) for k, g in enumerate(ud_groups(legs, perm(2), 4, set()), 1)]
    return legs, seed, plan


def store_udslips(rid, d, x):
    legs, seed, plan = ud_slip_plan(rid, d, x)
    std2, top4, miss1, src2, src4 = ud_tier(d, first_tip_of(d))
    stake = float(NEW_RULES[rid]["par"]["stake"])
    for variant, k, g in plan:
        flex = variant == "flex4"
        conn.execute("INSERT INTO nba_research.x2_fwd_ud_slips (rule_id, game_date, variant, slip_no, ranks, games, teams, stake, shadow, seed, "
                     "top_mult, miss1_mult, tier_src) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                     (rid, d, variant, k, [legs[i]["rank"] for i in g], [legs[i]["game"] for i in g], [str(legs[i]["team"]) for i in g], stake,
                      variant != "std2", seed, top4 if flex else std2, miss1 if flex else None, src4 if flex else src2))


def ud_pay(variant, legs, top, miss1):
    """payout multiple of one slip; legs have side, game, team, name and st in W/L/T/V/N."""
    res = [{"W": "hit", "L": "miss"}.get(x["st"], "void") for x in legs]
    flex = variant == "flex4"
    if "void" not in res:
        miss = res.count("miss")
        return top if not miss else (miss1 if flex and miss == 1 else 0.0)
    pl = [{"line_type": "standard", "mult": 1.0, "side": "less", "game_id": x["game"], "team": x["team"], "player": x["name"]} for x in legs]
    return float(PR.slip_payout("underdog", "flex" if flex else "standard", pl, res, opts={"ud4_one_miss": miss1} if flex else None))


def ud_grade():
    """recomputed each run so late official settlement flows through."""
    slips = conn.execute("SELECT rule_id, game_date, variant, slip_no, ranks, games, teams, stake, top_mult, miss1_mult FROM nba_research.x2_fwd_ud_slips").fetchall()
    for rid, d, variant, k, ranks, games, teams, stake, top, miss1 in slips:
        got = {a: (b, c, e) for a, b, c, e in conn.execute(
            "SELECT rank, name_key, result, official_status FROM nba_research.x2_fwd_picks WHERE rule_id=%s AND game_date=%s AND rank = ANY(%s) "
            "AND result IS NOT NULL", (rid, d, ranks)).fetchall()}
        if len(got) < len(ranks):
            continue
        legs = [dict(name=got[r][0], game=g, team=t, side="U", st=got[r][2] or {"hit": "W", "miss": "L"}.get(got[r][1], "V"))
                for r, g, t in zip(ranks, games, teams)]
        m = ud_pay(variant, legs, float(top), None if miss1 is None else float(miss1))
        conn.execute("UPDATE nba_research.x2_fwd_ud_slips SET payout_mult=%s, profit=%s, graded_at=now() WHERE rule_id=%s AND game_date=%s "
                     "AND variant=%s AND slip_no=%s", (m, float(stake) * (m - 1), rid, d, variant, k))


# ---------------------------------------------------------------------- X2UNPR-G, log only
def book_gap(days, table, where, args):
    """app line minus the median over books of each book's main line (its latest non-alternate rows at or before the pick's board snapshot)."""
    rows = conn.execute(f"SELECT rule_id, game_date, rank, player_id, prop, line::float8, side, snapshot_ts FROM nba_research.{table} "
                        f"WHERE book_main_line IS NULL AND rank IS NOT NULL AND snapshot_ts IS NOT NULL AND {where}", args).fetchall()
    for rid, gd, rank, pid, prop, line, side, snap in rows:
        b = book_rows(days, gd.isoformat())
        if not len(b):
            continue
        h = b[(b.who == str(pid)) & (b["prop"] == prop) & ~b.alt & (b.cap <= pd.Timestamp(snap))]
        if not len(h):
            continue
        h = h[h.cap == h.groupby("book").cap.transform("max")]
        main = float(h.groupby("book").line.median().median())
        gap = round(float(line) - main, 2)
        conn.execute(f"UPDATE nba_research.{table} SET book_main_line=%s, book_gap=%s, unpr_g=%s WHERE rule_id=%s AND game_date=%s AND rank=%s",
                     (main, gap, gap >= 1 - 1e-6 if side == "U" else None, rid, gd, rank))


# ---------------------------------------------------------------------- wrappers
_run_new1, _dry1, _forward_new1 = run_new, dry, forward_new


def run_new(days, board, bad):
    UDSTASH.clear()
    _run_new1(days, board, bad)
    if not WRITE:
        return
    for (rid, d), x in UDSTASH.items():
        try:                              # only if this run stored the picks
            if not conn.execute("SELECT 1 FROM nba_research.x2_fwd_picks WHERE rule_id=%s AND game_date=%s LIMIT 1", (rid, d)).fetchone():
                continue
            with conn.transaction():
                for y in x.itertuples(index=False):
                    conn.execute("UPDATE nba_research.x2_fwd_picks SET pred_flag=%s WHERE rule_id=%s AND game_date=%s AND rank=%s",
                                 (y.pred_flag, rid, d, int(y.rank)))
                if NEW_RULES[rid]["kind"] == "slips":
                    store_udslips(rid, d, x)
        except Exception as e:
            log(f"{d} {rid} ERROR slips / flags not stored: {type(e).__name__}: {e}"[:300])


def dry(days, d):
    UDSTASH.clear()
    _dry1(days, d)
    try:
        for (rid, dd), x in UDSTASH.items():
            for y in x.itertuples(index=False):
                conn.execute("UPDATE nba_research.x2_fwd_dryrun SET pred_flag=%s WHERE rule_id=%s AND game_date=%s AND rank=%s",
                             (y.pred_flag, rid, dd, int(y.rank)))
        for y in conn.execute("SELECT rule_id, rank FROM nba_research.x2_fwd_dryrun WHERE game_date=%s AND rank IS NOT NULL", (d,)).fetchall():
            app = NEW_RULES[y[0]]["app"]
            conn.execute("UPDATE nba_research.x2_fwd_dryrun t SET snapshot_ts = (SELECT max(f.snapshot_ts) FROM nba_research.x2_daily_final f "
                         "WHERE f.game_date=t.game_date AND f.app=t.app AND f.name_key=t.name_key AND f.prop=t.prop AND f.line=t.line "
                         "AND f.side::text=t.side) WHERE t.rule_id=%s AND t.game_date=%s AND t.rank=%s AND app <> 'multi'", (y[0], d, y[1]))
        book_gap(days, "x2_fwd_dryrun", "game_date=%s", (d,))
        md("")
        md("## R52-R56 dry run: flags, X2UNPR-G and R54 slips (nothing stored outside x2_fwd_dryrun)")
        md("| rule | picks | multiplier 1.0 | pred_flag values | book line exists | X2UNPR-G flagged |")
        md("|---|---|---|---|---|---|")
        for q_ in conn.execute("SELECT rule_id, count(*), count(*) FILTER (WHERE abs(mult-1)<0.001), coalesce(string_agg(DISTINCT pred_flag, ','), '-'), "
                               "count(book_main_line), count(*) FILTER (WHERE unpr_g) FROM nba_research.x2_fwd_dryrun WHERE game_date=%s AND rank IS NOT NULL "
                               "AND rule_id IN ('R52','R53','R54','R55','R56') GROUP BY 1 ORDER BY 1", (d,)).fetchall():
            md("| " + " | ".join(str(v) for v in q_) + " |")
        for (rid, dd), x in UDSTASH.items():
            if NEW_RULES[rid]["kind"] != "slips":
                continue
            legs, seed, plan = ud_slip_plan(rid, dd, x)
            std2, top4, miss1, src2, src4 = ud_tier(dd, None)
            for leg, y in zip(legs, x.itertuples(index=False)):
                res = conn.execute("SELECT result FROM nba_research.x2_fwd_dryrun WHERE rule_id=%s AND game_date=%s AND rank=%s",
                                   (rid, dd, int(y.rank))).fetchone()[0]
                leg["st"] = {"hit": "W", "miss": "L"}.get(res, "V")
            md("")
            md(f"R54 seed {seed}; 2-pick {std2}x ({src2}); 4-pick Flex {top4}x / {miss1}x ({src4})")
            md("| variant | slips | leg ranks | payout units per 1 staked (box) |")
            md("|---|---|---|---|")
            for variant in ("std2", "std2_twice", "flex4"):
                g_ = [g for v, _, g in plan if v == variant]
                top, m1 = (top4, miss1) if variant == "flex4" else (std2, None)
                prof = sum(ud_pay(variant, [legs[i] for i in g], top, m1) - 1 for g in g_)
                md("| %s | %d | %s | %.2f |" % (variant, len(g_), " ".join("+".join(str(legs[i]["rank"]) for i in g) for g in g_), prof))
    except Exception as e:
        log(f"R52-R56 dry report failed: {type(e).__name__}: {e}"[:400])


def forward_new(days):
    _forward_new1(days)
    if WRITE:
        try:
            book_gap(days, "x2_fwd_picks", "game_date >= %s", (NEW_FIRST_DATE,))
            ud_grade()
            md("")
            md("## R54 slips (std2 = staked paper; others shadow)")
            md("| rule | variant | days | slips | graded | staked $ | profit $ |")
            md("|---|---|---|---|---|---|---|")
            for x in conn.execute("SELECT rule_id, variant, count(DISTINCT game_date), count(*), count(profit), coalesce(sum(stake) FILTER (WHERE profit IS NOT NULL), 0), "
                                  "coalesce(sum(profit), 0) FROM nba_research.x2_fwd_ud_slips GROUP BY 1,2 ORDER BY 1,2").fetchall():
                md(f"| {x[0]} | {x[1]} | {x[2]} | {x[3]} | {x[4]} | {x[5]:.0f} | {x[6]:.2f} |")
        except Exception as e:
            log(f"R52-R56 grading / report failed: {type(e).__name__}: {e}"[:400])


# ====================================================================== R57-R75: playable-only twins (2026-12-25; no line above is edited)
# Each twin runs its parent's selector, pool, ranking, depth and price, with one filter applied BEFORE ranking from the flags the legs job
# stores on nba_research.x2_legs (nba/research/X2_PLAY_R1.md). Freeze time = first registration. First date they can score: 2026-12-26.
PLAY_FIRST_DATE = "2026-12-26"
_PLAY_TXT = (". PLAYABLE TWIN of %s: the definition above, plus, before ranking, only legs whose flags in nba_research.x2_legs say side_status = 1 "
             "(the app states the side is open), %s, not a prediction market, main (non-alternate) pre-game line. A date on which more than 5%% of "
             "the app's posted legs have no flag is not scored (input missing)")
_PLAY_SPECIAL = {"strict": "special = 0",
                 "adj": "special = 0 or 3 (adjusted_odds is allowed because stored quotes show those legs paid the standard table; each such pick "
                        "is flagged pred_flag = 'adjusted_odds')"}
_PLAY = {"rid": None}                   # the twin being selected


def play_filter(f):
    """no-op unless a playable twin is being selected."""
    rid = _PLAY["rid"]
    if rid is None:
        return f
    app, mode, d = NEW_RULES[rid]["app"], NEW_RULES[rid]["par"]["play"], str(f.game_date.iloc[0])[:10]
    if conn.execute("SELECT count(*) FROM information_schema.columns WHERE table_schema='nba_research' AND table_name='x2_legs' "
                    "AND column_name IN ('side_status','special','prediction_market')").fetchone()[0] < 3:
        raise InputMissing("nba_research.x2_legs has no playability columns")
    L = qc(f"SELECT name_key, prop, line::float8 AS line, side, side_status, special, prediction_market, is_alt FROM nba_research.x2_legs "
           f"WHERE game_date='{d}' AND app='{app}' AND playable AND line_type<>'promo'")
    none = int(L.side_status.isna().sum())
    if not len(L) or none > 0.05 * len(L):
        raise InputMissing(f"playability flags missing on {none} of {len(L)} {app} legs of x2_legs")
    ok = L[(L.side_status == 1) & pd.to_numeric(L.special, errors="coerce").isin([0, 3] if mode == "adj" else [0])
           & ~truthy(L.prediction_market) & ~truthy(L.is_alt)]
    keys = set(zip(ok.name_key.astype(str), ok["prop"], ok.line.round(2), ok.side))
    f = f[[k in keys for k in zip(f.name_key.astype(str), f["prop"], f.line.astype(float).round(2), f.side)]].copy()
    if not len(f):
        raise InputMissing(f"no playable {app} leg of the rule's kind in x2_daily_final for the date")
    return f


_daily_rows0, _day_frame0 = daily_rows, day_frame


def daily_rows(d, app, live):
    return play_filter(_daily_rows0(d, app, live))


def day_frame(d, app, live, where=""):
    return play_filter(_day_frame0(d, app, live, where))


def _twin_selector(fn):
    def select(rid, d, days, live):
        _PLAY["rid"] = rid if NEW_RULES[rid]["par"].get("play") else None
        try:
            return fn(rid, d, days, live)
        finally:
            _PLAY["rid"] = None
    return select


for _k in ("rank", "fs", "depth"):
    SELECTORS[_k] = _twin_selector(SELECTORS[_k])

for _rid, _parent, _mode in ([("R%d" % (57 + i), p_, "strict") for i, p_ in enumerate(
        ("R48", "R49", "R50", "R51", "R30", "R31", "R32", "R33", "R40", "R41", "R42", "R43", "R44", "R45"))]
        + [("R%d" % (71 + i), p_, "adj") for i, p_ in enumerate(("R48", "R30", "R31", "R32", "R33"))]):
    _p = NEW_RULES[_parent]
    _add(_rid, NR(_p["code"] + ("-PLAY" if _mode == "strict" else "-PLAYADJ"), _p["kind"], _p["app"], _p["n"], "X2_PLAY_R1 twin of " + _parent,
                  "Playable-only twin of %s: the parent can pick sides an app does not offer." % _parent,
                  _p["text"] + _PLAY_TXT % (_parent, _PLAY_SPECIAL[_mode]), _p["needs"], _p["side"],
                  **{**_p["par"], "play": _mode, "twin_of": _parent}))
_TWINS = {rid for rid, r in NEW_RULES.items() if r["par"].get("play")}


def flag_adjusted(table, date_cond, day):
    """pred_flag of the picks of the adj twins: 'adjusted_odds' or 'standard'."""
    ids = sorted(rid for rid in _TWINS if NEW_RULES[rid]["par"]["play"] == "adj")
    conn.execute(f"UPDATE nba_research.{table} p SET pred_flag = CASE WHEN EXISTS (SELECT 1 FROM nba_research.x2_legs l WHERE l.game_date=p.game_date "
                 "AND l.app=p.app AND l.name_key=p.name_key AND l.prop=p.prop AND l.line=p.line AND l.side=p.side::text AND l.special=3) "
                 f"THEN 'adjusted_odds' ELSE 'standard' END WHERE p.rule_id = ANY(%s) AND p.rank IS NOT NULL AND p.pred_flag IS NULL AND {date_cond}",
                 (ids, day))


_run_new2, _dry2, _fs_report0 = run_new, dry, fs_report


def run_new(days, board, bad):
    early = [d for d in board if d < PLAY_FIRST_DATE]        # the twins write nothing for dates before their first date
    if early:
        _run_new2(days, early, set(bad) | _TWINS)
    late = [d for d in board if d >= PLAY_FIRST_DATE]
    if late:
        _run_new2(days, late, bad)
    if WRITE and late:
        try:
            flag_adjusted("x2_fwd_picks", "p.game_date >= %s", PLAY_FIRST_DATE)
        except Exception as e:
            log(f"adjusted_odds flags not stored: {type(e).__name__}: {e}"[:300])


def fs_report():
    """the report's control join names R44 / R45 as the Sleeper rules; their twins are Sleeper rules too."""
    global qc
    q0 = qc
    ids = ",".join("'%s'" % rid for rid, r in NEW_RULES.items() if r["kind"] == "fs" and r["app"] == "sleeper")
    qc = lambda sql: q0(sql.replace("c.rule_id IN ('R44','R45')", "c.rule_id IN (%s)" % ids))
    try:
        _fs_report0()
    finally:
        qc = q0


def dry(days, d):
    _dry2(days, d)
    try:
        flag_adjusted("x2_fwd_dryrun", "p.game_date = %s", d)
        md("")
        md("## Playable twins dry run (not forward evidence)")
        md("| twin | parent | filter | status | pool | picks | adjusted_odds | picks also in the parent's list |")
        md("|---|---|---|---|---|---|---|---|")
        for rid in sorted(_TWINS):
            par = NEW_RULES[rid]["par"]
            x = conn.execute("""SELECT max(status), max(n_pool), count(rank), count(*) FILTER (WHERE pred_flag='adjusted_odds'),
                count(*) FILTER (WHERE rank IS NOT NULL AND EXISTS (SELECT 1 FROM nba_research.x2_fwd_dryrun q WHERE q.rule_id=%s AND q.game_date=t.game_date
                AND q.name_key=t.name_key AND q.prop=t.prop AND q.line=t.line AND q.side=t.side)) FROM nba_research.x2_fwd_dryrun t
                WHERE rule_id=%s AND game_date=%s""", (par["twin_of"], rid, d)).fetchone()
            md(f"| {rid} | {par['twin_of']} | {par['play']} | " + " | ".join(str(v) for v in x) + " |")
    except Exception as e:
        log(f"playable twins dry report failed: {type(e).__name__}: {e}"[:400])


# ====================================================================== R76-R85: election-slate sets and portfolios (added 2026-12-26; no line
# above is edited). Sets as wired in X2_SLATE7_R1 section D, X2_UDF2R7_R1 (f2.1 value) and X2_GCAP7_R1 (builder order). Freeze time = first
# registration. First date they can score: 2026-12-27. Slips are stored as built (with the pairing seed) in x2_fwd_port_slips; dry runs write
# x2_fwd_port_slips_dry only.
PORT_FIRST_DATE = "2026-12-27"
PSTASH = {}                              # (rule, date) -> slips of the selection made in this run
_STAKE = {"fliff": 10, "underdog": 2, "sleeper": 5, "prizepicks": 5}
_APP_ORDER = ["fliff", "underdog", "sleeper", "prizepicks"]
# set name -> (app, n, legs per slip, structure, pairing, exclude = the top n of another set)
PSETS = {"F1": ("fliff", 5, 2, "max", "random", None), "F2": ("fliff", 10, 2, "max", "random", None),
         "F3": ("fliff", 30, 2, "max", "rank", ("F2", 10)), "U1": ("underdog", 10, 2, "standard", "random", None),
         "U2": ("underdog", 10, 2, "standard", "rank", ("U1", 10)), "UV": ("underdog", 10, 2, "standard", "random", None),
         "S1": ("sleeper", 10, 2, "max", "random", None), "P5a": ("prizepicks", 10, 3, "power", "random", None),
         "P5b": ("prizepicks", 10, 4, "flex", "random", None), "P2": ("prizepicks", 10, 5, "flex", "random", None)}
_PCOMMON = ("; one leg per player; reserve ranks n+1 to 2n used only when a cap blocks; never two legs of one team or game in a slip; on 3+ game "
            "slates one game in at most max(1, floor(0.34 x the app's slips)); window board, pre-tip x2_daily_final rows, side_status 1; slips "
            "stored as built with the seed md5(rule|date)")
_PDEF = (
    ("R76", "SL7-U1", "underdog", ("U1",), "Underdog Lower, regular line at multiplier 1.0, special 0, not a prediction market, not alternate; rank p_adj "
     "(x2_daily_final) high to low, ties name_key, prop, line; top 10; random 2-pick Standard $2", "X2_SLATE7_R1 D"),
    ("R77", "SL7-U2", "underdog", ("U2",), "Underdog Lower multiplier main lines (not 1.0), special 0, not prediction, no 1H combo; value p_win - "
     "0.5345/multiplier > 0.03 (x2_daily_final2), high to low; players of the U1 top 10 out; top 10; rank-order 2-pick Standard $2", "X2_SLATE7_R1 D"),
    ("R78", "SL7-F1", "fliff", ("F1",), "Fliff pick'em: the selection of R67 (R42 playable); top 5; random cross-game 2-pick Max $10", "X2_SLATE7_R1 D"),
    ("R79", "SL7-F3", "fliff", ("F3",), "Fliff pick'em Lower, regular, 1 < multiplier < 1.5, special 0; p_under/(1-p_push) - 1/multiplier > 0 (x2_bv2_price, "
     "layer D), high to low; top 30; players of the F2 (R65) top 10 out; rank-order 2-pick Max $10", "X2_SLATE7_R1 D"),
    ("R80", "UDF2R7-UV", "underdog", ("UV",), "Underdog Lower non-alternate main lines, special 0, not prediction, no 1H combo; rank p_win x multiplier "
     "(x2_daily_final2) high to low, ties name_key, prop, line; top 10; random 2-pick Standard $2", "X2_UDF2R7_R1 section 7"),
    ("R81", "SL7-S1", "sleeper", ("S1",), "Sleeper Lower regular, special 0; strict-price published ranking (the FS weekly recalibration r1, EV = p x "
     "multiplier - 1, no fantasy band); top 10; random 2-pick Max $5", "X2_SLATE7_R1 D"),
    ("R82", "SL7-P5", "prizepicks", ("P5a", "P5b"), "PrizePicks regular both sides, half-point, not discounted (X2_DEFECT7_R1), special 0 or 3; score = mean of "
     "the Sleeper and Fliff de-vigged probability of the side at the same line (per company, fliff and fliff_sb averaged); top 10; two separate "
     "slip variants, 3-pick Power $5 (P5a) and 4-pick Flex $5 (P5b)", "X2_SLATE7_R1 D"),
    ("R83", "GCAP7-E6", "multi", ("F2", "U1"), "Portfolio E6 = F2 + U1", "X2_GCAP7_R1"),
    ("R84", "GCAP7-E10", "multi", ("F2", "F3", "U1", "U2"), "Portfolio E10 = F2 + F3 + U1 + U2", "X2_GCAP7_R1"),
    ("R85", "GCAP7-E14", "multi", ("F2", "F3", "U1", "U2", "S1", "P5a", "P2"), "Portfolio E14 = F2 + F3 + U1 + U2 + S1 + P5a + P2 (P2 = PrizePicks "
     "Lower regular half-point, not discounted, special 0 or 3, rank p_adj, top 10, 5-pick Flex $5)", "X2_GCAP7_R1"),
)
_PORT_TXT = (". Apps built in the order Fliff, Underdog, Sleeper, PrizePicks, sets in the listed order; a player is in at most one slip a day across "
             "all apps (dropped before pairing, next rank moves up). F2 = the selection of R65 (R40 playable). Dates with 1 or 2 games are flagged "
             "skip_small_slate (slips still stored; judge both ways). A missing input of any component = the portfolio is not built")
for _rid, _code, _app, _sets, _text, _src in _PDEF:
    _add(_rid, NR(_code, "port", _app, None, _src, "Election-slate set tracked forward exactly as wired.",
                  _text + _PCOMMON + (_PORT_TXT if _app == "multi" else ""), side="OU" if _app in ("multi", "fliff", "prizepicks") else "U",
                  sets=list(_sets), port=1))
_PORT_IDS = {p[0] for p in _PDEF}


def _plegs(d, app, live):
    """main-line legs of one app and date with the leg flags and game / team, from x2_legs."""
    f = qc("SELECT name_key, prop, line::float8 AS line, side::text AS side, line_type, player_id, team, game_id::text AS game_id, mult, p_mkt, "
           "side_status, special, prediction_market, snapshot_ts, late_insert FROM nba_research.x2_legs "
           f"WHERE game_date='{d}' AND app='{app}' AND playable AND NOT coalesce(is_alt,false) AND line_type<>'promo' AND line>0")
    if not len(f):
        raise InputMissing(f"no {app} leg in x2_legs for the date")
    none = int(f.side_status.isna().sum())
    if none > 0.05 * len(f):
        raise InputMissing(f"playability flags missing on {none} of {len(f)} {app} legs of x2_legs")
    if live:
        f = f[~truthy(f.late_insert)]
    f = f[(f.side_status == 1) & ~truthy(f.prediction_market) & f.player_id.notna()].copy()
    f["line"] = f.line.astype(float).round(2)
    return f


def _scores(d, app, table, cols, live):
    f = qc(f"SELECT name_key, prop, line::float8 AS line, side::text AS side, {cols} FROM nba_research.{table} WHERE game_date='{d}' AND app='{app}'"
           + (" AND pre_tip" if live else ""))
    if not len(f):
        raise InputMissing(f"nba_research.{table} has no {'pre-tip ' if live else ''}{app} rows for the date")
    f["line"] = f.line.astype(float).round(2)
    return f.drop_duplicates(["name_key", "prop", "line", "side"])


def _join(legs, sc):
    return legs.merge(sc, on=["name_key", "prop", "line", "side"], how="inner")


def _ranked(x, app, n):
    """x with column key (higher = better) -> one per player, best 2n, as the leg dicts the builder reads."""
    x = x[x.key.notna()].sort_values(["key", "name_key", "prop", "line"], ascending=[False, True, True, True], kind="stable")
    x = x.drop_duplicates("name_key").head(2 * n)
    out = []
    for i, y in enumerate(x.itertuples(index=False), 1):
        game = str(y.game_id).split(".")[0].lstrip("0") if isinstance(y.game_id, str) or y.game_id == y.game_id else ""
        team = y.team if isinstance(y.team, str) and y.team else "solo~" + y.name_key
        mult = 1.0 if pd.isna(y.mult) else float(y.mult)
        be = getattr(y, "break_even", None)
        out.append(dict(rank=i, app=app, name_key=y.name_key, player_id=int(y.player_id), prop=y.prop, line=float(y.line), side=y.side,
                        line_type=y.line_type, mult=mult, game=game or "solo~" + team, team=team, score=float(y.score), snapshot_ts=y.snapshot_ts,
                        p_mkt=y.p_mkt, break_even=float(be) if be is not None and be == be else (1 / mult if app in ("fliff", "sleeper") else
                                                                                               0.5345 / mult if app == "underdog" else 0.5503)))
    return out


def _combo_1h(s):
    return s.astype(str).str.startswith("1h_") & s.astype(str).str.contains("+", regex=False)


def pool_set(name, d, days, live):
    """ranked candidates (up to 2n) of one set."""
    app, n = PSETS[name][0], PSETS[name][1]
    if name in ("F1", "F2"):
        base = "R67" if name == "F1" else "R65"
        had = (base, d) in STASH
        x, _, _ = select_new(base, d, days, live)
        if not had:
            STASH.pop((base, d), None)
        L = _plegs(d, app, live)
        j = x[["rank", "name_key", "prop", "line", "side", "score", "break_even"]].merge(
            L.drop_duplicates(["name_key", "prop", "line", "side"]), on=["name_key", "prop", "line", "side"], how="inner")
        j["key"] = -j["rank"].astype(float)
        return _ranked(j, app, n)
    L = _plegs(d, app, live)
    if name == "U1":
        L = L[(L.side == "U") & (L.line_type == "regular") & ((L.mult.astype(float) - 1).abs() < 1e-6) & (L.special == 0)]
        j = _join(L, _scores(d, app, "x2_daily_final", "p_adj, break_even", live))
        j["key"] = j["score"] = j.p_adj
    elif name in ("U2", "UV"):
        types = ["lower_payout", "higher_payout"] + (["regular"] if name == "UV" else [])
        L = L[(L.side == "U") & L.line_type.isin(types) & (L.special == 0) & ~_combo_1h(L["prop"])]
        if name == "U2":
            L = L[(L.mult.astype(float) - 1).abs() > 1e-9]
        j = _join(L, _scores(d, app, "x2_daily_final2", "p_win, break_even", live))
        if name == "U2":
            j["score"] = j.p_win - 0.5345 / j.mult.astype(float)
            j = j[j.score > 0.03]
        else:
            j["score"] = j.p_win * j.mult.astype(float)
        j["key"] = j["score"]
    elif name == "F3":
        L = L[(L.side == "U") & (L.line_type == "regular") & (L.special == 0) & (L.mult.astype(float) > 1) & (L.mult.astype(float) < 1.5)]
        if not len(L):
            return []
        pr = []
        for y in L.itertuples(index=False):
            r = conn.execute("SELECT p_under, p_push FROM nba_research.x2_bv2_price(%s,'D'::\"char\",%s,%s,%s)",
                             (d, int(y.player_id), y.prop, float(y.line))).fetchone()
            pr.append((y.name_key, y.prop, y.line, np.nan if not r or r[0] is None else r[0] / (1 - (r[1] or 0))))
        pr = pd.DataFrame(pr, columns=["name_key", "prop", "line", "pu"]).drop_duplicates(["name_key", "prop", "line"])
        if pr.pu.isna().all():
            raise InputMissing("no layer D price (x2_bv2_price) for any Fliff favourite of the date")
        j = L.merge(pr, on=["name_key", "prop", "line"])
        j["score"] = j.pu - 1 / j.mult.astype(float)
        j = j[j.score > 0]
        j["key"] = j.score
    elif name == "S1":
        L = L[(L.side == "U") & (L.line_type == "regular") & (L.special == 0)]
        sc = _scores(d, app, "x2_daily_final", "hp, p_core, p_mkt_strict", live)
        j = _join(L, sc)
        j = j[pd.to_numeric(j.mult, errors="coerce") > 0]
        if not len(j):
            return []
        beta, _ = fs_fit(app, monday(d), "strict", store=live and WRITE)
        p = fs_prob(j.assign(hp=j.hp, base=j.p_core, mk=j.p_mkt_strict), beta)
        j["score"] = p * j.mult.astype(float) - 1
        j["break_even"] = 1 / j.mult.astype(float)
        j["key"] = j.score
    elif name in ("P2", "P5a", "P5b"):
        import x2_legs_daily as XLD
        sql = XLD.DISCOUNT_SQL.split("UPDATE nba_research.x2_legs")[0] + "SELECT name_key, prop, line FROM bad"
        disc = {(a, b, round(float(c), 2)) for a, b, c in conn.execute(sql, {"d": d}).fetchall()}
        L = L[(L.line_type == "regular") & L.special.isin([0, 3, 6]) & half_mask(L)]
        L = L[[(a, b, c) not in disc for a, b, c in zip(L.name_key, L["prop"], L.line)]]
        L = L[L.special != 6]
        if name == "P2":
            L = L[L.side == "U"]
            j = _join(L, _scores(d, app, "x2_daily_final", "p_adj, break_even", live))
            j["key"] = j["score"] = j.p_adj
        else:
            q = qc("SELECT app, name_key, prop, line::float8 AS line, side::text AS side, mult FROM nba_research.x2_legs "
                   f"WHERE game_date='{d}' AND app IN ('sleeper','fliff','fliff_sb') AND line_type='regular' AND NOT coalesce(is_alt,false) AND mult>1"
                   + (" AND NOT coalesce(late_insert,false)" if live else ""))
            if not len(q):
                raise InputMissing("no Sleeper or Fliff two-sided multiplier for the date")
            q["line"] = q.line.astype(float).round(2)
            a = q.pivot_table(index=["name_key", "prop", "line", "app"], columns="side", values="mult", aggfunc="first")
            if not {"O", "U"} <= set(a.columns):
                raise InputMissing("no two-sided multiplier pair")
            a = a.dropna(subset=["O", "U"]).reset_index()
            a["pu"] = (1 / a.U) / (1 / a.U + 1 / a.O)
            a["co"] = np.where(a.app == "sleeper", "sleeper", "fliff")
            a = a.groupby(["name_key", "prop", "line", "co"], as_index=False).pu.mean().groupby(["name_key", "prop", "line"], as_index=False).pu.mean()
            j = L.merge(a, on=["name_key", "prop", "line"])
            j["key"] = j["score"] = np.where(j.side == "U", j.pu, 1 - j.pu)
    return _ranked(j, app, n)


def build_day(names, pools, games, rng):
    """the builder of research_x2_slate7.build_app with a leg in one slip and a player in one slip per day across apps (X2_GCAP7_R1)."""
    taken, slips = set(), []
    for app in _APP_ORDER:
        sets = [s for s in names if PSETS[s][0] == app]
        intended = sum(min(PSETS[s][1], len(pools[s])) // PSETS[s][2] for s in sets)
        if not intended:
            continue
        cap = max(1, int(.34 * intended)) if games >= 3 else 10 ** 9
        state = rng.bit_generator.state
        while True:
            rng.bit_generator.state = state
            game_n, mine, out = {}, set(), []
            for s in sets:
                _, n, k, structure, pair, excl = PSETS[s]
                legs = pools[s]
                if excl:
                    ex = {l["name_key"] for l in pools.get(excl[0], [])[:excl[1]]}
                    legs = [l for l in legs if l["name_key"] not in ex]
                free = [l for l in legs if l["name_key"] not in taken and l["name_key"] not in mine]
                core, res = free[:n], free[n:2 * n]
                target = len(core) // k
                order = core if pair == "rank" else [core[i] for i in rng.permutation(len(core))]
                made = 0

                def ok(l, slip):
                    if l["name_key"] in mine or l["name_key"] in taken or any(x["name_key"] == l["name_key"] or x["team"] == l["team"] for x in slip):
                        return False
                    return l["game"] in {x["game"] for x in slip} or game_n.get(l["game"], 0) < cap

                for a in order:
                    if made >= target:
                        break
                    if not ok(a, []):
                        continue
                    slip = [a]
                    capped = any(game_n.get(c["game"], 0) >= cap and c["name_key"] not in mine for c in core)
                    for c in order + (res if capped else []):
                        if len(slip) == k:
                            break
                        if c["game"] not in {x["game"] for x in slip} and ok(c, slip):
                            slip.append(c)
                    if len(slip) < k:
                        continue
                    made += 1
                    out.append(dict(set=s, app=app, structure=structure, stake=_STAKE[app], legs=slip))
                    mine.update(x["name_key"] for x in slip)
                    for g in {x["game"] for x in slip}:
                        game_n[g] = game_n.get(g, 0) + 1
            if not out or cap == 10 ** 9 or max(1, int(.34 * len(out))) >= cap:
                break
            cap = max(1, int(.34 * len(out)))
        slips += out
        taken |= mine
    return slips


def sel_port(rid, d, days, live):
    sets = NEW_RULES[rid]["par"]["sets"]
    games = conn.execute("SELECT count(*) FROM nba_calendar.slate_games WHERE game_date=%s AND coalesce(game_status_text,'') !~* 'ppd|postpon'",
                         (d,)).fetchone()[0]
    need = list(dict.fromkeys([PSETS[s][5][0] for s in sets if PSETS[s][5]] + sets))
    pools = {s: pool_set(s, d, days, live) for s in need}
    seed = int(hashlib.md5(f"{rid}|{d}".encode()).hexdigest()[:8], 16)
    multi = NEW_RULES[rid]["app"] == "multi"
    if len(sets) > 1 and not multi:          # R82: two variants of one ranking, each built on its own
        slips = [s for name in sets for s in build_day([name], pools, games, np.random.default_rng(seed))]
    else:
        slips = build_day(sets, pools, games, np.random.default_rng(seed))
    if not slips:
        x = pd.DataFrame(columns=["rank", "name_key", "prop", "line", "score"])
        return x, sum(len(v) for v in pools.values()), "port"
    if multi:
        rows = [dict(l) for s in slips for l in s["legs"]]
        for i, l in enumerate(rows, 1):
            l["rank"] = i
    else:                                    # a single set: its picks are the ranked top n
        rows = [dict(l) for l in pools[sets[0]][:PSETS[sets[0]][1]]]
    x = pd.DataFrame(rows)
    x["mult_src"], x["late_capture"] = None, False
    PSTASH[(rid, d)] = dict(slips=slips, seed=str(seed), games=int(games))
    return x, sum(len(v) for v in pools.values()), "port:" + "+".join(sets)


SELECTORS["port"] = sel_port


def store_port(table, rid, d):
    p = PSTASH[(rid, d)]
    conn.execute(f"""CREATE TABLE IF NOT EXISTS nba_research.{table} (rule_id text, game_date date, slip_no int, set_name text, app text,
        structure text, legs jsonb, stake real, seed text, n_games int, skip_small_slate boolean, payout_mult real, profit real,
        created_at timestamptz NOT NULL default now(), graded_at timestamptz, PRIMARY KEY (rule_id, game_date, slip_no))""")
    keys = ("name_key", "player_id", "prop", "line", "side", "mult", "game", "team")
    for k, s in enumerate(p["slips"], 1):
        conn.execute(f"INSERT INTO nba_research.{table} (rule_id, game_date, slip_no, set_name, app, structure, legs, stake, seed, n_games, "
                     "skip_small_slate) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                     (rid, d, k, s["set"], s["app"], s["structure"], json.dumps([{c: l[c] for c in keys} for l in s["legs"]]), s["stake"],
                      p["seed"], p["games"], p["games"] <= 2))


def grade_port(table="x2_fwd_port_slips"):
    """official app rules on nba_research.x2_settle_legs; a slip waits until every leg has a settlement row (status N = no action)."""
    import research_x2_settle as SE
    if not conn.execute(f"SELECT to_regclass('nba_research.{table}') IS NOT NULL").fetchone()[0]:
        return
    rows = conn.execute(f"SELECT rule_id, game_date, slip_no, app, structure, legs, stake FROM nba_research.{table} WHERE profit IS NULL").fetchall()
    cache, n = {}, 0
    for rid, gd, no, app, structure, legs, stake in rows:
        if (gd, app) not in cache:
            cache[(gd, app)] = {(a, b, round(float(c), 2), s): st_ for a, b, c, s, st_ in conn.execute(
                "SELECT name_key, prop, line, side::text, status::text FROM nba_research.x2_settle_legs WHERE game_date=%s AND app=%s",
                (gd, app)).fetchall()}
        res = [cache[(gd, app)].get((l["name_key"], l["prop"], round(float(l["line"]), 2), l["side"])) for l in legs]
        if any(r is None for r in res):
            continue
        v = float(SE.settle_slip(app, structure, [dict(status="V" if r == "N" else r, team=l["team"], game_id=l["game"], mult=l["mult"],
                  side="more" if l["side"] == "O" else "less", player=i, line_type="standard") for i, (l, r) in enumerate(zip(legs, res))],
                  mode="conservative"))
        conn.execute(f"UPDATE nba_research.{table} SET payout_mult=%s, profit=%s, graded_at=now() WHERE rule_id=%s AND game_date=%s AND slip_no=%s",
                     (v, float(stake) * (v - 1), rid, gd, no))
        n += 1
    log(f"{table}: {n} slips graded, {len(rows) - n} waiting")


_run_new3, _dry3, _forward_new3 = run_new, dry, forward_new


def run_new(days, board, bad):
    PSTASH.clear()
    early = [d for d in board if d < PORT_FIRST_DATE]        # R76+ write nothing for dates before their first date
    if early:
        _run_new3(days, early, set(bad) | _PORT_IDS)
    late = [d for d in board if d >= PORT_FIRST_DATE]
    if late:
        _run_new3(days, late, bad)
    if not WRITE or not board:
        return
    for rid, d in list(PSTASH):
        try:                              # only if this run stored the picks
            if rid in _PORT_IDS and conn.execute("SELECT 1 FROM nba_research.x2_fwd_picks WHERE rule_id=%s AND game_date=%s LIMIT 1", (rid, d)).fetchone():
                with conn.transaction():
                    store_port("x2_fwd_port_slips", rid, d)
        except Exception as e:
            log(f"{d} {rid} ERROR slips not stored: {type(e).__name__}: {e}"[:300])
    if late:                              # two tracker runs can overlap (main and Fliff pass): a rule with stored picks stays 'selected'
        conn.execute("UPDATE nba_research.x2_fwd_days t SET status='selected', note='', n_picks=(SELECT count(*) FROM nba_research.x2_fwd_picks p "
                     "WHERE p.rule_id=t.rule_id AND p.game_date=t.game_date) WHERE t.game_date = ANY(%s::date[]) AND t.status<>'selected' AND EXISTS "
                     "(SELECT 1 FROM nba_research.x2_fwd_picks p WHERE p.rule_id=t.rule_id AND p.game_date=t.game_date AND p.evidence='forward')", (late,))


def dry(days, d):
    PSTASH.clear()
    _dry3(days, d)
    try:
        if conn.execute("SELECT to_regclass('nba_research.x2_fwd_port_slips_dry') IS NOT NULL").fetchone()[0]:
            conn.execute("DELETE FROM nba_research.x2_fwd_port_slips_dry WHERE game_date=%s", (d,))
        for rid, dd in list(PSTASH):
            store_port("x2_fwd_port_slips_dry", rid, dd)
        grade_port("x2_fwd_port_slips_dry")
        md("")
        md("## R76-R85 dry run slips (not forward evidence; table x2_fwd_port_slips_dry)")
        md("| rule | slips | by set | stake $ | max slips per player | same game or team in a slip | graded | profit $ |")
        md("|---|---|---|---|---|---|---|---|")
        for (rid, dd), p in sorted(PSTASH.items()):
            cnt, pl, bad_ = defaultdict(int), defaultdict(int), 0
            for s in p["slips"]:
                cnt[s["set"]] += 1
                bad_ += len({l["game"] for l in s["legs"]}) < len(s["legs"]) or len({l["team"] for l in s["legs"]}) < len(s["legs"])
                for l in s["legs"]:
                    pl[(l["name_key"], s["set"] if rid == "R82" else "")] += 1
            g = conn.execute("SELECT count(profit), coalesce(sum(profit),0) FROM nba_research.x2_fwd_port_slips_dry WHERE rule_id=%s AND game_date=%s",
                             (rid, dd)).fetchone() if p["slips"] else (0, 0)
            md(f"| {rid} | {len(p['slips'])} | {dict(cnt)} | {sum(s['stake'] for s in p['slips'])} | {max(pl.values(), default=0)} | {bad_} | {g[0]} | {g[1]:.2f} |")
    except Exception as e:
        log(f"R76-R85 dry slips failed: {type(e).__name__}: {e}"[:400])


def forward_new(days):
    _forward_new3(days)
    if WRITE:
        try:
            grade_port()
            if conn.execute("SELECT to_regclass('nba_research.x2_fwd_port_slips') IS NOT NULL").fetchone()[0]:
                md("")
                md("## R76-R85 slips (paper)")
                md("| rule | set | days | slips | graded | staked $ | profit $ | staked $ without 1-2 game slates | profit $ without them |")
                md("|---|---|---|---|---|---|---|---|---|")
                for x in conn.execute("""SELECT rule_id, set_name, count(DISTINCT game_date), count(*), count(profit),
                        coalesce(sum(stake) FILTER (WHERE profit IS NOT NULL),0), coalesce(sum(profit),0),
                        coalesce(sum(stake) FILTER (WHERE profit IS NOT NULL AND NOT skip_small_slate),0),
                        coalesce(sum(profit) FILTER (WHERE NOT skip_small_slate),0)
                        FROM nba_research.x2_fwd_port_slips GROUP BY 1,2 ORDER BY 1,2""").fetchall():
                    md(f"| {x[0]} | {x[1]} | {x[2]} | {x[3]} | {x[4]} | {x[5]:.0f} | {x[6]:.2f} | {x[7]:.0f} | {x[8]:.2f} |")
        except Exception as e:
            log(f"R76-R85 grading / report failed: {type(e).__name__}: {e}"[:400])


def fliff_quick():
    """env FWD_APP=fliff: the second pre-tip pass. Registers, then selects only the rules that read Fliff legs, for today; no grading, no report."""
    d = ENV.get("FROM") or datetime.now(timezone(timedelta(hours=-8))).date().isoformat()
    days = Days()
    bad = register() if WRITE else set()
    LB.DFS = []                           # only the Fliff boards are needed to assemble the day (team of a Fliff leg)
    mine = {rid for rid, r in NEW_RULES.items() if r["app"] in ("fliff", "multi") and (r["kind"] in ("fs", "port"))}
    run_new(days, [d], set(bad) | (set(NEW_RULES) - mine))
    log("DONE (fliff only)")


if __name__ == "__main__" and ENV.get("FWD_APP") == "fliff" and MODE == "run":
    fliff_quick()
    raise SystemExit(0)


if __name__ == "__main__":
    bs = baselines() if MODE != "dry" else []
    days = Days() if MODE != "fsprep" else None
    if MODE == "fsprep":
        fs_prep()
    if MODE == "dry":                     # self-test of R26+ on a played date; writes no forward pick
        register()
        dry(days, ENV.get("DRY_DATE") or "2026-12-23")
    if MODE in ("all", "check"):
        check(days, bs)
    if MODE in ("all", "run"):
        run(days, bs)
        try:
            forward_new(days)
        except Exception as e:            # R26+ never breaks the R1-R25 run
            log(f"R26+ step failed: {type(e).__name__}: {e}"[:400])
    for k, v in NOT_SCORED.items():
        log(f"{k} not scored: {v}")
    log("DONE")
