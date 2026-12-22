#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) composition round 7: the Prediction-leg problem (placeable-only UD evidence). Prints only (R7| lines).
MODE f1 (flag semantics, flag-rate model, flagged-vs-clean outcome test), u1 (UD4x3 on the placeable universe: qualification x pool x world grid),
u2 (other UD structures / line types / Power on the placeable universe), p1 (multi-app frontier UD placeable + PP5, exposure caps, stake MC).
WORLDS: flags are known only from 2026-10-20 (W0). Earlier days: flag SIMULATED = Bernoulli(scale * p_hat(prop, line_type, hre band)) fitted on the flag window, independent of the
outcome; scale 0 = nothing flagged before W0 (optimistic), 1 = flag-window rate. FM (leg universe): all = rank among all legs, pl = flagged legs (prediction or hide)
removed BEFORE ranking (builder v3.6 / v3.7), ph = only hidden removed, allx = all-legs ranking then flagged dropped (round 6). QFM = universe for bucket qualification, PFM = universe of the daily pool.
Env: MODE NW SETS SCALES VP"""
import os, datetime as dt, collections, itertools, json, re, unicodedata
import numpy as np, psycopg
D = dt.date.fromisoformat
MODE = os.environ.get("MODE", "f1"); NW = int(os.environ.get("NW", "3"))
VP = float(os.environ.get("VP", "0.035"))
N1 = 60; N2 = 15; S2 = D("2026-07-01"); S1 = D("2025-07-01"); BIG = D("2100-01-01"); VP = float(os.environ.get("VP", "0.035"))
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
def payud(n, flex, legs):
    h = sum(l["won"] for l in legs); mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]; return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)
def pay(price, n, flex, legs):
    h = sum(l["won"] for l in legs)
    if price == "PP": return PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0)
    return payud(n, flex, legs)
def pay_k(price, size, flex, keep):  # void downgrade: remaining legs re-priced as a smaller slip; <=1 leg -> refund
    k = len(keep)
    if k == size: return pay(price, size, flex, keep)
    if k <= 1: return 1.0
    if price == "UD": return payud(k, flex and k >= 3, keep)
    h = int(sum(l["won"] for l in keep))
    return PPF[k].get(h, 0.0) if (flex and k >= 3) else (PPP[k] if h == k else 0.0)
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
tmm = {}
for p_, g_, t_, m_ in conn.execute("select distinct on (player_id, game_date) replace(player_id,'nba_',''), game_date, team_id, matchup from nba_stats.player_game_log where game_date>=date '2025-07-01' order by player_id, game_date"):
    a = m_.replace(" vs. ", " @ ").split(" @ "); tmm[(p_, g_)] = (t_, str(g_) + "".join(sorted(a)))
_NC = {}
def norm(n):
    if n in _NC: return _NC[n]
    x = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", x); x = re.sub(r"[^a-z0-9]", "", x); _NC[n] = x; return x
PROP2MKT = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes",
            "steals": "player_steals", "blocks": "player_blocks", "stocks": "player_blocks_steals", "pra": "player_points_rebounds_assists",
            "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists",
            "points_q1": "player_points_q1", "rebounds_q1": "player_rebounds_q1", "assists_q1": "player_assists_q1", "points_h1": "player_points_h1",
            "pra_h1": "player_1h_pts_+_rebs_+_asts", "fantasy_score": "player_fantasy_points",
            "double_double": "player_to_record_a_double_double", "triple_double": "player_to_record_a_triple_double"}
NAMES = {p: n for p, n in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
FLG = {}
for gd, pl, bm, ln, pm_, hd in conn.execute("""select game_date, player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
    select game_date, player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by game_date, player, base_market, line) mx from nba_market.ud_line_flags) t where fetched_at=mx group by 1,2,3,4"""):
    FLG[(gd, norm(pl), bm, round(float(ln), 2))] = (bool(pm_), bool(hd))
FLAGDAYS = sorted({k[0] for k in FLG}); W0 = FLAGDAYS[0]
LTN = {"R": "regular", "L": "lower_payout", "H": "higher_payout"}
RAWC = {}
def rawrows(base):
    """base underdog -> all line types; prizepicks -> regular only. Row: dict-free tuple (d, side, prop, lt, won, mm, hre, pid, sr, rf, line, known, flagged, hidden)"""
    if base in RAWC: return RAWC[base]
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), score_roi, roi_floor, line from nba_research.legs_graded
      where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null and score_roi is not null and roi_floor is not null
      order by game_date, player_id, prop, side, line_type, line""", (base,)).fetchall()
    out = []
    for d, s, p, lt, w, mm, h, pid, sr, rf, ln in rows:
        if base == "prizepicks" and lt != "regular": continue
        known = False; fg = False; hd = False
        if base == "underdog" and d >= W0:
            bm = PROP2MKT.get(p)
            if bm is not None and ln is not None:
                f = FLG.get((d, norm(NAMES.get(pid)), bm, round(float(ln), 2)))
                if f is not None: known = True; fg = f[0] or f[1]; hd = f[1]
        out.append((d, s.lower(), p, lt, float(w), float(mm) if base == "underdog" else 1.0, float(h), pid, float(sr), float(rf), float(ln) if ln is not None else None, known, fg, hd))
    RAWC[base] = out; return out
