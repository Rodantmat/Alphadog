#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 8 (front: trailings & rankings), engine nba/research_rank_r8.py, on top of research_rank_r7 -> r6 -> r5 -> r3 -> rank_pool.
Writes only nba_research.x_rank_lines (tee), nba_research.x_rank_r8_pool (plateau daily arrays), nba_research.x_rank_r8_bands (task 2) and the VIEW nba_research.x_rank_r8_legs
(legs_graded UNION legs_graded_live for game_date > max(legs_graded), non-playoff, graded; every engine query on nba_research.legs_graded is transparently redirected to it when EXT=1).
MODES (env MODE8): ext   task 1  shrunk-per-season rule + lower-bound tilt replication on the extended history (UD2/UD4) + hold-out slices + placebos
                   agg   task 1  paired CI / reality-check deflation / pre-registered verdicts over the stored plateau arrays (R8P keys)
                   bands task 2  per prop x side x line-bucket trailing windows (3/5/10/20, season-weighted) and rank-band ROI tables, walk-forward band selection + placebo
                   sx    task 3  derived Sleeper/Fliff/Betr qualification from UD/PP walk-forward history, this season only, payout scale 0.7x..1.1x, per prop table
                   rk    task 4  new ranking keys (player/opponent hierarchical residual shrinkage, minutes-conditioned hit rate, minutes trend, rest/B2B-weighted trailing)
                   aggk  task 4  reality check of the rk keys
