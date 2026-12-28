#!/usr/bin/env python3
"""ONE-DISPATCH VERIFIER for the live final slips (round 9, extra-methods agent). READ-ONLY on production tables; writes only
nba_research.x_extra_verify (own table, upsert per (check_date, phase, check)) unless DRY=1. Never prints credentials.
Run:  nba-research-run.yml  script=research_extra_verify.py  env="DATE=2026-12-23 PHASE=all"      (DRY=1 = print only, nothing written)
PHASE=build  (after the builder: rows, once-only insert, timing, hygiene, availability, caps/share, field completeness, adaptive trigger, re-check stamps)
PHASE=grade  (after 15:05Z of DATE+1: grading, independent re-grade of hits/voids, Betr void_review, tracker 15:35, legs refresh 15:25, daily table, health rows)
PHASE=all    (default) both.  Statuses: PASS / FAIL / WARN / PEND (not due yet at now) / INFO.  Exit code 1 if any FAIL (red run).
Profile: dates < 2026-12-23 are checked as v3.6 (the live 12-22 rows), >= 2026-12-23 as v3.7 (SPECS imported from nba/final_slips_build.py).
Env: DATE (default today PT for build, yesterday PT for grade), PHASE, DRY, NOW (ISO ts, simulate the clock), PROFILE=v36|v37 (override).
Prints a PASS/FAIL table at the end: VERIFY|<status>|<check>|<detail>   and   VERIFYSUM|date|phase|PASS=n WARN=n FAIL=n PEND=n.
"""
import os, sys, re, json, datetime, collections, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg

DRY = bool(os.environ.get("DRY"))
PHASE = os.environ.get("PHASE", "all")
RES = []  # (phase, check, status, detail)
B = None
try:
    import final_slips_build as B  # SPECS, PAY, norm, ud_reason, pp_run, pp_kind, shrink_profit (rules are defined there)
except Exception as e:  # reported as a FAIL row below
    B = None; B_ERR = f"{type(e).__name__}: {str(e)[:160]}"

V37_START = datetime.date(2026, 12, 23)
LEG_V36 = {"UD2": (1, 3), "PP5": (1, 3), "UD4": (0, 3), "SL5": (0, 3), "FL5": (0, 3)}  # set -> (min, max) slips under v3.6 (12-22 = UD2 x3 + PP5 x3)
LEGACY_RE = r"^(U4|UV[0-9]+|P2|SL4|FL4|BT4)$"
SIZE_OF = {"S2": 2, "F4": 4, "F5": 5}
UDLIKE = ("underdog",)  # apps whose legs come from the UD board; SL5/FL5 pools are UD legs filtered to the app's own board: checked for Prediction/hidden too
PROPVAL = lambda r: {"points": r[0], "rebounds": r[1], "assists": r[2], "reb_ast": (r[1] or 0) + (r[2] or 0), "oreb": r[3], "threes_made": r[4],
                     "pra": (r[0] or 0) + (r[1] or 0) + (r[2] or 0), "pts_reb": (r[0] or 0) + (r[1] or 0), "pts_ast": (r[0] or 0) + (r[2] or 0),
                     "stocks": (r[5] or 0) + (r[6] or 0), "steals": r[5], "blocks": r[6], "turnovers": r[7]}


def add(phase, name, st, txt):
    RES.append((phase, name, st, txt)); print(f"VERIFY|{st}|{phase}.{name}|{txt}")


def guard(phase, name, fn, c):
    try:
        r = fn(c)
        if r: add(phase, name, *r)
    except Exception as e:
        add(phase, name, "FAIL", f"check crashed: {type(e).__name__}: {str(e)[:200]}")


def specs():
    return {sp["name"]: sp for sp in B.SPECS} if B else {}


def split_cand(cand):
    m = re.match(r"^([A-Z0-9]+?)(?:_(S2|F4|F5))?_([0-9]+)$", cand)
    return (m.group(1), m.group(2), int(m.group(3))) if m else (None, None, None)


def load(c, d):
    """builder-set rows of the slate (legacy U4/UV*/P2/SL4/FL4/BT4 handled separately)."""
    cols = "app,cand,structure,legs,legs_orig,stake,payout_note,board_built_at,built_at,status,hits,voids,profit,graded_at,recheck"
    rows = c.execute(f"select {cols} from nba_score.final_slips where game_date=%s and left(cand,3)<>'X2_' order by app,cand", (d,)).fetchall()
    out = []
    for r in rows:
        x = dict(zip(cols.split(","), r)); x["set"], x["stage"], x["idx"] = split_cand(x["cand"]); out.append(x)
    return out


