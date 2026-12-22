#!/usr/bin/env python3
"""RESEARCH (READ-ONLY except nba_research.x_online4_out) - ONLINE front round 4.
(A) leg-level residual screen of NEW features inside qualified UD pool legs (T.535, RK<=5, both-season rule), residual = won-hre centred per
    (side,prop,line_type,season); day-block bootstrap CI, placebo (random flags, same prevalence), consistency rule across seasons.
    Features: usage shift (L5/L20 usg), teammate-out vacated minutes (REALIZED = oracle upper bound, both seasons; AS-OF injury status = availability_training, 25/26 only),
    schedule spots (rest differential, opp b2b, road-trip depth), market move pick->close (ud_leg_clv, 25/26 only).
(B) walk-forward minutes model (monthly refit, numpy ridge): L10/L5/L30 minutes, rest/gap, missed team games, morning spread/total, (variant TM adds realized teammate vacated minutes).
    MAE vs L10 and vs 0.75*L30+0.25*L5. Leg flag dm=(pm-L10)/L10: Over with dm<=-d or Under with dm>=+d, d in 5/8/12%. Leg-level residual by dm bin and slip-level veto/swap
    on UD2 (T.54 RK5 std x3) and UD4 (T.535 RK4 flex x6) with paired day-bootstrap and placebo flags.
Env: B (bootstrap, 1000) NPL (placebos, 200) NPS (slip placebos, 30) RUNTAG"""
import os, bisect, collections, datetime as dt, random, statistics as st
import numpy as np, psycopg
D = dt.date.fromisoformat
B = int(os.environ.get("B", "1000")); NPL = int(os.environ.get("NPL", "200")); NPS = int(os.environ.get("NPS", "30"))
OUT = []; _p = print
def P(*a):
    s = " ".join(str(x) for x in a); _p(s, flush=True); OUT.append(s)
S2 = D("2026-07-01")
def blk(d): return 2 if d >= S2 else 1
rng = np.random.default_rng(7)
NAMES = {"Atlanta Hawks": ["ATL"], "Boston Celtics": ["BOS"], "Brooklyn Nets": ["BKN", "BRK"], "Charlotte Hornets": ["CHA", "CHO"], "Chicago Bulls": ["CHI"], "Cleveland Cavaliers": ["CLE"], "Dallas Mavericks": ["DAL"], "Denver Nuggets": ["DEN"], "Detroit Pistons": ["DET"], "Golden State Warriors": ["GSW", "GS"], "Houston Rockets": ["HOU"], "Indiana Pacers": ["IND"], "Los Angeles Clippers": ["LAC"], "Los Angeles Lakers": ["LAL"], "Memphis Grizzlies": ["MEM"], "Miami Heat": ["MIA"], "Milwaukee Bucks": ["MIL"], "Minnesota Timberwolves": ["MIN"], "New Orleans Pelicans": ["NOP", "NO"], "New York Knicks": ["NYK", "NY"], "Oklahoma City Thunder": ["OKC"], "Orlando Magic": ["ORL"], "Philadelphia 76ers": ["PHI"], "Phoenix Suns": ["PHX", "PHO"], "Portland Trail Blazers": ["POR"], "Sacramento Kings": ["SAC"], "San Antonio Spurs": ["SAS", "SA"], "Toronto Raptors": ["TOR"], "Utah Jazz": ["UTA", "UTAH"], "Washington Wizards": ["WAS", "WSH"]}
CANON = {n: a[0] for n, a in NAMES.items()}; ABB = {x: a[0] for a in NAMES.values() for x in a}
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}
def payud(n, flex, legs):
    h = sum(l["won"] for l in legs); mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return 3.5 * mmall if h == n else 0.0
    top, sec = FLEX[n]
    if h == n: return top * mmall
    if h == n - 1: return sec * mmw
    return 0.0
STATK = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "steals": "stl", "blocks": "blk", "turnovers": "tov", "fantasy_score": "fp"}
MKMAP = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks", "turnovers": "turnovers", "points_rebounds_assists": "pra", "points_rebounds": "pts_reb", "points_assists": "pts_ast", "rebounds_assists": "reb_ast", "blocks_steals": "stocks", "fantasy_points": "fantasy_score"}

