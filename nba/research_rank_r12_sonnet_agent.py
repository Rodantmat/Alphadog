#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 12 (front: rankings & trailings), engine nba/research_rank_r12_sonnet_agent.py on top of research_rank_r11_agent -> r10 -> r9 -> ... -> r3.
Writes only nba_research.x_rank_lines (tee, tag r12rk) and nba_research.x_rank_r12_pool (plateau daily arrays). Nothing production is touched.

TASKS
 1  stack test: UD trailing gate tr10>=.6 (ROI r12 lead) x rav fill x weighted market veto mvw3b2 x drop-Questionable (a08q), nested/marginal (does the gate add on top of the veto and vice versa)
 2  status-aware void model: P(void) = P(DNP | status at 21:30Z cut, listing lateness, missed previous game, minutes tier, tip proximity, reason class, team reliability), ridge-logistic refit
    monthly AS-OF on 2024-10..now injury snapshots x game log (DNP = no game-log row with min>0, the live void definition 'no_game_row'); validated on the live voids of 12-17..12-21
    (independent of the training) per app (UD, PP, Sleeper, Fliff); used as veto (pvv*), expected-value rank key (Kpv, rav_hpv), and in the exact void-aware settlement (settle_pv)
 3  R11 next-ideas doable now: PP keep-list x veto-clean fill, Sleeper/Fliff slip level on the apps' own graded legs derived from the UD / PP pool (>=30 graded days exist), all structures
 4  online-research techniques (late-listed Questionable plays 47% vs 60% early; missed-previous-game; minutes tier; Questionable minutes trim; teammate-Questionable usage uncertainty; team reliability)
MODES (env MODE12): run  APP=UD|PP G12=UA|UB|PA|DSL|DFL|S   slip-level candidate list, plateau of 9 cells stored in x_rank_r12_pool (default settle AND PV settle)
                    agg  APP PFX SETS                      paired CIs, reality check, stacking decomposition, verdict
                    diag APP                               pv-model calibration (history as-of + live voids per app), leg-level residuals
