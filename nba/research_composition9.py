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
PPFA = {3: {3: 2.25, 2: 1.25}, 4: {4: 5.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}; PPPA = {2: 3.0, 3: 5.0, 4: 10.0, 5: 20.0, 6: 37.5}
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
    if price == "PA": return PPFA[n].get(int(h), 0.0) if flex else (PPPA[n] if h == n else 0.0)
    return payud(n, flex, legs)
def pay_k(price, size, flex, keep):  # void downgrade: remaining legs re-priced as a smaller slip; <=1 leg -> refund
    k = len(keep)
    if k == size: return pay(price, size, flex, keep)
    if k <= 1: return 1.0
    if price == "SM": return paysm(k, flex and k >= 3, keep)
    if price == "UD": return payud(k, flex and k >= 3, keep)
    h = int(sum(l["won"] for l in keep))
    if price == "PA": return PPFA[k].get(h, 0.0) if (flex and k >= 3) else (PPPA[k] if h == k else 0.0)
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
_OLDP = {}
def oldprops():
    """R9: props listed on PP regular >= 40 days before 2026-07-01 (round-8 definition) = old; the rest = new."""
    if _OLDP: return _OLDP
    for p_, f_, n_ in conn.execute("select prop, min(game_date), count(distinct game_date) from nba_research.legs_graded where app='prizepicks' and line_type='regular' group by prop"):
        _OLDP[p_] = (f_, int(n_), f_ <= D("2026-05-22"))
    return _OLDP
def rawrows(base0):
    """base underdog -> all line types; prizepicks -> regular only (R9: UNION legs_graded_live to 2026-12-21 for PP; suffix #old/#new = prop filter). Row: (d, side, prop, lt, won, mm, hre, pid, sr, rf, line, known, flagged, hidden)"""
    if base0 in RAWC: return RAWC[base0]
    base, _, pfx = base0.partition("#")
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), score_roi, roi_floor, line from nba_research.legs_graded
      where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null and score_roi is not null and roi_floor is not null
      order by game_date, player_id, prop, side, line_type, line""", (base,)).fetchall()
    if base == "prizepicks":
        mx = max(r[0] for r in rows)
        lv = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), score_roi, roi_floor, line from nba_research.legs_graded_live
          where app='prizepicks' and game_date>%s and game_date<=date '2026-12-21' and hit_rate_est is not null and won is not null and coalesce(voided,false)=false and coalesce(is_playoff,false)=false and mult is not null and score_roi is not null and roi_floor is not null
          order by game_date, player_id, prop, side, line_type, line""", (mx,)).fetchall()
        print(f"R9|LIVEUNION pp: legs_graded to {mx}, live graded rows added {len(lv)}", flush=True); rows = list(rows) + list(lv)
        if pfx:
            op = oldprops(); rows = [r for r in rows if (op.get(r[2], (None, 0, False))[2] == (pfx == "old"))]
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
    RAWC[base0] = out; return out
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
import builtins
_P0 = builtins.print; _RUNTAG = os.environ.get("TAG", "x") + "_" + MODE; _wcx = [None]; _seq = [0]
def print(*a, **k):
    _P0(*a, **k)
    try:
        s_ = " ".join(str(x) for x in a)
        if s_.startswith("R9|"):
            if _wcx[0] is None:
                _wcx[0] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
                _wcx[0].execute("create table if not exists nba_research.x_comp9_lines (run text, seq int, line text, ts timestamptz default now())")
            _seq[0] += 1; _wcx[0].execute("insert into nba_research.x_comp9_lines(run,seq,line) values (%s,%s,%s)", (_RUNTAG, _seq[0], s_))
    except Exception as e_: _P0("dbfail", e_)
