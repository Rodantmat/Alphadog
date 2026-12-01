#!/usr/bin/env python3
"""
AVAILABILITY DELTA — what changed between the day-before report and the day-of report.

THE POINT OF P3. P2 builds the baseline overnight using the DAY-BEFORE injury report (due 5 PM local
the night before). By the 1:15 PM PT cutoff the DAY-OF report has landed (due 11am-1pm LOCAL to each
game's market, so Pacific clubs are last at 1:00 PM PT). What changed in between is the ONLY thing P3
has to react to - and it is a small set: a Questionable resolving, a late Out, an upgrade to Available.

WHY NOT JUST REBUILD. Measured: a full 8-pair rebuild ran 35+ minutes without finishing, because the
cost is REFITTING the recipe (tier tables, factor betas, dispersion) over three seasons at ~8 min per
pair. That fit uses ONLY games strictly before today, so it is IDENTICAL at 1 AM and 1:15 PM. Rebuilding
it is an hour spent recomputing a provably unchanged model. What genuinely changes is availability, and
that touches only the AFFECTED TEAMS.

WHAT IT WRITES. nba_score.availability_delta - one row per (player, prop, line, side) whose projection
moved, with the new HP. score_board_legs.py reads it and overrides those legs; every other leg keeps
P2's number. Absent table = no overrides, which is the correct behaviour on a day with no changes.

THE MINUTES LOGIC. When a rotation player flips to OUT, his minutes redistribute to teammates. The
allocator that does this already exists in the baseline recipe; here we apply its SHAPE - a proportional
reallocation weighted by each teammate's recent share - to produce an adjusted proj_min, then re-derive
the ladder rungs from the stored per-player distribution parameters rather than refitting anything.

Env: DATABASE_URL, DELTA_ASOF, DELTA_FROM (baseline), DELTA_TO (phase1), DELTA_SEASON
"""
import json
import os
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import psycopg

RAW = "https://raw.githubusercontent.com/Rodantmat/Alphadog/main/nba/data/"
from zoneinfo import ZoneInfo
PT = ZoneInfo("America/Los_Angeles")   # the "today" fallback only (round 2, 2026-10-08: was a fixed UTC-8, an hour off Mar-Nov)
OUT_LIKE = {"OUT", "DOUBTFUL"}
IN_LIKE = {"AVAILABLE", "PROBABLE"}


def fetch(name, timeout=180):
    with urllib.request.urlopen(urllib.request.Request(RAW + name, headers={"User-Agent": "alphadog"}),
                                timeout=timeout) as r:
        return json.load(r)


