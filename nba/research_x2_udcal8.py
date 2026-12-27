#!/usr/bin/env python3
"""X2 UDCAL8: calibration of f2.1 on Underdog multiplier lines, walk-forward recalibration, multiplier mechanism, robust rule,
derived-multiplier history. NBA research only. Reads nba_research.x2_*; writes only nba_research.x2_udcal8_out (text lines).
Slip builder and settlement are imported from research_x2_udflex8 (same code as X2_UDFLEX8_R1).
Env: PARTS=cal,recal,mech,robust,derived,risk,extra  NPERM=200  NSEED=100  SYN=1 (synthetic data, local test, no database)."""
import os, sys, time
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research_x2_udflex8 as F8

T0 = time.time()
PARTS = os.environ.get("PARTS", "cal,recal,mech,robust,derived,risk,extra").split(",")
NPERM = int(os.environ.get("NPERM", "200"))
NSEED = int(os.environ.get("NSEED", "100"))
SYN = os.environ.get("SYN") == "1"
NS = "nba_research."
ROOT35 = np.sqrt(3.5)          # per-leg payout of a 2-pick = sqrt(3.5) * m ; break-even p = 0.5345 / m
BE = 1 / ROOT35
OUT, SEC = [], ["init"]


def sec(name):
    SEC[0] = name
    out("=== " + name + "  [%ds]" % (time.time() - T0))


def out(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    OUT.append((SEC[0], len(OUT), s))


CONN = None


def flush():
    if CONN is None or not OUT:
        return
    with CONN.cursor() as cur:
        cur.executemany(f"INSERT INTO {NS}x2_udcal8_out (section,row_no,line) VALUES (%s,%s,%s)", OUT)
    OUT.clear()


# ------------------------------------------------------------------ load
PLAY = "(l.game_date<'2026-07-01' OR (l.side_status=1 AND l.special=0 AND l.prediction_market IS NOT TRUE))"
SQL_L = """SELECT l.game_date, l.name_key, l.player_id, l.prop, l.line::float8 line, l.side, l.line_type lt, l.mult::float8 m, l.team, l.opp, l.game_id,
 coalesce(CASE WHEN s.status='N' THEN s.combo_status ELSE s.status END::text,'') st, f.p_win::float8 pw, f.p_win_latest::float8 pwl, f.anchor::text anchor,
 l.p_mkt::float8 pm, x.p_strict::float8 ps, l.min10::float8 min10
FROM (SELECT * FROM nba_research.x2_legs l WHERE l.app='underdog' AND l.game_date>='{a}' AND l.game_date<'{b}' AND l.playable IS NOT FALSE AND l.is_alt IS NOT TRUE
  AND l.line_type IN ('regular','lower_payout','higher_payout') AND l.line>0 AND """ + PLAY + """) l
LEFT JOIN nba_research.x2_settle_legs s ON s.app='underdog' AND s.game_date=l.game_date AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line AND s.side=l.side
LEFT JOIN nba_research.x2_final2_names n ON n.name_key=l.name_key LEFT JOIN nba_research.x2_final2_props p ON p.prop=l.prop
LEFT JOIN nba_research.x2_final2_scores f ON f.app=1 AND f.game_date=l.game_date AND f.nk_id=n.nk_id AND f.prop_id=p.prop_id AND f.line=l.line AND f.side=l.side
LEFT JOIN nba_research.x2_strict_price x ON x.app='underdog' AND x.game_date=l.game_date AND x.name_key=l.name_key AND x.prop=l.prop AND x.line=l.line AND x.side=l.side"""
# sportsbook de-vigged P(Under) at each posted line, from every app's copy of that line (latest pre-tip price)
SQL_B = """SELECT game_date, name_key, prop, line::float8 line, avg(CASE WHEN side='U' THEN p_mkt ELSE 1-p_mkt END)::float8 pu
FROM nba_research.x2_legs WHERE game_date>='{a}' AND game_date<'{b}' AND p_mkt IS NOT NULL AND line>0 GROUP BY 1,2,3,4"""


def fetch():
    global CONN
    import research_x2_settle as SE
    CONN = SE.conn()
    CONN.execute("SET statement_timeout='1500s'")
    CONN.execute("SET max_parallel_workers_per_gather=0")
    CONN.execute(f"DROP TABLE IF EXISTS {NS}x2_udcal8_out")
    CONN.execute(f"CREATE TABLE {NS}x2_udcal8_out (section text, row_no int, line text)")
    months = [str(x)[:10] for x in pd.date_range("2024-10-01", "2027-01-01", freq="MS")]
    L, B = [], []
    for a, b in zip(months, months[1:]):
        if "2026-07-01" <= a < "2026-10-01":
            continue
        L.append(SE.q(CONN, SQL_L.format(a=a, b=b)))
        B.append(SE.q(CONN, SQL_B.format(a=a, b=b)))
        print("month", a, len(L[-1]), round(time.time() - T0), flush=True)
    return pd.concat(L, ignore_index=True), pd.concat(B, ignore_index=True)


def local(d):
    """saved query results (same columns as SQL_L / SQL_B, one string per day) instead of the database"""
    import glob, json
    L, B = [], []
    for f in sorted(glob.glob(os.path.join(d, "*.txt"))):
        for r in json.load(open(f))["rows"]:
            for z in r["t"].split(";"):
                x = z.split("~")
                (L if len(x) == 14 else B).append([r["d"]] + x)
    L = pd.DataFrame(L, columns="game_date name_key prop line side lt m team game_id st pw anchor pm ps min10".split())
    B = pd.DataFrame(B, columns="game_date name_key prop line pu".split())
    for c in ("line", "m", "pw", "pm", "ps", "min10"):
        L[c] = pd.to_numeric(L[c], errors="coerce")
    L["lt"] = L["lt"].map({"r": "regular", "l": "lower_payout", "h": "higher_payout"})
    B["line"], B["pu"] = B.line.astype(float), B.pu.astype(float)
    return L, B


def synth():
    rng = np.random.default_rng(1)
    days = list(pd.date_range("2024-11-01", periods=60)) + list(pd.date_range("2025-11-01", periods=60)) + list(pd.date_range("2026-10-20", periods=65))
    props = ["points", "rebounds", "assists", "pra", "pts_reb", "threes_made", "steals", "blocks", "points_q1", "points_h1", "fantasy_points"]
    L, B = [], []
    for d in days:
        new = d >= pd.Timestamp("2026-07-01")
        for g in range(int(rng.integers(2, 8))):
            for pl in range(10):
                for prop in rng.choice(props, 3, replace=False):
                    nk = "p%d_%d" % (g, pl)
                    line = float(rng.integers(0, 20)) + .5
                    pu = float(np.clip(rng.normal(.52, .07), .2, .8))
                    won = rng.random() < pu
                    r = rng.random()
                    for side, ps in (("U", pu), ("O", 1 - pu)):
                        m, lt = 1.0, "regular"
                        if new and r < .75:
                            m = float(np.clip(.5345 / ps * np.exp(rng.normal(-.04, .06)), .5, 4))
                            lt = "lower_payout" if m < 1 else "higher_payout"
                        L.append((d, nk, g * 100 + pl, prop, line, side, lt, m, "t%d_%d" % (g, pl % 2), "o", "0022%05d" % g,
                                  "W" if (won == (side == "U")) else "L", float(np.clip(ps + rng.normal(0, .04), .05, .95)), ps, "C",
                                  ps if rng.random() < .7 else np.nan, ps if rng.random() < .5 else np.nan, float(rng.uniform(12, 36))))
                    if rng.random() < .7:
                        B.append((d, nk, prop, line, pu))
    cols = "game_date name_key player_id prop line side lt m team opp game_id st pw pwl anchor pm ps min10".split()
    return pd.DataFrame(L, columns=cols), pd.DataFrame(B, columns="game_date name_key prop line pu".split())


def family(p):
    if p.endswith("_q1") or p.endswith("_h1") or p.startswith("1q_") or p.startswith("1h_"):
        return "period"
    if p in ("steals", "blocks", "stocks"):
        return "stlblk"
    if p == "threes_made":
        return "threes"
    if p in ("points", "rebounds", "assists"):
        return "core"
    if p in ("pra", "pts_reb", "pts_ast", "reb_ast", "fantasy_points"):
        return "combo"
    return "other"


def bucket(m):
    e = [.7, .85, .95, .9999, 1.0001, 1.2, 1.5, 2.5]
    n = np.array(["<.70", ".70-.85", ".85-.95", ".95-1", "1.0", "1-1.2", "1.2-1.5", "1.5-2.5", ">2.5"])
    return n[np.searchsorted(e, m, side="right")]


def load():
    L, B = synth() if SYN else local(os.environ["LOCAL_DIR"]) if os.environ.get("LOCAL_DIR") else fetch()
    L["game_date"] = pd.to_datetime(L.game_date)
    B["game_date"] = pd.to_datetime(B.game_date)
    k = ["game_date", "name_key", "prop", "line"]
    L = L.drop_duplicates(k + ["side", "lt"]).drop_duplicates(k + ["side"]).reset_index(drop=True)
    L["d"] = ((L.game_date.dt.year % 100) * 10000 + L.game_date.dt.month * 100 + L.game_date.dt.day).astype(int)
    L["m"] = L.m.fillna(1.0).astype(float)
    # Underdog's own two-sided implied probability of this side
    mm = L.pivot_table(index=k, columns="side", values="m", aggfunc="first").reindex(columns=["O", "U"])
    L = L.join(mm, on=k)
    other = np.where(L.side == "U", L.O, L.U)
    L["qud"] = np.where(np.isfinite(other), other / (other + L.m), np.nan)
    L["two"] = np.isfinite(other)
    L["over"] = np.where(L.two, BE / L.m + BE / np.where(L.two, other, 1.0), np.nan)
    # sportsbook price at this line and the sportsbook main line (line priced nearest 50%)
    L = L.merge(B, on=k, how="left")
    L["pb"] = np.where(L.side == "U", L.pu, 1 - L.pu)
    A = B.assign(dist=(B.pu - .5).abs()).sort_values(["game_date", "name_key", "prop", "dist", "line"]).drop_duplicates(["game_date", "name_key", "prop"])
    L = L.merge(A[["game_date", "name_key", "prop", "line"]].rename(columns={"line": "mline"}), on=["game_date", "name_key", "prop"], how="left")
    L["dist"] = L.line - L.mline
    L["fam"] = L["prop"].map(family)
    L["cls"] = np.where(L["lt"] == "regular", "main1x", np.where(L["lt"] == "lower_payout", "lowpay", "highpay"))
    L["mult_line"] = L["lt"] != "regular"
    L["bk"] = bucket(L.m.values)
    L["season"] = np.where(L.d < 250701, "24-25", np.where(L.d < 260701, "25-26", "26-27"))
    L["week"] = (L.game_date - pd.to_timedelta(L.game_date.dt.weekday, unit="D")).dt.strftime("%m-%d")
    L["wk"] = ((L.game_date - pd.Timestamp("2026-10-19")).dt.days // 7).where(L.season == "26-27", -1)
    L["code"] = L.st.map({"W": 1, "L": 0, "V": 2, "T": 2})
    out("legs", len(L), "status", L.st.value_counts().to_dict())
    out("ungraded dropped by season", L[L.code.isna()].groupby("season").size().to_dict(), "| 26-27 by family", L[L.code.isna() & (L.season == "26-27")].fam.value_counts().to_dict())
    L = L[L.code.notna() & np.isfinite(L.pw)].copy()
    L["code"] = L.code.astype(np.int8)
    L["nk"] = pd.factorize(L.name_key)[0]
    L = L.sort_values(["d", "name_key", "prop", "line", "side"]).reset_index(drop=True)
    out("usable legs", len(L), L.groupby(["season", "side"]).size().to_dict(), "last date", str(L.game_date.max().date()))
    out("26-27 U days", L[(L.season == "26-27") & (L.side == "U")].d.nunique(), "share with book price at line by family",
        {f: round(float(x), 2) for f, x in L[L.season == "26-27"].groupby("fam").pb.apply(lambda s: s.notna().mean()).items()},
        "| strict price share by week", {int(w): round(float(x), 2) for w, x in L[L.season == "26-27"].groupby("wk").ps.apply(lambda s: s.notna().mean()).items()})
    return L


# ------------------------------------------------------------------ statistics
def clip(p):
    return np.clip(p, .02, .98)


def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))


