#!/usr/bin/env python3
"""ONE grading mechanic for the slips the owner really PLACED (nba_score.ui_saved_slips), used by production (unit_per_app.update, so the
morning P2A, the 'Yesterday Results' / 'Accumulated' text and the unit ladder), by research audits and by the daily parity check.
2026-11-28 owner: "there is one set of correct data ... one single mechanic is correct and that is the one that has to work, always".

Rules (no alternatives):
  * stats = nba_stats.player_game_log of the slate date (stored finals), matched on nba_player_id.  A slate is graded only when every game
    on nba_calendar.slate_games for that date has stats rows (otherwise slips stay saved_pending and are retried next run).
  * leg: stat sum of the prop (STAT) vs line; under hits when value < line, over when value > line; equal = push; no row / min<=0 = void.
  * power: payout multiple (total return per $1) = real_multiplier when every leg hits else 0.
    flex : payout multiple = real_multiplier_flex_tiers[str(hits)] else 0 (tiers are the app's own, read from the app when the slip was placed).
  * any void / push leg: status graded_void, payout NULL (the app re-prices it; excluded from results until the real payout is entered by hand).
  * profit in units per slip = payout - 1 (one unit staked); dollars = units x the app's unit that slate (unit_per_app).
X2 SAVED SLIPS (2026-12-27): a slip saved from an X2_ row (strategy FS_X2_* / track_label "... X2_<SET>_<n>") is settled like the X2 rows
themselves, not from the box score: each SAVED leg (player id, prop, line, side) is resolved through that date's final_slips X2_ rows (legs,
legs_orig, bank) to its nba_research.x2_settle_legs key and priced by final_slips_build.x2_grade_legs with the SAVED legs and structure.
payout = profit + 1 (voids are re-priced by the app rules, status 'graded'). A line that moved (live check) and has no settlement row is settled
by the same research function (settle_month) from the player's stat. A real multiplier the owner typed wins when no leg is void / push.
Pending (retried) while a leg has no settlement row, or is not gradable yet (< 3 days). These slips never enter the old unit ladder (PLACED).

Writes ui_saved_slips.status ('graded' | 'graded_void'), hits, payout, graded_at.  Idempotent: only saved_pending rows are touched.
"""
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

STAT = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes_made": ("fg3m",), "steals": ("stl",), "blocks": ("blk",),
        "turnovers": ("tov",), "stocks": ("stl", "blk"), "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"),
        "reb_ast": ("reb", "ast")}


def _min(v):
    try:
        s = str(v)
        if ":" in s:
            a, b = s.split(":")[:2]
            return float(a) + float(b) / 60.0
        return float(s)
    except Exception:  # noqa: BLE001
        return 0.0


def grade_slip(legs, mode, rm, tiers, box):
    """-> (hits, voids, payout multiple or None, per-leg detail)"""
    hits = voids = 0
    detail = []
    for l in legs:
        pid = str(l.get("mlb_player_id") or l.get("player_id") or "").replace("nba_", "")
        prop, line, side = l.get("canonical_prop_key"), float(l.get("line_value")), (l.get("selected_side") or "").lower()
        r = box.get(pid)
        if r is None or r["min"] <= 0 or prop not in STAT:
            voids += 1
            detail.append((l.get("player_name"), prop, side, line, None, "VOID"))
            continue
        v = sum(r[k] for k in STAT[prop])
        if v == line:
            voids += 1
            detail.append((l.get("player_name"), prop, side, line, v, "PUSH"))
            continue
        hit = (v < line) if side in ("less", "under") else (v > line)
        hits += int(hit)
        detail.append((l.get("player_name"), prop, side, line, v, "HIT" if hit else "MISS"))
    if voids:
        return hits, voids, None, detail
    n = len(legs)
    if (mode or "").lower() == "power":
        mult = float(rm or 0) if hits == n else 0.0
    else:
        mult = float((tiers or {}).get(str(hits), 0) or 0)
    return hits, voids, mult, detail


def box_for(conn, day):
    rows = conn.execute("""SELECT nba_player_id, min, pts, reb, ast, fg3m, stl, blk, tov FROM nba_stats.player_game_log WHERE game_date = %s""", (day,)).fetchall()
    return {str(p): dict(min=_min(m), pts=float(a or 0), reb=float(b or 0), ast=float(c or 0), fg3m=float(d or 0), stl=float(e or 0), blk=float(f or 0), tov=float(g or 0))
            for p, m, a, b, c, d, e, f, g in rows}


