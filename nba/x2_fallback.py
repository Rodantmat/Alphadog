#!/usr/bin/env python3
"""X2 leg fallback (nba/research/X2_FALLBACK10_R1.md) for the X2_ rows of nba_score.final_slips. NBA only.
Called by final_slips_recheck.py; rows that are not X2_ never reach this file.

Plan per set (one table, PLAN below):
  a gone leg is replaced by the next leg of the slip's own bank (stored by the publisher in final_slips.bank): a player not used in that
  set's slips that day, a different game and team from every remaining leg, itself not gone.
  Not enough substitutes (owner: whichever of sub / shrink / drop has the best ROI, numbers of FALLBACK10):
    UD Flex-4: one gone, none -> 3-pick Flex; two gone, one -> 3-pick Flex; two gone, none -> 2-pick standard.
    PP 3-Power: one gone, none -> 2-pick Power; two gone, one -> 2-pick Power.
    PP 4-Flex: one gone, none -> 3-pick Power; two gone -> one substitute + 3-pick Power (even when two substitutes exist).
  Otherwise the slip is dropped (never a single). A slip changed by an earlier recheck follows the same rules from where it stands: a UVF4
  already at 3-Flex with one more gone and no substitute -> 2-pick standard; a PP4F that already holds a substitute gets no second one.
  Also (owner rule 10-21, same as the owner screen): a substitute is never the other side of a player in any X2_ slip of the day.
  A dropped slip keeps its row: status 'dropped', payout_note 'DROPPED/...'.
A leg whose line is merely different but kept by the plan is NEVER rewritten: it is graded at the published line.
The database is only changed while every leg of the slip is still at least 8 minutes from its tip (the recheck's own T gate): a slip with a
started game is frozen here (the owner screen handles what he still has to place)."""
import collections
import datetime
import json
import re

import final_slips_build as B

PLAN = {  # set -> rules. shrink: (legs now, gone, substitutes found) -> new structure letter (F flex, P power, S standard)
    "UV2": {"shrink": {}},
    "UVF4": {"shrink": {(4, 1, 0): "F", (4, 2, 1): "F", (4, 2, 0): "S", (3, 1, 0): "S"}},
    "F2": {"shrink": {}},
    "F3": {"shrink": {}},
    "PP3P": {"shrink": {(3, 1, 0): "P", (3, 2, 1): "P"}},
    "PP4F": {"shrink": {(4, 1, 0): "P", (4, 2, 1): "P"}, "one_sub_when_two_gone": True},
    "S1": {"shrink": {}},
}
BOARD_APP = {"underdog": "underdog", "sleeper": "sleeper"}
UTC = datetime.timezone.utc


def set_of(cand):
    m = re.match(r"^X2_([A-Z0-9]+)_\d+$", cand)
    return m.group(1) if m else None


def differs(c, legs):
    """c fits next to legs: other player, team and game (all known)."""
    if c.get("x2gm") is None or c.get("team") is None:
        return False
    return all(str(c["pid"]) != str(l["pid"]) and str(c["team"]) != str(l["team"]) and c["x2gm"] != l.get("x2gm") for l in legs)


def plan(set_name, structure, legs, gone, bank, used=(), usable=lambda c: True, subbed=0):
    """legs: stored legs; gone: {leg index: reason}; bank: ranked legs; used: pids in the set's other slips of the day; subbed: substitutes from an earlier change that stay in the slip.
    -> dict(action keep|sub|shrink|drop, legs, structure, subs [(index, new leg)], removed [index])."""
    rule = PLAN[set_name]
    keep = dict(action="keep", legs=list(legs), structure=structure, subs=[], removed=[])
    idx = sorted(gone)
    if not idx:
        return keep
    remain = [l for i, l in enumerate(legs) if i not in gone]
    want = len(idx)
    if len(legs) == 4 and len(idx) == 2 and rule.get("one_sub_when_two_gone"):
        want = 1
    if len(legs) == 4 and subbed and rule.get("one_sub_when_two_gone"):
        want = 0                                      # the slip already holds its one substitute
    taken, subs = {str(p) for p in used} | {str(l["pid"]) for l in legs}, []
    for c in bank:
        if len(subs) == want:
            break
        if str(c["pid"]) in taken or not differs(c, remain + subs) or not usable(c):
            continue
        subs.append(c); taken.add(str(c["pid"]))
    k, s = len(idx), len(subs)
    removed = idx[s:]
    new = list(legs)
    for i, c in zip(idx, subs):
        new[i] = c
    new = [l for i, l in enumerate(new) if i not in removed]
    pairs = list(zip(idx, subs))
    if s == k and len(new) >= 2:
        return dict(action="sub", legs=new, structure=structure, subs=pairs, removed=[])
    letter = rule["shrink"].get((len(legs), k, s))
    if letter and len(new) >= 2:
        return dict(action="shrink", legs=new, structure=f"{letter}{len(new)}", subs=pairs, removed=removed)
    return dict(action="drop", legs=list(legs), structure=structure, subs=[], removed=idx)


