#!/usr/bin/env python3
"""X2 PUBLISHER: the final research slip sets in the row shape of nba_score.final_slips. NBA only.
Selection code is IMPORTED UNCHANGED: research_x2_forward.pool_set / build_day (R79-R82, and the F2 / UV pools),
research_x2_slate8.build_app / sets() (UV Flex-4, Fliff top-10 2-pick). Nothing here re-ranks anything.
PUB_MODE=DRY (default): writes only nba_research.x2_pub_dry / x2_pub_dry_legs.
PUB_MODE=LIVE: inserts into nba_score.final_slips ONLY if nba_config.classification_config has config_key 'x2_live' with
config_json {"on": true}; otherwise it prints REFUSED and writes nothing. It also refuses once the first game has tipped.
x2_live keys: on (bool), sets (list, default UV2 UVF4 F2 F3 PP3P PP4F; add "S1" to publish Sleeper), apps (list), max_unit (dollars,
absent = no cap), ladder ({"levels": [...], "bets": [...]}, absent = +$1 per $25), since (date the dollar ladder starts; absent = every X2_ row ever published).
Env: PUB_MODE, DATES=d1,d2 (DRY; default today PT), PUB_APPS=fliff,... (this run only those apps), PUB_FLIFF_MAXAGE_H (default 4).
An app is published only when its own pool of the date is in x2_legs AND a scoring run finished after that pool's snapshot."""
import hashlib, json, os, re, sys, time
from datetime import datetime, timedelta, timezone

os.environ["WRITE"] = "0"                        # the tracker code never writes when imported here
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import psycopg

T0 = time.time()
K_STD = 25 / 14                                  # production stores a standard PrizePicks / Underdog leg as 1.7857142857; x2 stores 1.0
LIVE_TBL = "nba_score.final_slips"
REHEARSE_TBL = "nba_research.x2_pub_rehearse"    # research_x2_pubrehearse.py: the only other table publish_live accepts
APPS = ("prizepicks", "underdog", "sleeper", "fliff")
APP_ALIAS = {"pp": "prizepicks", "ud": "underdog", "sl": "sleeper", "fl": "fliff", **{a: a for a in APPS}}
LADDER_STEP = 25.0                               # owner 2026-12-27: $1 a slip, +$1 per $25 accumulated, -$1 per $25 dropped, floor $1
BANK_DEPTH = 10                                  # X2_FALLBACK10_R1: next ranks of the set's own list (F3: the whole list)
UD_CAP = 7                                       # owner 2026-12-27 19:53 Bogota: Underdog up to 7 slips a day
JESSI_APPS, JON_APPS = ("prizepicks", "sleeper", "fliff"), ("prizepicks", "sleeper", "fliff", "underdog")
TOP_N = 4                                        # owner 11-18: Jessi best 4 per app; Jon Tier 1 = best 4 per app, rest Tier 2
BEST = ("UVF4", "UV2", "PP4F", "PP3P", "F2", "F3", "S1")   # "best first" across sets: published 2026-27 set ROI, then slip number (proposed)
PROP_PROD = {"fantasy_points": "fantasy_score", "1h_pts_+_rebs_+_asts": "pra_h1", "to_record_a_double_double": "double_double",
             "to_record_a_triple_double": "triple_double"}
# our set -> (tracker rule, production cand prefix, payout table reference)
SETS = {"UV2": ("R80", "X2_UV2", "underdog standard 2-pick 3.5x x leg modifiers"),
        "UVF4": (None, "X2_UVF4", "underdog flex 4-pick (7.2x / 1.4x assumed, read in app) x leg modifiers"),
        "F2": (None, "X2_F2", "fliff max 2-pick = floor2(m1 x m2)"),
        "F3": ("R79", "X2_F3", "fliff max 2-pick = floor2(m1 x m2)"),
        "PP3P": ("R82", "X2_PP3P", "prizepicks power 3-pick 6x"),
        "PP4F": ("R82", "X2_PP4F", "prizepicks flex 4-pick"),
        "S1": ("R81", "X2_S1", "sleeper 2-pick = floor2(m1 x m2); FALLBACK set")}
