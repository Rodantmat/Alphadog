#!/usr/bin/env python3
"""X2 MATCH9: stored data never used as a signal. F1 matchup profiles (2026-27 as-of copies), F2 injury-report reason text (3 seasons),
F3 team changes and season phase (3 seasons). Every value uses only snapshots/games/reports dated before the slate (injury: the last
report at 17:00 ET, 12:00 ET for early tips). Read-only except nba_research.x2_match9_out.
Run: nba-research-run.yml script=research_x2_match9.py (env NNULL, STAGE=all|sample)."""
import json, math, os, re, sys, time, unicodedata, warnings
import multiprocessing as mp
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as S7  # noqa: E402
import research_x2_settle as SE  # noqa: E402
warnings.filterwarnings("ignore")

NS = "nba_research."
END = os.environ.get("END", "2026-12-26")
STAGE = os.environ.get("STAGE", "all")
NNULL = int(os.environ.get("NNULL", "60"))
NNULL_A = int(os.environ.get("NNULL_A", "60"))
T0 = time.time()
G = {}
CODE = {"prizepicks": 0, "underdog": 1, "sleeper": 2, "betr": 3, "fliff": 4}
BE = {"prizepicks": .5503, "underdog": .5345, "betr": .55, "sleeper": None, "fliff": None}
SHORT = {"prizepicks": "PP", "underdog": "UD", "sleeper": "SL", "betr": "BT", "fliff": "FL"}
PSTAT = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes_made": ["fg3m"], "steals": ["stl"], "blocks": ["blk"],
         "turnovers": ["tov"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"],
         "stocks": ["stl", "blk"], "fga": ["fga"], "threes_attempted": ["fg3a"]}
STATS = ["min", "pts", "reb", "ast", "fg3m", "fg3a", "fga", "fgm", "stl", "blk", "tov"]
GROUP = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo", "reb_ast": "combo"}
PTYPES = ["Transition", "Isolation", "PRBallHandler", "PRRollMan", "Postup", "Spotup", "Handoff", "Cut", "OffScreen", "OffRebound", "Misc"]
DEADLINES = ["2025-02-06", "2026-02-05"]
EAST = "ATL BOS BKN CHA CHI CLE DET IND MIA MIL NYK ORL PHI TOR WAS".split()
TEAMN = dict(zip("""atlantahawks bostonceltics brooklynnets charlottehornets chicagobulls clevelandcavaliers dallasmavericks denvernuggets
detroitpistons goldenstatewarriors houstonrockets indianapacers laclippers losangeleslakers memphisgrizzlies miamiheat milwaukeebucks
minnesotatimberwolves neworleanspelicans newyorkknicks oklahomacitythunder orlandomagic philadelphia76ers phoenixsuns portlandtrailblazers
sacramentokings sanantoniospurs torontoraptors utahjazz washingtonwizards""".split(),
                 "ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS".split()))
TEAMN["losangelesclippers"] = "LAC"


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def season(d):
    y, m = int(d[:4]), int(d[5:7])
    return y if m >= 8 else y - 1


def nid(x):
    s = str(x).replace("nba_", "").split(".")[0]
    return int(s) if s.isdigit() else -1