PRE-REGISTRATION: nba/research/PREREG8 section of AGENT_RANKING_LOG_ENTRY8.md (frozen before any R8 number was produced).
Env: MODE8 TAG SETS RULES FILLS KEYS TS RKS LT EXT NB"""
import os, re, sys, math, json, collections, datetime as dt, itertools
os.environ.setdefault("MODE", "r8")
import numpy as np, pandas as pd, psycopg
if os.environ.get("EXT", "1") == "1":
    _orig_exec = psycopg.Cursor.execute
    def _ex(self, query, params=None, **kw):
        if isinstance(query, str): query = re.sub(r"nba_research\.legs_graded\b", "nba_research.x_rank_r8_legs", query)
        return _orig_exec(self, query, params, **kw)
    psycopg.Cursor.execute = _ex
import research_rank_r7 as R7
R6 = R7.R6; R5 = R7.R5; R3 = R7.R3; RP = R7.RP; tee = R7.tee; D = dt.date
TAG8 = os.environ.get("TAG", "r8"); RP.TAG = TAG8
MODE8 = os.environ.get("MODE8", "ext")
HO0 = D(2026, 12, 10).toordinal(); HO1 = D(2026, 12, 17).toordinal(); SPLN = R5.SPLN
EXT = os.environ.get("EXT", "1") == "1"

_pw8 = None
def store_pool8(key, days, XV, C):
    global _pw8
    if _pw8 is None:
        _pw8 = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        _pw8.execute("create table if not exists nba_research.x_rank_r8_pool(tag text, key text, ts timestamptz default now(), days text, xv text, c text)")
    _pw8.execute("delete from nba_research.x_rank_r8_pool where key=%s", (key,))
    _pw8.execute("insert into nba_research.x_rank_r8_pool(tag,key,days,xv,c) values (%s,%s,%s,%s,%s)",
                 (TAG8, key, json.dumps([int(d) for d in days]), json.dumps([round(float(v), 5) for v in XV]), json.dumps([round(float(v), 3) for v in C])))


def roi_m(XV, C, m):
    c = C[m].sum()
    return 100 * XV[m].sum() / c if c > 0 else float("nan")


def slice_line(days, XV, C, ncell):
    parts = []
    for nm, m in (("pre-holdout(<12-10)", days < HO0), ("holdout 12-10..12-21", days >= HO0), ("fresh 12-17..12-21", days >= HO1)):
        parts.append(f"{nm}: ROI={roi_m(XV, C, m):+.1f} slips={C[m].sum() / ncell:.1f} days>0={int((C[m] > 0).sum())}")
    return " | ".join(parts)


def matrix8(c7, app_tag, sets, rules, ranks, pre=True):
    E = c7.E; TS, RKS, FILLS, LTS = R7.grid_env(); days = E.days[E.days >= R5.EVD0]; ncell = len(TS) * len(RKS)
    res = {}
    for st in sets:
        size, flex, ns = R6.ST[st]
        for rname in ranks:
            for lt in LTS:
                for fl in FILLS:
                    for rule in rules:
                        cells = []
                        for T in TS:
                            for RK in RKS:
                                XV, X0, C, sl = c7.run(rname, fl, rule, T, RK, size, ns, flex, pre, lt)
                                cells.append((XV, X0, C))
                        tag = f"R8P|{app_tag}|{st}|rank={rname}|fill={fl}|lt={lt}|rule={rule}"
                        XVp, Cp = R6.plateau_line(tag, E, cells)
                        store_pool8(tag, days, XVp, Cp); res[(st, rname, fl, lt, rule)] = (XVp, Cp)
                        tee(f"R8HO|{tag}|{slice_line(days, XVp, Cp, ncell)}")
    return res


def build_ud_bundle():
    conn, df, b = R7.build_bundle_ud()
    tee(f"R8LOAD|EXT={EXT}|UD legs={len(df)}|last leg date={df.d.max()}|eval days={int((b.E.days >= R5.EVD0).sum())}|last eval day={D.fromordinal(int(b.E.days.max()))}")
    return conn, df, b


def add_keys(conn, b, want):
    """candidate ranking keys for the ud bundle. Kpl3 = K*exp(3*(p_lcb-.5)) (r7 shadow candidate); placebos: Kpl3pl{s} (p_lcb permuted within day x prop), Krand{s}."""
    hd = b.hd; mm = b.mm; K = hd * mm; b.RANKK["K"] = K; n = len(K)
    if any(w.startswith("Kpl3") for w in want):
        zmed, ps, pl = R7.gl_feats(conn, b.df); plx = np.where(np.isfinite(pl), pl, hd)
        b.RANKK["Kpl3"] = K * np.exp(3.0 * (plx - .5))
        grp = pd.DataFrame({"d": b.df.d.values, "p": b.df.prop.values}).groupby(["d", "p"]).indices
        for s in (1, 2, 3):
            rng = np.random.RandomState(80 + s); sh = plx.copy()
            for ix in grp.values():
                if len(ix) > 1: sh[ix] = plx[rng.permutation(ix)]
            b.RANKK[f"Kpl3pl{s}"] = K * np.exp(3.0 * (sh - .5))
    for s in (1, 2): b.RANKK[f"Krand{s}"] = np.random.RandomState(900 + s).rand(n)
    return b


def mode_ext():
    conn, df, b = build_ud_bundle()
    keys = os.environ.get("KEYS", "K,Kpl3").split(",")
    add_keys(conn, b, keys)
    c7 = R7.Ctx7(b)
    sets = os.environ.get("SETS", "UD2,UD4").split(","); rules = R7.sel_rules()
    matrix8(c7, "UD", sets, rules, tuple(keys), pre=True)


# ====================================================================================== agg (task 1 verdicts)
def load_pool(conn, like):
    out = {}
    for k, d, xv, c in conn.execute("select key, days, xv, c from nba_research.x_rank_r8_pool where key like %s", (like,)).fetchall():
        out[k] = (np.array(json.loads(d)), np.array(json.loads(xv)), np.array(json.loads(c)))
    return out


def pstats(days, XV, C, ncell):
    x = XV / ncell; c = C / ncell
    s = RP.stats(x, c, days, days >= SPLN)
    return s


def mode_agg():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    sets = os.environ.get("SETS", "UD2,UD4").split(","); fills = os.environ.get("FILLS", "base,rav_hand_shr").split(","); ncell = int(os.environ.get("NCELL", "9"))
    ref_rule, ref_key = os.environ.get("AREF", "BLD"), os.environ.get("AKEY", "K"); AAPP = os.environ.get("AAPP", "UD")
    verdict = collections.defaultdict(dict)
    for st in sets:
        for fl in fills:
            A = load_pool(conn, f"R8P|{AAPP}|{st}|rank=%|fill={fl}|lt=rl|rule=%")
            parse = lambda k: (k.split("rank=")[1].split("|")[0], k.split("rule=")[1])
            ar = os.environ.get("ARANKS"); au = os.environ.get("ARULES")
            A = {k: v for k, v in A.items() if (not ar or parse(k)[0] in ar.split(",")) and (not au or parse(k)[1] in au.split(","))}
            refk = [k for k in A if parse(k) == (ref_key, ref_rule)]
            if not refk: tee(f"R8AGG|{st} {fl}|no reference"); continue
            days, rx, rc = A[refk[0]]; ref = (rx, rc)
            cand = {k: (v[1], v[2]) for k, v in A.items() if k != refk[0] and not parse(k)[0].startswith(("Kpl3pl", "Krand"))}
            names, Dobs, sd, pe, sb = R7.reality_check(cand, ref)
            tee(f"R8RC|{st} {fl}|vs ({ref_key},{ref_rule})|k={len(names)} candidates|best raw dROI={Dobs.max():+.1f}, selection bias E[max]={sb:+.1f} => deflated {Dobs.max() - sb:+.1f}")
            sref = pstats(days, rx, rc, ncell); hoR = roi_m(rx, rc, days >= HO0); frR = roi_m(rx, rc, days >= HO1)
            tee(f"R8REF|{st} {fl}|({ref_key},{ref_rule})|ROI={100 * rx.sum() / rc.sum():+.1f}|25/26={sref['r26']:+.1f}|26/27={sref['r27']:+.1f}|holdout={hoR:+.1f}|fresh={frR:+.1f}|spd={rc.sum() / ncell / len(days):.2f}|lose={sref['lose']:.0f}%|run={sref['run']}|DD={sref['dd']:.1f}")
            for i in np.argsort(-Dobs):
                k = names[i]; xv, c = cand[k]; d = R6.pdiff((xv, c), ref); s = pstats(days, xv, c, ncell)
                ho = roi_m(xv, c, days >= HO0); fr = roi_m(xv, c, days >= HO1); hod = ho - hoR
                kk, rr = parse(k); defl = Dobs[i] - sb
                tee(f"R8CAND|{st}|{fl}|key={kk}|rule={rr}|ROI={100 * xv.sum() / c.sum():+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|holdout={ho:+.1f}|fresh={fr:+.1f}|dROI={Dobs[i]:+.1f} [{d[1]:+.1f},{d[2]:+.1f}] P>0={d[3]:.2f}|RC p={pe[k]:.3f}|deflated dROI={defl:+.1f}|hold dROI={hod:+.1f}|spd={c.sum() / ncell / len(days):.2f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}")
                verdict[(kk, rr)][(st, fl)] = dict(d=Dobs[i], p5=d[1], pg=d[3], defl=defl, hod=hod, r26=s["r26"], r27=s["r27"])
    tee("R8VERDICT|rule: ADOPT iff in BOTH UD2 and UD4 (same fill) dROI p5>0 & deflated>+1 & holdout dROI>=0 & 25/26>0 & 26/27>0; SHADOW iff in both sets dROI>=+2 & P(>0)>=.80 & both seasons>0 & holdout dROI>=-3; else REJECT")
    for (kk, rr), m in verdict.items():
        for fl in fills:
            if all((st, fl) in m for st in sets):
                v = [m[(st, fl)] for st in sets]
                ad = all(x["p5"] > 0 and x["defl"] > 1 and x["hod"] >= 0 and x["r26"] > 0 and x["r27"] > 0 for x in v)
                sh = all(x["d"] >= 2 and x["pg"] >= .8 and x["r26"] > 0 and x["r27"] > 0 and x["hod"] >= -3 for x in v)
                tee(f"R8VERDICT|key={kk}|rule={rr}|fill={fl}|" + ("ADOPT" if ad else ("SHADOW" if sh else "REJECT")) + "|" + " ".join(f"{st}:d={x['d']:+.1f},p5={x['p5']:+.1f},defl={x['defl']:+.1f},hold={x['hod']:+.1f}" for st, x in zip(sets, v)))
    # placebo summary: ROI of placebo keys vs the real key under the same rule/fill
    for st in sets:
        for fl in fills:
            A = load_pool(conn, f"R8P|{AAPP}|{st}|rank=%|fill={fl}|lt=rl|rule=%")
            for k, (days, xv, c) in sorted(A.items()):
                kk = k.split("rank=")[1].split("|")[0]
                if kk.startswith(("Kpl3pl", "Krand")): tee(f"R8PLACEBO|{st}|{fl}|key={kk}|rule={k.split('rule=')[1]}|ROI={100 * xv.sum() / c.sum():+.1f}|holdout={roi_m(xv, c, days >= HO0):+.1f}")


# ====================================================================================== MODE bands (task 2)
PO0N, PO1N = R5.PO0.toordinal(), R5.PO1.toordinal()
WIN_N = {"t3": 3, "t5": 5, "t10": 10, "t20": 20}


def load_app_legs(conn, app):
    rows = conn.execute("""select game_date, side, prop, line_type, line, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_','') from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
    df = pd.DataFrame(rows, columns=["d", "side", "prop", "ltp", "line", "won", "mult", "hre", "hd", "pid"])
    for c in ("line", "won", "mult", "hre", "hd"): df[c] = df[c].astype(float)
    df["dn"] = [x.toordinal() for x in df.d]
    df = df[~((df.dn >= PO0N) & (df.dn <= PO1N))]
    df = df[df.ltp.isin(["regular", "lower_payout"] if app == "underdog" else ["regular"])].reset_index(drop=True)
    df["hdx"] = np.where(np.isfinite(df.hd), df.hd, df.hre); df["mm"] = df.mult / 1.7857; df["K"] = df.hdx * df.mm
    df["sea"] = (df.dn >= D(2026, 7, 1).toordinal()).astype(int); df["pay"] = df.won * df.mult
    df = df.sort_values(["dn", "side", "prop", "ltp", "K", "pid"], ascending=[True, True, True, True, False, True]).reset_index(drop=True)
    df["rk"] = df.groupby(["dn", "side", "prop", "ltp"]).cumcount() + 1
    df["fam"] = [R7.fam_of(p) for p in df.prop.values]
    lb = np.zeros(len(df), int); lab = {}
    for p, ix in df.groupby("prop").indices.items():
        ln = df.line.values[ix]; e = np.unique(np.quantile(ln, [.2, .4, .6, .8]))
        lb[ix] = np.searchsorted(e, ln, side="right")
        edges = [-np.inf] + list(e) + [np.inf]
        for j in range(len(edges) - 1): lab[(p, j)] = f"{edges[j]:g}..{edges[j + 1]:g}"
    df["lb"] = lb; df["lbl"] = [lab[(p, j)] for p, j in zip(df.prop.values, lb)]
    df["band"] = np.where(df.rk <= 10, "r" + df.rk.astype(str).str.zfill(2), np.where(df.rk <= 20, "r11-20", "r21+"))
    return df