def load():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", ("underdog",)).fetchall()
    G = collections.defaultdict(list); TG = collections.defaultdict(dict)
    for r in conn.execute("""select replace(player_id,'nba_',''), game_date, team_id, matchup, min, pts, reb, ast, fg3m, stl, blk, tov, nba_fantasy_pts, game_id
        from nba_stats.player_game_log where game_date>=date '2024-10-01' and min is not null order by game_date"""):
        pid, d, tm, mu, mi, pts, reb, ast, f3, stl, blk_, tov, fp, gid = r
        f = lambda x: float(x) if x is not None else 0.0
        s = dict(pts=f(pts), reb=f(reb), ast=f(ast), fg3m=f(f3), stl=f(stl), blk=f(blk_), tov=f(tov), fp=f(fp), min=f(mi))
        home = " vs. " in mu; ab = mu.split()[0]; opp = mu.split()[-1]
        G[pid].append((d, s, tm, ab, opp, home, gid))
        t = TG[gid].setdefault(ab, dict(d=d, opp=opp, home=home, pid={}))
        if s["min"] > 0: t["pid"][pid] = s["min"]
    return conn, tmm, rows, G, TG

def load_lines(conn):
    tot = collections.defaultdict(list); spr = collections.defaultdict(list)
    for d, h, a, m, o, p in conn.execute("select game_date,home_team,away_team,market,outcome,point from nba_market.game_lines_snapshots where snapshot_label='morning' and market in ('totals','spreads') and point is not null and game_date>=date '2025-07-01'"):
        c = CANON.get(h)
        if not c: continue
        if m == "totals" and str(o).lower() == "over": tot[(d, c)].append(float(p))
        elif m == "spreads" and o == h: spr[(d, c)].append(float(p))
    return {k: st.median(v) for k, v in tot.items()}, {k: st.median(v) for k, v in spr.items()}

def pool_legs(rows, tmm, T, RK, N1=60, N2=15):
    """exact research_pool_slips pool: returns day -> legs (qualified buckets), and all legs rk<=RK"""
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid in rows: by[(d, s, p, lt)].append((float(h), float(w), float(mm), pid))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid) in enumerate(L[:RK]):
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=tmm.get((pid, d)), blk=blk(d), side=s, prop=p))
    agg = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        for r in range(l["rk"], RK + 1):
            a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qb = {}
    for (b, r, k), a in list(agg.items()):
        if k != 1: continue
        a2 = agg.get((b, r, 2))
        if a2 and a[0] >= N1 and a2[0] >= N2 and a[1] / a[0] >= T and a2[1] / a2[0] >= T: qb[b] = max(qb.get(b, 0), r)
    day = collections.defaultdict(list)
    for l in legs:
        if l["b"] in qb and l["rk"] <= qb[l["b"]] and l["team"] is not None: day[l["d"]].append(l)
    return day, [l for L in day.values() for l in L]

def run_slips(day, size, ns, flag=None, mode="none", CAP=2, SHARE=1):
    flex = size >= 3; res = []
    for d in sorted(day):
        C = day[d]
        if flag is not None:
            if mode == "veto": C = [c for c in C if not flag(c)]
            else: C = sorted(C, key=lambda c: (1 if flag(c) else 0))   # stable demote
        C = sorted(C, key=lambda x: -x["hre"]) if flag is None or mode == "veto" else sorted(C, key=lambda c: (1 if flag(c) else 0, -c["hre"]))
        slips = []; pc = {}
        for _ in range(ns):
            cur = []; ts = set(); ps = set()
            for c in C:
                if len(cur) == size: break
                if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                if any(len((ps | {c["pid"]}) & u) > SHARE for u in slips): continue
                cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
            if len(cur) < size: break
            slips.append(ps); res.append((d, payud(size, flex, cur) - 1.0))
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    dd = collections.defaultdict(float); cn = collections.defaultdict(int)
    for d, x in res: dd[d] += x; cn[d] += 1
    return dd, cn
