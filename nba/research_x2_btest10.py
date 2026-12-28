#!/usr/bin/env python3
"""X2 BTEST10: red-team items testable on stored data (T1-T11). Research only, paper only, NBA. Reads nba_market / nba_stats /
nba_research; writes only nba_research.x2_btest10_out. Loaders, builder, settlement = research_x2_slate7 / slate8 (imported).
Run: nba-research-run.yml script=research_x2_btest10.py env "STAGES=late,drift,legs,slate"."""
import itertools, json, math, os, re, sys, time, traceback, unicodedata
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as S7  # noqa: E402
import research_x2_slate8 as S8  # noqa: E402

S = "nba_research."
START, END = "2026-10-20", "2026-12-26"
H = "2026-11-20"                       # first half < H <= second half
T0 = time.time()
CONN = None
STAGE = ["?"]
BUF = []
OVR = {"herbjones": "herbertjones", "nicolasclaxton": "nicclaxton", "moewagner": "moritzwagner", "cammthomas": "camthomas",
       "gregjackson": "gregoryjackson", "carltoncarrington": "bubcarrington", "ronholland": "ronaldholland", "bjboston": "brandonboston",
       "jameshuff": "jayhuff", "mohamedbamba": "mobamba", "vincentwilliams": "vincewilliams", "deucemcbride": "milesmcbride",
       "camjohnson": "cameronjohnson", "alexandresarr": "alexsarr", "ludort": "luguentzdort"}
MK = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "blocks": "blocks", "steals": "steals",
      "blocks_steals": "stocks", "points_assists": "pts_ast", "points_rebounds": "pts_reb", "points_rebounds_assists": "pra",
      "rebounds_assists": "reb_ast"}
ACT = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "blocks": "blk", "steals": "stl", "stocks": "stl+blk",
       "pts_ast": "pts+ast", "pts_reb": "pts+reb", "pra": "pts+reb+ast", "reb_ast": "reb+ast"}
PPSTAT = {"Points": "points", "Rebounds": "rebounds", "Assists": "assists", "3-PT Made": "threes_made", "Blocked Shots": "blocks",
          "Steals": "steals", "Blks+Stls": "stocks", "Pts+Asts": "pts_ast", "Pts+Rebs": "pts_reb", "Pts+Rebs+Asts": "pra",
          "Rebs+Asts": "reb_ast"}
FAM = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "3pm", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo",
       "reb_ast": "combo", "stocks": "def", "blocks": "def", "steals": "def"}


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    r = S7.clean(r)
    BUF.append((STAGE[0], section, json.dumps(r)))
    print("OUT", STAGE[0], section, json.dumps(r)[:600], flush=True)


def flush():
    with CONN.cursor() as cur:
        with cur.copy(f"COPY {S}x2_btest10_out (stage, section, data) FROM STDIN") as cp:
            for r in BUF:
                cp.write_row(r)
    BUF.clear()


def q(sql, params=None):
    with CONN.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    s = re.sub(r"[^a-z]", "", s)
    return s


def months(a=START, b="2027-01-01"):
    ms = [str(x)[:10] for x in pd.date_range(a[:8] + "01", b, freq="MS")]
    return [(max(x, a), y) for x, y in zip(ms, ms[1:]) if x <= END]


# ------------------------------------------------------------------ shared lookups
NAMES, TEAM, LOG, LOGDAYS, PRICE = {}, {}, {}, set(), {}
EVT = {}


def lookups():
    if NAMES:
        return
    for d, nk, pid, team in q(f"SELECT DISTINCT game_date::text, name_key, player_id, team FROM {S}x2_legs WHERE game_date>=%s AND game_date<=%s "
                              "AND player_id IS NOT NULL", (START, END)):
        NAMES[nk] = pid
        if team:
            TEAM[(d, pid)] = team
    for d, pid, mn, pts, reb, ast, fg3m, blk, stl in q("SELECT game_date::text, nba_player_id, min, pts, reb, ast, fg3m, blk, stl "
                                                       "FROM nba_stats.player_game_log WHERE game_date>=%s AND game_date<=%s", (START, END)):
        LOGDAYS.add(d)
        if mn is not None and float(mn) > 0:
            LOG[(d, pid)] = dict(pts=float(pts or 0), reb=float(reb or 0), ast=float(ast or 0), fg3m=float(fg3m or 0),
                                 blk=float(blk or 0), stl=float(stl or 0))
    log("names", len(NAMES), "log rows", len(LOG), "log days", len(LOGDAYS))


def pid_of(player):
    n = norm(player)
    n = OVR.get(n, n)
    return n, NAMES.get(n)


def grade(d, pid, prop, line, side):
    if d not in LOGDAYS:
        return None
    r = LOG.get((d, pid))
    if r is None:
        return "V"
    v = sum(r[k] for k in ACT[prop].split("+"))
    if abs(v - line) < 1e-9:
        return "T"
    return "W" if ((v > line) == (side == "O")) else "L"


def price(keys):
    """keys: set of (d, pid, prop, line) -> fill PRICE with (p_over, p_under) from baseline v2.2 (layer D)."""
    need = sorted(k for k in keys if k not in PRICE)
    for i in range(0, len(need), 4000):
        ch = need[i:i + 4000]
        res = q(f"""SELECT u.d::text, u.p, u.prop, u.l, b.p_over, b.p_under FROM unnest(%s::date[], %s::int[], %s::text[], %s::float8[]) u(d,p,prop,l)
                    CROSS JOIN LATERAL {S}x2_bv2_price(u.d, 'D'::"char", u.p, u.prop, u.l) b""",
                ([k[0] for k in ch], [k[1] for k in ch], [k[2] for k in ch], [k[3] for k in ch]))
        for d, p, prop, l, po, pu in res:
            PRICE[(d, p, prop, float(l))] = (po, pu)
    for k in need:
        PRICE.setdefault(k, (None, None))


def leg(app, d, pid, nk, prop, line, side, m, game, st):
    return S7.Leg(app, d, nk, prop, line, side, m, TEAM.get((d, pid)), game, st)


def pool_of(cands, n=60):
    """cands: {day: [(score, Leg)]} -> {day: legs, best first, one per player}."""
    return {d: S7.one_per_player([(-s, l) for s, l in v])[:n] for d, v in cands.items() if v}


# ------------------------------------------------------------------ evaluation
def legroi(pool, n=10, days=None):
    """flat per-leg return against the 2-pick break-even share of its multiplier: (m * sqrt(table) * win) - 1 ; day-clustered."""
    out = {}
    for d, legs in pool.items():
        r = []
        for l in legs[:n]:
            if l.st in ("W", "L"):
                k = {"underdog": math.sqrt(3.5), "prizepicks": 6 ** (1 / 3), "sleeper": 1.0, "fliff": 1.0}[l.app]
                r.append((k * l.m if l.st == "W" else 0) - 1)
        if r:
            out[d] = (sum(r), len(r), sum(1 for l in legs[:n] if l.st == "W"))
    return out


def ci(per_day, days=None, B=2000):
    k = sorted(d for d in per_day if days is None or days(d))
    if len(k) < 3:
        return None
    s = np.array([per_day[d][0] for d in k], float); c = np.array([per_day[d][1] for d in k], float)
    ix = np.random.default_rng(3).integers(0, len(k), (B, len(k)))
    bs = s[ix].sum(1) / c[ix].sum(1)
    return dict(n=int(c.sum()), days=len(k), roi=float(s.sum() / c.sum()), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)),
                hit=float(sum(per_day[d][2] for d in k) / c.sum()))


