#!/usr/bin/env python3
"""
X2 LEGS DAILY: extends nba_research.x2_legs every day with THE SAME CODE that built the history (research_x2_legs_build.process, imported,
not copied or modified). See nba/research/X2_LEGS_DAILY.md and X2_LEGS_REPAIR.md.

Writes: INSERT of new (game_date, app) rows into nba_research.x2_legs; UPDATE of stat_actual / won / void / void_reason on rows inserted by
the pre-tip stage (void IS NULL; the builder always sets void, so only pre-tip rows can match); UPDATE of the four playability columns
side_status / special / prediction_market / evidence_ts where side_status IS NULL (X2_PLAY_R1); nba_research.x2_legs_runs (run log) and
nba_research.x2_legs_cert_daily; in grade mode the official settlement of graded dates after 2026-12-23 in nba_research.x2_settle_legs
(those dates only; functions of research_x2_settle.py). Nothing in x2_legs is ever deleted.

Env: XD_MODE = pretip | grade | backfill | cert | determinism | playcols | settlecheck ; XD_DATES = d1,d2 (optional; required for backfill /
cert / determinism / settlecheck; playcols: two dates = the whole range between them)
"""
import bisect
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


def log(m):
    B.log(m)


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


# ---------------------------------------------------------------- playability columns (nba/research/X2_PLAY_R1.md)
# side_status 1 open (stated by the app), 2 unknown (field absent / not in the board file / not audited), 3 closed or not offered
# special     0 none, 1 goblin, 2 demon, 3 adjusted_odds, 4 flash/promo, 5 boost/discount/Betr tier
PLAY_COLS = ["side_status", "special", "prediction_market", "evidence_ts"]
RAW_APPS = ("prizepicks", "underdog", "betr", "sleeper")
_PLAY = {"mod": None, "since": None, "caps": {}}


def ensure_play_cols(conn):
    have = {r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' "
                                       "AND table_name='x2_legs'").fetchall()}
    if not set(PLAY_COLS) <= have:
        conn.execute("SET lock_timeout = '60s'")      # never queue behind a long reader for long: the next run tries again
        try:
            conn.execute("ALTER TABLE nba_research.x2_legs ADD COLUMN IF NOT EXISTS side_status smallint, ADD COLUMN IF NOT EXISTS special smallint, "
                         "ADD COLUMN IF NOT EXISTS prediction_market boolean, ADD COLUMN IF NOT EXISTS evidence_ts timestamptz")
        finally:
            conn.execute("SET lock_timeout = 0")


def play_module(since):
    """research_x2_play (imported, not edited): board-file history from git. since = oldest date whose captures are needed."""
    import research_x2_play as P
    if _PLAY["mod"] is None:
        git0 = P.git
        # read the history of the branch as fetched NOW (a board committed after the checkout is still found)
        P.git = lambda *a, inp=None: git0(*["FETCH_HEAD" if x == "HEAD" else x for x in a], inp=inp)
        _PLAY["mod"] = P
    old = _PLAY["since"]
    stale = since >= date.today() - timedelta(days=2) and time.time() - _PLAY.get("at", 0) > 240
    if old is None or since < old or stale:
        lo = since if old is None else min(since, old)      # never re-shallow to a later date
        P.git("fetch", "--filter=blob:none", f"--shallow-since={lo - timedelta(days=3)}", "origin", "main")
        _PLAY.update(since=lo, caps={}, at=time.time())
    return _PLAY["mod"]


