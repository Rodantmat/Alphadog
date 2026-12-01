#!/usr/bin/env python3
"""
NBA PRODUCTION: build the BASELINE LADDER for a day (BT_ASOF=YYYY-MM-DD, default today) with the certified recipe.

Single source of truth: this script loads nba/backtest/classification_ladder_v12.py (the certified two-season
recipe) and applies the production edits as string patches, each asserting on its anchor so any drift in the
harness fails loudly here instead of silently diverging. The backtest on a past day IS the production
computation (every feature is shift(1)-based); production differs only in:
  1. VIRTUAL SLATE ROWS - today's player-game rows do not exist yet: built from the schedule (games on ASOF,
     status not final; BT_REPLAY=1 allows final games to replay a past day) and each team's recent roster
     (players who appeared in the team's last 3 games). Outcomes NaN; features computed like any other row.
  2. DAILY-EXACT WALK-FORWARD - for each current-season month the empirical tables use every completed game
     strictly before the month's first slate day (the backtest used a 1-month lag for conservatism).
  3. OUTPUT - the ladder (player x prop x rung x side x P) for ASOF -> nba/data/nba_baseline_ladder_<ASOF>.json
     (+ _latest.json; loaded to Postgres nba_score.baseline_ladder by the loader worker). No metrics.
Validated 2026-09-09 by replaying 2026-03-15: 7 games, 194 roster rows -> 173 projected players, 4,498 ladder rows.
Roster rows include DNPs (43 of 173 that day) - the enrichment layer (injury report / confirmed lineups) removes them.
Run per prop pair in Actions (BT_PROPS) like the backtest; each pair ~8 min.
"""
import os
from pathlib import Path

SRC = Path("nba/backtest/classification_ladder_v12.py").read_text()


def rep(s, old, new):
    assert old in s, f"production patch anchor not found: {old[:80]!r}"
    return s.replace(old, new)


