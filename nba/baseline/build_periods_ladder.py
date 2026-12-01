#!/usr/bin/env python3
"""
NBA PRODUCTION: period props (1Q, 1H, 2H, 4Q) for a day, as a patcher over the certified nba/backtest/periods_ladder_v1.py.
One (period, prop) per call, like the backtest: BT_PERIODS=q4 BT_PROPS=points [BT_OT=exclude] BT_ASOF=YYYY-MM-DD.
Virtual slate rows are appended to the full-game log (schedule x last-3-games roster); quarter columns for those rows are
NaN -> 0 by the harness's fill, which only ever feeds SHIFTED features, never the slate row's own prediction.
Output: nba/data/nba_baseline_ladder_<ASOF>_periods_<period>_<prop>_<ot>.json  (period label + ot_rule in every row).
Validated 2026-09-09 on the 2026-03-15 replay (4Q points): 1,574 rows, 175 players.
"""
import os
from datetime import date as _date
from pathlib import Path

ASOF = _date.fromisoformat(os.environ.get("BT_ASOF", str(_date.today())))
def _season_of(d_):
    y = d_.year if d_.month >= 10 else d_.year - 1
    return f"{y}-{str(y + 1)[-2:]}"
_cur = _season_of(ASOF)
_all = sorted({p.name.split("nba_player_game_log_")[1][:7].replace("_", "-") for p in Path("nba/data").glob("nba_player_game_log_20*.json") if "_q" not in p.name and __import__("re").match(r"^\d{4}_\d{2}\.json$", p.name.split("nba_player_game_log_")[1])})
TEST = _cur if _cur in _all else _all[-1]; TRAIN = [x for x in _all if x < TEST][-2:]
os.environ["BT_TEST"] = TEST; os.environ["BT_TRAIN"] = ",".join(TRAIN)

SRC = Path("nba/backtest/periods_ladder_v1.py").read_text()


def rep(s, old, new):
    assert old in s, f"production patch anchor not found: {old[:80]!r}"
    return s.replace(old, new)