DEFAULT_SETS = ("UV2", "UVF4", "F2", "F3", "PP3P", "PP4F")          # S1 (Sleeper) is the fallback set: only if x2_live.sets names it
SET_APP = {"UV2": "underdog", "UVF4": "underdog", "F2": "fliff", "F3": "fliff", "PP3P": "prizepicks", "PP4F": "prizepicks", "S1": "sleeper"}
# the structure of each set as research_x2_settle.settle_slip names it
X2_STRUCT = {"UV2": "standard", "UVF4": "flex", "F2": "max", "F3": "max", "PP3P": "power", "PP4F": "flex", "S1": "max"}
# set -> (pool of its ranked list, exclude the top n players of another pool)
BANK_POOL = {"UV2": ("UV", None), "UVF4": ("UV", None), "F2": ("F2", None), "F3": ("F3", ("F2", 10)), "PP3P": ("P5a", None),
             "PP4F": ("P5a", None), "S1": ("S1", None)}
PORT_SET = {"UV2": ("R80", "UV"), "F3": ("R79", "F3"), "S1": ("R81", "S1"), "PP3P": ("R82", "P5a"), "PP4F": ("R82", "P5b")}
_FW = None


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def fw():
    """the tracker module, connected read-only."""
    global _FW
    if _FW is None:
        import research_x2_forward as F
        F.WRITE = False
        F.conn.execute("SET default_transaction_read_only = on")
        F.conn.execute("SET max_parallel_workers_per_gather = 0")
        _FW = F
    return _FW


def seed_of(rid, d):
    return int(hashlib.md5(f"{rid}|{d}".encode()).hexdigest()[:8], 16)


def ladder_table(cfg):
    """x2_live.ladder {"levels": [25, 50, ...], "bets": [1, 2, 4, ...]} (owner 2026-12-27 23:54: levels, doubling) -> (levels, bets), or None when
    absent or malformed (then +$1 per $25)."""
    try:
        t = cfg.get("ladder") or {}
        lv, bt = [float(x) for x in t["levels"]], [float(x) for x in t["bets"]]
        if lv and len(bt) == len(lv) + 1 and lv == sorted(set(lv)) and lv[0] > 0 and min(bt) >= 1:
            return lv, bt
        log("x2_live.ladder is malformed: +$1 per $25 used")
    except (KeyError, TypeError, ValueError):
        pass
    return None


def ladder_unit(day_profits, max_unit=None, table=None):
    """dollar unit after the given days (profit in dollars per day, oldest first): ladder() of daily/lad.py.
    table (levels, bets): the bet of the highest level the accumulated total stands at (a total back under a level steps down)."""
    if table:
        acc = 0.0
        for p in day_profits:
            acc = round(acc + float(p), 6)
        u = table[1][sum(acc >= x for x in table[0])]
        return u if max_unit is None else min(u, max(1, int(max_unit)))
    unit, anchor, acc = 1, 0.0, 0.0
    cap = None if max_unit is None else max(1, int(max_unit))
    for p in day_profits:
        acc = round(acc + float(p), 6)
        while acc >= anchor + LADDER_STEP:
            anchor += LADDER_STEP
            if cap is None or unit < cap:
                unit += 1
        while unit > 1 and acc <= anchor - LADDER_STEP:
            unit -= 1
            anchor -= LADDER_STEP
    return unit if cap is None else min(unit, cap)