def trail_feats(df, P, rkmax=10):
    """trailing hit rates of THIS line (strictly earlier games), windows 3/5/10/20 and season-weighted (1/.25/.25/.1), side flipped, for legs with rk<=rkmax. NaN where <3 games / no log."""
    n = len(df); out = {k: np.full(n, np.nan) for k in ("t3", "t5", "t10", "t20", "tsw")}
    meta = {}
    for pid, (ords, ser) in P.items():
        yr = np.array([D.fromordinal(int(o)) for o in ords]); sg = np.array([x.year if x.month >= 7 else x.year - 1 for x in yr])
        post = np.array([x >= D(s, 11, 7) for x, s in zip(yr, sg)]); meta[pid] = (sg, post)
    pid_, prop_, dn_, line_, side_ = df.pid.values, df.prop.values, df.dn.values, df.line.values, df.side.values; rk_ = df.rk.values
    sev = np.array([(x.year if x.month >= 7 else x.year - 1) for x in df.d.values])
    for i in np.where(rk_ <= rkmax)[0]:
        pr = P.get(pid_[i])
        if pr is None: continue
        s_ = pr[1].get(prop_[i])
        if s_ is None: continue
        k = int(np.searchsorted(pr[0], dn_[i], "left"))
        if k < 3: continue
        lo = max(0, k - 100); x = s_[lo:k][::-1]; ln = line_[i]
        h = np.where(x > ln, 1.0, np.where(x == ln, 0.5, 0.0))
        if side_[i] != "Over": h = 1 - h
        for nm, w in WIN_N.items():
            if k >= w: out[nm][i] = h[:w].mean()
        sg, post = meta[pid_[i]]; sge = sev[i]
        sgx = sg[lo:k][::-1]; px = post[lo:k][::-1]
        w = np.where(sgx == sge, np.where(px, 1.0, .25), np.where(sgx == sge - 1, .25, .1))
        out["tsw"][i] = float((w * h).sum() / w.sum())
    return out


def agg_bands(df, keys):
    g = df.groupby(keys + ["sea"]).agg(n=("won", "size"), w=("won", "sum"), pay=("pay", "sum")).reset_index()
    a = g[g.sea == 0].drop(columns="sea").rename(columns={"n": "n25", "w": "w25", "pay": "p25"})
    b = g[g.sea == 1].drop(columns="sea").rename(columns={"n": "n26", "w": "w26", "pay": "p26"})
    m = a.merge(b, on=keys, how="outer").fillna(0)
    m["roi25"] = np.where(m.n25 > 0, m.p25 / np.maximum(m.n25, 1) - 1, np.nan); m["roi26"] = np.where(m.n26 > 0, m.p26 / np.maximum(m.n26, 1) - 1, np.nan)
    m["h25"] = np.where(m.n25 > 0, m.w25 / np.maximum(m.n25, 1), np.nan); m["h26"] = np.where(m.n26 > 0, m.w26 / np.maximum(m.n26, 1), np.nan)
    m["keep_near"] = (m.n25 >= 30) & (m.n26 >= 30) & (m.roi25 >= -0.02) & (m.roi26 >= -0.02)
    m["keep_pos"] = (m.n25 >= 30) & (m.n26 >= 30) & (m.roi25 > 0) & (m.roi26 > 0)
    return m