def raw_flags(P, app, doc, gd):
    """{(key3, side): [(is_alt, is_promo, side_status, special, prediction)]} from one board file; same walk as P.extract"""
    out = defaultdict(list)

    def add(rows, f, start):
        d = P.et_date(start)
        if d and d != gd:
            return
        seen = {}
        for r in rows:
            k, s, alt, promo = P.keyed(r)
            seen.setdefault((k, alt, promo), set()).add(s)
        for (k, alt, promo), sides in seen.items():
            for s in ("O", "U"):
                out[(k, s)].append((alt, promo) + f(s, s in sides, alt, promo))

    if app == "prizepicks":
        inc = {i["id"]: i for i in doc.get("included", []) if i.get("type") == "new_player"}
        for p in doc.get("data", []):
            a = dict(p.get("attributes") or {})
            rel = ((p.get("relationships") or {}).get("new_player") or {}).get("data") or {}
            if a.get("line_score") is None or rel.get("id") not in inc or P.et_date(a.get("start_time")) not in (None, gd):
                continue
            live = bool(a.get("is_live") or a.get("in_game")) or str(a.get("status") or "pre_game") != "pre_game"
            rows = P.quiet(P.AB.rows_prizepicks, {"data": [dict(p, attributes=dict(a, is_live=False, in_game=False))],
                                                 "included": [inc[rel["id"]]]}, gd, "window")
            ot = str(a.get("odds_type") or "standard").lower()
            allowed = str(a.get("allowed_wager_types") or "").lower()
            flash = bool(a.get("is_promo")) or a.get("flash_sale_line_score") is not None
            adj = bool(a.get("adjusted_odds"))

            def f(s, open_, alt, promo, ot=ot, allowed=allowed, flash=flash, adj=adj, live=live):
                ss = 3 if (live or not open_) else (1 if allowed else 2)
                sp = 4 if promo else 1 if ot == "goblin" else 2 if ot == "demon" else 4 if flash else 3 if adj else 0
                return ss, sp, False
            add(rows, f, a.get("start_time"))
    elif app == "underdog":
        by_line = {r.get("id"): r for r in doc.get("raw_lines") or []}
        by_ou = {(r.get("over_under") or {}).get("id"): r for r in doc.get("raw_lines") or [] if (r.get("over_under") or {}).get("id")}
        games = doc.get("games") or {}
        for l in (doc.get("legs") or []) + (doc.get("ladder") or []):
            if l.get("line") is None or not l.get("player"):
                continue
            raw = by_line.get(l.get("line_id")) or by_ou.get(l.get("over_under_id")) or {}
            ou = raw.get("over_under") or {}
            g = games.get(str(l.get("game_id"))) or {}
            start = l.get("game_start") or l.get("event_start_utc") or g.get("scheduled_at")
            if P.et_date(start) not in (None, gd):
                continue
            mini = {"legs": [l], "games": games, "meta": doc.get("meta") or {}, "raw_lines": [raw] if raw else []}
            rows_all = P.quiet(P.AB.rows_underdog, dict(mini, legs=[dict(l, higher_status=None, lower_status=None)]), gd, "window")
            if not rows_all:
                continue
            okset = {P.keyed(r)[1] for r in P.quiet(P.AB.rows_underdog, mini, gd, "window")}
            main = l.get("is_main") is not False
            pred = bool(ou.get("prediction_market"))
            disc = raw.get("non_discounted_stat_value") is not None or bool(ou.get("boost")) or bool(ou.get("supercharge_type")) or \
                str(raw.get("line_type") or "balanced") != "balanced"
            live = bool(l.get("live") or raw.get("live_event"))
            stated = {"O": l.get("higher_status"), "U": l.get("lower_status")}

            def f(s, open_, alt, promo, main=main, pred=pred, disc=disc, live=live, okset=okset, stated=stated):
                ss = 3 if (live or s not in okset or (not main and pred)) else (2 if stated[s] is None else 1)
                return ss, 5 if disc else 0, pred
            add(rows_all, f, start)
    elif app == "betr":
        for l in doc.get("legs") or []:
            if l.get("line") is None or not l.get("player") or P.et_date(l.get("start_time")) not in (None, gd):
                continue
            tier = str(l.get("tier") or "REGULAR").upper()
            alt_ = bool(l.get("alt"))
            status = l.get("status")
            ov, un = bool(l.get("over")), bool(l.get("under"))
            nopt = not alt_ and not ov and not un
            rows = P.quiet(P.AB.rows_betr, {"legs": [dict(l, status="OPENED", over=True, under=True)], "meta": doc.get("meta") or {}}, gd, "window")

            def f(s, open_, alt, promo, tier=tier, alt_=alt_, status=status, nopt=nopt, ov=ov, un=un):
                if status not in (None, "OPENED"):
                    ss = 3
                elif nopt:
                    ss = 2
                elif not (ov if s == "O" else un) and not (alt_ and s == "O"):
                    ss = 3
                else:
                    ss = 2 if status is None else 1
                return ss, 0 if tier == "REGULAR" else 5, False
            add(rows, f, l.get("start_time"))
    elif app == "sleeper":
        for l in doc.get("legs") or []:
            if l.get("line") is None or not l.get("player") or (l.get("game_date") and str(l.get("game_date"))[:10] != gd):
                continue
            rows = P.quiet(P.AB.rows_sleeper, {"legs": [dict(l, over_status=None, under_status=None)], "meta": doc.get("meta") or {}}, gd, "window")
            ost, ust = l.get("over_status"), l.get("under_status")
            lst = str(l.get("line_status") or "active").lower()
            gst = str(l.get("game_status") or "pre_game").lower()
            ispromo = bool(l.get("promo")) or l.get("line_type") == "line_promotion"

            def f(s, open_, alt, promo, ost=ost, ust=ust, lst=lst, gst=gst, ispromo=ispromo):
                v = ost if s == "O" else ust
                if gst != "pre_game" or not open_ or lst != "active" or (v is not None and str(v).lower() != "active"):
                    ss = 3
                else:
                    ss = 2 if v is None else 1
                return ss, 4 if ispromo else 0, False
            add(rows, f, l.get("game_date"))
    return out


def _rank(e):
    """same order as research_x2_play (open, special, unknown, closed)"""
    ss, sp, pred = e[2], e[3], e[4]
    return 3 if ss == 3 else (1 if (sp or pred) else (2 if ss == 2 else 0))