def expit(x):
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def ll(y, p):
    p = clip(p)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


_BW = {}


def bw(n, B=2000):
    if n not in _BW:
        _BW[n] = np.random.default_rng(5).multinomial(n, np.ones(n) / n, size=B).astype(np.float32)
    return _BW[n]


def ratio_ci(day, num, den=None):
    """day-clustered mean of num (over den, default row count) -> value, lo, hi"""
    u, ix = np.unique(day, return_inverse=True)
    a = np.bincount(ix, num, len(u))
    b = np.bincount(ix, den, len(u)) if den is not None else np.bincount(ix, minlength=len(u)).astype(float)
    W = bw(len(u))
    z = (W @ a.astype(np.float32)) / np.maximum(W @ b.astype(np.float32), 1e-9)
    return a.sum() / max(b.sum(), 1e-9), np.percentile(z, 2.5), np.percentile(z, 97.5)


def fit_logit(X, y, prior, lam, it=20):
    b = prior.astype(float).copy()
    if not len(y):
        return b
    I = np.eye(len(b)) * lam
    for _ in range(it):
        p = expit(X @ b)
        g = X.T @ (p - y) + I @ (b - prior)
        H = (X * (p * (1 - p))[:, None]).T @ X + I
        s = np.linalg.solve(H, g)
        b = b - s
        if np.abs(s).max() < 1e-6:
            break
    return b


def rel_row(name, D, minn=30):
    D = D[D.code < 2]
    if len(D) < minn:
        return
    y = D.code.values.astype(float)
    pw = D.pw.values
    day = D.d.values
    dif = ratio_ci(day, y - pw)
    s = "%-28s n=%6d d=%2d p_win %.3f hit %.3f diff %+.3f [%+.3f,%+.3f] m %.2f EVflat %+.1f%% | LL pw %.4f mult %.4f" % (
        name, len(D), len(np.unique(day)), pw.mean(), y.mean(), dif[0], dif[1], dif[2], D.m.mean(), 100 * (y * D.m.values * ROOT35 - 1).mean(),
        ll(y, pw).mean(), ll(y, BE / D.m.values).mean())
    t = D.two.values
    if t.sum() >= minn:
        s += " | 2side n=%d pw %.4f UD %.4f" % (t.sum(), ll(y[t], pw[t]).mean(), ll(y[t], D.qud.values[t]).mean())
    for col, lab in (("pm", "bookLatest"), ("ps", "bookStrict")):
        k = np.isfinite(D[col].values)
        if k.sum() >= minn:
            s += " | %s n=%d pw %.4f book %.4f" % (lab, k.sum(), ll(y[k], pw[k]).mean(), ll(y[k], D[col].values[k]).mean())
    if len(D) >= 200:
        b = fit_logit(np.column_stack([np.ones(len(y)), logit(pw)]), y, np.array([0., 1.]), 1e-3)
        s += " | slope %.2f int %+.2f" % (b[1], b[0])
    out(s)


# ------------------------------------------------------------------ slip engine wrapper
class Eng:
    """one data frame -> udflex8 pool/settlement. key = ranking score (NaN = not eligible)."""

    def __init__(s, X):
        s.L = X.reset_index(drop=True)
        s.set()

    def set(s):
        L = s.L
        F8.DAYS = sorted(int(x) for x in L.d.unique())
        F8.TEAM = pd.factorize(L.d.astype(str) + L.team.astype(str))[0].astype(np.int32)
        F8.GAME = L.groupby("d").game_id.transform(lambda q: pd.factorize(q)[0]).astype(np.int32).values
        F8.NGAMES = np.array(L.groupby("d").game_id.nunique().reindex(F8.DAYS).values, np.int32)
        F8.CODE = L.code.values.astype(np.int8)
        F8.MULT = L.m.values.astype(float)
        s.days = np.array(F8.DAYS)

    def pool(s, key, mask=None):
        key = np.asarray(key, float)
        return F8.Pool(s.L, key, None if mask is None else np.asarray(mask, bool))

    def run(s, key, mask=None, N=10, k=2, pg=0, table="paid", nseed=NSEED):
        S = s.pool(key, mask).slips(N, k, 1, pg, nseed)
        pay = F8.settle(S, table, "H")
        ret, n = F8.daily(S, pay)
        return S, pay, ret, n