def stake_unit(conn, d, cfg, table=LIVE_TBL):
    """the unit of slate d, one for every app. Fixed per day: rows already published for d keep theirs."""
    have = conn.execute(f"SELECT max(stake) FROM {table} WHERE game_date=%s AND left(cand,3)='X2_'", (d,)).fetchone()[0]
    if have:
        return float(have)
    since = max(str(cfg.get("since") or "2000-01-01")[:10], str(cfg.get("acc_since") or "")[:10])    # acc_since (owner 2026-12-29): the total counts from here; a far date holds it at zero
    rows = conn.execute(f"SELECT game_date, sum(stake*profit)::float8 FROM {table} WHERE left(cand,3)='X2_' AND status='graded' "
                        "AND profit IS NOT NULL AND game_date < %s AND game_date >= %s GROUP BY 1 ORDER BY 1", (d, since)).fetchall()
    return float(ladder_unit([p for _, p in rows], cfg.get("max_unit"), ladder_table(cfg)))


def gid(x):
    """any spelling of an NBA game id -> digits as int string; None for the placeholder of a leg without one."""
    if x is None or str(x).startswith("solo"):
        return None
    n = re.sub(r"\D", "", str(x).split(".")[0])
    return str(int(n)) if n else None


def team_key(x):
    return None if x is None else str(x).replace("nba_", "")


def opponent_guard(legs):
    """-> why the slip cannot be published ('' = fine): every leg must have a known game and team, all different. This covers two
    PrizePicks legs that x2_legs carries without a game id (they could be opponents)."""
    if any(l.get("x2gm") is None or team_key(l.get("team")) is None for l in legs):
        return "a leg has no known game or team"
    if len({l["x2gm"] for l in legs}) < len(legs):
        return "two legs of one game"
    if len({team_key(l["team"]) for l in legs}) < len(legs):
        return "two legs of one team"
    return ""


def pool_ready(conn, d, app, now, fliff_maxage_h=4.0):
    """-> ('' or why not). The app's own pool of the date must be in x2_legs and scored after its snapshot; Fliff also not stale."""
    snap = conn.execute("SELECT max(snapshot_ts) FROM nba_research.x2_legs WHERE game_date=%s AND app=%s AND NOT coalesce(late_insert,false)",
                        (d, app)).fetchone()[0]
    if snap is None:
        return "no pool of the date in x2_legs"
    run = conn.execute("SELECT 1 FROM nba_research.x2_daily_runs WHERE game_date=%s AND status='ok' AND computed_at >= %s AND "
                       "((stage='live' AND coalesce((info->'apps'->>%s)::int,0) > 0) OR (stage='live_fliff' AND %s='fliff')) LIMIT 1",
                       (d, snap, app, app)).fetchone()
    if not run:
        return f"pool of {snap:%H:%M} UTC not scored yet"
    if app == "fliff" and now - snap > timedelta(hours=fliff_maxage_h):
        return f"Fliff pool is stale (snapshot {snap:%H:%M} UTC, limit {fliff_maxage_h:g} h)"
    return ""


def bank_of(set_name, pools, slips):
    """the set's own ranked list minus the players its slips of the day use: the next BANK_DEPTH (F3: all)."""
    pool, excl = BANK_POOL[set_name]
    used = {l["name_key"] for s in slips for l in s["legs"]}
    if excl:
        used |= {l["name_key"] for l in pools.get(excl[0], [])[:excl[1]]}
    free = [l for l in pools.get(pool, []) if l["name_key"] not in used]
    return free if set_name == "F3" else free[:BANK_DEPTH]


def profiles(rows):
    """Jessi and Jon get the owner's own slips (same legs, no variant leg), limited by their apps and page rules."""
    order = sorted(rows, key=lambda r: (r["app"], BEST.index(r["set_name"]), int(r["cand"].rsplit("_", 1)[1])))
    k = {}
    for r in order:
        a = r["app"]; k[a] = k.get(a, 0) + 1
        pr = {"owner": {"stake": r["stake"], "src": "X2 dollar ladder"}}
        if a in JESSI_APPS and k[a] <= TOP_N:
            pr["jessi"] = {"rank": k[a], "stake": r["stake"], "src": "same dollar ladder unit as the owner"}
        if a in JON_APPS:
            pr["jon"] = {"rank": k[a], "tier": 1 if k[a] <= TOP_N else 2}          # no stake shown on Jon's page
        r["profiles"] = pr
    return rows