def fill_play(conn, d, final=False):
    """fill the four columns of date d where side_status IS NULL. A leg whose board file cannot be matched stays NULL (retried later);
    final=True (grade / backfill) marks it unknown (2). Returns a summary."""
    ensure_play_cols(conn)
    A = B.q(conn, """SELECT app, name_key, prop, line::float8 line, side, line_type, is_alt, playable, game_id,
                     extract(epoch FROM snapshot_ts)::float8 snap, extract(epoch FROM commence_time)::float8 tip
                     FROM nba_research.x2_legs WHERE game_date=%s AND side_status IS NULL""", (d,))
    if not len(A):
        return {"rows": 0}
    A = A.reset_index(drop=True)
    n = len(A)
    gd = d.isoformat()
    ss, sp = [None] * n, [0] * n
    pred, ev = [False] * n, [None] * n
    for app, V in A.groupby("app"):
        if app == "fliff":
            for i in V.index:
                ss[i], ev[i] = 1, V.snap[i]
            continue
        if app not in RAW_APPS:                       # fliff_sb / pick6: not covered by the playability audit
            for i in V.index:
                ss[i] = 2
            continue
        P = play_module(d)
        if app not in _PLAY["caps"]:
            _PLAY["caps"][app] = P.index_captures(app)
        caps = _PLAY["caps"][app]
        times = [c[0] for c in caps]
        for snap, W in V.groupby("snap"):
            if app in ("prizepicks", "betr"):        # betr / prizepicks snapshot_ts is not the file's fetched_at: latest file before it
                k = bisect.bisect_right(times, snap + 1) - 1
                # PrizePicks: 15 minutes (observed maximum 252 s). On an early slate the capture's board file may not be committed yet and an
                # older file must not stand in for it: the legs stay NULL and the next run fills them.
                ok = k >= 0 and snap - times[k] <= (900 if app == "prizepicks" else 6 * 3600)
            else:
                k = min(range(len(times)), key=lambda j: abs(times[j] - snap)) if times else -1
                ok = k >= 0 and abs(snap - times[k]) <= 3
            if not ok:
                continue
            P.fetch_blobs([caps[k][1]])
            found = raw_flags(P, app, json.loads(P.blob(caps[k][1])), gd)
            for i, r in zip(W.index, W.itertuples(index=False)):
                key = (r.name_key, r.prop, int(round(float(r.line) * 100)))
                c = found.get((key, r.side))
                ev[i] = times[k]
                if c:
                    e = sorted(c, key=lambda e: (e[0] != (str(r.is_alt).lower() in ("t", "true")), e[1] != (r.line_type == "promo"), _rank(e)))[0]
                    ss[i], sp[i], pred[i] = e[2], e[3], e[4]
                else:
                    ss[i] = 2
    cal = dict(conn.execute("SELECT game_id::text, extract(epoch FROM game_datetime_utc)::float8 FROM nba_calendar.games WHERE game_date=%s",
                            (d,)).fetchall())
    cal = {str(int(k)).zfill(10): v for k, v in cal.items() if v is not None}
    rows = []
    for i, r in enumerate(A.itertuples(index=False)):
        if ss[i] is None:
            if not final:
                continue
            ss[i] = 2
        if r.line_type == "promo":
            sp[i] = 4
        g = None if pd.isna(r.game_id) else str(int(float(r.game_id))).zfill(10)
        tip = cal.get(g, r.tip)
        if (r.playable is False or str(r.playable) in ("f", "False")) or (pd.notna(r.snap) and pd.notna(tip) and r.snap >= tip):
            ss[i] = 3                                   # hidden Underdog rung / board stamped at or after the tip
        rows.append([r.app, r.name_key, r.prop, float(r.line), r.side, ss[i], sp[i], pred[i],
                     None if ev[i] is None or ev[i] != ev[i] else datetime.fromtimestamp(float(ev[i]), tz=timezone.utc)])
    if rows:
        with conn.transaction():
            conn.execute("CREATE TEMP TABLE pf (app text, name_key text, prop text, line real, side text, side_status smallint, special smallint, "
                         "prediction_market boolean, evidence_ts timestamptz) ON COMMIT DROP")
            with conn.cursor() as cur:
                with cur.copy("COPY pf FROM STDIN") as cp:
                    for row in rows:
                        cp.write_row(row)
                cur.execute("""UPDATE nba_research.x2_legs t SET side_status=pf.side_status, special=pf.special,
                               prediction_market=pf.prediction_market, evidence_ts=pf.evidence_ts FROM pf
                               WHERE t.game_date=%s AND t.app=pf.app AND t.name_key=pf.name_key AND t.prop=pf.prop AND t.line=pf.line
                               AND t.side=pf.side AND t.side_status IS NULL""", (d,))
                updated = cur.rowcount
    else:
        updated = 0
    summ = defaultdict(lambda: [0, 0, 0, 0])
    for row in rows:
        summ[row[0]][row[5]] += 1
    return {"rows": n, "updated": updated, "left_unfilled": n - len(rows), "open_unknown_closed": {a: v[1:] for a, v in summ.items()}}


def play_step(conn, d, final=False, vacuum=False):
    """never breaks the legs job"""
    t0 = datetime.now(timezone.utc)
    try:
        info = fill_play(conn, d, final)
        if info["rows"]:
            runlog(conn, d, "playcols", "ok", t0, n=info.get("updated", 0), detail=info)
            if vacuum:
                conn.execute("VACUUM nba_research.x2_legs")
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        print(f"::warning::playability columns {d} not filled: {type(e).__name__}: {e}"[:400], flush=True)
        runlog(conn, d, "playcols", "error", t0, error=f"{type(e).__name__}: {e}"[:2000])


# ---------------------------------------------------------------- official settlement of new dates (functions of research_x2_settle)
SETTLED_BY_BUILD = date(2026, 12, 23)       # x2_settle_legs up to here came from the full research build and is never touched


