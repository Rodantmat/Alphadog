#!/usr/bin/env python3
"""
X2 LEGS DAILY: extends nba_research.x2_legs every day with THE SAME CODE that built the history (research_x2_legs_build.process, imported,
not copied or modified). See nba/research/X2_LEGS_DAILY.md.

Writes: INSERT of new (game_date, app) rows into nba_research.x2_legs; UPDATE of stat_actual / won / void / void_reason on rows inserted by
the pre-tip stage (void IS NULL; the builder always sets void, so only pre-tip rows can match); nba_research.x2_legs_runs (run log) and
nba_research.x2_legs_cert_daily. Nothing is ever deleted.

Env: XD_MODE = pretip | grade | backfill | cert | determinism ; XD_DATES = d1,d2 (optional; required for backfill / cert / determinism)
"""
import json
import os
import sys
import time
import traceback
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import psycopg

import research_x2_legs_build as B

G = B.G
PT = ZoneInfo("America/Los_Angeles")
KEY = ["game_date", "app", "name_key", "prop", "line", "side"]
OUTCOME = ["stat_actual", "won", "void", "void_reason"]
BOVADA_END = date(2026, 11, 4)
BOV_RE = r"^player_(points|rebounds|assists)"
APPLY_BOVADA = [True]
BOV_EXCLUDED = defaultdict(int)


def log(m):
    B.log(m)


# ---------------------------------------------------------------- Bovada mislinked-market exclusion (X2_PMKT_AUDIT.md section 6)
def parlay_mismatch(conn, d):
    """ParlayAPI Bovada items of this date whose market text does not match the stat of their market_key (0 = defect absent)"""
    return conn.execute("""
        SELECT count(*) FROM nba_market.parlay_props_captures c,
               jsonb_array_elements(CASE WHEN jsonb_typeof(c.payload)='array' THEN c.payload ELSE '[]'::jsonb END) it
        WHERE c.capture_date = %s AND c.label = 'window' AND it->>'bookmaker' = 'bovada'
          AND it->>'market_key' ~ '^player_(points|rebounds|assists)(_alternate)?$'
          AND lower(it->>'market') !~ (CASE split_part(it->>'market_key','_',2)
                WHEN 'points' THEN '^(total points($| - )|points milestones)'
                WHEN 'rebounds' THEN '^(total rebounds($| - )|rebounds milestones)'
                ELSE '^(total assists($| - )|assists milestones)' END)""", (d,)).fetchone()[0]


_pull = B.pull_board


def pull_board(conn, a, b, books):
    df = _pull(conn, a, b, books)
    if not APPLY_BOVADA[0] or "bovada" not in books or not len(df):
        return df
    bov = df.book == "bovada"
    # history (10-20..11-04): the stored table holds NO Bovada rebounds / assists from either source (points kept)
    hist = bov & (df.game_date >= date(2026, 10, 20)) & (df.game_date <= BOVADA_END) \
        & df.market_key.str.match(r"^player_(rebounds|assists)(_alternate)?$")
    # any later date: only if ParlayAPI Bovada rows are back AND that day's payload shows the mislinked text
    cand = bov & (df.game_date > BOVADA_END) & (df.event_id.astype(str).str.len() == 16) & df.market_key.str.match(BOV_RE)
    bad_dates = {d for d in set(df.game_date[cand]) if parlay_mismatch(conn, d) > 0}
    drop = hist | (cand & df.game_date.isin(bad_dates))
    if not drop.any():
        return df
    for d, n in df[drop].groupby("game_date").size().items():
        BOV_EXCLUDED[d] = int(n)
    return df[~drop].reset_index(drop=True)


B.pull_board = pull_board


# ---------------------------------------------------------------- helpers
def connect():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '600s'")
    return conn


