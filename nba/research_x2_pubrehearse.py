#!/usr/bin/env python3
"""X2 REHEARSAL of the publisher's LIVE path on past dates, into nba_research.x2_pub_rehearse only. NBA only.
Run: nba-research-run.yml script=research_x2_pubrehearse.py   env: DATES=2026-12-25,2026-12-26,2026-12-27 (default)
Per date: x2_publish_slips.publish_live (real pool build, gates, bank, stake, guards; the switch taken as on, the clock set one minute
before the first tip), then the recheck branch (x2_fallback.process, 9 minutes before the tip), then the X2 grader, all on the rehearsal
table. Output lines start with R|.
NOTHING ELSE IS WRITTEN. The one writable connection sends every statement through guard(): a write whose target is not the rehearsal
table raises before it is sent. Every other connection this process opens (the tracker module opens its own) is read-only at the server."""
import datetime as dt
import json
import os
import re
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ["WRITE"] = "0"
for _k in ("TBL", "LIVE_TBL", "PUB_APPS"):
    os.environ.pop(_k, None)
import psycopg

TABLE = "nba_research.x2_pub_rehearse"
DATES = "2026-12-25,2026-12-26,2026-12-27"
_CONNECT = psycopg.connect
_READS = ("select", "with", "show", "set")
_VERBS = r"\b(insert|update|delete|truncate|drop|alter|create|grant|revoke|copy|merge|call|vacuum|refresh|reindex|comment|into|lock|nextval|setval)\b"
_TARGETS = r"\b(?:insert into|update|delete from|truncate(?: table)?|drop table(?: if exists)?|alter table(?: if exists)?|create table(?: if not exists)?) ([^\s(,;]+)"


class Refused(RuntimeError):
    pass


def normalise(sql):
    """lower case, no comments, string literals emptied, single spaces."""
    s = re.sub(r"'(?:[^']|'')*'|--[^\n]*|/\*.*?\*/", lambda m: "''" if m.group(0).startswith("'") else " ", sql, flags=re.S)
    return " ".join(s.lower().split()).rstrip("; ")


def guard(sql):
    """-> the statement may be sent on the writable connection, else Refused."""
    if not isinstance(sql, str):
        raise Refused("only plain SQL text is accepted")
    s = normalise(sql)
    if ";" in s or "$$" in s or not s:
        raise Refused("one plain statement at a time: " + s[:120])
    word = s.split()[0]
    if word in _READS:
        if re.search(_VERBS, s):
            raise Refused("a read may not modify anything: " + s[:160])
        if word == "set" and not re.match(r"set (local )?(statement_timeout|max_parallel_workers_per_gather)\b", s):
            raise Refused("setting not allowed: " + s[:120])
        return
    targets = re.findall(_TARGETS, s.replace("do update set", "do set"))
    if word not in ("insert", "update", "delete", "truncate", "drop", "alter", "create") or not targets or any(t != TABLE for t in targets):
        raise Refused(f"write refused (only {TABLE}): " + s[:160])
    if word in ("drop", "truncate") and not re.fullmatch(r"(drop table if exists|truncate( table)?) " + re.escape(TABLE), s):
        raise Refused("drop / truncate of the rehearsal table only: " + s[:160])


class GuardCursor(psycopg.Cursor):
    def execute(self, query, params=None, **kw):
        guard(query)
        return super().execute(query, params, **kw)

    def executemany(self, query, params_seq, **kw):
        guard(query)
        return super().executemany(query, params_seq, **kw)

    def copy(self, *a, **kw):
        raise Refused("COPY is not used here")

    def stream(self, *a, **kw):
        raise Refused("stream is not used here")