HB = [.5, .55, .6, .65, .7]
def hband(h): return int(np.digitize([h], HB)[0])
_PH = {}
def phat():
    """flag-rate model on the flag window: P(flagged | prop, lt, hre band) smoothed to (prop, hb) to prop; P(hidden | flagged, prop)."""
    if _PH: return _PH
    rows = rawrows("underdog"); c3 = collections.Counter(); n3 = collections.Counter(); c2 = collections.Counter(); n2 = collections.Counter(); c1 = collections.Counter(); n1 = collections.Counter(); hh = collections.Counter(); hn = collections.Counter()
    tc = tn = 0
    for r in rows:
        if r[0] < W0 or not r[11]: continue
        hb = hband(r[6]); f = 1 if r[12] else 0
        c3[(r[2], r[3], hb)] += f; n3[(r[2], r[3], hb)] += 1; c2[(r[2], hb)] += f; n2[(r[2], hb)] += 1; c1[r[2]] += f; n1[r[2]] += 1; tc += f; tn += 1
        if f: hh[r[2]] += 1 if r[13] else 0; hn[r[2]] += 1
    g = tc / max(tn, 1); A = 20.0
    p1 = {p: (c1[p] + A * g) / (n1[p] + A) for p in n1}
    p2 = {k: (c2[k] + A * p1[k[0]]) / (n2[k] + A) for k in n2}
    p3 = {k: (c3[k] + A * p2[(k[0], k[2])]) / (n3[k] + A) for k in n3}
    ph = {p: (hh[p] + 5 * 0.1) / (hn[p] + 5) for p in hn}
    _PH.update(dict(p1=p1, p2=p2, p3=p3, ph=ph, g=g)); return _PH
_PRB = {}
def preds():
    if "a" in _PRB: return _PRB["a"], _PRB["h"]
    M = phat(); rows = rawrows("underdog"); pa = np.zeros(len(rows)); ph = np.zeros(len(rows))
    for i, r in enumerate(rows):
        hb = hband(r[6]); p = M["p3"].get((r[2], r[3], hb)) or M["p2"].get((r[2], hb)) or M["p1"].get(r[2], M["g"])
        pa[i] = p; ph[i] = M["ph"].get(r[2], 0.1)
    _PRB["a"] = pa; _PRB["h"] = ph; return pa, ph
_WF = {}
def free_world(wk):
    for k in [k for k in DATA if k[3] == wk and wk is not None]: del DATA[k]
    for k in [k for k in _PC if k[6] == wk and wk is not None]: del _PC[k]
    _WF.pop(wk, None)
def worldflags(wk):
    """wk = (scale, seed) or None. returns (flagged bool array, hidden bool array) per UDrow; known rows real; unknown rows (d<W0): simulated (scale>0) else clean."""
    if wk in _WF: return _WF[wk]
    rows = rawrows("underdog"); n = len(rows); kn = np.array([r[11] for r in rows]); fg = np.array([r[12] for r in rows]); hd = np.array([r[13] for r in rows])
    pre = np.array([r[0] < W0 for r in rows])
    if wk is not None and wk[0] > 0:
        pa, ph = preds(); rng = np.random.default_rng(1000 + wk[1]); u1 = rng.random(n); u2 = rng.random(n)
        sf = pre & (u1 < np.minimum(1.0, wk[0] * pa)); sh = sf & (u2 < ph)
        fg = np.where(pre, sf, fg); hd = np.where(pre, sh, hd)
    _WF[wk] = (fg, hd); return _WF[wk]
KEYF = {"hre": lambda h, mm, sr, rf: h, "ev": lambda h, mm, sr, rf: h * mm, "sr": lambda h, mm, sr, rf: sr, "rf": lambda h, mm, sr, rf: rf}
DATA = {}
def getlegs(app, rkey, fm="all", wk=None):
    base = app.split(":")[0]; ud = base == "underdog"; lts = {LTN[c] for c in app.split(":")[1]} if ":" in app else None
    k = (app, rkey, fm if ud else "all", wk if (ud and fm != "all") else None)
    if k in DATA: return DATA[k]
    kf = KEYF[rkey]; rows = rawrows(base); fgA, hdA = worldflags(wk) if ud else (None, None); by = collections.defaultdict(list)
    for i, r in enumerate(rows):
        d, s, p, lt, w, mm, h, pid, sr, rf, ln = r[:11]
        if lts is not None and lt not in lts: continue
        fg = bool(fgA[i]) if ud else False; hd = bool(hdA[i]) if ud else False
        if fm == "pl" and fg: continue
        if fm == "ph" and hd: continue
        by[(d, s, p, lt)].append((kf(h, mm, sr, rf), h, w, mm, pid, sr, rf, ln, fg, hd))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: (-x[0], -x[1], x[4]))
        for i, (kv, h, w, mm, pid, sr, rf, ln, fg, hd) in enumerate(L[:7]):
            if fm == "allx" and fg: continue
            tg = tmm.get((pid, d))
            legs.append(dict(d=d, b=(s, p, lt), side=s, prop=p, line=ln, fl=("hide" if hd else ("prediction" if fg else "")), fh=hd, rk=i + 1, hre=h, won=w, mm=mm, pid=pid, ev=h * mm, sr=sr, rf=rf, team=tg[0] if tg else None, game=tg[1] if tg else None))
    bym = collections.defaultdict(list)
    for l in legs: bym[(l["d"].year, l["d"].month)].append(l)
    DATA[k] = (legs, {}, bym); return DATA[k]
