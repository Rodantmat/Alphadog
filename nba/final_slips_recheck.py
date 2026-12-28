"""FINAL SLIPS LATE RE-CHECK v2 (additive; spec: nba/research/AGENT_EXTRA_LOG.md rounds 3-5).
Writes ONLY nba_score.final_slips (columns legs, +legs_orig jsonb, +recheck jsonb). Sets/qualify()/board_legs() are IMPORTED from
final_slips_build.py (read-only import: no side effects) so the pool always matches the live builder version.
Source of status: nba_daily.injury_report_snapshots (latest snapshot <= ASOF per player-name key), joined by name to nba_ref.players.
Env: RECHECK_T=120|60|30 (manual mode)  DATE=YYYY-MM-DD  DRY=1 (print only)  ASOF=ISO ts (replay)  ANYSTATUS=1 (DRY only)  ALLCANDS=1 (flag-only for non-builder cands)
     AUTO=1 (scheduled mode): for every pending slate date, compute each slip's first tip (min tip of the games of its legs, nba_calendar.games),
        mins = tip - now; T label = 120 if 75<=mins<=150, 60 if 45<=mins<75, 30 if 8<=mins<45, else NO-OP (not yet / too late to act).
        A slip is processed once per label (recheck log has an entry with the same T -> skipped), so late cron firings and double firings are safe.
     NOW=ISO ts (AUTO replay clock)   TBL=nba_research.x_final_slips_test (test table; default nba_score.final_slips)   FORCEOUT=pid,pid (test hook; DRY or test table only)
     TRACKER=1 -> exit immediately (the tracker step of the workflow runs instead)
Rule: flag OUT if status in (Out, Doubtful). Questionable: T=120 info only; T=60 replace only if a non-Q candidate within .01 hre exists (Q keep otherwise); T=30 keep.
Replacement = next leg of the same qualified pool (builder sort key, hre, pid) with distinct player/team in slip, player cap 2 per app/day,
<=1 shared player with the other slips of that app, replacement not itself Out/Doubtful, current board line/mult.
No replacement -> leg kept with void_risk flag (grade() shrinks the structure). Never deletes rows; legs_orig written once (first change only)."""
import os, sys, json, re, collections, datetime, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg
import final_slips_build as B   # read-only import (main-guarded)

PROD = "nba_score.final_slips"
TBL = os.environ.get("TBL", PROD)
assert TBL in (PROD, "nba_research.x_final_slips_test"), "TBL not allowed"
TEST = TBL != PROD
DRY = bool(os.environ.get("DRY"))
AUTO = bool(os.environ.get("AUTO"))
T_MANUAL = int(os.environ.get("RECHECK_T", "60"))
def _sets():  # r7: builder v3.7 SPECS (stages) -> flat cand-set map; keys = cand prefix (single stage 'PP5', multi stage 'UDBR_S2' / 'UDBR_F4'); legacy B.SETS if present
    if hasattr(B, "SETS"):
        return {s[0]: dict(app=s[1], src=s[2], lts=s[3], T=s[4], RK=s[5], size=s[6], skey=s[8] if len(s) > 8 else "sr", veto=True, props=None) for s in B.SETS}
    out = {}
    for sp in B.SPECS:
        if (sp.get("gate") or {}).get("apply") or sp.get("tdepth"): continue   # v3.8: gated / depth-aware shadow sets cannot be re-pooled by this shim (a swap would bypass the frozen gate / T rule): report-only
        multi = len(sp["stages"]) > 1
        for size, ns, T, RK, key in sp["stages"]:
            k = f"{sp['name']}_{B.PAY[(sp['app'], size)][0]}{size}" if multi else sp["name"]
            out[k] = dict(app=sp["app"], src=sp["src"], lts=sp["lts"], T=T, RK=RK, size=size, skey=key if key in ("sr", "hre", "ev") else "sr", veto=sp["veto"], props=sp.get("props"))
    return out
SETS = _sets()
CAP, SHARE = B.CAP, B.SHARE
OUTS = {"out", "doubtful"}


def key(s): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").lower())


def label_for(mins):
    """T label for a slip whose first tip is `mins` minutes away; None = no-op."""
    if mins is None or mins < 8 or mins > 150: return None
    return 120 if mins >= 75 else (60 if mins >= 45 else 30)