def first_tip(c, d):
    return c.execute("select min(game_datetime_utc) from nba_calendar.games where game_date=%s", (d,)).fetchone()[0]


# ------------------------------------------------------------------ BUILD PHASE
def b_rows(c, d, S, prof, now):
    sp = specs(); brs = [x for x in S if not re.match(LEGACY_RE, x["cand"])]
    if not brs: return "FAIL", "no builder rows for the slate"
    cnt = collections.Counter(x["set"] for x in brs); bad = []
    if prof == "v37":
        for name, s in sp.items():
            mx = sum(st[1] for st in s["stages"])
            n = cnt.get(name, 0)
            if n > mx: bad.append(f"{name}={n} > max {mx}")
        unknown = [k for k in cnt if k not in sp]
        if unknown: bad.append(f"unknown sets {unknown}")
        prim = {k: cnt.get(k, 0) for k in ("UDBR", "UDHR")}
        txt = ", ".join(f"{k}={cnt.get(k, 0)}/{sum(st[1] for st in s['stages'])}" for k, s in sp.items())
        if bad: return "FAIL", "; ".join(bad) + " | " + txt
        if not all(prim.values()): return "WARN", f"primary set(s) empty {prim} (pool-limited day?) | {txt}"
        return "PASS", txt
    for k, (lo, hi) in LEG_V36.items():
        n = cnt.get(k, 0)
        if n > hi or n < lo: bad.append(f"{k}={n} not in [{lo},{hi}]")
    extra = [k for k in cnt if k not in LEG_V36]
    txt = ", ".join(f"{k}={v}" for k, v in sorted(cnt.items()))
    if extra: bad.append(f"sets outside the v3.6 list {extra}")
    return ("FAIL", "; ".join(bad) + " | " + txt) if bad else ("PASS", txt)


def b_once(c, d, S, prof, now):
    brs = [x for x in S if not re.match(LEGACY_RE, x["cand"])]
    if not brs: return "FAIL", "no rows"
    ts = sorted(x["built_at"] for x in brs)
    span = (ts[-1] - ts[0]).total_seconds()
    dup = [k for k, v in collections.Counter(x["cand"] for x in S).items() if v > 1]
    ad = c.execute("select ts, decision, event, inserted, reason from nba_research.x_extra_adaptive where game_date=%s and not test order by ts", (d,)).fetchall()
    runs = [a for a in ad if a[1] == "run"]
    txt = f"{len(brs)} rows, build span {span:.1f}s ({ts[0]:%H:%M:%S}Z..{ts[-1]:%H:%M:%S}Z), adaptive run decisions={len(runs)}"
    if dup: return "FAIL", f"duplicate (date,cand) {dup} | " + txt
    if span > 120: return "FAIL", f"rows inserted in >1 build (span {span:.0f}s > 120s): double insert / second snapshot | " + txt
    if len(runs) > 1: return "FAIL", f"{len(runs)} non-test adaptive 'run' decisions (builder triggered more than once) | " + txt
    return "PASS", txt


def b_timing(c, d, S, prof, now):
    brs = [x for x in S if not re.match(LEGACY_RE, x["cand"])]
    ft = first_tip(c, d)
    if not brs or ft is None: return "WARN", "no rows / no calendar"
    bf = [x["cand"] for x in brs if str(x["payout_note"] or "").startswith("BACKFILL/")]
    late = [x["cand"] for x in brs if x["built_at"] > ft]
    bb = [x["cand"] for x in brs if x["board_built_at"] and x["board_built_at"] > x["built_at"]]
    first = min(x["built_at"] for x in brs); bt = max(x["board_built_at"] for x in brs)
    ptdate = c.execute("select (%s at time zone 'America/Los_Angeles')::date", (bt,)).fetchone()[0]
    inj = c.execute("select max(snapshot_ts) from nba_daily.injury_report_snapshots where game_date=%s and snapshot_ts<=%s", (d, bt)).fetchone()[0]
    txt = f"first build {first:%H:%M:%S}Z, board {bt:%H:%M}Z (PT date {ptdate}), first tip {ft:%H:%M}Z, lead {(ft-first).total_seconds()/60:.0f} min, newest injury snapshot before board {inj:%H:%M}Z" if inj else "no injury snapshot before board"
    if bf or late: return "WARN", f"NOT LIVE-HONEST: {len(bf)} BACKFILL, {len(late)} built after first tip ({(bf or late)[:3]}) | " + txt
    if bb or ptdate != d or not inj or (bt - inj).total_seconds() > 3 * 3600: return "FAIL", f"board/injury guard violated (board after build={bb[:2]}, ptdate={ptdate}, inj_lag_h={(bt-inj).total_seconds()/3600 if inj else None}) | " + txt
    if (ft - first).total_seconds() < 30 * 60: return "WARN", "built <30 min before first tip | " + txt
    return "PASS", txt


