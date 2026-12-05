"""board_roi_v2 identity: monthly order-independent md5 of per-row md5(value columns). ID_MODE=baseline rewrites nba_score.id_baseline_roi_v2 (mo, n, h, taken_at); ID_MODE=compare prints ID|month|EQUAL/DIFF and ID|DONE|equal=..|diff=..|"""
import os, time, calendar, psycopg
MODE = os.environ.get("ID_MODE", "compare"); assert MODE in ("baseline", "compare")
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
COLS = "line_type,hit_prob,hit_rate_est,roi,roi_floor,mult,breakeven,score_certified,score_roi,sample_n,hit_rate_d"
def q(sql, a=()):
    with conn.cursor() as c:
        c.execute(sql, a); return c.fetchall() if c.description else []
mos = [r[0] for r in q("SELECT DISTINCT to_char(game_date,'YYYY-MM') FROM nba_score.board_roi_v2 ORDER BY 1")]
cur = {}
for mo in mos:
    y, m = int(mo[:4]), int(mo[5:7])
    r = q(f"""SELECT count(*), md5(string_agg(h,'' ORDER BY h)) FROM (SELECT md5(concat_ws('~',app,player_id,prop,line::text,side,{COLS})) h FROM nba_score.board_roi_v2 WHERE game_date BETWEEN %s AND %s) x""", (f"{mo}-01", f"{mo}-{calendar.monthrange(y, m)[1]:02d}"))[0]
    cur[mo] = (int(r[0]), r[1])
if MODE == "baseline":
    q("DELETE FROM nba_score.id_baseline_roi_v2")
    for mo, (n, h) in cur.items(): q("INSERT INTO nba_score.id_baseline_roi_v2 (mo, n, h, taken_at) VALUES (%s,%s,%s, now())", (mo, n, h))
    print(f"ID|BASELINE|months={len(cur)}|rows={sum(v[0] for v in cur.values())}", flush=True)
else:
    base = {r[0]: (int(r[1]), r[2]) for r in q("SELECT mo, n, h FROM nba_score.id_baseline_roi_v2")}
    eq = sum(1 for m in cur if base.get(m) == cur[m]); bad = [m for m in cur if base.get(m) != cur[m]]
    for m in bad: print(f"ID|{m}|DIFF|cur={cur[m]}|base={base.get(m)}", flush=True)
    print(f"ID|DONE|months={len(cur)}|equal={eq}|diff={len(bad)}", flush=True)