def writer(dsn):
    """the one connection that may write - and only the rehearsal table."""
    conn = _CONNECT(dsn, autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    conn.execute("SET max_parallel_workers_per_gather = 0")
    conn.cursor_factory = GuardCursor
    return conn


def readonly_connect(*a, **k):
    """every other connection of this process: read-only at the server."""
    c = _CONNECT(*a, **k)
    c.execute("SET default_transaction_read_only = on")
    if not c.autocommit:
        c.commit()
    return c


def out(*a):
    print("R|" + "|".join(str(x) for x in a), flush=True)


def leg_key(nk, prop, line, side):
    return (nk, prop, round(float(line), 2), "O" if str(side) in ("O", "Over") else "U")


def slips_of(rows):
    """rows (set, legs keys) -> {set: Counter of slips}."""
    d = {}
    for s, legs in rows:
        d.setdefault(s, Counter())[frozenset(legs)] += 1
    return d


def dry_slips(conn, d):
    by = {}
    for sn, cand, nk, prop, line, side in conn.execute("SELECT set_name, cand, name_key, x2_prop, line::float8, side::text FROM "
                                                       "nba_research.x2_pub_dry_legs WHERE game_date=%s", (d,)).fetchall():
        by.setdefault((sn, cand), []).append(leg_key(nk, prop, line, side))
    profit = {c: p for c, p in conn.execute("SELECT cand, profit FROM nba_research.x2_pub_dry WHERE game_date=%s AND status='graded'", (d,)).fetchall()}
    return slips_of((sn, v) for (sn, _), v in by.items()), {frozenset(v): profit[c] for (_, c), v in by.items() if c in profit}


def rows_of(conn, d):
    return conn.execute(f"SELECT app, cand, structure, legs, stake, status, hits, voids, profit, bank, payout_note FROM {TABLE} WHERE game_date=%s "
                        "ORDER BY app, cand", (d,)).fetchall()


def one_date(conn, d, P, B, RC, X):
    tip = conn.execute("SELECT min(game_datetime_utc) FROM nba_calendar.games WHERE game_date=%s", (d,)).fetchone()[0]
    if tip is None:
        out("DATE", d, "no games")
        return
    clock, asof = tip - dt.timedelta(minutes=1), tip - dt.timedelta(minutes=9)
    for app in P.APPS:
        out("GATE", d, app, P.pool_ready(conn, d, app, clock) or "ready")
    t = time.time()
    n = P.publish_live(conn, d, table=TABLE, clock=clock)
    out("SECONDS", d, "publish", round(time.time() - t, 1))
    rows = rows_of(conn, d)
    setn = lambda cand: X.set_of(cand)
    out("PUBLISHED", d, "inserted", n, "unit", sorted({r[4] for r in rows}), "slips", dict(Counter(setn(r[1]) for r in rows)))
    before = {}
    for app, cand, st, legs, *_rest in rows:
        before[cand] = [leg_key(l["nk"], l["x2prop"], l["line"], l["side"]) for l in legs]
    mine = slips_of((setn(c), v) for c, v in before.items())
    dry, dry_profit = dry_slips(conn, d)
    for s in sorted(set(mine) | set(dry)):
        a, b = mine.get(s, Counter()), dry.get(s, Counter())
        la = {k for sl in a for k in sl}
        lb = {k for sl in b for k in sl}
        out("VSDRY", d, s, "slips", sum(a.values()), "dry", sum(b.values()), "identical_slips", a == b, "identical_legs", la == lb,
            "only_rehearsal", sorted(la - lb), "only_dry", sorted(lb - la))
    for s in sorted({setn(r[1]) for r in rows}):
        mine_rows = [r for r in rows if setn(r[1]) == s]
        bank = mine_rows[0][9] or []
        used = {l["pid"] for r in mine_rows for l in r[3]}
        out("BANK", d, s, "depth", len(bank), "players_also_in_slips", len({l["pid"] for l in bank} & used),
            "no_game", sum(l.get("x2gm") is None for l in bank))
    status = RC.injury_status(conn, d, asof)
    t = time.time()
    X.process(conn, TABLE, d, asof, asof, lambda s: 60, status, False)
    out("SECONDS", d, "recheck", round(time.time() - t, 1))
    kept = set()
    for cand, st, state, rc in conn.execute(f"SELECT cand, structure, status, recheck FROM {TABLE} WHERE game_date=%s ORDER BY cand", (d,)).fetchall():
        action = rc[-1]["action"] if rc else "none"
        if action == "keep":
            kept.add(cand)
        else:
            out("RECHECK", d, cand, action, st, state, json.dumps(rc[-1]["changes"] if rc else []))
    out("RECHECKED", d, "kept", len(kept), "of", len(rows))
    # forced: what the plan would do on the real banks if the first one / two legs of each set's first slip went out (nothing written)
    first = {}
    for app, cand, st, legs, *_rest in rows_of(conn, d):
        first.setdefault(setn(cand), (cand, [l["pid"] for l in legs]))
    for k in (1, 2):
        forced = {p for _, pids in first.values() for p in pids[:k]}
        out("FORCED", d, "legs_out_per_slip", k, "(RECHECK|x2 lines below; dry)")
        X.process(conn, TABLE, d, asof, asof, lambda s: 60 if first.get(s["set"], (None,))[0] == s["cand"] else None,
                  lambda pid: "Out" if str(pid) in forced else status(pid), True)
    t = time.time()
    age = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=8)).date() - dt.date.fromisoformat(d)
    for game_date, app, cand, st, legs in conn.execute(f"SELECT game_date, app, cand, structure, legs FROM {TABLE} WHERE game_date=%s AND "
                                                       "status='pending' ORDER BY app, cand", (d,)).fetchall():
        B.grade_x2(conn, game_date, app, cand, st, legs, age.days, tbl=TABLE)
    out("SECONDS", d, "grade", round(time.time() - t, 1))
    same = diff = 0
    tot = {}
    for app, cand, st, legs, stake, state, hits, voids, profit, _b, _n in rows_of(conn, d):
        x = tot.setdefault(setn(cand), [0, 0, 0.0])
        x[0] += 1
        if state == "graded":
            x[1] += 1; x[2] += stake * profit
            ref = dry_profit.get(frozenset(before[cand]))
            if cand in kept and ref is not None:
                same += abs(ref - profit) < 1e-6
                diff += abs(ref - profit) >= 1e-6
                if abs(ref - profit) >= 1e-6:
                    out("GRADEDIFF", d, cand, "rehearsal", profit, "dry", ref)
    for s, (n_, g, p) in sorted(tot.items()):
        out("GRADE", d, s, "slips", n_, "graded", g, "profit_usd", round(p, 2))
    out("GRADE_VS_DRY", d, "same_slips_same_profit", same, "different", diff)