# ======================= ROUND 9 (composition researcher): nested PP selection, hold-out, payouts, new props, portfolios =======================
# MODE nest (task 1 nested selection + frozen hold-out + payout-table sensitivity), newp (task 3), port (task 4), r9all = all three.
# PRE-REGISTRATION (written before any run): PP regular only (placeable), void 3.5%/leg exact expectation, playoffs skipped (04-13..09-30), 1u/slip, qualification = monthly WFA (r4-r8 pool()),
# cell grid per structure = T {.52..-.58} x RK {3,4,5,6} x ns {2,3,4,5}; nested selection: for each test month choose on days strictly before the month (from 2026-01-01; >=40 prior bet-days, >=100 prior slips),
# rules best (argmax prior ROI) | plateau (argmax pooled ROI of the 3x3 T/RK neighbourhood, same ns) | fixed (r8 cell, NOT nested: selected in-sample); abstain if chosen cell prior ROI<=0.
# Test months = every month with >=40 prior bet-days (Mar, Apr 1-12, Oct, Nov, Dec 1-21). Multiplicity: 112 cells/structure, 448 over 4 structures, x5 selection events. Placebo = 3000 random cell-per-month draws.
UW = D("2026-12-21"); PLAYOFF_LO = D("2026-04-13"); PLAYOFF_HI = D("2026-09-30"); HO0, HO1 = D("2026-12-10"), D("2026-12-21")
TS9 = [.52, .53, .54, .55, .56, .57, .58]; RK9 = [3, 4, 5, 6]; NS9 = [2, 3, 4, 5]
QUICK = os.environ.get("QUICK", "0") == "1"
if QUICK: TS9 = [.55, .56, .57]; RK9 = [3, 5]
STRUCTS = [(5, 0), (5, 1), (3, 1), (4, 0)]
def sname(sp): return f"PP{sp[0]}{'P' if sp[1] else 'F'}"
def cfg9(size, power, T, RK, ns, pf=None, price="PP"):
    app = "prizepicks" + ("#" + pf if pf else ""); pl = pool(app, "ev", T, RK, None, "all", "all", None)[0]
    return dict(name="x", pool=pl, size=size, ns=ns, price=price, R={"sk": "ev", **({"power": 1} if power else {})}, kind="PP", stake=1.0)
_AD = []
def ADAYS():
    if _AD: return _AD
    ds = {l["d"] for l in getlegs("prizepicks", "ev", "all", None)[0] if l["d"] >= D("2026-01-01") and l["d"] <= UW and l["team"] is not None and not (PLAYOFF_LO <= l["d"] <= PLAYOFF_HI)}
    _AD.extend(sorted(ds)); print(f"R9|ADAYS n={len(_AD)} first={_AD[0]} last={_AD[-1]}", flush=True); return _AD
def xn9(sl, nsmax):
    ad = ADAYS(); di = {d: i for i, d in enumerate(ad)}; x = np.zeros(len(ad)); n = np.zeros(len(ad))
    for s in sl:
        if s["idx"] >= nsmax or s["d"] not in di: continue
        x[di[s["d"]]] += vfn(s); n[di[s["d"]]] += 1
    return x, n
SER9 = {}
def build_series(pf=None, price="PP", structs=STRUCTS, tag=""):
    t0 = time.time()
    for sp in structs:
        for T in TS9:
            for RK in RK9:
                sl = build_multi([cfg9(sp[0], sp[1], T, RK, 5, pf, price)], {"indep": True})
                for ns in NS9: SER9[(tag, sname(sp), T, RK, ns)] = xn9(sl, ns)
    print(f"R9|series built tag={tag or 'all'} pf={pf} price={price} cells={len([k for k in SER9 if k[0]==tag])} t={time.time()-t0:.0f}s", flush=True)
import time
def month_list():
    ad = ADAYS(); out = []
    for m in sorted({(d.year, d.month) for d in ad}):
        s0 = D(f"{m[0]}-{m[1]:02d}-01"); npr = sum(1 for d in ad if d < s0)
        if npr >= 40: out.append((m, s0))
    return out
def prior(key, s0):
    ad = ADAYS(); x, n = SER9[key]; k = sum(1 for d in ad if d < s0); return x[:k].sum(), n[:k].sum()
def cells_of(tag, sts, nsf):
    return [k for k in SER9 if k[0] == tag and k[1] in sts and (nsf is None or k[4] == nsf)]