# THE HONEST RECIPE (2026-11-20, owner: one formula for every date): nba/baseline/honest_recipe.py, switch BT_HONEST
import sys as _hsys
_hsys.path.insert(0, "nba/baseline")
import honest_recipe as _HR
s = _HR.harness(SRC)
print("honest recipe:", "ON" if _HR.on() else "off", flush=True)
# LADDER DEPTH: the certified recipe uses LADDER_STEPS = 6 (anchor +/- 6). The 2026-03-15 board coverage
# check showed demons on high scorers reaching roughly anchor + 10 on points and the points-based combos
# (102 pts_reb legs, 81 pts_ast, 69 pra, 60 points out of ladder range). Extending the range only ADDS
# rungs - offsets 0..6 keep their exact computation and the certification for them is untouched; deeper
# rungs with too few samples fall through the existing hierarchy to the parametric, which is the designed
# behaviour. Override with BT_LADDER_STEPS.
s = rep(s, '''MAX_TIERS = 24; MIN_PER_TIER = 15; TIER_BLEND_K = 5; LADDER_STEPS = 6''',
'''MAX_TIERS = 24; MIN_PER_TIER = 15; TIER_BLEND_K = 5; LADDER_STEPS = int(os.environ.get("BT_LADDER_STEPS", "10"))''')
s = rep(s, '''TRAIN = os.environ.get("BT_TRAIN", "2023-24,2024-25").split(","); TEST = [os.environ.get("BT_TEST", "2025-26")]; SEASONS = TRAIN + TEST''',
'''from datetime import date as _date
ASOF = _date.fromisoformat(os.environ.get("BT_ASOF", str(_date.today())))
def _season_of(d_):
    y = d_.year if d_.month >= 10 else d_.year - 1
    return f"{y}-{str(y + 1)[-2:]}"
_cur = _season_of(ASOF)
_all = sorted({p.name.split("nba_player_game_log_")[1][:7].replace("_", "-") for p in Path("nba/data").glob("nba_player_game_log_20*.json") if "_q" not in p.name and __import__("re").match(r"^\\d{4}_\\d{2}\\.json$", p.name.split("nba_player_game_log_")[1])})
TEST = [_cur if _cur in _all else _all[-1]]; TRAIN = [x for x in _all if x < TEST[0]][-2:]; SEASONS = TRAIN + TEST
print("ASOF", ASOF, "| history seasons", TRAIN, "| current", TEST)''')
# EMPTY SEASON FILES NEVER CHANGE A DTYPE (2026-10-08, certification round 2 - found by the sim-slate rerun 37749440843).
# The current season's placeholder (nba/ensure_season_files.py) has zero records, so its frame has NO columns; concatenating
# it turned PLAYER_ID / TEAM_ID into float64 ("201935.0"), every roster id stopped matching, the slate had 0 virtual rows and
# the recipe died with ZeroDivisionError. Empty frames are dropped from every concat (the season label is TEST, not the file).
s = rep(s, '''players = pd.concat(P, ignore_index=True); teams = pd.concat(T, ignore_index=True); teams_adv = pd.concat(TA, ignore_index=True)''',
'''def _cat(frames):
    kept = [f_ for f_ in frames if len(f_)]
    return pd.concat(kept if kept else frames, ignore_index=True)
# POSTSEASON (strategy §31w P-6, 2026-10-08). On a play-in / playoff morning the current season's play-in + playoff box scores
# (nba_player_game_log_postseason_<slug>.json etc., kept current by P2A's postseason delta) are appended to the season frames
# under the season's own label - EXACTLY what the certified postseason history did (build_baseline_history_postseason.py P1),
# so rolling form, minutes and the last-3-games roster run straight on from the regular season into the playoffs. In the
# regular season the files do not exist yet -> nothing is appended and nothing changes.
for _nm, _lst in (("nba_player_game_log", P), ("nba_team_game_log", T), ("nba_team_game_log_advanced", TA)):
    _pp = DATA / f"{_nm}_postseason_{SLUG[TEST[0]]}.json"
    if _pp.exists():
        _x = load(_pp)
        if len(_x):
            _x["season"] = TEST[0]; _lst.append(_x)
            print(f"[postseason] {_pp.name}: {len(_x)} rows appended to {TEST[0]}", flush=True)
players = _cat(P); teams = _cat(T); teams_adv = _cat(TA)''')
s = rep(s, '''ff = pd.concat(FF, ignore_index=True); sc = pd.concat(SC, ignore_index=True)''',
'''for _nm, _lst in (("team_four_factors", FF), ("team_scoring", SC)):           # postseason factor logs (history P2)
    _pp = DATA / f"nba_backfill_{_nm}_postseason_{SLUG[TEST[0]]}.json"
    if _pp.exists():
        _x = pd.DataFrame(json.loads(_pp.read_text()).get("records", []))
        if len(_x):
            _x["season"] = TEST[0]; _lst.append(_x)
ff = _cat(FF); sc = _cat(SC)''')
s = rep(s, '''teams_adv = teams_adv.merge(teams[["season", "TEAM_ID", "GAME_ID", "GAME_DATE"]], on=["season", "TEAM_ID", "GAME_ID"], how="inner")''',
'''# SHAPE PARITY (fixed 2026-09-24). The season backfill wrote the advanced team log in a SLIM shape
# without GAME_DATE, and the recipe merges GAME_DATE in from `teams`. The daily delta sync writes the
# FULL stats.nba.com shape, WITH GAME_DATE. Once the current season's file is delta-synced, the
# concatenated teams_adv carries its own GAME_DATE, the merge yields GAME_DATE_x / GAME_DATE_y, and
# line "teams_adv[teams_adv['GAME_DATE'] < ASOF]" dies with KeyError: 'GAME_DATE' - every in-season
# day, and on every replay after the first sync (reproduced 2026-09-24 on 2026-04-10, twice). The merge
# supplies GAME_DATE from `teams` either way, so dropping the column first changes NO number.
teams_adv = teams_adv.drop(columns=["GAME_DATE"], errors="ignore")
teams_adv = teams_adv.merge(teams[["season", "TEAM_ID", "GAME_ID", "GAME_DATE"]], on=["season", "TEAM_ID", "GAME_ID"], how="inner")
players["PLAYER_ID"] = players["PLAYER_ID"].astype(str)
_sched = json.loads((DATA / "nba_schedule_current.json").read_text()).get("games", [])
if os.environ.get("BT_REPLAY", "0") == "1" and (DATA / "nba_schedule_history.json").exists():   # replay of a past season's date (2026-11-20)
    _sched = _sched + json.loads((DATA / "nba_schedule_history.json").read_text()).get("games", [])
_replay = os.environ.get("BT_REPLAY", "0") == "1"
_slate = [g_ for g_ in _sched if str(g_.get("game_date", ""))[:10] == str(ASOF) and (_replay or int(g_.get("game_status") or 1) != 3)]
players = players[players["GAME_DATE"] < ASOF]; teams = teams[teams["GAME_DATE"] < ASOF]; teams_adv = teams_adv[teams_adv["GAME_DATE"] < ASOF]
v_players, v_teams = [], []
# CURRENT ROSTER (§31r, 2026-10-05). The roster per game used to be ONLY the team's last-3-games participants: a traded player
# was not projected for his new team until he had played for it (and could be projected for his old one), a player back from
# an absence > 3 games was not projected on his return night, and opening week used the PRIOR season's last 3 games (offseason
# moves ignored). Measured: 2.62% / 2.95% of board player-days that actually played were unprojectable in 2024-25 / 2025-26 -
# yet the certified backtest history DID score them (replay builder), so including them restores parity. The roster is now the
# same-morning commonallplayers file (P2B refreshes it daily): recent participants still on the team + every current-roster
# player with game history; players now on another team are removed. Missing / empty file -> exactly the old behaviour.
_cur_team = {}
_cr_path = DATA / "nba_players_current.json"
if _cr_path.exists():
    for _p in json.loads(_cr_path.read_text()).get("players", []):
        if _p.get("team_id") and str(_p.get("roster_status")) in ("1", "1.0", "True", "true"):
            _cur_team[str(_p["id"])] = str(_p["team_id"])
print(f"current roster (§31r): {len(_cur_team)} rostered players" + ("" if _cur_team else " - FILE MISSING OR EMPTY: last-3-games rosters only (old behaviour)"))
_hist_ids = set(players["PLAYER_ID"])
_ros_added = _ros_dropped = _ros_nohist = 0
# BT_ROSTER=as20 (2026-11-30, back-data rebuild with the LIVE formula): a past date has no daily roster file, so its roster is reconstructed
# with the as-of rule AS20 (last game for this team, among the team's last 20 games) while every other number stays the live formula (BT_HONEST=0).
_AS20 = os.environ.get("BT_HONEST", _HR.DEFAULT) == "1" or os.environ.get("BT_ROSTER", "") == "as20"
_last_tg, _team_last20 = {}, {}
if _AS20:
    _srt = players.sort_values("GAME_DATE")
    _last_tg = {p_: (t_, g_) for p_, t_, g_ in zip(_srt["PLAYER_ID"], _srt["TEAM_ID"].astype(str), _srt["GAME_ID"].astype(str))}
    _tg = teams.sort_values("GAME_DATE")
    for t_, grp_ in _tg.groupby(_tg["TEAM_ID"].astype(str)):
        _team_last20[t_] = set(grp_["GAME_ID"].astype(str).drop_duplicates().tail(20))
    print(f"roster rule AS20 (honest): {len(_last_tg)} players with history", flush=True)
for g_ in _slate:
    gid = str(g_["game_id"]); hid = str(g_["home_team_id"]); aid = str(g_["away_team_id"]); ht = g_.get("home_team_tricode", "HOME"); at = g_.get("away_team_tricode", "AWAY")
    for tid, is_h in ((hid, True), (aid, False)):
        if _AS20:   # ONE ROSTER RULE live and on any past date (2026-11-20): last game for this team, within the team's last 20 games
            roster = [p_ for p_, (t_, g_) in _last_tg.items() if t_ == tid and g_ in _team_last20.get(tid, set())]
            mu = f"{ht} vs. {at}" if is_h else f"{at} @ {ht}"
            for pid in roster: v_players.append({"season": TEST[0], "PLAYER_ID": pid, "TEAM_ID": tid, "GAME_ID": gid, "GAME_DATE": ASOF, "MATCHUP": mu})
            v_teams.append({"season": TEST[0], "TEAM_ID": tid, "GAME_ID": gid, "GAME_DATE": ASOF, "MATCHUP": mu})
            continue
        recent = players[(players["TEAM_ID"] == tid) & (players["season"] == TEST[0])].sort_values("GAME_DATE")
        last_games = recent["GAME_ID"].drop_duplicates().tail(3).tolist()
        _recent_roster = recent[recent["GAME_ID"].isin(last_games)]["PLAYER_ID"].unique().tolist()
        # now on another team -> removed; on NO roster (retired / unsigned since last season's final games) -> removed too
        # (round-2 P2B#14, 2026-10-08: opening-week ghost rows). With no roster file the old last-3 rule stands.
        # (a replay of a past slate keeps the §31r rule - today's roster file says nothing about who was unsigned back then)
        roster = [p_ for p_ in _recent_roster if ((_cur_team.get(p_, tid) == tid) if (_replay or not _cur_team) else (_cur_team.get(p_) == tid))]
        _ros_dropped += len(_recent_roster) - len(roster)
        for p_, t_ in _cur_team.items():                                              # today's roster: traded-in / returning / new
            if t_ == tid and p_ not in roster:
                if p_ in _hist_ids:
                    roster.append(p_); _ros_added += 1
                else:
                    _ros_nohist += 1                                                  # no game history: cannot be modelled
        mu = f"{ht} vs. {at}" if is_h else f"{at} @ {ht}"
        for pid in roster: v_players.append({"season": TEST[0], "PLAYER_ID": pid, "TEAM_ID": tid, "GAME_ID": gid, "GAME_DATE": ASOF, "MATCHUP": mu})
        v_teams.append({"season": TEST[0], "TEAM_ID": tid, "GAME_ID": gid, "GAME_DATE": ASOF, "MATCHUP": mu})
if v_players:
    players = pd.concat([players, pd.DataFrame(v_players)], ignore_index=True)
    teams = pd.concat([teams, pd.DataFrame(v_teams)], ignore_index=True)
    teams_adv = pd.concat([teams_adv, pd.DataFrame(v_teams)], ignore_index=True)
print(f"slate {ASOF}: {len(_slate)} games, {len(v_players)} virtual player rows")
print(f"current roster (§31r): +{_ros_added} rostered players with history added, -{_ros_dropped} now on another team removed, "
      f"{_ros_nohist} rostered without game history (not modellable)")
# DAY-BEFORE INJURY REPORT (baseline version of A1/A2, owner reassignment 2026-09-09): statuses AS KNOWN at the baseline
# cutoff (game day 09:00 ET, nba/nba_asof.py) from the official report snapshots. Out/Doubtful -> removed from the slate;
# Questionable/Probable/Available -> kept (P(plays) weighting comes with the measured priors). Teammates of an OUT player
# get a with/without MINUTES multiplier measured from their own history (games the OUT player missed vs played).
# Production reads nba_injury_report_current.json; replay reads the season backfill file. No file -> no-op (fallback).
INJ_OUT_IDS, INJ_STATUS = {}, {}
if os.environ.get("BT_INJURY", "1") == "1" and v_players:
    import sys as _sys, unicodedata as _ud, re as _re
    _sys.path.insert(0, "nba")
    try:
        from nba_asof import status_asof, cutoff_ts, BASELINE_CUTOFF_LOCAL, PHASE1_CUTOFF_LOCAL, PHASE2_CUTOFF_LOCAL, load_injury_rows
        _cut_name = os.environ.get("BT_CUTOFF", "baseline").lower()
        _cut = {"baseline": BASELINE_CUTOFF_LOCAL, "phase1": PHASE1_CUTOFF_LOCAL, "phase2": PHASE2_CUTOFF_LOCAL}.get(_cut_name, BASELINE_CUTOFF_LOCAL)
        _rows = load_injury_rows(DATA, TEST[0].replace('-', '_'))
        _st = status_asof(_rows, str(ASOF), cutoff_ts(str(ASOF), _cut)) if _rows else {}
        def _norm(x): return _re.sub(r"[^a-z]", "", _ud.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().lower())
        _idx = json.loads((DATA / "nba_all_players.json").read_text()).get("records", []) if (DATA / "nba_all_players.json").exists() else []
        _name_to_id = {_norm(r_.get("DISPLAY_LAST_COMMA_FIRST")): str(r_["PERSON_ID"]) for r_ in _idx}
        # round-2 P2B#4 (2026-10-08): the weekly register (P1) lacked 34 of the 616 rostered players on 10-07 (newcomers,
        # two-ways); the DAILY roster file (P2B's own commonallplayers refresh) resolves them too, so an OUT newcomer is
        # removed from the slate and his teammates get the with/without multiplier. Register entries win on a clash.
        if _cr_path.exists():
            for _p in json.loads(_cr_path.read_text()).get("players", []):
                _k = _norm(_p.get("last_comma_first"))
                if _k and _k not in _name_to_id and _p.get("id") is not None:
                    _name_to_id[_k] = str(_p["id"])
        _TEAM_TRI = {"Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN", "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE", "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET", "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND", "LA Clippers": "LAC", "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP", "New York Knicks": "NYK", "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS", "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS"}
        _tri_to_tid = {}
        for g_ in _slate: _tri_to_tid[g_.get("home_team_tricode")] = str(g_["home_team_id"]); _tri_to_tid[g_.get("away_team_tricode")] = str(g_["away_team_id"])
        _unmatched = 0
        for (team_, name_), (status_, rc_, ts_) in _st.items():
            pid_ = _name_to_id.get(_norm(name_)); tid_ = _tri_to_tid.get(_TEAM_TRI.get(team_))
            if pid_ is None: _unmatched += 1; continue
            INJ_STATUS[(tid_, pid_)] = (status_, rc_)
            if status_ in ("Out", "Doubtful"): INJ_OUT_IDS.setdefault(tid_, set()).add(pid_)
        _n_before = len(players)
        _drop = players["GAME_DATE"].eq(ASOF) & players.apply(lambda r_: r_["PLAYER_ID"] in INJ_OUT_IDS.get(r_["TEAM_ID"], set()), axis=1)
        players = players[~_drop].reset_index(drop=True)
        print(f"injury report at cutoff: {len(_st)} statuses, {sum(len(v) for v in INJ_OUT_IDS.values())} Out/Doubtful on the slate, {_n_before - len(players)} virtual rows removed, {_unmatched} names unmatched")
    except Exception as _exc:  # noqa: BLE001
        print("injury report step skipped:", _exc)''')
