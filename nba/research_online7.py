#!/usr/bin/env python3
"""RESEARCH round 7 (ONLINE front). Writes ONLY nba_research.x_online7_out, x_online_flag_eval (+view x_online_flags_eval_v), x_online_daily.
MODE=trav  : task 2. Travel / time-zone / rest-in-city flags, PRE-REGISTERED (see PREREG below, logged to x_online7_out before any result), tested in the R5 slip framework
             (placeable-only sets UD4r UD2r PP5 + reference UD4 UD2; playoff window 2026-04-13..2026-10-15 removed; static veto + expanding-window walk-forward veto + 20 placebos).
MODE=ref   : task 4. Referee-crew tendency (nba_ref.official_tendency, built 2026-09-23 = before any 26/27 game, so no look-ahead) as leg-level shadow factor, 26/27 only.
MODE=eval  : tasks 3 + 5. Out-of-sample evaluation of shadow flags on graded final_slips legs (2026-12-18 onward; legs_graded ends 12-16) and the late in-sample window 12-10..12-16;
             writes x_online_flag_eval, x_online_daily and view x_online_flags_eval_v.   Env: MODE, SETS, NPS, B, RUNTAG"""
import os, bisect, collections, datetime as dt, math, json, random
import numpy as np, psycopg
from zoneinfo import ZoneInfo
import research_online5 as R5

D = dt.date.fromisoformat
MODE = os.environ.get("MODE", "trav"); TAGN = os.environ.get("RUNTAG", "r7_" + MODE)
OUT7 = []
def P7(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); OUT7.append(s)
R5.P = P7
PLO, PHI = D("2026-04-13"), D("2026-10-15")      # play-in + playoffs + offseason: skipped
def inplay(d): return not (PLO <= d <= PHI)

PREREG = """PREREG r7 2026-12-22 (written before any r7 result is computed). Unit = slip-level Over veto (flagged Over leg removed from candidate pool, swap = next qualified) unless 'boost'.
Flags (fixed thresholds, no tuning): T1 east shift>=2h & gap<=1d | T2 east>=3h & gap<=2d | T3 miles>=1000 & gap<=1d | T4 miles>=1500 & gap<=2d | T5 away team body clock >=2h earlier than venue (bc<=-2) |
T6 away team body clock >=2h later than venue (bc>=2) | T7 away, first game of trip (venue differs from previous venue), gap<=1d | T8 CONTROL: miles>=1500 & gap>=3d (rested long haul; expected null).
Boosts (Under key x1.03): T1 T3 T7. Sets: placeable-only UD4r UD2r PP5 (primary), UD4 UD2 (reference). Playoffs/play-in/offseason removed. Walk-forward = expanding-window veto that activates only when prior flagged Over legs (n>=30) have lower value than prior unflagged Over legs.
Adoption rule: dU>0 in BOTH 25/26 and 26/27, 90% day-block CI excludes 0, <=2/20 placebos >= actual, n flagged >=60 per season, and the T8 control must NOT also pass. Everything else = SHADOW or REJECT. 26/27 has ~60 days so 'adopt' is not expected.
REF flags (26/27 only, leg level): crew mean pf_delta (official_tendency) >=+0.35 HI / <=-0.35 LO, same for fta; by side; residual = won - hre, 90% day-block CI."""

# team -> (tz name, lat, lon): hardcoded arena map (canonical abbreviations of research_online5.CANON)
ET, CT, MT, PT = "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles"
GEO = {"ATL": (ET, 33.757, -84.396), "BOS": (ET, 42.366, -71.062), "BKN": (ET, 40.683, -73.975), "CHA": (ET, 35.225, -80.839), "CHI": (CT, 41.881, -87.674),
       "CLE": (ET, 41.496, -81.688), "DAL": (CT, 32.790, -96.810), "DEN": (MT, 39.749, -105.008), "DET": (ET, 42.341, -83.055), "GSW": (PT, 37.768, -122.388),
       "HOU": (CT, 29.751, -95.362), "IND": (ET, 39.764, -86.156), "LAC": (PT, 34.043, -118.267), "LAL": (PT, 34.043, -118.267), "MEM": (CT, 35.138, -90.051),
       "MIA": (ET, 25.781, -80.187), "MIL": (CT, 43.045, -87.917), "MIN": (CT, 44.980, -93.276), "NOP": (CT, 29.949, -90.082), "NYK": (ET, 40.751, -73.994),
       "OKC": (CT, 35.463, -97.515), "ORL": (ET, 28.539, -81.384), "PHI": (ET, 39.901, -75.172), "PHX": ("America/Phoenix", 33.446, -112.071), "POR": (PT, 45.532, -122.667),
       "SAC": (PT, 38.580, -121.500), "SAS": (CT, 29.427, -98.438), "TOR": ("America/Toronto", 43.643, -79.379), "UTA": (MT, 40.768, -111.901), "WAS": (ET, 38.898, -77.021)}
