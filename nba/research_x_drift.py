"""LINE DRIFT build -> T-20 (round 6, task 3), v2 (per-day python joins; v1 single SQL was too heavy).
Pool = per (day, side, prop, line_type) top-5 UD legs by hit_rate_est x mult (nba_research.legs_graded) on days with both 'window' and 'close' UD pulls.
Per leg: window price at its exact line vs close price: same_line (exact line still listed at close), moved (player/market/side listed at other lines only), gone (not listed).
Writes nba_research.x_extra_drift (own table, rebuilt) and prints the summary table."""
import os, re, collections, datetime
import psycopg
A, B = os.environ.get("A", "2026-11-25"), os.environ.get("B", "2026-12-21")
PM = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes", "pra": "player_points_rebounds_assists",
      "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists"}
nz = lambda s: re.sub(r"[^a-z]", "", str(s or "").lower())
def dec(p): return None if p is None else (1 + p / 100.0 if p > 0 else 1 + 100.0 / abs(p))
c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout = 0")
names = {pid: nz(n) for pid, n in c.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
days = [r[0] for r in c.execute("select game_date from nba_market.board_snapshots where bookmaker='underdog' and snapshot_label='close' and game_date between %s::date and %s::date group by 1 order by 1", (A, B))]
print(f"DRIFT|days with close pull: {len(days)}")
c.execute("drop table if exists nba_research.x_extra_drift")
c.execute("""create table nba_research.x_extra_drift(d date, pid text, prop text, side text, line numeric, lt text, mult double precision, won int, h double precision,
  p0 int, p1 int, any_close boolean, near numeric)""")
rows = []
for d in days:
    legs = c.execute("""select replace(player_id,'nba_',''), prop, side, line, line_type, mult, won, hit_rate_est from nba_research.legs_graded where app='underdog' and game_date=%s
        and hit_rate_est is not null and won is not null and mult is not null and prop = any(%s)""", (d, list(PM))).fetchall()
    by = collections.defaultdict(list)
    for L in legs: by[(L[2], L[1], L[4])].append(L)
    pool = []
    for k, Ls in by.items():
        Ls.sort(key=lambda x: -(float(x[7]) * float(x[5]))); pool += Ls[:5]
    W, C = {}, collections.defaultdict(dict)
    for lab, nm, mk, side, line, price, ts in c.execute("""select snapshot_label, player, market_key, side, line, price, snapshot_ts from nba_market.board_snapshots
        where bookmaker='underdog' and game_date=%s and snapshot_label in ('window','close') order by snapshot_ts""", (d,)):
        key = (nz(nm), mk.replace("_alternate", ""), side)
        if lab == "window": W[key + (float(line),)] = price
        else: C[key][float(line)] = price   # last (latest ts) wins
    for pid, prop, side, line, lt, mult, won, h in pool:
        key = (names.get(pid), PM[prop], side); line = float(line)
        p0 = W.get(key + (line,)); cl = C.get(key, {}); p1 = cl.get(line)
        near = min(cl, key=lambda x: (abs(x - line), x)) if cl else None
        rows.append((d, pid, prop, side, line, lt, float(mult), int(won), float(h), p0, p1, bool(cl), near))
for r in rows: c.execute("insert into nba_research.x_extra_drift values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", r)
print(f"DRIFT|pool legs={len(rows)} over {len(days)} days")
G = collections.defaultdict(list)
for d, pid, prop, side, line, lt, mult, won, h, p0, p1, anyc, near in rows:
    cls = "regular" if lt == "regular" else "rung"
    st = "gone" if not anyc else ("same_line" if p1 is not None else "moved")
    x = dict(mult=mult, won=won, h=h, d0=dec(p0), d1=dec(p1), mv=None if near is None else abs(near - line))
    G[(cls, st)].append(x); G[(cls, "ALL")].append(x)
print("DRIFT|class|status|n|share|v0=avg(won*mult)|hre|winrate|pay_ratio(close/window dec odds)|v_at_close|avg_line_move")
tot = {k: len(v) for k, v in G.items() if k[1] == "ALL"}
f = lambda xs: (sum(xs) / len(xs)) if xs else float("nan")
for k in sorted(G):
    L = G[k]; n = len(L); both = [x for x in L if x["d0"] and x["d1"]]
    mv = [x["mv"] for x in L if x["mv"] is not None and k[1] == "moved"]
    print(f"DRIFT|{k[0]}|{k[1]}|{n}|{n/tot[(k[0],'ALL')]:.1%}|{f([x['won']*x['mult'] for x in L]):.3f}|{f([x['h'] for x in L]):.3f}|{f([x['won'] for x in L]):.3f}|"
          f"{f([x['d1']/x['d0'] for x in both]):.3f}|{f([x['won']*x['mult']*x['d1']/x['d0'] for x in both]):.3f}|{f(mv):.2f}")