def untouched(conn):
    return (conn.execute("SELECT count(*), coalesce(max(built_at)::text,''), count(*) FILTER (WHERE left(cand,3)='X2_') FROM nba_score.final_slips").fetchone(),
            conn.execute("SELECT md5(coalesce(string_agg(config_key || coalesce(config_json::text,''), ',' ORDER BY config_key),'')) FROM "
                         "nba_config.classification_config").fetchone()[0])


def main():
    psycopg.connect = readonly_connect                        # before any module that opens its own connection is imported
    conn = writer(os.environ["DATABASE_URL"])
    import x2_publish_slips as P
    import final_slips_build as B
    import final_slips_recheck as RC
    import x2_fallback as X
    if P.REHEARSE_TBL != TABLE or TABLE == P.LIVE_TBL or not TABLE.startswith("nba_research."):
        raise Refused("unexpected target table")
    before = untouched(conn)
    conn.execute(f"DROP TABLE IF EXISTS {TABLE}")
    conn.execute(f"CREATE TABLE {TABLE} (LIKE nba_score.final_slips INCLUDING ALL)")
    conn.execute(f"ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS bank jsonb")
    failed = 0
    for d in (os.environ.get("DATES") or DATES).split(","):
        t = time.time()
        try:
            one_date(conn, d, P, B, RC, X)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            out("FAILED", d, f"{type(e).__name__}: {e}"[:300])
            failed += 1
        out("SECONDS", d, "total", round(time.time() - t, 1))
    after = untouched(conn)
    out("UNTOUCHED", "final_slips(rows, last built_at, X2 rows)", after[0], "same", after[0] == before[0], "config same", after[1] == before[1])
    out("DONE", "failed_dates", failed)
    return failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
