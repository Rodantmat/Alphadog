#!/usr/bin/env python3
"""X2 SETTLE: settlement of x2_legs under each app's PUBLISHED rules (nba/research/X2_APP_RULES_OFFICIAL.md) and the
effect on our numbers. Research only. x2_legs is read only. Writes only nba_research.x2_settle_legs / x2_settle_out.

Leg status (status column): W win, L loss, V void (did not play / reboot / revive), T tie (stat equals the line), N not gradeable.
flags (bitmask): see FL below.
settle_slip(app, structure, legs_with_status, multipliers) applies drop-a-size / refund / reprice / same-game chain.

env: MODE=all|build|measure|test ; BOOT (default 2000)
"""
import io
import json
import math
import os
import re
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import research_x2_pricing as PR  # noqa: E402

T0 = time.time()
MODE = os.environ.get("MODE", "all")
BOOT = int(os.environ.get("BOOT", "2000"))
TAB = "nba_research.x2_settle_legs"
OUTTAB = "nba_research.x2_settle_out"
OUT = []

FL = {"dnp": 1, "early_exit": 2, "line_cleared": 4, "period_data_missing": 8, "changed": 16, "game_not_found": 32,
      "period_not_played": 64, "combo_unresolved": 128, "app_rules_not_read": 256, "missed_next_game": 512, "under5min": 1024}
REBOOT_APPS = ("prizepicks", "sleeper", "betr")      # MORE voided on a first-half exit with no second half
PERIOD_RE = re.compile(r"(_q[1-4]$)|(_h[12]$)|(^1h_)|(^1q_)|(quarters_with)|(first_)")


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def clean(v):
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float):
        return None if v != v else round(v, 5)
    return v


def emit(section, **r):
    OUT.append((section, len(OUT), json.dumps({k: clean(v) for k, v in r.items()}, default=str)))
    print(section, json.dumps({k: clean(v) for k, v in r.items()}, default=str), flush=True)


def periods_of(prop):
    """periods a period prop is measured over; None = not a simple period prop."""
    m = re.search(r"_([qh])([1-4])$", prop)
    k = (m.group(1) + m.group(2)) if m else ("h1" if prop.startswith("1h_") else "q1" if prop.startswith("1q_") else None)
    return {"q1": [1], "q2": [2], "q3": [3], "q4": [4], "h1": [1, 2], "h2": [3, 4]}.get(k)


# =====================================================================================================  slip settlement
_ST = {"w": "win", "win": "win", "hit": "win", "won": "win", "l": "loss", "loss": "loss", "miss": "loss", "lost": "loss",
       "v": "void", "void": "void", "dnp": "void", "t": "tie", "tie": "tie", "push": "tie"}
ONE_TEAM_REFUND = ("prizepicks", "underdog", "sleeper", "betr")   # published: one team left = refund (Fliff: not stated)


def settle_slip(app, structure, legs_with_status, multipliers=None, mode="conservative", opts=None):
    """multiple of stake returned (0 lost, 1.0 refunded).
    legs: dicts {status: win|loss|void|tie (W/L/V/T), team, game_id, side, line_type, player}.
    multipliers: per leg (PrizePicks factor, Underdog modifier, Sleeper / Fliff decimal); None = keep leg['mult'] or 1.0."""
    app = str(app).lower()
    st = [_ST[str(x["status"]).lower()] for x in legs_with_status]
    legs = []
    for i, x in enumerate(legs_with_status):
        d = dict(x)
        if multipliers is not None and multipliers[i] is not None:
            d["mult"] = multipliers[i]
        d.setdefault("mult", 1.0)
        d.setdefault("line_type", "standard")
        d.setdefault("side", "more")
        legs.append(d)
    n0 = len(legs)
    live = [(l, s) for l, s in zip(legs, st) if s in ("win", "loss")]

    if app == "fliff_sb":                       # sportsbook style: push = leg returns; same-game parlay with any push/no action = refund
        games = [l.get("game_id") for l in legs if l.get("game_id") not in (None, "")]
        if len(set(games)) < len(games) and len(live) < n0:
            return 1.0
        if not live:
            return 1.0
        if any(s == "loss" for _, s in live):
            return 0.0
        return PR.floor2(math.prod(float(l["mult"]) for l, _ in live))

    if app == "fliff":
        s_ = re.sub("[^a-z]", "", str(structure).lower())
        chain = {l.get("game_id") for l, s in zip(legs, st) if s == "void" and l.get("game_id") not in (None, "")}
        live = [(l, s) for l, s in live if l.get("game_id") not in chain]
        if s_ in ("flex", "superflex"):
            if len(live) < 3:
                return 1.0
            raise PR.NotOffered("Fliff %s payout table is not mapped" % s_)
        if len(live) == n0:
            return PR.slip_payout("fliff", structure, legs, [{"win": "hit", "loss": "miss"}[s] for s in st], mode, opts)
        if len(live) == 1:                       # 2-pick with a void: the survivor pays if it won, otherwise refund
            return PR.floor2(float(live[0][0]["mult"])) if (n0 == 2 and live[0][1] == "win") else 1.0
        if not live:
            return 1.0
        L = [l for l, _ in live]
        return PR.slip_payout("fliff", structure, L, [{"win": "hit", "loss": "miss"}[s] for _, s in live], mode, opts)

    name = {"pp": "prizepicks", "ud": "underdog"}.get(app, app)
    if len(live) < n0:                           # something dropped out: published refund cases first
        if len(live) < 2:
            return 1.0
        teams = [l.get("team") for l, _ in live]
        if name in ONE_TEAM_REFUND and all(t not in (None, "") for t in teams) and len(set(teams)) == 1:
            return 1.0
    res = [{"win": "hit", "loss": "miss", "void": "void", "tie": "void"}[s] for s in st]
    return PR.slip_payout(name, structure, legs, res, mode, opts)


