#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 5 (front: trailings & rankings): ONE COMMON EVALUATOR for the UD2 / UD4 conflict.
Builder v3.5/3.6 logic: key K = hit_rate (hit_rate_d, else hre) x MM (MM = mult/1.7857) for bucket rank AND fill sort; tie-break (-K, -hd, pid asc);
qualification = pooled n>=60 and v=avg(won*MM)>=T with 26/27 veto (n2>=15 and v2<T) = r3 rule B60, re-qualified every month from PRIOR months only;
fill: cap 2/player/day, <=1 shared player between slips of the same set, distinct team per slip; INDEPENDENT pools per set (no cross-set sharing);
UD legs flagged prediction_market/hide in nba_market.ud_line_flags (latest snapshot per key, builder v3.6 hygiene) are dropped AFTER rank slicing (ranks do not shift);
void model = EXACT expectation of iid 3.5%/leg voids (n2<2 refund, Flex n -> (n-v)-pick, 2 left = Std), no Monte Carlo.
Eval 2025-12-01..last graded day, 3 slips/day, 1u/slip. Cells store daily void-adjusted PnL + slip counts in nba_research.x_rank_r5_cells (analysis done offline).
MODE=grid  : SETS x TS x RKS x KEYS x LTS (key live|evtr|evtr_fill, lts all|rl = regular+lower_payout)  TIE=det|rand
MODE=trail : trailing-definition variants on the plateau cells (windows, EWMA, shrink prior strength, bucket-centred EB, game-log hit rate, tilt exponent) + leg-level per prop x rank slopes
Env: MODE TAG SETS TS RKS KEYS LTS TIE NSEED VARS"""
import os, collections, datetime as dt, math, json, re, unicodedata
import numpy as np, pandas as pd, psycopg
os.environ.setdefault("MODE", "grid")
import research_rank_r3 as R3
RP = R3.RP; tee = RP.tee; D = R3.D
MODE = os.environ["MODE"]
RP.TAG = os.environ.get("TAG", "r5_" + MODE)
TAG = RP.TAG
EVD0 = D("2025-12-01").toordinal(); SPLN = R3.SPL.toordinal(); VOID = 0.035
NSEED = int(os.environ.get("NSEED", "3"))
B60 = R3.RULES["B60"]
FLAGS_FROM = D("2026-10-20")
ST = {"UD2": (2, False, 3), "UD4": (4, True, 3), "UD2n2": (2, False, 2), "UD4n1": (4, True, 1)}
PO0, PO1 = D("2026-04-14"), D("2026-06-30"); PSM = os.environ.get("PSM", "pa"); NOFLAG = os.environ.get("NOFLAG") == "1"
PROP2MKT = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes",
            "steals": "player_steals", "blocks": "player_blocks", "stocks": "player_blocks_steals", "pra": "player_points_rebounds_assists",
            "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists",
            "points_q1": "player_points_q1", "rebounds_q1": "player_rebounds_q1", "assists_q1": "player_assists_q1", "points_h1": "player_points_h1",
            "pra_h1": "player_1h_pts_+_rebs_+_asts", "fantasy_score": "player_fantasy_points",
            "double_double": "player_to_record_a_double_double", "triple_double": "player_to_record_a_triple_double"}


def norm(n):
    n = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", n)
    return re.sub(r"[^a-z0-9]", "", n)


# ---------------------------------------------------------------- data
def load_ud():
    conn, df0, _ = R3.load("underdog", "UD", None)
    df = R3.add_live(conn, df0, "underdog")
    df = df.reset_index(drop=True)
    df["hdx"] = np.where(np.isfinite(df.hd.values), df.hd.values, df.hre.values)
    return conn, df


def flag_mask(conn, df):
    names = {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
    rows = conn.execute("""select game_date, player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
        select game_date, player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by game_date, player, base_market, line) mx
        from nba_market.ud_line_flags) t where fetched_at=mx group by 1,2,3,4""").fetchall()
    F = {(d, norm(p), bm, round(float(l), 2)): (bool(pr), bool(h)) for d, p, bm, l, pr, h in rows}
    nz = {}
    drop = np.zeros(len(df), bool); unver = np.zeros(len(df), bool); inwin = np.zeros(len(df), bool)
    for i, (d, pid, prop, line) in enumerate(zip(df.d.values, df.pid.values, df.prop.values, df.line.values)):
        if d < FLAGS_FROM: continue
        inwin[i] = True
        bm = PROP2MKT.get(prop)
        if bm is None: unver[i] = True; continue
        k = nz.get(pid)
        if k is None: k = nz[pid] = norm(names.get(pid))
        f = F.get((d, k, bm, round(float(line), 2)))
        if f is None: unver[i] = True; continue
        if f[0] or f[1]: drop[i] = True
    return drop, unver, inwin


def trail_bl(df, w, prior=None):
    """leak-free daily trailing win rate of the same (pid,prop,side,line_type): weights w[j-1] for the j-th previous BOARD day of that key
    (days the key appears). bl = (sum w x + 3*p0)/(sum w + 3), p0 = .5 (or prior array per row). Base = w=ones(10) = ROI-agent definition."""
    kc = ["pid", "prop", "side", "ltp"]
    dly = df.groupby(kc + ["d"], sort=False).won.mean().reset_index().sort_values(kc + ["d"]).reset_index(drop=True)
    pos = dly.groupby(kc, sort=False).cumcount().values; x = dly.won.values.astype(float); n = len(dly); ar = np.arange(n)
    num = np.zeros(n); den = np.zeros(n)
    for j in range(1, len(w) + 1):
        ok = pos >= j; src = np.maximum(ar - j, 0)
        num += np.where(ok, w[j - 1] * x[src], 0.0); den += np.where(ok, w[j - 1], 0.0)
    dly["num"] = num; dly["den"] = den
    m = df[kc + ["d"]].merge(dly[kc + ["d", "num", "den"]], on=kc + ["d"], how="left")
    assert len(m) == len(df)
    num = m.num.fillna(0).values; den = m.den.fillna(0).values
    p0 = 0.5 if prior is None else prior
    return (num + 3.0 * p0) / (den + 3.0), den


class Ctx:
    def __init__(s, df):
        s.df = df; s.E = R3.Eng(df, df.team.values); E = s.E
        pr = pd.Series(E.pid).rank(method="dense").values
        o = np.lexsort((pr, -df.hdx.values)); t = np.empty(E.n); t[o] = np.arange(E.n); s.det = t
        s.rnd = [np.random.RandomState(100 + i).rand(E.n) for i in range(NSEED)]
        s.cache = {}

    def P(s, kname, key, tid, tbk):
        k = (kname, tid)
        if k not in s.cache: s.cache[k] = s.E.prep(key, tbk)
        return s.cache[k]


def rav_sort_key(E, ix, a, b, ev):
    """structure r6 rank-average: per day, rank (desc) of a and b among the day's candidates; kv = -(ra+rb) + 1e-6*ev."""
    kv = np.zeros(E.n); dn = E.dn[ix]; o = np.argsort(dn, kind="stable"); ixs = ix[o]; dns = dn[o]
    cuts = np.r_[0, np.where(dns[1:] != dns[:-1])[0] + 1, len(ixs)]
    for u, v in zip(cuts[:-1], cuts[1:]):
        g = ixs[u:v]; ra = np.argsort(np.argsort(-a[g])); rb = np.argsort(np.argsort(-b[g]))
        kv[g] = -(ra + rb) + 1e-6 * ev[g]
    return kv