def settle_dates(conn, dates, check=False):
    """check=True: compute and compare with the stored rows, write nothing."""
    import research_x2_settle as S
    dates = [d for d in dates if check or d > SETTLED_BY_BUILD]
    if not dates:
        return
    t0 = datetime.now(timezone.utc)
    P = S.load_players(conn).reset_index(drop=True)
    P_ix = pd.MultiIndex.from_arrays([P.pid.values, P.d.values])
    names = S.name_index(conn)
    for d in dates:
        L = S.q(conn, "SELECT game_date d, app, name_key, prop, line, side, player_id, won, void_reason, void FROM nba_research.x2_legs "
                      f"WHERE game_date='{d.isoformat()}'")
        if not len(L):
            continue
        pending = int(L.void.isna().sum())
        if pending:
            runlog(conn, d, "settle", "waiting_grades", t0, detail={"ungraded": pending})
            continue
        L["d"] = L.d.astype(str)
        st, box, fl = S.settle_month(L, P, names, P_ix)
        rows = [(r[0], r[1], r[2], r[3], float(r[4]), r[5], str(r[6]), str(r[7]), int(r[8]))
                for r in zip(L.d.values, L.app.values, L.name_key.values, L["prop"].values, L.line.values, L.side.values, st, box, fl)]
        info = {"status_counts": {str(k): int(v) for k, v in pd.Series(st).value_counts().items()}, "changed_vs_box": int((st != box).sum())}
        with conn.transaction():
            if check:
                conn.execute("CREATE TEMP TABLE sc (game_date date, app text, name_key text, prop text, line real, side text, status \"char\", "
                             "box_status \"char\", flags smallint) ON COMMIT DROP")
            else:
                conn.execute("DELETE FROM nba_research.x2_settle_legs WHERE game_date=%s", (d,))
            with conn.cursor() as cur, cur.copy(f"COPY {'sc' if check else 'nba_research.x2_settle_legs'} (game_date, app, name_key, prop, "
                                                "line, side, status, box_status, flags) FROM STDIN") as cp:
                for row in rows:
                    cp.write_row(row)
            if check:
                c = conn.execute("""SELECT count(*), count(*) FILTER (WHERE s.app IS NULL), count(*) FILTER (WHERE s.status <> c.status),
                    count(*) FILTER (WHERE s.box_status <> c.box_status), count(*) FILTER (WHERE s.flags <> c.flags)
                    FROM sc c LEFT JOIN nba_research.x2_settle_legs s ON s.game_date=c.game_date AND s.app=c.app AND s.name_key=c.name_key
                    AND s.prop=c.prop AND s.line=c.line AND s.side=c.side""").fetchone()
                info.update(dict(zip(("rows", "not_stored", "status_differs", "box_differs", "flags_differ"), c)))
        runlog(conn, d, "settlecheck" if check else "settle", "ok", t0, n=len(rows), detail=info)


def settle_step(conn, today):
    """the last 6 days are re-settled on every grade run, so period data that arrives late is picked up. Never breaks the job."""
    t0 = datetime.now(timezone.utc)
    try:
        ds = [r[0] for r in conn.execute("SELECT DISTINCT game_date FROM nba_calendar.slate_games WHERE game_date >= %s AND game_date < %s "
                                         "ORDER BY 1", (max(SETTLED_BY_BUILD + timedelta(days=1), today - timedelta(days=6)), today)).fetchall()]
        settle_dates(conn, ds)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        print(f"::warning::official settlement not written: {type(e).__name__}: {e}"[:400], flush=True)
        runlog(conn, None, "settle", "error", t0, error=f"{type(e).__name__}: {e}"[:2000])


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
                   "apps_already_stored": sorted(have), "latest_window_capture": newest, "bovada_rows_excluded": B.BOV_EXCLUDED.get(d, 0),
                   "prior_day_games_without_boxscore": stale, "capture_stats": stats})
    play_step(conn, d)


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
                           "bovada_rows_excluded": B.BOV_EXCLUDED.get(d, 0), "capture_stats": stats})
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


def reproducibility(ctx, d, stage="repro"):
    """DAILY DRIFT CHECK: rebuild the graded date d from today's sources and compare EVERY non-key column with the stored rows.
    Writes a run-log row (status ok / mismatch, per column by app) and a flag on the cert row. Never touches x2_legs."""
    conn, t0 = ctx.conn, datetime.now(timezone.utc)
    if not stored_apps(conn, d):
        return
    df, _ = ctx.build(d)
    B.load_temp(conn, df, "rb")
    r = B.compare(conn, d, "rb")
    bad = {c: v["n"] for c, v in r["cols"].items()}
    ok = not bad and not r["only_stored"] and not r["only_rebuilt"]
    runlog(conn, d, stage, "ok" if ok else "mismatch", t0, n=r["matched"], detail=r)
    if not ok:
        flag = f"NOT REPRODUCIBLE: {bad} only_stored={r['only_stored']} only_rebuilt={r['only_rebuilt']}"
        conn.execute("UPDATE nba_research.x2_legs_cert_daily SET flags = flags || %s::jsonb WHERE game_date=%s", (json.dumps([flag]), d))
        print(f"::warning::x2_legs {d} {flag}", flush=True)