def cap_underdog(rows, other=0):
    """at most UD_CAP Underdog slips a day, counting `other` rows already there; the best sets are kept first."""
    ud = sorted((r for r in rows if r["app"] == "underdog"), key=lambda r: (BEST.index(r["set_name"]), r["cand"]))
    drop = {r["cand"] for r in ud[max(0, UD_CAP - other):]}
    if drop:
        log("underdog cap", UD_CAP, "dropped", sorted(drop))
    return [r for r in rows if r["cand"] not in drop]


def as_dict(l):
    """research_x2_slate7.Leg -> the leg dict of the tracker."""
    return dict(app=l.app, name_key=l.nk, player_id=None, prop=l.prop, line=l.line, side=l.side, mult=l.m, team=l.team, game=l.game,
                st=l.st, line_type=None, score=None)


# ------------------------------------------------------------------ daily build (live tables of the date)
def build_daily(d, days, live=True, sets=None):
    """-> ({set: [slip, ...]}, {set: why missing}, pools). slip = dict(app, structure, legs). sets: only these (default all)."""
    want = set(sets if sets is not None else SETS)
    need_pools = {BANK_POOL[k][0] for k in want} | ({"F2"} if "F3" in want else set())
    F = fw()
    import research_x2_slate7 as S7
    import research_x2_slate8 as S8
    games = F.conn.execute("SELECT count(*) FROM nba_calendar.slate_games WHERE game_date=%s AND coalesce(game_status_text,'') !~* 'ppd|postpon'",
                           (d,)).fetchone()[0]
    pools, miss = {}, {}
    for name in ("UV", "F2", "F3", "S1", "P5a"):
        if name not in need_pools:
            continue
        try:
            pools[name] = F.pool_set(name, d, days, live)
        except Exception as e:
            miss[name] = f"{type(e).__name__}: {e}"[:200]
        log(d, "pool", name, len(pools.get(name, [])), miss.get(name, ""))
    if "P5a" in pools:
        pools["P5b"] = pools["P5a"]
    out, why = {}, {}
    for key, (rid, fset) in PORT_SET.items():
        if key not in want:
            continue
        need = [fset] + (["F2"] if fset == "F3" else [])
        bad = [n for n in need if n not in pools]
        if bad:
            why[key] = miss.get(bad[0].replace("P5b", "P5a"), "pool missing")
            continue
        out[key] = F.build_day([fset], pools, games, np.random.default_rng(seed_of(rid, d)))
    meta = {(l["app"], l["name_key"], l["prop"], l["line"], l["side"]): l for v in pools.values() for l in v}
    D = S8.sets()
    for key, sname, src, pname in (("UVF4", "UVF4r", "UV", "UV"), ("F2", "F2", "F2", "FL_pub")):
        if key not in want:
            continue
        if src not in pools:
            why[key] = miss.get(src, "pool missing")
            continue
        sd = D[sname]
        legs = [S7.Leg(l["app"], d, l["name_key"], l["prop"], l["line"], l["side"], l["mult"], l["team"], l["game"], "N") for l in pools[src]]
        rng = np.random.default_rng([7, 0, int(d.replace("-", ""))])          # slate8's own draw 0
        got = S8.build_app(sd.app, [(sname, sd)], d, games, {pname: {d: legs}}, rng, {}, .34, 2)
        out[key] = [dict(app=sd.app, structure=sd.structure,
                         legs=[meta[(sd.app, x.nk, x.prop, x.line, x.side)] for x in sl]) for _, sl in got]
    return out, why, pools


def stored_port(conn, d):
    """the tracker's own stored slips of the date (R79-R82), if any."""
    if conn.execute("SELECT to_regclass('nba_research.x2_fwd_port_slips') IS NULL").fetchone()[0]:
        return {}
    out = {}
    for rid, sn, app, st, legs in conn.execute(
            "SELECT rule_id, set_name, app, structure, legs FROM nba_research.x2_fwd_port_slips WHERE game_date=%s AND rule_id IN "
            "('R79','R80','R81','R82') ORDER BY rule_id, slip_no", (d,)).fetchall():
        key = next(k for k, v in PORT_SET.items() if v == (rid, sn))
        out.setdefault(key, []).append(dict(app=app, structure=st, legs=[dict(l, app=app) for l in legs]))
    return out


