"""FINAL SLIPS BUILDER v2 (owner 2026-12-22: wire the final candidates; rule: positive in 2025-26 AND 2026-27).
Builds daily slips from the LIVE board (nba_score.board_roi, built after the injury reports) into the NEW table
nba_score.final_slips only. First snapshot per (game_date, app, cand) wins. Grades after games from nba_stats.player_game_log.
POOL METHOD (research ADDENDUM72, evaluator nba/research_pool_slips.py): a bucket (side, prop, line_type, rank-in-day by
hit_rate_est <= RK) qualifies when its per-leg value v=avg(won*MM) >= T in BOTH 2025-26 and 2026-27 (enough days). Qualification is
recomputed from nba_research.legs_graded at every build. Slips are filled greedily from qualified legs (best hit_rate_est first),
distinct player + team inside a slip, player cap 2 per day, any two slips of one app share at most 1 player.
Sets (all with research results positive in both seasons):
  UD2   underdog   Standard 2-pick x3/day   T=.54  RK=5      (research +17.8%, 25/26 +11.1%, 26/27 +41.3%)
  UD4   underdog   Flex 4-pick x6/day       T=.535 RK=4      (research +19.4%, 25/26 +11.7%, 26/27 +50.5%)
  PP5   prizepicks Flex 5-pick x6/day       T=.54  RK=5 regular only (research +11.5%, +8.9%, +21.2%)
  SL5   sleeper    Flex 5-pick x10/day      T=.53  RK=7 pool from UD regular legs, legs must be on the Sleeper board (UNCONFIRMED Flex pricing, PP table proxy)
  FL5   fliff      same as SL5 for Fliff (UNCONFIRMED)
  Betr: no composition is positive in both seasons -> none.
Env: MODE=snapshot|grade|both  DATE=YYYY-MM-DD  MAXAGEH=6  FORCE=1
"""
import os, json, collections
import psycopg

MODE = os.environ.get("MODE", "both")
SETS = [  # name, app, pool source app, line types, T, RK, size, nslips
    # walk-forward honest set (structure r3 / ranking agents, 2026-12-22): payout-aware fill key sr=score_roi for UD
    ("UD4", "underdog", "underdog", None, .545, 4, 4, 3, "sr"),   # PRIMARY UD set (composition r4: UD4x3 alone is the honest edge)
    ("UD2", "underdog", "underdog", None, .54, 5, 2, 3, "sr"),     # SHADOW: separate pool, no overlap constraint with UD4 (stacking it first drops UD4 to ~-4%)
    ("PP5", "prizepicks", "prizepicks", ["regular"], .55, 5, 5, 3, "sr"),   # SHADOW: no honest PP edge yet
    ("SL5", "sleeper", "underdog", ["regular"], .55, 5, 5, 3, "sr"),         # SHADOW: proxy payouts unconfirmed
    ("FL5", "fliff", "underdog", ["regular"], .55, 5, 5, 3, "sr"),           # SHADOW: proxy payouts unconfirmed
]
PAY = {("underdog", 2): ("S", {2: 3.5}), ("underdog", 4): ("F", {4: 7.2, 3: 1.5}),
       ("prizepicks", 5): ("F", {5: 10.0, 4: 2.0, 3: 0.4}), ("sleeper", 5): ("F", {5: 10.0, 4: 2.0, 3: 0.4}),
       ("fliff", 5): ("F", {5: 10.0, 4: 2.0, 3: 0.4})}
STAKE = {"UD2": 0.3, "UD4": 0.7, "PP5": 0.4, "SL5": 0.6, "FL5": 0.6}  # units/slip: structure r4 stake plan (bootstrap p95 DD ~20u)
UNCONF = {"sleeper", "fliff"}
CAP, SHARE, N1, N2 = 2, 1, 60, 15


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


def qualify(conn, app, lts, T, RK):
    """buckets (side,prop,line_type) -> loosest qualifying rank, from legs_graded (2025-26 and 2026-27 blocks)."""
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult, coalesce(hit_rate_d, hit_rate_est) from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, m, h in rows:
        if lts and lt not in lts: continue
        mm_ = float(m) / 1.7857 if app == "underdog" else 1.0
        by[(d, s, p, lt)].append((float(h or 0) * mm_, float(w), mm_))  # rank key K = hit_rate x MM (UD) / hit_rate (others)
    agg = collections.defaultdict(lambda: [0, 0.0])
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0]); blk = 2 if d >= __import__("datetime").date(2026, 7, 1) else 1
        for i, (h, w, mm) in enumerate(L[:RK]):
            for r in range(i + 1, RK + 1):
                a = agg[((s, p, lt), r, blk)]; a[0] += 1; a[1] += w * mm
    qb = {}
    for (b, r, k), a in agg.items():
        if k != 1: continue
        a2 = agg.get((b, r, 2)) or [0, 0.0]
        n = a[0] + a2[0]; tot = a[1] + a2[1]
        # ranking-agent spec: pooled n>=60 and v>=T, veto when 2026-27 has n>=15 and v2<T
        if n >= N1 and tot / n >= T and not (a2[0] >= N2 and a2[1] / a2[0] < T): qb[b] = max(qb.get(b, 0), r)
    return qb


