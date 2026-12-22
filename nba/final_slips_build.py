"""FINAL SLIPS BUILDER (owner election 2026-12-22 12:48 Bogota: wire the final candidates).
Builds the elected candidate ladders from the LIVE board (nba_score.board_roi, built after the injury reports) and
writes them ONLY to the NEW table nba_score.final_slips. Touches no existing pipeline table. First snapshot per
(game_date, app, cand) wins. Grades after games from nba_stats.player_game_log.
Candidates (research ADDENDUM70/71, evaluator research_final_cands.py):
  UD ladder  U4 > U2 > U3 > U1 (Under.rebounds, Over.points, Over.rebounds, Over.reb_ast; top leg per bucket by hit_rate_est)
  PP         P2 Power 3 top3 Over.oreb (P1 / PO3f share its legs -> dropped by the 2+ shared-players rule)
  Sleeper / Fliff / Betr  derived Power ladders (4 > 3 > 2) on the same buckets, legs must exist on that app's own board
  Derived payouts are UNCONFIRMED (recorded in payout_note).
Env: MODE=snapshot|grade|both  DATE=YYYY-MM-DD  MAXAGEH=6  FORCE=1
"""
import os, json
import psycopg

MODE = os.environ.get("MODE", "both")
UR = "Under.rebounds"; OP = "Over.points"; OR = "Over.rebounds"; ORA = "Over.reb_ast"
UD_LADDER = [("U4", "F4", [UR, OP, OR, ORA]), ("U2", "F3", [UR, OP, OR]), ("U3", "F3", [UR, OP, ORA]), ("U1", "P2", [UR, OP])]
DER_LADDER = [("4", "P4", [UR, OP, OR, ORA]), ("3", "P3", [UR, OP, ORA]), ("2", "P2", [UR, OP])]
DER_APPS = {"sleeper": "SL", "fliff": "FL", "betr": "BT"}
CP, SLB = 1.788, {2: 1.0, 3: 1.0797, 4: 1.102}
BETR = {2: 3.0, 3: 6.0, 4: 10.0}
UFX = {3: (3.25, 1.09), 4: (7.2, 1.5)}
STAT = {"points": lambda r: r[0], "rebounds": lambda r: r[1], "assists": lambda r: r[2], "reb_ast": lambda r: r[1] + r[2],
        "oreb": None}


def ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS nba_score.final_slips(
        game_date date NOT NULL, app text NOT NULL, cand text NOT NULL, structure text NOT NULL, legs jsonb NOT NULL,
        stake double precision NOT NULL DEFAULT 1, payout_note text, board_built_at timestamptz,
        built_at timestamptz NOT NULL DEFAULT now(), status text NOT NULL DEFAULT 'pending', hits int, voids int,
        profit double precision, graded_at timestamptz, PRIMARY KEY (game_date, app, cand))""")


def team_map(conn, d):
    t = {}
    for pid, tid in conn.execute("""select distinct on (replace(player_id,'nba_','')) replace(player_id,'nba_',''), team_id
        from nba_stats.player_game_log where game_date<=%s order by 1, game_date desc""", (d,)):
        t[pid] = tid
    return t


def board(conn, d, app, props):
    rows = conn.execute("""select replace(player_id,'nba_',''), prop, side, line, mult, hit_rate_est from nba_score.board_roi
        where game_date=%s and app=%s and line_type='regular' and prop = ANY(%s) and hit_rate_est is not null
        order by hit_rate_est desc""", (d, app, props)).fetchall()
    b = {}
    for pid, prop, side, line, mult, hre in rows:
        b.setdefault(f"{side}.{prop}", []).append(dict(pid=pid, prop=prop, side=side, line=float(line),
                                                       mult=None if mult is None else float(mult), hre=float(hre)))
    return b


def pick(buckets, bks, team, allowed=None, k=1):
    legs, ts, ps = [], set(), set()
    for b in bks:
        got = 0
        for c in buckets.get(b, []):
            if allowed is not None and (c["pid"], c["prop"], c["side"]) not in allowed: continue
            t = team.get(c["pid"])
            if t is None or t in ts or c["pid"] in ps: continue
            legs.append(dict(c, team=t)); ts.add(t); ps.add(c["pid"]); got += 1
            if got == k: break
        if got < k: return None
    return legs


def snapshot(conn):
    d = os.environ.get("DATE") or str(conn.execute("select max(game_date) from nba_score.board_roi").fetchone()[0])
    bt = conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
    if bt is None: print(f"FINAL|{d}|no board"); return
    age = conn.execute("select extract(epoch from (now()-%s))/3600", (bt,)).fetchone()[0]
    if age > float(os.environ.get("MAXAGEH", "6")) and not os.environ.get("FORCE"):
        print(f"FINAL|{d}|board stale age_h={age:.1f}"); return
    team = team_map(conn, d)
    props = ["points", "rebounds", "reb_ast", "oreb"]
    out = []
    ud = board(conn, d, "underdog", props)
    for cand, st, bks in UD_LADDER:
        legs = pick(ud, bks, team)
        if legs: out.append(("underdog", cand, st, legs, "UD real modifier at placement")); break
    # UD volume tier (approximates research WF .58 N6): hit_rate_est >= VTHR, Flex 4, <=VN slips, slips share <=1 player, player cap 2
    vthr = float(os.environ.get("VTHR", "0.52")); vn = int(os.environ.get("VN", "6"))
    vrows = conn.execute("""select replace(player_id,'nba_',''), prop, side, line, mult, hit_rate_est from nba_score.board_roi
        where game_date=%s and app='underdog' and line_type='regular' and prop = ANY(%s) and hit_rate_est>=%s
        order by hit_rate_est desc""", (d, ["points","rebounds","assists","threes_made","pra","pts_reb","pts_ast","reb_ast","stocks"], vthr)).fetchall()
    vc = [dict(pid=r[0], prop=r[1], side=r[2], line=float(r[3]), mult=None if r[4] is None else float(r[4]), hre=float(r[5]), team=team.get(r[0])) for r in vrows]
    used = [{l["pid"] for l in o[3]} for o in out if o[0] == "underdog"]
    pc = {}
    for k in range(1, vn + 1):
        cur, ts, ps = [], set(), set()
        for c in vc:
            if len(cur) == 4: break
            if c["team"] is None or c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= 2: continue
            if any(len((ps | {c["pid"]}) & u) >= 2 for u in used): continue
            cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
        if len(cur) < 4: break
        used.append(ps)
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
        out.append(("underdog", f"UV{k}", "F4", cur, f"volume tier raw thr>={vthr} (approximation of research WF .54 N20 about +19%); TRACK-ONLY until 20 graded days"))
    pp = board(conn, d, "prizepicks", ["oreb"])
    legs = pick(pp, ["Over.oreb"], team, k=3)
    if legs: out.append(("prizepicks", "P2", "P3", legs, "PP published Power 3 = 6x; P1/PO3f dropped (share legs)"))
    for app, tag in DER_APPS.items():
        ab = board(conn, d, app, props)
        allowed = {(c["pid"], c["prop"], c["side"]) for v in ab.values() for c in v} if ab else None
        for sz, st, bks in DER_LADDER:
            legs = pick(ud, bks, team, allowed=allowed)
            if legs:
                if ab:
                    own = {(c["pid"], c["prop"], c["side"]): c for v in ab.values() for c in v}
                    legs = [dict(l, line=own[(l["pid"], l["prop"], l["side"])]["line"]) for l in legs]
                out.append((app, f"{tag}{sz}", st, legs, "UNCONFIRMED derived payout; legs ranked on UD, lines from app board")); break
    n = 0
    for app, cand, st, legs, note in out:
        cur = conn.execute("""insert into nba_score.final_slips(game_date,app,cand,structure,legs,payout_note,board_built_at)
            values(%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""", (d, app, cand, st, json.dumps(legs), note, bt))
        n += cur.rowcount
        print(f"FINAL|{d}|{app}|{cand}|{st}|logged={cur.rowcount}|" + ",".join(f"{l['side']}.{l['prop']}:{l['pid']}@{l['line']}" for l in legs))
    print(f"FINAL|{d}|inserted={n}|board_built={bt}")


def pay(app, st, hits, mm):
    M = int(st[1]); kind = st[0]
    if app == "underdog":
        if kind == "P": return 3.5 * mm if hits == M else 0.0
        t = UFX[M]; k = M - hits
        return t[k] * mm if k < len(t) else 0.0
    if app == "prizepicks": return {3: 6.0}[M] if hits == M else 0.0
    if hits != M: return 0.0
    return CP ** M * (SLB[M] if app == "sleeper" else 1.0) if app in ("sleeper", "fliff") else BETR[M]


def grade(conn):
    pend = conn.execute("""select game_date, app, cand, structure, legs from nba_score.final_slips where status='pending'
        and game_date < (now() at time zone 'America/Los_Angeles')::date order by 1""").fetchall()
    for d, app, cand, st, legs in pend:
        hits = voids = 0; ok = True; mm = 1.0
        for lg in legs:
            r = conn.execute("""select pts,reb,ast,oreb,fg3m,stl,blk from nba_stats.player_game_log
                where replace(player_id,'nba_','')=%s and game_date=%s""", (lg["pid"], d)).fetchone()
            if r is None:
                voids += 1; continue
            v = {"points": r[0], "rebounds": r[1], "assists": r[2], "reb_ast": (r[1] or 0) + (r[2] or 0), "oreb": r[3],
                 "threes_made": r[4], "pra": (r[0] or 0) + (r[1] or 0) + (r[2] or 0), "pts_reb": (r[0] or 0) + (r[1] or 0),
                 "pts_ast": (r[0] or 0) + (r[2] or 0), "stocks": (r[5] or 0) + (r[6] or 0)}.get(lg["prop"])
            if v is None: ok = False; break
            if v == lg["line"]: voids += 1; continue
            win = v > lg["line"] if lg["side"] == "Over" else v < lg["line"]
            hits += 1 if win else 0
            if app == "underdog" and win and lg.get("mult"): mm *= lg["mult"] / 1.7857
        if not ok:
            conn.execute("update nba_score.final_slips set status='void_review' where game_date=%s and app=%s and cand=%s", (d, app, cand)); continue
        if voids:
            conn.execute("update nba_score.final_slips set status='void_review',hits=%s,voids=%s where game_date=%s and app=%s and cand=%s", (hits, voids, d, app, cand))
            print(f"FINAL|grade|{d}|{app}|{cand}|void_review hits={hits} voids={voids}"); continue
        p = pay(app, st, hits, mm) - 1.0
        conn.execute("""update nba_score.final_slips set status='graded',hits=%s,voids=0,profit=%s,graded_at=now()
            where game_date=%s and app=%s and cand=%s""", (hits, p, d, app, cand))
        print(f"FINAL|grade|{d}|{app}|{cand}|{st}|hits={hits}|profit={p:+.2f}")


if __name__ == "__main__":
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    ensure(conn)
    if MODE in ("snapshot", "both"): snapshot(conn)
    if MODE in ("grade", "both"): grade(conn)