def fill(E, P, qb, sk, tbs, size, ns, RK, keep, CAP=2, SHARE=1):
    sel = (P["rk"] <= qb[E.mi, E.b]) & (P["rk"] <= RK) & E.team & (E.dn >= EVD0) & keep
    ix = np.where(sel)[0]
    if isinstance(sk, tuple): sk = rav_sort_key(E, ix, sk[1], sk[2], sk[3])
    sk = np.where(np.isfinite(sk), sk, -1e9)
    o = np.lexsort((tbs[ix], -sk[ix])); ix = ix[o]
    byday = collections.defaultdict(list)
    for i in ix: byday[E.dn[i]].append(i)
    res = {}
    for dn in E.days[E.days >= EVD0]:
        L = byday.get(dn, []); slips = []; sets = []; pc = {}
        for _ in range(ns):
            cur = []; ts = set(); ps = set()
            for i in L:
                if len(cur) == size: break
                p = E.pc[i]
                if E.teamv[i] in ts or p in ps or pc.get(p, 0) >= CAP: continue
                if any(len(ps & u) + (1 if p in u else 0) > SHARE for u in sets): continue
                cur.append(i); ts.add(E.teamv[i]); ps.add(p)
            if len(cur) < size: break
            slips.append(cur); sets.append(ps)
            for i in cur: pc[E.pc[i]] = pc.get(E.pc[i], 0) + 1
        res[dn] = slips
    return res


