#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) composition round 8 (engine = r7 infrastructure + R8 modes pp1 pp2 pp3 pr2 sl3 pf4; prints R8| lines): the Prediction-leg problem (placeable-only UD evidence). Prints only (R7| lines).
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
VP = float(os.environ.get("VP", "0.035")); FLAT = os.environ.get("FLAT", "0") == "1"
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
def paysm(n, flex, legs):
    """Sleeper/Fliff derived payout (UNCONFIRMED): PP table x leg multipliers, UD-style (all-hit: x prod mm of all legs; partial: x prod mm of winners)."""
    h = int(sum(l["won"] for l in legs)); mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return PPP[n] * mmall if h == n else 0.0
    return PPF[n].get(h, 0.0) * (mmall if h == n else mmw)
def pay(price, n, flex, legs):
    h = sum(l["won"] for l in legs)
    if price == "SM": return paysm(n, flex, legs)
    if price == "PP": return PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0)
    return payud(n, flex, legs)
def pay_k(price, size, flex, keep):  # void downgrade: remaining legs re-priced as a smaller slip; <=1 leg -> refund
    k = len(keep)
    if k == size: return pay(price, size, flex, keep)
    if k <= 1: return 1.0
    if price == "SM": return paysm(k, flex and k >= 3, keep)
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
        if FLAT and base in ("sleeper", "fliff") and not (0.93 <= float(mm) <= 1.07): continue
        known = False; fg = False; hd = False
        if base == "underdog" and d >= W0:
            bm = PROP2MKT.get(p)
            if bm is not None and ln is not None:
                f = FLG.get((d, norm(NAMES.get(pid)), bm, round(float(ln), 2)))
                if f is not None: known = True; fg = f[0] or f[1]; hd = f[1]
        out.append((d, s.lower(), p, lt, float(w), float(mm) if base in ("underdog", "sleeper", "fliff") else 1.0, float(h), pid, float(sr), float(rf), float(ln) if ln is not None else None, known, fg, hd))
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

# ================= ROUND 8 (composition researcher) =================
# MODE pp1 (PP grid), pp2 (PP5 robustness diagnostics), pr2 (pair composition), sl3 (Sleeper/Fliff derived x payout scale), pf4 (portfolio frontier)
import math
UW = D("2026-12-16"); PLAYOFF_LO = D("2026-04-13"); PLAYOFF_HI = D("2026-09-30")
QUICK = os.environ.get("QUICK", "0") == "1"
def fam(p):
    if p in ("points", "points_q1", "points_h1", "pts_reb", "pts_ast", "pra", "pra_h1", "fantasy_score"): return "pts"
    if p in ("rebounds", "rebounds_q1"): return "reb"
    if p in ("assists", "assists_q1", "reb_ast"): return "ast"
    if p == "threes_made": return "three"
    if p in ("steals", "blocks", "stocks"): return "def"
    return "oth"
def st_of(sl, until=UW):
    sl = [s for s in sl if s["d"] <= until and not (PLAYOFF_LO <= s["d"] <= PLAYOFF_HI)]
    if not sl: return None
    a, b, c = agg(sl, vfn); return stats(a, b, c)
def L8(tag, lab, st, ci=False):
    if not st: print(f"R8|{tag}|{lab}|too few days", flush=True); return
    s = f"R8|{tag}|{lab}|days={st['days']}|spd={st['spd']:.2f}|roi={st['roi']:+.1f}"
    if ci: lo, hi = ci_roi(st); s += f"[{lo:+.0f},{hi:+.0f}]"
    s += f"|H1={st['r26']:+.1f}|H2={st['r27']:+.1f}|lose={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|dr={st['drought']}|U={st['units']:+.1f}"
    print(s, flush=True)
def build_multi2(cfgs, G=None):
    """build_multi + R['sgame'] (hard cap legs per game inside a slip) + R['pref'] (soft preference: strict pass then relaxed fill)."""
    G = G or {}; gcap = G.get("gcap", 99); ggame = G.get("ggame", 99); out = []
    days = set()
    for c in cfgs: days |= set(c["pool"])
    for d in sorted(days):
        pc = collections.Counter(); pca = collections.Counter(); slips = []; tc = collections.Counter(); gc = collections.Counter()
        for ci, cfg in enumerate(cfgs):
            C0 = cfg["pool"].get(d)
            if not C0: continue
            size, ns, price, R = cfg["size"], cfg["ns"], cfg["price"], cfg["R"]; ak = ci if G.get("indep") else cfg.get("kind", price)
            C0 = [c for c in C0 if R.get("rmin", 1) <= c["rk"] <= R.get("rmax", 99)]
            if not C0: continue
            flex = size >= 3 and not R.get("power"); teamcap = R.get("teamcap", 1); capp = R.get("cap", 2); share = R.get("share", 1); sk = R.get("sk", "ev")
            sg = R.get("sgame", 99); pref = R.get("pref")
            static = sorted(C0, key=lambda x: (-x[sk], -x["hre"], x["pid"]))
            for k_ in range(ns):
                cur = []; ps = set(); tcs = collections.Counter(); gcs = collections.Counter()
                for strict in ((True, False) if pref else (False,)):
                    for c in static:
                        if len(cur) == size: break
                        pid = c["pid"]
                        if pid in ps or pca[(ak, pid)] >= capp or pc[pid] >= gcap: continue
                        if tcs[c["team"]] >= teamcap or gcs[c["game"]] >= sg: continue
                        if gc[c["game"]] >= ggame: continue
                        if any(len((ps | {pid}) & u) > share for a_, u in slips if a_ == ak): continue
                        if strict and not PREF(pref, cur, c, size): continue
                        cur.append(c); ps.add(pid); tcs[c["team"]] += 1; gcs[c["game"]] += 1
                if len(cur) < size: break
                slips.append((ak, ps)); out.append(dict(d=d, ci=ci, idx=k_, name=cfg["name"], price=price, size=size, flex=flex, legs=cur, stake=cfg.get("stake", 1.0), kind=cfg.get("kind", price)))
                for c in cur: pc[c["pid"]] += 1; pca[(ak, c["pid"])] += 1; tc[c["team"]] += 1; gc[c["game"]] += 1
    return out
def PREF(name, cur, c, size):
    if name is None or not cur: return True
    if name == "sg": return any(x["game"] == c["game"] for x in cur)
    if name == "xg": return all(x["game"] != c["game"] for x in cur)
    if name == "sidesame": return c["side"] == cur[0]["side"]
    if name == "sidebal": return sum(1 for x in cur if x["side"] == c["side"]) < (size + 1) // 2
    if name == "famdiv": return all(fam(x["prop"]) != fam(c["prop"]) for x in cur)
    if name == "famsame": return fam(cur[0]["prop"]) == fam(c["prop"])
    if name == "propdiv": return all(x["prop"] != c["prop"] for x in cur)
    return True
