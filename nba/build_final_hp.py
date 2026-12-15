#!/usr/bin/env python3
"""
FINAL CALCULATION ENGINE — baseline HP -> FINAL HP -> SCORE -> CONFIDENCE.

Until now the pieces existed and nothing consumed them: nba_score.ladder_calibration (+0.0068 log-loss,
measured out-of-sample) sat unused, nba_score.scenario_realised was stored but never joined, and score
and confidence did not exist in any form. This is the layer that produces the number the owner actually
asked for - sharp leg by leg, band by band, day by day, player by player, prop by prop, variation by
variation, direction by direction.

THE CHAIN, in order, each step measured before it was allowed in:

  1. BASELINE HP            nba_score.baseline_history - 19.34M rows, every prop x rung x direction x
                            day, both seasons. Already carries the blowout mixture on the real market
                            spread and the market-implied matchup factors.
  2. SCENARIO SELECTION     for games with pre-game uncertainty, the realised availability branch
                            (nba_score.scenario_realised). In production phase 2 enumerates and phase 3
                            selects; in replay the realised branch IS the selection. Legs whose game had
                            uncertainty are flagged so confidence can carry that.
  3. CALIBRATION CORRECTION nba_score.ladder_calibration - a log-odds shift per (prop, phase, band,
                            side), fitted on the TRAIN season and applied to the other. This is the only
                            step that measurably beat the certified baseline out-of-sample.
  4. FINAL HP               the calibrated probability. This is what everything downstream reads.
  5. SCORE                  ranking value = edge over what the board requires. Not the probability:
                            a 92% leg at a line everyone else also prices at 92% has no edge, while a
                            64% leg the board needs 57% for does. score = final_hp - breakeven(tier),
                            scaled, with the market's own de-vigged view (rung_market) as a sanity term.
  6. CONFIDENCE             how much to trust THIS leg's number, from measured reliability only:
                              prop tier      certified / penalized (prop_reliability_audit)
                              band gap       the |actual - predicted| for this cell (tier_band_calibration)
                              sample depth   n behind the calibration cell
                              scenario risk  did this game have unresolved availability
                            Confidence NEVER inflates a probability - it gates and ranks.

Env: DATABASE_URL, FE_SEASONS, FE_PROPS (blank = all), FE_WRITE (1 = write nba_score.final_hp)
"""
import json
import os
import sys
import urllib.request
from collections import defaultdict

import numpy as np
import pandas as pd
import psycopg

sys.path.insert(0, "nba")
from nba_names import norm_name  # noqa: E402

RAW = "https://raw.githubusercontent.com/Rodantmat/Alphadog/main/nba/data/"
# measured break-even by PrizePicks structure (config prizepicks_goblin_demon_tier_spec)
BREAKEVEN = {"standard": 0.560, "goblin": 0.560, "demon": 0.560}
PENALIZED = {"fantasy_score": 0.003, "double_double": 0.004, "oreb": 0.001}   # derived, fact 80
ROLE_RANK = {"IRON_MAN": 1.0, "HIGH_USAGE_STARTER": 0.97, "STARTER": 0.93,
             "ROTATION": 0.85, "BENCH": 0.70, "FRINGE": 0.50}


def phase_of(dt):
    m, day = dt.month, dt.day
    if m in (10, 11):
        return "1_oct_nov"
    if m == 12 or m == 1 or (m == 2 and day < 15):
        return "2_dec_asb"
    if (m == 2 and day >= 15) or (m == 3 and day < 16):
        return "3_post_asb"
    return "4_push"


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -20, 20)))


# SCORE / EDGE - the production formula (see main(): confidence acts around a NEUTRAL point; above it the score is lifted
# toward 100, below it pulled down). Module level so every producer of a final HP uses the identical arithmetic.
CONF_NEUTRAL = 0.85
SCORE_LIFT = 0.50     # up to half the remaining headroom to 100
SCORE_DROP = 0.35     # up to 35% off when the data is thin


def score_and_edge(final_hp, confidence):
    hp100 = final_hp * 100.0
    if os.environ.get("FE_SCORE_MODE") == "pure":
        # cmap3 certification (2026-12-04): confidence carries no directional information beyond calibrated final_hp (signed residual
        # unpredictable out of sample, calibration within about 1 pt per p bin) - the score is final_hp itself, confidence stays diagnostic.
        return np.round(np.clip(hp100, 0, 100), 2), np.round((final_hp - BREAKEVEN["standard"]) * 100.0, 2)
    cdev = (confidence - CONF_NEUTRAL) / (1.0 - CONF_NEUTRAL)   # +1 at 1.0, -ve below
    lift = np.clip(cdev, 0, 1) * SCORE_LIFT
    drop = np.clip(-cdev, 0, 1) * SCORE_DROP
    score = np.round(np.clip(hp100 + (100.0 - hp100) * lift - hp100 * drop, 0, 100), 2)
    edge = np.round((final_hp - BREAKEVEN["standard"]) * 100.0, 2)
    return score, edge


def conf_cutpoints(conn, fe_date, seasons):
    """Equal-mass tier cutpoints (25 / 50 / 75%) of the leg confidence of every final_hp leg OUTSIDE the slice being rebuilt -
    exactly percentile_cont(ARRAY[0.25,0.50,0.75]) WITHIN GROUP (ORDER BY confidence) over that population, computed from
    (value, count) pairs: Postgres' float8 rule first + (second - first) x proportion at position p x (N - 1). None if empty.
    (2026-10-20: the SQL form sorted 7.8M legs, 20-28 s of every P3; audit_conf_cutpoints.py proves the two equal.)"""
    vc = conn.execute("""SELECT confidence::float8, count(*) FROM nba_score.final_hp
                         WHERE confidence IS NOT NULL
                           AND (CASE WHEN %(d)s <> '' THEN game_date <> NULLIF(%(d)s, '')::date
                                     ELSE NOT (season = ANY(%(s)s)) END)
                         GROUP BY 1 ORDER BY 1""", {"d": fe_date or "", "s": list(seasons or [])}).fetchall()
    if not vc:
        return None
    vals = [float(v) for v, _ in vc]
    ends = np.cumsum([int(c) for _, c in vc])
    n_all = int(ends[-1])

    def at(i):
        return vals[int(np.searchsorted(ends, i, side="right"))]
    out = []
    for p in (0.25, 0.50, 0.75):
        pos = p * (n_all - 1)
        f = int(np.floor(pos))
        fr = pos - f
        a = at(f)
        out.append(a + (at(min(f + 1, n_all - 1)) - a) * fr if fr > 0 else a)
    return out


