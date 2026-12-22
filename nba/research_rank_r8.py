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
    ref_rule, ref_key = os.environ.get("AREF", "BLD"), os.environ.get("AKEY", "K")
    verdict = collections.defaultdict(dict)
    for st in sets:
        for fl in fills:
            A = load_pool(conn, f"R8P|UD|{st}|rank=%|fill={fl}|lt=rl|rule=%")
            parse = lambda k: (k.split("rank=")[1].split("|")[0], k.split("rule=")[1])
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
            A = load_pool(conn, f"R8P|UD|{st}|rank=%|fill={fl}|lt=rl|rule=%")
            for k, (days, xv, c) in sorted(A.items()):
                kk = k.split("rank=")[1].split("|")[0]
                if kk.startswith(("Kpl3pl", "Krand")): tee(f"R8PLACEBO|{st}|{fl}|key={kk}|rule={k.split('rule=')[1]}|ROI={100 * xv.sum() / c.sum():+.1f}|holdout={roi_m(xv, c, days >= HO0):+.1f}")


def main():
    {"ext": mode_ext, "agg": mode_agg}[MODE8]()


if __name__ == "__main__":
    main()