def slate_complete(conn, day):
    n = conn.execute("SELECT count(*) FROM nba_calendar.slate_games WHERE game_date = %s", (day,)).fetchone()[0]
    h = conn.execute("SELECT count(DISTINCT game_id) FROM nba_stats.player_game_log WHERE game_date = %s", (day,)).fetchone()[0]
    return n > 0 and h >= n


# ---------------- slips saved from X2_ rows only. Everything above and every other slip: unchanged.
X2_CAND = re.compile(r"\bX2_[A-Za-z0-9]+_\d+\b")
NOT_X2_SQL = "coalesce(strategy, '') !~ '^FS_X2_' AND coalesce(track_label, '') !~ 'X2_[A-Za-z0-9]+_[0-9]'"
X2_WAIT_D = 3      # final_slips_build.X2_PERIOD_WAIT_D: a leg still 'N' is retried this many days, then void


def is_x2(strategy, track_label):
    return str(strategy or "").startswith("FS_X2_") or bool(X2_CAND.search(str(track_label or "")))


def _js(v):
    return (json.loads(v) if isinstance(v, str) else v) or []


def _saved_key(l):
    """saved (as shown) leg -> (player id, prop, line, 'O' / 'U'); None where the leg does not say"""
    p = l.get("mlb_player_id") or l.get("player_id")
    if not p or str(p) == "undefined":
        part = str(l.get("board_row_id") or "").split("~")
        p = part[2] if len(part) > 2 else None
    sd = str(l.get("selected_side") or "").lower()
    side = "U" if sd in ("less", "under", "lower", "u") else "O" if sd in ("more", "over", "higher", "o") else None
    try:
        line = round(float(l.get("line_value")), 2)
    except (TypeError, ValueError):
        line = None
    return str(p or "").replace("nba_", ""), l.get("canonical_prop_key"), line, side


def x2_stored(conn, day, app):
    """(player id, prop) -> [stored legs] of the date's X2_ rows of the app: legs, legs_orig (before a recheck), bank (substitutes)"""
    have = {r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_score' AND table_name='final_slips' "
                                       "AND column_name IN ('bank','legs_orig')").fetchall()}
    cols = ", ".join(c if c in have else "NULL" for c in ("legs_orig", "bank"))
    out = {}
    for row in conn.execute(f"SELECT legs, {cols} FROM nba_score.final_slips WHERE game_date = %s AND app = %s AND substr(cand, 1, 3) = 'X2_' "
                            "ORDER BY cand", (day, app)).fetchall():
        for legs in row:
            for l in _js(legs):
                out.setdefault((str(l.get("pid")).replace("nba_", ""), l.get("prop")), []).append(l)
    return out


def x2_settled(conn, day, app, names):
    cols = {r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' "
                                       "AND table_name='x2_settle_legs'").fetchall()}
    if not cols:
        return {}
    status = "coalesce(combo_status, status)::text" if "combo_status" in cols else "status::text"
    return {(nk, pr, round(float(ln), 2), sd): s for nk, pr, ln, sd, s in conn.execute(
        f"SELECT name_key, prop, line::float8, side::text, {status} FROM nba_research.x2_settle_legs "
        "WHERE game_date = %s AND app = %s AND name_key = ANY(%s)", (day, app, names)).fetchall()}


def x2_settle_line(conn, day, app, nk, prop, line, side, cache):
    """status of a line the settlement table does not hold (the live line moved): the research settlement itself (settle_month: push, DNP,
    first-half exit, period rules) on the player's stat of the date. None while the stat is not graded."""
    rows = conn.execute("SELECT player_id, stat_actual::float8, void_reason FROM nba_research.x2_legs WHERE game_date = %s AND app = %s AND name_key = %s "
                        "AND prop = %s AND void IS NOT NULL", (day, app, nk, prop)).fetchall()
    dnp = next((r for r in rows if r[2] in ("dnp", "game_not_found")), None)
    got = next((r for r in rows if r[1] is not None), None)
    r = dnp or got
    if r is None:
        return None
    pid, act, reason = r[0], None if dnp else float(r[1]), r[2] if dnp else None
    won = None
    if act is not None:
        if abs(act - line) < 1e-6:
            reason = "push"
        else:
            won = int((act > line) == (side == "O"))
    import pandas as pd
    import research_x2_settle as SE
    if "P" not in cache:
        P = SE.load_players(conn).reset_index(drop=True)
        cache.update(P=P, ix=pd.MultiIndex.from_arrays([P.pid.values, P.d.values]), names=SE.name_index(conn))
    L = pd.DataFrame([dict(d=str(day)[:10], app=app, name_key=nk, prop=prop, line=line, side=side,
                           player_id=float("nan") if pid is None else float(pid),
                           won=float("nan") if won is None else float(won), void_reason=reason if reason else float("nan"))])
    return str(SE.settle_month(L, cache["P"], cache["names"], cache["ix"])[0][0])