def periods(days):
    d = days
    return {"24-25": d < 250701, "25-26": (d >= 250701) & (d < 260701), "26-27": d >= 261019, "wk1-2": (d >= 261019) & (d < 261102), "wk3+": d >= 261102,
            "toNov8": (d >= 261019) & (d <= 261108), "Nov9+": d >= 261109, "h1": (d >= 261019) & (d < 261124), "h2": d >= 261124, "all": d > 0}


def roi_s(ret, n, mask, ci=True):
    if mask.sum() == 0 or n[mask].sum() == 0:
        return "n/a"
    v = 100 * (ret[mask].sum() / n[mask].sum() - 1)
    if not ci:
        return "%+.0f" % v
    W = bw(int(mask.sum()))
    z = 100 * ((W @ ret[mask].astype(np.float32)) / np.maximum(W @ n[mask].astype(np.float32), 1e-9) - 1)
    return "%+.1f [%+.0f,%+.0f]" % (v, np.percentile(z, 2.5), np.percentile(z, 97.5))


def diff_s(a, b, mask):
    """paired ROI difference b - a (percentage points), day bootstrap. a,b = (ret,n)"""
    ra, na = a
    rb, nb = b
    if mask.sum() == 0 or na[mask].sum() == 0 or nb[mask].sum() == 0:
        return "n/a"
    g = 100 * (rb[mask].sum() / nb[mask].sum() - ra[mask].sum() / na[mask].sum())
    W = bw(int(mask.sum()))
    f = lambda r, n: (W @ r[mask].astype(np.float32)) / np.maximum(W @ n[mask].astype(np.float32), 1e-9)
    z = 100 * (f(rb, nb) - f(ra, na))
    return "%+.1f [%+.0f,%+.0f]" % (g, np.percentile(z, 2.5), np.percentile(z, 97.5))


def top_mask(E, key, N):
    P = E.pool(key)
    t = np.zeros(len(E.L), bool)
    for a, b in zip(P.off[:-1], P.off[1:]):
        t[P.idx[a:min(a + N, b)]] = True
    return t


def risk_line(E, name, S, pay, ret, n, ps=("26-27",), stake=2.0):
    P = periods(E.days)
    for p in ps:
        m = P[p]
        if m.sum() == 0 or n[m].sum() == 0:
            continue
        old = F8.per
        F8.per = lambda _x, _m=m: _m
        r = F8.risk(S, pay, p, stake)
        F8.per = old
        if r is None:
            continue
        prof = stake * (ret[m] - n[m]).sum()
        out("RISK %-26s %-7s days %3d slips/day %.2f ROI %s profit$ %+.0f DD$ %.0f run %d/%d losing %.0f%% drought %d bankroll$ %.0f" % (
            name, p, m.sum(), r[0], roi_s(ret, n, m), prof, r[1], r[2], r[3], r[4], r[5], r[6]))


def weekly(E, ret, n):
    d = pd.to_datetime([str(x) for x in E.days], format="%y%m%d")
    wk = np.array([(x - pd.Timedelta(days=x.weekday())).strftime("%m-%d") for x in d])
    y = E.days >= 261019
    return " ".join("%s:%+.0f(%.0f)" % (w, 100 * (ret[y & (wk == w)].sum() / n[y & (wk == w)].sum() - 1), n[y & (wk == w)].sum()) for w in sorted(set(wk[y])) if n[y & (wk == w)].sum() > 0)


# ------------------------------------------------------------------ 1 calibration
def part_cal(L, E):
    X = L[L.season == "26-27"]
    sec("cal_class_side_family")
    out("LL mult = log loss of 0.5345/m (clipped). 2side = legs with both sides posted: UD = m_other/(m_other+m). book = sportsbook de-vig (latest, or strict at board).")
    for cls in ("main1x", "lowpay", "highpay"):
        for side in ("U", "O"):
            D = X[(X.cls == cls) & (X.side == side)]
            rel_row(f"{cls} {side} ALL", D)
            for f in ("core", "combo", "stlblk", "threes", "period", "other"):
                rel_row(f"{cls} {side} {f}", D[D.fam == f])
    sec("cal_bucket")
    for side in ("U", "O"):
        for b in (".95-1", ".85-.95", ".70-.85", "<.70", "1.0", "1-1.2", "1.2-1.5", "1.5-2.5", ">2.5"):
            rel_row(f"{side} m {b}", X[(X.side == side) & (X.bk == b)])
    sec("cal_pwin_bins")
    for side in ("U", "O"):
        for ml in (False, True):
            for a, b in ((0, .3), (.3, .4), (.4, .45), (.45, .5), (.5, .55), (.55, .6), (.6, .65), (.65, .7), (.7, .8), (.8, 1.01)):
                rel_row(f"{side} {'multline' if ml else '1.0x'} pw {a}-{b}", X[(X.side == side) & (X.mult_line == ml) & (X.pw >= a) & (X.pw < b)])
    sec("cal_regime")
    out("market anchor of f2.1 (P price at line, L other line, C other apps' line, N none) and before / from 11-22 (no board-time sportsbook price after)")
    for side in ("U", "O"):
        for half, D in (("to11-21", X[(X.side == side) & (X.d < 261122)]), ("from11-22", X[(X.side == side) & (X.d >= 261122)])):
            for ml in (False, True):
                rel_row(f"{side} {half} {'multline' if ml else '1.0x'}", D[D.mult_line == ml])
        for a in "PLCN":
            rel_row(f"{side} anchor {a} multline", X[(X.side == side) & (X.anchor == a) & X.mult_line])
    sec("cal_selected")
    out("legs the value rule picks: top N a day by p_win*m, one per player (the winner's-curse region)")
    for side in ("U", "O"):
        v = np.where(E.L.side == side, E.L.pw * E.L.m, np.nan)
        for N in (10, 30):
            t = E.L[top_mask(E, v, N)]
            for p in ("24-25", "25-26", "26-27"):
                rel_row(f"sel {side} top{N} {p}", t[t.season == p])
            t = t[t.season == "26-27"]
            if N == 30 or side == "U":
                for f in ("core", "combo", "stlblk", "threes", "period"):
                    rel_row(f"sel {side} top{N} 26-27 {f}", t[t.fam == f], 20)
                for c in ("main1x", "lowpay", "highpay"):
                    rel_row(f"sel {side} top{N} 26-27 {c}", t[t.cls == c], 20)
                for h, z in (("to11-21", t[t.d < 261122]), ("from11-22", t[t.d >= 261122])):
                    rel_row(f"sel {side} top{N} {h}", z, 20)
        flush()


# ------------------------------------------------------------------ 2 walk-forward recalibration
def pav(y):
    v, w = [], []
    for a in y:
        v.append(float(a))
        w.append(1.0)
        while len(v) > 1 and v[-2] >= v[-1]:
            b, c = v.pop(), w.pop()
            v[-1] = (v[-1] * w[-1] + b * c) / (w[-1] + c)
            w[-1] += c
    return np.repeat(v, np.array(w, int))


