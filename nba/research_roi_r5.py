#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) ROI-finder round 5. Prints only (no table writes).
Framing = composition round 5 (nba/research_composition5.py): pooled n>=60 v>=T qualification re-run each month on data BEFORE the month (+ v3.5 veto: 2026-27 n>=15 and v2<T),
test 2026-01-01..12-16, rank key AND fill sort = ev=hre*MM unless stated, distinct team per slip, player cap 2/day, share<=1, exact-expectation void model (3.5%/leg, remaining legs re-priced),
Prediction/hidden UD lines excluded after rank slicing (nba_market.ud_line_flags exists only from 2026-10-20: earlier days nothing can be flagged).
MODE (comma list): t1 (task 1+2: evtr vs ev, per-prop A, PIT hit rate + leakage audit) | t3 (PP5 grid) | t4 (teammate-absence panel, leg level + slip level) | t5 (layering + nested selection)
Env: MODE NPLC (placebos, default 20) NB (bootstrap draws)"""
import os, re, math, bisect, itertools, collections, datetime as dt, unicodedata
import numpy as np, psycopg
D = dt.date.fromisoformat; E = os.environ.get
MODES = E("MODE", "t1").split(",")
N1, N2 = 60, 15; S2 = D("2026-07-01"); S1 = D("2025-07-01"); BIG = D("2100-01-01"); VP = float(E("VP", ".035")); T0 = D("2026-01-01")
NPLC = int(E("NPLC", "20")); NB = int(E("NB", "3000")); rng = np.random.default_rng(5)
def P(*a): print(*a, flush=True)

# ---------------- payouts (as composition5) ----------------
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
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
def pay_k(price, size, flex, keep):
    k = len(keep)
    if k == size: return pay(price, size, flex, keep)
    if k <= 1: return 1.0
    if price == "UD": return payud(k, flex and k >= 3, keep)
    h = int(sum(l["won"] for l in keep))
    return PPF[k].get(h, 0.0) if (flex and k >= 3) else (PPP[k] if h == k else 0.0)
def p_exp(s, vp):
    n = s["size"]; tot = 0.0
    for m in itertools.product((0, 1), repeat=n):
        pr = 1.0
        for v in m: pr *= vp if v else 1 - vp
        keep = [l for l, v in zip(s["legs"], m) if not v]
        tot += pr * (pay_k(s["price"], n, s["flex"], keep) - 1.0)
    return tot

# ---------------- load ----------------
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
def norm(n):
    n = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", n)
    return re.sub(r"[^a-z0-9]", "", n)
names = {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
NM2PID = {norm(v): k for k, v in names.items()}
tmm = {}
for p_, g_, t_, m_ in conn.execute("select distinct on (player_id, game_date) replace(player_id,'nba_',''), game_date, team_id, matchup from nba_stats.player_game_log where game_date>=date '2025-07-01' order by player_id, game_date"):
    a = m_.replace(" vs. ", " @ ").split(" @ "); tmm[(p_, g_)] = (t_, str(g_) + "".join(sorted(a)))
PROP2MKT = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes",
            "steals": "player_steals", "blocks": "player_blocks", "stocks": "player_blocks_steals", "pra": "player_points_rebounds_assists",
            "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists",
            "points_q1": "player_points_q1", "rebounds_q1": "player_rebounds_q1", "assists_q1": "player_assists_q1", "points_h1": "player_points_h1",
            "pra_h1": "player_1h_pts_+_rebs_+_asts", "fantasy_score": "player_fantasy_points",
            "double_double": "player_to_record_a_double_double", "triple_double": "player_to_record_a_triple_double"}
FLAGS = {}
for d, p, bm, l, pr, h in conn.execute("""select game_date, player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
    select game_date, player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by game_date, player, base_market, line) mx from nba_market.ud_line_flags) t
    where fetched_at=mx group by 1,2,3,4"""):
    FLAGS[(d, norm(p), bm, round(float(l), 2))] = (bool(pr), bool(h))
def flagof(l):
    bm = PROP2MKT.get(l["prop"]); nm = names.get(l["pid"])
    if not bm or nm is None or l["line"] is None: return None
    return FLAGS.get((l["d"], norm(nm), bm, round(l["line"], 2)))

RAWC = {}
def raw(app):
    if app in RAWC: return RAWC[app]
    db = "underdog" if app == "UD" else "prizepicks"; out = []
    q = """select game_date, side, prop, line_type, won, mult, hit_rate_est, replace(player_id,'nba_',''), score_roi, roi_floor, line, coalesce(hit_rate_d, hit_rate_est)
        from nba_research.legs_graded where app=%s and game_date>=date '2025-05-01' and hit_rate_est is not null and won is not null and mult is not null"""
    for d, s, p, lt, w, mu, h, pid, sr, rf, ln, hd in conn.execute(q, (db,)):
        if app == "PP" and lt != "regular": continue
        out.append(dict(d=d, side=s.lower(), prop=p, lt=lt, won=float(w), mm=(float(mu) / 1.7857 if app == "UD" else 1.0), hre=float(h), pid=pid,
                        ok=(sr is not None and rf is not None), line=None if ln is None else float(ln), hd=float(hd)))
    dly = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0]))
    for r in out:
        a = dly[(r["pid"], r["prop"], r["side"], r["lt"])][r["d"]]; a[0] += r["won"]; a[1] += 1
    TR = {}
    for k, dd in dly.items():
        ds = sorted(dd); m = [dd[d][0] / dd[d][1] for d in ds]
        for i, d in enumerate(ds):
            rec = []
            for W in (5, 10, 20):
                pr = m[max(0, i - W):i]; rec.append((sum(pr) + 1.5) / (len(pr) + 3))   # == (t*n+1.5)/(n+3); 0.5 when no history
            TR[(k, d)] = (rec[0], rec[1], rec[2], min(i, 10))
    for r in out:
        r["bl5"], r["bl10"], r["bl20"], r["n10"] = TR[((r["pid"], r["prop"], r["side"], r["lt"]), r["d"])]
    RAWC[app] = out; return out

def setkeys(l):
    ev = l["hre"] * l["mm"]; l["ev"] = ev
    for A in (3, 5, 8): l[f"evtr{A}"] = ev * math.exp(A * (l["bl10"] - .5))
    l["evd"] = l["hd"] * l["mm"]
    for W in (5, 10, 20): l[f"w{W}a5"] = ev * math.exp(5 * (l[f"bl{W}"] - .5))
    l["w10a2"] = ev * math.exp(2 * (l["bl10"] - .5)); l["w10a8"] = ev * math.exp(8 * (l["bl10"] - .5))
def rkval(r, rkey):
    ev = r["hre"] * r["mm"]
    if rkey == "ev": return ev
    if rkey == "evtr5": return ev * math.exp(5 * (r["bl10"] - .5))
    if rkey == "w10a5": return ev * math.exp(5 * (r["bl10"] - .5))
    raise ValueError(rkey)
LEGC = {}
def getlegs(app, rkey):
    k = (app, rkey)
    if k in LEGC: return LEGC[k]
    by = collections.defaultdict(list)
    for r in raw(app):
        if r["d"] < S1 or not r["ok"]: continue
        by[(r["d"], r["side"], r["prop"], r["lt"])].append(r)
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: (-rkval(x, rkey), -x["hre"], x["pid"]))
        for i, r in enumerate(L[:7]):
            l = dict(r); l["b"] = (s, p, lt); setkeys(l); l["rk"] = i + 1
            tg = tmm.get((l["pid"], d)); l["team"] = tg[0] if tg else None; l["game"] = tg[1] if tg else None
            fl = flagof(l) if app == "UD" else None
            l["flag"] = None if fl is None else bool(fl[0] or fl[1]); l["fpred"] = bool(fl and fl[0]); l["fhide"] = bool(fl and fl[1])
            legs.append(l)
    LEGC[k] = legs; return legs

CW = {}
def cumwin(app, rkey, lo, hi, RK, lts):
    ck = (app, rkey, lts, lo, hi)
    if ck not in CW:
        s = collections.defaultdict(lambda: [0, 0.0])
        for l in getlegs(app, rkey):
            if lo <= l["d"] < hi and (lts is None or l["lt"] in lts): a = s[(l["b"], l["rk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
        CW[ck] = s
    s = CW[ck]; out = {}
    for b in {b for b, _ in s}:
        n = 0; sm = 0.0
        for r in range(1, RK + 1):
            a = s.get((b, r))
            if a: n += a[0]; sm += a[1]
            out[(b, r)] = (n, sm)
    return out
def qbuckets(app, rkey, T, RK, lts, hi):
    c1 = cumwin(app, rkey, S1, min(hi, S2), RK, lts); c2 = cumwin(app, rkey, S2, hi, RK, lts) if hi > S2 else {}; q = {}
    for k_ in set(c1) | set(c2):
        n1, s1 = c1.get(k_, (0, 0.0)); n2, s2 = c2.get(k_, (0, 0.0)); n = n1 + n2; sm = s1 + s2
        if n >= N1 and sm / n >= T and not (n2 >= N2 and s2 / n2 < T): q[k_[0]] = max(q.get(k_[0], 0), k_[1])
    return q

# per-prop trailing sharpness (as round 4): A_p = 5*shrunk slope_p/slope_all, clipped [0,15], fitted on legs BEFORE the month
KSHR = 2000.0; PAC = {}
def fit_pa(app, rkey, lo, blname):
    ck = (app, rkey, lo, blname)
    if ck in PAC: return PAC[ck]
    agg = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
    for l in getlegs(app, rkey):
        if l["d"] >= lo or l["rk"] > 5: continue
        x = l[blname] - .5; y = l["won"] * l["mm"]
        for k in (l["prop"], "_all"):
            a = agg[k]; a[0] += 1; a[1] += x; a[2] += y; a[3] += x * x; a[4] += x * y
    def slope(a):
        n = a[0]
        if n < 30: return None
        vx = a[3] / n - (a[1] / n) ** 2
        return (a[4] / n - a[1] / n * a[2] / n) / vx if vx > 1e-9 else None
    sg = slope(agg["_all"]); out = {}
    if sg and sg > 0:
        for k, a in agg.items():
            if k == "_all": continue
            sp = slope(a)
            if sp is None: continue
            out[k] = float(min(15.0, max(0.0, 5.0 * (a[0] * sp + KSHR * sg) / (a[0] + KSHR) / sg)))
    PAC[ck] = out; return out
def monthhook(app, rkey, lo, ls):
    for nm, bn in (("ptr", "bl10"), ("ptr20", "bl20"), ("ptr5", "bl5")):
        pa = fit_pa(app, rkey, lo, bn)
        for l in ls: l[nm] = l["ev"] * math.exp(pa.get(l["prop"], 5.0) * (l[bn] - .5))

POOLC = {}
def pool(app, rkey, T, RK, lts=None, excl=True):
    key = (app, rkey, T, RK, lts, excl)
    if key in POOLC: return POOLC[key]
    bym = collections.defaultdict(list)
    for l in getlegs(app, rkey):
        if l["d"] >= T0: bym[(l["d"].year, l["d"].month)].append(l)
    day = collections.defaultdict(list)
    for (y, m), ls in sorted(bym.items()):
        lo = D(f"{y}-{m:02d}-01"); q = qbuckets(app, rkey, T, RK, lts, lo); monthhook(app, rkey, lo, ls)
        for l in ls:
            if l["team"] is None or l["b"] not in q or l["rk"] > q[l["b"]]: continue
            if lts and l["lt"] not in lts: continue
            if excl is True and l["flag"]: continue
            if excl == "pred" and l["fpred"]: continue
            if excl == "hide" and l["fhide"]: continue
            day[l["d"]].append(l)
    POOLC[key] = day; return day

def run_cfg(day, size, ns, price, power, sk, flt=None, mod=None):
    flex = size >= 3 and not power; res = {}
    for d in sorted(day):
        C0 = day[d]
        if flt: C0 = [c for c in C0 if flt(c)]
        if not C0: continue
        kf = (lambda x: x[sk]) if mod is None else (lambda x: mod(x, sk))
        static = sorted(C0, key=lambda x: (-kf(x), -x["hre"], x["pid"])); slips = []; pc = {}; texp = 0.0; nsl = 0
        for _ in range(ns):
            cur = []; ps = set(); ts = set()
            for c in static:
                if len(cur) == size: break
                if c["pid"] in ps or pc.get(c["pid"], 0) >= 2 or c["team"] in ts: continue
                if any(len((ps | {c["pid"]}) & u) > 1 for u in slips): continue
                cur.append(c); ps.add(c["pid"]); ts.add(c["team"])
            if len(cur) < size: break
            slips.append(ps)
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
            texp += p_exp(dict(price=price, size=size, flex=flex, legs=cur), VP); nsl += 1
        if nsl: res[d] = (texp, nsl)
    return res
def stats(res):
    ds = sorted(res)
    if len(ds) < 15: return None
    x = np.array([res[d][0] for d in ds]); n = np.array([res[d][1] for d in ds]); m27 = np.array([d >= S2 for d in ds])
    roi = lambda m: 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    cs = np.cumsum(x); pk = np.maximum.accumulate(np.maximum(cs, 0)); dd = float((pk - cs).max()); run = bst = 0; dr = bd = 0
    for v in x: run = run + 1 if v < 0 else 0; bst = max(bst, run)
    for i in range(len(cs)):
        dr = 0 if cs[i] > (pk[i - 1] if i else 0) + 1e-9 else dr + 1; bd = max(bd, dr)
    kk = len(x); idx = rng.integers(0, kk, (1500, kk)); r = 100 * x[idx].sum(1) / n[idx].sum(1)
    return dict(days=kk, spd=n.mean(), roi=roi(np.ones(kk, bool)), h1=roi(~m27), h2=roi(m27), lose=100 * (x < 0).mean(), run=bst, dd=dd, dr=bd, units=float(x.sum()), lo=float(np.percentile(r, 5)), hi=float(np.percentile(r, 95)), nsl=int(n.sum()))
def emit(tag, res):
    s = stats(res)
    if not s: P(f"R|{tag}|too few"); return None
    P(f"R|{tag}|spd={s['spd']:.2f}|ROI={s['roi']:+.1f}[{s['lo']:+.0f},{s['hi']:+.0f}]|H1={s['h1']:+.1f}|H2={s['h2']:+.1f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}|drought={s['dr']}|U={s['units']:+.1f}|days={s['days']}")
    return s
def pooled_pair(label, A, B):
    """A, B: lists (one per cell) of res dicts. u/day diff A-B, average across cells per day, 5-day block bootstrap."""
    days = sorted(set().union(*[set(r) for r in A + B])); M = np.array([[a.get(d, (0, 0))[0] - b.get(d, (0, 0))[0] for d in days] for a, b in zip(A, B)])
    dsr = M.mean(0); n = len(days); nbk = -(-n // 5); st = rng.integers(0, n - 4, (NB, nbk)); ix = (st[:, :, None] + np.arange(5)[None, None, :]).reshape(NB, -1)[:, :n]; bs = dsr[ix].mean(1)
    h2 = np.array([d >= S2 for d in days]); pc = M.mean(1)
    P(f"PAIR|{label}|cells={len(A)}|du/day={dsr.mean():+.3f}|CI90=[{np.percentile(bs,5):+.3f},{np.percentile(bs,95):+.3f}]|CI95=[{np.percentile(bs,2.5):+.3f},{np.percentile(bs,97.5):+.3f}]|P(<=0)={(bs<=0).mean():.3f}|H1 {dsr[~h2].mean():+.3f}|H2 {dsr[h2].mean():+.3f}|cells>0 {int((pc>0).sum())}/{len(pc)}|per-cell " + ",".join(f"{v:+.2f}" for v in pc))
    return float(dsr.mean()), float((bs <= 0).mean())
def agg_line(label, R):
    ss = [stats(r) for r in R]; ss = [s for s in ss if s]
    P(f"AGG|{label}|cells={len(ss)}|ROI mean={np.mean([s['roi'] for s in ss]):+.1f}|H1 mean={np.mean([s['h1'] for s in ss]):+.1f}|H2 mean={np.mean([s['h2'] for s in ss]):+.1f}|bothH>0 {sum(1 for s in ss if s['h1']>0 and s['h2']>0)}/{len(ss)}|DD mean={np.mean([s['dd'] for s in ss]):.0f}|lose mean={np.mean([s['lose'] for s in ss]):.0f}%|U mean={np.mean([s['units'] for s in ss]):+.1f}|spd={np.mean([s['spd'] for s in ss]):.2f}")

# ---------------- player-game features (pit, minutes ratio, absences) ----------------
STAT = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes_made": ("fg3m",), "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"),
        "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast"), "steals": ("stl",), "blocks": ("blk",), "stocks": ("stl", "blk"), "turnovers": ("tov",)}
def ncdf(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))
TDL = {}
PA = {}; TDATES = collections.defaultdict(set); TPLAY = collections.defaultdict(set); PGL_DUP = [0]
def load_pgl():
    if PA: return
    cols = "pts reb ast fg3m stl blk tov fga fta min".split(); tmp = collections.defaultdict(lambda: collections.defaultdict(list)); seen = set()
    for r in conn.execute("select replace(player_id,'nba_',''), game_date, game_id, team_id, " + ",".join(f"coalesce({c},0)" for c in cols) + " from nba_stats.player_game_log where min is not null and game_date>=date '2023-10-01' order by game_date"):
        pid, d, gid, tm = r[0], r[1], r[2], r[3]
        if (pid, d) in seen: PGL_DUP[0] += 1
        seen.add((pid, d)); p = tmp[pid]; p["d"].append(d); p["gid"].append(gid); p["tm"].append(tm)
        for c, v in zip(cols, r[4:]): p[c].append(float(v))
        TDATES[tm].add(d)
        if float(r[4 + cols.index("min")]) > 0: TPLAY[(tm, d)].add(pid)
    for pid, p in tmp.items(): PA[pid] = {k: (np.array(v) if k not in ("d", "gid", "tm") else v) for k, v in p.items()}
    TDL.update({tm: sorted(s) for tm, s in TDATES.items()})
def pitv(p, n, prop, line, side):
    st = STAT.get(prop)
    if st is None or line is None or n < 8: return None
    x = sum(p[c][:n] for c in st); ew = 0.85 ** np.arange(len(x))[::-1]; m = float((x * ew).sum() / ew.sum())
    x20 = x[-20:]; sd = max(float(x20.std(ddof=1)), 0.25 * math.sqrt(max(m, 1.0)), 0.5)
    pn = ncdf((m - line) / sd); pr = (float((x20 > line).sum()) + 2.5) / (len(x20) + 5); po = 0.5 * (pn + pr)
    return po if side == "over" else 1 - po
FEATC = {}
def feats(l):
    k = (l["pid"], l["d"], l["prop"], l["side"], l["line"])
    if k in FEATC: return FEATC[k]
    f = dict(pit=None, pit_lag=None, pit_leak=None, mr=1.0, match=None, norow=1)
    p = PA.get(l["pid"]); d = l["d"]
    if p is not None:
        i = bisect.bisect_left(p["d"], d); has = i < len(p["d"]) and p["d"][i] == d; f["norow"] = 0 if has else 1
        f["pit"] = pitv(p, i, l["prop"], l["line"], l["side"])
        f["pit_lag"] = pitv(p, bisect.bisect_left(p["d"], d - dt.timedelta(days=3)), l["prop"], l["line"], l["side"])
        f["pit_leak"] = pitv(p, i + 1 if has else i, l["prop"], l["line"], l["side"])
        if i >= 8:
            m20 = p["min"][:i][-20:].mean(); m5 = p["min"][:i][-5:].mean()
            if m20 > 0: f["mr"] = float(min(1.3, max(0.7, m5 / m20)))
        st = STAT.get(l["prop"])
        if has and st and len(st) == 1 and l["line"] is not None:
            a = float(p[st[0]][i])
            if a != l["line"]: f["match"] = int((((a > l["line"]) if l["side"] == "over" else (a < l["line"])) == bool(l["won"])))
    FEATC[k] = f; return f
def attach(legs):
    for l in legs:
        f = feats(l); l["pit"] = f["pit"]; l["mr"] = f["mr"]
        ph = f["pit"] if f["pit"] is not None else l["hre"]; l["pitev"] = ph * l["mm"]; l["pittr"] = ph * l["mm"] * math.exp(5 * (l["bl10"] - .5))
        l["hpev"] = math.sqrt(l["hre"] * ph) * l["mm"]
def auc(y, sc):
    from scipy.stats import rankdata
    y = np.asarray(y); r = rankdata(sc); n1 = y.sum(); n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else float("nan")
def lg(p): p = np.clip(np.asarray(p, float), 0.02, 0.98); return np.log(p / (1 - p))
def irls(X, y, it=25):
    X = np.column_stack([np.ones(len(y)), X]); b = np.zeros(X.shape[1])
    for _ in range(it):
        z = np.clip(X @ b, -30, 30); p = 1 / (1 + np.exp(-z)); W = p * (1 - p) + 1e-9
        H = X.T @ (X * W[:, None]) + 1e-6 * np.eye(X.shape[1]); b = b + np.linalg.solve(H, X.T @ (y - p))
    z = np.clip(X @ b, -30, 30); p = 1 / (1 + np.exp(-z))
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]) + 1e-6 * np.eye(X.shape[1]))))
    return b, se

UD_CELLS = [("UD4", .545, 3, None), ("UD4", .545, 4, None), ("UD4", .55, 4, ("regular", "lower_payout")), ("UD2", .55, 5, ("regular", "lower_payout")), ("UD2", .54, 5, None)]
def cfg_of(nm): return (4, 3, "UD", False) if nm == "UD4" else (2, 3, "UD", True)
def run_cells(cells, sk, rkey="ev", excl=True, flt=None, mod=None, app="UD"):
    out = []
    for nm, T, RK, lts in cells:
        size, ns, price, power = cfg_of(nm); out.append(run_cfg(pool(app, rkey, T, RK, lts, excl), size, ns, price, power, sk, flt=flt, mod=mod))
    return out
def mean_du(RA, RB): return float(np.mean([(sum(v[0] for v in a.values()) - sum(v[0] for v in b.values())) / max(len(set(a) | set(b)), 1) for a, b in zip(RA, RB)]))
def clabel(c): return f"{c[0]} T{c[1]} RK{c[2]}" + ("" if c[3] is None else " lt=" + "+".join(c[3]))

# ====================================================== T1 (task 1 + 2)
def t1():
    getlegs("UD", "ev"); load_pgl(); L = getlegs("UD", "ev"); attach(L)
    nl = sum(1 for l in L if l["d"] >= D("2026-10-20")); nf = sum(1 for l in L if l["flag"]); nk = sum(1 for l in L if l["flag"] is not None)
    P(f"FLAGSTAT|UD legs top7 from 2026-10-20: {nl}, flag known {nk}, flagged {nf} ({100*nf/max(nk,1):.0f}% of known); flags exist for {len({k[0] for k in FLAGS})} days from {min(k[0] for k in FLAGS)}")
    for lt in ("regular", "higher_payout", "lower_payout"):
        s = [l for l in L if l["d"] >= D("2026-10-20") and l["lt"] == lt and l["rk"] <= 4 and l["flag"] is not None]
        if s: P(f"FLAGLT|{lt}|rk<=4 n={len(s)}|flagged={100*sum(1 for l in s if l['flag'])/len(s):.0f}%|won flagged={np.mean([l['won'] for l in s if l['flag']] or [float('nan')]):.3f} clean={np.mean([l['won'] for l in s if not l['flag']] or [float('nan')]):.3f}")
    # ---- task 1: keys inside composition-5 framing
    KEYS = ["ev", "evtr3", "evtr5", "evtr8", "evd"]
    RES = {}
    for k in KEYS: RES[k] = run_cells(UD_CELLS, k)
    RES["evtr5_rankboth"] = run_cells(UD_CELLS, "evtr5", rkey="evtr5")
    RES["ev_noexcl"] = run_cells(UD_CELLS, "ev", excl=False)
    for k, R in RES.items():
        for c, r in zip(UD_CELLS, R): emit(f"T1|{k}|{clabel(c)}", r)
        agg_line(f"T1|{k}|5 cells", R); agg_line(f"T1|{k}|UD4 3 cells", R[:3])
    for k in KEYS[1:] + ["evtr5_rankboth", "ev_noexcl"]:
        pooled_pair(f"T1|{k} vs ev|UD4 3 cells", RES[k][:3], RES["ev"][:3]); pooled_pair(f"T1|{k} vs ev|all 5 cells", RES[k], RES["ev"])
        pooled_pair(f"T1|{k} vs ev|UD2 2 cells", RES[k][3:], RES["ev"][3:])
    # neighbour grid UD4 (all lt), T x RK
    G9 = [("UD4", T, RK, None) for T in (.535, .545, .555) for RK in (3, 4, 5)]
    GE = run_cells(G9, "ev"); G5 = run_cells(G9, "evtr5"); GR = run_cells(G9, "evtr5", rkey="evtr5")
    agg_line("T1grid|ev|UD4 9 cells", GE); agg_line("T1grid|evtr5|UD4 9 cells", G5); agg_line("T1grid|evtr5 rank+sort|UD4 9 cells", GR)
    for c, a, b in zip(G9, GE, G5): P(f"T1gridcell|{clabel(c)}|ev {stats(a)['roi']:+.1f} (H1 {stats(a)['h1']:+.1f} H2 {stats(a)['h2']:+.1f})|evtr5 {stats(b)['roi']:+.1f} (H1 {stats(b)['h1']:+.1f} H2 {stats(b)['h2']:+.1f})")
    pooled_pair("T1grid|evtr5 vs ev|UD4 9 cells", G5, GE); pooled_pair("T1grid|evtr5 rank+sort vs ev|UD4 9 cells", GR, GE)
    # placebo: permute bl10 among the day's candidates (union of the 3 UD4 primary cells)
    cand = collections.defaultdict(dict)
    for nm, T, RK, lts in UD_CELLS[:3]:
        for d, ls in pool("UD", "ev", T, RK, lts, True).items():
            for l in ls: cand[d][id(l)] = l
    act = pooled_pair("T1|placebo-reference evtr5 vs ev|UD4 3 cells", RES["evtr5"][:3], RES["ev"][:3])[0]; pl = []
    for _ in range(NPLC):
        PERM = {}
        for d, dd in cand.items():
            ls = list(dd.values()); vals = np.array([l["bl10"] for l in ls]); rng.shuffle(vals)
            for l, v in zip(ls, vals): PERM[id(l)] = float(v)
        mod = lambda x, sk: x["ev"] * math.exp(5 * (PERM.get(id(x), x["bl10"]) - .5))
        pl.append(mean_du(run_cells(UD_CELLS[:3], "ev", mod=mod), RES["ev"][:3]))
    pl = np.array(pl); P(f"T1PLACEBO|actual du/day={act:+.3f}|placebo mean={pl.mean():+.3f} sd={pl.std():.3f} p90={np.percentile(pl,90):+.3f} max={pl.max():+.3f}|actual rank {int((pl>=act).sum())}/{len(pl)} placebos at or above")
    # leg-level gradient inside pool (UD4 T.545 RK4)
    pl_ = [l for ls in pool("UD", "ev", .545, 4, None, True).values() for l in ls]
    for lab, flt in (("H1", lambda l: l["d"] < S2), ("H2", lambda l: l["d"] >= S2)):
        cells = []
        for lo, hi in ((0, .4), (.4, .5), (.5, .6), (.6, 1.01)):
            s = [l for l in pl_ if flt(l) and lo <= l["bl10"] < hi]
            cells.append(f"bl[{lo},{hi}) n={len(s)} v={np.mean([l['won']*l['mm'] for l in s]):.3f}" if len(s) >= 20 else f"n={len(s)}")
        P(f"T1LEG|pool UD4 .545/4|{lab}|" + " | ".join(cells))
    # ---- task 2: per-prop A, PIT, leakage audit
    for k in ("ptr", "pittr", "pitev", "hpev"):
        RES[k] = run_cells(UD_CELLS, k)
        for c, r in zip(UD_CELLS, RES[k]): emit(f"T2|{k}|{clabel(c)}", r)
        agg_line(f"T2|{k}|5 cells", RES[k])
        pooled_pair(f"T2|{k} vs evtr5|UD4 3 cells", RES[k][:3], RES["evtr5"][:3]); pooled_pair(f"T2|{k} vs evtr5|all 5 cells", RES[k], RES["evtr5"]); pooled_pair(f"T2|{k} vs ev|all 5 cells", RES[k], RES["ev"])
    P("PROPA|" + ",".join(f"{k}:{v:.1f}" for k, v in sorted(fit_pa("UD", "ev", D("2026-12-01"), "bl10").items())))
    A_ = [l for l in L if l["rk"] <= 5 and l["pit"] is not None and 0 < l["hre"] < 1 and l["d"] >= D("2025-10-21")]
    for sub, flt in (("ALL rk<=5", lambda l: True), ("REG rk<=5", lambda l: l["lt"] == "regular"), ("POOL .545/4", None)):
        S = A_ if flt else [l for l in pl_ if l["pit"] is not None]
        if flt: S = [l for l in S if flt(l)]
        for sea, sf in (("25/26", lambda l: l["d"] < S2), ("26/27", lambda l: l["d"] >= S2)):
            Q = [l for l in S if sf(l)]
            if len(Q) < 500: continue
            y = np.array([l["won"] for l in Q]); h = np.array([l["hre"] for l in Q]); pt = np.array([l["pit"] for l in Q]); keys = [(l["pid"], l["d"], l["prop"], l["side"], l["line"]) for l in Q]
            pg = np.array([FEATC[k]["pit_lag"] if FEATC[k]["pit_lag"] is not None else np.nan for k in keys]); pk = np.array([FEATC[k]["pit_leak"] if FEATC[k]["pit_leak"] is not None else np.nan for k in keys]); ok = ~np.isnan(pg) & ~np.isnan(pk)
            P(f"T2PIT|{sub}|{sea}|n={len(Q)}|AUC hre={auc(y,h):.4f} pit(strict)={auc(y,pt):.4f} pit_lag3d={auc(y[ok],pg[ok]):.4f} pit_LEAK_control(includes game day)={auc(y[ok],pk[ok]):.4f}|brier hre={((h-y)**2).mean():.4f} pit={((pt-y)**2).mean():.4f} leak={((pk[ok]-y[ok])**2).mean():.4f}")
            b, se = irls(np.column_stack([lg(h), lg(pt)]), y); P(f"T2PITLR|{sub}|{sea}|coef logit hre {b[1]:+.3f}({se[1]:.3f}) pit {b[2]:+.3f}({se[2]:.3f})")
    ms = [FEATC[k]["match"] for k in FEATC if FEATC[k]["match"] is not None]; nr = np.mean([FEATC[k]["norow"] for k in FEATC])
    P(f"T2ALIGN|single-stat legs with game-day row: n={len(ms)} outcome consistency (stat vs line vs won) = {100*np.mean(ms):.2f}% | share of legs with NO pgl row on game date={100*nr:.1f}% | duplicate (player,date) rows in pgl={PGL_DUP[0]}")
    mx = 0; viol = 0
    for k in list(FEATC)[:3000]:
        p = PA.get(k[0])
        if p is None: continue
        i = bisect.bisect_left(p["d"], k[1]); viol += int(i > 0 and p["d"][i - 1] >= k[1]); mx += 1
    P(f"T2STRICT|sampled {mx} legs: rows used for pit with date >= game date = {viol} (must be 0)")

# ====================================================== T3 (PP5)
def t3():
    PPT = (.54, .545, .55, .555); PPR = (3, 4, 5, 6); cells = [(T, RK) for T in PPT for RK in PPR]
    KEYS = ["ev", "w5a5", "w10a5", "w20a5", "w10a2", "w10a8", "ptr", "ptr20", "ptr5"]
    for ns in (3, 6):
        RES = {}
        for k in KEYS: RES[k] = [run_cfg(pool("PP", "ev", T, RK, None, False), 5, ns, "PP", False, k) for T, RK in cells]
        RES["w10a5_rankboth"] = [run_cfg(pool("PP", "w10a5", T, RK, None, False), 5, ns, "PP", False, "w10a5") for T, RK in cells]
        for k, R in RES.items():
            agg_line(f"T3|PP5x{ns}|{k}|16 cells", R)
            for T in PPT: agg_line(f"T3|PP5x{ns}|{k}|T{T} (4 RK)", [r for (t_, _), r in zip(cells, R) if t_ == T])
        for k in KEYS[1:] + ["w10a5_rankboth"]: pooled_pair(f"T3|PP5x{ns}|{k} vs ev|16 cells", RES[k], RES["ev"])
        for c, a, b in zip(cells, RES["ev"], RES["w10a5"]):
            sa, sb = stats(a), stats(b)
            if sa and sb: P(f"T3cell|PP5x{ns}|T{c[0]} RK{c[1]}|ev {sa['roi']:+.1f} (H1 {sa['h1']:+.1f} H2 {sa['h2']:+.1f} DD {sa['dd']:.0f})|w10a5 {sb['roi']:+.1f} (H1 {sb['h1']:+.1f} H2 {sb['h2']:+.1f} DD {sb['dd']:.0f})|spd {sa['spd']:.2f}")
    L = [l for ls in pool("PP", "ev", .55, 5, None, False).values() for l in ls]
    for lab, flt in (("H1", lambda l: l["d"] < S2), ("H2", lambda l: l["d"] >= S2)):
        cl = []
        for lo, hi in ((0, .4), (.4, .5), (.5, .6), (.6, 1.01)):
            s = [l for l in L if flt(l) and lo <= l["bl10"] < hi]; cl.append(f"bl10[{lo},{hi}) n={len(s)} v={np.mean([l['won'] for l in s]):.3f}" if len(s) >= 20 else f"n={len(s)}")
        P(f"T3LEG|PP pool .55/5|{lab}|" + " | ".join(cl))
    P("PROPA_PP|" + ",".join(f"{k}:{v:.1f}" for k, v in sorted(fit_pa("PP", "ev", D("2026-12-01"), "bl10").items())))

# ====================================================== T4 (teammate absence)
FO = {}; OUTSET = {}
def build_abs():
    load_pgl()
    nrow = 0
    for d, nm, tm, st, rc in conn.execute("""select distinct on (game_date, player_name) game_date, player_name, team, status, reason_class from nba_daily.injury_report_snapshots
        where status <> 'NOT_YET_SUBMITTED' and game_date>=date '2025-06-01' and snapshot_ts <= ((game_date::timestamp + interval '21 hours 30 minutes') at time zone 'UTC')
        order by game_date, player_name, snapshot_ts desc"""):
        nrow += 1
        n2 = nm
        if "," in nm: a, b = nm.split(",", 1); n2 = b.strip() + " " + a.strip()
        pid = NM2PID.get(norm(n2))
        if pid is not None: OUTSET[(d, pid)] = st
    P(f"ABS|as-of rows={nrow}|mapped players-days={len(OUTSET)}")
    fresh = collections.defaultdict(lambda: dict(m=0.0, pts=0.0, ast=0.0, reb=0.0, star=0, n=0)); old = collections.defaultdict(lambda: dict(m=0.0, pts=0.0, ast=0.0, reb=0.0, star=0, n=0))
    tp = fp = 0
    for (d, pid), st in OUTSET.items():
        if st != "Out": continue
        p = PA.get(pid)
        if p is None: continue
        i = bisect.bisect_left(p["d"], d)
        if i < 5: continue
        tm = p["tm"][i - 1]; a10 = slice(max(0, i - 10), i); am = float(p["min"][a10].mean())
        if am < 12: continue
        tds = TDL.get(tm, []); k = bisect.bisect_left(tds, d); prev5 = tds[max(0, k - 5):k]; app = sum(1 for x in prev5 if pid in TPLAY.get((tm, x), ()))
        tgt = fresh if app >= 3 else old; f = tgt[(d, tm)]; f["m"] += am; f["pts"] += float(p["pts"][a10].mean()); f["ast"] += float(p["ast"][a10].mean()); f["reb"] += float(p["reb"][a10].mean()); f["n"] += 1; f["star"] += int(am >= 28)
    FO["fresh"] = fresh; FO["old"] = old
    # validation: did listed-Out rotation players actually sit; late scratches not listed
    # player rows exist only if played; sitters need their team's game dates: team games where pid did not appear but was a rotation player in team's previous game
    for sea, lo, hi in (("25/26", D("2025-10-21"), S2), ("26/27", S2, D("2026-12-17"))):
        listed_sat = listed_play = unl_sat = 0
        for tm, tds in TDL.items():
            for k, d in enumerate(tds):
                if not (lo <= d < hi) or k < 6: continue
                prevp = TPLAY.get((tm, tds[k - 1]), set()); today = TPLAY.get((tm, d), set())
                for pid in prevp:
                    p = PA.get(pid)
                    if p is None: continue
                    i = bisect.bisect_left(p["d"], d)
                    if i < 10 or p["min"][i - 10:i].mean() < 15: continue
                    sat = pid not in today; lst = OUTSET.get((d, pid)) == "Out"
                    if lst and sat: listed_sat += 1
                    elif lst and not sat: listed_play += 1
                    elif sat: unl_sat += 1
        P(f"ABSVAL|{sea}|rotation (L10 min>=15, played prior team game) players: listed Out & sat={listed_sat}, listed Out but played={listed_play}, sat but not listed Out (late/unknown)={unl_sat}|precision={100*listed_sat/max(listed_sat+listed_play,1):.0f}% recall={100*listed_sat/max(listed_sat+unl_sat,1):.0f}%")
LOSTP = {"points": ("pts",), "assists": ("ast",), "rebounds": ("reb",), "pra": ("pts", "ast", "reb"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("ast", "reb")}
def absval(l, kind="fresh"):
    f = FO[kind].get((l["d"], l["team"]))
    if not f: return 0.0, 0.0, 0
    st = LOSTP.get(l["prop"]); lp = sum(f[s] for s in st) if st else 0.0
    return f["m"], lp, f["star"]
def t4():
    build_abs(); L = getlegs("UD", "ev")
    for l in L:
        l["lm"], l["lp"], l["lstar"] = absval(l, "fresh"); l["lm_old"], _, _ = absval(l, "old"); l["z"] = min(l["lm"], 45) / 15.0
    # leg level
    S = [l for l in L if l["rk"] <= 5 and l["team"] is not None and l["d"] >= D("2025-10-21") and l["prop"] in LOSTP]
    pl_ = {id(l) for ls in pool("UD", "ev", .545, 4, None, True).values() for l in ls}
    for sub, SS in (("ALL rk<=5 (single+combo props)", S), ("POOL UD4 .545/4", [l for l in L if id(l) in pl_])):
        for sea, sf in (("25/26", lambda l: l["d"] < S2), ("26/27", lambda l: l["d"] >= S2)):
            for side in ("over", "under"):
                row = []
                for lo, hi, nm in ((0, 0.01, "none"), (0.01, 15, "<15m"), (15, 30, "15-30m"), (30, 999, ">=30m")):
                    Q = [l for l in SS if sf(l) and l["side"] == side and lo <= l["lm"] < hi]
                    if len(Q) < 30: row.append(f"{nm} n={len(Q)}"); continue
                    r = np.array([l["won"] - l["hre"] for l in Q]); v = np.array([l["won"] * l["mm"] for l in Q])
                    row.append(f"{nm} n={len(Q)} won={np.mean([l['won'] for l in Q]):.3f} resid={r.mean():+.3f}(se {r.std()/math.sqrt(len(r)):.3f}) v={v.mean():.3f}")
                P(f"T4LEG|{sub}|{sea}|{side}|" + " | ".join(row))
    # LR with placebo
    for sub, SS in (("ALL rk<=5", S), ("POOL UD4 .545/4", [l for l in L if id(l) in pl_])):
        for sea, sf in (("25/26", lambda l: l["d"] < S2), ("26/27", lambda l: l["d"] >= S2), ("both", lambda l: True)):
            Q = [l for l in SS if sf(l) and 0 < l["hre"] < 1]
            if len(Q) < 800: continue
            y = np.array([l["won"] for l in Q]); h = lg([l["hre"] for l in Q]); z = np.array([l["z"] for l in Q]); ov = np.array([1.0 if l["side"] == "over" else 0.0 for l in Q]); dd = np.array([l["d"].toordinal() for l in Q])
            b, se = irls(np.column_stack([h, z * ov, z * (1 - ov)]), y); tobs = (b[2] / se[2], b[3] / se[3])
            tp = []
            for _ in range(NPLC * 5):
                zp = z.copy()
                for dv in np.unique(dd):
                    m = dd == dv
                    zp[m] = rng.permutation(z[m])
                bb, ss = irls(np.column_stack([h, zp * ov, zp * (1 - ov)]), y, it=12); tp.append((bb[2] / ss[2], bb[3] / ss[3]))
            tp = np.array(tp)
            P(f"T4LR|{sub}|{sea}|n={len(Q)}|coef over {b[2]:+.3f}(t={tobs[0]:+.2f}) under {b[3]:+.3f}(t={tobs[1]:+.2f}) hre {b[1]:+.2f}|placebo |t| exceed: over {100*np.mean(np.abs(tp[:,0])>=abs(tobs[0])):.0f}% under {100*np.mean(np.abs(tp[:,1])>=abs(tobs[1])):.0f}% (placebo sd t {tp[:,0].std():.2f}/{tp[:,1].std():.2f})")
    # slip level (fill key = evtr5 x absence multiplier), pooled paired vs evtr5 and vs ev, placebo
    cells = UD_CELLS[:3] + UD_CELLS[4:]
    base = run_cells(cells, "evtr5"); ev0 = run_cells(cells, "ev")
    def sgn(l): return 1 if l["side"] == "over" else -1
    for g in (.05, .10, .20):
        mod = lambda x, sk, g=g: x["evtr5"] * math.exp(g * sgn(x) * x["z"])
        R = run_cells(cells, "evtr5", mod=mod); agg_line(f"T4SLIP|evtr5*exp({g}*sgn*z)|4 cells", R)
        for c, r in zip(cells, R): emit(f"T4SLIP|g={g}|{clabel(c)}", r)
        pooled_pair(f"T4SLIP|g={g} vs evtr5", R, base); pooled_pair(f"T4SLIP|g={g} vs ev", R, ev0)
    vet = lambda c: not (c["side"] == "under" and c["lm"] >= 30)
    R = run_cells(cells, "evtr5", flt=vet); agg_line("T4SLIP|veto Under when teammate minutes out>=30|4 cells", R); pooled_pair("T4SLIP|veto Under(lm>=30) vs evtr5", R, base)
    vo = lambda c: not (c["side"] == "over" and c["lm"] >= 30)
    R = run_cells(cells, "evtr5", flt=vo); pooled_pair("T4SLIP|veto Over(lm>=30) vs evtr5 (sign check)", R, base)
    cand = collections.defaultdict(dict)
    for nm, T, RK, lts in cells:
        for d, ls in pool("UD", "ev", T, RK, lts, True).items():
            for l in ls: cand[d][id(l)] = l
    act = None; pl = []
    g = .10; modA = lambda x, sk: x["evtr5"] * math.exp(g * sgn(x) * x["z"])
    RA = run_cells(cells, "evtr5", mod=modA); dA = mean_du(RA, base)
    for _ in range(NPLC):
        ZP = {}
        for d, dd in cand.items():
            ls = list(dd.values()); vals = np.array([l["z"] for l in ls]); rng.shuffle(vals)
            for l, v in zip(ls, vals): ZP[id(l)] = float(v)
        modP = lambda x, sk: x["evtr5"] * math.exp(g * sgn(x) * ZP.get(id(x), x["z"]))
        RP = run_cells(cells, "evtr5", mod=modP); pl.append(mean_du(RP, base))
    pl = np.array(pl); P(f"T4PLACEBO|g=.10 actual du/day vs evtr5={dA:+.3f}|placebo (z shuffled within day) mean={pl.mean():+.3f} sd={pl.std():.3f} max={pl.max():+.3f}|{int((pl>=dA).sum())}/{len(pl)} placebos >= actual")
    # old (long-term) absences as negative control
    for l in L: l["z_old"] = min(l["lm_old"], 45) / 15.0
    modO = lambda x, sk: x["evtr5"] * math.exp(.10 * sgn(x) * x["z_old"]); R = run_cells(cells, "evtr5", mod=modO); pooled_pair("T4SLIP|NEGATIVE CONTROL long-term absences g=.10 vs evtr5", R, base)
    # share of pool legs touched
    PP_ = [l for ls in pool("UD", "ev", .545, 4, None, True).values() for l in ls]
    P(f"T4COV|pool UD4 .545/4 legs={len(PP_)}|with fresh teammate-Out minutes>0: {100*np.mean([l['lm']>0 for l in PP_]):.0f}%|>=15m: {100*np.mean([l['lm']>=15 for l in PP_]):.0f}%|>=30m: {100*np.mean([l['lm']>=30 for l in PP_]):.0f}%")

# ====================================================== T5 (layering + nested)
NAMES = {"Atlanta Hawks": ["ATL"], "Boston Celtics": ["BOS"], "Brooklyn Nets": ["BKN", "BRK"], "Charlotte Hornets": ["CHA", "CHO"], "Chicago Bulls": ["CHI"], "Cleveland Cavaliers": ["CLE"], "Dallas Mavericks": ["DAL"], "Denver Nuggets": ["DEN"], "Detroit Pistons": ["DET"], "Golden State Warriors": ["GSW", "GS"], "Houston Rockets": ["HOU"], "Indiana Pacers": ["IND"], "Los Angeles Clippers": ["LAC"], "Los Angeles Lakers": ["LAL"], "Memphis Grizzlies": ["MEM"], "Miami Heat": ["MIA"], "Milwaukee Bucks": ["MIL"], "Minnesota Timberwolves": ["MIN"], "New Orleans Pelicans": ["NOP", "NO"], "New York Knicks": ["NYK", "NY"], "Oklahoma City Thunder": ["OKC"], "Orlando Magic": ["ORL"], "Philadelphia 76ers": ["PHI"], "Phoenix Suns": ["PHX", "PHO"], "Portland Trail Blazers": ["POR"], "Sacramento Kings": ["SAC"], "San Antonio Spurs": ["SAS", "SA"], "Toronto Raptors": ["TOR"], "Utah Jazz": ["UTA", "UTAH"], "Washington Wizards": ["WAS", "WSH"]}
CANON = {n: a[0] for n, a in NAMES.items()}; ABB = {x: a[0] for a in NAMES.values() for x in a}
def minutes_model():
    """port of research_online4 ridge minutes model (PRE variant, monthly refit, walk-forward); returns dict (pid, date) -> (dm_pre)"""
    import statistics as st
    tot = collections.defaultdict(list); spr = collections.defaultdict(list)
    for d, h, a, m, o, p in conn.execute("select game_date,home_team,away_team,market,outcome,point from nba_market.game_lines_snapshots where snapshot_label='morning' and market in ('totals','spreads') and point is not null and game_date>=date '2025-07-01'"):
        c = CANON.get(h)
        if not c: continue
        if m == "totals" and str(o).lower() == "over": tot[(d, c)].append(float(p))
        elif m == "spreads" and o == h: spr[(d, c)].append(float(p))
    TOT = {k: st.median(v) for k, v in tot.items()}; SPR = {k: st.median(v) for k, v in spr.items()}
    G = collections.defaultdict(list); TG = collections.defaultdict(dict)
    for r in conn.execute("select replace(player_id,'nba_',''), game_date, team_id, matchup, min, game_id from nba_stats.player_game_log where game_date>=date '2024-10-01' and min is not null order by game_date"):
        pid, d, tm, mu, mi, gid = r; mi = float(mi or 0)
        home = " vs. " in mu; ab = mu.split()[0]; opp = mu.split()[-1]; G[pid].append((d, mi, tm, ab, opp, home, gid))
        TG[gid].setdefault(ab, d)
    TL = collections.defaultdict(list)
    for gid, tt in TG.items():
        for ab, d in tt.items(): TL[ab].append(d)
    TLD = {ab: sorted(v) for ab, v in TL.items()}
    X = []; Y = []; KEY = []; DA = []; B10 = []
    for pid, gl in G.items():
        for i in range(10, len(gl)):
            d, mi, tm, ab, opp, home, gid = gl[i]; prev = gl[max(0, i - 30):i]
            if len(prev) < 10: continue
            m = [x[1] for x in prev]; m10 = np.mean(m[-10:]); m5 = np.mean(m[-5:]); m3 = np.mean(m[-3:]); m30 = np.mean(m); sd10 = np.std(m[-10:]); gap = (d - prev[-1][0]).days
            tld = TLD.get(ab, []); missed = max(0, bisect.bisect_left(tld, d) - bisect.bisect_right(tld, prev[-1][0])) if tld else 0
            hab = ABB.get(ab if home else opp); sp = SPR.get((d, hab)); tt = TOT.get((d, hab))
            if sp is not None: tsp = sp if home else -sp; ab_sp = abs(sp); fav = 1.0 if tsp < 0 else 0.0
            else: ab_sp = 0.0; fav = 0.0
            miss = 0.0 if sp is not None else 1.0; blow = max(ab_sp - 7, 0.0)
            X.append([m10, m5, m3, m30, sd10, min(gap, 7), 1.0 if gap <= 1 else 0.0, min(missed, 6), 1.0 if home else 0.0, ab_sp, blow, fav, miss, m10 / 36 * blow, m10 / 36 * ab_sp, 1.0 if m10 >= 28 else 0.0, (tt or 220.0) / 220 - 1, m10 * miss])
            Y.append(mi); KEY.append((pid, d)); DA.append(d.toordinal()); B10.append(m10)
    X = np.array(X); Y = np.array(Y); DA = np.array(DA); B10 = np.array(B10)
    def fit(A, y, lam=20.0):
        mu = A.mean(0); sd = A.std(0) + 1e-9; Z = np.c_[(A - mu) / sd, np.ones(len(A))]; R = lam * np.eye(Z.shape[1]); R[-1, -1] = 0
        return mu, sd, np.linalg.solve(Z.T @ Z + R, Z.T @ y)
    def pred(mod, A): mu, sd, w = mod; return np.c_[(A - mu) / sd, np.ones(len(A))] @ w
    PRE = np.full(len(Y), np.nan)
    for yy, mo in sorted({(dt.date.fromordinal(int(x)).year, dt.date.fromordinal(int(x)).month) for x in DA if x >= D("2025-07-01").toordinal()}):
        s_ = dt.date(yy, mo, 1).toordinal(); e_ = dt.date(yy + (mo == 12), mo % 12 + 1, 1).toordinal(); tr = DA < s_; te = (DA >= s_) & (DA < e_)
        if tr.sum() < 5000 or te.sum() == 0: continue
        PRE[te] = pred(fit(X[tr], Y[tr]), X[te])
    out = {}
    for j, k in enumerate(KEY):
        if not np.isnan(PRE[j]) and B10[j] > 0: out[k] = (PRE[j] - B10[j]) / B10[j]
    ok = ~np.isnan(PRE) & (DA >= D("2025-11-01").toordinal()); P(f"MINMODEL|player-games={len(Y)}|scored={int(ok.sum())}|MAE L10={np.abs(Y-B10)[ok].mean():.2f} ridge={np.abs(Y-PRE)[ok].mean():.2f}")
    return out
def t5():
    load_pgl(); DM = minutes_model(); L = getlegs("UD", "ev"); attach(L); build_abs()
    for l in L:
        l["dm"] = DM.get((l["pid"], l["d"])); l["lm"], _, _ = absval(l, "fresh"); l["z"] = min(l["lm"], 45) / 15.0
    sgn = lambda x: 1 if x["side"] == "over" else -1
    cells = UD_CELLS[:3] + UD_CELLS[4:]; names_c = [clabel(c) for c in cells]
    def keymod(kname):
        if kname == "evtr5": return lambda x: x["evtr5"]
        if kname == "ptr": return lambda x: x["ptr"]
        if kname == "evabs": return lambda x: x["evtr5"] * math.exp(.05 * sgn(x) * x["z"])
    def lay(kname, lname):
        kf = keymod(kname)
        if lname == "none": return dict(mod=lambda x, sk: kf(x), flt=None)
        if lname == "mr": return dict(mod=lambda x, sk: kf(x) * math.exp(2 * sgn(x) * (x["mr"] - 1)), flt=None)
        if lname == "veto12": return dict(mod=lambda x, sk: kf(x), flt=lambda c: not (c["side"] == "over" and c["dm"] is not None and c["dm"] <= -.12))
        if lname == "veto5": return dict(mod=lambda x, sk: kf(x), flt=lambda c: not (c["side"] == "over" and c["dm"] is not None and c["dm"] <= -.05))
        if lname == "mr+veto12": return dict(mod=lambda x, sk: kf(x) * math.exp(2 * sgn(x) * (x["mr"] - 1)), flt=lambda c: not (c["side"] == "over" and c["dm"] is not None and c["dm"] <= -.12))
    KEYS = ["evtr5", "ptr", "evabs"]; LAY = ["none", "mr", "veto12", "veto5", "mr+veto12"]; RES = {}
    for k in KEYS:
        for ly in LAY:
            cfg = lay(k, ly); RES[(k, ly)] = run_cells(cells, "ev", mod=cfg["mod"], flt=cfg["flt"])
    ev0 = run_cells(cells, "ev")
    for (k, ly), R in RES.items():
        agg_line(f"T5|{k}+{ly}|4 cells", R); pooled_pair(f"T5|{k}+{ly} vs evtr5 alone", R, RES[("evtr5", "none")]); pooled_pair(f"T5|{k}+{ly} vs ev", R, ev0)
    # coverage of the veto
    PP_ = [l for ls in pool("UD", "ev", .545, 4, None, True).values() for l in ls]
    P(f"T5COV|pool legs={len(PP_)}|Over with dm<=-12%: {sum(1 for l in PP_ if l['side']=='over' and l['dm'] is not None and l['dm']<=-.12)}|<=-5%: {sum(1 for l in PP_ if l['side']=='over' and l['dm'] is not None and l['dm']<=-.05)}|dm known {100*np.mean([l['dm'] is not None for l in PP_]):.0f}%")
    for sea, sf in (("H1", lambda l: l["d"] < S2), ("H2", lambda l: l["d"] >= S2)):
        f_ = [l for l in PP_ if sf(l) and l["side"] == "over" and l["dm"] is not None and l["dm"] <= -.12]; o_ = [l for l in PP_ if sf(l) and l["side"] == "over" and l["dm"] is not None and l["dm"] > -.12]
        if len(f_) >= 10: P(f"T5LEG|{sea}|Over dm<=-12% n={len(f_)} won={np.mean([l['won'] for l in f_]):.3f} v={np.mean([l['won']*l['mm'] for l in f_]):.3f} vs rest n={len(o_)} won={np.mean([l['won'] for l in o_]):.3f} v={np.mean([l['won']*l['mm'] for l in o_]):.3f}")
    # nested selection: month m uses only days before m; layer 1 = key (evtr5/ptr/evabs) by prior PnL (layer-2 none), layer 2 = minutes layer given chosen key by prior PnL
    months = sorted({(d.year, d.month) for r in RES[("evtr5", "none")] for d in r})
    def pnl_before(R, lo): return sum(v[0] for d, v in R.items() if d < lo)
    chosen = []; nested = [dict() for _ in cells]; fixed = [dict() for _ in cells]
    for ci in range(len(cells)):
        for (y, m) in months:
            lo = D(f"{y}-{m:02d}-01"); hi = D(f"{y + (m == 12)}-{m % 12 + 1:02d}-01")
            if lo < D("2026-03-01"): continue
            kbest = max(KEYS, key=lambda k: pnl_before(RES[(k, "none")][ci], lo)); lbest = max(LAY, key=lambda ly: pnl_before(RES[(kbest, ly)][ci], lo))
            chosen.append((ci, y, m, kbest, lbest))
            for d, v in RES[(kbest, lbest)][ci].items():
                if lo <= d < hi: nested[ci][d] = v
            for d, v in RES[("evtr5", "none")][ci].items():
                if lo <= d < hi: fixed[ci][d] = v
    P("T5NESTED|chosen (cell,y-m,key,layer)|" + ";".join(f"{c}:{y}-{m:02d}:{k}+{l}" for c, y, m, k, l in chosen if c == 0))
    evm = [{d: v for d, v in r.items() if d >= D("2026-03-01")} for r in ev0]
    for lab, R in (("nested key+layer", nested), ("fixed evtr5 (same days)", fixed), ("ev live key (same days)", evm)): agg_line(f"T5NEST|{lab}|4 cells from 2026-03", R)
    pooled_pair("T5NEST|nested vs fixed evtr5", nested, fixed); pooled_pair("T5NEST|nested vs ev", nested, evm)

# ====================================================== T6 (follow-up: RK x T grid, exclusion decomposition, final sets, ladders, portfolios)
def merge(*Rs):
    out = {}
    for R in Rs:
        for d, (u, n) in R.items():
            a = out.get(d, (0.0, 0)); out[d] = (a[0] + u, a[1] + n)
    return out
def t6():
    getlegs("UD", "ev")
    Ts = (.535, .54, .545, .55, .555); RKs = (2, 3, 4, 5); G = [("UD4", T, RK, None) for T in Ts for RK in RKs]
    E0 = run_cells(G, "ev"); E5 = run_cells(G, "evtr5")
    byrk = lambda R, rk: [r for c, r in zip(G, R) if c[2] == rk]
    for rk in RKs:
        agg_line(f"T6grid|UD4x3 ev RK{rk}|5 T", byrk(E0, rk)); agg_line(f"T6grid|UD4x3 evtr5 RK{rk}|5 T", byrk(E5, rk))
    for a, b in ((3, 4), (2, 3), (4, 5)):
        pooled_pair(f"T6grid|ev RK{a} vs RK{b}|5 T", byrk(E0, a), byrk(E0, b)); pooled_pair(f"T6grid|evtr5 RK{a} vs RK{b}|5 T", byrk(E5, a), byrk(E5, b))
    pooled_pair("T6grid|evtr5 RK3 vs ev RK4 (live)|5 T", byrk(E5, 3), byrk(E0, 4)); pooled_pair("T6grid|evtr5 RK4 vs ev RK4 (live)|5 T", byrk(E5, 4), byrk(E0, 4)); pooled_pair("T6grid|evtr5 vs ev|all 20 cells", E5, E0)
    # exclusion decomposition
    C6 = UD_CELLS[:3] + UD_CELLS[3:]
    for ex in (True, "pred", "hide", False):
        for k in ("ev", "evtr5"):
            R = run_cells(C6, k, excl=ex); agg_line(f"T6excl|excl={ex}|{k}|5 cells", R)
            for c, r in zip(C6[:3], R[:3]): emit(f"T6excl|excl={ex}|{k}|{clabel(c)}", r)
    for ex in ("pred", "hide", False):
        pooled_pair(f"T6excl|ev excl={ex} vs ev excl=True|5 cells", run_cells(C6, "ev", excl=ex), run_cells(C6, "ev", excl=True))
    # final sets, single-cell pairs
    FIN = [("UD4", .545, 4, None), ("UD4", .545, 3, None), ("UD2", .54, 5, None)]
    for c in FIN:
        a = run_cells([c], "ev"); b = run_cells([c], "evtr5"); emit(f"T6fin|ev|{clabel(c)}", a[0]); emit(f"T6fin|evtr5|{clabel(c)}", b[0]); pooled_pair(f"T6fin|evtr5 vs ev|{clabel(c)}", b, a)
    for T, RK in ((.55, 5), (.55, 4), (.54, 5)):
        r = run_cfg(pool("PP", "ev", T, RK, None, False), 5, 3, "PP", False, "ev"); emit(f"T6fin|PP5x3 ev|T{T} RK{RK}", r)
    # ladders (volume)
    for nm, T, RK, ns_list in (("UD4", .545, 4, (3, 4, 6, 8)), ("UD4", .545, 3, (3, 4, 6, 8)), ("UD2", .54, 5, (3, 4, 6, 8))):
        size, _, price, power = cfg_of(nm)
        for k in ("ev", "evtr5"):
            for ns in ns_list: emit(f"T6lad|{nm} T{T} RK{RK} x{ns}|{k}", run_cfg(pool("UD", "ev", T, RK, None, True), size, ns, price, power, k))
    for ns in (3, 4, 6, 10): emit(f"T6lad|PP5 T.55 RK5 x{ns}|ev", run_cfg(pool("PP", "ev", .55, 5, None, False), 5, ns, "PP", False, "ev"))
    # portfolios (independent pools; UD4 / UD2 / PP5 as in the builder)
    pp3 = run_cfg(pool("PP", "ev", .55, 5, None, False), 5, 3, "PP", False, "ev"); pp4 = run_cfg(pool("PP", "ev", .55, 5, None, False), 5, 4, "PP", False, "ev")
    def ud(nm, T, RK, k, ns=3): size, _, price, power = cfg_of(nm); return run_cfg(pool("UD", "ev", T, RK, None, True), size, ns, price, power, k)
    P0 = merge(ud("UD4", .545, 4, "ev"), ud("UD2", .54, 5, "ev"), pp3)
    P1 = merge(ud("UD4", .545, 4, "evtr5"), ud("UD2", .54, 5, "evtr5"), pp3)
    P2 = merge(ud("UD4", .545, 3, "evtr5"), ud("UD2", .54, 5, "evtr5"), pp3)
    P3 = merge(ud("UD4", .545, 3, "evtr5", 4), ud("UD2", .54, 5, "evtr5", 6), pp4)
    P4 = merge(ud("UD4", .545, 4, "evtr5"), ud("UD2", .54, 5, "evtr5"))
    P5 = merge(ud("UD4", .545, 4, "ev"), ud("UD2", .54, 5, "ev"))
    for lab, R in (("PORT live ev: UD4 RK4 + UD2 + PP5x3", P0), ("PORT evtr5: UD4 RK4 + UD2 + PP5x3", P1), ("PORT evtr5: UD4 RK3 + UD2 + PP5x3", P2), ("PORT evtr5: UD4 RK3 x4 + UD2 x6 + PP5 x4", P3), ("PORT UD only evtr5: UD4 RK4 + UD2", P4), ("PORT UD only ev: UD4 RK4 + UD2", P5)): emit(f"T6{lab}", R)
    pooled_pair("T6PORT evtr5 RK4 set vs live ev set", [P1], [P0]); pooled_pair("T6PORT evtr5 RK3 set vs live ev set", [P2], [P0]); pooled_pair("T6PORT UD-only evtr5 vs ev", [P4], [P5])
    # monthly consistency of evtr5 - ev
    for c in FIN:
        a = run_cells([c], "ev")[0]; b = run_cells([c], "evtr5")[0]; mon = collections.defaultdict(float)
        for d in set(a) | set(b): mon[(d.year, d.month)] += b.get(d, (0, 0))[0] - a.get(d, (0, 0))[0]
        P(f"T6mon|{clabel(c)}|evtr5-ev units by month: " + " ".join(f"{y}-{m:02d}:{v:+.1f}" for (y, m), v in sorted(mon.items())) + f"|positive months {sum(1 for v in mon.values() if v>0)}/{len(mon)}")

if __name__ == "__main__":
    for md in MODES:
        P(f"=== MODE {md} ===")
        {"t1": t1, "t3": t3, "t4": t4, "t5": t5, "t6": t6}[md]()
    P("DONE")