def determinism(ctx, dates):
    conn = ctx.conn
    for d in dates:
        reproducibility(ctx, d, "determinism")
        # two builds with differently shuffled raw reads must be identical
        for name, seed in (("s1", 11), ("s2", 97)):
            B.SHUFFLE[0] = seed
            B.load_temp(conn, Ctx(conn).build(d)[0], name)
        B.SHUFFLE[0] = None
        t0 = datetime.now(timezone.utc)
        r = B.compare(conn, d, "s2", "s1")
        same = not r["cols"] and not r["only_stored"] and not r["only_rebuilt"]
        runlog(conn, d, "determinism_shuffled", "ok" if same else "mismatch", t0, n=r["matched"], detail=r)
        old = B.q(conn, "SELECT " + ", ".join(B.COLS) + " FROM nba_research.x2_legs WHERE game_date=%s", (d,))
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
        runlog(conn, d, "grader_selftest", "ok" if not gbad else "mismatch", t0, n=gn,
               detail={"checked": gn, "differs": int(gbad), "examples": gex})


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
            play_step(conn, d0)       # legs whose board file was not committed yet at the first capture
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
    if mode == "settlecheck":
        settle_dates(conn, todo, check=True)
        return
    if mode == "playcols":          # fill / backfill of the four columns only
        if len(todo) == 2:
            todo = [todo[0] + timedelta(days=i) for i in range((todo[1] - todo[0]).days + 1)]
        ensure_play_cols(conn)
        for i, d in enumerate(todo):
            play_step(conn, d, final=d < today, vacuum=i % 6 == 5 or i == len(todo) - 1)
        log("DONE")
        return
    if not todo:
        runlog(conn, None, mode, "nothing_to_do", t0)
        if mode == "grade" and not dates:
            settle_step(conn, today)
        return
    ctx = Ctx(conn) if mode != "cert" else None
    if mode == "determinism":
        determinism(ctx, todo)
        return
    graded = []
    for d in todo:
        t1 = datetime.now(timezone.utc)
        try:
            if mode == "pretip":
                pretip(ctx, d)
            elif mode in ("grade", "backfill"):
                if grade(ctx, d):
                    certify(conn, d)
                    graded.append(d)
                    play_step(conn, d, final=True)
            else:
                certify(conn, d)
        except Exception as e:  # noqa: BLE001 - one date must not stop the others
            traceback.print_exc()
            failed.append(d)
            runlog(conn, d, mode, "error", t1, error=f"{type(e).__name__}: {e}"[:2000])
    # reproducibility: the newest date graded in this run (yesterday on the normal schedule)
    if graded:
        d = max(graded)
        t1 = datetime.now(timezone.utc)
        try:
            reproducibility(ctx, d)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            failed.append(d)
            runlog(conn, d, "repro", "error", t1, error=f"{type(e).__name__}: {e}"[:2000])
    if mode == "grade":
        settle_step(conn, today)
    size = conn.execute("SELECT pg_size_pretty(pg_total_relation_size('nba_research.x2_legs')), "
                        "pg_size_pretty(pg_total_relation_size('nba_research.x2_legs_runs')), "
                        "pg_size_pretty(pg_total_relation_size('nba_research.x2_legs_cert_daily')), "
                        "pg_size_pretty(pg_database_size(current_database()))").fetchone()
    log(f"sizes x2_legs={size[0]} runs={size[1]} cert={size[2]} db={size[3]}")
    if failed:
        sys.exit(f"failed dates: {failed}")
    log("DONE")


# ====================================================================== appended 2026-12-26 (no line above is edited)
# (1) Fliff pick'em second pass: modes fliffwait / fliffcheck. (2) Rows a pre-tip pass inserts after the slate's first tip carry
# x2_legs.late_insert = true. (3) Shorter settle wait when the first tip is near. (4) Discounted PrizePicks lines: special = 6
# (X2_DEFECT7_R1), dates from DISCOUNT_FROM on only.
import subprocess  # noqa: E402

DISCOUNT_FROM = date(2026, 12, 27)          # earlier dates are not re-flagged by the daily job (they are marked in column defect instead)
# A PrizePicks "regular" row that is really a discounted line. Capture-time fields only: line, p_mkt, the other lines of the same slate.
DISCOUNT_SQL = """
WITH cons AS (SELECT name_key, prop, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) AS c FROM nba_research.x2_legs
              WHERE game_date=%(d)s AND app NOT IN ('prizepicks','pick6') AND line_type='regular' AND is_alt IS NOT TRUE
                AND playable IS NOT FALSE AND coalesce(special,0)=0 AND line>0 GROUP BY 1,2),
pp AS (SELECT name_key, prop, line, max(CASE WHEN side='O' THEN p_mkt ELSE 1-p_mkt END) AS po FROM nba_research.x2_legs
       WHERE game_date=%(d)s AND app='prizepicks' AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE GROUP BY 1,2,3),
r AS (SELECT pp.*, cons.c, max(line) OVER w - min(line) OVER w AS spread, min(abs(line - cons.c)) OVER w AS best
      FROM pp LEFT JOIN cons USING (name_key, prop) WINDOW w AS (PARTITION BY pp.name_key, pp.prop)),
bad AS (SELECT name_key, prop, line FROM r WHERE po >= 0.62 OR line - c <= -3
        OR (spread >= 1.5 AND abs(line - c) > best + 1e-9 AND abs(line - c) > 1.0))
UPDATE nba_research.x2_legs t SET special=6 FROM bad
WHERE t.game_date=%(d)s AND t.app='prizepicks' AND t.line_type='regular' AND t.is_alt IS NOT TRUE AND t.special=0
  AND t.name_key=bad.name_key AND t.prop=bad.prop AND t.line=bad.line"""


def mark_discounted(conn, d):
    """run on every play step: apps inserted later add consensus lines. Returns rows newly flagged."""
    if d < DISCOUNT_FROM:
        return 0
    ensure_play_cols(conn)
    with conn.cursor() as cur:
        cur.execute(DISCOUNT_SQL, {"d": d})
        return cur.rowcount


def play_step(conn, d, final=False, vacuum=False):
    """never breaks the legs job (replaces the function above: same, plus mark_discounted)"""
    t0 = datetime.now(timezone.utc)
    try:
        info = fill_play(conn, d, final)
        info["discounted_flagged"] = mark_discounted(conn, d)
        if info["rows"] or info["discounted_flagged"]:
            runlog(conn, d, "playcols", "ok", t0, n=info.get("updated", 0), detail=info)
            if vacuum:
                conn.execute("VACUUM nba_research.x2_legs")
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        print(f"::warning::playability columns {d} not filled: {type(e).__name__}: {e}"[:400], flush=True)
        runlog(conn, d, "playcols", "error", t0, error=f"{type(e).__name__}: {e}"[:2000])