def recal(L, method, lam, cells=("cls", "fam", "side"), apply_1x=False, y=None):
    """weekly walk-forward on 2026-27: week w is rescored by a fit on legs of weeks < w. Returns p' for every row of L
    (= p_win outside 2026-27, in week 1 and, unless apply_1x, on 1.0x lines)."""
    p = L.pw.values.copy()
    base = np.flatnonzero((L.season == "26-27").values & (L.code.values < 2 if y is None else True))
    X = L.iloc[base]
    yy = (X.code.values == 1).astype(float) if y is None else y[base].astype(float)
    wk = X.wk.values.astype(int)
    lp = logit(X.pw.values)
    lq = logit(np.where(X.two.values, X.qud.values, np.where(X.mult_line.values, BE / X.m.values, .5)))
    ml = X.mult_line.values
    fam, side, cls = X.fam.values, X.side.values, X.cls.values
    key = X[list(cells)].astype(str).agg("|".join, axis=1).values
    full = np.flatnonzero((L.season == "26-27").values)
    XF = L.iloc[full]
    keyF = XF[list(cells)].astype(str).agg("|".join, axis=1).values
    lpF = logit(XF.pw.values)
    lqF = logit(np.where(XF.two.values, XF.qud.values, np.where(XF.mult_line.values, BE / XF.m.values, .5)))
    wkF = XF.wk.values.astype(int)
    if method == "logit2":
        cols, colsF, prior0 = [np.ones(len(X)), lp], [np.ones(len(XF)), lpF], np.array([0., 1.])
    elif method == "logit3":
        cols, colsF, prior0 = [np.ones(len(X)), lp, lq], [np.ones(len(XF)), lpF, lqF], np.array([0., 1., 0.])
    elif method == "udonly":
        cols, colsF, prior0 = [np.ones(len(X)), lq], [np.ones(len(XF)), lqF], np.array([0., 1.])
    else:
        cols = None
    if cols is not None:
        A, AF = np.column_stack(cols), np.column_stack(colsF)
    for w in range(1, int(wkF.max()) + 1):
        tr = wk < w
        te = wkF == w
        if not te.any() or not tr.any():
            continue
        parents = {}
        for k in np.unique(keyF[te]):
            rows = te & (keyF == k) & (XF.mult_line.values | apply_1x)
            if not rows.any():
                continue
            i = np.flatnonzero(rows)
            if method == "iso":
                t = tr & (key == k) & (ml | apply_1x)
                if t.sum() < 30:
                    continue
                pw = X.pw.values[t]
                o = np.argsort(pw, kind="stable")
                fit = pav(yy[t][o])
                q = np.interp(XF.pw.values[i], pw[o], fit)
                # effective local sample size: legs within 0.03 of the leg's p_win
                nloc = np.searchsorted(pw[o], XF.pw.values[i] + .03) - np.searchsorted(pw[o], XF.pw.values[i] - .03)
                p[full[i]] = (nloc * q + lam * XF.pw.values[i]) / (nloc + lam)
                continue
            j = np.flatnonzero(keyF == k)[0]
            f_, s_ = XF.fam.values[j], XF.side.values[j]
            pk = (f_ if "fam" in cells else "*", s_)
            if pk not in parents:            # parent = 1.0x calibration of this family and side, itself shrunk to "f2.1 is right"
                t = tr & ~ml & (side == s_) & ((fam == f_) if "fam" in cells else True)
                b0 = fit_logit(np.column_stack([np.ones(t.sum()), lp[t]]), yy[t], np.array([0., 1.]), lam)
                parents[pk] = np.concatenate([b0, np.zeros(len(prior0) - 2)]) if method != "udonly" else prior0
            t = tr & (key == k) & (ml | apply_1x)
            b = fit_logit(A[t], yy[t], parents[pk], lam)
            p[full[i]] = expit(AF[i] @ b)
    return p


METHODS = [("logit2 cf lam20", "logit2", 20, ("cls", "fam", "side"), False), ("logit2 cf lam100", "logit2", 100, ("cls", "fam", "side"), False),
           ("logit2 cf lam500", "logit2", 500, ("cls", "fam", "side"), False), ("logit2 class lam100", "logit2", 100, ("cls", "side"), False),
           ("logit2 cf lam100 +1x", "logit2", 100, ("cls", "fam", "side"), True), ("iso cf k100", "iso", 100, ("cls", "fam", "side"), False),
           ("iso cf k300", "iso", 300, ("cls", "fam", "side"), False), ("logit3 cf lam20", "logit3", 20, ("cls", "fam", "side"), False),
           ("logit3 cf lam100", "logit3", 100, ("cls", "fam", "side"), False), ("logit3 class lam20", "logit3", 20, ("cls", "side"), False),
           ("udonly cf lam20", "udonly", 20, ("cls", "fam", "side"), False)]


def part_recal(L, E, store):
    sec("recal_logloss")
    P = {"raw f2.1": L.pw.values}
    for name, meth, lam, cells, a1 in METHODS:
        P[name] = recal(L, meth, lam, cells, a1)
        out("fitted", name, round(time.time() - T0))
    store["P"] = P
    mask = ((L.season == "26-27") & L.mult_line & (L.code < 2)).values
    y = (L.code.values == 1).astype(float)
    day = L.d.values
    wk = L.wk.values
    out("out-of-sample log loss on multiplier legs, weeks 2+ (week 1 = raw). diff vs raw [95%] day-clustered, x1000. UD implied / 0.5345/m shown for reference.")
    ref = ll(y, L.pw.values)
    for side in ("U", "O"):
        base = mask & (L.side.values == side) & (wk >= 1)
        qq = np.where(L.two.values, L.qud.values, BE / L.m.values)
        out(side, "n", base.sum(), "LL raw %.4f | UD 2side/mult %.4f | 0.5345/m %.4f" % (ref[base].mean(), ll(y, qq)[base].mean(), ll(y, BE / L.m.values)[base].mean()))
        for name, p in P.items():
            z = ll(y, p)
            s = "%s %-22s" % (side, name)
            for lab, mk in (("wk2", base & (wk == 1)), ("wk3+", base & (wk >= 2)), ("all", base)):
                g = ratio_ci(day[mk], (z - ref)[mk])
                s += " | %s LL %.4f d %+.1f [%+.1f,%+.1f] bias %+.3f" % (lab, z[mk].mean(), 1000 * g[0], 1000 * g[1], 1000 * g[2], (y - p)[mk].mean())
            out(s)
    flush()
    PR = periods(E.days)
    sec("recal_roi_lower")
    out("value rank p'*m, Lower, pairs/flex seeded random (%d seeds), as paid. diff = method minus raw, paired by day" % NSEED)
    res = {}
    for st, k in (("std2", 2), ("flex4", 4)):
        for N in (5, 10, 15):
            raw = None
            for name, p in P.items():
                v = np.where(L.side == "U", p * L.m, np.nan)
                S, pay, ret, n = E.run(v, N=N, k=k)
                res[(st, N, name)] = (ret, n)
                if name == "raw f2.1":
                    raw = (ret, n)
                out("%s top%-2d %-22s spd %.2f | 26-27 %s | wk1-2 %s | wk3+ %s | h1 %s | h2 %s | diff all %s | diff wk3+ %s" % (
                    st, N, name, n[PR["26-27"]].sum() / PR["26-27"].sum(), roi_s(ret, n, PR["26-27"]), roi_s(ret, n, PR["wk1-2"], False), roi_s(ret, n, PR["wk3+"]),
                    roi_s(ret, n, PR["h1"], False), roi_s(ret, n, PR["h2"], False), diff_s(raw, (ret, n), PR["26-27"]), diff_s(raw, (ret, n), PR["wk3+"])))
        flush()
    for name in ("raw f2.1", "logit3 cf lam20", "logit3 cf lam100", "logit2 cf lam100", "iso cf k100"):
        out("weekly std2 top10", name, weekly(E, *res[("std2", 10, name)]))
        out("weekly flex4 top10", name, weekly(E, *res[("flex4", 10, name)]))
    # walk-forward choice of the method by past-week log loss on Lower multiplier legs
    zz = {n_: ll(y, p) for n_, p in P.items()}
    pick = L.pw.values.copy()
    chosen = []
    for w in range(1, int(wk.max()) + 1):
        past = mask & (L.side.values == "U") & (wk >= 1) & (wk < w)
        best = min(P, key=lambda n_: zz[n_][past].mean()) if past.any() else "raw f2.1"
        chosen.append(best)
        for side in ("U", "O"):
            pp = mask & (L.side.values == side) & (wk >= 1) & (wk < w)
            b = min(P, key=lambda n_: zz[n_][pp].mean()) if pp.any() else "raw f2.1"
            r = (wk == w) & (L.side.values == side)
            pick[r] = P[b][r]
    out("WF method choice (Lower) by week 2..:", chosen)
    P["WF choice"] = pick
    for st, k in (("std2", 2), ("flex4", 4)):
        S, pay, ret, n = E.run(np.where(L.side == "U", pick * L.m, np.nan), k=k)
        out("WF-choice %s top10 26-27 %s | wk3+ %s | diff vs raw %s" % (st, roi_s(ret, n, PR["26-27"]), roi_s(ret, n, PR["wk3+"]), diff_s(res[(st, 10, "raw f2.1")], (ret, n), PR["26-27"])))
    sec("recal_higher")
    out("Higher side: legs with p'*m > 0.5345 (claimed +EV at 2-pick), all weeks 3+; then Higher-only and both-sides top10 rules")
    base = mask & (L.side.values == "O") & (wk >= 2)
    for name, p in P.items():
        k_ = base & (p * L.m.values > BE)
        s = "%-22s +EV Higher legs/day %.1f" % (name, k_.sum() / max(1, len(np.unique(day[base]))))
        if k_.sum() >= 30:
            ev = ratio_ci(day[k_], (y * L.m.values * ROOT35 - 1)[k_])
            s += " p' %.3f hit %.3f flatEV %+.1f%% [%+.0f,%+.0f]" % (p[k_].mean(), y[k_].mean(), 100 * ev[0], 100 * ev[1], 100 * ev[2])
        for lab, v in (("O", np.where(L.side == "O", p * L.m, np.nan)), ("both", p * L.m.values)):
            S, pay, ret, n = E.run(v)
            s += " | %s std2 top10 26-27 %s wk3+ %s" % (lab, roi_s(ret, n, PR["26-27"]), roi_s(ret, n, PR["wk3+"], False))
        k2 = base & (p * L.m.values > BE * 1.06)
        if k2.sum() >= 30:
            s += " | margin>6%% legs %d flatEV %+.1f%%" % (k2.sum(), 100 * (y * L.m.values * ROOT35 - 1)[k2].mean())
        out(s)
    flush()