def b_structure(c, d, S, prof, now):
    sp = specs(); bad = []; n = 0
    for x in S:
        if re.match(LEGACY_RE, x["cand"]): continue
        legs = x["legs_orig"] or x["legs"]; n += 1
        size = SIZE_OF.get(x["structure"])
        if len(legs) < 2: bad.append(f"{x['cand']}: single/short slip ({len(legs)} legs)")
        if size and len(legs) != size: bad.append(f"{x['cand']}: {len(legs)} legs vs structure {x['structure']}")
        if x["app"] == "underdog" and x["structure"].startswith("S") and len(legs) > 2: bad.append(f"{x['cand']}: UD Standard/Power with {len(legs)} picks")
        s = sp.get(x["set"]); exp = (s["stake"] if s else None) if prof == "v37" else {"UD2": 0.3, "PP5": 0.4}.get(x["set"])   # v3.6 stakes (12-22 rows); v3.7 stakes = SPECS on main (PP5 0.4 -> 0.1 from 12-23)
        if exp is not None and abs((x["stake"] or 0) - exp) > 1e-9: bad.append(f"{x['cand']}: stake {x['stake']} vs expected {exp} ({prof})")
        if s is not None and prof == "v37" and x["app"] != s["app"]: bad.append(f"{x['cand']}: app {x['app']} vs spec {s['app']}")
    return ("FAIL", "; ".join(bad[:6])) if bad else ("PASS", f"{n} slips: leg counts match structure, no single-leg, UD Standard <=2, stakes/apps match specs")


def b_fields(c, d, S, prof, now):
    miss = collections.Counter(); noev = 0; nl = 0
    for x in S:
        if re.match(LEGACY_RE, x["cand"]): continue
        for l in x["legs"]:
            nl += 1
            for k in ("player", "tier", "factor", "line_type", "pid", "side", "prop", "line"):
                if l.get(k) in (None, ""): miss[k] += 1
            if "event_id" not in l: miss["event_id_key"] += 1
            elif not l["event_id"]: noev += 1
    if miss: return "FAIL", f"legs missing fields {dict(miss)} of {nl}"
    return "PASS", f"{nl} legs all carry player/tier/factor/line_type/pid/side/prop/line; event_id present on {nl-noev}/{nl}"


def b_ud_clean(c, d, S, prof, now):
    """no Prediction / hidden UD leg (latest ud_line_flags row per (player, market, line) as of build time)."""
    bad = []; unver = 0; n = 0
    for x in S:
        if re.match(LEGACY_RE, x["cand"]): continue
        if x["app"] not in ("underdog", "sleeper", "fliff"): continue
        for l in x["legs"]:
            n += 1
            bm = B.PROP2MKT.get(l["prop"]) if B else None
            if bm is None: unver += 1; continue
            r = c.execute("""select bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from nba_market.ud_line_flags f
                where f.game_date=%s and f.base_market=%s and round(f.line::numeric,2)=round(%s::numeric,2) and f.fetched_at=(select max(fetched_at) from nba_market.ud_line_flags g
                where g.game_date=f.game_date and g.player=f.player and g.base_market=f.base_market and g.line=f.line and g.fetched_at<=%s + interval '10 minutes')
                and lower(regexp_replace(f.player,'[^a-zA-Z0-9]','','g'))=lower(regexp_replace(%s,'[^a-zA-Z0-9]','','g'))""",
                          (d, bm, l["line"], x["built_at"], l.get("player") or "")).fetchone()
            if r is None or r[0] is None: unver += 1; continue
            if r[0] or r[1]: bad.append(f"{x['cand']}: {l.get('player')} {l['prop']} {l['side']} {l['line']} ({'prediction' if r[0] else 'hidden'})")
    if bad: return "FAIL", f"{len(bad)} Prediction/hidden UD legs: {bad[:3]}"
    return "PASS", f"0 Prediction/hidden among {n} UD-sourced legs ({unver} legs unverifiable: no flag row / no market map; informational)"