def ensure_late_col(conn):
    if not conn.execute("SELECT 1 FROM information_schema.columns WHERE table_schema='nba_research' AND table_name='x2_legs' "
                        "AND column_name='late_insert'").fetchone():
        conn.execute("ALTER TABLE nba_research.x2_legs ADD COLUMN IF NOT EXISTS late_insert boolean")


def flag_late(conn, d, before, t0):
    """apps of d that were not stored before this pass and were inserted at or after the slate's first tip."""
    first_tip = min(g[3] for g in games_of(conn, d))
    new = sorted(set(stored_apps(conn, d)) - set(before))
    now = datetime.now(timezone.utc)
    if new and now >= first_tip:
        ensure_late_col(conn)
        conn.execute("UPDATE nba_research.x2_legs SET late_insert=true WHERE game_date=%s AND app = ANY(%s)", (d, new))
        runlog(conn, d, "late_insert", "ok", t0, backfilled=True, detail={"apps": new, "first_tip_utc": first_tip, "flagged_utc": now})


class _ShortSleep:
    """time.sleep minus 3 minutes: the 5-minute settle wait of pretip() becomes 2 minutes when the first tip is near."""
    sleep = staticmethod(lambda s, _sleep=time.sleep: _sleep(max(0, s - 180)))


_pretip0 = pretip


def pretip(ctx, d):
    global time
    t0, before = datetime.now(timezone.utc), stored_apps(ctx.conn, d)
    real = time
    if min(g[3] for g in games_of(ctx.conn, d)) - t0 < timedelta(minutes=30):
        time = _ShortSleep
    try:
        _pretip0(ctx, d)
    finally:
        time = real
    flag_late(ctx.conn, d, before, t0)


# ---------------------------------------------------------------- Fliff pick'em second pass
# On an early slate production stores the Fliff pick'em board (nba_market.fliff_pickem_board) minutes before the first tip, after the main pass
# has read the boards (2026-12-26: board 17:56:20 UTC, main pass 17:45:51, first tip 18:00). This pass waits for that board and adds app 'fliff'.
FLIFF_GIVE_UP = timedelta(seconds=60)       # a board landing later than this before the first tip cannot be scored in time


def decide_fliff(now, first_tip, has_main, has_fliff, board_ready, expected, p3_busy):
    """pure: what the Fliff pass does at this instant. -> (run | late | wait | stop, reason). p3_busy: True / False / None (unknown)."""
    if has_fliff:
        return "stop", "fliff legs already stored"
    if not expected:
        return "stop", "no Fliff pick'em board in the last 7 days: none expected"
    if not has_main:
        return "stop", "no legs of the main pass yet"
    if board_ready:
        return ("run", "board stored before the first tip") if now < first_tip else ("late", "board stored; first tip has passed")
    if now >= first_tip - FLIFF_GIVE_UP:
        return "stop", "time limit reached without the board"
    if p3_busy is False:
        return "stop", "P3 is not running and stored no board"
    return "wait", "board not stored yet"


def fliff_board(conn, d):
    return conn.execute("SELECT count(*), max(snapshot_ts) FROM nba_market.fliff_pickem_board WHERE game_date=%s AND label='window'", (d,)).fetchone()


def fliff_state(conn, d):
    have = stored_apps(conn, d)
    expected = bool(conn.execute("SELECT 1 FROM nba_market.fliff_pickem_board WHERE label='window' AND game_date BETWEEN %s AND %s LIMIT 1",
                                 (d - timedelta(days=7), d)).fetchone())
    return any(a != "fliff" for a in have), "fliff" in have, expected