def ensure_tables(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS nba_research.x2_legs_runs (
        run_id bigserial PRIMARY KEY, game_date date, stage text NOT NULL, status text NOT NULL, started_at timestamptz NOT NULL,
        finished_at timestamptz NOT NULL DEFAULT now(), duration_s real, n_rows int, rows_by_app jsonb, backfilled boolean,
        detail jsonb, error text, gh_run_id text)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS nba_research.x2_legs_cert_daily (
        game_date date PRIMARY KEY, certified_at timestamptz NOT NULL DEFAULT now(), passed boolean NOT NULL, n_rows int, dup_keys int,
        captured_after_tip int, ungraded_pending int, backfilled boolean, games int, flags jsonb, rows_by_app jsonb, median14_by_app jsonb,
        p_mkt_share_by_app jsonb, mult_src_share_by_app jsonb, live_agreement jsonb)""")


def runlog(conn, d, stage, status, t0, n=0, apps=None, backfilled=None, detail=None, error=None):
    conn.execute("""INSERT INTO nba_research.x2_legs_runs (game_date, stage, status, started_at, duration_s, n_rows, rows_by_app,
                    backfilled, detail, error, gh_run_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                 (d, stage, status, t0, (datetime.now(timezone.utc) - t0).total_seconds(), n, json.dumps(apps or {}), backfilled,
                  json.dumps(detail or {}, default=str), error, os.environ.get("GITHUB_RUN_ID")))
    log(f"RUN {d} {stage} {status} rows={n} {apps or ''} {json.dumps(detail or {}, default=str)[:900]} {error or ''}")


def teams_map(conn):
    tm = B.q(conn, "SELECT full_name, abbreviation FROM nba_ref.teams")
    t = dict(zip(tm.full_name, tm.abbreviation))
    t.update({"Los Angeles Clippers": "LAC", "LA Clippers": "LAC"})
    return t


class Ctx:
    def __init__(self, conn):
        self.conn = conn
        self.teams = teams_map(conn)
        self.L = B.Logs(conn)
        self.teams_played = defaultdict(set)
        for (t, d) in self.L.team_day:
            self.teams_played[d].add(t)

    def build(self, d):
        stats = defaultdict(int)
        df = B.process(self.conn, self.L, self.teams, d, d, stats)
        return df, dict(stats)


def games_of(conn, d):
    return conn.execute("""SELECT game_id, home_team_tricode, away_team_tricode, game_datetime_utc, coalesce(game_status_text,'')
                           FROM nba_calendar.slate_games WHERE game_date = %s""", (d,)).fetchall()


def boxes_complete(conn, d):
    missing = []
    for gid, h, a, _t, st in games_of(conn, d):
        if "ppd" in st.lower() or "postpon" in st.lower():
            continue
        r = conn.execute("""SELECT 1 FROM nba_stats.player_game_log WHERE game_date=%s AND game_id=%s UNION ALL
                            SELECT 1 FROM nba_stats.player_game_log_postseason WHERE game_date=%s AND game_id=%s LIMIT 1""",
                         (d, gid, d, gid)).fetchone()
        if not r:
            missing.append(f"{a}@{h}")
    return missing


def stored_apps(conn, d):
    return dict(conn.execute("SELECT app, count(*) FROM nba_research.x2_legs WHERE game_date=%s GROUP BY 1", (d,)).fetchall())


def records(df):
    return [[B.clean(v, c) for v, c in zip(row, B.COLS)] for row in df[B.COLS].itertuples(index=False, name=None)]


def insert_new_apps(conn, d, df):
    """insert the apps of df that have no row yet for this date (idempotent); returns {app: rows}"""
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('x2_legs_daily'))")
        have = stored_apps(conn, d)
        new = df[~df.app.isin(list(have))]
        if len(new):
            with conn.cursor() as cur:
                with cur.copy("COPY nba_research.x2_legs (" + ", ".join(B.COLS) + ") FROM STDIN") as cp:
                    for row in records(new):
                        cp.write_row(row)
    return {k: int(v) for k, v in new.groupby("app").size().items()}


# ---------------------------------------------------------------- grading of one stored leg: copy of the outcome block in B.process
INV_PROP = {v: k for k, v in B.PROP.items()}


def base_of(prop):
    m, direct = _mapped_base(prop), "player_" + prop
    return direct if G.BASE.get(m) is None and G.BASE.get(direct) is not None else m