def b_pp_clean(c, d, S, prof, now):
    """PP legs: regular line_type and 'standard' (no goblin/demon/moved) in the newest pp_board_row run at or before the board build."""
    bad = []; n = 0; run = None
    for x in S:
        if x["app"] != "prizepicks" or re.match(LEGACY_RE, x["cand"]): continue
        ppr, run = B.pp_run(c, x["board_built_at"])
        for l in (x["legs_orig"] or x["legs"]):
            n += 1
            lt = l.get("line_type") or l.get("lt")
            k = B.pp_kind(ppr, l.get("player"), l["prop"], l["line"]) if ppr else "no_pp_board"
            if lt != "regular" or k != "standard": bad.append(f"{x['cand']}: {l.get('player')} {l['prop']} {l['line']} lt={lt} pp={k}")
    for x in S:   # swapped-in legs after re-check are judged by line_type only (their line was verified by the re-check as of its own time)
        if x["app"] == "prizepicks" and x["legs_orig"]:
            for l in x["legs"]:
                if (l.get("line_type") or l.get("lt")) != "regular": bad.append(f"{x['cand']}: swapped leg line_type {l.get('line_type')}")
    if n == 0: return "INFO", "no PrizePicks slips"
    return ("FAIL", f"{len(bad)} goblin/demon/non-regular PP legs: {bad[:3]}") if bad else ("PASS", f"{n} PP legs standard+regular in run {run}")


def b_avail(c, d, S, prof, now):
    """no Out/Doubtful leg per x_online_avail as of build time (veto_class=veto or status Out/Doubtful); counts of the veto layer."""
    vet = {}
    for nn, pn, st, vc, ts in c.execute("""select distinct on (norm_name) norm_name, player_name, status, veto_class, asof_ts from nba_research.x_online_avail
            where game_date=%s order by norm_name, asof_ts desc""", (d,)).fetchall():
        if vc == "veto" or str(st or "").strip().lower() in ("out", "doubtful"): vet[B.norm(pn or nn)] = (st, ts); vet[B.norm(nn)] = (st, ts)
    brs = [x for x in S if not re.match(LEGACY_RE, x["cand"])]
    if not brs: return "WARN", "no rows"
    bt = min(x["built_at"] for x in brs)
    asof_ok = {k: v for k, v in vet.items() if v[1] <= bt + datetime.timedelta(minutes=2)}
    viol = []; late = []
    for x in brs:
        for l in (x["legs_orig"] or x["legs"]):
            k = B.norm(l.get("player"))
            if k in asof_ok: viol.append(f"{x['cand']}: {l.get('player')} {asof_ok[k][0]}")
        for l in x["legs"]:
            k = B.norm(l.get("player"))
            if k in vet and k not in asof_ok: late.append(f"{x['cand']}:{l.get('player')}({vet[k][0]}@{vet[k][1]:%H:%M}Z)")
    nplayers = len({v for v in (B.norm(n) for n in vet)}) // 1
    board = {}
    for app, pid in c.execute("select app, replace(player_id,'nba_','') from nba_score.board_roi where game_date=%s", (d,)).fetchall(): board.setdefault(app, set()).add(pid)
    names = B.names_map(c); aff = {a: sum(1 for p in pids if B.norm(names.get(p)) in asof_ok) for a, pids in board.items()}
    txt = f"veto players as of build={len({k for k in asof_ok})//2 or len(asof_ok)} (keys={len(asof_ok)}), latest-overall keys={len(vet)}; board players affected per app {aff}"
    if viol: return "FAIL", f"{len(viol)} build-time legs on Out/Doubtful players {viol[:3]} | " + txt
    if not asof_ok: return "WARN", "veto table has no Out/Doubtful players as of build time (layer idle or table empty) | " + txt
    if late: return "WARN", f"{len(late)} current legs became Out/Doubtful AFTER build (re-check should swap) {late[:3]} | " + txt
    return "PASS", "no leg on an Out/Doubtful player | " + txt