# ------------------------------------------------------------------ 3 mechanism
def part_mech(L, E):
    X = L[(L.season == "26-27") & (L.code < 2)].copy()
    y = (X.code == 1).astype(float)
    X["y"] = y
    X["ev_real"] = y * X.m * ROOT35 - 1
    X["ev_book"] = X.pb * X.m * ROOT35 - 1
    X["mb"] = pd.cut(X.min10, [-1, 18, 24, 30, 99], labels=["<18", "18-24", "24-30", "30+"]).astype(str)
    sec("mech_generosity")
    out("per leg at 2-pick 3.5x, all posted playable main lines (no selection). over = 0.5345/m_U + 0.5345/m_O (1.0 = fair; lower = less margin). evBook = book p * m * 1.871 - 1")

    def row(name, D):
        if len(D) < 60:
            return
        a, b = D[D.side == "U"], D[D.side == "O"]
        s = "%-24s nU %5d | margin %.3f | realEV U %s O %s | hit U %.3f p_win %.3f" % (
            name, len(a), D["over"].mean(), ci(a, "ev_real"), ci(b, "ev_real"), a.y.mean() if len(a) else np.nan, a.pw.mean() if len(a) else np.nan)
        ap, bp = a[a.pb.notna()], b[b.pb.notna()]
        if len(ap) >= 60:
            t = ap[ap.two]
            s += " | priced %d: evBook U %+.1f%% O %+.1f%% share U evBook>0 %.2f | book p U %.3f UD q U %.3f hit %.3f" % (
                len(ap), 100 * ap.ev_book.mean(), 100 * bp.ev_book.mean() if len(bp) else np.nan, (ap.ev_book > 0).mean(), t.pb.mean(), t.qud.mean(), t.y.mean())
        out(s)

    def ci(D, col):
        if len(D) < 30:
            return "n/a"
        v = ratio_ci(D.d.values, D[col].values)
        return "%+.1f%% [%+.0f,%+.0f]" % (100 * v[0], 100 * v[1], 100 * v[2])

    row("ALL", X)
    for f in ("core", "combo", "stlblk", "threes", "period", "other"):
        row(f, X[X.fam == f])
    for c in ("main1x", "lowpay", "highpay"):
        row("class(of this side) " + c, X[X.cls == c])
    for pr in ["points", "rebounds", "assists", "threes_made", "steals", "blocks", "stocks", "pra", "pts_reb", "pts_ast", "reb_ast", "fantasy_points", "points_q1", "rebounds_q1", "points_h1", "1h_pts_+_rebs_+_asts", "assists_q1"]:
        row("prop " + pr, X[X["prop"] == pr])
    for b in ("<18", "18-24", "24-30", "30+"):
        row("min10 " + b, X[X.mb == b])
        for f in ("core", "combo", "stlblk", "threes", "period"):
            row(f"min10 {b} {f}", X[(X.mb == b) & (X.fam == f)])
    for lo, hi, lab in ((-99, -1.5, "line-main<=-2"), (-1.5, -.5, "line-main -1"), (-.01, .01, "line=bookmain"), (.5, 1.5, "line-main +1"), (1.5, 99, "line-main>=+2")):
        row(lab, X[(X.dist > lo) & (X.dist < hi)] if lab != "line=bookmain" else X[X.dist.abs() < .01])
    sec("mech_weekly")
    for side in ("U", "O"):
        for col in ("ev_real", "ev_book"):
            D = X[(X.side == side) & X[col].notna()]
            out("weekly mean", col, "side", side, "(%, all posted legs)")
            for f in ("ALL", "core", "combo", "stlblk", "threes", "period"):
                Z = D if f == "ALL" else D[D.fam == f]
                g = Z.groupby("week", sort=False)[col].agg(["mean", "size"])
                g = g[g["size"] >= 20]
                if len(g):
                    out("  %-7s weeks>0 %d/%d :" % (f, (g["mean"] > 0).sum(), len(g)), " ".join("%+.0f" % (100 * v) for v in g["mean"]))
    D = X[X.side == "U"].assign(g=X.pb[X.side == "U"] - X.qud[X.side == "U"])
    out("weekly book p(U) minus UD q(U), priced two-sided legs (positive = UD generous to Lower):", " ".join("%+.3f" % v for v in D.groupby("week", sort=False).g.mean()))
    flush()
    sec("mech_regression")
    out("log m = a + b*logit(book p of side) + c*(line - book main line)/sqrt(main+1) ; multiplier lines AND 1.0x lines with a price")
    P = X[X.pb.notna()].copy()
    P["lp"] = logit(P.pb.values)
    P["rd"] = (P.dist / np.sqrt(P.mline + 1)).fillna(0)
    P["lm"] = np.log(P.m)
    for side in ("U", "O"):
        for f in ("core", "combo", "stlblk", "threes"):
            D = P[(P.side == side) & (P.fam == f)]
            if len(D) < 100:
                continue
            A = np.column_stack([np.ones(len(D)), D.lp, D.rd])
            b = np.linalg.lstsq(A, D.lm.values, rcond=None)[0]
            res = D.lm.values - A @ b
            b1 = np.linalg.lstsq(A[:, :2], D.lm.values, rcond=None)[0]
            r1 = D.lm.values - A[:, :2] @ b1
            out("%s %-7s n=%5d a %+.3f b %+.3f c %+.3f R2 %.3f (price only %.3f) resid sd %.3f | m at book 50%% = %.3f (fair 2-pick 0.5345*2=1.069)" % (
                side, f, len(D), b[0], b[1], b[2], 1 - res.var() / D.lm.var(), 1 - r1.var() / D.lm.var(), res.std(), np.exp(b[0])))
            P.loc[D.index, "res"] = res
    out("who knows more? logistic outcome ~ logit(book) + UD deviation (residual of log m; negative coef = UD right: a higher multiplier than the price implies means less likely)")
    for lab, D in [("ALL", P[P.res.notna()])] + [(f"{s} {f}", P[(P.res.notna()) & (P.fam == f) & (P.side == s)]) for s in "UO" for f in ("core", "combo", "stlblk", "threes")]:
        if len(D) < 300:
            continue
        A = np.column_stack([np.ones(len(D)), D.lp, D.res])
        b = fit_logit(A, D.y.values, np.array([0., 1., 0.]), 1e-3)
        u = np.unique(D.d.values)
        rng = np.random.default_rng(2)
        ix = {d_: np.flatnonzero(D.d.values == d_) for d_ in u}
        bs = []
        for _ in range(200):
            i = np.concatenate([ix[d_] for d_ in rng.choice(u, len(u))])
            bs.append(fit_logit(A[i], D.y.values[i], b, 1e-3, 8))
        bs = np.array(bs)
        out("  %-10s n=%6d b_book %.2f [%.2f,%.2f] b_dev %+.2f [%+.2f,%+.2f]" % (lab, len(D), b[1], *np.percentile(bs[:, 1], [2.5, 97.5]), b[2], *np.percentile(bs[:, 2], [2.5, 97.5])))
    out("outcome ~ logit(p_win) + logit(UD q) (+ logit book where priced), multiplier legs two-sided")
    T = X[X.two & X.mult_line]
    for lab, D in [(f"{s} {f}", T[(T.fam == f) & (T.side == s)]) for s in "UO" for f in ("core", "combo", "stlblk", "threes", "period")] + [("U ALL", T[T.side == "U"]), ("O ALL", T[T.side == "O"])]:
        if len(D) < 300:
            continue
        A = np.column_stack([np.ones(len(D)), logit(D.pw.values), logit(D.qud.values)])
        b = fit_logit(A, D.y.values, np.array([0., .5, .5]), 1e-2)
        s = "  %-9s n=%6d w_pwin %+.2f w_UD %+.2f int %+.2f" % (lab, len(D), b[1], b[2], b[0])
        D2 = D[D.pb.notna()]
        if len(D2) >= 300:
            A = np.column_stack([np.ones(len(D2)), logit(D2.pw.values), logit(D2.qud.values), logit(D2.pb.values)])
            b = fit_logit(A, D2.y.values, np.array([0., .3, .3, .3]), 1e-2)
            s += " | priced n=%d w_pwin %+.2f w_UD %+.2f w_book %+.2f" % (len(D2), b[1], b[2], b[3])
        out(s)
    v = np.where(E.L.side == "U", E.L.pw * E.L.m, np.nan)
    t = E.L[top_mask(E, v, 10)]
    t = t[(t.season == "26-27")]
    p = t[t.pb.notna()]
    out("top10 value picks 26-27: n", len(t), "with book price", len(p), "evBook mean %+.1f%%" % (100 * (p.pb * p.m * ROOT35 - 1).mean()), "share evBook>0 %.2f" % (p.pb * p.m * ROOT35 > 1).mean(),
        "realEV priced %+.1f%% unpriced %+.1f%%" % (100 * ((p.code == 1) * p.m * ROOT35 - 1).mean(), 100 * ((t[t.pb.isna()].code == 1) * t[t.pb.isna()].m * ROOT35 - 1).mean()),
        "| line-main: mean %+.2f share above main %.2f" % (p.dist.mean(), (p.dist > 0).mean()), "| fam", t.fam.value_counts().to_dict(), "| min10 median %.0f vs all %.0f" % (t.min10.median(), X.min10.median()))
    flush()