def _mapped_base(prop):
    for suf in B.PERIOD:
        if prop.endswith(suf):
            core = prop[:-len(suf)]
            return "player_" + INV_PROP.get(core, core) + suf
    return "player_" + INV_PROP.get(prop, prop)


def grade_one(ctx, gd, season, pid, base, line, s, team):
    L, teams_played = ctx.L, ctx.teams_played
    act, reason, won = None, None, None
    yn = base in G.YES_NO or base in G.YES_NO_TD
    eff = 0.5 if yn else float(line)
    if pid is None:
        reason = "unmatched_player"
    elif gd not in L.dates:
        reason = "no_boxscore"
    else:
        r = L.rec.get((pid, gd))
        if r is None:
            lt_team = team or L.last_team(pid, gd)
            reason = "dnp" if (lt_team is None or lt_team in teams_played.get(gd, ())) else "game_not_found"
        elif not r["played"]:
            reason = "dnp"
        else:
            fn = L.stat_fn(base)
            if fn is None:
                reason = "no_stat"
            else:
                try:
                    act = float(fn(r))
                except (KeyError, TypeError):
                    reason = "no_stat"
    if act is not None:
        if abs(act - eff) < 1e-6:
            reason = "push"
        else:
            won = int((act > eff) == (s == "O"))
    return act, won, reason in ("dnp", "push", "game_not_found"), reason


def keyset(app, name_key, prop, line, side):
    return (app, name_key, prop, round(float(line), 2), side)


# ---------------------------------------------------------------- stages
def pretip(ctx, d):
    conn, t0 = ctx.conn, datetime.now(timezone.utc)
    games = games_of(conn, d)
    first_tip = min(g[3] for g in games)
    have = stored_apps(conn, d)
    nb, nbook, newest = conn.execute("""SELECT count(*) FILTER (WHERE bookmaker = ANY(%s)), count(*) FILTER (WHERE bookmaker = ANY(%s)),
        max(fetched_at) FROM nba_market.board_snapshots WHERE game_date=%s AND snapshot_label='window'""", (B.DFS, B.BOOKS, d)).fetchone()
    if not nb:
        runlog(conn, d, "pretip", "not_ready", t0, detail={"why": "no window board yet", "first_tip": first_tip})
        return
    age = (datetime.now(timezone.utc) - newest).total_seconds() / 60
    if age < 5:
        time.sleep((5 - age) * 60)
    if not nbook and datetime.now(timezone.utc) < first_tip - timedelta(minutes=60):
        runlog(conn, d, "pretip", "not_ready", t0, detail={"why": "no sportsbook window rows yet", "first_tip": first_tip})
        return
    df, stats = ctx.build(d)
    if not len(df):
        runlog(conn, d, "pretip", "not_ready", t0, detail={"why": "builder returned 0 legs", "stats": stats})
        return
    df = df.copy()
    for c in OUTCOME:
        df[c] = None
    gid = {}
    for g, h, a, _t, _s in games:
        gid[h], gid[a] = g, g
    df["game_id"] = [v if isinstance(v, str) else gid.get(t) for v, t in zip(df.game_id, df.team)]
    prior = d - timedelta(days=1)
    stale = boxes_complete(conn, prior)
    ins = insert_new_apps(conn, d, df)
    now = datetime.now(timezone.utc)
    new = df[df.app.isin(list(ins))]
    after = int((pd.to_datetime(new.commence_time, utc=True) <= now).sum()) if len(new) else 0
    runlog(conn, d, "pretip", "ok" if ins else "nothing_new", t0, n=sum(ins.values()), apps=ins, backfilled=False,
           detail={"first_tip_utc": first_tip, "stamped_utc": now, "before_first_tip": now < first_tip, "legs_inserted_after_own_tip": after,
                   "apps_already_stored": sorted(have), "latest_window_capture": newest, "bovada_rows_excluded": BOV_EXCLUDED.get(d, 0),
                   "prior_day_games_without_boxscore": stale, "capture_stats": stats})


