#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) composition round 5. Prints only. MODE g1 (gates), s2 (UD4 volume/slices/companions), p3 (portfolio/corr/frontier/MC).
MODE: t1 (bucket RANK key x fill SORT key grid inside roll qualification), t2 (exact live-builder simulation + void downgrade + neighbour grid),
t3 (soft dgame penalty UD4x6 + tertile stake), t4 (daily series of candidate components for correlation / portfolio work).
Pools: roll = expanding window, buckets re-qualified each month on data BEFORE the month (combined seasons), test 2026-01..;
rollboth = live-faithful: months >=2026-07 need v>=T in BOTH 25/26 block and 2026-27-to-date block (N2>=15); earlier months combined; std = in-sample both seasons.
Env: MODE RUNID PMS TS RKS STRS VP(void prob per leg, default .035)"""
import os, datetime as dt, collections, itertools, json
import numpy as np, psycopg
D = dt.date.fromisoformat
MODE = os.environ.get("MODE", "t1"); PMS = os.environ.get("PMS", "roll,rollboth").split(","); RUNID = os.environ.get("RUNID", "c4")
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
import re, unicodedata
def norm(n):
    n = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", n)
    return re.sub(r"[^a-z0-9]", "", n)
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
    FLG[(gd, norm(pl), bm, round(float(ln), 2))] = ("prediction" if pm_ else ("hide" if hd else ""), bool(hd))
FLAGDAYS = sorted({k[0] for k in FLG}); W0 = FLAGDAYS[0] if FLAGDAYS else BIG
def flagof(d, pid, prop, line):
    bm = PROP2MKT.get(prop)
    if bm is None or line is None: return (None, None)
    if d < W0: return (None, None)
    return FLG.get((d, norm(NAMES.get(pid)), bm, round(float(line), 2)), (None, None))
RAW = {}
def raw(app):
    if app in RAW: return RAW[app]
    prox = (app == "slx"); dbapp = "underdog" if (prox or app.startswith("underdog_")) else app
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), score_roi, roi_floor, line from nba_research.legs_graded
      where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null and score_roi is not null and roi_floor is not null""", (dbapp,)).fetchall()
    out = []
    for d, s, p, lt, w, mm, h, pid, sr, rf, ln in rows:
        if app in ('prizepicks', 'slx') and lt != 'regular': continue
        if app.startswith("underdog_rl") and lt not in ("regular", "lower_payout"): continue
        out.append((d, s.lower(), p, lt, float(w), float(mm) if (dbapp == 'underdog' and not prox) else 1.0, float(h), pid, float(sr), float(rf), float(ln) if ln is not None else None))
    RAW[app] = out; return out
KEYF = {"hre": lambda h, mm, sr, rf: h, "ev": lambda h, mm, sr, rf: h * mm, "sr": lambda h, mm, sr, rf: sr, "rf": lambda h, mm, sr, rf: rf}
DATA = {}
def getlegs(app, rkey):
    k = (app, rkey)
    if k in DATA: return DATA[k]
    kf = KEYF[rkey]; by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid, sr, rf, ln in raw(app): by[(d, s, p, lt)].append((kf(h, mm, sr, rf), h, w, mm, pid, sr, rf, ln))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: (-x[0], -x[1], x[4]))
        for i, (kv, h, w, mm, pid, sr, rf, ln) in enumerate(L[:7]):
            tg = tmm.get((pid, d))
            legs.append(dict(d=d, b=(s, p, lt), side=s, prop=p, line=ln, fl=(flagof(d, pid, p, ln)[0] if app.startswith("underdog") else None), fh=(flagof(d, pid, p, ln)[1] if app.startswith("underdog") else None), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, ev=h * mm, sr=sr, rf=rf, team=tg[0] if tg else None, game=tg[1] if tg else None))
    bym = collections.defaultdict(list)
    for l in legs: bym[(l["d"].year, l["d"].month)].append(l)
    DATA[k] = (legs, {}, bym); return DATA[k]
def cumwin(app, rkey, lo, hi, RK):
    L, cache, _ = getlegs(app, rkey); k = (lo, hi)
    if k not in cache:
        s = collections.defaultdict(lambda: [0, 0.0])
        for l in L:
            if app.endswith("x") and l["fl"] in ("prediction", "hide"): continue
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
def qbuckets(app, rkey, T, RK, pm, hi=None):
    q = {}
    if pm in ("pool", "poolnv"):
        c1 = cumwin(app, rkey, S1, min(hi, S2), RK); c2 = cumwin(app, rkey, S2, hi, RK) if hi > S2 else {}
        for k_ in set(c1) | set(c2):
            n1, s1 = c1.get(k_, (0, 0.0)); n2, s2 = c2.get(k_, (0, 0.0)); n = n1 + n2; sm = s1 + s2
            if n >= N1 and sm / n >= T and not (pm == "pool" and n2 >= N2 and s2 / n2 < T): q[k_[0]] = max(q.get(k_[0], 0), k_[1])
        return q
    if pm == "std" or (pm == "rollboth" and hi >= S2):
        c1 = cumwin(app, rkey, S1, S2, RK); c2 = cumwin(app, rkey, S2, BIG if pm == "std" else hi, RK)
        for (b, r), (n, sm) in c1.items():
            n2, s2 = c2.get((b, r), (0, 0))
            if n >= N1 and n2 >= N2 and sm / n >= T and s2 / n2 >= T: q[b] = max(q.get(b, 0), r)
        return q
    c = cumwin(app, rkey, S1, hi, RK)
    for (b, r), (n, sm) in c.items():
        if n >= N1 and sm / n >= T: q[b] = max(q.get(b, 0), r)
    return q