# ------------------------------------------------------------------ mapping to the production shape
class Mapper:
    def __init__(self, conn, d, cfg=None, table=LIVE_TBL):
        import final_slips_build as B
        self.B, self.d, self.conn = B, d, conn
        self.unit = stake_unit(conn, d, cfg or {}, table)
        self.names = B.names_map(conn)
        self.ev = B.event_index(conn, d)
        self.teams = B.team_map(conn, d)
        self.sched = {}                          # team id -> game of the date
        for g, h, a in conn.execute("SELECT game_id, home_team_id, away_team_id FROM nba_calendar.games WHERE game_date=%s", (d,)).fetchall():
            self.sched[team_key(h)] = self.sched[team_key(a)] = gid(g)
        self.tip = conn.execute("SELECT min(game_datetime_utc) FROM nba_calendar.games WHERE game_date=%s", (d,)).fetchone()[0]
        try:
            self.ppr = B.pp_run(conn, self.tip)[0]
        except Exception as e:
            log("pp board run unavailable", e)
            self.ppr = {}
        self.pid_nk, self.team_ab, self.info = {}, {}, {}
        for a, nk, pid, team, lt, ts, pr, line, side in conn.execute(
                "SELECT app, name_key, player_id, team, line_type, snapshot_ts, prop, line::float8, side::text FROM nba_research.x2_legs "
                "WHERE game_date=%s AND app IN ('prizepicks','underdog','sleeper','fliff')", (d,)).fetchall():
            if pid is not None:
                self.pid_nk[nk] = int(pid)
            self.info[(a, nk, pr, round(float(line), 2), side)] = (lt, ts)

    def leg(self, app, l):
        key = (app, l["name_key"], l["prop"], round(float(l["line"]), 2), l["side"])
        lt, ts = self.info.get(key, (l.get("line_type") or "regular", None))
        pid = l.get("player_id") or self.pid_nk.get(l["name_key"])
        pid = None if pid is None else str(int(pid))
        prop = PROP_PROD.get(l["prop"], l["prop"])
        m = float(l["mult"])
        pm = m * K_STD if app in ("underdog", "prizepicks") else m
        p = l.get("score")
        p = float(p) if p is not None and 0 < float(p) < 1 else None
        if app == "underdog" and l.get("score") is not None and m:          # the UV score is p_win x modifier
            v = float(l["score"]) / m
            p = v if 0 < v < 1 else None
        if app in ("fliff", "sleeper"):
            p = None                                                      # their scores are edges / EVs, not probabilities
        o = dict(pid=pid, prop=prop, side="Over" if l["side"] == "O" else "Under", line=float(l["line"]), lt=lt, line_type=lt, mult=pm,
                 factor=pm, hre=p, team=self.teams.get(pid), player=self.names.get(pid), tier="R", game=None, event_id=None)
        self.B.enrich(o, app, self.d, self.names, self.ev, self.ppr)
        o["game"] = o["event_id"]
        ts = ts or l.get("snapshot_ts")
        ts = None if ts is None else str(ts)
        # research keys kept on the stored leg: the grader, the recheck and the screen need them
        o.update(nk=l["name_key"], x2prop=l["prop"], x2game=None if gid(l["game"]) is None else str(l["game"]), x2team=l["team"], x2m=m,
                 x2ts=ts, x2gm=gid(l["game"]) or self.sched.get(team_key(o["team"])))
        return o

    @staticmethod
    def complete(o):
        return not any(o.get(k) is None for k in ("pid", "player", "team"))

    def rows(self, slips_by_set, pools=None):
        out = []
        for key, slips in slips_by_set.items():
            rid, prefix, ref = SETS[key]
            bank = [self.leg(SET_APP[key], l) for l in bank_of(key, pools or {}, slips)]
            bank = [o for o in bank if self.complete(o) and o["x2gm"] is not None]
            for i, s in enumerate(slips, 1):
                app, n = s["app"], len(s["legs"])
                st = ("F" if s["structure"] == "flex" else "P" if s["structure"] == "power" else "S") + str(n)
                head = "PRIMARY" if app == "underdog" else "PLAY"
                note = f"{head}/X2{'-FALLBACK' if key == 'S1' else ''} books=X2 set={key}" + (f" rule={rid}" if rid else " slate8") + f" pay={ref}"
                legs = [self.leg(app, l) for l in s["legs"]]
                why = "a leg has no player id, name or team" if not all(map(self.complete, legs)) else opponent_guard(legs)
                if why:
                    log("skipped", f"{prefix}_{i}", why)
                    continue
                out.append(dict(game_date=self.d, app=app, cand=f"{prefix}_{i}", structure=st, legs=legs, bank=bank,
                                stake=self.unit, payout_note=note, set_name=key, research_structure=X2_STRUCT[key]))
        return out


