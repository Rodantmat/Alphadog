#!/usr/bin/env python3
"""CERTIFY the elected round-2 set (final_candidates/r2_elected.json) against the research that chose it, without touching the live set.
Per app and slate: the live pipeline's merged slips (same legs, ranks, caps, slots) vs the research merge of the frozen strategies (combo_cand_slips): same players in the same slips,
and graded units (full slips, no void leg) side by side. Env: DATABASE_URL, FL_APP, FL_SET_NAME=r2_elected, R2_K (last K slates of the window, default 6), FL_DATES (optional)."""
import os, sys, json
os.environ.setdefault("FL_SET_NAME", "r2_elected")
import psycopg
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import final_live as FL
APP = FL.APP
SFX = "" if APP == "underdog" else "_v2"
K = int(os.environ.get("R2_K", "6"))
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
if APP == "underdog":
    pl = json.loads(conn.execute("SELECT payload FROM nba_score.combo_result WHERE app='underdog' AND opt='calm'").fetchone()[0])
else:
    pl = json.loads(conn.execute("SELECT payload FROM nba_score.combo_frozen_v2 WHERE app=%s", (APP,)).fetchone()[0])
order = pl["order"]
SET = [s for s in FL.FINAL["set"] if s["app"] == APP]
assert len(SET) == len(order), (len(SET), len(order))
code_of = {cid: SET[i]["code"] for i, cid in enumerate(order)}
slots = FL.SLOTS[APP]; cap = FL.CAPS[APP]; gcap = (FL.FINAL.get("gcaps") or {}).get(APP, 99)
rows = conn.execute(f"SELECT cid, game_date::text, j, k, ps, nvoid, players, games FROM nba_score.combo_cand_slips{SFX} WHERE app=%s AND cid = ANY(%s) ORDER BY game_date, j", (APP, order)).fetchall()
by = defaultdict(lambda: defaultdict(list))
for cid, gd, j, k, ps, nv, p, g in rows:
    by[gd][cid].append((j, ps, nv, tuple(p.split(".")), tuple(g.split("."))))
def rmerge(gd):
    cnt = defaultdict(int); gc = defaultdict(int); out = []
    for cid in order:
        for (j, ps, nv, pls, gms) in by[gd].get(cid, []):
            if len(out) >= slots: return out
            if ps is None: continue
            if cap < 99 and any(cnt[x] >= cap for x in pls): continue
            if gcap < 99 and any(gc[z] + gms.count(z) > gcap for z in set(gms)): continue
            for x in pls: cnt[x] += 1
            for z in gms: gc[z] += 1
            out.append((code_of[cid], frozenset(pls), ps, nv))
    return out
dates = [d for d in (os.environ.get("FL_DATES") or "").split(",") if d] or sorted(d for d in by if d >= "2026-11-08")[-K:]
slp = None
if APP == "sleeper":
    import sleeper_live_slip_engine as SL; slp = SL.pricing(conn)
T = defaultdict(float)
for gd in dates:
    ref = rmerge(gd)
    if APP == "betr":
        import final_betr as FB
        plan, _ = FB.build(conn, dt_date := __import__("datetime").date.fromisoformat(gd))
        mine = [(sg["code"], frozenset(str(r.get("player_id")) for r in rows_)) for (name, k, st, rows_, bank, sg) in plan]; gm = [None] * len(mine)
    else:
        d = FL.frame_for(conn, gd, "h")
        if d is None or not len(d): print(f"R2C|{APP} {gd}: no frame"); continue
        per, merged = FL.day_slips(d)
        mine = [(m["code"], frozenset(str(r["player_id"]) for r in m["rows"])) for m in merged]
        gm = [FL.grade(m["rows"], m["st"], m["k"], slp) for m in merged]
    rs = [(c, s) for c, s, _, _ in ref]
    eq = sum(1 for a, b in zip(mine, rs) if a == b)
    same_any = len(set(mine) & set(rs))
    ur = sum(x[2] for x in ref if x[3] == 0); um = sum(g for g, x in zip(gm, mine) if g is not None) if APP != "betr" else float("nan")
    print(f"R2C|{APP} {gd}: research {len(rs)} slips, live {len(mine)}, identical in order {eq}, same sets any order {same_any}; units research(no-void) {ur:+.2f} live-graded {um:+.2f}")
    if mine != rs:
        print(f"R2C|  diff live-only {[ (c,sorted(s)) for c,s in mine if (c,s) not in rs][:3]} research-only {[ (c,sorted(s)) for c,s in rs if (c,s) not in mine][:3]}")
    T["n_ref"] += len(rs); T["n_live"] += len(mine); T["eq"] += eq; T["any"] += same_any; T["ur"] += ur; T["um"] += um if um == um else 0
print(f"R2C|{APP} TOTAL slips research {int(T['n_ref'])} live {int(T['n_live'])} identical-in-order {int(T['eq'])} ({100*T['eq']/max(1,T['n_ref']):.1f}%) same-set {int(T['any'])} ({100*T['any']/max(1,T['n_ref']):.1f}%) | units research {T['ur']:+.2f} live {T['um']:+.2f}")
