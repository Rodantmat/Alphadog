"""LAYER F: as-of monotone recalibration in (estimate, price) space. Owner 2026-12-04 20:06 PT: every leg has its own multiplier (break-even 1/mult); the probe shows the estimate
is calibrated on average per multiplier bucket but over-claims where est is far above the leg's own price. Here the estimate is mapped on the MARGIN m = hit_rate_est - breakeven:
p_F = breakeven + f(m), f = pool-adjacent-violators fit of E[won - breakeven | m] (monotone increasing), one per (app, line_type, side), weekly AS-OF (legs graded before each Monday),
group needs RF_MIN training legs else its app-level map. No caps. Compare with base on logloss, margin buckets and per-day top-K.
Prints RF7|LL|app|..  RF7|MARGIN|app|bucket|..  RF7|TOPK|app|K|..  RF7|DONE   Env RF_FROM 2025-04-07, RF_TO 2026-12-02, RF_MIN 20000, RF_NB 200.
"""
import os, math, time, calendar, collections, datetime as dt
import numpy as np, psycopg
from scipy.optimize import isotonic_regression
FROM = dt.date.fromisoformat(os.environ.get("RF_FROM", "2025-04-07")); TO = dt.date.fromisoformat(os.environ.get("RF_TO", "2026-12-02"))
MINTR = int(os.environ.get("RF_MIN", "20000")); NB = int(os.environ.get("RF_NB", "200"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)

def q(sql, args=()):
    for t in range(4):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"RF7|retry|{type(e).__name__}", flush=True); time.sleep(10)
            globals()["conn"] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")

months = [r[0] for r in q("SELECT DISTINCT to_char(game_date,'YYYY-MM') FROM nba_score.board_roi_v2 WHERE game_date >= '2025-01-13' AND game_date <= %s ORDER BY 1", (TO,))]
D, APP, LT, SIDE, EST, BE, MULT, WON = [], [], [], [], [], [], [], []
for mo in months:
    y, m = int(mo[:4]), int(mo[5:7]); lo, hi = f"{mo}-01", f"{mo}-{calendar.monthrange(y, m)[1]:02d}"
    rows = q("""SELECT r.game_date, r.app, COALESCE(r.line_type,'na'), CASE WHEN r.side ILIKE 'o%%' OR r.side ILIKE 'm%%' OR r.side ILIKE 'h%%' THEN 'over' ELSE 'under' END,
                       r.hit_rate_est::float8, r.breakeven::float8, r.mult::float8, t.won::int
                FROM nba_score.board_roi_v2 r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
                WHERE r.game_date BETWEEN %s AND %s AND r.hit_rate_est IS NOT NULL AND r.mult IS NOT NULL AND r.breakeven IS NOT NULL""", (lo, hi))
    for gd, app, lt, side, est, be, mult, won in rows:
        D.append(gd.toordinal()); APP.append(app); LT.append(lt); SIDE.append(side); EST.append(est); BE.append(be); MULT.append(mult); WON.append(won)
    print(f"RF7|load|{mo}|{len(rows):,}", flush=True)
D = np.array(D); EST = np.array(EST); BE = np.array(BE); MULT = np.array(MULT); WON = np.array(WON, dtype=float)
MG = EST - BE; RES = WON - BE
keys = np.array([f"{a}|{l}|{s}" for a, l, s in zip(APP, LT, SIDE)]); apps = np.array(APP)
uk = sorted(set(keys)); kid = {k: i for i, k in enumerate(uk)}; K = np.array([kid[k] for k in keys])
ua = sorted(set(APP)); aid = {a: i for i, a in enumerate(ua)}; A = np.array([aid[a] for a in APP])
LO, HI = -0.6, 0.6
bi = np.clip(((MG - LO) / (HI - LO) * NB).astype(int), 0, NB - 1)
centre = LO + (np.arange(NB) + 0.5) * (HI - LO) / NB
cnt = np.zeros((len(uk), NB)); sm = np.zeros((len(uk), NB)); acnt = np.zeros((len(ua), NB)); asm = np.zeros((len(ua), NB))
def pav(n, s):
    ok = n > 0
    if ok.sum() < 3: return None
    y = isotonic_regression(s[ok] / n[ok], weights=n[ok], increasing=True).x
    return np.interp(centre, centre[ok], y)
mondays = []; d = FROM
while d.weekday() != 0: d += dt.timedelta(days=1)
while d <= TO:
    mondays.append(d); d += dt.timedelta(days=7)
