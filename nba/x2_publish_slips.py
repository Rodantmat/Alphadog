#!/usr/bin/env python3
"""X2 PUBLISHER: the final research slip sets in the row shape of nba_score.final_slips. NBA only.
Selection code is IMPORTED UNCHANGED: research_x2_forward.pool_set / build_day (R79-R82, and the F2 / UV pools),
research_x2_slate8.build_app / sets() (UV Flex-4, Fliff top-10 2-pick). Nothing here re-ranks anything.
PUB_MODE=DRY (default): writes only nba_research.x2_pub_dry / x2_pub_dry_legs.
PUB_MODE=LIVE: inserts into nba_score.final_slips ONLY if nba_config.classification_config has config_key 'x2_live' with
config_json {"on": true}. The row does not exist: LIVE refuses. Not in any scheduled workflow.
Env: PUB_MODE, DATES=d1,d2 (DRY; default today PT)."""
import hashlib, json, os, sys, time
from datetime import datetime, timedelta, timezone

os.environ["WRITE"] = "0"                        # the tracker code never writes when imported here
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import psycopg

T0 = time.time()
K_STD = 25 / 14                                  # production stores a standard PrizePicks / Underdog leg as 1.7857142857; x2 stores 1.0
STAKE = {"prizepicks": 1.0, "underdog": 1.0, "fliff": 1.0, "sleeper": 1.0}   # replay weight only (1 unit per slip); NOT the stake written
SHORT = {"prizepicks": "pp", "underdog": "ud", "fliff": "fliff", "sleeper": "sleeper"}   # app keys of nba/unit_per_app.py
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


def units(conn, d):
    """the owner's unit in dollars per app for slate d: production's own function (stake_unit linear ladder, read only)."""
    import datetime as dt
    import unit_per_app as U
    day = dt.date.fromisoformat(d)
    out = {}
    for app, short in SHORT.items():
        u = U.unit_for(conn, short, day)
        if u is None:
            raise RuntimeError("stake_unit.per_app is off: no unit to write")
        out[app] = float(u)
    return out


def jessi_unit(conn, d):
    """same arithmetic as ladderAll() in nba/alphadog-v2-nba-jessi.js, over the days before d (read only)."""
    cum = conn.execute("SELECT coalesce(sum(profit),0)::float FROM nba_jessi.slips WHERE status='graded' AND game_date >= "
                       "(SELECT season_start FROM nba_jessi.season LIMIT 1) AND game_date < %s", (d,)).fetchone()[0]
    return 1 + int(max(0.0, cum) // 25), round(cum, 2)


def profiles(rows, junit):
    """Jessi and Jon get the owner's own slips (same legs, no variant leg), limited by their apps and page rules."""
    order = sorted(rows, key=lambda r: (r["app"], BEST.index(r["set_name"]), int(r["cand"].rsplit("_", 1)[1])))
    k = {}
    for r in order:
        a = r["app"]; k[a] = k.get(a, 0) + 1
        pr = {"owner": {"stake": r["stake"], "src": "unit_per_app.unit_for (stake_unit linear)"}}
        if a in JESSI_APPS and k[a] <= TOP_N:
            pr["jessi"] = {"rank": k[a], "stake": junit[0], "src": f"jessi ladderAll, {junit[1]} units accumulated"}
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
def build_daily(d, days, live=True):
    """-> ({set: [slip, ...]}, {set: why missing}, pools). slip = dict(app, structure, legs)."""
    F = fw()
    import research_x2_slate7 as S7
    import research_x2_slate8 as S8
    games = F.conn.execute("SELECT count(*) FROM nba_calendar.slate_games WHERE game_date=%s AND coalesce(game_status_text,'') !~* 'ppd|postpon'",
                           (d,)).fetchone()[0]
    pools, miss = {}, {}
    for name in ("UV", "F2", "F3", "S1", "P5a"):
        try:
            pools[name] = F.pool_set(name, d, days, live)
        except Exception as e:
            miss[name] = f"{type(e).__name__}: {e}"[:200]
        log(d, "pool", name, len(pools.get(name, [])), miss.get(name, ""))
    if "P5a" in pools:
        pools["P5b"] = pools["P5a"]
    out, why = {}, {}
    for key, (rid, fset) in PORT_SET.items():
        need = [fset] + (["F2"] if fset == "F3" else [])
        bad = [n for n in need if n not in pools]
        if bad:
            why[key] = miss.get(bad[0].replace("P5b", "P5a"), "pool missing")
            continue
        out[key] = F.build_day([fset], pools, games, np.random.default_rng(seed_of(rid, d)))
    meta = {(l["app"], l["name_key"], l["prop"], l["line"], l["side"]): l for v in pools.values() for l in v}
    D = S8.sets()
    for key, sname, src, pname in (("UVF4", "UVF4r", "UV", "UV"), ("F2", "F2", "F2", "FL_pub")):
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
    def __init__(self, conn, d):
        import final_slips_build as B
        self.B, self.d, self.conn = B, d, conn
        self.units = units(conn, d)
        self.names = B.names_map(conn)
        self.ev = B.event_index(conn, d)
        self.teams = B.team_map(conn, d)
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
        lt, _ = self.info.get(key, (l.get("line_type") or "regular", None))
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
        o["x2"] = dict(name_key=l["name_key"], prop=l["prop"], line=float(l["line"]), side=l["side"], mult=m, team=l["team"], game=l["game"])
        return o

    def rows(self, slips_by_set):
        out = []
        for key, slips in slips_by_set.items():
            rid, prefix, ref = SETS[key]
            for i, s in enumerate(slips, 1):
                app, n = s["app"], len(s["legs"])
                st = ("F" if s["structure"] == "flex" else "P" if s["structure"] == "power" else "S") + str(n)
                head = "PRIMARY" if app == "underdog" else "PLAY"
                note = f"{head}/X2{'-FALLBACK' if key == 'S1' else ''} books=X2 set={key}" + (f" rule={rid}" if rid else " slate8") + f" pay={ref}"
                out.append(dict(game_date=self.d, app=app, cand=f"{prefix}_{i}", structure=st, legs=[self.leg(app, l) for l in s["legs"]],
                                stake=self.units[app], payout_note=note, set_name=key, research_structure=s["structure"]))
        return profiles(cap_underdog(out), jessi_unit(self.conn, self.d))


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
        x = o["x2"]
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
                         (d, r["app"], r["cand"], r["structure"], json.dumps([{k: v for k, v in o.items() if k != "x2"} for o in r["legs"]]),
                          r["stake"], r["payout_note"], built_at, built_at, status, hits, voids, profit, status, r["set_name"], src))
            conn.execute("UPDATE nba_research.x2_pub_dry SET profiles=%s WHERE game_date=%s AND app=%s AND cand=%s",
                         (json.dumps(r["profiles"]), d, r["app"], r["cand"]))
            for n, o in enumerate(r["legs"], 1):
                x = o["x2"]
                conn.execute("INSERT INTO nba_research.x2_pub_dry_legs VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                             (d, r["cand"], n, r["app"], r["set_name"], o["pid"], o["player"], x["name_key"], x["prop"], o["prop"], x["line"],
                              x["side"], x["mult"], o["mult"], o["team"], o["event_id"],
                              settled.get((r["app"], x["name_key"], x["prop"], round(x["line"], 2), x["side"])), src))