def ppcfg(size, power, T, RK, ns, R=None, label=None):
    return mk("PP", size, ns, T, RK, R=R, power=bool(power), label=label or f"PP{size}{'P' if power else 'F'}x{ns}-{T}-{RK}")
def udcfg(tok, wk, qfm="all", pfm="pl", R=None):
    m = re.match(r"UD(\d)x(\d+)-([.\d]+)-(\d)([a-z]*)$", tok); size, ns, T, RK, fl = m.groups(); RR = dict(R or {})
    if "d" in fl: RR["share"] = 0
    return mk("UD", int(size), int(ns), float(T), int(RK), qfm, pfm, wk, R=RR, label=tok, power=("p" in fl), lts=("RL" if "r" in fl else ""))
def ALLD8():
    ds = set()
    for a in ("prizepicks", "underdog"):
        for l in getlegs(a, "ev", "all", None)[0]:
            if l["d"] >= D("2026-01-01") and l["d"] <= UW and l["team"] is not None and not (PLAYOFF_LO <= l["d"] <= PLAYOFF_HI): ds.add(l["d"])
    return sorted(ds)
def xn(sl, alld, nsmax=None):
    di = {d: i for i, d in enumerate(alld)}; x = np.zeros(len(alld)); n = np.zeros(len(alld))
    for s in sl:
        if nsmax is not None and s["idx"] >= nsmax: continue
        if s["d"] in di: x[di[s["d"]]] += vfn(s); n[di[s["d"]]] += 1
    return x, n
def fst(x, n, alld, B=0):
    m = n > 0
    if m.sum() < 12: return None
    xs = x[m]; ns_ = n[m]; ds = [d for d, k in zip(alld, m) if k]; h2 = np.array([d >= S2 for d in ds])
    cs = np.cumsum(xs); pk = np.maximum.accumulate(cs); dd = float((pk - cs).max()); run = bst = dr = bd = 0
    for i in range(len(cs)):
        newhi = (i == 0 and cs[i] > 0) or (i > 0 and cs[i] > pk[i - 1] + 1e-9); dr = 0 if newhi else dr + 1; bd = max(bd, dr)
    for v in xs: run = run + 1 if v < 0 else 0; bst = max(bst, run)
    def r(mm): return 100 * xs[mm].sum() / ns_[mm].sum() if ns_[mm].sum() > 0 else float("nan")
    o = dict(days=len(xs), spd=float(ns_.mean()), roi=r(np.ones(len(xs), bool)), r1=r(~h2), r2=r(h2), lose=100 * float((xs < 0).mean()), run=bst, dd=dd, dr=bd, U=float(xs.sum()), xs=xs, ns=ns_, h2=h2)
    return o
def bci(o, B=1500):
    xs, ns_ = o["xs"], o["ns"]; k = len(xs); idx = RNG.integers(0, k, (B, k)); r = 100 * xs[idx].sum(1) / ns_[idx].sum(1); return np.percentile(r, [5, 95])
def P8(tag, lab, o, ci=True, stakes=(0.2, 0.3, 0.5)):
    if not o: print(f"R8|{tag}|{lab}|too few days", flush=True); return
    s = f"R8|{tag}|{lab}|days={o['days']}|spd={o['spd']:.2f}|roi={o['roi']:+.1f}"
    if ci: lo, hi = bci(o); s += f"[{lo:+.0f},{hi:+.0f}]"
    s += f"|H1={o['r1']:+.1f}|H2={o['r2']:+.1f}|lose={o['lose']:.0f}|run={o['run']}|DD1u={o['dd']:.1f}|DDu@{'/'.join(str(x) for x in stakes)}={'/'.join('%.1f'%(o['dd']*x) for x in stakes)}|dr={o['dr']}|U1={o['U']:+.1f}"
    print(s, flush=True)
def paired(xa, xb, B=2000):
    diff = xa - xb; idx = RNG.integers(0, len(diff), (B, len(diff))); m = diff[idx].mean(1); lo, hi = np.percentile(m, [5, 95]); return diff.mean(), lo, hi
PPTAB = lambda size, power: (PPP if power else PPF[size])
def pb(hs):
    dist = [1.0]
    for h in hs:
        new = [0.0] * (len(dist) + 1)
        for i, p in enumerate(dist): new[i] += p * (1 - h); new[i + 1] += p * h
        dist = new
    return dist
def grossk(size, power, h):
    return (PPP[size] if h == size else 0.0) if power else PPF[size].get(int(h), 0.0)
if MODE == "pp1":
    TS = [.52, .53, .54, .55, .56, .57, .58]; RKS = [3, 4, 5, 6]
    if QUICK: TS = [.54, .55]; RKS = [4, 5]
    R1 = {}
    for size in (3, 4, 5, 6):
        for power in (0, 1):
            for T in TS:
                for RK in RKS:
                    sl = [s for s in build_multi([ppcfg(size, power, T, RK, 6)], {"indep": True}) if s["d"] <= UW]
                    for ns in range(2, 7):
                        st = st_of([s for s in sl if s["idx"] < ns])
                        if st:
                            R1[(size, power, T, RK, ns)] = st
                            print(f"R8|pp1|PP{size}{'P' if power else 'F'} T{T} RK{RK} x{ns}|spd={st['spd']:.2f}|roi={st['roi']:+.1f}|H1={st['r26']:+.1f}|H2={st['r27']:+.1f}|lose={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|U={st['units']:+.1f}", flush=True)
    print("R8|pp1|=== SUMMARY by structure (cells T x RK x ns) ===", flush=True)
    for size in (3, 4, 5, 6):
        for power in (0, 1):
            C = [v for k, v in R1.items() if k[0] == size and k[1] == power]
            if not C: continue
            npos = sum(1 for v in C if v["r26"] > 0 and v["r27"] > 0); n1 = sum(1 for v in C if v["r26"] > 0); n2 = sum(1 for v in C if v["r27"] > 0)
            print(f"R8|pp1sum|PP{size}{'P' if power else 'F'}|cells={len(C)}|H1>0={n1}|H2>0={n2}|both>0={npos}|mean roi={np.mean([v['roi'] for v in C]):+.1f}|mean H1={np.nanmean([v['r26'] for v in C]):+.1f}|mean H2={np.nanmean([v['r27'] for v in C]):+.1f}", flush=True)
    both = sorted([(min(v["r26"], v["r27"]), k, v) for k, v in R1.items() if v["r26"] > 0 and v["r27"] > 0], key=lambda z: -z[0])
    print(f"R8|pp1|=== both-seasons-positive cells: {len(both)} of {len(R1)}; top 40 by min(H1,H2) with CI ===", flush=True)
    for mn, k, v in both[:40]: L8("pp1top", f"PP{k[0]}{'P' if k[1] else 'F'} T{k[2]} RK{k[3]} x{k[4]}", v, ci=True)
    for size in (3, 4, 5, 6):
        for ns in (2, 3, 4, 5, 6):
            print(f"R8|pp1mat|PP{size}F x{ns} matrix roi(H1/H2) rows T, cols RK {RKS}", flush=True)
            for T in TS:
                cells = []
                for RK in RKS:
                    v = R1.get((size, 0, T, RK, ns)); cells.append("na" if not v else f"{v['roi']:+.0f}({v['r26']:+.0f}/{v['r27']:+.0f})")
                print(f"R8|pp1mat|{T}|" + " ".join(cells), flush=True)