def b_caps(c, d, S, prof, now):
    """duplicate player/team inside a slip; share<=1 with every earlier slip in the chain; chain caps player/leg/game per SPECS."""
    sp = specs(); bad = []
    by = collections.defaultdict(list)
    for x in S:
        if re.match(LEGACY_RE, x["cand"]): continue
        legs = x["legs_orig"] or x["legs"]
        pids = [l["pid"] for l in legs]; teams = [l.get("team") for l in legs]
        if len(set(pids)) != len(pids): bad.append(f"{x['cand']}: duplicate player in slip")
        if len(set(teams)) != len(teams): bad.append(f"{x['cand']}: duplicate team in slip")
        by[x["set"]].append((x["cand"], legs))
    def chain(name):
        s = sp.get(name); out = []
        if s:
            for p in s["prior"]: out += chain(p)
        return out + by.get(name, [])
    for name in by:
        s = sp.get(name); L = chain(name) if (s and prof == "v37") else by[name]
        if prof == "v36":   # builder v3.6: cap 2 per player per day and share<=1 across ALL slips of the same app
            app = next(x["app"] for x in S if x["set"] == name); L = [(x["cand"], x["legs_orig"] or x["legs"]) for x in S if x["app"] == app and not re.match(LEGACY_RE, x["cand"])]
            pc6 = collections.Counter(l["pid"] for _, legs in L for l in legs)
            for p, n in pc6.items():
                if n > 2: bad.append(f"{app}: player {p} in {n} slips (v3.6 cap 2)")
        for (a, la), (b, lb) in itertools.combinations(L, 2):
            sh = {l["pid"] for l in la} & {l["pid"] for l in lb}
            if len(sh) > 1: bad.append(f"{a}/{b} share {len(sh)} players")
        if s and prof == "v37":
            pcap, lcap, gcap = s["caps"]
            pc = collections.Counter(l["pid"] for _, legs in L for l in legs)
            lc = collections.Counter((l["pid"], l["prop"], l["side"]) for _, legs in L for l in legs)
            gc = collections.Counter(g for _, legs in L for g in {l.get("event_id") or l.get("game") for l in legs if (l.get("event_id") or l.get("game"))})
            for p, n in pc.items():
                if n > pcap: bad.append(f"{name} chain: player {p} in {n} slips (cap {pcap})")
            for k, n in lc.items():
                if lcap < 99 and n > lcap: bad.append(f"{name} chain: leg {k} in {n} slips (cap {lcap})")
            for g, n in gc.items():
                if gcap < 99 and n > gcap: bad.append(f"{name} chain: game {g} touched by {n} slips (cap {gcap})")
    allp = collections.Counter(l["pid"] for x in S if not re.match(LEGACY_RE, x["cand"]) for l in x["legs"])
    top = allp.most_common(1)
    inf = f"; max cross-set exposure: player {top[0][0]} in {top[0][1]} slips (informational)" if top else ""
    bad = list(dict.fromkeys(bad))
    return ("FAIL", "; ".join(bad[:6])) if bad else ("PASS", "no duplicate player/team, share<=1 inside each chain, chain caps respected" + inf)


def b_trigger(c, d, S, prof, now):
    brs = [x for x in S if not re.match(LEGACY_RE, x["cand"])]
    if not brs: return "WARN", "no rows"
    p3 = c.execute("select status, source, claimed_at, finished_at from nba_control.pipeline_runs where pipeline='P3' and run_key=%s order by claimed_at desc limit 1", (d,)).fetchone()
    ad = c.execute("select ts, decision, event, mins_to_tip, inserted, reason from nba_research.x_extra_adaptive where game_date=%s and not test order by ts", (d,)).fetchall()
    first = min(x["built_at"] for x in brs)
    path = "adaptive workflow_run" if any(a[1] == "run" and a[2] == "workflow_run" for a in ad) else ("22:20Z cron/dispatch (no adaptive run row)" if not any(a[1] == "run" for a in ad) else "adaptive via " + ",".join(a[2] for a in ad if a[1] == "run"))
    txt = f"trigger path: {path}; first build {first:%H:%M:%S}Z"
    if p3 and p3[3]: txt += f"; P3 {p3[0]} finished {p3[3]:%H:%M:%S}Z -> build +{(first-p3[3]).total_seconds()/60:.1f} min"
    if ad: txt += "; adaptive log: " + " | ".join(f"{a[0]:%H:%M}Z {a[1]} ({a[2]}) {a[5][:60]}" for a in ad[:4])
    if any(a[1] == "run" and a[4] is not None and a[4] != len([x for x in brs]) for a in ad): return "WARN", "adaptive inserted count differs from row count | " + txt
    return "PASS", txt


