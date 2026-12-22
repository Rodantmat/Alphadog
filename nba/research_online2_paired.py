#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - ONLINE front round 2: paired flag test on the research_pool_slips evaluator.
Same candidate pool / greedy slips / pricing as nba/research_pool_slips.py (SQL text for legs kept identical so the
row order and baseline reproduce exactly). Extra features come from separate lookups.
Env same as research_pool_slips (APP, PRICE, LTS, T, RK, SIZES (single), NS (single), CAP, SHARE) plus:
  VOIDP  comma list of per-leg DNP/void probabilities for the no-late-recheck model (default 0.02,0.035,0.05)
Prints: BASE|, COV|, PROBE| (leg-level, flagged vs not, inside the candidate pool), PAIR| (slip-level swap/drop), VOID|."""
import os, datetime as dt, collections, random, statistics
import numpy as np, psycopg
D = dt.date.fromisoformat
T = float(os.environ.get("T", ".535")); RK = int(os.environ.get("RK", "3"))
N1 = int(os.environ.get("N1", "60")); N2 = int(os.environ.get("N2", "15"))
SIZE = int(os.environ.get("SIZES", "4")); NS = int(os.environ.get("NS", "6"))
APP = os.environ.get("APP", "underdog"); PRICE = os.environ.get("PRICE", "UD")
LTS = os.environ.get("LTS", "").split(",") if os.environ.get("LTS") else None
CAP = int(os.environ.get("CAP", "2")); SHARE = int(os.environ.get("SHARE", "1"))
VOIDP = [float(x) for x in os.environ.get("VOIDP", "0.02,0.035,0.05").split(",")]
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}
FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
def blk(d): return 2 if d >= D("2026-07-01") else 1
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
def payud(n, flex, legs):
    h = sum(l["won"] for l in legs); mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]
        if h == n: return top * mmall
        if h == n - 1: return sec * mmw
        return 0.0
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)
def pay(n, flex, legs):
    h = sum(l["won"] for l in legs)
    if PRICE == "PP": return (PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0))
    return payud(n, flex, legs)
def slip_pnl(legs):
    n = len(legs)
    if n < 2: return 0.0
    return pay(n, n >= 3, legs) - 1.0

def stats(res, tag):
    """res: list of (date, pnl). returns dict + prints"""
    dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for d, x in res: dd[d] += x; cnt[d] += 1
    ds = sorted(dd); x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds])
    m27 = np.array([d >= D("2026-07-01") for d in ds]); m26 = ~m27
    def roi(m): return 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x:
        run = run + 1 if v < 0 else 0; bst = max(bst, run)
    s = dict(roi=roi(np.ones(len(ds), bool)), r26=roi(m26), r27=roi(m27), spd=n.mean(), nsl=int(n.sum()), ld=100 * (x < 0).mean(), run=bst, dd=mdd, units=x.sum(), days=len(ds), d26=int(m26.sum()), d27=int(m27.sum()))
    print(f"{tag}|slips={s['nsl']}|slips/day={s['spd']:.2f}|ROI={s['roi']:+.1f}%|ROI2526={s['r26']:+.1f}%({s['d26']}d)|ROI2627={s['r27']:+.1f}%({s['d27']}d)|units={s['units']:+.1f}|losedays={s['ld']:.0f}%|lose_run={s['run']}d|maxDD={s['dd']:.1f}u", flush=True)
    return s

def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (APP,)).fetchall()
    # ---- extra features (separate lookups; do not touch ordering of rows) ----
    gl = {}   # (pid,date) -> (game_id, home)
    starts = collections.defaultdict(list)  # pid -> [(date, is_starter)]
    for pid, gd, gid, mu, st in conn.execute("""select replace(l.player_id,'nba_',''), l.game_date, l.game_id, l.matchup, s.is_starter from nba_stats.player_game_log l
        left join nba_stats.player_game_starter_status s on s.game_id=l.game_id and s.player_id=l.player_id where l.game_date>=date '2025-07-01'"""):
        gl[(pid, gd)] = (gid, (" vs. " in (mu or "")), st)
        if st is not None: starts[pid].append((gd, 1 if st else 0))
    trail = {}
    for pid, L in starts.items():
        L.sort()
        for i, (gd, st) in enumerate(L):
            prev = [v for _, v in L[max(0, i - 10):i]]
            trail[(pid, gd)] = (sum(prev) / len(prev)) if len(prev) >= 5 else None
    line = {}
    for gd, pid, p_, s_, lt, h, ln in conn.execute("""select game_date, replace(player_id,'nba_',''), prop, side, line_type, hit_rate_est, line from nba_research.legs_graded where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (APP,)):
        line[(gd, pid, p_, s_, lt, round(float(h), 6))] = float(ln) if ln is not None else None
    OTHER = "prizepicks" if APP == "underdog" else ("underdog" if APP == "prizepicks" else None)
    oth = {}
    if OTHER:
        for gd, pid, p_, s_, ln in conn.execute("select game_date, replace(player_id,'nba_',''), prop, side, avg(line) from nba_research.legs_graded where app=%s and line_type='regular' and game_date>=date '2025-07-01' group by 1,2,3,4", (OTHER,)):
            oth[(gd, pid, p_, s_)] = float(ln)
    gm = {}
    for gid, hs, tot in conn.execute("""select m.game_id, percentile_cont(0.5) within group (order by s.point) filter (where s.market='spreads' and s.outcome=s.home_team),
        percentile_cont(0.5) within group (order by s.point) filter (where s.market='totals' and s.outcome='Over')
        from nba_market.game_lines_snapshots s join nba_market.event_game_map m on m.event_id=s.event_id where s.snapshot_label='morning' and s.game_date>=date '2025-07-01' group by 1"""):
        gm[gid] = (float(hs) if hs is not None else None, float(tot) if tot is not None else None)
    # ---- identical pool construction ----
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid in rows:
        if LTS and lt not in LTS: continue
        by[(d, s, p, lt)].append((float(h), float(w), float(mm if APP == 'underdog' else 1.0), pid))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid) in enumerate(L[:RK]):
            l = dict(d=d, s=s, p=p, lt=lt, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=tmm.get((pid, d)), blk=blk(d))
            g = gl.get((pid, d))
            if g:
                l["gid"] = g[0]; l["home"] = g[1]; l["st"] = g[2]
                hs, tot = gm.get(g[0], (None, None)); l["asp"] = abs(hs) if hs is not None else None; l["tot"] = tot
            else: l["gid"] = l["st"] = l["asp"] = l["tot"] = None
            l["trail"] = trail.get((pid, d))
            ln = line.get((d, pid, p, s, lt, round(h, 6)))
            o = oth.get((d, pid, p, s))
            l["xfav"] = None if (ln is None or o is None or lt != "regular") else ((o - ln) if s == "Over" else (ln - o))
            legs.append(l)
    agg = collections.defaultdict(lambda: [0, 0.0, 0, 0.0])
    for l in legs:
        for r in range(l["rk"], RK + 1):
            a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qual = {}
    for (b, r, k), a in list(agg.items()):
        if k != 1: continue
        a2 = agg.get((b, r, 2))
        if not a2: continue
        v1, v2 = a[1] / a[0], a2[1] / a2[0]
        if a[0] >= N1 and a2[0] >= N2 and v1 >= T and v2 >= T: qual[(b, r)] = (v1, v2, a[0], a2[0])
    print(f"CFG|APP={APP}|T={T}|RK={RK}|SIZE={SIZE}|NS={NS}|qualified={len(qual)}", flush=True)
    qb = {}
    for (b, r), v in qual.items(): qb[b] = max(qb.get(b, 0), r)
    day = collections.defaultdict(list)
    for l in legs:
        if l["b"] in qb and l["rk"] <= qb[l["b"]] and l["team"] is not None: day[l["d"]].append(l)
    pool = [l for d in day for l in day[d]]
    tots = sorted(l["tot"] for l in pool if l["tot"] is not None)
    q25 = tots[len(tots) // 4] if tots else 0; q75 = tots[3 * len(tots) // 4] if tots else 0
    print(f"COV|pool_legs={len(pool)}|with_spread={sum(1 for l in pool if l['asp'] is not None)}|with_total={sum(1 for l in pool if l['tot'] is not None)}|with_trail={sum(1 for l in pool if l['trail'] is not None and l['st'] is not None)}|with_xfav={sum(1 for l in pool if l['xfav'] is not None)}|tot_q25={q25}|tot_q75={q75}", flush=True)
    # ---- flags ----
    F = {
        "XA_harderline": lambda l: l["xfav"] is not None and l["xfav"] < 0,
        "BL9_over": lambda l: l["s"] == "Over" and l["asp"] is not None and l["asp"] >= 9,
        "BL11_over": lambda l: l["s"] == "Over" and l["asp"] is not None and l["asp"] >= 11,
        "BL13_over": lambda l: l["s"] == "Over" and l["asp"] is not None and l["asp"] >= 13,
        "BL11_any": lambda l: l["asp"] is not None and l["asp"] >= 11,
        "LOWTOT_over": lambda l: l["s"] == "Over" and l["tot"] is not None and l["tot"] <= q25,
        "HITOT_under": lambda l: l["s"] == "Under" and l["tot"] is not None and l["tot"] >= q75,
        "ROLE_demoted_over": lambda l: l["s"] == "Over" and l["st"] is not None and not l["st"] and l["trail"] is not None and l["trail"] >= .7,
        "ROLE_promoted_under": lambda l: l["s"] == "Under" and l["st"] is not None and l["st"] and l["trail"] is not None and l["trail"] <= .3,
    }
    F["COMBO_BL11o+ROLE"] = lambda l: F["BL11_over"](l) or F["ROLE_demoted_over"](l)
    F["COMBO_all"] = lambda l: F["BL11_over"](l) or F["ROLE_demoted_over"](l) or F["XA_harderline"](l) or F["LOWTOT_over"](l)
    # ---- leg-level probe inside the candidate pool ----
    for nm, f in F.items():
        out = []
        for blkn, lab in ((1, "2526"), (2, "2627")):
            fl = [l for l in pool if l["blk"] == blkn and f(l)]; nf = [l for l in pool if l["blk"] == blkn and not f(l)]
            def m(L): return (len(L), (np.mean([x["won"] for x in L]) if L else float("nan")), (np.mean([x["won"] * x["mm"] for x in L]) if L else float("nan")))
            a, b = m(fl), m(nf)
            out.append(f"{lab}: flagged n={a[0]} wr={a[1]:.3f} v={a[2]:.3f} | rest n={b[0]} wr={b[1]:.3f} v={b[2]:.3f}")
        print(f"PROBE|{nm}|" + " || ".join(out), flush=True)
    # ---- baseline slips (identical greedy) ----
    def build():
        sl = {}
        for d in sorted(day):
            C = sorted(day[d], key=lambda x: -x["hre"])
            slips = []; ps_l = []; pc = {}
            for _ in range(NS):
                cur = []; ts = set(); ps = set()
                for c in C:
                    if len(cur) == SIZE: break
                    if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                    if any(len((ps | {c["pid"]}) & u) > SHARE for u in ps_l): continue
                    cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
                if len(cur) < SIZE: break
                slips.append(cur); ps_l.append(ps)
                for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
            if slips: sl[d] = slips
        return sl
    base = build()
    bres = [(d, slip_pnl(s)) for d in sorted(base) for s in base[d]]
    bs = stats(bres, "BASE")
    # ---- paired variants ----
    def variant(f, action):
        out = {}; changed = 0; dropped = 0
        for d, slips in base.items():
            C = sorted(day[d], key=lambda x: -x["hre"])
            cur_slips = [list(s) for s in slips]; keep = [True] * len(cur_slips)
            for i in range(len(cur_slips)):
                bad = [c for c in cur_slips[i] if f(c)]
                if not bad: continue
                changed += 1
                if action == "drop": keep[i] = False; dropped += 1; continue
                others = [s for j, s in enumerate(cur_slips) if j != i and keep[j]]
                pc = collections.Counter(c["pid"] for s in others for c in s)
                new = [c for c in cur_slips[i] if not f(c)]
                ok = True
                for _ in bad:
                    ps = {c["pid"] for c in new}; ts = {c["team"] for c in new}
                    rep = None
                    for c in C:
                        if f(c) or c["pid"] in ps or c["team"] in ts or pc.get(c["pid"], 0) >= CAP: continue
                        if any(len((ps | {c["pid"]}) & {x["pid"] for x in u}) > SHARE for u in others): continue
                        rep = c; break
                    if rep is None: ok = False; break
                    new.append(rep)
                if ok and len(new) == SIZE: cur_slips[i] = new
                else: keep[i] = False; dropped += 1
            out[d] = (cur_slips, keep)
        return out, changed, dropped
    random.seed(7)
    for nm, f in F.items():
        for action in ("swap", "drop"):
            out, changed, dropped = variant(f, action)
            vres = []; pairs = collections.defaultdict(lambda: [0.0, 0.0])   # day -> [base units on changed slips, var units on same]
            for d in sorted(base):
                cs, keep = out[d]
                for i, s in enumerate(cs):
                    if keep[i]: vres.append((d, slip_pnl(s)))
                    if s is not base[d][i] and [id(c) for c in s] != [id(c) for c in base[d][i]] or not keep[i]:
                        pairs[d][0] += slip_pnl(base[d][i]); pairs[d][1] += (slip_pnl(s) if keep[i] else 0.0)
            if len(vres) < 20: print(f"PAIR|{nm}|{action}|too few"); continue
            s = stats(vres, f"PAIR|{nm}|{action}|chg={changed}|drp={dropped}")
            db = [(pairs[d][1] - pairs[d][0]) for d in pairs]
            tb = sum(v[0] for v in pairs.values()); tv = sum(v[1] for v in pairs.values())
            if db:
                bs_ = []
                for _ in range(1000):
                    sm = [random.choice(db) for _ in db]; bs_.append(sum(sm))
                bs_.sort()
                print(f"PAIRD|{nm}|{action}|changed_slips_base_units={tb:+.1f}|same_slips_variant_units={tv:+.1f}|delta={tv - tb:+.1f}|CI95=[{bs_[25]:+.1f},{bs_[975]:+.1f}]|days={len(db)}|dROI_pts={s['roi'] - bs['roi']:+.1f}|dDD={s['dd'] - bs['dd']:+.1f}u", flush=True)
    # ---- no-late-recheck void model ----
    import itertools
    for p in [0.0] + VOIDP:
        res = []
        for d in sorted(base):
            for s in base[d]:
                n = len(s); e = 0.0
                for mask in itertools.product((0, 1), repeat=n):   # 1 = void
                    pr = 1.0
                    for m in mask: pr *= p if m else 1 - p
                    if pr == 0: continue
                    rem = [c for c, m in zip(s, mask) if not m]
                    e += pr * slip_pnl(rem)
                res.append((d, e))
        stats(res, f"VOID|p={p}")

if __name__ == "__main__": main()
