"""SHADOW TRACKER (additive, owner-approved 2026-12-19 15:00 Bogota).
Logs fixed Underdog compositions from the LIVE board (nba_score.board_roi) BEFORE games, then grades them from
nba_stats.player_game_log AFTER games. Writes ONLY to nba_research.shadow_slips (new table). Reads production
tables read-only. First snapshot per (game_date, comp) wins (forward integrity). No slips are placed.
Env: MODE=snapshot|grade|both  DATE=YYYY-MM-DD (snapshot date; default max board_roi date)  MAXAGEH=6 (board must be fresher)
"""
import os, json, datetime as dt
import psycopg

MODE = os.environ.get("MODE", "both")
RANK = "hit_rate_est"
# composition registry: name -> (structure, ordered buckets)
COMPS = {
    "UD_PAIR_P2":  ("P2", ["Under.rebounds", "Over.points"]),
    "UD_F3_REB":   ("F3", ["Under.rebounds", "Over.points", "Over.rebounds"]),
    "UD_F3_RA":    ("F3", ["Under.rebounds", "Over.points", "Over.reb_ast"]),
    "UD_F4_CORE":  ("F4", ["Under.rebounds", "Over.points", "Over.rebounds", "Over.reb_ast"]),
    "UD_F4_PRA":   ("F4", ["Under.rebounds", "Over.pra", "Over.points", "Over.rebounds"]),
    "UD_F4_STK":   ("F4", ["Under.rebounds", "Under.stocks", "Over.points", "Over.reb_ast"]),
}
STAT = {
    "points": lambda r: r["pts"], "rebounds": lambda r: r["reb"], "assists": lambda r: r["ast"],
    "threes_made": lambda r: r["fg3m"], "steals": lambda r: r["stl"], "blocks": lambda r: r["blk"],
    "turnovers": lambda r: r["tov"], "pra": lambda r: r["pts"] + r["reb"] + r["ast"],
    "pts_reb": lambda r: r["pts"] + r["reb"], "pts_ast": lambda r: r["pts"] + r["ast"],
    "reb_ast": lambda r: r["reb"] + r["ast"], "stocks": lambda r: r["stl"] + r["blk"],
}
PWR2 = 3.5
UFX = {3: (3.25, 1.09), 4: (7.2, 1.5)}  # all hit, one miss (3/4 conservative 1.5; quoted 1.64 at modifier 1.0)
CP, SLB = 1.788, {2: 1.0, 3: 1.0797, 4: 1.102}
FLX = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}}


def ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS nba_research.shadow_slips(
        game_date date NOT NULL, comp text NOT NULL, structure text NOT NULL, legs jsonb NOT NULL,
        board_built_at timestamptz, snapshot_at timestamptz NOT NULL DEFAULT now(),
        status text NOT NULL DEFAULT 'pending', hits int, voids int, profit_ud double precision,
        profit_derived jsonb, graded_at timestamptz, PRIMARY KEY (game_date, comp))""")


def snapshot(conn):
    d = os.environ.get("DATE")
    if not d:
        d = str(conn.execute("select max(game_date) from nba_score.board_roi").fetchone()[0])
    maxage = float(os.environ.get("MAXAGEH", "6"))
    bt = conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
    if bt is None:
        print(f"SHADOW|snapshot|{d}|no board"); return
    age = conn.execute("select extract(epoch from (now()-%s))/3600", (bt,)).fetchone()[0]
    if age > maxage and not os.environ.get("FORCE"):
        print(f"SHADOW|snapshot|{d}|board stale age_h={age:.1f} built={bt} (set FORCE=1 for tests)"); return
    props = sorted({b.split(".")[1] for _, bs in COMPS.values() for b in bs})
    rows = conn.execute("""select replace(player_id,'nba_',''), prop, side, line, mult, hit_rate_est, roi
        from nba_score.board_roi where game_date=%s and app='underdog' and line_type='regular'
        and prop = ANY(%s) and hit_rate_est is not null order by hit_rate_est desc""", (d, props)).fetchall()
    team = {}
    for pid, tid in conn.execute("""select distinct on (replace(player_id,'nba_','')) replace(player_id,'nba_',''), team_id
        from nba_stats.player_game_log where game_date<=%s order by 1, game_date desc""", (d,)):
        team[pid] = tid
    best = {}
    for pid, prop, side, line, mult, hre, roi in rows:
        best.setdefault(f"{side}.{prop}", []).append(dict(pid=pid, prop=prop, side=side, line=float(line), mult=None if mult is None else float(mult), hre=float(hre), roi=None if roi is None else float(roi), team=team.get(pid)))
    n = 0
    for name, (st, bks) in COMPS.items():
        legs, ts, ps = [], set(), set()
        for b in bks:
            # best leg of the bucket not violating distinct team/player (mirrors research choose())
            pick = next((c for c in best.get(b, []) if c["team"] is not None and c["team"] not in ts and c["pid"] not in ps), None)
            if pick is None: legs = None; break
            ts.add(pick["team"]); ps.add(pick["pid"]); legs.append(pick)
        if legs is None:
            print(f"SHADOW|snapshot|{d}|{name}|no composition"); continue
        cur = conn.execute("""insert into nba_research.shadow_slips(game_date,comp,structure,legs,board_built_at)
            values(%s,%s,%s,%s,%s) on conflict do nothing""", (d, name, st, json.dumps(legs), bt))
        n += cur.rowcount
        print(f"SHADOW|snapshot|{d}|{name}|{st}|logged={cur.rowcount}|legs=" + ",".join(f"{l['side']}.{l['prop']}:{l['pid']}@{l['line']}" for l in legs))
    print(f"SHADOW|snapshot|{d}|inserted={n}|board_built={bt}")


def payout_ud(st, hits, mm):
    M = int(st[1])
    if st[0] == "P": return PWR2 if hits == M else 0.0
    t = UFX[M]; k = M - hits
    return t[k] if k < len(t) else 0.0


def payout_der(app, st, hits):
    M = int(st[1])
    if st[0] == "P":
        if hits != M: return 0.0
        return CP ** M * (SLB[M] if app == "sleeper" else 1.0) if app in ("sleeper", "fliff") else {2: 3.0, 3: 6.0, 4: 10.0}[M]
    return FLX.get(M, {}).get(hits, 0.0)


def grade(conn):
    pend = conn.execute("select game_date, comp, structure, legs from nba_research.shadow_slips where status='pending' and game_date < (now() at time zone 'America/Los_Angeles')::date order by 1").fetchall()
    for d, comp, st, legs in pend:
        res, hits, voids, ok = [], 0, 0, True
        for lg in legs:
            r = conn.execute("""select pts,reb,ast,fg3m,stl,blk,tov,min from nba_stats.player_game_log
                where replace(player_id,'nba_','')=%s and game_date=%s""", (lg["pid"], d)).fetchone()
            if r is None:
                ok = False; break  # game log not loaded yet; retry later
            row = dict(zip(["pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "min"], r))
            if not row["min"]: res.append("void"); voids += 1; continue
            v = STAT[lg["prop"]](row)
            if v == lg["line"]: res.append("push"); voids += 1; continue
            hit = (v > lg["line"]) if lg["side"] == "Over" else (v < lg["line"])
            res.append("hit" if hit else "miss"); hits += int(hit)
        if not ok: continue
        if voids:
            conn.execute("update nba_research.shadow_slips set status='void_review', hits=%s, voids=%s, graded_at=now() where game_date=%s and comp=%s", (hits, voids, d, comp))
            print(f"SHADOW|grade|{d}|{comp}|void_review|{res}"); continue
        mm = 1.0
        for l in legs: mm *= (l["mult"] / 1.7857) if l["mult"] else 1.0
        pu = payout_ud(st, hits, mm) * (mm if hits > 0 and st[0] == "P" else 1.0) - 1.0
        pdv = {a: payout_der(a, st, hits) - 1.0 for a in ("fliff", "sleeper", "betr")}
        conn.execute("update nba_research.shadow_slips set status='graded', hits=%s, voids=0, profit_ud=%s, profit_derived=%s, graded_at=now() where game_date=%s and comp=%s",
                     (hits, pu, json.dumps(pdv), d, comp))
        print(f"SHADOW|grade|{d}|{comp}|{st}|hits={hits}|ud={pu:+.2f}|{res}")
    s = conn.execute("""select comp, count(*) filter (where status='graded'), sum(profit_ud), count(*) filter (where status='pending') from nba_research.shadow_slips group by 1 order by 1""").fetchall()
    for c, n, p, pe in s: print(f"SHADOW|summary|{c}|graded={n}|profit_ud={p}|pending={pe}")


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    ensure(conn)
    if MODE in ("snapshot", "both"): snapshot(conn)
    if MODE in ("grade", "both"): grade(conn)


if __name__ == "__main__":
    main()