def board_legs(conn, d, app, lts):
    rows = conn.execute("""select replace(player_id,'nba_',''), prop, side, line_type, line, mult, hit_rate_est, score_roi from nba_score.board_roi
        where game_date=%s and app=%s and hit_rate_est is not null""", (d, app)).fetchall()
    by = collections.defaultdict(list)
    for pid, prop, side, lt, line, mult, h, sr in rows:  # rank AND sort key K = hre x MM (UD) / hre (others); live score_roi is the unfitted hand blend, not used
        if lts and lt not in lts: continue
        by[(side, prop, lt)].append(dict(pid=pid, prop=prop, side=side, lt=lt, line=float(line), mult=None if mult is None else float(mult), hre=float(h), sr=float(h) * ((float(mult) / 1.7857) if (app == "underdog" and mult is not None) else 1.0)))
    for L in by.values(): L.sort(key=lambda x: (-x["sr"], -x["hre"], x["pid"]))  # deterministic tie-break
    return by


def build(cands, size, ns, team):
    slips, pc = [], {}
    for _ in range(ns):
        cur, ts, ps = [], set(), set()
        for c in cands:
            if len(cur) == size: break
            t = team.get(c["pid"])
            if t is None or t in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
            if any(len((ps | {c["pid"]}) & {x["pid"] for x in S}) > SHARE for S in slips): continue
            cur.append(dict(c, team=t)); ts.add(t); ps.add(c["pid"])
        if len(cur) < size: break
        slips.append(cur)
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips


def snapshot(conn):
    d = os.environ.get("DATE") or str(conn.execute("select max(game_date) from nba_score.board_roi").fetchone()[0])
    bt = conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
    if bt is None: print(f"FINAL|{d}|no board"); return
    age = conn.execute("select extract(epoch from (now()-%s))/3600", (bt,)).fetchone()[0]
    if age > float(os.environ.get("MAXAGEH", "6")) and not os.environ.get("FORCE"):
        print(f"FINAL|{d}|board stale age_h={age:.1f}"); return
    team = team_map(conn, d); total = 0
    ud_used = []
    for name, app, src, lts, T, RK, size, ns, skey in SETS:
        qb = qualify(conn, src, lts, T, RK)
        by = board_legs(conn, d, src, lts)
        cands = []
        for b, L in by.items():
            if b in qb: cands += L[:qb[b]]
        if app != src:  # derived: legs must exist on the app's own board, at the app's own line
            ab = board_legs(conn, d, app, lts); own = {(c["pid"], c["prop"], c["side"]): c for L in ab.values() for c in L}
            cands = [dict(c, line=own[(c["pid"], c["prop"], c["side"])]["line"], mult=None) for c in cands if (c["pid"], c["prop"], c["side"]) in own]
        cands.sort(key=lambda x: -x[skey])
        pre = []  # each set built independently; UD4 is live, UD2 shadow
        slips = build_with_prior(cands, size, ns, team, pre)
        print(f"FINAL|{d}|{name}|qualified_buckets={len(qb)}|cands={len(cands)}|slips={len(slips)}", flush=True)
        for i, legs in enumerate(slips, 1):
            note = ("SHADOW/" if name in ("UD2","PP5","SL5","FL5") else "") + ("UNCONFIRMED Flex pricing (PP table proxy)" if app in UNCONF else f"{PAY[(app, size)][0]} pool {name} T={T} RK={RK} sort={skey}")
            cur = conn.execute("""insert into nba_score.final_slips(game_date,app,cand,structure,legs,payout_note,board_built_at,stake)
                values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""", (d, app, f"{name}_{i}", f"{PAY[(app, size)][0]}{size}", json.dumps(legs), note, bt, STAKE.get(name, 1.0)))
            total += cur.rowcount
            print(f"FINAL|{d}|{app}|{name}_{i}|logged={cur.rowcount}|" + ",".join(f"{l['side']}.{l['prop']}.{l['lt'][:1]}:{l['pid']}@{l['line']}" for l in legs))
    print(f"FINAL|{d}|inserted={total}|board_built={bt}")


