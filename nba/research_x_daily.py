"""DAILY END-OF-DAY OWNER TABLE v2 (round 9, extra-methods agent; replaces the round-7 per-app version, table nba_research.x_extra_daily did not exist yet).
Insert-only into nba_research.x_extra_daily; no notifications, no deletes; never writes nba_score.final_slips (read only).
Per report day D and per (scope, app, cset) ONE row. scope 'live' = slips built BEFORE the first tip of their slate and not flagged BACKFILL (the honest ones; the only scope the owner
report should use). scope 'all' = informational (includes in-sample / backfilled rows); it is written ONLY for days D >= LIVE_START so in-sample history is never stored (nothing is backfilled).
cset = builder set (UDBR, UDHR, UD2, PP5, SL5 ... from the cand name); 'ALL' = roll-up over the sets of that app; app 'ALL' = every app.
Columns: built, graded, pending, void_review, slips_cashed (profit>0), hits_legs, voids_legs, stake_graded, units (= sum profit*stake), roi (= units/stake_graded), cum_graded, cum_units, cum_stake,
 running_roi (= cum_units/cum_stake through D), days_graded, loss_streak (most recent consecutive graded days with units<0), max_loss_streak, peak_units, drawdown_units (peak - cum_units, as of D),
 max_dd_units, drought_days (graded days since the last day with units>0; 0 if D itself was positive), drought_slips (consecutive most recent graded slips with profit<=0), max_drought_days, src.
Plus ONE health row per D: app='_HEALTH', cset='_HEALTH', scope='live', status PASS|FAIL, note. PASS only if: live rows exist, nothing pending, >=1 graded (or only Betr void_review), the independent
verifier (research_extra_verify.py, run in-process for D, build+grade phases) has no FAIL; any FAIL names the failing checks. The verifier rows are also upserted into nba_research.x_extra_verify.
Catch-up: every day D' in [LIVE_START, D] with live rows and no stored row (or changed graded/pending/units) is written, so a late/skipped run never leaves a gap.
Env: DATE=YYYY-MM-DD (default: latest game_date with graded live slips)  LIVE_START=2026-12-22  TBL=nba_score.final_slips  DRY=1 (print only, read-only)  VERIFY=0 (skip the in-process verifier)
"""
import os, sys, re, datetime, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg

TBL = os.environ.get("TBL", "nba_score.final_slips")
if not all(c.isalnum() or c in "._" for c in TBL): sys.exit("bad TBL")
DRY = bool(os.environ.get("DRY"))
LIVE_START = datetime.date.fromisoformat(os.environ.get("LIVE_START", "2026-12-22"))
LEGACY_RE = r"^(U4|UV[0-9]+|P2|SL4|FL4|BT4)$"


def cset_of(cand):
    if re.match(LEGACY_RE, cand) or cand.startswith("X2_"): return "LEGACY"   # X2_ rows: dollar stakes, graded by their own rules - not mixed in
    m = re.match(r"^([A-Z0-9]+?)(?:_(?:S2|F4|F5))?_[0-9]+$", cand)
    return m.group(1) if m else "OTHER"


