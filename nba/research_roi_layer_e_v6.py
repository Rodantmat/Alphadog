"""LAYER E: as-of monotone (isotonic) recalibration of the leg's estimated hit rate (board_roi_v2.hit_rate_est) per (app, line_type, side).
Owner 2026-12-04 19:50 PT: leg ROI = hit rate x its own multiplier is a POTENTIAL, strong legs exist (Underdog lower_payout margin >= 2 pts: +4..+38% realised) but in the
tail of the other apps the estimate is far above what those legs hit (Fliff est .65 real .49, Sleeper .66 / .46, PP demons .36 / .17): where our number sits far above the
app's own price the price is usually right. Granularity, no caps: weekly AS-OF (legs graded before each Monday) pool-adjacent-violators map p_est -> realised, one per group,
group needs RE_MIN training legs else its app-level map. Evaluation is out of sample by construction (a week is mapped with the set fitted before it).
Prints  RE6|LL|app|n|logloss_base|logloss_E|brier_base|brier_E   RE6|MARGIN|app|bucket|n|est|estE|real|margin_real|ret   RE6|TOPK|app|K|days|n|estE|real|ret   RE6|DONE
Env: RE_FROM 2025-04-07 (first evaluated Monday), RE_TO 2026-12-02, RE_MIN 20000, RE_NB 200.
"""
import os, math, time, calendar, collections, datetime as dt
import numpy as np, psycopg
from scipy.optimize import isotonic_regression
FROM = dt.date.fromisoformat(os.environ.get("RE_FROM", "2025-04-07")); TO = dt.date.fromisoformat(os.environ.get("RE_TO", "2026-12-02"))
MINTR = int(os.environ.get("RE_MIN", "20000")); NB = int(os.environ.get("RE_NB", "200"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)

def q(sql, args=()):
    for t in range(4):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"RE6|retry|{type(e).__name__}", flush=True); time.sleep(10)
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
    print(f"RE6|load|{mo}|{len(rows):,}", flush=True)
D = np.array(D); EST = np.array(EST); BE = np.array(BE); MULT = np.array(MULT); WON = np.array(WON, dtype=float)
keys = np.array([f"{a}|{l}|{s}" for a, l, s in zip(APP, LT, SIDE)]); apps = np.array(APP)
uk = sorted(set(keys)); kid = {k: i for i, k in enumerate(uk)}; K = np.array([kid[k] for k in keys])
ua = sorted(set(APP)); aid = {a: i for i, a in enumerate(ua)}; A = np.array([aid[a] for a in APP])
bi = np.minimum(NB - 1, (EST * NB).astype(int))
cnt = np.zeros((len(uk), NB)); win = np.zeros((len(uk), NB)); acnt = np.zeros((len(ua), NB)); awin = np.zeros((len(ua), NB))
centre = (np.arange(NB) + 0.5) / NB
def pav(n, w):
    ok = n > 0
    if ok.sum() < 3: return None
    y = isotonic_regression(w[ok] / n[ok], weights=n[ok], increasing=True).x
    return np.interp(centre, centre[ok], y)
mondays = []; d = FROM
while d <= TO:
    if d.weekday() == 0: mondays.append(d)
    d += dt.timedelta(days=1)
if not mondays or mondays[0] != FROM:
    d = FROM
    while d.weekday() != 0: d += dt.timedelta(days=1)
    mondays = [x for x in mondays if x >= d]