# ------------------------------------------------------------------ 4 robust rule
def part_robust(L, E, store):
    sec("robust")
    U = (L.side == "U").values
    ml = L.mult_line.values
    y26 = (L.season == "26-27").values
    wk = L.wk.values.astype(int)
    m = L.m.values
    pw = L.pw.values
    value = np.where(U, pw * m, np.nan)
    fam = L.fam.values
    bk = L.bk.values.astype(str)
    cellsets = {"fam": fam, "class": L.cls.values.astype(str), "fam|class": np.char.add(fam.astype(str), L.cls.values.astype(str)), "bucket": bk, "fam|bucket": np.char.add(fam.astype(str), bk)}
    codes = {k: pd.factorize(v)[0] for k, v in cellsets.items()}
    PR = periods(E.days)
    _, _, ret0, n0 = E.run(value)
    variants = [("cal", t, k) for k in codes for t in (0.0, .02, .05)] + [("ev", t, k) for k in codes for t in (0.0, .05)]

    def wf_keep(rule, t, k, hit, minn=50, past_region="playable"):
        """boolean keep-mask over rows of L: multiplier cells are kept in week w only if their past Lower legs pass. Unknown cells (n<minn) kept."""
        c = codes[k]
        ncell = int(c.max()) + 1
        keep = np.ones(len(L), bool)
        reg = U & ml & y26 & (L.code.values < 2) & (pw * m > BE)
        for w in range(1, int(wk.max()) + 1):
            tr = reg & (wk >= 0) & (wk < w)
            cnt = np.bincount(c[tr], minlength=ncell)
            if rule == "cal":
                z = np.bincount(c[tr], (hit - pw)[tr], ncell) / np.maximum(cnt, 1)
                bad = (cnt >= minn) & (z < -t)
            else:
                z = np.bincount(c[tr], (hit * m * ROOT35 - 1)[tr], ncell) / np.maximum(cnt, 1)
                bad = (cnt >= minn) & (z < t)
            te = (wk == w) & ml
            keep[te & bad[c]] = False
        return keep

    hit = (L.code.values == 1).astype(float)
    out("walk-forward inclusion of multiplier cells (past weeks only; 1.0x lines always kept). Lower, top10, std2 and flex4. diff = variant minus full rule")
    out("full rule std2 26-27", roi_s(ret0, n0, PR["26-27"]), "wk3+", roi_s(ret0, n0, PR["wk3+"]), "h1", roi_s(ret0, n0, PR["h1"]), "h2", roi_s(ret0, n0, PR["h2"]))
    full4 = E.run(value, k=4)[2:]
    out("full rule flex4 26-27", roi_s(*full4, PR["26-27"]), "h1", roi_s(*full4, PR["h1"]), "h2", roi_s(*full4, PR["h2"]))
    obs, keeps = [], {}
    for rule, t, k in variants:
        keep = wf_keep(rule, t, k, hit)
        keeps[(rule, t, k)] = keep
        s = "%-3s t=%.2f %-10s drop %4.1f%% of mult Lower legs" % (rule, t, k, 100 * (~keep)[U & ml & y26].mean())
        for st, kk, base in (("std2", 2, (ret0, n0)), ("flex4", 4, full4)):
            _, _, ret, n = E.run(value, mask=keep, k=kk)
            s += " | %s spd %.2f 26-27 %s h1 %s h2 %s diff %s" % (st, n[PR["26-27"]].sum() / PR["26-27"].sum(), roi_s(ret, n, PR["26-27"]), roi_s(ret, n, PR["h1"], False), roi_s(ret, n, PR["h2"], False), diff_s(base, (ret, n), PR["26-27"]))
            if st == "std2":
                obs.append(100 * (ret[PR["26-27"]].sum() / n[PR["26-27"]].sum() - 1))
        out(s)
    flush()
    sec("robust_static")
    out("static restrictions (chosen by looking = descriptive only). std2 top10 | flex4 top10")
    stat = [("full", np.ones(len(L), bool))]
    for f in ("core", "combo", "stlblk", "threes", "period"):
        stat.append(("only " + f, fam == f))
        stat.append(("drop " + f, fam != f))
    stat += [("1.0x only", ~ml), ("mult lines only", ml), ("m<=1", m <= 1), ("m>=1", m >= 1), ("m .85-1.2", (m >= .85) & (m <= 1.2)), ("m .7-1.5", (m >= .7) & (m <= 1.5)), ("m>=.7", m >= .7),
             ("m<=1.2", m <= 1.2), ("m<=1.5", m <= 1.5), ("v>.5345", pw * m > BE), ("v>.55", pw * m > .55), ("v>.565", pw * m > .565), ("period+stlblk+threes", np.isin(fam, ["period", "stlblk", "threes"])),
             ("core+combo", np.isin(fam, ["core", "combo"])), ("min10>=24", L.min10.values >= 24), ("min10<24", L.min10.values < 24), ("book-priced only", L.pb.notna().values), ("unpriced only", L.pb.isna().values)]
    for name, mk in stat:
        s = "%-22s" % name
        for st, kk, base in (("std2", 2, (ret0, n0)), ("flex4", 4, full4)):
            _, _, ret, n = E.run(value, mask=mk, k=kk)
            s += " | spd %.2f 26-27 %s h1 %s h2 %s diff %s" % (n[PR["26-27"]].sum() / PR["26-27"].sum(), roi_s(ret, n, PR["26-27"]), roi_s(ret, n, PR["h1"], False), roi_s(ret, n, PR["h2"], False), diff_s(base, (ret, n), PR["26-27"]))
        if name.startswith("v>") or name == "full":
            for p in ("24-25", "25-26"):
                _, _, ret, n = E.run(value, mask=mk)
                s += " | std2 %s %s" % (p, roi_s(ret, n, PR[p]))
        out(s)
    flush()
    sec("robust_null")
    # shuffle outcomes within day x side x multiplier bucket; recompute the walk-forward choices each time
    grp = pd.factorize(L.d.astype(str) + "_" + L.side.astype(str) + "_" + L.bk.astype(str))[0]
    order = np.argsort(grp, kind="stable")
    rng = np.random.default_rng(17)
    code = L.code.values.astype(np.int8)
    # null on 2026-27 rows only (faster; the rule's 26-27 slips do not depend on earlier seasons)
    sub = np.flatnonzero(y26)
    E2 = Eng(L.iloc[sub])
    idx26 = periods(E2.days)["26-27"]
    pools = [E2.pool(value[sub], keeps[v][sub]).slips(10, 2, 1, 0, 5) for v in variants]
    pool0 = E2.pool(value[sub]).slips(10, 2, 1, 0, 5)

    def roi26(S, c):
        ret, n = F8.daily(S, F8.settle(S, "paid", "H", st=c))
        return 100 * (ret[idx26].sum() / n[idx26].sum() - 1)

    real0 = roi26(pool0, code[sub])
    real = np.array([roi26(S, code[sub]) for S in pools])
    nul0, nulbest, nuldiff = [], [], []
    for b in range(NPERM):
        perm = np.lexsort((rng.random(len(L)), grp))
        sh = np.empty_like(code)
        sh[order] = code[perm]
        h = (sh == 1).astype(float)
        z0 = roi26(pool0, sh[sub])
        vals = []
        for v in variants:
            keep = wf_keep(v[0], v[1], v[2], h)
            S = E2.pool(value[sub], keep[sub]).slips(10, 2, 1, 0, 5)
            vals.append(roi26(S, sh[sub]))
        nul0.append(z0)
        nulbest.append(max(vals))
        nuldiff.append(max(vals) - z0)
        if b % 50 == 49:
            print("perm", b + 1, round(time.time() - T0), flush=True)
    nul0, nulbest, nuldiff = np.array(nul0), np.array(nulbest), np.array(nuldiff)
    i = int(np.argmax(real))
    out("full rule std2 top10 26-27 ROI %+.1f ; null mean %+.1f p95 %+.1f ; p = %.3f" % (real0, nul0.mean(), np.percentile(nul0, 95), (nul0 >= real0).mean()))
    out("best of %d WF variants %s ROI %+.1f ; null best mean %+.1f p95 %+.1f ; family p = %.3f" % (len(variants), variants[i], real[i], nulbest.mean(), np.percentile(nulbest, 95), (nulbest >= real[i]).mean()))
    out("best gain over full %+.1f ; null gain mean %+.1f p95 %+.1f ; p = %.3f" % (real[i] - real0, nuldiff.mean(), np.percentile(nuldiff, 95), (nuldiff >= real[i] - real0).mean()))
    store["keeps"] = keeps
    E.set()
    flush()