def choose(tag, sts, nsf, rule, s0, abstain=True):
    cs = cells_of(tag, sts, nsf); P = {k: prior(k, s0) for k in cs}; best = None; bs = -1e9
    for k in cs:
        sx, sn = P[k]
        if sn < 100: continue
        if rule == "best": sc = sx / sn
        else:
            nb = [(T2, R2) for T2 in TS9 if abs(TS9.index(T2) - TS9.index(k[2])) <= 1 for R2 in RK9 if abs(RK9.index(R2) - RK9.index(k[3])) <= 1]
            ax = sum(P[(tag, k[1], T2, R2, k[4])][0] for T2, R2 in nb if (tag, k[1], T2, R2, k[4]) in P); an = sum(P[(tag, k[1], T2, R2, k[4])][1] for T2, R2 in nb if (tag, k[1], T2, R2, k[4]) in P)
            sc = ax / an if an else -1e9
        if sc > bs: bs = sc; best = k
    if best is None: return None, None
    own = P[best][0] / P[best][1]
    if abstain and own <= 0: return None, own
    return best, own
def nested(tag, sts, nsf, rule, abstain=True):
    ad = ADAYS(); x = np.zeros(len(ad)); n = np.zeros(len(ad)); ch = []
    for m, s0 in month_list():
        k, sc = choose(tag, sts, nsf, rule, s0, abstain)
        idx = [i for i, d in enumerate(ad) if (d.year, d.month) == m]
        if k is None: ch.append((m, None, sc)); continue
        ch.append((m, k, sc)); sx, sn = SER9[k]
        for i in idx: x[i] = sx[i]; n[i] = sn[i]
    return x, n, ch
def fixed_series(key):
    return SER9[key]
def bootroi(x, n, B=2000):
    m = n > 0; xs, ns_ = x[m], n[m]; k = len(xs)
    if k < 5: return (float("nan"), float("nan"))
    idx = RNG.integers(0, k, (B, k)); r = 100 * xs[idx].sum(1) / np.maximum(ns_[idx].sum(1), 1e-9); return np.percentile(r, [5, 95])
def roi_of(x, n, mask=None):
    if mask is None: mask = np.ones(len(x), bool)
    nn = n[mask].sum(); return 100 * x[mask].sum() / nn if nn > 0 else float("nan")
def summ(x, n, lab, tag="nest", pref="R9"):
    ad = ADAYS(); o = fst(x, n, ad)
    if not o: print(f"{pref}|{tag}|{lab}|too few days", flush=True); return None
    lo, hi = bootroi(x, n); da = np.array(ad); ho = (da >= HO0) & (da <= HO1)
    hoR = roi_of(x, n, ho) if n[ho].sum() > 0 else float("nan")
    print(f"{pref}|{tag}|{lab}|days={o['days']}|slips={int(n.sum())}|spd={o['spd']:.2f}|roi={o['roi']:+.1f}[{lo:+.0f},{hi:+.0f}]|H1={o['r1']:+.1f}|H2={o['r2']:+.1f}|HO={hoR:+.1f}(n{int(n[ho].sum())})|lose={o['lose']:.0f}|run={o['run']}|DD1u={o['dd']:.1f}|dr={o['dr']}|U1={o['U']:+.1f}", flush=True); return o
def placebo(tag, sts, nsf, B=3000):
    """random cell per test month among eligible (prior slips>=100): ROI distribution via month sums"""
    ad = ADAYS(); ML = month_list(); cs = cells_of(tag, sts, nsf); msum = {}
    for mi, (m, s0) in enumerate(ML):
        idx = np.array([i for i, d in enumerate(ad) if (d.year, d.month) == m])
        elig = [k for k in cs if prior(k, s0)[1] >= 100]
        msum[mi] = (np.array([SER9[k][0][idx].sum() for k in elig]), np.array([SER9[k][1][idx].sum() for k in elig]))
    out = []
    for _ in range(B):
        sx = sn = 0.0
        for mi in msum:
            a, b = msum[mi]; j = RNG.integers(0, len(a)); sx += a[j]; sn += b[j]
        out.append(100 * sx / sn)
    return np.array(out)
def monthfmt(ch):
    return "; ".join(f"{m[0]}-{m[1]:02d}:" + ("ABSTAIN" if k is None else f"{k[1]}T{k[2]}RK{k[3]}x{k[4]}({100*sc:+.0f})") for m, k, sc in ch)