# ------------------------------------------------------------------ dry grader (official app rules, research_x2_settle.settle_slip)
def settle_rows(conn, d):
    return {(a, nk, pr, round(float(ln), 2), s): st for a, nk, pr, ln, s, st in conn.execute(
        "SELECT app, name_key, prop, line::float8, side::text, coalesce(combo_status, status)::text FROM nba_research.x2_settle_legs "
        "WHERE game_date=%s", (d,)).fetchall()}


def grade_slip(app, research_structure, legs):
    """legs: dicts with st in W L T V N, team, game, mult (x2 units), side O/U -> multiple of the stake returned."""
    import research_x2_settle as SE
    return float(SE.settle_slip(app, research_structure, [dict(status="V" if l["st"] == "N" else l["st"], team=l["team"], game_id=l["game"],
                 mult=l["mult"], side="more" if l["side"] == "O" else "less", player=i, line_type="standard") for i, l in enumerate(legs)],
                 mode="conservative"))


def grade_row(row, settled):
    """-> (status, hits, voids, profit per 1 unit of stake) as final_slips stores them."""
    legs = []
    for o in row["legs"]:
        x = dict(name_key=o["nk"], prop=o["x2prop"], line=float(o["line"]), side="O" if o["side"] == "Over" else "U", mult=o["x2m"],
                 team=o["x2team"], game=o["x2game"] or "solo~" + o["nk"])
        st = settled.get((row["app"], x["name_key"], x["prop"], round(x["line"], 2), x["side"]))
        if st is None:
            return "pending", None, None, None
        legs.append(dict(x, st=st))
    v = grade_slip(row["app"], row["research_structure"], legs)
    return "graded", sum(l["st"] == "W" for l in legs), sum(l["st"] in ("V", "T", "N") for l in legs), v - 1.0


# ------------------------------------------------------------------ writers
DDL = ["""CREATE TABLE IF NOT EXISTS nba_research.x2_pub_dry (game_date date NOT NULL, app text NOT NULL, cand text NOT NULL,
 structure text NOT NULL, legs jsonb NOT NULL, stake double precision NOT NULL DEFAULT 1, payout_note text, board_built_at timestamptz,
 built_at timestamptz NOT NULL DEFAULT now(), status text NOT NULL DEFAULT 'pending', hits int, voids int, profit double precision,
 graded_at timestamptz, legs_orig jsonb, recheck jsonb, set_name text, src text, PRIMARY KEY (game_date, app, cand))""",
       "ALTER TABLE nba_research.x2_pub_dry ADD COLUMN IF NOT EXISTS profiles jsonb",
       """CREATE TABLE IF NOT EXISTS nba_research.x2_pub_dry_legs (game_date date, cand text, leg_no int, app text, set_name text, player_id text,
 player text, name_key text, x2_prop text, prod_prop text, line real, side text, x2_mult real, prod_mult double precision, team text,
 event_id text, settle text, src text, PRIMARY KEY (game_date, app, cand, leg_no))"""]