_PC = {}
def pool(app, rkey, T, RK, pm):
    k = (app, rkey, T, RK, pm)
    if k not in _PC:
        L, _, bym = getlegs(app, rkey); day = collections.defaultdict(list); nq = []
        def add(legs_, q):
            for l in legs_:
                if l["team"] is not None and l["b"] in q and l["rk"] <= q[l["b"]]: day[l["d"]].append(l)
        if pm == "std": q = qbuckets(app, rkey, T, RK, pm); nq.append(len(q)); add(L, q)
        else:
            for (y, m) in sorted(bym):
                lo = D(f"{y}-{m:02d}-01")
                if lo < D("2026-01-01"): continue
                q = qbuckets(app, rkey, T, RK, pm, lo); nq.append(len(q)); add(bym[(y, m)], q)
        _PC[k] = (day, nq)
    return _PC[k]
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
STK = {"UD": ("underdog", "UD"), "UR": ("underdog_rl", "UD"), "UX": ("underdog_x", "UD"), "URX": ("underdog_rlx", "UD"), "PP": ("prizepicks", "PP")}
def mk(kind, size, ns, T, RK, pm, R=None, label=None, power=False, rkey="ev", ex=False, stake=1.0):
    app, price = STK[kind]; R2 = dict(R or {}); R2.setdefault("sk", "ev")
    if power: R2["power"] = 1
    pl = pool(app, rkey, T, RK, pm)[0]
    if ex == "hide": pl = {d: [l for l in L if not l["fh"]] for d, L in pl.items()}
    elif ex: pl = {d: [l for l in L if l["fl"] not in ("prediction", "hide")] for d, L in pl.items()}
    return dict(name=label or f"{kind}{size}x{ns}", pool=pl, size=size, ns=ns, price=price, R=R2, kind=("UD" if price == "UD" else "PP"), stake=stake)
def emit(tag, st, base=None, lab=""):
    if not st: print(f"RES|{tag}|{lab}|too few", flush=True); return
    x, n = st["x"], st["n"]; kk = len(x); idx = RNG.integers(0, kk, (1500, kk)); r = 100 * x[idx].sum(1) / n[idx].sum(1); lo, hi = np.percentile(r, [5, 95]); du = ""
    if base is not None and base is not st:
        dm = dict(zip(base["ds"], base["x"])); dr_ = dict(zip(st["ds"], st["x"])); al = sorted(set(dm) | set(dr_))
        diff = np.array([dr_.get(d, 0.0) - dm.get(d, 0.0) for d in al]); i2 = RNG.integers(0, len(diff), (1500, len(diff))); p = np.percentile(diff[i2].mean(1), [5, 95]); du = f"|du={diff.mean():+.2f}[{p[0]:+.2f},{p[1]:+.2f}]"
    print(f"RES|{tag}|{lab}|spd={st['spd']:.1f}|ROI={st['roi']:+.1f}[{lo:+.0f},{hi:+.0f}]|H1={st['r26']:+.1f}|H2={st['r27']:+.1f}|lose={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|dr={st['drought']}|U={st['units']:+.0f}{du}", flush=True)
def go(cfgs, fn=p_det, stakes=None):
    sl = build_multi(cfgs); return stats(*agg(sl, fn, stakes)), sl
def sub(sl, name): return [s for s in sl if s["name"] == name]
TS = [float(x) for x in os.environ.get("TS", ".52,.535,.545,.55,.56").split(",")]; RKS = [int(x) for x in os.environ.get("RKS", "3,4,5,6").split(",")]
PM = os.environ.get("PMS", "roll,rollboth,pool,poolnv").split(",")

VPV = VP
def vfn(s): return p_exp(s, VPV)
def run(cfgs, G=None, since=None, until=None):
    sl = build_multi(cfgs, G)
    if since: sl = [s for s in sl if s["d"] >= since]
    if until: sl = [s for s in sl if s["d"] <= until]
    st = stats(*agg(sl, vfn))
    if st:
        dd, cn, _ = agg(sl, p_det); st["det"] = 100 * sum(dd.values()) / max(sum(cn.values()), 1e-9)
    return st, sl
def sst(sl, name):
    L = sub(sl, name)
    if not L: return None
    st = stats(*agg(L, vfn))
    if st:
        dd, cn, _ = agg(L, p_det); st["det"] = 100 * sum(dd.values()) / max(sum(cn.values()), 1e-9)
    return st
def ci_roi(st, B=1500):
    x, n = st["x"], st["n"]; kk = len(x); idx = RNG.integers(0, kk, (B, kk)); r = 100 * x[idx].sum(1) / n[idx].sum(1); return np.percentile(r, [5, 95])
def pair(A, Bs, since=None, B=2000):
    """paired day bootstrap of mean daily unit difference (A-B averaged over the listed pairs), void-adjusted. A, Bs = lists of stats."""
    al = sorted(set().union(*[set(s["ds"]) for s in A + Bs if s]))
    if since: al = [d for d in al if d >= since]
    diff = np.zeros(len(al))
    for a, b in zip(A, Bs):
        da = dict(zip(a["ds"], a["x"])) if a else {}; db = dict(zip(b["ds"], b["x"])) if b else {}
        diff += np.array([da.get(d, 0.0) - db.get(d, 0.0) for d in al])
    diff /= len(A); idx = RNG.integers(0, len(al), (B, len(al))); m = diff[idx].mean(1); lo, hi = np.percentile(m, [5, 95])
    return diff.mean(), lo, hi