def x2_typed_multiple(legs, mode, rm, tiers, est, hits):
    """the multiple the owner typed from the app, or None. The screen pre-fills the fields with its estimate: a value counts only when the
    screen marked it as typed (x2_typed) or it differs from that estimate."""
    n = len(legs)
    power = (mode or "").lower() == "power"
    top = rm if power else (tiers or {}).get(str(n))
    typed = any(l.get("x2_typed") for l in legs) or (top is not None and (est is None or abs(float(top) - float(est)) > 0.0015))
    if not typed:
        return None
    if power:
        return None if not rm else (float(rm) if hits == n else 0.0)
    v = (tiers or {}).get(str(hits))
    return None if v is None else float(v)


def grade_x2_slip(conn, day, app, mode, rm, tiers, est, legs, today, cache):
    """-> ('graded', hits, voids, payout multiple) | ('pending', why) | ('unresolved', why)"""
    stored = x2_stored(conn, day, app)
    keys, src = [], []
    for l in legs:
        pid, prop, line, side = _saved_key(l)
        cands = stored.get((pid, prop))
        if not cands or line is None or side is None:
            return "unresolved", f"{l.get('player_name')} {prop}: not in the X2_ rows of the date"
        same = [c for c in cands if round(float(c["line"]), 2) == line and c.get("side") == ("Over" if side == "O" else "Under")]
        keys.append((pid, prop, line, side))
        src.append((same or cands)[0])
    settled = x2_settled(conn, day, app, [c["nk"] for c in src])
    rows, moved = [], False
    for l, c, (_pid, prop, line, side) in zip(legs, src, keys):
        k = (c["nk"], c["x2prop"], line, side)
        if k not in settled:
            if not any(x[0] == c["nk"] and x[1] == c["x2prop"] for x in settled):
                return "pending", f"no x2 settlement row yet for {l.get('player_name')} {prop}"
            s = x2_settle_line(conn, day, app, c["nk"], c["x2prop"], line, side, cache)
            if s is None:
                return "pending", f"{l.get('player_name')} {prop} {line}: stat not graded yet"
            settled[k] = s
        m = c["x2m"]
        stored_line = round(float(c["line"]), 2) == line
        if app in ("sleeper", "fliff") and not stored_line and float(l.get("leg_factor") or 0) > 1:
            m = float(l["leg_factor"])          # decimal leg price of the line he saved
        rows.append(dict(nk=c["nk"], x2prop=c["x2prop"], line=line, side="Over" if side == "O" else "Under", x2team=c.get("x2team"),
                         x2game=c.get("x2game"), x2m=m))
    st = [settled[(r["nk"], r["x2prop"], r["line"], "O" if r["side"] == "Over" else "U")] for r in rows]
    if "N" in st and (today - day).days < X2_WAIT_D:
        return "pending", "a leg is not gradable yet (period data)"
    hits = sum(s == "W" for s in st)
    voids = sum(s in ("V", "T", "N") for s in st)
    if not voids:
        v = x2_typed_multiple(legs, mode, rm, tiers, est, hits)
        if v is not None:
            return "graded", hits, 0, v
    import final_slips_build as FSB
    n = len(rows)
    code = ("F" if (mode or "").lower() != "power" else "P" if app == "prizepicks" else "S") + str(n)
    hits, voids, profit = FSB.x2_grade_legs(app, code, rows, settled)
    return "graded", hits, voids, profit + 1.0