def b_recheck(c, d, S, prof, now):
    ft = first_tip(c, d); brs = [x for x in S if not re.match(LEGACY_RE, x["cand"]) and x["status"] == "pending" or (not re.match(LEGACY_RE, x["cand"]))]
    if ft is None or not brs: return "WARN", "no tip/rows"
    miss = []; got = collections.Counter(); due_all = []
    for T in (120, 60, 30):
        due = ft - datetime.timedelta(minutes=T)
        for x in brs:
            if x["built_at"] > due: continue          # slip did not exist at that time: stage not applicable
            if now < due + datetime.timedelta(minutes=10): continue
            have = {r.get("T") for r in (x["recheck"] or [])}
            if T in have: got[T] += 1
            else: miss.append((T, x["cand"]))
        if now >= due + datetime.timedelta(minutes=10): due_all.append(T)
    sw = sum(len(r.get("changes") or []) for x in brs for r in (x["recheck"] or []))
    stamps = sorted({(r.get("T"), r.get("ts", "")[:16]) for x in brs for r in (x["recheck"] or [])})
    txt = f"stages due by now {due_all}, stamped {dict(got)}, swaps total {sw}, stamp times {stamps[:6]}"
    if not due_all: return "PEND", "no re-check stage due yet | " + txt
    if not got and not miss: return "INFO", "stages due but no slip existed before them (built later): not applicable | " + txt
    if miss:
        byT = collections.Counter(t for t, _ in miss)
        return "WARN", f"missing re-check stamps {dict(byT)} (cron late/dropped; dispatch RECHECK_T=<T> manually before tip) | " + txt
    return "PASS", txt


def b_legfields_after_recheck(c, d, S, prof, now):
    miss = [(x["cand"], i) for x in S for i, l in enumerate(x["legs"]) if x["legs_orig"] and any(l.get(k) in (None, "") for k in ("player", "tier", "line_type"))]
    sw = sum(1 for x in S if x["legs_orig"])
    return ("FAIL", f"swapped legs missing fields {miss[:4]}") if miss else ("PASS", f"{sw} slips carry swaps; swapped legs complete")


# ------------------------------------------------------------------ GRADE PHASE
def g_status(c, d, S, prof, now):
    brs = [x for x in S if not re.match(LEGACY_RE, x["cand"])]
    if not brs: return "WARN", "no rows"
    due = datetime.datetime.combine(d + datetime.timedelta(days=1), datetime.time(15, 5), tzinfo=datetime.timezone.utc)
    st = collections.Counter((x["app"] == "betr", x["status"]) for x in brs)
    pend = [x["cand"] for x in brs if x["status"] == "pending"]
    betr_bad = [x["cand"] for x in brs if x["app"] == "betr" and (x["status"] != "void_review" or x["profit"] is not None)]
    txt = f"status counts { {('betr' if k[0] else 'other', k[1]): v for k, v in st.items()} }"
    if pend and now < due + datetime.timedelta(minutes=30): return "PEND", f"{len(pend)} pending, grade slot {due:%H:%MZ} (+30 min) not reached | " + txt
    if pend: return "FAIL", f"{len(pend)} slips still pending after the grade slot: {pend[:4]} | " + txt
    if betr_bad: return "FAIL", f"Betr must be void_review with NULL profit: {betr_bad} | " + txt
    nvr = [x["cand"] for x in brs if x["status"] == "void_review" and x["app"] != "betr"]
    return ("WARN", f"non-Betr void_review (unsupported prop?) {nvr[:4]} | " + txt) if nvr else ("PASS", txt)


def g_regrade(c, d, S, prof, now):
    """independent re-grade of hits/voids from nba_stats.player_game_log (min<=0 or missing row = void, push = void) and profit via the builder's payout tables."""
    done = [x for x in S if x["status"] == "graded" and not re.match(LEGACY_RE, x["cand"]) and x["app"] != "betr"]
    if not done: return "PEND", "no graded builder slips yet"
    bad = []; n = 0
    for x in done:
        legs = x["legs"]; hits = voids = 0; mm = mmw = 1.0
        for l in legs:
            r = c.execute("select pts,reb,ast,oreb,fg3m,stl,blk,tov,min from nba_stats.player_game_log where replace(player_id,'nba_','')=%s and game_date=%s", (l["pid"], d)).fetchone()
            if r is None or r[8] is None or float(r[8]) <= 0: voids += 1; continue
            v = PROPVAL(r)[l["prop"]] if l["prop"] in PROPVAL(r) else None
            if v is None: bad.append(f"{x['cand']}: unsupported prop {l['prop']}"); break
            if float(v) == float(l["line"]): voids += 1; continue
            win = v > l["line"] if l["side"] == "Over" else v < l["line"]
            m = (l["mult"] / 1.7857) if (x["app"] == "underdog" and l.get("mult")) else 1.0
            mm *= m
            if win: hits += 1; mmw *= m
        n += 1
        if (hits, voids) != (x["hits"], x["voids"]): bad.append(f"{x['cand']}: stored hits/voids {x['hits']}/{x['voids']} vs recomputed {hits}/{voids}")
        elif B:
            p = B.shrink_profit(x["app"], len(legs), len(legs) - voids, hits, mm, mmw)
            if x["profit"] is None or abs(p - x["profit"]) > 1e-6: bad.append(f"{x['cand']}: profit {x['profit']} vs recomputed {p:.4f}")
        if voids >= len(legs) and x["status"] == "graded": bad.append(f"{x['cand']}: all legs void but graded (game log missing at grade time?)")
    return ("FAIL", f"{len(bad)} grading mismatches: {bad[:4]}") if bad else ("PASS", f"{n} graded slips re-graded independently: hits/voids/profit identical")