def diff_ci(a, b, days=None, B=2000):
    """ratio-of-sums difference a-b on the union of days, resampled together."""
    k = sorted(d for d in set(a) | set(b) if days is None or days(d))
    if len(k) < 3:
        return None
    A = np.array([a.get(d, (0, 0, 0))[:2] for d in k], float); Bm = np.array([b.get(d, (0, 0, 0))[:2] for d in k], float)
    ix = np.random.default_rng(4).integers(0, len(k), (B, len(k)))
    va = A[ix].sum(1); vb = Bm[ix].sum(1)
    bs = va[:, 0] / np.maximum(va[:, 1], 1e-9) - vb[:, 0] / np.maximum(vb[:, 1], 1e-9)
    pt = A[:, 0].sum() / max(A[:, 1].sum(), 1e-9) - Bm[:, 0].sum() / max(Bm[:, 1].sum(), 1e-9)
    return dict(diff=float(pt), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)))


def h1(d):
    return d < H


def h2(d):
    return d >= H


def slips_eval(section, name, pool, app, k, structure, slate, G=30, n=10, pair="random", maxslips=None, full=False, **tag):
    days = sorted(pool)
    if len(days) < 3:
        return None
    sd = S7.SetDef("x", n, k, structure, app, pair=pair)
    nm, Z, slips, _ = S7.run([("x", sd)], {"x": pool}, slate, G, days)
    z = Z["today"]
    Sm, Nm, C, W = (z[key][0] for key in "SNCW")
    if not (Sm > 0).any():
        return None
    out = {}
    for per, f in (("26-27", lambda d: True), ("H1", h1), ("H2", h2), ("to Nov 8", lambda d: d <= "2026-11-08"),
                   ("from Nov 9", lambda d: d >= "2026-11-09")):
        m = np.array([f(d) for d in days])
        if not m.any() or not (Sm[:, m] > 0).any():
            continue
        if per != "26-27" and not full:
            s = Sm[:, m].sum(); out[per] = float(Nm[:, m].sum() / s) if s else None
            continue
        r = S7.summarize(np.array(days)[m], np.array([slate.get(d, 0) <= 1 for d in days])[m], Sm[:, m], Nm[:, m], C[:, m], W[:, m])
        if r:
            if per == "26-27":
                base = {x: r[x] for x in ("spd", "days", "roi", "lo", "hi", "profit", "mdd", "l1", "l2", "lose_day", "drought",
                                          "drought_all", "worst_day", "bank")}
                out.update(base)
                out["slips_total"] = r["slips"]
            if full:
                out[per] = r["roi"] if per != "26-27" else out["roi"]
    emit(section, set=name, k=k, structure=structure, **tag, **out)
    return out


STRUCT = {"underdog": [(2, "standard")] + [(k, "flex") for k in (3, 4, 5, 6)],
          "sleeper": [(k, "max") for k in (2, 3, 4, 5, 6)] + [(k, "flex") for k in (3, 4, 5, 6)],
          "prizepicks": [(k, t) for t in ("power", "flex") for k in (2, 3, 4, 5, 6)],
          "fliff": [(k, "max") for k in (2, 3, 4, 5, 6)]}


def all_structs(section, name, pool, app, slate, **tag):
    for k, t in STRUCT[app]:
        try:
            slips_eval(section, name, pool, app, k, t, slate, G=20, full=True, **tag)
        except Exception as ex:
            emit("na", set=name, k=k, structure=t, why=str(ex)[:100])


def random_null(cands, n=10, draws=300, days=None):
    """leg ROI distribution of n random legs (one per player) a day from the same candidates."""
    rng = np.random.default_rng(9)
    res = []
    items = [(d, v) for d, v in cands.items() if days is None or days(d)]
    for _ in range(draws):
        tot = c = 0
        for d, v in items:
            seen = set(); got = 0
            for i in rng.permutation(len(v)):
                l = v[i][1]
                if l.nk in seen:
                    continue
                seen.add(l.nk); got += 1
                if l.st in ("W", "L"):
                    k = {"underdog": math.sqrt(3.5), "prizepicks": 6 ** (1 / 3), "sleeper": 1.0, "fliff": 1.0}[l.app]
                    tot += (k * l.m if l.st == "W" else 0) - 1; c += 1
                if got >= n:
                    break
        res.append(tot / max(c, 1))
    return np.array(res)


# ------------------------------------------------------------------ T1 / T2 / T3 : boards
def load_boards(app):
    """-> {label: {(d, pid, prop, side): [dict]}} main lines; ts, commence, event, mult."""
    out = {"morning": {}, "window": {}, "close": {}}
    sides = ("Under",) if app == "underdog" else ("Under", "Over")
    for a, b in months():
        flags = set()
        if app == "underdog":
            for d, lab, mk, pl, line in q("SELECT game_date::text, snapshot_label, market_key, player, line FROM nba_market.ud_line_flags "
                                          "WHERE game_date>=%s AND game_date<%s AND game_date<=%s AND (hide OR prediction_market OR is_alt)",
                                          (a, b, END)):
                flags.add((d, lab, mk, pl, float(line)))
        rows = q("""SELECT game_date::text, snapshot_label, market_key, player, side, line, multiplier, event_id, commence_time, snapshot_ts
                    FROM nba_market.board_snapshots WHERE game_date>=%s AND game_date<%s AND game_date<=%s AND bookmaker=%s
                    AND snapshot_label IN ('morning','window','close') AND side = ANY(%s) AND market_key NOT LIKE '%%alternate%%'""",
                 (a, b, END, app, list(sides)))
        for d, lab, mk, pl, side, line, m, ev, ct, ts in rows:
            prop = MK.get(mk.replace("player_", "", 1))
            if not prop or line is None or float(line) <= 0 or m is None:
                continue
            if (d, lab, mk, pl, float(line)) in flags:
                continue
            nk, pid = pid_of(pl)
            if ev not in EVT:
                for e_, c_ in q("SELECT event_id, min(commence_time) FROM nba_market.board_snapshots WHERE game_date>=%s AND game_date<%s "
                                "AND bookmaker IN ('underdog','draftkings','fanduel') AND commence_time IS NOT NULL GROUP BY 1", (a, b)):
                    EVT[e_] = c_
                EVT.setdefault(ev, None)
            ct = ct or EVT[ev]
            if pid is None or ct is None or ts is None or (ct - ts).total_seconds() < 300:
                continue
            side = side[0]
            e = dict(line=float(line), m=float(m), ev=ev, ct=ct, ts=ts, nk=nk)
            cur = out[lab].get((d, pid, prop, side))
            if cur is None or (ts and cur["ts"] and ts > cur["ts"]):
                out[lab][(d, pid, prop, side)] = e
        log(app, "boards", a, {k: len(v) for k, v in out.items()})
    return out