_OFF = {}
def off(ab, d):
    k = (ab, d)
    if k not in _OFF: _OFF[k] = ZoneInfo(GEO[ab][0]).utcoffset(dt.datetime(d.year, d.month, d.day, 12)).total_seconds() / 3600
    return _OFF[k]
def miles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (GEO[a][1], GEO[a][2], GEO[b][1], GEO[b][2]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))

class Ctx: pass
def load_ctx(conn, need_ref=True):
    x = Ctx(); x.G = collections.defaultdict(list); x.TD = collections.defaultdict(list); x.VEN = {}
    for pid, d, mi, mu, pts, reb, ast, oreb, f3, stl, bkk, tov in conn.execute("""select replace(player_id,'nba_',''), game_date, min, matchup, pts, reb, ast, oreb, fg3m, stl, blk, tov
            from nba_stats.player_game_log where game_date>=date '2025-04-01' and min is not null order by game_date"""):
        home = " vs. " in mu; ab = R5.ABB.get(mu.split()[0], mu.split()[0]); opp = R5.ABB.get(mu.split()[-1], mu.split()[-1])
        v = {"points": pts, "rebounds": reb, "assists": ast, "oreb": oreb, "threes_made": f3, "steals": stl, "blocks": bkk, "turnovers": tov,
             "pra": (pts or 0) + (reb or 0) + (ast or 0), "pts_reb": (pts or 0) + (reb or 0), "pts_ast": (pts or 0) + (ast or 0), "reb_ast": (reb or 0) + (ast or 0), "stocks": (stl or 0) + (bkk or 0)}
        x.G[pid].append((d, float(mi), ab, opp, home, {k: (None if y is None else float(y)) for k, y in v.items()}))
        if (ab, d) not in x.VEN: x.VEN[(ab, d)] = (home, opp); x.TD[ab].append(d)
    for ab in x.TD: x.TD[ab] = sorted(set(x.TD[ab]))
    x.GD = {p: [r[0] for r in L] for p, L in x.G.items()}
    import statistics as st
    spr = collections.defaultdict(list)
    for d, h, a, m, o, p in conn.execute("select game_date,home_team,away_team,market,outcome,point from nba_market.game_lines_snapshots where snapshot_label='morning' and market='spreads' and point is not null and game_date>=date '2025-07-01'"):
        c = R5.CANON.get(h)
        if c and o == h: spr[(d, c)].append(float(p))
    x.SPR = {k: st.median(v) for k, v in spr.items()}
    x.TIP = {}
    for d, mu, gt in conn.execute("select game_date, matchup, min(game_time) from nba_daily.injury_report_snapshots where game_date>=date '2025-10-01' and game_time ~ '^[0-9]+:[0-9]+$' group by 1,2"):
        h_, m_ = [int(y) for y in gt.split(":")]; h_ = h_ + 12 if h_ <= 11 else h_
        a, b = mu.split("@"); x.TIP[(d, R5.ABB.get(b, b))] = h_ + m_ / 60; x.TIP[(d, R5.ABB.get(a, a))] = h_ + m_ / 60
    x.REF = {}
    if need_ref:
        try:
            tend = {}
            for nm, pf, fta, lpf, lfta in conn.execute("select lower(full_name), pf_shrunk, fta_shrunk, league_pf, league_fta from nba_ref.official_tendency"):
                tend[nm] = (float(pf) - float(lpf), float(fta) - float(lfta))
            cr = collections.defaultdict(list)
            for d, mu, on in conn.execute("select game_date, matchup, official_name from nba_ref.referee_assignments where game_date>=date '2026-10-01'"):
                if on and on.lower() in tend and "@" in mu:
                    a, h = [y.strip() for y in mu.split("@")]; cr[(d, R5.ABB.get(a, a), R5.ABB.get(h, h))].append(tend[on.lower()])
            for k, L in cr.items():
                if len(L) >= 2: x.REF[k] = (float(np.mean([y[0] for y in L])), float(np.mean([y[1] for y in L])), len(L))
        except Exception as e: P7(f"REFLOADFAIL {e}")
    P7(f"CTX players={len(x.G)} teams={len(x.TD)} spreads={len(x.SPR)} tips={len(x.TIP)} crews={len(x.REF)}")
    return x