s = rep(s, '''    pg["proj_min"] = pg["proj_min"] * pg["ramp_mult"].clip(0.5, 1.05)''',
'''    pg["proj_min"] = pg["proj_min"] * pg["ramp_mult"].clip(0.5, 1.05)
# WITH/WITHOUT minutes multiplier for teammates of OUT players (measured per player from own history; shrunk by n)
if INJ_OUT_IDS:
    _hist = pg[(pg["GAME_DATE"] < ASOF) & (pg["season"] == TEST[0]) & pg["competitive"]]
    _pres = _hist.groupby(["TEAM_ID", "GAME_ID"])["PLAYER_ID"].apply(set).to_dict()
    _mult = {}
    for tid_, outs_ in INJ_OUT_IDS.items():
        _tg = _hist[_hist["TEAM_ID"] == tid_]
        if _tg.empty: continue
        _wo_games = {g_ for (t_, g_), s_ in _pres.items() if t_ == tid_ and any(o_ not in s_ for o_ in outs_)}
        _w_games = {g_ for (t_, g_), s_ in _pres.items() if t_ == tid_ and all(o_ in s_ for o_ in outs_)}
        for pid_, grp_ in _tg.groupby("PLAYER_ID"):
            if pid_ in outs_: continue
            mw = grp_[grp_["GAME_ID"].isin(_w_games)]["MINF"]; mwo = grp_[grp_["GAME_ID"].isin(_wo_games)]["MINF"]
            if len(mwo) >= 3 and len(mw) >= 3 and mw.mean() > 0:
                k_ = len(mwo) / (len(mwo) + 5.0); _mult[(tid_, pid_)] = float(np.clip(1 + k_ * (mwo.mean() / mw.mean() - 1), 0.75, 1.4))
    _is_v = pg["GAME_DATE"].eq(ASOF)
    pg["inj_min_mult"] = [ _mult.get((t_, p_), 1.0) if v_ else 1.0 for t_, p_, v_ in zip(pg["TEAM_ID"], pg["PLAYER_ID"], _is_v)]
    pg["proj_min"] = pg["proj_min"] * pg["inj_min_mult"]
    print(f"with/without minutes multipliers applied to {sum(1 for v in _mult.values() if v != 1.0)} teammates; mean {np.mean(list(_mult.values())) if _mult else 1:.3f}")''')