Env: MODE12 APP G12 SETS ONLY TS RKS PFX"""
import os, re, sys, json, math, datetime as dt
os.environ.setdefault("TAG", "r12rk")
APP = os.environ.get("APP", "UD"); MODE12 = os.environ.get("MODE12", "run"); G12 = os.environ.get("G12", "UA")
os.environ["APP"] = APP
os.environ.setdefault("GRP", "g1" if APP == "UD" else "g3")
os.environ.setdefault("MODE11", "run")
import numpy as np, pandas as pd, psycopg
from zoneinfo import ZoneInfo
import research_rank_r11_agent as R11
R10 = R11.R10; R9 = R10.R9; R8 = R9.R8; R7 = R8.R7; R6 = R8.R6; R5 = R8.R5; RP = R8.RP; tee = R8.tee; D = dt.date
S_ = R10.S_; logit = R10.logit; sigm = R10.sigm
ET = ZoneInfo("America/New_York")
HO0 = R8.HO0
TAG12 = os.environ.get("TAG", "r12rk"); RP.TAG = TAG12
# extra structures (size, flex, slips/day). UD: Power only 2-pick (rule); Flex 3-6
for k_, v_ in {"UD3": (3, True, 3), "UD5": (5, True, 3), "UD6": (6, True, 3), "PP2": (2, False, 3), "PP3P": (3, False, 3), "PP3F": (3, True, 3), "PP6": (6, True, 3), "X2": (2, False, 3), "X3F": (3, True, 3), "X4F": (4, True, 3), "X5F": (5, True, 3), "X6F": (6, True, 3), "X3P": (3, False, 3)}.items():
    R6.ST.setdefault(k_, v_)
_pw12 = None


def store12(key, days, XV, C):
    global _pw12
    if _pw12 is None:
        _pw12 = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        _pw12.execute("create table if not exists nba_research.x_rank_r12_pool(tag text, key text, ts timestamptz default now(), days text, xv text, c text)")
    _pw12.execute("delete from nba_research.x_rank_r12_pool where key=%s", (key,))
    _pw12.execute("insert into nba_research.x_rank_r12_pool(tag,key,days,xv,c) values (%s,%s,%s,%s,%s)",
                  (TAG12, key, json.dumps([int(d) for d in days]), json.dumps([round(float(v), 5) for v in XV]), json.dumps([round(float(v), 3) for v in C])))



# ====================================================================================== B01 cache (the per-book exact-line query takes 10-30 min under load; compute once, reuse across runs)
_orig_b01 = R11.b01_feats


def b01_cached(conn, b):
    tbl = "nba_research.x_rank_r12_b01_" + APP.lower(); df = b.df.reset_index(drop=True); n = len(df)
    key = pd.DataFrame({"d": df.d.values, "pid": df.pid.values, "prop": df.prop.values, "side": df.side.values, "line": df.line.values.astype(float), "ltp": df.ltp.values})
    kc = ["d", "pid", "prop", "side", "line", "ltp"]
    try:
        rows = conn.execute(f"select d,pid,prop,side,line::float,ltp,pm_m,pm_p,pm_w,bk,wused from {tbl}").fetchall()
    except Exception:
        try: conn.rollback()
        except Exception: pass
        rows = []
    if rows:
        C = pd.DataFrame(rows, columns=kc + ["pm_m", "pm_p", "pm_w", "bk", "wused"]).drop_duplicates(kc)
        M_ = key.merge(C, on=kc, how="left"); share = M_.wused.notna().mean()
        tee(f"R12B01|cache {tbl} rows={len(C)} matched share={share:.4f}")
        if share >= .997:
            pm = {"m": M_.pm_m.astype(float).values, "p": M_.pm_p.astype(float).values, "w": M_.pm_w.astype(float).values}
            return pm, M_.bk.astype(float).values, M_.wused.fillna(0).astype(float).values > 0
    pm, bkx, wused = _orig_b01(conn, b)
    try:
        w2 = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        w2.execute(f"create table if not exists {tbl}(d date, pid text, prop text, side text, line float, ltp text, pm_m float, pm_p float, pm_w float, bk float, wused int)")
        w2.execute(f"delete from {tbl}")
        f_ = lambda v: None if not np.isfinite(v) else float(v)
        with w2.cursor() as cur:
            with cur.copy(f"copy {tbl} from stdin") as cp:
                for i in range(n): cp.write_row([key.d.values[i], key.pid.values[i], key.prop.values[i], key.side.values[i], float(key.line.values[i]), key.ltp.values[i], f_(pm["m"][i]), f_(pm["p"][i]), f_(pm["w"][i]), f_(bkx[i]), int(bool(wused[i]))])
        tee(f"R12B01|cache written {tbl} rows={n}")
    except Exception as e: tee(f"R12ERR|b01 cache write {type(e).__name__} {e}")
    return pm, bkx, wused


R11.b01_feats = b01_cached

# ====================================================================================== trailing hit-rate gate (tr5 / tr10), as-of, strictly earlier appearance-days
def tr_feats(b, won):
    df = b.df.reset_index(drop=True)
    t = pd.DataFrame({"pid": df.pid.values, "prop": df.prop.values, "side": df.side.values, "dn": df.dn.values, "won": np.asarray(won, float)})
    day = t.groupby(["pid", "prop", "side", "dn"], sort=True).won.mean().reset_index()
    g = day.groupby(["pid", "prop", "side"], sort=False).won
    day["tr5"] = g.transform(lambda s: s.shift(1).rolling(5, min_periods=3).mean())
    day["tr10"] = g.transform(lambda s: s.shift(1).rolling(10, min_periods=6).mean())
    m = t[["pid", "prop", "side", "dn"]].merge(day[["pid", "prop", "side", "dn", "tr5", "tr10"]], on=["pid", "prop", "side", "dn"], how="left")
    assert len(m) == len(df)
    return m.tr5.values.astype(float), m.tr10.values.astype(float)


# ====================================================================================== status-aware void model
RCG = {"illness": "ill", "soft_tissue": "soft", "joint": "joint", "back": "back", "hand_wrist": "hand"}


def irls(X, y, lam=2.0, it=30):
    n, k = X.shape; w = np.zeros(k); pen = np.full(k, lam); pen[0] = 0.0
    for _ in range(it):
        z = X @ w; p = 1 / (1 + np.exp(-np.clip(z, -30, 30))); W = np.maximum(p * (1 - p), 1e-6)
        gr = X.T @ (y - p) - pen * w; H = (X * W[:, None]).T @ X + np.diag(pen) + 1e-6 * np.eye(k)
        st = np.linalg.solve(H, gr); w += st
        if np.abs(st).max() < 1e-6: break
    return w


def tip_utc(d, gt):
    m = re.search(r"(\d{1,2}):(\d{2})\s*([AaPp][Mm])?", str(gt))
    if not m: return None
    h, mi = int(m.group(1)), int(m.group(2)); ap = (m.group(3) or "").lower()
    if ap == "pm" and h < 12: h += 12
    elif ap == "am" and h == 12: h = 0
    elif not ap and h < 12: h += 12            # '08:00' is 8 pm ET in this table; noon tips are written 12:xx
    try: return dt.datetime(d.year, d.month, d.day, h % 24, mi, tzinfo=ET).astimezone(dt.timezone.utc)
    except Exception: return None


def design(H):
    st = H.status.values; q = (st == "Questionable").astype(float); d_ = (st == "Doubtful").astype(float); p = (st == "Probable").astype(float); a = (st == "Available").astype(float)
    rc = H.rcg.values; late = H.late.values.astype(float); miss = H.missed.values.astype(float); m10 = H.m10.values
    mhi = (m10 >= 28).astype(float); mlo = (m10 < 20).astype(float); hq = H.hq.values
    cols = [np.ones(len(H)), q, d_, p, a, q * late, q * miss, q * mhi, q * mlo, q * (hq <= .5), q * (hq > 4.5), q * (rc == "ill"), q * (rc == "soft"), q * (rc == "joint"), q * (rc == "back"), q * (rc == "hand"),
            p * late, p * miss, q * H.tmrel.values * 5.0, mhi]
    return np.column_stack(cols)


def build_pv(conn, b, F):
    """returns per-leg raw P(void) (as-of), listed flags, tmq, plus the history table H (for diagnostics)"""
    df = b.df.reset_index(drop=True); n = len(df)
    g = R10.load_gl(conn); gb = g.groupby("pid", sort=False)["min"]; g["m10"] = gb.transform(lambda s: s.rolling(10, min_periods=5).mean()); g["ldn"] = g["dn"]
    names = {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
    nm2pid = {}
    for pid, nm in names.items(): nm2pid.setdefault(R5.norm(nm), pid)
    cut_sql = "((game_date + time '21:30') at time zone 'UTC')"
    rows = conn.execute(f"""select distinct on (game_date, team, player_name) game_date, team, player_name, status, reason_class, game_time, snapshot_ts
        from nba_daily.injury_report_snapshots where game_date >= date '2024-10-01' and snapshot_ts <= {cut_sql}
        order by game_date, team, player_name, snapshot_ts desc""").fetchall()
    I = pd.DataFrame(rows, columns=["d", "team", "name", "status", "rc", "gtm", "ts"]); I = I[I.status.isin(["Questionable", "Doubtful", "Probable", "Available"])].copy()
    fr = conn.execute(f"""select game_date, team, player_name, min(snapshot_ts) from nba_daily.injury_report_snapshots where game_date >= date '2024-10-01'
        and status in ('Questionable','Doubtful','Probable') and snapshot_ts <= {cut_sql} group by 1,2,3""").fetchall()
    Fr = pd.DataFrame(fr, columns=["d", "team", "name", "first_ts"])
    I = I.merge(Fr, on=["d", "team", "name"], how="left"); I["dn"] = [x.toordinal() for x in I.d]
    I["tc"] = [R10.NAME2CODE.get(str(t).lower()) for t in I.team.values]; I = I[I.tc.notna()].copy()
    def flip(nm):
        s = str(nm)
        if "," in s: a, b_ = s.split(",", 1); s = b_.strip() + " " + a.strip()
        return R5.norm(s)
    I["pid"] = [nm2pid.get(flip(x)) for x in I.name.values]; I = I[I.pid.notna()].drop_duplicates(["dn", "pid"]).copy()
    # played / team schedule
    played = set(zip(g.pid.values, g.dn.values)); tsched = {}
    for tcode, dn in zip(g.team.values, g.dn.values): tsched.setdefault(tcode, set()).add(dn)
    tsorted = {k: np.array(sorted(v)) for k, v in tsched.items()}
    cnt = g.groupby("dn").size(); okday = set(cnt[cnt >= 20].index.values)
    I = I[[(tc in tsched and dn in tsched[tc] and dn in okday) for tc, dn in zip(I.tc.values, I.dn.values)]].copy()
    I["dnp"] = np.array([0.0 if (p, dn) in played else 1.0 for p, dn in zip(I.pid.values, I.dn.values)])
    A = R10.asof_merge(I.reset_index(drop=True), g, "pid", "dn", "dn", ["m10", "ldn"]); I = I.reset_index(drop=True); I["m10"] = A.m10.values; I["ldn"] = A.ldn.values
    prevt = np.array([(tsorted[tc][np.searchsorted(tsorted[tc], dn) - 1] if np.searchsorted(tsorted[tc], dn) > 0 else -1) for tc, dn in zip(I.tc.values, I.dn.values)])
    I["missed"] = np.where(np.isfinite(I.ldn.values), (I.ldn.values < prevt).astype(float), 1.0)
    cache = {}
    tips = []; hq = []; late = []
    for d, gt, ft in zip(I["d"].values, I["gtm"].values, I["first_ts"].values):
        k = (d, gt)
        if k not in cache: cache[k] = tip_utc(d, gt)
        tp = cache[k]
        if tp is None: hq.append(2.5); late.append(0.0); continue
        cutd = dt.datetime(d.year, d.month, d.day, 21, 30, tzinfo=dt.timezone.utc); hq.append((tp - cutd).total_seconds() / 3600.0)
        if ft is None or (isinstance(ft, float) and np.isnan(ft)) or pd.isna(ft): late.append(0.0)
        else:
            ftt = pd.Timestamp(ft); ftt = ftt.tz_localize("UTC") if ftt.tzinfo is None else ftt.tz_convert("UTC"); late.append(1.0 if (tp - ftt.to_pydatetime()).total_seconds() / 3600.0 < 12.0 else 0.0)
    I["hq"] = hq; I["late"] = late; I["rcg"] = [RCG.get(x, "other") for x in I.rc.values]
    I["mon"] = [x.year * 12 + x.month for x in I.d.values]
    H = I[I.m10.fillna(0) >= 12].copy().reset_index(drop=True)
    tee(f"R12PV|history rows listed Q/D/Prob/Avail rotation (m10>=12): {len(H)}|days {H.dn.nunique()}|status counts " + ",".join(f"{k}:{v}" for k, v in H.status.value_counts().items()) + "|DNP rate by status " + ",".join(f"{k}:{v:.3f}" for k, v in H.groupby('status').dnp.mean().items()))
    # team reliability (as-of, strictly earlier months): EB residual of dnp vs status mean on Q/P/D rows
    base_st = H.groupby("status").dnp.mean().to_dict(); H["res"] = H.dnp.values - H.status.map(base_st).values; QPD = H.status.isin(["Questionable", "Probable", "Doubtful"]).values
    H["tmrel"] = 0.0; mons = sorted(set(H.mon.values))
    for m in mons:
        tr = H[(H.mon < m) & QPD]; li = np.where(H.mon.values == m)[0]
        if len(tr) < 50: continue
        s = tr.groupby("tc").res.agg(["sum", "count"]); v = (s["sum"] / (s["count"] + 20.0)).to_dict(); H.loc[li, "tmrel"] = [v.get(t, 0.0) for t in H.tc.values[li]]
    # monthly as-of ridge-logistic
    H["pv"] = np.nan; dflt = {"Questionable": .45, "Doubtful": .95, "Probable": .10, "Available": .03}
    for m in mons:
        li = np.where(H.mon.values == m)[0]; tr = H[H.mon < m]
        if len(tr) < 400 or tr.dnp.sum() < 40: H.loc[li, "pv"] = [dflt[s_] for s_ in H.status.values[li]]; continue
        w = irls(design(tr), tr.dnp.values.astype(float)); H.loc[li, "pv"] = 1 / (1 + np.exp(-np.clip(design(H.iloc[li]) @ w, -30, 30)))
    H["pv"] = H.pv.astype(float).clip(.005, .995)
    last = H[H.dn >= D(2025, 12, 1).toordinal()]
    for stt in ("Questionable", "Doubtful", "Probable", "Available"):
        s = last[last.status == stt]
        if len(s): tee(f"R12PVCAL|history as-of (2025-12+)|{stt}|n={len(s)}|DNP actual={s.dnp.mean():.3f}|predicted={s.pv.mean():.3f}")
    s = last[last.status == "Questionable"]
    for nm, msk in (("late", s.late.values == 1), ("early", s.late.values == 0), ("missed prev", s.missed.values == 1), ("played prev", s.missed.values == 0), ("m10>=28", s.m10.values >= 28), ("m10<20", s.m10.values < 20),
                    ("tip<=.5h after cut", s.hq.values <= .5), ("tip>4.5h after cut", s.hq.values > 4.5), ("illness", s.rcg.values == "ill"), ("joint", s.rcg.values == "joint")):
        if msk.sum() >= 30: tee(f"R12PVCAL|history as-of Questionable split {nm}|n={int(msk.sum())}|DNP actual={s.dnp.values[msk].mean():.3f}|predicted={s.pv.values[msk].mean():.3f}")
    # teammate-Questionable count (rotation m10>=15) per team-day
    qd = H[(H.status.isin(["Questionable", "Doubtful"])) & (H.m10 >= 15)].groupby(["dn", "tc"]).size().to_dict()
    # map to legs
    Aleg = R10.asof_merge(df, g, "pid", "dn", "dn", ["team"]); lteam = Aleg.team.values
    key = pd.DataFrame({"pid": df.pid.values, "dn": df.dn.values}).merge(H[["pid", "dn", "pv", "status", "late", "hq", "dnp"]], on=["pid", "dn"], how="left")
    pvraw = key.pv.values.astype(float); listed = np.isfinite(pvraw); stat = key.status.values
    pv0 = 0.011
    pvl = np.where(listed, pvraw, pv0)
    tmq = np.zeros(n)
    for i in range(n):
        t = lteam[i]
        if isinstance(t, str):
            tmq[i] = qd.get((df.dn.values[i], t), 0) - (1 if (listed[i] and stat[i] in ("Questionable", "Doubtful") and F.get("m10") is not None and np.isfinite(F["m10"][i]) and F["m10"][i] >= 15) else 0)
    tee(f"R12PV|legs listed {listed.mean():.3f}|mean pv over listed {np.nanmean(pvraw):.3f}|share pv>.2 {np.mean(pvl > .2):.4f}|share pv>.1 {np.mean(pvl > .1):.4f}|teammate-Q>=1 share {np.mean(tmq >= 1):.3f}")
    return pvl, listed, stat, tmq, H, key


def live_validate(conn, H):
    """independent validation: observed void rates of the live board 12-17..12-21 (legs_graded_live voided = 'no_game_row') vs the as-of model, per app, plus per-app calibration factor.
    Uses the injury-listed history table H (pv is as-of: trained on months strictly before the leg's month, so December live days are out of sample)."""
    out = {}; Hk = H[["pid", "dn", "pv", "status", "late", "m10"]].drop_duplicates(["pid", "dn"])
    for ap in ("underdog", "prizepicks", "sleeper", "fliff"):
        rows = conn.execute("select game_date, replace(player_id,'nba_',''), bool_or(voided) from nba_research.legs_graded_live where app=%s group by 1,2", (ap,)).fetchall()
        L = pd.DataFrame(rows, columns=["d", "pid", "void"]); L["dn"] = [x.toordinal() for x in L.d]; M = L.merge(Hk, on=["pid", "dn"], how="left")
        fl = M.pv.notna().values; ob = M.void.values.astype(float); pvv = np.where(fl, M.pv.fillna(0).values, 0.011)
        cal = ob[fl].sum() / max(pvv[fl].sum(), 1e-9) if fl.sum() >= 30 else 1.0; b0 = ob[~fl].mean() if (~fl).sum() >= 50 else .011
        tee(f"R12LIVE|{ap}|player-days {len(M)}|voided {int(ob.sum())} ({ob.mean():.4f})|listed rotation n={int(fl.sum())} observed {ob[fl].mean() if fl.any() else float('nan'):.4f} predicted {pvv[fl].mean() if fl.any() else float('nan'):.4f}|unlisted n={int((~fl).sum())} observed {b0:.4f} (model const .011)|calibration factor listed {cal:.3f}")
        for stt in ("Questionable", "Doubtful", "Probable", "Available"):
            m = fl & (M.status.values == stt)
            if m.sum() >= 10: tee(f"R12LIVE|{ap}|{stt}|n={int(m.sum())}|observed {ob[m].mean():.3f}|predicted {pvv[m].mean():.3f}")
        q = fl & (M.status.values == "Questionable")
        for nm, mk in (("late-listed", q & (M.late.values == 1)), ("early-listed", q & (M.late.values == 0))):
            if mk.sum() >= 10: tee(f"R12LIVE|{ap}|Questionable {nm}|n={int(mk.sum())}|observed {ob[mk].mean():.3f}|predicted {pvv[mk].mean():.3f}")
        for lo, hi in ((0, .35), (.35, .5), (.5, .65), (.65, 1.01)):
            m = q & (pvv >= lo) & (pvv < hi)
            if m.sum() >= 10: tee(f"R12LIVE|{ap}|Questionable pv in [{lo},{hi})|n={int(m.sum())}|observed {ob[m].mean():.3f}|predicted {pvv[m].mean():.3f}")
        out[ap] = (cal, b0)
    return out


# ====================================================================================== prepare
def make_and(b, name):
    M = b.MASK
    if name in M: return True
    parts = name.split("&")
    if all(p in M for p in parts):
        m = np.ones(len(b.keep), bool)
        for p in parts: m = m & M[p]
        M[name] = m; return True
    return False


def prepare12():
    conn, df, b, c, rkK, won, S = R11.prepare11(APP)
    df = b.df.reset_index(drop=True); F = b.F; n = len(df); M = b.MASK; E = b.E
    tr5, tr10 = tr_feats(b, won)
    M["trg6"] = np.isfinite(tr10) & (tr10 >= .6); M["trg5"] = np.isfinite(tr5) & (tr5 >= .55)
    ev = b.keep & (rkK <= 5) & (df.dn.values >= R5.EVD0)
    tee(f"R12TR|{APP}|tr10 finite {np.isfinite(tr10).mean():.3f}|gate share of K-top5 eval legs passing tr10>=.6: {M['trg6'][ev].mean():.3f}|tr5>=.55: {M['trg5'][ev].mean():.3f}")
    pvl, listed, stat, tmq, H, key = build_pv(conn, b, F)
    cal = live_validate(conn, H)
    apn = {"UD": "underdog", "PP": "prizepicks"}[APP]; c_app, b_app = cal.get(apn, (1.0, .011))
    pv_app = np.where(listed, np.clip(pvl * c_app, .003, .99), b_app)
    b.pv_raw = pvl; b.pv_app = pv_app; b.listed = listed; b.cal = cal
    for t in (.10, .35, .45, .55): M[f"pvv{int(t * 100)}"] = pvl <= t
    M["tmq0"] = tmq < 1
    oq = np.nan_to_num(F.get("ownq", np.zeros(n)), nan=0.0) > 0; M["qover"] = ~(oq & (df.side.values == "Over"))
    for t in (.10, .35, .45, .55): tee(f"R12MASK|{APP}|pvv{int(t * 100)} vetoes {1 - M[f'pvv{int(t * 100)}'][ev].mean():.3f} of K-top5 eval legs")
    tee(f"R12MASK|{APP}|a08q vetoes {1 - M['a08q'][ev].mean():.3f}|tmq0 vetoes {1 - M['tmq0'][ev].mean():.3f}|qover vetoes {1 - M['qover'][ev].mean():.3f}")
    K = b.RANKK["K"]; b.RANKK["Kpv"] = K * (1 - pvl); b.hand_pv = b.hand * (1 - pvl)
    # size-matched random placebos
    allc = np.ones(n, bool)
    for nm, src, sd in (("rand_trg6_s1", "trg6", 81), ("rand_trg6_s2", "trg6", 82), ("rand_pvv35_s1", "pvv35", 83), ("rand_mvw3b2_s1", "mvw3b2", 84)):
        if src in M: M[nm] = R11.make_rand(b, M[src], allc, sd)
    # leg-level residuals for Questionable legs (minutes-trim / Over-Under asymmetry), K-top5 eval legs
    sea = df.d.values >= D(2026, 7, 1); days = np.unique(df.dn.values[ev]); di = np.searchsorted(days, df.dn.values); hd = b.hd
    def resid(nm, m):
        for lbl, mk in (("25/26", ~sea), ("26/27", sea)):
            mm_ = ev & mk & m
            if mm_.sum() < 40: continue
            r = won[mm_] - hd[mm_]; s_ = np.bincount(di[mm_], weights=(won - hd)[mm_], minlength=len(days)); nn = np.bincount(di[mm_], minlength=len(days)).astype(float)
            ib = R7.boot_idx(len(days), 1000); q = s_[ib].sum(1) / np.maximum(nn[ib].sum(1), 1e-9)
            tee(f"R12RESID|{APP}|{nm}|{lbl}|n={int(mm_.sum())}|hit={won[mm_].mean():.4f} hd={hd[mm_].mean():.4f} resid={r.mean():+.4f} CI90 [{np.percentile(q, 5):+.4f},{np.percentile(q, 95):+.4f}]")
    ov = df.side.values == "Over"
    resid("own Q/D flagged Over", oq & ov); resid("own Q/D flagged Under", oq & ~ov); resid("not flagged Over", ~oq & ov); resid("not flagged Under", ~oq & ~ov)
    resid("teammate-Q>=1 Over", (tmq >= 1) & ov); resid("teammate-Q>=1 Under", (tmq >= 1) & ~ov); resid("pv>.2 any", pvl > .2); resid("pv in (.05,.2]", (pvl > .05) & (pvl <= .2))
    # the engine's resolve9 gets one extra fill: rav_hpv (hand * (1 - pv))
    orig = c.resolve9
    def res(fill, r, Pq, rk_sel, qb, pr):
        if fill == "rav_hpv":
            t = orig("rav_hand_shr", r, Pq, rk_sel, qb, pr); return ("rav", b.hand_pv, t[2], t[3])
        return orig(fill, r, Pq, rk_sel, qb, pr)
    c.resolve9 = res
    return conn, df, b, c, rkK, won, S


# ====================================================================================== specs
def sp(label, q, r, fill, m="ov0", role="cand"): return S_(label, q, r, fill, m=m, role=role)


def both(m, role="cand"):
    return [sp(f"K|K|base|BLD|{m}", "K", "K", "base", m, role), sp(f"K|K|rav|BLD|{m}", "K", "K", "rav_hand_shr", m, role)]


def specs12(app, grp):
    out = [sp("K|K|base|BLD", "K", "K", "base", role="refB"), sp("K|K|rav|BLD", "K", "K", "rav_hand_shr", role="refR")]
    if app == "UD" and grp in ("UA", "DSL", "DFL", "S"):
        ms = ["trg6", "trg5", "mvw3b2", "a08q", "trg6&mvw3b2", "trg6&a08q", "mvw3b2&a08q", "trg6&mvw3b2&a08q"]
        if grp in ("DSL", "DFL", "S"): ms = ["trg6", "mvw3b2", "a08q", "trg6&mvw3b2", "trg6&mvw3b2&a08q", "pvv35", "trg6&pvv35", "trg6&mvw3b2&pvv35", "mvw3b2&pvv35"]
        for m in ms: out += both(m)
        if grp == "UA":
            for m in ("rand_trg6_s1", "rand_trg6_s2", "rand_trg6_s1&mvw3b2"): out += both(m, "placebo")
    if app == "UD" and grp == "UB":
        for m in ("pvv10", "pvv35", "pvv45", "pvv55", "tmq0", "qover", "trg6&pvv35", "mvw3b2&pvv35", "trg6&mvw3b2&pvv35", "trg6&tmq0"): out += both(m)
        out += [sp("qK|rKpv|base|BLD", "K", "Kpv", "base"), sp("K|K|rav_hpv|BLD", "K", "K", "rav_hpv"), sp("K|Kpv|rav_hpv|BLD", "K", "Kpv", "rav_hpv"), sp("K|Kpv|base|BLD|trg6", "K", "Kpv", "base", "trg6"),
                sp("K|K|rav_hpv|BLD|trg6&mvw3b2", "K", "K", "rav_hpv", "trg6&mvw3b2")]
        out += both("rand_pvv35_s1", "placebo")
    if app == "PP" and grp in ("PA", "DSL", "DFL", "S"):
        ms = ["mveto3", "mveto3b2", "keepwf_def", "keepwf_def&mveto3", "pvv10", "pvv35", "pvv45", "a08q", "tmq0", "qover", "trg6", "keepwf_def&pvv35", "mveto3&pvv35", "keepwf_def&mveto3&pvv35"]
        if grp in ("DSL", "DFL", "S"): ms = ["mveto3", "keepwf_def", "keepwf_def&mveto3", "pvv35", "keepwf_def&pvv35", "keepwf_def&mveto3&pvv35", "a08q"]
        for m in ms: out += both(m)
        if grp == "PA":
            out += [sp("qK|rKpv|base|BLD", "K", "Kpv", "base"), sp("K|K|rav_hpv|BLD", "K", "K", "rav_hpv"), sp("K|Kpv|base|BLD|keepwf_def", "K", "Kpv", "base", "keepwf_def")]
            for m in ("mvrand3_s1", "mvrand3_s2", "mvrandkeep_def_s1", "rand_pvv35_s1"): out += both(m, "placebo")
    return out


def pv_settler(pv):
    return lambda E_, sl_, flex_: R11.settle_pv(E_, sl_, flex_, pv)


def mode_run():
    conn, df, b, c, rkK, won, S = prepare12()
    E = c.E; days = E.days[E.days >= R5.EVD0]; TS, RKS, _, _ = R7.grid_env(); ncell = len(TS) * len(RKS)
    sets = os.environ.get("SETS", ("UD2,UD4" if APP == "UD" else "PP5,PP4")).split(","); only = os.environ.get("ONLY")
    specs = specs12(APP, G12); _seen = set(); specs = [x_ for x_ in specs if not (x_["label"] in _seen or _seen.add(x_["label"]))]
    derived = G12 in ("DSL", "DFL")
    if derived:
        ap = "sleeper" if G12 == "DSL" else "fliff"
        x = pd.DataFrame(conn.execute("""select game_date, replace(player_id,'nba_',''), prop, side, line, won, mult from nba_research.legs_graded where app=%s and line_type='regular' and won is not null""", (ap,)).fetchall(), columns=["d", "pid", "prop", "side", "aline", "awon", "amult"])
        xl = pd.DataFrame(conn.execute("""select game_date, replace(player_id,'nba_',''), prop, side, line, won, mult, voided from nba_research.legs_graded_live where app=%s and line_type='regular' and (won is not null or voided)""", (ap,)).fetchall(), columns=["d", "pid", "prop", "side", "aline", "awon", "amult", "avoid"])
        x["avoid"] = False; x = pd.concat([x, xl], ignore_index=True).drop_duplicates(["d", "pid", "prop", "side"], keep="last")
        m_ = df[["d", "pid", "prop", "side", "line"]].merge(x, on=["d", "pid", "prop", "side"], how="left"); have = m_.aline.notna().values & (np.abs(m_.aline.astype(float).values - m_.line.astype(float).values) < 1e-9)      # same line on the app = identical hit/miss, only payout table and voids differ
        awon = np.where(m_.awon.notna().values, m_.awon.fillna(0).values, 0.0).astype(float); avoid = (m_.avoid.fillna(False).values.astype(bool))
        calx = b.cal.get(ap, (1.0, .011)); pv_x = np.where(avoid, 1.0, np.where(b.listed, np.clip(b.pv_raw * calx[0], .003, .99), calx[1]))
        tee(f"R12DER|{ap}|app legs {len(x)} from {x.d.min()}|matched pool legs {int(have.sum())}|known live voids {int(avoid.sum())}|graded days {x.d.nunique()}")
        b.MASK["have"] = have
        pfx = f"R12D|{APP}|{ap}"
        sets = os.environ.get("SETS", "X2,X3F,X4F,X5F").split(",")
        for sp_ in specs: sp_["m"] = (sp_["m"] + "&have") if sp_["m"] != "ov0" else "have"
    else: pfx = f"R12P|{APP}"
    for sp_ in specs:
        if sp_["m"] != "ov0": make_and(b, sp_["m"])
    specs = [s for s in specs if s["m"] == "ov0" or s["m"] in b.MASK]
    if only: specs = [s for s in specs if s["role"] in ("refB", "refR") or re.search(only, s["label"])]
    tee(f"R12RUN|{APP}|group {G12}|sets {sets}|specs {len(specs)}|cells {ncell}")
    for st in sets:
        try: size, flex, ns = R6.ST[st]
        except KeyError: tee(f"R12ERR|unknown set {st}"); continue
        for s_ in specs:
            try:
                cells = []; cellsP = []
                for T in TS:
                    for RK in RKS:
                        XV, X0, C, sl = c.run9(s_["q"], s_["r"], s_["fill"], s_["rule"], T, RK, size, ns, flex, "rl", s_["m"])
                        if derived:
                            won0, mm0 = E.won.copy(), E.mm.copy(); E.won = awon; E.mm = np.ones(E.n); price0 = RP.PRICE; RP.PRICE = "PP"
                            try: XV, X0, C = R5.settle_exact(E, sl, flex); XVp, _, _ = R11.settle_pv(E, sl, flex, pv_x)
                            finally: E.won, E.mm = won0, mm0; RP.PRICE = price0
                        else: XVp, _, _ = R11.settle_pv(E, sl, flex, b.pv_app)
                        cells.append((XV, X0, C)); cellsP.append((XVp, X0, C))
                tag = f"R12P|{APP}|{st}|{s_['label']}" if not derived else f"{pfx}|{st}|{s_['label']}"
                XVp_, Cp = R6.plateau_line(tag, E, cells); store12(tag, days, XVp_, Cp); tee(f"R12HO|{tag}|{R8.slice_line(days, XVp_, Cp, ncell)}")
                tagp = tag.replace(f"|{st}|", f"|{st}|PV|", 1); XVq, Cq = R6.plateau_line(tagp, E, cellsP); store12(tagp, days, XVq, Cq)
            except Exception as e: tee(f"R12ERR|{APP} {st} {s_['label']} {type(e).__name__} {e}")


# ====================================================================================== agg
def mode_agg():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); PFX = os.environ.get("PFX", f"R12P|{APP}").replace(".", "|")
    sets = os.environ.get("SETS", "UD2,UD4" if APP == "UD" else "PP5,PP4").split(","); ncell = int(os.environ.get("NCELL", "9")); rows = {}
    for vv in ("", "PV|"):
        vt = "PV" if vv else ""
        for st in sets:
            A = {}; pre = f"{PFX}|{st}|"
            for k, d, xv, cc in conn.execute("select key, days, xv, c from nba_research.x_rank_r12_pool where key like %s", (pre + "%",)).fetchall():
                lab = k[len(pre):]
                if bool(vv) != lab.startswith("PV|"): continue
                A[lab[len(vv):]] = (np.array(json.loads(d)), np.array(json.loads(xv)), np.array(json.loads(cc)))
            if "K|K|base|BLD" not in A: tee(f"R12AGG{vt}|{PFX} {st}|no reference"); continue
            days, bx, bc = A["K|K|base|BLD"]; rB = (bx, bc); rR = (A["K|K|rav|BLD"][1], A["K|K|rav|BLD"][2]) if "K|K|rav|BLD" in A else None
            isp = lambda k: "rand_" in k or "mvrand" in k
            pl = {k: v for k, v in A.items() if isp(k)}; cand = {k: (v[1], v[2]) for k, v in A.items() if k not in ("K|K|base|BLD", "K|K|rav|BLD") and not isp(k)}
            if not cand: continue
            names, Dobs, sd, pe, sb = R7.reality_check(cand, rB)
            tee(f"R12RC{vt}|{PFX} {st}|family k={len(names)} vs builder-base|best raw dROI={Dobs.max():+.1f}|E[max] selection bias={sb:+.1f}|deflated {Dobs.max() - sb:+.1f}")
            if rR is not None:
                n2, D2, sd2, pe2, sb2 = R7.reality_check(dict(cand), rR); tee(f"R12RC{vt}|{PFX} {st}|vs builder-rav|best raw dROI={D2.max():+.1f}|bias {sb2:+.1f}|deflated {D2.max() - sb2:+.1f}")
            roiB = 100 * bx.sum() / max(bc.sum(), 1e-9); hoB = R8.roi_m(bx, bc, days >= HO0)
            def line(k, tagn):
                _, xv, cc = A[k]; s = R8.pstats(days, xv, cc, ncell); roi = 100 * xv.sum() / max(cc.sum(), 1e-9); ho = R8.roi_m(xv, cc, days >= HO0)
                dB = R6.pdiff((xv, cc), rB) if k != "K|K|base|BLD" else (0, 0, 0, .5); dR = R6.pdiff((xv, cc), rR) if (rR is not None and k != "K|K|rav|BLD") else (0, 0, 0, .5)
                roiR = 100 * rR[0].sum() / max(rR[1].sum(), 1e-9) if rR is not None else float("nan"); hoR = R8.roi_m(*rR, days >= HO0) if rR is not None else float("nan")
                defl = (roi - roiB) - sb if tagn == "CAND" else float("nan")
                tee(f"R12{tagn}{vt}|{PFX} {st}|{k}|ROI={roi:+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|holdout={ho:+.1f}|dROI vs builder-base={roi - roiB:+.1f} [{dB[1]:+.1f},{dB[2]:+.1f}] P>0={dB[3]:.2f}"
                    f"|vs builder-rav={roi - roiR:+.1f} [{dR[1]:+.1f},{dR[2]:+.1f}] P>0={dR[3]:.2f}|RC p={pe.get(k, float('nan')):.3f}|deflated={defl:+.1f}|hold dROI base={ho - hoB:+.1f} rav={ho - hoR:+.1f}"
                    f"|spd={cc.sum() / ncell / len(days):.2f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}")
                rows.setdefault(vv + k, {})[st] = dict(d=roi - roiB, dr=roi - roiR, p5=dB[1], p5r=dR[1], pg=dB[3], defl=defl, hod=ho - hoB, r26=s["r26"], r27=s["r27"], roi=roi)
            for k in ("K|K|base|BLD", "K|K|rav|BLD"):
                if k in A: line(k, "REF")
            for k in pl: line(k, "PLACEBO")
            for i in np.argsort(-Dobs): line(names[i], "CAND")
            # stacking decomposition (rav fill): gate G, veto V, both GV; additive expectation and marginal paired CIs
            def get(m): return (A[m][1], A[m][2]) if m in A else None
            for fl_ in ("rav", "base"):
                ref = rR if fl_ == "rav" else rB
                if ref is None: continue
                def dr(m): x = get(f"K|K|{fl_}|BLD|{m}"); return None if x is None else (100 * x[0].sum() / max(x[1].sum(), 1e-9)) - 100 * ref[0].sum() / max(ref[1].sum(), 1e-9)
                for g_, v_ in (("trg6", "mvw3b2"), ("trg6", "a08q"), ("mvw3b2", "a08q"), ("trg6", "pvv35"), ("mvw3b2", "pvv35"), ("keepwf_def", "mveto3"), ("keepwf_def", "pvv35")):
                    a_, b_, ab = dr(g_), dr(v_), dr(f"{g_}&{v_}")
                    if a_ is None or b_ is None or ab is None: continue
                    gv = get(f"K|K|{fl_}|BLD|{g_}&{v_}"); ga = get(f"K|K|{fl_}|BLD|{g_}"); va = get(f"K|K|{fl_}|BLD|{v_}")
                    m1 = R6.pdiff(gv, ga); m2 = R6.pdiff(gv, va)
                    tee(f"R12STACK{vt}|{PFX} {st}|fill {fl_}|{g_} dROI {a_:+.1f}|{v_} dROI {b_:+.1f}|both {ab:+.1f}|additive {a_ + b_:+.1f}|stack ratio {ab / (a_ + b_) if abs(a_ + b_) > 1e-6 else float('nan'):.2f}|marginal of {v_} on top of {g_} {m1[0]:+.1f} [{m1[1]:+.1f},{m1[2]:+.1f}]|marginal of {g_} on top of {v_} {m2[0]:+.1f} [{m2[1]:+.1f},{m2[2]:+.1f}]")
    tee("R12VERDICT|rule: ADOPT iff BOTH sets: paired dROI vs live builder p5>0 & deflated>+1 & holdout dROI>=0 & 25/26>0 & 26/27>0 AND vs rav dROI>0; SHADOW iff both sets dROI>=+2 & P(>0)>=.80 & both seasons>0 & holdout dROI>=-3; else REJECT")
    for k, m in rows.items():
        kk = k[3:] if k.startswith("PV|") else k
        if kk in ("K|K|base|BLD", "K|K|rav|BLD") or "rand_" in k or "mvrand" in k or not all(st in m for st in sets): continue
        v = [m[st] for st in sets]
        ad = all(x["p5"] > 0 and x["defl"] > 1 and x["hod"] >= 0 and x["r26"] > 0 and x["r27"] > 0 and x["dr"] > 0 for x in v)
        sh = all(x["d"] >= 2 and x["pg"] >= .8 and x["r26"] > 0 and x["r27"] > 0 and x["hod"] >= -3 for x in v)
        tee(f"R12VERDICT|{PFX}|{k}|" + ("ADOPT" if ad else ("SHADOW" if sh else "REJECT")) + "|" + " ".join(f"{st}:d={x['d']:+.1f},dvsrav={x['dr']:+.1f},p5={x['p5']:+.1f},defl={x['defl']:+.1f},hold={x['hod']:+.1f}" for st, x in zip(sets, v)))


def mode_diag():
    prepare12()


def main(): {"run": mode_run, "agg": mode_agg, "diag": mode_diag}[MODE12]()


if __name__ == "__main__": main()