def show(tag, lab, st, base=None, since=None):
    if not st: print(f"R|{tag}|{lab}|too few", flush=True); return
    lo, hi = ci_roi(st); du = ""
    if base is not None and base is not st:
        m, a, b = pair([st], [base], since); du = f"|du={m:+.3f}[{a:+.3f},{b:+.3f}]"
    print(f"R|{tag}|{lab}|days={st['days']}|spd={st['spd']:.1f}|det={st['det']:+.1f}|v={st['roi']:+.1f}[{lo:+.0f},{hi:+.0f}]|H1={st['r26']:+.1f}|H2={st['r27']:+.1f}|lose={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|dr={st['drought']}|worst={st['worst']:.1f}|U={st['units']:+.1f}{du}", flush=True)
def mcsim(x, H, S=4000, B=5):
    n = len(x); nb = -(-H // B); st = RNG.integers(0, n - B + 1, (S, nb)); ix = (st[:, :, None] + np.arange(B)[None, None, :]).reshape(S, -1)[:, :H]; v = x[ix]; cs = np.cumsum(v, 1)
    pmx = np.maximum(np.maximum.accumulate(np.concatenate([np.zeros((S, 1)), cs[:, :-1]], 1), 1), 0); dd = (np.maximum.accumulate(np.maximum(cs, 0), 1) - cs).max(1)
    ar = np.arange(H)[None, :]; lh = np.maximum.accumulate(np.where(cs > pmx + 1e-9, ar, -1), 1); dr = (ar - lh).max(1)
    run = np.zeros(S); bst = np.zeros(S)
    for t in range(H): run = np.where(v[:, t] < 0, run + 1, 0); bst = np.maximum(bst, run)
    q = lambda a, p: float(np.percentile(a, p))
    return dict(pp=100 * (cs[:, -1] > 0).mean(), med=q(cs[:, -1], 50), p5=q(cs[:, -1], 5), dd50=q(dd, 50), dd90=q(dd, 90), run90=q(bst, 90), dr90=q(dr, 90))
def daily(sl, alld):
    di = {d: i for i, d in enumerate(alld)}; x = np.zeros(len(alld)); n = np.zeros(len(alld))
    for s in sl: x[di[s["d"]]] += vfn(s) * s["stake"]; n[di[s["d"]]] += s["stake"]
    return x, n
def alldays(pm="pool"):
    return sorted({d for T, RK, a in ((.545, 4, "underdog"), (.55, 5, "prizepicks")) for d in pool(a, "ev", T, RK, pm)[0]} | {d for d in pool("underdog", "ev", .535, 4, pm)[0]})
UDT = float(os.environ.get("UDT", ".545")); UDRK = int(os.environ.get("UDRK", "4")); PPT = float(os.environ.get("PPT", ".55")); PPRK = int(os.environ.get("PPRK", "5"))
PMM = os.environ.get("PMM", "pool")

if MODE == "r1":   # task 1: RK depth, paired
    for LT, kind in (("all", "UD"), ("reg+lower", "UR")):
        for pm in (PMM,) if PMM != "both" else ("pool", "roll"):
            res = {}
            for T in (.535, .54, .545, .55, .555, .56):
                for RK in (2, 3, 4, 5, 6, 7):
                    st, _ = run([mk(kind, 4, 3, T, RK, pm)]); res[(T, RK)] = st
                    if T in (.545, .55) or RK in (3, 4, 5): show(f"r1|{LT}|{pm}|T{T}", f"UD4x3 RK{RK}", st, res.get((T, 4)) if RK != 4 else None)
            for RK in (2, 3, 4, 5, 6, 7):
                L = [res[(T, RK)] for T in (.535, .54, .545, .55, .555, .56) if res[(T, RK)]]
                print(f"R1MEAN|{LT}|{pm}|RK{RK}|6T mean v={np.mean([s['roi'] for s in L]):+.1f}|H1={np.mean([s['r26'] for s in L]):+.1f}|H2={np.mean([s['r27'] for s in L]):+.1f}|spd={np.mean([s['spd'] for s in L]):.1f}|U={np.mean([s['units'] for s in L]):+.0f}|DD={np.mean([s['dd'] for s in L]):.0f}|cells>0={sum(1 for s in L if s['roi']>0)}", flush=True)
            for (ra, rb) in ((3, 4), (3, 5), (4, 5), (2, 3), (4, 6), (3, 6)):
                for Ts, nm in (((.545, .55), "T.545+.55"), ((.535, .54, .545, .55, .555, .56), "6T"), ((.545,), "T.545"), ((.55,), "T.55")):
                    A = [res[(T, ra)] for T in Ts]; Bb = [res[(T, rb)] for T in Ts]
                    m, lo, hi = pair(A, Bb)
                    ua = np.mean([s["units"] for s in A]); ub = np.mean([s["units"] for s in Bb]); ra_ = np.mean([s["roi"] for s in A]); rb_ = np.mean([s["roi"] for s in Bb])
                    print(f"R1PAIR|{LT}|{pm}|RK{ra} minus RK{rb}|{nm}|dU/day={m:+.3f}[{lo:+.3f},{hi:+.3f}]|units {ua:+.0f} vs {ub:+.0f}|v-ROI {ra_:+.1f} vs {rb_:+.1f}", flush=True)

elif MODE == "r2":   # task 2: PP cell grid
    base, _ = run([mk("UD", 4, 3, .545, 4, PMM)]); show("r2base", "UD4x3 T.545 RK4", base)
    TG = (.52, .53, .54, .55, .56, .57, .58); RG = (2, 3, 4, 5, 6, 7, 8)
    for size, ns in ((5, 3), (4, 3), (3, 3), (6, 3), (5, 4)):
        R_ = {}
        for T in TG:
            for RK in RG:
                st, _ = run([mk("PP", size, ns, T, RK, PMM)]); R_[(T, RK)] = st
                if st: show(f"r2|PP{size}x{ns}|T{T}", f"RK{RK}", st, base)
        print(f"R2GRID|PP{size}x{ns}|v-ROI rows=T {TG}, cols=RK {RG}", flush=True)
        for T in TG: print("R2GRID|" + f"T{T}|" + " ".join(f"{R_[(T,RK)]['roi']:+6.1f}" if R_[(T, RK)] else "   n/a" for RK in RG), flush=True)
        for T in TG: print("R2GRIDH|" + f"T{T}|" + " ".join((f"{R_[(T,RK)]['r26']:+4.0f}/{R_[(T,RK)]['r27']:+4.0f}" if R_[(T, RK)] else "   n/a") for RK in RG), flush=True)
        cells = []
        for i, T in enumerate(TG):
            for j, RK in enumerate(RG):
                st = R_[(T, RK)]
                if not st: continue
                nb = [R_[(TG[a], RG[b])] for a in range(max(0, i - 1), min(len(TG), i + 2)) for b in range(max(0, j - 1), min(len(RG), j + 2)) if (a, b) != (i, j) and R_[(TG[a], RG[b])]]
                blk = [st] + nb; posn = sum(1 for s in nb if s["roi"] > 0)
                robust = st["roi"] > 0 and st["r26"] > 0 and st["r27"] > 0 and len(nb) >= 5 and posn == len(nb)
                cells.append((T, RK, st["roi"], np.mean([s["roi"] for s in blk]), min(s["roi"] for s in nb) if nb else float("nan"), posn, len(nb), robust, st["r26"], st["r27"], st["units"], st["spd"], st["dd"]))
        rob = [c for c in cells if c[7]]
        print(f"R2ROBUST|PP{size}x{ns}|robust cells (own>0, H1>0, H2>0, all >=5 neighbours >0): {len(rob)} of {len(cells)}; cells with own>0: {sum(1 for c in cells if c[2]>0)}; grid mean v={np.mean([c[2] for c in cells]):+.1f}; neighbour-block mean over all cells={np.mean([c[3] for c in cells]):+.1f}", flush=True)
        for c in sorted(cells, key=lambda c: -c[3])[:6]:
            print(f"R2TOP|PP{size}x{ns}|T{c[0]} RK{c[1]}|v={c[2]:+.1f}|block-mean={c[3]:+.1f}|min-nb={c[4]:+.1f}|pos-nb={c[5]}/{c[6]}|robust={c[7]}|H1={c[8]:+.1f}|H2={c[9]:+.1f}|U={c[10]:+.0f}|spd={c[11]:.1f}|DD={c[12]:.0f}", flush=True)
        if size == 5 and ns == 3: TOPS = [(c[0], c[1]) for c in sorted(cells, key=lambda c: -c[3])[:3]] + [(.55, 5), (.545, 4)]
    # portfolio UD4x3 + PP5x3 at top block cells, 1u and builder stakes
    alld = alldays(PMM)
    for (T, RK) in TOPS:
        for lab, su, sp in (("1u/1u", 1.0, 1.0), ("0.7/0.4 builder stakes", 0.7, 0.4)):
            st, sl = run([mk("UD", 4, 3, .545, 4, PMM, stake=su), mk("PP", 5, 3, T, RK, PMM, stake=sp)])
            show(f"r2port|{lab}", f"UD4x3+PP5x3 T{T}RK{RK}", st, None)
            x, n = daily(sl, alld); xe = x
            for H in (90, 180):
                m_ = mcsim(xe, H); print(f"R2MC|{lab}|PP5 T{T}RK{RK}|H={H}|P(profit)={m_['pp']:.0f}%|med={m_['med']:+.1f}|p5={m_['p5']:+.1f}|DD p50/p90={m_['dd50']:.1f}/{m_['dd90']:.1f}|losing-run p90={m_['run90']:.0f}|drought p90={m_['dr90']:.0f}", flush=True)
        stp, _ = run([mk("PP", 5, 3, T, RK, PMM)]); stb, _ = run([mk("UD", 4, 3, .545, 4, PMM)])
        stc, slc = run([mk("UD", 4, 3, .545, 4, PMM), mk("PP", 5, 3, T, RK, PMM)])
        m1, a1, b1 = pair([stc], [stb]); print(f"R2ADD|PP5 T{T}RK{RK} added to UD4x3|dU/day={m1:+.3f}[{a1:+.3f},{b1:+.3f}]", flush=True)

elif MODE == "r3":   # task 3: prediction / hidden leg exclusion
    W = f"{W0}"; UEND = D("2026-12-16")
    print(f"R3INFO|flag days {len(FLAGDAYS)} from {FLAGDAYS[0]} to {FLAGDAYS[-1]}; no flags before {W0} (2025-26 season and 2026-01..10-19 cannot be filtered)", flush=True)
    for T, RK in ((.545, 4), (.545, 3), (.55, 4), (.535, 4), (.545, 5)):
        pl = pool("underdog", "ev", T, RK, PMM)[0]; cnt = collections.Counter(); wv = collections.defaultdict(lambda: [0, 0.0, 0.0])
        for d, L in pl.items():
            if d < W0: continue
            for l in L:
                k = l["fl"] if l["fl"] is not None else "unverified"; k = k or "clean"; cnt[k] += 1; a = wv[k]; a[0] += 1; a[1] += l["won"] * l["mm"]; a[2] += l["won"]
        tot = sum(cnt.values())
        print(f"R3LEGS|T{T}RK{RK}|qualified-pool legs on flag days={tot}|" + "|".join(f"{k}={v} ({100*v/tot:.0f}%) value/leg={wv[k][1]/v:.3f} winrate={wv[k][2]/v:.3f}" for k, v in cnt.items()), flush=True)
    for kind, nm, size, ns, pw in (("UD", "UD4x3", 4, 3, 0), ("UD", "UD2x3", 2, 3, 1), ("UD", "UD4x4", 4, 4, 0)):
        for T, RK in ((.545, 4), (.545, 3), (.55, 4), (.535, 4), (.545, 5), (.54, 5)):
            full, _ = run([mk(kind, size, ns, T, RK, PMM, power=bool(pw))])
            show(f"r3|{nm}|T{T}RK{RK}", "ALL DAYS, no exclusion (as r5)", full)
            a, _ = run([mk(kind, size, ns, T, RK, PMM, power=bool(pw))], since=W0)
            b, _ = run([mk(kind, size, ns, T, RK, PMM, power=bool(pw), ex=True)], since=W0)
            c, _ = run([mk("UX", size, ns, T, RK, PMM, power=bool(pw), ex=True)], since=W0)
            show(f"r3|{nm}|T{T}RK{RK}", f"FLAG WINDOW {W0}.., no exclusion", a)
            show(f"r3|{nm}|T{T}RK{RK}", "FLAG WINDOW, exclusion after rank slicing (builder v3.6)", b, a, since=W0)
            show(f"r3|{nm}|T{T}RK{RK}", "FLAG WINDOW, exclusion + qualification history cleaned of flagged legs", c, a, since=W0)
            if T == .545 and RK == 4:
                rl, _ = run([mk("UR", size, ns, T, RK, PMM, power=bool(pw), ex=True)], since=W0); show(f"r3|{nm}|T{T}RK{RK}", "FLAG WINDOW, exclusion + regular/lower_payout only", rl, a, since=W0)
                rlx, _ = run([mk("URX", size, ns, T, RK, PMM, power=bool(pw), ex=True)], since=W0); show(f"r3|{nm}|T{T}RK{RK}", "FLAG WINDOW, exclusion + reg/lower + cleaned history", rlx, a, since=W0)
    # per-day slip count lost
    a, sa = run([mk("UD", 4, 3, .545, 4, PMM)], since=W0); b, sb = run([mk("UD", 4, 3, .545, 4, PMM, ex=True)], since=W0)
    da = collections.Counter(s["d"] for s in sa); db = collections.Counter(s["d"] for s in sb)
    print(f"R3SLIPS|UD4x3 T.545RK4 flag window: days with 3 slips {sum(1 for d in da if da[d]==3)} -> {sum(1 for d in db if db[d]==3)}; total slips {len(sa)} -> {len(sb)}; days with >=1 slip {len(da)} -> {len(db)}", flush=True)
    # legal pool shortfall by prop: leg counts flagged in qualified pool
    pl = pool("underdog", "ev", .545, 4, PMM)[0]; byp = collections.defaultdict(lambda: [0, 0])
    for d, L in pl.items():
        if d < W0: continue
        for l in L: byp[l["prop"]][0] += 1; byp[l["prop"]][1] += (l["fl"] in ("prediction", "hide"))
    print("R3PROP|" + "|".join(f"{p}: {v[1]}/{v[0]}" for p, v in sorted(byp.items(), key=lambda kv: -kv[1][0])[:12]), flush=True)

elif MODE == "r4":   # task 4: volume ideas + marginal ROI + frontier
    CELLS = [(UDT, UDRK), (.545, 3), (.55, 4)]
    for (T, RK) in CELLS:
        tg = f"r4|UD T{T}RK{RK}|PP T{PPT}RK{PPRK}"
        base, bsl = run([mk("UD", 4, 3, T, RK, PMM, label="UD4a")]); show(tg, "BASE UD4x3", base)
        ud2 = lambda T2, RK2, ns, R=None, lab="UD2": mk("UD", 2, ns, T2, RK2, PMM, R, label=lab, power=True)
        steps = []
        # power-2 tier variants after UD4 (same app: share rule against UD4 slips)
        for lab, cf in (("UD2x3 T.54 RK5 share<=1 vs UD4", [mk("UD", 4, 3, T, RK, PMM, label="UD4a"), ud2(.54, 5, 3, {"share": 1})]),
                        ("UD2x3 T.54 RK5 disjoint (share0, own pool)", [mk("UD", 4, 3, T, RK, PMM, label="UD4a"), ud2(.54, 5, 3, {"share": 0})]),
                        ("UD2x3 deeper ranks only rank>RK (T.535 RK7) disjoint", [mk("UD", 4, 3, T, RK, PMM, label="UD4a"), ud2(.535, 7, 3, {"share": 0, "rmin": RK + 1})]),
                        ("UD2x2 T.545 RK5 disjoint", [mk("UD", 4, 3, T, RK, PMM, label="UD4a"), ud2(.545, 5, 2, {"share": 0})]),
                        ("UD2x3 T.55 RK4 disjoint (stricter)", [mk("UD", 4, 3, T, RK, PMM, label="UD4a"), ud2(.55, 4, 3, {"share": 0})]),
                        ("UD2x6 T.54 RK5 disjoint", [mk("UD", 4, 3, T, RK, PMM, label="UD4a"), ud2(.54, 5, 6, {"share": 0})])):
            st, sl = run(cf); show(tg, "UD4x3 + " + lab, st, base); show(tg + "|marg", "  tier alone inside: " + lab, sst(sl, "UD2"))
        # 3-pick flex at rare high-confidence legs
        for hm in (.56, .58, .60, .62, .64, .66):
            for ns, shr in ((1, 0), (2, 0), (2, 1)):
                st, sl = run([mk("UD", 4, 3, T, RK, PMM, label="UD4a"), mk("UD", 3, ns, T, RK, PMM, {"hmin": hm, "share": shr}, label="UD3h")]); sm = sst(sl, "UD3h")
                show(tg, f"UD4x3 + UD3 Flex x{ns} hre>={hm} share<={shr}", st, base); show(tg + "|marg", f"  UD3 alone inside hre>={hm} x{ns} sh{shr}", sm)
        # PP tiers on rank bands
        pb, _ = run([mk("PP", 5, 3, PPT, PPRK, PMM, label="PP5")]); show(tg, "PP5x3 alone", pb)
        for lab, cf in (("PP5x3 + PP4x2 rank band >=3", [mk("PP", 5, 3, PPT, PPRK, PMM, label="PP5"), mk("PP", 4, 2, PPT, PPRK + 2, PMM, {"rmin": 3, "share": 0}, label="PPb")]),
                        ("PP5x3 + PP3x2 rank band 1-2 disjoint", [mk("PP", 5, 3, PPT, PPRK, PMM, label="PP5"), mk("PP", 3, 2, PPT, PPRK, PMM, {"rmax": 2, "share": 0}, label="PPb")]),
                        ("PP5x3 + PP3x3 deeper ranks only", [mk("PP", 5, 3, PPT, PPRK, PMM, label="PP5"), mk("PP", 3, 3, PPT - .01, PPRK + 2, PMM, {"rmin": PPRK + 1, "share": 0}, label="PPb")]),
                        ("PP5x3 + PP4x3 leftover share<=1", [mk("PP", 5, 3, PPT, PPRK, PMM, label="PP5"), mk("PP", 4, 3, PPT, PPRK, PMM, label="PPb")]),
                        ("PP5x3 + PP5x3 disjoint (6 slips)", [mk("PP", 5, 3, PPT, PPRK, PMM, label="PP5"), mk("PP", 5, 3, PPT, PPRK + 2, PMM, {"rmin": PPRK + 1, "share": 0}, label="PPb")]),
                        ("PP5x6 share<=1", [mk("PP", 5, 6, PPT, PPRK, PMM, label="PP5")])):
            st, sl = run(cf); show(tg, lab, st, pb); nm_ = "PPb" if "PPb" in {s["name"] for s in sl} else "PP5"
            if nm_ == "PPb": show(tg + "|marg", "  tier alone inside: " + lab, sst(sl, "PPb"))
        # greedy frontier (cumulative), UD+PP separate apps
        ud4 = lambda ns: mk("UD", 4, ns, T, RK, PMM, label="UD4a"); pp5 = lambda ns: mk("PP", 5, ns, PPT, PPRK, PMM, label="PP5")
        FR = [("UD4x3", [ud4(3)]), ("+PP5x3", [ud4(3), pp5(3)]), ("+PP5x4", [ud4(3), pp5(4)]),
              ("+UD2x3 disjoint", [ud4(3), pp5(4), ud2(.54, 5, 3, {"share": 0})]),
              ("+UD3 hi-conf x1", [ud4(3), pp5(4), ud2(.54, 5, 3, {"share": 0}), mk("UD", 3, 1, T, RK, PMM, {"hmin": .62, "share": 0}, label="UD3h")]),
              ("+PP4 band x2", [ud4(3), pp5(4), ud2(.54, 5, 3, {"share": 0}), mk("UD", 3, 1, T, RK, PMM, {"hmin": .62, "share": 0}, label="UD3h"), mk("PP", 4, 2, PPT, PPRK + 2, PMM, {"rmin": 3, "share": 0}, label="PPb")]),
              ("+UD4 x4 (4th slip)", [ud4(4), pp5(4), ud2(.54, 5, 3, {"share": 0}), mk("UD", 3, 1, T, RK, PMM, {"hmin": .62, "share": 0}, label="UD3h"), mk("PP", 4, 2, PPT, PPRK + 2, PMM, {"rmin": 3, "share": 0}, label="PPb")]),
              ("UD4x6+UD2x6+PP5x6", [ud4(6), pp5(6), ud2(.54, 5, 6, {"share": 0})]),
              ("UD4x8+UD2x8+PP5x10", [ud4(8), pp5(10), ud2(.54, 5, 8, {"share": 0})])]
        prev = None
        for lab, cf in FR:
            st, sl = run(cf); show(tg + "|frontier", lab, st, prev); prev = st

elif MODE == "r5":   # task 5: exposure caps across apps + MC
    alld = alldays(PMM)
    def cf(sz):
        ud4 = mk("UD", 4, sz[0], UDT, UDRK, PMM, label="UD4a"); pp5 = mk("PP", 5, sz[1], PPT, PPRK, PMM, label="PP5"); u2 = mk("UD", 2, sz[2], .54, 5, PMM, {"share": 0}, label="UD2", power=True)
        return [c for c, n_ in ((ud4, sz[0]), (pp5, sz[1]), (u2, sz[2])) if n_]
    SETS5 = {"A UD4x3+PP5x3": (3, 3, 0), "B UD4x3+PP5x4+UD2x3": (3, 4, 3), "C UD4x6+PP5x6+UD2x6": (6, 6, 6), "D UD4x8+PP5x10+UD2x8": (8, 10, 8)}
    REG = [("live: indep sets, no cross caps", {"indep": True}), ("per-app builds (share<=1 within app)", {}), ("player cap all apps 4", {"gcap": 4}), ("player cap all apps 3", {"gcap": 3}),
           ("player cap all apps 2", {"gcap": 2}), ("player cap all apps 1", {"gcap": 1}), ("cross-app disjoint players (xdisj)", {"xdisj": True}), ("game cap 12 legs", {"ggame": 12}), ("game cap 8", {"ggame": 8}), ("game cap 6", {"ggame": 6}),
           ("game cap 4", {"ggame": 4}), ("leg cap 2 (player/prop/side)", {"glcap": 2}), ("leg cap 1", {"glcap": 1}), ("player cap 2 + game cap 6", {"gcap": 2, "ggame": 6}), ("team cap 6 legs/day", {"gteam": 6})]
    for sn, sz in SETS5.items():
        base = None
        for rl, G in REG:
            st, sl = run(cf(sz), G)
            # exposure stats
            pdays = collections.defaultdict(collections.Counter); gdays = collections.defaultdict(collections.Counter); ldays = collections.defaultdict(collections.Counter)
            for s in sl:
                for l in s["legs"]: pdays[s["d"]][l["pid"]] += 1; gdays[s["d"]][l["game"]] += 1; ldays[s["d"]][(l["pid"], l["prop"], l["side"])] += 1
            mp = np.mean([max(c.values()) for c in pdays.values()]); mg = np.mean([max(c.values()) for c in gdays.values()]); ml = np.mean([max(c.values()) for c in ldays.values()])
            show(f"r5|{sn}", rl + f"|exp maxPlayerSlips={mp:.1f} maxGameLegs={mg:.1f} maxLegDup={ml:.1f}", st, base)
            if base is None: base = st
            if rl.startswith("live") or rl.startswith("player cap all apps 2") or rl.startswith("cross-app"):
                x, n = daily(sl, alld)
                for H in (90, 180):
                    m_ = mcsim(x, H); print(f"R5MC|{sn}|{rl}|H={H}|P(profit)={m_['pp']:.0f}%|med={m_['med']:+.0f}|p5={m_['p5']:+.0f}|DD p50/p90={m_['dd50']:.0f}/{m_['dd90']:.0f}|losing-run p90={m_['run90']:.0f}|drought p90={m_['dr90']:.0f}", flush=True)

elif MODE == "r2b":   # fine PP grid + cell-selection honesty
    base, _ = run([mk("UD", 4, 3, .545, 4, PMM)])
    TG = (.535, .54, .545, .55, .555, .56, .565); RG = (3, 4, 5, 6, 7)
    for size, ns in ((5, 3), (5, 4)):
        R_ = {}
        for T in TG:
            for RK in RG:
                st, _ = run([mk("PP", size, ns, T, RK, PMM)]); R_[(T, RK)] = st; show(f"r2b|PP{size}x{ns}", f"T{T} RK{RK}", st, base)
        print(f"R2BGRID|PP{size}x{ns}|rows T {TG} cols RK {RG}  (v-ROI | spd)", flush=True)
        for T in TG: print("R2BGRID|" + f"T{T}|" + " ".join((f"{R_[(T,RK)]['roi']:+6.1f}|{R_[(T,RK)]['spd']:.1f}" if R_[(T, RK)] else "   n/a") for RK in RG), flush=True)
        L = [(k, s) for k, s in R_.items() if s]
        print(f"R2BSUM|PP{size}x{ns}|cells={len(L)}|mean v={np.mean([s['roi'] for k,s in L]):+.1f}|median v={np.median([s['roi'] for k,s in L]):+.1f}|cells>0={sum(1 for k,s in L if s['roi']>0)}|mean H1={np.mean([s['r26'] for k,s in L]):+.1f}|mean H2={np.mean([s['r27'] for k,s in L]):+.1f}|mean spd={np.mean([s['spd'] for k,s in L]):.1f}|mean U={np.mean([s['units'] for k,s in L]):+.0f}", flush=True)
        # plateau mean T.54-.55 x RK4-6
        pl = [R_[(T, RK)] for T in (.54, .545, .55) for RK in (4, 5, 6) if R_.get((T, RK))]
        print(f"R2BPLATEAU|PP{size}x{ns}|T.54-.55 x RK4-6 ({len(pl)} cells)|mean v={np.mean([s['roi'] for s in pl]):+.1f}|min={min(s['roi'] for s in pl):+.1f}|max={max(s['roi'] for s in pl):+.1f}|mean H1={np.mean([s['r26'] for s in pl]):+.1f}|H2={np.mean([s['r27'] for s in pl]):+.1f}|mean U={np.mean([s['units'] for s in pl]):+.0f}", flush=True)
        A = [R_[(T, RK)] for T in (.54, .545, .55) for RK in (4, 5, 6) if R_.get((T, RK))]; m, lo, hi = pair(A, [base] * len(A)); print(f"R2BPAIR|PP{size}x{ns} plateau avg minus UD4x3|dU/day={m:+.3f}[{lo:+.3f},{hi:+.3f}]", flush=True)
        # H1-select / H2-evaluate across cells (selection honesty)
        ok = [(k, s) for k, s in L if s["spd"] >= 1.5]; ok.sort(key=lambda t: -t[1]["r26"])
        print(f"R2BSEL|PP{size}x{ns}|cells with spd>=1.5: {len(ok)}|top-5 by H1: " + "; ".join(f"T{k[0]}RK{k[1]} H1 {s['r26']:+.0f} -> H2 {s['r27']:+.0f}" for k, s in ok[:5]) + f"|all-cell mean H2={np.mean([s['r27'] for k,s in ok]):+.1f}|corr(H1,H2)={np.corrcoef([s['r26'] for k,s in ok],[s['r27'] for k,s in ok])[0,1]:+.2f}", flush=True)

elif MODE == "r3b":   # exclusion paired over a grid + hide-only for Power
    W = W0; G_ = [(T, RK) for T in (.535, .54, .545, .55, .555) for RK in (3, 4, 5)]
    for nm, kind, size, ns, pw in (("UD4x3", "UD", 4, 3, 0), ("UD4x4", "UD", 4, 4, 0), ("UD2x3", "UD", 2, 3, 1)):
        A0 = []; A1 = []; A2 = []
        for T, RK in G_:
            a, _ = run([mk(kind, size, ns, T, RK, PMM, power=bool(pw))], since=W); b, _ = run([mk(kind, size, ns, T, RK, PMM, power=bool(pw), ex=True)], since=W)
            c, _ = run([mk(kind, size, ns, T, RK, PMM, power=bool(pw), ex="hide")], since=W); A0.append(a); A1.append(b); A2.append(c)
        f = lambda L, k: np.mean([s[k] for s in L if s])
        print(f"R3B|{nm}|15 cells T.535-.555 x RK3-5 flag window|no exclusion: v={f(A0,'roi'):+.1f} spd={f(A0,'spd'):.1f} U={f(A0,'units'):+.0f} DD={f(A0,'dd'):.0f}|pred+hide excluded: v={f(A1,'roi'):+.1f} spd={f(A1,'spd'):.1f} U={f(A1,'units'):+.0f} DD={f(A1,'dd'):.0f} cells>0={sum(1 for s in A1 if s and s['roi']>0)}|hide-only excluded: v={f(A2,'roi'):+.1f} spd={f(A2,'spd'):.1f} U={f(A2,'units'):+.0f} cells>0={sum(1 for s in A2 if s and s['roi']>0)}", flush=True)
        m, lo, hi = pair(A1, A0, W); print(f"R3BPAIR|{nm}|pred+hide excl minus none|dU/day={m:+.3f}[{lo:+.3f},{hi:+.3f}]", flush=True)
        m, lo, hi = pair(A2, A0, W); print(f"R3BPAIR|{nm}|hide-only excl minus none|dU/day={m:+.3f}[{lo:+.3f},{hi:+.3f}]", flush=True)
    # legs flagged hide vs prediction share in qualified pool
    pl = pool("underdog", "ev", .545, 4, PMM)[0]; c = collections.Counter()
    for d, L in pl.items():
        if d < W0: continue
        for l in L: c[("hide" if l["fh"] else "nohide", l["fl"])] += 1
    print("R3BHIDE|T.545RK4 pool legs on flag days by (hide flag, label)|" + "|".join(f"{k}={v}" for k, v in c.items()), flush=True)
    # legal-placeable plan: Flex excl pred+hide, Power excl hide only; portfolio with PP
    for T, RK in ((.545, 4), (.545, 3)):
        st, sl = run([mk("UD", 4, 3, T, RK, PMM, ex=True, label="UD4a"), mk("UD", 2, 3, .54, 5, PMM, {"share": 0}, label="UD2", power=True, ex="hide"), mk("PP", 5, 3, .54, 4, PMM, label="PP5")], since=W)
        show(f"r3b|legal plan UD4x3 T{T}RK{RK} excl + UD2x3 hide-excl + PP5x3 T.54RK4", f"window {W}..", st)
        st0, _ = run([mk("UD", 4, 3, T, RK, PMM, label="UD4a"), mk("UD", 2, 3, .54, 5, PMM, {"share": 0}, label="UD2", power=True), mk("PP", 5, 3, .54, 4, PMM, label="PP5")], since=W)
        show(f"r3b|same plan no exclusion", f"window {W}..", st0, None)

elif MODE == "r3c":   # leg-level realised vs modelled by flag label (all UD legs rank<=7 per bucket on flag days)
    L, _, _ = getlegs("underdog", "ev"); tab = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
    for l in L:
        if l["d"] < W0: continue
        k = ("hide" if l["fh"] else "nohide", l["fl"] if l["fl"] is not None else "unverified"); a = tab[k]; a[0] += 1; a[1] += l["won"]; a[2] += l["hre"]; a[3] += l["won"] * l["mm"]; a[4] += l["mm"]
    for k, a in sorted(tab.items(), key=lambda kv: -kv[1][0]):
        print(f"R3C|all legs rank<=7|{k}|n={a[0]}|win={a[1]/a[0]:.3f}|modelled hre={a[2]/a[0]:.3f}|gap(win-hre)={a[1]/a[0]-a[2]/a[0]:+.3f}|mm={a[4]/a[0]:.3f}|value/leg={a[3]/a[0]:.3f}", flush=True)
    for rkmax in (1, 2, 3, 4):
        tab2 = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])
        for l in L:
            if l["d"] < W0 or l["rk"] > rkmax: continue
            k = "hide" if l["fh"] else (l["fl"] if l["fl"] is not None else "unverified"); a = tab2[k or "clean"]; a[0] += 1; a[1] += l["won"]; a[2] += l["hre"]; a[3] += l["won"] * l["mm"]
        print(f"R3C|rank<={rkmax}|" + "|".join(f"{k}: n={a[0]} win={a[1]/a[0]:.3f} hre={a[2]/a[0]:.3f} v/leg={a[3]/a[0]:.3f}" for k, a in tab2.items()), flush=True)
    # same split before flags existed cannot be done; also compare flagged share by month proxy: share flagged per flag day
    byd = collections.defaultdict(lambda: [0, 0])
    for l in L:
        if l["d"] >= W0 and l["rk"] <= 4: byd[l["d"].strftime("%Y-%m")][0] += 1; byd[l["d"].strftime("%Y-%m")][1] += (l["fl"] in ("prediction", "hide"))
    print("R3C|flagged share of rank<=4 legs by month|" + "|".join(f"{m}: {v[1]}/{v[0]}" for m, v in sorted(byd.items())), flush=True)
print("DONE", MODE, flush=True)