def g_gamelog(c, d, S, prof, now):
    g = c.execute("select count(*) from nba_calendar.games where game_date=%s", (d,)).fetchone()[0]
    t = c.execute("select count(distinct team_id), count(*) from nba_stats.player_game_log where game_date=%s", (d,)).fetchone()
    if g == 0: return "INFO", "no games"
    lt = c.execute("select max(game_datetime_utc) from nba_calendar.games where game_date=%s", (d,)).fetchone()[0]
    if lt and now < lt + datetime.timedelta(hours=4) and t[0] < 2 * g: return "PEND", f"games not finished yet (last tip {lt:%m-%d %H:%MZ}); log {t[0]} teams"
    return ("FAIL", f"game log incomplete: {t[0]} teams for {g} games") if t[0] < 2 * g else ("PASS", f"{t[0]} teams / {t[1]} rows for {g} games")


def g_legs_refresh(c, d, S, prof, now):
    due = datetime.datetime.combine(d + datetime.timedelta(days=1), datetime.time(15, 25), tzinfo=datetime.timezone.utc)
    n, mx = c.execute("select count(*), max(graded_at) from nba_research.legs_graded_live where game_date=%s", (d,)).fetchone()
    lt = c.execute("select max(game_datetime_utc) from nba_calendar.games where game_date=%s", (d,)).fetchone()[0]
    if now < due and not n: return "PEND", f"15:25Z legs refresh not due ({due:%m-%d %H:%MZ})"
    if not n: return "FAIL", "legs_graded_live has no rows for the date after the 15:25Z slot"
    if lt and mx and mx < lt: return "FAIL", f"legs_graded_live graded_at {mx:%m-%d %H:%MZ} predates last tip {lt:%H:%MZ}"
    return "PASS", f"{n} live legs graded, last graded_at {mx:%m-%d %H:%MZ}"


def g_tracker(c, d, S, prof, now):
    due = datetime.datetime.combine(d + datetime.timedelta(days=1), datetime.time(15, 35), tzinfo=datetime.timezone.utc)
    gts = [x["graded_at"] for x in S if x["graded_at"]]
    r = c.execute("select max(computed_at), count(*) from nba_research.x_tracker").fetchone()
    if not r[0]: return ("PEND" if now < due else "FAIL"), "x_tracker empty"
    if gts and r[0] < max(gts): return ("PEND" if now < due + datetime.timedelta(minutes=30) else "FAIL"), f"x_tracker computed {r[0]:%m-%d %H:%MZ} BEFORE the grade {max(gts):%m-%d %H:%MZ}: tracker ran before grading (cron order)"
    return "PASS", f"x_tracker computed {r[0]:%m-%d %H:%MZ} after grade {max(gts):%m-%d %H:%MZ}" if gts else f"x_tracker {r[0]:%m-%d %H:%MZ}"


def g_daily(c, d, S, prof, now):
    due = datetime.datetime.combine(d + datetime.timedelta(days=1), datetime.time(15, 35), tzinfo=datetime.timezone.utc)
    if not c.execute("select to_regclass('nba_research.x_extra_daily')").fetchone()[0]: return ("PEND" if now < due + datetime.timedelta(minutes=30) else "FAIL"), "x_extra_daily does not exist yet"
    n = c.execute("select count(*) from nba_research.x_extra_daily where report_date=%s and scope='live'", (d,)).fetchone()[0]
    h = c.execute("select max(ts) from nba_research.x_extra_daily where report_date=%s and app='_HEALTH'", (d,)).fetchone()[0] if c.execute("select count(*) from information_schema.columns where table_schema='nba_research' and table_name='x_extra_daily' and column_name='cset'").fetchone()[0] else None
    if not n: return ("PEND" if now < due + datetime.timedelta(minutes=30) else "FAIL"), f"no live-scope x_extra_daily rows for {d}"
    return ("PASS" if h else "WARN"), f"{n} live rows for {d}; health row {'present' if h else 'missing (daily v2 not deployed)'}"


