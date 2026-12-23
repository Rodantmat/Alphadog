#!/usr/bin/env python3
"""FINAL SLIPS TRACKER (extra round 5, task 5; v2 round 6: builder-faithful replay + live-honest filter). Realized ROI of nba_score.final_slips (graded builder sets) vs a WALK-FORWARD expectation, with CUSUM alarms.
Writes ONLY nba_research.x_tracker (own table, rebuilt each run). Read-only on nba_score / nba_research.legs_graded / nba_stats.
Expectation (per set): replay of the live builder rules (imported from final_slips_build.py: SETS, CAP/SHARE, shrink_profit, N1/N2, T/RK) on nba_research.legs_graded,
day by day on 2026-27 days with qualification fitted ONLY on days before that day (walk-forward). Void-free (legs_graded has no voids) -> mu_ref = replay mean - HAIRCUT
(default 1.5 ROI pts per slip, the non-oracle gap measured in round 3) ; sd_slip = std of per-slip profit in the replay (pooled).
Day statistic z_d = (mean live profit per slip on day d - mu_ref) / (sd_slip/sqrt(n_d)). Second track vs BREAK-EVEN (cusum0_lo) because the replay expectation is itself noisy (SE 14-30 pts on 50-135 slips). One-sided CUSUM on losses: S_d = max(0, S_{d-1} - z_d - K), alarm if S >= H
(K=.5, H=4 -> ARL0 ~168 days under H0; detects a -1 sd/day shift in ~8 days). Upper CUSUM reported too (informational). cum_z = overall (cum profit - cum expected)/(sd sqrt(cum n)).
Rows: kind='wf' (replay day), 'day' (live day), 'summary' (one per set, latest state). Env: HAIRCUT=.015  K=.5  H=4  START=2026-07-01  DRY=1"""
import os, sys, re, json, math, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg
import final_slips_build as B

HAIR = float(os.environ.get("HAIRCUT", ".015")); K = float(os.environ.get("K", ".5")); H = float(os.environ.get("H", "4"))
LIVE_TBL = os.environ.get("LIVE_TBL", "nba_score.final_slips")
assert LIVE_TBL in ("nba_score.final_slips", "nba_research.x_final_slips_test")   # test hook: DRY=1 with the test table
START = dt.date.fromisoformat(os.environ.get("START", "2026-07-01"))
SEASON2 = dt.date(2026, 7, 1)
DDL = """create table if not exists nba_research.x_tracker (
 kind text not null, cset text not null, game_date date not null, n_slips int, mean_profit double precision, mu_ref double precision, sd_slip double precision,
 z double precision, cusum_lo double precision, cusum_hi double precision, alarm boolean, cusum0_lo double precision, cum_n int, cum_profit double precision, cum_exp double precision, cum_z double precision,
 note text, computed_at timestamptz default now(), primary key (kind, cset, game_date))"""


def load_legs(conn, app):
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult, coalesce(hit_rate_d, hit_rate_est), hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
    return rows