def pool(conn, d, name, names=None, ppr=None, flags=None):
    c = SETS[name]
    keep = None
    if c["src"] == "underdog" and flags is not None:  # r7: builder HYGIENE 1 - no Prediction / hidden UD leg as a swap substitute (unverifiable legs kept, as in the builder)
        keep = lambda pid, prop, line: not B.ud_reason(flags, names.get(pid), prop, line)
    qb = B.qualify_full(conn, c["src"], c["lts"], c["T"], c["RK"], c.get("veto", True))[0]
    if c.get("props"): qb = {b: r for b, r in qb.items() if b[1] in c["props"]}
    by = B.board_legs(conn, d, c["src"], c["lts"], keep); cands = []
    for b, L in by.items():
        if b in qb: cands += L[:qb[b]]
    if c["app"] == "prizepicks":  # r7: builder HYGIENE 4 - regular AND standard on PrizePicks' own board; never a goblin/demon substitute (fail closed when no PP board)
        cands = [x for x in cands if x["lt"] == "regular" and ppr and B.pp_kind(ppr, names.get(x["pid"]), x["prop"], x["line"]) == "standard"]
    if c["app"] != c["src"]:
        ab = B.board_legs(conn, d, c["app"], c["lts"]); own = {(x["pid"], x["prop"], x["side"]): x for L in ab.values() for x in L}
        cands = [dict(x, line=own[(x["pid"], x["prop"], x["side"])]["line"], mult=None, factor=own[(x["pid"], x["prop"], x["side"])]["factor"],
                      lt=own[(x["pid"], x["prop"], x["side"])]["lt"]) for x in cands if (x["pid"], x["prop"], x["side"]) in own]
    cands.sort(key=lambda x: (-x[c["skey"]], -x["hre"], x["pid"]))
    return cands


def tips_for(conn, d):
    """team_id -> game tip (UTC datetime) and the slate's first tip."""
    t = {}
    for h, a, ts in conn.execute("select home_team_id, away_team_id, game_datetime_utc from nba_calendar.games where game_date=%s and game_datetime_utc is not null", (d,)):
        t[h] = ts; t[a] = ts
    return t, (min(t.values()) if t else None)


def injury_status(conn, d, asof):
    """pid -> latest report status <= asof (same source and name matching as below), for the X2 branch."""
    snap = {}
    for pn, st, ts in conn.execute("""select distinct on (player_name) player_name, status, snapshot_ts from nba_daily.injury_report_snapshots
        where game_date=%s and snapshot_ts<=%s and status<>'NOT_YET_SUBMITTED' order by player_name, snapshot_ts desc""", (d, asof)):
        if "," in pn: last, first = pn.split(",", 1)
        else: first, last = pn.rsplit(" ", 1) if " " in pn else ("", pn)
        snap[key(last) + key(first)] = st
    plr = {pid: (key(ln) + key(fn), key(fn) + key(ln))
           for pid, fn, ln in conn.execute("select replace(player_id,'nba_',''), first_name, last_name from nba_ref.players")}
    force = set(filter(None, os.environ.get("FORCEOUT", "").split(",")))

    def status(pid):
        if pid in force and (DRY or TEST): return "Out"
        return next((snap[k] for k in plr.get(pid, ()) if k in snap), None)
    return status