def grade(ctx, d):
    """grade pre-tip rows of d and add any app missing from d (or the whole day) as backfilled"""
    conn, t0 = ctx.conn, datetime.now(timezone.utc)
    if not games_of(conn, d):
        return False
    missing = boxes_complete(conn, d)
    age = (datetime.now(PT).date() - d).days
    if age < 1 or (missing and age < 3):
        runlog(conn, d, "grade", "waiting_boxscores", t0, detail={"missing": missing})
        return False
    have = stored_apps(conn, d)
    qdata = any(r.get("QDATA") for (_p, dd), r in ctx.L.rec.items() if dd == d)
    pend = B.q(conn, """SELECT app, name_key, prop, line::float8 line, side, season, player_id, team, mult, p_mkt, opp
                        FROM nba_research.x2_legs WHERE game_date=%s AND void IS NULL""", (d,))
    if len(pend) and not qdata and age < 3:
        runlog(conn, d, "grade", "waiting_quarters", t0)
        return False
    df, stats = ctx.build(d)
    if len(df):
        ins = insert_new_apps(conn, d, df)
        if ins:
            runlog(conn, d, "backfill", "ok", t0, n=sum(ins.values()), apps=ins, backfilled=True,
                   detail={"why": "inserted after the games, same builder", "quarter_data": qdata, "games_without_boxscore": missing,
                           "bovada_rows_excluded": BOV_EXCLUDED.get(d, 0), "capture_stats": stats})
    elif not have:
        runlog(conn, d, "backfill", "no_board", t0, detail={"capture_stats": stats})
        return False
    if len(pend):
        t1 = datetime.now(timezone.utc)
        rb = {keyset(r.app, r.name_key, r.prop, r.line, r.side): r for r in df.itertuples(index=False)} if len(df) else {}
        rows, how, drift = [], defaultdict(int), defaultdict(int)
        for r in pend.itertuples(index=False):
            x = rb.get(keyset(r.app, r.name_key, r.prop, r.line, r.side))
            if x is not None:
                vals = [B.clean(x.stat_actual, "stat_actual"), B.clean(x.won, "won"), B.clean(x.void, "void"), B.clean(x.void_reason, "void_reason")]
                how["from_rebuild"] += 1
                for c in ("mult", "p_mkt"):
                    a_, b_ = getattr(r, c), B.clean(getattr(x, c), c)
                    na = a_ is None or a_ != a_
                    if na != (b_ is None) or (not na and b_ is not None and abs(float(a_) - float(b_)) > 1e-4):
                        drift[c] += 1
                if B.clean(r.opp, "opp") != B.clean(x.opp, "opp"):
                    drift["opp"] += 1
            elif r.player_id is None or r.player_id != r.player_id:
                vals = [None, None, False, "unmatched_player"]
                how["no_player_id"] += 1
            else:
                vals = list(grade_one(ctx, d, r.season, int(r.player_id), base_of(r.prop), r.line, r.side,
                                      r.team if isinstance(r.team, str) else None))
                how["from_stored_row"] += 1
            rows.append([r.app, r.name_key, r.prop, float(r.line), r.side] + vals)
        with conn.transaction():
            conn.execute("CREATE TEMP TABLE g (app text, name_key text, prop text, line real, side text, stat_actual real, won smallint, "
                         "void boolean, void_reason text) ON COMMIT DROP")
            with conn.cursor() as cur:
                with cur.copy("COPY g FROM STDIN") as cp:
                    for row in rows:
                        cp.write_row(row)
                cur.execute("""UPDATE nba_research.x2_legs t SET stat_actual=g.stat_actual, won=g.won, void=g.void, void_reason=g.void_reason
                               FROM g WHERE t.game_date=%s AND t.app=g.app AND t.name_key=g.name_key AND t.prop=g.prop AND t.line=g.line
                               AND t.side=g.side AND t.void IS NULL""", (d,))
                n = cur.rowcount
        stored = {keyset(r.app, r.name_key, r.prop, r.line, r.side) for r in pend.itertuples(index=False)}
        apps = {k: int(v) for k, v in pend.groupby("app").size().items()}
        runlog(conn, d, "grade", "ok", t1, n=n, apps=apps,
               detail={**how, "rebuild_keys_not_stored": sum(1 for k in rb if k not in stored and k[0] in apps),
                       "stored_keys_not_in_rebuild": sum(1 for k in stored if k not in rb), "feature_drift_pretip_vs_rebuild": dict(drift),
                       "quarter_data": qdata, "games_without_boxscore": missing})
    return True


