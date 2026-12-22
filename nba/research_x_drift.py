"""LINE DRIFT build -> T-20 (round 6, task 3). Pool = per (day, side, prop, line_type) top-5 UD legs by hit_rate_est x mult (legs_graded, 26/27 days with window+close pulls).
For each leg: window price at the leg's exact line vs close price: class same_line (exact line still on the board at close), moved (line gone but the player/market/side
still listed at another line), gone (not listed at all). Prints a table and writes nba_research.x_extra_drift (own table, rebuilt). Read-only otherwise."""
import os, psycopg
SQL = """
with pool as (
  select game_date d, replace(player_id,'nba_','') pid, prop, side, line, line_type lt, mult, won, hit_rate_est h,
    row_number() over (partition by game_date, side, prop, line_type order by hit_rate_est*mult desc) rk
  from nba_research.legs_graded where app='underdog' and game_date between %(a)s::date and %(b)s::date and hit_rate_est is not null and won is not null and mult is not null
    and prop in ('points','rebounds','assists','threes_made','pra','pts_reb','pts_ast','reb_ast')),
p5 as (select pool.*, regexp_replace(lower(pl.full_name),'[^a-z]','','g') nm,
   case prop when 'points' then 'player_points' when 'rebounds' then 'player_rebounds' when 'assists' then 'player_assists' when 'threes_made' then 'player_threes'
     when 'pra' then 'player_points_rebounds_assists' when 'pts_reb' then 'player_points_rebounds' when 'pts_ast' then 'player_points_assists' else 'player_rebounds_assists' end mk
  from pool join nba_ref.players pl on replace(pl.player_id,'nba_','')=pool.pid where rk<=5),
snap as (select game_date d, snapshot_label lab, regexp_replace(lower(player),'[^a-z]','','g') nm, replace(market_key,'_alternate','') mk, side, line, price, snapshot_ts
  from nba_market.board_snapshots where bookmaker='underdog' and snapshot_label in ('window','close') and game_date between %(a)s::date and %(b)s::date),
w as (select distinct on (d,nm,mk,side,line) * from snap where lab='window' order by d,nm,mk,side,line,snapshot_ts desc),
cl as (select distinct on (d,nm,mk,side,line) * from snap where lab='close' order by d,nm,mk,side,line,snapshot_ts desc),
j as (select p5.*, w.price p0, c.price p1,
   exists(select 1 from cl c2 where c2.d=p5.d and c2.nm=p5.nm and c2.mk=p5.mk and c2.side=p5.side) any_close,
   (select line from cl c3 where c3.d=p5.d and c3.nm=p5.nm and c3.mk=p5.mk and c3.side=p5.side order by abs(c3.line-p5.line), c3.line limit 1) near
  from p5 left join w on w.d=p5.d and w.nm=p5.nm and w.mk=p5.mk and w.side=p5.side and w.line=p5.line
          left join cl c on c.d=p5.d and c.nm=p5.nm and c.mk=p5.mk and c.side=p5.side and c.line=p5.line)
select d, pid, prop, side, line, lt, mult, won, h, p0, p1, any_close, near from j
"""
a, b = os.environ.get("A", "2026-11-25"), os.environ.get("B", "2026-12-21")
c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout = 0")
rows = c.execute(SQL, dict(a=a, b=b)).fetchall()
print(f"DRIFT|pool legs={len(rows)} days {a}..{b}")
c.execute("drop table if exists nba_research.x_extra_drift")
c.execute("""create table nba_research.x_extra_drift(d date, pid text, prop text, side text, line numeric, lt text, mult double precision, won int, h double precision,
  p0 int, p1 int, any_close boolean, near numeric)""")
for r in rows: c.execute("insert into nba_research.x_extra_drift values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", r)
def dec(p): return None if p is None else (1 + p / 100.0 if p > 0 else 1 + 100.0 / abs(p))
import collections
G = collections.defaultdict(list)
for d, pid, prop, side, line, lt, mult, won, h, p0, p1, anyc, near in rows:
    cls = "regular" if lt == "regular" else "rung"
    st = "gone" if not anyc else ("same_line" if p1 is not None else "moved")
    G[(cls, st)].append(dict(mult=mult, won=won, h=h, d0=dec(p0), d1=dec(p1), mv=None if near is None else abs(float(near) - float(line))))
    G[(cls, "ALL")].append(G[(cls, st)][-1])
print("DRIFT|class|status|n|share|v0=avg(won*mult)|hre|winrate|pay_ratio(close/window)|v_at_close|avg_line_move")
tot = {k: len(v) for k, v in G.items() if k[1] == "ALL"}
for k in sorted(G):
    L = G[k]; n = len(L); both = [x for x in L if x["d0"] and x["d1"]]
    f = lambda xs: (sum(xs) / len(xs)) if xs else float("nan")
    mv = [x["mv"] for x in L if x["mv"] is not None and k[1] == "moved"]
    print(f"DRIFT|{k[0]}|{k[1]}|{n}|{n/tot[(k[0],'ALL')]:.1%}|{f([x['won']*x['mult'] for x in L]):.3f}|{f([x['h'] for x in L]):.3f}|{f([x['won'] for x in L]):.3f}|"
          f"{f([x['d1']/x['d0'] for x in both]):.3f}|{f([x['won']*x['mult']*x['d1']/x['d0'] for x in both]):.3f}|{f(mv):.2f}")