def cumwin(app, rkey, fm, wk, lo, hi, RK):
    L, cache, _ = getlegs(app, rkey, fm, wk); k = (lo, hi)
    if k not in cache:
        s = collections.defaultdict(lambda: [0, 0.0])
        for l in L:
            if lo <= l["d"] < hi: a = s[(l["b"], l["rk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
        cache[k] = s
    s = cache[k]; out = {}
    for b in {b for b, _ in s}:
        n = 0; sm = 0.0
        for r in range(1, RK + 1):
            a = s.get((b, r))
            if a: n += a[0]; sm += a[1]
            out[(b, r)] = (n, sm)
    return out
def qbuckets(app, rkey, T, RK, hi, qfm, wk):
    """roll (expanding, combined seasons, data before the month) + 2026-27 veto once the month is >= S2 (v3.5 pool rule: n>=60 v>=T, and 2026-27 block (n>=15) not below T)."""
    q = {}
    c1 = cumwin(app, rkey, qfm, wk, S1, min(hi, S2), RK); c2 = cumwin(app, rkey, qfm, wk, S2, hi, RK) if hi > S2 else {}
    for k_ in set(c1) | set(c2):
        n1, s1 = c1.get(k_, (0, 0.0)); n2, s2 = c2.get(k_, (0, 0.0)); n = n1 + n2; sm = s1 + s2
        if n >= N1 and sm / n >= T and not (n2 >= N2 and s2 / n2 < T): q[k_[0]] = max(q.get(k_[0], 0), k_[1])
    return q
_PC = {}
def pool(app, rkey, T, RK, pm=None, qfm="all", pfm="all", wk=None):
    k = (app, rkey, T, RK, qfm, pfm, wk)
    if k not in _PC:
        L, _, bym = getlegs(app, rkey, pfm, wk); day = collections.defaultdict(list); nq = []
        for (y, m) in sorted(bym):
            lo = D(f"{y}-{m:02d}-01")
            if lo < D("2026-01-01"): continue
            q = qbuckets(app, rkey, T, RK, lo, qfm, wk); nq.append(len(q))
            for l in bym[(y, m)]:
                if l["team"] is not None and l["b"] in q and l["rk"] <= q[l["b"]]: day[l["d"]].append(l)
        _PC[k] = (day, nq)
    return _PC[k]

RNG = np.random.default_rng(11)
def build_multi(cfgs, G=None):
    """cfgs: dict(name, pool, size, ns, price, R, kind). G global: indep(each cfg own counters = live builder), gcap (player slips cap across all apps), ggame, glcap (same player/prop/side cap),
    xdisj (a player used by one app only), xshare (share rule across apps). Default: share rule + per-app player cap within the same kind; no cross-app constraint."""
    G = G or {}; gcap = G.get("gcap", 99); ggame = G.get("ggame", 99); glcap = G.get("glcap", 99); gteam = G.get("gteam", 99)
    days = set()
    for c in cfgs: days |= set(c["pool"])
    out = []
    for d in sorted(days):
        pc = collections.Counter(); pca = collections.Counter(); slips = []; tc = collections.Counter(); gc = collections.Counter(); lc = collections.Counter(); usedby = collections.defaultdict(set)
        for ci, cfg in enumerate(cfgs):
            C0 = cfg["pool"].get(d)
            if not C0: continue
            size, ns, price, R = cfg["size"], cfg["ns"], cfg["price"], cfg["R"]; ak = ci if G.get("indep") else cfg.get("kind", price)
            C0 = [c for c in C0 if R.get("rmin", 1) <= c["rk"] <= R.get("rmax", 99) and c["hre"] >= R.get("hmin", 0) and c["ev"] >= R.get("emin", 0)]
            if not C0: continue
            flex = size >= 3 and not R.get("power"); teamcap = R.get("teamcap", 1); dteam = R.get("dteam", 99); dgame = R.get("dgame", 99)
            capp = R.get("cap", 2); share = R.get("share", 1); sk = R.get("sk", "ev")
            static = sorted(C0, key=lambda x: (-x[sk], -x["hre"], x["pid"]))
            for k_ in range(ns):
                cur = []; ps = set(); tcs = collections.Counter()
                for c in static:
                    if len(cur) == size: break
                    pid = c["pid"]
                    if pid in ps or pca[(ak, pid)] >= capp or pc[pid] >= gcap: continue
                    if G.get("xdisj") and usedby[pid] and ak not in usedby[pid]: continue
                    if tcs[c["team"]] >= teamcap: continue
                    if tc[c["team"]] >= min(dteam, gteam) or gc[c["game"]] >= min(dgame, ggame): continue
                    if lc[(pid, c["prop"], c["side"])] >= glcap: continue
                    if any(len((ps | {pid}) & u) > share for a_, u in slips if (G.get("xshare") or a_ == ak)): continue
                    cur.append(c); ps.add(pid); tcs[c["team"]] += 1
                if len(cur) < size: break
                slips.append((ak, ps)); out.append(dict(d=d, ci=ci, idx=k_, name=cfg["name"], price=price, size=size, flex=flex, legs=cur, stake=cfg.get("stake", 1.0), kind=cfg.get("kind", price)))
                for c in cur:
                    pc[c["pid"]] += 1; pca[(ak, c["pid"])] += 1; tc[c["team"]] += 1; gc[c["game"]] += 1; lc[(c["pid"], c["prop"], c["side"])] += 1; usedby[c["pid"]].add(ak)
    return out
def p_det(s): return pay(s["price"], s["size"], s["flex"], s["legs"]) - 1.0
def p_exp(s, vp):
    if "_v" in s: return s["_v"]
    n = s["size"]; tot = 0.0
    for m in itertools.product((0, 1), repeat=n):
        pr = 1.0
        for v in m: pr *= vp if v else 1 - vp
        keep = [l for l, v in zip(s["legs"], m) if not v]
        tot += pr * (pay_k(s["price"], n, s["flex"], keep) - 1.0)
    s["_v"] = tot; return tot
def p_mc(s, vp, rng):
    m = rng.random(s["size"]) < vp; keep = [l for l, v in zip(s["legs"], m) if not v]
    return pay_k(s["price"], s["size"], s["flex"], keep) - 1.0
def tert_stakes(slips, mode, score="sr"):
    """expanding tertile stake: thresholds from slips of EARLIER days only (same cfg name). mode (lo,mid,hi) stakes."""
    st = {}; hist = collections.defaultdict(list); byday = collections.defaultdict(list)
    for i, s in enumerate(slips): byday[s["d"]].append(i)
    for d in sorted(byday):
        add = []
        for i in byday[d]:
            s = slips[i]; sc = float(np.mean([l[score] for l in s["legs"]])); h = hist[s["name"]]
            if len(h) < 30: st[i] = mode[1]
            else:
                a, b = np.percentile(h, [33.3, 66.7]); st[i] = mode[0] if sc < a else (mode[2] if sc >= b else mode[1])
            add.append((s["name"], sc))
        for nm, sc in add: hist[nm].append(sc)
    return st
def agg(slips, fn, stakes=None):
    dd = collections.defaultdict(float); cn = collections.defaultdict(float); ns = collections.defaultdict(int)
    for i, s in enumerate(slips):
        k = s.get("stake", 1.0) if stakes is None else stakes[i]; dd[s["d"]] += fn(s) * k; cn[s["d"]] += k; ns[s["d"]] += 1
    return dd, cn, ns
def stats(dd, cn, ns):
    ds = sorted(dd)
    if len(ds) < 15: return None
    x = np.array([dd[d] for d in ds]); n = np.array([cn[d] for d in ds]); k = np.array([ns[d] for d in ds])
    def roi(m): return 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    m27 = np.array([d >= S2 for d in ds]); cs = np.cumsum(x); pk = np.maximum.accumulate(cs); mdd = float((pk - cs).max()); run = bst = dr = bd = 0
    for i in range(len(cs)):
        newhi = (i == 0 and cs[i] > 0) or (i > 0 and cs[i] > pk[i - 1] + 1e-9)
        dr = 0 if newhi else dr + 1; bd = max(bd, dr)
    for v in x: run = run + 1 if v < 0 else 0; bst = max(bst, run)
    return dict(days=len(ds), spd=k.mean(), nsl=int(k.sum()), roi=roi(np.ones(len(ds), bool)), r26=roi(~m27), r27=roi(m27), lose=100 * (x < 0).mean(), run=bst, dd=mdd, drought=bd,
                worst=float(x.min()), units=float(x.sum()), stk=float(n.sum()), ds=ds, x=x, n=n)

RNG = np.random.default_rng(11)
VPV = VP
def vfn(s): return p_exp(s, VPV)
STKN = {"UD": "underdog", "PP": "prizepicks"}
def mk(kind, size, ns, T, RK, qfm="all", pfm="all", wk=None, R=None, label=None, power=False, rkey="ev", stake=1.0, lts=""):
    R2 = dict(R or {}); R2.setdefault("sk", "ev")
    if power: R2["power"] = 1
    if kind == "UD":
        app = "underdog" + (":" + lts if lts else ""); pl = pool(app, rkey, T, RK, None, qfm, pfm, wk)[0]
    else: pl = pool("prizepicks", rkey, T, RK, None, "all", "all", None)[0]
    return dict(name=label or f"{kind}{size}x{ns}", pool=pl, size=size, ns=ns, price=kind, R=R2, kind=kind, stake=stake)
def worlds(scale): return [None] if scale == 0 else [(scale, s) for s in range(NW)]
def aggpack(sl):
    names = sorted({s["name"] for s in sl}); out = {"*": agg(sl, vfn)}
    for nm in names: out[nm] = agg([s for s in sl if s["name"] == nm], vfn)
    return out
def packstats(packs, name="*"):
    K = len(packs); dd = collections.defaultdict(float); cn = collections.defaultdict(float); ns = collections.defaultdict(float); rois = []
    for pk in packs:
        if name not in pk: rois.append(0.0); continue
        a, b, c = pk[name]
        for d in a: dd[d] += a[d] / K; cn[d] += b[d] / K; ns[d] += c[d] / K
        rois.append(100 * sum(a.values()) / max(sum(b.values()), 1e-9))
    st = stats(dd, cn, ns)
    if st: st["wsd"] = float(np.std(rois)) if len(rois) > 1 else 0.0; st["wmin"] = min(rois); st["wmax"] = max(rois)
    return st
def run_worlds(scale, jobs, G=None, until=None, mc=None):
    """world-major: jobs = {key: (fn(wk)->cfgs, since)}; per world build all jobs, keep only aggregated packs, then free that world's legs. returns {key: [packs]}"""
    acc = {k: [] for k in jobs}
    for wk in worlds(scale):
        for k, (fn, since) in jobs.items():
            sl = build_multi(fn(wk), G)
            if since: sl = [s for s in sl if s["d"] >= since]
            if until: sl = [s for s in sl if s["d"] <= until]
            acc[k].append(aggpack(sl))
            if mc is not None: mc(k, wk, sl)
        free_world(wk)
    return acc
def evalw(cfgfn, scale, G=None, since=None, until=None):
    out = []
    for wk in worlds(scale):
        sl = build_multi(cfgfn(wk), G)
        if since: sl = [s for s in sl if s["d"] >= since]
        if until: sl = [s for s in sl if s["d"] <= until]
        out.append(sl)
    return out
def avgstats(sls, name=None):
    K = len(sls); dd = collections.defaultdict(float); cn = collections.defaultdict(float); ns = collections.defaultdict(float); rois = []
    for sl in sls:
        sub_ = sl if name is None else [s for s in sl if s["name"] == name]
        a, b, c = agg(sub_, vfn)
        for d in a: dd[d] += a[d] / K; cn[d] += b[d] / K; ns[d] += c[d] / K
        if sub_: rois.append(100 * sum(a.values()) / max(sum(b.values()), 1e-9))
    st = stats(dd, cn, ns)
    if st: st["wsd"] = float(np.std(rois)) if len(rois) > 1 else 0.0; st["wmin"] = min(rois) if rois else float("nan"); st["wmax"] = max(rois) if rois else float("nan")
    return st
def ci_roi(st, B=1500):
    x, n = st["x"], st["n"]; kk = len(x); idx = RNG.integers(0, kk, (B, kk)); r = 100 * x[idx].sum(1) / n[idx].sum(1); return np.percentile(r, [5, 95])
def sh(tag, lab, st):
    if not st: print(f"R7|{tag}|{lab}|too few days", flush=True); return
    lo, hi = ci_roi(st)
    print(f"R7|{tag}|{lab}|days={st['days']}|spd={st['spd']:.2f}|v={st['roi']:+.1f}[{lo:+.0f},{hi:+.0f}]|H1={st['r26']:+.1f}|H2={st['r27']:+.1f}|lose={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|dr={st['drought']}|U={st['units']:+.1f}|wsd={st.get('wsd',0):.1f}[{st.get('wmin',0):+.0f},{st.get('wmax',0):+.0f}]", flush=True)
def pairavg(A, B, since=None, Bn=2000):
    al = sorted(set(A["ds"]) | set(B["ds"]))
    if since: al = [d for d in al if d >= since]
    da = dict(zip(A["ds"], A["x"])); db = dict(zip(B["ds"], B["x"])); diff = np.array([da.get(d, 0.0) - db.get(d, 0.0) for d in al])
    idx = RNG.integers(0, len(al), (Bn, len(al))); m = diff[idx].mean(1); lo, hi = np.percentile(m, [5, 95]); return diff.mean(), lo, hi
def mcruns(x, H, S=3000, B=5):
    n = len(x); nb = -(-H // B); st = RNG.integers(0, n - B + 1, (S, nb)); ix = (st[:, :, None] + np.arange(B)[None, None, :]).reshape(S, -1)[:, :H]; v = x[ix]; cs = np.cumsum(v, 1)
    dd = (np.maximum.accumulate(np.maximum(cs, 0), 1) - cs).max(1); return cs[:, -1], dd
def ALLDAYS():
    L = getlegs("underdog", "ev", "all", None)[0]
    return sorted({l["d"] for l in L if l["d"] >= D("2026-01-01") and l["team"] is not None})
def dailyx(sl, alld, stake=1.0):
    di = {d: i for i, d in enumerate(alld)}; x = np.zeros(len(alld))
    for s in sl:
        if s["d"] in di: x[di[s["d"]]] += vfn(s) * stake
    return x
CELLS = [(T, RK) for T in (.535, .54, .545, .55, .555) for RK in (3, 4, 5)]
UW = D("2026-12-16")

if MODE == "f1":
    rows = rawrows("underdog"); M = phat()
    win = [r for r in rows if r[0] >= W0]; ver = [r for r in win if r[11]]
    print(f"R7|f1|INFO|flag days={len(FLAGDAYS)} {FLAGDAYS[0]}..{FLAGDAYS[-1]}|UD legs on flag days n={len(win)}|verified (key in ud_line_flags) n={len(ver)} ({100*len(ver)/len(win):.1f}%)|flagged={sum(1 for r in ver if r[12])} ({100*sum(1 for r in ver if r[12])/len(ver):.1f}%)|hidden={sum(1 for r in ver if r[13])} ({100*sum(1 for r in ver if r[13])/len(ver):.1f}%)", flush=True)
    def grp(keyf, rr, nm):
        c = collections.defaultdict(lambda: [0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0])
        for r in rr:
            a = c[keyf(r)]; a[0] += 1; a[1] += r[12]; a[2] += r[13]; a[3] += r[4]; a[4] += r[6]; a[5] += r[5]; a[6] += r[4] * r[5]; a[7] += r[6] * r[5]
        for k in sorted(c, key=lambda k: -c[k][0]):
            a = c[k]; print(f"R7|f1|{nm}|{k}|n={a[0]}|flagged={100*a[1]/a[0]:.0f}%|hidden={100*a[2]/a[0]:.0f}%|win={a[3]/a[0]:.3f}|hre={a[4]/a[0]:.3f}|mm={a[5]/a[0]:.3f}|realised value/leg={a[6]/a[0]:.3f}|model value/leg={a[7]/a[0]:.3f}", flush=True)
    grp(lambda r: r[2], ver, "by prop"); grp(lambda r: r[3], ver, "by line_type"); grp(lambda r: HB and hband(r[6]), ver, "by hre band"); grp(lambda r: r[1], ver, "by side")
    # outcome by class, all verified legs and by strata
    def cls(r): return "hidden" if r[13] else ("prediction" if r[12] else "clean")
    grp(cls, ver, "by class (all verified legs)")
    # stratified excess: (won - hre) flagged minus clean within (prop, lt, hband)
    st = collections.defaultdict(lambda: {"c": [0, 0.0, 0.0], "f": [0, 0.0, 0.0], "h": [0, 0.0, 0.0]})
    for r in ver:
        k = (r[2], r[3], hband(r[6])); t = "h" if r[13] else ("f" if r[12] else "c"); a = st[k][t]; a[0] += 1; a[1] += r[4] - r[6]; a[2] += r[4] * r[5] - r[6] * r[5]
    for cl, nm in (("f", "prediction(not hidden)"), ("h", "hidden")):
        num = den = num2 = 0.0
        for k, v in st.items():
            c = v["c"]; f = v[cl]
            if c[0] >= 20 and f[0] >= 20:
                p = 0.25; var = p / c[0] + p / f[0]; w = 1 / var; d = f[1] / f[0] - c[1] / c[0]; num += w * d; den += w
                d2 = f[2] / f[0] - c[2] / c[0]; num2 += w * d2
        print(f"R7|f1|STRATIFIED excess (won-hre) {nm} minus clean within prop x lt x hre band|{100*num/den:+.2f} pts +- {100/np.sqrt(den):.2f} (SE)|value excess (won-hre)*mm {num2/den:+.4f}/leg|strata used={sum(1 for v in st.values() if v['c'][0]>=20 and v[cl][0]>=20)}", flush=True)
    # rank-in-bucket (all-universe) flagged share + displacement
    La = getlegs("underdog", "ev", "all", None)[0]; Lp = getlegs("underdog", "ev", "pl", None)[0]
    cnt = collections.defaultdict(lambda: [0, 0, 0]); 
    for l in La:
        if l["d"] >= W0: a = cnt[l["rk"]]; a[0] += 1; a[1] += 1 if l["fl"] else 0
    print("R7|f1|flagged share by rank in bucket (all legs, window)|" + "|".join(f"rk{k}: {100*v[1]/v[0]:.0f}% (n={v[0]})" for k, v in sorted(cnt.items())), flush=True)
    keyp = lambda l: (l["d"], l["pid"], l["prop"], l["side"], l["b"][2], l["line"])
    rka = {keyp(l): l["rk"] for l in La if l["d"] >= W0}
    for RKc in (3, 4, 5):
        n = moved = 0
        for l in Lp:
            if l["d"] >= W0 and l["rk"] <= RKc: n += 1; moved += (rka.get(keyp(l), 99) > RKc)
        print(f"R7|f1|rank displacement|placeable rank<={RKc} legs on window={n}|of which rank>{RKc} (or absent) in the all-legs ranking={moved} ({100*moved/n:.0f}%)", flush=True)
    # outcome of the replacement legs vs the all-universe top legs
    for RKc in (3, 4, 5):
        A = [l for l in La if l["d"] >= W0 and l["rk"] <= RKc]; P = [l for l in Lp if l["d"] >= W0 and l["rk"] <= RKc]
        f = lambda X: (len(X), np.mean([l["won"] for l in X]), np.mean([l["hre"] for l in X]), np.mean([l["won"] * l["mm"] for l in X]), np.mean([l["ev"] for l in X]))
        a = f(A); p = f(P); ac = f([l for l in A if not l["fl"]])
        print(f"R7|f1|top-{RKc} per bucket on window|ALL legs n={a[0]} win={a[1]:.3f} hre={a[2]:.3f} value/leg={a[3]:.3f} model ev={a[4]:.3f}|of which clean n={ac[0]} win={ac[1]:.3f} value/leg={ac[3]:.3f}|PLACEABLE-ranked n={p[0]} win={p[1]:.3f} hre={p[2]:.3f} value/leg={p[3]:.3f} model ev={p[4]:.3f}", flush=True)
    # flag-rate model summary
    print("R7|f1|p_hat by prop (flag window, smoothed)|" + "|".join(f"{p}: {100*v:.0f}%" for p, v in sorted(M["p1"].items(), key=lambda kv: -kv[1])), flush=True)
    print(f"R7|f1|p_hat global={100*M['g']:.1f}%|hidden|flagged by prop " + "|".join(f"{p}: {100*v:.0f}%" for p, v in sorted(M['ph'].items())), flush=True)
    pa, ph_ = preds(); pre = [i for i, r in enumerate(rows) if r[0] < W0]
    print(f"R7|f1|simulated pre-window flag rate (mean p_hat over {len(pre)} legs)={100*np.mean(pa[pre]):.1f}% (window actual {100*sum(1 for r in ver if r[12])/len(ver):.1f}%)", flush=True)
    # time trend of flag share by week in window (UD legs rank<=4 all-universe)
    wk = collections.defaultdict(lambda: [0, 0])
    for l in La:
        if l["d"] >= W0 and l["rk"] <= 4: k = l["d"].isocalendar()[:2]; wk[k][0] += 1; wk[k][1] += 1 if l["fl"] else 0
    print("R7|f1|flagged share of rank<=4 by ISO week|" + "|".join(f"{k[1]}: {100*v[1]/v[0]:.0f}%" for k, v in sorted(wk.items())), flush=True)

elif MODE == "u1":
    KEY = [(.545, 3), (.545, 4), (.545, 5), (.55, 3), (.55, 4)]
    COMBOS = [("all", "all", "A r5-style all legs (contaminated)"), ("all", "allx", "B r6 exclude after rank slicing"), ("all", "pl", "C v3.6 builder (qualify all, rank placeable)"), ("pl", "pl", "D v3.7 (qualify + rank placeable)"), ("pl", "ph", "E D but only hidden removed (Prediction legal in Flex)")]
    for scale in (0, 1.0, 0.5):
        jobs = {}
        for qfm, pfm, nm in COMBOS:
            for (T, RK) in CELLS:
                for win, since in (("full", None), ("win", W0)):
                    jobs[(nm, T, RK, win)] = ((lambda wk, T=T, RK=RK, q=qfm, p=pfm: [mk("UD", 4, 3, T, RK, q, p, wk)]), since)
        acc = run_worlds(scale, jobs, until=UW)
        R = {k: packstats(v) for k, v in acc.items()}
        for qfm, pfm, nm in COMBOS:
            for (T, RK) in KEY:
                for win in ("full", "win"): sh(f"u1|UD4x3|scale{scale}|{nm}|T{T}RK{RK}", win, R[(nm, T, RK, win)])
            for win in ("full", "win"):
                L = [R[(nm, T, RK, win)] for (T, RK) in CELLS if R[(nm, T, RK, win)]]
                print(f"R7|u1|GRIDMEAN|UD4x3|scale{scale}|{nm}|{win}|{len(L)} cells|mean v={np.mean([s['roi'] for s in L]):+.1f}|H1={np.mean([s['r26'] for s in L]):+.1f}|H2={np.mean([s['r27'] for s in L]):+.1f}|spd={np.mean([s['spd'] for s in L]):.2f}|units={np.mean([s['units'] for s in L]):+.1f}|DD={np.mean([s['dd'] for s in L]):.0f}|lose={np.mean([s['lose'] for s in L]):.0f}|cells>0={sum(1 for s in L if s['roi']>0)}/{len(L)}|min={min(s['roi'] for s in L):+.1f}|max={max(s['roi'] for s in L):+.1f}", flush=True)
            for RKc in (3, 4, 5):
                for win in ("full", "win"):
                    L = [R[(nm, T, RKc, win)] for T in (.535, .54, .545, .55, .555) if R[(nm, T, RKc, win)]]
                    print(f"R7|u1|RKMEAN|UD4x3|scale{scale}|{nm}|{win}|RK{RKc}|5T mean v={np.mean([s['roi'] for s in L]):+.1f}|spd={np.mean([s['spd'] for s in L]):.2f}|units={np.mean([s['units'] for s in L]):+.1f}", flush=True)
        for a, b in ((3, 2), (2, 1), (2, 0), (3, 4)):
            na, nb = COMBOS[a][2], COMBOS[b][2]
            for win in ("full", "win"):
                diffs = [(T, RK, pairavg(R[(na, T, RK, win)], R[(nb, T, RK, win)])) for (T, RK) in CELLS if R[(na, T, RK, win)] and R[(nb, T, RK, win)]]
                f_ = lambda T_, R_: [f"{d[2][0]:+.3f}[{d[2][1]:+.2f},{d[2][2]:+.2f}]" for d in diffs if (d[0], d[1]) == (T_, R_)]
                print(f"R7|u1|PAIRED|scale{scale}|{win}|{na[:1]} minus {nb[:1]}|mean dU/day over {len(diffs)} cells={np.mean([d[2][0] for d in diffs]):+.3f}|cells>0={sum(1 for d in diffs if d[2][0]>0)}/{len(diffs)}|T.545RK3 {f_(.545,3)}|T.545RK4 {f_(.545,4)}|T.545RK5 {f_(.545,5)}", flush=True)
    # slips per calendar betting day on the flag window (live flags) for builder C and proposal D
    wk = (1.0, 0); ndays = len({l["d"] for l in getlegs("underdog", "ev", "all", None)[0] if W0 <= l["d"] <= UW and l["team"] is not None})
    for (T, RK) in ((.545, 4), (.545, 3), (.55, 4)):
        for qfm, pfm, nm in (COMBOS[0], COMBOS[2], COMBOS[3]):
            sl = [s for s in build_multi([mk("UD", 4, 3, T, RK, qfm, pfm, wk)]) if W0 <= s["d"] <= UW]; dc = collections.Counter(s["d"] for s in sl); hist = collections.Counter(dc.values())
            print(f"R7|u1|SLIPS/DAY|T{T}RK{RK}|{nm}|window betting days={ndays}|slips={len(sl)}|per calendar day={len(sl)/ndays:.2f}|days with 0/1/2/3 slips: {ndays-len(dc)}/{hist.get(1,0)}/{hist.get(2,0)}/{hist.get(3,0)}", flush=True)

elif MODE == "u2":
    STRUCT = [("UD3x3 Flex", 3, 3, False, ""), ("UD4x3 Flex", 4, 3, False, ""), ("UD4x4 Flex", 4, 4, False, ""), ("UD4x6 Flex", 4, 6, False, ""), ("UD5x2 Flex", 5, 2, False, ""), ("UD6x2 Flex", 6, 2, False, ""),
              ("UD2x3 Std(Power)", 2, 3, True, ""), ("UD2x3 Std(Power) share0", 2, 3, True, "d"), ("UD2x6 Std(Power)", 2, 6, True, "")]
    TG = (.535, .545, .555); RG = (3, 4, 5, 7); VAR = (("all", "pl", "C builder v3.6"), ("pl", "pl", "D v3.7"), ("all", "all", "A all-legs (contaminated)"))
    for scale in (0, 1.0):
        jobs = {}
        for nm, size, ns, pw, fl in STRUCT:
            R_ = {"share": 0} if fl == "d" else {}
            for qfm, pfm, cn in VAR:
                if scale == 0 and cn.startswith("A"): continue
                for T in TG:
                    for RK in RG:
                        for win, since in (("full", None), ("win", W0)):
                            jobs[(nm, cn, T, RK, win)] = ((lambda wk, size=size, ns=ns, T=T, RK=RK, q=qfm, p=pfm, R_=R_, pw=pw: [mk("UD", size, ns, T, RK, q, p, wk, R=R_, power=pw)]), since)
        acc = run_worlds(scale, jobs, until=UW); R = {k: packstats(v) for k, v in acc.items()}
        for nm, size, ns, pw, fl in STRUCT:
            for qfm, pfm, cn in VAR:
                if scale == 0 and cn.startswith("A"): continue
                for win in ("full", "win"):
                    L = [R[(nm, cn, T, RK, win)] for T in TG for RK in RG if R[(nm, cn, T, RK, win)]]
                    if not L: continue
                    print(f"R7|u2|GRIDMEAN|{nm}|scale{scale}|{cn}|{win}|{len(L)} cells (T .535/.545/.555 x RK 3/4/5/7)|mean v={np.mean([s['roi'] for s in L]):+.1f}|H1={np.mean([s['r26'] for s in L]):+.1f}|H2={np.mean([s['r27'] for s in L]):+.1f}|spd={np.mean([s['spd'] for s in L]):.2f}|units={np.mean([s['units'] for s in L]):+.1f}|DD={np.mean([s['dd'] for s in L]):.0f}|lose={np.mean([s['lose'] for s in L]):.0f}|cells>0={sum(1 for s in L if s['roi']>0)}/{len(L)}|best={max(s['roi'] for s in L):+.1f}|worst={min(s['roi'] for s in L):+.1f}", flush=True)
                if scale == 1.0 and cn.startswith("D"):
                    for (T, RK) in ((.545, 3), (.545, 4), (.545, 5), (.535, 5), (.555, 3), (.545, 7)):
                        for win in ("full", "win"):
                            if R.get((nm, cn, T, RK, win)): sh(f"u2|{nm}|scale1|D|T{T}RK{RK}", win, R[(nm, cn, T, RK, win)])
    # line-type subsets, v3.7 universe, scale 1
    jobs = {}
    for nm, size, ns, pw in (("UD4x3", 4, 3, False), ("UD2x3 Std", 2, 3, True), ("UD3x3", 3, 3, False)):
        for lts in ("", "RL", "R", "L", "H", "RH", "LH"):
            for T in (.535, .545, .555):
                for RK in (3, 4, 5):
                    for win, since in (("full", None), ("win", W0)):
                        jobs[(nm, lts, T, RK, win)] = ((lambda wk, size=size, ns=ns, T=T, RK=RK, pw=pw, lts=lts: [mk("UD", size, ns, T, RK, "pl", "pl", wk, power=pw, lts=lts)]), since)
    acc = run_worlds(1.0, jobs, until=UW); R = {k: packstats(v) for k, v in acc.items()}
    for nm, size, ns, pw in (("UD4x3", 4, 3, False), ("UD2x3 Std", 2, 3, True), ("UD3x3", 3, 3, False)):
        for lts in ("", "RL", "R", "L", "H", "RH", "LH"):
            L = [R[(nm, lts, T, RK, "full")] for T in (.535, .545, .555) for RK in (3, 4, 5) if R[(nm, lts, T, RK, "full")]]
            Lw = [R[(nm, lts, T, RK, "win")] for T in (.535, .545, .555) for RK in (3, 4, 5) if R[(nm, lts, T, RK, "win")]]
            if L: print(f"R7|u2|LINETYPE|{nm}|lts={lts or 'ALL'}|D v3.7 scale1|full {len(L)} cells mean v={np.mean([s['roi'] for s in L]):+.1f}|H1={np.mean([s['r26'] for s in L]):+.1f}|H2={np.mean([s['r27'] for s in L]):+.1f}|spd={np.mean([s['spd'] for s in L]):.2f}|units={np.mean([s['units'] for s in L]):+.1f}|cells>0={sum(1 for s in L if s['roi']>0)}/{len(L)}|window mean v={np.mean([s['roi'] for s in Lw]) if Lw else float('nan'):+.1f} spd={np.mean([s['spd'] for s in Lw]) if Lw else float('nan'):.2f}", flush=True)

elif MODE == "p1":
    def parse(tok, wk, qfm, pfm):
        m = re.match(r"(UD|PP)(\d)x(\d+)-([.\d]+)-(\d)([a-z]*)$", tok); kind, size, ns, T, RK, fl = m.groups()
        return mk(kind, int(size), int(ns), float(T), int(RK), qfm, pfm, wk, R=({"share": 0} if "d" in fl else {}), label=tok, power=("p" in fl), lts=("RL" if "r" in fl else ""))
    SPEC = os.environ.get("SETS", "A:UD4x3-.545-3+PP5x3-.54-4,B:UD4x3-.545-3+PP5x4-.54-4+UD2x3-.54-5p")
    SETS = [(x.split(":")[0], x.split(":", 1)[1].split("+")) for x in SPEC.split(",")]
    REG = [("live indep", {"indep": True}), ("caps player3+game8", {"indep": True, "gcap": 3, "ggame": 8})]
    ALLD = [d for d in ALLDAYS() if d <= UW]
    SC = [float(x) for x in os.environ.get("SCALES", "0,1.0").split(",")]
    for scale in SC:
        for qfm, pfm, uq in (("pl", "pl", "v3.7 placeable"), ("all", "pl", "v3.6 builder")):
            P = collections.defaultdict(list); XS = collections.defaultdict(list)
            for wk in worlds(scale):
                for sn, toks in SETS:
                    for rl, G in REG:
                        sl = build_multi([parse(t, wk, qfm, pfm) for t in toks], G); sl = [s for s in sl if s["d"] <= UW]
                        P[(sn, rl)].append(aggpack(sl)); P[(sn, rl, "win")].append(aggpack([s for s in sl if s["d"] >= W0])); XS[(sn, rl)].append(dailyx(sl, ALLD))
                free_world(wk)
            for sn, toks in SETS:
                base = None
                for rl, G in REG:
                    st = packstats(P[(sn, rl)]); sh(f"p1|{sn}|{uq}|scale{scale}|{rl}", "full", st); sh(f"p1|{sn}|{uq}|scale{scale}|{rl}", "window", packstats(P[(sn, rl, "win")]))
                    for t in toks:
                        so = packstats(P[(sn, rl)], t)
                        if so: print(f"R7|p1|{sn}|{uq}|scale{scale}|{rl}|component {t}|spd={so['spd']:.2f}|v={so['roi']:+.1f}|H1={so['r26']:+.1f}|H2={so['r27']:+.1f}|U={so['units']:+.1f}|DD={so['dd']:.0f}", flush=True)
                    if base is None and st: base = st
                    elif st and base: m_, lo, hi = pairavg(st, base); print(f"R7|p1|{sn}|{uq}|scale{scale}|{rl} minus live indep|dU/day={m_:+.3f}[{lo:+.3f},{hi:+.3f}]", flush=True)
                    if uq.startswith("v3.7"):
                        for H in (90, 180):
                            fin = []; ddv = []
                            for x in XS[(sn, rl)]: f_, d_ = mcruns(x, H); fin.append(f_); ddv.append(d_)
                            fin = np.concatenate(fin); ddv = np.concatenate(ddv)
                            for stk in (0.2, 0.3, 0.5):
                                print(f"R7|p1|MC|{sn}|{uq}|scale{scale}|{rl}|H{H}|stake {stk}u/slip|P(profit)={100*(fin>0).mean():.0f}%|median={stk*np.median(fin):+.1f}u|p5={stk*np.percentile(fin,5):+.1f}u|DD p50/p90={stk*np.median(ddv):.1f}/{stk*np.percentile(ddv,90):.1f}u|P(DD>=5u)={100*(stk*ddv>=5).mean():.0f}%|P(DD>=10u)={100*(stk*ddv>=10).mean():.0f}%", flush=True)