elif MODE == "pp2":
    CELLS8 = [(5, 0, .54, 4, 3), (5, 0, .55, 5, 3), (5, 0, .54, 5, 3), (5, 0, .54, 4, 2), (5, 0, .54, 4, 4), (5, 0, .54, 3, 3), (5, 0, .54, 6, 3)]
    # ---- raw board composition (PP regular+standard only)
    rows = rawrows("prizepicks")
    def seas(d): return "A.Oct-Dec25" if d < D("2026-01-01") else ("B.H1 Jan-Jun26" if d < S2 else "C.H2 26/27")
    for sn in ("A.Oct-Dec25", "B.H1 Jan-Jun26", "C.H2 26/27"):
        R_ = [r for r in rows if seas(r[0]) == sn and not (PLAYOFF_LO <= r[0] <= PLAYOFF_HI)]
        if not R_: continue
        days = len({r[0] for r in R_}); n = len(R_); pc = collections.Counter(r[2] for r in R_); ov = np.mean([r[1] == "over" for r in R_])
        hr = np.array([r[6] for r in R_]); wn = np.array([r[4] for r in R_])
        gmap = collections.defaultdict(set)
        for r in R_:
            t = tmm.get((r[7], r[0]))
            if t: gmap[r[0]].add(t[1])
        hi = hr >= .55
        print(f"R8|pp2board|{sn}|days={days}|legs/day={n/days:.0f}|over share={100*ov:.0f}%|mean hre={hr.mean():.3f}|win={wn.mean():.3f}|hre>=.55 share={100*hi.mean():.1f}% win there={wn[hi].mean() if hi.any() else float('nan'):.3f}|games/day={np.mean([len(v) for v in gmap.values()]):.1f}|top props={', '.join('%s %.0f%%'%(p,100*c/n) for p,c in pc.most_common(8))}", flush=True)
    # ---- per cell diagnostics
    for (size, power, T, RK, ns) in CELLS8:
        lab = f"PP{size}F T{T} RK{RK} x{ns}"; pl, nq = pool("prizepicks", "ev", T, RK)
        sl = [s for s in build_multi([ppcfg(size, power, T, RK, ns)], {"indep": True}) if s["d"] <= UW and not (PLAYOFF_LO <= s["d"] <= PLAYOFF_HI)]
        L8("pp2cell", lab, st_of(sl), ci=True)
        for sn, f in (("H1", lambda d: d < S2), ("H2", lambda d: d >= S2)):
            ss = [s for s in sl if f(s["d"])]
            pd_ = [d for d in pl if f(d) and not (PLAYOFF_LO <= d <= PLAYOFF_HI)]
            if not ss: continue
            legs = [l for s in ss for l in s["legs"]]; days = len({s["d"] for s in ss}); nsl = len(ss)
            hh = np.array([l["hre"] for l in legs]); ww = np.array([l["won"] for l in legs]); pcn = collections.Counter(l["prop"] for l in legs); ov = np.mean([l["side"] == "over" for l in legs])
            rk = collections.Counter(l["rk"] for l in legs); fm_ = collections.Counter(fam(l["prop"]) for l in legs); pl_cnt = collections.Counter(l["pid"] for l in legs)
            sgp = 0; dg = []
            for s in ss:
                gm = collections.Counter(l["game"] for l in s["legs"]); sgp += sum(c * (c - 1) // 2 for c in gm.values()); dg.append(len(gm))
            poolsz = np.mean([len(pl[d]) for d in pd_]) if pd_ else 0
            print(f"R8|pp2diag|{lab}|{sn}|days w slips={days}/{len(pd_)} pool days|pool legs/day={poolsz:.1f}|slips={nsl} spd={nsl/days:.2f}|legs={len(legs)}|mean hre={hh.mean():.3f}|win={ww.mean():.3f}|gap={100*(ww.mean()-hh.mean()):+.1f}pt (SE {100*math.sqrt(hh.mean()*(1-hh.mean())/len(legs)):.1f})|over={100*ov:.0f}%|rank mix={dict(sorted(rk.items()))}|fam mix={ {k: round(100*v/len(legs)) for k,v in fm_.items()} }|props={', '.join('%s %.0f%%'%(p,100*c/len(legs)) for p,c in pcn.most_common(6))}|distinct players={len(pl_cnt)}, top3 player legs share={100*sum(c for _, c in pl_cnt.most_common(3))/len(legs):.0f}%|same-game pairs/slip={sgp/nsl:.2f}|games/slip={np.mean(dg):.2f}", flush=True)
            # hits distribution obs vs expected (independence at hre)
            obs = collections.Counter(int(sum(l["won"] for l in s["legs"])) for s in ss); ex = np.zeros(size + 1); expg = 0.0; obsg = 0.0
            for s in ss:
                dist = pb([l["hre"] for l in s["legs"]])
                for k, p in enumerate(dist): ex[k] += p; expg += p * grossk(size, power, k)
                obsg += grossk(size, power, sum(l["won"] for l in s["legs"]))
            print(f"R8|pp2hits|{lab}|{sn}|obs hits={ {k: obs.get(k,0) for k in range(size,-1,-1)} }|exp hits={ {k: round(ex[k],1) for k in range(size,-1,-1)} }|model ROI(no void)={100*(expg/nsl-1):+.1f}|realised ROI(no void)={100*(obsg/nsl-1):+.1f}|units from 5/5={obs.get(size,0)*PPF[size][size]:.0f} of gross {obsg:.0f}", flush=True)
            pf = collections.defaultdict(lambda: [0, 0.0, 0.0]); pff = collections.defaultdict(lambda: [0, 0.0, 0.0])
            for l in legs:
                a_ = pf[l["prop"]]; a_[0] += 1; a_[1] += l["won"]; a_[2] += l["hre"]; b_ = pff[fam(l["prop"])]; b_[0] += 1; b_[1] += l["won"]; b_[2] += l["hre"]
            print(f"R8|pp2prop|{lab}|{sn}|" + "; ".join(f"{p} n={a_[0]} win={a_[1]/a_[0]:.2f} hre={a_[2]/a_[0]:.2f}" for p, a_ in sorted(pf.items(), key=lambda z: -z[1][0])[:10]), flush=True)
            print(f"R8|pp2fam|{lab}|{sn}|" + "; ".join(f"{p} n={a_[0]} win={a_[1]/a_[0]:.3f} hre={a_[2]/a_[0]:.3f}" for p, a_ in sorted(pff.items(), key=lambda z: -z[1][0])), flush=True)
            def flatroi(p): return 100 * (sum(math.comb(size, k) * p ** k * (1 - p) ** (size - k) * grossk(size, power, k) for k in range(size + 1)) - 1)
            print(f"R8|pp2flat|{lab}|{sn}|analytic ROI(no void) if every leg wins at p: p=mean hre {hh.mean():.3f} -> {flatroi(hh.mean()):+.1f}; p=realised win {ww.mean():.3f} -> {flatroi(ww.mean()):+.1f}; breakeven p={next((q/1000 for q in range(400,700) if flatroi(q/1000)>=0), float('nan')):.3f}", flush=True)
            mo = collections.defaultdict(lambda: [0.0, 0.0]); a2, b2, c2 = agg(ss, vfn)
            for d_ in a2: mo[(d_.year, d_.month)][0] += a2[d_]; mo[(d_.year, d_.month)][1] += b2[d_]
            print(f"R8|pp2month|{lab}|{sn}|" + "; ".join(f"{y}-{m:02d} ROI {100*v[0]/v[1]:+.0f} (n={int(v[1])})" for (y, m), v in sorted(mo.items())), flush=True)
            # concentration
            a, b, c = agg(ss, vfn); ds = sorted(a); xs = np.array([a[d] for d in ds]); nn = np.array([b[d] for d in ds])
            order = np.argsort(-xs); out = []
            for k in (1, 3, 5, 10):
                keep = np.ones(len(ds), bool); keep[order[:k]] = False; out.append(f"-top{k}d {100*xs[keep].sum()/nn[keep].sum():+.1f}")
            wk_ = collections.defaultdict(lambda: [0.0, 0.0])
            for d, x_, n_ in zip(ds, xs, nn): w = d.isocalendar()[:2]; wk_[w][0] += x_; wk_[w][1] += n_
            lw = [100 * (xs.sum() - v[0]) / (nn.sum() - v[1]) for v in wk_.values() if nn.sum() > v[1]]
            idx = RNG.integers(0, len(ds), (2000, len(ds))); bb = 100 * xs[idx].sum(1) / nn[idx].sum(1)
            print(f"R8|pp2conc|{lab}|{sn}|days={len(ds)}|ROI={100*xs.sum()/nn.sum():+.1f}|{' '.join(out)}|leave-one-week-out min/max={min(lw):+.1f}/{max(lw):+.1f}|winning days={100*(xs>0).mean():.0f}%|best day {xs.max():+.1f}u share of +units={100*xs.max()/max(xs[xs>0].sum(),1e-9):.0f}%|boot90=[{np.percentile(bb,5):+.0f},{np.percentile(bb,95):+.0f}]", flush=True)
        # model-simulated expectation (outcomes ~ Bernoulli(hre), independent) vs observed, per season
        rg = np.random.default_rng(5)
        for sn, f in (("H1", lambda d: d < S2), ("H2", lambda d: d >= S2)):
            ss = [s for s in sl if f(s["d"])]
            if not ss: continue
            H = np.array([[l["hre"] for l in s["legs"]] for s in ss]); tab = np.array([grossk(size, power, k) for k in range(size + 1)])
            sims = []
            for _ in range(400):
                hits = (rg.random(H.shape) < H).sum(1); sims.append(100 * (tab[hits].mean() - 1))
            ob = 100 * (np.mean([grossk(size, power, sum(l["won"] for l in s["legs"])) for s in ss]) - 1)
            print(f"R8|pp2sim|{lab}|{sn}|observed ROI(no void)={ob:+.1f}|model-sim mean={np.mean(sims):+.1f} sd={np.std(sims):.1f}|P(sim>=obs)={np.mean(np.array(sims)>=ob):.3f}", flush=True)
        # placebo A: same qualified pool, random leg order (20 seeds)
        pr1 = []; pr2 = []
        for sd in range(20):
            rg2 = np.random.default_rng(100 + sd)
            for d in pl:
                for l in pl[d]: l["rnd"] = float(rg2.random())
            sp = [s for s in build_multi([ppcfg(size, power, T, RK, ns, R={"sk": "rnd"})], {"indep": True}) if s["d"] <= UW]
            stp = st_of(sp)
            if stp: pr1.append(stp["r26"]); pr2.append(stp["r27"])
        o1 = st_of(sl)
        print(f"R8|pp2placebo|{lab}|random order in same qualified pool x20|H1 mean={np.nanmean(pr1):+.1f} sd={np.nanstd(pr1):.1f} max={np.nanmax(pr1):+.1f} (obs {o1['r26']:+.1f}, rank {sum(1 for v in pr1 if v>=o1['r26'])}/20)|H2 mean={np.nanmean(pr2):+.1f} sd={np.nanstd(pr2):.1f} max={np.nanmax(pr2):+.1f} (obs {o1['r27']:+.1f}, rank {sum(1 for v in pr2 if v>=o1['r27'])}/20)", flush=True)
    # qualified-bucket composition by half
    for (T, RK) in ((.54, 4), (.55, 5)):
        for sn, lo_, hi_ in (("H1", D("2026-01-01"), S2), ("H2", S2, D("2027-01-01"))):
            tot = collections.Counter(); nm = 0
            for y, m in ((2026, i) for i in range(1, 13)):
                lo = D(f"{y}-{m:02d}-01")
                if not (lo_ <= lo < hi_): continue
                if lo > UW or (PLAYOFF_LO <= lo <= PLAYOFF_HI): continue
                q = qbuckets("prizepicks", "ev", T, RK, lo, "all", None); nm += 1
                for b, r in q.items(): tot[(b[0], fam(b[1]))] += 1
            print(f"R8|pp2qual|T{T} RK{RK}|{sn}|months={nm}|avg qualified buckets/month by (side,family)={ {k: round(v/max(nm,1),1) for k,v in sorted(tot.items())} }", flush=True)
elif MODE == "pr2":
    def pairacc(pool_day):
        """per-day accumulators for pair types. g: SGT same game same team / SGO same game opp team / XG cross game; s: OO UU OU; f: same/diff prop family; p: same prop; combos."""
        acc = {}; hm = {}
        for flag in (False, True):
            ww_ = [l["won"] for d, L in pool_day.items() if (d >= S2) == flag and d <= UW and not (PLAYOFF_LO <= d <= PLAYOFF_HI) for l in L]
            hm[flag] = float(np.mean(ww_)) if ww_ else 0.5
        for d, L in pool_day.items():
            if len(L) < 2 or (PLAYOFF_LO <= d <= PLAYOFF_HI) or d > UW: continue
            h = np.array([l["hre"] for l in L]); w = np.array([l["won"] for l in L], float); e = w - h; v = h * (1 - h)
            pid = np.array([l["pid"] for l in L]); gm = np.array([l["game"] for l in L]); tm = np.array([l["team"] for l in L]); sd_ = np.array([l["side"] == "over" for l in L])
            fa = np.array([fam(l["prop"]) for l in L]); pr_ = np.array([l["prop"] for l in L]); i, j = np.triu_indices(len(L), 1); ok = pid[i] != pid[j]; i = i[ok]; j = j[ok]
            if len(i) == 0: continue
            cov = e[i] * e[j]; nrm = np.sqrt(v[i] * v[j]); lift = w[i] * w[j] - h[i] * h[j]; pb_ = hm[d >= S2]; e2 = w - pb_; cov2 = e2[i] * e2[j]; nrm2 = pb_ * (1 - pb_)
            sg = gm[i] == gm[j]; st_ = tm[i] == tm[j]; gt = np.where(sg & st_, 0, np.where(sg, 1, 2)); si = np.where(sd_[i] & sd_[j], 0, np.where(~sd_[i] & ~sd_[j], 1, 2)); fs = fa[i] == fa[j]; ps = pr_[i] == pr_[j]
            GN = ["SGT", "SGO", "XG"]; SN = ["OO", "UU", "OU"]; a = {}
            def add(k, m):
                if m.any(): a[k] = np.array([m.sum(), cov[m].sum(), nrm[m].sum(), lift[m].sum(), cov2[m].sum(), nrm2 * m.sum()])
            add("all", np.ones(len(i), bool))
            for gi, g in enumerate(GN): add("g:" + g, gt == gi)
            for sj, s_ in enumerate(SN): add("s:" + s_, si == sj)
            add("f:same", fs); add("f:diff", ~fs); add("p:sameprop", ps)
            for gi, g in enumerate(GN):
                for sj, s_ in enumerate(SN): add(f"gs:{g}|{s_}", (gt == gi) & (si == sj))
                add(f"gf:{g}|same", (gt == gi) & fs); add(f"gf:{g}|diff", (gt == gi) & ~fs)
            acc[d] = a
        return acc
    def pairrep(tag, acc):
        ds = sorted(acc); keys = sorted({k for a in acc.values() for k in a})
        for sn, f in (("all", lambda d: True), ("H1", lambda d: d < S2), ("H2", lambda d: d >= S2)):
            dd = [d for d in ds if f(d)]
            if len(dd) < 5: continue
            M = np.array([[acc[d].get(k, np.zeros(6)) for k in keys] for d in dd])
            idx = RNG.integers(0, len(dd), (800, len(dd)))
            for ki, k in enumerate(keys):
                n = M[:, ki, 0].sum()
                if n < 200: continue
                cr = M[:, ki, 1].sum() / M[:, ki, 2].sum(); lf = M[:, ki, 3].sum() / n
                bs = M[idx][:, :, ki, :].sum(1); bcr = bs[:, 1] / bs[:, 2]; blf = bs[:, 3] / bs[:, 0]; c2 = M[:, ki, 4].sum() / M[:, ki, 5].sum(); bc2 = bs[:, 4] / bs[:, 5]
                print(f"R8|pr2pair|{tag}|{sn}|{k}|pairs={int(n)}|resid corr={cr:+.4f} [{np.percentile(bcr,5):+.4f},{np.percentile(bcr,95):+.4f}]|joint-win lift={lf:+.4f} [{np.percentile(blf,5):+.4f},{np.percentile(blf,95):+.4f}]|corr vs pool-mean={c2:+.4f} [{np.percentile(bc2,5):+.4f},{np.percentile(bc2,95):+.4f}]", flush=True)
    VARS = [("base", {}), ("xg_hard", {"sgame": 1}), ("sg_pref", {"pref": "sg"}), ("xg_pref", {"pref": "xg"}), ("team2_hard", {"teamcap": 2}),
            ("sidesame_pref", {"pref": "sidesame"}), ("sidebal_pref", {"pref": "sidebal"}), ("famdiv_pref", {"pref": "famdiv"}), ("famsame_pref", {"pref": "famsame"}), ("propdiv_pref", {"pref": "propdiv"})]
    ALLD = ALLD8()
    SETS2 = [("PP5F x3 T.54 RK4", "PP", 5, 0, .54, 4, 3), ("PP5F x3 T.55 RK5", "PP", 5, 0, .55, 5, 3), ("PP4F x3 T.54 RK4", "PP", 4, 0, .54, 4, 3), ("PP3F x3 T.54 RK4", "PP", 3, 0, .54, 4, 3), ("PP6F x3 T.54 RK4", "PP", 6, 0, .54, 4, 3),
             ("UD4F x3 T.545 RK3", "UD", 4, 0, .545, 3, 3), ("UD2S x6 T.545 RK5 RL", "UD", 2, 1, .545, 5, 6)]
    if QUICK: SETS2 = SETS2[:1]
    # ---- realised pairwise outcome correlation on the qualified pool (no slip constraints)
    for nm, kind, size, power, T, RK, ns in SETS2:
        if kind == "PP" and nm.split()[0] != "PP5F": continue
        accs = []
        if kind == "PP": accs.append(pairacc(pool("prizepicks", "ev", T, RK)[0]))
        else:
            for wk in worlds(1.0):
                accs.append(pairacc(pool("underdog" + (":RL" if power else ""), "ev", T, RK, None, "all", "pl", wk)[0])); free_world(wk)
        macc = {}
        for a in accs:
            for d, v in a.items():
                if d not in macc: macc[d] = {k: x.copy() for k, x in v.items()}
                else:
                    for k, x in v.items(): macc[d][k] = macc[d].get(k, 0) + x
        pairrep(nm, macc)
    # ---- slip-level test of penalising / favouring each pair type, paired vs base
    for nm, kind, size, power, T, RK, ns in SETS2:
        res = {}
        worldsl = worlds(1.0) if kind == "UD" else [None]
        for vn, RR in VARS:
            xs_ = []; ns_ = []
            for wk in worldsl:
                cfg = (ppcfg(size, power, T, RK, ns, R=RR) if kind == "PP" else udcfg(f"UD{size}x{ns}-{T}-{RK}{'pr' if power else ''}", wk, "all", "pl", R=RR))
                sl = build_multi2([cfg], {"indep": True}); x, n = xn(sl, ALLD); xs_.append(x); ns_.append(n)
            res[vn] = (np.mean(xs_, 0), np.mean(ns_, 0))
        for wk in worldsl:
            if wk is not None: free_world(wk)
        xb, nb = res["base"]
        for vn, RR in VARS:
            x, n = res[vn]; o = fst(x, n, ALLD)
            if not o: print(f"R8|pr2var|{nm}|{vn}|too few days", flush=True); continue
            dm, lo, hi = paired(x, xb); lo_ = bci(o)
            print(f"R8|pr2var|{nm}|{vn}|spd={o['spd']:.2f}|days={o['days']}|roi={o['roi']:+.1f}[{lo_[0]:+.0f},{lo_[1]:+.0f}]|H1={o['r1']:+.1f}|H2={o['r2']:+.1f}|lose={o['lose']:.0f}|run={o['run']}|DD={o['dd']:.1f}|dU/day vs base={dm:+.3f} [{lo:+.3f},{hi:+.3f}]|slips total={int(n.sum())} (base {int(nb.sum())})", flush=True)
elif MODE == "sl3":
    SCS = [.7, .8, .9, 1.0, 1.1]
    ALLDS = None
    def pool_derived(app, T, RK):
        """buckets qualified on PP regular history (walk-forward monthly), legs ranked among the target app's own legs."""
        k = ("D", app, T, RK)
        if k in _PC: return _PC[k]
        L, _, bym = getlegs(app, "ev", "all", None); day = collections.defaultdict(list)
        for (y, m) in sorted(bym):
            lo = D(f"{y}-{m:02d}-01")
            if lo < D("2026-10-01"): continue
            q = qbuckets("prizepicks", "ev", T, RK, lo, "all", None)
            for l in bym[(y, m)]:
                if l["team"] is not None and l["b"] in q and l["rk"] <= q[l["b"]]: day[l["d"]].append(l)
        _PC[k] = (day, []); return _PC[k]
    def gdist(s):
        if "_g" in s: return s["_g"]
        n = s["size"]; out = []
        for m in itertools.product((0, 1), repeat=n):
            pr = 1.0
            for v in m: pr *= VPV if v else 1 - VPV
            keep = [l for l, v in zip(s["legs"], m) if not v]; k = len(keep)
            if k <= 1: out.append((pr, 0.0, 1.0))
            else: out.append((pr, pay_k(s["price"], n, s["flex"], keep), 0.0))
        s["_g"] = out; return out
    def sday(sl, ds):
        di = {d: i for i, d in enumerate(ds)}; A = np.zeros(len(ds)); Rf = np.zeros(len(ds)); N = np.zeros(len(ds))
        for s in sl:
            i = di.get(s["d"])
            if i is None: continue
            for pr, g, rf in gdist(s): A[i] += pr * g; Rf[i] += pr * rf
            N[i] += 1
        return A, Rf, N
    print(f"R8|sl3|FLAT={int(FLAT)} (1 = only near-even legs mm in [.93,1.07], flat PP-table payout proxy; 0 = SM payout PP-table x prod of leg multipliers)", flush=True)
    DAYS_SF = {}
    for app in ("sleeper", "fliff"):
        L = getlegs(app, "ev", "all", None)[0]; DAYS_SF[app] = sorted({l["d"] for l in L if l["team"] is not None and l["d"] <= UW})
        print(f"R8|sl3|{app} days with legs={len(DAYS_SF[app])} first={DAYS_SF[app][0] if DAYS_SF[app] else None}", flush=True)
    TS = [.52, .54, .56, .58] if not QUICK else [.54]; RKS = [3, 4, 5, 6] if not QUICK else [4]
    STRUCT = [(3, 0), (4, 0), (5, 0), (6, 0), (3, 1), (4, 1)]
    RES = {}
    for app in ("sleeper", "fliff"):
        ds = DAYS_SF[app]
        for method in ("native", "derived"):
            for size, power in STRUCT:
                for T in TS:
                    for RK in RKS:
                        pl = pool(app, "ev", T, RK, None, "all", "all", None)[0] if method == "native" else pool_derived(app, T, RK)[0]
                        cfg = dict(name="x", pool=pl, size=size, ns=6, price=("PP" if FLAT else "SM"), R={"sk": "ev", **({"power": 1} if power else {})}, kind="PP")
                        sl = [s for s in build_multi([cfg], {"indep": True}) if s["d"] <= UW]
                        for ns in (2, 3, 4, 6):
                            sub = [s for s in sl if s["idx"] < ns]
                            if not sub: continue
                            A, Rf, N = sday(sub, ds); m = N > 0
                            if m.sum() < 10: continue
                            row = {}; o1 = fst(1.0 * A + Rf - N, N, ds)
                            if not o1: continue
                            for sc in SCS:
                                x = sc * A + Rf - N; o = fst(x, N, ds)
                                row[sc] = (o["roi"], o["lose"], o["run"], o["dd"])
                            be = N.sum() / (A.sum() + 1e-9)  # break-even payout scale (ROI=0) ignoring refunds
                            be = (N.sum() - Rf.sum()) / (A.sum() + 1e-9)
                            RES[(app, method, size, power, T, RK, ns)] = (row, be, o1)
                            print(f"R8|sl3|{app} {method} {size}{'P' if power else 'F'} T{T} RK{RK} x{ns}|days={o1['days']}|spd={o1['spd']:.2f}|roi@scale " + " ".join(f"{sc}:{row[sc][0]:+.1f}" for sc in SCS) + f"|breakeven scale={be:.3f}|lose@1.0={row[1.0][1]:.0f}|run={row[1.0][2]}|DD@1.0={row[1.0][3]:.1f}", flush=True)
    print("R8|sl3|=== robust cells: ROI>0 at scale 0.8 (breakeven<=0.8) ===", flush=True)
    for app in ("sleeper", "fliff"):
        for method in ("native", "derived"):
            C = [(k, v) for k, v in RES.items() if k[0] == app and k[1] == method]
            rob = sorted([(v[0][0.8][0], k, v) for k, v in C if v[0][0.8][0] > 0], key=lambda z: -z[0])
            print(f"R8|sl3sum|{app} {method}|cells={len(C)}|ROI>0@0.8={len(rob)}|ROI>0@0.9={sum(1 for k,v in C if v[0][0.9][0]>0)}|ROI>0@1.0={sum(1 for k,v in C if v[0][1.0][0]>0)}|ROI>0@1.1={sum(1 for k,v in C if v[0][1.1][0]>0)}|mean ROI@1.0={np.mean([v[0][1.0][0] for k,v in C]):+.1f}", flush=True)
            for r, k, v in rob[:10]:
                print(f"R8|sl3top|{app} {method} {k[2]}{'P' if k[3] else 'F'} T{k[4]} RK{k[5]} x{k[6]}|spd={v[2]['spd']:.2f}|days={v[2]['days']}|" + " ".join(f"{sc}:{v[0][sc][0]:+.1f}" for sc in SCS) + f"|be={v[1]:.3f}|lose={v[0][1.0][1]:.0f}|run={v[0][1.0][2]}|DD={v[0][1.0][3]:.1f}", flush=True)
    # structure-level robust summary: mean ROI by structure x scale
    for app in ("sleeper", "fliff"):
        for method in ("native", "derived"):
            for size, power in STRUCT:
                C = [v for k, v in RES.items() if k[0] == app and k[1] == method and k[2] == size and k[3] == power]
                if C: print(f"R8|sl3struct|{app} {method} {size}{'P' if power else 'F'}|cells={len(C)}|mean ROI by scale " + " ".join(f"{sc}:{np.mean([v[0][sc][0] for v in C]):+.1f}" for sc in SCS) + f"|mean breakeven={np.mean([v[1] for v in C]):.3f}", flush=True)
elif MODE == "pf4":
    ALLD = ALLD8(); NS_MAX = 4
    # ---- 1. PP candidate components from a compact grid (size, power, T, RK, ns)
    TS = [.52, .53, .54, .55, .56, .57, .58]; RKS = [3, 4, 5, 6]
    if QUICK: TS = [.54, .55]; RKS = [4, 5]
    ALLC = {}
    for size in (3, 4, 5, 6):
        for power in (0, 1):
            for T in TS:
                for RK in RKS:
                    sl = build_multi([ppcfg(size, power, T, RK, NS_MAX)], {"indep": True})
                    for ns in range(1, NS_MAX + 1):
                        x, n = xn(sl, ALLD, ns); o = fst(x, n, ALLD)
                        if o: ALLC[(size, power, T, RK, ns)] = (x, n, o)
    # plateau score: mean H1 / mean H2 over the cell and its (T+-.01, RK+-1) neighbours that exist; need days>=110 and spd>=1.8 on the cell itself
    CAND = {}
    for k, (x, n, o) in ALLC.items():
        if o["days"] < 110 or o["spd"] < 1.8 or k[4] < 2: continue
        size, power, T, RK, ns = k; nb = [ALLC[(size, power, round(T + dt_, 2), RK + dr_, ns)][2] for dt_ in (-.01, 0, .01) for dr_ in (-1, 0, 1) if (size, power, round(T + dt_, 2), RK + dr_, ns) in ALLC]
        m1 = np.mean([v["r1"] for v in nb]); m2 = np.mean([v["r2"] for v in nb])
        if o["r1"] > 0 and o["r2"] > 0 and m1 > 0 and m2 > 0 and len(nb) >= 6: CAND[k] = (x, n, o, min(m1, m2))
    print(f"R8|pf4|PP cells with days>=110, spd>=1.8, positive both seasons AND positive mean over 3x3 neighbourhood: {len(CAND)} of {len(ALLC)}", flush=True)
    BEST = {}
    for k, v in CAND.items():
        kk = k[:2] + (k[4],)
        if kk not in BEST or v[3] > BEST[kk][0]: BEST[kk] = (v[3], k)
    COMPS = {}
    for kk, (sc, k) in sorted(BEST.items(), key=lambda z: -z[1][0])[:12]:
        x, n, o, _ = CAND[k]; nm = f"PP{k[0]}{'P' if k[1] else 'F'} x{k[4]} T{k[2]} RK{k[3]}"; COMPS[nm] = (("PP", k[0], k[1]), x, n)
        P8("pf4comp", nm + f" [nbhd min mean={sc:.1f}]", o, ci=True)
    # ---- 2. UD components (builder universe C, scale-1 worlds averaged)
    UDT = ["UD4x3-.545-3", "UD4x4-.545-3", "UD2x6-.545-5pr", "UD2x3-.545-5pr", "UD4x2-.545-3", "UD2x4-.55-5pr"]
    if QUICK: UDT = UDT[:2]
    UX = collections.defaultdict(list)
    for wk in worlds(1.0):
        for tok in UDT:
            sl = build_multi([udcfg(tok, wk, "all", "pl")], {"indep": True}); UX[tok].append(xn(sl, ALLD))
        free_world(wk)
    for tok in UDT:
        x = np.mean([a for a, b in UX[tok]], 0); n = np.mean([b for a, b in UX[tok]], 0); o = fst(x, n, ALLD)
        m = re.match(r"UD(\d)x(\d+)", tok); nm = f"UD{m.group(1)}{'S' if 'p' in tok.split('-')[-1] else 'F'} x{m.group(2)} {tok.split('-',1)[1]}"
        P8("pf4comp", nm, o, ci=True)
        if o: COMPS[nm] = (("UD", int(m.group(1)), 1 if 'p' in tok.split('-')[-1] else 0), x, n)
    # ---- 3. Sleeper/Fliff derived 5F x3 (26/27 only; payout proxy = PP table) - flagged
    SFC = {}
    for app in ("sleeper", "fliff"):
        L = getlegs(app, "ev", "all", None)[0]
        for (T, RK) in ((.54, 4), (.56, 5)):
            k = ("D", app, T, RK); day = collections.defaultdict(list); bym = getlegs(app, "ev", "all", None)[2]
            for (y, m_) in sorted(bym):
                lo = D(f"{y}-{m_:02d}-01")
                if lo < D("2026-10-01"): continue
                q = qbuckets("prizepicks", "ev", T, RK, lo, "all", None)
                for l in bym[(y, m_)]:
                    if l["team"] is not None and l["b"] in q and l["rk"] <= q[l["b"]]: day[l["d"]].append(l)
            cfg = dict(name="x", pool=day, size=5, ns=3, price=("PP" if FLAT else "SM"), R={"sk": "ev"}, kind="PP")
            sl = build_multi([cfg], {"indep": True}); x, n = xn(sl, ALLD); o = fst(x, n, ALLD)
            nm = f"{app[:2].upper()}5F x3 derived T{T} RK{RK} {'flat' if FLAT else 'SM'} [26/27 only, proxy payout]"
            if o: SFC[nm] = (("SF", app, 5), x, n); P8("pf4sf", nm, o, ci=True)
    # ---- 4. frontier over component subsets (<=1 component per family)
    def frontier(comps, tag, kmax=6):
        names = list(comps); fams = [comps[k][0] for k in names]; X = np.array([comps[k][1] for k in names]); N = np.array([comps[k][2] for k in names])
        H2 = np.array([d >= S2 for d in ALLD]); out = []; cnt = collections.Counter(); posc = collections.Counter(); inrange = collections.Counter()
        for k in range(1, kmax + 1):
            for idx in itertools.combinations(range(len(names)), k):
                if len({fams[i] for i in idx}) < k: continue
                cnt[k] += 1
                x = X[list(idx)].sum(0); n = N[list(idx)].sum(0); act = n > 0
                if act.sum() < 12: continue
                spd = n[act].mean()
                r1 = x[act & ~H2].sum() / max(n[act & ~H2].sum(), 1e-9); r2 = x[act & H2].sum() / max(n[act & H2].sum(), 1e-9); r = x[act].sum() / n[act].sum()
                if 4 <= spd <= 12:
                    inrange[k] += 1
                    if r1 > 0 and r2 > 0: posc[k] += 1; out.append((100 * min(r1, r2), idx, spd, 100 * r, 100 * r1, 100 * r2))
        print(f"R8|pf4|{tag}|combos by set count k: " + " ".join(f"k{k}:total={cnt[k]},spd4-12={inrange[k]},both>0={posc[k]}" for k in range(1, kmax + 1)), flush=True)
        kpos = [k for k in range(1, kmax + 1) if posc[k] > 0]
        print(f"R8|pf4|{tag}|largest set count with a both-seasons-positive combo (4-12 slips/day) = {max(kpos) if kpos else None}", flush=True)
        for k in range(1, kmax + 1):
            ck = sorted([z for z in out if len(z[1]) == k], key=lambda z: -z[0])[:4]
            for mn, idx, spd, r, r1, r2 in ck:
                x = X[list(idx)].sum(0); n = N[list(idx)].sum(0); o = fst(x, n, ALLD)
                P8(f"pf4front|{tag}|k{k}", " + ".join(names[i] for i in idx), o, ci=True)
        for lo_, hi_ in ((4, 5), (5, 6), (6, 7), (7, 8), (8, 9), (9, 10), (10, 12)):
            ck = sorted([z for z in out if lo_ <= z[2] < hi_], key=lambda z: -z[3])[:3]
            for mn, idx, spd, r, r1, r2 in ck:
                x = X[list(idx)].sum(0); n = N[list(idx)].sum(0); o = fst(x, n, ALLD)
                P8(f"pf4spd|{tag}|{lo_}-{hi_}", " + ".join(names[i] for i in idx), o, ci=True)
        return out, names, X, N
    out, names, X, N = frontier(COMPS, "PP+UD")
    # out-of-sample selection: choose by H1 only (Jan-Jun 2026), evaluate on 2026-27
    H2 = np.array([d >= S2 for d in ALLD]); sel = []
    for k in range(1, 7):
        for idx in itertools.combinations(range(len(names)), k):
            fams = [COMPS[names[i]][0] for i in idx]
            if len(set(fams)) < k: continue
            x = X[list(idx)].sum(0); n = N[list(idx)].sum(0); act = n > 0; spd = n[act].mean()
            if not (4 <= spd <= 12): continue
            a1 = act & ~H2; a2 = act & H2
            if a1.sum() < 10 or a2.sum() < 10: continue
            sel.append((x[a1].sum() / n[a1].sum(), x[a2].sum() / n[a2].sum(), k, idx, spd))
    sel.sort(key=lambda z: -z[0]); top = sel[:30]
    print(f"R8|pf4oos|combos with 4-12 spd={len(sel)}|top30 by H1: mean H1={100*np.mean([z[0] for z in top]):+.1f} -> H2={100*np.mean([z[1] for z in top]):+.1f}|share with H2>0={100*np.mean([z[1]>0 for z in top]):.0f}%|all combos mean H2={100*np.mean([z[1] for z in sel]):+.1f} share H2>0={100*np.mean([z[1]>0 for z in sel]):.0f}%|corr(H1,H2)={np.corrcoef([z[0] for z in sel],[z[1] for z in sel])[0,1]:+.2f}", flush=True)
    for z in top[:5]: print(f"R8|pf4oos|k{z[2]}|{' + '.join(names[i] for i in z[3])}|spd={z[4]:.1f}|H1={100*z[0]:+.1f}|H2={100*z[1]:+.1f}", flush=True)
    if SFC:
        allc = dict(COMPS); allc.update(SFC); frontier(allc, "PP+UD+SL/FL(26/27 proxy, H1 excludes them)")
elif MODE == "pp3":
    rows = rawrows("prizepicks"); dd_ = collections.defaultdict(set)
    for r in rows:
        if r[0] < S2: dd_[r[2]].add(r[0])
    OLD = {p for p, s in dd_.items() if len(s) >= 40}; print(f"R8|pp3|props listed >=40 days before 2026-07-01 (OLD): {sorted(OLD)}", flush=True)
    newp = collections.Counter(r[2] for r in rows if r[0] >= S2 and r[2] not in OLD); print(f"R8|pp3|NEW props (26/27 board, leg counts): {dict(newp.most_common(12))}", flush=True)
    for (size, power, T, RK, ns) in [(5, 0, .54, 4, 3), (5, 0, .55, 5, 3), (5, 1, .55, 5, 3), (5, 0, .54, 5, 3), (6, 0, .55, 5, 3), (4, 0, .54, 4, 3)]:
        pl, _ = pool("prizepicks", "ev", T, RK)
        for nm, flt in (("all", lambda p: True), ("OLD props only", lambda p: p in OLD), ("NEW props only", lambda p: p not in OLD)):
            pl2 = {d: [l for l in L if flt(l["prop"])] for d, L in pl.items()}
            pl2 = {d: L for d, L in pl2.items() if L}
            cfg = dict(name="x", pool=pl2, size=size, ns=ns, price="PP", R={"sk": "ev", **({"power": 1} if power else {})}, kind="PP")
            sl = [s for s in build_multi([cfg], {"indep": True}) if s["d"] <= UW]
            L8("pp3", f"PP{size}{'P' if power else 'F'} T{T} RK{RK} x{ns} | {nm}", st_of(sl), ci=True)
