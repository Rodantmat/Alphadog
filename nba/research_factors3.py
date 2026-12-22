#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=FACTORS round 3. Imports the round-2 engine (research_factors2) for loading/feature building.
MODE=wf     : HONEST baseline = monthly walk-forward qualification (prior days only), payout-aware sort (ev=hre*mm UD; hre PP), then
              rule tests: boost (re-qualified WF, key shifted), veto, demote (inside baseline-WF-qualified buckets). 30-ish random placebos per rule.
MODE=screen : leg-level residual screen of NEW features (game total/spread from game_lines_snapshots, starter-status role, minutes-restriction proxy)
MODE=game   : game-level residual (actual total/margin vs morning line) by altitude / rest / pace features
Env: APP TOPN(15) NPLAC(15) RULESET(comma names or ALL) MODS(boost,veto,demote) MAGS(0.02,0.05) CFGS(all|name,..) RUNTAG B(500) TGRID(0/1)"""
import os
os.environ.setdefault("TOPN", "15")
import bisect, collections, datetime as dt, random, statistics as st
import numpy as np
import research_factors2 as f2
from research_factors2 import D, blk, pay, summarize
APP = f2.APP; MODE = os.environ.get("MODE", "wf"); P = f2.print
NPLAC = int(os.environ.get("NPLAC", "15")); B = int(os.environ.get("B", "500"))
SEASON2 = D("2026-07-01"); TEST_FROM = D("2026-01-01")
NAMES = {"Atlanta Hawks": ["ATL"], "Boston Celtics": ["BOS"], "Brooklyn Nets": ["BKN", "BRK"], "Charlotte Hornets": ["CHA", "CHO"], "Chicago Bulls": ["CHI"], "Cleveland Cavaliers": ["CLE"], "Dallas Mavericks": ["DAL"], "Denver Nuggets": ["DEN"], "Detroit Pistons": ["DET"], "Golden State Warriors": ["GSW", "GS"], "Houston Rockets": ["HOU"], "Indiana Pacers": ["IND"], "Los Angeles Clippers": ["LAC"], "Los Angeles Lakers": ["LAL"], "Memphis Grizzlies": ["MEM"], "Miami Heat": ["MIA"], "Milwaukee Bucks": ["MIL"], "Minnesota Timberwolves": ["MIN"], "New Orleans Pelicans": ["NOP", "NO"], "New York Knicks": ["NYK", "NY"], "Oklahoma City Thunder": ["OKC"], "Orlando Magic": ["ORL"], "Philadelphia 76ers": ["PHI"], "Phoenix Suns": ["PHX", "PHO"], "Portland Trail Blazers": ["POR"], "Sacramento Kings": ["SAC"], "San Antonio Spurs": ["SAS", "SA"], "Toronto Raptors": ["TOR"], "Utah Jazz": ["UTA", "UTAH"], "Washington Wizards": ["WAS", "WSH"]}
CANON = {n: a[0] for n, a in NAMES.items()}; ABB = {x: a[0] for a in NAMES.values() for x in a}
NEWF = ["restr", "role2", "chg", "gt", "spr", "tt", "fav3", "gtspr"]

def load_lines(conn):
    tot = collections.defaultdict(list); spr = collections.defaultdict(list)
    for d, h, a, m, o, p in conn.execute("select game_date,home_team,away_team,market,outcome,point from nba_market.game_lines_snapshots where snapshot_label='morning' and market in ('totals','spreads') and point is not null and game_date>=date '2025-07-01'"):
        c = CANON.get(h)
        if not c: continue
        if m == "totals" and str(o).lower() == "over": tot[(d, c)].append(float(p))
        elif m == "spreads" and o == h: spr[(d, c)].append(float(p))
    return {k: st.median(v) for k, v in tot.items()}, {k: st.median(v) for k, v in spr.items()}

def tl_build(TG):
    TL = collections.defaultdict(list)
    for gid, tt in TG.items():
        for ab, t in tt.items():
            o = tt.get(t["opp"])
            if o: TL[ab].append((t["d"], gid, t["tot"], o["tot"], t["home"], t["opp"]))
    for ab in TL: TL[ab].sort(key=lambda x: x[0])
    return TL, {ab: [x[0] for x in L] for ab, L in TL.items()}

def restr_feat(prev, tl, tld):
    n = len(prev)
    if n < 8 or not tl: return "norm"
    for k in (1, 2, 3):
        j = n - k
        if j < 1: break
        d0 = prev[j - 1][0]; d1 = prev[j][0]
        missed = bisect.bisect_left(tld, d1) - bisect.bisect_right(tld, d0)
        if missed >= 3:
            pre = [x[1]["min"] for x in prev[max(0, j - 5):j]]; post = [x[1]["min"] for x in prev[j:]]
            if not pre or sum(pre) / len(pre) < 12: return "norm"
            return "restr" if (sum(post) / len(post)) / (sum(pre) / len(pre)) < .85 else "backok"
    return "norm"

def add_feats(legs, G, TG, conn):
    TOT, SPR = load_lines(conn); TL, TLD = tl_build(TG)
    SS = {}
    for p, g, s in conn.execute("select replace(player_id,'nba_',''), game_id, is_starter from nba_stats.player_game_starter_status"): SS[(p, g)] = 1 if s else 0
    GD = {p: [x[0] for x in L] for p, L in G.items()}
    tots = sorted(TOT.values()); t1, t2 = tots[len(tots) // 3], tots[2 * len(tots) // 3]
    cache = {}; cov = collections.Counter()
    for l in legs:
        key = (l["pid"], l["d"])
        if key not in cache:
            fe = {}; gl = G.get(l["pid"])
            if gl:
                i = bisect.bisect_left(GD[l["pid"]], l["d"])
                if i < len(gl) and gl[i][0] == l["d"]:
                    cur = gl[i]; prev = gl[:i]; team = cur[3]; opp = cur[4]; home = cur[5]
                    fe["restr"] = restr_feat(prev, TL.get(team, []), TLD.get(team, []))
                    sv = [SS.get((l["pid"], x[6])) for x in prev[-10:]]; kn = [v for v in sv if v is not None]
                    if len(kn) >= 5:
                        sr = sum(kn) / len(kn); fe["role2"] = "starter" if sr >= .8 else ("bench" if sr <= .2 else "swing")
                        last = sv[-1]; older = [v for v in sv[:-1] if v is not None]
                        if last is not None and len(older) >= 5:
                            so = sum(older) / len(older)
                            fe["chg"] = "promo" if (last == 1 and so <= .4) else ("demo" if (last == 0 and so >= .7) else "none")
                    hab = ABB.get(team if home else opp)
                    tt = TOT.get((cur[0], hab)); sp = SPR.get((cur[0], hab))
                    if tt is not None:
                        fe["gt"] = "lowT" if tt < t1 else ("highT" if tt > t2 else "midT")
                    if sp is not None:
                        a = abs(sp); fe["spr"] = "close" if a < 5 else ("mid" if a < 9 else "blow")
                        ms_ = -sp if home else sp  # team's own spread (negative = favourite)
                        fe["fav3"] = "fav" if ms_ <= -6 else ("dog" if ms_ >= 6 else "pick")
                        if tt is not None:
                            imp = (tt - ms_) / 2 if False else (tt + (sp if not home else -sp) * -1) / 2
                            # team implied total: home implied=(tot - hs)/2 ; away implied=(tot + hs)/2 with hs=home spread
                            imp = (tt - sp) / 2 if home else (tt + sp) / 2
                            fe["tt"] = "lowI" if imp < 109 else ("highI" if imp > 116 else "midI")
                            fe["gtspr"] = fe["gt"][:-1] + "_" + fe["spr"]
            cache[key] = fe
        l["fe"].update(cache[key])
    for f in NEWF: cov[f] = sum(1 for l in legs if f in l["fe"]) / len(legs)
    P("INFO3|coverage|" + ",".join(f"{f}:{cov[f]:.2f}" for f in NEWF), flush=True)
    P(f"INFO3|lines games={len(TOT)} tot-tertiles={t1:.1f},{t2:.1f}", flush=True)
    return TOT, SPR, TL, TLD

# ---------------- leg-level screen of new features
def mode_screen(legs):
    rng = np.random.default_rng(5); days = sorted({l["d"] for l in legs})
    flt = lambda l: {f: b for f, b in l["fe"].items() if f in NEWF}
    for prop_mode in (True, False):
        tag = "PROP" if prop_mode else "POOLED"
        S = f2.accum(legs, prop_mode, flt); R = f2.boot_cells(S, days, 1000, rng)
        elig = [c for c, v in R.items() if v[0] >= 150 and v[4] >= 60]; ok = {c: v for c, v in R.items() if f2.passes(v)}
        pn = []
        for sd in range(10):
            rr = random.Random(300 + sd)
            Sp = f2.accum(legs, prop_mode, lambda l, rr=rr: {f"rnd{j}": rr.choice("abc") for j in range(len(NEWF))}); Rp = f2.boot_cells(Sp, days, 300, rng)
            pn.append(sum(1 for v in Rp.values() if f2.passes(v)) / max(1, sum(1 for v in Rp.values() if v[0] >= 150 and v[4] >= 60)))
        conc = np.mean([1.0 if R[c][1] * R[c][5] > 0 else 0.0 for c in elig]) if elig else float("nan")
        P(f"SCR|{APP}|{tag}|eligible={len(elig)}|pass={len(ok)}|real_rate={len(ok)/max(1,len(elig)):.3f}|placebo mean={np.mean(pn):.3f} max={np.max(pn):.3f}|sign_conc={conc:.3f}", flush=True)
        for c, v in sorted(ok.items(), key=lambda kv: -abs(kv[1][8])):
            n1, r1, l1, h1, n2, r2, l2, h2, r, lo, hi = v
            P(f"SCRSIG|{APP}|{tag}|{c[0]}|{c[1]}|{c[2]}={c[3]}|n1={n1:.0f} res1={r1:+.4f}|n2={n2:.0f} res2={r2:+.4f}|pooled={r:+.4f} [{lo:+.3f},{hi:+.3f}]", flush=True)
        if not prop_mode:
            for c in sorted(R):
                v = R[c]
                if v[0] >= 150 and v[4] >= 60: P(f"SCRCELL|{APP}|{c[0]}|{c[2]}={c[3]}|n1={v[0]:.0f} res1={v[1]:+.4f}|n2={v[4]:.0f} res2={v[5]:+.4f}|pooled={v[8]:+.4f} [{v[9]:+.3f},{v[10]:+.3f}]", flush=True)

# ---------------- game-level residuals
def mode_game(TG, TOT, SPR, TL, TLD):
    rows = []
    for gid, tt in TG.items():
        home = [(ab, t) for ab, t in tt.items() if t["home"]]; away = [(ab, t) for ab, t in tt.items() if not t["home"]]
        if len(home) != 1 or len(away) != 1: continue
        (ha, h), (aa, a) = home[0], away[0]; d = h["d"]
        if d < D("2025-10-01"): continue
        c = ABB.get(ha); lt = TOT.get((d, c)); sp = SPR.get((d, c))
        if lt is None: continue
        def rest(ab):
            tl = TLD.get(ab, []); i = bisect.bisect_left(tl, d)
            return (d - tl[i - 1]).days if i > 0 else 9
        at = h["tot"]["pts"] + a["tot"]["pts"]; pace = (h["tot"]["pace"] + a["tot"]["pace"]) / 2
        rows.append(dict(d=d, home=ha, away=aa, tres=at - lt, mres=(h["tot"]["pts"] - a["tot"]["pts"]) + (sp if sp is not None else 0), hasp=sp is not None, hb=rest(ha) <= 1, ab_=rest(aa) <= 1, line=lt, pace=pace))
    P(f"GAME|n={len(rows)}", flush=True)
    def rep(name, f):
        for s in (1, 2):
            x = [r["tres"] for r in rows if f(r) and blk(r["d"]) == s]
            m = [r["mres"] for r in rows if f(r) and blk(r["d"]) == s and r["hasp"]]
            if len(x) >= 5:
                P(f"GAME|{name}|season{s}|n={len(x)}|total_resid={np.mean(x):+.2f} se={np.std(x)/np.sqrt(len(x)):.2f}|home_margin_vs_spread={np.mean(m) if m else float('nan'):+.2f}", flush=True)
    rep("ALL", lambda r: True); rep("home DEN", lambda r: r["home"] == "DEN"); rep("home UTA", lambda r: r["home"] in ("UTA", "UTAH")); rep("home altitude(DEN|UTA)", lambda r: r["home"] in ("DEN", "UTA", "UTAH"))
    rep("home NOT alt", lambda r: r["home"] not in ("DEN", "UTA", "UTAH")); rep("away team b2b", lambda r: r["ab_"]); rep("home team b2b", lambda r: r["hb"]); rep("both b2b", lambda r: r["ab_"] and r["hb"])
    rep("neither b2b", lambda r: not r["ab_"] and not r["hb"])
    ls = sorted(r["line"] for r in rows); q1, q2 = ls[len(ls) // 3], ls[2 * len(ls) // 3]
    rep("line low", lambda r: r["line"] < q1); rep("line mid", lambda r: q1 <= r["line"] <= q2); rep("line high", lambda r: r["line"] > q2)
    ps = sorted(r["pace"] for r in rows); p1, p2 = ps[len(ps) // 3], ps[2 * len(ps) // 3]
    rep("realised pace low (ex-post)", lambda r: r["pace"] < p1); rep("realised pace high (ex-post)", lambda r: r["pace"] > p2)
    # player-level pace proxy known pre-game is the line itself; check also correlation total line vs actual
    xs = np.array([r["line"] for r in rows]); ys = np.array([r["line"] + r["tres"] for r in rows]); P(f"GAME|corr(line,actual)={np.corrcoef(xs, ys)[0,1]:.3f}|slope={np.polyfit(xs, ys, 1)[0]:.3f}", flush=True)

# ---------------- honest walk-forward engine
def prep(legs, key):
    b2 = collections.defaultdict(list)
    for l in legs: b2[(l["d"], l["b"])].append(l)
    for L in b2.values(): L.sort(key=lambda x: (-x[key], x["pid"]))
    return b2
def qual_tables(b2, RK):
    per = collections.defaultdict(dict)
    for (d, b), L in b2.items():
        n = []; s = []; cs = 0.0
        for r in range(RK):
            if r < len(L): cs += L[r]["won"] * L[r]["mm"]
            n.append(min(len(L), r + 1)); s.append(cs)
        per[b][d.toordinal()] = (n, s)
    out = {}
    for b, dm in per.items():
        ds = sorted(dm); out[b] = (np.array(ds), np.cumsum(np.array([dm[d][0] for d in ds], float), 0), np.cumsum(np.array([dm[d][1] for d in ds], float), 0))
    return out
def qualify(out, ms, T, RK, N1=60, N2=15):
    mso = ms.toordinal(); b2o = SEASON2.toordinal(); qb = {}
    for b, (ds, cn, cs) in out.items():
        i = int(np.searchsorted(ds, mso))
        if i == 0: continue
        if ms < SEASON2:
            tn = cn[i - 1]; ts = cs[i - 1]
            for r in range(RK, 0, -1):
                if tn[r - 1] >= N1 and ts[r - 1] / tn[r - 1] >= T: qb[b] = r; break
        else:
            j = int(np.searchsorted(ds, b2o))
            if j == 0: continue
            n1 = cn[j - 1]; s1 = cs[j - 1]; n2 = cn[i - 1] - n1; s2 = cs[i - 1] - s1
            for r in range(RK, 0, -1):
                if n1[r - 1] < N1 or s1[r - 1] / n1[r - 1] < T: continue
                if n2[r - 1] >= N2 and s2[r - 1] / n2[r - 1] < T: continue
                qb[b] = r; break
    return qb
def months_of(legs):
    return sorted({l["d"].replace(day=1) for l in legs if l["d"] >= TEST_FROM})
def wf_qual(legs, cfg, key):
    name, T, RK, size, ns, flex = cfg
    b2 = prep(legs, key); out = qual_tables(b2, RK)
    return b2, {ms: qualify(out, ms, T, RK) for ms in months_of(legs)}
def run_slips(b2, cfg, qbm, key, veto=None, dem=None, CAP=2, SHARE=1):
    name, T, RK, size, ns, flex = cfg
    day = collections.defaultdict(list)
    for (d, b), L in b2.items():
        qb = qbm.get(d.replace(day=1))
        if not qb or b not in qb: continue
        for l in L[:qb[b]]:
            if l["team"] is None or (veto and veto(l)): continue
            day[d].append(l)
    dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for d in sorted(day):
        C = sorted(day[d], key=lambda x: (-(x[key] - (10 if (dem and dem(x)) else 0)), x["pid"])); slips = []; pc = {}
        for _ in range(ns):
            cur = []; ts = set(); ps = set()
            for c in C:
                if len(cur) == size: break
                if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                if any(len((ps | {c["pid"]}) & u) > SHARE for u in slips): continue
                cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
            if len(cur) < size: break
            slips.append(ps); dd[d] += pay(size, flex, cur) - 1.0; cnt[d] += 1
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return dd, cnt
def roi_s(dd, cnt, se, days=None):
    ds = [d for d in (days if days is not None else dd) if se == 0 or blk(d) == se]; n = sum(cnt.get(d, 0) for d in ds)
    return (100 * sum(dd.get(d, 0.0) for d in ds) / n) if n else float("nan")
def delta_ci(ddb, cntb, dda, cnta, rng):
    dl = sorted(set(ddb) | set(dda)); xa = np.array([dda.get(d, 0.0) for d in dl]); xb = np.array([ddb.get(d, 0.0) for d in dl]); nb = max(1, sum(cntb.values())); bb = []
    for _ in range(B):
        ix = rng.integers(0, len(dl), len(dl)); bb.append(100 * (xa[ix].sum() - xb[ix].sum()) / nb)
    return np.percentile(bb, [5, 95])
def deltas(ddb, cntb, dda, cnta):
    days = sorted(set(ddb) | set(dda)); return [roi_s(dda, cnta, se, days) - roi_s(ddb, cntb, se, days) for se in (1, 2, 0)]

# ---------------- rules: return +1 favourable, -1 adverse, 0 none (side-specific)
def sd(over, under): return lambda l, o=over, u=under: (o if l["side"] == "Over" else u)
PTS = ("points", "pra", "pts_reb", "pts_ast")
def F(l, f): return l["fe"].get(f)
RULES = {
 "alt_visit(Over+,Under-)": lambda l: (1 if F(l, "alt") == "visit_alt" else 0) * (1 if l["side"] == "Over" else -1),
 "ret3plus(Under-)": lambda l: -1 if (F(l, "ret") == "ret" and l["side"] == "Under") else 0,
 "ret_miss1-2(Over-,Under+)": lambda l: (1 if F(l, "ret") == "miss1-2" else 0) * (-1 if l["side"] == "Over" else 1),
 "under_b2b(+)": lambda l: 1 if (F(l, "rest") == "b2b" and l["side"] == "Under") else 0,
 "restr(Over-,Under+)": lambda l: (1 if F(l, "restr") == "restr" else 0) * (-1 if l["side"] == "Over" else 1),
 "backok(Over+,Under-)": lambda l: (1 if F(l, "restr") == "backok" else 0) * (1 if l["side"] == "Over" else -1),
 "demo(Over-,Under+)": lambda l: (1 if F(l, "chg") == "demo" else 0) * (-1 if l["side"] == "Over" else 1),
 "promo(Over+,Under-)": lambda l: (1 if F(l, "chg") == "promo" else 0) * (1 if l["side"] == "Over" else -1),
 "bench_role(Over+,Under-)": lambda l: (1 if F(l, "role2") == "bench" else 0) * (1 if l["side"] == "Over" else -1),
 "highT(Over+,Under-)": lambda l: (1 if F(l, "gt") == "highT" else 0) * (1 if l["side"] == "Over" else -1),
 "lowT(Over-,Under+)": lambda l: (1 if F(l, "gt") == "lowT" else 0) * (-1 if l["side"] == "Over" else 1),
 "blow(Over-,Under+)": lambda l: (1 if F(l, "spr") == "blow" else 0) * (-1 if l["side"] == "Over" else 1),
 "close(Over+,Under-)": lambda l: (1 if F(l, "spr") == "close" else 0) * (1 if l["side"] == "Over" else -1),
 "highI(Over+,Under-)": lambda l: (1 if F(l, "tt") == "highI" else 0) * (1 if l["side"] == "Over" else -1),
 "lowI(Over-,Under+)": lambda l: (1 if F(l, "tt") == "lowI" else 0) * (-1 if l["side"] == "Over" else 1),
 "Under_pts_oppsoft(-)": lambda l: -1 if (F(l, "oppdef") == "soft" and l["side"] == "Under" and l["prop"] in PTS) else 0,
 "restr_rev(Over+,Under-)[posthoc]": lambda l: (1 if F(l, "restr") == "restr" else 0) * (1 if l["side"] == "Over" else -1),
 "hiblow(Over+,Under-)[posthoc]": lambda l: (1 if F(l, "gtspr") == "high_blow" else 0) * (1 if l["side"] == "Over" else -1),
 "Under_pts_blowfav(-)[posthoc]": lambda l: -1 if (l["side"] == "Under" and l["prop"] in PTS and (F(l, "spr") == "blow" or F(l, "fav3") == "fav")) else 0,
 "Under_pts_close(+)[posthoc]": lambda l: 1 if (l["side"] == "Under" and l["prop"] in PTS and F(l, "spr") == "close") else 0,
 "Over_dog(+)[posthoc]": lambda l: 1 if (l["side"] == "Over" and F(l, "fav3") == "dog") else 0,
}
_BASE = dict(RULES)
def adverse_count(l):
    n = 0
    for k, f in _BASE.items():
        if k.startswith(("restr(", "backok(", "lowT(", "lowI(", "close(", "bench_role(")): continue
        if f(l) < 0: n += 1
    return n
RULES["adverse>=2(any rule)"] = lambda l: -1 if adverse_count(l) >= 2 else 0
RULES["adverse>=1(any rule)"] = lambda l: -1 if adverse_count(l) >= 1 else 0

CFG_ALL = {"UD2x3": ("UD2x3", .54, 5, 2, 3, False), "UD4x6": ("UD4x6", .535, 4, 4, 6, True), "PP5x6": ("PP5x6", .54, 5, 5, 6, True), "PP5x10": ("PP5x10", .53, 7, 5, 10, True)}
def mode_wf(legs):
    for l in legs: l["ev"] = l["hre"] * l["mm"]
    names = os.environ.get("CFGS", "ALL"); cfgs = [CFG_ALL[k] for k in (["UD2x3", "UD4x6"] if APP == "underdog" else ["PP5x6"]) if names == "ALL" or k in names.split(",")]
    key0 = "ev" if APP == "underdog" else "hre"; rng = np.random.default_rng(21)
    ruleset = os.environ.get("RULESET", "ALL"); mods = os.environ.get("MODS", "boost,veto,demote").split(","); mags = [float(x) for x in os.environ.get("MAGS", "0.02,0.05").split(",")]
    rn = [r for i, r in enumerate(RULES) if ruleset == "ALL" or f"r{i}" in ruleset.split(",")]
    P("RULEIDS|" + ";".join(f"r{i}={r}" for i, r in enumerate(RULES)))
    for cfg in cfgs:
        # baselines: honest WF with ev sort, hre sort, T grid
        res = {}
        for key in ("ev", "hre") if APP == "underdog" else ("hre",):
            for dT in ((-.01, 0, .01, .02) if os.environ.get("TGRID", "1") == "1" else (0,)):
                c2 = (cfg[0], cfg[1] + dT) + cfg[2:]
                b2, qbm = wf_qual(legs, c2, key); dd, cnt = run_slips(b2, c2, qbm, key)
                nq = np.mean([len(q) for q in qbm.values()])
                P(f"WFBASE|{APP}|{cfg[0]}|sort={key}|T={c2[1]:.3f}|avgQualBuckets={nq:.1f}|{summarize(dd, cnt)}", flush=True)
                if key == key0 and dT == 0: res = (b2, qbm, dd, cnt)
        b2, qbm, ddb, cntb = res
        P(f"WFBASEFINAL|{APP}|{cfg[0]}|key={key0}|{summarize(ddb, cntb)}", flush=True)
        # per-month qualified buckets listing for spec (last month)
        lm = max(qbm); P(f"WFQUAL|{APP}|{cfg[0]}|month={lm}|" + ";".join(f"{b[0]}.{b[1]}.{b[2]}<=r{r}" for b, r in sorted(qbm[lm].items())), flush=True)
        for rname in rn:
            fn = RULES[rname]; sg = [fn(l) for l in legs]
            nzs = {s_: sum(1 for l, x in zip(legs, sg) if x and l["side"] == s_) for s_ in ("Over", "Under")}; tot = {s_: sum(1 for l in legs if l["side"] == s_) for s_ in ("Over", "Under")}
            prev = {s_: nzs[s_] / max(1, tot[s_]) for s_ in tot}
            if sum(1 for x in sg if x) < 100: P(f"RULE3|{APP}|{cfg[0]}|{rname}|skip(n<100)"); continue
            sgn_side = {}
            for l, x in zip(legs, sg):
                if x: sgn_side.setdefault((l["side"], x), 0)
            for mod in mods:
                variants = [("veto", None)] if mod == "veto" else ([("demote", None)] if mod == "demote" else [(f"boost{m}", m) for m in mags])
                if mod in ("veto", "demote") and not any(x < 0 for x in sg): continue
                for vname, mg in variants:
                    def run(sig):
                        if mod == "boost":
                            for l, x in zip(legs, sig): l["sc"] = l[key0] + mg * x
                            b2x, q2 = wf_qual(legs, cfg, "sc"); return run_slips(b2x, cfg, q2, "sc")
                        flag = {id(l): (x < 0) for l, x in zip(legs, sig)}
                        return run_slips(b2, cfg, qbm, key0, veto=(lambda l: flag[id(l)]) if mod == "veto" else None, dem=(lambda l: flag[id(l)]) if mod == "demote" else None)
                    dda, cnta = run(sg); dl = deltas(ddb, cntb, dda, cnta); lo, hi = delta_ci(ddb, cntb, dda, cnta, rng)
                    pds = []
                    for ps in range(NPLAC):
                        rr = random.Random(700 + ps)
                        sig = [(((1 if x > 0 else -1) if x else (rr.choice([1, -1]) if False else 0)) if False else 0) for x in sg]
                        # placebo: random legs on the same side with same prevalence, same sign convention as rule on that side
                        sgn = {}
                        for l, x in zip(legs, sg):
                            if x and l["side"] not in sgn: sgn[l["side"]] = x
                        sig = [(sgn.get(l["side"], 0) if rr.random() < prev[l["side"]] else 0) for l in legs]
                        if mod in ("veto", "demote") and not any(x < 0 for x in sig): continue
                        dp, cp = run(sig); pds.append(deltas(ddb, cntb, dp, cp))
                    pd = np.array(pds) if pds else np.zeros((1, 3))
                    txt = "|".join(f"{nm} base {roi_s(ddb, cntb, se):+.1f} adj {roi_s(dda, cnta, se):+.1f} d={dl[k]:+.1f} plc mean {pd[:, k].mean():+.1f} p90 {np.percentile(pd[:, k], 90):+.1f} beat {100*(pd[:, k] < dl[k]).mean():.0f}%" for k, (nm, se) in enumerate((("25/26", 1), ("26/27", 2), ("all", 0))))
                    P(f"RULE3|{APP}|{cfg[0]}|{rname}|{vname}|prev O={prev['Over']*100:.1f}% U={prev['Under']*100:.1f}%|{txt}|all-delta CI [{lo:+.1f},{hi:+.1f}]|slips {sum(cntb.values())}->{sum(cnta.values())}", flush=True)

def mode_spec(legs):
    for l in legs: l["ev"] = l["hre"] * l["mm"]
    cfgs = [CFG_ALL[k] for k in (["UD2x3", "UD4x6"] if APP == "underdog" else ["PP5x6"])]
    key0 = "ev" if APP == "underdog" else "hre"; rng = np.random.default_rng(33)
    SPEC = {"S1_Under_highTotal": lambda l: l["side"] == "Under" and F(l, "gt") == "highT",
            "S2_Under_highTotal_bigSpread": lambda l: l["side"] == "Under" and F(l, "gtspr") == "high_blow",
            "S3_composite_adverse2": lambda l: RULES["adverse>=2(any rule)"](l) < 0,
            "S4_S1_or_Under_restr": lambda l: (l["side"] == "Under" and (F(l, "gt") == "highT" or F(l, "restr") == "restr"))}
    for cfg in cfgs:
        b2, qbm = wf_qual(legs, cfg, key0); ddb, cntb = run_slips(b2, cfg, qbm, key0)
        P(f"SPECBASE|{APP}|{cfg[0]}|{summarize(ddb, cntb)}", flush=True)
        for sn, fn in SPEC.items():
            flag = {id(l): bool(fn(l)) for l in legs}
            dda, cnta = run_slips(b2, cfg, qbm, key0, veto=lambda l: flag[id(l)])
            ddd, cntd = run_slips(b2, cfg, qbm, key0, dem=lambda l: flag[id(l)])
            ms = sorted({d.replace(day=1) for d in set(ddb) | set(ddd)})
            mb = [sum(v for d, v in ddb.items() if d.replace(day=1) == m) for m in ms]; ma = [sum(v for d, v in ddd.items() if d.replace(day=1) == m) for m in ms]
            lo, hi = delta_ci(ddb, cntb, ddd, cntd, rng)
            P(f"SPEC|{APP}|{cfg[0]}|{sn}|flagged={100*np.mean([flag[id(l)] for l in legs]):.1f}%|DEMOTE {summarize(ddd, cntd)}|VETO {summarize(dda, cnta)}|months better {sum(1 for x, y in zip(ma, mb) if x > y)}/{sum(1 for x, y in zip(ma, mb) if x != y)}|CI delta ROI [{lo:+.1f},{hi:+.1f}]", flush=True)

def main():
    conn, tmm, rows, G, TG, refgames = f2.load()
    legs = f2.build(tmm, rows, G, TG, refgames)
    TOT, SPR, TL, TLD = add_feats(legs, G, TG, conn)
    if MODE == "screen": mode_screen(legs)
    if MODE == "game": mode_game(TG, TOT, SPR, TL, TLD)
    if MODE == "wf": mode_wf(legs)
    if MODE == "spec": mode_spec(legs)
    import psycopg
    f2.save(psycopg.connect(os.environ["DATABASE_URL"]))
if __name__ == "__main__": main()
