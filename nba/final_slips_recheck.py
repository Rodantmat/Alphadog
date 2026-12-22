"""FINAL SLIPS LATE RE-CHECK (additive; spec: nba/research/AGENT_EXTRA_LOG.md round 3).
Writes ONLY nba_score.final_slips (columns legs, +legs_orig jsonb, +recheck jsonb). Does not import final_slips_build.py.
Source of status: nba_daily.injury_report_snapshots (latest snapshot <= ASOF per player-name key), joined by name to nba_ref.players.
Env: MODE=recheck  RECHECK_T=120|60|30  DATE=YYYY-MM-DD  DRY=1 (print only, no writes)  ASOF=ISO ts (default now; for replays)
     ANYSTATUS=1 (also non-pending rows, DRY only)  ALLCANDS=1 (also non-builder cands e.g. U4/BT4; default builder sets only)
Rule: flag OUT if status in (Out, Doubtful). Questionable: T=120 info only; T=60 replace only if a candidate with hre within .01 exists
(Q keep otherwise); T=30 keep. Replacement = next leg of the same qualified pool (sorted score_roi, hre, pid) with distinct player/team in slip,
player cap 2 per app/day, <=1 shared player with other slips of that app, replacement not itself Out/Doubtful, current board line/mult."""
import os, json, re, collections, datetime, unicodedata
import psycopg

T = int(os.environ.get("RECHECK_T", "60"))
DRY = bool(os.environ.get("DRY"))
SETS = {  # same as final_slips_build.py SETS (copied, not imported): name -> (app, src, lts, T, RK, size)
    "UD2": ("underdog", "underdog", None, .54, 5, 2), "UD4": ("underdog", "underdog", None, .54, 3, 4),
    "PP5": ("prizepicks", "prizepicks", ["regular"], .55, 5, 5), "SL5": ("sleeper", "underdog", ["regular"], .55, 5, 5),
    "FL5": ("fliff", "underdog", ["regular"], .55, 5, 5)}
CAP, SHARE, N1, N2 = 2, 1, 60, 15
OUTS = {"out", "doubtful"}


def key(s): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").lower())


def team_map(conn, d):
    return {pid: tid for pid, tid in conn.execute("""select distinct on (replace(player_id,'nba_','')) replace(player_id,'nba_',''), team_id
        from nba_stats.player_game_log where game_date<=%s order by 1, game_date desc""", (d,))}


def qualify(conn, app, lts, Tq, RK):  # copied from final_slips_build.qualify
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult, coalesce(score_roi, hit_rate_est) from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, m, h in rows:
        if lts and lt not in lts: continue
        by[(d, s, p, lt)].append((float(h or 0), float(w), float(m) / 1.7857 if app == "underdog" else 1.0))
    agg = collections.defaultdict(lambda: [0, 0.0])
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0]); blk = 2 if d >= datetime.date(2026, 7, 1) else 1
        for i, (h, w, mm) in enumerate(L[:RK]):
            for r in range(i + 1, RK + 1):
                a = agg[((s, p, lt), r, blk)]; a[0] += 1; a[1] += w * mm
    qb = {}
    for (b, r, k), a in agg.items():
        if k != 1: continue
        a2 = agg.get((b, r, 2))
        if a2 and a[0] >= N1 and a2[0] >= N2 and a[1] / a[0] >= Tq and a2[1] / a2[0] >= Tq: qb[b] = max(qb.get(b, 0), r)
    return qb


def board_legs(conn, d, app, lts):  # copied from final_slips_build.board_legs
    rows = conn.execute("""select replace(player_id,'nba_',''), prop, side, line_type, line, mult, hit_rate_est, score_roi from nba_score.board_roi
        where game_date=%s and app=%s and hit_rate_est is not null""", (d, app)).fetchall()
    by = collections.defaultdict(list)
    for pid, prop, side, lt, line, mult, h, sr in rows:
        if lts and lt not in lts: continue
        by[(side, prop, lt)].append(dict(pid=pid, prop=prop, side=side, lt=lt, line=float(line), mult=None if mult is None else float(mult), hre=float(h), sr=float(sr) if sr is not None else float(h)))
    for L in by.values(): L.sort(key=lambda x: (-x["sr"], -x["hre"], x["pid"]))
    return by