def run_nest():
    build_series(None, "PP", STRUCTS, "")
    ad = ADAYS(); da = np.array(ad); ML = month_list(); tm = np.zeros(len(ad), bool)
    for m, s0 in ML: tm |= np.array([(d.year, d.month) == m for d in ad])
    print(f"R9|nest|test months={[m for m,_ in ML]} test bet-days in grid={int(tm.sum())} multiplicity: cells/struct={len(TS9)*len(RK9)*len(NS9)} total={len(TS9)*len(RK9)*len(NS9)*len(STRUCTS)} selection events={len(ML)}", flush=True)
    for sp in STRUCTS:
        sn_ = sname(sp)
        # in-sample references on the SAME test days
        allc = [(k, roi_of(*SER9[k], tm)) for k in cells_of("", [sn_], None) if SER9[k][1][tm].sum() >= 100]
        bestc = max(allc, key=lambda z: z[1]); mean_all = np.mean([r for _, r in allc]); med = np.median([r for _, r in allc])
        print(f"R9|nestref|{sn_}|test-days all-cell mean ROI={mean_all:+.1f} median={med:+.1f} | in-sample best hindsight cell {bestc[0][1:]} ROI={bestc[1]:+.1f} | share cells>0={np.mean([r>0 for _,r in allc])*100:.0f}%", flush=True)
        for nsf in (None, 2, 3, 4, 5):
            for rule in ("best", "plateau"):
                x, n, ch = nested("", [sn_], nsf, rule, True)
                o = summ(x, n, f"{sn_} ns={'free' if nsf is None else nsf} {rule} abstain", "nest")
                if nsf in (None, 3) and rule == "best":
                    pb_ = placebo("", [sn_], nsf); r = roi_of(x, n)
                    print(f"R9|nestplacebo|{sn_} ns={'free' if nsf is None else nsf}|nested ROI={r:+.1f}|placebo mean={pb_.mean():+.1f} sd={pb_.std():.1f} P(placebo>=nested)={np.mean(pb_>=r):.3f}|choices {monthfmt(ch)}", flush=True)
            x, n, ch = nested("", [sn_], nsf, "best", False)
            summ(x, n, f"{sn_} ns={'free' if nsf is None else nsf} best no-abstain", "nest")
        # fixed r8 cell
        fx = {"PP5F": (.55, 5, 3), "PP5P": (.55, 5, 3), "PP3P": (.56, 5, 3), "PP4F": (.57, 3, 3)}[sn_]
        k = ("", sn_) + fx; summ(*SER9[k], f"{sn_} FROZEN-r8/r10 cell T{fx[0]} RK{fx[1]} x{fx[2]} (selected in-sample; on test days only)", "nestfix") if False else None
        x, n = SER9[k]; xm = np.where(tm, x, 0.0); nm = np.where(tm, n, 0.0); summ(xm, nm, f"{sn_} FIXED-r8 cell T{fx[0]} RK{fx[1]} x{fx[2]} test-days only (in-sample selected)", "nestfix")
        summ(x, n, f"{sn_} FIXED-r8 cell full window Jan-Dec21 (in-sample)", "nestfix")
    # structure choice as well
    for nsf in (None, 3):
        x, n, ch = nested("", [sname(s) for s in STRUCTS], nsf, "best", True); summ(x, n, f"ANY-STRUCT ns={'free' if nsf is None else nsf} best abstain", "nest"); print(f"R9|nestchoice|ANY ns={nsf}|{monthfmt(ch)}", flush=True)
        x, n, ch = nested("", [sname(s) for s in STRUCTS], nsf, "plateau", True); summ(x, n, f"ANY-STRUCT ns={'free' if nsf is None else nsf} plateau abstain", "nest")
    # slips/day bands: nested at ns fixed 2..5 already above (spd shown)
    # ---- frozen round-8 cells hold-out 12-10..12-21 and pre-hold-out
    fz = [("PP5F", .55, 5, 3), ("PP5F", .55, 5, 4), ("PP5P", .55, 5, 3), ("PP5P", .55, 5, 4), ("PP3P", .56, 5, 3), ("PP3P", .56, 5, 2), ("PP4F", .57, 3, 3)]
    pre = da < HO0; ho = (da >= HO0) & (da <= HO1)
    for sn_, T, RK, ns in fz:
        k = ("", sn_, T, RK, ns)
        if k not in SER9: continue
        x, n = SER9[k]; xh = x[ho]; nh = n[ho]; dh = nh > 0
        if nh.sum() == 0: print(f"R9|ho|{sn_} T{T} RK{RK} x{ns}|no slips in hold-out", flush=True); continue
        idx = RNG.integers(0, dh.sum(), (2000, dh.sum())); r = 100 * xh[dh][idx].sum(1) / nh[dh][idx].sum(1); lo, hi = np.percentile(r, [5, 95])
        print(f"R9|ho|{sn_} T{T} RK{RK} x{ns}|HO 12-10..12-21 ROI={100*xh.sum()/nh.sum():+.1f}[{lo:+.0f},{hi:+.0f}] slips={int(nh.sum())} days={int(dh.sum())} winning days={int((xh[dh]>0).sum())}|pre-HO(Jan..12-09) ROI={roi_of(x,n,pre):+.1f} slips={int(n[pre].sum())}|full={roi_of(x,n):+.1f}", flush=True)
    # ---- payout table sensitivity (official help-centre table PP vs older table PA = P3 5x, F3 2.25/1.25, F4 5x/1.5)
    build_series(None, "PA", [(3, 1), (4, 0)], "ALT")
    for sp, fx in (((3, 1), (.56, 5, 3)), ((4, 0), (.57, 3, 3)), ((3, 1), (.57, 3, 3))):
        a = SER9[("", sname(sp)) + fx]; b = SER9[("ALT", sname(sp)) + fx]
        print(f"R9|payalt|{sname(sp)} T{fx[0]} RK{fx[1]} x{fx[2]}|official-table ROI={roi_of(*a):+.1f} H1={roi_of(*a,(da<S2)):+.1f} H2={roi_of(*a,(da>=S2)):+.1f}|older/CBS-table ROI={roi_of(*b):+.1f} H1={roi_of(*b,(da<S2)):+.1f} H2={roi_of(*b,(da>=S2)):+.1f}|HO official={roi_of(*a,ho):+.1f} older={roi_of(*b,ho):+.1f}", flush=True)
    for sp in ((3, 1), (4, 0)):
        for rule in ("best", "plateau"):
            xa, na, _ = nested("", [sname(sp)], 3, rule, True)
            xb, nb_, ch = nested("ALT", [sname(sp)], 3, rule, True)
            summ(xa, na, f"{sname(sp)} ns=3 {rule} OFFICIAL table", "payalt"); summ(xb, nb_, f"{sname(sp)} ns=3 {rule} OLDER table", "payalt")