s = rep(s, '''for c in ["PTS", "REB", "AST", "FG3M", "FG3A", "PF", "BLK", "STL", "TOV", "FGA", "FTM", "FTA"]: players[c] = pd.to_numeric(players[c], errors="coerce").fillna(0)''',
'''for c in ["PTS", "REB", "AST", "FG3M", "FG3A", "PF", "BLK", "STL", "TOV", "FGA", "FTM", "FTA"]:
    players[c] = pd.to_numeric(players[c], errors="coerce"); _h = players["GAME_DATE"] < ASOF
    players.loc[_h, c] = players.loc[_h, c].fillna(0)''')
s = rep(s, '''        hist = d[(d["season"].isin(TRAIN) | (d["ym_dt"] < month)) & d["tier"].notna()]''',
'''        _t0 = test["GAME_DATE"].min()
        hist = d[(d["GAME_DATE"] < _t0) & d[col].notna() & d["tier"].notna()]''')
# The same replacement build_baseline_history.py makes: put the two components on every reliability row so
# the emission above can carry them. The recipe's rel frame does not have them by default.
s = rep(s, '''            rel = pd.DataFrame({"prop": prop, "offset": off, "p_over": p_over, "p_param": p_param, "actual": actual_over, "anchor": test["anchor"].values, "line": line.values, "PLAYER_ID": test["PLAYER_ID"].values, "GAME_ID": test["GAME_ID"].values, "season": test["season"].values, "role_tier": test["role_tier"].values, "var_band": test["var_band"].values, "used_emp": ~np.isnan(p_emp), "month": str(month)})''',
        '''            rel = pd.DataFrame({"prop": prop, "offset": off, "p_over": p_over, "p_param": p_param, "actual": actual_over, "anchor": test["anchor"].values, "line": line.values, "PLAYER_ID": test["PLAYER_ID"].values, "GAME_ID": test["GAME_ID"].values, "season": test["season"].values, "role_tier": test["role_tier"].values, "var_band": test["var_band"].values, "used_emp": ~np.isnan(p_emp), "month": str(month), "proj_min": test["proj_min"].values, "rate36": test["rate36"].values})''')