PF = np.full(len(EST), np.nan); done = np.zeros(len(EST), dtype=bool)
for wi, mon in enumerate(mondays):
    o0 = mon.toordinal(); o1 = (mondays[wi + 1].toordinal() if wi + 1 < len(mondays) else TO.toordinal() + 1)
    tr = (D < o0) & (D >= dt.date(2025, 1, 13).toordinal())
    cnt[:] = 0; sm[:] = 0; acnt[:] = 0; asm[:] = 0
    np.add.at(cnt, (K[tr], bi[tr]), 1); np.add.at(sm, (K[tr], bi[tr]), RES[tr])
    np.add.at(acnt, (A[tr], bi[tr]), 1); np.add.at(asm, (A[tr], bi[tr]), RES[tr])
    maps = {}
    for i in range(len(uk)):
        if cnt[i].sum() >= MINTR:
            mp = pav(cnt[i], sm[i])
            if mp is not None: maps[i] = mp
    amaps = {}
    for i in range(len(ua)):
        mp = pav(acnt[i], asm[i])
        if mp is not None: amaps[i] = mp
    idx = np.where((D >= o0) & (D < o1))[0]
    for g in np.unique(K[idx]) if len(idx) else []:
        sel = idx[K[idx] == g]; mp = maps.get(int(g))
        if mp is None:
            for a_ in np.unique(A[sel]):
                s2 = sel[A[sel] == a_]; mp2 = amaps.get(int(a_))
                if mp2 is not None:
                    PF[s2] = np.clip(BE[s2] + np.interp(MG[s2], centre, mp2), 0.001, 0.999); done[s2] = True
        else:
            PF[sel] = np.clip(BE[sel] + np.interp(MG[sel], centre, mp), 0.001, 0.999); done[sel] = True
    if wi % 10 == 0: print(f"RF7|week|{mon}|mapped={int(done.sum()):,}", flush=True)
ok = done; eps = 1e-4
def ll(p, y): p = np.clip(p, eps, 1 - eps); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def br(p, y): return float(np.mean((p - y) ** 2))
for a in ua + ["ALL"]:
    s = ok if a == "ALL" else (ok & (apps == a))
    if s.sum() < 1000: continue
    print(f"RF7|LL|{a}|n={int(s.sum()):,}|logloss_base={ll(EST[s], WON[s]):.5f}|logloss_F={ll(PF[s], WON[s]):.5f}|brier_base={br(EST[s], WON[s]):.5f}|brier_F={br(PF[s], WON[s]):.5f}", flush=True)
BUCK = [(-1, -0.05, "a<-5"), (-0.05, 0.0, "b-5..0"), (0.0, 0.02, "c0..2"), (0.02, 0.04, "d2..4"), (0.04, 0.06, "e4..6"), (0.06, 0.10, "f6..10"), (0.10, 9, "g>=10")]
ret = WON * MULT - 1
for tag, P in (("base", EST), ("F", PF)):
    mg = P - BE
    for a in ua:
        for l, h, name in BUCK:
            s = ok & (apps == a) & (mg >= l) & (mg < h); n = int(s.sum())
            if n < 200: continue
            se = float(np.std(ret[s]) / math.sqrt(n))
            print(f"RF7|MARGIN|{tag}|{a}|{name}|n={n:,}|p={P[s].mean():.4f}|real={WON[s].mean():.4f}|margin_real={100*(WON[s]-BE[s]).mean():+.2f}pts|ret={100*ret[s].mean():+.2f}%|se={100*se:.2f}", flush=True)
for tag, P in (("base", EST), ("F", PF)):
    roi = P * MULT - 1
    for a in ua:
        by = collections.defaultdict(list)
        for i in np.where(ok & (apps == a))[0]: by[D[i]].append(i)
        for Kk in (3, 5, 10, 20):
            tot = [0, 0.0, 0.0, 0.0]
            for dd, L in by.items():
                L.sort(key=lambda i: -roi[i])
                for i in L[:Kk]:
                    tot[0] += 1; tot[1] += P[i]; tot[2] += WON[i]; tot[3] += ret[i]
            if tot[0] >= 50:
                print(f"RF7|TOPK|{tag}|{a}|K={Kk}|days={len(by)}|n={tot[0]:,}|p={tot[1]/tot[0]:.4f}|real={tot[2]/tot[0]:.4f}|ret={100*tot[3]/tot[0]:+.2f}%", flush=True)
print("RF7|DONE", flush=True)