def g_health(c, d, S, prof, now):
    if not c.execute("select to_regclass('nba_research.x_extra_health')").fetchone()[0]: return "WARN", "x_extra_health table not created yet (health crons never ran non-DRY)"
    rows = c.execute("select check_date, mode, status, n_fail, n_warn, ts from nba_research.x_extra_health where (check_date=%s and mode='evening') or (check_date=%s and mode='morning')", (d, d + datetime.timedelta(days=1))).fetchall()
    if not rows: return "WARN", f"no health rows for evening {d} / morning {d+datetime.timedelta(days=1)}"
    txt = "; ".join(f"{r[0]} {r[1]}={r[2]} (f={r[3]},w={r[4]}) at {r[5]:%m-%d %H:%MZ}" for r in rows)
    return ("FAIL" if any(r[2] == "FAIL" for r in rows) else ("PASS" if len(rows) == 2 else "WARN")), txt


def run_checks(c, d, phase, prof, now, skip=()):
    """returns RES (also printed). skip = check names not to run (used by the daily table, which cannot verify itself)."""
    RES.clear()
    if B is None:
        add("meta", "builder_import", "FAIL", B_ERR)
    else:
        v = (B.__doc__ or "").split("\n")[0][:70]; add("meta", "builder_version", "INFO" if (prof == "v36" or "v3.7" in v) else "FAIL", f"{v} (profile {prof}; v3.6 rows were written by builder v3.6 before the 12-23 switch)")
    S = load(c, d)
    bchecks = [("rows", b_rows), ("once_only", b_once), ("timing_live", b_timing), ("structure", b_structure), ("leg_fields", b_fields), ("no_prediction_hidden_ud", b_ud_clean),
               ("no_pp_goblin_demon", b_pp_clean), ("availability", b_avail), ("caps_share", b_caps), ("trigger_path", b_trigger), ("recheck_stamps", b_recheck), ("swapped_legs", b_legfields_after_recheck)]
    gchecks = [("status_betr", g_status), ("regrade", g_regrade), ("gamelog", g_gamelog), ("legs_refresh_1525", g_legs_refresh), ("tracker_1535", g_tracker), ("daily_table", g_daily), ("health_rows", g_health)]
    if B:
        if phase in ("build", "all"):
            for n, f in bchecks:
                if n not in skip: guard("build", n, lambda cc, f=f: f(cc, d, S, prof, now), c)
        if phase in ("grade", "all"):
            for n, f in gchecks:
                if n not in skip: guard("grade", n, lambda cc, f=f: f(cc, d, S, prof, now), c)
    return list(RES)


def write_results(d, res):
    w = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    w.execute("""create table if not exists nba_research.x_extra_verify(check_date date not null, phase text not null, check_name text not null, status text, detail text,
        ts timestamptz default now(), primary key (check_date, phase, check_name))""")
    for p, n, st, t in res:
        w.execute("""insert into nba_research.x_extra_verify(check_date,phase,check_name,status,detail) values(%s,%s,%s,%s,%s)
            on conflict (check_date,phase,check_name) do update set status=excluded.status, detail=excluded.detail, ts=now()""", (d, p, n, st, t[:1500]))


def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout = 120000"); c.execute("SET default_transaction_read_only = on")
    now = datetime.datetime.fromisoformat(os.environ["NOW"].replace("Z", "+00:00")) if os.environ.get("NOW") else c.execute("select now()").fetchone()[0]
    today = c.execute("select (%s at time zone 'America/Los_Angeles')::date", (now,)).fetchone()[0]
    d = datetime.date.fromisoformat(os.environ["DATE"]) if os.environ.get("DATE") else (today if PHASE != "grade" else today - datetime.timedelta(days=1))
    prof = os.environ.get("PROFILE") or ("v37" if d >= V37_START else "v36")
    print(f"VERIFY|INFO|header|date={d} phase={PHASE} profile={prof} now={now:%Y-%m-%d %H:%M:%S}Z today_pt={today} builder_import={'ok' if B else 'FAILED ' + B_ERR}")
    res = run_checks(c, d, PHASE, prof, now)
    cnt = collections.Counter(r[2] for r in res)
    print("\nVERIFY TABLE")
    for p, n, st, t in res: print(f"| {st:4} | {p}.{n:24} | {t[:150]}")
    print(f"VERIFYSUM|{d}|{PHASE}|PASS={cnt['PASS']} WARN={cnt['WARN']} FAIL={cnt['FAIL']} PEND={cnt['PEND']} INFO={cnt['INFO']}")
    if not DRY: write_results(d, res)
    sys.exit(1 if cnt["FAIL"] else 0)


if __name__ == "__main__":
    main()
