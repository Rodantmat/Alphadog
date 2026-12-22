#!/usr/bin/env python3
"""x_board_hourly (extra round 5, tasks 3+4). Read-only on production pulls; writes ONLY nba_research.x_board_hourly / x_hygiene_r5.
Source of the lines: nba_market.board_snapshots (the live pull log written by the P-pipeline: labels morning/window/close for UD, Sleeper, Fliff, PP also continuous).
MODE=load (default): insert-only copy at hour resolution (last row per app/player/prop/side/line/hour bucket) for the main builder props, last DAYS days (default 3),
   and prune own rows older than KEEP days (default 14). Idempotent (ON CONFLICT DO NOTHING). Cheap: one SQL statement per app.
MODE=analyze: (a) post-build line pulls: builder pool legs (UD, PP) of each date vs the 'close' pull (UD/SL/FL ~T-20; PP continuous): % legs whose exact
   (player, prop, side, line) is gone at close (pulled or moved) and % same-key line moved; (b) injury hygiene timeline over 2026-27 pool legs:
   void legs (no game_log row) vs first Out/Doubtful snapshot relative to build and tip (T-120/-60/-30) = what each re-check time could have caught.
Env: DAYS KEEP FROM=YYYY-MM-DD TO=YYYY-MM-DD"""
import os, sys, re, unicodedata, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg

MK = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast",
      "player_rebounds_assists": "reb_ast", "player_points_rebounds_assists": "pra", "player_threes": "threes_made", "player_blocks_steals": "stocks",
      "player_steals": "steals", "player_blocks": "blocks", "player_turnovers": "turnovers", "player_oreb": "oreb"}
APPS = ("underdog", "prizepicks", "sleeper", "fliff")
def key(s): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").lower())

DDL = """create table if not exists nba_research.x_board_hourly (
 app text not null, game_date date not null, hour_ts timestamptz not null, ts timestamptz not null, label text, player text not null, prop text not null,
 side text not null, line numeric not null, mult numeric, primary key (app, game_date, hour_ts, player, prop, side, line))"""

def load(conn):
    conn.execute(DDL)
    days = int(os.environ.get("DAYS", "3")); keep = int(os.environ.get("KEEP", "14"))
    mk = list(MK.keys()); cases = " ".join(f"when '{k}' then '{v}'" for k, v in MK.items())
    tot = 0
    for app in APPS:
        cur = conn.execute(f"""insert into nba_research.x_board_hourly(app, game_date, hour_ts, ts, label, player, prop, side, line, mult)
            select distinct on (bookmaker, game_date, date_trunc('hour', snapshot_ts), player, market_key, side, line)
                   bookmaker, game_date, date_trunc('hour', snapshot_ts), snapshot_ts, snapshot_label, player, case market_key {cases} end, side, line, multiplier
            from nba_market.board_snapshots where bookmaker=%s and game_date >= current_date - %s and market_key = any(%s) and player is not null and side is not null and line is not null
            order by bookmaker, game_date, date_trunc('hour', snapshot_ts), player, market_key, side, line, snapshot_ts desc
            on conflict do nothing""", (app, days, mk))
        print(f"BOARDHOURLY|{app}|inserted={cur.rowcount}", flush=True); tot += cur.rowcount
    p = conn.execute("delete from nba_research.x_board_hourly where game_date < current_date - %s", (keep,)).rowcount
    n, mb = conn.execute("select count(*), pg_total_relation_size('nba_research.x_board_hourly')/1048576.0 from nba_research.x_board_hourly").fetchone()
    print(f"BOARDHOURLY|total_inserted={tot}|pruned={p}|rows={n}|size_mb={mb:.1f}")