def run_newp():
    op = oldprops(); rows = rawrows("prizepicks"); ad_ = ADAYS(); S2_ = S2
    print("R9|newp|prop|first listed|days listed|class|legs|win|mean hre", flush=True)
    byp = collections.defaultdict(list)
    for r in rows:
        if not (PLAYOFF_LO <= r[0] <= PLAYOFF_HI): byp[r[2]].append(r)
    for p_, (f_, nd, old) in sorted(op.items(), key=lambda z: z[1][0]):
        R_ = byp.get(p_, [])
        if not R_: continue
        w = np.array([r[4] for r in R_]); h = np.array([r[6] for r in R_]); d1 = len({r[0] for r in R_ if r[0] < S2_}); d2 = len({r[0] for r in R_ if r[0] >= S2_})
        print(f"R9|newp|{p_}|{f_}|days25/26={d1} days26/27={d2}|{'OLD' if old else 'NEW'}|legs={len(R_)}|win={w.mean():.3f}|hre={h.mean():.3f}", flush=True)
    for T, RK in ((.55, 5), (.54, 4), (.56, 5), (.55, 4)):
        for sp in STRUCTS:
            for ns in (3,):
                res = {}
                for pf in (None, "old", "new"):
                    sl = build_multi([cfg9(sp[0], sp[1], T, RK, ns, pf)], {"indep": True}); x, n = xn9(sl, ns); res[pf or "all"] = (x, n)
                    summ(x, n, f"{sname(sp)} T{T} RK{RK} x{ns} book={pf or 'all'}", "newpROI")
                ad = ADAYS(); da = np.array(ad)
                for pf in ("old", "new"):
                    xa, na = res["all"]; xb, nb_ = res[pf]; k = len(da); idx = RNG.integers(0, k, (2000, k))
                    diff = 100 * xa[idx].sum(1) / np.maximum(na[idx].sum(1), 1e-9) - 100 * xb[idx].sum(1) / np.maximum(nb_[idx].sum(1), 1e-9)
                    print(f"R9|newpPAIRED|{sname(sp)} T{T} RK{RK}|all minus {pf} ROI diff mean={diff.mean():+.1f} CI90[{np.percentile(diff,5):+.1f},{np.percentile(diff,95):+.1f}]", flush=True)
    # qualified new-prop legs (pool, rank<=RK) standalone leg win rate vs 5F breakeven .543 / 3P breakeven
    for T, RK in ((.55, 5), (.54, 4)):
        pl = pool("prizepicks", "ev", T, RK, None, "all", "all", None)[0]
        for cls in ("old", "new"):
            Lg = [l for d, L in pl.items() if d <= UW and not (PLAYOFF_LO <= d <= PLAYOFF_HI) for l in L if (op.get(l["prop"], (0, 0, True))[2] == (cls == "old"))]
            if not Lg: print(f"R9|newpleg|T{T} RK{RK} {cls}|no qualified legs", flush=True); continue
            w = np.array([l["won"] for l in Lg]); h = np.array([l["hre"] for l in Lg]); dd = np.array([l["d"] >= S2 for l in Lg])
            dayk = collections.defaultdict(list)
            for l in Lg: dayk[l["d"]].append(l["won"])
            dk = list(dayk.values()); bs = []
            for _ in range(1500):
                ix = RNG.integers(0, len(dk), len(dk)); a = sum(sum(dk[i]) for i in ix); b = sum(len(dk[i]) for i in ix); bs.append(a / b)
            pc = collections.Counter(l["prop"] for l in Lg).most_common(6)
            print(f"R9|newpleg|T{T} RK{RK} {cls}|qualified legs={len(Lg)} days={len(dk)}|win={w.mean():.3f} CI90[{np.percentile(bs,5):.3f},{np.percentile(bs,95):.3f}]|mean hre={h.mean():.3f}|H1 win={w[~dd].mean() if (~dd).any() else float('nan'):.3f} (n{int((~dd).sum())}) H2 win={w[dd].mean() if dd.any() else float('nan'):.3f} (n{int(dd.sum())})|5F breakeven .543|top={pc}", flush=True)
    # qualification months per new prop (any bucket qualified at T.55 RK5)
    for T, RK in ((.55, 5), (.54, 4)):
        for (y, m) in [(2026, 10), (2026, 11), (2026, 12)]:
            q = qbuckets("prizepicks", "ev", T, RK, D(f"{y}-{m:02d}-01"), "all", None)
            newq = sorted({(b[1], b[0]) for b in q if not op.get(b[1], (0, 0, True))[2]}); oldq = sorted({(b[1], b[0]) for b in q if op.get(b[1], (0, 0, True))[2]})
            print(f"R9|newpqual|T{T} RK{RK} {y}-{m:02d}|buckets qualified={len(q)} new-prop buckets={len(newq)} {newq[:14]} old-prop buckets={len(oldq)}", flush=True)