def aggregate(rows, D, scopes=("live", "all")):
    """rows: (game_date, app, cand, status, profit, stake, hits, voids, live, built_at). Pure function (unit-testable). Returns a list of dicts."""
    out = []
    for scope in scopes:
        per = collections.defaultdict(lambda: collections.defaultdict(lambda: dict(built=0, graded=0, pending=0, void_review=0, cashed=0, hits=0, voids=0, stake=0.0, units=0.0)))
        slipseq = collections.defaultdict(list)   # key -> [(date, built_at, profit)] graded slips in order
        for d, app, cand, st, pr, sk, h, v, live, bat in rows:
            if d > D or (scope == "live" and not live): continue
            cs = cset_of(cand)
            if cs == "LEGACY": continue
            for a, c in ((app, cs), (app, "ALL"), ("ALL", "ALL")):
                x = per[(a, c)][d]; x["built"] += 1
                if st == "graded":
                    x["graded"] += 1; x["stake"] += sk or 0; x["units"] += (pr or 0) * (sk or 0)
                    x["cashed"] += 1 if (pr or 0) > 0 else 0; x["hits"] += h or 0; x["voids"] += v or 0
                    slipseq[(a, c)].append((d, bat, pr or 0))
                elif st == "pending": x["pending"] += 1
                else: x["void_review"] += 1
        for key, days in sorted(per.items()):
            if D not in days and scope == "live": continue
            t = days.get(D, dict(built=0, graded=0, pending=0, void_review=0, cashed=0, hits=0, voids=0, stake=0.0, units=0.0))
            gd = sorted(d for d, x in days.items() if x["graded"] > 0 and d <= D)
            cg = sum(days[d]["graded"] for d in gd); cu = sum(days[d]["units"] for d in gd); cs_ = sum(days[d]["stake"] for d in gd)
            # day-level path: loss streak, drawdown, drought
            eq = peak = maxdd = 0.0; streak = maxstreak = 0; dr = maxdr = 0
            for d in gd:
                u = days[d]["units"]; eq += u
                peak = max(peak, eq); maxdd = max(maxdd, peak - eq)
                streak = streak + 1 if u < 0 else 0; maxstreak = max(maxstreak, streak)
                dr = 0 if u > 0 else dr + 1; maxdr = max(maxdr, dr)
            seq = sorted(slipseq.get(key, []), key=lambda z: (z[0], z[1] or datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)))
            ds = 0
            for _, _, p in reversed(seq):
                if p > 0: break
                ds += 1
            out.append(dict(scope=scope, app=key[0], cset=key[1], built=t["built"], graded=t["graded"], pending=t["pending"], void_review=t["void_review"], cashed=t["cashed"],
                            hits=t["hits"], voids=t["voids"], stake=t["stake"], units=t["units"], roi=(t["units"] / t["stake"]) if t["stake"] else None,
                            cum_graded=cg, cum_units=cu, cum_stake=cs_, running_roi=(cu / cs_) if cs_ else None, days=len(gd), streak=streak, max_streak=maxstreak,
                            peak=peak, dd=peak - eq, max_dd=maxdd, drought_days=dr, drought_slips=ds, max_drought_days=maxdr))
    return out


def health(c, D, live_rows, graded_n, verify_res):
    """PASS/FAIL for day D: returns (status, note)."""
    why = []
    built = [r for r in live_rows if r[0] == D]
    if not built: why.append("no live rows for the day")
    pend = sum(1 for r in built if r[3] == "pending")
    if pend: why.append(f"{pend} live slips still pending")
    if built and graded_n == 0 and not all(r[1] == "betr" for r in built): why.append("no graded live slip")
    if verify_res is None: why.append("verifier not run")
    else:
        fails = [f"{p}.{n}" for p, n, st, t in verify_res if st == "FAIL"]
        if fails: why.append("verifier FAIL: " + ",".join(fails[:6]))
    note = ("; ".join(why)) if why else "all checks passed"
    if verify_res is not None:
        cnt = collections.Counter(st for _, _, st, _ in verify_res); note += f" | verify PASS={cnt['PASS']} WARN={cnt['WARN']} FAIL={cnt['FAIL']} PEND={cnt['PEND']}"
    return ("FAIL" if why else "PASS"), note


COLS = ("report_date,scope,app,cset,built,graded,pending,void_review,slips_cashed,hits_legs,voids_legs,stake_graded,units,roi,cum_graded,cum_units,cum_stake,running_roi,days_graded,"
        "loss_streak,max_loss_streak,peak_units,drawdown_units,max_dd_units,drought_days,drought_slips,max_drought_days,status,note,src")