def analyze(conn):
    import final_slips_build as B
    frm = os.environ.get("FROM", "2026-10-20"); to = os.environ.get("TO", str(dt.date.today()))
    plr = {}
    for pid, fn, ln in conn.execute("select replace(player_id,'nba_',''), first_name, last_name from nba_ref.players"):
        plr[pid] = (key(ln) + key(fn), key(fn) + key(ln))
    # builder pools: qualify once per set
    sets = [s for s in B.SETS]; qb = {}
    for name, app, src, lts, T, RK, size, ns, skey in sets:
        if (src, tuple(lts or ()), T, RK) not in qb: qb[(src, tuple(lts or ()), T, RK)] = B.qualify(conn, src, lts, T, RK)
    dates = [r[0] for r in conn.execute("select distinct game_date from nba_score.board_roi where game_date between %s and %s order by 1", (frm, to))]
    # ---------- (a) pulled lines vs close
    pull = collections.defaultdict(lambda: collections.Counter())
    snapdates = {a: {r[0] for r in conn.execute("select distinct game_date from nba_market.board_snapshots where bookmaker=%s and snapshot_label='close' and game_date between %s and %s", (a, frm, to))} for a in ("underdog", "prizepicks")}
    for d in dates:
        for name, app, src, lts, T, RK, size, ns, skey in sets:
            if app not in ("underdog", "prizepicks") or d not in snapdates[app]: continue
            by = B.board_legs(conn, d, src, lts); q = qb[(src, tuple(lts or ()), T, RK)]; cands = []
            for b, L in by.items():
                if b in q: cands += L[:q[b]]
            if not cands: continue
            mkr = {v: k for k, v in MK.items()}
            rows = conn.execute("""select player, market_key, side, line, snapshot_label from nba_market.board_snapshots where bookmaker=%s and game_date=%s and snapshot_label in ('window','close')
                and market_key = any(%s)""", (app, d, list(MK.keys()))).fetchall()
            idx = {"window": set(), "close": set()}; mv = {"window": {}, "close": {}}
            for pn, mk_, sd, ln, lab in rows:
                k = (key(pn), MK[mk_], sd, float(ln)); idx[lab].add(k); mv[lab].setdefault((key(pn), MK[mk_], sd), set()).add(float(ln))
            for x in cands:
                c = pull[(app, name, "reg" if x["lt"] == "regular" else "other")]
                kk = plr.get(x["pid"]);
                if not kk: continue
                got = None
                for nm in kk:
                    if (nm, x["prop"], x["side"], x["line"]) in idx["window"] or (nm, x["prop"], x["side"]) in mv["window"]: got = nm; break
                if got is None: c["not_in_window_pull"] += 1; continue
                c["legs"] += 1
                if (got, x["prop"], x["side"], x["line"]) in idx["close"]: c["still_at_close"] += 1
                elif (got, x["prop"], x["side"]) in mv["close"]:
                    c["line_moved"] += 1; c["abs_move"] += min(abs(l2 - x["line"]) for l2 in mv["close"][(got, x["prop"], x["side"])])
                else: c["gone_at_close"] += 1
    for (app, name, lt), c in sorted(pull.items()):
        n = max(c["legs"], 1)
        print(f"PULL|{app}|{name}|{lt}|avg_abs_move_when_moved={c['abs_move']/max(c['line_moved'],1):.2f}|legs_in_window={c['legs']}|not_in_window={c['not_in_window_pull']}|same_line_at_close={c['still_at_close']} ({100*c['still_at_close']/n:.1f}%)|line_moved={c['line_moved']} ({100*c['line_moved']/n:.1f}%)|gone={c['gone_at_close']} ({100*c['gone_at_close']/n:.1f}%)")
    # ---------- (b) injury hygiene timeline on pool legs (UD + PP builder pools), 2026-27 days
    inj = collections.defaultdict(dict)   # date -> key -> (first_out_ts, first_q_ts)
    for d, pn, st, ts in conn.execute("""select game_date, player_name, status, min(snapshot_ts) from nba_daily.injury_report_snapshots where game_date between %s and %s group by 1,2,3""", (frm, to)):
        if not pn: continue
        if "," in pn: last, first = pn.split(",", 1)
        else: first, last = pn.rsplit(" ", 1) if " " in pn else ("", pn)
        k = key(last) + key(first); cur = inj[d].get(k, [None, None])
        if st in ("Out", "Doubtful"): cur[0] = ts if cur[0] is None or ts < cur[0] else cur[0]
        if st == "Questionable": cur[1] = ts if cur[1] is None or ts < cur[1] else cur[1]
        inj[d][k] = cur
    tipof = {}
    for d, h, a, ts in conn.execute("select game_date, home_team_id, away_team_id, game_datetime_utc from nba_calendar.games where game_date between %s and %s", (frm, to)):
        tipof[(d, h)] = ts; tipof[(d, a)] = ts
    team = {}
    for pid, d, tid in conn.execute("select replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date between %s and %s", (frm, to)): team[(pid, d)] = tid
    has = {(pid, d): m for pid, d, m in conn.execute("select replace(player_id,'nba_',''), game_date, min from nba_stats.player_game_log where game_date between %s and %s", (frm, to))}
    tm_latest = {pid: tid for pid, tid in conn.execute("""select distinct on (replace(player_id,'nba_','')) replace(player_id,'nba_',''), team_id from nba_stats.player_game_log order by 1, game_date desc""")}
    built = {(d, a): b for d, a, b in conn.execute("select game_date, app, max(built_at) from nba_score.board_roi where game_date between %s and %s group by 1,2", (frm, to))}
    T = collections.Counter(); tot = collections.Counter()
    for d in dates:
        for appn in ("underdog", "prizepicks"):
            seen = set()
            for name, app, src, lts, Tq, RK, size, ns, skey in sets:
                if app != appn: continue
                by = B.board_legs(conn, d, src, lts); q = qb[(src, tuple(lts or ()), Tq, RK)]
                for b, L in by.items():
                    if b not in q: continue
                    for x in L[:q[b]]:
                        if x["pid"] in seen: continue
                        seen.add(x["pid"])
                        kk = plr.get(x["pid"]); fo = fq = None
                        for nm in (kk or ()):
                            if nm in inj[d]: fo, fq = inj[d][nm]; break
                        void = (x["pid"], d) not in has or (has[(x["pid"], d)] is not None and float(has[(x["pid"], d)]) == 0)
                        tip = tipof.get((d, team.get((x["pid"], d)) or tm_latest.get(x["pid"])))
                        bt = built.get((d, appn))
                        tot[(appn, "players")] += 1
                        if void:
                            tot[(appn, "void")] += 1
                            if fo is None: T[(appn, "void: never Out/Doubtful on report")] += 1
                            elif bt and fo <= bt: T[(appn, "void: Out already at board build")] += 1
                            elif tip and fo <= tip - dt.timedelta(minutes=120): T[(appn, "void: Out by T-120 (after build)")] += 1
                            elif tip and fo <= tip - dt.timedelta(minutes=60): T[(appn, "void: Out by T-60")] += 1
                            elif tip and fo <= tip - dt.timedelta(minutes=30): T[(appn, "void: Out by T-30")] += 1
                            else: T[(appn, "void: Out only after T-30")] += 1
                        elif fo is not None: T[(appn, "played although listed Out/Doubtful")] += 1
                        elif fq is not None: tot[(appn, "played_q")] += 1
    for appn in ("underdog", "prizepicks"):
        n = tot[(appn, "players")]; v = tot[(appn, "void")]
        print(f"HYG|{appn}|pool_player_days={n}|void={v} ({100*v/max(n,1):.2f}%)|played_after_Q_on_report={tot[(appn,'played_q')]}")
        for (a, k), c in sorted(T.items()):
            if a == appn: print(f"HYG|{appn}|{k}|{c}" + (f" ({100*c/max(v,1):.1f}% of voids)" if k.startswith("void") else ""))

def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    if os.environ.get("MODE", "load") == "analyze": analyze(conn)
    else: load(conn)

if __name__ == "__main__":
    main()