# =====================================================================================================  unit tests
def unit_cases():
    """(id, app, structure, statuses string, expected, kwargs). W win, L loss, V void, T tie. Legs: different teams and games."""
    C = []

    def c(app, structure, s, exp, note="", **kw):
        C.append((len(C) + 1, app, structure, s, exp, note, kw))
    # PrizePicks
    c("prizepicks", "power", "WW", 3.0); c("prizepicks", "power", "WWW", 6.0); c("prizepicks", "power", "WWWW", 10.0)
    c("prizepicks", "power", "WWWWW", 20.0); c("prizepicks", "power", "WWWWWW", 37.5); c("prizepicks", "power", "WWL", 0.0)
    c("prizepicks", "flex", "WL", 0.5); c("prizepicks", "flex", "WWW", 3.0); c("prizepicks", "flex", "WWL", 1.0)
    c("prizepicks", "flex", "WWWL", 1.5); c("prizepicks", "flex", "WWWWL", 2.0); c("prizepicks", "flex", "WWWLL", 0.4)
    c("prizepicks", "flex", "WWWWWW", 25.0); c("prizepicks", "flex", "WWWWLL", 0.4)
    c("prizepicks", "power", "WWV", 3.0, "3-Power drops to 2-Power"); c("prizepicks", "power", "WWT", 3.0, "tie drops a size")
    c("prizepicks", "flex", "WWV", 3.0, "3-Flex becomes 2-Power"); c("prizepicks", "flex", "WLV", 0.0, "2-Power, one miss")
    c("prizepicks", "power", "WV", 1.0, "2-pick refunds"); c("prizepicks", "flex", "LT", 1.0, "2-pick refunds even on a loss")
    c("prizepicks", "power", "LVV", 1.0, "one live pick refunds"); c("prizepicks", "flex", "WWWLV", 1.5, "5-Flex becomes 4-Flex")
    c("prizepicks", "flex", "WWWWWV", 10.0, "6-Flex becomes 5-Flex"); c("prizepicks", "power", "WWWWWV", 20.0, "6-Power becomes 5-Power")
    c("prizepicks", "power", "WWV", 1.0, "one team left refunds", teams=["A", "A", "B"])
    # Underdog
    c("underdog", "standard", "WW", 3.5); c("underdog", "standard", "WWW", 6.5); c("underdog", "standard", "WWWW", 12.0)
    c("underdog", "standard", "WWWWW", 20.0); c("underdog", "standard", "WWWWWW", 35.0); c("underdog", "flex", "WWW", 3.25)
    c("underdog", "flex", "WWL", 1.09); c("underdog", "flex", "WWWL", 1.4); c("underdog", "flex", "WWWWL", 2.5)
    c("underdog", "flex", "WWWWLL", 0.25); c("underdog", "standard", "WWT", 3.5, "tie = void, size steps down")
    c("underdog", "flex", "WWV", 3.5, "3-Flex becomes 2-pick Standard"); c("underdog", "flex", "WLV", 0.0)
    c("underdog", "standard", "LV", 1.0, "one live pick refunds"); c("underdog", "flex", "WWWV", 3.25, "4-Flex becomes 3-Flex")
    c("underdog", "standard", "WWV", 1.0, "one team left refunds", teams=["A", "A", "B"])
    c("underdog", "standard", "WW", 3.04, "modifiers: floor2(3.5 x 0.871)", mults=[0.871, 1.0])
    # Sleeper (decimal leg prices)
    c("sleeper", "max", "WW", 3.16, "floor2(1.78^2)", mults=[1.78, 1.78])
    c("sleeper", "max", "WWW", 5.63, mults=[1.78] * 3); c("sleeper", "max", "WWWW", 10.03, mults=[1.78] * 4)
    c("sleeper", "max", "WWWWW", 17.86, mults=[1.78] * 5); c("sleeper", "max", "WWWWWW", 31.8, mults=[1.78] * 6)
    c("sleeper", "max", "WWV", 3.16, "repriced without the voided pick", mults=[1.78] * 3)
    c("sleeper", "flex", "WWT", 3.16, "Flex left with 2 = 2-pick Max", mults=[1.78] * 3)
    c("sleeper", "flex", "WLV", 0.0, mults=[1.78] * 3); c("sleeper", "max", "LV", 1.0, "under 2 live picks refunds", mults=[1.78] * 2)
    c("sleeper", "flex", "WWLW", ("same_as", "WWL"), "4-Flex with one void reprices as 3-Flex", mults=[1.78] * 4, drop=3)
    c("sleeper", "flex", "WWWW", ("same_as", "WWW"), "4-Flex with one void = 3-Flex full hit", mults=[1.78] * 4, drop=3)
    c("sleeper", "max", "WWV", 1.0, "one team left refunds", mults=[1.78] * 3, teams=["A", "A", "B"])
    # Betr (mixed sides; table_mode all-Less is not triggered)
    c("betr", "perfect", "WW", 3.0); c("betr", "perfect", "WWW", 6.0); c("betr", "perfect", "WWWW", 10.0)
    c("betr", "perfect", "WWWWW", 20.0); c("betr", "perfect", "WWWWWW", 35.0); c("betr", "flex", "WL", 0.5)
    c("betr", "flex", "WWL", 1.0); c("betr", "flex", "WWWL", 1.5); c("betr", "flex", "WWWWL", 2.0); c("betr", "flex", "WWWWWL", 1.5)
    c("betr", "perfect", "WWT", 3.0, "tie drops a size"); c("betr", "perfect", "WV", 1.0, "voided 2-pick refunds")
    c("betr", "flex", "WWWLV", 1.5, "5-Flex becomes 4-Flex")
    # Fliff pick'em (decimal prices)
    c("fliff", "max", "WW", 3.23, mults=[1.75, 1.85]); c("fliff", "max", "WWW", 5.83, mults=[1.8] * 3)
    c("fliff", "max", "WWWW", 10.49, mults=[1.8] * 4); c("fliff", "max", "WWWWW", 18.89, mults=[1.8] * 5)
    c("fliff", "max", "WWWWWW", 34.01, mults=[1.8] * 6)
    c("fliff", "max", "WV", 1.75, "2-pick with a void: winning survivor pays", mults=[1.75, 1.85])
    c("fliff", "max", "LV", 1.0, "2-pick with a void: losing survivor refunds", mults=[1.75, 1.85])
    c("fliff", "max", "WWV", 3.24, "recalculated on the remaining multipliers", mults=[1.8] * 3)
    c("fliff", "max", "WWWV", 1.0, "same-game chain leaves one pick, built size > 2", mults=[1.8] * 4, games=[1, 2, 2, 2], opts={"fliff_same_game": True})
    c("fliff", "max", "WWWV", 3.24, "same-game chain: a WINNING pick of the voided game is removed", mults=[1.8] * 4, games=[1, 2, 3, 3], opts={"fliff_same_game": True})
    c("fliff", "max", "WWLV", 3.24, "same-game chain: a LOSING pick of the voided game is removed", mults=[1.8] * 4, games=[1, 2, 3, 3], opts={"fliff_same_game": True})
    c("fliff", "flex", "WWVV", 1.0, "Flex under 3 live refunds"); c("fliff", "superflex", "WWV", 1.0, "SuperFlex under 3 live refunds")
    c("fliff_sb", "max", "WWV", 3.24, "parlay drops the leg", mults=[1.8] * 3)
    c("fliff_sb", "max", "WT", 1.0, "same-game parlay with a push", mults=[1.8] * 2, games=[1, 1])
    return C


def run_one(app, structure, s, kw):
    n = len(s)
    teams = kw.get("teams") or ["T%d" % i for i in range(n)]
    games = kw.get("games") or list(range(n))
    legs = [{"status": s[i], "team": teams[i], "game_id": "g%s" % games[i], "side": "more" if i % 2 else "less",
             "line_type": "standard", "player": "p%d" % i} for i in range(n)]
    if kw.get("drop") is not None:
        legs[kw["drop"]]["status"] = "V"
    return settle_slip(app, structure, legs, kw.get("mults"), opts=kw.get("opts"))


def run_tests(verbose=False):
    bad = []
    C = unit_cases()
    for i, app, structure, s, exp, note, kw in C:
        got = run_one(app, structure, s, kw)
        if isinstance(exp, tuple):      # reprice identity: equals the smaller slip priced directly
            exp = run_one(app, structure, exp[1], {"mults": kw["mults"][:len(exp[1])]})
        ok = abs(got - exp) < 1e-6
        if verbose:
            print(f"| {i} | {app} | {structure} | {s}{' drop leg %d' % (kw['drop'] + 1) if 'drop' in kw else ''} | {note or 'table'} | {exp:g} | {got:g} | {'ok' if ok else 'FAIL'} |")
        if not ok:
            bad.append((i, app, structure, s, exp, got, note))
    print(f"unit tests: {len(C) - len(bad)} of {len(C)} passed", bad, flush=True)
    return C, bad


# =====================================================================================================  data
def conn():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout='900s'")
    return c


def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp:
            b.write(x)
    b.seek(0)
    return pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=[""])


def months(c):
    return [r[0] for r in c.execute("SELECT DISTINCT to_char(game_date,'YYYY-MM') FROM nba_research.x2_legs ORDER BY 1").fetchall()]


def mrange(m):
    return f"game_date>='{m}-01' AND game_date<'{pd.Period(m, 'M') + 1}-01'"