def load_f21():
    f = {}
    for a, b in months():
        for d, nk, prop, line, side, pw, app in q(f"""SELECT s.game_date::text, n.name_key, p.prop, s.line, s.side, s.p_win, s.app
            FROM {S}x2_final2_scores s JOIN {S}x2_final2_names n USING (nk_id) JOIN {S}x2_final2_props p USING (prop_id)
            WHERE s.game_date>=%s AND s.game_date<%s AND s.game_date<=%s AND s.app IN (0,1,2) AND s.p_win IS NOT NULL""", (a, b, END)):
            f.setdefault((d, nk, prop, round(float(line), 2), side), {})[app] = float(pw)
    log("f21", len(f))
    return f


APPNO = {"prizepicks": 0, "underdog": 1, "sleeper": 2}


def cand(app, board, f21, ranker, keep=None):
    """board {(d,pid,prop,side): e} -> {day: [(score, Leg)]}. ranker 'base' (p_base x mult) or 'f21' (p_win where scored, else dropped)."""
    keys = {(k[0], k[1], k[2], e["line"]) for k, e in board.items()}
    price(keys)
    out = {}
    for (d, pid, prop, side), e in board.items():
        if keep and not keep((d, pid, prop, side), e):
            continue
        if ranker == "base":
            po, pu = PRICE[(d, pid, prop, e["line"])]
            p = po if side == "O" else pu
        else:
            v = f21.get((d, e["nk"], prop, round(e["line"], 2), side))
            p = None if not v else v.get(APPNO[app], next(iter(v.values())))
        if p is None:
            continue
        st = grade(d, pid, prop, e["line"], side)
        if st is None:
            continue
        L = leg(app, d, pid, e["nk"], prop, e["line"], side, e["m"], e["ev"], st)
        out.setdefault(d, []).append((float(p) * e["m"], L))
    return out


def slate_of(*boards):
    g = {}
    for b in boards:
        for (d, *_), e in b.items():
            g.setdefault(d, set()).add(e["ev"])
    return {d: len(v) for d, v in g.items()}


def late_pp():
    """PrizePicks: second-to-last vs last scrape of the day (pp_board_row). -> boards {'window':..., 'close':...}, gaps in minutes."""
    out = {"window": {}, "close": {}}
    files = [r[0] for r in q("SELECT DISTINCT run_file FROM nba_market.pp_board_row")]
    byday = {}
    for f in files:
        m = re.search(r"(\d{8})T(\d{2})(\d{2})(\d{2})", f)
        if not m:
            continue
        d = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}"
        t = int(m.group(2)) * 60 + int(m.group(3))
        if START <= d <= END and t >= 12 * 60:
            byday.setdefault(d, []).append((t, f))
    gaps = []
    for d, v in sorted(byday.items()):
        v.sort()
        if len(v) < 2 or v[-1][0] - v[-2][0] < 20:
            continue
        gaps.append(v[-1][0] - v[-2][0])
        for lab, (t, f) in (("window", v[-2]), ("close", v[-1])):
            for pl, stat, line, odds, game, st in q("SELECT player, stat, line, odds, game, start_time FROM nba_market.pp_board_row "
                                                    "WHERE run_file=%s AND league=7", (f,)):
                prop = PPSTAT.get(stat)
                if not prop or odds != "standard" or line is None or float(line) <= 0 or not st or st[:10] != d:
                    continue
                stt = pd.Timestamp(st).tz_convert("UTC")
                run = pd.Timestamp(d, tz="UTC") + pd.Timedelta(minutes=t)
                if (stt - run).total_seconds() < 300:
                    continue
                nk, pid = pid_of(pl)
                if pid is None:
                    continue
                for side in ("O", "U"):
                    out[lab][(d, pid, prop, side)] = dict(line=float(line), m=1.0, ev=game, ct=stt, ts=run, nk=nk)
    log("pp late days", len(gaps), {k: len(v) for k, v in out.items()})
    return out, gaps


def stage_late():
    lookups()
    f21 = load_f21()
    for app in ("underdog", "sleeper", "prizepicks"):
        if app == "prizepicks":
            B, gaps = late_pp()
            emit("meta", app=app, days=len(gaps), gap_min_median=float(np.median(gaps)) if gaps else None)
        else:
            B = load_boards(app)
        W, C, M = B["window"], B["close"], B.get("morning", {})
        days_both = {k[0] for k in W} & {k[0] for k in C}
        C = {k: v for k, v in C.items() if k[0] in days_both}
        Wd = {k: v for k, v in W.items() if k[0] in days_both}
        slate = slate_of(Wd, C)
        emit("gap", app=app, **(gap_min(Wd, C) or {}))
        wpm = {(x[0], x[1], x[2]) for x in Wd}
        isnew = lambda k, e: (k[0], k[1], k[2]) not in wpm
        ismoved = lambda k, e: k in Wd and abs(Wd[k]["line"] - e["line"]) > 1e-9
        emit("late_counts", app=app, days=len(days_both), window_lines=len(Wd), close_open_lines=len(C),
             new_player_market=sum(isnew(k, e) for k, e in C.items()), moved_line=sum(ismoved(k, e) for k, e in C.items()),
             same_line=sum(k in Wd and abs(Wd[k]["line"] - e["line"]) < 1e-9 for k, e in C.items()))
        for ranker in ("base", "f21"):
            cw = cand(app, Wd, f21, ranker)
            PW = pool_of(cw)
            cc = cand(app, C, f21, ranker)
            PC = pool_of(cc)
            rw, rc = legroi(PW), legroi(PC)
            emit("late_full", app=app, ranker=ranker, window=ci(rw), close=ci(rc), diff=diff_ci(rc, rw), h1w=ci(rw, h1), h1c=ci(rc, h1),
                 h2w=ci(rw, h2), h2c=ci(rc, h2))
            k0, t0 = STRUCT[app][0]
            if app == "prizepicks":
                k0, t0 = 3, "power"
            slips_eval("late_slips", f"{app} {ranker} window top10", PW, app, k0, t0, slate, full=True)
            slips_eval("late_slips", f"{app} {ranker} close full rebuild top10", PC, app, k0, t0, slate, full=True)
            # add-on from lines posted after the build, players not in the window top 10
            used = {d: {l.nk for l in v[:10]} for d, v in PW.items()}
            floor = {d: -1e9 for d in PW}
            for d, v in cw.items():
                sc = sorted((s for s, l in v), reverse=True)
                floor[d] = sc[min(len(sc) - 1, 40)]
            res = []
            for uni, f in (("new", isnew), ("moved", ismoved), ("new+moved", lambda k, e: isnew(k, e) or ismoved(k, e))):
                c0 = cand(app, C, f21, ranker, keep=f)
                c0 = {d: [(s, l) for s, l in v if l.nk not in used.get(d, set())] for d, v in c0.items()}
                for n, fl in itertools.product((4, 6, 10), (False, True)):
                    c1 = {d: [(s, l) for s, l in v if not fl or s >= floor.get(d, -1e9)] for d, v in c0.items()}
                    P = {d: v[:n] for d, v in pool_of(c1).items()}
                    r = legroi(P, n)
                    a, b, t = ci(r, h1), ci(r, h2), ci(r)
                    if not t:
                        continue
                    res.append((uni, n, fl, P, c1, a, b, t))
                    emit("addon_variant", app=app, ranker=ranker, universe=uni, n=n, floor=fl, all=t, h1=a, h2=b)
            ok = [x for x in res if x[5] and x[6] and x[5]["n"] >= 40]
            if not ok:
                continue
            best = max(ok, key=lambda x: x[5]["roi"])
            uni, n, fl, P, c1, a, b, t = best
            null = random_null(c1, n, days=h2)
            emit("addon_best", app=app, ranker=ranker, variants=len(res), universe=uni, n=n, floor=fl, h1=a, h2=b, all=t,
                 null_h2_mean=float(null.mean()), null_h2_p95=float(np.quantile(null, .95)), p_h2=float((null >= b["roi"]).mean()))
            all_structs("addon_struct", f"{app} {ranker} addon {uni} n{n} floor{int(fl)}", P, app, slate)
        # T2: morning set as a second, earlier build
        if M:
            md = {k[0] for k in M} & days_both
            Md = {k: v for k, v in M.items() if k[0] in md}
            slm = slate_of(Md, Wd)
            cm = cand(app, Md, f21, "base"); cw = cand(app, {k: v for k, v in Wd.items() if k[0] in md}, f21, "base")
            PM, PW = pool_of(cm), pool_of(cw)
            used = {d: {l.nk for l in v[:10]} for d, v in PM.items()}
            PW2 = {d: [l for l in v if l.nk not in used.get(d, set())] for d, v in PW.items()}
            rm, rw, rw2 = legroi(PM), legroi(PW), legroi(PW2)
            two = {d: tuple(a + b for a, b in zip(rm.get(d, (0, 0, 0)), rw2.get(d, (0, 0, 0)))) for d in set(rm) | set(rw2)}
            emit("two_builds", app=app, days=len(md), morning=ci(rm), window=ci(rw), window_second=ci(rw2), both=ci(two),
                 h1_morning=ci(rm, h1), h2_morning=ci(rm, h2), h1_both=ci(two, h1), h2_both=ci(two, h2))
            k0, t0 = STRUCT[app][0]
            for nm, P in (("morning", PM), ("window", PW), ("window after morning players removed", PW2)):
                slips_eval("two_slips", f"{app} base {nm}", P, app, k0, t0, slm, full=True)
        flush()