def write_dry(conn, d, rows, src, built_at, settled):
    with conn.transaction():
        conn.execute("DELETE FROM nba_research.x2_pub_dry WHERE game_date=%s", (d,))
        conn.execute("DELETE FROM nba_research.x2_pub_dry_legs WHERE game_date=%s", (d,))
        for r in rows:
            status, hits, voids, profit = grade_row(r, settled)
            conn.execute("INSERT INTO nba_research.x2_pub_dry (game_date, app, cand, structure, legs, stake, payout_note, board_built_at, built_at, "
                         "status, hits, voids, profit, graded_at, set_name, src) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,coalesce(%s,now()),%s,%s,%s,%s,"
                         "CASE WHEN %s='graded' THEN now() END,%s,%s)",
                         (d, r["app"], r["cand"], r["structure"], json.dumps(r["legs"]),
                          r["stake"], r["payout_note"], built_at, built_at, status, hits, voids, profit, status, r["set_name"], src))
            conn.execute("UPDATE nba_research.x2_pub_dry SET profiles=%s WHERE game_date=%s AND app=%s AND cand=%s",
                         (json.dumps(r["profiles"]), d, r["app"], r["cand"]))
            for n, o in enumerate(r["legs"], 1):
                x = dict(name_key=o["nk"], prop=o["x2prop"], line=float(o["line"]), side="O" if o["side"] == "Over" else "U",
                         mult=o["x2m"])
                conn.execute("INSERT INTO nba_research.x2_pub_dry_legs VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                             (d, r["cand"], n, r["app"], r["set_name"], o["pid"], o["player"], x["name_key"], x["prop"], o["prop"], x["line"],
                              x["side"], x["mult"], o["mult"], o["team"], o["event_id"],
                              settled.get((r["app"], x["name_key"], x["prop"], round(x["line"], 2), x["side"])), src))


def live_switch(conn):
    r = conn.execute("SELECT config_json FROM nba_config.classification_config WHERE config_key='x2_live'").fetchone()
    return bool(r and r[0] and r[0].get("on") is True), (r[0] if r and r[0] else {})


def ensure_bank(conn, table=LIVE_TBL):
    """nullable column, added once; no existing column or row changes."""
    if not conn.execute("SELECT 1 FROM information_schema.columns WHERE table_schema=%s AND table_name=%s AND column_name='bank'",
                        tuple(table.split("."))).fetchone():
        conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS bank jsonb")


def wanted(cfg, env_apps):
    """-> (sets, apps) of this run."""
    sets = [s for s in (cfg.get("sets") or DEFAULT_SETS) if s in SETS]
    apps = {APP_ALIAS.get(str(a).strip().lower()) for a in (cfg.get("apps") or APPS)}
    if env_apps:
        apps &= {APP_ALIAS.get(a.strip().lower()) for a in env_apps.split(",")}
    return [s for s in sets if SET_APP[s] in apps], sorted(a for a in apps if a)


def published(conn, d, table=LIVE_TBL):
    """(app, set) pairs already written for the date (dropped ones too: a published set is never rebuilt)."""
    return {(a, c.rsplit("_", 1)[0]) for a, c in conn.execute(
        f"SELECT app, cand FROM {table} WHERE game_date=%s AND left(cand,3)='X2_'", (d,)).fetchall()}


def ud_count(conn, d, table=LIVE_TBL):
    """Underdog slips that use the cap: X2_ rows only (older rows stay recorded and hidden while x2_live is on)."""
    return conn.execute(f"SELECT count(*) FROM {table} WHERE game_date=%s AND app='underdog' AND left(cand,3)='X2_' "
                        "AND status <> 'dropped'", (d,)).fetchone()[0]


