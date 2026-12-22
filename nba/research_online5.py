#!/usr/bin/env python3
"""RESEARCH (READ-ONLY except nba_research.x_online5_out) - ONLINE front round 5, tasks 2 and 5.
v3.5 framing (nba/final_slips_build.py): qualify buckets (side,prop,line_type) by pooled v=avg(won*MM)>=T (n>=60, veto if 26/27 n>=15 and v<T) with rank key
K=coalesce(hit_rate_d,hit_rate_est)*MM (UD) / hre (PP); fill greedily (player cap 2, distinct team, share<=1) ns slips/day.
Void-aware: every leg voids with prob VP (3.5%) independently; expected profit = exact enumeration of void subsets, voids shrink slip per builder tables
(UD flex steps one table down, PP drops one tier, <2 legs = refund).  Pairing: same slips pool, veto = flagged leg removed from candidates (swap = next best),
boost = key multiplied or flagged first.  CI = day-block bootstrap of paired per-day unit differences; placebo = NPS random flag sets with equal prevalence among eligible legs.
Env: SETS (comma list), B (2000), NPS (20), VP (.035), TASK (2|5|25), RUNTAG"""
import os, bisect, collections, datetime as dt, random
import numpy as np, psycopg
D = dt.date.fromisoformat
B = int(os.environ.get("B", "2000")); NPS = int(os.environ.get("NPS", "20")); VP = float(os.environ.get("VP", "0.035"))
TASK = os.environ.get("TASK", "25"); TAG = os.environ.get("RUNTAG", "r5a")
OUT = []; _p = print
def P(*a):
    s = " ".join(str(x) for x in a); _p(s, flush=True); OUT.append(s)
S2 = D("2026-07-01"); CAP, SHARE, N1, N2 = 2, 1, 60, 15
def blk(d): return 2 if d >= S2 else 1
rng = np.random.default_rng(11); random.seed(11)
NAMES = {"Atlanta Hawks": ["ATL"], "Boston Celtics": ["BOS"], "Brooklyn Nets": ["BKN", "BRK"], "Charlotte Hornets": ["CHA", "CHO"], "Chicago Bulls": ["CHI"], "Cleveland Cavaliers": ["CLE"], "Dallas Mavericks": ["DAL"], "Denver Nuggets": ["DEN"], "Detroit Pistons": ["DET"], "Golden State Warriors": ["GSW", "GS"], "Houston Rockets": ["HOU"], "Indiana Pacers": ["IND"], "Los Angeles Clippers": ["LAC"], "Los Angeles Lakers": ["LAL"], "Memphis Grizzlies": ["MEM"], "Miami Heat": ["MIA"], "Milwaukee Bucks": ["MIL"], "Minnesota Timberwolves": ["MIN"], "New Orleans Pelicans": ["NOP", "NO"], "New York Knicks": ["NYK", "NY"], "Oklahoma City Thunder": ["OKC"], "Orlando Magic": ["ORL"], "Philadelphia 76ers": ["PHI"], "Phoenix Suns": ["PHX", "PHO"], "Portland Trail Blazers": ["POR"], "Sacramento Kings": ["SAC"], "San Antonio Spurs": ["SAS", "SA"], "Toronto Raptors": ["TOR"], "Utah Jazz": ["UTA", "UTAH"], "Washington Wizards": ["WAS", "WSH"]}
CANON = {n: a[0] for n, a in NAMES.items()}; ABB = {x: a[0] for a in NAMES.values() for x in a}
SETS = {  # name: app, size, ns, T, RK, line types
    "UD4": ("underdog", 4, 3, .545, 4, None), "UD2": ("underdog", 2, 3, .54, 5, None),
    "UD4r": ("underdog", 4, 3, .55, 4, ["regular", "lower_payout"]), "UD2r": ("underdog", 2, 3, .55, 5, ["regular", "lower_payout"]),
    "PP5": ("prizepicks", 5, 3, .55, 5, ["regular"]),
}
PPT = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}}
def payout(app, size, surv):
    k = len(surv)
    if k < 2: return None
    hits = sum(l["won"] for l in surv); mmall = float(np.prod([l["mm"] for l in surv])); mmw = float(np.prod([l["mm"] for l in surv if l["won"]]))
    if app == "underdog":
        if size == 2 or k == 2: return 3.5 * mmall if hits == k else 0.0
        top, sec = {3: (3.25, 1.09), 4: (7.2, 1.5)}[k]
        return top * mmall if hits == k else (sec * mmw if hits == k - 1 else 0.0)
    if k == 2: return 3.0 if hits == 2 else 0.0
    return PPT[k].get(hits, 0.0)