s = rep(s, '''def brier(p, y): return float(np.mean((p - y) ** 2))''',
'''_ladder = rel[rel["month"] == str(pd.Period(ASOF, freq="M"))].copy()
_vp = pd.DataFrame(v_players)[["PLAYER_ID", "GAME_ID", "TEAM_ID"]].drop_duplicates() if v_players else pd.DataFrame(columns=["PLAYER_ID", "GAME_ID", "TEAM_ID"])
_ladder = _ladder.merge(_vp, on=["PLAYER_ID", "GAME_ID"], how="inner")
# rungs below the natural floor collapse onto the same 0.5 line -> keep one row per distinct (player, game, prop, line)
_ladder = _ladder.sort_values("offset").drop_duplicates(subset=["PLAYER_ID", "GAME_ID", "prop", "line"], keep="last")
# COMPONENTS EMITTED (2026-09-25, parity with build_baseline_history.py): proj_min and rate36 are what the
# availability delta re-derives rungs from and what the confidence refit reads through the covering
# index. The backfill carried them (0% NULL); the daily artifact did not, so every in-season row would
# have loaded NULL - the delta's reallocation NaN-dropped on every leg and the confidence features went
# silent. Same rows, same fields, both paths.
out_rows = [{"player_id": r.PLAYER_ID, "team_id": r.TEAM_ID, "game_id": r.GAME_ID, "game_date": str(ASOF), "prop": r.prop, "period": "FULL", "line": float(r.line), "anchor": float(r.anchor), "offset": int(r.offset),
             "p_more": round(float(r.p_over), 4), "p_less": round(float(1 - r.p_over), 4), "p_raw": round(float(r.p_raw), 4), "role_tier": r.role_tier, "var_band": r.var_band, "used_emp": bool(r.used_emp),
             "proj_min": round(float(getattr(r, "proj_min", np.nan)), 3) if np.isfinite(getattr(r, "proj_min", np.nan)) else None,
             "rate36": round(float(getattr(r, "rate36", np.nan)), 4) if np.isfinite(getattr(r, "rate36", np.nan)) else None} for r in _ladder.itertuples(index=False)]
_meta = {"asof": str(ASOF), "history_seasons": TRAIN, "current_season": TEST[0], "slate_games": len(_slate), "players": int(_ladder["PLAYER_ID"].nunique()), "rows": len(out_rows), "props": sorted(_ladder["prop"].unique().tolist()),
         "recipe": "classification_ladder_v12 (certified two-season recipe) + production patches", "factor_fits": FACTOR_FITS, "role_minutes_multiplier": {k: round(float(v), 4) for k, v in ROLE_MIN_MULT.items()}}
_tag = ("_" + os.environ["BT_PROPS"].replace(",", "-")) if os.environ.get("BT_PROPS") else ""
(DATA / f"nba_baseline_ladder_{ASOF}{_tag}.json").write_text(json.dumps({"meta": _meta, "ladder": out_rows}))
print("LADDER:", {k: v for k, v in _meta.items() if k != "factor_fits"})
raise SystemExit(0)


def brier(p, y): return float(np.mean((p - y) ** 2))''')

os.environ.setdefault("BT_TAG", "prod")
exec(compile(s, "classification_ladder_v12[production]", "exec"))