def main():
    # SEASONS (fixed 2026-09-23, same class as T23-2). Was a hardcoded "2025-26" default: once this
    # script is owned by P2 that would have rebuilt last season's final_hp every night and never the
    # live one. active_stats_season() is the shared helper and honours an NBA_SEASON override.
    env_seasons = os.environ.get("FE_SEASONS", "").strip()
    _fe_date = os.environ.get("FE_DATE", "").strip()
    if env_seasons:
        seasons = [s.strip() for s in env_seasons.split(",")]
    elif _fe_date:
        # A SLATE BUILD USES THE SLATE'S SEASON (2026-09-25). The daily loader labels the slate with the
        # season its DATE belongs to (current_season). active_stats_season() answers "which season has
        # game data", which on opening morning (P2 at 08:45 PT, no 2026-27 game played yet) is still
        # 2025-26 - so this read would have asked for season 2025-26 on game_date 2026-10-20, found
        # nothing, and the certifier's "final_hp built for today" would have gone red on night one.
        sys.path.insert(0, "nba")
        from nba_season import current_season
        from datetime import date as _date
        seasons = [current_season(_date.fromisoformat(_fe_date))]
    else:
        sys.path.insert(0, "nba")
        from nba_season import active_stats_season
        seasons = [active_stats_season()]
    props = [p.strip() for p in os.environ.get("FE_PROPS", "").split(",")
             if p.strip() and p.strip().upper() != "ALL"]
    write = os.environ.get("FE_WRITE", "0") == "1"
    # FE_DATE scopes the run to ONE slate. P3 sets it so the afternoon pipeline rescores only today's
    # legs (seconds) instead of all 38.7M (~90 minutes). Blank = every date, which is what the
    # two-season replications use.
    FE_DATE = (os.environ.get("FE_DATE") or "").strip()
    # FE_POSTSEASON=1 (strategy §31w P-4): price ONLY play-in / playoff game ids and replace ONLY those rows; every
    # regular-season row of the season stays exactly as certified (the deletes below carry the same game-id scope).
    FE_POSTSEASON = os.environ.get("FE_POSTSEASON", "0") == "1"
    _PS = " AND (game_id LIKE '004%%' OR game_id LIKE '005%%')" if FE_POSTSEASON else ""
    if FE_POSTSEASON:
        print("scoped to POSTSEASON game ids (004/005) only", flush=True)
    if FE_DATE:
        print(f"scoped to slate {FE_DATE}", flush=True)
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    conn.execute("SET statement_timeout = 0")

    # 🔴 BOARD-SCOPED (owner decision 2026-09-24, and the documented design: NBA_SYSTEM_DESIGN.md §4
    # "P3 IS BOARD-SCOPED... not the internal +/-10 ladder for rungs nobody offers"). This builder used
    # to write the FULL ladder - every rung for every player x 30 props, ~226k rows a slate - under the
    # scoring engine's name. Measured on 2026-04-10: 226,714 rows, of which 14,572 (6.4%) were ever on
    # a board. The other 93.6% can never be graded (board_outcomes holds board legs only), so the as-of
    # calibration and the confidence refit - the only two readers - never touched them, and the daily
    # scorer reads baseline_history, not this table. They were stored, never used, and cost ~10 GB.
    # The baseline stays full-spectrum on purpose: it is the lookup range for lines not yet posted.
    # This table is what the engine SAID about lines that EXISTED, and only those.
    # Keys come from board_snapshots (every app, every label) mapped through the scorer's own
    # MARKET_TO_PROP so there is one market-key vocabulary, and through nba_ref.player_name_map the
    # same way score_board_legs and build_asof_calibration resolve names.
    sys.path.insert(0, "nba")
    from score_board_legs import MARKET_TO_PROP
    _pairs = ",".join("(%s,%s)" for _ in MARKET_TO_PROP)
    _flat = [x for mk, pr in MARKET_TO_PROP.items() for x in (mk, pr)]
    _date_clause = "AND b.game_date = %s" if FE_DATE else ""
    _date_clause_u = "AND u.game_date = %s" if FE_DATE else ""
    _params = _flat + ([FE_DATE] if FE_DATE else []) + ([FE_DATE] if FE_DATE else [])
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS _fe_board_keys")
        # THE BOARD, from nba_market.board_rung_keys (2026-09-25): real boards UNION derived boards, resolved
        # once per date through the one normaliser by nba_market.refresh_board_rung_keys(). Reading the
        # table replaces a per-run normalising scan of board_snapshots; P3 keeps it current daily.
        cur.execute(f"""
            CREATE TEMP TABLE _fe_board_keys AS
            SELECT game_date, player_id, prop, coalesce(period, 'FULL') AS period, line, src FROM nba_market.board_rung_keys
            WHERE true {_date_clause.replace('b.game_date', 'game_date')}
              {"AND extract(month from game_date) BETWEEN 4 AND 6" if (FE_POSTSEASON and not FE_DATE) else ""}""", ([FE_DATE] if FE_DATE else []))
        # (FE_POSTSEASON without a slate: only April-June board keys can belong to a play-in / playoff game - the whole
        #  multi-season key table is not copied and indexed per run; nine parallel prop jobs each did that, 2026-10-09)
        cur.execute("CREATE INDEX ON _fe_board_keys (game_date, player_id, prop, period, line)")
        cur.execute("SELECT count(*) FROM _fe_board_keys")
        if cur.fetchone()[0] == 0:
            raise SystemExit("ABORT: nba_market.board_rung_keys is empty for this scope - refresh it first "
                             "(a missing key table is not an empty board).")
        cur.execute("CREATE INDEX ON _fe_board_keys (game_date, player_id, prop, line)")
        cur.execute("SELECT count(*), count(DISTINCT game_date) FROM _fe_board_keys")
        _nk, _nd = cur.fetchone()
    print(f"board scope: {_nk:,} distinct board rungs across {_nd} dates", flush=True)

    # AS-OF CALIBRATION. The engine reads nba_score.ladder_calibration_asof, whose cells are refit from
    # legs STRICTLY BEFORE each as-of date (weekly cadence), with the prior season's same-phase cell
    # inherited until current-season evidence exists. The earlier pasted table (fitted on one season,
    # applied to another) violated NBA_DAILY_PARITY §5 - "no constant is carried between days" - and
    # leaked on a same-season replay. For a given leg we take the LATEST as-of cell at or before its
    # game date, which is exactly what the live pipeline would hold that day.
    ca = pd.read_sql("""SELECT as_of_date, prop, phase, band, side, log_odds_shift
                        FROM nba_score.ladder_calibration_asof ORDER BY as_of_date""", conn)
    asof_cal = defaultdict(list)
    if not ca.empty:
        ca["as_of_date"] = pd.to_datetime(ca["as_of_date"]).dt.date
        for r in ca.itertuples(index=False):
            asof_cal[(r.prop, r.phase, r.band, r.side)].append((r.as_of_date, float(r.log_odds_shift)))
    print(f"as-of calibration cells: {len(asof_cal):,} keys, {len(ca):,} dated rows", flush=True)

    def shift_for(prop, phase, band, side, gd):
        """the latest cell published at or before this game date - never a future one"""
        def _latest(arr):
            lo, hi, out = 0, len(arr) - 1, None
            while lo <= hi:
                mid = (lo + hi) // 2
                if arr[mid][0] <= gd:
                    out = arr[mid][1]; lo = mid + 1
                else:
                    hi = mid - 1
            return out
        out = _latest(asof_cal.get((prop, phase, band, side)) or [])
        if out is None and phase == "5_postseason":
            # no postseason cell PUBLISHED by this game date (none fitted yet, or only later ones - the first postseason nights
            # always): fall back to the late-season push - the closest regular-season phase - rather than to no correction
            # at all (strategy §31w principle 3). The score_board_legs rule is the same (4_push, then 5_postseason wins).
            out = _latest(asof_cal.get((prop, "4_push", band, side)) or [])
        return 0.0 if out is None else out

    tb = pd.read_sql("""SELECT kind, phase, band, n, gap FROM nba_score.tier_band_calibration""", conn)
    bandgap = {(r.kind, r.phase, r.band): (abs(float(r.gap)), int(r.n)) for r in tb.itertuples(index=False)}

    scen = pd.read_sql("""SELECT game_id, n_uncertain, branch_prob FROM nba_score.scenario_realised""", conn)
    scen_by_game = {str(r.game_id): (int(r.n_uncertain), float(r.branch_prob)) for r in scen.itertuples(index=False)}
    print(f"games with pre-game availability uncertainty: {len(scen_by_game):,}", flush=True)

    # MARKET BACKING. Two things: does the GAME have a market line at all, and how many books price
    # THIS EXACT RUNG. A rung nobody prices is one we are guessing at alone; a rung several books agree
    # on is corroborated by people with money at risk.
    mg = pd.read_sql("""SELECT DISTINCT m.game_id FROM nba_market.game_lines_snapshots s
                        JOIN nba_market.event_game_map m ON m.event_id = s.event_id""", conn)
    mkt_games = set(mg["game_id"].astype(str))
    # rung_market keys on PLAYER NAME and `market`, with the book count in `books` - not player_id /
    # prop / n_books. Resolved through nba_ref.player_name_map, the same map the grader uses.
    nm = pd.read_sql("SELECT norm_name, player_id FROM nba_ref.player_name_map", conn)
    name_to_id = dict(zip(nm["norm_name"], nm["player_id"].astype(str)))
    # SLATE-SCOPED READ (2026-10-20, P3 speed-up): every lookup key carries the leg's game_date, and with FE_DATE set every leg
    # built is on FE_DATE, so only that date's rows can ever match - the full 1.1M-row read was 11 s of each P3 refresh.
    # Season rebuilds (no FE_DATE) still read everything. (Only the 'priced rungs' count printed below changes.)
    rm = pd.read_sql("SELECT game_date, player, market, line, books FROM nba_market.rung_market"
                     + (" WHERE game_date = %s::date" if FE_DATE else ""), conn, params=((FE_DATE,) if FE_DATE else None))
    mkt_rung = {}
    if not rm.empty:
        rm["game_date"] = pd.to_datetime(rm["game_date"]).dt.date
        rm["pid"] = rm["player"].map(lambda s: name_to_id.get(norm_name(s)))
        rm["prop_key"] = rm["market"].astype(str).str.replace("player_", "", regex=False) \
                                     .str.replace("_alternate", "", regex=False)
        rm = rm[rm["pid"].notna()]
        for r in rm.itertuples(index=False):
            k = (str(r.game_date), str(r.pid), str(r.prop_key), float(r.line))
            mkt_rung[k] = max(mkt_rung.get(k, 0), float(r.books or 0))
    print(f"market backing: {len(mkt_games):,} games with lines | {len(mkt_rung):,} priced rungs", flush=True)

    # CONFORMAL CONFIDENCE GROUPS - measured, with the same fallback hierarchy the fit used
    cc = pd.read_sql("""SELECT level, prop, band, side, phase, n, s_norm, lo_scale, hi_scale
                        FROM nba_score.conformal_confidence""", conn)
    CONF_FULL, CONF_MID, CONF_COARSE = {}, {}, {}
    CONF_N_FULL, CONF_N_MID, CONF_N_COARSE = {}, {}, {}
    CONF_GLOBAL, CONF_LO, CONF_HI, CONF_N_GLOBAL = 0.85, 0.60, 1.00, 1000.0
    if not cc.empty:
        # Explicit column zip - `n` is not reachable as r.n (namedtuple collision) and positional
        # access (r._6) is a guess that broke the moment the SELECT changed. Name the columns.
        for lvl, pr, bd, sd, ph, n_obs, s_norm, lo_s, hi_s in zip(
                cc["level"], cc["prop"], cc["band"], cc["side"], cc["phase"],
                cc["n"], cc["s_norm"], cc["lo_scale"], cc["hi_scale"]):
            if lvl == "full":
                CONF_FULL[(pr, bd, sd, ph)] = float(s_norm)
                CONF_N_FULL[(pr, bd, sd, ph)] = float(n_obs)
            elif lvl == "mid":
                CONF_MID[(pr, bd, sd)] = float(s_norm)
                CONF_N_MID[(pr, bd, sd)] = float(n_obs)
            elif lvl == "coarse":
                CONF_COARSE[(bd, sd)] = float(s_norm)
                CONF_N_COARSE[(bd, sd)] = float(n_obs)
            else:
                CONF_GLOBAL = float(s_norm)
                CONF_N_GLOBAL = float(n_obs)
            CONF_LO, CONF_HI = float(lo_s), float(hi_s)
        print(f"conformal confidence: {len(CONF_FULL):,} full / {len(CONF_MID):,} mid / "
              f"{len(CONF_COARSE):,} coarse groups, scale {CONF_LO:.3f}-{CONF_HI:.3f}", flush=True)
    else:
        print("conformal_confidence is EMPTY - confidence falls back to the global score", flush=True)

    def conf_group(prop, band, side, phase):
        return (CONF_FULL.get((prop, band, side, phase))
                or CONF_MID.get((prop, band, side))
                or CONF_COARSE.get((band, side)) or CONF_GLOBAL)

    def conf_n(prop, band, side, phase):
        """evidence behind the group that priced this leg - a continuous per-leg term"""
        return (CONF_N_FULL.get((prop, band, side, phase))
                or CONF_N_MID.get((prop, band, side))
                or CONF_N_COARSE.get((band, side)) or CONF_N_GLOBAL)

    # MEASURED CONFIDENCE MODEL (v3). Deduction sizes fitted from realised |gap| separation across
    # 2.23M graded legs by nba/build_confidence_v3.py. Absent = fall back to the conformal blend.
    CONF_DEDUCT, CONF_BASE, CONF_FLOOR = {}, 99.0, 55.0
    try:
        cm = pd.read_sql("SELECT * FROM nba_score.confidence_model", conn)
        # AS-OF MODELS (2026-11-20): when the table holds dated models, a slate uses the latest one dated on or before it (never a later fit);
        # a slate older than every model uses none (conformal fallback). Undated table = the single current model, as before.
        if "as_of_date" in cm.columns and cm["as_of_date"].notna().any():
            cm["as_of_date"] = pd.to_datetime(cm["as_of_date"]).dt.date
            _ref = pd.Timestamp(FE_DATE).date() if FE_DATE else max(cm["as_of_date"])
            _ok = sorted(d for d in cm["as_of_date"].dropna().unique() if d <= _ref)
            cm = cm[cm["as_of_date"] == _ok[-1]] if _ok else cm.iloc[0:0]
            print(f"confidence model as of {_ok[-1] if _ok else 'NONE before ' + str(_ref)}", flush=True)
        if not cm.empty:
            CONF_DEDUCT = {r.factor: float(r.deduction) for r in cm.itertuples(index=False)
                           if float(r.deduction) > 0}
            CONF_BASE = float(cm["base"].iloc[0])
            CONF_FLOOR = float(cm["floor"].iloc[0])
            print(f"confidence model: {len(CONF_DEDUCT)} measured deductions, base {CONF_BASE:.0f}, "
                  f"floor {CONF_FLOOR:.0f}", flush=True)
        else:
            print("confidence_model is EMPTY - falling back to the conformal blend", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"confidence_model unavailable ({str(exc)[:50]}) - conformal blend", flush=True)

    # TIER CUTPOINTS ARE DERIVED IN-RUN, NEVER PASTED. COMPASS fact 6 names "tier cutpoints" explicitly
    # among the values that must be computed from history as of the day. The first version used fixed
    # cuts (0.35/0.55/0.75) against a confidence distribution that actually spans ~0.52-0.61, which left
    # the LOW tier EMPTY and ELITE at 0.04% of legs - the exact failure the calibration literature warns
    # about: fixed-width bins leave bins empty and "have higher bias than equal-mass binning".
    # So: EQUAL-MASS quartiles of the group-confidence distribution, weighted by each group's n.
    # TIER CUTPOINTS FROM THE ACTUAL LEG DISTRIBUTION. Earlier versions derived them from the GROUP
    # table, but leg confidence = 0.55*group + 0.15*market + 0.15*depth + 0.15*extremity, so the two
    # distributions differ and the cuts landed inside a tie (low 54% / medium 46% / high 0.1% / elite 0).
    # Sample legs already written and take equal-mass quartiles of THEIR confidence; fall back to the
    # group distribution only on a cold table.
    # DETERMINISTIC (fixed 2026-10-06, strategy §31s). The sample was `LIMIT 500000` with no ORDER BY - whichever physical rows
    # came first - so two identical builds of the same slate got different cutpoints (measured on 2026-01-15: 0.9347/0.9484/0.9588
    # -> 0.9430/0.9507/0.9596 -> 0.9439/0.9521/0.9602 on three consecutive runs; conf_tier was the ONLY column that differed,
    # 162 of 13,148 legs), breaking "one set per day: a rerun reproduces the slate". Now: EVERY leg OUTSIDE the slice being
    # rebuilt (FE_DATE -> all other dates; season rebuild -> the other seasons), so a rerun sees exactly the same population and
    # a live slate's cutpoints come only from legs already on record. (conf_tier feeds diagnostics only - no selection reads it.)
    CUTS = None
    # FIXED CUTPOINTS (2026-11-20, owner: one formula for every date). Quartiles of "every other leg on record" differ between a live day,
    # a replay and a season rebuild, so the same confidence could land in different tiers on different days. When
    # classification_config['final_hp_conf_cuts'] holds three cuts they are used for every date; absent -> the in-run rule below.
    _fc = conn.execute("SELECT config_json FROM nba_config.classification_config WHERE config_key = 'final_hp_conf_cuts'").fetchone()
    if os.environ.get("FE_CONF_CUTS"):   # replays of the one-formula store pass the same three cuts the live config will hold
        _fc = ({"cuts": [float(x) for x in os.environ["FE_CONF_CUTS"].split(",")]},)
    if _fc:
        _fcj = _fc[0] if isinstance(_fc[0], dict) else json.loads(_fc[0])
        if len(_fcj.get("cuts") or []) == 3:
            CUTS = [float(x) for x in _fcj["cuts"]]
            print(f"tier cutpoints FIXED (classification_config final_hp_conf_cuts): {CUTS}", flush=True)
    try:
        if CUTS is not None:
            raise StopIteration
        # SAME NUMBERS, NO GLOBAL SORT (2026-10-20, P3 speed-up): percentile_cont over 7.8M legs sorted them all and spilled
        # ~270 MB to disk - 20-28 s of every P3 market refresh. confidence has ~1,065 distinct values, so the population is read as
        # (value, count) pairs (hash aggregate) and the SAME percentile_cont is computed exactly here: Postgres' float8 rule
        # first + (second - first) x proportion at position p x (N - 1), each numeric cast to float8 - bit-identical cutpoints.
        cand = conf_cutpoints(conn, FE_DATE, seasons)
        if cand is not None:
            if len(set(cand)) == 3:
                CUTS = sorted(cand)
                print(f"tier cutpoints from the LIVE LEG distribution: {[round(c,4) for c in CUTS]}", flush=True)
            else:
                print(f"leg sample is degenerate {cand} - falling back to the group distribution", flush=True)
    except StopIteration:
        pass
    except Exception as exc:  # noqa: BLE001
        print(f"leg-distribution sample unavailable ({str(exc)[:50]})", flush=True)
    if CUTS is None and not cc.empty:
        gvals, gw = [], []
        # `n` is not addressable via itertuples - it collides with the namedtuple's own field naming
        # ("AttributeError: 'Pandas' object has no attribute 'n'"). Use the column directly.
        for lvl, s_norm, n_obs in zip(cc["level"], cc["s_norm"], cc["n"]):
            if lvl == "global":
                continue
            c = 1.0 - (float(s_norm) - CONF_LO) / max(CONF_HI - CONF_LO, 1e-9)
            gvals.append(min(max(c, 0.0), 1.0)); gw.append(float(n_obs))
        if gvals:
            order = np.argsort(gvals)
            v = np.asarray(gvals)[order]; w = np.asarray(gw)[order]
            cw = np.cumsum(w) / w.sum()
            CUTS = [float(v[np.searchsorted(cw, q)]) for q in (0.25, 0.50, 0.75)]
        else:
            CUTS = [0.35, 0.55, 0.75]
    elif CUTS is None:
        CUTS = [0.35, 0.55, 0.75]
    CUTS = sorted(set(CUTS))
    while len(CUTS) < 3:                      # degenerate distribution - keep four usable edges
        CUTS.append(min(1.0, CUTS[-1] + 0.01))
    print(f"tier cutpoints derived in-run (equal mass): {[round(c, 4) for c in CUTS]}", flush=True)

    # G2 ROUTING (strategy doc §31s G2 implementation design; COMPASS fact 134; 2026-10-06). A rung deeper than any rung the
    # certified two-season history ever scored (max |ladder_offset| per prop, stored - never hardcoded - in
    # nba_config.classification_config['selection_certified_depth']) is priced exactly like every other rung but written to
    # nba_score.final_hp_derived (derivation 'beyond_certified_depth') instead of final_hp, so every consumer of final_hp - the
    # live engines, refits, calibration - is untouched and such a rung cannot be selected until a two-season gate lifts it.
    # nba_score.final_hp_all still prices every leg. Props with no certified history (no entry; e.g. period labels) are NOT
    # routed: there is no certified depth to route against, and no certified strategy selects them.
    _dc = conn.execute("SELECT config_json FROM nba_config.classification_config "
                       "WHERE config_key = 'selection_certified_depth'").fetchone()
    if not _dc:
        raise SystemExit("REFUSED: nba_config.classification_config['selection_certified_depth'] missing - "
                         "the certified-depth routing (§31s G2) cannot run without it")
    _dcj = _dc[0] if isinstance(_dc[0], dict) else json.loads(_dc[0])
    CERT_DEPTH = {str(k): int(v) for k, v in _dcj["depth"].items()}
    print(f"certified depth (routing beyond it to final_hp_derived): {len(CERT_DEPTH)} props", flush=True)

    # BOARD-CENTRED CALIBRATION (2026-10-22 night; owner 21:01 PT: one number - "the final hit probability and board hit probability
    # should be the same thing ... board scoped, app board scoped"; ledger DAY THREE 22-23, COMPASS fact 179). For the 12 calibrated
    # props the as-of shift below is REPLACED by final_hp_board_cal.apply(): the day's ladder re-centred toward the board's standard
    # line (L1) and calibrated per prop x line type x side (L2), with the latest tunable set published on or before the game date
    # (nba_score.final_hp_board_cal). Every other prop - and any leg with no standard line - keeps the as-of shift. Switch:
    # classification_config['final_hp_board_centre'].enabled; FE_BOARD_CENTRE=1 / 0 overrides it (history rebuilds, rollbacks).
    import final_hp_board_cal as BC
    _bc = conn.execute("SELECT config_json FROM nba_config.classification_config WHERE config_key = 'final_hp_board_centre'").fetchone()
    _bcj = (_bc[0] if isinstance(_bc[0], dict) else json.loads(_bc[0])) if _bc else {}
    BOARD_CENTRE = {"1": True, "0": False}.get(os.environ.get("FE_BOARD_CENTRE", "").strip(), bool(_bcj.get("enabled", False)))
    BC_SETS = BC.TunableSets(conn) if BOARD_CENTRE else None
    if BOARD_CENTRE and not BC_SETS.dates:
        raise SystemExit("REFUSED: board-centred calibration is on but nba_score.final_hp_board_cal holds no tunable set")
    # CALIBRATION MAP v1 (formula cmap1, owner directive 2026-12-01: ONE reliable formula, identical for any day, same code for back data and live).
    # For the 12 calibrated props final_hp = calib_map_v1.apply_for_dates(): the hierarchical monotone map of the set fitted as-of the Monday on
    # or before the game date from labels strictly before it (nba_score.calib_map_v1). A day with no set gets the identity map. It replaces the
    # as-of shift AND the board-centred chain; rows carry cal_chain='cmap1' ('cmap1_nostd' = no standard line, d=0). FE_CMAP=0 -> old chain.
    import importlib as _il
    _CMV = os.environ.get("FE_CMAP_VER", "1").strip()   # '1' = cmap1 (production default), '2' = cmap2 candidate (shadow replay / after certification)
    CM = _il.import_module({"2": "calib_map_v2", "3": "calib_map_v3"}.get(_CMV, "calib_map_v1"))   # '3' = cmap3 (all props, isotonic projection) candidate
    CMTAB = {"2": "calib_map_v2", "3": "calib_map_v3"}.get(_CMV, "calib_map_v1")
    CMAP = os.environ.get("FE_CMAP", "1").strip() != "0"
    CMAP_SETS = {}
    if CMAP:
        _rows = conn.execute("SELECT as_of_date, level, cell_key, theta, n_train FROM nba_score." + CMTAB + " WHERE formula_version=%s ORDER BY as_of_date, level, cell_key",
                             (CM.FORMULA_VERSION,)).fetchall()
        _by = defaultdict(list)
        for a_, lv_, ck_, th_, n_ in _rows:
            _by[a_].append((lv_, ck_, th_, n_))
        CMAP_SETS = {a_: CM.cells_from_rows(v_) for a_, v_ in _by.items()}
        if not CMAP_SETS:
            raise SystemExit("REFUSED: cmap1 is on but nba_score.calib_map_v1 holds no set")
        print(f"cmap1 ON: {len(CMAP_SETS)} weekly as-of sets ({min(CMAP_SETS)} .. {max(CMAP_SETS)})", flush=True)
    STD = {}
    if BOARD_CENTRE or CMAP:
        if FE_DATE:
            BC.ensure_std_lines(conn, FE_DATE)
            STD = BC.std_lines(conn, date=FE_DATE)
        else:
            _rng = conn.execute("SELECT min(game_date), max(game_date) FROM nba_score.baseline_history WHERE season = ANY(%s)",
                                (seasons,)).fetchone()
            if _rng[0] is not None:
                STD = BC.std_lines(conn, seasons_dates=_rng)
        print(f"standard lines loaded: {len(STD):,} (PrizePicks {sum(v[1] == 'prizepicks' for v in STD.values()):,}); board-centred chain "
              f"{'OFF (cmap1 replaces it)' if CMAP else 'ON'}", flush=True)
    else:
        print("board-centred calibration OFF (classification_config['final_hp_board_centre'] / FE_BOARD_CENTRE) - as-of shift only",
              flush=True)

    if write:
        with conn.cursor() as cur:
            cur.execute("""CREATE TABLE IF NOT EXISTS nba_score.final_hp (
                season text, game_date date, game_id text, player_id text, prop text, line numeric,
                side text, ladder_offset int, anchor numeric,
                baseline_hp numeric, final_hp numeric, cal_shift numeric,
                score numeric, edge numeric, confidence numeric, conf_tier text,
                c_exist numeric, c_quality numeric, c_market numeric,
                prop_tier text, band text, phase text, n_uncertain int,
                built_at timestamptz DEFAULT now())""")
            # DEADLOCK (§T23.5, guarded 2026-09-23 - this script is now run by P2, so it is on the
            # pipeline path). `IF NOT EXISTS` takes a full table lock before discovering the index
            # exists; final_hp is one of the largest tables, and a catch-up replay running beside the
            # nightly build would deadlock against it.
            if cur.execute("SELECT to_regclass('nba_score.final_hp_uidx')").fetchone()[0] is None:
                cur.execute("""CREATE UNIQUE INDEX final_hp_uidx
                    ON nba_score.final_hp (game_date, player_id, prop, line, side)""")
            if cur.execute("SELECT to_regclass('nba_score.final_hp_lookup')").fetchone()[0] is None:
                cur.execute("CREATE INDEX final_hp_lookup ON nba_score.final_hp (season, game_date, prop)")
            # the routing target (G2) - created only when absent (same lock-avoidance as the indexes above); its DDL and the
            # final_hp_all view are owned by build_whole_number_hp.py, imported so there is one definition
            if cur.execute("SELECT to_regclass('nba_score.final_hp_derived')").fetchone()[0] is None:
                from build_whole_number_hp import DDL as _WN_DDL, VIEW as _WN_VIEW
                for _q in _WN_DDL:
                    cur.execute(_q)
                cur.execute(_WN_VIEW)
        conn.commit()

    for season in seasons:
        plist = props or [r[0] for r in conn.execute(
            "SELECT DISTINCT prop FROM nba_score.baseline_history WHERE season=%s ORDER BY 1",
            (season,)).fetchall()]
        # PERIOD ENTRIES (2026-09-26). The store keeps period rungs as prop='points', period='Q1'; the
        # scorer labels such a leg's prop 'points_q1' in board_scored, and the as-of calibration groups
        # by that label. final_hp now carries the same label, so a period leg gets calibration cells the
        # moment it has graded volume - no schema change, the unique index keeps 'points_q1' apart from
        # 'points'. Only labels a board could carry (the scorer's MARKET_TO_PROP) are built.
        _PERIOD_LABELS = [f"{b}_{p}" for b in ("points", "rebounds", "assists", "threes_made") for p in ("q1", "q4", "h1", "h2")] + ["pra_h1", "pra_q1"]   # pra_q1 (2026-12-13): Betr/Underdog 1Q PRA, stored as prop 'pra' period Q1; pra_h1 (2026-12-13): Betr 1H PRA; stored as prop 'pra' period H1
        _base_in_store = set(plist)
        _explicit_lbl = [p for p in plist if p in _PERIOD_LABELS]   # FE_PROPS naming period labels directly builds exactly those (2026-12-12)
        plist = [p for p in plist if p not in _PERIOD_LABELS] + (_explicit_lbl if _explicit_lbl else [pl for pl in _PERIOD_LABELS if pl.rsplit("_", 1)[0] in _base_in_store])
        total = 0
        for prop in plist:
            _base, _per = (prop.rsplit("_", 1)[0], prop.rsplit("_", 1)[1].upper()) if prop in _PERIOD_LABELS else (prop, "FULL")
            # wn_nb (2026-10-08, round-2 P2A#6): the rung is on no board of its own - it is only the k+-0.5 neighbour of a
            # real whole-number line (src 'wn_neighbor' in board_rung_keys). It is priced like every other rung but written to
            # final_hp_derived (derivation 'wn_neighbor'), never to final_hp, so the certified surface and the cutpoints are
            # untouched; build_whole_number_hp reads it from final_hp_all to price the whole-number line.
            h = pd.read_sql("""SELECT h.game_date, h.game_id, h.player_id, %s AS prop, h.line, h.anchor, h.ladder_offset,
                                      h.p_more, h.p_less, h.role_tier, h.used_emp,
                                      EXISTS (SELECT 1 FROM _fe_board_keys k
                                              WHERE k.game_date = h.game_date AND k.player_id = h.player_id
                                                AND k.prop = h.prop AND k.period = %s AND k.line = h.line
                                                AND k.src = 'wn_neighbor') AS wn_nb
                               FROM nba_score.baseline_history h
                               WHERE h.season=%s AND h.prop=%s AND coalesce(h.period, 'FULL') = %s
                                 AND (%s = '' OR h.game_date = NULLIF(%s,'')::date)
                                 AND EXISTS (SELECT 1 FROM _fe_board_keys k
                                             WHERE k.game_date = h.game_date AND k.player_id = h.player_id
                                               AND k.prop = h.prop AND k.period = %s AND k.line = h.line)""",
                            conn, params=(prop, _per, season, _base, _per, FE_DATE, FE_DATE, _per))
            if FE_POSTSEASON and len(h):
                h = h[h["game_id"].astype(str).str[:3].isin(["004", "005"])].copy()
            # INVARIANT (2026-09-26, answers the sweep's T26-11/A0): every row this build writes carries
            # prop = the LABEL (`points_q1` for a Q1 rung, `points` only for a FULL rung), so the upsert
            # key (game_date, player_id, prop, line, side) can never collide across periods - a Q1 5.5
            # and a FULL 5.5 are different keys. The read above pins base props to period 'FULL' and
            # period labels to their own period; this assertion makes a future edit that breaks either
            # side fail loudly instead of overwriting.
            if len(h):
                assert (h["prop"] == prop).all(), f"final_hp: rows for {prop} carry a different prop label"
                assert (_per == "FULL") == (prop not in _PERIOD_LABELS), f"final_hp: period/label mismatch for {prop}"
            # PERIOD FILTER (fixed 2026-09-24). This read had no period filter and final_hp has no period
            # column, so Q1/Q4/H1/H2 rungs were written under the FULL-GAME key: prop 'points' line 5.5
            # for Q1 landed as if it were a full-game 5.5, and where a period line coincided with a
            # full-game line the upsert let the last one win. ~31% of baseline_history rows are period
            # rungs, so roughly that share of final_hp was period probabilities wearing full-game keys.
            if h.empty:
                # BOARD-SCOPED: an empty result means NO board (real or derived) carried this prop in
                # this scope - so the correct content of final_hp for it is NOTHING. The old behaviour
                # (skip) left the previous full-spectrum rows in place: after the first board-scoped
                # rebuild the season still held 13.79M rows because 18 props with no real-board keys
                # were never cleared. Clear the slice so the store is exactly the board and only the board.
                if write:
                    with conn.cursor() as cur:
                        cur.execute("DELETE FROM nba_score.final_hp WHERE season=%s AND prop=%s" + _PS
                                    + (" AND game_date=%s" if FE_DATE else ""),
                                    (season, prop) + ((FE_DATE,) if FE_DATE else ()))
                        print(f"  {prop:<18} no board rung in scope - cleared {cur.rowcount:,} stale rows", flush=True)
                        cur.execute("DELETE FROM nba_score.final_hp_derived WHERE derivation IN ('beyond_certified_depth', 'wn_neighbor') "
                                    "AND season=%s AND prop=%s" + _PS + (" AND game_date=%s" if FE_DATE else ""),
                                    (season, prop) + ((FE_DATE,) if FE_DATE else ()))
                    conn.commit()
                continue
            h["game_date"] = pd.to_datetime(h["game_date"]).dt.date
            h["phase"] = h["game_date"].map(phase_of)
            # POSTSEASON PHASE (strategy §31w P-4): a play-in / playoff game is its own calibration phase, decided by the game
            # id (April holds both regular-season and play-in nights), never the date's regular-season phase
            h["phase"] = np.where(h["game_id"].astype(str).str[:3].isin(["004", "005"]), "5_postseason", h["phase"])

            # BOTH DIRECTIONS - every rung is offered Over and Under, so both get a final number
            over = h.assign(side="Over", baseline_hp=h["p_more"].astype(float))
            under = h.assign(side="Under", baseline_hp=h["p_less"].astype(float))
            d = pd.concat([over, under], ignore_index=True)
            d["band"] = pd.cut(d["baseline_hp"], [0, .40, .45, .50, .55, .60, .65, .70, .75, .80, .85, 1.0]).astype(str)

            # 3) CALIBRATION CORRECTION in log-odds
            d["cal_shift"] = [shift_for(prop, ph, bd, sd, gd)
                              for ph, bd, sd, gd in zip(d["phase"], d["band"], d["side"], d["game_date"])]
            d["final_hp"] = sigmoid(logit(d["baseline_hp"].values) + d["cal_shift"].values)
            d["cal_chain"] = "asof"
            if BOARD_CENTRE and not CMAP and prop in BC.PROPS:
                # the day's ladder per player = this prop's board rungs read above (the same board-scoped rungs history keeps)
                rungs = defaultdict(list)
                for gd, pid, ln, pm in zip(h["game_date"], h["player_id"].astype(str), h["line"].astype(float), h["p_more"].astype(float)):
                    if pm == pm:
                        rungs[(gd, pid)].append((ln, pm))
                lad_cache, fhp, chain = {}, d["final_hp"].values.copy(), np.array(["asof"] * len(d), dtype=object)
                n_bc = 0
                for i, (gd, pid, ln, sd) in enumerate(zip(d["game_date"], d["player_id"].astype(str), d["line"].astype(float), d["side"])):
                    asof_d, prm = BC_SETS.at(gd)
                    std = STD.get((gd, pid, prop))
                    if prm is None or std is None or not rungs.get((gd, pid)):
                        continue
                    key = (gd, pid)
                    if key not in lad_cache:
                        lad_cache[key] = BC.Ladder(rungs[key], prm["slope_c"].get(prop))
                    p, _lt, _w = BC.apply(prm, prop, sd, lad_cache[key], ln, std[0])
                    if p is not None:
                        fhp[i] = p; chain[i] = "board"; n_bc += 1
                d["final_hp"] = fhp
                d["cal_chain"] = chain
                d["cal_shift"] = logit(d["final_hp"].values) - logit(d["baseline_hp"].values)
                print(f"    {prop}: board-centred {n_bc:,} of {len(d):,} legs (the rest: no standard line / no tunable set)", flush=True)

            if CMAP and prop in CM.FAM:
                _gd = d["game_date"].values
                cm = pd.DataFrame({"game_date": _gd, "prop": prop, "side": d["side"].values, "line": d["line"].astype(float).values,
                                   "hp": d["baseline_hp"].astype(float).values})
                cm["l0"] = [STD[(g_, p_, prop)][0] if (g_, p_, prop) in STD else np.nan for g_, p_ in zip(_gd, d["player_id"].astype(str).values)]
                _nostd = cm["l0"].isna().values
                cm.loc[_nostd, "l0"] = cm.loc[_nostd, "line"]
                if _CMV == "3" and _nostd.any():
                    # 2026-12-15 NO-STANDARD-LINE FIX (cmap3 only): a leg without a board standard line used its OWN line as L0 (offset 0 / 'R' cell for every rung),
                    # which pushed rungs 1-4 above the centre to ~.4 (assists nostd off 2: base .082 / final .394 / real .097; ll .6107 vs base .5230).
                    # L0 proxy = the ladder rung nearest p = .5 (the same player-prop-day ladder, so back data and live agree); offsets/lt cells then mean the same as on standard legs.
                    _po = np.where(d["side"].values == "Over", d["baseline_hp"].astype(float).values, 1.0 - d["baseline_hp"].astype(float).values)
                    _tt = pd.DataFrame({"gd": _gd, "pid": d["player_id"].astype(str).values, "line": d["line"].astype(float).values, "dist": np.abs(_po - 0.5)})
                    _cc = _tt.sort_values(["gd", "pid", "dist", "line"]).drop_duplicates(["gd", "pid"])
                    _cmap_ctr = {(g_, p_): l_ for g_, p_, l_ in zip(_cc["gd"].values, _cc["pid"].values, _cc["line"].values)}
                    _ctr = np.array([_cmap_ctr[(g_, p_)] for g_, p_ in zip(_tt["gd"].values, _tt["pid"].values)], dtype=float)
                    cm.loc[_nostd, "l0"] = _ctr[_nostd]
                cm = CM.prepare(cm)
                _has = np.array([CM.asof_for(g_) in CMAP_SETS for g_ in _gd])
                # fail LOUD, never silently price a day on the identity map: a day after the first fitted set must have its as-of Monday set
                # (nba-calib-daily.yml builds it each morning; the P2B guard step builds it if that run did not)
                if CMAP_SETS and (~_has).any() and min(_gd) >= min(CMAP_SETS):
                    raise SystemExit(f"REFUSED: no cmap1 set for as-of {sorted({str(CM.asof_for(g_)) for g_, h_ in zip(_gd, _has) if not h_})} (run nba-calib-daily.yml / swap_build_calib_map_v1.py)")
                _p = CM.apply_for_dates(CMAP_SETS, cm)
                d["final_hp"] = np.where(_has, _p, d["baseline_hp"].values.astype(float))
                d["cal_chain"] = np.where(_has, np.where(_nostd, CM.FORMULA_VERSION + "_nostd", CM.FORMULA_VERSION), "identity")
                if _CMV == "3" and getattr(CM, "IDENT_SIDES", None):
                    _idm = np.array([(prop, s_) in CM.IDENT_SIDES for s_ in d["side"].values]) & _has
                    if _idm.any():
                        d["final_hp"] = np.where(_idm, d["baseline_hp"].values.astype(float), d["final_hp"].values)
                        d["cal_chain"] = np.where(_idm, CM.FORMULA_VERSION, d["cal_chain"])
                d["cal_shift"] = logit(np.clip(d["final_hp"].values, 1e-6, 1 - 1e-6)) - logit(np.clip(d["baseline_hp"].values.astype(float), 1e-6, 1 - 1e-6))
                print(f"    {prop}: cmap1 {int(_has.sum()):,} of {len(d):,} legs ({int((_has & _nostd).sum()):,} without a standard line)", flush=True)
            elif CMAP and _CMV == "3":
                # cmap3 IDENTITY-BY-DESIGN props (double_double, triple_double, quarters_3p/5p points: rolling-rate baselines, no map cells):
                # the SAME formula (identity map), labelled with the formula version instead of the retired 'asof' shift chain (2026-12-15, one formula, no exceptions).
                d["final_hp"] = d["baseline_hp"].astype(float).values
                d["cal_chain"] = CM.FORMULA_VERSION
                d["cal_shift"] = 0.0
                print(f"    {prop}: cmap3 identity map {len(d):,} legs (no map cells by design)", flush=True)

            # PROP-LINE LAYER pl1 (owner main guide 2026-12-04: prop-line-focused formulas, one formula for back data and live).
            # nba/prop_layer_v1.py: per-prop projection layer on the calibrated final_hp, strictly as-of; identity for a prop with no
            # parameters, a row without history or a game that cannot be resolved. FE_PROP_LAYER=1 turns it on (default OFF until certified).
            if os.environ.get("FE_PROP_LAYER", "0") == "1":
                import prop_layer_v1 as _PL
                if prop in _PL.PARAMS or prop in _PL.BOARD_CELLS or any(prop == _k[0] for _k in _PL.BT_KEYS) or any(prop == _k[0] for _k in _PL.PR_KEYS):   # BT_KEYS: points/pra have no PL1 params but an LL3 top-line-quintile layer (2026-12-08)
                    _old = d["final_hp"].to_numpy(dtype=float)
                    _new, _nc = _PL.apply(conn, prop, d)
                    _chg = np.abs(_new - _old) > 1e-12
                    d["final_hp"] = _new
                    d["cal_chain"] = np.where(_chg, d["cal_chain"].astype(str) + "+" + _PL.FORMULA_VERSION, d["cal_chain"].astype(str))
                    d["cal_shift"] = logit(np.clip(d["final_hp"].values, 1e-6, 1 - 1e-6)) - logit(np.clip(d["baseline_hp"].values.astype(float), 1e-6, 1 - 1e-6))
                    print(f"    {prop}: prop layer {_PL.FORMULA_VERSION} moved {int(_chg.sum()):,} of {len(d):,} legs", flush=True)
                # RC1 recalibration (side x line-bin x hp-bin offsets fit on strictly earlier months; nba/recal_layer_v1.py, same formula live and back)
                import recal_layer_v1 as _RC
                if prop in _RC.PROPS:
                    _old = d["final_hp"].to_numpy(dtype=float)
                    _new, _nc = _RC.apply(conn, prop, d)
                    _chg = np.abs(_new - _old) > 1e-12
                    d["final_hp"] = _new
                    d["cal_chain"] = np.where(_chg, d["cal_chain"].astype(str) + "+rc1", d["cal_chain"].astype(str))
                    d["cal_shift"] = logit(np.clip(d["final_hp"].values, 1e-6, 1 - 1e-6)) - logit(np.clip(d["baseline_hp"].values.astype(float), 1e-6, 1 - 1e-6))
                    print(f"    {prop}: recal rc1 moved {int(_chg.sum()):,} of {len(d):,} legs", flush=True)

            # 6) CONFIDENCE - how much to trust THIS leg's number. Three independent pillars, each
            # measured, never inflating the probability:
            #   A. DATA EXISTENCE AND COMPLETION - were the inputs this leg needs actually present for
            #      this day? (baseline components, resolved availability, a market line for the game)
            #   B. DATA QUALITY AND CERTAINTY - how reliable has this exact cell been historically
            #      (band gap), how deep is the sample behind it, is the prop certified or penalized,
            #      and was availability resolved or still uncertain at the decision point
            #   C. MARKET BACKING - is there a real board line at this rung, and how much market data
            #      stands behind it (book count in rung_market). A rung nobody prices is a rung we are
            #      guessing at alone; a rung ten books agree on is corroborated.
            # 6) CONFIDENCE - a MEASURED conformal guarantee, not an assembled formula.
            # The hand-weighted version (30% existence + 45% quality + 25% market) was verified against
            # 2.1M graded legs and failed: existence separated NOTHING (0.0000), quality was INVERTED
            # (-0.0028), only market backing worked (+0.0015) - 75% of the weight was noise or worse.
            # Replaced by Mondrian (group-conditional) conformal prediction on NORMALIZED residuals
            #     s = |won - hp| / sqrt(p(1-p))
            # which removes the Bernoulli-variance confound that made the first verdict wrong: a leg at
            # 0.49 has maximal variance and HAD to look worse than one at 0.69 whatever its reliability.
            # Held out, the groups discriminate monotonically: realised s runs 0.627 -> 0.792 -> 0.888
            # -> 0.967 -> 0.996 across confidence quintiles, and predicted tracks realised within 0.02.
            pen = PENALIZED.get(prop, 0.0)
            s_exp = np.array([conf_group(prop, bd, sd, ph)
                              for bd, sd, ph in zip(d["band"], d["side"], d["phase"])])
            conf = 1.0 - (s_exp - CONF_LO) / max(CONF_HI - CONF_LO, 1e-9)
            rung_key = list(zip(d["game_date"].astype(str), d["player_id"].astype(str),
                                [prop] * len(d), d["line"].astype(float)))
            nbooks = np.array([mkt_rung.get(k, 0) for k in rung_key], dtype=float)
            c_market = np.clip(nbooks / 4.0, 0, 1)
            has_components = d["anchor"].notna().values.astype(float)
            unc = np.array([scen_by_game.get(str(g), (0, 1.0))[0] for g in d["game_id"]], dtype=float)
            # ---- v3 DATA THERMOMETER, applied when the measured model exists -------------------------
            # Starts at 99 and loses points for NAMED deficiencies, with deduction sizes MEASURED from
            # realised |gap| separation across 2.23M graded legs (nba_score.confidence_model) rather than
            # assigned. EPISTEMIC ONLY: it never encodes the event's own randomness, which the HP already
            # states - a 0.50 probability IS "this is a coin flip". The conformal version it replaces
            # scored |won-hp|/sqrt(p(1-p)) and so was dominated by aleatoric noise, marking a coin-flip
            # leg with perfect data as unreliable.
            if CONF_DEDUCT:
                fmap = {
                    "f_complete": has_components * 0.4 + 0.6,
                    # REAL per-leg values now, not placeholders. role_tier and used_emp come straight
                    # from baseline_history; without them confidence spanned only 0.89-0.96 and score
                    # was ranked almost entirely by HP. Role is the factor that MEASURED the largest
                    # separation (0.008477 - fringe players miss by 0.0283 vs iron-men at 0.0008), so
                    # leaving it constant threw away most of the thermometer's discriminating power.
                    "f_prov": np.where(d["used_emp"].fillna(False).values, 1.0, 0.30),
                    "f_time": np.where(unc > 0, 0.65, 1.0),
                    "f_depth": np.clip(1.0 - np.abs(d["ladder_offset"].fillna(0).values) / 14.0, 0.25, 1.0),
                    "f_role": d["role_tier"].map(ROLE_RANK).fillna(0.75).values,
                    "f_vol": np.full(len(d), 0.75),
                    "f_exp": np.full(len(d), 0.75),
                    "f_books": c_market,
                    "f_agree": np.where(c_market > 0, 0.85, 0.55),
                    "f_phase": d["phase"].map(
                        {"1_oct_nov": 0.80, "2_dec_asb": 1.00, "3_post_asb": 0.88, "4_push": 0.92, "5_postseason": 0.85}
                    ).fillna(0.90).values,
                }
                lost = np.zeros(len(d))
                for fname, dedv in CONF_DEDUCT.items():
                    if fname in fmap:
                        lost = lost + (1.0 - np.clip(fmap[fname], 0, 1)) * dedv
                conf_v3 = np.clip(CONF_BASE - lost - 2.0 * (PENALIZED.get(prop, 0.0) > 0),
                                  CONF_FLOOR, 99.5) / 100.0
            else:
                conf_v3 = None
            # CONFIDENCE RESOLUTION. Measured on 1.7M legs: only 95 DISTINCT confidence values, because
            # the conformal score is GROUP-level (362 combinations collapsing to 95 values) and c_market
            # adds just 5 levels. ~18,000 legs share each value, so no quantile scheme can produce
            # balanced tiers - the cut always lands inside a tie. Four attempts at re-binning failed for
            # this reason; the defect was resolution, not the cutpoints.
            # So confidence now carries CONTINUOUS per-leg terms alongside the group score:
            #   depth   - how much evidence stands behind this leg's group (log-scaled)
            #   extremity - distance from 0.50: a leg at 0.85 is inherently easier to be right about
            #               than one at 0.51, and that varies continuously per leg
            #   market  - book count at this exact rung (kept; it measured +0.0015)
            grp_n = np.array([conf_n(prop, bd, sd, ph)
                              for bd, sd, ph in zip(d["band"], d["side"], d["phase"])], dtype=float)
            depth = np.clip(np.log1p(grp_n) / np.log1p(50000.0), 0, 1)
            extremity = np.clip(np.abs(d["final_hp"].values - 0.5) / 0.5, 0, 1)
            # v3 wins when the measured model is present; the conformal blend is the fallback
            d["confidence"] = conf_v3 if conf_v3 is not None else np.clip(
                0.55 * conf + 0.15 * c_market + 0.15 * depth
                + 0.15 * extremity - 0.05 * (pen > 0), 0.02, 1.0)
            d["c_exist"] = has_components
            d["c_quality"] = np.clip(conf, 0, 1)
            d["c_market"] = c_market
            d["conf_tier"] = pd.cut(d["confidence"], [-0.01] + CUTS + [1.01],
                                    labels=["low", "medium", "high", "elite"]).astype(str)

            # 5) SCORE - 0 to 100. Confidence CONFIRMS a strong leg, it does not tax one.
            # A straight product (hp x conf) KILLS good legs: 0.95 HP with 0.90 confidence scores 85.5,
            # WORSE than the probability alone. Backwards - well-supported data should make a strong hit
            # probability MORE assertive, not less.
            # So confidence acts around a NEUTRAL point: above it the score is lifted toward 100, below
            # it the score is pulled down. Data we stand behind enhances; thin data penalises.
            #     score = hp*100 + (100 - hp*100) * lift        when conf > neutral   (toward 100)
            #     score = hp*100 * (1 - drop)                   when conf < neutral   (toward 0)
            # 0.95 HP / 0.95 conf -> 97.4 (enhanced)   0.95 HP / 0.70 conf -> 81.7 (penalised)
            # 0.50 HP / 0.95 conf -> 63.2              0.22 HP / 0.95 conf -> 42.4
            # (score / edge arithmetic lives in score_and_edge() at module level so derived prices - e.g. the whole-number
            #  lines in nba_score.final_hp_derived, §31s G1 - use the IDENTICAL formula; refactor verified identical.)
            # EDGE kept alongside as its own column - how far the HP clears what the board requires.
            # It drives slip SELECTION (a 64% leg where the board needs 57% is an opportunity; a 92% leg
            # everyone prices at 92% is not), while SCORE answers "how good is this leg".
            d["score"], d["edge"] = score_and_edge(d["final_hp"].values, d["confidence"].values)
            d["prop_tier"] = "penalized" if pen > 0 else "certified"
            d["n_uncertain"] = unc.astype(int)
            d["season"] = season

            # G2 ROUTING: which rungs lie beyond the certified depth for this prop (none when the prop has no certified depth)
            _dep = CERT_DEPTH.get(prop)
            deep = (np.abs(d["ladder_offset"].fillna(0).values) > _dep) if _dep is not None else np.zeros(len(d), dtype=bool)
            if write:
                def _rowify(frame):
                    return [(season, r.game_date, str(r.game_id), str(r.player_id), prop, float(r.line),
                             r.side, int(r.ladder_offset), float(r.anchor) if r.anchor == r.anchor else None,
                             round(float(r.baseline_hp), 5), round(float(r.final_hp), 5),
                             round(float(r.cal_shift), 5), round(float(r.score), 2), round(float(r.edge), 2),
                             round(float(r.confidence), 4), r.conf_tier,
                             round(float(r.c_exist), 4), round(float(r.c_quality), 4), round(float(r.c_market), 4),
                             r.prop_tier, r.band, r.phase, int(r.n_uncertain))
                            for r in frame.itertuples(index=False)]
                chains = list(d.loc[~deep & ~d["wn_nb"].fillna(False).astype(bool).values, "cal_chain"])
                nb = d["wn_nb"].fillna(False).astype(bool).values
                rows = _rowify(d[~deep & ~nb])
                deep_rows = ([t + ("beyond_certified_depth",) for t in _rowify(d[deep & ~nb])]
                             + [t + ("wn_neighbor",) for t in _rowify(d[nb])])
                with conn.cursor() as cur:
                    cur.execute("SELECT pg_advisory_xact_lock(hashtext('nba_score.final_hp'))")
                    # WRITE SCOPE (fixed 2026-09-23). This DELETE was season+prop only, while FE_DATE
                    # scopes the SELECT above to ONE slate - so a date-scoped run deleted the WHOLE
                    # season for that prop and rewrote only today, destroying every earlier date the
                    # as-of calibration learns from. That is why no pipeline could own this script and
                    # final_hp ended up rebuilt by nothing. The delete now matches the slice computed.
                    if FE_DATE:
                        cur.execute("DELETE FROM nba_score.final_hp WHERE season=%s AND prop=%s AND game_date=%s" + _PS,
                                    (season, prop, FE_DATE))
                    else:
                        cur.execute("DELETE FROM nba_score.final_hp WHERE season=%s AND prop=%s" + _PS, (season, prop))
                    cur.executemany("""INSERT INTO nba_score.final_hp
                        (season, game_date, game_id, player_id, prop, line, side, ladder_offset, anchor,
                         baseline_hp, final_hp, cal_shift, score, edge, confidence, conf_tier,
                         c_exist, c_quality, c_market, prop_tier, band, phase, n_uncertain, cal_chain)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (game_date, player_id, prop, line, side) DO UPDATE SET
                          final_hp=EXCLUDED.final_hp, cal_shift=EXCLUDED.cal_shift, score=EXCLUDED.score, edge=EXCLUDED.edge,
                          confidence=EXCLUDED.confidence, conf_tier=EXCLUDED.conf_tier,
                          c_exist=EXCLUDED.c_exist, c_quality=EXCLUDED.c_quality,
                          c_market=EXCLUDED.c_market, cal_chain=EXCLUDED.cal_chain""",
                                    [r + (c,) for r, c in zip(rows, chains)])
                    # the routed slice, same transaction (one set per day: the slice is replaced, never appended)
                    if FE_DATE:
                        cur.execute("DELETE FROM nba_score.final_hp_derived WHERE derivation IN ('beyond_certified_depth', 'wn_neighbor') "
                                    "AND season=%s AND prop=%s AND game_date=%s" + _PS, (season, prop, FE_DATE))
                    else:
                        cur.execute("DELETE FROM nba_score.final_hp_derived WHERE derivation IN ('beyond_certified_depth', 'wn_neighbor') "
                                    "AND season=%s AND prop=%s" + _PS, (season, prop))
                    if deep_rows:
                        cur.executemany("""INSERT INTO nba_score.final_hp_derived
                            (season, game_date, game_id, player_id, prop, line, side, ladder_offset, anchor,
                             baseline_hp, final_hp, cal_shift, score, edge, confidence, conf_tier,
                             c_exist, c_quality, c_market, prop_tier, band, phase, n_uncertain, derivation)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                            ON CONFLICT (game_date, player_id, prop, side, line, derivation) DO UPDATE SET
                              final_hp=EXCLUDED.final_hp, score=EXCLUDED.score, edge=EXCLUDED.edge,
                              confidence=EXCLUDED.confidence, conf_tier=EXCLUDED.conf_tier,
                              c_exist=EXCLUDED.c_exist, c_quality=EXCLUDED.c_quality,
                              c_market=EXCLUDED.c_market""", deep_rows)
                conn.commit()
            total += len(d)
            moved = float(np.abs(d["final_hp"] - d["baseline_hp"]).mean())
            print(f"  {prop:<16}{len(d):>9,} legs   mean |final-baseline| {moved:.5f}   "
                  f"mean conf {float(d['confidence'].mean()):.3f}"
                  + (f"   routed beyond certified depth {_dep}: {int(deep.sum()):,}" if _dep is not None
                     else "   (no certified depth - not routed)"), flush=True)
        print(f"{season}: {total:,} final legs\n", flush=True)
    conn.close()


if __name__ == "__main__":
    main()