# ------------------------------------------------------------------ why a leg is gone
def line_verdict(app, side, line, main_lines, all_lines):
    """boards of Underdog / Sleeper: main_lines / all_lines = lines now offered for the player, market and side."""
    if any(abs(x - line) < 1e-9 for x in all_lines):
        return None                                                   # still offered: a multiplier move is kept
    pool = main_lines or all_lines
    if not pool:
        return "gone"
    best = min(pool) if side == "Over" else max(pool)
    worse = best - line if side == "Over" else line - best
    if worse <= 0:
        return None                                                   # better line
    if app == "sleeper" and worse <= 1 + 1e-9:
        return None
    return "worse_line"


def pp_verdict(side, line, rows):
    """rows: [(line, odds)] of the player's stat in the newer PrizePicks run."""
    std = [x for x, o in rows if o == "standard"]
    at = {o for x, o in rows if abs(x - line) < 1e-9}
    if "standard" in at:
        return None
    worse = None
    if std:
        best = min(std) if side == "Over" else max(std)
        worse = best - line if side == "Over" else line - best
        if worse <= 0.5 + 1e-9:
            return None                                               # better, or worse by 0.5
    if "demon" in at:
        return None if side == "Over" else "demon"                    # a demon takes More only
    if "goblin" in at:
        return "goblin"                                               # multiplier unknown: cannot be shown to be still positive
    if not rows:
        return "gone"
    return "worse_line" if std else "gone"


