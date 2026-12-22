#!/usr/bin/env python3
"""RESEARCH round 6, task 4 - TRACKED FLAGS per final_slips leg (additive, alters NO slip). Writes ONLY nba_research.x_online_flags (insert-only, first snapshot wins) and x_online6_out.
Run after the builder (workflow nba-online-flags.yml, workflow_run on the builder). For every leg of nba_score.final_slips for DATE (default today PT) record, at the slip's own built_at:
  own_status / own_age_min / own_changes / own_q      official injury status of the leg player at build time (layer research_online6_avail.avail_asof; Questionable|Doubtful = own_q)
  star_out7 / star_out3 / star_names                  teammates with L10 minutes >= 24 who are Out/Doubtful at build time and played within 7 / 3 days (fresh star out)
  cons_gap / cons_p / cons_line / cons_books          sportsbook consensus (nba_market.market_consensus, snapshot 'window'): UD/PP line vs consensus main line (harder|easier|equal) and, at equal line, P(side)
  x_sleeper / x_fliff / x_pp / x_ud                   own regular line vs the same player/prop/side regular line on the other apps' live boards (easy = own line easier, hard, same, null = no such line)
  flag_cons_lt52 / flag_cons_lt50 (UD2 veto candidate), flag_star_over (fresh star teammate out and Over; UD2 veto candidate), flag_own_q (own Questionable/Doubtful veto candidate),
  flag_easier_sf (UD line easier than Sleeper or Fliff regular line; boost candidate).
MODE=flags DATE=YYYY-MM-DD (default today PT; FORCEBF=1 also tags BACKFILL rows with asof=now, not recommended)   MODE=eval  : leg-level and slip-level summary of the flags on graded days (tag r6_flags_eval)"""
import os, sys, collections, bisect, datetime as dt
import numpy as np, psycopg
import research_online5 as R5
import research_online6_avail as AV
UTC = dt.timezone.utc
OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); OUT.append(s)
MK = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks", "turnovers": "turnovers", "points_rebounds_assists": "pra", "points_rebounds": "pts_reb", "points_assists": "pts_ast", "rebounds_assists": "reb_ast", "blocks_steals": "stocks"}
DDL = """create table if not exists nba_research.x_online_flags(game_date date not null, app text not null, cand text not null, leg_idx int not null, pid text, player text, prop text, side text, line numeric, lt text,
  team_abbr text, asof_ts timestamptz, own_status text, own_age_min numeric, own_changes int, own_q boolean, star_out7 int, star_out3 int, star_names text, cons_gap text, cons_p numeric, cons_line numeric,
  cons_books int, team_unsub boolean, x_sleeper text, x_fliff text, x_pp text, x_ud text, flag_cons_lt52 boolean, flag_cons_lt50 boolean, flag_star_over boolean, flag_own_q boolean, flag_easier_sf boolean,
  loaded timestamptz default now(), primary key (game_date, app, cand, leg_idx))"""

def alnum(s): return "".join(ch for ch in str(s).lower() if ch.isalnum())