def nn(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", s)
    return re.sub("[^a-z0-9]", "", s)


def num(s):
    return pd.to_numeric(s, errors="coerce").astype(float)


# -- load
def months(a, b=END):
    out = []
    for m in pd.period_range(a, b[:7], freq="M"):
        x, y = str(m.start_time.date()), min(str(m.end_time.date()), b)
        if not ("2026-07-01" <= x < "2026-10-01"):
            out.append((x, y))
    return out


def q(c, sql):
    for i in range(4):
        try:
            d = SE.q(c, sql)
            break
        except Exception as ex:
            if i == 3:
                raise
            log("retry", i, repr(ex)[:300])
            time.sleep(90 * (i + 1))
    for k in ("d", "asof"):
        if k in d:
            d[k] = d[k].astype(str).str[:10]
    return d


def load_legs(c):
    names = q(c, f"SELECT nk_id, name_key nk FROM {NS}x2_final2_names")
    props = q(c, f"SELECT prop_id, prop FROM {NS}x2_final2_props")
    out = []
    for app, code in CODE.items():
        lo = {"prizepicks": "2024-10", "underdog": "2024-10", "betr": "2025-10", "sleeper": "2026-10", "fliff": "2026-10"}[app]
        if STAGE == "sample":
            lo = "2026-11"
        lt = "('regular','lower_payout','higher_payout')" if app == "underdog" else "('regular')"
        ss = {"prizepicks": "l.side_status IN (1,2) AND coalesce(l.special,0) IN (0,3)", "underdog": "l.side_status=1 AND l.special=0 AND l.prediction_market IS NOT TRUE",
              "betr": "l.side_status=1 AND coalesce(l.special,0)=0", "sleeper": "coalesce(l.side_status,1)=1 AND coalesce(l.special,0)=0",
              "fliff": "coalesce(l.side_status,1)=1 AND coalesce(l.special,0)=0"}[app]
        for a, b in months(lo):
            lg = q(c, f"SELECT l.game_date d, l.name_key nk, l.player_id pid, l.prop, l.line::float8 line, l.side::text side, coalesce(l.mult,1) m, l.team, l.opp, "
                      f"l.game_id game, l.p_mkt, l.mean10, l.sd10, l.min10, l.line_type lt FROM {NS}x2_legs l WHERE l.app='{app}' AND l.game_date BETWEEN '{a}' AND '{b}' "
                      f"AND l.is_alt IS NOT TRUE AND l.line_type IN {lt} AND l.playable IS NOT FALSE AND l.line>0 AND l.player_id IS NOT NULL AND (l.game_date<'2026-10-01' OR ({ss}))")
            if not len(lg):
                continue
            st = q(c, f"SELECT game_date d, name_key nk, prop, line::float8 line, side::text side, status::text st FROM {NS}x2_settle_legs "
                      f"WHERE app='{app}' AND game_date BETWEEN '{a}' AND '{b}'")
            sc = q(c, f"SELECT game_date d, nk_id, prop_id, line::float8 line, side::text side, p_win pw FROM {NS}x2_final2_scores WHERE app={code} AND game_date BETWEEN '{a}' AND '{b}'")
            sc = sc.merge(names, on="nk_id").merge(props, on="prop_id")[["d", "nk", "prop", "line", "side", "pw"]]
            for t in (lg, st, sc):
                t["k"] = num(t.line).round(2)
            K = ["d", "nk", "prop", "k", "side"]
            x = lg.merge(st.drop(columns="line").drop_duplicates(K), on=K).merge(sc.drop(columns="line").drop_duplicates(K), on=K, how="left")
            x = x.drop_duplicates(K).drop(columns="k")
            x["app"] = app
            out.append(x)
        log("legs", app, sum(len(t) for t in out if t.app.iat[0] == app))
    L = pd.concat(out, ignore_index=True)
    L = L[L.st.isin(["W", "L", "V", "T"])].reset_index(drop=True)
    L["pid"] = num(L.pid).fillna(-1).astype(np.int64)
    for k in ("m", "p_mkt", "mean10", "sd10", "min10", "pw", "line"):
        L[k] = num(L[k])
    for k in ("team", "opp", "prop", "nk", "game"):
        L[k] = L[k].astype(str)
    return L


def load_logs(c):
    cols = "player_id pid, team_id, game_id, game_date d, matchup, wl, " + ", ".join(STATS)
    gl = q(c, f"SELECT {cols}, 0 po FROM nba_stats.player_game_log WHERE game_date>='2023-10-01' UNION ALL "
              f"SELECT {cols}, 1 po FROM nba_stats.player_game_log_postseason WHERE game_date>='2023-10-01'")
    gl["tid"] = gl.team_id.map(nid)
    gl["team"] = gl.matchup.astype(str).str[:3]
    gl["opp"] = gl.matchup.astype(str).str[-3:]
    for s in STATS:
        gl[s] = num(gl[s])
    gl["pid"] = gl.pid.map(nid).astype(np.int64)
    gl = gl[gl.d <= END].drop_duplicates(["pid", "d"]).sort_values(["pid", "d"]).reset_index(drop=True)
    gl["sn"] = gl.d.map(season)
    return gl


def load_injuries(c):
    out = []
    for a, b in months("2024-10" if STAGE != "sample" else "2026-10"):
        out.append(q(c, f"""WITH r AS (SELECT game_date, team, player_name, status, reason, snapshot_ts,
  ((game_date + CASE WHEN game_time ~ '^(12|0?[1-4]):' THEN time '12:00' ELSE time '17:00' END) AT TIME ZONE 'America/New_York') cut
  FROM nba_daily.injury_report_snapshots WHERE game_date BETWEEN '{a}' AND '{b}'),
 m AS (SELECT game_date, team, max(snapshot_ts) ts FROM r WHERE snapshot_ts<=cut GROUP BY 1,2)
 SELECT DISTINCT ON (r.game_date, r.team, r.player_name) r.game_date d, r.team, r.player_name nm, r.status, r.reason
 FROM r JOIN m ON m.game_date=r.game_date AND m.team=r.team AND m.ts=r.snapshot_ts ORDER BY r.game_date, r.team, r.player_name"""))
    I = pd.concat(out, ignore_index=True)
    pm = q(c, "SELECT player_id pid, display_name, norm_name FROM nba_ref.player_name_map")
    mp_ = {}
    for r in pm.itertuples():
        for v in (r.display_name, r.norm_name):
            if isinstance(v, str):
                mp_.setdefault(nn(v), nid(r.pid))

    def pid_of(s):
        p = str(s).split(",")
        return mp_.get(nn((p[1] + " " + p[0]) if len(p) >= 2 else p[0]), -1)
    I = I[I.nm.notna() & I.status.notna()]
    I["pid"] = I.nm.map(pid_of)
    I["abbr"] = I.team.map(lambda t: TEAMN.get(nn(t), ""))
    I["cls"] = I.reason.map(reason_class)
    log("injury rows", len(I), "mapped", round(float((I.pid > 0).mean()), 3), I.cls.value_counts().head(20).to_dict())
    return I[I.pid > 0].drop_duplicates(["d", "pid"])


def reason_class(r):
    r = str(r).lower()
    r = re.sub(r"injury\s*/\s*illness\s*-?\s*", " ", r)
    for k, pat in (("gleague", r"g league|g-league|two-way|two- way"), ("trade", r"trade"), ("suspension", r"suspension"),
                   ("personal", r"personal|not with team|family|bereavement|birth"), ("rest", r"\brest\b"), ("management", r"management"),
                   ("recond", r"reconditioning|return to competition|ramp"), ("concussion", r"concussion"),
                   ("illness", r"illness|flu\b|respiratory|gastro|virus|covid|sick|food poison"), ("surgery", r"surgery|arthroscop|repair|post-op"),
                   ("soft", r"hamstring|calf|groin|quad|adductor|achilles|abdom|oblique|hip flexor|thigh"),
                   ("kneefoot", r"knee|ankle|foot|toe|plantar|heel|leg|shin|fibula|tibia"), ("backneck", r"back|lumbar|neck|spine|rib|chest"),
                   ("upper", r"hand|wrist|finger|thumb|shoulder|elbow|arm|eye|nose|face|jaw|head|tooth"), ("hip", r"hip|pelvi|glute")):
        if re.search(pat, r):
            return k
    return "other"


# -- team tables
def team_games(gl):
    g = gl.groupby(["game_id", "team", "opp", "d", "sn", "po"], as_index=False)[["pts", "fg3a", "fg3m", "fga", "fgm"]].sum()
    o = g[["game_id", "team", "pts", "fg3a", "fg3m", "fga", "fgm"]].rename(columns={"team": "opp", "pts": "opts", "fg3a": "a3a", "fg3m": "a3m", "fga": "afga", "fgm": "afgm"})
    return g.merge(o, on=["game_id", "opp"]).sort_values(["team", "d"]).reset_index(drop=True)


def standings(tg):
    out = {}
    R = tg[tg.po == 0]
    prior = {}
    for (sn, t), g in R.groupby(["sn", "team"]):
        prior[(sn + 1, t)] = (g.a3a.mean(), g.a3m.sum() / max(1, g.a3a.sum()), (g.afgm.sum() - g.a3m.sum()) / max(1, g.afga.sum() - g.a3a.sum()))
    for sn, S in tg.groupby("sn"):
        reg = S[S.po == 0]
        by = {t: g for t, g in reg.groupby("team")}
        dates = sorted(S.d.unique())
        arr = {t: (g.d.values, np.concatenate([[0], np.cumsum(g.pts.values > g.opts.values)]),
                   {k: np.concatenate([[0], np.cumsum(g[k].values)]) for k in ("a3a", "a3m", "afga", "afgm")}) for t, g in by.items()}
        for d in dates:
            rec = {}
            for t, (ds, w, cs) in arr.items():
                n = int(np.searchsorted(ds, d))
                if n >= 8:
                    z = (cs["a3a"][n] / n, cs["a3m"][n] / max(1, cs["a3a"][n]), (cs["afgm"][n] - cs["a3m"][n]) / max(1, cs["afga"][n] - cs["a3a"][n]))
                else:
                    z = prior.get((sn, t), (np.nan,) * 3)
                rec[t] = (int(w[n]), n, z)
            if not rec:
                continue
            lg = np.nanmean(np.array([v[2] for v in rec.values()], float), axis=0)
            for conf in (True, False):
                ts = [t for t in rec if (t in EAST) == conf]
                if not ts:
                    continue
                wins = sorted((rec[t][0] for t in ts), reverse=True)
                maxw = sorted((rec[t][0] + 82 - rec[t][1] for t in ts), reverse=True)
                for t in ts:
                    w, n, z = rec[t]
                    w6 = wins[min(5, len(wins) - 1)]; w10 = wins[min(9, len(wins) - 1)]; m7 = maxw[min(6, len(maxw) - 1)]
                    out[(d, t)] = dict(gno=n + 1, wpct=w / n if n else np.nan, clinch=float(n >= 55 and w > m7), elim=float(n >= 55 and w + 82 - n < w10),
                                       tank=float(n >= 50 and w / max(1, n) < .32), fight=float(n >= 60 and (abs(w - w6) <= 2 or abs(w - w10) <= 2)),
                                       z3a=z[0] / lg[0] - 1, z3p=z[1] / lg[1] - 1, z2p=z[2] / lg[2] - 1)
    return out


# -- player-day features
def plog(gl):
    P = {}
    for pid, g in gl.groupby("pid", sort=False):
        P[pid] = dict(d=g.d.values, team=g.team.values, sn=g.sn.values, gid=g.game_id.values, **{s: g[s].values.astype(float) for s in STATS})
    return P


def build_f23(K, gl, tg, I, P, ST):
    """K: unique (d, pid, team, opp). -> dict of binary flags per row (F2 injury text, F3 team change / phase)."""
    tdates = {t: g.d.values for t, g in tg.groupby("team")}
    inj = {(r.d, int(r.pid)): (r.status, r.cls, str(r.reason).lower()) for r in I.itertuples()}
    outs = {}
    for r in I.itertuples():
        outs.setdefault((r.d, r.abbr), []).append((int(r.pid), r.status, r.cls))

    def state(pid, d, team):
        p = P.get(pid)
        if p is None:
            return np.nan, 0, 0, None
        j = int(np.searchsorted(p["d"], d))
        if j == 0:
            return np.nan, 0, 0, None
        mm = float(np.nanmean(p["min"][max(0, j - 10):j]))
        td = tdates.get(team)
        if td is None:
            return mm, 0, 0, None
        sn = season(d)
        a = int(np.searchsorted(td, f"{sn}-08-01")); i = int(np.searchsorted(td, d))
        games = td[a:i]
        if p["team"][j - 1] != team:
            return mm, 0, 0, None
        mine = set(p["d"][max(0, j - 90):j])
        if len(games) == 0:
            return mm, 0, 0, None

        def cls_at(g_):
            v = inj.get((g_, pid))
            return v[1] if v else "unlisted"
        miss = 0
        while miss < len(games) and games[-1 - miss] not in mine:
            miss += 1
        if miss:
            return mm, miss, 1, cls_at(games[-1])
        k = 0
        while k < len(games) and games[-1 - k] in mine and k < 4:
            k += 1
        gap = 0
        while k + gap < len(games) and games[-1 - k - gap] not in mine:
            gap += 1
        if gap >= 3 and k < 3:
            return mm, 0, k + 1, cls_at(games[-1 - k])
        return mm, 0, 0, None
    cache = {}

    def st_(pid, d, team):
        k = (pid, d, team)
        v = cache.get(k)
        if v is None:
            v = cache[k] = state(pid, d, team)
        return v
    # roster moves seen in box scores
    moves = []
    for pid, p in P.items():
        for j in range(1, len(p["d"])):
            if p["team"][j] != p["team"][j - 1] and p["sn"][j] == p["sn"][j - 1]:
                mm = np.nanmean(p["min"][max(0, j - 10):j])
                moves.append((p["d"][j], p["team"][j], p["team"][j - 1], pid, mm))
    tin, tout = {}, {}
    for d, new, old, pid, mm in moves:
        if mm >= 18:
            tin.setdefault((season(d), new), []).append((d, pid))
            tout.setdefault((season(d), old), []).append((d, pid))

    def since(lst, team, d, lo, hi):
        td = tdates.get(team)
        for m, _ in lst or ():
            if m < d:
                n = int(np.searchsorted(td, d) - np.searchsorted(td, m))
                if lo <= n <= hi:
                    return 1.0
        return 0.0
    out = []
    for d, pid, team, opp in K[["d", "pid", "team", "opp"]].itertuples(index=False):
        f = {}
        sn = season(d)
        mm, miss, rno, rcls = st_(pid, d, team)
        me = inj.get((d, pid))
        status, cls, txt = me if me else (None, None, "")
        for s in ("Questionable", "Probable", "Available", "Doubtful"):
            f["own_" + s[:4].lower()] = float(status == s)
        listed = status in ("Questionable", "Probable", "Available", "Doubtful")
        for c_ in ("kneefoot", "soft", "backneck", "upper", "illness", "management", "recond", "surgery", "rest", "concussion", "hip", "personal"):
            f["own_listed_" + c_] = float(listed and cls == c_)
            f["own_q_" + c_] = float(status == "Questionable" and cls == c_)
        f["own_restrict_word"] = float(listed and bool(re.search("restrict|minute|conditioning|management|ramp", txt)))
        f["own_soreness"] = float(listed and "sore" in txt)
        f["own_sprain"] = float(listed and "sprain" in txt)
        ret = rno == 1 and miss >= 1
        for lab, ok in (("miss1", ret and miss == 1), ("miss2_4", ret and 2 <= miss <= 4), ("miss5_14", ret and 5 <= miss <= 14), ("miss15", ret and miss >= 15),
                        ("ret_g2", rno == 2), ("ret_g3", rno == 3)):
            f["ret_" + lab] = float(ok)
        for c_ in ("kneefoot", "soft", "backneck", "upper", "illness", "rest", "concussion", "surgery", "management", "recond", "personal", "suspension", "gleague", "unlisted"):
            f["ret_from_" + c_] = float(rno >= 1 and rno <= 2 and rcls == c_)
        f["ret_long_injury"] = float(rno >= 1 and rno <= 3 and rcls in ("kneefoot", "soft", "surgery", "backneck"))
        for side_, tm in (("tm", team), ("op", opp)):
            v = dict.fromkeys(("newout_star", "newout_rot", "longout_star", "out_rest", "out_illness", "out_soft", "out_kneefoot", "out_personal", "out_susp",
                               "q_star", "q_illness", "ret_star", "ret_rot", "out2plus_new"), 0.0)
            newn = 0
            for tp, s_, c_ in outs.get((d, tm), ()):
                if tp == pid:
                    continue
                m2, ms2, rn2, _ = st_(tp, d, tm)
                if not m2 >= 20:
                    continue
                if s_ == "Out":
                    if ms2 == 0:
                        newn += 1
                        v["newout_rot"] = 1.0
                        if m2 >= 28:
                            v["newout_star"] = 1.0
                    if ms2 >= 10 and m2 >= 28:
                        v["longout_star"] = 1.0
                    for k_, cc in (("out_rest", ("rest", "management")), ("out_illness", ("illness",)), ("out_soft", ("soft",)), ("out_kneefoot", ("kneefoot",)),
                                   ("out_personal", ("personal",)), ("out_susp", ("suspension",))):
                        if c_ in cc:
                            v[k_] = 1.0
                else:
                    if s_ == "Questionable" and m2 >= 28:
                        v["q_star"] = 1.0
                    if c_ == "illness":
                        v["q_illness"] = 1.0
                    if s_ in ("Available", "Probable") and ms2 >= 3:
                        v["ret_rot"] = 1.0
                        if m2 >= 28:
                            v["ret_star"] = 1.0
            v["out2plus_new"] = float(newn >= 2)
            f.update({f"{side_}_{k_}": x for k_, x in v.items()})
        # F3 team change
        p = P.get(pid)
        ng = offn = 0
        if p is not None:
            j = int(np.searchsorted(p["d"], d))
            if j:
                if p["team"][j - 1] != team:
                    if p["sn"][j - 1] == sn:
                        ng = 1
                    else:
                        offn = 1
                else:
                    k = j - 1
                    while k >= 0 and p["team"][k] == team and p["sn"][k] == sn:
                        k -= 1
                    cnt = j - 1 - k
                    if k >= 0 and p["sn"][k] == sn:
                        ng = cnt + 1
                    elif k >= 0 and p["team"][k] != team:
                        offn = cnt + 1
        for lab, ok in (("g1_3", 1 <= ng <= 3), ("g4_10", 4 <= ng <= 10), ("g11_25", 11 <= ng <= 25), ("g1_10", 1 <= ng <= 10)):
            f["traded_" + lab] = float(ok)
        for lab, ok in (("g1_5", 1 <= offn <= 5), ("g6_15", 6 <= offn <= 15), ("g16_30", 16 <= offn <= 30)):
            f["offseason_new_" + lab] = float(ok)
        stay = float(ng == 0)
        f["tm_acquired_1_5"] = since(tin.get((sn, team)), team, d, 1, 5) * stay
        f["tm_acquired_6_15"] = since(tin.get((sn, team)), team, d, 6, 15) * stay
        f["tm_lost_trade_1_5"] = since(tout.get((sn, team)), team, d, 0, 5) * stay
        f["tm_lost_trade_6_15"] = since(tout.get((sn, team)), team, d, 6, 15) * stay
        f["op_acquired_1_5"] = since(tin.get((sn, opp)), opp, d, 1, 5)
        f["op_lost_trade_1_5"] = since(tout.get((sn, opp)), opp, d, 0, 5)
        pre = post = 0.0
        for dl in DEADLINES:
            dd = (pd.Timestamp(d) - pd.Timestamp(dl)).days
            pre = max(pre, float(-14 <= dd < 0)); post = max(post, float(0 <= dd <= 10))
        f["deadline_pre14"], f["deadline_post10"] = pre, post
        s, o = ST.get((d, team), {}), ST.get((d, opp), {})
        gno = s.get("gno", np.nan)
        star, bench = mm >= 32, mm < 24
        for lab, ok in (("g1_5", gno <= 5), ("g6_15", 6 <= gno <= 15), ("g16_30", 16 <= gno <= 30), ("g56_70", 56 <= gno <= 70), ("g71_82", gno >= 71)):
            f["season_" + lab] = float(ok)
        for k_ in ("clinch", "elim", "tank", "fight"):
            f["tm_" + k_] = float(s.get(k_, 0) or 0)
            f["op_" + k_] = float(o.get(k_, 0) or 0)
        late = gno >= 62
        f["star_clinch"] = float(star and f["tm_clinch"]); f["star_late"] = float(star and late); f["star_tank"] = float(star and (f["tm_tank"] or f["tm_elim"]))
        f["bench_elim"] = float(bench and (f["tm_elim"] or f["tm_tank"])); f["bench_clinch"] = float(bench and f["tm_clinch"])
        f["star_fight"] = float(star and f["tm_fight"])
        f["star_b2b"] = 0.0
        td = tdates.get(team)
        if td is not None:
            i = int(np.searchsorted(td, d))
            b2b = i > 0 and (pd.Timestamp(d) - pd.Timestamp(td[i - 1])).days == 1
            f["star_b2b"] = float(star and b2b); f["vet_late_b2b"] = float(star and b2b and late)
        out.append(f)
    return pd.DataFrame(out, index=K.index).fillna(0.0)


def load_asof(c):
    A = {}
    A["pt"] = q(c, "SELECT player_id pid, as_of_date asof, play_type k, poss_pct, ppp, poss FROM nba_stats.player_playtype_profile_asof")
    A["tpt"] = q(c, "SELECT team_id pid, as_of_date asof, play_type k, poss_pct, ppp FROM nba_team.playtype_profile_asof WHERE type_grouping='Defensive'")
    A["sz"] = q(c, "SELECT player_id pid, as_of_date asof, zone k, fga, fg_pct FROM nba_stats.player_shot_zone_profile_asof")
    A["sq"] = q(c, "SELECT player_id pid, as_of_date asof, close_def_dist_range k, fga_frequency f FROM nba_stats.player_shot_quality_asof")
    A["sqd"] = q(c, "SELECT player_id pid, as_of_date asof, shot_quality_delta dlt, total_fga fga FROM nba_stats.player_shot_quality_delta_asof")
    A["trk"] = q(c, "SELECT player_id pid, as_of_date asof, measure_type k, CASE WHEN jsonb_typeof(metrics)='string' THEN metrics#>>'{}' ELSE metrics::text END j "
                    "FROM nba_stats.player_tracking_detail_asof")
    A["onoff"] = q(c, "SELECT player_id pid, as_of_date asof, net_rating_diff nrd FROM nba_stats.player_onoff_profile_asof")
    A["imp"] = q(c, "SELECT player_id pid, as_of_date asof, dpm, o_dpm, d_dpm FROM nba_stats.player_impact_rating_asof")
    A["lu"] = q(c, "SELECT group_id, min, plus_minus pm FROM nba_team.lineup_profile WHERE season='2025-26' AND group_quantity=2")
    for k, t in A.items():
        if "pid" in t:
            t["pid"] = t.pid.map(nid)
    log("asof", {k: len(v) for k, v in A.items()})
    return A


def snaps(t):
    D = {}
    if "j" in t:
        for r in t.itertuples():
            try:
                m = json.loads(r.j)
                if isinstance(m, str):
                    m = json.loads(m)
            except Exception:
                continue
            D.setdefault(r.asof, {}).setdefault(r.pid, {})[r.k] = m
    elif "k" in t:
        for r in t.itertuples(index=False):
            D.setdefault(r.asof, {}).setdefault(r.pid, {})[r.k] = r
    else:
        for r in t.itertuples(index=False):
            D.setdefault(r.asof, {})[r.pid] = r
    return D, sorted(D)


def at(S, d):
    D, dates = S
    i = int(np.searchsorted(dates, d)) - 1
    if i < 0:
        return {}, None
    return D[dates[i]], dates[i]


def fv(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return np.nan
    return v


def build_f1(K, A, P, ST, I, abbr2id):
    """K: unique (d, pid, team, opp, prop, sd10, min10) of 2026-27. -> signed-toward-Over features."""
    S = {k: snaps(A[k]) for k in ("pt", "tpt", "sz", "sq", "sqd", "trk", "onoff", "imp")}
    prior_sz = S["sz"][0].get(S["sz"][1][0], {}); prior_trk = S["trk"][0].get(S["trk"][1][0], {})
    cur_from = "2026-11-09"
    lu = {}
    for r in A["lu"].itertuples():
        ids = [int(x) for x in re.findall(r"\d+", str(r.group_id))]
        if len(ids) == 2:
            lu.setdefault(ids[0], []).append((ids[1], fv(r.min), fv(r.pm)))
            lu.setdefault(ids[1], []).append((ids[0], fv(r.min), fv(r.pm)))
    outs = {}
    for r in I[I.status == "Out"].itertuples():
        outs.setdefault((r.d, r.abbr), []).append(int(r.pid))
    lgc = {}

    def tpl(d):
        T, a = at(S["tpt"], d)
        if a not in lgc:
            lgc[a] = {k: (np.mean([fv(v[k].ppp) for v in T.values() if k in v]), np.mean([fv(v[k].poss_pct) for v in T.values() if k in v]))
                      for k in PTYPES if any(k in v for v in T.values())}
        return T, lgc[a]

    def mins10(pid, d):
        p = P.get(pid)
        if p is None:
            return 0.0
        j = int(np.searchsorted(p["d"], d))
        return float(np.nanmean(p["min"][max(0, j - 10):j])) if j else 0.0

    def stat_(p, cols):
        return sum(p[s] for s in cols)
    cache, rows = {}, []
    for d, pid, team, opp, prop, sd, min10 in K[["d", "pid", "team", "opp", "prop", "sd10", "min10"]].itertuples(index=False):
        sd = max(sd, .5) if sd == sd else np.nan
        line = None
        key = (d, pid, team, opp)
        base = cache.get(key)
        if base is None:
            base = {}
            # play types
            T, lg = tpl(d)
            opd = T.get(abbr2id.get(opp, -9), {})
            mine = at(S["pt"], d)[0].get(pid, {})
            tot = sum(fv(v.poss_pct) for v in mine.values() if fv(v.poss_pct) == fv(v.poss_pct))
            if mine and opd and tot > .3:
                e = vol = inter = 0.0
                for k in PTYPES:
                    share = fv(mine[k].poss_pct) / tot if k in mine else 0.0
                    share = 0.0 if share != share else share
                    rel = (fv(opd[k].ppp) / lg[k][0] - 1) if k in opd and k in lg else 0.0
                    vr = (fv(opd[k].poss_pct) / max(lg[k][1], 1e-9) - 1) if k in opd and k in lg else 0.0
                    mr = (fv(mine[k].ppp) / lg[k][0] - 1) if k in mine and k in lg else 0.0
                    mr = 0.0 if mr != mr else mr
                    base["pt_" + k] = share * rel
                    e += share * rel; vol += share * vr; inter += share * mr * rel
                base.update(pt_ppp_edge=e, pt_vol=vol, pt_adv_x_opp=inter)
            # shot zones and luck
            Z, za = at(S["sz"], d)
            z = Z.get(pid, {})

            def zz(src, names):
                a_ = m_ = 0.0
                for n_ in names:
                    v = src.get(n_)
                    if v is not None and fv(v.fga) > 0:
                        a_ += fv(v.fga); m_ += fv(v.fga) * fv(v.fg_pct)
                return a_, (m_ / a_ if a_ else np.nan)
            groups = (("rim", ["Restricted Area"], 2), ("paint", ["In The Paint (Non-RA)"], 2), ("mid", ["Mid-Range"], 2), ("ab3", ["Above the Break 3"], 3),
                      ("c3", ["Left Corner 3", "Right Corner 3"], 3))
            zv = {g_: zz(z, n_) for g_, n_, _ in groups}
            zt = sum(v[0] for v in zv.values())
            O = ST.get((d, opp), {})
            if zt >= 20:
                s3 = (zv["ab3"][0] + zv["c3"][0]) / zt; rim = zv["rim"][0] / zt; mid = zv["mid"][0] / zt
                base.update(sz_three_share=s3, sz_rim_share=rim, sz_mid_share=mid, sz_corner_share=zv["c3"][0] / zt,
                            sz_3share_x_opp3a=s3 * O.get("z3a", np.nan), sz_3share_x_opp3pct=s3 * O.get("z3p", np.nan),
                            sz_2share_x_opp2pct=(1 - s3) * O.get("z2p", np.nan), sz_rim_x_opp2pct=rim * O.get("z2p", np.nan))
                if za >= cur_from:
                    pr = prior_sz.get(pid, {})
                    luck = luck3 = 0.0; ok = False
                    for g_, n_, val in groups:
                        a_, pct = zv[g_]; pa, ppct = zz(pr, n_)
                        if a_ >= 8 and pa >= 30:
                            ok = True
                            luck += a_ / zt * (pct - ppct) * val
                            if val == 3:
                                luck3 += a_ / zt * (pct - ppct)
                    if ok:
                        base.update(sz_luck_all=-luck, sz_luck_three=-luck3)
            sq = at(S["sq"], d)[0].get(pid, {})
            if sq:
                op_ = sum(fv(v.f) for k, v in sq.items() if k.startswith(("4-6", "6+")))
                tight = sum(fv(v.f) for k, v in sq.items() if k.startswith(("0-2", "2-4")))
                base.update(sq_open_share=op_, sq_tight_share=tight)
            D_, da = at(S["sqd"], d)
            v = D_.get(pid)
            if v is not None and da >= cur_from and fv(v.fga) >= 30:
                base["sq_delta_luck"] = -fv(v.dlt)
            # on/off, impact, vacated, lineup
            OO = at(S["onoff"], d)[0]; IM = at(S["imp"], d)[0]
            me = IM.get(pid)
            if me is not None:
                base.update(imp_own_o=fv(me.o_dpm), imp_own_d=fv(me.d_dpm), imp_own=fv(me.dpm))
            if pid in OO:
                base["onoff_own"] = fv(OO[pid].nrd)
            for pre, tm in (("tm", team), ("op", opp)):
                vo = vd = vn = 0.0
                for tp in outs.get((d, tm), ()):
                    if tp == pid:
                        continue
                    w = min(mins10(tp, d), 40) / 48
                    r = IM.get(tp)
                    if r is not None:
                        vo += w * np.nan_to_num(fv(r.o_dpm)); vd += w * np.nan_to_num(fv(r.d_dpm))
                    if tp in OO:
                        vn += w * np.nan_to_num(fv(OO[tp].nrd))
                base.update({f"{pre}_vac_odpm": vo, f"{pre}_vac_ddpm": vd, f"{pre}_vac_onoff": vn})
            pairs = lu.get(pid)
            if pairs:
                out_set = set(outs.get((d, team), ()))
                tot_ = sum(x[1] for x in pairs)
                if tot_ > 200:
                    sh = sum(x[1] for x in pairs if x[0] in out_set)
                    base["lu_share_with_out"] = sh / tot_
                    base["lu_pm_with_out"] = sum(x[2] for x in pairs if x[0] in out_set) / max(sh, 100.0)
            cache[key] = base
        f = dict(base)
        # tracking (stat-specific implied values are in units of the player's sd; luck = current rate above prior season, signed toward Over)
        TK, ta = at(S["trk"], d)
        t = TK.get(pid, {}); pr = prior_trk.get(pid, {})

        def tv(src, meas, k):
            return fv(src.get(meas, {}).get(k))
        pa, mn = tv(t, "Passing", "POTENTIAL_AST"), tv(t, "Passing", "MIN")
        rc, rmn = tv(t, "Rebounding", "REB_CHANCES"), tv(t, "Rebounding", "MIN")
        cur = ta is not None and ta >= cur_from
        conv_p = tv(pr, "Passing", "AST") / tv(pr, "Passing", "POTENTIAL_AST") if tv(pr, "Passing", "POTENTIAL_AST") > 1 else np.nan
        rcp_p = tv(pr, "Rebounding", "REB") / tv(pr, "Rebounding", "REB_CHANCES") if tv(pr, "Rebounding", "REB_CHANCES") > 1 else np.nan
        mpa = pa / mn * min10 if mn > 0 and min10 == min10 else np.nan
        mrc = rc / rmn * min10 if rmn > 0 and min10 == min10 else np.nan
        f["_exp_ast"] = pa * conv_p; f["_exp_reb"] = rc * rcp_p; f["_exp_ast_m"] = mpa * conv_p; f["_exp_reb_m"] = mrc * rcp_p
        cs, cp = tv(t, "CatchShoot", "CATCH_SHOOT_FG3A"), tv(pr, "CatchShoot", "CATCH_SHOOT_FG3_PCT")
        pu, pp_ = tv(t, "PullUpShot", "PULL_UP_FG3A"), tv(pr, "PullUpShot", "PULL_UP_FG3_PCT")
        f["_exp_fg3"] = np.nan_to_num(cs * cp) + np.nan_to_num(pu * pp_) if (cs == cs or pu == pu) and (cp == cp or pp_ == pp_) else np.nan
        if cur and pr:
            gp = tv(t, "Passing", "GP")
            if gp >= 5:
                if pa > 2:
                    f["trk_ast_conv_luck"] = -(tv(t, "Passing", "AST") / pa - conv_p)
                if rc > 3:
                    f["trk_reb_conv_luck"] = -(tv(t, "Rebounding", "REB") / rc - rcp_p)
                f["trk_cs3_luck"] = -(tv(t, "CatchShoot", "CATCH_SHOOT_FG3_PCT") - cp)
                f["trk_pullup3_luck"] = -(tv(t, "PullUpShot", "PULL_UP_FG3_PCT") - pp_)
                f["trk_drive_luck"] = -(tv(t, "Drives", "DRIVE_FG_PCT") - tv(pr, "Drives", "DRIVE_FG_PCT"))
                for lab, meas, k in (("potast", "Passing", "POTENTIAL_AST"), ("rebch", "Rebounding", "REB_CHANCES"), ("passes", "Passing", "PASSES_MADE"),
                                     ("drives", "Drives", "DRIVES"), ("touches", "PostTouch", "TOUCHES"), ("paint", "PaintTouch", "PAINT_TOUCHES"),
                                     ("post", "PostTouch", "POST_TOUCHES"), ("pullup", "PullUpShot", "PULL_UP_FGA"), ("cs", "CatchShoot", "CATCH_SHOOT_FGA")):
                    a_, b_ = tv(t, meas, k), tv(pr, meas, k)
                    if a_ == a_ and b_ == b_ and b_ > .5:
                        f["trk_chg_" + lab] = a_ / b_ - 1
        # on/off usage shift with today's Out teammates (box scores before d)
        p = P.get(pid)
        cols = PSTAT.get(prop)
        if p is not None and cols and sd == sd:
            j = int(np.searchsorted(p["d"], d))
            if j >= 12:
                lo = max(0, j - 160)
                same = p["team"][lo:j] == team
                if same.sum() >= 12:
                    cand = sorted(((mins10(tp, d), tp) for tp in outs.get((d, team), ()) if tp != pid and tp in P), reverse=True)[:2]
                    cand = [c_ for c_ in cand if c_[0] >= 20]
                    if cand:
                        v = stat_(p, cols)[lo:j][same]; mn_ = p["min"][lo:j][same]; ids = p["gid"][lo:j][same]; ds = p["d"][lo:j][same]
                        sh, shm = [], []
                        for _, tp in cand:
                            q_ = P[tp]
                            tg_ = set(q_["gid"][q_["team"] == team])
                            if not tg_:
                                continue
                            first = q_["d"][q_["team"] == team][0]
                            ab = np.array([g_ not in tg_ for g_ in ids]) & (ds >= first)
                            pr_ = np.array([g_ in tg_ for g_ in ids])
                            if ab.sum() >= 4 and pr_.sum() >= 8:
                                w = ab.sum() / (ab.sum() + 6)
                                sh.append(w * (v[ab].mean() - v[pr_].mean()) / sd)
                                shm.append(w * (v[ab].sum() / max(1, mn_[ab].sum()) - v[pr_].sum() / max(1, mn_[pr_].sum())) * np.nanmean(mn_) / sd)
                        if sh:
                            f["wowy_out_shift"] = float(np.sum(sh)); f["wowy_out_shift_permin"] = float(np.sum(shm))
        rows.append(f)
    return pd.DataFrame(rows, index=K.index)


def make_features(L, gl, tg, I, A):
    P = plog(gl)
    ST = standings(tg)
    abbr2id = gl.sort_values("d").groupby("team").tid.last().to_dict()
    K = L[["d", "pid", "team", "opp"]].drop_duplicates(["d", "pid"]).reset_index(drop=True)
    F23 = build_f23(K, gl, tg, I, P, ST)
    F23 = pd.concat([K[["d", "pid"]], F23], axis=1)
    log("F2/F3 player-days", len(F23))
    L = L.merge(F23, on=["d", "pid"], how="left")
    fams = {}
    for c_ in F23.columns[2:]:
        fams[c_] = 3 if re.match(r"(traded|offseason|tm_acquired|tm_lost|op_acquired|op_lost|deadline|season_|tm_clinch|tm_elim|tm_tank|tm_fight|op_clinch|op_elim|op_tank|op_fight|star_|bench_|vet_)", c_) else 2
    new = L.d >= "2026-10-01"
    K1 = L.loc[new, ["d", "pid", "team", "opp", "prop", "sd10", "min10"]].drop_duplicates(["d", "pid", "prop"]).reset_index(drop=True)
    F1 = build_f1(K1, A, P, ST, I, abbr2id)
    F1 = pd.concat([K1[["d", "pid", "prop"]], F1], axis=1)
    log("F1 player-prop-days", len(F1), F1.shape[1])
    L = L.merge(F1, on=["d", "pid", "prop"], how="left")
    sd = L.sd10.clip(lower=.5)
    g = L["prop"].map(GROUP).fillna("other")
    for nm, parts in (("ast", {"assists": ["_exp_ast"], "reb_ast": ["_exp_ast", "_exp_reb"]}), ("reb", {"rebounds": ["_exp_reb"], "reb_ast": ["_exp_reb", "_exp_ast"]}),
                      ("fg3", {"threes_made": ["_exp_fg3"]})):
        for suf in ([""] if nm == "fg3" else ["", "_m"]):
            v = np.full(len(L), np.nan)
            for prop, cols in parts.items():
                cc = [x + suf for x in cols]
                if all(x in L for x in cc):
                    mk = (L["prop"] == prop).values
                    v[mk] = ((sum(L[x] for x in cc) - L.line) / sd).values[mk]
            L[f"trk_implied_{nm}{suf}_vs_line"] = v
    f1c = [c_ for c_ in L.columns if re.match(r"(pt_|sz_|sq_|trk_|imp_|onoff_|tm_vac_|op_vac_|lu_|wowy_)", c_)]
    L = L.drop(columns=[c_ for c_ in L.columns if c_.startswith("_exp")])
    for c_ in f1c:
        fams[c_] = 1
    sign = np.where(L.side == "O", 1.0, -1.0)
    for c_ in f1c:                                    # support of the leg's own side
        L[c_] = num(L[c_]) * sign
    log("features", {k: sum(1 for v in fams.values() if v == k) for k in (1, 2, 3)})
    return L, fams, g


# -- walk-forward ridge per family (residual of price)
def ridge_family(L, fams):
    U = L[L.pw.notna() & L.st.isin(["W", "L"])].drop_duplicates(["d", "pid", "prop", "line", "side"])
    out = {}
    for fam in (1, 2, 3, 0):
        cols = [c_ for c_, f_ in fams.items() if f_ == fam or (fam == 0 and f_ in (1, 2, 3))]
        lo = "2026-10-01" if fam == 1 else "2024-07-01"

        def design(T):
            X = np.nan_to_num(T[cols].values.astype(np.float32))
            sg = np.where(T.side.values == "O", 1.0, -1.0).astype(np.float32)[:, None]
            b = [c_ for c_ in cols if fams[c_] != 1]
            if b:
                X = np.hstack([X, np.nan_to_num(T[b].values.astype(np.float32)) * sg])
            return np.hstack([np.ones((len(X), 1), np.float32), sg, X])
        T = U[U.d >= lo]
        allT = L[L.d >= lo]
        per = allT.d.map(lambda d: d[:7] if d < "2026-10-01" else str(pd.Period(d, "W").start_time.date()))
        pred = pd.Series(np.nan, index=L.index)
        Xtr = design(T)
        sdv = Xtr.std(axis=0, dtype=np.float64).astype(np.float32); sdv[sdv < 1e-6] = 1; sdv[:1] = 1
        Xtr /= sdv
        y = ((T.st == "W").values.astype(float) - T.pw.values).astype(np.float32)
        td = T.d.values.astype(str)
        o = np.argsort(td, kind="stable")
        nc = Xtr.shape[1]
        XtX, Xty, done = np.zeros((nc, nc)), np.zeros(nc), 0
        for k in sorted(per.unique()):
            start = k + "-01" if len(k) == 7 else k
            upto = int(np.searchsorted(td[o], start))
            for j in range(done, upto, 50000):
                i = o[j:min(upto, j + 50000)]
                XtX += Xtr[i].T @ Xtr[i]; Xty += Xtr[i].T @ y[i]
            done = max(done, upto)
            if done < 5000:
                continue
            lam = 300.0 * np.eye(nc); lam[0, 0] = 0
            beta = np.linalg.solve(XtX + lam, Xty)
            rows = per.index[per.values == k]
            pred.loc[rows] = (design(L.loc[rows]) / sdv) @ beta
        del Xtr
        nm = f"ridge_f{fam}" if fam else "ridge_all"
        out[nm] = pred
        log("ridge", nm, int(pred.notna().sum()))
    return out


# -- test A: does the value predict the residual on the price
def splits_for(d, have, one):
    """masks dev / val / test over rows; one-season items split their own available days in half."""
    if one:
        days = np.unique(d[have & (d >= "2026-10-01")])
        if len(days) < 10:
            return None
        cut = days[len(days) // 2]
        new = d >= "2026-10-01"
        return [new & (d < cut), new & (d >= cut), np.zeros(len(d), bool)]
    return [d < "2026-02-01", (d >= "2026-02-01") & (d < "2026-07-01"), d >= "2026-10-01"]


def clustered(day, num_, den, nd):
    s = np.bincount(day, num_, nd); n = np.bincount(day, den, nd)
    N = n.sum()
    if N <= 0:
        return np.nan, np.nan
    r = s.sum() / N
    e = s - r * n
    k = max(2, (n > 0).sum())
    return r, math.sqrt((e ** 2).sum() * k / (k - 1)) / N


def test_a(L, fams, grp, feats, perm=None):
    res = []
    y = (L.st == "W").values.astype(float) - L.pw.values
    be = L.app.map(BE).values.astype(float)
    pay = np.where(np.isfinite(be), L.m.values / np.where(np.isfinite(be), be, 1), L.m.values)
    pr = np.where(L.st == "W", pay - 1, np.where(L.st == "L", -1.0, 0.0))
    ok = L.pw.notna().values & L.st.isin(["W", "L"]).values
    d = L.d.values.astype(str)
    days, day = np.unique(d, return_inverse=True)
    nd = len(days)
    cells = []
    for app in CODE:
        a = ok & (L.app.values == app)
        for sd_ in ("O", "U"):
            b = a & (L.side.values == sd_)
            cells.append((app, sd_, "all", np.flatnonzero(b)))
            for s in ("pts", "reb", "ast", "fg3", "combo", "other"):
                i = np.flatnonzero(b & (grp.values == s))
                if len(i) >= 800:
                    cells.append((app, sd_, s, i))
    for f in feats:
        x = G["X"][f]
        if perm is not None:
            x = x[perm]
        fam = fams.get(f, 1)
        binary = f in G["binary"]
        for app, sd_, s, idx in cells:
            xi = x[idx]
            have = np.isfinite(xi)
            one = fam == 1 or app in ("sleeper", "fliff")
            if have.sum() < 400:
                continue
            sp = splits_for(d[idx], have, one)
            if sp is None:
                continue
            if binary:
                hi = xi == 1
                lo = xi == 0
            else:
                base = xi[have & sp[0]]
                if len(base) < 200:
                    continue
                c1, c2 = np.quantile(base, [1 / 3, 2 / 3])
                if c2 <= c1:
                    continue
                hi = have & (xi > c2)
                lo = have & (xi < c1)
            r = dict(f=f, app=app, side=sd_, stat=s)
            for nm, m in zip(("dev", "val", "test"), sp):
                h, l_ = m & hi, m & lo
                nh, nl = int(h.sum()), int(l_.sum())
                if nh < (60 if nm != "test" else 30) or nl < 60:
                    r[nm] = None
                    continue
                dd = day[idx]
                m1, se1 = clustered(dd[h], y[idx][h], np.ones(nh), nd)
                m0, se0 = clustered(dd[l_], y[idx][l_], np.ones(nl), nd)
                se = math.hypot(se1, se0)
                roi, rse = clustered(dd[h], pr[idx][h], np.ones(nh), nd)
                r[nm] = [float(m1 - m0), float((m1 - m0) / se) if se > 0 else 0.0, nh, float(roi), float(roi - 1.96 * rse), float(roi + 1.96 * rse), float(m1)]
            if r.get("dev") and r.get("val"):
                res.append(r)
    return res


def a_stat(r):
    """min z of dev and val in the dev direction (0 if signs differ)."""
    a, b = r["dev"], r["val"]
    if a[0] * b[0] <= 0:
        return 0.0
    return min(abs(a[1]), abs(b[1]))


# -- test B: selector / filter / tie-break on every ranker and elected set
def make_pools(L, elected):
    pools = {}
    ok = L.st.isin(["W", "L", "V", "T"])
    for app in CODE:
        be = BE[app]
        A = L[ok & (L.app == app)]
        if app == "prizepicks":
            A = A[((A.line % 1) > .25) & ~A.disc]
        pay = A.m / be if be else A.m
        A = A.assign(pay=pay)
        for side_ in ("all", "U", "O"):
            S = A if side_ == "all" else A[A.side == side_]
            for base in ("pw", "val", "mkt"):
                if base == "pw":
                    sc = S.pw
                elif base == "val":
                    sc = S.pw * S.pay
                else:
                    sc = S.p_mkt
                if base == "val" and app in ("prizepicks", "betr"):
                    continue
                T = S.assign(sc=sc)[sc.notna()]
                if len(T) < 500:
                    continue
                T = T.sort_values(["d", "sc", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
                T = T.drop_duplicates(["d", "nk"]).groupby("d", sort=False).head(40)
                pools[f"{SHORT[app]}|{side_}|{base}"] = (T.index.values, app)
    want = {l.nk + d for pool, _ in elected.values() for d in pool for l in pool[d][:40]}
    W = L[(L.nk + L.d).isin(want)]
    idx = {(r.app, r.d, r.nk, r.prop, round(r.line, 2), r.side): r.Index for r in W[["app", "d", "nk", "prop", "line", "side"]].itertuples()}
    miss = {}
    for name, (pool, app) in elected.items():
        rows = []
        for d in sorted(pool):
            for leg in pool[d][:40]:
                i = idx.get((leg.app, d, leg.nk, leg.prop, round(leg.line, 2), leg.side))
                if i is None:
                    miss[name] = miss.get(name, 0) + 1
                    i = -1
                rows.append((d, i, leg))
        pools["SET|" + name] = (rows, app)
    log("pools", len(pools), "elected legs without feature row", miss)
    return pools


def pool_arrays(L, name, spec):
    rows, app = spec
    be = BE[app]
    if name.startswith("SET|"):
        d = np.array([r[0] for r in rows])
        idx = np.array([r[1] for r in rows])
        st = np.array([r[2].st for r in rows])
        if app in ("prizepicks",):
            pay = np.full(len(rows), 1 / be)
        elif app == "underdog":
            pay = np.array([r[2].m for r in rows]) / be
        else:
            pay = np.array([r[2].m for r in rows])
    else:
        T = L.loc[rows]
        d, idx, st = T.d.values.astype(str), rows, T.st.values.astype(str)
        pay = (T.m.values / be) if be else T.m.values.astype(float)
    days, day = np.unique(d, return_inverse=True)
    start = np.searchsorted(day, np.arange(len(days)))
    pos = np.arange(len(day)) - start[day]
    return dict(app=app, idx=idx, d=d, days=days, day=day, start=start, pos=pos, nd=len(days),
                stk=np.isin(st, ["W", "L"]).astype(float), pr=np.where(st == "W", pay - 1, np.where(st == "L", -1.0, 0.0)))


def take(p, keep=None, score=None, N=10):
    if score is None:
        if keep is None:
            return p["pos"] < N
        cs = np.cumsum(keep)
        off = cs[p["start"]] - keep[p["start"]]
        return keep & (cs - off[p["day"]] <= N)
    o = np.lexsort((-score, p["day"]))
    sel = np.zeros(len(p["day"]), bool)
    sel[o[np.arange(len(o)) - p["start"][p["day"]] < N]] = True
    return sel


def sums(p, sel):
    i = p["day"][sel]
    return np.bincount(i, p["stk"][sel], p["nd"]), np.bincount(i, p["pr"][sel], p["nd"])


def variants(p, x, binary, m0, N):
    """yield (name, selection). x: support per pool row (nan = no value); m0: dev rows."""
    have = np.isfinite(x)
    if binary:
        one = have & (x == 1)
        yield "veto", take(p, keep=~one, N=N)
        yield "prefer", take(p, score=-p["pos"] + 100.0 * one, N=N)
        yield "tiebreak", take(p, score=-p["pos"] + 8.0 * one, N=N)
        yield "demote", take(p, score=-p["pos"] - 8.0 * one, N=N)
        return
    base = x[have & m0]
    if len(base) < 100 or np.nanstd(base) < 1e-12:
        return
    q20, q33, q50, q67 = np.quantile(base, [.2, .33, .5, .67])
    z = np.where(have, np.clip((x - base.mean()) / base.std(), -3, 3), 0.0)
    for nm, qq in (("veto20", q20), ("veto33", q33), ("veto50", q50)):
        yield nm, take(p, keep=~(have & (x < qq)), N=N)
    yield "keep67", take(p, keep=have & (x >= q67), N=N)
    for w in (2.0, 5.0, 15.0):
        yield f"boost{int(w)}", take(p, score=-p["pos"] + w * z, N=N)
    yield "select", take(p, score=np.where(have, x, -1e18) - p["pos"] * 1e-12, N=N)


def screen_pool(name, perm_seed=None, feats=None, full=False, N=10):
    p = G["P"][name]
    X = G["X"]
    idx = p["idx"]
    valid = idx >= 0
    order = None
    if perm_seed is not None:
        rng = np.random.default_rng(perm_seed)
        order = np.lexsort((rng.random(len(p["day"])), p["day"]))
    bsel = take(p, N=N)
    b = sums(p, bsel)
    out = []
    one_app = p["app"] in ("sleeper", "fliff")
    for f in (feats or G["feats"]):
        x = np.where(valid, X[f][np.where(valid, idx, 0)].astype(float), np.nan)
        if order is not None:
            x = x[order]
        have = np.isfinite(x)
        fam = G["fams"].get(f, 1)
        sp = splits_for(p["days"][p["day"]], have, fam == 1 or one_app)
        if sp is None:
            continue
        binary = f in G["binary"]
        if binary and have.any() and ((x == 1).sum() < 40):
            continue
        dm = [np.zeros(p["nd"], bool) for _ in sp]
        for k, m in enumerate(sp):
            dm[k][p["day"][m]] = True
        for vn, sel in variants(p, x, binary, sp[0], N):
            changed = int((sel & ~bsel).sum())
            if changed < 20:
                continue
            a = sums(p, sel)
            r = dict(f=f, v=vn, changed=changed)
            for k, lab in enumerate(("dev", "val", "test")):
                m = dm[k]
                s1, s0 = a[0][m].sum(), b[0][m].sum()
                if s1 < 30 or s0 < 30:
                    r[lab] = None
                    continue
                r1, r0 = a[1][m].sum() / s1, b[1][m].sum() / s0
                e = (a[1][m] - r1 * a[0][m]) / s1 - (b[1][m] - r0 * b[0][m]) / s0
                n = m.sum()
                se = math.sqrt((e ** 2).sum() * n / max(1, n - 1))
                r[lab] = [float(r1 - r0), float((r1 - r0) / se) if se > 1e-12 else 0.0, float(r1), int(s1)]
            if r["dev"] and r["val"]:
                if full:
                    for k, lab in enumerate(("dev", "val", "test")):
                        if r[lab]:
                            r[lab] += boot(a, b, dm[k])
                out.append(r)
    return out


def boot(a, b, m, B=2000):
    s1, n1, s0, n0 = a[0][m], a[1][m], b[0][m], b[1][m]
    ix = np.random.default_rng(5).integers(0, len(s1), (B, len(s1)))
    t1 = n1[ix].sum(1) / np.maximum(s1[ix].sum(1), 1e-9)
    t0 = n0[ix].sum(1) / np.maximum(s0[ix].sum(1), 1e-9)
    return [float(np.quantile(t1, .025)), float(np.quantile(t1, .975)), float(np.quantile(t1 - t0, .025)), float(np.quantile(t1 - t0, .975))]


def b_stat(r):
    return min(r["dev"][0], r["val"][0])


def strong(r):
    return r["dev"][0] > 0 and r["val"][0] > 0 and r["dev"][1] >= 1


def pool_job(name):
    famsets = {k: [f for f in G["feats"] if G["fams"].get(f, 1) == k] for k in (1, 2, 3, 0)}
    R = screen_pool(name)
    null = {k: [] for k in famsets}
    nulls_n = {k: [] for k in famsets}
    t = time.time()
    for i in range(NNULL):
        N_ = screen_pool(name, perm_seed=1000 + i)
        for k, fs in famsets.items():
            s = set(fs)
            z = [r for r in N_ if r["f"] in s]
            null[k].append(max([b_stat(r) for r in z], default=0.0))
            nulls_n[k].append(sum(strong(r) for r in z))
        if time.time() - t > float(os.environ.get("NULL_SEC", "700")) and i >= 19:
            break
    summ = []
    best = []
    for k, fs in famsets.items():
        s = set(fs)
        z = [r for r in R if r["f"] in s]
        if not z:
            continue
        top = max(z, key=b_stat)
        nb = np.array(null[k]) if null[k] else np.array([0.0])
        summ.append(dict(pool=name, fam=k, variants=len(z), strong=sum(strong(r) for r in z), strong_null=float(np.mean(nulls_n[k] or [0])),
                         best_f=top["f"], best_v=top["v"], best_min=b_stat(top), null_med=float(np.median(nb)), null_p95=float(np.quantile(nb, .95)),
                         p=float((1 + (nb >= b_stat(top)).sum()) / (1 + len(nb))), reps=len(nb)))
        if k:
            zz = sorted([r for r in z if strong(r)], key=b_stat, reverse=True)[:5]
            for r in zz:
                full = [x for x in screen_pool(name, feats=[r["f"]], full=True) if x["v"] == r["v"]]
                best.append(dict(pool=name, fam=k, **full[0]))
    return name, summ, best, R


# -- test C: slips on the elected sets, all structures
STRUCTS = {"prizepicks": [(n, "power") for n in (2, 3, 4, 5, 6)] + [(n, "flex") for n in (2, 3, 4, 5, 6)],
           "underdog": [(2, "standard")] + [(n, "flex") for n in (3, 4, 5, 6)],
           "fliff": [(n, "max") for n in (2, 3, 4, 5, 6)], "sleeper": [(n, "max") for n in (2, 3, 4, 5, 6)] + [(n, "flex") for n in (3, 4, 5, 6)]}
ELECT = {"UV2": ("UA_f21", "underdog", 10, 2, "standard", "random"), "UVF4": ("UA_f21", "underdog", 10, 4, "flex", "rank"),
         "F10": ("FL_pub", "fliff", 10, 2, "max", "random"), "FFAV": ("FF", "fliff", 30, 2, "max", "rank"),
         "S1": ("SL_strict", "sleeper", 10, 2, "max", "random"), "PPA3": ("ANH", "prizepicks", 10, 3, "power", "random"),
         "PPA4": ("ANH", "prizepicks", 10, 4, "flex", "random")}


def slip_run(pool_days, app, n, k, structure, pair, slate, gsim=20):
    sd = S7.SetDef("x", n, k, structure, app, pair=pair)
    names, Z, _, _ = S7.run([("x", sd)], {"x": pool_days}, slate, gsim, sorted(pool_days))
    z = Z["today"]
    return tuple(z[c][0] for c in "SNCW")


def periods(Zt, days, slate, one, have=None):
    S_, N_, C, W = Zt
    days = np.array(days)
    onegame = np.array([slate.get(d, 0) <= 1 for d in days])
    new = days >= "2026-10-01"
    if have:
        new &= days >= min(have)
    if one:
        cut = sorted(have)[len(have) // 2] if have else sorted(days[new])[new.sum() // 2]
        P_ = [("h1", new & (days < cut)), ("h2", new & (days >= cut)), ("26-27", new)]
    else:
        P_ = [("dev", days < "2026-02-01"), ("val", (days >= "2026-02-01") & (days < "2026-07-01")), ("26-27", new), ("24-25", days < "2025-07-01"),
              ("25-26", (days >= "2025-07-01") & (days < "2026-07-01")), ("all", np.ones(len(days), bool))]
    out = {}
    for nm, m in P_:
        if not m.any() or not (S_[:, m] > 0).any():
            continue
        r = S7.summarize(days[m], onegame[m], S_[:, m], N_[:, m], C[:, m], W[:, m])
        if r:
            out[nm] = {k_: r[k_] for k_ in ("roi", "lo", "hi", "spd", "mdd", "l1", "l2", "lose_day", "drought", "bank", "days")}
    return out


def variant_pool(p, rows, x, binary, vn):
    """elected pool re-ordered / filtered by the variant, as {d: [Leg]} (whole list kept in variant order)."""
    sp0 = p["sp0"]
    sel_all = None
    for nm, sel in variants(p, x, binary, sp0, 10 ** 6 if vn.startswith("veto") or vn == "keep67" else 40):
        if nm == vn:
            sel_all = sel
    if sel_all is None:
        return None
    have = np.isfinite(x)
    base = x[have & sp0]
    z = np.where(have, x, np.nan)
    if not binary and len(base):
        z = np.where(have, np.clip((x - base.mean()) / (base.std() or 1), -3, 3), 0.0)
    if vn in ("prefer", "tiebreak", "demote"):
        w = {"prefer": 100.0, "tiebreak": 8.0, "demote": -8.0}[vn]
        score = -p["pos"] + w * (x == 1)
    elif vn.startswith("boost"):
        score = -p["pos"] + float(vn[5:]) * z
    elif vn == "select":
        score = np.where(have, x, -1e18)
    else:
        score = -p["pos"].astype(float)
    out = {}
    for i in np.lexsort((-score, p["day"])):
        if sel_all[i] or vn in ("prefer", "tiebreak", "demote", "select") or vn.startswith("boost"):
            out.setdefault(rows[i][0], []).append(rows[i][2])
    return out


def test_c(pools_spec, BEST, SCREEN, slate, elected):
    rows_out = []
    for sname, (poolname, app, n, k, structure, pair) in ELECT.items():
        key = "SET|" + poolname
        if key not in G["P"]:
            continue
        p = G["P"][key]
        rows = pools_spec[key][0]
        one = app != "underdog"
        base_days = elected[poolname][0]
        cand = []
        for fam in (1, 2, 3):
            z = [r for r in SCREEN.get(key, []) if G["fams"].get(r["f"], 1) == fam and r["dev"][0] > 0 and r["val"][0] > 0]
            z = sorted(z, key=b_stat, reverse=True)
            seen = []
            for r in z:
                if r["f"] not in seen and len(seen) < 4:
                    seen.append(r["f"]); cand.append((r["f"], r["v"]))
        for f in ("ridge_f1", "ridge_f2", "ridge_f3", "ridge_all"):
            cand += [(f, "boost5"), (f, "veto20")]
        base_tab, base_z = {}, {}
        for kk, ss in STRUCTS[app]:
            try:
                Zb = slip_run(base_days, app, n, kk, ss, pair, slate)
                base_z[(kk, ss)] = Zb
                base_tab[(kk, ss)] = periods(Zb, sorted(base_days), slate, one)
                rows_out.append(dict(set=sname, f="BASE", v="", k=kk, structure=ss, res=base_tab[(kk, ss)]))
            except Exception as ex:
                log("struct", app, kk, ss, repr(ex)[:100])
        idx = p["idx"]
        for f, vn in cand:
            x = np.where(idx >= 0, G["X"][f][np.where(idx >= 0, idx, 0)], np.nan)
            sp = splits_for(p["days"][p["day"]], np.isfinite(x), G["fams"].get(f, 1) == 1 or one)
            if sp is None:
                continue
            p["sp0"] = sp[0]
            vp = variant_pool(p, rows, x, f in G["binary"], vn)
            if not vp:
                continue
            for d in base_days:
                vp.setdefault(d, [])
            f1 = G["fams"].get(f, 1) == 1
            have = sorted(set(p["days"][p["day"][np.isfinite(x)]])) if f1 else None
            one_ = one or f1
            Zv = slip_run(vp, app, n, k, structure, pair, slate)
            res = periods(Zv, sorted(vp), slate, one_, have)
            b0 = periods(base_z[(k, structure)], sorted(base_days), slate, one_, have) if (k, structure) in base_z else {}
            a_, b_ = ("h1", "h2") if one_ else ("dev", "val")
            good = all(x_ in res and x_ in b0 and res[x_]["roi"] > b0[x_]["roi"] for x_ in (a_, b_))
            rows_out.append(dict(set=sname, f=f, v=vn, k=k, structure=structure, res=res, base=b0, better_both=good))
            if good:
                for kk, ss in STRUCTS[app]:
                    if (kk, ss) == (k, structure) or (kk, ss) not in base_z:
                        continue
                    Zs = slip_run(vp, app, n, kk, ss, pair, slate)
                    rows_out.append(dict(set=sname, f=f, v=vn, k=kk, structure=ss, res=periods(Zs, sorted(vp), slate, one_, have),
                                         base=periods(base_z[(kk, ss)], sorted(base_days), slate, one_, have)))
        log("test C", sname, len(cand))
    return rows_out


def main():
    OUT = []

    def emit(section, r):
        OUT.append((section, json.dumps(S7.clean(r))))
    c = SE.conn()
    c.execute("SET statement_timeout='900s'")
    c.execute("SET max_parallel_workers_per_gather=0")
    L = load_legs(c)
    gl = load_logs(c)
    I = load_injuries(c)
    A = load_asof(c)
    pools7, slate, conn7 = S7.load()
    dis = q(c, S7.QUERIES["disc"][0] + " SELECT game_date d, name_key nk, prop, line::float8 line FROM t")
    c.close()
    if conn7:
        conn7.close()
    dis = set(zip(dis.d, dis.nk, dis["prop"], dis.line.astype(float).round(2)))
    L["disc"] = [(a, b, c_, round(e, 2)) in dis and ap == "prizepicks" for a, b, c_, e, ap in zip(L.d, L.nk, L["prop"], L.line, L.app)]
    at_ = gl[["pid", "d", "team", "opp"]].rename(columns={"team": "gteam", "opp": "gopp"})
    L = L.merge(at_, on=["pid", "d"], how="left")
    log("team differs from box score", round(float((L.gteam.notna() & (L.gteam != L.team)).mean()), 4))
    L["team"] = L.gteam.fillna(L.team); L["opp"] = L.gopp.fillna(L.opp)
    L = L.drop(columns=["gteam", "gopp"])
    log("legs", len(L), "scored", round(float(L.pw.notna().mean()), 3), "logs", len(gl), "injury", len(I))
    tg = team_games(gl)
    L, fams, grp = make_features(L, gl, tg, I, A)
    ridge = ridge_family(L, fams)
    for k, v in ridge.items():
        L[k] = v.values
        fams[k] = {"ridge_f1": 1, "ridge_f2": 2, "ridge_f3": 3, "ridge_all": 0}[k]
    feats = [f for f in fams if L[f].notna().sum() > 2000 and L[f].nunique() > 1]
    binary = {f for f in feats if fams[f] in (2, 3) and not f.startswith("ridge")}
    feats = [f for f in feats if f not in binary or L[f].sum() >= 200]
    cov = {f: [int(L[f].notna().sum()) if f not in binary else int((L[f] == 1).sum()), int(fams[f])] for f in feats}
    emit("coverage", cov)
    log("features used", len(feats), "binary", len(binary & set(feats)))
    G["X"] = {f: L[f].values.astype(np.float32) for f in feats}
    G["feats"], G["fams"], G["binary"] = feats, fams, binary
    # test A
    feats_a = [f for f in feats if not f.startswith("ridge")] + [f for f in feats if f.startswith("ridge")]
    RA = test_a(L, fams, grp, feats_a)
    log("test A cells", len(RA))
    days, day = np.unique(L.d.values.astype(str), return_inverse=True)
    pday = L.groupby(["d", "pid"], sort=False).ngroup().values
    rng = np.random.default_rng(17)
    nullmax = {k: [] for k in (1, 2, 3)}
    nullcnt = {k: [] for k in (1, 2, 3)}
    first = np.unique(pday, return_index=True)[1]
    rep_day = day[first]
    t = time.time()
    for i in range(NNULL_A):
        o = np.lexsort((rng.random(len(first)), rep_day))
        base_o = np.lexsort((np.arange(len(first)), rep_day))
        donor = np.empty(len(first), int); donor[base_o] = o        # player-day -> another player-day of the same date
        perm = first[donor][pday]
        R = test_a(L, fams, grp, [f for f in feats_a if not f.startswith("ridge")], perm=perm)
        for k in nullmax:
            z = [a_stat(r) for r in R if fams[r["f"]] == k]
            nullmax[k].append(max(z, default=0)); nullcnt[k].append(sum(v >= 2 for v in z))
        if time.time() - t > float(os.environ.get("NULLA_SEC", "2400")) and i >= 19:
            break
        if i % 5 == 0:
            log("null A rep", i)
    for k in (1, 2, 3):
        z = [r for r in RA if fams[r["f"]] == k and not r["f"].startswith("ridge")]
        nm = np.array(nullmax[k] or [0])
        top = sorted(z, key=a_stat, reverse=True)
        emit("A_summary", dict(fam=k, cells=len(z), ge2=sum(a_stat(r) >= 2 for r in z), ge2_null=float(np.mean(nullcnt[k] or [0])), best=a_stat(top[0]) if top else 0,
                               null_med=float(np.median(nm)), null_p95=float(np.quantile(nm, .95)), reps=len(nm),
                               test_same_sign=sum(1 for r in top[:40] if r.get("test") and r["test"][0] * r["dev"][0] > 0), test_have=sum(1 for r in top[:40] if r.get("test"))))
        for r in top[:40]:
            emit("A_top", dict(fam=k, **r))
    for r in RA:
        if r["f"].startswith("ridge"):
            emit("A_ridge", r)
    log("A done")
    # test B
    elected = {name: (pools7[name], app) for name, app in (("UA_f21", "underdog"), ("FL_pub", "fliff"), ("FF", "fliff"), ("SL_strict", "sleeper"), ("ANH", "prizepicks")) if name in pools7}
    spec = make_pools(L, elected)
    G["P"] = {k: pool_arrays(L, k, v) for k, v in spec.items()}
    with mp.get_context("fork").Pool(min(4, os.cpu_count() or 2)) as pool:
        res = pool.map(pool_job, list(spec), chunksize=1)
    SCREEN = {}
    total = 0
    for name, summ, best, R in res:
        SCREEN[name] = R
        total += len(R)
        p = G["P"][name]
        b = sums(p, take(p, N=10))
        base = {}
        for lab, a_, z_ in (("24-25", "2024-07", "2025-07"), ("25-26", "2025-07", "2026-07"), ("26-27", "2026-10", "2027-07")):
            m = (p["days"] >= a_) & (p["days"] < z_)
            if b[0][m].sum() > 0:
                base[lab] = [float(b[1][m].sum() / b[0][m].sum()), int(b[0][m].sum())]
        emit("B_base", dict(pool=name, base=base))
        for r in summ:
            emit("B_summary", r)
        for r in best:
            emit("B_best", r)
        if name.startswith("SET|"):
            for r in R:
                if G["fams"].get(r["f"]) == 0 or r["f"].startswith("ridge"):
                    emit("B_ridge_set", dict(pool=name, **r))
    emit("B_total", dict(cells=total, pools=len(res)))
    log("B done", total)
    for r in test_c(spec, None, SCREEN, slate, elected):
        emit("C", r)
    so = os.environ.get("SETONLY") == "1"
    tab = "nba_research.x2_match9_" + ("set" if so else "out")
    if so:
        OUT += [("B_all", json.dumps(S7.clean(dict(pool=n_, **r)))) for n_, R in SCREEN.items() for r in R]
    c = SE.conn()
    c.execute(f"CREATE TABLE IF NOT EXISTS {tab} (section text, row_no int, data jsonb)")
    c.execute(f"DELETE FROM {tab}")
    with c.cursor() as cur, cur.copy(f"COPY {tab} FROM STDIN") as cp:
        for i, (s, j) in enumerate(OUT):
            cp.write_row((s, i, j))
    log("wrote", len(OUT))


if __name__ == "__main__":
    if os.environ.get("SETONLY") == "1":
        _sf, _pd, _mp = splits_for, periods, make_pools
        splits_for = lambda d, have, one: _sf(d, have, True)
        periods = lambda Zt, days, slate, one, have=None: _pd(Zt, days, slate, True, have)
        make_pools = lambda L, e: {k: v for k, v in _mp(L, e).items() if k.startswith("SET|")}
        test_a = lambda *a, **k: []
    main()