def feats(x, pid, d, prop):
    f = {}; gl = x.G.get(pid)
    if not gl: return f
    gd = x.GD[pid]; i = bisect.bisect_left(gd, d)
    if i >= len(gd) or gd[i] != d: return f
    ab, opp, home = gl[i][2], gl[i][3], gl[i][4]; vt = ab if home else opp; awy = opp if home else ab
    f["away"] = not home
    sp = x.SPR.get((d, vt))
    if sp is not None: f["asp"] = abs(sp); f["fav"] = (sp if home else -sp) < 0
    prev = gl[max(0, i - 20):i]
    if len(prev) >= 15:
        a20 = np.mean([r[5][prop] for r in prev if r[5].get(prop) is not None] or [np.nan]); a5 = np.mean([r[5][prop] for r in prev[-5:] if r[5].get(prop) is not None] or [np.nan])
        if a20 and a20 > 0 and not np.isnan(a5): f["ratio"] = a5 / a20
    td = x.TD.get(ab, []); j = bisect.bisect_left(td, d)
    if j > 0:
        pg = td[j - 1]; gap = (d - pg).days; f["gap"] = gap; f["b2b"] = gap == 1
        f["g4"] = sum(1 for y in td[max(0, j - 3):j] if (d - y).days <= 3) + 1
        f["g6"] = sum(1 for y in td[max(0, j - 5):j] if (d - y).days <= 5) + 1
        pv = x.VEN.get((ab, pg))
        if pv and ab in GEO:
            pvt = ab if pv[0] else pv[1]
            if pvt in GEO and vt in GEO:
                f["miles"] = miles(pvt, vt); f["shift"] = off(vt, d) - off(pvt, pg); f["tripfirst"] = (not home) and pvt != vt
    if ab in GEO and vt in GEO: f["bc"] = off(ab, d) - off(vt, d)
    f["tip"] = x.TIP.get((d, ab))
    cr = x.REF.get((d, awy, vt))
    if cr: f["crewpf"], f["crewfta"] = cr[0], cr[1]
    return f

OV, UN = "Over", "Under"
G_ = lambda f, k, dflt=None: f.get(k, dflt)
TRAV = {  # name: (pred(f), elig(f))
 "T1 east>=2h gap<=1": (lambda f: f.get("shift", 0) >= 2 and f.get("gap", 9) <= 1, lambda f: "shift" in f),
 "T2 east>=3h gap<=2": (lambda f: f.get("shift", 0) >= 3 and f.get("gap", 9) <= 2, lambda f: "shift" in f),
 "T3 miles>=1000 gap<=1": (lambda f: f.get("miles", 0) >= 1000 and f.get("gap", 9) <= 1, lambda f: "miles" in f),
 "T4 miles>=1500 gap<=2": (lambda f: f.get("miles", 0) >= 1500 and f.get("gap", 9) <= 2, lambda f: "miles" in f),
 "T5 away body clock early bc<=-2": (lambda f: f.get("away") is True and f.get("bc", 0) <= -2, lambda f: "bc" in f),
 "T6 away body clock late bc>=2": (lambda f: f.get("away") is True and f.get("bc", 0) >= 2, lambda f: "bc" in f),
 "T7 trip-first away gap<=1": (lambda f: f.get("tripfirst") is True and f.get("gap", 9) <= 1, lambda f: "tripfirst" in f),
 "T8 CONTROL miles>=1500 gap>=3": (lambda f: f.get("miles", 0) >= 1500 and f.get("gap", 0) >= 3, lambda f: "miles" in f),
}
BOOSTT = ["T1 east>=2h gap<=1", "T3 miles>=1000 gap<=1", "T7 trip-first away gap<=1"]
SHADOW = {  # round-6 in-sample shadow ideas (Over veto): name -> (pred, elig)
 "S1 tip<17ET Over veto": (lambda f: (f.get("tip") or 99) < 17, lambda f: f.get("tip") is not None),
 "S2 tip<19ET Over veto": (lambda f: (f.get("tip") or 99) < 19, lambda f: f.get("tip") is not None),
 "S3 3-in-4 Over veto": (lambda f: f.get("g4", 0) >= 3, lambda f: "g4" in f),
 "S4 team b2b Over veto": (lambda f: f.get("b2b") is True, lambda f: "b2b" in f),
 "S5 |spread|>=8 Over veto": (lambda f: f.get("asp", 0) >= 8, lambda f: "asp" in f),
 "S6 hot L5/L20>=1.3 Over veto": (lambda f: f.get("ratio", 0) >= 1.3, lambda f: "ratio" in f),
 "S7 4-in-6 Over veto": (lambda f: f.get("g6", 0) >= 4, lambda f: "g6" in f),
}
ALLF = dict(TRAV); ALLF.update(SHADOW)
NONPTS = ("rebounds", "assists", "threes_made", "steals", "blocks", "reb_ast", "stocks", "turnovers", "oreb")
REFF = {  # side-specific (also exploratory forward-tracked flags)
 "E1 4-in-6 Under (boost, exploratory)": (lambda c: c["f"].get("g6", 0) >= 4, lambda c: c["side"] == UN and "g6" in c["f"]),
 "E2 3-in-4 Under (boost, exploratory)": (lambda c: c["f"].get("g4", 0) >= 3, lambda c: c["side"] == UN and "g4" in c["f"]),
 "E3 away body clock late Over (reverse of T6, exploratory)": (lambda c: c["f"].get("away") is True and c["f"].get("bc", 0) >= 2, lambda c: c["side"] == OV and "bc" in c["f"]),
 "R1 crew pf HI, Under non-pts": (lambda c: c["f"].get("crewpf", 0) >= .35, lambda c: c["side"] == UN and c["prop"] in NONPTS and "crewpf" in c["f"]),
 "R2 crew pf LO, Over non-pts": (lambda c: c["f"].get("crewpf", 0) <= -.35, lambda c: c["side"] == OV and c["prop"] in NONPTS and "crewpf" in c["f"]),
 "R3 crew pf HI, Over non-pts": (lambda c: c["f"].get("crewpf", 0) >= .35, lambda c: c["side"] == OV and c["prop"] in NONPTS and "crewpf" in c["f"]),
}