def resolve_skey(cx, spec, P, qb):
    """spec: array | ('rav', a, b) with a/b array or 'shr' (bucket-shrunk pooled value of the qualifying cell, structure r6: .4*pv+.3+1e-4*ev)."""
    if isinstance(spec, np.ndarray): return spec
    E = cx.E; ev = cx.df.hre.values * E.mm
    def one(x):
        if not isinstance(x, str): return x
        r = np.minimum(P["rk"], np.maximum(qb[E.mi, E.b], 1)); r = np.clip(r, 1, 7)
        c = P["cc"][E.b, r, 0, E.mi] + P["cc"][E.b, r, 1, E.mi]; sm = P["ss"][E.b, r, 0, E.mi] + P["ss"][E.b, r, 1, E.mi]
        pv = np.where(c > 0, sm / np.maximum(c, 1), 0.5); return .4 * pv + .3 + 1e-4 * ev
    return ("rav", one(spec[1]), one(spec[2]), ev)


def settle_exact(E, slips, flex):
    days = E.days[E.days >= EVD0]; XV = np.zeros(len(days)); X0 = np.zeros(len(days)); C = np.zeros(len(days))
    for k, dn in enumerate(days):
        for idx in slips.get(dn, []):
            n = len(idx); won = [E.won[i] for i in idx]; mm = [E.mm[i] for i in idx]
            full = RP.pay(n, flex, won, mm) - 1.0; X0[k] += full; C[k] += 1; tot = 0.0
            for mask in range(1 << n):
                kv = bin(mask).count("1"); w = VOID ** kv * (1 - VOID) ** (n - kv)
                if kv == 0: val = full
                else:
                    keepj = [j for j in range(n) if not (mask >> j) & 1]; n2 = len(keepj)
                    val = 0.0 if n2 < 2 else RP.pay(n2, flex and n2 > 2, [won[j] for j in keepj], [mm[j] for j in keepj]) - 1.0
                tot += w * val
            XV[k] += tot
    return XV, X0, C


def run_cell(cx, rkey, skey, T, RK, size, ns, flex, keep, tie="det", rname="K"):
    E = cx.E; ties = [("det", cx.det)] if tie == "det" else [("r%d" % i, t) for i, t in enumerate(cx.rnd)]
    XVs, X0s, Cs = [], [], []
    for tid, tbk in ties:
        P = cx.P(rname, rkey, tid, tbk)
        qb = E.qual(P, B60, T, RK)
        sk = resolve_skey(cx, skey, P, qb)
        sl = fill(E, P, qb, sk, tbk, size, ns, RK, keep)
        XV, X0, C = settle_exact(E, sl, flex); XVs.append(XV); X0s.append(X0); Cs.append(C)
    return np.mean(XVs, 0), np.mean(X0s, 0), np.mean(Cs, 0)