# ------------------------------------------------------------------ 5 derived multipliers
def part_derived(L, E):
    sec("derived")
    X = L[(L.season == "26-27") & L.pb.notna() & (L.code < 2) & L.fam.isin(["core", "combo", "threes", "stlblk"])].copy()
    X["lp"] = logit(X.pb.values)
    fams = ["core", "combo", "threes", "stlblk"]
    model = {}
    for side in "UO":
        for f in fams:
            D = X[(X.side == side) & (X.fam == f)]
            if len(D) < 100:
                D = X[X.side == side]
            A = np.column_stack([np.ones(len(D)), D.lp, D.lp ** 2])
            b = np.linalg.lstsq(A, np.log(D.m.values), rcond=None)[0]
            res = np.log(D.m.values) - A @ b
            q = np.quantile(D.lp, [1 / 3, 2 / 3])
            t = np.digitize(D.lp, q)
            oc = (D.code.values == 1).astype(int)
            pools = {(i, o): res[(t == i) & (oc == o)] for i in range(3) for o in (0, 1)}
            pools.update({(i, -1): res[t == i] for i in range(3)})
            model[(side, f)] = (b, q, pools)
            out("fit %s %-7s n=%d coef %+.3f %+.3f %+.3f resid sd %.3f | mean resid when won %+.4f when lost %+.4f" % (
                side, f, len(D), *b, res.std(), res[oc == 1].mean(), res[oc == 0].mean()))
    Z = L[L.pb.notna() & L.fam.isin(fams)].copy()
    lp = logit(Z.pb.values)
    mu = np.zeros(len(Z))
    tert = np.zeros(len(Z), int)
    for (side, f), (b, q, _) in model.items():
        i = ((Z.side == side) & (Z.fam == f)).values
        mu[i] = b[0] + b[1] * lp[i] + b[2] * lp[i] ** 2
        tert[i] = np.digitize(lp[i], q)
    oc = np.where(Z.code.values == 2, -1, Z.code.values)
    group = []
    for (side, f), (b, q, pools) in model.items():
        for t in range(3):
            for o in (-1, 0, 1):
                i = np.flatnonzero((Z.side.values == side) & (Z.fam.values == f) & (tert == t) & (oc == o))
                if len(i):
                    group.append((i, pools[(t, o)], pools[(t, -1)]))
    EZ = Eng(Z)
    PR = periods(EZ.days)
    U = (EZ.L.side == "U").values
    real_m = Z.m.values.copy()
    pw = EZ.L.pw.values

    def ev(mults, key, k=2, mask=None):
        EZ.L["m"] = mults
        EZ.set()
        _, _, ret, n = EZ.run(key, mask=mask, k=k, table="now", nseed=20)
        return ret, n

    out("same book-priced legs (core, combo, threes, stl/blk; NO period markets, they have no price). value top10 Lower, today's payout table on every season")
    for st, k in (("std2", 2), ("flex4", 4)):
        a = ev(real_m, np.where(U, pw * real_m, np.nan), k)
        b = ev(real_m, np.where(U, pw, np.nan), k)
        out("%s ACTUAL multipliers: value rank" % st, " ".join("%s %s" % (p, roi_s(*a, PR[p])) for p in ("24-25", "25-26", "26-27")), "| p_win rank", " ".join("%s %s" % (p, roi_s(*b, PR[p])) for p in ("24-25", "25-26", "26-27")))
    for mode in ("d0 no noise", "dn independent noise", "dc outcome-conditional noise"):
        acc = {}
        for draw in range(1 if mode.startswith("d0") else 20):
            rng = np.random.default_rng(100 + draw)
            e = np.zeros(len(Z))
            for i, pc, pa in group:
                if mode.startswith("dn"):
                    e[i] = rng.choice(pa, len(i))
                elif mode.startswith("dc"):
                    e[i] = rng.choice(pc if len(pc) else pa, len(i))
            md = np.clip(np.round(np.exp(mu + e), 2), .5, 3.5)
            for st, k in (("std2", 2), ("flex4", 4)):
                for lab, key in (("value", np.where(U, pw * md, np.nan)), ("pwin", np.where(U, pw, np.nan))):
                    ret, n = ev(md, key, k)
                    z = acc.setdefault((st, lab), [0, 0])
                    z[0] = z[0] + ret
                    z[1] = z[1] + n
        nd = 1 if mode.startswith("d0") else 20
        for (st, lab), (ret, n) in acc.items():
            out("%-28s %s rank=%-5s" % (mode, st, lab), " ".join("%s %s" % (p, roi_s(ret / nd, n / nd, PR[p])) for p in ("24-25", "25-26", "26-27")))
        flush()
    EZ.L["m"] = real_m
    E.set()