def move_class(app, p, c):
    """pick entry p vs later entry c (None = gone); Under side better when the line is higher."""
    if c is None:
        return "gone"
    d = c["line"] - p["line"]
    if abs(d) > 1e-9:
        good = d > 0 if p["side"] == "U" else d < 0
        return "line better" if good else "line worse"
    if abs(c["m"] - p["m"]) > 1e-9:
        return "price better" if c["m"] > p["m"] else "price worse"
    return "same"


_TS = {}


def next_ts(Cb):
    if id(Cb) not in _TS:
        _TS[id(Cb)] = {(key[0], e["ev"]): e["ts"] for key, e in Cb.items()}
    return _TS[id(Cb)]


def gap_min(W, C):
    a = {(k[0], e["ev"]): e["ts"] for k, e in W.items()}
    b = {(k[0], e["ev"]): e["ts"] for k, e in C.items()}
    g = [(b[k] - a[k]).total_seconds() / 60 for k in b if k in a]
    return dict(events=len(g), median=float(np.median(g)), p10=float(np.quantile(g, .1)), p90=float(np.quantile(g, .9)),
                over30=float(np.mean([x >= 30 for x in g]))) if g else None


def drift_eval(label, app, picks, Cb, k, structure, slate):
    """picks: [(d, pid, nk, prop, line, side, m, ev, ct, ts)]; Cb later board."""
    later = {key[0]: e["ts"] for key, e in Cb.items()}
    cnt, lead, atw, atc = {}, [], {}, {}
    for d, pid, nk, prop, line, side, m, ev, ct, ts in picks:
        if d not in later:
            continue
        ts2 = next_ts(Cb).get((d, ev), later[d])
        if ct is None or ts2 is None or (ct - ts2).total_seconds() < 300:
            cnt["started before later snapshot"] = cnt.get("started before later snapshot", 0) + 1
            continue
        c = Cb.get((d, pid, prop, side))
        cl = move_class(app, dict(line=line, m=m, side=side), c)
        cnt[cl] = cnt.get(cl, 0) + 1
        lead.append((ts2 - ts).total_seconds() / 60)
        st = grade(d, pid, prop, line, side)
        if st is None:
            continue
        atw.setdefault(d, []).append(leg(app, d, pid, nk, prop, line, side, m, ev, st))
        if c is not None:
            atc.setdefault(d, []).append(leg(app, d, pid, nk, prop, c["line"], side, c["m"], ev, grade(d, pid, prop, c["line"], side)))
    tot = sum(v for k_, v in cnt.items() if k_ != "started before later snapshot")
    if not tot:
        emit("drift", set=label, app=app, picks=0, counts=cnt)
        return
    rw, rc = legroi(atw, 30), legroi(atc, 30)
    emit("drift", set=label, app=app, picks=tot, counts=cnt, share={k_: v / tot for k_, v in cnt.items() if k_ != "started before later snapshot"},
         lead_min_median=float(np.median(lead)), lead_p10=float(np.quantile(lead, .1)), lead_p90=float(np.quantile(lead, .9)),
         roi_at_build=ci(rw), roi_at_later=ci(rc), diff=diff_ci(rc, rw))
    for nm, P in (("at build", atw), ("at later price, gone dropped", atc)):
        slips_eval("drift_slips", f"{label} {nm}", P, app, k, structure, slate, n=30, pair="random")


def stage_drift():
    lookups()
    f21 = load_f21()
    pools, slate8, _ = S8.load_s7(CONN)
    for app, k, t in (("underdog", 2, "standard"), ("sleeper", 2, "max"), ("prizepicks", 3, "power")):
        if app == "prizepicks":
            B, _ = late_pp()
        else:
            B = load_boards(app)
        W, C = B["window"], B["close"]
        sl = slate_of(W, C)
        sets = {}
        if app == "underdog":
            sets["UV top10 (f2.1 value)"] = pool_of(cand(app, W, f21, "f21"))
        elif app == "sleeper":
            sets["Sleeper top10 Lower (f2.1 value)"] = pool_of(cand(app, {k_: v for k_, v in W.items() if k_[3] == "U"}, f21, "f21"))
            sets["Sleeper S1 (published strict)"] = {d: v[:10] for d, v in pools.get("SL_strict", {}).items()}
        else:
            sets["PP anchor top10 (half)"] = {d: v[:10] for d, v in pools.get("ANH", {}).items()}
            sets["PP p_base top10"] = pool_of(cand(app, W, f21, "base"))
        for label, P in sets.items():
            picks, miss = [], 0
            for d, legs in P.items():
                for l in legs[:10]:
                    pid = NAMES.get(l.nk)
                    e = W.get((d, pid, l.prop, l.side))
                    if e is None or abs(e["line"] - l.line) > 1e-9:
                        miss += 1
                        continue
                    picks.append((d, pid, l.nk, l.prop, l.line, l.side, e["m"], e["ev"], e["ct"], e["ts"]))
            emit("drift_match", set=label, matched=len(picks), not_on_build_snapshot=miss)
            drift_eval(label, app, picks, C, k, t, sl)
        # forward picks
        fw = q(f"SELECT DISTINCT game_date::text, name_key, prop, line, side, mult, snapshot_ts FROM {S}x2_fwd_picks WHERE app=%s AND game_date<=%s",
               (app, END))
        cnt = {}
        later = {key[0]: e["ts"] for key, e in C.items()}
        for d, nk, prop, line, side, m, ts in fw:
            pid = NAMES.get(nk)
            s = (side or "")[:1].upper()
            s = {"L": "U", "M": "O", "H": "O"}.get(s, s)
            if d not in later or pid is None or prop not in ACT:
                continue
            e = W.get((d, pid, prop, s))
            if e is None or abs(e["line"] - float(line)) > 1e-9:
                cnt["not on build snapshot"] = cnt.get("not on build snapshot", 0) + 1
                continue
            ts2 = later[d]
            if (e["ct"] - ts2).total_seconds() < 300:
                cnt["started before later snapshot"] = cnt.get("started before later snapshot", 0) + 1
                continue
            cl = move_class(app, dict(line=e["line"], m=e["m"], side=s), C.get((d, pid, prop, s)))
            cnt[cl] = cnt.get(cl, 0) + 1
        emit("drift_fwd", app=app, forward_leg_rows=len(fw), counts=cnt)
        flush()


