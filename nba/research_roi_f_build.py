"""LAYER F map builder (chosen 2026-12-05 from research_roi_layer_f_v7: out-of-sample log loss better in every app, ALL .62976 -> .62924, PrizePicks top-20 gap est-real .07 -> .01).
Per Monday W: pool-adjacent-violators (increasing) fit of E[won - breakeven | m], m = hit_rate_d - breakeven (hit_rate_d = the layer-D estimate BEFORE this map), on legs of EARLIER weeks, one map per
(app, line_type, side) with >= RF_MIN training legs plus an app-level map (lt='*', side='*') for unseen groups. Bins: RF_NB=200 equal bins on m in [-0.6, 0.6]; value v = f(bin centre) (monotone, interpolated across empty bins).
Writes nba_score.roi_f_map(asof, app, lt, side, bin, v) - p_F = clip(breakeven + interp(m, v), .001, .999) applied in roi.js estimateHit when ROI_F_FIT=1. No caps, no hand constants. Deterministic: rounded 9 decimals, rows sorted.
Env: RF_FROM (2025-04-07 first Monday), RF_TO (2026-12-07), RF_MIN (20000), RF_SRC (board_roi_v2 | board_roi), RF_INCR (1 = only Mondays after the last stored set), RF_BACKFILL (1 = add hit_rate_d to board_roi / board_roi_v2 and copy hit_rate_est into rows where it is NULL - run ONCE before the replay).
"""
import os, time, calendar, datetime as dt
import numpy as np, psycopg
from scipy.optimize import isotonic_regression
FROM = dt.date.fromisoformat(os.environ.get("RF_FROM", "2025-04-07")); TO = dt.date.fromisoformat(os.environ.get("RF_TO", "2026-12-07"))
MINTR = int(os.environ.get("RF_MIN", "20000")); NB = int(os.environ.get("RF_NB", "200")); SRC = os.environ.get("RF_SRC", "board_roi_v2"); assert SRC in ("board_roi_v2", "board_roi")
INCR = os.environ.get("RF_INCR") == "1"
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=()):
    for t in range(4):
        try:
            with conn.cursor() as c:
                c.execute(sql, args)
                return c.fetchall() if c.description else []
        except Exception as e:
            print(f"RFB|retry|{type(e).__name__}|{e}", flush=True); time.sleep(10)
            globals()["conn"] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
if os.environ.get("RF_BACKFILL") == "1":
    for t in ("board_roi", "board_roi_v2"):
        q(f"ALTER TABLE nba_score.{t} ADD COLUMN IF NOT EXISTS hit_rate_d float8")
        mo = [r[0] for r in q(f"SELECT DISTINCT to_char(game_date,'YYYY-MM') FROM nba_score.{t} WHERE hit_rate_d IS NULL ORDER BY 1")]
        for m in mo:
            y, mm = int(m[:4]), int(m[5:7])
            q(f"UPDATE nba_score.{t} SET hit_rate_d = hit_rate_est WHERE hit_rate_d IS NULL AND game_date BETWEEN %s AND %s", (f"{m}-01", f"{m}-{calendar.monthrange(y, mm)[1]:02d}"))
            print(f"RFB|backfill|{t}|{m}", flush=True)
q("CREATE TABLE IF NOT EXISTS nba_score.roi_f_map (asof date, app text, lt text, side text, bin int, v float8, PRIMARY KEY (asof, app, lt, side, bin))")
mx = q("SELECT max(asof) FROM nba_score.roi_f_map")[0][0]
if not INCR: q("DELETE FROM nba_score.roi_f_map"); mx = None
months = [r[0] for r in q(f"SELECT DISTINCT to_char(game_date,'YYYY-MM') FROM nba_score.{SRC} WHERE game_date >= '2025-01-13' ORDER BY 1")]
D, APP, LT, SIDE, MG, RES = [], [], [], [], [], []
for mo in months:
    y, m = int(mo[:4]), int(mo[5:7])
    rows = q(f"""SELECT r.game_date, r.app, COALESCE(r.line_type,'na'), CASE WHEN r.side ILIKE 'o%%' OR r.side ILIKE 'm%%' OR r.side ILIKE 'h%%' THEN 'over' ELSE 'under' END,
                       r.hit_rate_d::float8 - r.breakeven::float8, t.won::int - r.breakeven::float8
                FROM nba_score.{SRC} r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
                WHERE r.game_date BETWEEN %s AND %s AND r.hit_rate_d IS NOT NULL AND r.mult IS NOT NULL AND r.breakeven IS NOT NULL""", (f"{mo}-01", f"{mo}-{calendar.monthrange(y, m)[1]:02d}"))
    for gd, app, lt, side, mg, res in rows:
        D.append(gd.toordinal()); APP.append(app); LT.append(lt); SIDE.append(side); MG.append(mg); RES.append(res)
    print(f"RFB|load|{mo}|{len(rows):,}", flush=True)
D = np.array(D); MG = np.array(MG); RES = np.array(RES)
keys = np.array([f"{a}|{l}|{s}" for a, l, s in zip(APP, LT, SIDE)]); uk = sorted(set(keys)); kid = {k: i for i, k in enumerate(uk)}; K = np.array([kid[k] for k in keys])
ua = sorted(set(APP)); aid = {a: i for i, a in enumerate(ua)}; A = np.array([aid[a] for a in APP])
LO, HI = -0.6, 0.6
bi = np.clip(((MG - LO) / (HI - LO) * NB).astype(int), 0, NB - 1)
centre = LO + (np.arange(NB) + 0.5) * (HI - LO) / NB
def pav(n, s):
    ok = n > 0
    if ok.sum() < 3: return None
    y = isotonic_regression(s[ok] / n[ok], weights=n[ok], increasing=True).x
    return np.interp(centre, centre[ok], y)
d = FROM
while d.weekday() != 0: d += dt.timedelta(days=1)
mondays = []
while d <= TO:
    if not (INCR and mx is not None and d <= mx): mondays.append(d)
    d += dt.timedelta(days=7)
total = 0; first = dt.date(2025, 1, 13).toordinal()
for W in mondays:
    tr = (D < W.toordinal()) & (D >= first)
    cnt = np.zeros((len(uk), NB)); sm = np.zeros((len(uk), NB)); acnt = np.zeros((len(ua), NB)); asm = np.zeros((len(ua), NB))
    np.add.at(cnt, (K[tr], bi[tr]), 1); np.add.at(sm, (K[tr], bi[tr]), RES[tr]); np.add.at(acnt, (A[tr], bi[tr]), 1); np.add.at(asm, (A[tr], bi[tr]), RES[tr])
    out = []
    for i, k in enumerate(uk):
        if cnt[i].sum() >= MINTR:
            mp = pav(cnt[i], sm[i])
            if mp is not None:
                app, lt, side = k.split("|"); out += [(W, app, lt, side, b, round(float(v), 9)) for b, v in enumerate(mp)]
    for i, a in enumerate(ua):
        mp = pav(acnt[i], asm[i])
        if mp is not None: out += [(W, a, "*", "*", b, round(float(v), 9)) for b, v in enumerate(mp)]
    out.sort()
    if out:
        with conn.cursor() as c: c.executemany("INSERT INTO nba_score.roi_f_map VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", out)
    total += len(out); print(f"RFB|asof|{W}|rows={len(out)}|train={int(tr.sum()):,}", flush=True)
print(f"RFB|DONE|rows={total}", flush=True)