def summ(dd, cn):
    ds = sorted(dd); x = np.array([dd[d] for d in ds]); n = np.array([cn[d] for d in ds])
    m27 = np.array([d >= S2 for d in ds]); roi = lambda m: 100 * x[m].sum() / max(n[m].sum(), 1)
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x:
        run = run + 1 if v < 0 else 0; bst = max(bst, run)
    return dict(sl=int(n.sum()), roi=roi(np.ones(len(ds), bool)), r1=roi(~m27), r2=roi(m27), ld=100 * (x < 0).mean(), run=bst, dd=mdd, u=x.sum())

def day_boot(a, b, days):
    """a,b dicts day->units; paired day bootstrap of sum(b-a) over all days"""
    ds = sorted(set(days)); diff = np.array([b.get(d, 0.0) - a.get(d, 0.0) for d in ds])
    idx = rng.integers(0, len(ds), (B, len(ds))); s = diff[idx].sum(1)
    return diff.sum(), np.percentile(s, 5), np.percentile(s, 95)

def effect_boot(legs, flagged, B_=B):
    """flagged: bool array aligned with legs; effect = mean(res_c flagged) - mean(res_c rest), pts; day-block bootstrap 90% CI"""
    res = np.array([l["rc"] for l in legs]); di = {d: i for i, d in enumerate(sorted({l["d"] for l in legs}))}
    day = np.array([di[l["d"]] for l in legs]); nd = len(di)
    sf = np.bincount(day, weights=res * flagged, minlength=nd); nf = np.bincount(day, weights=flagged.astype(float), minlength=nd)
    sr = np.bincount(day, weights=res * ~flagged, minlength=nd); nr = np.bincount(day, weights=(~flagged).astype(float), minlength=nd)
    eff = 100 * (sf.sum() / max(nf.sum(), 1) - sr.sum() / max(nr.sum(), 1))
    idx = rng.integers(0, nd, (B_, nd))
    a = sf[idx].sum(1) / np.maximum(nf[idx].sum(1), 1); b = sr[idx].sum(1) / np.maximum(nr[idx].sum(1), 1)
    e = 100 * (a - b)
    return eff, np.percentile(e, 5), np.percentile(e, 95)

def centre(legs):
    g = collections.defaultdict(list)
    for l in legs: g[(l["b"], l["blk"])].append(l["won"] - l["hre"])
    m = {k: sum(v) / len(v) for k, v in g.items()}
    for l in legs: l["rc"] = l["won"] - l["hre"] - m[(l["b"], l["blk"])]

def screen_cell(legs, name, key, bins, results):
    """legs with leg['f'][key] set; per side per bin: effect flagged-vs-rest within side"""
    for side in ("Over", "Under"):
        L0 = [l for l in legs if l["side"] == side and key in l["f"]]
        if len(L0) < 300: continue
        for bn in bins:
            fl = np.array([l["f"][key] == bn for l in L0])
            if fl.sum() < 60 or (~fl).sum() < 60: continue
            parts = []
            for k in (1, 2):
                m = np.array([l["blk"] == k for l in L0])
                n1 = int((fl & m).sum()); e = 100 * (np.mean([l["rc"] for l, f_, mm in zip(L0, fl, m) if f_ and mm]) - np.mean([l["rc"] for l, f_, mm in zip(L0, fl, m) if (not f_) and mm])) if n1 >= 5 and (m & ~fl).sum() >= 5 else float("nan")
                parts.append((n1, e))
            eff, lo, hi = effect_boot(L0, fl)
            # placebo: random flags same prevalence
            pv = fl.mean(); pe = []
            for _ in range(NPL):
                rf = rng.random(len(L0)) < pv
                if rf.sum() < 5: continue
                rr = np.array([l["rc"] for l in L0]); pe.append(100 * (rr[rf].mean() - rr[~rf].mean()))
            pe = np.array(pe); pp = float((np.abs(pe) >= abs(eff)).mean())
            sign_ok = (not np.isnan(parts[0][1])) and (not np.isnan(parts[1][1])) and np.sign(parts[0][1]) == np.sign(parts[1][1]) and abs(parts[0][1]) >= 1 and abs(parts[1][1]) >= 1
            ci_ok = lo > 0 or hi < 0
            passed = bool(sign_ok and ci_ok and parts[0][0] >= 100 and parts[1][0] >= 50)
            results.append((name, side, bn, int(fl.sum()), parts[0], parts[1], eff, lo, hi, pp, passed))