class Facts:
    """everything known at `asof` about the legs of one date. Line checks use only a board NEWER than the leg's own, and call a leg
    'gone' only when that board covers the leg's game and market (otherwise: unknown, leg kept)."""

    def __init__(self, conn, d, now, asof, status):
        self.conn, self.d, self.now, self.asof, self.status = conn, d, now, asof, status
        self.tips, self.matchup = {}, {}
        for g, h, a, ht, at, ts in conn.execute("SELECT game_id, home_team_id, away_team_id, home_team_tricode, away_team_tricode, "
                                                "game_datetime_utc FROM nba_calendar.games WHERE game_date=%s", (d,)).fetchall():
            for team, ab in ((h, ht), (a, at)):
                self.tips[str(team)] = ts
                self.matchup[str(team)] = (f"{at}@{ht}", ab)
        self.names = B.names_map(conn)
        self.flags = B.ud_flags(conn, d)
        self._board, self._pp, self._fliff = {}, None, None

    def started(self, leg, lead=0):
        ts = self.tips.get(str(leg.get("team")))
        return ts is not None and (ts - self.now).total_seconds() < lead * 60

    @staticmethod
    def leg_ts(leg, built):
        v = leg.get("x2ts")
        if v:
            t = datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            return t if t.tzinfo else t.replace(tzinfo=UTC)
        return built

    def board(self, app):
        if app not in self._board:
            ts = self.conn.execute("SELECT max(snapshot_ts) FROM nba_market.board_snapshots WHERE game_date=%s AND bookmaker=%s AND "
                                   "snapshot_ts<=%s", (self.d, BOARD_APP[app], self.asof)).fetchone()[0]
            rows, cover = collections.defaultdict(list), set()
            if ts is not None:
                for p, mk, sd, ln, ev in self.conn.execute(
                        "SELECT player, market_key, side, line::float8, event_id FROM nba_market.board_snapshots WHERE game_date=%s AND "
                        "bookmaker=%s AND snapshot_ts=%s AND line IS NOT NULL", (self.d, BOARD_APP[app], ts)).fetchall():
                    base = str(mk).replace("_alternate", "")
                    rows[(B.norm(p), base, sd)].append((ln, str(mk).endswith("_alternate")))
                    cover.add((ev, base))
            self._board[app] = (ts, rows, cover)
        return self._board[app]

    def line_reason(self, app, leg, built):
        side, line, name = leg["side"], float(leg["line"]), self.names.get(str(leg["pid"])) or leg.get("player")
        since = self.leg_ts(leg, built)
        if app in BOARD_APP:
            ts, rows, cover = self.board(app)
            mk = B.PROP2MKT.get(leg["prop"])
            if ts is None or mk is None or (since is not None and ts <= since):
                return None
            got = rows.get((B.norm(name), mk, side), [])
            if not got and (leg.get("event_id"), mk) not in cover:
                return None
            return line_verdict(app, side, line, [x for x, alt in got if not alt], [x for x, _ in got])
        if app == "prizepicks":
            if self._pp is None:
                self._pp = B.pp_run(self.conn, self.asof if isinstance(self.asof, datetime.datetime)
                                    else datetime.datetime.fromisoformat(str(self.asof)))
            run, rf = self._pp
            m = B.PP_TS.search(rf or "")
            if not m or (since is not None and datetime.datetime(*[int(x) for x in m.groups()], tzinfo=UTC) <= since):
                return None
            key = (B.norm(name), leg["prop"])
            if key not in run and not any(k[0] == key[0] for k in run):      # the player is nowhere on this run: covered only if his game is
                ab = self.matchup.get(str(leg.get("team")), (None, None))[1]
                n = self.conn.execute("SELECT count(*) FROM nba_market.pp_board_row WHERE run_file=%s AND team=%s", (rf, ab)).fetchone()[0]
                return "gone" if n else None
            return pp_verdict(side, line, [(x, o) for x, o, _g in run.get(key, [])])
        if app == "fliff":
            if self._fliff is None:
                ts = self.conn.execute("SELECT max(snapshot_ts) FROM nba_market.fliff_pickem_board WHERE game_date=%s AND snapshot_ts<=%s",
                                       (self.d, self.asof)).fetchone()[0]
                rows, cover = collections.defaultdict(list), set()
                if ts is not None:
                    for p, pr, ln, ot, mu in self.conn.execute(
                            "SELECT player, prop, line::float8, option_type, matchup FROM nba_market.fliff_pickem_board WHERE game_date=%s "
                            "AND snapshot_ts=%s", (self.d, ts)).fetchall():
                        rows[(B.norm(p), pr, "Over" if ot == 0 else "Under")].append(ln)
                        cover.add((mu, pr))
                self._fliff = (ts, rows, cover)
            ts, rows, cover = self._fliff
            if ts is None or (since is not None and ts <= since):
                return None
            got = rows.get((B.norm(name), leg["prop"], side), [])
            if not got:
                return "gone" if (self.matchup.get(str(leg.get("team")), (None,))[0], leg["prop"]) in cover else None
            if any(abs(x - line) < 1e-9 for x in got):
                return None
            best = min(got) if side == "Over" else max(got)
            return None if (best - line if side == "Over" else line - best) <= 0 else "worse_line"
        return None

    def reason(self, app, set_name, leg, built, lead=0):
        """why this leg is gone ('' = still good). lead: minutes before tip a game counts as too late (0 = started)."""
        if self.started(leg, lead):
            return "started"
        if (self.status(str(leg["pid"])) or "").lower() in ("out", "doubtful"):
            return "out"
        if app == "underdog":
            f = B.ud_reason(self.flags, self.names.get(str(leg["pid"])), leg["prop"], leg["line"])
            if f == "hide" or (f == "prediction" and set_name == "UVF4"):
                return f
        return self.line_reason(app, leg, built) or ""