# ------------------------------------------------------------------ T5 / T7 / T8 / T9 / T11 : legs
def load_legs():
    cols = ["d", "app", "nk", "prop", "line", "side", "alt", "lt", "m", "team", "game", "st", "pw", "pb"]
    rows = []
    spans = []
    for a, b in S8.month_starts():
        if a <= END:
            spans.append((a, b))
    for a, b in spans:
        apps = ["underdog", "sleeper", "fliff"] if a >= "2026-10-01" else ["underdog"]
        for app in apps:
            no = APPNO.get(app, 4)
            old = a < "2026-07-01"
            flt = "" if old else " AND l.side_status=1 AND l.special=0 AND l.prediction_market IS NOT TRUE"
            if app == "fliff":
                flt = " AND coalesce(l.side_status,1)=1 AND coalesce(l.special,0)=0 AND l.line_type='regular'"
            sides = "('U')" if old or app == "underdog" else "('U','O')"
            key = ["d", "nk", "prop", "line", "side"]
            L_ = pd.DataFrame(q(f"""SELECT l.game_date::text, l.name_key, l.prop, l.line, l.side, coalesce(l.is_alt,false), l.line_type,
                coalesce(l.mult,1), l.team, l.game_id FROM {S}x2_legs l WHERE l.app=%s AND l.game_date>=%s AND l.game_date<%s AND l.line>0
                AND l.playable IS NOT FALSE AND l.side IN {sides}{flt}""", (app, a, b)), columns=key + ["alt", "lt", "m", "team", "game"])
            S_ = pd.DataFrame(q(f"SELECT game_date::text, name_key, prop, line, side, coalesce(combo_status, status) FROM {S}x2_settle_legs "
                                "WHERE app=%s AND game_date>=%s AND game_date<%s", (app, a, b)), columns=key + ["st"])
            F_ = pd.DataFrame(q(f"""SELECT f.game_date::text, n.name_key, p.prop, f.line, f.side, f.p_win, f.p_base FROM {S}x2_final2_scores f
                JOIN {S}x2_final2_names n USING (nk_id) JOIN {S}x2_final2_props p USING (prop_id)
                WHERE f.app=%s AND f.game_date>=%s AND f.game_date<%s AND f.p_win IS NOT NULL""", (no, a, b)), columns=key + ["pw", "pb"])
            if len(L_) and len(S_) and len(F_):
                M_ = L_.merge(S_.drop_duplicates(key), on=key).merge(F_.drop_duplicates(key), on=key)
                M_["app"] = app
                rows += list(M_[cols].itertuples(index=False, name=None))
        log("legs", a, len(rows))
    df = pd.DataFrame(rows, columns=cols)
    df = df[(df.st != "N") & (df.d <= END)].copy()
    df["m"] = df.m.astype(float); df["pw"] = df.pw.astype(float); df["line"] = df.line.astype(float)
    return df


def to_cands(df, pcol="pw"):
    out = {}
    for r in df.itertuples(index=False):
        L = S7.Leg(r.app, r.d, r.nk, r.prop, r.line, r.side, r.m, r.team, r.game, r.st)
        out.setdefault(r.d, []).append((getattr(r, pcol) * r.m, L))
    return out


def slate_df(df):
    return df.groupby("d").game.nunique().to_dict()


def stage_t5(df):
    for app in ("underdog", "sleeper"):
        x = df[(df.app == app) & (df.d >= "2026-07-01")]
        if app == "underdog":
            x = x[x["lt"].isin(["regular", "lower_payout", "higher_payout", "lower_alt", "higher_alt", "alternate"])]
        slate = slate_df(x)
        emit("t5_counts", app=app, main=int((~x["alt"]).sum()), alt=int(x["alt"].sum()), sides=x.side.value_counts().to_dict(),
             alt_line_types=x[x["alt"]]["lt"].value_counts().to_dict())
        res = []
        for floor, cap, alts in itertools.product((0.0, .40, .50), (1.3, 1.6, 2.5, 99.0), (False, True)):
            y = x[(x.pw >= floor) & (x.m <= cap) & (alts | ~x["alt"])]
            if not alts and cap != 99.0:
                continue
            c = to_cands(y)
            P = pool_of(c)
            r = legroi(P)
            a, b, t = ci(r, h1), ci(r, h2), ci(r)
            if not t:
                continue
            alt_share = float(np.mean([l.key in ALTKEY.get((app, d), ()) for d, v in P.items() for l in v[:10]]))
            res.append((floor, cap, alts, a, b, t, P, r, c))
            emit("t5_variant", app=app, floor=floor, cap=cap, alts=alts, all=t, h1=a, h2=b, alt_share=alt_share)
        mains = [z for z in res if not z[2] and z[3]]
        alts = [z for z in res if z[2] and z[3]]
        bm = max(mains, key=lambda z: z[3]["roi"]); ba = max(alts, key=lambda z: z[3]["roi"])
        null = random_null(ba[8], 10, days=h2)
        emit("t5_best", app=app, variants=len(res), main_floor=bm[0], alt_floor=ba[0], alt_cap=ba[1], main_h1=bm[3], main_h2=bm[4],
             alt_h1=ba[3], alt_h2=ba[4], diff_h2=diff_ci(ba[7], bm[7], h2), diff_all=diff_ci(ba[7], bm[7]),
             p_h2=float((null >= ba[4]["roi"]).mean()))
        slips_eval("t5_slips", f"{app} best main line", bm[6], app, *STRUCT[app][0], slate, full=True)
        all_structs("t5_struct", f"{app} best-line rule floor{ba[0]} cap{ba[1]}", ba[6], app, slate)


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def offset(lg, y, w, k):
    """logit shift fitting weighted outcomes, shrunk toward 0 with k pseudo-legs."""
    a = 0.0
    for _ in range(8):
        p = 1 / (1 + np.exp(-(lg + a)))
        g = np.sum(w * (y - p)) - k * .25 * a
        h = np.sum(w * p * (1 - p)) + k * .25
        a += g / h
    return a