def main():
    asof = os.environ.get("DELTA_ASOF") or datetime.now(PT).date().isoformat()
    # SEASON (fixed 2026-09-25): this was `os.environ.get("DELTA_SEASON", "2025-26")` and P3 never sets
    # DELTA_SEASON - the one hardcoded default the T20-4 / T23-2 rollover fix did not reach. It is only
    # used for the baseline read below, where the date already identifies the slate.
    import sys as _sys0
    _sys0.path.insert(0, "nba")
    from nba_season import active_stats_season
    season = os.environ.get("DELTA_SEASON") or active_stats_season()
    slug = season.replace("-", "_")
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    conn.execute("SET statement_timeout = 0")
    with conn.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS nba_score.availability_delta (
            game_date date, player_id text, prop text, line numeric, side text,
            old_hp numeric, new_hp numeric, reason text, built_at timestamptz DEFAULT now())""")
        # DEADLOCK (§T23.5, fixed 2026-09-23). This is the incident's exact recipe: `IF NOT EXISTS`
        # takes a full table lock before finding the index, and the per-date DELETE below runs in the
        # same transaction - so two parallel runs each hold the lock and wait on the other's delete.
        if cur.execute("SELECT to_regclass('nba_score.availability_delta_uidx')").fetchone()[0] is None:
            cur.execute("""CREATE UNIQUE INDEX availability_delta_uidx
                ON nba_score.availability_delta (game_date, player_id, prop, line, side)""")
        cur.execute("DELETE FROM nba_score.availability_delta WHERE game_date = %s", (asof,))
    conn.commit()

    # --- the two report snapshots ---------------------------------------------------------------
    # 🔴 FROM POSTGRES, NOT FROM RAW SHARDS (fixed 2026-09-25; closes T20-17). This used to fetch EVERY
    # shard of the season's injury archive from raw.githubusercontent.com on every run, with
    # `except Exception: pass` around each fetch - the only trace-free handler in the whole pipeline.
    # A lost shard produced a smaller-but-normal-looking delta that then decided which legs P3 scores
    # (§T20.102). Two more defects in the same block: the raw CDN caches, so the day-of report P3 had
    # committed minutes earlier could be served STALE; and the season slug defaulted to "2025-26" with
    # P3 never passing DELTA_SEASON - on opening night the delta would have read last season's index,
    # found no rows for the date, printed "no delta" and exited 0, silently, every day of the season.
    # P3 loads the day-of report into nba_daily.injury_report_snapshots BEFORE this step (workflow line
    # ~179, INJURY_LOAD_MODE=current), so the table IS the report: same rows, no network, no shards,
    # no season key. A missing day is now visible as "no injury rows" rather than a silent shrink.
    day = pd.read_sql("""SELECT game_date, snapshot_ts, player_name, status
                         FROM nba_daily.injury_report_snapshots WHERE game_date = %s""",
                      conn, params=(asof,))
    if day.empty:
        print(f"no injury rows for {asof} in nba_daily.injury_report_snapshots - no delta "
              f"(P3's 'Load injury report' step runs before this one; if today's report exists, check that load)")
        return
    day["game_date"] = pd.to_datetime(day["game_date"]).dt.date
    day["snapshot_ts"] = pd.to_datetime(day["snapshot_ts"], utc=True)
    day["status_u"] = day["status"].astype(str).str.upper().str.strip()

    # ABSOLUTE TIMESTAMPS, NOT HOUR-OF-DAY. The first version computed h = hour(snapshot_ts) and took
    # `before` as h <= 9.0, which EXCLUDED the day-before report entirely - that report is filed ~5 PM
    # LOCAL the previous evening, so its hour-of-day is 17.0 and it failed an h<=9 test even though it
    # is exactly what P2 built from. The diff was then "today 9 AM vs today 1:15 PM" instead of
    # "what P2 saw vs what P3 sees", which is why 20 real status changes produced zero reallocations.
    gd = datetime.fromisoformat(asof).date()
    # 🔑 CUTOFFS IN THE INJURY ARCHIVE'S STAMPING CONVENTION (T20-12, closed 2026-09-25).
    # scrape_nba_injury_report.py stamps every snapshot as ET WALL TIME with a FIXED -05:00 label all
    # year (3:30 PM ET -> "15:30-05:00"). In daylight time that UTC instant is an hour late. The
    # cutoffs below were "13:15 -08:00" - also fixed, also an hour late in daylight time, BY THE SAME
    # HOUR - so every before/after decision was correct year-round and only the labels lied. Fixing one
    # side alone (a real America/Los_Angeles zone here) would BREAK the window in daylight time: the
    # 3:30 PM ET report would fall after a true 1:15 PM PT cutoff. Fixing both sides means re-stamping
    # every historical row of an ingredient table for a defect with no behavioural effect. So the
    # pairing is made explicit instead: the cutoffs are written as ET wall clock with the archive's own
    # label (13:15 PT = 16:15 ET, 01:00 PT = 04:00 ET; ET-PT is three hours in every season), from ONE
    # constant. ⚠ snapshot_ts must never be compared with a REAL clock (board fetched_at is true UTC)
    # without converting; nothing in this script does.
    from datetime import time as _time
    INJURY_STAMP_TZ = timezone(timedelta(hours=-5))
    # ROUND-2 P3#7 (2026-10-08): the "P2 view" is the baseline's own injury cutoff - nba_asof.BASELINE_CUTOFF_LOCAL (09:00 ET
    # wall, the same -05:00 stamp convention) - not a separate 04:00 constant. With 04:00, a game-day report between 04:00
    # and 09:00 ET (early-tip matinees) was already in the baseline AND counted as new here, so the delta re-applied it.
    import sys as _sys_cut
    _sys_cut.path.insert(0, "nba")
    from nba_asof import BASELINE_CUTOFF_LOCAL as _BCL
    _bh, _bm = (int(x) for x in _BCL.split(":"))
    p2_build = datetime.combine(gd, _time(_bh, _bm), tzinfo=INJURY_STAMP_TZ)   # the baseline's cutoff, ET wall (09:00)
    p3_cut = datetime.combine(gd, _time(16, 15), tzinfo=INJURY_STAMP_TZ)      # 13:15 PT = 16:15 ET wall
    print(f"  P2 view: snapshots <= {p2_build:%Y-%m-%d %H:%M %Z}   "
          f"P3 view: <= {p3_cut:%Y-%m-%d %H:%M %Z}", flush=True)

    before = (day[day["snapshot_ts"] <= p2_build].sort_values("snapshot_ts")
              .drop_duplicates(subset=["player_name"], keep="last")
              .set_index("player_name")["status_u"].to_dict())
    after = (day[day["snapshot_ts"] <= p3_cut].sort_values("snapshot_ts")
             .drop_duplicates(subset=["player_name"], keep="last")
             .set_index("player_name")["status_u"].to_dict())
    changed = {p: (before.get(p), s) for p, s in after.items() if before.get(p) != s}
    # only changes that MOVE AVAILABILITY matter - Questionable -> Questionable is not a change
    material = {p: (a, b) for p, (a, b) in changed.items()
                if (a in OUT_LIKE) != (b in OUT_LIKE) or (b in OUT_LIKE and a not in OUT_LIKE)}
    print(f"{asof}: {len(before)} players in the overnight view, {len(after)} at the cutoff", flush=True)
    print(f"  status changes: {len(changed)}   MATERIAL (availability moved): {len(material)}", flush=True)
    for p, (a, b) in list(material.items())[:12]:
        print(f"    {p:<28} {a} -> {b}", flush=True)
    if not material:
        print("  no material availability change - P2's baseline stands unmodified for every leg")
        return

    # --- map to player_id and find their teams ---------------------------------------------------
    nm = pd.read_sql("SELECT norm_name, player_id FROM nba_ref.player_name_map", conn)
    # ONE NORMALISER (2026-09-25). This had a private norm() that kept name suffixes, while
    # player_name_map is built by nba_names.norm_name, which strips them - so a late Out on any
    # Jr/Sr/II/III player never resolved and never produced a delta. nba_names.py says every component
    # must import from it for exactly this reason.
    import sys as _sys
    _sys.path.insert(0, "nba")
    from nba_names import norm_name as _shared_norm
    def norm(s):
        # The injury report writes "Jackson Jr., Jaren"; the map is keyed on "Jaren Jackson" -> reorder
        # first, THEN apply the one shared normaliser (accents, suffixes, punctuation).
        s = str(s or "")
        if "," in s:
            last, _, first = s.partition(",")
            s = f"{first.strip()} {last.strip()}"
        return _shared_norm(s)
    name_to_id = dict(zip(nm["norm_name"], nm["player_id"].astype(str)))
    now_out = {name_to_id[norm(p)] for p, (a, b) in material.items()
               if b in OUT_LIKE and norm(p) in name_to_id}
    now_in = {name_to_id[norm(p)] for p, (a, b) in material.items()
              if b in IN_LIKE and norm(p) in name_to_id}
    print(f"  newly OUT: {len(now_out)}   newly IN: {len(now_in)}", flush=True)
    if not now_out and not now_in:
        print("  changes did not resolve to known player_ids - no delta written"); return

    # --- affected teams, from today's slate ------------------------------------------------------
    # FROM POSTGRES, ACROSS SEASONS (fixed 2026-09-25). This fetched nba_player_game_log_<season>.json
    # from the raw CDN: stale-cache risk, and on opening night the new season's file does not exist yet
    # (no games played) - a 404 and a crash. Worse, a player's LAST TEAM before the first games is in
    # LAST season's log, which a single-season file cannot see. nba_stats.player_game_log holds every
    # season; a 400-day window back from the slate spans any off-season.
    logs = pd.read_sql("""SELECT nba_player_id::text AS "PLAYER_ID", game_date AS "GAME_DATE",
                                 split_part(matchup, ' ', 1) AS "TEAM", min AS "MIN"
                          FROM nba_stats.player_game_log
                          WHERE game_date < %s AND game_date >= %s::date - 400""",
                       conn, params=(asof, asof))
    logs["GAME_DATE"] = pd.to_datetime(logs["GAME_DATE"]).dt.date
    logs["MIN"] = pd.to_numeric(logs["MIN"], errors="coerce")
    recent = logs
    last_team = (recent.sort_values("GAME_DATE").drop_duplicates("PLAYER_ID", keep="last")
                 .set_index("PLAYER_ID")["TEAM"].to_dict())
    # ROUND-2 P3#8 (2026-10-08): the CURRENT roster wins over the last game log - an offseason mover (LeBron LAL->PHI in the
    # §31r example) must reallocate his minutes on his NEW team's ladder from opening night, not on last April's team until
    # he has played. Same rule as live_slip_engine's BOARD_SQL (roster first, log second) and the §31r ladder builder.
    roster = pd.read_sql("""SELECT p.nba_player_id::text AS pid, t.abbreviation AS team
                            FROM nba_ref.players p JOIN nba_ref.teams t ON t.team_id = p.team_id
                            WHERE p.active = 1 AND p.nba_player_id IS NOT NULL""", conn)
    # ONE RULE FOR EVERY DATE (2026-11-20, honest recipe): today's roster table does not exist for a past date, so with BT_HONEST the team is the
    # last game's team - the same rule the day builders use (nba/baseline/honest_recipe.py, AS20).
    sys.path.insert(0, "nba/baseline")
    import honest_recipe as _HR
    if _HR.on() or os.environ.get("BT_ROSTER", "") == "as20":   # BT_ROSTER=as20: a past date replayed with the live formula (no roster table then)
        roster = roster.iloc[0:0]
        print("  team resolution: last game's team (honest recipe; roster table not used)", flush=True)
    n_roster_override = 0
    for pid, team in zip(roster["pid"], roster["team"]):
        if team and last_team.get(pid) != team:
            n_roster_override += 1
        if team:
            last_team[pid] = team
    print(f"  team resolution: {len(roster):,} rostered players; {n_roster_override} differ from the last game log (roster wins)", flush=True)
    teams = {last_team.get(p) for p in (now_out | now_in)} - {None}
    print(f"  affected teams: {sorted(teams)}", flush=True)

    # --- reallocate minutes within each affected team --------------------------------------------
    # Proportional to each remaining player's recent share - the shape the baseline allocator uses.
    mpg = (recent[recent["GAME_DATE"] >= datetime.fromisoformat(asof).date() - timedelta(days=30)]
           .groupby("PLAYER_ID")["MIN"].mean().to_dict())
    lad = pd.read_sql("""SELECT player_id, prop, line, ladder_offset, p_more, p_less, proj_min, anchor
                         FROM nba_score.baseline_history
                         WHERE game_date = %s AND period = 'FULL'""", conn, params=(asof,))
    if lad.empty:
        print(f"  no baseline for {asof} - P2 must run first"); return
    lad["player_id"] = lad["player_id"].astype(str)
    # PLAYER-LEVEL PROJECTED MINUTES (Fix 6, 2026-10-30). proj_min is a PLAYER quantity - one value per player per
    # date, measured identical across every prop on 2026-10-29 (76 of 76 players) - but the combos builder (pra /
    # pts_ast / pts_reb / reb_ast / stocks / fantasy_score) and double_double store it as NULL. pandas turns NULL
    # into NaN and `float(NaN or 0)` is NaN (NaN is truthy), so every combo leg of every affected-team teammate got
    # NaN probabilities and was DROPPED (2026-10-29: 6,732 rows) - the teammate reallocation silently never reached
    # the combo ladders (COMPASS fact 134: ALL legs get a final HP). Fill each player's NULL rows from his own
    # non-NULL rows (max skips NaN). A player with no minutes projection at all stays NaN, is skipped below, and is
    # counted in the line printed here.
    lad["proj_min"] = pd.to_numeric(lad["proj_min"], errors="coerce")
    _n_pm_null = int(lad["proj_min"].isna().sum())
    lad["proj_min"] = lad.groupby("player_id")["proj_min"].transform("max")
    print(f"  proj_min NULL on {_n_pm_null:,} ladder rows (combos / double_double); after the player-level fill "
          f"{int(lad['proj_min'].isna().sum()):,} remain (players with no minutes projection at all)", flush=True)
    lad["team"] = lad["player_id"].map(last_team)
    aff = lad[lad["team"].isin(teams)].copy()
    print(f"  legs on affected teams: {len(aff):,} of {len(lad):,}", flush=True)
    # WHY A ZERO CAN HAPPEN, made visible. If the newly-OUT players have no ladder rows, there are no
    # minutes to redistribute FROM and every team trips the net<1.0 skip - which looks identical to
    # "nothing changed". Print the intersection so the two cases are never confused again.
    in_ladder = set(lad["player_id"])
    print(f"  newly-OUT players WITH ladder rows: {len(now_out & in_ladder)} of {len(now_out)}", flush=True)
    if now_out and not (now_out & in_ladder):
        print("  -> none of the newly-OUT players have ladder rows. They were already excluded from "
              "the baseline (known out overnight), so there is nothing to reallocate.", flush=True)

    out_rows = []

    def mins(pid):
        """recent minutes, NaN-safe. `float(x or 0)` is a TRAP here: NaN is TRUTHY, so `NaN or 0`
        returns NaN, not 0 - one player with NaN minutes poisoned wsum, then share, gain, ratio and
        every resulting probability. The first reallocation run wrote 6,748 NaN overrides this way."""
        v = mpg.get(pid)
        try:
            v = float(v)
        except (TypeError, ValueError):
            return 0.0
        return 0.0 if v != v else v          # v != v is True only for NaN

    for team, g in aff.groupby("team"):
        pids = set(g["player_id"])
        freed = sum(mins(p) for p in (now_out & pids))
        added = sum(mins(p) for p in (now_in & pids))
        net = freed - added
        if abs(net) < 1.0:
            continue
        stay = [p for p in pids if p not in now_out]
        wsum = sum(mins(p) for p in stay) or 1.0
        for r in g.itertuples(index=False):
            if r.player_id in now_out:
                # 🔴 DO NOT REWRITE HIS OWN LEGS (fixed 2026-09-24, measured). This used to set every one
                # of his legs to 0.001 / 0.999 - "he is OUT" priced as a certainty. Two things make that
                # strictly negative, and the one date this script has ever run proves both:
                #   1. WHEN HE IS GENUINELY OUT, HIS LEGS VOID. A DNP is a void on PrizePicks (verified
                #      reversion rules), so those legs are never graded and the override earns NOTHING.
                #   2. THE ONLY WAY THOSE LEGS GET GRADED IS IF THE LISTING REVERSED - i.e. exactly when
                #      the override is maximally wrong. 2025-11-29: Klay Thompson was listed Out
                #      (Management) at 14:30 and 15:30 ET, UPGRADED to Available at 16:30, and played
                #      25.9 minutes for 23 points. His 828 legs were priced at 0.001/0.999.
                # Measured on that date, split by reason: teammate `reallocated` legs IMPROVED
                # (log-loss 0.6119 -> 0.6076, n=341), his own `now_out` legs went 0.8326 -> 5.7938
                # (n=93, SEVEN TIMES worse). Zero upside, unbounded downside.
                # The row is still written - it is the record that he was ruled out - but new_hp equals
                # old_hp, so no consumer is misled. A status is not a certainty: measured P(plays) at the
                # cutoff is Out 0.002, Doubtful 0.010, Questionable 0.469 (nba_score.availability_p_plays),
                # and "Management" listings like this one are the most reversal-prone class of all.
                out_rows.append((asof, r.player_id, r.prop, float(r.line), "Over",
                                 float(r.p_more), float(r.p_more), "now_out_flag_only"))
                out_rows.append((asof, r.player_id, r.prop, float(r.line), "Under",
                                 float(r.p_less), float(r.p_less), "now_out_flag_only"))
                continue
            share = mins(r.player_id) / wsum
            gain = net * share
            # NaN-SAFE (same trap as mins(): `float(NaN or 0)` is NaN). A NaN base_min is skipped, never written.
            base_min = float(r.proj_min) if (r.proj_min is not None and r.proj_min == r.proj_min) else 0.0
            if base_min <= 0 or abs(gain) < 0.5 or gain != gain:
                continue
            # scale the projection by the minutes ratio, then shift the rung in log-odds by the
            # implied change in the mean. A minutes-proportional scale is the allocator's own shape.
            ratio = (base_min + gain) / base_min
            for side, p in (("Over", float(r.p_more)), ("Under", float(r.p_less))):
                p = min(max(p, 1e-4), 1 - 1e-4)
                lo = np.log(p / (1 - p))
                # more minutes -> higher mean -> Over more likely; sensitivity from the rung distance
                sens = 1.0 + 0.15 * abs(int(r.ladder_offset or 0))
                shift = (ratio - 1.0) * sens * (1.0 if side == "Over" else -1.0)
                out_rows.append((asof, r.player_id, r.prop, float(r.line), side,
                                 p, float(1 / (1 + np.exp(-(lo + shift)))), "reallocated"))

    if not out_rows:
        print("  no legs moved materially - nothing written"); return
    # NEVER WRITE A NaN. The first reallocation run produced 6,748 NaN probabilities and they would have
    # gone straight into the scorer - a NaN hit probability is worse than a missing one, because it
    # looks like data. Drop them and say how many, loudly.
    clean = [r for r in out_rows if r[6] == r[6] and r[5] == r[5]]
    dropped = len(out_rows) - len(clean)
    if dropped:
        print(f"  DROPPED {dropped:,} rows with NaN probabilities - investigate, this should be 0",
              flush=True)
    out_rows = clean
    if not out_rows:
        print("  every row was NaN - nothing written"); return
    with conn.cursor() as cur:
        cur.executemany("""INSERT INTO nba_score.availability_delta
            (game_date, player_id, prop, line, side, old_hp, new_hp, reason)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (game_date, player_id, prop, line, side) DO UPDATE
              SET new_hp = EXCLUDED.new_hp, reason = EXCLUDED.reason""", out_rows)
    conn.commit()
    # LABEL FIX (Fix 6): now-OUT rows are written with reason 'now_out_flag_only' (since 2026-09-24), so the old test
    # `reason == "now_out"` was always 0 and the log said "0 now-OUT" on a day with 7 newly-OUT players.
    n_out = sum(1 for r in out_rows if str(r[7]).startswith("now_out"))
    print(f"\nwrote {len(out_rows):,} overrides ({n_out:,} now-OUT flag-only rows [new_hp = old_hp by design], "
          f"{len(out_rows)-n_out:,} reallocated teammates)", flush=True)
    conn.close()


if __name__ == "__main__":
    main()