def process_date(conn, d, asof, now, Tfor):
    """Tfor(slip dict) -> T label or None. Returns (n_processed, n_changed)."""
    if not DRY:
        conn.execute(f"ALTER TABLE {TBL} ADD COLUMN IF NOT EXISTS legs_orig jsonb")
        conn.execute(f"ALTER TABLE {TBL} ADD COLUMN IF NOT EXISTS recheck jsonb")
        sel_cols = "legs_orig, recheck"
    else:
        have = {r[0] for r in conn.execute("select column_name from information_schema.columns where table_schema=%s and table_name=%s", tuple(TBL.split(".")))}
        sel_cols = ("legs_orig" if "legs_orig" in have else "null") + ", " + ("recheck" if "recheck" in have else "null")
    stw = "" if (os.environ.get("ANYSTATUS") and DRY) else "and status='pending'"
    rows = conn.execute(f"select app, cand, structure, legs, {sel_cols} from {TBL} where game_date=%s {stw} order by app, cand", (d,)).fetchall()
    allc = bool(os.environ.get("ALLCANDS"))
    if any(r[1].startswith("X2_") for r in rows):          # X2_ rows follow their own plan (x2_fallback.py); every other row: unchanged
        rows = [r for r in rows if not r[1].startswith("X2_")]
        try:
            import x2_fallback
            x2_fallback.process(conn, TBL, d, asof, now, Tfor, injury_status(conn, d, asof), DRY)
        except Exception as e:  # noqa: BLE001 - the X2 branch must never stop the other rows
            print(f"::warning::X2 recheck of {d} failed: {type(e).__name__}: {e}"[:400])
    slips = [dict(app=a, cand=c, st=s, legs=l, orig=json.loads(json.dumps(l)), lo=lo, rc=rc if isinstance(rc, list) else [], set=re.sub(r"_\d+$", "", c)) for a, c, s, l, lo, rc in rows]
    slips = [s for s in slips if allc or s["set"] in SETS]
    for s in slips: s["T"] = Tfor(s)
    todo = [s for s in slips if s["T"] is not None]
    print(f"RECHECK|{d}|asof={asof}|dry={int(DRY)}|slips={len(slips)}|to_process={len(todo)}|T={sorted({s['T'] for s in todo})}")
    if not todo: return 0, 0
    snap = {}
    for pn, st, ts in conn.execute("""select distinct on (player_name) player_name, status, snapshot_ts from nba_daily.injury_report_snapshots
        where game_date=%s and snapshot_ts<=%s and status<>'NOT_YET_SUBMITTED' order by player_name, snapshot_ts desc""", (d, asof)):
        if "," in pn: last, first = pn.split(",", 1)
        else: first, last = pn.rsplit(" ", 1) if " " in pn else ("", pn)
        snap[key(last) + key(first)] = (st, pn)
    plr = {}
    for pid, fn, ln in conn.execute("select replace(player_id,'nba_',''), first_name, last_name from nba_ref.players"): plr.setdefault(pid, (key(ln) + key(fn), key(fn) + key(ln)))
    matched = set()
    force = set(filter(None, os.environ.get("FORCEOUT", "").split(",")))
    def status(pid):
        if pid in force and (DRY or TEST): return "Out"
        k = plr.get(pid)
        if not k: return None
        for kk in k:
            if kk in snap: matched.add(kk); return snap[kk][0]
        return None
    pools = {}; ctx = {}; team = B.team_map(conn, d)
    by_app = collections.defaultdict(list)
    for s in slips: by_app[s["app"]].append(s)
    nchg = nflag = nq = nproc = 0
    for app, SL in by_app.items():
        cap = collections.Counter(L["pid"] for s in SL for L in s["legs"])
        for s in SL:
            if s["T"] is None: continue
            T = s["T"]; nproc += 1
            if s["set"] not in SETS:  # non-builder cand: report only
                for i, L in enumerate(s["legs"]):
                    stl = (status(L["pid"]) or "").lower()
                    if stl in OUTS: nflag += 1; print(f"RECHECK|{d}|{s['cand']}|leg{i}|{L['pid']}|status={stl}|FLAG_ONLY (non-builder cand)")
                continue
            newlegs = list(s["legs"]); log = []
            for i, L in enumerate(s["legs"]):
                st = status(L["pid"]); stl = (st or "").lower()
                if stl == "questionable": nq += 1
                flag = stl in OUTS
                qrep = stl == "questionable" and T == 60
                if not (flag or qrep): continue
                if flag: nflag += 1
                if not ctx:  # r7: builder hygiene data, loaded lazily (no-op runs stay cheap)
                    ctx.update(names=B.names_map(conn), flags=B.ud_flags(conn, d), ev=B.event_index(conn, d),
                               ppr=B.pp_run(conn, conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0])[0])
                if s["set"] not in pools: pools[s["set"]] = pool(conn, d, s["set"], ctx["names"], ctx["ppr"], ctx["flags"])
                inslip = {x["pid"] for j, x in enumerate(newlegs) if j != i}
                tms = {team.get(x["pid"]) for j, x in enumerate(newlegs) if j != i}
                others = [{x["pid"] for x in o["legs"]} for o in SL if o is not s]
                rep = None
                for c in pools[s["set"]]:
                    p = c["pid"]; t = team.get(p)
                    if p in inslip or t is None or t in tms or cap[p] >= CAP: continue
                    if (status(p) or "").lower() in OUTS: continue
                    if any(len((inslip | {p}) & o) > SHARE for o in others): continue
                    if qrep and abs(c["hre"] - L["hre"]) > .01: continue
                    if qrep and (status(p) or "").lower() == "questionable": continue
                    rep = dict(c, team=t); break
                if rep is None:
                    if flag: newlegs[i] = dict(L, void_risk=stl); log.append(dict(old=L["pid"], new=None, status=stl, reason="no replacement; void_risk"))
                    print(f"RECHECK|{d}|{s['cand']}|leg{i}|{L['pid']} {L['side']}.{L['prop']}|status={stl}|NO_REPLACEMENT")
                    continue
                B.enrich(rep, app, d, ctx["names"], ctx["ev"], ctx["ppr"])  # r7: player/tier/factor/line_type/event_id like every builder leg
                cap[L["pid"]] -= 1; cap[rep["pid"]] += 1; newlegs[i] = rep; nchg += 1
                log.append(dict(old=L["pid"], new=rep["pid"], status=stl, reason="out" if flag else "q60", old_hre=L["hre"], new_hre=rep["hre"], old_line=L["line"], new_line=rep["line"]))
                print(f"RECHECK|{d}|{s['cand']}|leg{i}|{L['pid']} {L['side']}.{L['prop']}@{L['line']} hre={L['hre']:.3f} status={stl} -> {rep['pid']} {rep['side']}.{rep['prop']}@{rep['line']} hre={rep['hre']:.3f} sr={rep['sr']:.3f}")
            s["legs"] = newlegs
            if not DRY:
                entry = dict(ts=str(asof), T=T, changes=log)
                changed = bool(log)
                conn.execute(f"""update {TBL} set legs=%s, legs_orig=case when %s then coalesce(legs_orig, %s::jsonb) else legs_orig end, recheck=%s
                    where game_date=%s and app=%s and cand=%s and status='pending'""",
                    (json.dumps(newlegs), changed, json.dumps(s["orig"]), json.dumps(s["rc"] + [entry]), d, app, s["cand"]))
    ids = {k for v in plr.values() for k in v}
    unm_names = [pn for k, (st, pn) in snap.items() if k not in ids]
    print(f"RECHECK|{d}|summary|processed={nproc}|legs_out_flagged={nflag}|questionable_legs={nq}|legs_changed={nchg}|unmatched_snapshot_names={len(unm_names)}")
    return nproc, nchg