def live_switch(conn):
    r = conn.execute("SELECT config_json FROM nba_config.classification_config WHERE config_key='x2_live'").fetchone()
    return bool(r and r[0] and r[0].get("on") is True), (r[0] if r and r[0] else {})


def publish_live(conn, d):
    """not used until x2_live is on. A set already published for the date is never touched (two builds are never mixed)."""
    on, cfg = live_switch(conn)
    if not on:
        raise SystemExit("REFUSED: LIVE needs nba_config.classification_config x2_live {\"on\": true}. Nothing written.")
    F = fw()
    mp = Mapper(conn, d)
    if mp.tip is None or datetime.now(timezone.utc) >= mp.tip:
        raise SystemExit("REFUSED: first tip passed or unknown. Nothing written.")
    have_live = conn.execute("SELECT 1 FROM nba_research.x2_daily_runs WHERE game_date=%s AND stage='live' AND status='ok' LIMIT 1", (d,)).fetchone()
    if not have_live:
        raise SystemExit("x2 scoring has no 'live ok' run for the date yet. Nothing written.")
    built, why, _ = build_daily(d, F.Days())
    built.update(stored_port(conn, d))                      # research = production: the tracker's stored slips win where they exist
    apps = cfg.get("apps") or list(SHORT)
    bt = conn.execute("SELECT max(computed_at) FROM nba_research.x2_daily_runs WHERE game_date=%s AND stage IN ('live','live_fliff')", (d,)).fetchone()[0]
    done = {(a, c.rsplit("_", 1)[0]) for a, c in conn.execute("SELECT app, cand FROM nba_score.final_slips WHERE game_date=%s AND cand LIKE 'X2%%'",
                                                             (d,)).fetchall()}                       # read once, before any insert
    have = conn.execute("SELECT count(*) FROM nba_score.final_slips WHERE game_date=%s AND app='underdog'", (d,)).fetchone()[0]
    new = [r for r in mp.rows(built) if (r["app"], SETS[r["set_name"]][1]) not in done]
    n = 0
    for r in cap_underdog(new, have):
        if r["app"] not in apps or any(o["pid"] is None or o["player"] is None or o["team"] is None for o in r["legs"]):
            log("skipped", r["cand"]); continue
        n += conn.execute("INSERT INTO nba_score.final_slips(game_date,app,cand,structure,legs,payout_note,board_built_at,stake) "
                          "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                          (d, r["app"], r["cand"], r["structure"], json.dumps([{k: v for k, v in o.items() if k != "x2"} for o in r["legs"]]),
                           r["payout_note"], bt, r["stake"])).rowcount
    log("LIVE inserted", n, "missing sets", why)


def main():
    mode = os.environ.get("PUB_MODE", "DRY")
    today = (datetime.now(timezone.utc) - timedelta(hours=8)).date().isoformat()
    dates = (os.environ.get("DATES") or today).split(",")
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '600s'")
    if mode == "LIVE":
        return publish_live(conn, dates[0])
    for s in DDL:
        conn.execute(s)
    F = fw(); days = F.Days()
    for d in dates:
        t = time.time()
        built, why, _ = build_daily(d, days)
        mp = Mapper(conn, d)
        write_dry(conn, d, mp.rows(built), "daily", None, settle_rows(conn, d))
        log(d, "DRY", {k: len(v) for k, v in built.items()}, "missing", why, f"seconds {time.time() - t:.0f}")


if __name__ == "__main__":
    main()