def stage_t7(df):
    x = df[(df.d >= "2026-07-01") & (~df["alt"])].copy()
    x["fam"] = x.prop.map(FAM).fillna("other")
    x["cls"] = np.where(x.m > 1.0001, "up", np.where(x.m < .9999, "down", "one"))
    x["dt"] = pd.to_datetime(x.d)
    x["wk"] = x.dt.dt.to_period("W").astype(str)
    weeks = sorted(x.wk.unique())
    for app in ("underdog", "sleeper", "fliff"):
        a = x[x.app == app]
        a = a[a.side == "U"]
        if app == "fliff":
            a = a.copy(); a["cls"] = "one"
        pools = {}
        variants = [("raw", None, None), ("expanding", None, None), ("last30", 30, None), ("last45", 45, None), ("last60", 60, None),
                    ("half-life 30", None, 30), ("half-life 15", None, 15)]
        for name, win, hl in variants:
            parts = []
            for wk in weeks[2:]:
                cur = a[a.wk == wk].copy()
                if not len(cur):
                    continue
                if name != "raw":
                    start = cur.dt.min()
                    past = a[(a.dt < start) & a.st.isin(["W", "L"])]
                    if win:
                        past = past[past.dt >= start - pd.Timedelta(days=win)]
                    w = np.ones(len(past)) if not hl else .5 ** ((start - past.dt).dt.days.values / hl)
                    past = past.assign(w=w, lg=logit(past.pw.values), y=(past.st == "W").astype(float))
                    g = offset(past.lg.values, past.y.values, past.w.values, 200)
                    off = {key: g + offset(v.lg.values + g, v.y.values, v.w.values, 300) for key, v in past.groupby(["fam", "cls"])}
                    o = np.array([off.get((f, c), g) for f, c in zip(cur.fam, cur.cls)])
                    cur["pw"] = 1 / (1 + np.exp(-(logit(cur.pw.values) + o)))
                parts.append(cur)
            y = pd.concat(parts)
            pools[name] = (pool_of(to_cands(y)), slate_df(y))
        rr = legroi(pools["raw"][0])
        for name, (P, sl) in pools.items():
            r = legroi(P)
            emit("t7", app=app, variant=name, all=ci(r), h1=ci(r, h1), h2=ci(r, h2), diff_vs_raw=diff_ci(r, rr), diff_h2=diff_ci(r, rr, h2))
            slips_eval("t7_slips", f"{app} {name}", P, app, *STRUCT[app][0], sl, G=20, full=True)


def quota_pick(legs, q_fam, q_game, n=10):
    fam, game, out = {}, {}, []
    for l in legs:
        f = FAM.get(l.prop, "other")
        if fam.get(f, 0) >= q_fam or game.get(l.game, 0) >= q_game:
            continue
        fam[f] = fam.get(f, 0) + 1; game[l.game] = game.get(l.game, 0) + 1
        out.append(l)
        if len(out) == n:
            break
    return out


def pair_slips(legs, K, P, q_stat):
    """greedy pairs by slip EV (product of p x mult), leg once, two teams and two games, at most q_stat legs of a stat family a day."""
    ev = {l.key: P[(l.d, l.app, l.nk, l.prop, l.line, l.side)] * l.m for l in legs}
    pairs = sorted(itertools.combinations(legs, 2), key=lambda s: -ev[s[0].key] * ev[s[1].key])
    used, fam, out = set(), {}, []
    for a, b in pairs:
        if len(out) >= K:
            break
        if a.nk in used or b.nk in used or a.team == b.team or a.game == b.game:
            continue
        fa, fb = FAM.get(a.prop, "other"), FAM.get(b.prop, "other")
        if fam.get(fa, 0) + 1 > q_stat or fam.get(fb, 0) + 1 + (fa == fb) > q_stat:
            continue
        used |= {a.nk, b.nk}
        fam[fa] = fam.get(fa, 0) + 1; fam[fb] = fam.get(fb, 0) + 1
        out.append((a, b))
    return out


def ev_of(slips_by_day, perm=None):
    out = {}
    for d, slips in slips_by_day.items():
        net = 0.0
        for s in slips:
            legs = s
            if perm is not None:
                legs = []
                for l in s:
                    c = S7.Leg(l.app, l.d, l.nk, l.prop, l.line, l.side, l.m, l.team, l.game, perm[(l.app, l.d)].get(l.key, l.st))
                    legs.append(c)
            net += S7.settle(legs[0].app, "standard" if legs[0].app == "underdog" else "max", list(legs), d) - 1
        if slips:
            out[d] = (net, len(slips), 0)
    return out


def stage_t8(df):
    PROB = {(r.d, r.app, r.nk, r.prop, r.line, r.side): r.pw for r in df.itertuples(index=False)}
    for app in ("underdog", "sleeper", "fliff"):
        x = df[(df.app == app) & (df.side == "U") & (~df["alt"])]
        P30 = {d: v[:40] for d, v in pool_of(to_cands(x)).items()}
        var = {}
        base = {d: v[:10] for d, v in P30.items()}

        def randpairs(legs, d):
            out = []
            for g in range(8):
                r = np.random.default_rng([g, int(d.replace("-", ""))])
                order = [legs[i] for i in r.permutation(len(legs))]
                while len(order) >= 2:
                    a = order.pop(0)
                    j = next((i for i, b in enumerate(order) if b.game != a.game and b.team != a.team), None)
                    if j is not None:
                        out.append((a, order.pop(j)))
            return out

        var["base top10"] = {d: randpairs(v, d) for d, v in base.items()}
        for qf, qg in itertools.product((2, 3, 4, 6, 99), (2, 3, 99)):
            if (qf, qg) == (99, 99):
                continue
            var[f"top10 quota stat<={qf} game<={qg}"] = {d: randpairs(quota_pick(v, qf, qg), d) for d, v in P30.items()}
        K = {d: max(1, min(5, int(round(len(v) / 8)))) for d, v in var["base top10"].items()}
        for qs in (1, 2, 4, 99):
            var[f"EV pairs stat<={qs}"] = {d: pair_slips(v[:30], K.get(d, 0), PROB, qs) for d, v in P30.items()}
        eras = [("26-27 H1", lambda d: "2026-07-01" <= d < H), ("26-27 H2", h2)]
        if app == "underdog":
            eras = [("24-26", lambda d: d < "2026-07-01")] + eras
        R = {n: ev_of(v) for n, v in var.items()}
        for n, r in R.items():
            emit("t8", app=app, variant=n, eras={e: ci(r, f) for e, f in eras}, all2627=ci(r, lambda d: d >= "2026-07-01"),
                 diff=diff_ci(r, R["base top10"], lambda d: d >= "2026-07-01"))
        sel = eras[0][1]
        best = max((n for n in R if n != "base top10"), key=lambda n: (ci(R[n], sel) or {"roi": -9})["roi"])
        # shuffle null on the best: permute outcomes among each day's pool, take the chosen variant's gain in H2
        null = []
        t = lambda R_, f: (ci(R_, f, B=10) or {"roi": 0})["roi"]
        rng = np.random.default_rng(17)
        for i in range(200):
            perm = {}
            for d, v in P30.items():
                if d < H:
                    continue
                st = [l.st for l in v]
                perm[(app, d)] = {l.key: st[j] for l, j in zip(v, rng.permutation(len(v)))}
            vb = {d: v for d, v in var[best].items() if d >= H}
            bb = {d: v for d, v in var["base top10"].items() if d >= H}
            null.append(t(ev_of(vb, perm), h2) - t(ev_of(bb, perm), h2))
        obs = t(R[best], h2) - t(R["base top10"], h2)
        emit("t8_best", app=app, variants=len(R) - 1, chosen_on=eras[0][0], best=best, h2_gain=obs, p=float(np.mean(np.array(null) >= obs)),
             diff_h2=diff_ci(R[best], R["base top10"], h2))