ESTE = np.full(len(EST), np.nan); done = np.zeros(len(EST), dtype=bool)
prev = 0
order_all = np.arange(len(D))
for wi, mon in enumerate(mondays):
    o0 = mon.toordinal(); o1 = (mondays[wi + 1].toordinal() if wi + 1 < len(mondays) else TO.toordinal() + 1)
    tr = (D < o0) & (D >= dt.date(2025, 1, 13).toordinal())
    cnt[:] = 0; win[:] = 0; acnt[:] = 0; awin[:] = 0
    np.add.at(cnt, (K[tr], bi[tr]), 1); np.add.at(win, (K[tr], bi[tr]), WON[tr])
    np.add.at(acnt, (A[tr], bi[tr]), 1); np.add.at(awin, (A[tr], bi[tr]), WON[tr])
    maps = {}
    for k in uk:
        i = kid[k]
        if cnt[i].sum() >= MINTR:
            mp = pav(cnt[i], win[i])
            if mp is not None: maps[i] = mp
    amaps = {}
    for a in ua:
        mp = pav(acnt[aid[a]], awin[aid[a]])
        if mp is not None: amaps[aid[a]] = mp
    ev = (D >= o0) & (D < o1)
    idx = np.where(ev)[0]
    if len(idx):
        kk = K[idx]; aa = A[idx]
        for g in np.unique(kk):
            sel = idx[kk == g]
            mp = maps.get(int(g))
            if mp is None:
                for a_ in np.unique(A[sel]):
                    s2 = sel[A[sel] == a_]; mp2 = amaps.get(int(a_))
                    if mp2 is not None:
                        ESTE[s2] = np.interp(EST[s2], centre, mp2); done[s2] = True
            else:
                ESTE[sel] = np.interp(EST[sel], centre, mp); done[sel] = True
    if wi % 10 == 0: print(f"RE6|week|{mon}|mapped={int(done.sum()):,}", flush=True)
ok = done
eps = 1e-4
def ll(p, y): p = np.clip(p, eps, 1 - eps); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def br(p, y): return float(np.mean((p - y) ** 2))
for a in ua + ["ALL"]:
    s = ok if a == "ALL" else (ok & (apps == a))
    if s.sum() < 1000: continue
    print(f"RE6|LL|{a}|n={int(s.sum()):,}|logloss_base={ll(EST[s], WON[s]):.5f}|logloss_E={ll(ESTE[s], WON[s]):.5f}|brier_base={br(EST[s], WON[s]):.5f}|brier_E={br(ESTE[s], WON[s]):.5f}", flush=True)
BUCK = [(-1, -0.05, "a<-5"), (-0.05, 0.0, "b-5..0"), (0.0, 0.02, "c0..2"), (0.02, 0.04, "d2..4"), (0.04, 0.06, "e4..6"), (0.06, 0.10, "f6..10"), (0.10, 9, "g>=10")]
mg = ESTE - BE; ret = WON * MULT - 1
for a in ua:
    for l, h, name in BUCK:
        s = ok & (apps == a) & (mg >= l) & (mg < h)
        n = int(s.sum())
        if n < 200: continue
        se = float(np.std(ret[s]) / math.sqrt(n))
        print(f"RE6|MARGIN|{a}|{name}|n={n:,}|est={EST[s].mean():.4f}|estE={ESTE[s].mean():.4f}|real={WON[s].mean():.4f}|margin_real={100*(WON[s]-BE[s]).mean():+.2f}pts|ret={100*ret[s].mean():+.2f}%|se={100*se:.2f}", flush=True)
roiE = ESTE * MULT - 1
for a in ua:
    for Kk in (3, 5, 10, 20):
        tot = [0, 0.0, 0.0, 0.0]; days = set()
        s_idx = np.where(ok & (apps == a))[0]
        by = collections.defaultdict(list)
        for i in s_idx: by[D[i]].append(i)
        for dd, L in by.items():
            L.sort(key=lambda i: -roiE[i])
            for i in L[:Kk]:
                tot[0] += 1; tot[1] += ESTE[i]; tot[2] += WON[i]; tot[3] += ret[i]
            days.add(dd)
        if tot[0] >= 50:
            print(f"RE6|TOPK|{a}|K={Kk}|days={len(days)}|n={tot[0]:,}|estE={tot[1]/tot[0]:.4f}|real={tot[2]/tot[0]:.4f}|ret={100*tot[3]/tot[0]:+.2f}%", flush=True)
print("RE6|DONE", flush=True)