def certify(conn, d):
    t0 = datetime.now(timezone.utc)
    games = games_of(conn, d)
    n, dup, after, pend = conn.execute("""SELECT count(*), count(*) - count(DISTINCT (app, name_key, prop, line, side)),
        count(*) FILTER (WHERE mins_to_tip <= 0), count(*) FILTER (WHERE void IS NULL) FROM nba_research.x2_legs WHERE game_date=%s""",
                                       (d,)).fetchone()
    apps = stored_apps(conn, d)
    prev = B.q(conn, """SELECT game_date, app, count(*) n FROM nba_research.x2_legs WHERE game_date < %s AND game_date >= %s
                        AND game_date >= '2026-10-20' GROUP BY 1,2""", (d, d - timedelta(days=40)))
    days = sorted(set(prev.game_date))[-14:]
    med, flags = {}, []
    if days:
        p = prev[prev.game_date.isin(days)].pivot_table(index="game_date", columns="app", values="n", aggfunc="sum").reindex(days)
        for app in p.columns:
            m = float(p[app].fillna(0).median())
            med[app] = m
            if m > 0 and abs(apps.get(app, 0) / m - 1) > 0.4:
                flags.append(f"rows {app} {apps.get(app, 0)} vs 14-day median {m:.0f}")
    pm = {a: round(float(s), 3) for a, s in conn.execute(
        "SELECT app, avg((p_mkt IS NOT NULL)::int) FROM nba_research.x2_legs WHERE game_date=%s GROUP BY 1", (d,)).fetchall()}
    ms = defaultdict(dict)
    for a, s, c in conn.execute("SELECT app, mult_src, count(*) FROM nba_research.x2_legs WHERE game_date=%s GROUP BY 1,2", (d,)).fetchall():
        ms[a][s] = round(c / apps[a], 4)
    live = {}
    for r in conn.execute("""
        WITH lv AS (SELECT DISTINCT ON (app, pid, prop, line, s) * FROM (SELECT app, nullif(regexp_replace(player_id, '[^0-9]', '', 'g'), '')::int pid,
                    prop, line::real line, left(side,1) s, won, stat_value FROM nba_research.legs_graded_live WHERE game_date=%s) z
                    ORDER BY app, pid, prop, line, s)
        SELECT x.app, count(*), count(*) FILTER (WHERE x.won IS NOT NULL AND lv.won IS NOT NULL),
               count(*) FILTER (WHERE x.won IS NOT NULL AND lv.won IS NOT NULL AND x.won <> lv.won::int),
               count(*) FILTER (WHERE abs(x.stat_actual - lv.stat_value::real) > 1e-4)
        FROM nba_research.x2_legs x JOIN lv ON lv.app=x.app AND lv.pid=x.player_id AND lv.prop=x.prop AND lv.line=x.line AND lv.s=x.side
        WHERE x.game_date=%s GROUP BY 1""", (d, d)).fetchall():
        live[r[0]] = {"matched": r[1], "both_graded": r[2], "won_differs": r[3], "stat_differs": r[4]}
    bf = conn.execute("SELECT bool_or(backfilled) FROM nba_research.x2_legs_runs WHERE game_date=%s AND stage IN ('pretip','backfill') "
                      "AND status='ok'", (d,)).fetchone()[0]
    if dup:
        flags.append(f"HARD duplicates {dup}")
    if after:
        flags.append(f"HARD captured after tip {after}")
    if not n:
        flags.append("HARD no rows")
    if any(v["won_differs"] or v["stat_differs"] for v in live.values()):
        flags.append("grading differs from legs_graded_live")
    if pend:
        flags.append(f"ungraded pending {pend}")
    passed = bool(n) and not dup and not after
    conn.execute("""INSERT INTO nba_research.x2_legs_cert_daily (game_date, passed, n_rows, dup_keys, captured_after_tip, ungraded_pending,
        backfilled, games, flags, rows_by_app, median14_by_app, p_mkt_share_by_app, mult_src_share_by_app, live_agreement)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (game_date) DO UPDATE SET certified_at=now(), passed=excluded.passed,
        n_rows=excluded.n_rows, dup_keys=excluded.dup_keys, captured_after_tip=excluded.captured_after_tip,
        ungraded_pending=excluded.ungraded_pending, backfilled=excluded.backfilled, games=excluded.games, flags=excluded.flags,
        rows_by_app=excluded.rows_by_app, median14_by_app=excluded.median14_by_app, p_mkt_share_by_app=excluded.p_mkt_share_by_app,
        mult_src_share_by_app=excluded.mult_src_share_by_app, live_agreement=excluded.live_agreement""",
                 (d, passed, n, dup, after, pend, bf, len(games), json.dumps(flags), json.dumps(apps), json.dumps(med), json.dumps(pm),
                  json.dumps(ms), json.dumps(live)))
    runlog(conn, d, "cert", "ok" if passed else "failed", t0, n=n, apps=apps,
           detail={"flags": flags, "p_mkt": pm, "mult_src": ms, "live": live, "median14": med, "games": len(games)})