def main():
    if os.environ.get("TRACKER"): print("RECHECK|TRACKER mode: nothing to do"); return
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = 0")
    now = datetime.datetime.fromisoformat(os.environ["NOW"].replace("Z", "+00:00")) if os.environ.get("NOW") else conn.execute("select now()").fetchone()[0]
    asof = os.environ.get("ASOF") or now.isoformat()
    if not AUTO:
        d = os.environ.get("DATE") or str(conn.execute("select max(game_date) from nba_score.board_roi").fetchone()[0])
        process_date(conn, d, asof, now, lambda s: T_MANUAL); return
    # AUTO: every date that still has pending builder slips (today-2 .. future)
    dates = [str(r[0]) for r in conn.execute(f"""select distinct game_date from {TBL} where status='pending' and game_date >= (%s::timestamptz at time zone 'America/New_York')::date - 2
        order by 1""", (now,))]
    print(f"RECHECK|auto|now={now.isoformat()}|pending_dates={dates}")
    for d in dates:
        tips, first = tips_for(conn, d)
        if first is None: print(f"RECHECK|{d}|no schedule rows -> skip"); continue
        def Tfor(s, tips=tips, first=first):
            ts = [tips[L.get("team")] for L in s["legs"] if L.get("team") in tips]
            tip = min(ts) if ts else first
            mins = (tip - now).total_seconds() / 60.0
            lab = label_for(mins)
            if lab is None: return None
            if any(e.get("T") == lab for e in s["rc"]): return None   # already done for this label
            return lab
        print(f"RECHECK|{d}|slate_first_tip={first.isoformat()}|mins_to_first={(first - now).total_seconds() / 60.0:.0f}")
        process_date(conn, d, asof, now, Tfor)


if __name__ == "__main__":
    main()