def mins(v):
    if v is None:
        return 0.0
    if isinstance(v, str) and ":" in v:
        a, b = v.split(":")[:2]
        return int(a) + float(b) / 60
    try:
        x = float(v)
    except ValueError:
        return 0.0
    return x if x == x else 0.0


def load_periods(c):
    """one row per (pid, date): minutes in periods 1-4, source. Priority: nba_stats.player_period_log, x2_raw, repo quarter files."""
    a = q(c, "SELECT player_id::text pid, game_date d, period::int per, min::float8 m, 'player_period_log' src FROM nba_stats.player_period_log "
             "WHERE game_date>='2024-10-01'")
    b = q(c, "SELECT replace(player_id,'nba_','') pid, game_date d, period::int per, sec::float8/60 m, 'x2_raw' src FROM nba_research.x2_raw_player_period "
             "WHERE game_date>='2024-10-01' AND period<=4")
    import grade_board_outcomes as G
    rows = []
    for slug in ("2024_25", "2025_26", "2026_27"):
        for per in (1, 2, 3, 4):
            for name in (f"nba_player_game_log_q{per}_{slug}.json", f"nba_player_game_log_q{per}_postseason_{slug}.json"):
                for x in G._optional_records(name):
                    rows.append((str(int(x.get("PLAYER_ID"))), str(x.get("GAME_DATE"))[:10], per, mins(x.get("MIN")), "repo_json"))
    j = pd.DataFrame(rows, columns=["pid", "d", "per", "m", "src"])
    log(f"period rows: log {len(a):,}  x2_raw {len(b):,}  repo json {len(j):,}")
    x = pd.concat([a, b, j], ignore_index=True)
    x["pid"] = x.pid.astype(np.int64)
    x["d"] = x.d.astype(str).str[:10]
    x = x.drop_duplicates(["pid", "d", "per"], keep="first")
    w = x.pivot(index=["pid", "d"], columns="per", values="m").fillna(0.0)
    w.columns = [f"m{k}" for k in w.columns]
    w["src"] = x.drop_duplicates(["pid", "d"]).set_index(["pid", "d"]).src
    return w.reset_index()


def load_players(c):
    """one row per (pid, date) from the box score: minutes, team, period minutes, early-exit proof, next team game."""
    cols = "nba_player_id::bigint pid, game_date d, matchup, min::float8 gmin"
    g = q(c, f"SELECT {cols} FROM nba_stats.player_game_log WHERE game_date>='2024-10-01' UNION ALL "
             f"SELECT {cols} FROM nba_stats.player_game_log_postseason WHERE game_date>='2024-10-01'")
    g = g.dropna(subset=["pid", "d"]).drop_duplicates(["pid", "d"])
    g["pid"] = g.pid.astype(np.int64)
    g["d"] = g.d.astype(str).str[:10]
    g["gmin"] = g.gmin.fillna(0.0)
    g["team"] = g.matchup.astype(str).str.split().str[0]
    w = load_periods(c)
    P = g.merge(w, on=["pid", "d"], how="left")
    for k in ("m1", "m2", "m3", "m4"):
        if k not in P:
            P[k] = np.nan
    have = P.m1.notna()
    P[["m1", "m2", "m3", "m4"]] = P[["m1", "m2", "m3", "m4"]].fillna(0.0)
    # a team-date counts as having second-half data only if some team-mate has minutes in Q3 and in Q4
    t = P.groupby(["team", "d"])[["m3", "m4"]].transform("sum")
    second = (t.m3 > 0) & (t.m4 > 0)
    h1, h2 = P.m1 + P.m2, P.m3 + P.m4
    played = P.gmin > 0
    # first half only: no Q3/Q4 minutes AND the first-half minutes account for the whole box-score total (so no overtime, no hole)
    P["early"] = played & have & second & (h2 == 0) & (h1 > 0) & ((P.gmin - h1).abs() <= 0.1)
    P["unknown"] = played & (~have | ~second | ((h2 == 0) & ((P.gmin - h1).abs() > 0.1)))
    # injury proxy: the player has no minutes in his team's next game
    tg = P[["team", "d"]].drop_duplicates().sort_values(["team", "d"])
    tg["nd"] = tg.groupby("team").d.shift(-1)
    P = P.merge(tg, on=["team", "d"], how="left")
    pl = set(zip(P.pid[played], P.d[played]))
    P["missed_next"] = [bool(isinstance(nd, str) and (p, nd) not in pl) for p, nd in zip(P.pid, P.nd)]
    return P


def name_index(c):
    import nba_names as NN
    nm = q(c, "SELECT player_id::bigint pid, display_name, norm_name FROM nba_ref.player_name_map")
    out = {}
    for p, d, n in zip(nm.pid, nm.display_name, nm.norm_name):
        alias = str(d or "").startswith("alias ->")
        for x in (n, None if alias else d):
            if x and NN.norm_name(x):
                out.setdefault(NN.norm_name(x), set()).add(int(p))
    for k, v in NN.NAME_OVERRIDES.items():
        if v in out:
            out.setdefault(k, set()).update(out[v])
    return out


def settle_month(L, P, names, P_ix):
    """L = x2_legs rows of one month -> status, flags, box status."""
    n = len(L)
    won = L.won.values.astype(float)
    reason = L.void_reason.astype(str).values
    box = np.full(n, "N", dtype="U1")
    box[won == 1] = "W"
    box[won == 0] = "L"
    box[reason == "push"] = "T"
    box[np.isin(reason, ["dnp", "game_not_found"])] = "V"
    st = box.copy()
    fl = np.zeros(n, dtype=np.int32)
    fl[reason == "dnp"] |= FL["dnp"]
    fl[reason == "game_not_found"] |= FL["game_not_found"]
    app = L.app.values
    fl[app == "pick6"] |= FL["app_rules_not_read"]
    prop = L["prop"].astype(str)
    is_period = prop.map({p: bool(PERIOD_RE.search(p)) for p in prop.unique()}).values

    pid = L.player_id.values.astype(float)
    d = L.d.values
    ix = np.full(n, -1)
    ok = np.isfinite(pid)
    ix[ok] = P_ix.get_indexer(pd.MultiIndex.from_arrays([pid[ok].astype(np.int64), d[ok]]))
    early = np.where(ix >= 0, P.early.values[ix], False)
    unknown = np.where(ix >= 0, P.unknown.values[ix], False)
    missed = np.where(ix >= 0, P.missed_next.values[ix], False)
    gmin = np.where(ix >= 0, P.gmin.values[ix], np.nan)

    # combo legs: two players in one name key
    combo = prop.str.contains("combo").values & ~ok
    cache = {}
    for i in np.flatnonzero(combo):
        nk, day = L.name_key.values[i], d[i]
        if (nk, day) not in cache:
            found = None
            for k in range(4, len(nk) - 3):
                a, b = names.get(nk[:k]), names.get(nk[k:])
                if not a or not b:
                    continue
                pa = [p for p in a if (p, day) in P_ix]
                pb = [p for p in b if (p, day) in P_ix]
                if len(pa) == 1 and len(pb) == 1:
                    found = (P_ix.get_loc((pa[0], day)), P_ix.get_loc((pb[0], day)))
                    break
            cache[(nk, day)] = found
        f = cache[(nk, day)]
        if f is None:
            if box[i] in ("W", "L"):
                fl[i] |= FL["combo_unresolved"]
            continue
        early[i] = P.early.values[list(f)].any()
        unknown[i] = P.unknown.values[list(f)].any()
        missed[i] = any(P.early.values[j] and P.missed_next.values[j] for j in f)
        gmin[i] = P.gmin.values[list(f)].min()

    graded = np.isin(box, ["W", "L", "T"])
    fg = ~is_period & graded
    fl[fg & early] |= FL["early_exit"]
    fl[fg & unknown] |= FL["period_data_missing"]
    fl[fg & early & missed] |= FL["missed_next_game"]
    fl[graded & (gmin < 5)] |= FL["under5min"]

    # first-half exit, MORE: PrizePicks / Sleeper / Betr void unless the line was already passed
    # (a player who never returns ends with the same stat he had at the exit, so cleared == the box-score win)
    more = L.side.values == "O"
    hit = fg & early & more & np.isin(app, REBOOT_APPS)
    fl[hit & (box == "W")] |= FL["line_cleared"]
    st[hit & (box == "L")] = "V"

    # period props with no playing time in the period(s)
    if is_period.any():
        M = P[["m1", "m2", "m3", "m4"]].values
        have = (M.sum(1) > 0)
        for p in prop[is_period].unique():
            per = periods_of(p)
            if not per:
                continue
            s = np.flatnonzero((prop.values == p) & (ix >= 0) & graded)
            s = s[have[ix[s]] & (gmin[s] > 0)]
            m = M[ix[s]]
            out = m[:, [k - 1 for k in per]].sum(1) == 0
            fl[s[out]] |= FL["period_not_played"]
            if min(per) >= 2:        # Underdog only: ruled out before the period and does not play in it
                gone = out & (m[:, min(per) - 1:].sum(1) == 0)
                st[s[gone & (app[s] == "underdog")]] = "V"
    fl[st != box] |= FL["changed"]
    return st, box, fl


