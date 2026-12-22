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
    if base in ("prizepicks", "underdog", "sleeper", "fliff"):
        mx = max(r[0] for r in rows)
        lv = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), score_roi, roi_floor, line from nba_research.legs_graded_live
          where app=%s and game_date>%s and game_date<=date '2026-12-21' and hit_rate_est is not null and won is not null and coalesce(voided,false)=false and coalesce(is_playoff,false)=false and mult is not null and score_roi is not null and roi_floor is not null
          order by game_date, player_id, prop, side, line_type, line""", (base, mx)).fetchall()
        print(f"R10|LIVEUNION {base}: legs_graded to {mx}, live graded rows added {len(lv)}", flush=True); rows = list(rows) + list(lv)
        if pfx and base == "prizepicks":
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
        if s_.startswith("R10|"):
            if _wcx[0] is None:
                _wcx[0] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
                _wcx[0].execute("create table if not exists nba_research.x_comp10_lines (run text, seq int, line text, ts timestamptz default now())")
            _seq[0] += 1; _wcx[0].execute("insert into nba_research.x_comp10_lines(run,seq,line) values (%s,%s,%s)", (_RUNTAG, _seq[0], s_))
    except Exception as e_: _P0("dbfail", e_)
# ======================= ROUND 10 (composition researcher): UD composition by pool depth, Sleeper/Fliff scale grid, correlation + decorrelated composition =======================
# MODE ud | sf | corr.  PRE-REGISTRATION (written before runs): void 3.5%/leg exact expectation, playoffs skipped (04-13..09-30), 1u/slip, walk-forward qualification (r4-r9 pool()),
# UD = builder universe C (qualify all, pool placeable 'pl', 3 worlds scale 1, flags real from 2026-10-20), PP regular only; history extended to 2026-12-21 (live union for all apps).
# Nested rule: groups of pool depth; choose composition on days strictly before each test month (>=40 prior bet days in 2026), abstain if prior ROI<=0, fallback none.
# Placebo = 3000 random composition per (month, group). Paired day-bootstrap CIs (2000). Share rule: <=1 shared player between slips (2+ shared forbidden).
UW = D("2026-12-21"); PLAYOFF_LO = D("2026-04-13"); PLAYOFF_HI = D("2026-09-30")
QUICK = os.environ.get("QUICK", "0") == "1"
_AD10 = []
def AD10():
    if _AD10: return _AD10
    ds = set()
    for a in ("underdog", "prizepicks"):
        for l in getlegs(a, "ev", "all", None)[0]:
            if D("2026-01-01") <= l["d"] <= UW and l["team"] is not None and not (PLAYOFF_LO <= l["d"] <= PLAYOFF_HI): ds.add(l["d"])
    _AD10.extend(sorted(ds)); print(f"R10|AD10 n={len(_AD10)} first={_AD10[0]} last={_AD10[-1]}", flush=True); return _AD10
def xd(sl, ad=None, nsmax=None):
    ad = ad or AD10(); di = {d: i for i, d in enumerate(ad)}; x = np.zeros(len(ad)); n = np.zeros(len(ad))
    for s in sl:
        if nsmax is not None and s["idx"] >= nsmax: continue
        i = di.get(s["d"])
        if i is None: continue
        x[i] += vfn(s); n[i] += 1
    return x, n
def month_list10():
    ad = AD10(); out = []
    for m in sorted({(d.year, d.month) for d in ad}):
        s0 = D(f"{m[0]}-{m[1]:02d}-01")
        if sum(1 for d in ad if d < s0) >= 40: out.append((m, s0))
    return out
def roi10(x, n, mask=None):
    if mask is None: mask = np.ones(len(x), bool)
    nn = n[mask].sum(); return 100 * x[mask].sum() / nn if nn > 0 else float("nan")
def boot10(x, n, B=2000):
    m = n > 0; xs, ns_ = x[m], n[m]; k = len(xs)
    if k < 5: return (float("nan"), float("nan"))
    idx = RNG.integers(0, k, (B, k)); r = 100 * xs[idx].sum(1) / np.maximum(ns_[idx].sum(1), 1e-9); return np.percentile(r, [5, 95])
def S10(lab, x, n, tag="s", ad=None, extra=""):
    ad = ad or AD10(); o = fst(x, n, ad)
    if not o: print(f"R10|{tag}|{lab}|too few days", flush=True); return None
    lo, hi = boot10(x, n); print(f"R10|{tag}|{lab}|days={o['days']}|slips={n.sum():.0f}|spd={o['spd']:.2f}|roi={o['roi']:+.1f}[{lo:+.0f},{hi:+.0f}]|H1={o['r1']:+.1f}|H2={o['r2']:+.1f}|lose={o['lose']:.0f}|run={o['run']}|DD1u={o['dd']:.1f}|dr={o['dr']}|U={o['U']:+.1f}{extra}", flush=True); return o
def pd10(xa, na, xb, nb, B=2000):
    """paired per-day difference of profit per slip-equivalent: compares totals per day (same stake basis not equal) -> uses profit units/day"""
    d = xa - xb; k = len(d); idx = RNG.integers(0, k, (B, k)); m = d[idx].mean(1); lo, hi = np.percentile(m, [5, 95]); return d.mean(), lo, hi

# ---------------- MODE ud ----------------
GROUPS = [("<=6", 0, 6), ("7-8", 7, 8), ("9-11", 9, 11), ("12-17", 12, 17), ("18+", 18, 999)]
def grp(dep):
    for g, a, b in GROUPS:
        if a <= dep <= b: return g
    return "<=6"
CELL_UD = [(.545, 3), (.545, 5), (.55, 5), (.54, 4)] if not QUICK else [(.545, 5)]
COMPS = {"2S4": [(2, 4)], "2S6": [(2, 6)], "2S8": [(2, 8)], "3F2": [(3, 2)], "3F3": [(3, 3)], "3F4": [(3, 4)], "4F2": [(4, 2)], "4F3": [(4, 3)], "5F1": [(5, 1)], "5F2": [(5, 2)], "6F1": [(6, 1)], "6F2": [(6, 2)],
         "4F2+2S3": [(4, 2), (2, 3)], "4F1+2S4": [(4, 1), (2, 4)], "3F2+2S3": [(3, 2), (2, 3)], "2S4+4F2": [(2, 4), (4, 2)], "2S3+3F2": [(2, 3), (3, 2)], "5F1+2S4": [(5, 1), (2, 4)], "2S6+4F1": [(2, 6), (4, 1)], "4F1+3F1+2S3": [(4, 1), (3, 1), (2, 3)]}
if QUICK: COMPS = {k: v for k, v in COMPS.items() if k in ("2S6", "4F3", "4F2+2S3", "3F3")}
CAPS = {"2S": (2, 14), "3F": (3, 9), "4F": (4, 7), "5F": (5, 5), "6F": (6, 4)}
def ud_cfgs(poolday, comp, share=1, lts=None):
    return [dict(name=f"c{i}", pool=poolday, size=sz, ns=ns, price="UD", R={"sk": "ev", "share": share}, kind="UD", stake=1.0) for i, (sz, ns) in enumerate(comp)]
def share_viol(sl):
    byd = collections.defaultdict(list)
    for s in sl: byd[s["d"]].append({l["pid"] for l in s["legs"]})
    v = 0; mx = 0
    for d, L in byd.items():
        for i in range(len(L)):
            for j in range(i + 1, len(L)):
                k = len(L[i] & L[j]); mx = max(mx, k); v += (k >= 2)
    return v, mx
def run_ud():
    ad = AD10(); nd = len(ad); da = np.array(ad); RES = {}; DEP = {}; CAP = {}; VIOL = collections.Counter(); MAXSH = collections.Counter()
    for wk in worlds(1):
        for (T, RK) in CELL_UD:
            pdy = pool("underdog", "ev", T, RK, None, "all", "pl", wk)[0]
            dep = np.zeros(nd)
            for i, d in enumerate(ad): dep[i] = len({c["pid"] for c in pdy.get(d, [])})
            DEP.setdefault((T, RK), []).append(dep)
            for nm, comp in COMPS.items():
                sl = build_multi(ud_cfgs(pdy, comp, 1)); x, n = xd(sl, ad); RES.setdefault((T, RK, nm), []).append((x, n))
                if nm in ("2S6", "4F3", "4F2+2S3") and wk[1] == 0:
                    v, mx = share_viol(sl); VIOL[(T, RK, nm)] += v; MAXSH[(T, RK, nm)] = max(MAXSH[(T, RK, nm)], mx)
            if wk[1] == 0:
                for sh_ in (1, 0):
                    for k, (sz, ns) in CAPS.items():
                        sl = build_multi(ud_cfgs(pdy, [(sz, ns)], sh_)); cnt = np.zeros(nd); di = {d: i for i, d in enumerate(ad)}
                        for s in sl:
                            if s["d"] in di: cnt[di[s["d"]]] += 1
                        CAP[(T, RK, sh_, k)] = cnt
                        v, mx = share_viol(sl); VIOL[(T, RK, "cap", sh_, k)] += v; MAXSH[(T, RK, "cap", sh_, k)] = max(MAXSH[(T, RK, "cap", sh_, k)], mx)
        free_world(wk)
    v1 = sum(v for k, v in VIOL.items() if (len(k) == 3) or (k[3] == 1)); m1 = max([v for k, v in MAXSH.items() if (len(k) == 3) or (k[3] == 1)] or [0]); v0 = sum(v for k, v in VIOL.items() if len(k) == 5 and k[3] == 0); m0 = max([v for k, v in MAXSH.items() if len(k) == 5 and k[3] == 0] or [0])
    print(f"R10|ud|share check: share<=1 builds: slip pairs sharing >=2 players = {v1}, max shared = {m1}; share=0 builds: pairs >=2 = {v0}, max shared = {m0}", flush=True)
    AVG = {k: (np.mean([a for a, b in v], 0), np.mean([b for a, b in v], 0)) for k, v in RES.items()}
    DEPM = {k: np.mean(v, 0) for k, v in DEP.items()}
    for (T, RK), dep in DEPM.items():
        has = dep > 0
        print(f"R10|udpool|T{T} RK{RK}|days with pool={int(has.sum())}|distinct players/day mean={dep[has].mean():.1f} median={np.median(dep[has]):.1f}|share of days by group " + " ".join(f"{g}:{100*np.mean([grp(round(v))==g for v in dep[has]]):.0f}%" for g, _, _ in GROUPS) + f"|H1 mean {dep[has&(da<S2)].mean():.1f} H2 mean {dep[has&(da>=S2)].mean():.1f}", flush=True)
        # capacity: slips/day (max feasible under share<=1 and share=0) by depth group
        for sh_ in (1, 0):
            for k in CAPS:
                cnt = CAP[(T, RK, sh_, k)]
                print(f"R10|udcap|T{T} RK{RK} share<={sh_}|{k} max slips/day by depth: " + " ".join(f"{g}:{cnt[has&np.array([grp(round(v))==g for v in dep])].mean() if (has&np.array([grp(round(v))==g for v in dep])).any() else float('nan'):.2f}" for g, _, _ in GROUPS), flush=True)
    # per-composition by group
    for (T, RK) in CELL_UD:
        dep = DEPM[(T, RK)]; gi = {g: np.array([(v > 0 and grp(round(v)) == g) for v in dep]) for g, _, _ in GROUPS}
        print(f"R10|udgroups|T{T} RK{RK}|days per group " + " ".join(f"{g}:{int(gi[g].sum())}" for g in gi), flush=True)
        for nm in COMPS:
            x, n = AVG[(T, RK, nm)]; row = []
            for g in gi:
                m = gi[g]; row.append(f"{g}:{roi10(x,n,m):+.1f}({n[m].sum()/max(m.sum(),1):.1f}/d)" if n[m].sum() > 0 else f"{g}:na")
            S10(f"T{T} RK{RK} {nm}", x, n, "udcomp", ad, "|byGroup " + " ".join(row))
    # nested composition-by-depth policy
    ML = month_list10(); tm = np.zeros(nd, bool)
    for m, s0 in ML: tm |= np.array([(d.year, d.month) == m for d in ad])
    print(f"R10|udnest|test months={[m for m,_ in ML]} test days={int(tm.sum())} compositions={len(COMPS)} groups={len(GROUPS)} cells={len(CELL_UD)}", flush=True)
    for (T, RK) in CELL_UD:
        dep = DEPM[(T, RK)]; G = [grp(round(v)) if v > 0 else None for v in dep]
        keys = list(COMPS)
        def pol(rule):
            x = np.zeros(nd); n = np.zeros(nd); ch = []
            for m, s0 in ML:
                k0 = sum(1 for d in ad if d < s0); idxm = [i for i, d in enumerate(ad) if (d.year, d.month) == m]
                for g, _, _ in GROUPS:
                    pri = [i for i in range(k0) if G[i] == g]; best = None; bs = -1e9
                    for nm in keys:
                        xx, nn = AVG[(T, RK, nm)]
                        sn = nn[pri].sum()
                        if sn < 60: continue
                        sc = xx[pri].sum() / sn
                        if rule == "plateau":  # shrink toward the all-group prior ROI of the same composition
                            allp = list(range(k0)); sa = nn[allp].sum(); sc = (xx[pri].sum() + 40 * (xx[allp].sum() / max(sa, 1))) / (sn + 40)
                        if sc > bs: bs, best = sc, nm
                    if best is None or bs <= 0: ch.append((m, g, None, bs)); continue
                    ch.append((m, g, best, bs)); xx, nn = AVG[(T, RK, best)]
                    for i in idxm:
                        if G[i] == g: x[i] = xx[i]; n[i] = nn[i]
            return x, n, ch
        for rule in ("best", "plateau"):
            x, n, ch = pol(rule); o = S10(f"T{T} RK{RK} NESTED {rule} (test days only)", x, n, "udnest", ad)
            if o:
                tmx = tm & (n > 0)
                allc = [(nm, roi10(*AVG[(T, RK, nm)], tm)) for nm in keys]; mean_all = np.mean([r for _, r in allc if not np.isnan(r)]); bestc = max(allc, key=lambda z: z[1])
                f2 = roi10(*AVG[(T, RK, "2S6")], tm); f4 = roi10(*AVG[(T, RK, "4F3")], tm) if (T, RK, "4F3") in AVG else float("nan")
                # placebo: random composition per (month, group)
                pl = []
                for _ in range(2000):
                    sx = sn_ = 0.0
                    for m, s0 in ML:
                        idxm = [i for i, d in enumerate(ad) if (d.year, d.month) == m]
                        for g, _, _ in GROUPS:
                            ii = [i for i in idxm if G[i] == g]
                            if not ii: continue
                            nm = keys[RNG.integers(len(keys))]; xx, nn = AVG[(T, RK, nm)]; sx += xx[ii].sum(); sn_ += nn[ii].sum()
                    pl.append(100 * sx / max(sn_, 1e-9))
                pl = np.array(pl); r = roi10(x, n)
                print(f"R10|udnestref|T{T} RK{RK} {rule}|nested ROI={r:+.1f}|test-day refs: all-composition mean={mean_all:+.1f} best hindsight {bestc[0]}={bestc[1]:+.1f} 2S6={f2:+.1f} 4F3={f4:+.1f}|placebo mean={pl.mean():+.1f} sd={pl.std():.1f} P(placebo>=nested)={np.mean(pl>=r):.2f}", flush=True)
                print("R10|udnestch|T%s RK%s %s|" % (T, RK, rule) + "; ".join(f"{m[0]}-{m[1]:02d} {g}:{c if c else 'ABSTAIN'}" for m, g, c, b in ch), flush=True)
    # fixed-composition summary (best of table in-sample, with CI vs 2S6) on all days
    for (T, RK) in CELL_UD:
        xb, nb = AVG[(T, RK, "2S6")]
        for nm in ("4F3", "4F2+2S3", "3F3", "2S8"):
            if (T, RK, nm) in AVG:
                xa, na = AVG[(T, RK, nm)]; d, lo, hi = pd10(xa, na, xb, nb); print(f"R10|udpaired|T{T} RK{RK} {nm} minus 2S6|mean units/day diff {d:+.3f} [{lo:+.3f},{hi:+.3f}]|roi {roi10(xa,na):+.1f} vs {roi10(xb,nb):+.1f}", flush=True)

# ---------------- MODE sf ----------------
SCS = [.7, .8, .9, 1.0, 1.1]
def pool_derived(app, T, RK):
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
def run_sf():
    print(f"R10|sf|FLAT={int(FLAT)} (1 = near-even legs mm in [.93,1.07] flat PP-table payout; 0 = SM: PP table x prod leg multipliers); scales {SCS}; history to {UW}", flush=True)
    DAYS = {}
    for app in ("sleeper", "fliff"):
        L = getlegs(app, "ev", "all", None)[0]; DAYS[app] = sorted({l["d"] for l in L if l["team"] is not None and l["d"] <= UW}); print(f"R10|sf|{app} days={len(DAYS[app])} first={DAYS[app][0]} last={DAYS[app][-1]}", flush=True)
    TS = [.52, .54, .56, .58] if not QUICK else [.54]; RKS = [3, 4, 5, 6] if not QUICK else [4]
    STRUCT = [(3, 0), (4, 0), (5, 0), (6, 0), (3, 1), (4, 1)]
    RES = {}; PLC = {}
    def evalcell(app, method, size, power, T, RK, sk):
        pl = pool(app, "ev", T, RK, None, "all", "all", None)[0] if method == "native" else pool_derived(app, T, RK)[0]
        if sk == "rnd":
            for d, L in pl.items():
                for l in L:
                    if "rnd" not in l: l["rnd"] = float(RNG.random())
        cfg = dict(name="x", pool=pl, size=size, ns=6, price=("PP" if FLAT else "SM"), R={"sk": sk, **({"power": 1} if power else {})}, kind="PP")
        sl = [s for s in build_multi([cfg], {"indep": True}) if s["d"] <= UW]; out = {}
        ds = DAYS[app]; half = ds[len(ds) // 2]
        for ns in (2, 3, 4, 6):
            sub = [s for s in sl if s["idx"] < ns]
            if not sub: continue
            A, Rf, N = sday(sub, ds); m = N > 0
            if m.sum() < 10: continue
            row = {}
            for sc in SCS:
                x = sc * A + Rf - N; o = fst(x, N, ds)
                if not o: break
                dd = np.array(ds); e = (dd < half) & m; l_ = (dd >= half) & m
                row[sc] = (o["roi"], o["lose"], o["run"], o["dd"], 100 * x[e].sum() / max(N[e].sum(), 1e-9), 100 * x[l_].sum() / max(N[l_].sum(), 1e-9))
            if len(row) < len(SCS): continue
            be = (N.sum() - Rf.sum()) / (A.sum() + 1e-9)
            out[ns] = (row, be, fst(1.0 * A + Rf - N, N, ds), (A, Rf, N))
        return out
    for app in ("sleeper", "fliff"):
        for method in ("native", "derived"):
            for size, power in STRUCT:
                for T in TS:
                    for RK in RKS:
                        for ns, (row, be, o1, _) in evalcell(app, method, size, power, T, RK, "ev").items():
                            RES[(app, method, size, power, T, RK, ns)] = (row, be, o1)
                            print(f"R10|sfcell|{app} {method} {size}{'P' if power else 'F'} T{T} RK{RK} x{ns}|days={o1['days']}|spd={o1['spd']:.2f}|roi@scale " + " ".join(f"{sc}:{row[sc][0]:+.1f}" for sc in SCS) + f"|be={be:.3f}|early/late@0.9={row[.9][4]:+.0f}/{row[.9][5]:+.0f}|lose@.9={row[.9][1]:.0f}|run={row[.9][2]}|DD@.9={row[.9][3]:.1f}", flush=True)
    # placebo: random order in the same qualified pool (3 draws)
    for rep in range(3):
        for app in ("sleeper", "fliff"):
            for method in ("native", "derived"):
                for size, power in STRUCT:
                    for T in TS:
                        for RK in RKS:
                            for ns, (row, be, o1, _) in evalcell(app, method, size, power, T, RK, "rnd").items():
                                PLC.setdefault((app, method, size, power, T, RK, ns), []).append(row)
    print("R10|sfsum|app method|cells|ROI>0@0.9 real|ROI>0@0.9 placebo mean|ROI>0@0.8 real|placebo|ROI>0@0.9 in BOTH halves real|placebo|mean ROI@0.9 real|placebo", flush=True)
    for app in ("sleeper", "fliff"):
        for method in ("native", "derived"):
            C = [(k, v) for k, v in RES.items() if k[0] == app and k[1] == method]
            if not C: continue
            def cnt(f): return sum(1 for k, v in C if f(v[0]))
            pc = [(k, PLC[k]) for k, v in C if k in PLC]
            def pcnt(f): return np.mean([sum(1 for k, rr in pc if f(rr[r])) for r in range(3)]) if pc else float("nan")
            both = lambda r: r[.9][4] > 0 and r[.9][5] > 0
            print(f"R10|sfsum|{app} {method}|cells={len(C)}|{cnt(lambda r:r[.9][0]>0)}|{pcnt(lambda r:r[.9][0]>0):.1f}|{cnt(lambda r:r[.8][0]>0)}|{pcnt(lambda r:r[.8][0]>0):.1f}|{cnt(both)}|{pcnt(both):.1f}|{np.mean([v[0][.9][0] for k,v in C]):+.1f}|{np.mean([np.mean([rr[r][.9][0] for r in range(3)]) for k,rr in pc]):+.1f}", flush=True)
    print("R10|sftop|sets positive at scale 0.9 AND 0.8 AND in both halves at 0.9 (ranked by ROI@0.9)", flush=True)
    for app in ("sleeper", "fliff"):
        for method in ("native", "derived"):
            C = [(k, v) for k, v in RES.items() if k[0] == app and k[1] == method and v[0][.8][0] > 0 and v[0][.9][4] > 0 and v[0][.9][5] > 0 and v[2]["days"] >= 20]
            for k, v in sorted(C, key=lambda z: -z[1][0][.9][0])[:8]:
                print(f"R10|sftop|{app} {method} {k[2]}{'P' if k[3] else 'F'} T{k[4]} RK{k[5]} x{k[6]}|spd={v[2]['spd']:.2f}|days={v[2]['days']}|" + " ".join(f"{sc}:{v[0][sc][0]:+.1f}" for sc in SCS) + f"|be={v[1]:.3f}|early/late@.9={v[0][.9][4]:+.0f}/{v[0][.9][5]:+.0f}|lose={v[0][.9][1]:.0f}|run={v[0][.9][2]}|DD@.9={v[0][.9][3]:.1f}|placebo ROI@.9 mean={np.mean([rr[.9][0] for rr in PLC.get(k,[v[0]])]):+.1f}", flush=True)
    for app in ("sleeper", "fliff"):
        for method in ("native", "derived"):
            for size, power in STRUCT:
                C = [v for k, v in RES.items() if k[0] == app and k[1] == method and k[2] == size and k[3] == power]
                if C: print(f"R10|sfstruct|{app} {method} {size}{'P' if power else 'F'}|cells={len(C)}|mean ROI by scale " + " ".join(f"{sc}:{np.mean([v[0][sc][0] for v in C]):+.1f}" for sc in SCS) + f"|%cells>0@.9={100*np.mean([v[0][.9][0]>0 for v in C]):.0f}|mean be={np.mean([v[1] for v in C]):.3f}", flush=True)

# ---------------- MODE corr ----------------
def pair_types(a, b):
    t = []
    if a["game"] is not None and a["game"] == b["game"]: t.append("sgTeam" if a["team"] == b["team"] else "sgOpp")
    else: t.append("xgame")
    t.append({"uu": "UU", "oo": "OO"}.get(a["side"][0] + b["side"][0] if False else (a["side"][:1] + b["side"][:1]).lower() * 1, "UO") if False else (("UU" if a["side"] == "under" and b["side"] == "under" else ("OO" if a["side"] == "over" and b["side"] == "over" else "UO"))))
    t.append("famS" if fam(a["prop"]) == fam(b["prop"]) else "famD"); t.append("propS" if a["prop"] == b["prop"] else "propD")
    la, lb = a["b"][2], b["b"][2]
    if la == lb == "regular": t.append("tRR")
    elif la == lb: t.append("tSame_" + la[:3])
    else: t.append("tMix")
    return t
PT = ["all", "sgTeam", "sgOpp", "xgame", "UU", "OO", "UO", "famS", "famD", "propS", "propD", "tRR", "tSame_low", "tSame_hig", "tMix"]
def pair_corr(poolday, label, ad):
    di = {d: i for i, d in enumerate(ad)}; S = np.zeros((len(ad), len(PT))); C = np.zeros((len(ad), len(PT)))
    for d, L in poolday.items():
        if d not in di: continue
        seen = set(); U = []
        for c in sorted(L, key=lambda x: (-x["ev"], x["pid"])):
            if c["pid"] in seen: continue
            seen.add(c["pid"]); U.append(c)
        z = [(c["won"] - c["hre"]) / math.sqrt(max(c["hre"] * (1 - c["hre"]), 1e-6)) for c in U]; i = di[d]
        for a in range(len(U)):
            for b in range(a + 1, len(U)):
                p = z[a] * z[b]
                for t in ["all"] + pair_types(U[a], U[b]):
                    j = PT.index(t); S[i, j] += p; C[i, j] += 1
    m = C[:, 0] > 0; Sm, Cm = S[m], C[m]; k = len(Sm); idx = RNG.integers(0, k, (1500, k)); parts = []
    for j, t in enumerate(PT):
        if Cm[:, j].sum() < 30: continue
        r = Sm[:, j].sum() / Cm[:, j].sum(); bs = Sm[idx][:, :, j].sum(1) / np.maximum(Cm[idx][:, :, j].sum(1), 1); lo, hi = np.percentile(bs, [5, 95])
        parts.append(f"{t}:{r:+.3f}[{lo:+.3f},{hi:+.3f}](n{int(Cm[:, j].sum())})")
    print(f"R10|corr|{label}|days={int(m.sum())}|" + " ".join(parts), flush=True)
def slipstats(sl, ad, lab, base=None):
    """returns daily x,n; reports slip-level variance inflation (realised var of hits-sum(hre) / sum var), daily var ratio"""
    x, n = xd(sl, ad)
    res = []; tv = 0.0; dv = collections.defaultdict(lambda: [0.0, 0.0])
    for s in sl:
        h = sum(l["won"] for l in s["legs"]); mu = sum(l["hre"] for l in s["legs"]); v = sum(l["hre"] * (1 - l["hre"]) for l in s["legs"]); res.append(h - mu); tv += v
    res = np.array(res); vif = float(((res - 0) ** 2).sum() / tv) if tv else float("nan")
    return x, n, vif
def dailysd(x, n): m = n > 0; return float(np.std(x[m])), float(np.mean(x[m])), float(np.sum(x[m]))
def run_corr():
    ad = AD10(); nd = len(ad)
    # A. pair correlation matrices, extended history
    PPC = [(.55, 5), (.54, 4), (.56, 5)]; UDC = [(.545, 3), (.545, 5), (.55, 5)]
    for T, RK in PPC: pair_corr(pool("prizepicks", "ev", T, RK, None, "all", "all", None)[0], f"PP regular T{T} RK{RK} (qualified pool, to 12-21)", ad)
    pair_corr(pool("prizepicks", "ev", .52, 6, None, "all", "all", None)[0], "PP regular T.52 RK6 (wide pool)", ad)
    for T, RK in UDC:
        wk = (1, 0); pair_corr(pool("underdog", "ev", T, RK, None, "all", "pl", wk)[0], f"UD placeable T{T} RK{RK} world0 (qualified pool, to 12-21)", ad); free_world(wk)
    wk = (1, 0); pair_corr(pool("underdog", "ev", .52, 6, None, "all", "pl", wk)[0], "UD placeable T.52 RK6 (wide pool) world0", ad); free_world(wk)
    # B. decorrelated composition at equal ROI (PP; UD with worlds)
    ppsets = [("PP5F .55/5 x3", 5, 0, .55, 5, 3), ("PP3P .56/5 x3", 3, 1, .56, 5, 3), ("PP5P .55/5 x3", 5, 1, .55, 5, 3), ("PP4F .55/5 x3", 4, 0, .55, 5, 3)]
    VAR = {"base": {}, "disjoint(share0)": {"share": 0}, "xg(1/game)": {"sgame": 1}, "famdiv": {"pref": "famdiv"}, "propdiv": {"pref": "propdiv"}, "sgOK-team2": {"teamcap": 2}, "xg+disjoint": {"sgame": 1, "share": 0}}
    def eqrep(setname, X):
        xb, nb = X["base"]; sdb, mb, ub = dailysd(xb, nb); roib = roi10(xb, nb)
        for vn, (x, n) in X.items():
            sd, mn, u = dailysd(x, n); roi = roi10(x, n); d, lo, hi = pd10(x, n, xb, nb)
            s_eq = (ub / u) if u > 0.3 * ub and u > 0 else float("nan"); o = fst(x, n, ad)
            sh_ = (mn / sd) if sd else float("nan")
            print(f"R10|decor|{setname}|{vn}|slips/day={n[n>0].mean():.2f}|roi={roi:+.1f}|dayU mean={mn:+.3f} sd={sd:.3f} Sharpe/day={sh_:+.3f}|lose={o['lose']:.0f}|run={o['run']}|DD1u={o['dd']:.1f}|at equal expected profit as base: stake x{s_eq:.2f} -> sd {sd*s_eq:.2f} DD {o['dd']*s_eq:.1f} (base sd {sdb:.2f} DD {fst(xb,nb,ad)['dd']:.1f})|paired dU/day vs base {d:+.3f}[{lo:+.3f},{hi:+.3f}]", flush=True)
    for nm, size, power, T, RK, ns in ppsets:
        X = {}; V = {}
        for vn, R in VAR.items():
            cfg = ppcfg(size, power, T, RK, ns, R=dict(R)); sl = build_multi2([cfg], {"indep": True}); X[vn] = xd(sl, ad)
            V[vn] = slipstats(sl, ad, vn)[2]
        eqrep(nm, X); print(f"R10|vif|{nm}|slip-level variance inflation (realised resid^2 / sum hre(1-hre)) " + " ".join(f"{k}:{v:.2f}" for k, v in V.items()), flush=True)
        # allocation order across slips (disjoint players): stack / round-robin / snake
        pdy = cfg["pool"]; AL = {}
        for mode in ("stack", "rr", "snake"):
            sl = []
            for d in sorted(pdy):
                seen = set(); L = []
                for c in sorted(pdy[d], key=lambda x: (-x["ev"], -x["hre"], x["pid"])):
                    if c["pid"] in seen: continue
                    seen.add(c["pid"]); L.append(c)
                k = min(ns, len(L) // size)
                if k == 0: continue
                L = L[:size * k]
                if mode == "stack": g = [L[j * size:(j + 1) * size] for j in range(k)]
                elif mode == "rr": g = [L[j::k] for j in range(k)]
                else:
                    g = [[] for _ in range(k)]
                    for i, c in enumerate(L):
                        r_, p_ = divmod(i, k); g[p_ if r_ % 2 == 0 else k - 1 - p_].append(c)
                for j, legs in enumerate(g): sl.append(dict(d=d, ci=0, idx=j, name="x", price="PP", size=size, flex=(size >= 3 and not power), legs=legs, stake=1.0, kind="PP"))
            AL[mode] = xd(sl, ad)
        eqrep(nm + " ALLOC", {"base" if k == "stack" else k: v for k, v in AL.items()})
    udsets = [("UD4F .545/3 x3", [(4, 3)], .545, 3), ("UD2S .545/5 x6", [(2, 6)], .545, 5), ("UD4F+2S .545/5", [(4, 2), (2, 3)], .545, 5)]
    for nm, comp, T, RK in udsets:
        XS = {}; VV = collections.defaultdict(list)
        for wk in worlds(1):
            pdy = pool("underdog", "ev", T, RK, None, "all", "pl", wk)[0]
            for vn, R in VAR.items():
                cfgs = [dict(name=f"c{i}", pool=pdy, size=sz, ns=k, price="UD", R={"sk": "ev", **R}, kind="UD", stake=1.0) for i, (sz, k) in enumerate(comp)]
                sl = build_multi2(cfgs, None); XS.setdefault(vn, []).append(xd(sl, ad)); VV[vn].append(slipstats(sl, ad, vn)[2])
            free_world(wk)
        X = {vn: (np.mean([a for a, b in v], 0), np.mean([b for a, b in v], 0)) for vn, v in XS.items()}
        eqrep(nm, X); print(f"R10|vif|{nm}|" + " ".join(f"{k}:{np.mean(v):.2f}" for k, v in VV.items()), flush=True)
    # C. tier mix: regular only vs regular+lower (UD) paired
    for nm, comp, T, RK in udsets[:2]:
        XT = {}
        for lts in ("R", "RL"):
            L_ = []
            for wk in worlds(1):
                pdy = pool("underdog:" + lts, "ev", T, RK, None, "all", "pl", wk)[0]
                cfgs = [dict(name=f"c{i}", pool=pdy, size=sz, ns=k, price="UD", R={"sk": "ev"}, kind="UD", stake=1.0) for i, (sz, k) in enumerate(comp)]
                L_.append(xd(build_multi(cfgs, None), ad)); free_world(wk)
            XT[lts] = (np.mean([a for a, b in L_], 0), np.mean([b for a, b in L_], 0))
        for lts, (x, n) in XT.items(): S10(f"{nm} tiers={lts}", x, n, "tiermix", ad)
        d, lo, hi = pd10(XT["RL"][0], XT["RL"][1], XT["R"][0], XT["R"][1]); print(f"R10|tiermix|{nm} RL minus R paired dU/day {d:+.3f}[{lo:+.3f},{hi:+.3f}]", flush=True)
    # D. slip-level mix classes on base builds (side / family / tier / same-game counts)
    def classify(sl, lab):
        cl = collections.defaultdict(list)
        for s in sl:
            L = s["legs"]; no = sum(1 for l in L if l["side"] == "over"); nf = len({fam(l["prop"]) for l in L}); nl = sum(1 for l in L if l["b"][2] != "regular")
            gs = collections.Counter(l["game"] for l in L); sg = sum(1 for g, c in gs.items() if c >= 2)
            for k, v in (("overs", min(no, 2)), ("fams", min(nf, 3)), ("lower", min(nl, 2)), ("sameGamePairs", min(sg, 2))): cl[(k, v)].append((s["d"], vfn(s), sum(l["won"] for l in L)))
        for k in sorted(cl):
            v = cl[k]
            if len(v) < 30: continue
            pr = np.array([a[1] for a in v]); dys = sorted({a[0] for a in v}); dm = {d: i for i, d in enumerate(dys)}; ds_ = np.zeros(len(dys)); dn = np.zeros(len(dys))
            for a in v: ds_[dm[a[0]]] += a[1]; dn[dm[a[0]]] += 1
            idx = RNG.integers(0, len(dys), (800, len(dys))); bs = 100 * ds_[idx].sum(1) / dn[idx].sum(1); lo, hi = np.percentile(bs, [5, 95])
            print(f"R10|mix|{lab}|{k[0]}={k[1]}|slips={len(v)}|roi={100*pr.mean():+.1f}[{lo:+.0f},{hi:+.0f}]|profit sd/slip={pr.std():.2f}|P(win any payout)={np.mean([a[2]>=len(sl[0]['legs'])-1 for a in v]):.2f}", flush=True)
    for nm, size, power, T, RK, ns in ppsets[:2]:
        classify(build_multi2([ppcfg(size, power, T, RK, ns)], {"indep": True}), nm)
    wk = (1, 0); pdy = pool("underdog", "ev", .545, 5, None, "all", "pl", wk)[0]
    classify(build_multi([dict(name="a", pool=pdy, size=2, ns=6, price="UD", R={"sk": "ev"}, kind="UD", stake=1.0)], None), "UD2S .545/5 x6 world0")
    classify(build_multi([dict(name="a", pool=pdy, size=4, ns=3, price="UD", R={"sk": "ev"}, kind="UD", stake=1.0)], None), "UD4F .545/5 x3 world0"); free_world(wk)
if MODE == "ud": run_ud()
elif MODE == "sf": run_sf()
elif MODE == "corr": run_corr()
elif MODE == "all10": run_ud(); run_corr()