def stage_t11(df):
    x = df[(df.app == "underdog") & (df.side == "U") & (~df["alt"])]
    P = pool_of(to_cands(x))
    days = sorted(P)
    BASE = {2: 3, 3: 6, 4: 10, 5: 20, 6: 35, 7: 65, 8: 120, 9: 225, 10: 425, 11: 1000}
    rng = np.random.default_rng(23)

    def chain(seq, i, k):
        """opening = two legs (two teams) of day i, then one leg a day; void/tie in the opening = refund, later void replaced."""
        d0, a, b = seq[i]
        if a.st not in ("W", "L") or b.st not in ("W", "L"):
            return 1.0, i + 1
        if a.st == "L" or b.st == "L":
            return 0.0, i + 1
        got, mult, j, last = 2, a.m * b.m, i + 1, pd.Timestamp(d0)
        while got < k and j < len(seq):
            d, l, _ = seq[j]
            if (pd.Timestamp(d) - last).days > 10:
                return None, j
            last = pd.Timestamp(d)
            if l.st == "L":
                return 0.0, j + 1
            if l.st == "W":
                got += 1; mult *= l.m
            j += 1
        return (BASE[k] * mult, j) if got >= k else (None, len(seq))

    def seq_of(rank, sel, random=False):
        out = []
        for d in days:
            if not sel(d):
                continue
            v = P[d]
            if random:
                v = [v[i] for i in rng.permutation(len(v[:40]))]
            if len(v) > rank:
                a = v[rank]
                b = next((l for i, l in enumerate(v) if i != rank and l.team != a.team), None)
                if b is not None:
                    out.append((d, a, b))
        return out

    eras = [("24-25", lambda d: d < "2025-07-01"), ("25-26", lambda d: "2025-07-01" <= d < "2026-07-01"), ("26-27", lambda d: d >= "2026-07-01"),
            ("pooled", lambda d: True)]
    for rank in (0, 1, 2):
        for era, sel in eras:
            s = seq_of(rank, sel)
            hit = float(np.mean([l.st == "W" for _, l, _ in s if l.st in ("W", "L")]))
            for k in (2, 3, 4, 5, 6, 8, 11):
                rets = [chain(s, i, k)[0] for i in range(len(s))]
                v = np.array([r - 1 for r in rets if r is not None])
                if len(v) < 10:
                    continue
                L = 10
                st = rng.integers(0, len(v), (2000, len(v) // L + 1))
                ix = ((st[:, :, None] + np.arange(L)) % len(v)).reshape(2000, -1)[:, :len(v)]
                bs = v[ix].mean(1)
                i = n = 0; profit = 0.0; eq = []; wins = 0
                while i < len(s):
                    r, j = chain(s, i, k)
                    if r is None:
                        i = j
                        continue
                    profit += r - 1; n += 1; wins += r > 1; eq.append(profit); i = j
                dd = float(np.max(np.maximum.accumulate(np.maximum(eq, 0)) - eq)) if eq else 0
                null = []
                for _ in range(60):
                    rs = seq_of(rank, sel, random=True)
                    vv = [chain(rs, i2, k)[0] for i2 in range(len(rs))]
                    null.append(float(np.mean([r - 1 for r in vv if r is not None])))
                emit("t11_chain", rank=rank + 1, era=era, k=k, leg_hit=hit, starts=len(v), ev_all_starts=float(v.mean()),
                     lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)), seq_entries=n, seq_wins=wins,
                     seq_profit_units=profit, seq_dd_units=dd, null_mean=float(np.mean(null)), p=float(np.mean(np.array(null) >= v.mean())))
    for k, t in ((2, "standard"), (3, "standard"), (5, "standard"), (6, "standard"), (5, "flex"), (6, "flex")):
        for era, sel in eras:
            v = {}
            for d in days:
                if not sel(d):
                    continue
                legs = P[d][:k]
                if len(legs) < k or len({l.team for l in legs}) < 2:
                    continue
                net = S7.settle("underdog", t, legs, d) - 1
                v[d] = (net, 1, int(net > 0))
            r = ci(v)
            if r:
                emit("t11_sameday", era=era, k=k, structure=t, **r)


ALTKEY = {}


def stage_t9():
    for app, lt, special, n, settled, w, mult, pm in q(f"""SELECT app, line_type, special, count(*),
        count(*) FILTER (WHERE won IS NOT NULL AND NOT coalesce(void,false)), sum(won) FILTER (WHERE NOT coalesce(void,false)),
        avg(coalesce(promo_mult, mult)), count(*) FILTER (WHERE promo_mult IS NOT NULL)
        FROM {S}x2_legs WHERE game_date>=%s AND (special=4 OR line_type='promo' OR promo_mult IS NOT NULL) GROUP BY 1,2,3 ORDER BY 1,2,3""", (START,)):
        emit("t9_group", app=app, line_type=lt, special=special, legs=n, settled=settled, wins=int(w or 0), avg_mult=float(mult) if mult else None,
             with_promo_mult=pm)
    rows = q(f"""SELECT app, game_date::text, line_type, side, won, coalesce(promo_mult, mult), promo_mult IS NOT NULL FROM {S}x2_legs
        WHERE game_date>=%s AND (special=4 OR line_type='promo' OR promo_mult IS NOT NULL) AND won IS NOT NULL AND NOT coalesce(void,false)""", (START,))
    g = {}
    for app, d, lt, side, won, m, pm in rows:
        g.setdefault((app, "promo line" if lt == "promo" else ("promo mult" if pm else "flash line type " + str(lt))), []).append((d, won, float(m) if m else None))
    for (app, kind), v in g.items():
        hit = {}
        roi = {}
        be = 6 ** (-1 / 3)
        for d, won, m in v:
            a = hit.get(d, (0, 0, 0)); hit[d] = (a[0] + won, a[1] + 1, a[2] + won)
            if app == "sleeper" and m:
                b = roi.get(d, (0, 0, 0)); roi[d] = (b[0] + (m if won else 0) - 1, b[1] + 1, b[2] + won)
            elif app == "prizepicks":
                b = roi.get(d, (0, 0, 0)); roi[d] = (b[0] + (won / be) - 1, b[1] + 1, b[2] + won)
        emit("t9", app=app, kind=kind, n=len(v), hit=ci(hit), value=ci(roi) if roi else None)


def stage_legs():
    try:
        stage_t9()
    except Exception:
        emit("error", where="t9", tb=traceback.format_exc()[-800:])
    flush()
    df = load_legs()
    for (app, d), v in df[df["alt"]].groupby(["app", "d"]):
        ALTKEY[(app, d)] = {(r.nk, r.prop, r.line, r.side) for r in v.itertuples(index=False)}
    for name, fn in (("t5", stage_t5), ("t7", stage_t7), ("t8", stage_t8), ("t11", stage_t11)):
        STAGE[0] = name
        try:
            fn(df)
        except Exception:
            emit("error", where=name, tb=traceback.format_exc()[-1200:])
        flush()
        log("done", name)