# =====================================================================================================  build
def build():
    c = conn()
    P = load_players(c)
    log(f"player-games {len(P):,}")
    season = np.where(P.d < "2025-07-01", "2024-25", np.where(P.d < "2026-07-01", "2025-26", "2026-27"))
    for s in ("2024-25", "2025-26", "2026-27"):
        x = P[(season == s) & (P.gmin > 0)]
        if len(x):
            emit("coverage_player_games", season=s, played=len(x), with_period_data=int(x.src.notna().sum()), unknown=int(x.unknown.sum()),
                 early_exit=int(x.early.sum()), early_rate=float(x.early.mean()), early_missed_next=float(x.missed_next[x.early].mean()),
                 sources=x.src.value_counts().to_dict())
    P = P.reset_index(drop=True)
    P_ix = pd.MultiIndex.from_arrays([P.pid.values, P.d.values])
    names = name_index(c)
    c.execute(f"""CREATE TABLE IF NOT EXISTS {TAB} (game_date date NOT NULL, app text NOT NULL, name_key text NOT NULL, prop text NOT NULL,
                  line real NOT NULL, side text NOT NULL, status "char" NOT NULL, box_status "char" NOT NULL, flags smallint NOT NULL)""")
    c.execute(f"TRUNCATE {TAB}")
    total = 0
    for m in months(c):
        L = q(c, f"SELECT game_date d, app, name_key, prop, line, side, player_id, won, void_reason FROM nba_research.x2_legs WHERE {mrange(m)}")
        L["d"] = L.d.astype(str)
        st, box, fl = settle_month(L, P, names, P_ix)
        with c.cursor() as cur, cur.copy(f"COPY {TAB} (game_date, app, name_key, prop, line, side, status, box_status, flags) FROM STDIN") as cp:
            for row in zip(L.d.values, L.app.values, L.name_key.values, L["prop"].values, L.line.values, L.side.values, st, box, fl):
                cp.write_row((row[0], row[1], row[2], row[3], float(row[4]), row[5], str(row[6]), str(row[7]), int(row[8])))
        total += len(L)
        log(f"{m}: {len(L):,} legs, changed {int((st != box).sum()):,}")
    c.execute(f"CREATE INDEX IF NOT EXISTS x2_settle_legs_app_date ON {TAB} (app, game_date)")
    c.execute(f"ANALYZE {TAB}")
    log(f"built {total:,}")
    c.close()


def certify():
    c = conn()
    season = "CASE WHEN game_date<'2025-07-01' THEN '2024-25' WHEN game_date<'2026-07-01' THEN '2025-26' ELSE '2026-27' END"
    a = q(c, f"SELECT app, {season} season, count(*) n FROM nba_research.x2_legs GROUP BY 1,2")
    b = q(c, f"SELECT app, {season} season, count(*) n FROM {TAB} GROUP BY 1,2")
    j = a.merge(b, on=["app", "season"], how="outer", suffixes=("_legs", "_settle")).sort_values(["app", "season"])
    for r in j.itertuples(index=False):
        emit("cert_counts", app=r.app, season=r.season, x2_legs=r.n_legs, settle=r.n_settle, equal=bool(r.n_legs == r.n_settle))
    on = " AND ".join(f"l.{k}=s.{k}" for k in ("game_date", "app", "name_key", "prop", "line", "side"))
    join = c.execute(f"SELECT count(*), count(DISTINCT (l.game_date,l.app,l.name_key,l.prop,l.line,l.side)) FROM nba_research.x2_legs l JOIN {TAB} s ON {on}").fetchone()
    emit("cert_join", joined_rows=join[0], distinct_keys=join[1], settle_rows=int(b.n.sum()), legs_rows=int(a.n.sum()))
    bad = c.execute(f"""SELECT count(*) FILTER (WHERE (box_status='W') IS DISTINCT FROM COALESCE(l.won=1,false) OR (box_status='L') IS DISTINCT FROM COALESCE(l.won=0,false)),
        count(*) FILTER (WHERE status<>box_status AND (flags & {FL['early_exit'] | FL['period_not_played']})=0),
        count(*) FILTER (WHERE status<>box_status AND (status<>'V' OR NOT ((box_status='L' AND s.side='O' AND s.app IN ('prizepicks','sleeper','betr') AND (flags & {FL['early_exit']})>0)
                 OR (s.app='underdog' AND (flags & {FL['period_not_played']})>0)))),
        count(*) FILTER (WHERE status=box_status AND box_status='L' AND s.side='O' AND s.app IN ('prizepicks','sleeper','betr') AND (flags & {FL['early_exit']})>0)
        FROM nba_research.x2_legs l JOIN {TAB} s ON {on}""").fetchone()
    emit("cert_rules", box_status_differs_from_x2_legs=bad[0], changed_without_rule_flag=bad[1], changed_outside_rule_definition=bad[2], rule_applies_but_not_changed=bad[3])
    d = c.execute("""WITH a AS (SELECT DISTINCT player_id::text pid, game_date FROM nba_stats.player_period_log
            WHERE game_date>='2024-10-01' AND (min>0 OR pts+reb+ast+fga+fta>0))
        SELECT count(*), count(a.pid) FROM nba_research.x2_legs l LEFT JOIN a ON a.pid=l.player_id::text AND a.game_date=l.game_date
        WHERE l.void_reason='dnp' AND l.player_id IS NOT NULL""").fetchone()
    emit("cert_dnp", dnp_legs=d[0], dnp_legs_with_period_activity=d[1])
    g = q(c, f"""SELECT app, side, {season} season, count(*) n, count(*) FILTER (WHERE status<>box_status) changed,
        count(*) FILTER (WHERE box_status='L' AND status='V') loss_to_void, count(*) FILTER (WHERE box_status='W' AND status='V') win_to_void,
        count(*) FILTER (WHERE (flags & {FL['early_exit']})>0) early_exit, count(*) FILTER (WHERE (flags & {FL['line_cleared']})>0) cleared,
        count(*) FILTER (WHERE (flags & {FL['dnp']})>0) dnp, count(*) FILTER (WHERE status='T') tie,
        count(*) FILTER (WHERE (flags & {FL['period_data_missing']})>0) period_missing, count(*) FILTER (WHERE (flags & {FL['period_not_played']})>0) period_not_played,
        count(*) FILTER (WHERE (flags & {FL['combo_unresolved']})>0) combo_unresolved,
        count(*) FILTER (WHERE (flags & {FL['missed_next_game']})>0) early_missed_next FROM {TAB} GROUP BY 1,2,3 ORDER BY 1,2,3""")
    for r in g.to_dict("records"):
        emit("changed", **r)
    emit("size", table=TAB, bytes=c.execute(f"SELECT pg_total_relation_size('{TAB}')").fetchone()[0])
    c.close()