def print_results(results):
    P("CELL| feature | side | bin | n | n25/26,eff | n26/27,eff | pooled eff pts [90% CI] | placebo p | PASS")
    for (name, side, bn, n, p1, p2, eff, lo, hi, pp, passed) in results:
        P(f"CELL|{name}|{side}|{bn}|{n}|{p1[0]},{p1[1]:+.1f}|{p2[0]},{p2[1]:+.1f}|{eff:+.1f} [{lo:+.1f},{hi:+.1f}]|{pp:.2f}|{'PASS' if passed else ''}")

def main():
    conn, tmm, rows, G, TG = load()
    TOT, SPR = load_lines(conn)
    P(f"LOAD|legs_graded UD rows={len(rows)}|players={len(G)}|team-games={len(TG)}|spreads={len(SPR)}")
    # usage
    usg = {}
    for pid, gid, u in conn.execute("select replace(player_id,'nba_',''), game_id, usg_pct from nba_stats.player_game_log_usage where usg_pct is not null"): usg[(pid, gid)] = float(u)
    # team schedules
    TL = collections.defaultdict(list)
    for gid, tt in TG.items():
        for ab, t in tt.items(): TL[ab].append((t["d"], gid, t["home"], t["opp"], t["pid"]))
    for ab in TL: TL[ab].sort(key=lambda x: x[0])
    TLD = {ab: [x[0] for x in L] for ab, L in TL.items()}
    # realized teammate absence: expected = >=5 of last 10 team games & avg min>=12 ; absent today
    VAC = {}
    for ab, L in TL.items():
        for i, (d, gid, home, opp, pm) in enumerate(L):
            if i < 10: continue
            cnt = collections.Counter(); sm = collections.Counter()
            for x in L[i - 10:i]:
                for p_, m_ in x[4].items(): cnt[p_] += 1; sm[p_] += m_
            vac = 0.0; star = 0; nab = 0
            for p_, c_ in cnt.items():
                a_ = sm[p_] / c_
                if c_ >= 5 and a_ >= 12 and p_ not in pm:
                    vac += a_; nab += 1; star = max(star, a_)
            VAC[(ab, gid)] = (vac, star, nab)
    # as-of injury status (25/26 only)
    ASOF = collections.defaultdict(float)
    try:
        for d, tri, stt, am, gp, ds in conn.execute("select game_date, tricode, status, avg_min_30, games_played_30, days_since_last from nba_score.availability_training where game_date>=date '2025-07-01'"):
            if stt in ("Out", "Doubtful") and am is not None and float(am) >= 12 and (gp or 0) >= 8 and (ds is None or ds <= 10):
                ASOF[(d, ABB.get(tri, tri))] += float(am)
        P(f"ASOF|team-days with fresh Out/Doubtful regulars={len(ASOF)} (max date {max(k[0] for k in ASOF) if ASOF else None})")
    except Exception as e: P("ASOF fail", str(e)[:100])
    # CLV
    names = {}
    for fn, pid in conn.execute("select full_name, replace(player_id,'nba_','') from nba_stats.player_roster_snapshot"):
        names["".join(ch for ch in fn.lower() if ch.isalnum())] = pid
    CLV = collections.defaultdict(list)
    try:
        for d, pn, mk, nw, nc in conn.execute("select game_date, pn, mk, nv_over_window, nv_over_close from nba_score.ud_leg_clv where game_date>=date '2025-07-01' and nv_over_window is not null and nv_over_close is not null"):
            pid = names.get(pn); prop = MKMAP.get(mk.replace("player_", "")) if mk else None
            if pid and prop: CLV[(d, pid, prop)].append(float(nc) - float(nw))
        P(f"CLV|keys={len(CLV)}")
    except Exception as e: P("CLV fail", str(e)[:100])
    GD = {p: [x[0] for x in L] for p, L in G.items()}

    # ---------- player-game feature rows for minutes model ----------
    def pg_feats(pid, i):
        gl = G[pid]; cur = gl[i]; d, s, tm, ab, opp, home, gid = cur
        prev = gl[max(0, i - 30):i]
        if len(prev) < 10: return None
        m = [x[1]["min"] for x in prev]; m10 = np.mean(m[-10:]); m5 = np.mean(m[-5:]); m3 = np.mean(m[-3:]); m30 = np.mean(m); sd10 = np.std(m[-10:])
        gap = (d - prev[-1][0]).days
        tld = TLD.get(ab, [])
        missed = max(0, bisect.bisect_left(tld, d) - bisect.bisect_right(tld, prev[-1][0])) if tld else 0
        hab = ABB.get(ab if home else opp); sp = SPR.get((d, hab)); tt = TOT.get((d, hab))
        if sp is not None: tsp = sp if home else -sp; ab_sp = abs(sp); fav = 1.0 if tsp < 0 else 0.0
        else: tsp = 0.0; ab_sp = 0.0; fav = 0.0
        miss = 0.0 if sp is not None else 1.0
        blow = max(ab_sp - 7, 0.0)
        v = VAC.get((ab, gid)); vac, star, nab = v if v else (0.0, 0.0, 0.0)
        x = [m10, m5, m3, m30, sd10, min(gap, 7), 1.0 if gap <= 1 else 0.0, min(missed, 6), 1.0 if home else 0.0, ab_sp, blow, fav, miss, m10 / 36 * blow, m10 / 36 * ab_sp, 1.0 if m10 >= 28 else 0.0, (tt or 220.0) / 220 - 1, m10 * miss]
        return x, (vac / 48.0, star / 36.0, nab / 3.0), m10, m5, m30, s["min"], d
    X = []; Xt = []; Y = []; Dt = []; KEY = []; B10 = []; B30 = []
    for pid, gl in G.items():
        for i in range(10, len(gl)):
            r = pg_feats(pid, i)
            if r is None: continue
            x, tmx, m10, m5, m30, y, d = r
            X.append(x); Xt.append(tmx); Y.append(y); Dt.append(d); KEY.append((pid, d)); B10.append(m10); B30.append(0.75 * m30 + 0.25 * m5)
    X = np.array(X); Xt = np.array(Xt); Y = np.array(Y); B10 = np.array(B10); B30 = np.array(B30)
    DA = np.array([d.toordinal() for d in Dt])
    P(f"MINMODEL|player-games={len(Y)}")
    def ridge_fit(A, y, lam=20.0):
        mu = A.mean(0); sd = A.std(0) + 1e-9; Z = (A - mu) / sd; Z = np.c_[Z, np.ones(len(Z))]
        R = lam * np.eye(Z.shape[1]); R[-1, -1] = 0
        w = np.linalg.solve(Z.T @ Z + R, Z.T @ y); return mu, sd, w
    def ridge_pred(mod, A):
        mu, sd, w = mod; Z = np.c_[(A - mu) / sd, np.ones(len(A))]; return Z @ w
    PRE = np.full(len(Y), np.nan); TM = np.full(len(Y), np.nan)
    months = sorted({(d.year, d.month) for d in Dt if d >= D("2025-07-01")})
    for (yy, mo) in months:
        start = dt.date(yy, mo, 1).toordinal(); end = (dt.date(yy + (mo == 12), mo % 12 + 1, 1)).toordinal()
        tr = DA < start; te = (DA >= start) & (DA < end)
        if tr.sum() < 5000 or te.sum() == 0: continue
        mp = ridge_fit(X[tr], Y[tr]); PRE[te] = ridge_pred(mp, X[te])
        XA = np.c_[X, Xt]; mt = ridge_fit(XA[tr], Y[tr]); TM[te] = ridge_pred(mt, XA[te])
    ok = ~np.isnan(PRE) & (DA >= D("2025-11-01").toordinal())
    P("MAE|minutes, all player-games from 2025-11 (n=%d)| L10 %.2f | 0.75*L30+0.25*L5 %.2f | ridge PRE %.2f | ridge TM(oracle teammates) %.2f" % (ok.sum(), np.abs(Y - B10)[ok].mean(), np.abs(Y - B30)[ok].mean(), np.abs(Y - PRE)[ok].mean(), np.abs(Y - TM)[ok].mean()))
    for lo_, hi_, nm in ((0, 20, "bench <20"), (20, 28, "rot 20-28"), (28, 60, "starter 28+")):
        mk = ok & (B10 >= lo_) & (B10 < hi_)
        P("MAE|%s (n=%d)| L10 %.2f | PRE %.2f | TM %.2f" % (nm, mk.sum(), np.abs(Y - B10)[mk].mean(), np.abs(Y - PRE)[mk].mean(), np.abs(Y - TM)[mk].mean()))
    for yy, nm in ((D("2025-11-01"), "25/26"), (S2, "26/27")):
        mk = ok & (DA >= yy.toordinal()) & ((DA < S2.toordinal()) if yy < S2 else True)
        P("MAE|season %s (n=%d)| L10 %.2f | PRE %.2f | TM %.2f" % (nm, mk.sum(), np.abs(Y - B10)[mk].mean(), np.abs(Y - PRE)[mk].mean(), np.abs(Y - TM)[mk].mean()))
    IDX = {k: i for i, k in enumerate(KEY)}

    # ---------- legs ----------
    day5, legs5 = pool_legs(rows, tmm, .535, 5)
    P(f"POOL|T.535 RK5 legs={len(legs5)} days={len(day5)} Over={sum(1 for l in legs5 if l['side']=='Over')} Under={sum(1 for l in legs5 if l['side']=='Under')}")
    centre(legs5)
    P("BASE|pooled hit rate pool legs %.3f, mean hre %.3f" % (np.mean([l["won"] for l in legs5]), np.mean([l["hre"] for l in legs5])))
    def attach(legs):
        for l in legs:
            l["f"] = {}; pid = l["pid"]; d = l["d"]; gl = G.get(pid)
            if not gl: continue
            i = bisect.bisect_left(GD[pid], d)
            if i >= len(gl) or gl[i][0] != d: continue
            cur = gl[i]; ab = cur[3]; opp = cur[4]; home = cur[5]; gid = cur[6]; f = l["f"]
            # usage shift
            us = [usg.get((pid, x[6])) for x in gl[max(0, i - 20):i]]; us = [u for u in us if u is not None]
            if len(us) >= 12:
                r_ = np.mean(us[-5:]) / max(np.mean(us), 1e-6); f["usg_shift"] = "up" if r_ >= 1.10 else ("down" if r_ <= .90 else "flat")
            # realized teammates out
            v = VAC.get((ab, gid))
            if v:
                f["tm_real"] = "none" if v[0] < 8 else ("some" if v[0] < 30 else "big")
                f["star_out_real"] = "star" if v[1] >= 28 else "no"
            # as-of teammates out (25/26)
            if d < S2 and d <= D("2026-04-14"):
                a_ = ASOF.get((d, ABB.get(ab, ab)), 0.0)
                f["tm_asof"] = "none" if a_ < 8 else ("some" if a_ < 30 else "big")
            # schedule spots
            tl = TL.get(ab, []); tld = TLD.get(ab, []); ti = bisect.bisect_left(tld, d); ol = TL.get(opp, []); old = TLD.get(opp, []); oi = bisect.bisect_left(old, d)
            if ti > 0 and oi > 0 and ti < len(tl) and tl[ti][0] == d:
                rt = (d - tl[ti - 1][0]).days; ro = (d - ol[oi - 1][0]).days
                diff = min(rt, 5) - min(ro, 5)
                f["rest_diff"] = "team_less" if diff <= -1 else ("team_more" if diff >= 1 else "equal")
                f["opp_b2b"] = "opp_b2b" if ro <= 1 else "no"
                k = 0; j = ti - 1
                while j >= 0 and not tl[j][2]: k += 1; j -= 1
                f["road_depth"] = "trip4+" if (not home and k >= 3) else ("early" if not home else "home")
                k = 0; j = ti - 1
                while j >= 0 and tl[j][2]: k += 1; j -= 1
                f["home_stand"] = "hs4+" if (home and k >= 3) else "other"
            # clv move
            cv = CLV.get((d, pid, l["prop"]))
            if cv:
                mv = float(np.mean(cv)) * (1 if l["side"] == "Over" else -1)
                f["mkt_move"] = "against" if mv <= -.02 else ("favor" if mv >= .02 else "flat")
            # minutes model
            j = IDX.get((pid, d))
            if j is not None and not np.isnan(PRE[j]):
                m10 = B10[j]
                l["dm_pre"] = (PRE[j] - m10) / m10; l["dm_tm"] = (TM[j] - m10) / m10; l["m10"] = m10
                for nm, dmv in (("dm_pre", l["dm_pre"]), ("dm_tm", l["dm_tm"])):
                    f[nm] = "<=-12%" if dmv <= -.12 else ("-12..-5" if dmv <= -.05 else ("-5..+5" if dmv < .05 else ("+5..+12" if dmv < .12 else ">=+12%")))

    attach(legs5)
    # coverage
    cov = collections.Counter(k for l in legs5 for k in l["f"])
    P("COVER|" + " ".join(f"{k}={v}" for k, v in sorted(cov.items())))
    results = []
    SK = os.environ.get('SKIPSCREEN') == '1'
    for key, bins in (("usg_shift", ["up", "down"]), ("tm_real", ["some", "big"]), ("star_out_real", ["star"]), ("tm_asof", ["some", "big"]), ("rest_diff", ["team_less", "team_more"]),
                      ("opp_b2b", ["opp_b2b"]), ("road_depth", ["trip4+", "early"]), ("home_stand", ["hs4+"]), ("mkt_move", ["against", "favor"]),
                      ("dm_pre", ["<=-12%", "-12..-5", "+5..+12", ">=+12%"]), ("dm_tm", ["<=-12%", "-12..-5", "+5..+12", ">=+12%"])):
        if not SK: screen_cell(legs5, key, key, bins, results)
    print_results(results)
    dayw, legsW = pool_legs(rows, tmm, .50, 5); centre(legsW)
    if not SK: attach(legsW)
    P(f"WIDE|T.50 RK5 legs={len(legsW)} Over={sum(1 for l in legsW if l['side']=='Over')} Under={sum(1 for l in legsW if l['side']=='Under')}")
    resW = []
    for key, bins in (("usg_shift", ["up", "down"]), ("tm_real", ["some", "big"]), ("star_out_real", ["star"]), ("tm_asof", ["some", "big"]), ("rest_diff", ["team_less", "team_more"]),
                      ("opp_b2b", ["opp_b2b"]), ("road_depth", ["trip4+", "early"]), ("home_stand", ["hs4+"]), ("mkt_move", ["against", "favor"]),
                      ("dm_pre", ["<=-12%", "-12..-5", "+5..+12", ">=+12%"]), ("dm_tm", ["<=-12%", "-12..-5", "+5..+12", ">=+12%"])):
        if not SK: screen_cell(legsW, "W:" + key, key, bins, resW)
    print_results(resW)
    # placebo features through the same screen (pass-rate calibration)
    prs = 0; ptot = 0
    for rep in range(0 if SK else 15):
        for l in legs5: l["f"]["plc"] = random.choice(["a", "b", "c"])
        pr = []; screen_cell(legs5, "plc", "plc", ["a", "b"], pr); ptot += len(pr); prs += sum(1 for r in pr if r[-1])
    P(f"PLACEBO-SCREEN|random 3-bin features: pass {prs}/{ptot} cells")
    # ---------- slip-level veto tests ----------
    for nm, (T, RK, size, ns) in (("UD2", (.54, 5, 2, 3)), ("UD4", (.535, 4, 4, 6))):
        day, legs = pool_legs(rows, tmm, T, RK)
        fe = {id(l5): l5 for l5 in legs5}
        # attach features by key (d,pid,b,rk) from legs5 (same ordering inputs; fallback recompute minutes flags directly)
        key5 = {(l["d"], l["pid"], l["b"]): l for l in legs5}
        for l in legs:
            o = key5.get((l["d"], l["pid"], l["b"])); l["f"] = o["f"] if o else {}; l["dm_pre"] = o.get("dm_pre") if o else None; l["dm_tm"] = o.get("dm_tm") if o else None
        base_dd, base_cn = run_slips(day, size, ns); b = summ(base_dd, base_cn); alld = list(base_dd)
        P(f"SLIP|{nm}|base|slips={b['sl']}|ROI={b['roi']:+.1f}|25/26={b['r1']:+.1f}|26/27={b['r2']:+.1f}|lose={b['ld']:.0f}%|run={b['run']}|DD={b['dd']:.1f}|units={b['u']:+.1f}")
        variants = []
        for src in ("dm_pre", "dm_tm"):
            for th in (.05, .08, .12):
                variants.append((f"{src}>{int(th*100)}% adverse", (lambda s_, t_: (lambda c: c[s_] is not None and ((c["side"] == "Over" and c[s_] <= -t_) or (c["side"] == "Under" and c[s_] >= t_))))(src, th)))
        OV = os.environ.get("OVERONLY") == "1"
        if OV:
            variants = []
            for src in ("dm_pre", "dm_tm"):
                for th in (.05, .08, .12):
                    variants.append((f"Over-only {src}<=-{int(th*100)}%", (lambda s_, t_: (lambda c: c["side"] == "Over" and c[s_] is not None and c[s_] <= -t_))(src, th)))
            variants.append(("Over away-game", lambda c: False))
        variants.append(("usg_shift down Over", lambda c: c["side"] == "Over" and c["f"].get("usg_shift") == "down"))
        variants.append(("opp_b2b Under", lambda c: c["side"] == "Under" and c["f"].get("opp_b2b") == "opp_b2b"))
        if OV: variants = [v for v in variants if v[0].startswith("Over-only")]
        for vn, fl in variants:
            tot = sum(1 for c in (c for L in day.values() for c in L)); nfl = sum(1 for c in (c for L in day.values() for c in L) if fl(c))
            for mode in ("veto", "demote"):
                vd, vc = run_slips(day, size, ns, fl, mode); v = summ(vd, vc); dlt, lo, hi = day_boot(base_dd, vd, alld)
                # placebo flags with same prevalence by side
                pld = []
                el = (lambda c: c['side'] == 'Over') if vn.startswith('Over-only') else (lambda c: True)
                nel = sum(1 for L in day.values() for c in L if el(c)); pv = nfl / max(nel, 1)
                for _ in range(NPS):
                    rr = {id(c): (el(c) and random.random() < pv) for L in day.values() for c in L}
                    pd_, pc_ = run_slips(day, size, ns, (lambda c, rr=rr: rr[id(c)]), mode); pld.append(sum(pd_.values()) - sum(base_dd.values()))
                P(f"SLIP|{nm}|{vn}|{mode}|flagged={nfl}/{tot}|slips={v['sl']}|ROI={v['roi']:+.1f}|25/26={v['r1']:+.1f}|26/27={v['r2']:+.1f}|lose={v['ld']:.0f}%|run={v['run']}|DD={v['dd']:.1f}|dUnits={dlt:+.1f} [{lo:+.1f},{hi:+.1f}]|placebo dUnits mean {np.mean(pld):+.1f} p90 {np.percentile(pld,90):+.1f} min {min(pld):+.1f}")
    try:
        conn.execute("create table if not exists nba_research.x_online4_out(tag text, ts timestamptz default now(), line text)")
        with conn.cursor() as c: c.executemany("insert into nba_research.x_online4_out(tag,line) values (%s,%s)", [(os.environ.get("RUNTAG", "r4"), l[:3000]) for l in OUT])
        conn.commit(); _p("SAVED", len(OUT))
    except Exception as e: _p("SAVEFAIL", e)
if __name__ == "__main__": main()