def determinism(ctx, dates):
    conn = ctx.conn
    conn.execute("CREATE TEMP TABLE det (LIKE nba_research.x2_legs)")
    for d in dates:
        for variant in ([True, False] if date(2026, 10, 1) <= d <= BOVADA_END else [True]):
            t0 = datetime.now(timezone.utc)
            APPLY_BOVADA[0] = variant
            df, _ = ctx.build(d)
            conn.execute("TRUNCATE det")
            with conn.cursor() as cur:
                with cur.copy("COPY det (" + ", ".join(B.COLS) + ") FROM STDIN") as cp:
                    for row in records(df):
                        cp.write_row(row)
            sel = "SELECT " + ", ".join(B.COLS) + " FROM "
            new = B.q(conn, sel + "det")
            old = B.q(conn, sel + "nba_research.x2_legs WHERE game_date=%s", (d,))
            for x in (new, old):
                x["line"] = x.line.astype(float).round(2)
            m = old.merge(new, on=KEY, how="outer", suffixes=("_o", "_n"), indicator=True)
            both = m[m._merge == "both"]
            cols, ex = {}, {}
            for c in B.COLS:
                if c in KEY:
                    continue
                a, b = both[c + "_o"], both[c + "_n"]
                diff = ~((a.isna() & b.isna()) | (a.notna() & b.notna() & (a == b)))
                k = int(diff.sum())
                if k:
                    bad = both[diff]
                    cols[c] = {"differs": k, "match_pct": round(100 * (1 - k / len(both)), 4),
                               "by_app": {a_: int(v) for a_, v in bad.groupby("app").size().items()}}
                    ex[c] = [[r["app"], r["name_key"], r["prop"], r["line"], r["side"], str(r[c + "_o"]), str(r[c + "_n"])]
                             for _, r in bad.head(3).iterrows()]
            # self-test of the stored-row grader used by the grade stage
            gbad, gn, gex = 0, 0, []
            for r in old.itertuples(index=False):
                if pd.isna(r.player_id) or base_of(r.prop) in G.COMBO:
                    continue
                act, won, void, reason = grade_one(ctx, d, r.season, int(r.player_id), base_of(r.prop), r.line, r.side,
                                                   r.team if isinstance(r.team, str) else None)
                gn += 1
                sa = None if pd.isna(r.stat_actual) else float(r.stat_actual)
                sw = None if pd.isna(r.won) else int(r.won)
                same = (sa is None) == (act is None) and (sa is None or abs(sa - act) < 1e-4)      # stored as float32
                if not (same and sw == won and bool(r.void) == void and B.clean(r.void_reason, "void_reason") == reason):
                    gbad += 1
                    if len(gex) < 5:
                        gex.append([r.app, r.name_key, r.prop, float(r.line), r.side, r.team, [sa, sw, bool(r.void),
                                    B.clean(r.void_reason, "void_reason")], [act, won, void, reason]])
            res = {"bovada_exclusion": variant, "stored": len(old), "rebuilt": len(new), "matched_keys": len(both),
                   "only_stored": int((m._merge == "left_only").sum()), "only_rebuilt": int((m._merge == "right_only").sum()),
                   "columns_compared": len(B.COLS) - len(KEY), "columns_100pct": len(B.COLS) - len(KEY) - len(cols),
                   "columns_differing": cols, "examples": ex, "stored_row_grader": {"checked": gn, "differs": int(gbad), "examples": gex}}
            runlog(conn, d, "determinism", "ok", t0, n=len(new), detail=res)
            print("DET " + json.dumps({"date": str(d), **res}, default=str), flush=True)
    APPLY_BOVADA[0] = True