def make_flags(conn, d):
    rows = conn.execute("select app, cand, legs, built_at, payout_note from nba_score.final_slips where game_date=%s order by app, cand", (d,)).fetchall()
    if not rows: P(f"FLAGS|{d}|no final_slips rows"); return 0
    ids = {}; pname = {}
    for pid, fn in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players"): ids.setdefault(AV.norm(fn), pid); pname[pid] = fn
    roster = {}
    for fn, pid in conn.execute("select full_name, replace(player_id,'nba_','') from nba_stats.player_roster_snapshot"): roster[alnum(fn)] = pid
    # minutes history
    G = collections.defaultdict(list)
    for pid, g, mi, mu in conn.execute("select replace(player_id,'nba_',''), game_date, min, matchup from nba_stats.player_game_log where game_date>=date '2026-09-01' or (game_date>=%s and game_date<%s) order by game_date", (d - dt.timedelta(days=200), d)):
        if mi is not None and g < d: G[pid].append((g, float(mi), R5.ABB.get(mu.split()[0], mu.split()[0])))
    GD = {p: [x[0] for x in L] for p, L in G.items()}
    def l10(pid):
        gl = G.get(pid)
        if not gl: return None
        i = bisect.bisect_left(GD[pid], d); prev = gl[max(0, i - 10):i]
        return None if len(prev) < 5 else (sum(x[1] for x in prev) / len(prev), prev[-1][2], prev[-1][0])
    # consensus window snapshot
    C = collections.defaultdict(list)
    for pl, mk, ln, po, bk in conn.execute("select player, market_key, line, p_over_median, books from nba_market.market_consensus where snapshot_label='window' and game_date=%s and market_key not like '%%alternate' and p_over_median is not null", (d,)):
        pid = roster.get(alnum(pl)); prop = MK.get(mk.replace("player_", ""))
        if pid and prop: C[(pid, prop)].append((float(ln), float(po), int(bk or 0)))
    # other-app live boards (regular lines)
    BD = {}
    for app in ("sleeper", "fliff", "prizepicks", "underdog"):
        m = {}
        for pid, prop, side, ln in conn.execute("select replace(player_id,'nba_',''), prop, side, avg(line) from nba_score.board_roi where game_date=%s and app=%s and line_type='regular' group by 1,2,3", (d, app)): m[(pid, prop, side)] = float(ln)
        BD[app] = m
    P(f"FLAGS|{d}|consensus keys={len(C)}|board regular lines " + " ".join(f"{a}={len(m)}" for a, m in BD.items()))
    conn.execute(DDL); conn.execute("alter table nba_research.x_online_flags add column if not exists team_unsub boolean")
    n = 0; cache = {}; UN = {}
    for app, cand, legs, bat, note in rows:
        if note and "BACKFILL" in note and not os.environ.get("FORCEBF"): P(f"FLAGS|{d}|{app}|{cand}|skipped BACKFILL slip (build-time injury state not reconstructible at asof=now)"); continue
        asof = bat
        if asof not in cache: cache[asof] = AV.avail_asof(conn, d, asof); UN[asof] = AV.unsubmitted_teams(conn, d, asof)
        A = cache[asof]
        # teammates out at build time
        outs = collections.defaultdict(list)
        for k, r in A.items():
            if r["status"] in ("Out", "Doubtful"):
                pid = ids.get(k)
                if pid:
                    m = l10(pid)
                    if m and m[0] >= 24: outs[m[1]].append((pid, k, (d - m[2]).days, m[0]))
        recs = []
        for i, lg in enumerate(legs):
            pid = str(lg["pid"]); m = l10(pid); ab = m[1] if m else None
            r = A.get(AV.norm(lg.get("player") or pname.get(pid, "")))
            so7 = [x for x in outs.get(ab, []) if x[0] != pid and x[2] <= 7] if ab else []
            so3 = [x for x in so7 if x[2] <= 3]
            e = C.get((pid, lg["prop"])); gap = cp = cl = cb = None
            if e and lg.get("lt", "regular") in ("regular", "lower_payout", "standard", None):
                mm = min(e, key=lambda x: abs(x[0] - float(lg["line"]))); cl = mm[0]; cb = mm[2]
                g = (float(lg["line"]) - mm[0]) if lg["side"] == "Over" else (mm[0] - float(lg["line"]))
                gap = "harder" if g > 1e-9 else ("easier" if g < -1e-9 else "equal")
                if gap == "equal": cp = mm[1] if lg["side"] == "Over" else 1 - mm[1]
            xo = {}
            for nm_, a_ in (("x_sleeper", "sleeper"), ("x_fliff", "fliff"), ("x_pp", "prizepicks"), ("x_ud", "underdog")):
                ol = BD[a_].get((pid, lg["prop"], lg["side"])) if lg.get("lt") == "regular" and a_ != app else None
                if ol is None: xo[nm_] = None
                else:
                    df = (ol - float(lg["line"])) if lg["side"] == "Under" else (float(lg["line"]) - ol)
                    xo[nm_] = "hard" if df > 1e-9 else ("easy" if df < -1e-9 else "same")
            own_q = bool(r and r["status"] in ("Questionable", "Doubtful"))
            recs.append((d, app, cand, i, pid, lg.get("player") or pname.get(pid), lg["prop"], lg["side"], lg["line"], lg.get("lt"), ab, asof,
                         r["status"] if r else None, round(r["age_min"], 1) if r else None, r["n_changes"] if r else None, own_q, len(so7), len(so3),
                         ",".join(x[1] for x in so7)[:200] or None, gap, cp, cl, cb, (None if ab is None else any(R5.CANON.get(t) == ab for t in UN[asof])), xo["x_sleeper"], xo["x_fliff"], xo["x_pp"], xo["x_ud"],
                         (cp is not None and cp < .52), (cp is not None and cp < .50), (lg["side"] == "Over" and len(so7) >= 1), own_q,
                         (xo["x_sleeper"] == "easy" or xo["x_fliff"] == "easy")))
        with conn.cursor() as c:
            c.executemany("""insert into nba_research.x_online_flags(game_date,app,cand,leg_idx,pid,player,prop,side,line,lt,team_abbr,asof_ts,own_status,own_age_min,own_changes,own_q,star_out7,star_out3,star_names,
                cons_gap,cons_p,cons_line,cons_books,team_unsub,x_sleeper,x_fliff,x_pp,x_ud,flag_cons_lt52,flag_cons_lt50,flag_star_over,flag_own_q,flag_easier_sf) values
                (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""", recs)
        n += len(recs)
    conn.commit()
    c = conn.execute("""select count(*), count(*) filter (where flag_cons_lt52), count(*) filter (where flag_star_over), count(*) filter (where flag_own_q), count(*) filter (where flag_easier_sf),
        count(*) filter (where cons_gap is not null), count(*) filter (where own_status is not null) from nba_research.x_online_flags where game_date=%s""", (d,)).fetchone()
    P(f"FLAGS|{d}|legs recorded this run={n}|table rows for date={c[0]}|cons<.52={c[1]}|star_over={c[2]}|own_q={c[3]}|easier_sf={c[4]}|with consensus={c[5]}|with own report status={c[6]}")
    return n