# ------------------------------------------------------------------ T4 / T6 / T10 : slate
def stage_slate():
    udv = S8.raw_udv(CONN)
    S8.GR.update(S8.raw_grades(CONN))
    pools, slate = S8.load("drop", CONN, udv)
    days = S7.season_days(slate)
    D = S8.sets()

    def clusters(Sm, Nm, ds, how, B=4000):
        key = [d if how == "day" else (str(pd.Timestamp(d).isocalendar()[0]) + "-" + str(pd.Timestamp(d).isocalendar()[1]) if how == "week" else d[:7])
               for d in ds]
        g = pd.DataFrame(dict(k=key, s=Sm, n=Nm)).groupby("k")[["s", "n"]].sum()
        g = g[g.s > 0]
        rng = np.random.default_rng(3)
        ix = rng.integers(0, len(g), (B, len(g)))
        bs = g.n.values[ix].sum(1) / g.s.values[ix].sum(1)
        return dict(clusters=len(g), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)), p_neg=float(np.mean(bs <= 0)))

    def t4(label, Z):
        S_, N_ = Z["today"]["S"].sum(0).mean(0), Z["today"]["N"].sum(0).mean(0)
        for per, a, b in (("26-27", "2026-07-01", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")):
            m = np.array([a <= d <= b for d in days]) & (S_ > 0)
            if m.sum() < 5:
                continue
            ds = [d for d, x in zip(days, m) if x]
            emit("t4", name=label, period=per, roi=float(N_[m].sum() / S_[m].sum()), day=clusters(S_[m], N_[m], ds, "day"),
                 week=clusters(S_[m], N_[m], ds, "week"), month=clusters(S_[m], N_[m], ds, "month"))

    # sets: T4 and T10
    for name, sd in D.items():
        nm, Z, slips = S8.run([(name, sd)], pools, slate, 40, days, keep=True)
        t4(name, Z)
        sl = [x for x in slips if x[1] >= "2026-07-01"]
        if not sl:
            continue
        stake = S7.STAKE[sd.app]
        V = np.array([x[5] / stake + 1 for x in sl])
        ng = len({x[0] for x in sl})
        ndays = len({x[1] for x in sl})
        spd = len(sl) / ng / ndays
        emit("t10", set=name, app=sd.app, stake=stake, slips_per_day=spd, days=ndays, mean_return=float(V.mean()),
             roi=float(V.mean() - 1), p_win=float(np.mean(V > 1 + 1e-9)), p_zero=float(np.mean(V <= 1e-9)),
             mean_profit_part=float(np.mean(np.maximum(V - 1, 0))), mean_payout_if_win=float(V[V > 1 + 1e-9].mean()) if (V > 1).any() else 0)
    flush()
    for label, ps in S8.portfolios().items():
        nm, Z, _ = S8.run(ps, pools, slate, 60, days, per_set=True)
        t4(label, Z)
    flush()
    # T6: depth bands and allocation
    bands = {"UV2": (D["UV2"], 3), "F2": (D["F2"], 4), "F3": (D["F3"].but(n=15), 3), "UVF4r": (D["UVF4r"], 3), "P5a": (D["P5a"], 2),
             "P5b": (D["P5b"], 2), "S1": (D["S1"], 3)}
    M = {}
    for name, (sd, nb) in bands.items():
        width = sd.n
        for b in range(nb):
            key = f"{name}_b{b+1}"
            pools[key] = {d: v[b * width:(b + 1) * width] for d, v in pools[sd.pool].items() if len(v) > b * width}
            nm, Z, _ = S8.run([(key, sd.but(pool=key))], pools, slate, 40, days)
            z = Z["today"]
            M[(name, b)] = (z["S"][0], z["N"][0], z["C"][0])
            for per, f in (("26-27", lambda d: d >= "2026-07-01"), ("H1", lambda d: "2026-07-01" <= d < H), ("H2", h2), ("pooled", lambda d: True)):
                m = np.array([f(d) for d in days])
                Sm, Nm = z["S"][0][:, m].mean(0), z["N"][0][:, m].mean(0)
                if Sm.sum() <= 0:
                    continue
                on = Sm > 0
                rng = np.random.default_rng(3)
                ix = rng.integers(0, on.sum(), (2000, on.sum()))
                bs = Nm[on][ix].sum(1) / Sm[on][ix].sum(1)
                eq = np.cumsum(z["N"][0][:, m], 1)
                dd = float((np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1).mean())
                emit("t6_band", set=name, band=b + 1, ranks=f"{b*width+1}-{(b+1)*width}", period=per, slips_day=float(z["C"][0][:, m].sum() / 40 / on.sum()),
                     stake_day=float(Sm[on].mean()), roi=float(Nm.sum() / Sm.sum()), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)),
                     profit=float(Nm.sum()), dd=dd)
        flush()
    # allocation: number of bands per set (0..nb); chosen on 26-27 first half (max profit with drawdown <= equal coverage), read on the second
    names = list(bands)
    opts = [range(0, bands[n][1] + 1) for n in names]
    h1m = np.array(["2026-07-01" <= d < H for d in days]); h2m = np.array([d >= H for d in days]); allm = h1m | h2m

    def stats(a, m):
        S_ = sum(M[(n, b)][0][:, m] for n, c in zip(names, a) for b in range(c))
        N_ = sum(M[(n, b)][1][:, m] for n, c in zip(names, a) for b in range(c))
        C_ = sum(M[(n, b)][2][:, m] for n, c in zip(names, a) for b in range(c))
        eq = np.cumsum(N_, 1)
        dd = float((np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1).mean())
        on = S_.mean(0) > 0
        return dict(profit=float(N_.sum(1).mean()), roi=float(N_.sum() / S_.sum()), dd=dd, stake_day=float(S_.mean(0)[on].mean()),
                    slips_day=float(C_.mean(0)[on].mean()))

    equal = tuple(1 for _ in names)
    allc = [a for a in itertools.product(*opts) if any(a)]
    st1 = {a: stats(a, h1m) for a in allc}
    emit("t6_equal", alloc=dict(zip(names, equal)), h1=st1[equal], h2=stats(equal, h2m), all=stats(equal, allm), variants=len(allc))
    for mult in (1.0, 1.5, 2.0):
        cap = st1[equal]["dd"] * mult
        ok = [a for a in allc if st1[a]["dd"] <= cap + 1e-9]
        best = max(ok, key=lambda a: st1[a]["profit"])
        emit("t6_alloc", dd_cap_x=mult, alloc=dict(zip(names, best)), h1=st1[best], h2=stats(best, h2m), all=stats(best, allm))


def main():
    global CONN
    import psycopg
    CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    CONN.execute("SET statement_timeout = '900s'")
    CONN.execute("SET max_parallel_workers_per_gather = 0")
    CONN.execute(f"CREATE TABLE IF NOT EXISTS {S}x2_btest10_out (id serial, stage text, section text, data jsonb)")
    stages = os.environ.get("STAGES", "late,drift,legs,slate").split(",")
    for s in stages:
        STAGE[0] = s
        names = ["t5", "t7", "t8", "t11"] if s == "legs" else []
        CONN.execute(f"DELETE FROM {S}x2_btest10_out WHERE stage = ANY(%s)", ([s] + names,))
        try:
            {"late": stage_late, "drift": stage_drift, "legs": stage_legs, "slate": stage_slate}[s]()
        except Exception:
            STAGE[0] = s
            emit("error", where=s, tb=traceback.format_exc()[-1500:])
        STAGE[0] = s
        flush()
        log("stage done", s)


if __name__ == "__main__":
    main()