# =====================================================================================================  measurement
class Days:
    """per (slice) day sums of old and new returns -> ROI, hit rate, day-clustered bootstrap 95% of each and of the difference."""

    def __init__(self):
        self.acc = {}

    def add(self, key, d, y_old, y_new, be):
        """y_* : 1 win, 0 loss, nan = not a graded bet. be: per-leg break-even (return = y/be - 1)."""
        y_old, y_new, be = np.asarray(y_old, float), np.asarray(y_new, float), np.asarray(be, float)
        ok = np.isfinite(be) & (be > 0)
        f = pd.DataFrame({"d": np.asarray(d)[ok]})
        for tag, y in (("o", y_old[ok]), ("n", y_new[ok])):
            g = np.isfinite(y)
            f["c" + tag] = g.astype(float)
            f["h" + tag] = np.where(g, y, 0.0)
            f["s" + tag] = np.where(g, np.where(g, y, 0) / be[ok] - 1, 0.0)
        self.acc.setdefault(key, []).append(f.groupby("d").sum())

    def rows(self, section, names):
        rng = np.random.default_rng(11)
        for key, parts in sorted(self.acc.items()):
            t = pd.concat(parts).groupby(level=0).sum()
            a = {k: t[k].values for k in t.columns}
            if a["co"].sum() == 0:
                continue
            nd = len(t)
            ix = rng.integers(0, nd, (BOOT, nd))
            S = {k: v[ix].sum(1) for k, v in a.items()}
            with np.errstate(invalid="ignore", divide="ignore"):
                ro, rn = S["so"] / S["co"], S["sn"] / S["cn"]
                ho, hn = S["ho"] / S["co"], S["hn"] / S["cn"]
            qq = lambda v: [float(np.nanquantile(v, .025)), float(np.nanquantile(v, .975))]
            po = a["so"].sum() / a["co"].sum()
            pn = a["sn"].sum() / max(a["cn"].sum(), 1)
            emit(section, **dict(zip(names, key)), days=nd, n_old=int(a["co"].sum()), n_new=int(a["cn"].sum()),
                 hit_old=a["ho"].sum() / a["co"].sum(), hit_new=a["hn"].sum() / max(a["cn"].sum(), 1), roi_old=po, roi_new=pn, diff=pn - po,
                 roi_old_lo=qq(ro)[0], roi_old_hi=qq(ro)[1], roi_new_lo=qq(rn)[0], roi_new_hi=qq(rn)[1],
                 diff_lo=qq(rn - ro)[0], diff_hi=qq(rn - ro)[1], hit_old_lo=qq(ho)[0], hit_old_hi=qq(ho)[1], hit_new_lo=qq(hn)[0], hit_new_hi=qq(hn)[1])


def y_of(status):
    return np.where(status == "W", 1.0, np.where(status == "L", 0.0, np.nan))


def season_of(d):
    return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))


def flat_be(app, mult):
    """per-leg break-even: PrizePicks / Betr 3-pick power, Underdog 3-pick standard / modifier, decimal price elsewhere; Pick6 0.56."""
    m = np.where(np.isfinite(mult) & (mult > 0), mult, np.nan)
    p3 = 6 ** (-1 / 3)
    u3 = 6.5 ** (-1 / 3)
    return np.select([app == "prizepicks", app == "betr", app == "underdog", app == "pick6"],
                     [np.full(len(app), p3), np.full(len(app), p3), u3 / np.where(np.isfinite(m), m, 1.0), .56 / np.where(np.isfinite(m), m, 1.0)],
                     1 / m)


def measure():
    import research_x2_final as F
    import research_x2_newmkt as NM
    import research_x2_slipsim as SS
    c = conn()
    B = F.load_base(c, "game_date BETWEEN '2024-10-01' AND '2026-12-31'")
    log(f"base {len(B['t'])}")
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params' ORDER BY data->>'month'")
        PARS = {r[0]["month"]: r[0] for r in cur.fetchall()}
    hist = q(c, "SELECT DISTINCT app, prop FROM nba_research.x2_legs WHERE game_date<'2026-07-01'")
    flat, sel = Days(), Days()
    pools = {"PP_LESS_top20_slipsim_halfpoint": [], "PP_LESS_top20_slipsim_alllines": [], "PP_LESS_top20_baseline": [], "PP_MORE_top20_baseline": []}
    for m in months(c):
        raw = q(c, "SELECT game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, playable, mult, mult_src, mult_model, "
                   f"p_mkt, n_books, won, void, void_reason, stat_actual, game_id, team, opp FROM nba_research.x2_legs WHERE {mrange(m)}")
        s = q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, status::text status, flags FROM {TAB} WHERE {mrange(m)}")
        raw["d"], s["d"] = raw.d.astype(str), s.d.astype(str)
        k = ["d", "app", "nk", "prop", "line", "side"]
        raw = raw.merge(s, on=k, how="left", validate="one_to_one")
        assert raw.status.notna().all(), "settle row missing"
        playable = ~raw.playable.astype(str).isin(["f", "False", "false"])
        raw["yo"] = raw.won.astype(float)
        raw["yn"] = y_of(raw.status.values)
        raw["season"] = season_of(raw.d.values)
        # ---- (a) flat: all regular legs
        a = raw[playable & (raw["lt"] == "regular") & ~raw.is_alt.astype(str).isin(["t", "True", "true"])]
        be = flat_be(a.app.values, a.mult.values.astype(float))
        for (app, side, se), ix in a.groupby(["app", "side", "season"]).indices.items():
            g = a.iloc[ix]
            flat.add((app, "MORE" if side == "O" else "LESS", se), g.d.values, g.yo.values, g.yn.values, be[ix])
        # ---- the scored frame (same code as research_x2_final / newmkt / slipsim)
        legs = raw[playable & (raw["lt"] != "promo")].sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
        use = m if m in PARS else max(PARS)
        L = F.build(legs, B, PARS[use]["phid"])
        if m in PARS:
            hp, _, _ = F.final_of(L, F.deser(PARS[m]["c"]), F.deser(PARS[m]["r"]), PARS[m]["design"])
        else:
            hp = np.full(len(L), np.nan)
        L["hp"] = hp
        E = NM.prepare(L.copy(), hist)

        def add_sel(name, T):
            for se, g in T.groupby("season"):
                sel.add((name, se, "official"), g.d.values, g.yo.values, g.yn.values, g.be.values)
                five = (g["flags"].values & FL["under5min"]) > 0
                sel.add((name, se, "official+under5min_void"), g.d.values, g.yo.values, np.where(five, np.nan, g.yn.values), g.be.values)

        def top(S, key, n):
            S = S[np.isfinite(S[key])]
            S = S.sort_values(["d", key, "nk", "line"], ascending=[True, False, True, True], kind="stable").drop_duplicates(["d", "nk"])
            return S[S.groupby("d").cumcount() < n]
        e_be = F.breakevens(L)
        L["be"] = e_be
        L["score"] = L.hp / L.be - 1
        L["base"] = np.where(L.side == "O", L.p_adj, 1 - L.p_adj)
        pp = L[(L.app == "prizepicks") & (L.ltype == "regular") & np.isfinite(L.be)]
        for n in (10, 20):
            add_sel(f"PP LESS top{n} baseline", top(pp[pp.side == "U"], "base", n))
        T = top(pp[pp.side == "U"], "base", 20)
        pools["PP_LESS_top20_baseline"].append(T)
        pools["PP_MORE_top20_baseline"].append(top(pp[pp.side == "O"], "base", 20))
        add_sel("PP MORE top20 baseline (extra)", pools["PP_MORE_top20_baseline"][-1])
        add_sel("Betr LESS top5 finalHP", top(L[(L.app == "betr") & (L.ltype == "regular") & (L.side == "U") & np.isfinite(L.be)], "hp", 5))
        add_sel("Betr MORE top5 finalHP (extra)", top(L[(L.app == "betr") & (L.ltype == "regular") & (L.side == "O") & np.isfinite(L.be)], "hp", 5))
        ud = L[(L.app == "underdog") & (L.side == "U") & L.ltype.isin(["regular", "higher", "lower"]) & np.isfinite(L.be)]
        add_sel("UD LESS top15 finalscore", top(ud, "score", 15))
        for label, name in (("pooled defense unpriced LESS top10 (R23)", "pooled_defense_unpriced_under"), ("PP newmkt MORE top5 (R25)", "pp_newmkt_over")):
            r = next(x for x in NM.RULES if x["name"] == name)
            _, T = NM.apply_rule(E, r)
            if len(T):
                add_sel(label, T.assign(season=season_of(T.d.values)))
        _, T = NM.apply_rule(E, dict(app="pooled", side="U", filt="defense", rank="ev", N=10))
        if len(T):
            add_sel("pooled defense all LESS top10", T.assign(season=season_of(T.d.values)))
        # slipsim primary band: score ranked PrizePicks regular LESS (half-point only, and all lines)
        band = pp[(pp.side == "U") & np.isfinite(pp.score) & np.isfinite(pp.hp)]
        half = band[((band.line.astype(float) % 1) - .5).abs() < 1e-6]
        if m in PARS:
            pools["PP_LESS_top20_slipsim_halfpoint"].append(top(half, "score", 20))
            pools["PP_LESS_top20_slipsim_alllines"].append(top(band, "score", 20))
        log(f"{m}: scored {len(L):,}")
    flat.rows("flat", ["app", "side", "season"])
    sel.rows("selection", ["selection", "season", "variant"])
    save(c)
    slips(c, pools, SS)
    c.close()