def wf_select(df, level_cols, rkmax, won_override=None, rule="pooled", rand_seed=None):
    """walk-forward band selection: for each month 2026-01..2026-12, bands (level_cols x rank 1..rkmax singly) selected from legs strictly before the month start; returns per-leg selected mask (eval months only)."""
    sub = df[df.rk <= rkmax]; idx = sub.index.values
    ids = pd.factorize(pd.MultiIndex.from_frame(sub[level_cols + ["rk"]]))[0]; nid = ids.max() + 1
    won = (sub.won.values if won_override is None else won_override[idx]); pay = won * sub.mult.values; sea = sub.sea.values; dn = sub.dn.values
    mon = np.array([D.fromordinal(int(x)).year * 12 + D.fromordinal(int(x)).month for x in dn])
    sel = np.zeros(len(sub), bool); evalm = np.zeros(len(sub), bool)
    for m in range(2026 * 12 + 1, 2026 * 12 + 13):
        ms = D((m - 1) // 12, (m - 1) % 12 + 1, 1).toordinal(); prior = dn < ms; cur = mon == m
        if not cur.any(): continue
        n = np.zeros((nid, 2)); s = np.zeros((nid, 2))
        np.add.at(n, (ids[prior], sea[prior]), 1.0); np.add.at(s, (ids[prior], sea[prior]), pay[prior])
        n1, n2, s1, s2 = n[:, 0], n[:, 1], s[:, 0], s[:, 1]; nt = n1 + n2; roit = (s1 + s2) / np.maximum(nt, 1) - 1
        if rule == "pooled": ok = (nt >= 60) & (roit >= -0.02) & ((n2 < 15) | (s2 / np.maximum(n2, 1) - 1 >= -0.02))
        else: ok = (n1 >= 30) & (n2 >= 30) & (s1 / np.maximum(n1, 1) - 1 >= -0.02) & (s2 / np.maximum(n2, 1) - 1 >= -0.02)
        if rand_seed is not None:      # placebo: pick the same NUMBER of bands at random among the bands with pooled n>=60 (no information in the choice)
            el = np.where(nt >= 60)[0]; kk = int(ok.sum()); ok = np.zeros(nid, bool)
            if kk > 0 and len(el) > 0: ok[np.random.RandomState(rand_seed * 100 + m).choice(el, min(kk, len(el)), replace=False)] = True
        sel[cur] = ok[ids[cur]]; evalm[cur] = True
    return idx, sel, evalm, pay


def mode_bands():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    P, _ = RP.load_log(conn)
    conn.execute("create table if not exists nba_research.x_rank_r8_bands(tag text, ts timestamptz default now(), app text, kind text, fam text, prop text, side text, ltp text, lbucket text, band text, win text, "
                 "n25 int, h25 real, roi25 real, n26 int, h26 real, roi26 real, keep_near boolean, keep_pos boolean)")
    conn.execute("delete from nba_research.x_rank_r8_bands where tag=%s", (TAG8,))
    for app in os.environ.get("APPS", "underdog,prizepicks").split(","):
        df = load_app_legs(conn, app); an = {"underdog": "UD", "prizepicks": "PP"}[app]
        tee(f"R8B|{an}|legs={len(df)}|{D.fromordinal(int(df.dn.min()))}..{D.fromordinal(int(df.dn.max()))}|25/26 legs={int((df.sea == 0).sum())} 26/27 legs={int((df.sea == 1).sum())}|hit={df.won.mean():.4f}")
        # ---- table A: rank-band ROI per prop x side x line_type x line-bucket (+ cumulative <=3, <=5 bands)
        keysA = ["fam", "prop", "side", "ltp", "lbl"]
        A = agg_bands(df, keysA + ["band"])
        cums = []
        for nm, mx in (("cum<=3", 3), ("cum<=5", 5)):
            c = agg_bands(df[df.rk <= mx].assign(band=nm), keysA + ["band"]); cums.append(c)
        A = pd.concat([A] + cums, ignore_index=True)
        A["win"] = ""; A["kind"] = "rank"
        # ---- trailing windows (rank<=10 legs)
        t0 = pd.Timestamp.now(); F = trail_feats(df, P, 10); tee(f"R8B|{an}|trail features computed in {(pd.Timestamp.now() - t0).total_seconds():.0f}s|coverage rk<=10: " + ",".join(f"{k}={np.isfinite(v[df.rk.values <= 10]).mean():.2f}" for k, v in F.items()))
        TB = []
        for wn, v in F.items():
            ok = np.isfinite(v) & (df.rk.values <= 10)
            tb = np.where(v <= .3, "tr<=.3", np.where(v <= .5, "tr.3-.5", np.where(v <= .7, "tr.5-.7", "tr>.7")))
            t = agg_bands(df[ok].assign(band=tb[ok]), keysA + ["band"]); t["win"] = wn; t["kind"] = "trail"; TB.append(t)
            # leg-level diagnostics: AUC of trailing signal for won among rank<=5 legs, by season, and ROI by trailing band pooled over props
            m5 = ok & (df.rk.values <= 5)
            auc = [R5.legauc(df.won.values[m5 & (df.sea.values == s)].astype(float), v[m5 & (df.sea.values == s)]) for s in (0, 1)]
            g = agg_bands(df[ok].assign(band=tb[ok]), ["band"])
            tee(f"R8TRAIL|{an}|{wn}|AUC rk<=5 legs 25/26={auc[0]:.4f} 26/27={auc[1]:.4f}|ROI by trailing band (rk<=10, all props) " + " ; ".join(f"{r.band}: n={int(r.n25)}/{int(r.n26)} roi25={100 * r.roi25:+.1f} roi26={100 * r.roi26:+.1f}" for r in g.sort_values("band").itertuples()))
        T = pd.concat(TB, ignore_index=True)
        ALL = pd.concat([A, T], ignore_index=True); ALL["app"] = an
        rows = [(TAG8, an, r.kind, r.fam, r.prop, r.side, r.ltp, r.lbl, r.band, r.win, int(r.n25), None if pd.isna(r.h25) else float(r.h25), None if pd.isna(r.roi25) else float(r.roi25),
                 int(r.n26), None if pd.isna(r.h26) else float(r.h26), None if pd.isna(r.roi26) else float(r.roi26), bool(r.keep_near), bool(r.keep_pos)) for r in ALL.itertuples()]
        with conn.cursor() as cur:
            cur.executemany("insert into nba_research.x_rank_r8_bands(tag,app,kind,fam,prop,side,ltp,lbucket,band,win,n25,h25,roi25,n26,h26,roi26,keep_near,keep_pos) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
        tee(f"R8B|{an}|stored {len(rows)} rows in nba_research.x_rank_r8_bands (kind rank {len(A)}, trail {len(T)})")
        # ---- the bands positive in BOTH seasons (single-rank bands r01..r10, line-bucket level) ----
        S = A[A.band.str.startswith("r") & ~A.band.isin(["r11-20", "r21+"])]
        kp = S[S.keep_pos]; kn = S[S.keep_near]
        cand = S[(S.n25 >= 30) & (S.n26 >= 30)]
        tee(f"R8B|{an}|single-rank bands with n>=30 in both seasons={len(cand)}|positive in both (ROI>0)={len(kp)}|near break-even in both (>=-2%)={len(kn)}")
        kp = kp.assign(tot=kp.n25 + kp.n26).sort_values("tot", ascending=False)
        for r in kp.head(int(os.environ.get("TOPN", "60"))).itertuples():
            tee(f"R8KEEP|{an}|{r.prop}|{r.side}|{r.ltp}|line {r.lbl}|{r.band}|n25={int(r.n25)} roi25={100 * r.roi25:+.1f} hit={100 * r.h25:.1f}|n26={int(r.n26)} roi26={100 * r.roi26:+.1f} hit={100 * r.h26:.1f}")
        # family level roll-up (fam x side x ltp x line-quintile index x rank) positive in both
        df2 = df.assign(lbq=df.lb)
        Fm = agg_bands(df2[df2.rk <= 5], ["fam", "side", "ltp", "lbq", "rk"]); Fm = Fm[Fm.keep_pos].assign(tot=lambda x: x.n25 + x.n26).sort_values("tot", ascending=False)
        tee(f"R8B|{an}|family x side x ltp x line-quintile x rank(1..5) cells positive in both seasons={len(Fm)} of {len(agg_bands(df2[df2.rk <= 5], ['fam', 'side', 'ltp', 'lbq', 'rk']))}")
        for r in Fm.head(30).itertuples():
            tee(f"R8KEEPF|{an}|{r.fam}|{r.side}|{r.ltp}|lineQ{r.lbq}|rank{r.rk}|n25={int(r.n25)} roi25={100 * r.roi25:+.1f}|n26={int(r.n26)} roi26={100 * r.roi26:+.1f}")
        # trailing-window KEEP summary
        Tk = T[T.keep_pos & (T.n25 + T.n26 >= 80)].assign(tot=lambda x: x.n25 + x.n26).sort_values("tot", ascending=False)
        tee(f"R8B|{an}|trailing bands (prop x side x ltp x line bucket x window x trailing band, rk<=10) with n>=30 both seasons: {int(((T.n25 >= 30) & (T.n26 >= 30)).sum())}; positive in both: {int(T.keep_pos.sum())}")
        for r in Tk.head(25).itertuples():
            tee(f"R8KEEPT|{an}|{r.prop}|{r.side}|{r.ltp}|line {r.lbl}|{r.win}|{r.band}|n25={int(r.n25)} roi25={100 * r.roi25:+.1f}|n26={int(r.n26)} roi26={100 * r.roi26:+.1f}")
        # ---- placebo: number of single-rank bands positive in both seasons under permuted outcomes ----
        sub = df[df.rk <= 10]; bid = pd.factorize(pd.MultiIndex.from_frame(sub[keysA + ["band"]]))[0]; nb_ = bid.max() + 1
        sea = sub.sea.values; mult = sub.mult.values; won0 = sub.won.values; strata = pd.factorize(pd.MultiIndex.from_frame(sub[["prop", "side", "ltp", "band"]]))[0]
        def count_pos(won):
            pay = won * mult; n = np.bincount(bid * 2 + sea, minlength=nb_ * 2).reshape(nb_, 2); s = np.bincount(bid * 2 + sea, weights=pay, minlength=nb_ * 2).reshape(nb_, 2)
            okn = (n[:, 0] >= 30) & (n[:, 1] >= 30); r = s / np.maximum(n, 1) - 1
            return int((okn & (r[:, 0] > 0) & (r[:, 1] > 0)).sum()), int(okn.sum())
        obs = count_pos(won0); rng = np.random.RandomState(8); pl = []
        grp = pd.Series(np.arange(len(sub))).groupby(strata).indices
        for it in range(int(os.environ.get("NPERM", "30"))):
            w = won0.copy()
            for ix in grp.values(): w[ix] = won0[rng.permutation(ix)]
            pl.append(count_pos(w)[0])
        tee(f"R8PLB|{an}|bands (rank 1..10) positive in both seasons: observed={obs[0]} of {obs[1]} testable|placebo (permute won within prop x side x ltp x band, {len(pl)} perms): mean={np.mean(pl):.1f} sd={np.std(pl):.1f} max={max(pl)}|excess={obs[0] - np.mean(pl):+.1f} ({(obs[0] - np.mean(pl)) / max(np.std(pl), 1e-9):+.1f} sd)")
        # ---- walk-forward selection (monthly 2026-01..12-21) of rank bands at prop x side x ltp (x line bucket) ----
        for lvl_name, lvl in (("prop x side x ltp", ["prop", "side", "ltp"]), ("prop x side x ltp x line bucket", ["prop", "side", "ltp", "lbl"])):
            for rule in ("pooled", "both"):
                idx, sel, evm, pay = wf_select(df, lvl, 5, None, rule)
                sub5 = df.loc[idx]; e = evm; base_roi = 100 * (pay[e].sum() / max(e.sum(), 1) - 1); s_ = sel & e
                sel_roi = 100 * (pay[s_].sum() / max(s_.sum(), 1) - 1) if s_.any() else float("nan")
                dnE = sub5.dn.values
                # day-block bootstrap of the paired difference (selected - all)
                days = np.unique(dnE[e]); di = {d: i for i, d in enumerate(days)}; pi = np.array([di[x] for x in dnE[e]])
                ns = np.bincount(pi, weights=s_[e].astype(float), minlength=len(days)); ps = np.bincount(pi, weights=(pay * s_)[e], minlength=len(days)); na = np.bincount(pi, minlength=len(days)).astype(float); pa = np.bincount(pi, weights=pay[e], minlength=len(days))
                ib = R7.boot_idx(len(days), 2000); rs_ = 100 * (ps[ib].sum(1) / np.maximum(ns[ib].sum(1), 1e-9) - 1); ra_ = 100 * (pa[ib].sum(1) / np.maximum(na[ib].sum(1), 1e-9) - 1); dd = rs_ - ra_
                # placebo: random choice of the same number of bands each month (no information), evaluated on real outcomes
                dl = []
                for it in range(int(os.environ.get("NPERM2", "40"))):
                    i2, s2, e2, p2 = wf_select(df, lvl, 5, None, rule, rand_seed=it + 1); ss = s2 & e2
                    dl.append(100 * ((p2[ss].sum() / max(ss.sum(), 1) - 1) - (p2[e2].sum() / max(e2.sum(), 1) - 1)) if ss.any() else float("nan"))
                tee(f"R8WF|{an}|level={lvl_name}|rule={rule}|rank<=5 legs Jan..Dec21 2026: all ROI={base_roi:+.1f} (n={int(e.sum())}) | selected ROI={sel_roi:+.1f} (n={int(s_.sum())}, share {100 * s_.sum() / max(e.sum(), 1):.0f}%) | diff={sel_roi - base_roi:+.1f} [{np.percentile(dd, 5):+.1f},{np.percentile(dd, 95):+.1f}] P>0={(dd > 0).mean():.2f} | placebo(random bands, same count) diff mean={np.nanmean(dl):+.1f} sd={np.nanstd(dl):.1f}")


# ====================================================================================== MODE sx (task 3): derived Sleeper/Fliff/Betr from UD/PP walk-forward history
R6.ST.update({"SL5": (5, True, 3), "SL4": (4, True, 3), "FL5": (5, True, 3), "FL4": (4, True, 3), "BT2": (2, False, 3), "BT3": (3, False, 3), "BT4": (4, False, 3)})
SCALES = (0.7, 0.8, 0.9, 1.0, 1.1)


def donor_tabs(db, tdays):
    """per (side,prop) -> (C, S) arrays (8 ranks cumulative, nm_t target days) of the donor's exclusive-cumulative cell statistics up to (not incl.) each target day."""
    Pst = db.stats_P("R_hd", db.RANKK["hd"]); cc = Pst["cc"].sum(2); ss = Pst["ss"].sum(2); days = db.E.days; nmd = len(days)
    im = np.minimum(np.searchsorted(days, tdays, "left"), nmd - 1)
    meta = R7.meta_of(db); out = {}
    for j, (sd, p, l) in enumerate(zip(meta["side"], meta["prop"], meta["ltp"])):
        if l != "regular": continue
        out[(sd, p)] = (cc[j][:, im], ss[j][:, im])
    return out


def derived_qb(tb, tabs, T, RK, k=60.0, nmin=60):
    """qb (nm_t, nb_t): best rank <=RK whose donor cell (side, prop, rank<=r) has n>=nmin and shrunk v >= T."""
    E = tb.E; meta = R7.meta_of(tb); nm = E.nm; qb = np.zeros((nm, E.nb), int)
    mu = {}
    for sd in ("Over", "Under"):
        cs = [tabs[x][0] for x in tabs if x[0] == sd]; ss_ = [tabs[x][1] for x in tabs if x[0] == sd]
        if cs: mu[sd] = sum(ss_) / np.maximum(sum(cs), 1e-9)
    have = {(sd, p) for (sd, p) in tabs}
    for b_, (sd, p, l) in enumerate(zip(meta["side"], meta["prop"], meta["ltp"])):
        key = (sd, p) if (sd, p) in tabs else None
        if key is None:
            dp = R7.donor_of(p, {pp for (s_, pp) in have if s_ == sd}); key = (sd, dp) if dp else None
        if key is None: continue
        C, S = tabs[key]; m_ = mu.get(sd, np.full_like(C, .5))
        v = (S + k * m_) / (C + k); ok = (C >= nmin) & (v >= T); ok[0, :] = False; ok[RK + 1:, :] = False
        rr = np.arange(C.shape[0])[:, None]; qb[:, b_] = (ok * rr).max(0)
    return qb


def add_donor(tabsA, tabsB):
    out = {}
    for k in set(tabsA) | set(tabsB):
        a = tabsA.get(k); c = tabsB.get(k)
        out[k] = (a[0] + c[0], a[1] + c[1]) if (a and c) else (a or c)
    return out


def refact(df):
    df = df.reset_index(drop=True).copy(); df["b"] = pd.factorize(df.side + "|" + df.prop + "|" + df.ltp)[0]; return df


def load_donors(tb_days):
    """PP regular donor (mm=1) and UD regular standard-odds donor, both over their full history (both seasons), by target day index."""
    cdf = refact(R6.prep_df("prizepicks", "ps")[1]); dbp = R6.Bundle(cdf, True, None)
    conn, udf = R6.prep_df("underdog", "ps"); mcol = "mult_x" if "mult_x" in udf else "mult"
    udf = refact(udf[(udf.ltp.values == "regular") & ((udf[mcol].astype(float) - 1.7857).abs() < .15)]); udf["oid"] = np.arange(len(udf))
    dbu = R6.Bundle(udf, True, None)
    return dbp, dbu


def run_sx_target(tag, tb, donors, sets, price, tdays):
    E = tb.E; cx = tb.cx; TS, RKS, _, _ = R7.grid_env(); Pst = tb.stats_P("R_hd", tb.RANKK["hd"]); sk = tb.RANKK["hd"]; ncell = len(TS) * len(RKS)
    days = E.days[E.days >= R5.EVD0]; keep = tb.keep
    R6.DETG[0] = cx.det
    for st in sets:
        size, flex, ns = R6.ST[st]
        for dn_, tabs in donors.items():
            cells = []; qcache = {}
            for T in TS:
                for RK in RKS:
                    if tabs is None: qb = np.zeros((E.nm, E.nb), int); qb[:, :] = RK
                    else: qb = derived_qb(tb, tabs, T, RK)
                    RP.PRICE = price
                    sl = R5.fill(E, Pst, qb, sk, cx.det, size, ns, RK, keep)
                    XV, X0, C = R5.settle_exact(E, sl, flex); cells.append((XV, X0, C)); qcache[(T, RK)] = qb
            lab = f"R8SX|{tag}|{st}|donor={dn_}"
            XVp, Cp = R6.plateau_line(lab, E, cells); store_pool8(lab, days, XVp, Cp)
            gross = XVp + Cp; cs = Cp.sum()
            if cs > 0:
                sc = " ".join(f"s{s:g}={100 * (s * gross.sum() - cs) / cs:+.1f}" for s in SCALES)
                rng = np.random.RandomState(4); idx = rng.randint(0, len(XVp), (1000, len(XVp))); rr = 100 * XVp[idx].sum(1) / np.maximum(Cp[idx].sum(1), 1e-9)
                tee(f"R8SXS|{tag}|{st}|donor={dn_}|slips/cell={cs / ncell:.1f} on {int((Cp > 0).sum())} days|ROI by payout scale: {sc}|ROI@1.0 CI90 [{np.percentile(rr, 5):+.0f},{np.percentile(rr, 95):+.0f}]|break-even payout scale={cs / gross.sum():.3f}")
            if (st, dn_) == (sets[0], "PPUD") or os.environ.get("PROPTAB_ALL") == "1":
                prop_table(tag, st, dn_, tb, Pst, qcache.get((.55, 4)), keep)


def prop_table(tag, st, dn_, tb, Pst, qb, keep):
    """leg-level per prop x side table at T.55 RK4 (standard-odds legs only): derived-qualified top-4 vs unqualified top-4, leg ROI at payout scale 0.7..1.1 of a 1.7857 pick'em leg"""
    if qb is None: return
    E = tb.E; df = tb.df; rk = Pst["rk"]; won = E.won; mult = (df["mult_x"] if "mult_x" in df else df["mult"]).values.astype(float)
    base = (rk <= 4) & keep & (E.dn >= R5.EVD0); selm = base & (rk <= qb[E.mi, E.b])
    rows = []
    for (sd, p), ix in pd.DataFrame({"sd": df.side.values, "p": df.prop.values}).groupby(["sd", "p"]).indices.items():
        m1 = np.zeros(len(df), bool); m1[ix] = True
        for nm, mk in (("top4", base & m1), ("derived-qualified", selm & m1)):
            n = int(mk.sum())
            if n < 20: continue
            h = won[mk].mean(); mu_ = mult[mk].mean(); pay = (won[mk] * mult[mk]).mean()
            rows.append((p, sd, nm, n, h, mu_, pay))
    for p, sd, nm, n, h, mu_, pay in sorted(rows, key=lambda r: (r[0], r[1], r[2])):
        tee(f"R8PROP|{tag}|{st}|donor={dn_}|{p}|{sd}|{nm}|n={n}|hit={100 * h:.1f}|mean mult={mu_:.3f}|leg ROI at payout x" + ",".join(f"{s:g}:{100 * (s * pay - 1):+.1f}" for s in SCALES))


def mode_sx():
    which = os.environ.get("TARGETS", "sleeper,fliff,betr").split(","); DON = os.environ.get("DONORS", "NONE,PP,UD,PPUD").split(",")
    for tgt in which:
        if tgt in ("sleeper", "fliff"):
            conn, df0, _ = R3.load(tgt, "PP", ["regular"])
            df = R3.add_live(conn, df0, tgt).reset_index(drop=True); mcol = "mult_x" if "mult_x" in df else "mult"
            n0 = len(df); df = refact(df[(df[mcol].astype(float) - 1.7857).abs() < .15])
            df["hdx"] = np.where(np.isfinite(df.hd.values), df.hd.values, df.hre.values); df["po"] = 0; df["oid"] = np.arange(len(df))
            sets = [tgt[:2].upper() + "5", tgt[:2].upper() + "4"]; price = "PP"
            tee(f"R8SX|target={tgt}|standard-odds legs={len(df)} of {n0}|days={df.d.nunique()}|{df.d.min()}..{df.d.max()}|hit={df.won.mean():.4f}")
            tb = R6.Bundle(df, True, None)
        else:
            conn, df = R6.prep_df("underdog", "ps"); mcol = "mult_x" if "mult_x" in df else "mult"
            drop, unver, inwin = R5.flag_mask(conn, df); df = df[(~drop) & (df.ltp.values == "regular") & ((df[mcol].astype(float) - 1.7857).abs() < .15) & (df.d.values >= D(2026, 10, 20))].reset_index(drop=True)
            df = refact(df); df["oid"] = np.arange(len(df)); sets = ["BT2", "BT3", "BT4"]; price = "BT"
            tee(f"R8SX|target=betr-proxy (UD standard-odds regular legs, flag-free)|legs={len(df)}|days={df.d.nunique()}|hit={df.won.mean():.4f}")
            tb = R6.Bundle(df, True, None)
        dbp, dbu = load_donors(tb.E.days)
        tp = donor_tabs(dbp, tb.E.days); tu = donor_tabs(dbu, tb.E.days)
        donors = {"NONE": None, "PP": tp, "UD": tu, "PPUD": add_donor(tp, tu)}
        donors = {k: v for k, v in donors.items() if k in DON}
        run_sx_target(tgt, tb, donors, sets, price, tb.E.days)


# ====================================================================================== MODE rk (task 4): new ranking/trailing keys
def load_full_log(conn):
    """per player: ords, minutes, stat series (same props as RP.load_log), opponent abbreviation, rest class of each game (0 = back-to-back, 1 = one day, 2 = 2+ days; 2 for the first game)"""
    gl = conn.execute("""select replace(player_id,'nba_',''), game_date, matchup, min, pts, reb, ast, fg3m, stl, blk, dd2, td3 from nba_stats.player_game_log
        where coalesce(min,0)>0 and game_date>=date '2024-07-01' order by 1,2""").fetchall()
    tmp = collections.defaultdict(list)
    for r in gl: tmp[r[0]].append(r)
    G = {}
    for pid, rs in tmp.items():
        a = np.array([[float(x or 0) for x in r[3:]] for r in rs]); ords = np.array([r[1].toordinal() for r in rs])
        mins, pts, reb, ast, fg3, stl, blk, dd, td = a.T
        opp = [str(r[2]).replace("vs.", " ").replace("@", " ").split()[-1] if r[2] else "" for r in rs]
        gap = np.r_[99, np.diff(ords)] - 1; rest = np.where(gap <= 0, 0, np.where(gap == 1, 1, 2))
        G[pid] = dict(ords=ords, mins=mins, opp=opp, rest=rest, ser={"points": pts, "rebounds": reb, "assists": ast, "threes_made": fg3, "steals": stl, "blocks": blk, "pra": pts + reb + ast,
                      "pts_reb": pts + reb, "pts_ast": pts + ast, "reb_ast": reb + ast, "stocks": stl + blk, "double_double": dd, "triple_double": td})
    return G


def rk_feats(df, G, rk, rkmax=40):
    """per leg with K-rank<=rkmax: ps (recency-smoothed P), pmc (minutes-conditioned), mts (side-signed minutes trend, clipped), prs (rest-matched), opp (opponent abbreviation of the game that day)"""
    from scipy.special import ndtr
    n = len(df); ps = np.full(n, np.nan); pmc = np.full(n, np.nan); mts = np.full(n, np.nan); prs = np.full(n, np.nan); opp = np.array([""] * n, dtype=object)
    N = 20; w = 0.5 ** (np.arange(N) / 10.0)
    pid_, prop_, dn_, line_, side_ = df.pid.values, df.prop.values, df.dn.values, df.line.values, df.side.values
    for i in np.where(rk <= rkmax)[0]:
        g = G.get(pid_[i])
        if g is None: continue
        k = int(np.searchsorted(g["ords"], dn_[i], "left"))
        if k < len(g["ords"]) and g["ords"][k] == dn_[i]: opp[i] = g["opp"][k]
        s_ = g["ser"].get(prop_[i])
        if s_ is None or k < 8: continue
        lo = max(0, k - N); x = s_[lo:k][::-1]; mn = g["mins"][lo:k][::-1]; rs_ = g["rest"][lo:k][::-1]; m = len(x)
        med = float(np.median(x)); mad = 1.4826 * float(np.median(np.abs(x - med))); scale = max(mad, .7 * float(x.std()), .5); ln = float(line_[i])
        phi = ndtr((x - ln) / (.35 * scale + .05)); ww = w[:m]; sg = 1.0 if side_[i] == "Over" else -1.0
        po = float((ww * phi).sum() / ww.sum()); ps[i] = po if sg > 0 else 1 - po
        m5 = float(mn[:5].mean()); m20 = float(mn.mean())
        sel = np.abs(mn - m5) <= .25 * max(m5, 1.0)
        if sel.sum() >= 6: pm = float((ww * sel * phi).sum() / (ww * sel).sum()); pmc[i] = pm if sg > 0 else 1 - pm
        else: pmc[i] = ps[i]
        mts[i] = sg * float(np.clip((m5 - m20) / max(m20, 1.0), -.3, .3))
        # current rest class: days since the previous game
        cur = 2 if k == 0 else (0 if dn_[i] - g["ords"][k - 1] - 1 <= 0 else (1 if dn_[i] - g["ords"][k - 1] - 1 == 1 else 2))
        wr = ww * np.where(rs_ == cur, 2.0, 1.0); pr = float((wr * phi).sum() / wr.sum()); prs[i] = pr if sg > 0 else 1 - pr
    return ps, pmc, mts, prs, opp


def re_signed(df, hd, won, grp_cols_arrays, k):
    """walk-forward empirical-Bayes random effect of the SIGNED residual (won-hd)*(+1 Over/-1 Under) per group, from legs on strictly earlier days, shrunk by k. returns array r (signed for the leg's own side)."""
    sg = np.where(df.side.values == "Over", 1.0, -1.0); res = (won - hd) * sg
    t = pd.DataFrame({"g": grp_cols_arrays, "dn": df.dn.values, "res": res})
    d = t.groupby(["g", "dn"]).agg(rs=("res", "sum"), n=("res", "size")).reset_index().sort_values(["g", "dn"])
    d["crs"] = d.groupby("g").rs.cumsum() - d.rs; d["cn"] = d.groupby("g").n.cumsum() - d.n
    m = t[["g", "dn"]].merge(d[["g", "dn", "crs", "cn"]], on=["g", "dn"], how="left")
    r = m.crs.values / (m.cn.values + k)
    return np.where(np.isfinite(r), r, 0.0) * sg


def mode_rk():
    conn, df, b = build_ud_bundle()
    E = b.E; hd = b.hd; mm = b.mm; won = E.won.astype(float); K = hd * mm; b.RANKK["K"] = K
    G = load_full_log(conn)
    rk = b.stats_P("R_K", K)["rk"]
    t0 = pd.Timestamp.now(); ps, pmc, mts, prs, opp = rk_feats(b.df, G, rk, 40)
    tee(f"R8RK|features in {(pd.Timestamp.now() - t0).total_seconds():.0f}s|coverage rk<=40: ps={np.isfinite(ps[rk <= 40]).mean():.3f} pmc={np.isfinite(pmc[rk <= 40]).mean():.3f} prs={np.isfinite(prs[rk <= 40]).mean():.3f} opp={np.mean(opp[rk <= 40] != ''):.3f}")
    fam = np.array([R7.fam_of(p) for p in b.df.prop.values])
    rp = re_signed(b.df, hd, won, b.df.pid.values, 200.0)
    og = np.array([f"{o}|{f}" if o else "" for o, f in zip(opp, fam)]); og = np.where(og == "", "NA|NA", og)
    # opponent effect needs opponent for ALL legs of the day that history is built from: legs outside rk<=40 have no opp -> history built from rk<=40 legs only (documented)
    ro = re_signed(b.df, hd, won, og, 300.0); ro = np.where(opp == "", 0.0, ro)
    tee(f"R8RK|player RE: sd of shrunk signed residual={rp.std():.4f}; opponent RE sd={ro.std():.4f}")
    big = ~(rk <= 40); cand = {}
    nf = lambda arr, fill=.5: np.where(np.isfinite(arr), arr, fill)
    for a in (1.0, 3.0): cand[f"Kh_p{a:g}"] = (hd + a * rp) * mm
    for a in (1.0, 3.0): cand[f"Kh_o{a:g}"] = (hd + a * ro) * mm
    for a in (1.0, 3.0): cand[f"Kmc{a:g}"] = K * np.exp(a * (nf(pmc) - .5))
    for a in (1.0, 2.0): cand[f"Kmt{a:g}"] = K * np.exp(a * 3.0 * nf(mts, 0.0))
    cand["Krs3"] = K * np.exp(3.0 * (nf(prs) - .5))
    cand["Kps3"] = K * np.exp(3.0 * (nf(ps) - .5))     # r7 reference form with this feature builder (sanity)
    for nm_, key in cand.items(): b.RANKK[nm_] = key       # legs with K-rank>40 have no features -> neutral (untilted K); documented approximation
    # leg-level AUC diagnostics (top-5-by-K legs)
    top = rk <= 5; sea = (b.df.d.values >= D(2026, 7, 1))
    sig = {"hd": hd, "K": K, "ps": ps, "pmc": pmc, "mts": mts, "prs": prs, "player_RE": rp, "opp_RE": ro, "hd+player_RE": hd + 3 * rp, "hd+opp_RE": hd + 3 * ro}
    for nm_, f in sig.items():
        parts = []
        for lbl, mk in (("25/26", ~sea), ("26/27", sea)):
            m = top & mk & np.isfinite(f); parts.append(f"{lbl}: AUC={R5.legauc(won[m], f[m]):.4f} n={int(m.sum())}")
        tee(f"R8RKAUC|{nm_}|top5-by-K legs|" + " | ".join(parts))
    c7 = R7.Ctx7(b)
    sets = os.environ.get("SETS", "UD2,UD4").split(","); rules = R7.sel_rules(); names = os.environ.get("KEYS", "K," + ",".join(cand)).split(",")
    matrix8(c7, "UD", sets, rules, tuple(names), pre=True)


def mode_diag():
    """why does Kpl3 yield fewer slips on the 12-10..12-21 days? eligible-leg counts per day for K vs Kpl3 and game-log feature coverage by day"""
    conn, df, b = build_ud_bundle(); add_keys(conn, b, ["K", "Kpl3"]); c7 = R7.Ctx7(b); E = b.E
    zmed, ps, pl = R7.gl_feats(conn, b.df)
    for nm in ("K", "Kpl3"):
        Pst, P2 = c7.pst(nm, True); qb = c7.qbfun(nm, "BLD", .55, 4)
        sel = (P2["rk"] <= qb[E.mi, E.b]) & (P2["rk"] <= 4) & E.team & b.keep & (E.dn >= R5.EVD0)
        days = E.days[E.days >= D(2026, 11, 25).toordinal()]
        tee(f"R8DIAG|{nm}|eligible legs per day (BLD T.55 RK4) " + " ".join(f"{D.fromordinal(int(d)).strftime('%m-%d')}:{int(sel[E.dn == d].sum())}" for d in days))
    dn = E.dn
    for d in E.days[E.days >= D(2026, 12, 8).toordinal()]:
        m = dn == d
        tee(f"R8DIAG|day {D.fromordinal(int(d))}|legs={int(m.sum())}|p_lcb finite={np.isfinite(pl[m]).mean():.3f}|team known={E.team[m].mean():.3f}|hd finite={np.isfinite(b.hd[m]).mean():.3f}|mean hd={np.nanmean(b.hd[m]):.3f} mean p_lcb={np.nanmean(pl[m]):.3f}")


def mode_pp():
    conn, df = R6.prep_df("prizepicks", "ps"); df = df.reset_index(drop=True)
    tee(f"R8LOAD|PP legs={len(df)}|last date={df.d.max()}")
    b = R6.Bundle(df, True, None); c7 = R7.Ctx7(b)
    sets = os.environ.get("SETS", "PP5,PP4").split(","); rules = R7.sel_rules()
    matrix8(c7, "PP", sets, rules, ("hd",), pre=False)


def main():
    {"ext": mode_ext, "agg": mode_agg, "bands": mode_bands, "sx": mode_sx, "rk": mode_rk, "diag": mode_diag, "pp": mode_pp}[MODE8]()


if __name__ == "__main__":
    main()