def replay(conn):
    """returns {set: {date: [profit per slip]}} (walk-forward)."""
    tm = {}
    for pid, d, tid in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tm[(pid, d)] = tid
    cache = {}
    def legs(app):
        if app not in cache: cache[app] = load_legs(conn, app)
        return cache[app]
    if hasattr(B, "SETS"): sets = list(B.SETS)
    else:  # r7: builder v3.7 SPECS -> flat (name, app, src, lts, T, RK, size, ns, skey) per stage; multi-stage names get the pay-kind suffix (UDBR_S2)
        sets = []
        for sp in B.SPECS:
            if sp["name"] in getattr(B, "V38", ()): continue   # v3.8 stake-0 shadow sets are not replayed here (they would change the shared sd fallback of the v3.7 lines); tracked by the research forward-test tables
            for size, ns, T, RK, key in sp["stages"]:
                nm = f"{sp['name']}_{B.PAY[(sp['app'], size)][0]}{size}" if len(sp["stages"]) > 1 else sp["name"]
                sets.append((nm, sp["app"], sp["src"], sp["lts"], T, RK, size, ns, key if key in ("sr", "hre", "ev") else "sr"))
    out = {s[0]: collections.defaultdict(list) for s in sets}
    # per set: day -> bucket -> sorted legs ; incremental aggregates
    prep = {}
    for name, app, src, lts, T, RK, size, ns, skey in sets:
        by = collections.defaultdict(lambda: collections.defaultdict(list))
        for d, s, p, lt, w, m, k, h, pid in legs(src):
            if lts and lt not in lts: continue
            mm = float(m) / 1.7857 if src == "underdog" else 1.0
            by[d][(s, p, lt)].append(dict(d=d, k=float(k or 0) * mm, h=float(h), won=float(w), mm=mm, pid=pid, b=(s, p, lt)))  # v2: rank/fill key = hit_rate x MM (UD) like the builder
        own = None
        if app != src:
            own = {(d, pid, p, s): float(w) for d, s, p, lt, w, m, k, h, pid in legs(app) if (not lts or lt in lts)}
        prep[name] = (by, own)
    days = sorted({d for name in prep for d in prep[name][0]})
    agg = {name: collections.defaultdict(lambda: [0, 0.0]) for name in prep}
    cfg = {s[0]: s for s in sets}
    for d in days:
        udprior = []
        for name, app, src, lts, T, RK, size, ns, skey in sets:
            by, own = prep[name]
            day = by.get(d, {})
            ranked = {}
            for b, L in day.items():
                L.sort(key=lambda x: -x["k"]); ranked[b] = L
            if d >= START:
                a = agg[name]; qb = {}
                for (b, r, k), v in a.items():
                    if k != 1: continue
                    v2 = a.get((b, r, 2)) or [0, 0.0]
                    n = v[0] + v2[0]; tot = v[1] + v2[1]
                    # v2 (round 6): builder's pooled rule: n>=N1 and v>=T, veto when 2026-27 has n>=N2 and v2<T
                    if n >= B.N1 and tot / n >= T and not (v2[0] >= B.N2 and v2[1] / v2[0] < T): qb[b] = max(qb.get(b, 0), r)
                # NOTE: the repo builder's qualify() may differ (pooled rule in other versions); this replay mirrors the rule via the same constants only if v3.3 -> see note in output
                cands = []
                for b, L in ranked.items():
                    if b in qb:
                        for x in L[:qb[b]]:
                            tid = tm.get((x["pid"], d))
                            if tid is None: continue
                            if own is not None:
                                kk = (d, x["pid"], b[1], b[0])
                                if kk not in own: continue
                                x = dict(x, won=own[kk], mm=1.0)
                            cands.append(dict(x, team=tid))
                cands.sort(key=lambda x: -x["k"])
                prior = []   # v2: builder builds every set with an empty prior
                slips = []; pc = collections.Counter()
                for S in prior:
                    for x in S: pc[x["pid"]] += 1
                allsl = list(prior)
                for _ in range(ns):
                    cur, ts, ps = [], set(), set()
                    for c in cands:
                        if len(cur) == size: break
                        if c["team"] in ts or c["pid"] in ps or pc[c["pid"]] >= B.CAP: continue
                        if any(len((ps | {c["pid"]}) & {y["pid"] for y in S}) > B.SHARE for S in allsl): continue
                        cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
                    if len(cur) < size: break
                    allsl.append(cur); slips.append(cur)
                    for c in cur: pc[c["pid"]] += 1
                    hits = sum(1 for c in cur if c["won"] == 1.0); mm = 1.0; mmw = 1.0
                    for c in cur:
                        mm *= c["mm"]
                        if c["won"] == 1.0: mmw *= c["mm"]
                    out[name][d].append(B.shrink_profit(app, size, size, hits, mm, mmw))
                if app == "underdog": udprior += slips
            # add today's legs to the aggregates AFTER using them (walk-forward)
            a = agg[name]; blk = 2 if d >= SEASON2 else 1
            for b, L in ranked.items():
                for i, x in enumerate(L[:RK]):
                    for r in range(i + 1, RK + 1):
                        v = a[(b, r, blk)]; v[0] += 1; v[1] += x["won"] * x["mm"]
    return out


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    wf = replay(conn); rows = []
    ref = {}
    for name, dd in wf.items():
        xs = [p for d in dd for p in dd[d]]
        if len(xs) < 20: print(f"TRACK|{name}|replay too short ({len(xs)} slips)"); continue
        mu = sum(xs) / len(xs); sd = math.sqrt(sum((x - mu) ** 2 for x in xs) / (len(xs) - 1))
        ref[name] = (mu - HAIR, sd, mu, len(xs), len(dd))
        print(f"TRACK|WF|{name}|days={len(dd)}|slips={len(xs)}|replay_roi={100*mu:+.1f}%|mu_ref={100*(mu-HAIR):+.1f}%|sd_slip={sd:.2f}|se_of_mu={100*sd/math.sqrt(len(xs)):.1f}pts (iid)")
        for d, L in sorted(dd.items()): rows.append(("wf", name, d, len(L), sum(L) / len(L), mu - HAIR, sd, None, None, None, None, None, None, None, None, None, "walk-forward replay day"))
    sd_fb = max([v[1] for v in ref.values()] or [2.3])
    for nm in ("UD2", "UD4", "PP5", "SL5", "FL5"):
        if nm not in ref: ref[nm] = (0.0, sd_fb, 0.0, 0, 0); print(f"TRACK|WF|{nm}|no replay expectation (<20 slips) -> reference = break-even 0, sd fallback {sd_fb:.2f}")
    live = collections.defaultdict(lambda: collections.defaultdict(list))
    q = f"""select f.game_date, f.cand, f.profit from {LIVE_TBL} f left join (select game_date, min(game_datetime_utc) ft from nba_calendar.games group by 1) t using (game_date)
        where f.status='graded' and f.profit is not null and coalesce(f.payout_note,'') not like 'BACKFILL/%%'
          and (t.ft is null or f.built_at <= t.ft) order by 1"""   # v2: live-honest rows only (built before the slate's first tip, not BACKFILL)
    nall = conn.execute(f"select count(*) from {LIVE_TBL} where status='graded' and profit is not null").fetchone()[0]
    for d, cand, p in conn.execute(q):
        nm = re.sub(r"_\d+$", "", cand)
        if nm in ref: live[nm][d].append(p)
    nlive = sum(len(v) for dd in live.values() for v in dd.values())
    print(f"TRACK|live-honest graded slips={nlive} of {nall} graded rows (rest built after the first tip / BACKFILL, excluded)")
    for name in ref:
        mu, sd = ref[name][0], ref[name][1]; lo = hi = lo0 = 0.0; cn = 0; cp = 0.0; alarm = False
        for d in sorted(live[name]):
            L = live[name][d]; n = len(L); m = sum(L) / n; z = (m - mu) / (sd / math.sqrt(n))
            z0 = m / (sd / math.sqrt(n)); lo0 = max(0.0, lo0 - z0 - K)   # second track: vs BREAK-EVEN (0), the expectation itself is noisy
            lo = max(0.0, lo - z - K); hi = max(0.0, hi + z - K); cn += n; cp += sum(L); ce = mu * cn
            czv = (cp - ce) / (sd * math.sqrt(cn)); alarm = alarm or lo >= H
            rows.append(("day", name, d, n, m, mu, sd, z, lo, hi, lo >= H, lo0, cn, cp, ce, czv, ""))
        if cn:
            print(f"TRACK|LIVE|{name}|days={len(live[name])}|slips={cn}|live_roi={100*cp/cn:+.1f}%|expected={100*mu:+.1f}%|cum_z={czv:+.2f}|cusum_lo={lo:.2f}|cusum_hi={hi:.2f}|alarm={'YES' if lo >= H else 'no'}|cusum_vs_breakeven_lo={lo0:.2f}|alarm0={'YES' if lo0 >= H else 'no'}")
            rows.append(("summary", name, max(live[name]), cn, cp / cn, mu, sd, None, lo, hi, lo >= H, lo0, cn, cp, mu * cn, czv, f"live days={len(live[name])}; alarm_ever={alarm}"))
        else:
            print(f"TRACK|LIVE|{name}|no graded live slips yet|expected={100*mu:+.1f}%")
            rows.append(("summary", name, dt.date.today(), 0, None, mu, sd, None, 0.0, 0.0, False, 0.0, 0, 0.0, 0.0, None, "no graded live slips yet"))
    if os.environ.get("DRY"): print(f"TRACK|DRY|rows={len(rows)}"); return
    conn.execute("drop table if exists nba_research.x_tracker"); conn.execute(DDL)   # own table, full rebuild each run
    for r in rows:
        conn.execute("""insert into nba_research.x_tracker(kind,cset,game_date,n_slips,mean_profit,mu_ref,sd_slip,z,cusum_lo,cusum_hi,alarm,cusum0_lo,cum_n,cum_profit,cum_exp,cum_z,note)
            values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", r)
    print(f"TRACK|wrote {len(rows)} rows to nba_research.x_tracker")


if __name__ == "__main__":
    main()