# ------------------------------------------------------------------ the recheck branch
def process(conn, tbl, d, asof, now, Tfor, status, dry):
    """rows: pending X2_ rows of the date. Returns the number of slips changed or dropped."""
    has_bank = conn.execute("SELECT 1 FROM information_schema.columns WHERE table_schema=%s AND table_name=%s AND column_name='bank'",
                            tuple(tbl.split("."))).fetchone() is not None
    have = {r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s",
                                       tuple(tbl.split("."))).fetchall()}
    cols = (("bank" if has_bank else "null") + ", " + ("recheck" if "recheck" in have else "null") + ", "
            + ("legs_orig" if "legs_orig" in have else "null"))
    rows = conn.execute(f"SELECT app, cand, structure, legs, payout_note, board_built_at, {cols} FROM {tbl} WHERE game_date=%s AND "
                        "status='pending' AND left(cand,3)='X2_' ORDER BY app, cand", (d,)).fetchall()
    slips = [dict(app=a, cand=c, st=s, legs=l, note=n, built=b, bank=bk, rc=rc if isinstance(rc, list) else [], orig=lo, set=set_of(c))
             for a, c, s, l, n, b, bk, rc, lo in rows]
    if not slips:
        return 0
    for s in slips:
        s["T"] = Tfor(s) if s["set"] in PLAN else None
    todo = [s for s in slips if s["T"] is not None]
    print(f"RECHECK|x2|{d}|slips={len(slips)}|to_process={len(todo)}")
    if not todo:
        return 0
    facts = Facts(conn, d, now, asof, status)
    # players used by each set's slips of the day, dropped ones included (their legs were used)
    used = collections.defaultdict(set)
    sides = collections.defaultdict(set)        # pid -> sides bet in any X2_ slip of the day
    for app, cand, legs in conn.execute(f"SELECT app, cand, legs FROM {tbl} WHERE game_date=%s AND left(cand,3)='X2_'", (d,)).fetchall():
        used[(app, set_of(cand))] |= {str(l["pid"]) for l in legs}
        for l in legs:
            sides[str(l["pid"])].add(l.get("side"))
    changed = 0
    for s in todo:
        app, name = s["app"], s["set"]
        gone = {i: r for i, l in enumerate(s["legs"]) if (r := facts.reason(app, name, l, s["built"]))}
        if any(r == "started" for r in gone.values()):
            print(f"RECHECK|x2|{d}|{s['cand']}|a game has started: row frozen"); continue
        if gone and s["bank"] is None:
            print(f"RECHECK|x2|{d}|{s['cand']}|gone={gone}|NO BANK STORED: flag only, row unchanged")
            p = dict(action="keep", legs=s["legs"], structure=s["st"], subs=[], removed=[])
        else:
            orig = {str(l["pid"]) for l in (s["orig"] or s["legs"])}
            p = plan(name, s["st"], s["legs"], gone, s["bank"] or [], used[(app, name)],
                     usable=lambda c: not (sides.get(str(c["pid"]), set()) - {c.get("side")}) and not facts.reason(app, name, c, s["built"], lead=8),
                     subbed=sum(str(l["pid"]) not in orig for i, l in enumerate(s["legs"]) if i not in gone))
        for _i, c in p["subs"]:
            used[(app, name)].add(str(c["pid"]))
            sides[str(c["pid"])].add(c.get("side"))
        log = [dict(leg=i, old=s["legs"][i]["pid"], reason=r, new=next((c["pid"] for j, c in p["subs"] if j == i), None)) for i, r in gone.items()]
        print(f"RECHECK|x2|{d}|{s['cand']}|T={s['T']}|{p['action']}|{p['structure']}|{json.dumps(log, default=str)}")
        changed += p["action"] != "keep"
        if dry:
            continue
        rc = json.dumps(s["rc"] + [dict(ts=str(asof), T=s["T"], action=p["action"], changes=log)])
        key = (d, app, s["cand"])
        if p["action"] == "keep":
            conn.execute(f"UPDATE {tbl} SET recheck=%s WHERE game_date=%s AND app=%s AND cand=%s AND status='pending'", (rc, *key))
        elif p["action"] == "drop":
            note = "DROPPED/" + str(s["note"] or "")
            conn.execute(f"UPDATE {tbl} SET status='dropped', payout_note=%s, recheck=%s WHERE game_date=%s AND app=%s AND cand=%s "
                         "AND status='pending'", (note, rc, *key))
        else:
            note = str(s["note"] or "") + (f" shrunk={p['structure']}" if p["structure"] != s["st"] else "")
            conn.execute(f"UPDATE {tbl} SET legs_orig=coalesce(legs_orig, legs), legs=%s, structure=%s, payout_note=%s, recheck=%s "
                         "WHERE game_date=%s AND app=%s AND cand=%s AND status='pending'",
                         (json.dumps(p["legs"]), p["structure"], note, rc, *key))
    return changed