# slipsim's own composition per structure (the best-on-2025-26 composition printed in X2_SLIPSIM_R1 for PP_ALL20)
COMP = {("power", 2): "spread", ("power", 3): "spread", ("power", 4): "chunk", ("power", 5): "chunk", ("power", 6): "hilo",
        ("flex", 2): "spread", ("flex", 3): "spread", ("flex", 4): "chunk", ("flex", 5): "chunk", ("flex", 6): "hilo"}


def slips(c, pools, SS):
    rng = np.random.default_rng(7)
    for name, parts in pools.items():
        T = pd.concat(parts, ignore_index=True)
        T = T[T.status != "N"].reset_index(drop=True)
        team = T.team.fillna("").astype(str)
        team = np.where(team == "", "x" + T.nk.astype(str), team)
        pair = np.array(["-".join(sorted((t, str(o)))) for t, o in zip(team, T.opp.fillna(""))])
        game = np.where(T.game_id.notna(), T.game_id.astype(str), pair)
        status = T.status.values
        box = np.where(np.isfinite(T.yo.values), np.where(T.yo.values == 1, "hit", "miss"), "void")
        for se in ("2024-25", "2025-26", "2026-27"):
            days = sorted(T.d[T.season == se].unique())
            if not days:
                continue
            order = {d: list(g.index) for d, g in T[T.season == se].groupby("d", sort=True)}
            emit("slip_pool", pool=name, season=se, legs=int((T.season == se).sum()), days=len(days),
                 voids=int(((T.season == se) & (T.status == "V")).sum()), ties=int(((T.season == se) & (T.status == "T")).sum()),
                 hit=float(np.nanmean(T.yn[T.season == se])))
            for (s, n), comp in COMP.items():
                P = {k: np.zeros(len(days)) for k in ("old", "new", "drop", "cnt", "cntd")}
                diff = 0
                nvoid = 0
                for i, d in enumerate(days):
                    for sl in SS.compose(order[d], n, comp, game):
                        legs = [{"line_type": "standard", "mult": 1.0, "side": "less" if T.side.iat[j] == "U" else "more", "game_id": game[j],
                                 "team": team[j], "player": T.nk.iat[j], "status": status[j]} for j in sl]
                        old = PR.slip_payout("prizepicks", s, legs, [box[j] for j in sl], mode="conservative")
                        new = settle_slip("prizepicks", s, legs)
                        P["old"][i] += old - 1
                        P["new"][i] += new - 1
                        P["cnt"][i] += 1
                        diff += abs(old - new) > 1e-9
                        if all(status[j] in ("W", "L") for j in sl):
                            P["drop"][i] += new - 1
                            P["cntd"][i] += 1
                        else:
                            nvoid += 1
                ix = rng.integers(0, len(days), (BOOT, len(days)))
                S = {k: v[ix].sum(1) for k, v in P.items()}
                q_ = lambda v: [float(np.nanquantile(v, .025)), float(np.nanquantile(v, .975))]
                n_ = P["cnt"].sum()
                ro, rn, rd = S["old"] / S["cnt"], S["new"] / S["cnt"], S["drop"] / S["cntd"]
                emit("slip", pool=name, season=se, struct=f"{s}{n}", comp=comp, slips=int(n_), slips_with_void_or_tie=nvoid,
                     slips_paid_differently=int(diff), roi_old=P["old"].sum() / n_, roi_new=P["new"].sum() / n_,
                     roi_dropped=P["drop"].sum() / max(P["cntd"].sum(), 1), diff=(P["new"].sum() - P["old"].sum()) / n_,
                     old_lo=q_(ro)[0], old_hi=q_(ro)[1], new_lo=q_(rn)[0], new_hi=q_(rn)[1], diff_lo=q_(rn - ro)[0], diff_hi=q_(rn - ro)[1],
                     dropped_lo=q_(rd)[0], dropped_hi=q_(rd)[1])
        log(f"slips {name}")


# =====================================================================================================  whole vs half lines (MODE=lines)
LTAB = "nba_research.x2_settle_lines"
EV_STRUCTS = (("power", 2), ("power", 3), ("power", 5), ("flex", 4))


def is_whole(line):
    v = np.asarray(line, float)
    return np.abs(v - np.round(v)) < 1e-6


def ev_table(app, s, n, mult):
    """T[w, t] = payout of an n-leg slip with w wins, t ties (rest losses), legs on different teams, under settle_slip."""
    app2 = "fliff" if app == "fliff" else app
    st = {"fliff": "max", "fliff_sb": "max"}.get(app, s)
    if app in ("fliff", "fliff_sb") and s == "flex":
        return None
    T = np.zeros((n + 1, n + 1))
    for w in range(n + 1):
        for t in range(n + 1 - w):
            stat = "W" * w + "T" * t + "L" * (n - w - t)
            legs = [{"status": x, "team": "T%d" % i, "game_id": "g%d" % i, "side": "more", "line_type": "standard", "player": "p%d" % i,
                     "mult": mult} for i, x in enumerate(stat)]
            T[w, t] = settle_slip(app2, st, legs)
    return T