def wf_state(allc, fl, el, minn=30):
    by = collections.defaultdict(list)
    for c in allc:
        if c["side"] == OV and el(c): by[c["d"]].append(c)
    stt = {}; nf = sf = nr = sr = 0.0
    for d in sorted(by):
        stt[d] = (nf, sf / nf if nf else 0.0, nr, sr / nr if nr else 0.0)
        for c in by[d]:
            v = c["won"] * c["mm"]
            if fl(c): nf += 1; sf += v
            else: nr += 1; sr += v
    return stt

def trav_mode(conn, tmm, Rw, x):
    for nm in os.environ.get("SETS", "UD4r,UD2r,PP5,UD4,UD2").split(","):
        app, size, ns, T, RK, lts = R5.SETS[nm]; day = R5.pool(Rw[app], app, tmm, T, RK, lts)
        day = {d: L for d, L in day.items() if inplay(d)}; days = sorted(day); allc = [c for L in day.values() for c in L]
        for c in allc: c["f"] = feats(x, c["pid"], c["d"], c["prop"])
        cov = collections.Counter(k for c in allc for k in c["f"] if c["f"][k] is not None)
        base = R5.run(day, app, size, ns); b = R5.summ(base[0], base[1], days)
        P7(f"BASE|{nm}|days={len(days)}|cands={len(allc)}|cov={dict(cov)}|slips={b['sl']}|ROI={b['roi']:+.1f}|25/26={b['r1']:+.1f}|26/27={b['r2']:+.1f}|lose={b['ld']:.0f}%|run={b['run']}|DD={b['dd']:.1f}|units={b['u']:+.1f}")
        flagset = ALLF if (MODE == "trav" and not os.environ.get("EXPLONLY")) else {}
        for fn, (pr, el) in flagset.items():
            fl = (lambda c, pr=pr: c["side"] == OV and pr(c["f"])); elg = (lambda c, el=el: c["side"] == OV and el(c["f"]))
            for k in (1, 2):
                a = [c for c in allc if elg(c) and fl(c) and R5.blk(c["d"]) == k]; z = [c for c in allc if elg(c) and not fl(c) and R5.blk(c["d"]) == k]
                if len(a) >= 5 and z: P7(f"LEG|{nm}|{fn}|season {k}|n={len(a)} wr={np.mean([c['won'] for c in a]):.3f} v={np.mean([c['won']*c['mm'] for c in a]):.3f} | rest n={len(z)} wr={np.mean([c['won'] for c in z]):.3f} v={np.mean([c['won']*c['mm'] for c in z]):.3f}")
            R5.report(nm, fn + " | Over veto", day, app, size, ns, base, days, veto=fl, elig=elg, flag=fl)
            stt = wf_state(allc, fl, elg)
            wv = (lambda c, fl=fl, stt=stt: fl(c) and c["d"] in stt and stt[c["d"]][0] >= 30 and stt[c["d"]][1] < stt[c["d"]][3])
            R5.report(nm, fn + " | WALK-FORWARD Over veto", day, app, size, ns, base, days, veto=wv, elig=elg, flag=wv)
        if os.environ.get("EXPL"):   # EXPLORATORY (not pre-registered; chosen after the wide leg-level result): Under boosts on schedule-density flags, Over boost on reversed T6
            for fn, sd in (("S7 4-in-6 Over veto", UN), ("S3 3-in-4 Over veto", UN), ("T6 away body clock late bc>=2", OV), ("S4 team b2b Over veto", UN)):
                pr, el = ALLF[fn]; fl = (lambda c, pr=pr, sd=sd: c["side"] == sd and pr(c["f"])); elg = (lambda c, el=el, sd=sd: c["side"] == sd and el(c["f"]))
                for bn, fac in (("b03", 1.03), ("first", 99)):
                    kf = (lambda c, fl=fl, fac=fac: (c["K"] * fac if fac < 99 else c["K"] + 10) if fl(c) else c["K"])
                    R5.report(nm, f"EXPL {fn} | {sd} boost|{bn}", day, app, size, ns, base, days, key=kf, elig=elg, flag=fl)
        if MODE == "trav" and not os.environ.get("EXPLONLY"):
            for fn in BOOSTT:
                pr, el = TRAV[fn]; fl = (lambda c, pr=pr: c["side"] == UN and pr(c["f"])); elg = (lambda c, el=el: c["side"] == UN and el(c["f"]))
                kf = (lambda c, fl=fl: c["K"] * 1.03 if fl(c) else c["K"])
                R5.report(nm, fn + " | Under boost|b03", day, app, size, ns, base, days, key=kf, elig=elg, flag=fl)