# ------------------------------------------------------------------ 6 risk
def part_risk(L, E, store):
    sec("risk")
    P = store.get("P") or {"raw f2.1": L.pw.values}
    U = (L.side == "U").values
    rules = [("raw value", np.where(U, L.pw * L.m, np.nan), None)]
    for name in ("logit3 cf lam100", "logit3 cf lam20", "logit2 cf lam100"):
        if name in P:
            rules.append((name, np.where(U, P[name] * L.m, np.nan), None))
    rules.append(("p_win only (no mult)", np.where(U, L.pw, np.nan), None))
    keeps = store.get("keeps", {})
    for v in (("cal", .02, "fam"), ("cal", .02, "fam|class")):
        if v in keeps:
            rules.append(("WF %s %.2f %s" % v, np.where(U, L.pw * L.m, np.nan), keeps[v]))
    PR = periods(E.days)
    for name, key, mask in rules:
        for st, k in (("std2", 2), ("flex3", 3), ("flex4", 4), ("flex5", 5), ("flex6", 6)):
            if st not in ("std2", "flex4") and not (name in ("raw value", "logit3 cf lam100", "logit3 cf lam20")):
                continue
            S, pay, ret, n = E.run(key, mask=mask, k=k, nseed=40)
            ps = ("24-25", "25-26", "26-27", "toNov8", "Nov9+", "h2", "all") if name in ("raw value", "logit3 cf lam100") else ("26-27", "toNov8", "Nov9+", "h2")
            risk_line(E, f"{name} {st} t10", S, pay, ret, n, ps)
            if st in ("std2", "flex4"):
                S, pay, ret2, n2 = E.run(key, mask=mask, k=k, pg=1, nseed=1)
                out("   rank-adjacent", name, st, " ".join("%s %s" % (p, roi_s(ret2, n2, PR[p])) for p in ("26-27", "h1", "h2", "all")))
        flush()
    sec("risk_today_table")
    for name, key, mask in rules[:2]:
        for st, k in (("std2", 2), ("flex4", 4)):
            S, pay, ret, n = E.run(key, mask=mask, k=k, nseed=40, table="now")
            risk_line(E, f"{name} {st} TODAY", S, pay, ret, n, ("24-25", "25-26", "all"))
    sec("risk_topN")
    for name, key, mask in rules[:4]:
        for N in (5, 8, 12, 15, 20):
            s = "%-22s top%-2d" % (name, N)
            for st, k in (("std2", 2), ("flex4", 4)):
                _, _, ret, n = E.run(key, mask=mask, N=N, k=k)
                s += " | %s spd %.2f 26-27 %s h2 %s all %s" % (st, n[PR["26-27"]].sum() / PR["26-27"].sum(), roi_s(ret, n, PR["26-27"]), roi_s(ret, n, PR["h2"], False), roi_s(ret, n, PR["all"]))
            out(s)
    sec("spot")
    S, pay, ret, n = E.run(np.where(U, L.pw * L.m, np.nan), k=2, pg=1, nseed=1)
    d = E.days[S.day]
    for want in (250115, 261105, 261212):
        j = np.flatnonzero(d >= want)
        if len(j):
            j = j[0]
            out("slip day", d[j], "pays x", round(float(pay[j]), 3), [(L.name_key[i], L["prop"][i], float(L.line[i]), L.side[i], float(L.m[i]), L.st[i], round(float(L.pw[i]), 4)) for i in S.legs[j]])
    flush()


def part_extra(L, E, store):
    """paired log loss of p_win vs benchmarks; hit minus Underdog two-sided implied; model-expected ROI of the rule's slips; winning slips for hand check"""
    sec("extra")
    def print(*a):
        out(*a)
    y=(L.code==1).astype(float).values; d=L.d.values
    x26=(L.season=='26-27').values & (L.code<2).values
    def ci(m,v,s=1000):
        a=ratio_ci(d[m],v[m]); return "%+.1f [%+.1f,%+.1f]"%(s*a[0],s*a[1],s*a[2])
    pw=L.pw.values; q=L.qud.values; be=BE/L.m.values
    print("== paired log loss x1000, p_win minus benchmark (negative = p_win better), multiplier legs 26-27")
    for side in 'UO':
        for f in ['ALL','core','combo','stlblk','threes','period']:
            m=x26&L.mult_line.values&(L.side==side).values&((L.fam==f).values if f!='ALL' else True)
            s=f"{side} {f:7s}"
            for nm,b in (('UD2side',q),('5345/m',be),('bookLatest',L.pm.values),('bookStrict',L.ps.values)):
                k=m&np.isfinite(b)
                if k.sum()>100: s+=" | %s n=%d %s"%(nm,k.sum(),ci(k,ll(y,pw)-ll(y,b)))
            print(s)
    print("== hit minus UD two-sided implied, percentage points, all posted legs 26-27")
    two=x26&L.two.values
    for side in 'UO':
        for f in ['ALL','core','combo','stlblk','threes','period','unpriced','priced']:
            sel = True if f=='ALL' else L.pb.isna().values if f=='unpriced' else L.pb.notna().values if f=='priced' else (L.fam==f).values
            m=two&(L.side==side).values&sel
            g=pd.Series((y-q)[m]).groupby(L.week.values[m]).mean()
            print(side,f,m.sum(),ci(m,y-q,100),"weeks>0 %d/%d"%((g>0).sum(),len(g)), "| mult lines only", ci(m&L.mult_line.values,y-q,100))
    print("== model-expected ROI of the raw value rule's own 26-27 slips (independent legs)")
    P={'raw p_win':pw}
    for nm,meth,lam,cells in (('logit3 class lam20','logit3',20,('cls','side')),('logit2 cf lam500','logit2',500,('cls','fam','side')),('logit2 cf lam100','logit2',100,('cls','fam','side')),('iso cf k300','iso',300,('cls','fam','side'))):
        P[nm]=recal(L,meth,lam,cells)
    P['UD two-sided q']=np.where(L.two,q,be)
    v=np.where(L.side=='U',pw*L.m,np.nan)
    PR=periods(E.days)
    for k,st in ((2,'std2'),(4,'flex4')):
        S,pay,ret,n=E.run(v,k=k,table='now')
        m26=PR['26-27'][S.day]
        print(st,'realised ROI %+.1f'%(100*(pay[m26].mean()-1)))
        for nm,p in P.items():
            legs=S.legs[m26]; pp=p[legs]; mm=L.m.values[legs]
            tot=0
            for pat in range(2**k):
                bits=np.array([(pat>>j)&1 for j in range(k)])
                code=np.where(F8.CODE[S.legs]==2,2,bits[None,:]).astype(np.int8)
                pay2=F8.settle(S,'now','H',st_legs=code)[m26]
                w=np.where(F8.CODE[legs]==2,.5,np.where(bits==1,pp,1-pp)).prod(1)
                tot=tot+w*pay2
            for lab,dm in (('all',S.day[m26]>=0),('h1',PR['h1'][S.day[m26]]),('h2',PR['h2'][S.day[m26]])):
                print('   %-20s %s expected ROI %+.1f'%(nm,lab,100*(tot[dm].mean()-1)))
    t=E.L[top_mask(E,v,10)]; t=t[t.season=='26-27']
    print('top10 26-27: fam x class', pd.crosstab(t.fam,t.cls).to_dict('index'))
    print('share unpriced', round(t.pb.isna().mean(),3), 'mean m', round(t.m.mean(),3), 'share m>1', round((t.m>1).mean(),3))
    for h,z in (('h1',t[t.d<261124]),('h2',t[t.d>=261124])):
        print(h,len(z),'hit %.3f p_win %.3f UDq %.3f m %.3f'%((z.code==1).mean(),z.pw.mean(),z.qud.mean(),z.m.mean()), z.groupby('fam').apply(lambda g:(len(g),round(float((g.code==1).mean()),3),round(float(g.pw.mean()),3))).to_dict())
    print('=== winning slips')
    S,pay,ret,n=E.run(v,k=2,pg=1,nseed=1); d=E.days[S.day]
    for j in np.flatnonzero((pay>0)&(d>=261100))[:2]:
        print(d[j], pay[j], [(L.name_key[i],L['prop'][i],float(L.line[i]),L.side[i],float(L.m[i]),L.st[i],round(float(L.pw[i]),4),L.lt[i] if False else L['lt'][i]) for i in S.legs[j]])
    flush()


def main():
    L = load()
    flush()
    E = Eng(L)
    store = {}
    for name, fn in (("cal", lambda: part_cal(L, E)), ("recal", lambda: part_recal(L, E, store)), ("mech", lambda: part_mech(L, E)), ("robust", lambda: part_robust(L, E, store)),
                     ("derived", lambda: part_derived(L, E)), ("risk", lambda: part_risk(L, E, store)),
                     ("extra", lambda: part_extra(L, E, store))):
        if name not in PARTS:
            continue
        try:
            fn()
        except Exception as ex:                        # one failed part must not lose the others
            import traceback
            out("PART FAILED", name, repr(ex), traceback.format_exc()[-1500:])
        E.set()
        flush()
    sec("done")
    out("seconds", round(time.time() - T0))
    flush()


if __name__ == "__main__":
    main()