def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout = 120000")
    if DRY: c.execute("SET default_transaction_read_only = on")
    sel = f"""select fs.game_date, fs.app, fs.cand, fs.status, fs.profit, fs.stake, fs.hits, fs.voids,
        (coalesce(fs.payout_note,'') not like 'BACKFILL/%%' and fs.built_at <= coalesce((select min(g.game_datetime_utc) from nba_calendar.games g where g.game_date=fs.game_date), 'infinity'::timestamptz)) as live, fs.built_at
        from {TBL} fs where fs.game_date >= %s"""
    allrows = c.execute(sel, (LIVE_START,)).fetchall()
    live_days = sorted({r[0] for r in allrows if r[8] and cset_of(r[2]) != "LEGACY"})
    if os.environ.get("DATE"): Ds = [datetime.date.fromisoformat(os.environ["DATE"])]
    else:
        gd = sorted({r[0] for r in allrows if r[8] and r[3] == "graded"})
        if not gd: print("DAILY|no graded live slips yet (LIVE_START %s), nothing to report; live days so far: %s" % (LIVE_START, [str(d) for d in live_days])); Ds = []
        else: Ds = [d for d in live_days if d <= gd[-1]]   # catch-up: every live day up to the latest graded one
    n_ins = 0
    verify_mod = None
    if os.environ.get("VERIFY", "1") != "0" and Ds:
        try:
            import research_extra_verify as V; verify_mod = V
        except Exception as e: print(f"DAILY|verifier import failed: {type(e).__name__}: {str(e)[:120]}")
    for D in Ds:
        if D < LIVE_START: continue
        live_rows = [r for r in allrows if r[8] and r[0] <= D and cset_of(r[2]) != "LEGACY"]
        res = aggregate([(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9]) for r in allrows], D)
        graded_n = sum(1 for r in live_rows if r[0] == D and r[3] == "graded")
        vres = None
        if verify_mod is not None:
            try:
                now = c.execute("select now()").fetchone()[0]
                prof = "v37" if D >= verify_mod.V37_START else "v36"
                ro = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); ro.execute("SET default_transaction_read_only = on")
                vres = verify_mod.run_checks(ro, D, "all", prof, now, skip=("daily_table", "health_rows"))
                if not DRY: verify_mod.write_results(D, vres)
            except Exception as e:
                print(f"DAILY|verifier crashed: {type(e).__name__}: {str(e)[:160]}"); vres = [("meta", "verifier", "FAIL", f"crashed {type(e).__name__}")]
        hs, hn = health(c, D, [(r[0], r[1], r[2], r[3]) for r in live_rows], graded_n, vres)
        print(f"DAILY|report day {D}|rows read {len(allrows)}|HEALTH {hs}|{hn}|{'DRY' if DRY else 'insert-only'}")
        print("scope|app|cset|built|graded|pend|void_rev|cashed|units|roi|cum_n|cum_units|run_roi|streak|dd|max_dd|drought_d|drought_slips|days")
        f = lambda v, p=2: "-" if v is None else f"{v:+.{p}f}"
        for r in res:
            if r["scope"] == "live" or r["cset"] == "ALL":
                print(f"{r['scope']}|{r['app']}|{r['cset']}|{r['built']}|{r['graded']}|{r['pending']}|{r['void_review']}|{r['cashed']}|{f(r['units'])}|{f(r['roi'] and r['roi']*100, 1)}%|{r['cum_graded']}|{f(r['cum_units'])}|{f(r['running_roi'] and r['running_roi']*100, 1)}%|{r['streak']}|{r['dd']:.2f}|{r['max_dd']:.2f}|{r['drought_days']}|{r['drought_slips']}|{r['days']}")
        if DRY: continue
        c.execute("""create table if not exists nba_research.x_extra_daily(ts timestamptz not null default now(), report_date date not null, scope text not null, app text not null, cset text not null,
            built int, graded int, pending int, void_review int, slips_cashed int, hits_legs int, voids_legs int, stake_graded double precision, units double precision, roi double precision,
            cum_graded int, cum_units double precision, cum_stake double precision, running_roi double precision, days_graded int, loss_streak int, max_loss_streak int, peak_units double precision,
            drawdown_units double precision, max_dd_units double precision, drought_days int, drought_slips int, max_drought_days int, status text, note text, src text)""")
        rows_out = [(r["scope"], r["app"], r["cset"], r, None, None) for r in res]
        rows_out.append(("live", "_HEALTH", "_HEALTH", None, hs, hn))
        for scope, app, cs, r, st, note in rows_out:
            last = c.execute("""select graded, pending, units, status from nba_research.x_extra_daily where report_date=%s and scope=%s and app=%s and cset=%s and src=%s order by ts desc limit 1""",
                             (D, scope, app, cs, TBL)).fetchone()
            if r is not None:
                if last and last[0] == r["graded"] and last[1] == r["pending"] and abs((last[2] or 0) - r["units"]) < 1e-9: continue
                vals = (D, scope, app, cs, r["built"], r["graded"], r["pending"], r["void_review"], r["cashed"], r["hits"], r["voids"], r["stake"], r["units"], r["roi"], r["cum_graded"], r["cum_units"],
                        r["cum_stake"], r["running_roi"], r["days"], r["streak"], r["max_streak"], r["peak"], r["dd"], r["max_dd"], r["drought_days"], r["drought_slips"], r["max_drought_days"], None, None, TBL)
            else:
                if last and last[3] == st: continue
                vals = (D, scope, app, cs, None, graded_n, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, st, note[:1500], TBL)
            c.execute(f"insert into nba_research.x_extra_daily({COLS}) values({','.join(['%s'] * 30)})", vals); n_ins += 1
    print(f"DAILY|inserted {n_ins} rows into nba_research.x_extra_daily" if not DRY else "DAILY|DRY: nothing written")


if __name__ == "__main__":
    main()