def stats(E, XV, C):
    days = E.days[E.days >= EVD0]; s = RP.stats(XV, C, days, days >= SPLN)
    act = np.where(C > 0)[0]; half = act[len(act) // 2] if len(act) else 0
    h1 = 100 * XV[:half].sum() / max(C[:half].sum(), 1e-9); h2 = 100 * XV[half:].sum() / max(C[half:].sum(), 1e-9)
    s["h1"] = h1; s["h2"] = h2; s["split"] = str(dt.date.fromordinal(int(days[half]))) if len(act) else ""
    rng = np.random.RandomState(5); n = len(XV); idx = rng.randint(0, n, (1000, n))
    r = 100 * XV[idx].sum(1) / np.maximum(C[idx].sum(1), 1e-9); s["lo"], s["hi"] = np.percentile(r, [2.5, 97.5])
    return s


def line_of(s):
    return (f"spd={s['spd']:.2f}|d={s['days']}|ROI={s['roi']:+.1f}[{s['lo']:+.0f},{s['hi']:+.0f}]|H1={s['h1']:+.1f}|H2={s['h2']:+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}"
            f"|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}|u={s['units']:+.0f}")


_cw = None
def store(cell, meta, E, XV, X0, C):
    global _cw
    if _cw is None:
        _cw = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        _cw.execute("create table if not exists nba_research.x_rank_r5_cells(tag text, cell text, ts timestamptz default now(), meta text, days text, xv text, x0 text, c text)")
    days = E.days[E.days >= EVD0]
    _cw.execute("delete from nba_research.x_rank_r5_cells where tag=%s and cell=%s", (TAG, cell))
    _cw.execute("insert into nba_research.x_rank_r5_cells(tag,cell,meta,days,xv,x0,c) values (%s,%s,%s,%s,%s,%s,%s)",
                (TAG, cell, json.dumps(meta), json.dumps([int(d) for d in days]), json.dumps([round(float(v), 5) for v in XV]),
                 json.dumps([round(float(v), 5) for v in X0]), json.dumps([round(float(v), 3) for v in C])))


def keys_for(cx, kind):
    """kind: live | evtr | evtr_fill | 'rankkey' | 'rankkey:fillkey'. returns (rname, rank key array, fill spec)."""
    df = cx.df; E = cx.E; mm = E.mm; hd = df.hdx.values; hre = df.hre.values
    K = hd * mm
    ev1 = K * np.exp(5.0 * (cx.bl10 - .5))
    RK_ = {"live": K, "evtr": ev1, "hre": hre, "hremm": hre * mm, "hd": hd}
    sr = np.where(np.isfinite(df.sroi.values), df.sroi.values, hre)
    roi = hd * mm * 1.7857 - 1.0; fl = roi - mm * 1.7857 * 0.0162
    hand = np.clip(.55 * np.nan_to_num(df.cert.values, nan=hd * 100) + .45 * np.clip(60 + 300 * (.7 * roi + .3 * fl), 0, 100), 0, 100)
    FK_ = {"sr": sr, "hand": hand, "ev": hre * mm, "rav_sr_shr": ("rav", sr, "shr"), "rav_hand_shr": ("rav", hand, "shr"), "rav_ev_shr": ("rav", hre * mm, "shr"), "rav_k_shr": ("rav", K, "shr"), "rav_hd_shr": ("rav", hd, "shr")}
    if kind == "live": return "K", K, K
    if kind == "evtr": return "EVTR", ev1, ev1
    if kind == "evtr_fill": return "K", K, ev1
    rk, _, fk = kind.partition(":")
    rkey = RK_[rk]
    if not fk: return "R_" + rk, rkey, rkey
    return "R_" + rk, rkey, FK_[fk]


def team_fallback(conn, df):
    per = collections.defaultdict(list)
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-06-01' order by 1,2"):
        per[p_].append((g_, t_))
    import bisect
    ds = {p: [x[0] for x in L] for p, L in per.items()}; tm = {p: [x[1] for x in L] for p, L in per.items()}
    t = df.team.values.copy(); n = 0
    for i in [i for i, x in enumerate(t) if x is None or (isinstance(x, float) and np.isnan(x))]:
        p = df.pid.values[i]
        if p not in ds: continue
        j = bisect.bisect_right(ds[p], df.d.values[i]) - 1
        if j >= 0: t[i] = tm[p][j]; n += 1
    df = df.copy(); df["team"] = t
    return df, n


def prep_common():
    conn, df = load_ud()
    po = (df.d.values >= PO0) & (df.d.values <= PO1)
    tee(f"R5PS|mode={PSM}|legs={len(df)}|postseason-window legs={int(po.sum())}|of which with exact team={int(po[[x is not None for x in df.team.values]].sum())}")
    if PSM == "ps": df = df[~po].reset_index(drop=True)
    elif PSM == "pf": df, nfb = team_fallback(conn, df); tee(f"R5PS|team fallback applied to {nfb} legs")
    drop, unver, inwin = flag_mask(conn, df)
    if NOFLAG: drop = np.zeros(len(df), bool)
    cx = Ctx(df); E = cx.E
    cx.bl10, cx.n10 = trail_bl(df, np.ones(10))
    cx.drop = drop; cx.conn = conn
    lt = df.ltp.values
    cx.keep_lt = {"all": ~drop, "rl": ~drop & np.isin(lt, ["regular", "lower_payout"])}
    days = E.days[E.days >= EVD0]
    tee(f"R5LOAD|legs={E.n}|eval_days={len(days)} {dt.date.fromordinal(int(days[0]))}..{dt.date.fromordinal(int(days[-1]))}|flag_window_legs={int(inwin.sum())}|dropped(pred/hide)={int(drop.sum())}|unverifiable_in_window={int(unver.sum())}")
    live_rk = cx.P("K", df.hdx.values * E.mm, "det", cx.det)["rk"]
    for ltn in ("regular", "lower_payout", "higher_payout"):
        m = inwin & (live_rk <= 5) & (lt == ltn)
        tee(f"R5FLAGS|line_type={ltn}|top5 legs in flag window={int(m.sum())}|dropped share={100 * drop[m].mean() if m.sum() else 0:.1f}%|unverifiable share={100 * unver[m].mean() if m.sum() else 0:.1f}%")
    for ltn in ("regular", "lower_payout", "higher_payout"):
        for sea, mm_ in (("25/26", df.d.values < D("2026-07-01")), ("26/27", df.d.values >= D("2026-07-01"))):
            m = (live_rk <= 5) & (lt == ltn) & mm_
            if m.sum(): tee(f"R5LT|{ltn}|{sea}|top5 legs n={int(m.sum())}|hit={E.won[m].mean():.4f}|mean mm={E.mm[m].mean():.3f}|v=won*mm={np.mean(E.won[m] * E.mm[m]):.4f}")
    return cx


def grid():
    cx = prep_common(); E = cx.E
    SETSV = os.environ.get("SETS", "UD2,UD4").split(","); TS = [float(x) for x in os.environ.get("TS", ".535,.54,.545,.55,.555,.56").split(",")]
    RKS = [int(x) for x in os.environ.get("RKS", "3,4,5").split(",")]; KEYS = os.environ.get("KEYS", "live,evtr,evtr_fill").split(",")
    LTSV = os.environ.get("LTS", "all,rl").split(","); tie = os.environ.get("TIE", "det")
    for st in SETSV:
        size, flex, ns = ST[st]
        for kn in KEYS:
            rname, rkey, skey = keys_for(cx, kn)
            for ltn in LTSV:
                for T in TS:
                    for RK in RKS:
                        XV, X0, C = run_cell(cx, rkey, skey, T, RK, size, ns, flex, cx.keep_lt[ltn], tie, rname)
                        s = stats(E, XV, C); cell = f"{st}|{kn}|{ltn}|T{T}|RK{RK}|{tie}" + ("" if PSM == "pa" else f"|ps={PSM}") + ("|nf" if NOFLAG else "")
                        store(cell, dict(set=st, key=kn, lt=ltn, T=T, RK=RK, tie=tie, ps=PSM), E, XV, X0, C)
                        tee(f"R5CELL|{cell}|{line_of(s)}|noVoidROI={100 * X0.sum() / max(C.sum(), 1e-9):+.1f}")


def legauc(y, sc):
    m = np.isfinite(sc)
    if m.sum() < 50 or len(set(y[m])) < 2: return float("nan")
    r = pd.Series(sc[m]).rank().values; n1 = y[m].sum(); n0 = m.sum() - n1
    return float((r[y[m] == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def trail():
    cx = prep_common(); E = cx.E; df = cx.df; conn = cx.conn
    K = df.hdx.values * E.mm
    # ---- trailing definitions: arrays of "trail state" f in [0,1] centred at .5 (or at bucket prior)
    DEF = {}
    DEF["bl10_k3"] = cx.bl10
    for W in (3, 5, 20, 30): DEF[f"bl_W{W}"] = trail_bl(df, np.ones(W))[0]
    for hl in (3, 6, 12): DEF[f"bl_EW{hl}"] = trail_bl(df, 0.5 ** (np.arange(30) / hl))[0]
    for kk in (1.5, 10, 30):   # prior strength k (base k=3): bl=(sum x + k*.5)/(n + k)
        num = cx.bl10 * (cx.n10 + 3.0) - 1.5; DEF[f"bl10_k{kk:g}"] = (num + kk * 0.5) / (cx.n10 + kk)
    # bucket-centred EB: p0 = prior-month mean win of the (prop,side,ltp) bucket
    mi = E.mi; bk = E.b; nb = E.nb; nm = E.nm
    cnt = np.zeros((nb, nm)); sm = np.zeros((nb, nm)); np.add.at(cnt, (bk, mi), 1.0); np.add.at(sm, (bk, mi), E.won)
    cc = np.cumsum(cnt, 1) - cnt; ss = np.cumsum(sm, 1) - sm; p0b = np.where(cc[bk, mi] > 50, ss[bk, mi] / np.maximum(cc[bk, mi], 1), 0.5)
    ebv, den = trail_bl(df, np.ones(10), prior=p0b); DEF["bl10_eb"] = ebv - p0b + 0.5
    # game-log hit-rate vs THIS line (RP.trailing variants), neutral .5 when unavailable
    P, _ = RP.load_log(conn); F = RP.trailing(df, P)
    for nmv in ("win10_30_60", "ew10", "L10", "L20", "ew5", "win5_15_30"):
        f = F[:, RP.VN.index(nmv)]; DEF[f"gl_{nmv}"] = np.where(np.isfinite(f), f, 0.5)
    # ---- leg-level: per prop x rank band, slope of v=won*mm on (f-.5) and AUC, 25/26 | 26/27 (live-key rank<=5 legs)
    rk = cx.P("K", K, "det", cx.det)["rk"]; lt = df.ltp.values; v = E.won * E.mm; sea = (df.d.values >= D("2026-07-01")).astype(int)
    props = [p for p, n in pd.Series(df.prop.values[(rk <= 5)]).value_counts().items() if n >= 3000][:12]
    for dn_, f in DEF.items():
        for band, bm in (("rk1-2", rk <= 2), ("rk3-5", (rk >= 3) & (rk <= 5))):
            parts = []
            for p in ["ALL"] + props:
                mp = bm if p == "ALL" else bm & (df.prop.values == p); cell = []
                for s_ in (0, 1):
                    m = mp & (sea == s_)
                    if m.sum() < 400: cell.append("na"); continue
                    x = f[m] - .5; y = v[m]; vx = x.var()
                    sl = ((x * y).mean() - x.mean() * y.mean()) / vx if vx > 0 else float("nan")
                    cell.append(f"{sl:+.2f}/{legauc(E.won[m].astype(float), f[m]):.3f}")
                parts.append(f"{p}:{cell[0]}|{cell[1]}")
            tee(f"R5LEG|{dn_}|{band}|slope(v on f-.5)/AUC(won~f) 25/26|26/27 | " + " ".join(parts))
    # ---- slip level: plateau cells
    CELLS = [(st, T, RK) for st in ("UD2", "UD4") for T in (.545, .55) for RK in (3, 4, 5)]
    VARS = os.environ.get("VARS")
    variants = []
    for nm_, f in DEF.items():
        for A in (3.0, 5.0):
            if nm_ == "bl10_k3" and A == 5.0: continue   # = evtr (reference, run in grid)
            variants.append((f"{nm_}_A{A:g}", f, A))
    variants.append(("bl10_k3_A8", DEF["bl10_k3"], 8.0)); variants.append(("bl10_k3_A2", DEF["bl10_k3"], 2.0))
    variants.append(("COMBO_bl10+gl_ew10_A3", None, 3.0))
    if VARS: variants = [x for x in variants if x[0] in VARS.split(",")]
    for vn, f, A in variants:
        if f is None: tilt = np.exp(3.0 * (DEF["bl10_k3"] - .5) + 3.0 * (DEF["gl_ew10"] - .5)) 
        else: tilt = np.exp(A * (f - .5))
        key = K * tilt
        for st, T, RK in CELLS:
            size, flex, ns = ST[st]
            XV, X0, C = run_cell(cx, key, key, T, RK, size, ns, flex, cx.keep_lt["all"], "det", "TV_" + vn)
            s = stats(E, XV, C); cell = f"{st}|TV_{vn}|all|T{T}|RK{RK}|det"
            store(cell, dict(set=st, key="TV_" + vn, lt="all", T=T, RK=RK, tie="det"), E, XV, X0, C)
            tee(f"R5CELL|{cell}|{line_of(s)}")
        cx.cache = {k: v_ for k, v_ in cx.cache.items() if not str(k[0]).startswith("TV_")}


if __name__ == "__main__":
    {"grid": grid, "trail": trail}[MODE]()