def ref_mode(conn, tmm, Rw, x):
    rows = Rw["underdog"] + Rw["prizepicks"]; res = collections.defaultdict(list)
    for d, s, p, lt, w, m, h, hd, pid, ln in rows:
        if lt != "regular" or d < D("2026-10-15") or not inplay(d): continue
        f = feats(x, pid, d, p)
        if "crewpf" not in f: continue
        r = float(w) - float(h)
        for tag, cond in (("HI pf", f["crewpf"] >= .35), ("LO pf", f["crewpf"] <= -.35), ("HI fta", f["crewfta"] >= .35), ("LO fta", f["crewfta"] <= -.35)):
            if cond: res[(tag, s, "all")].append((d, r, float(w)))
            if cond and p in ("points", "pra", "pts_reb", "pts_ast", "fta", "ftm"): res[(tag, s, "pts-type")].append((d, r, float(w)))
            if cond and p in ("rebounds", "assists", "threes_made", "steals", "blocks", "reb_ast", "stocks", "turnovers", "oreb"): res[(tag, s, "non-pts")].append((d, r, float(w)))
        res[("ALL covered", s, "all")].append((d, r, float(w)))
    rng = np.random.default_rng(5)
    for k in sorted(res):
        L = res[k]; n = len(L)
        if n < 30: P7(f"REF|{k}|n={n} (<30)"); continue
        ds = sorted({y[0] for y in L}); idx = {d: i for i, d in enumerate(ds)}; sm = np.zeros(len(ds)); ct = np.zeros(len(ds))
        for d, r, w in L: sm[idx[d]] += r; ct[idx[d]] += 1
        bs = []
        for _ in range(1000):
            ii = rng.integers(0, len(ds), len(ds)); bs.append(sm[ii].sum() / max(ct[ii].sum(), 1))
        P7(f"REF|{k}|n={n} days={len(ds)}|mean residual (won-hre) {100*np.mean([y[1] for y in L]):+.2f} pts|90% CI [{100*np.percentile(bs,5):+.2f},{100*np.percentile(bs,95):+.2f}]|wr={np.mean([y[2] for y in L]):.3f}")
    # pool-candidate legs (UD4r / PP5) with crew flags
    for nm in ("UD4r", "UD2r", "PP5"):
        app, size, ns, T, RK, lts = R5.SETS[nm]; day = R5.pool(Rw[app], app, tmm, T, RK, lts)
        allc = [c for L in day.values() for c in L if c["d"] >= D("2026-10-15") and inplay(c["d"])]
        for c in allc: c["f"] = feats(x, c["pid"], c["d"], c["prop"])
        for tag, key, th, sg in (("HI pf", "crewpf", .35, 1), ("LO pf", "crewpf", -.35, -1)):
            for side in (OV, UN):
                a = [c for c in allc if c["side"] == side and key in c["f"] and sg * c["f"][key] >= abs(th)]; z = [c for c in allc if c["side"] == side and key in c["f"] and not sg * c["f"][key] >= abs(th)]
                if len(a) >= 5 and z: P7(f"REFPOOL|{nm}|{tag}|{side}|n={len(a)} wr={np.mean([c['won'] for c in a]):.3f} v={np.mean([c['won']*c['mm'] for c in a]):.3f} | rest n={len(z)} wr={np.mean([c['won'] for c in z]):.3f} v={np.mean([c['won']*c['mm'] for c in z]):.3f}")