def grade_x2_pending(conn, days, verbose=True, today=None):
    """the X2 saved slips of these days -> (number graded, ids to grade the old way: unresolved full-game slips)"""
    today = today or dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date()
    done, old_way, cache = 0, set(), {}
    for d in days:
        for sid, app, mode, rm, tiers, legs, est, strat, track in conn.execute(
                """SELECT slip_id, source_key, entry_mode, real_multiplier, real_multiplier_flex_tiers, legs_json, estimated_multiplier, strategy, track_label
                   FROM nba_score.ui_saved_slips WHERE slate_date = %s AND status = 'saved_pending' ORDER BY source_key, slip_id""", (d,)).fetchall():
            if not is_x2(strat, track):
                continue
            legs = _js(legs)
            tiers = json.loads(tiers) if isinstance(tiers, str) else tiers
            try:
                with conn.transaction():          # reads only: a failed query must not abort the other slips
                    g = grade_x2_slip(conn, d, app, mode, rm, tiers, est, legs, today, cache)
            except Exception as e:  # noqa: BLE001 - one X2 slip must never stop the others
                print(f"::warning::X2 saved slip #{sid} {d} not graded: {type(e).__name__}: {e}"[:400], flush=True)
                continue
            if g[0] == "unresolved" and all(l.get("canonical_prop_key") in STAT and _saved_key(l)[2] is not None for l in legs):
                old_way.add(sid)
                print(f"::warning::X2 saved slip #{sid} {d}: {g[1]} - full-game legs, graded from the box score", flush=True)
                continue
            if g[0] != "graded":
                if verbose:
                    print(f"placed grade {d} {app:10s} #{sid} X2 pending: {g[1]}", flush=True)
                continue
            _, hits, voids, mult = g
            conn.execute("""UPDATE nba_score.ui_saved_slips SET status = 'graded', hits = %s, payout = %s, graded_at = now() WHERE slip_id = %s""",
                         (hits, mult, sid))
            done += 1
            if verbose:
                print(f"placed grade {d} {app:10s} #{sid} X2 {mode} {hits}/{len(legs)} voids {voids} -> x{mult}", flush=True)
    return done, old_way


def grade_pending(conn, last=None, verbose=True, since="2026-11-24", x2_only=False):
    """grade every saved_pending placed slip on slates <= last (default: yesterday PT) whose slate has complete stored finals"""
    last = last or (dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date() - dt.timedelta(days=1))
    days = [r[0] for r in conn.execute("SELECT DISTINCT slate_date FROM nba_score.ui_saved_slips WHERE status = 'saved_pending' AND slate_date >= %s AND slate_date <= %s ORDER BY 1", (since, last)).fetchall()]
    done, old_way = grade_x2_pending(conn, days, verbose)      # X2 saved slips: settled from the x2 tables, no box-score wait
    for d in days:
        if x2_only and not old_way:
            break
        if not slate_complete(conn, d):
            if verbose:
                print(f"placed grade {d}: stored finals incomplete - slips stay pending", flush=True)
            continue
        box = box_for(conn, d)
        for sid, app, mode, rm, tiers, legs, strat, track in conn.execute("""SELECT slip_id, source_key, entry_mode, real_multiplier, real_multiplier_flex_tiers, legs_json,
                strategy, track_label FROM nba_score.ui_saved_slips WHERE slate_date = %s AND status = 'saved_pending' ORDER BY source_key, slip_id""", (d,)).fetchall():
            if (is_x2(strat, track) or x2_only) and sid not in old_way:
                continue
            legs = legs if isinstance(legs, list) else json.loads(legs)
            tiers = tiers if isinstance(tiers, dict) or tiers is None else json.loads(tiers)
            hits, voids, mult, det = grade_slip(legs, mode, rm, tiers, box)
            conn.execute("""UPDATE nba_score.ui_saved_slips SET status = %s, hits = %s, payout = %s, graded_at = now() WHERE slip_id = %s""",
                         ("graded_void" if voids else "graded", hits, mult, sid))
            done += 1
            if verbose:
                print(f"placed grade {d} {app:10s} #{sid} {mode} {hits}/{len(legs)} voids {voids} -> x{mult}", flush=True)
    return done


# profit in units per slip for the ladder / text: one unit staked per placed slip
# X2 slips are staked at their own X2 dollar ladder (final_slips.stake) and are never mixed into the old unit ladder
PLACED = """SELECT slate_date, (payout - 1) FROM nba_score.ui_saved_slips WHERE source_key = '{ui}' AND status = 'graded' AND payout IS NOT NULL AND """ + NOT_X2_SQL


def main():
    """retry for X2 saved slips only (run after the x2 settlement is written): every other slip keeps its own schedule"""
    import psycopg
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    print(f"X2 saved slips graded: {grade_pending(conn, x2_only=True)}", flush=True)
    conn.commit()


if __name__ == "__main__":
    main()