# THE HONEST RECIPE (2026-11-20, owner: one formula for every date): nba/baseline/honest_recipe.py, switch BT_HONEST
import sys as _hsys
_hsys.path.insert(0, "nba/baseline")
import honest_recipe as _HR
s = _HR.periods(SRC)
print("honest recipe:", "ON" if _HR.on() else "off", flush=True)
# SHAPE PARITY (fixed 2026-09-24, same defect as build_baseline_ladder.py): the delta-synced current-season
# advanced team log carries GAME_DATE, the backfilled seasons do not; concatenated, the merge below yields
# GAME_DATE_x / GAME_DATE_y and the sort_values / groupby on GAME_DATE dies. The merge supplies GAME_DATE
# from `teams` either way, so dropping the column first changes no number.
s = rep(s, '''teams_adv = teams_adv.merge(teams[["season", "TEAM_ID", "GAME_ID", "GAME_DATE"]], on=["season", "TEAM_ID", "GAME_ID"], how="inner").sort_values(["season", "TEAM_ID", "GAME_DATE"])''',
'''teams_adv = teams_adv.drop(columns=["GAME_DATE"], errors="ignore")
teams_adv = teams_adv.merge(teams[["season", "TEAM_ID", "GAME_ID", "GAME_DATE"]], on=["season", "TEAM_ID", "GAME_ID"], how="inner").sort_values(["season", "TEAM_ID", "GAME_DATE"])''')
# empty season placeholders never change a dtype (round 2, 2026-10-08; see build_baseline_ladder.py): drop empty frames
s = rep(s, '''full = pd.concat(full, ignore_index=True); teams = pd.concat(teams, ignore_index=True); teams_adv = pd.concat(teams_adv, ignore_index=True)''',
'''def _cat(frames):
    kept = [f_ for f_ in frames if len(f_)]
    return pd.concat(kept if kept else frames, ignore_index=True)
full = _cat(full); teams = _cat(teams); teams_adv = _cat(teams_adv)''')
s = rep(s, '''    x = pd.concat(qs[q], ignore_index=True); x["GAME_ID"] = x["GAME_ID"].astype(str); x["PLAYER_ID"] = x["PLAYER_ID"].astype(str)''',
'''    x = _cat(qs[q]); x["GAME_ID"] = x["GAME_ID"].astype(str); x["PLAYER_ID"] = x["PLAYER_ID"].astype(str)''')
s = rep(s, '''full["PLAYER_ID"] = full["PLAYER_ID"].astype(str)''',
'''full["PLAYER_ID"] = full["PLAYER_ID"].astype(str)
ASOF_D = pd.Timestamp(os.environ["BT_ASOF"]).date() if os.environ.get("BT_ASOF") else pd.Timestamp.today().date()
_sched = json.loads((DATA / "nba_schedule_current.json").read_text()).get("games", [])
if os.environ.get("BT_REPLAY", "0") == "1" and (DATA / "nba_schedule_history.json").exists():   # replay of a past season's date (2026-11-20)
    _sched = _sched + json.loads((DATA / "nba_schedule_history.json").read_text()).get("games", [])
_replay = os.environ.get("BT_REPLAY", "0") == "1"
_slate = [g_ for g_ in _sched if str(g_.get("game_date", ""))[:10] == str(ASOF_D) and (_replay or int(g_.get("game_status") or 1) != 3)]
full = full[full["GAME_DATE"] < ASOF_D]; teams = teams[teams["GAME_DATE"] < ASOF_D]
v_players, v_teams = [], []
# §31r roster rule, same as the singles builder (round-2 P2B#12, 2026-10-08): last-3-games participants still on the team,
# plus every current-roster player with game history; players now on another team are removed. File missing -> old behaviour.
_cur_team = {}
_cr_path = DATA / "nba_players_current.json"
if _cr_path.exists():
    for _p in json.loads(_cr_path.read_text()).get("players", []):
        if _p.get("team_id") and str(_p.get("roster_status")) in ("1", "1.0", "True", "true"):
            _cur_team[str(_p["id"])] = str(_p["team_id"])
_hist_ids = set(full["PLAYER_ID"])
# BT_ROSTER=as20 (2026-11-30, back-data rebuild with the LIVE formula): a past date has no daily roster file, so its roster is reconstructed
# with the as-of rule AS20 (last game for this team, among the team's last 20 games) while every other number stays the live formula (BT_HONEST=0).
_AS20 = os.environ.get("BT_HONEST", _HR.DEFAULT) == "1" or os.environ.get("BT_ROSTER", "") == "as20"
_last_tg, _team_last20 = {}, {}
if _AS20:
    _srt = full.sort_values("GAME_DATE")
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
            for pid in roster: v_players.append({"season": TEST[0], "PLAYER_ID": pid, "TEAM_ID": tid, "GAME_ID": gid, "GAME_DATE": ASOF_D, "MATCHUP": mu})
            v_teams.append({"season": TEST[0], "TEAM_ID": tid, "GAME_ID": gid, "GAME_DATE": ASOF_D, "MATCHUP": mu})
            continue
        recent = full[(full["TEAM_ID"] == tid) & (full["season"] == TEST[0])].sort_values("GAME_DATE")
        last_games = recent["GAME_ID"].drop_duplicates().tail(3).tolist()
        _recent_roster = recent[recent["GAME_ID"].isin(last_games)]["PLAYER_ID"].unique().tolist()
        roster = [p_ for p_ in _recent_roster if ((_cur_team.get(p_, tid) == tid) if (_replay or not _cur_team) else (_cur_team.get(p_) == tid))]   # P2B#14: no roster -> out (live only)
        for p_, t_ in _cur_team.items():
            if t_ == tid and p_ not in roster and p_ in _hist_ids:
                roster.append(p_)
        mu = f"{ht} vs. {at}" if is_h else f"{at} @ {ht}"
        for pid in roster: v_players.append({"season": TEST[0], "PLAYER_ID": pid, "TEAM_ID": tid, "GAME_ID": gid, "GAME_DATE": ASOF_D, "MATCHUP": mu})
        v_teams.append({"season": TEST[0], "TEAM_ID": tid, "GAME_ID": gid, "GAME_DATE": ASOF_D, "MATCHUP": mu})
_keep_ids = set(teams["GAME_ID"])   # completed games only (before the virtual slate is appended)
teams_adv = teams_adv[teams_adv["GAME_ID"].isin(_keep_ids)]
if v_players:
    full = pd.concat([full, pd.DataFrame(v_players)], ignore_index=True)
    teams = pd.concat([teams, pd.DataFrame(v_teams)], ignore_index=True)
    teams_adv = pd.concat([teams_adv, pd.DataFrame([{"season": r_["season"], "TEAM_ID": r_["TEAM_ID"], "GAME_ID": r_["GAME_ID"]} for r_ in v_teams])], ignore_index=True)
full["MINF"] = full["MIN"].apply(to_min)
print(f"slate {ASOF_D}: {len(_slate)} games, {len(v_players)} virtual player rows")
# DAY-BEFORE INJURY REPORT (same rule as the single-stat builder): Out/Doubtful at the baseline cutoff leave the slate.
if os.environ.get("BT_INJURY", "1") == "1" and v_players:
    import sys as _sys, unicodedata as _ud, re as _re
    _sys.path.insert(0, "nba")
    try:
        from nba_asof import status_asof, cutoff_ts, BASELINE_CUTOFF_LOCAL, load_injury_rows
        _rows = load_injury_rows(DATA, TEST[0].replace('-', '_'))
        _st = status_asof(_rows, str(ASOF_D), cutoff_ts(str(ASOF_D), BASELINE_CUTOFF_LOCAL)) if _rows else {}
        def _norm(x): return _re.sub(r"[^a-z]", "", _ud.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().lower())
        _idx = json.loads((DATA / "nba_all_players.json").read_text()).get("records", []) if (DATA / "nba_all_players.json").exists() else []
        _name_to_id = {_norm(r_.get("DISPLAY_LAST_COMMA_FIRST")): str(r_["PERSON_ID"]) for r_ in _idx}
        if (DATA / "nba_players_current.json").exists():   # daily roster tops up the weekly register (round 2 P2B#4)
            for _p in json.loads((DATA / "nba_players_current.json").read_text()).get("players", []):
                _k = _norm(_p.get("last_comma_first"))
                if _k and _k not in _name_to_id and _p.get("id") is not None:
                    _name_to_id[_k] = str(_p["id"])
        _TEAM_TRI = {"Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN", "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE", "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET", "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND", "LA Clippers": "LAC", "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP", "New York Knicks": "NYK", "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS", "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS"}
        _tri_to_tid = {}
        for g_ in _slate: _tri_to_tid[g_.get("home_team_tricode")] = str(g_["home_team_id"]); _tri_to_tid[g_.get("away_team_tricode")] = str(g_["away_team_id"])
        _outs = set()
        for (team_, name_), (status_, rc_, ts_) in _st.items():
            if status_ in ("Out", "Doubtful"):
                pid_ = _name_to_id.get(_norm(name_)); tid_ = _tri_to_tid.get(_TEAM_TRI.get(team_))
                if pid_ is not None and tid_ is not None: _outs.add((tid_, pid_))
        _n0 = len(full)
        _drop = (full["GAME_DATE"] == ASOF_D) & pd.Series([(t_, p_) in _outs for t_, p_ in zip(full["TEAM_ID"], full["PLAYER_ID"])], index=full.index)
        full = full[~_drop].reset_index(drop=True)
        print(f"injury report at cutoff: {len(_st)} statuses, {len(_outs)} Out/Doubtful on the slate, {_n0 - len(full)} virtual rows removed")
    except Exception as _exc:  # noqa: BLE001
        print("injury report step skipped:", _exc)''')
