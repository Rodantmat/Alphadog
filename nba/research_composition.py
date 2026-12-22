#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) COMPOSITION/CORRELATION/EXPOSURE front. Reuses pool-method qualification of research_pool_slips.py,
then sweeps composition rules (team cap, game cap, side mode, prop distinctness, per-day team/game exposure, player cap, share).
Env: APP (underdog|prizepicks), PRICE (UD|PP|SL|FL), T, RK, SIZES, NS, LTS, MODE (corr|sweep)."""
import os, datetime as dt, collections, itertools
import numpy as np, psycopg
D = dt.date.fromisoformat
T = float(os.environ.get("T", ".535")); RK = int(os.environ.get("RK", "4"))
N1 = int(os.environ.get("N1", "60")); N2 = int(os.environ.get("N2", "15"))
SIZE = int(os.environ.get("SIZE", "4")); NS = int(os.environ.get("NS", "6"))
APP = os.environ.get("APP", "underdog"); PRICE = os.environ.get("PRICE", "UD")
LTS = os.environ.get("LTS", "").split(",") if os.environ.get("LTS") else None
MODE = os.environ.get("MODE", "sweep")
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
def blk(d): return 2 if d >= D("2026-07-01") else 1
CP, SLB = 1.788, {2: 1.0, 3: 1.0797, 4: 1.102}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
def payud(n, flex, legs):
    h = sum(l["won"] for l in legs); mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]
        return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)
def pay(n, flex, legs):
    h = sum(l["won"] for l in legs)
    if PRICE == "PP": return PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0)
    if PRICE in ("SL", "FL"):
        return 0.0 if h != n else (CP ** n * SLB[n] if PRICE == "SL" else CP ** n)
    return payud(n, flex, legs)
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
tmm = {}
for p_, g_, t_, m_ in conn.execute("select distinct on (player_id, game_date) replace(player_id,'nba_',''), game_date, team_id, matchup from nba_stats.player_game_log where game_date>=date '2025-07-01' order by player_id, game_date"):
    a = m_.replace(" vs. ", " @ ").split(" @ "); tmm[(p_, g_)] = (t_, str(g_) + "".join(sorted(a)))
rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
    where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (APP,)).fetchall()
by = collections.defaultdict(list)
for d, s, p, lt, w, mm, h, pid in rows:
    if LTS and lt not in LTS: continue
    by[(d, s, p, lt)].append((float(h), float(w), float(mm if APP == 'underdog' else 1.0), pid))
legs = []
for (d, s, p, lt), L in by.items():
    L.sort(key=lambda x: -x[0])
    for i, (h, w, mm, pid) in enumerate(L[:RK]):
        tg = tmm.get((pid, d))
        legs.append(dict(d=d, b=(s, p, lt), side=s, prop=p, rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=tg[0] if tg else None, game=tg[1] if tg else None, blk=blk(d)))
agg = collections.defaultdict(lambda: [0, 0.0])
for l in legs:
    for r in range(l["rk"], RK + 1):
        a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
qual = {}
for (b, r, k), a in list(agg.items()):
    if k != 1: continue
    a2 = agg.get((b, r, 2))
    if a2 and a[0] >= N1 and a2[0] >= N2 and a[1] / a[0] >= T and a2[1] / a2[0] >= T: qual[(b, r)] = 1
qb = {}
for (b, r) in qual: qb[b] = max(qb.get(b, 0), r)
print(f"CFG|APP={APP}|PRICE={PRICE}|T={T}|RK={RK}|SIZE={SIZE}|NS={NS}|qual_buckets={len(qb)}", flush=True)
day = collections.defaultdict(list)
for l in legs:
    if l["b"] in qb and l["rk"] <= qb[l["b"]] and l["team"] is not None: day[l["d"]].append(l)
def build(size, ns, R):
    flex = size >= 3; res = []; feats = []
    teamcap = R.get("teamcap", 1); gamecap = R.get("gamecap", 9); sidemode = R.get("side", "any"); pdist = R.get("pdist", 1)
    dteam = R.get("dteam", 99); dgame = R.get("dgame", 99); cap = R.get("cap", 2); share = R.get("share", 1); maxside = R.get("maxside", 99)
    for d in sorted(day):
        C = sorted(day[d], key=lambda x: -x["hre"]); slips = []; pc = {}; tc = collections.Counter(); gc = collections.Counter()
        for _ in range(ns):
            cur = []; ps = set(); tcs = collections.Counter(); gcs = collections.Counter(); sc = collections.Counter(); props = set()
            for c in C:
                if len(cur) == size: break
                if c["pid"] in ps or pc.get(c["pid"], 0) >= cap: continue
                if tcs[c["team"]] >= teamcap or gcs[c["game"]] >= gamecap: continue
                if tc[c["team"]] >= dteam or gc[c["game"]] >= dgame: continue
                if any(len((ps | {c["pid"]}) & u) > share for u in slips): continue
                if sc[c["side"]] >= maxside: continue
                if sidemode == "over" and c["side"] != "over": continue
                if sidemode == "under" and c["side"] != "under": continue
                last = len(cur) == size - 1
                if sidemode == "mixed" and last and len(sc) == 1 and c["side"] in sc: continue
                if pdist > 1 and last and len(props | {c["prop"]}) < min(pdist, size): continue
                if pdist > 1 and c["prop"] in props and len(props) < min(pdist, size) and (size - len(cur)) <= (min(pdist, size) - len(props)): continue
                cur.append(c); ps.add(c["pid"]); tcs[c["team"]] += 1; gcs[c["game"]] += 1; sc[c["side"]] += 1; props.add(c["prop"])
            if len(cur) < size: break
            slips.append(ps); u = pay(size, flex, cur) - 1.0; res.append((d, u))
            feats.append((d, cur, u))
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1; tc[c["team"]] += 1; gc[c["game"]] += 1
    return res, feats
def stats(res):
    if len(res) < 20: return None
    dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for d, x in res: dd[d] += x; cnt[d] += 1
    ds = sorted(dd); x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds])
    def roi(m): return 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    m27 = np.array([d >= D("2026-07-01") for d in ds]); m26 = ~m27
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x:
        run = run + 1 if v < 0 else 0; bst = max(bst, run)
    per = np.array([u for _, u in res])
    return dict(days=len(ds), spd=n.mean(), roi=roi(np.ones(len(ds), bool)), r26=roi(m26), r27=roi(m27), lose=100 * (x < 0).mean(), run=bst, dd=mdd, worst=x.min(), sd=x.std(), slipsd=per.std(), units=x.sum(), ds=ds, x=x, n=n)
RNG = np.random.default_rng(7); BASEST = {}
def boot(st):
    x, n = st["x"], st["n"]; k = len(x); idx = RNG.integers(0, k, (1500, k))
    r = 100 * x[idx].sum(1) / n[idx].sum(1); return np.percentile(r, [5, 95])
def dboot(st):
    b = BASEST.get("b")
    if b is None or st is b: return None
    dm = {d: v for d, v in zip(b["ds"], b["x"])}; dr = {d: v for d, v in zip(st["ds"], st["x"])}
    alld = sorted(set(dm) | set(dr)); diff = np.array([dr.get(d, 0.0) - dm.get(d, 0.0) for d in alld]); k = len(diff)
    idx = RNG.integers(0, k, (1500, k)); m = diff[idx].mean(1); return diff.mean(), np.percentile(m, [5, 95])
def line(tag, st):
    if not st: print(f"RES|{tag}|too few"); return
    lo, hi = boot(st); dd_ = dboot(st); ex = f"|dU/day={dd_[0]:+.2f}[{dd_[1][0]:+.2f},{dd_[1][1]:+.2f}]" if dd_ else ""
    print(f"RES|{tag}|ROIci90=[{lo:+.0f},{hi:+.0f}]{ex}|h1={st['x'][:len(st['x'])//2].sum()/max(1,st['n'][:len(st['x'])//2].sum())*100:+.0f}|h2={st['x'][len(st['x'])//2:].sum()/max(1,st['n'][len(st['x'])//2:].sum())*100:+.0f}|ndays={st['days']}")
    print(f"RES|{tag}|days={st['days']}|spd={st['spd']:.1f}|ROI={st['roi']:+.1f}|r26={st['r26']:+.1f}|r27={st['r27']:+.1f}|lose%={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|worst={st['worst']:.1f}|daySD={st['sd']:.2f}|U={st['units']:+.0f}", flush=True)
if MODE == "corr":
    # realized vs independence by composition feature, baseline builder with loose rules (team cap 2) to get variation
    for R in ({"teamcap": 2, "cap": 3, "share": 2}, {"teamcap": 1}):
        res, feats = build(SIZE, NS, R)
        grp = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0, 0.0])
        for d, cur, u in feats:
            g = collections.Counter(c["game"] for c in cur); t = collections.Counter(c["team"] for c in cur); s = collections.Counter(c["side"] for c in cur)
            keys = ["all", "sameteam" if max(t.values()) > 1 else "noteam", "samegame" if max(g.values()) > 1 else "nogame",
                    "mixedside" if len(s) > 1 else "oneside_" + list(s)[0], "props%d" % len({c["prop"] for c in cur}), "season%d" % cur[0]["blk"]]
            for k in keys:
                a = grp[k]; a[0] += 1; a[1] += sum(c["won"] for c in cur); a[2] += sum(c["hre"] for c in cur); a[3] += (1 if all(c["won"] for c in cur) else 0)
                p = 1.0
                for c in cur: p *= c["hre"]
                a[4] += p; a[5] += u
        for k, a in sorted(grp.items()):
            print(f"CORR|R={R}|{k}|n={a[0]}|hits/slip={a[1]/a[0]:.3f}|exp={a[2]/a[0]:.3f}|Pall={a[3]/a[0]:.4f}|Pindep={a[4]/a[0]:.4f}|ROI={100*a[5]/a[0]:+.1f}")
else:
    if MODE == "ns":
        for ns in (1, 2, 3, 4, 6, 8, 10):
            for R in ({}, {"dteam": 2}, {"maxside": 2}):
                line(f"NS={ns}|{R}", stats(build(SIZE, ns, R)[0]))
        raise SystemExit
    base = {}
    BASEST["b"] = stats(build(SIZE, NS, base)[0]); line("BASE", BASEST["b"])
    grids = [("teamcap", [2, 3]), ("gamecap", [1, 2]), ("side", ["over", "under", "mixed"]), ("maxside", [1, 2, 3]), ("pdist", [2, 3]),
             ("dteam", [1, 2, 3]), ("dgame", [3, 4]), ("cap", [1, 3, 4]), ("share", [0, 2, 3])]
    for k, vs in grids:
        for v in vs: line(f"{k}={v}", stats(build(SIZE, NS, {k: v})[0]))
    for combo in ({"gamecap": 1, "pdist": 2}, {"gamecap": 1, "dteam": 2}, {"gamecap": 1, "dgame": 3, "cap": 1}, {"side": "mixed", "gamecap": 1}, {"dteam": 2, "dgame": 3}, {"gamecap": 1, "dteam": 3, "cap": 1, "share": 0}):
        line("COMBO" + str(combo), stats(build(SIZE, NS, combo)[0]))