def evaluate(conn):
    rows = conn.execute("""select f.game_date, f.app, f.cand, f.leg_idx, f.pid, f.prop, f.side, f.line, f.flag_cons_lt52, f.flag_cons_lt50, f.flag_star_over, f.flag_own_q, f.flag_easier_sf, f.cons_gap, s.status
        from nba_research.x_online_flags f join nba_score.final_slips s on s.game_date=f.game_date and s.app=f.app and s.cand=f.cand where s.status='graded' order by 1,2,3,4""").fetchall()
    V = {}
    for pid, d, pts, reb, ast, oreb, fg3m, stl, blk, tov in conn.execute("select replace(player_id,'nba_',''), game_date, pts, reb, ast, oreb, fg3m, stl, blk, tov from nba_stats.player_game_log where game_date>=date '2026-10-01'"):
        V[(pid, d)] = {"points": pts, "rebounds": reb, "assists": ast, "reb_ast": (reb or 0) + (ast or 0), "oreb": oreb, "threes_made": fg3m, "pra": (pts or 0) + (reb or 0) + (ast or 0), "pts_reb": (pts or 0) + (reb or 0),
                       "pts_ast": (pts or 0) + (ast or 0), "stocks": (stl or 0) + (blk or 0), "steals": stl, "blocks": blk, "turnovers": tov}
    names = ["flag_cons_lt52", "flag_cons_lt50", "flag_star_over", "flag_own_q", "flag_easier_sf"]
    agg = collections.defaultdict(lambda: [0, 0]); days = set()
    for d, app, cand, i, pid, prop, side, line, f52, f50, fso, fq, fe, gap, st in rows:
        v = V.get((pid, d), {}).get(prop)
        if v is None or v == float(line): continue
        win = (v > float(line)) if side == "Over" else (v < float(line)); days.add(d)
        fl = dict(zip(names, (f52, f50, fso, fq, fe)))
        for nme in names:
            a = agg[(app, nme, bool(fl[nme]))]; a[0] += 1; a[1] += win
        a = agg[(app, "ALL", True)]; a[0] += 1; a[1] += win
    P(f"EVAL|graded legs days={len(days)}|{min(days) if days else None}..{max(days) if days else None}")
    for app in sorted({k[0] for k in agg}):
        base = agg[(app, "ALL", True)]
        for nme in names:
            a = agg.get((app, nme, True)); z = agg.get((app, nme, False))
            if a: P(f"EVAL|{app}|{nme}|flagged n={a[0]} wr={a[1]/a[0]:.3f}|unflagged n={z[0] if z else 0} wr={(z[1]/z[0]) if z and z[0] else float('nan'):.3f}|all n={base[0]} wr={base[1]/base[0]:.3f}")
    s = conn.execute("""select f.app, count(distinct (f.game_date, f.cand)) filter (where f.flag_cons_lt52), count(distinct (f.game_date, f.cand)) filter (where f.flag_star_over),
        count(distinct (f.game_date, f.cand)) filter (where f.flag_own_q), count(distinct (f.game_date, f.cand)) filter (where f.flag_easier_sf), count(distinct (f.game_date, f.cand))
        from nba_research.x_online_flags f group by 1 order by 1""").fetchall()
    for r in s: P(f"EVAL|slips containing >=1 flagged leg|{r[0]}|cons<.52={r[1]}|star_over={r[2]}|own_q={r[3]}|easier_sf={r[4]}|of {r[5]} slips")

if __name__ == "__main__":
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    mode = os.environ.get("MODE", "flags")
    if mode == "eval": evaluate(conn)
    else:
        d = dt.date.fromisoformat(os.environ["DATE"]) if os.environ.get("DATE") else conn.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0]
        make_flags(conn, d)
    conn.execute("create table if not exists nba_research.x_online6_out(tag text, ts timestamptz default now(), line text)")
    with conn.cursor() as c: c.executemany("insert into nba_research.x_online6_out(tag,line) values (%s,%s)", [(os.environ.get("RUNTAG", "r6_flags_" + mode), l[:3000]) for l in OUT])
    conn.commit(); print("SAVED", len(OUT))