def pool(conn, d, name):
    app, src, lts, Tq, RK, size = SETS[name]
    qb = qualify(conn, src, lts, Tq, RK); by = board_legs(conn, d, src, lts); cands = []
    for b, L in by.items():
        if b in qb: cands += L[:qb[b]]
    if app != src:
        ab = board_legs(conn, d, app, lts); own = {(c["pid"], c["prop"], c["side"]): c for L in ab.values() for c in L}
        cands = [dict(c, line=own[(c["pid"], c["prop"], c["side"])]["line"], mult=None) for c in cands if (c["pid"], c["prop"], c["side"]) in own]
    cands.sort(key=lambda x: (-x["sr"], -x["hre"], x["pid"]))
    return cands


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = 0")
    d = os.environ.get("DATE") or str(conn.execute("select max(game_date) from nba_score.board_roi").fetchone()[0])
    asof = os.environ.get("ASOF") or conn.execute("select now()").fetchone()[0].isoformat()
    if not DRY:
        conn.execute("ALTER TABLE nba_score.final_slips ADD COLUMN IF NOT EXISTS legs_orig jsonb")
        conn.execute("ALTER TABLE nba_score.final_slips ADD COLUMN IF NOT EXISTS recheck jsonb")
        sel_cols = "legs_orig, recheck"
    else:
        have = {r[0] for r in conn.execute("select column_name from information_schema.columns where table_schema='nba_score' and table_name='final_slips'")}
        sel_cols = ("legs_orig" if "legs_orig" in have else "null") + ", " + ("recheck" if "recheck" in have else "null")
    stw = "" if (os.environ.get("ANYSTATUS") and DRY) else "and status='pending'"
    rows = conn.execute(f"""select app, cand, structure, legs, {sel_cols} from nba_score.final_slips where game_date=%s {stw} order by app, cand""", (d,)).fetchall()
    allc = bool(os.environ.get("ALLCANDS"))
    slips = [dict(app=a, cand=c, st=s, legs=l, orig=json.loads(json.dumps(l)), lo=lo, rc=rc, set=re.sub(r"_\d+$", "", c)) for a, c, s, l, lo, rc in rows]
    slips = [s for s in slips if allc or s["set"] in SETS]
    print(f"RECHECK|{d}|T={T}|asof={asof}|dry={int(DRY)}|slips={len(slips)}")
    if not slips: return
    # status per name key = latest snapshot <= asof (NOT_YET_SUBMITTED ignored)
    snap = {}
    for pn, st, ts in conn.execute("""select distinct on (player_name) player_name, status, snapshot_ts from nba_daily.injury_report_snapshots
        where game_date=%s and snapshot_ts<=%s and status<>'NOT_YET_SUBMITTED' order by player_name, snapshot_ts desc""", (d, asof)):
        if "," in pn: last, first = pn.split(",", 1)
        else: first, last = pn.rsplit(" ", 1) if " " in pn else ("", pn)
        snap[key(last) + key(first)] = (st, pn)
    plr = {}
    for pid, fn, ln in conn.execute("select replace(player_id,'nba_',''), first_name, last_name from nba_ref.players"): plr.setdefault(pid, (key(ln) + key(fn), key(fn) + key(ln)))
    matched = set()
    force = set(filter(None, os.environ.get("FORCEOUT", "").split(",")))  # DRY test hook: treat these pids as Out
    def status(pid):
        if pid in force and DRY: return "Out"
        k = plr.get(pid)
        if not k: return None
        for kk in k:
            if kk in snap: matched.add(kk); return snap[kk][0]
        return None
    pools, team = {}, team_map(conn, d)
    by_app = collections.defaultdict(list)
    for s in slips: by_app[s["app"]].append(s)
    nchg = nflag = nq = 0; unmatched_legs = set()
    for s in slips:
        for L in s["legs"]:
            if status(L["pid"]) is None and L["pid"] not in plr: unmatched_legs.add(L["pid"])
    for app, SL in by_app.items():
        cap = collections.Counter(L["pid"] for s in SL for L in s["legs"])
        for s in SL:
            if s["set"] not in SETS:  # non-builder cand: report only
                for i, L in enumerate(s["legs"]):
                    stl = (status(L["pid"]) or "").lower()
                    if stl in OUTS: nflag += 1; print(f"RECHECK|{d}|{s['cand']}|leg{i}|{L['pid']}|status={stl}|FLAG_ONLY (non-builder cand)")
                continue
            size = len(s["legs"]); newlegs = list(s["legs"]); log = []
            for i, L in enumerate(s["legs"]):
                st = status(L["pid"]); stl = (st or "").lower()
                if stl == "questionable": nq += 1
                flag = stl in OUTS
                qrep = stl == "questionable" and T == 60
                if not (flag or qrep): continue
                if flag: nflag += 1
                if s["set"] not in pools: pools[s["set"]] = pool(conn, d, s["set"])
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
                cap[L["pid"]] -= 1; cap[rep["pid"]] += 1; newlegs[i] = rep; nchg += 1
                log.append(dict(old=L["pid"], new=rep["pid"], status=stl, reason="out" if flag else "q60", old_hre=L["hre"], new_hre=rep["hre"], old_line=L["line"], new_line=rep["line"]))
                print(f"RECHECK|{d}|{s['cand']}|leg{i}|{L['pid']} {L['side']}.{L['prop']}@{L['line']} hre={L['hre']:.3f} status={stl} -> {rep['pid']} {rep['side']}.{rep['prop']}@{rep['line']} hre={rep['hre']:.3f} sr={rep['sr']:.3f}")
            if log:
                s["legs"] = newlegs
                if not DRY:
                    prev = s["rc"] if isinstance(s["rc"], list) else []
                    entry = dict(ts=asof, T=T, changes=log)
                    conn.execute("""update nba_score.final_slips set legs=%s, legs_orig=coalesce(legs_orig, %s::jsonb), recheck=%s
                        where game_date=%s and app=%s and cand=%s and status='pending'""",
                        (json.dumps(newlegs), json.dumps(s["orig"]), json.dumps(prev + [entry]), d, app, s["cand"]))
    um = [pn for k, (st, pn) in snap.items() if k not in matched]
    ids = {k for v in plr.values() for k in v}
    unm_names = [pn for k, (st, pn) in snap.items() if k not in ids]
    print(f"RECHECK|{d}|summary|legs_out_flagged={nflag}|questionable_legs={nq}|legs_changed={nchg}|unmatched_snapshot_names={len(unm_names)}|unmatched_leg_pids={len(unmatched_legs)}")
    print("RECHECK|unmatched_sample|" + "; ".join(sorted(unm_names)[:25]))


if __name__ == "__main__":
    main()
