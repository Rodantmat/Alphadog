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
Writes ui_saved_slips.status ('graded' | 'graded_void'), hits, payout, graded_at.  Idempotent: only saved_pending rows are touched.
"""
import datetime as dt
import json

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


def grade_pending(conn, last=None, verbose=True, since="2026-11-24"):
    """grade every saved_pending placed slip on slates <= last (default: yesterday PT) whose slate has complete stored finals"""
    last = last or (dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date() - dt.timedelta(days=1))
    days = [r[0] for r in conn.execute("SELECT DISTINCT slate_date FROM nba_score.ui_saved_slips WHERE status = 'saved_pending' AND slate_date >= %s AND slate_date <= %s ORDER BY 1", (since, last)).fetchall()]
    done = 0
    for d in days:
        if not slate_complete(conn, d):
            if verbose:
                print(f"placed grade {d}: stored finals incomplete - slips stay pending", flush=True)
            continue
        box = box_for(conn, d)
        for sid, app, mode, rm, tiers, legs in conn.execute("""SELECT slip_id, source_key, entry_mode, real_multiplier, real_multiplier_flex_tiers, legs_json
                                                               FROM nba_score.ui_saved_slips WHERE slate_date = %s AND status = 'saved_pending' ORDER BY source_key, slip_id""", (d,)).fetchall():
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
PLACED = """SELECT slate_date, (payout - 1) FROM nba_score.ui_saved_slips WHERE source_key = '{ui}' AND status = 'graded' AND payout IS NOT NULL"""
