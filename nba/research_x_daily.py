"""DAILY END-OF-DAY OWNER TABLE (round 7, extra-methods agent). Insert-only into nba_research.x_extra_daily; no notifications, no deletes,
never touches nba_score.final_slips (read only).
Per report day D (= DATE or the latest game_date that has graded slips) and per (app, scope) writes ONE row:
  scope 'live' = slips built BEFORE the first tip of their slate and not flagged BACKFILL (the honest ones), scope 'all' = every row of the table.
  app 'ALL' = sum over apps.  Columns: built, graded, pending, void_review, slips_cashed (profit>0), hits_legs, voids_legs, stake_graded,
  units (= sum profit*stake, owner units), roi (= units / stake_graded), running totals through D (cum_*), loss_streak (consecutive most recent
  graded days with units<0 ending at D), days_graded.
Re-runs append a new row (ts) only when something changed (graded / pending / units differ from the newest stored row), so the table is a history.
Env: DATE=YYYY-MM-DD  TBL=nba_score.final_slips (test: nba_research.x_final_slips_test)  DRY=1 (print only, no create/insert)
"""
import os, sys, datetime, collections
import psycopg

TBL = os.environ.get("TBL", "nba_score.final_slips")
if not all(c.isalnum() or c in "._" for c in TBL): sys.exit("bad TBL")
DRY = bool(os.environ.get("DRY"))


def aggregate(rows, D):
    """rows: (game_date, app, status, profit, stake, hits, voids, live). Pure function (unit-testable)."""
    out = []
    for scope in ("live", "all"):
        per = collections.defaultdict(lambda: collections.defaultdict(lambda: dict(built=0, graded=0, pending=0, void_review=0, cashed=0, hits=0, voids=0, stake=0.0, units=0.0)))
        for d, app, st, pr, sk, h, v, live in rows:
            if d > D or (scope == "live" and not live): continue
            for a in (app, "ALL"):
                x = per[a][d]; x["built"] += 1
                if st == "graded":
                    x["graded"] += 1; x["stake"] += sk or 0; x["units"] += (pr or 0) * (sk or 0)
                    x["cashed"] += 1 if (pr or 0) > 0 else 0; x["hits"] += h or 0; x["voids"] += v or 0
                elif st == "pending": x["pending"] += 1
                else: x["void_review"] += 1
        for a, days in sorted(per.items()):
            if D not in days and scope == "live": continue
            t = days.get(D, dict(built=0, graded=0, pending=0, void_review=0, cashed=0, hits=0, voids=0, stake=0.0, units=0.0))
            gd = sorted(d for d, x in days.items() if x["graded"] > 0)
            cg = sum(days[d]["graded"] for d in gd); cu = sum(days[d]["units"] for d in gd); cs = sum(days[d]["stake"] for d in gd)
            streak = 0
            for d in sorted(gd, reverse=True):
                if d > D: continue
                if days[d]["units"] < 0: streak += 1
                else: break
            out.append(dict(app=a, scope=scope, built=t["built"], graded=t["graded"], pending=t["pending"], void_review=t["void_review"], cashed=t["cashed"],
                            hits=t["hits"], voids=t["voids"], stake=t["stake"], units=t["units"], roi=(t["units"] / t["stake"]) if t["stake"] else None,
                            cum_graded=cg, cum_units=cu, cum_stake=cs, cum_roi=(cu / cs) if cs else None, streak=streak, days=len(gd)))
    return out


def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout = 60000")
    if DRY: c.execute("SET default_transaction_read_only = on")
    if os.environ.get("DATE"): D = datetime.date.fromisoformat(os.environ["DATE"])
    else:
        r = c.execute(f"select max(game_date) from {TBL} where status='graded'").fetchone()[0]
        if r is None: print("DAILY|no graded slips yet, nothing to report"); return
        D = r
    rows = c.execute(f"""select fs.game_date, fs.app, fs.status, fs.profit, fs.stake, fs.hits, fs.voids,
        (coalesce(fs.payout_note,'') not like 'BACKFILL/%%' and fs.built_at <= coalesce((select min(g.game_datetime_utc) from nba_calendar.games g where g.game_date=fs.game_date), 'infinity'::timestamptz)) as live
        from {TBL} fs where fs.game_date <= %s""", (D,)).fetchall()
    res = aggregate(rows, D)
    print(f"DAILY|report day {D}|rows read {len(rows)}|{'DRY' if DRY else 'insert-only'}")
    print("scope|app|built|graded|pend|void_rev|cashed|hit_legs|units|roi|cum_n|cum_units|cum_roi|loss_streak|days")
    f = lambda v, p=2: "-" if v is None else f"{v:+.{p}f}"
    for r in res:
        print(f"{r['scope']}|{r['app']}|{r['built']}|{r['graded']}|{r['pending']}|{r['void_review']}|{r['cashed']}|{r['hits']}|{f(r['units'])}|{f(r['roi'] and r['roi']*100, 1)}%|{r['cum_graded']}|{f(r['cum_units'])}|{f(r['cum_roi'] and r['cum_roi']*100, 1)}%|{r['streak']}|{r['days']}")
    if DRY: return
    c.execute("""create table if not exists nba_research.x_extra_daily(ts timestamptz not null default now(), report_date date not null, app text not null, scope text not null,
        built int, graded int, pending int, void_review int, slips_cashed int, hits_legs int, voids_legs int, stake_graded double precision, units double precision, roi double precision,
        cum_graded int, cum_units double precision, cum_stake double precision, cum_roi double precision, loss_streak int, days_graded int, src text)""")
    n = 0
    for r in res:
        last = c.execute("""select graded, pending, units from nba_research.x_extra_daily where report_date=%s and app=%s and scope=%s and src=%s order by ts desc limit 1""",
                         (D, r["app"], r["scope"], TBL)).fetchone()
        if last and last[0] == r["graded"] and last[1] == r["pending"] and abs((last[2] or 0) - r["units"]) < 1e-9: continue
        c.execute("""insert into nba_research.x_extra_daily(report_date,app,scope,built,graded,pending,void_review,slips_cashed,hits_legs,voids_legs,stake_graded,units,roi,
            cum_graded,cum_units,cum_stake,cum_roi,loss_streak,days_graded,src) values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                  (D, r["app"], r["scope"], r["built"], r["graded"], r["pending"], r["void_review"], r["cashed"], r["hits"], r["voids"], r["stake"], r["units"], r["roi"],
                   r["cum_graded"], r["cum_units"], r["cum_stake"], r["cum_roi"], r["streak"], r["days"], TBL)); n += 1
    print(f"DAILY|inserted {n} of {len(res)} rows into nba_research.x_extra_daily")


if __name__ == "__main__":
    main()