def wide_mode(conn, tmm, Rw, x):
    """leg-level residual test (won - hre) on ALL regular UD + PP legs, both seasons, playoffs removed, 90% day-block CI, null calibration with random flags of equal prevalence."""
    rng = np.random.default_rng(3); fc = {}
    rows = []
    for app, key in (("underdog", "UD"), ("prizepicks", "PP")):
        for d, s_, p, lt, w, m, h, hd, pid, ln in Rw[app]:
            if lt != "regular" or d < D("2025-10-15") or not inplay(d): continue
            k = (pid, d, p)
            if k not in fc: fc[k] = feats(x, pid, d, p)
            f = fc[k]
            rows.append((key, d, s_, p, float(w) - float(h), f))
    P7(f"WIDE legs={len(rows)}")
    fl_all = dict(ALLF)
    for grp in ("ALL", "UD", "PP"):
        sub = [r for r in rows if grp == "ALL" or r[0] == grp]
        for fn, (pr, el) in fl_all.items():
            for side in (OV, UN):
                L = [r for r in sub if r[2] == side and el(r[5])]
                if len(L) < 100: P7(f"WIDE|{grp}|{fn}|{side}|eligible n={len(L)}"); continue
                fl = np.array([bool(pr(r[5])) for r in L]); res = np.array([r[4] for r in L]); ds = [r[1] for r in L]; se = np.array([R5.blk(d) for d in ds])
                if fl.sum() < 20: P7(f"WIDE|{grp}|{fn}|{side}|elig={len(L)} flagged={int(fl.sum())} (<20, untestable)"); continue
                di = {d: i for i, d in enumerate(sorted(set(ds)))}; didx = np.array([di[d] for d in ds]); nd = len(di)
                def eff(msk_f, mask=None):
                    a = res[msk_f]; z = res[~msk_f]
                    return (a.mean() - z.mean()) * 100 if len(a) and len(z) else float("nan")
                n1 = int((fl & (se == 1)).sum()); n2 = int((fl & (se == 2)).sum())
                e1 = (res[fl & (se == 1)].mean() - res[~fl & (se == 1)].mean()) * 100 if n1 and (~fl & (se == 1)).any() else float("nan")
                e2 = (res[fl & (se == 2)].mean() - res[~fl & (se == 2)].mean()) * 100 if n2 and (~fl & (se == 2)).any() else float("nan")
                ep = eff(fl)
                sF = np.bincount(didx, weights=res * fl, minlength=nd); nF = np.bincount(didx, weights=fl.astype(float), minlength=nd)
                sR = np.bincount(didx, weights=res * ~fl, minlength=nd); nR = np.bincount(didx, weights=(~fl).astype(float), minlength=nd)
                bs = []
                for _ in range(600):
                    ii = rng.integers(0, nd, nd); a_, b_, c_, d_ = nF[ii].sum(), sF[ii].sum(), nR[ii].sum(), sR[ii].sum()
                    if a_ > 0 and c_ > 0: bs.append(100 * (b_ / a_ - d_ / c_))
                if len(bs) < 50: P7(f"WIDE|{grp}|{fn}|{side}|bootstrap degenerate"); continue
                lo, hi = np.percentile(bs, 5), np.percentile(bs, 95)
                prev = fl.mean(); cnt = 0; NP = 40
                for _ in range(NP):
                    rf = rng.random(len(fl)) < prev
                    if rf.any() and (~rf).any() and abs(eff(rf)) >= abs(ep): cnt += 1
                sign_ok = (e1 == e1 and e2 == e2 and np.sign(e1) == np.sign(e2) and abs(e1) >= 1 and abs(e2) >= 1)
                P7(f"WIDE|{grp}|{fn}|{side}|elig={len(L)} flagged={int(fl.sum())} (25/26 {n1}, 26/27 {n2})|effect pts pooled {ep:+.2f} [90% {lo:+.2f},{hi:+.2f}] | 25/26 {e1:+.2f} 26/27 {e2:+.2f} | both-season same sign>=1pt: {sign_ok} | CI excl 0: {lo>0 or hi<0} | placebo |eff|>=actual {cnt}/{NP}")

# ---------------- eval mode ----------------
def stat_of(x, pid, d, prop):
    gl = x.G.get(pid)
    if not gl: return None
    gd = x.GD[pid]; i = bisect.bisect_left(gd, d)
    if i >= len(gd) or gd[i] != d: return None
    r = gl[i]
    if r[1] <= 0: return "void"
    return r[5].get(prop)
def grade(x, leg, d):
    v = stat_of(x, leg["pid"], d, leg["prop"])
    if v is None: return None
    if v == "void": return "void"
    ln = float(leg["line"])
    if v == ln: return "void"
    return 1 if ((v > ln) == (leg["side"] == OV)) else 0