def mcport(x, H=100, S=3000, B=5):
    """block bootstrap on BET days only: p95 DD, p95 drought (days below high-water mark), p95 losing-day run, P(H-day sum<0), median sum."""
    n = len(x); nb = -(-H // B); st = RNG.integers(0, n - B + 1, (S, nb)); ix = (st[:, :, None] + np.arange(B)[None, None, :]).reshape(S, -1)[:, :H]; v = x[ix]; cs = np.cumsum(v, 1)
    hw = np.maximum.accumulate(np.maximum(cs, 0), 1); dd = (hw - cs).max(1); below = (cs < hw - 1e-9).astype(int)
    dr = np.zeros(S); cur = np.zeros(S); rn = np.zeros(S); cr = np.zeros(S)
    for j in range(H):
        cur = np.where(below[:, j] == 1, cur + 1, 0); dr = np.maximum(dr, cur); cr = np.where(v[:, j] < 0, cr + 1, 0); rn = np.maximum(rn, cr)
    return dict(dd=np.percentile(dd, 95), dr=np.percentile(dr, 95), run=np.percentile(rn, 95), pneg=(cs[:, -1] < 0).mean(), med=np.median(cs[:, -1]))
def run_port():
    build_series(None, "PP", STRUCTS, ""); build_series("old", "PP", [(5, 0), (5, 1), (3, 1), (4, 0)], "OLD")
    ad = ADAYS(); da = np.array(ad); ho = (da >= HO0) & (da <= HO1)
    def comp(book, sts, rule="plateau", nsf=3):
        tg = "" if book == "all" else "OLD"; X = np.zeros(len(ad)); N = np.zeros(len(ad))
        for sn_ in sts:
            x, n, _ = nested(tg, [sn_], nsf, rule, True); X += x; N += n
        return X, N
    def insample(book, sts):
        tg = "" if book == "all" else "OLD"; fx = {"PP5F": (.55, 5, 3), "PP5P": (.55, 5, 3), "PP3P": (.56, 5, 3), "PP4F": (.57, 3, 3)}; X = np.zeros(len(ad)); N = np.zeros(len(ad))
        for sn_ in sts: x, n = SER9[(tg, sn_) + fx[sn_]]; X += x; N += n
        return X, N
    tm = np.zeros(len(ad), bool)
    for m, s0 in month_list(): tm |= np.array([(d.year, d.month) == m for d in ad])
    PORTS = {"A all 5F": [("all", ["PP5F"])], "B old 5F": [("old", ["PP5F"])], "C all 5F+5P": [("all", ["PP5F", "PP5P"])], "D all 5F+3P+4F": [("all", ["PP5F", "PP3P", "PP4F"])],
             "E two-book 5F all+old": [("all", ["PP5F"]), ("old", ["PP5F"])], "F old 5F+5P+3P": [("old", ["PP5F", "PP5P", "PP3P"])], "G all 5F+5P+3P": [("all", ["PP5F", "PP5P", "PP3P"])],
             "H two-book 5F+5P+3P all+old": [("all", ["PP5F", "PP5P", "PP3P"]), ("old", ["PP5F", "PP5P", "PP3P"])], "I all 3P+4F": [("all", ["PP3P", "PP4F"])], "J old 5F+3P": [("old", ["PP5F", "PP3P"])]}
    print("R9|portHEAD|name|nested ROI[CI]|in-sample ROI (frozen r8 cells, test days)|H1(25/26)|H2(26/27)|HO|lose|run|DD1u|spd|then stake table", flush=True)
    for nm, parts in PORTS.items():
        X = np.zeros(len(ad)); N = np.zeros(len(ad)); Xi = np.zeros(len(ad)); Ni = np.zeros(len(ad))
        for book, sts in parts:
            x, n = comp(book, sts); X += x; N += n; xi, ni = insample(book, sts); Xi += np.where(tm, xi, 0); Ni += np.where(tm, ni, 0)
        o = summ(X, N, f"{nm} NESTED(plateau, abstain)", "port"); oi = fst(Xi, Ni, ad)
        if not o: continue
        print(f"R9|portins|{nm}|in-sample frozen cells on test days ROI={roi_of(Xi,Ni):+.1f} (H1 {roi_of(Xi,Ni,da<S2):+.1f} H2 {roi_of(Xi,Ni,da>=S2):+.1f}) lose={oi['lose']:.0f} run={oi['run']} DD1u={oi['dd']:.1f}", flush=True)
        m = N > 0; xb = X[m] / 1.0
        for stk in (0.1, 0.2, 0.3):
            r = mcport(xb * stk); ri = mcport((Xi[Ni > 0]) * stk) if (Ni > 0).sum() > 10 else None
            print(f"R9|portstake|{nm}|stake={stk}u|NESTED p95DD={r['dd']:.1f}u drought p95={r['dr']:.0f}d losing-run p95={r['run']:.0f}d P(100d<0)={100*r['pneg']:.0f}% median100d={r['med']:+.1f}u|in-sample p95DD={ri['dd'] if ri else float('nan'):.1f}u", flush=True)
if MODE == "nest": run_nest()
elif MODE == "newp": run_newp()
elif MODE == "port": run_port()
elif MODE == "r9all": run_nest(); run_newp(); run_port()