def p3_busy():
    """True / False / None. Only the workflow run has the token; anywhere else: unknown."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not (repo and os.environ.get("GH_TOKEN")):
        return None
    try:
        n = 0
        for st in ("in_progress", "queued"):
            r = subprocess.run(["gh", "api", f"repos/{repo}/actions/workflows/nba-p3-afternoon-light.yml/runs?status={st}", "--jq",
                                ".total_count"], capture_output=True, text=True, timeout=30, check=True)
            n += int(r.stdout.strip() or 0)
        return n > 0
    except Exception as e:  # noqa: BLE001
        print(f"::warning::P3 state unknown: {type(e).__name__}", flush=True)
        return None


def emit(**kv):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as f:
            f.writelines(f"{k}={v}\n" for k, v in kv.items())
    log("output " + " ".join(f"{k}={v}" for k, v in kv.items()))


def build_fliff(ctx, d):
    """the same builder with the DFS app list empty: only the Fliff boards are read (proof: mode fliffcheck)."""
    dfs, B.DFS = B.DFS, []
    try:
        df, stats = ctx.build(d)
    finally:
        B.DFS = dfs
    return (df[df.app == "fliff"] if len(df) else df), stats


def fliff_wait(ctx, d):
    conn, t0 = ctx.conn, datetime.now(timezone.utc)
    games = games_of(conn, d)
    if not games:
        log(f"{d}: no games")
        return
    first_tip = min(g[3] for g in games)
    polls, idle, busy, last_n = 0, 0, None, -1
    while True:
        has_main, has_fliff, expected = fliff_state(conn, d)
        n, snap = fliff_board(conn, d)
        ready = n > 0 and n == last_n                   # two equal counts 5 s apart: the board is completely stored
        if n > 0 and not ready:
            last_n = n
            time.sleep(5)
            continue
        if polls % 4 == 0 and not ready:
            b = p3_busy()
            idle = idle + 1 if b is False else 0
            busy = False if idle >= 2 else (None if b is False else b)
        act, why = decide_fliff(datetime.now(timezone.utc), first_tip, has_main, has_fliff, ready, expected, busy)
        if act != "wait":
            break
        if polls % 8 == 0:
            log(f"{d}: waiting for the Fliff pick'em board; first tip {first_tip}")
        polls += 1
        time.sleep(10)
    info = {"decision": act, "why": why, "first_tip_utc": first_tip, "board_rows": n, "board_stored_utc": snap, "polls": polls}
    if act == "stop":
        runlog(conn, d, "fliffwait", "stopped", t0, detail=info)
        emit(rows=0)
        return
    df, stats = build_fliff(ctx, d)
    if not len(df):
        runlog(conn, d, "fliffwait", "no_legs", t0, detail={**info, "capture_stats": stats})
        emit(rows=0)
        return
    df = df.copy()
    for c in OUTCOME:
        df[c] = None
    gid = {}
    for g, h, a, _t, _s in games:
        gid[h], gid[a] = g, g
    df["game_id"] = [v if isinstance(v, str) else gid.get(t) for v, t in zip(df.game_id, df.team)]
    before = stored_apps(conn, d)
    ins = insert_new_apps(conn, d, df)
    now = datetime.now(timezone.utc)
    runlog(conn, d, "pretip", "ok" if ins else "nothing_new", t0, n=sum(ins.values()), apps=ins, backfilled=now >= first_tip,
           detail={"pass": "fliff", "stamped_utc": now, "before_first_tip": now < first_tip, "capture_stats": stats, **info})
    flag_late(conn, d, before, t0)
    play_step(conn, d)
    emit(rows=sum(ins.values()), date=d.isoformat(), before_tip="yes" if datetime.now(timezone.utc) < first_tip else "no")


def fliff_check(ctx, dates):
    """writes a run-log row only. (1) the Fliff-only build equals the stored Fliff rows of each date; (2) replay of decide_fliff on the stored
    timestamps of each date, polled every 10 s from the end of the main pass."""
    conn, ok_all = ctx.conn, True
    for d in dates:
        t0 = datetime.now(timezone.utc)
        games = games_of(conn, d)
        first_tip = min(g[3] for g in games)
        _n, snap = fliff_board(conn, d)
        main = conn.execute("SELECT min(finished_at) FROM nba_research.x2_legs_runs WHERE game_date=%s AND stage='pretip' AND status='ok'",
                            (d,)).fetchone()[0]
        replay = []
        if main and snap:
            now, last = main, None
            for _ in range(2000):
                act = decide_fliff(now, first_tip, True, False, snap <= now, True, True)
                if act != last:
                    replay.append([now.strftime("%H:%M:%S"), *act])
                    last = act
                if act[0] != "wait":
                    break
                now += timedelta(seconds=10)
        df, _ = build_fliff(ctx, d)
        if d >= datetime.now(PT).date() and len(df):           # not graded yet: the stored rows carry no outcome
            df = df.copy()
            for c in OUTCOME:
                df[c] = None
        stored = conn.execute("SELECT count(*) FROM nba_research.x2_legs WHERE game_date=%s AND app='fliff'", (d,)).fetchone()[0]
        res = {"built": len(df), "stored": stored}
        if stored:
            B.load_temp(conn, df, "rb")
            conn.execute("DROP TABLE IF EXISTS fo")
            conn.execute("CREATE TEMP TABLE fo AS SELECT * FROM nba_research.x2_legs WHERE game_date=%s AND app='fliff'", (d,))
            res = B.compare(conn, d, "rb", "fo")
        same = not stored or (not res["cols"] and not res["only_stored"] and not res["only_rebuilt"])
        ok_all = ok_all and same
        runlog(conn, d, "fliffcheck", "ok" if same else "mismatch", t0, n=len(df),
               detail={"replay": replay, "main_pass_done": main, "board_stored": snap, "first_tip": first_tip, "compare": res})
    if not ok_all:
        sys.exit("fliffcheck: the Fliff-only build differs from the stored rows")
    emit(fliff="yes", check="yes", date=dates[0].isoformat())


_main0 = main


def main():
    mode = os.environ.get("XD_MODE") or "grade"
    dates = [date.fromisoformat(x) for x in (os.environ.get("XD_DATES") or "").replace(" ", "").split(",") if x]
    today = datetime.now(PT).date()
    if mode in ("fliffwait", "fliffcheck"):
        conn = connect()
        ensure_tables(conn)
        if mode == "fliffwait":
            fliff_wait(Ctx(conn), dates[0] if dates else today)
        else:
            if not dates:
                sys.exit("XD_DATES required")
            fliff_check(Ctx(conn), dates)
        return
    _main0()
    if mode == "pretip" and (not dates or dates[0] == today):        # ask the workflow for the second pass when it can still help
        conn = connect()
        games = games_of(conn, today)
        if not games:
            return
        left = min(g[3] for g in games) - datetime.now(timezone.utc)
        has_main, has_fliff, expected = fliff_state(conn, today)
        if has_main and not has_fliff and expected and FLIFF_GIVE_UP < left <= timedelta(minutes=150):
            emit(fliff="yes", date=today.isoformat())


# ====================================================================== appended 2026-12-26: period markets the grader left "no_stat"
# (X2_UDFLEX8_R1: the Underdog spellings 1h_/1q_pts_+_rebs_+_asts have no stat mapping; a player with no row for one quarter of a half got
# no half stat). Graded from the repo quarter files the builder already loads. A missing quarter row inside a half counts as 0; no row in
# any needed quarter = left ungraded. x2_legs: only empty outcomes of dates after SETTLED_BY_BUILD (the settle step then writes W/L/T).
# x2_settle_legs: rows with status N get the ADDED columns combo_status / combo_actual / combo_src; status is not changed.
# Readers of older dates use coalesce(combo_status, status).
_PCOLS = {"points": ("PTS",), "rebounds": ("REB",), "assists": ("AST",), "threes_made": ("FG3M",), "pra": ("PTS", "REB", "AST")}
PERIOD_MARKETS = {f"{m}_{k}": (c, q) for m, c in _PCOLS.items() for k, q in (("q1", (1,)), ("h1", (1, 2)))}
PERIOD_MARKETS.update({"1h_pts_+_rebs_+_asts": (_PCOLS["pra"], (1, 2)), "1q_pts_+_rebs_+_asts": (_PCOLS["pra"], (1,))})


def period_actual(prop, rec):
    """the stat of a period market from one builder game record; None = no period data for it."""
    cols, qs = PERIOD_MARKETS[prop]
    if rec is None or not rec.get("played") or not rec.get("QDATA"):
        return None
    have = [q for q in qs if f"REB_Q{q}" in rec]           # REB_Qn exists only when the player has a row for that quarter
    if not have:
        return None
    return float(sum(rec.get(f"{c}_Q{q}", 0) for c in cols for q in have))


def _outcome(act, line, side):
    return "T" if abs(act - float(line)) < 1e-6 else ("W" if (act > float(line)) == (side == "O") else "L")


def grade_periods(conn, ctx=None):
    t0, props = datetime.now(timezone.utc), list(PERIOD_MARKETS)
    legs = conn.execute("""SELECT game_date, app, name_key, prop, line::float8, side::text, player_id FROM nba_research.x2_legs
        WHERE game_date > %s AND won IS NULL AND void_reason='no_stat' AND player_id IS NOT NULL AND prop = ANY(%s)""",
                        (SETTLED_BY_BUILD, props)).fetchall()
    conn.execute("SET lock_timeout = '60s'")
    try:
        conn.execute('ALTER TABLE nba_research.x2_settle_legs ADD COLUMN IF NOT EXISTS combo_status "char", '
                     "ADD COLUMN IF NOT EXISTS combo_actual real, ADD COLUMN IF NOT EXISTS combo_src text")
    finally:
        conn.execute("SET lock_timeout = 0")
    old = conn.execute("""SELECT s.game_date, s.app, s.name_key, s.prop, s.line::float8, s.side::text, l.player_id
        FROM nba_research.x2_settle_legs s JOIN nba_research.x2_legs l USING (game_date, app, name_key, prop, line, side)
        WHERE s.game_date >= '2026-10-01' AND s.game_date <= %s AND s.status='N' AND s.combo_status IS NULL
        AND l.player_id IS NOT NULL AND s.prop = ANY(%s)""", (SETTLED_BY_BUILD, props)).fetchall()
    if not legs and not old:
        return
    ctx = ctx or Ctx(conn)
    n_new = n_old = left = 0
    with conn.transaction():
        for d, app, nk, prop, line, side, pid in legs:
            act = period_actual(prop, ctx.L.rec.get((int(pid), d)))
            if act is None:
                left += 1
                continue
            o = _outcome(act, line, side)
            n_new += conn.execute("""UPDATE nba_research.x2_legs SET stat_actual=%s, won=%s, void=%s, void_reason=%s WHERE game_date=%s
                AND app=%s AND name_key=%s AND prop=%s AND line=%s::real AND side=%s AND won IS NULL AND void_reason='no_stat'""",
                                  (act, None if o == "T" else int(o == "W"), o == "T", "push" if o == "T" else None,
                                   d, app, nk, prop, line, side)).rowcount
        rows = []
        for d, app, nk, prop, line, side, pid in old:
            act = period_actual(prop, ctx.L.rec.get((int(pid), d)))
            if act is None:
                left += 1
                continue
            rows.append((d, app, nk, prop, line, side, _outcome(act, line, side), act))
        if rows:
            conn.execute("CREATE TEMP TABLE pg (game_date date, app text, name_key text, prop text, line real, side text, st text, act real) "
                         "ON COMMIT DROP")
            with conn.cursor() as cur:
                with cur.copy("COPY pg FROM STDIN") as cp:
                    for row in rows:
                        cp.write_row(row)
                cur.execute("""UPDATE nba_research.x2_settle_legs s SET combo_status=pg.st::"char", combo_actual=pg.act,
                    combo_src='repo_quarter_files' FROM pg WHERE s.game_date=pg.game_date AND s.app=pg.app AND s.name_key=pg.name_key
                    AND s.prop=pg.prop AND s.line=pg.line AND s.side=pg.side AND s.status='N' AND s.combo_status IS NULL""")
                n_old = cur.rowcount
    runlog(conn, None, "period_grade", "ok", t0, n=n_new + n_old,
           detail={"x2_legs_filled": n_new, "settle_columns_filled": n_old, "left_without_period_data": left})


_settle_step0 = settle_step


def settle_step(conn, today):
    """period markets first, so the settlement of new dates carries them. Never breaks the job."""
    try:
        grade_periods(conn)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        print(f"::warning::period markets not graded: {type(e).__name__}: {e}"[:400], flush=True)
    _settle_step0(conn, today)


if __name__ == "__main__":
    main()