def slipsize(st_): return int("".join(ch for ch in st_ if ch.isdigit()) or 0)
def eval_mode(conn, tmm, Rw, x):
    today = dt.date.today()
    rows = conn.execute("select game_date, app, cand, structure, legs::text from nba_score.final_slips where game_date>=date '2026-12-18' order by 1,2,3").fetchall()
    xf = {}
    try:
        for r in conn.execute("select game_date, app, pid, prop, side, line, flag_cons_lt52, flag_cons_lt50, flag_star_over, flag_own_q, flag_easier_sf, team_unsub from nba_research.x_online_flags"):
            xf[(r[0], r[1], r[2], r[3], r[4], round(float(r[5]), 2))] = r[6:]
    except Exception as e: P7(f"XFLAGFAIL {e}")
    XN = ["X cons<.52", "X cons<.50", "X star-out Over", "X own questionable", "X easier on sleeper/fliff", "X team unsub"]
    legs = {}; slips = []
    for d, app, cand, stc, lj in rows:
        L = json.loads(lj); sl = []
        for l in L:
            mm = float(l.get("mult", 1.7857)) / 1.7857 if app == "underdog" else 1.0
            key = (d, app, str(l["pid"]), l["prop"], l["side"], round(float(l["line"]), 2))
            c = dict(d=d, app=app, pid=str(l["pid"]), prop=l["prop"], side=l["side"], line=float(l["line"]), mm=mm, key=key, cand=cand)
            c["f"] = feats(x, c["pid"], d, c["prop"]); c["g"] = grade(x, c, d)
            xx = xf.get(key)
            c["x"] = {XN[i]: bool(xx[i]) for i in range(6) if xx is not None and xx[i] is not None} if xx is not None else {}
            if key in legs: c = legs[key]
            else: legs[key] = c
            sl.append(c)
        slips.append((d, app, cand, stc, sl))
    P7(f"EVAL final_slips legs={len(legs)} graded={sum(1 for c in legs.values() if c['g'] in (0,1))} void={sum(1 for c in legs.values() if c['g']=='void')} pending={sum(1 for c in legs.values() if c['g'] is None)} slips={len(slips)} xflag rows={len(xf)}")
    # flag membership per leg
    names = list(ALLF) + list(REFF) + XN
    def member(c, nme):
        if nme in REFF:
            pr, el = REFF[nme]; return el(c), (el(c) and pr(c))
        if nme in ALLF:
            pr, el = ALLF[nme]; return (c["side"] == OV and el(c["f"])), (c["side"] == OV and el(c["f"]) and pr(c["f"]))
        return (nme in c["x"]), (c["x"].get(nme) is True)
    for c in legs.values():
        c["fl"] = {}
        for nme in names:
            elg, fl = member(c, nme)
            if elg: c["fl"][nme] = fl
    # slip profit
    def sprofit(app, stc, sl):
        if stc.startswith("P") or any(c["g"] is None for c in sl): return None
        surv = [dict(won=c["g"], mm=c["mm"]) for c in sl if c["g"] in (0, 1)]
        po = R5.payout(app, slipsize(stc), surv)
        return None if po is None and len(surv) < 2 and False else (0.0 if po is None else po - 1.0)
    sp = [(d, app, cand, stc, sl, sprofit(app, stc, sl)) for d, app, cand, stc, sl in slips]
    ev_rows = []; daily = collections.defaultdict(dict)
    for nme in names:
        for cohort, lo in (("OOS 12-18..", D("2026-12-18")),):
            gl_ = [c for c in legs.values() if c["d"] >= lo and c["g"] in (0, 1) and nme in c["fl"]]
            a = [c for c in gl_ if c["fl"][nme]]; z = [c for c in gl_ if not c["fl"][nme]]
            pa = [s for s in sp if s[5] is not None and any(c["fl"].get(nme) for c in s[4])]; pz = [s for s in sp if s[5] is not None and not any(c["fl"].get(nme) for c in s[4]) and any(nme in c["fl"] for c in s[4])]
            roi = lambda L: (100 * sum(s[5] for s in L) / len(L)) if L else None
            ha = np.mean([c["g"] for c in a]) if a else None; hz = np.mean([c["g"] for c in z]) if z else None
            va = np.mean([c["g"] * c["mm"] for c in a]) if a else None; vz = np.mean([c["g"] * c["mm"] for c in z]) if z else None
            ev_rows.append((nme, cohort, len(a), len(z), ha, hz, va, vz, (100 * (va - vz) / .55) if (a and z) else None, len(pa), roi(pa), len(pz), roi(pz), ((roi(pz) - roi(pa)) if (pa and pz) else None)))
            P7(f"EVAL|{nme}|{cohort}|flagged legs {len(a)} hit {ha if ha is None else round(ha,3)} | control {len(z)} hit {hz if hz is None else round(hz,3)} | leg-ROI proxy delta {ev_rows[-1][8] if ev_rows[-1][8] is None else round(ev_rows[-1][8],1)} | slips w/flag {len(pa)} ROI {roi(pa) if pa is None or not pa else round(roi(pa),1)} vs w/o {len(pz)} ROI {roi(pz) if not pz else round(roi(pz),1)}")
        # daily
        by = collections.defaultdict(list)
        for c in legs.values():
            if nme in c["fl"]: by[c["d"]].append(c)
        cum = 0.0
        for d in sorted(by):
            L = by[d]; fired = [c for c in L if c["fl"][nme]]; gf = [c for c in fired if c["g"] in (0, 1)]; gz = [c for c in L if not c["fl"][nme] and c["g"] in (0, 1)]
            cz = (np.mean([c["g"] * c["mm"] * 1.7857 - 1 for c in gz]) if gz else 0.0)    # control mean leg profit (per 1u leg)
            pf = sum(c["g"] * c["mm"] * 1.7857 - 1 for c in gf)
            du = (len(gf) * cz - pf) if gf else 0.0; cum += du
            daily[(d, nme)] = (len(L), len(fired), len(gf), sum(c["g"] for c in gf), pf, cz, du, cum)
    # historical (late in-sample) cohort 12-10..12-16 from pool candidates, slip-level
    for nm in ("UD4r", "UD2r", "PP5"):
        app, size, ns, T, RK, lts = R5.SETS[nm]; day = R5.pool(Rw[app], app, tmm, T, RK, lts)
        day = {d: L for d, L in day.items() if d >= D("2026-12-10")}; days = sorted(day)
        if not days: continue
        allc = [c for L in day.values() for c in L]
        for c in allc: c["f"] = feats(x, c["pid"], c["d"], c["prop"])
        base = R5.run(day, app, size, ns)
        for nme, (pr, el) in ALLF.items():
            fl = (lambda c, pr=pr: c["side"] == OV and pr(c["f"])); elg = (lambda c, el=el: c["side"] == OV and el(c["f"]))
            a = [c for c in allc if elg(c) and fl(c)]; z = [c for c in allc if elg(c) and not fl(c)]
            vd, vc = R5.run(day, app, size, ns, None, fl); dU = sum(vd.values()) - sum(base[0].values())
            ev_rows.append((nme, f"LATE-IS 12-10..12-16 {nm}", len(a), len(z), np.mean([c["won"] for c in a]) if a else None, np.mean([c["won"] for c in z]) if z else None,
                            np.mean([c["won"] * c["mm"] for c in a]) if a else None, np.mean([c["won"] * c["mm"] for c in z]) if z else None, None, None, None, None, None, dU))
            P7(f"LATE|{nm}|{nme}|days={len(days)}|flagged {len(a)} hit {np.mean([c['won'] for c in a]) if a else float('nan'):.3f} vs {np.mean([c['won'] for c in z]) if z else float('nan'):.3f}|dU(veto, units) {dU:+.2f}")
    # persist
    conn.execute("""create table if not exists nba_research.x_online_flag_eval(run_ts timestamptz default now(), flag text, cohort text, n_flag int, n_ctrl int, hit_flag numeric, hit_ctrl numeric, v_flag numeric, v_ctrl numeric,
        leg_roi_delta_pts numeric, slips_with int, roi_with numeric, slips_without int, roi_without numeric, delta_roi_veto numeric)""")
    conn.execute("""create table if not exists nba_research.x_online_daily(game_date date, flag text, legs_eligible int, fired int, graded int, hits int, flagged_leg_profit numeric, control_mean_leg_profit numeric,
        delta_units_day numeric, delta_units_cum numeric, updated timestamptz default now(), primary key (game_date, flag))""")
    with conn.cursor() as cur:
        for r in ev_rows:
            if len(r) == 14: rr = r
            cur.execute("insert into nba_research.x_online_flag_eval(flag,cohort,n_flag,n_ctrl,hit_flag,hit_ctrl,v_flag,v_ctrl,leg_roi_delta_pts,slips_with,roi_with,slips_without,roi_without,delta_roi_veto) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", tuple(None if (isinstance(v, float) and math.isnan(v)) else (float(v) if isinstance(v, (np.floating,)) else v) for v in r))
        for (d, nme), v in daily.items():
            cur.execute("""insert into nba_research.x_online_daily(game_date,flag,legs_eligible,fired,graded,hits,flagged_leg_profit,control_mean_leg_profit,delta_units_day,delta_units_cum) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
              on conflict (game_date,flag) do update set legs_eligible=excluded.legs_eligible, fired=excluded.fired, graded=excluded.graded, hits=excluded.hits, flagged_leg_profit=excluded.flagged_leg_profit,
              control_mean_leg_profit=excluded.control_mean_leg_profit, delta_units_day=excluded.delta_units_day, delta_units_cum=excluded.delta_units_cum, updated=now()""",
              (d, nme, v[0], v[1], v[2], int(v[3]), float(v[4]), float(v[5]), float(v[6]), float(v[7])))
    conn.execute("""create or replace view nba_research.x_online_flags_eval_v as select flag, cohort, n_flag, n_ctrl, round(hit_flag,3) hit_flag, round(hit_ctrl,3) hit_ctrl, round(leg_roi_delta_pts,1) leg_roi_delta_pts,
        slips_with, round(roi_with,1) roi_with, slips_without, round(roi_without,1) roi_without, round(delta_roi_veto,1) delta_roi_veto, run_ts
        from nba_research.x_online_flag_eval where run_ts=(select max(run_ts) from nba_research.x_online_flag_eval)""")
    conn.commit()

def main():
    conn, tmm, Rw, LN = R5.load(); conn.execute("SET statement_timeout = 0")
    conn.execute("create table if not exists nba_research.x_online7_out(tag text, ts timestamptz default now(), line text)")
    if MODE != "eval": conn.execute("insert into nba_research.x_online7_out(tag,line) values (%s,%s)", ("prereg_r7", PREREG)); conn.commit()
    P7(f"MODE={MODE}")
    x = load_ctx(conn)
    {"trav": trav_mode, "ref": ref_mode, "eval": eval_mode, "wide": wide_mode}[MODE](conn, tmm, Rw, x)
    with conn.cursor() as c: c.executemany("insert into nba_research.x_online7_out(tag,line) values (%s,%s)", [(TAGN, l[:3000]) for l in OUT7 + R5.OUT])
    conn.commit(); print("SAVED", len(OUT7))
if __name__ == "__main__": main()
