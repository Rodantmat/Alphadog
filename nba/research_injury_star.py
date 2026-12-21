#!/usr/bin/env python3
"""RESEARCH (READ-ONLY): minutes-weighted OUT-teammate test on UD regular legs.
star = sum of last-10-game avg minutes of teammates listed Out on the last injury snapshot before the game.
Prints ST| lines: block, side, prop, bucket, n, actual hit, model est."""
import os, psycopg
SQL = """
with lg as (
  select replace(player_id,'nba_','') pid, game_date, team_id, (case when min ~ '^[0-9]+(\.[0-9]+)? from nba_stats.player_game_log
), av as (
  select pid, game_date, team_id, avg(mn) over (partition by pid order by game_date rows between 10 preceding and 1 preceding) a10 from lg
), snap as (
  select distinct on (game_date, team, player_name) game_date, team, lower(player_name) pn, status
  from nba_daily.injury_report_snapshots where game_date>=DATE '2024-10-22'
  order by game_date, team, player_name, snapshot_ts desc
), outp as (
  select s.game_date, t.team_id, p.player_id pid_out from snap s
  join nba_ref.teams t on t.full_name=s.team
  join nba_ref.players p on lower(p.full_name)=s.pn
  where s.status='Out'
), star as (
  select o.game_date, o.team_id, sum(coalesce(a.a10,0)) smin, count(*) nout
  from outp o left join av a on a.pid=replace(o.pid_out,'nba_','') and a.game_date=(
     select max(game_date) from lg l where l.pid=replace(o.pid_out,'nba_','') and l.game_date<o.game_date)
  group by 1,2
), L as (
  select g.game_date, g.side, g.prop, g.won, g.hit_rate_est, tm.team_id
  from nba_research.legs_graded g
  join (select distinct on (pid,game_date) pid, game_date, team_id from lg order by pid, game_date) tm
    on tm.pid=replace(g.player_id,'nba_','') and tm.game_date=g.game_date
  where g.app='underdog' and g.line_type='regular' and g.hit_rate_est is not null
    and g.prop in ('points','rebounds','assists','threes_made','pra')
)
select case when L.game_date>=DATE '2026-10-09' then 'oos' when L.game_date>=DATE '2025-07-01' then 'last' else 'old' end blk,
  L.side, L.prop,
  case when coalesce(s.smin,0)=0 then 'a0' when s.smin<30 then 'b<30' when s.smin<60 then 'c30-60' when s.smin<90 then 'd60-90' else 'e90+' end bk,
  count(*) n, avg(L.won::numeric) act, avg(L.hit_rate_est) est
from L left join star s on s.game_date=L.game_date and s.team_id=L.team_id
group by 1,2,3,4 order by 1,3,2,4
"""
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    for r in conn.execute(SQL).fetchall():
        print("ST|%s|%s|%s|%s|n=%d|act=%.3f|est=%.3f" % (r[0], r[1], r[2], r[3], r[4], float(r[5]), float(r[6])), flush=True)
main()
 then min::numeric end) mn from nba_stats.player_game_log
), av as (
  select pid, game_date, team_id, avg(mn) over (partition by pid order by game_date rows between 10 preceding and 1 preceding) a10 from lg
), snap as (
  select distinct on (game_date, team, player_name) game_date, team, lower(player_name) pn, status
  from nba_daily.injury_report_snapshots where game_date>=DATE '2024-10-22'
  order by game_date, team, player_name, snapshot_ts desc
), outp as (
  select s.game_date, t.team_id, p.player_id pid_out from snap s
  join nba_ref.teams t on t.full_name=s.team
  join nba_ref.players p on lower(p.full_name)=s.pn
  where s.status='Out'
), star as (
  select o.game_date, o.team_id, sum(coalesce(a.a10,0)) smin, count(*) nout
  from outp o left join av a on a.pid=replace(o.pid_out,'nba_','') and a.game_date=(
     select max(game_date) from lg l where l.pid=replace(o.pid_out,'nba_','') and l.game_date<o.game_date)
  group by 1,2
), L as (
  select g.game_date, g.side, g.prop, g.won, g.hit_rate_est, tm.team_id
  from nba_research.legs_graded g
  join (select distinct on (pid,game_date) pid, game_date, team_id from lg order by pid, game_date) tm
    on tm.pid=replace(g.player_id,'nba_','') and tm.game_date=g.game_date
  where g.app='underdog' and g.line_type='regular' and g.hit_rate_est is not null
    and g.prop in ('points','rebounds','assists','threes_made','pra')
)
select case when L.game_date>=DATE '2026-10-09' then 'oos' when L.game_date>=DATE '2025-07-01' then 'last' else 'old' end blk,
  L.side, L.prop,
  case when coalesce(s.smin,0)=0 then 'a0' when s.smin<30 then 'b<30' when s.smin<60 then 'c30-60' when s.smin<90 then 'd60-90' else 'e90+' end bk,
  count(*) n, avg(L.won::numeric) act, avg(L.hit_rate_est) est
from L left join star s on s.game_date=L.game_date and s.team_id=L.team_id
group by 1,2,3,4 order by 1,3,2,4
"""
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    for r in conn.execute(SQL).fetchall():
        print("ST|%s|%s|%s|%s|n=%d|act=%.3f|est=%.3f" % (r[0], r[1], r[2], r[3], r[4], float(r[5]), float(r[6])), flush=True)
main()