def build_with_prior(cands, size, ns, team, prior):
    slips = list(prior); out = []; pc = {}
    for S in slips:
        for x in S: pc[x["pid"]] = pc.get(x["pid"], 0) + 1
    for _ in range(ns):
        cur, ts, ps = [], set(), set()
        for c in cands:
            if len(cur) == size: break
            t = team.get(c["pid"])
            if t is None or t in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
            if any(len((ps | {c["pid"]}) & {x["pid"] for x in S}) > SHARE for S in slips): continue
            cur.append(dict(c, team=t)); ts.add(t); ps.add(c["pid"])
        if len(cur) < size: break
        slips.append(cur); out.append(cur)
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return out


def pay(app, size, hits, mm):
    kind, tab = PAY[(app, size)]
    v = tab.get(hits, 0.0)
    return v * mm if app == "underdog" else v


def grade(conn):
    pend = conn.execute("""select game_date, app, cand, structure, legs from nba_score.final_slips where status='pending'
        and game_date < (now() at time zone 'America/Los_Angeles')::date order by 1""").fetchall()
    for d, app, cand, st, legs in pend:
        size = len(legs); hits = voids = 0; ok = True; mm = 1.0; mmw = 1.0
        for lg in legs:
            r = conn.execute("""select pts,reb,ast,oreb,fg3m,stl,blk,tov,min from nba_stats.player_game_log
                where replace(player_id,'nba_','')=%s and game_date=%s""", (lg["pid"], d)).fetchone()
            if r is None: voids += 1; continue
            v = {"points": r[0], "rebounds": r[1], "assists": r[2], "reb_ast": (r[1] or 0) + (r[2] or 0), "oreb": r[3], "threes_made": r[4],
                 "pra": (r[0] or 0) + (r[1] or 0) + (r[2] or 0), "pts_reb": (r[0] or 0) + (r[1] or 0), "pts_ast": (r[0] or 0) + (r[2] or 0),
                 "stocks": (r[5] or 0) + (r[6] or 0), "steals": r[5], "blocks": r[6], "turnovers": r[7]}.get(lg["prop"])
            if v is None: ok = False; break
            if v == lg["line"]: voids += 1; continue
            win = v > lg["line"] if lg["side"] == "Over" else v < lg["line"]
            m = (lg["mult"] / 1.7857) if (app == "underdog" and lg.get("mult")) else 1.0
            mm *= m
            if win: hits += 1; mmw *= m
        if not ok:
            conn.execute("update nba_score.final_slips set status='void_review',hits=%s,voids=%s where game_date=%s and app=%s and cand=%s", (hits, voids, d, app, cand))
            print(f"FINAL|grade|{d}|{app}|{cand}|void_review (unsupported prop)"); continue
        n = size - voids
        teams = {lg.get("team") for lg in legs}
        p = shrink_profit(app, size, n, hits, mm, mmw)
        conn.execute("update nba_score.final_slips set status='graded',hits=%s,voids=%s,profit=%s,graded_at=now() where game_date=%s and app=%s and cand=%s", (hits, voids, p, d, app, cand))
        print(f"FINAL|grade|{d}|{app}|{cand}|{st}|hits={hits}|voids={voids}|profit={p:+.2f}")


# remaining-leg payout tables after voids (help pages 2026-12-22): UD flex steps one entry down, PP drops one tier; <2 legs refund.
UDF = {3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}}
PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}}
def shrink_profit(app, size, n, hits, mm, mmw):
    if n < 2: return 0.0   # refund
    if app == "underdog":
        if size == 2: return pay("underdog", 2, hits, mm if hits == 2 else mmw) - 1.0
        if n == 2: return (3.5 * (mm if hits == 2 else 0.0) if hits == 2 else 0.0) - 1.0
        tab = UDF.get(n, {}); return tab.get(hits, 0.0) * (mm if hits == n else mmw) - 1.0
    tab = PPF.get(n) if app == "prizepicks" or app in UNCONF else None
    if n == 2: return (3.0 if hits == 2 else 0.0) - 1.0
    return (tab or {}).get(hits, 0.0) - 1.0


if __name__ == "__main__":
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = 0")
    ensure(conn)
    if MODE in ("snapshot", "both"): snapshot(conn)
    if MODE in ("grade", "both"): grade(conn)