def eprofit(app, size, legs, p):
    n = len(legs); tot = 0.0
    for mask in range(1 << n):
        pr = 1.0; surv = []
        for i in range(n):
            if mask >> i & 1: pr *= p
            else: pr *= 1 - p; surv.append(legs[i])
        po = payout(app, size, surv)
        tot += pr * (0.0 if po is None else po - 1.0)
    return tot
def load():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    R = {}
    for app in ("underdog", "prizepicks"):
        R[app] = conn.execute("""select game_date, side, prop, line_type, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), line from nba_research.legs_graded
            where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
    LN = {}
    for app in ("underdog", "prizepicks", "sleeper", "fliff"):
        m = {}
        for d, pid, prop, side, ln in conn.execute("select game_date, replace(player_id,'nba_',''), prop, side, avg(line) from nba_research.legs_graded where app=%s and line_type='regular' and game_date>=date '2025-07-01' group by 1,2,3,4", (app,)): m[(d, pid, prop, side)] = float(ln)
        LN[app] = m
    return conn, tmm, R, LN
def pool(rows, app, tmm, T, RK, lts):
    by = collections.defaultdict(list)
    for d, s, p, lt, w, m, h, hd, pid, ln in rows:
        if lts and lt not in lts: continue
        mm = float(m) / 1.7857 if app == "underdog" else 1.0
        by[(d, s, p, lt)].append((float(hd if hd is not None else h) * mm, float(w), mm, pid, float(ln)))
    legs = []; agg = collections.defaultdict(lambda: [0, 0.0])
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (k, w, mm, pid, ln) in enumerate(L[:RK]):
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, K=k, won=int(w), mm=mm, pid=pid, side=s, prop=p, lt=lt, line=ln, team=tmm.get((pid, d)), f={}))
            for r in range(i + 1, RK + 1):
                a = agg[((s, p, lt), r, blk(d))]; a[0] += 1; a[1] += w * mm
    qb = {}
    for (b, r, k), a in agg.items():
        if k != 1: continue
        a2 = agg.get((b, r, 2)) or [0, 0.0]; n = a[0] + a2[0]; tot = a[1] + a2[1]
        if n >= N1 and tot / n >= T and not (a2[0] >= N2 and a2[1] / a2[0] < T): qb[b] = max(qb.get(b, 0), r)
    day = collections.defaultdict(list)
    for l in legs:
        if l["b"] in qb and l["rk"] <= qb[l["b"]] and l["team"] is not None: day[l["d"]].append(l)
    return day
def run(day, app, size, ns, key=None, veto=None, p=VP):
    """key(c)-> sort key (higher first); veto(c)-> True to drop. returns day->units, day->slips"""
    dd = {}; cn = {}
    for d in sorted(day):
        C = [c for c in day[d] if not (veto and veto(c))]
        C.sort(key=(lambda c: -key(c)) if key else (lambda c: -c["K"]))
        slips = []; pc = {}
        for _ in range(ns):
            cur = []; ts = set(); ps = set()
            for c in C:
                if len(cur) == size: break
                if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                if any(len((ps | {c["pid"]}) & {x["pid"] for x in S}) > SHARE for S in slips): continue
                cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
            if len(cur) < size: break
            slips.append(cur)
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
        if slips: dd[d] = sum(eprofit(app, size, S, p) for S in slips); cn[d] = len(slips)
    return dd, cn
def summ(dd, cn, days):
    x = np.array([dd.get(d, 0.0) for d in days]); n = np.array([cn.get(d, 0) for d in days]); m2 = np.array([d >= S2 for d in days])
    roi = lambda m: 100 * x[m].sum() / max(n[m].sum(), 1)
    pl = n > 0; cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run_ = bst = 0
    for v, q in zip(x, n):
        if q == 0: continue
        run_ = run_ + 1 if v < 0 else 0; bst = max(bst, run_)
    return dict(sl=int(n.sum()), roi=roi(np.ones(len(days), bool)), r1=roi(~m2), r2=roi(m2), ld=100 * (x[pl] < 0).mean(), run=bst, dd=mdd, u=float(x.sum()))
def boot(base, var, days):
    diff = np.array([var.get(d, 0.0) - base.get(d, 0.0) for d in days]); idx = rng.integers(0, len(days), (B, len(days))); s = diff[idx].sum(1)
    h1 = diff[[d < S2 for d in days]].sum(); h2 = diff[[d >= S2 for d in days]].sum()
    return diff.sum(), np.percentile(s, 2.5), np.percentile(s, 97.5), np.percentile(s, 5), np.percentile(s, 95), h1, h2
def report(name, vn, day, app, size, ns, base, days, key=None, veto=None, elig=None, flag=None):
    vd, vc = run(day, app, size, ns, key, veto); v = summ(vd, vc, days); dl, lo, hi, lo9, hi9, h1, h2 = boot(base[0], vd, days)
    allc = [c for L in day.values() for c in L]; nel = [c for c in allc if (elig is None or elig(c))]; nfl = sum(1 for c in nel if flag(c)) if flag else 0
    pv = nfl / max(len(nel), 1); pl = []
    for _ in range(NPS):
        rr = {id(c): (random.random() < pv) for c in nel}
        f = lambda c, rr=rr: rr.get(id(c), False)
        if veto is not None: pd_, pc_ = run(day, app, size, ns, None, f)
        else:
            fac = BOOST[vn.split("|")[-1]] if "|" in vn else 1.0
            pd_, pc_ = run(day, app, size, ns, (lambda c, f=f, fac=fac: c["K"] * fac if f(c) else c["K"]) if fac < 99 else (lambda c, f=f: c["K"] + (10 if f(c) else 0)))
        pl.append(sum(pd_.values()) - sum(base[0].values()))
    pl = np.array(pl); rank = int((pl >= dl).sum())
    P(f"R|{name}|{vn}|flagged={nfl}/{len(nel)}|slips={v['sl']}|ROI={v['roi']:+.1f}|25/26={v['r1']:+.1f}|26/27={v['r2']:+.1f}|lose={v['ld']:.0f}%|run={v['run']}|DD={v['dd']:.1f}|dU={dl:+.1f} 95%[{lo:+.1f},{hi:+.1f}] 90%[{lo9:+.1f},{hi9:+.1f}]|dU25/26={h1:+.1f} dU26/27={h2:+.1f}|placebo mean {pl.mean():+.1f} p90 {np.percentile(pl,90):+.1f} max {pl.max():+.1f} | placebos>=actual {rank}/{NPS}")
BOOST = {"b03": 1.03, "b06": 1.06, "first": 99}
def minutes_model(conn, tmm_unused):
    """walk-forward ridge minutes model (as research_online4) -> dm_pre(pid,d) = (PRE-L10)/L10"""
    G = collections.defaultdict(list); TG = collections.defaultdict(dict)
    for r in conn.execute("""select replace(player_id,'nba_',''), game_date, team_id, matchup, min, game_id from nba_stats.player_game_log where game_date>=date '2024-10-01' and min is not null order by game_date"""):
        pid, d, tm, mu, mi, gid = r; home = " vs. " in mu; ab = mu.split()[0]; opp = mu.split()[-1]
        G[pid].append((d, float(mi), ab, opp, home, gid)); TG[ab].setdefault(d, 1)
    TLD = {ab: sorted(v) for ab, v in TG.items()}
    import statistics as st
    tot = collections.defaultdict(list); spr = collections.defaultdict(list)
    for d, h, a, m, o, p in conn.execute("select game_date,home_team,away_team,market,outcome,point from nba_market.game_lines_snapshots where snapshot_label='morning' and market in ('totals','spreads') and point is not null and game_date>=date '2025-07-01'"):
        c = CANON.get(h)
        if not c: continue
        if m == "totals" and str(o).lower() == "over": tot[(d, c)].append(float(p))
        elif m == "spreads" and o == h: spr[(d, c)].append(float(p))
    TOT = {k: st.median(v) for k, v in tot.items()}; SPR = {k: st.median(v) for k, v in spr.items()}
    X = []; Y = []; DA = []; KEY = []; B10 = []
    for pid, gl in G.items():
        for i in range(10, len(gl)):
            d, mi, ab, opp, home, gid = gl[i]; prev = gl[max(0, i - 30):i]
            if len(prev) < 10: continue
            m = [x[1] for x in prev]; m10 = np.mean(m[-10:]); m5 = np.mean(m[-5:]); m3 = np.mean(m[-3:]); m30 = np.mean(m); sd10 = np.std(m[-10:])
            gap = (d - prev[-1][0]).days; tld = TLD.get(ab, [])
            missed = max(0, bisect.bisect_left(tld, d) - bisect.bisect_right(tld, prev[-1][0])) if tld else 0
            hab = ABB.get(ab if home else opp); sp = SPR.get((d, hab)); tt = TOT.get((d, hab))
            if sp is not None: tsp = sp if home else -sp; ab_sp = abs(sp); fav = 1.0 if tsp < 0 else 0.0
            else: ab_sp = 0.0; fav = 0.0
            miss = 0.0 if sp is not None else 1.0; blow = max(ab_sp - 7, 0.0)
            X.append([m10, m5, m3, m30, sd10, min(gap, 7), 1.0 if gap <= 1 else 0.0, min(missed, 6), 1.0 if home else 0.0, ab_sp, blow, fav, miss, m10 / 36 * blow, m10 / 36 * ab_sp, 1.0 if m10 >= 28 else 0.0, (tt or 220.0) / 220 - 1, m10 * miss])
            Y.append(mi); DA.append(d.toordinal()); KEY.append((pid, d)); B10.append(m10)
    X = np.array(X); Y = np.array(Y); DA = np.array(DA); B10 = np.array(B10)
    def fit(A, y, lam=20.0):
        mu = A.mean(0); sd = A.std(0) + 1e-9; Z = np.c_[(A - mu) / sd, np.ones(len(A))]; R = lam * np.eye(Z.shape[1]); R[-1, -1] = 0
        return mu, sd, np.linalg.solve(Z.T @ Z + R, Z.T @ y)
    def pred(mod, A): mu, sd, w = mod; return np.c_[(A - mu) / sd, np.ones(len(A))] @ w
    PRE = np.full(len(Y), np.nan)
    for (yy, mo) in sorted({(dt.date.fromordinal(int(x)).year, dt.date.fromordinal(int(x)).month) for x in DA if x >= D("2025-07-01").toordinal()}):
        start = dt.date(yy, mo, 1).toordinal(); end = dt.date(yy + (mo == 12), mo % 12 + 1, 1).toordinal(); tr = DA < start; te = (DA >= start) & (DA < end)
        if tr.sum() < 5000 or te.sum() == 0: continue
        PRE[te] = pred(fit(X[tr], Y[tr]), X[te])
    ok = ~np.isnan(PRE)
    P(f"MINMODEL|player-games={len(Y)}|predicted={int(ok.sum())}|MAE PRE {np.abs(Y-PRE)[ok].mean():.2f} vs L10 {np.abs(Y-B10)[ok].mean():.2f}")
    return {KEY[i]: (PRE[i] - B10[i]) / B10[i] for i in range(len(Y)) if ok[i] and B10[i] > 0}, G
def main():
    conn, tmm, R, LN = load(); P(f"LOAD|UD rows={len(R['underdog'])} PP rows={len(R['prizepicks'])}")
    DM = None
    if "2" in TASK: DM, G = minutes_model(conn, tmm)
    names = [s for s in os.environ.get("SETS", "UD4,UD2,UD4r,UD2r,PP5").split(",")]
    for nm in names:
        app, size, ns, T, RK, lts = SETS[nm]; day = pool(R[app], app, tmm, T, RK, lts); days = sorted(day)
        allc = [c for L in day.values() for c in L]
        base = run(day, app, size, ns); b = summ(base[0], base[1], days); b0 = summ(*run(day, app, size, ns, p=0.0), days)
        P(f"BASE|{nm}|T={T} RK={RK} lts={lts}|days={len(days)}|cands={len(allc)}|slips={b['sl']}|ROI={b['roi']:+.1f} (void3.5%) / {b0['roi']:+.1f} (p=0)|25/26={b['r1']:+.1f}|26/27={b['r2']:+.1f}|lose={b['ld']:.0f}%|run={b['run']}|DD={b['dd']:.1f}|units={b['u']:+.1f}")
        if DM is not None:
            for c in allc:
                c["dm"] = DM.get((c["pid"], c["d"]))
            cov = sum(1 for c in allc if c["dm"] is not None); P(f"COVER|{nm}|dm available {cov}/{len(allc)}")
            ov = lambda c: c["side"] == "Over"; un = lambda c: c["side"] == "Under"
            for th in (.05, .08, .12):
                fl = (lambda c, th=th: c["side"] == "Over" and c["dm"] is not None and c["dm"] <= -th)
                report(nm, f"Over dm<=-{int(th*100)}% veto", day, app, size, ns, base, days, veto=fl, elig=ov, flag=fl)
                # leg-level
                f1 = [c for c in allc if fl(c)]; r1 = [c for c in allc if ov(c) and not fl(c)]
                for k in (1, 2):
                    a = [c for c in f1 if blk(c["d"]) == k]; z = [c for c in r1 if blk(c["d"]) == k]
                    if a and z: P(f"LEG|{nm}|Over dm<=-{int(th*100)}%|season {k}|n={len(a)} wr={np.mean([c['won'] for c in a]):.3f} v={np.mean([c['won']*c['mm'] for c in a]):.3f} | rest n={len(z)} wr={np.mean([c['won'] for c in z]):.3f} v={np.mean([c['won']*c['mm'] for c in z]):.3f}")
            for th in (.08, .12):
                fl = (lambda c, th=th: c["side"] == "Under" and c["dm"] is not None and c["dm"] >= th)
                f1 = [c for c in allc if fl(c)]; r1 = [c for c in allc if un(c) and not fl(c)]
                for k in (1, 2):
                    a = [c for c in f1 if blk(c["d"]) == k]; z = [c for c in r1 if blk(c["d"]) == k]
                    if a and z: P(f"LEG|{nm}|Under dm>=+{int(th*100)}%|season {k}|n={len(a)} wr={np.mean([c['won'] for c in a]):.3f} v={np.mean([c['won']*c['mm'] for c in a]):.3f} | rest n={len(z)} wr={np.mean([c['won'] for c in z]):.3f} v={np.mean([c['won']*c['mm'] for c in z]):.3f}")
                for bn, fac in BOOST.items():
                    kf = (lambda c, fl=fl, fac=fac: (c["K"] * fac if fac < 99 else c["K"] + 10) if fl(c) else c["K"])
                    report(nm, f"Under dm>=+{int(th*100)}% boost|{bn}", day, app, size, ns, base, days, key=kf, elig=un, flag=fl)
            flo = lambda c: c["side"] == "Over" and c["dm"] is not None and c["dm"] <= -.12
            flu = lambda c: c["side"] == "Under" and c["dm"] is not None and c["dm"] >= .12
            kj = lambda c: c["K"] * 1.06 if flu(c) else c["K"]
            # joint (veto + boost): placebo not defined for joint -> reuse veto placebo prevalence only
            vd, vc = run(day, app, size, ns, kj, flo); v = summ(vd, vc, days); dl, lo, hi, lo9, hi9, h1, h2 = boot(base[0], vd, days)
            P(f"R|{nm}|JOINT Over<=-12% veto + Under>=+12% boost b06|slips={v['sl']}|ROI={v['roi']:+.1f}|25/26={v['r1']:+.1f}|26/27={v['r2']:+.1f}|lose={v['ld']:.0f}%|run={v['run']}|DD={v['dd']:.1f}|dU={dl:+.1f} 95%[{lo:+.1f},{hi:+.1f}]|dU25/26={h1:+.1f} dU26/27={h2:+.1f}|no placebo")
        if "5" in TASK:
            oth = ["prizepicks"] if app == "underdog" else ["underdog"]
            if app == "underdog": oth += ["sleeper", "fliff"]
            for o in oth:
                M = LN[o]
                for c in allc:
                    if c["lt"] != "regular": c["f"]["x_" + o] = None; continue
                    ol = M.get((c["d"], c["pid"], c["prop"], c["side"]))
                    if ol is None: c["f"]["x_" + o] = None
                    else:
                        diff = (ol - c["line"]) if c["side"] == "Under" else (c["line"] - ol)   # >0: own line harder than other app
                        c["f"]["x_" + o] = "hard" if diff > 1e-9 else ("easy" if diff < -1e-9 else "same")
                cov = collections.Counter(c["f"]["x_" + o] for c in allc)
                P(f"XCOVER|{nm}|vs {o}|" + " ".join(f"{k}={v}" for k, v in cov.items()))
                for k in (1, 2):
                    for fv in ("hard", "easy", "same"):
                        a = [c for c in allc if c["f"]["x_" + o] == fv and blk(c["d"]) == k]
                        if len(a) >= 5: P(f"XLEG|{nm}|vs {o}|{fv}|season {k}|n={len(a)} wr={np.mean([c['won'] for c in a]):.3f} v={np.mean([c['won']*c['mm'] for c in a]):.3f}")
                    z = [c for c in allc if blk(c["d"]) == k]
                    if z: P(f"XLEG|{nm}|vs {o}|ALL pool|season {k}|n={len(z)} wr={np.mean([c['won'] for c in z]):.3f} v={np.mean([c['won']*c['mm'] for c in z]):.3f}")
                hard = lambda c, o=o: c["f"].get("x_" + o) == "hard"; easy = lambda c, o=o: c["f"].get("x_" + o) == "easy"
                el = lambda c, o=o: c["f"].get("x_" + o) is not None
                report(nm, f"vs {o}: veto own-line harder", day, app, size, ns, base, days, veto=hard, elig=el, flag=hard)
                for bn, fac in BOOST.items():
                    if bn == "b06": continue
                    kf = (lambda c, easy=easy, fac=fac: (c["K"] * fac if fac < 99 else c["K"] + 10) if easy(c) else c["K"])
                    report(nm, f"vs {o}: boost own-line easier|{bn}", day, app, size, ns, base, days, key=kf, elig=el, flag=easy)
    try:
        conn.execute("create table if not exists nba_research.x_online5_out(tag text, ts timestamptz default now(), line text)")
        with conn.cursor() as c: c.executemany("insert into nba_research.x_online5_out(tag,line) values (%s,%s)", [(TAG, l[:3000]) for l in OUT])
        conn.commit(); _p("SAVED", len(OUT))
    except Exception as e: _p("SAVEFAIL", e)
if __name__ == "__main__": main()