s = rep(s, '''            hist = d[(d["season"].isin(TRAIN) | (d["ym"] < month)) & d["tier"].notna()]''',
'''            _t0 = test["GAME_DATE"].min()
            hist = d[(d["GAME_DATE"] < _t0) & d["tier"].notna()]''')
s = rep(s, '''                reliab.append(pd.DataFrame({"prop": f"{prop}_{per}", "offset": off, "p_over": p_over, "p_param": p_param, "actual": (test[ycol] > line).astype(int).values, "anchor": test["anchor"].values, "line": line.values, "role_tier": test["role_tier"].values, "var_band": test["var_band"].values, "used_emp": used, "month": str(month)}))''',
'''                reliab.append(pd.DataFrame({"prop": f"{prop}_{per}", "offset": off, "p_over": p_over, "p_param": p_param, "actual": (test[ycol] > line).astype(int).values, "anchor": test["anchor"].values, "line": line.values, "role_tier": test["role_tier"].values, "var_band": test["var_band"].values, "used_emp": used, "month": str(month), "PLAYER_ID": test["PLAYER_ID"].values, "GAME_ID": test["GAME_ID"].values, "GAME_DATE": test["GAME_DATE"].values, "TEAM_ID": test["TEAM_ID"].values, "base_prop": prop, "period_key": per}))''')
# NOTHING TO PROJECT IS NOT A CRASH (2026-10-08, certification round 2 - sim-slate 37751807219). The period recipe keeps a
# player-game only once his SEASON-partitioned rate36 exists (ewm, min_periods 3), so on an opening slate - every player's
# first game of the new season - the test set is empty and `pd.concat([])` raised "No objects to concatenate", which would
# have killed P2B's components step on 2026-10-20. (In the April-based rehearsal the real 2025-26 rows masked it.) An empty
# period ladder is the recipe's own answer for such a slate (no certified cell uses period props); write it and exit 0.
s = rep(s, '''rel = pd.concat(reliab, ignore_index=True)''',
'''if not reliab:
    _meta = {"asof": str(ASOF_D), "history_seasons": TRAIN, "current_season": TEST[0], "rows": 0, "props": [], "players": 0, "ot_rule": OT_MODE,
             "recipe": "periods_ladder_v1 v3 (certified points 1H/4Q, at-standard 1Q/2H) + production patches",
             "note": "no player-game of the slate has a season rate36 yet (opening games) - empty period ladder by design"}
    (DATA / f"nba_baseline_ladder_{ASOF_D}_periods_{'_'.join(PERIODS)}_{'_'.join(BT_PROPS)}_{OT_MODE}.json").write_text(json.dumps({"meta": _meta, "ladder": []}))
    print("PERIODS LADDER:", _meta)
    raise SystemExit(0)
rel = pd.concat(reliab, ignore_index=True)''')
s = rep(s, '''more = rel.assign(side="more", p_side=rel["p_over"], hit=rel["actual"]); less = rel.assign(side="less", p_side=1 - rel["p_over"], hit=1 - rel["actual"])''',
'''_PER = {"q1": "Q1", "h1": "H1", "h2": "H2", "q4": "Q4"}
_lad = rel[pd.to_datetime(rel["GAME_DATE"]).dt.date == ASOF_D].sort_values("offset").drop_duplicates(subset=["PLAYER_ID", "GAME_ID", "prop", "line"], keep="last")
out_rows = [{"player_id": r.PLAYER_ID, "team_id": r.TEAM_ID, "game_id": r.GAME_ID, "game_date": str(ASOF_D), "prop": r.base_prop, "period": _PER[r.period_key], "ot_rule": OT_MODE, "line": float(r.line), "anchor": float(r.anchor), "offset": int(r.offset),
             "p_more": round(float(r.p_over), 4), "p_less": round(float(1 - r.p_over), 4), "p_raw": round(float(r.p_raw), 4), "role_tier": r.role_tier, "var_band": r.var_band, "used_emp": bool(r.used_emp)} for r in _lad.itertuples(index=False)]
_meta = {"asof": str(ASOF_D), "history_seasons": TRAIN, "current_season": TEST[0], "rows": len(out_rows), "props": sorted({f"{r['prop']}_{r['period']}" for r in out_rows}), "players": len({r["player_id"] for r in out_rows}), "ot_rule": OT_MODE, "recipe": "periods_ladder_v1 v3 (certified points 1H/4Q, at-standard 1Q/2H) + production patches"}
(DATA / f"nba_baseline_ladder_{ASOF_D}_periods_{'_'.join(PERIODS)}_{'_'.join(BT_PROPS)}_{OT_MODE}.json").write_text(json.dumps({"meta": _meta, "ladder": out_rows}))
print("PERIODS LADDER:", _meta)
raise SystemExit(0)
more = rel.assign(side="more", p_side=rel["p_over"], hit=rel["actual"]); less = rel.assign(side="less", p_side=1 - rel["p_over"], hit=1 - rel["actual"])''')

exec(compile(s, "periods_ladder_v1[production]", "exec"))