def ev_of(T, w, t):
    """expected payout - 1 for iid legs with win rate w, tie rate t (arrays allowed)."""
    n = T.shape[0] - 1
    l = np.clip(1 - w - t, 0, 1)
    out = 0.0
    for a in range(n + 1):
        for b in range(n + 1 - a):
            out = out + math.factorial(n) // (math.factorial(a) * math.factorial(b) * math.factorial(n - a - b)) * w ** a * t ** b * l ** (n - a - b) * T[a, b]
    return out - 1


def line_rows(section, F_, keys):
    """F_: one row per leg with cols keys + d, W, L, T (0/1), be, mult."""
    rng = np.random.default_rng(13)
    for key, g in F_.groupby(keys, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        app = g.app.iloc[0]
        g = g.assign(rw=np.where(g.W == 1, 1 / g.be, 0.0), k=g.W + g.L, sdrop=np.where(g.W == 1, 1 / g.be - 1, np.where(g.L == 1, -1.0, 0.0)))
        day = g.groupby("d")[["W", "L", "T", "k", "sdrop", "rw"]].sum()
        n = len(g)
        ix = rng.integers(0, len(day), (BOOT, len(day)))
        S = {c_: day[c_].values[ix].sum(1) for c_ in day.columns}
        ci = lambda v: [float(np.nanquantile(v, .025)), float(np.nanquantile(v, .975))]
        W, L_, T_ = g.W.sum(), g.L.sum(), g["T"].sum()
        with np.errstate(invalid="ignore", divide="ignore"):
            drop = S["sdrop"] / S["k"]
        r = dict(zip(keys, key))
        r.update(n=n, days=len(day), win=W / n, loss=L_ / n, tie=T_ / n, hit_ex_tie=W / max(W + L_, 1),
                 roi_drop=g.sdrop.sum() / max(g.k.sum(), 1), roi_drop_lo=ci(drop)[0], roi_drop_hi=ci(drop)[1], roi_tie_as_loss=g.rw.sum() / n - 1)
        price = float(np.nanmean(g.mult.values)) if app in ("underdog", "sleeper", "fliff", "fliff_sb") else 1.0
        if not np.isfinite(price):
            price = 1.0
        for s, k in EV_STRUCTS:
            if app == "pick6":
                continue
            Tb = ev_table(app, s, k, price)
            if Tb is None:
                continue
            r[f"slip_{s}{k}"] = float(ev_of(Tb, W / n, T_ / n))
            if (s, k) == ("power", 3):
                v = ev_of(Tb, S["W"] / (S["W"] + S["L"] + S["T"]), S["T"] / (S["W"] + S["L"] + S["T"]))
                r["slip_power3_lo"], r["slip_power3_hi"] = ci(v)
        emit(section, **r)


def as_legs(T, app, label):
    st = T.status.values
    return pd.DataFrame({"sel": label, "app": app, "season": T.season.values, "d": T.d.values, "whole": np.where(is_whole(T.line.values), "whole", "half"),
                         "prop": T["prop"].values, "W": (st == "W").astype(float), "L": (st == "L").astype(float), "T": (st == "T").astype(float),
                         "be": T.be.values.astype(float), "mult": T.mult.values.astype(float)})


def lines_analysis():
    import research_x2_final as F
    import research_x2_newmkt as NM
    import research_x2_slipsim as SS
    c = conn()
    B = F.load_base(c, "game_date BETWEEN '2024-10-01' AND '2026-12-31'")
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params' ORDER BY data->>'month'")
        PARS = {r[0]["month"]: r[0] for r in cur.fetchall()}
    hist = q(c, "SELECT DISTINCT app, prop FROM nba_research.x2_legs WHERE game_date<'2026-07-01'")
    REG, SEL, GAP, RANK = [], [], [], []
    pools = {"PP_LESS_top20_baseline_halfrefill": [], "PP_LESS_top20_slipsim_wholeonly": []}
    for m in months(c):
        raw = q(c, "SELECT game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, playable, mult, mult_src, mult_model, "
                   f"p_mkt, n_books, won, void, void_reason, stat_actual, game_id, team, opp FROM nba_research.x2_legs WHERE {mrange(m)}")
        s = q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, status::text status, flags FROM {TAB} WHERE {mrange(m)}")
        raw["d"], s["d"] = raw.d.astype(str), s.d.astype(str)
        raw = raw.merge(s, on=["d", "app", "nk", "prop", "line", "side"], how="left", validate="one_to_one")
        playable = ~raw.playable.astype(str).isin(["f", "False", "false"])
        raw["yo"], raw["yn"] = raw.won.astype(float), y_of(raw.status.values)
        raw["season"] = season_of(raw.d.values)
        reg = raw[playable & (raw["lt"] == "regular") & ~raw.is_alt.astype(str).isin(["t", "True", "true"])].reset_index(drop=True)
        reg["be"] = flat_be(reg.app.values, reg.mult.values.astype(float))
        x = as_legs(reg[reg.status.isin(["W", "L", "T"]) & (reg.be > 0)], None, "")
        g_ = reg[reg.status.isin(["W", "L", "T"]) & (reg.be > 0)]
        x["app"], x["side"] = g_.app.values, np.where(g_.side.values == "O", "MORE", "LESS")
        x["mult"] = x["mult"].where(np.isfinite(x["mult"]), np.nan)
        REG.append(x.drop(columns=["sel"]))
        # line-setting: each app's regular line against the median of the OTHER apps' regular lines, same player-prop-day
        u = reg[reg.side == "U"].drop_duplicates(["app", "d", "nk", "prop"])[["app", "d", "nk", "prop", "line", "season", "status"]]
        for app in u.app.unique():
            oth = u[(u.app != app) & u.app.isin(["underdog", "betr", "sleeper", "prizepicks"])].groupby(["d", "nk", "prop"]).line.median().rename("oline")
            j = u[u.app == app].join(oth, on=["d", "nk", "prop"], how="inner")
            if len(j):
                gp = j.line.values.astype(float) - j.oline.values.astype(float)
                GAP.append(pd.DataFrame({"app": app, "season": j.season.values, "whole": np.where(is_whole(j.line), "whole", "half"), "gap": gp,
                                         "above": (gp > 1e-6).astype(float), "below": (gp < -1e-6).astype(float)}))
        legs = raw[playable & (raw["lt"] != "promo")].sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
        L = F.build(legs, B, PARS[m if m in PARS else max(PARS)]["phid"])
        L["hp"] = F.final_of(L, F.deser(PARS[m]["c"]), F.deser(PARS[m]["r"]), PARS[m]["design"])[0] if m in PARS else np.nan
        L["be"] = F.breakevens(L)
        L["score"] = L.hp / L.be - 1
        L["base"] = np.where(L.side == "O", L.p_adj, 1 - L.p_adj)

        def top(S, key, n):
            S = S[np.isfinite(S[key])]
            S = S.sort_values(["d", key, "nk", "line"], ascending=[True, False, True, True], kind="stable").drop_duplicates(["d", "nk"])
            return S[S.groupby("d").cumcount() < n]
        for half_only in (False, True):
            suf = " |half-line refill" if half_only else ""
            Lx = L[~is_whole(L.line)] if half_only else L
            E = NM.prepare(L.copy(), hist)
            if half_only:
                E = E[~is_whole(E.line)]
            reg_ = lambda app, side: Lx[(Lx.app == app) & (Lx.ltype == "regular") & (Lx.side == side) & np.isfinite(Lx.be)]
            picks = [("PP LESS top10 baseline", "prizepicks", top(reg_("prizepicks", "U"), "base", 10)),
                     ("PP LESS top20 baseline", "prizepicks", top(reg_("prizepicks", "U"), "base", 20)),
                     ("PP MORE top20 baseline (extra)", "prizepicks", top(reg_("prizepicks", "O"), "base", 20)),
                     ("Betr LESS top5 finalHP", "betr", top(reg_("betr", "U"), "hp", 5)),
                     ("UD LESS top15 finalscore", "underdog", top(Lx[(Lx.app == "underdog") & (Lx.side == "U") & Lx.ltype.isin(["regular", "higher", "lower"]) & np.isfinite(Lx.be)], "score", 15))]
            for label, app, name in (("pooled defense unpriced LESS top10 (R23)", "betr", "pooled_defense_unpriced_under"), ("PP newmkt MORE top5 (R25)", "prizepicks", "pp_newmkt_over")):
                r = next(z for z in NM.RULES if z["name"] == name)
                _, T = NM.apply_rule(E, r)
                picks.append((label, app, T.assign(season=season_of(T.d.values)) if len(T) else T))
            _, T = NM.apply_rule(E, dict(app="pooled", side="U", filt="defense", rank="ev", N=10))
            picks.append(("pooled defense all LESS top10", "betr", T.assign(season=season_of(T.d.values)) if len(T) else T))
            for label, app, T in picks:
                if len(T):
                    z = as_legs(T[T.status.isin(["W", "L", "T"])], app, label + suf)
                    SEL.append(z)
            if half_only:
                pools["PP_LESS_top20_baseline_halfrefill"].append(picks[1][2])
            elif m in PARS:
                pp = reg_("prizepicks", "U")
                pp = pp[np.isfinite(pp.hp)]
                pools["PP_LESS_top20_slipsim_wholeonly"].append(top(pp[is_whole(pp.line)], "score", 20))
        # does the baseline ranking prefer whole lines: eligible PrizePicks / Betr / Underdog regular LESS vs its top 20
        for app in ("prizepicks", "betr", "underdog"):
            el = L[(L.app == app) & (L.ltype == "regular") & (L.side == "U") & np.isfinite(L.base)]
            tp = top(el, "base", 20)
            for name, S in (("eligible", el), ("top20", tp)):
                if len(S):
                    RANK.append(pd.DataFrame({"app": app, "set": name, "season": S.season.values, "prop": S["prop"].values,
                                              "whole": np.where(is_whole(S.line), "whole", "half"), "base": S.base.values.astype(float),
                                              "W": (S.status.values == "W").astype(float), "L": (S.status.values == "L").astype(float),
                                              "T": (S.status.values == "T").astype(float), "priced": S.p_mkt.notna().values.astype(float)}))
        log(f"lines {m}")
    REG = pd.concat(REG, ignore_index=True)
    line_rows("lines_all", REG, ["app", "side", "season", "whole"])
    SEL = pd.concat(SEL, ignore_index=True)
    SEL["sel_app"] = SEL.app
    line_rows("lines_sel", SEL, ["sel", "season", "whole"])
    line_rows("lines_sel_total", SEL, ["sel", "season"])
    for key, g in REG.groupby(["app", "side", "season", "prop"]):
        w, h = g[g.whole == "whole"], g[g.whole == "half"]
        if len(w) >= 300 and len(h) >= 300:
            emit("lines_prop", app=key[0], side=key[1], season=key[2], prop=key[3], n_whole=len(w), n_half=len(h), whole_win=w.W.mean(), whole_tie=w["T"].mean(),
                 whole_hit_ex_tie=w.W.sum() / (w.W.sum() + w.L.sum()), half_hit=h.W.sum() / (h.W.sum() + h.L.sum()))
    # prop-matched summary (weights = whole-line n per prop): win = Under at line-0.5, win+tie = Under at line+0.5
    for key, g in REG.groupby(["app", "side", "season"]):
        acc = np.zeros(5)
        for _, p in g.groupby("prop"):
            w, h = p[p.whole == "whole"], p[p.whole == "half"]
            if len(w) >= 50 and len(h) >= 50:
                acc += len(w) * np.array([w.W.mean(), w.W.sum() / max(w.W.sum() + w.L.sum(), 1), w.W.mean() + w["T"].mean(), h.W.sum() / max(h.W.sum() + h.L.sum(), 1), 1])
        if acc[4] == 0:
            continue
        nw = int((g.whole == "whole").sum())
        emit("lines_matched", app=key[0], side=key[1], season=key[2], whole_n=nw, whole_win_only=acc[0] / acc[4], whole_hit_ex_tie=acc[1] / acc[4],
             whole_win_plus_tie=acc[2] / acc[4], half_hit_same_props=acc[3] / acc[4])
    if GAP:
        G_ = pd.concat(GAP, ignore_index=True)
        for key, g in G_.groupby(["app", "season", "whole"]):
            emit("lines_gap", app=key[0], season=key[1], whole=key[2], n=len(g), mean_gap=g.gap.mean(), share_above_others=g.above.mean(), share_below_others=g.below.mean())
    R_ = pd.concat(RANK, ignore_index=True)
    for key, g in R_.groupby(["app", "set", "season", "whole"]):
        tot = len(R_[(R_.app == key[0]) & (R_["set"] == key[1]) & (R_.season == key[2])])
        k = g.W.sum() + g.L.sum()
        emit("lines_rank", app=key[0], set=key[1], season=key[2], whole=key[3], n=len(g), share=len(g) / tot, mean_base_pred=g.base.mean(),
             hit_ex_tie=g.W.sum() / max(k, 1), tie=g["T"].sum() / max(k + g["T"].sum(), 1), priced_share=g.priced.mean())
    for key, g in R_[R_.app == "prizepicks"].groupby(["set", "season", "prop"]):
        if key[0] == "top20" and len(g) >= 100:
            emit("lines_rank_prop", set=key[0], season=key[1], prop=key[2], n=len(g), whole_share=(g.whole == "whole").mean(), base=g.base.mean(),
                 hit_ex_tie=g.W.sum() / max(g.W.sum() + g.L.sum(), 1))
    slips(c, {k: v for k, v in pools.items() if v}, SS)
    c.execute(f"CREATE TABLE IF NOT EXISTS {LTAB} (section text, row_no int, data jsonb)")
    c.execute(f"DELETE FROM {LTAB}")
    with c.cursor() as cur, cur.copy(f"COPY {LTAB} FROM STDIN") as cp:
        for r in OUT:
            cp.write_row(r)
    c.close()


def save(c):
    c.execute(f"CREATE TABLE IF NOT EXISTS {OUTTAB} (section text, row_no int, data jsonb)")
    c.execute(f"DELETE FROM {OUTTAB}")
    with c.cursor() as cur, cur.copy(f"COPY {OUTTAB} FROM STDIN") as cp:
        for r in OUT:
            cp.write_row(r)


def main():
    if MODE == "lines":
        lines_analysis()
        log("done")
        return
    _, bad = run_tests(verbose=True)
    assert not bad, "unit tests failed"
    emit("unit_tests", cases=len(unit_cases()), failed=len(bad))
    if MODE == "test":
        return
    if MODE in ("all", "build"):
        build()
        certify()
        c = conn()
        save(c)
        c.close()
    if MODE in ("all", "measure"):
        if MODE == "measure":       # keep the certification rows of the earlier build
            c = conn()
            if c.execute(f"SELECT to_regclass('{OUTTAB}') IS NOT NULL").fetchone()[0]:
                for sec, no, data in c.execute(f"SELECT section, row_no, data::text FROM {OUTTAB} WHERE section IN "
                                               "('cert_counts','cert_join','cert_rules','cert_dnp','changed','coverage_player_games','size') ORDER BY row_no").fetchall():
                    OUT.append((sec, len(OUT), data))
            c.close()
        measure()
        c = conn()
        save(c)
        c.close()
    log("done")


if __name__ == "__main__":
    main()