def publish_live(conn, d, table=LIVE_TBL, clock=None):
    """a set already published for the date is never touched (two builds are never mixed).
    Rehearsal only (table = REHEARSE_TBL): the same code, with the switch taken as on and `clock` standing in for the current time, so a
    past date can be run. For the live table the switch is read and the real clock is used; a clock is refused."""
    if table not in (LIVE_TBL, REHEARSE_TBL):
        raise ValueError(f"publish_live: table {table!r} not allowed")
    if clock is not None and table != REHEARSE_TBL:
        raise ValueError("publish_live: a clock is accepted for the rehearsal table only")
    on, cfg = live_switch(conn)
    if not on and table != REHEARSE_TBL:
        log("REFUSED: LIVE needs nba_config.classification_config x2_live {\"on\": true}. Nothing written.")
        return 0
    now = lambda: clock if clock is not None else datetime.now(timezone.utc)
    tip = conn.execute("SELECT min(game_datetime_utc) FROM nba_calendar.games WHERE game_date=%s", (d,)).fetchone()[0]
    if tip is None or now() >= tip:
        log("REFUSED: first tip passed or unknown. Nothing written.")
        return 0
    sets, apps = wanted(cfg, os.environ.get("PUB_APPS"))
    done = published(conn, d, table)
    sets = [s for s in sets if (SET_APP[s], SETS[s][1]) not in done]
    maxage = float(os.environ.get("PUB_FLIFF_MAXAGE_H") or 4)
    not_ready = {a: why for a in {SET_APP[s] for s in sets} if (why := pool_ready(conn, d, a, now(), maxage))}
    for a, why in sorted(not_ready.items()):
        log("not published:", a, why)
    sets = [s for s in sets if SET_APP[s] not in not_ready]
    if not sets:
        log("nothing to publish")
        return 0
    F = fw()
    built, why, pools = build_daily(d, F.Days(), sets=sets)
    built.update({k: v for k, v in stored_port(conn, d).items() if k in sets})   # research = production: stored tracker slips win
    ensure_bank(conn, table)
    n = 0
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"x2_publish|{d}",))
        if now() >= tip:
            log("REFUSED: first tip passed while building. Nothing written.")
            return 0
        mp = Mapper(conn, d, cfg, table)
        bt = conn.execute("SELECT max(computed_at) FROM nba_research.x2_daily_runs WHERE game_date=%s AND stage IN ('live','live_fliff')",
                          (d,)).fetchone()[0]
        done = published(conn, d, table)
        new = [r for r in mp.rows(built, pools) if (r["app"], SETS[r["set_name"]][1]) not in done]
        for r in cap_underdog(new, ud_count(conn, d, table)):
            n += conn.execute(f"INSERT INTO {table}(game_date,app,cand,structure,legs,payout_note,board_built_at,stake,bank) "
                              "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                              (d, r["app"], r["cand"], r["structure"], json.dumps(r["legs"]), r["payout_note"], bt, r["stake"],
                               json.dumps(r["bank"]))).rowcount
    log("LIVE inserted", n, "unit $", mp.unit, "missing sets", why)
    return n


def main():
    mode = os.environ.get("PUB_MODE", "DRY")
    today = (datetime.now(timezone.utc) - timedelta(hours=8)).date().isoformat()
    dates = (os.environ.get("DATES") or today).split(",")
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '600s'")
    if mode == "LIVE":
        publish_live(conn, dates[0])
        return
    for s in DDL:
        conn.execute(s)
    F = fw(); days = F.Days()
    for d in dates:
        t = time.time()
        cfg = live_switch(conn)[1]
        built, why, pools = build_daily(d, days, sets=wanted(cfg, os.environ.get("PUB_APPS"))[0])
        mp = Mapper(conn, d, cfg)
        write_dry(conn, d, profiles(cap_underdog(mp.rows(built, pools))), "daily", None, settle_rows(conn, d))
        log(d, "DRY", {k: len(v) for k, v in built.items()}, "missing", why, f"seconds {time.time() - t:.0f}")


if __name__ == "__main__":
    main()