def main():
    mode = os.environ.get("XD_MODE") or "grade"
    dates = [date.fromisoformat(x) for x in (os.environ.get("XD_DATES") or "").replace(" ", "").split(",") if x]
    conn = connect()
    ensure_tables(conn)
    today = datetime.now(PT).date()
    t0 = datetime.now(timezone.utc)
    failed = []
    if mode == "pretip":
        d0 = dates[0] if dates else today
        if not games_of(conn, d0):
            log(f"{d0}: no games - nothing to do")
            return
        if not dates and len(stored_apps(conn, d0)) >= 6:
            log(f"{d0}: all six apps already stored - nothing to do")
            return
        todo = [d0]
    elif mode == "grade":
        if dates:
            todo = dates
        else:
            cal = [r[0] for r in conn.execute("SELECT DISTINCT game_date FROM nba_calendar.slate_games WHERE game_date >= %s AND game_date < %s "
                                              "AND game_date >= '2026-10-20'", (today - timedelta(days=14), today)).fetchall()]
            gap = {d for d in cal if not conn.execute("SELECT 1 FROM nba_research.x2_legs WHERE app IN ('prizepicks','underdog','sleeper') "
                                                      "AND game_date=%s LIMIT 1", (d,)).fetchone()}
            pend = {r[0] for r in conn.execute("SELECT DISTINCT game_date FROM nba_research.x2_legs_runs WHERE stage='pretip' AND status='ok' "
                                               "AND game_date < %s AND game_date >= %s", (today, today - timedelta(days=14))).fetchall()
                    if conn.execute("SELECT 1 FROM nba_research.x2_legs WHERE game_date=%s AND void IS NULL LIMIT 1", (r[0],)).fetchone()}
            nocert = {d for d in cal if not conn.execute("SELECT 1 FROM nba_research.x2_legs_cert_daily WHERE game_date=%s "
                                                         "AND ungraded_pending=0", (d,)).fetchone()}
            todo = sorted(gap | pend | nocert)
    else:
        todo = dates
        if not todo:
            sys.exit("XD_DATES required")
    log(f"mode={mode} dates={[str(d) for d in todo]}")
    if not todo:
        runlog(conn, None, mode, "nothing_to_do", t0)
        return
    ctx = Ctx(conn) if mode != "cert" else None
    if mode == "determinism":
        determinism(ctx, todo)
        return
    for d in todo:
        t1 = datetime.now(timezone.utc)
        try:
            if mode == "pretip":
                pretip(ctx, d)
            elif mode in ("grade", "backfill"):
                if grade(ctx, d):
                    certify(conn, d)
            else:
                certify(conn, d)
        except Exception as e:  # noqa: BLE001 - one date must not stop the others
            traceback.print_exc()
            failed.append(d)
            runlog(conn, d, mode, "error", t1, error=f"{type(e).__name__}: {e}"[:2000])
    size = conn.execute("SELECT pg_size_pretty(pg_total_relation_size('nba_research.x2_legs')), "
                        "pg_size_pretty(pg_total_relation_size('nba_research.x2_legs_runs')), "
                        "pg_size_pretty(pg_total_relation_size('nba_research.x2_legs_cert_daily')), "
                        "pg_size_pretty(pg_database_size(current_database()))").fetchone()
    log(f"sizes x2_legs={size[0]} runs={size[1]} cert={size[2]} db={size[3]}")
    if failed:
        sys.exit(f"failed dates: {failed}")
    log("DONE")


if __name__ == "__main__":
    main()
