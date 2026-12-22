#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 8 (front: slip strategy and structure), 2026-12-22.
Engine = r7/r6 machinery (strict monthly WFA n>=60 both seasons pooled, veto b2, real void evaluator, own-board existence) + r8 additions:
  placeable-only UD universe (ud_line_flags prediction/hide dropped BEFORE ranking, flag history only 2026-10-20..), 'hand' key (ranking agent r5 rav_hand_shr),
  forced-direction builders (>=1 Over, exactly 1 Over+1 Under), slip records priced offline (UD/PP/BETR tables, own per-leg mult), outcome-shuffle placebos.
Writes only nba_research.x_structure_r8_lines / x_structure_r8_series.
Stages (env STG8): U placeable UD | BT Betr forced mix | SX Sleeper/Fliff break-even payout tables | PP side-restricted PP grid | NV novel UD structures + placebos | PF portfolio
Env: STG8 RUN8 PROCS LIMIT DEND B NPB PFSETS"""
import os, sys, re, unicodedata, datetime as dt, collections, itertools, json, time, math
import numpy as np
from multiprocessing import Pool
import psycopg
os.environ.setdefault("DEND", "2026-12-16")
import research_structure_r7 as R7
R6, R, R4 = R7.R6, R7.R, R7.R4
D = R7.D
STG8 = os.environ.get("STG8", "U"); RUN8 = os.environ.get("RUN8", "r8"); PROCS = int(os.environ.get("PROCS", "4")); LIMIT = int(os.environ.get("LIMIT", "0"))
BOOT = int(os.environ.get("B", "2000")); NPB = int(os.environ.get("NPB", "20")); DEND = R6.DEND; WF0 = R.WF0; SPLIT = R.SPLIT
FLAGS_FROM = D("2026-10-20"); PO0, PO1 = R7.PO0, R7.PO1
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r8_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r8_lines(run,stage,line) values (%s,%s,%s)", (RUN8, STG8, msg))
    except Exception as e: print("tee-fail", e, flush=True)


def save_series(name, p, s):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r8_series(run text, name text, d date, profit double precision, staked double precision)")
        c.execute("delete from nba_research.x_structure_r8_series where run=%s and name=%s", (RUN8, name))
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r8_series values (%s,%s,%s,%s,%s)", [(RUN8, name, d, float(a), float(b)) for d, a, b in zip(R6.GDAYS, p, s) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


R7.tee = tee; R6.tee = tee; R7.save_series = save_series
fm = R4.fm
_fo = R6.fill_order
def _fill_order8(C, key):
    if key in ("hand", "hd"):
        return [C[i] for i in sorted(range(len(C)), key=lambda i: (-C[i][key], -C[i]["hre"], C[i]["pid"]))]
    return _fo(C, key)
R6.fill_order = _fill_order8
R6.EXCL["noov"] = lambda b: b[0] == "Over"             # keeps Unders only
R6.EXCL["noun"] = lambda b: b[0] == "Under"            # keeps Overs only
R6.EXCL["onlyhiov"] = lambda b: not (b[0] == "Over" and b[2] == "higher_payout")
R6.EXCL["onlyhi"] = lambda b: b[2] != "higher_payout"
R6.EXCL["hi_noun"] = lambda b: b[2] == "higher_payout" or b[0] == "Under"   # reg+lower, Overs only
R6.EXCL["hi_noov"] = lambda b: b[2] == "higher_payout" or b[0] == "Over"    # reg+lower, Unders only

# ------------------------------------------------------------------ flags / placeable
PROP2MKT = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes",
            "steals": "player_steals", "blocks": "player_blocks", "stocks": "player_blocks_steals", "pra": "player_points_rebounds_assists",
            "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists",
            "points_q1": "player_points_q1", "rebounds_q1": "player_rebounds_q1", "assists_q1": "player_assists_q1", "points_h1": "player_points_h1",
            "pra_h1": "player_1h_pts_+_rebs_+_asts", "fantasy_score": "player_fantasy_points",
            "double_double": "player_to_record_a_double_double", "triple_double": "player_to_record_a_triple_double"}
FLAGS = {}; NAMES = {}; NZ = {}


def norm(n):
    n = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", n)
    return re.sub(r"[^a-z0-9]", "", n)


def load_flags(conn):
    for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players"): NAMES[pid] = nm
    rows = conn.execute("""select game_date, player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
        select game_date, player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by game_date, player, base_market, line) mx
        from nba_market.ud_line_flags) t where fetched_at=mx group by 1,2,3,4""").fetchall()
    for d, p, bm, l, pr, h in rows: FLAGS[(d, norm(p), bm, round(float(l), 2))] = (bool(pr), bool(h))


def pl_status(d, pid, prop, line):
    """'old' (before flag history: assumed placeable/unknown) | 'pred' | 'ok' | 'unver' (kept, like the builder)"""
    if d < FLAGS_FROM: return "old"
    bm = PROP2MKT.get(prop)
    if bm is None: return "unver"
    k = NZ.get(pid)
    if k is None: k = NZ[pid] = norm(NAMES.get(pid))
    f = FLAGS.get((d, k, bm, round(float(line), 2)))
    if f is None: return "unver"
    return "pred" if (f[0] or f[1]) else "ok"


# ------------------------------------------------------------------ data
def load_raw8(conn, app, lts, d0="2025-07-01"):
    lt_g = "" if not lts else " and line_type = any(%s)"
    prm = [app, d0, DEND] + ([list(lts)] if lts else [])
    g = conn.execute(f"""select game_date, side, prop, line_type, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), roi_floor, score_roi, line, score_certified from nba_research.legs_graded
        where app=%s and game_date>=%s::date and game_date<=%s and hit_rate_est is not null and won is not null and mult is not null{lt_g}""", prm).fetchall()
    f_ = lambda x: None if x is None else float(x)
    raw = [(d, s, p, lt, float(w), float(m), float(h), f_(hd), pid, f_(rf), f_(sr), False, float(ln), f_(ce)) for d, s, p, lt, w, m, h, hd, pid, rf, sr, ln, ce in g]
    lt_b = "" if not lts else " and b.line_type = any(%s)"
    v = conn.execute(f"""select distinct on (b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line) b.game_date, b.side, b.prop, b.line_type, b.mult, b.hit_rate_est, b.hit_rate_d,
        replace(b.player_id,'nba_',''), b.roi_floor, b.score_roi, b.line, b.score_certified from nba_score.board_roi b
        where b.app=%s and b.game_date>=%s::date and b.game_date<=%s and b.hit_rate_est is not null and b.mult is not null{lt_b}
          and not exists (select 1 from nba_research.legs_graded lg where lg.app=b.app and lg.game_date=b.game_date and replace(lg.player_id,'nba_','')=replace(b.player_id,'nba_','') and lg.prop=b.prop and lg.side=b.side and lg.line_type=b.line_type and lg.line=b.line)
          and not exists (select 1 from nba_stats.player_game_log gl where replace(gl.player_id,'nba_','')=replace(b.player_id,'nba_','') and gl.game_date=b.game_date)
        order by b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line, b.built_at desc""", prm).fetchall()
    for d, s, p, lt, m, h, hd, pid, rf, sr, ln, ce in v:
        raw.append((d, s, p, lt, None, float(m), float(h), f_(hd), pid, f_(rf), f_(sr), True, float(ln), f_(ce)))
    return raw, len(v)


def make_legs8(raw, rmode, void, pl_mode="none", shuffle=None, teamfb=True):
    """pl_mode none: ranks among all legs | rank: stats ranks (rk) among all legs, live rank (rl) among placeable only (builder v3.6) | all: placeable-only universe for stats and live"""
    rng = None if shuffle is None else np.random.default_rng(shuffle)
    grp = collections.defaultdict(list)
    for (d, s, p, lt, w, m, h, hd, pid, rf, sr, isv, ln, cert) in raw:
        if isv and not void: continue
        mm = m / 1.7857; hq = hd if hd is not None else h
        if rmode == "builder": ka = hq * mm; kb = h * mm
        elif rmode == "r5hre": ka = kb = h
        elif rmode == "rankK": ka = kb = hq * mm
        else: raise ValueError(rmode)
        roi = hq * m - 1.0; fl = roi - m * 0.0162
        c0 = (hq * 100.0) if cert is None else cert
        hand = min(100.0, max(0.0, .55 * c0 + .45 * min(100.0, max(0.0, 60 + 300 * (.7 * roi + .3 * fl)))))
        st = pl_status(d, pid, p, ln) if (pl_mode != "none" and not (isv and False)) else "old"
        c = dict(d=d, b=(s, p, lt), pid=pid, hre=h, won=0.0 if w is None else w, void=bool(isv), mm=mm, ev=h * mm, rf=h if rf is None else rf, sr=h if sr is None else sr, ka=ka, kb=kb,
                 blk=2 if d >= SPLIT else 1, line=ln, po=(PO0 <= d <= PO1), side=s, prop=p, hand=hand, hd=hq, plst=st, m=m)
        for a in R7.EXIST:
            k = (d, pid, p, s, ln); c["ex_" + a] = k in R7.EXIST[a]; c["own_" + a] = (R7.EXIST[a][k] / 1.7857) if k in R7.EXIST[a] else None
        grp[(d, s, p, lt)].append(c)
    legs = []
    for L in grp.values():
        if rng is not None:
            idx = [i for i, c in enumerate(L) if not c["void"]]
            if len(idx) > 1:
                ws = [L[i]["won"] for i in idx]; rng.shuffle(ws)
                for i, w_ in zip(idx, ws): L[i]["won"] = w_
        if pl_mode == "all": L = [c for c in L if c["plst"] != "pred"]
        for i, c in enumerate(sorted(L, key=lambda c: (-c["ka"], c["pid"]))): c["rk"] = i + 1
        if pl_mode == "rank":
            Lp = [c for c in L if c["plst"] != "pred"]
            for c in L: c["rl"] = 99
            for i, c in enumerate(sorted(Lp, key=lambda c: (-c["kb"], c["pid"]))): c["rl"] = i + 1
        else:
            for i, c in enumerate(sorted(L, key=lambda c: (-c["kb"], c["pid"]))): c["rl"] = i + 1
        for c in L:
            if min(c["rk"], c["rl"]) > R7.RKMAX: continue
            t = R6.team_of(c["pid"], c["d"], teamfb)
            if t is None: continue
            c["team"] = t; legs.append(c)
    return legs


def build_ds8(name, raw, rmode, void=True, pl_mode="none", shuffle=None, statskip=True):
    R6.DS[name] = R7.finalize7(make_legs8(raw, rmode, void, pl_mode, shuffle), statskip)


def setup8(app, lts, flags=False, exist=False):
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    R6.TEAM = {}; R6.TEAM["ex"], R6.TEAM["per"] = R7.load_team7(conn)
    raw, nv = load_raw8(conn, app, lts)
    if flags: load_flags(conn)
    if exist: R7.load_exist(conn)
    conn.close()
    tee(f"R8|DATA {app}: graded legs {len(raw)-nv}, void board legs {nv}, days {len(set(r[0] for r in raw))}" + (f", flag keys {len(FLAGS)}" if flags else ""))
    return raw


S_ = R7.S_


# ------------------------------------------------------------------ builder variants / evaluation / pricing
def build_set8(C, size, n, excl_p, pc, sets, ovmin=0, ovmax=99):
    slips = []; CAP, SHARE = R6.CAP, R6.SHARE
    for _ in range(n):
        cur = []; ts = set(); ps = set(); st = {"nov": 0}

        def valid(c):
            pid = c["pid"]
            if pid in excl_p or c["team"] in ts or pid in ps or pc.get(pid, 0) >= CAP: return False
            if any(len(ps & u) + (1 if pid in u else 0) > SHARE for u in sets): return False
            return True

        def add(c):
            cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
            if c["side"] == "Over": st["nov"] += 1
        if ovmin:
            for c in C:
                if st["nov"] >= ovmin or len(cur) == size: break
                if c["side"] == "Over" and valid(c): add(c)
        for c in C:
            if len(cur) == size: break
            if any(c is x for x in cur): continue
            if c["side"] == "Over" and st["nov"] >= ovmax: continue
            if valid(c): add(c)
        if len(cur) < size or st["nov"] < ovmin: break
        slips.append(cur); sets.append(ps)
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips


def eval8(cfg):
    """returns recs: (dix, si, size, kind, won, void, mm, own, side, legs) per slip; price offline"""
    ds = cfg["ds"]; GD = R6.GDAYS; ix = {d: i for i, d in enumerate(GD)}; sets = cfg["sets"]; exa = cfg.get("ex"); recs = []
    pools = [R6.pool(ds, s["T"], s["RK"], s.get("veto", "b2"), s.get("excl", "none")) for s in sets]
    for d in GD:
        gpc = {}; gsets = []
        for si, s in enumerate(sets):
            C = pools[si].get(d)
            if not C: continue
            if exa: C = [c for c in C if c.get("ex_" + exa)]
            if not C: continue
            Cs = R6.fill_order(C, s["key"])
            if cfg["mode"] == "chain": pc, ss = gpc, gsets
            else: pc, ss = {}, []
            for cur in build_set8(Cs, s["size"], s["n"], set(), pc, ss, s.get("ovmin", 0), s.get("ovmax", 99)):
                recs.append((ix[d], si, s["size"], s["kind"], tuple(l["won"] for l in cur), tuple(bool(l["void"]) for l in cur), tuple(l["mm"] for l in cur),
                             tuple((l.get("own_" + exa) if exa else None) for l in cur), tuple(l["side"] for l in cur),
                             tuple((l["pid"], l["prop"], l["side"], l["line"], l["team"], l["void"]) for l in cur)))
    return dict(recs=recs)


def worker8(cfg):
    try: return (cfg, eval8(cfg))
    except Exception as e:
        import traceback; print("ERR", cfg["name"], repr(e), traceback.format_exc()[-900:], flush=True); return (cfg, None)


def par8(cfgs):
    out = []
    with Pool(PROCS) as pl:
        for i, r in enumerate(pl.imap_unordered(worker8, cfgs, chunksize=2)):
            if r[1] is not None: out.append(r)
            if (i + 1) % 100 == 0: tee(f"R8|PROG {i+1}/{len(cfgs)}")
    return out


def mk8(name, ds, sets, mode="indep", **kw): return dict(name=name, ds=ds, sets=sets, mode=mode, **kw)


def rec_pr(price, rec, mmv="ud"):
    _, si, size, kind, won, void, mm, own, side, _l = rec
    mmx = list(mm) if mmv == "ud" else ([1.0] * size if mmv == "flat" else [o if o is not None else m for o, m in zip(own, mm)])
    legs = [dict(won=w, mm=m, side=sd, void=v) for w, v, m, sd in zip(won, void, mmx, side)]; al = [not v for v in void]
    return R7.gross(price, size, kind, legs, al) - 1.0


def pnl(recs, nsets, price, mmv="ud", sel=None):
    nd = len(R6.GDAYS); P = np.zeros((nsets, nd)); S = np.zeros((nsets, nd))
    for r in recs:
        if sel is not None and not sel(r): continue
        P[r[1], r[0]] += rec_pr(price, r, mmv); S[r[1], r[0]] += 1
    return P, S


def masks8():
    G = R6.GDAYS; po = np.array([PO0 <= d <= PO1 for d in G]); win = np.array([d >= FLAGS_FROM for d in G]) & ~po
    return ~po, po, win


def met8(p, s, mask): return R6.met(p, s, mask)


def stats_line(v):
    return "n/a" if v is None else fm(v)


# ------------------------------------------------------------------ U: placeable UD
def stage_U():
    raw = setup8("underdog", None, flags=True)
    # descriptive: flag coverage
    cnt = collections.Counter(); byd = collections.defaultdict(collections.Counter)
    for r in raw:
        if r[11] or r[0] < FLAGS_FROM: continue
        st = pl_status(r[0], r[8], r[2], r[12]); cnt[(r[3], st)] += 1
    for lt in ("regular", "lower_payout", "higher_payout"):
        n = sum(cnt[(lt, s)] for s in ("pred", "ok", "unver"))
        tee(f"R8|UFLAG line_type {lt}: graded legs since {FLAGS_FROM} {n}: prediction/hide {100*cnt[(lt,'pred')]/max(n,1):.1f}%, clean {100*cnt[(lt,'ok')]/max(n,1):.1f}%, unverifiable (kept) {100*cnt[(lt,'unver')]/max(n,1):.1f}%")
    # leg-level: flagged vs placeable (top-5 by hre) hit and value
    for lt in ("regular", "lower_payout", "higher_payout"):
        for stn in ("pred", "ok"):
            L = [r for r in raw if not r[11] and r[0] >= FLAGS_FROM and r[3] == lt and pl_status(r[0], r[8], r[2], r[12]) == stn]
            if L: tee(f"R8|ULEG {lt} {stn}: n {len(L)}, hit {np.mean([r[4] for r in L]):.4f}, mean hre {np.mean([r[6] for r in L]):.4f}, mean mm {np.mean([r[5]/1.7857 for r in L]):.3f}, v=won*mm {np.mean([r[4]*r[5]/1.7857 for r in L]):.4f}")
    for rm in ("r5hre", "rankK"):
        for plm in ("none", "rank", "all"):
            build_ds8(f"ud_{rm}_{plm}", raw, rm, True, plm)
    R7.set_days(); nonpo, po, win = masks8()
    tee(f"R8|UWIN eval window days {int(win.sum())} ({R6.GDAYS[int(np.argmax(win))]}..{R6.GDAYS[-1]})")
    cfgs = []
    Ts = (.54, .55, .56); keys = ("sr", "ev", "hand", "rav_sr_shr", "rav_hand_shr")
    for rm in ("r5hre", "rankK"):
        for plm in ("none", "rank", "all"):
            ds = f"ud_{rm}_{plm}"
            for T in Ts:
                for key in keys:
                    cfgs.append(mk8(f"UDB|{rm}|{plm}|T{T}|{key}|indep", ds, [S_(2, "P", 2, T, 5, key, "none", "hi"), S_(4, "F", 1, T, 3, key, "none", "hi")], "indep"))
                    cfgs.append(mk8(f"UDB|{rm}|{plm}|T{T}|{key}|chain", ds, [S_(2, "P", 2, T, 5, key, "none", "hi"), S_(4, "F", 1, T, 3, key, "none", "hi")], "chain"))
                    cfgs.append(mk8(f"UD2x3|{rm}|{plm}|T{T}|{key}|indep", ds, [S_(2, "P", 3, T, 5, key, "none", "hi")]))
                    cfgs.append(mk8(f"UD4x3RK4|{rm}|{plm}|T{T}|{key}|indep", ds, [S_(4, "F", 3, T, 4, key, "none", "hi")]))
                    cfgs.append(mk8(f"UDCx3RK3|{rm}|{plm}|T{T}|{key}|indep", ds, [S_(4, "F", 3, T, 3, key, "none", "hi")]))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R8|U cfgs {len(cfgs)}")
    res = par8(cfgs); res.sort(key=lambda t: t[0]["name"]); out = {}
    ng = int(win.sum())
    for c, r in res:
        P, S = pnl(r["recs"], len(c["sets"]), "UD"); p, s = P.sum(0), S.sum(0)
        out[c["name"]] = (p, s, c)
    tee("R8|UTAB cfg = structure|rank-mode|placeable-mode|T|fill key|pools ; metrics on the FLAG WINDOW (26/27 only, 2026-10-20..12-16, real voids) ; all-days (Jan-Dec, none-mode only) for reference")
    for name in sorted(out):
        p, s, c = out[name]; t = name.split("|")
        if t[3] != "T0.55": continue
        v = met8(p, s, win); a = met8(p, s, nonpo) if t[2] == "none" else None
        bd = int((s[win] > 0).sum())
        tee(f"R8|UTAB {name}: WIN {stats_line(v)} | bet days {bd}/{ng}, slips/window-day {s[win].sum()/max(ng,1):.2f}" + (f" | ALLDAYS {stats_line(a)}" if a else ""))
    # plateau means over T and keys
    tee("R8|UPLAT mean ROI over T{.54,.55,.56} on the flag window, by structure|rank-mode|fill key|placeable-mode (cells=3)")
    agg = collections.defaultdict(list)
    for name, (p, s, c) in out.items():
        t = name.split("|"); v = met8(p, s, win)
        if v: agg[(t[0], t[1], t[4], t[5], t[2])].append((v["roi"], v["spd"], v["lose"], v["dd"], v["nd"]))
    for k in sorted(agg):
        L = agg[k]; tee(f"R8|UPLAT {k[0]} {k[1]} key {k[2]} {k[3]} pl={k[4]}: mean ROI {np.mean([x[0] for x in L]):+.1f} (n cells {len(L)}) spd {np.mean([x[1] for x in L]):.2f} lose {np.mean([x[2] for x in L]):.0f}% dd {np.mean([x[3] for x in L]):.1f}u bet-days {np.mean([x[4] for x in L]):.0f}")
    # paired: placeable (rank) minus none on the window for the UDB sr set
    for rm in ("r5hre", "rankK"):
        for key in ("sr", "rav_hand_shr"):
            a = out.get(f"UDB|{rm}|none|T0.55|{key}|indep"); b = out.get(f"UDB|{rm}|rank|T0.55|{key}|indep")
            if a and b:
                q = R6.paired(a[0], a[1], b[0], b[1], win); tee(f"R8|UPAIR UDB {rm} {key}: placeable-rank MINUS all-legs on flag window: dROI {q['d_roi']:+.1f} [{q['lo']:+.1f},{q['hi']:+.1f}] P>0 {q['p']:.2f}")
    # qualified pool anatomy in window: pred vs placeable inside the all-legs qualified pool (T.55 RK5)
    for rm in ("r5hre", "rankK"):
        pool_ = R6.pool(f"ud_{rm}_rank", .55, 5, "b2", "hi"); pool0 = R6.pool(f"ud_{rm}_none", .55, 5, "b2", "hi")
        dw = [d for d in pool0 if d >= FLAGS_FROM and not (PO0 <= d <= PO1)]
        L0 = [c for d in dw for c in pool0[d] if not c["void"]]
        L0_pl = None
        # flagged legs need plst: rebuild from rank-mode dataset legs by (d,pid,prop,side,line)
        A = R6.DS[f"ud_{rm}_rank"]; st = {(l["d"], l["pid"], l["prop"], l["side"], l["line"]): l["plst"] for l in A["legs"] if l["d"] >= FLAGS_FROM}
        for lab, f in (("flagged (prediction/hide)", lambda c: st.get((c["d"], c["pid"], c["prop"], c["side"], c["line"])) == "pred"), ("placeable/unverified", lambda c: st.get((c["d"], c["pid"], c["prop"], c["side"], c["line"])) in ("ok", "unver"))):
            Z = [c for c in L0 if f(c)]
            if Z: tee(f"R8|UANAT {rm} qualified pool (T.55 RK5 reg+lo, all-legs ranking) on window, {lab}: {len(Z)/max(len(dw),1):.1f} legs/day, hit {np.mean([c['won'] for c in Z]):.4f}, mean mm {np.mean([c['mm'] for c in Z]):.3f}, v=won*mm {np.mean([c['won']*c['mm'] for c in Z]):.4f}, Under share {100*np.mean([c['side']=='Under' for c in Z]):.0f}%")
        L1 = [c for d in dw for c in pool_.get(d, []) if not c["void"]]
        if L1: tee(f"R8|UANAT {rm} qualified pool with placeable-ranking (builder v3.6) on window: {len(L1)/max(len(dw),1):.1f} legs/day over {len(dw)} days, hit {np.mean([c['won'] for c in L1]):.4f}, v {np.mean([c['won']*c['mm'] for c in L1]):.4f}, mean mm {np.mean([c['mm'] for c in L1]):.3f}")
    for name in ("UDB|r5hre|rank|T0.55|sr|indep", "UDB|r5hre|rank|T0.55|rav_hand_shr|indep", "UDB|rankK|rank|T0.55|rav_hand_shr|indep"):
        if name in out:
            p, s, c = out[name]; m = s > 0
            lo, hi, dd = R7.boot7(p * win, s * win); tee(f"R8|UBOOT {name}: boot90 ROI [{lo:+.1f},{hi:+.1f}] DD95@1u {dd:.1f}u (window only {int((s*win>0).sum())} bet days)")


# ------------------------------------------------------------------ BT: Betr forced mix
def stage_BT():
    raw = setup8("prizepicks", ["regular"])
    build_ds8("pp_excl", raw, "r5hre", True, "none"); R7.set_days(); nonpo, po, win = masks8()
    cfgs = []
    for size, kind in [(3, "P"), (4, "P"), (5, "P"), (6, "P"), (4, "F"), (5, "F"), (6, "F"), (7, "F")]:
        for n in (1, 3):
            for T in (.53, .55, .57):
                for RK in (3, 5, 7):
                    for ovmin in (0, 1, 2):
                        cfgs.append(mk8(f"BETR|{size}{kind}x{n}|T{T:.2f}|RK{RK}|ov{ovmin}|both", "pp_excl", [dict(S_(size, kind, n, T, RK, "hre", "b2"), ovmin=ovmin)]))
                    cfgs.append(mk8(f"BETR|{size}{kind}x{n}|T{T:.2f}|RK{RK}|ov1|overonly", "pp_excl", [dict(S_(size, kind, n, T, RK, "hre", "b2", "noun"), ovmin=1)]))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R8|BT cfgs {len(cfgs)}"); res = par8(cfgs); res.sort(key=lambda t: t[0]["name"])
    # analytic break-even by structure: regular table and all-LESS table
    R7.stage_BE()
    tee("R8|BTBE break-even per-leg hit p* (iid) regular Betr table vs all-LESS (discounted) table: " + " | ".join(f"{z}{k} reg {R7.be_p(z, k, 'BETR'):.4f}" for z, k in [(3, "P"), (4, "P"), (5, "P"), (6, "P"), (4, "F"), (5, "F"), (6, "F"), (7, "F")]))
    g = collections.defaultdict(list); P_ = {}
    for c, r in res:
        P, S = pnl(r["recs"], 1, "BETR"); p, s = P[0], S[0]; v = met8(p, s, nonpo)
        if v: t = c["name"].split("|"); g[(t[1][:2], t[4] + "/" + t[5])].append((c["name"], v, p, s))
    tee("R8|BTTAB mean ROI over n{1,3} x T x RK by structure|Over-constraint (regular season days, WFA, real voids, measured Betr tables)")
    for k, L in sorted(g.items()):
        tee(f"R8|BTTAB {k[0]} {k[1]}: mean ROI {np.mean([v['roi'] for _, v, _, _ in L]):+.1f} (H1 {np.nanmean([v['h1'] for _, v, _, _ in L]):+.1f}/H2 {np.nanmean([v['h2'] for _, v, _, _ in L]):+.1f}) both>0 {100*np.mean([(v['h1']>0 and v['h2']>0) for _, v, _, _ in L]):.0f}% spd {np.mean([v['spd'] for _, v, _, _ in L]):.2f} lose {np.mean([v['lose'] for _, v, _, _ in L]):.0f}% cells {len(L)}")
    tee("R8|BTCELL builder-like cells (n3 T.55 RK5) by Over constraint:")
    for c, r in res:
        t = c["name"].split("|")
        if t[1].endswith("x3") and t[2] == "T0.55" and t[3] == "RK5" and t[1][:2] in ("5F", "6F", "4F", "3P", "5P", "7F"):
            P, S = pnl(r["recs"], 1, "BETR"); tee(f"R8|BTCELL {c['name']}: {stats_line(met8(P[0], S[0], nonpo))}")
    # same slips under PP table for comparison + over/under hit rates and Over legs per day
    for T in (.53, .55, .57):
        for RK in (3, 5, 7):
            pool = R6.pool("pp_excl", T, RK, "b2", "none"); days = [d for d in pool if not (PO0 <= d <= PO1)]
            L = [c for d in days for c in pool[d] if not c["void"]]; Lo = [c for c in L if c["side"] == "Over"]; Lu = [c for c in L if c["side"] == "Under"]
            tee(f"R8|BTLEGS T{T} RK{RK}: qualified PP legs/day {len(L)/max(len(days),1):.1f} over {len(days)} days; Over legs/day {len(Lo)/max(len(days),1):.2f} hit {np.mean([c['won'] for c in Lo]) if Lo else float('nan'):.4f} (n {len(Lo)}); Under legs/day {len(Lu)/max(len(days),1):.2f} hit {np.mean([c['won'] for c in Lu]):.4f}; days with >=1 qualified Over {sum(1 for d in days if any(c['side']=='Over' for c in pool[d]))}/{len(days)}; days with >=5 legs incl >=1 Over {sum(1 for d in days if len(pool[d])>=5 and any(c['side']=='Over' for c in pool[d]))}")
    # break-even hit for a slip with m Overs: needs Over-leg hit p_o and Under p_u; solve p_u at p_o given
    from math import comb
    def ev_mix(size, kind, po, pu, m):
        tot_ = 0.0
        for ko in range(m + 1):
            for ku in range(size - m + 1):
                h = ko + ku; legs = [dict(won=1.0 if i < h else 0.0, mm=1.0, side="Over" if i < m else "Under") for i in range(size)]
                pr = comb(m, ko) * po ** ko * (1 - po) ** (m - ko) * comb(size - m, ku) * pu ** ku * (1 - pu) ** (size - m - ku)
                tot_ += pr * (R7.pay_betr(size, kind, legs) if True else 0)
        return tot_
    for size, kind in [(4, "F"), (5, "F"), (6, "F"), (5, "P"), (3, "P")]:
        for m in (1, 2):
            if m >= size: continue
            row = []
            for po in (.50, .52, .54, .56):
                lo, hi = .3, .95
                for _ in range(50):
                    mid = (lo + hi) / 2
                    if ev_mix(size, kind, po, mid, m) < 1: lo = mid
                    else: hi = mid
                row.append(f"Over p {po:.2f} -> Under p* {(lo+hi)/2:.4f}")
            tee(f"R8|BTMIX {size}{kind} with {m} Over leg(s) + {size-m} Under: break-even Under hit given Over hit: " + "; ".join(row))


# ------------------------------------------------------------------ SX: Sleeper/Fliff break-even payout tables
PPF_T = R.PPF; PPP_T = R.PPP
UDF_T = {3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}, 5: {5: 10.0, 4: 2.5}, 6: {6: 25.0, 5: 2.6, 4: 0.25}}


def hit_dist(recs, size, kind):
    L = [r for r in recs if r[2] == size and r[3] == kind and not any(r[5])]; n = len(L)
    if not n: return None
    hh = collections.Counter(int(sum(r[4])) for r in L)
    return n, [hh[k] / n for k in range(size + 1)], len(L)


def stage_SX():
    raw = setup8("underdog", None, exist=True)
    build_ds8("ud_excl", raw, "r5hre", True, "none"); R7.set_days(); nonpo, po, win = masks8()
    cfgs = []
    for app in ("sleeper", "fliff"):
        for size in (2, 3, 4, 5, 6):
            for kind in (("P", "F") if size >= 3 else ("P",)):
                for n in (1, 3):
                    for T in (.53, .55, .57):
                        for RK in (3, 5):
                            for key in ("hre", "sr"):
                                cfgs.append(mk8(f"{app}|{size}{kind}x{n}|T{T:.2f}|RK{RK}|{key}|own", "ud_excl", [S_(size, kind, n, T, RK, key, "b2", "nonreg")], ex=app))
    for size in (2, 3, 4, 5, 6):
        for kind in (("P", "F") if size >= 3 else ("P",)):
            for n in (1, 3):
                for T in (.53, .55, .57):
                    for RK in (3, 5):
                        for key in ("hre", "sr"):
                            cfgs.append(mk8(f"UDLINE|{size}{kind}x{n}|T{T:.2f}|RK{RK}|{key}|proxy", "ud_excl", [S_(size, kind, n, T, RK, key, "b2", "nonreg")]))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R8|SX cfgs {len(cfgs)}"); res = par8(cfgs); res.sort(key=lambda t: t[0]["name"])
    G = R6.GDAYS; own_days = {a: sorted(set(k[0] for k in R7.EXIST[a])) for a in R7.EXIST}
    for a in own_days: tee(f"R8|SXDATA {a}: own board days {len(own_days[a])} {own_days[a][0]}..{own_days[a][-1]}; graded window {int(win.sum())} days")
    recs_by = collections.defaultdict(list)
    for c, r in res:
        t = c["name"].split("|"); recs_by[(t[0], t[1], t[2], t[3], t[4])].extend([(rr[0],) + rr[1:] for rr in r["recs"]])
    # per-leg own multiplier on qualified legs
    for app in ("sleeper", "fliff"):
        pool = R6.pool("ud_excl", .55, 5, "b2", "nonreg"); L = [c for d, C in pool.items() if d >= FLAGS_FROM and not (PO0 <= d <= PO1) for c in C if c.get("ex_" + app) and c.get("own_" + app) is not None]
        if L:
            fo = np.array([c["own_" + app] * 1.7857 for c in L]); fu = np.array([c["mm"] * 1.7857 for c in L])
            tee(f"R8|SXMULT {app} qualified legs (T.55 RK5 reg-only, own board, n {len(L)}): own per-leg multiplier mean {fo.mean():.3f} median {np.median(fo):.3f} p10 {np.percentile(fo,10):.3f} p90 {np.percentile(fo,90):.3f}; UD factor of the same legs mean {fu.mean():.3f}; corr {np.corrcoef(fo, fu)[0,1]:.2f}; own/UD ratio mean {np.mean(fo/fu):.3f}; own factor<1.78 share {100*np.mean(fo<1.78):.0f}%; Under share {100*np.mean([c['side']=='Under' for c in L]):.0f}%")
    tee("R8|SXBE ===== break-even payout multipliers (iid-free, empirical hit distribution of the derived slips, slips with a void excluded from the distribution).")
    tee("R8|SXBE cols: slips n | hit shares P(all) P(n-1) P(n-2) | Power: top multiplier needed for ROI 0/+10/+20% | Flex with lower tiers at PP table: top prize needed 0/+10/+20% (PP top) | Flex lower tiers at UD-flat table: top prize needed | uniform scale k vs PP table / vs UD table")
    cellkey = ("T0.55", "RK5", "sr")
    for pool_name, labels in (("own", ("sleeper", "fliff")), ("proxy", ("UDLINE",))):
        for app in labels:
            for size in (2, 3, 4, 5, 6):
                for kind in (("P", "F") if size >= 3 else ("P",)):
                    for tag, sel in (("builder cell T.55 RK5 sr n3", lambda k: k[1].startswith(f"{size}{kind}x3") and k[2:5] == cellkey), ("all cells (T x RK x key x n pooled)", lambda k: k[1].startswith(f"{size}{kind}x"))):
                        recs = []
                        for k, L in recs_by.items():
                            if k[0] != app or not sel(k): continue
                            if pool_name == "own": recs += [r for r in L if R6.GDAYS[r[0]] >= FLAGS_FROM and not (PO0 <= R6.GDAYS[r[0]] <= PO1)]
                            else: recs += [r for r in L if not (PO0 <= R6.GDAYS[r[0]] <= PO1)]
                        hd_ = hit_dist(recs, size, kind)
                        if not hd_: continue
                        n, P_, _ = hd_; days_ = len(set(r[0] for r in recs))
                        sh = P_
                        row = f"R8|SXBE {app} {size}{'P' if kind=='P' else 'F'} [{tag}] n={n} days={days_}: P(all) {sh[size]:.4f} P(n-1) {sh[size-1]:.4f} " + (f"P(n-2) {sh[size-2]:.4f}" if size >= 3 else "")
                        if kind == "P":
                            req = [(1 + r_) / max(sh[size], 1e-9) for r_ in (0, .1, .2)]
                            row += f" | Power top mult needed 0/+10/+20: {req[0]:.2f}/{req[1]:.2f}/{req[2]:.2f} (PP table {PPP_T.get(size)})"
                        else:
                            ppt = PPF_T[size]; udt = UDF_T[size]
                            def top_needed(tab, r_):
                                low = sum(sh[k_] * v_ for k_, v_ in tab.items() if k_ != size and k_ <= size)
                                return ((1 + r_) - low) / max(sh[size], 1e-9)
                            def scale(tab, r_):
                                e = sum(sh[k_] * v_ for k_, v_ in tab.items() if k_ <= size); return (1 + r_) / max(e, 1e-9)
                            row += " | Flex top needed (PP tiers) " + "/".join(f"{top_needed(ppt, r_):.2f}" for r_ in (0, .1, .2)) + f" (PP top {ppt[size]}) | (UD tiers) " + "/".join(f"{top_needed(udt, r_):.2f}" for r_ in (0, .1, .2)) + f" (UD top {udt[size]}) | scale vs PP " + "/".join(f"{scale(ppt, r_):.3f}" for r_ in (0, .1, .2)) + " vs UD " + "/".join(f"{scale(udt, r_):.3f}" for r_ in (0, .1, .2))
                        tee(row)
    # priced ROI of the builder cell under proxies incl own mult (void-aware)
    tee("R8|SXROI builder cell T.55 RK5 sr n3 ROI on own-board window under proxies (void-aware), with scale k needed:")
    for app in ("sleeper", "fliff"):
        for size in (3, 4, 5, 6):
            key = (app, f"{size}Fx3", "T0.55", "RK5", "sr")
            recs = [r for r in recs_by.get(key, []) if R6.GDAYS[r[0]] >= FLAGS_FROM and not (PO0 <= R6.GDAYS[r[0]] <= PO1)]
            if not recs: continue
            out = []
            for lab, price, mmv in (("PPflex", "PP", "ud"), ("UDflex flat", "UD", "flat"), ("UDflex ownmult", "UD", "own")):
                pr = [rec_pr(price, r, mmv) for r in recs]; roi = 100 * np.mean(pr); out.append(f"{lab} ROI {roi:+.1f} (k0 {1/(1+np.mean(pr)):.3f}, k+10 {1.1/(1+np.mean(pr)):.3f}, k+20 {1.2/(1+np.mean(pr)):.3f})")
            tee(f"R8|SXROI {app} {size}Fx3: n {len(recs)} days {len(set(r[0] for r in recs))}: " + "; ".join(out))


# ------------------------------------------------------------------ PP: side-restricted robust search
def stage_PP():
    raw = setup8("prizepicks", ["regular"])
    build_ds8("pp_excl", raw, "r5hre", True, "none"); R7.set_days(); nonpo, po, win = masks8()
    SIDES = {"both": "none", "under": "noov", "over": "noun"}
    cfgs = []
    for side, ex in SIDES.items():
        for size, kind in [(2, "P"), (3, "P"), (4, "P"), (5, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F"), (6, "P")]:
            for n in (1, 3):
                for T in (.53, .55, .57):
                    for RK in (3, 5):
                        for key in ("hre", "sr"):
                            cfgs.append(mk8(f"{size}{kind}x{n}|T{T:.2f}|RK{RK}|{key}|{side}", "pp_excl", [S_(size, kind, n, T, RK, key, "b2", ex)]))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R8|PP cfgs {len(cfgs)}"); res = par8(cfgs); res.sort(key=lambda t: t[0]["name"])
    C = [c for c, _ in res]; P = np.zeros((len(C), len(R6.GDAYS))); Sx = np.zeros_like(P)
    for i, (c, r) in enumerate(res):
        p_, s_ = pnl(r["recs"], 1, "PP"); P[i] = p_[0]; Sx[i] = s_[0]
    np.savez_compressed("/tmp/pp8.npz", P=P, S=Sx)
    nm = lambda i: C[i]["name"].split("|")
    rows = []
    for i in range(len(C)):
        a = met8(P[i], Sx[i], nonpo)
        if a: rows.append((i, a))
    tee("R8|PPSTRUCT mean over T x RK x key x n per structure|side (regular-season days)")
    g = collections.defaultdict(list)
    for i, a in rows: t = nm(i); g[(t[0].split("x")[0], t[4])].append(a)
    for k, L in sorted(g.items()):
        tee(f"R8|PPSTRUCT {k[0]} {k[1]}: mean ROI {np.mean([a['roi'] for a in L]):+.1f} (H1 {np.nanmean([a['h1'] for a in L]):+.1f}/H2 {np.nanmean([a['h2'] for a in L]):+.1f}) both>0 {100*np.mean([(a['h1']>0 and a['h2']>0) for a in L]):.0f}% of {len(L)} spd {np.mean([a['spd'] for a in L]):.2f} lose {np.mean([a['lose'] for a in L]):.0f}% dd {np.mean([a['dd'] for a in L]):.1f}u")
    cells = collections.defaultdict(dict)
    for i, a in rows:
        t = nm(i); cells[(t[0].split("x")[0], t[0].split("x")[1], t[3], t[4])][(t[1], t[2])] = (a, i)
    sm = []
    for cell, d_ in cells.items():
        if len(d_) < 6: continue
        rois = [v[0]["roi"] for v in d_.values()]; both = sum(1 for v in d_.values() if v[0]["h1"] > 0 and v[0]["h2"] > 0)
        sm.append((np.mean(rois), min(rois), sum(r > 0 for r in rois), both, cell, np.mean([v[0]["spd"] for v in d_.values()]), np.mean([v[0]["dd"] for v in d_.values()]), np.mean([v[0]["lose"] for v in d_.values()]), np.mean([v[0]["run"] for v in d_.values()])))
    sm.sort(key=lambda x: -x[0])
    tee("R8|PPSMOOTH top 30 cells by mean ROI over 6 (T x RK) neighbours. cols: struct x n key side | mean min #pos/6 #both/6 | spd dd lose run")
    for m_, mn, npos, both, cell, spd, dd, lose, run in sm[:30]:
        tee(f"R8|PPSMOOTH {cell[0]}x{cell[1]} {cell[2]} {cell[3]}: mean {m_:+.1f} min {mn:+.1f} pos {npos}/6 both {both}/6 | spd {spd:.2f} dd {dd:.1f}u lose {lose:.0f}% run {run:.0f}")
    ok = [x for x in sm if x[2] == 6 and x[3] >= 5]
    tee(f"R8|PPSMOOTH strict pass (6/6 ROI>0 and >=5/6 both halves>0): {len(ok)} of {len(sm)}: " + "; ".join(f"{x[4][0]}x{x[4][1]}/{x[4][2]}/{x[4][3]} ({x[0]:+.1f}, lose {x[7]:.0f}%)" for x in ok))
    ok2 = [x for x in sm if x[2] >= 5 and x[0] > 0]
    tee(f"R8|PPSMOOTH weak pass (>=5/6 ROI>0, mean>0): {len(ok2)}; lowest-frustration 12: " + "; ".join(f"{x[4][0]}x{x[4][1]}/{x[4][2]}/{x[4][3]} ({x[0]:+.1f}, min {x[1]:+.1f}, lose {x[7]:.0f}%, dd {x[6]:.0f}u, spd {x[5]:.1f})" for x in sorted(ok2, key=lambda x: x[7])[:12]))
    for cell, d_ in sorted(cells.items()):
        if cell[3] in ("under", "over") and cell[2] == "hre" and cell[0] in ("3P", "4F", "5F", "6F", "5P") and cell[1] == "3":
            tee(f"R8|PPCELL {cell}: " + " ; ".join(f"T{t[0]} {t[1]} roi {v[0]['roi']:+.1f} lose {v[0]['lose']:.0f}% H1/H2 {v[0]['h1']:+.0f}/{v[0]['h2']:+.0f}" for t, v in sorted(d_.items())))
    days = R6.GDAYS; Pn, Sn = P * nonpo, Sx * nonpo
    for uname, f in (("ALL", lambda c: True), ("under-only", lambda c: c["name"].endswith("|under")), ("over-only", lambda c: c["name"].endswith("|over")), ("both-sides", lambda c: c["name"].endswith("|both")),
                     ("hre key", lambda c: "|hre|" in c["name"]), ("Flex", lambda c: "F" in c["name"].split("|")[0]), ("Power", lambda c: "P" in c["name"].split("|")[0]), ("2-3 pick", lambda c: c["name"][0] in "23")):
        idx = [i for i, c in enumerate(C) if f(c)]
        if len(idx) < 8: continue
        base = [R4.met(Pn[i], Sn[i], days) for i in idx]; base = [b for b in base if b]
        tee(f"R8|PPNEST universe {uname} ({len(idx)} cfgs): mean cfg ROI {np.mean([b['roi'] for b in base]):+.1f}")
        for crit in ("roi", "tstat"):
            for kk in (1, 5, 10):
                pr, sl, ev, picks, rho = R4.nested(Pn, Sn, days, idx, crit, kk)
                if ev.sum() < 20: continue
                e = np.where(ev)[0]; v = R4.met(pr[e], sl[e], [days[i] for i in e])
                if v: tee(f"R8|PPNEST   crit {crit} k{kk}: {fm(v)} | rank-corr {rho:+.2f}")
    for m_, mn, npos, both, cell, spd, dd, lose, run in sm[:6]:
        L = [d_[1] for d_ in cells[cell].values()]; p = P[L].mean(0) * nonpo; s = Sx[L].mean(0) * nonpo
        lo, hi, dd95 = R7.boot7(p, s); lo2, hi2, dd2 = R7.boot7(p, s, hc=.08)
        tee(f"R8|PPENS {cell}: {fm(met8(p, s, nonpo))} | boot90 ROI [{lo:+.1f},{hi:+.1f}] DD95 {dd95:.1f}u | hc8 [{lo2:+.1f},{hi2:+.1f}] DD95 {dd2:.1f}u")
        save_series("PP8ENS_" + "_".join(cell), p, s)


# ------------------------------------------------------------------ NV: novel UD structures, marginal ROI on UDB, placebos
def udb_sets(T=.55, key="sr"): return [S_(2, "P", 2, T, 5, key, "none", "hi"), S_(4, "F", 1, T, 3, key, "none", "hi")]


def nv_cands():
    """name -> list of extra sets appended in chain after UDB"""
    X = {}
    for T in (.56, .58, .60):
        for RK in (1, 2):
            X[f"3Fx1 top RK{RK} T{T}"] = [S_(3, "F", 1, T, RK, "sr", "none", "hi")]
            X[f"3Fx2 top RK{RK} T{T}"] = [S_(3, "F", 2, T, RK, "sr", "none", "hi")]
    for T in (.54, .55, .56):
        X[f"3Fx2 RK3 T{T}"] = [S_(3, "F", 2, T, 3, "sr", "none", "hi")]
    for T in (.50, .52, .54):
        for RK in (3, 5):
            X[f"2P hi-Over x1 RK{RK} T{T}"] = [S_(2, "P", 1, T, RK, "sr", "none", "onlyhiov")]
            X[f"2P hi-Over x2 RK{RK} T{T}"] = [S_(2, "P", 2, T, RK, "sr", "none", "onlyhiov")]
    for T in (.54, .55, .56):
        X[f"2P mixed O+U x1 T{T}"] = [dict(S_(2, "P", 1, T, 5, "sr", "none", "hi"), ovmin=1, ovmax=1)]
        X[f"2P mixed O+U x2 T{T}"] = [dict(S_(2, "P", 2, T, 5, "sr", "none", "hi"), ovmin=1, ovmax=1)]
        X[f"4F mixed 2O+2U x1 T{T}"] = [dict(S_(4, "F", 1, T, 3, "sr", "none", "hi"), ovmin=2, ovmax=2)]
        X[f"2P Under+Under x1 T{T}"] = [dict(S_(2, "P", 1, T, 5, "sr", "none", "hi"), ovmin=0, ovmax=0)]
    for T in (.55, .57):
        for RK in (3, 5):
            X[f"5Fx1 insured RK{RK} T{T}"] = [S_(5, "F", 1, T, RK, "sr", "none", "hi")]
            X[f"6Fx1 insured RK{RK} T{T}"] = [S_(6, "F", 1, T, RK, "sr", "none", "hi")]
    return X


def stage_NV():
    raw = setup8("underdog", None, flags=True)
    build_ds8("ud_none", raw, "r5hre", True, "none"); build_ds8("ud_rank", raw, "r5hre", True, "rank"); R7.set_days(); nonpo, po, win = masks8()
    X = nv_cands(); cfgs = [mk8("BASE", "ud_none", udb_sets(), "chain")]
    for nme, sets in X.items():
        cfgs.append(mk8("X|" + nme, "ud_none", udb_sets() + sets, "chain"))
        cfgs.append(mk8("XR|" + nme, "ud_rank", udb_sets() + sets, "chain"))
        cfgs.append(mk8("XS|" + nme, "ud_none", sets, "indep"))
    cfgs.append(mk8("BASER", "ud_rank", udb_sets(), "chain"))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R8|NV cfgs {len(cfgs)}"); res = par8(cfgs); byn = {c["name"]: (c, r) for c, r in res}
    R_ = {}
    for n_, (c, r) in byn.items():
        P, S = pnl(r["recs"], len(c["sets"]), "UD"); R_[n_] = (P, S, c)
    def line_set(P, S, si, mask): return met8(P[si], S[si], mask)
    base = R_.get("BASE"); baseR = R_.get("BASER")
    if base: tee(f"R8|NVBASE UDB chained (all-legs universe), regular days: {stats_line(met8(base[0].sum(0), base[1].sum(0), nonpo))}")
    if baseR: tee(f"R8|NVBASE UDB chained placeable-rank on flag window: {stats_line(met8(baseR[0].sum(0), baseR[1].sum(0), win))}; all-legs same window: {stats_line(met8(base[0].sum(0), base[1].sum(0), win))}")
    tee("R8|NVTAB marginal slips of structure X appended AFTER UDB (chain: <=1 shared player, cap 2/day across ALL UD slips); cols: X alone (own slips) full window | flag window all-legs | flag window placeable-rank | combined UDB+X ROI")
    rows = []
    for nme in X:
        a = R_.get("X|" + nme)
        if not a: continue
        P, S, c = a; nb = 2; Px = P[nb:].sum(0); Sx = S[nb:].sum(0)
        v = met8(Px, Sx, nonpo); w = met8(Px, Sx, win); comb = met8(P.sum(0), S.sum(0), nonpo)
        b = R_.get("XR|" + nme); wr = None
        if b: wr = met8(b[0][nb:].sum(0), b[1][nb:].sum(0), win)
        alone = R_.get("XS|" + nme); al = met8(alone[0].sum(0), alone[1].sum(0), nonpo) if alone else None
        rows.append((nme, v, w, wr, comb, al))
        tee(f"R8|NVTAB {nme}: MARGINAL {stats_line(v)} | flagwin all {stats_line(w)} | flagwin placeable {stats_line(wr)} | UDB+X {stats_line(comb)} | X independent (not chained) {stats_line(al)}")
    # placebo: outcome shuffle within (day, side, prop, line_type) groups, full pipeline repeated
    pb_cfgs = [("BASE", udb_sets(), "chain")] + [(nme, udb_sets() + X[nme], "chain") for nme in X if (nme.endswith("T0.58") and "RK2" in nme) or nme in ("3Fx2 RK3 T0.55", "2P hi-Over x1 RK5 T0.52", "2P mixed O+U x1 T0.55", "2P mixed O+U x2 T0.55", "5Fx1 insured RK5 T0.55", "6Fx1 insured RK5 T0.55", "4F mixed 2O+2U x1 T0.55", "2P Under+Under x1 T0.55")]
    global RAW8_PB, PB_CFGS; RAW8_PB = raw; PB_CFGS = pb_cfgs
    tee(f"R8|NVPB placebo seeds {NPB} x {len(pb_cfgs)} structure sets (outcome shuffle inside each day x side x prop x line-type group; qualification + ranking + build re-run; null of 'ranking/qualification skill')")
    seeds = list(range(1, NPB + 1))
    with Pool(min(PROCS, 3)) as pl: outs = pl.map(pb_worker, seeds)
    for j, (nme, sets, mode) in enumerate(pb_cfgs):
        vals = [o[j] for o in outs if o and o[j] is not None]
        if nme == "BASE": real = met8(base[0].sum(0), base[1].sum(0), nonpo)["roi"]
        else:
            a = R_.get("X|" + nme); Px = a[0][2:].sum(0); Sx = a[1][2:].sum(0); mm_ = met8(Px, Sx, nonpo); real = mm_["roi"] if mm_ else float("nan")
        if vals:
            tee(f"R8|NVPB {nme}: real {'marginal ' if nme!='BASE' else ''}ROI {real:+.1f} | placebo n {len(vals)} mean {np.mean(vals):+.1f} sd {np.std(vals):.1f} p95 {np.percentile(vals,95):+.1f} max {np.max(vals):+.1f} | real percentile {100*np.mean([v <= real for v in vals]):.0f}%")


def pb_worker(seed):
    try:
        build_ds8(f"pb{seed}", RAW8_PB, "r5hre", True, "none", shuffle=seed); R7.set_days(); nonpo, po, win = masks8(); out = []
        for item in PB_CFGS:
            nme, sets, mode = item[:3]; k0 = item[3] if len(item) > 3 else (0 if nme == "BASE" else 2)
            r = eval8(mk8(nme, f"pb{seed}", sets, mode)); P, S = pnl(r["recs"], len(sets), "UD")
            p, s = P[k0:].sum(0), S[k0:].sum(0)
            m = s * nonpo; out.append(100 * float((p * nonpo).sum()) / max(float(m.sum()), 1e-9) if m.sum() >= 10 else None)
        R6.DS.pop(f"pb{seed}", None); R6.PC.clear(); return out
    except Exception as e:
        import traceback; print("PBERR", seed, repr(e), traceback.format_exc()[-600:], flush=True); return None


# ------------------------------------------------------------------ PF: portfolio / frontier
def stage_PF():
    comp = os.environ.get("PFSETS", "UDB,UDH,UDC,PP5F,PP5F57,PP3P57,SL5,FL5").split(",")
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    R6.TEAM = {}; R6.TEAM["ex"], R6.TEAM["per"] = R7.load_team7(conn); R7.load_game_map(conn)
    rawu, _ = load_raw8(conn, "underdog", None); rawp, _ = load_raw8(conn, "prizepicks", ["regular"]); R7.load_exist(conn); load_flags(conn); conn.close()
    build_ds8("ud_none", rawu, "r5hre", True, "none"); build_ds8("ud_rank", rawu, "r5hre", True, "rank"); build_ds8("pp_excl", rawp, "r5hre", True, "none"); R7.set_days()
    nonpo, po, win = masks8()
    REG = {
        "UDB": (mk8("UDB", "ud_none", udb_sets(), "chain"), "UD", None),
        "UDH": (mk8("UDH", "ud_none", udb_sets(.55, "rav_hand_shr"), "chain"), "UD", None),
        "UDBR": (mk8("UDBR", "ud_rank", udb_sets(), "chain"), "UD", None),
        "UDC": (mk8("UDC", "ud_none", [S_(4, "F", 3, .55, 3, "sr", "none", "hi")], "indep"), "UD", None),
        "UDCR": (mk8("UDCR", "ud_rank", [S_(4, "F", 3, .55, 3, "sr", "none", "hi")], "indep"), "UD", None),
        "UD3TR": (mk8("UD3TR", "ud_rank", [S_(3, "F", 2, .58, 2, "sr", "none", "hi")], "indep"), "UD", None),
        "UDHR": (mk8("UDHR", "ud_rank", udb_sets(.55, "rav_hand_shr"), "chain"), "UD", None),
        "UD3T": (mk8("UD3T", "ud_none", [S_(3, "F", 2, .58, 2, "sr", "none", "hi")], "indep"), "UD", None),
        "PP5F": (mk8("PP5F", "pp_excl", [S_(5, "F", 3, .55, 5, "hre", "b2")], "indep"), "PP", None),
        "PP5F57": (mk8("PP5F57", "pp_excl", [S_(5, "F", 3, .57, 5, "hre", "b2")], "indep"), "PP", None),
        "PP3P57": (mk8("PP3P57", "pp_excl", [S_(3, "P", 3, .57, 5, "hre", "b2")], "indep"), "PP", None),
        "PP6F": (mk8("PP6F", "pp_excl", [S_(6, "F", 3, .55, 5, "hre", "b2")], "indep"), "PP", None),
        "SL5": (mk8("SL5", "ud_none", [S_(5, "F", 3, .55, 5, "sr", "b2", "nonreg")], "indep", ex="sleeper"), "PP", None),
        "FL5": (mk8("FL5", "ud_none", [S_(5, "F", 3, .55, 5, "sr", "b2", "nonreg")], "indep", ex="fliff"), "PP", None),
    }
    ex = os.environ.get("PFEXTRA", "")
    cfgs = [REG[c][0] for c in comp if c in REG]; res = par8(cfgs); byn = {c["name"]: (c, r) for c, r in res}
    days = R6.GDAYS; ix = {str(d): i for i, d in enumerate(days)}
    slips = []; GAME = R7.GAME
    for nme in comp:
        if nme not in byn: continue
        c, r = byn[nme]; price = REG[nme][1]
        P, S = pnl(r["recs"], len(c["sets"]), price); p, s = P.sum(0), S.sum(0)
        tee(f"R8|PFSET {nme}: regular days {stats_line(met8(p, s, nonpo))} | flag window {stats_line(met8(p, s, win))}")
        for rr in r["recs"]:
            d = days[rr[0]]; legs = rr[9]
            slips.append(dict(d=str(d), set=nme, pr=rec_pr(price, rr), legs=legs, game=[GAME.get((l[0], d)) or f"{d}-{l[4]}" for l in legs]))
    prio = {n: i for i, n in enumerate(comp)}; byday = collections.defaultdict(list)
    for k in slips: byday[k["d"]].append(k)
    capsets = {"nocap": (99, 99, 99), "P4L3G8": (4, 3, 8), "P3L2G6": (3, 2, 6), "P2L2G5": (2, 2, 5), "P2L1G4": (2, 1, 4)}

    def run_caps(sub, cap):
        pcap, lcap, gcap = cap; P = np.zeros(len(days)); S = np.zeros(len(days))
        for d, L in byday.items():
            pc = collections.Counter(); lc = collections.Counter(); gc = collections.Counter()
            for k in sorted([x for x in L if x["set"] in sub], key=lambda k: prio[k["set"]]):
                pids = [l[0] for l in k["legs"]]; lkeys = [(l[0], l[1], l[2]) for l in k["legs"]]; games = set(k["game"])
                if any(pc[x] + 1 > pcap for x in pids) or any(lc[x] + 1 > lcap for x in lkeys) or any(gc[x] + 1 > gcap for x in games): continue
                for x in pids: pc[x] += 1
                for x in lkeys: lc[x] += 1
                for x in games: gc[x] += 1
                P[ix[d]] += k["pr"]; S[ix[d]] += 1
        return P, S
    tee("R8|PFFRONT cumulative sets in priority order (regular-season days) under exposure caps player/leg/game")
    ser = {}
    for cn in ("nocap", "P3L2G6", "P2L2G5"):
        for upto in range(1, len(comp) + 1):
            sub = set(comp[:upto]); P, S = run_caps(sub, capsets[cn]); ser[(cn, upto)] = (P, S)
            tee(f"R8|PFFRONT {cn} +{comp[upto-1]} -> {'+'.join(comp[:upto])}: {stats_line(met8(P, S, nonpo))} | flag window {stats_line(met8(P, S, win))}")
    # app-level sets alone and stake MC
    rng = np.random.default_rng(11)

    def mc(P, S, stake, H, hc, B=3000):
        m = nonpo; p = P[m] * stake - hc * S[m] * stake; n = len(p); dds = np.zeros(B); dr = np.zeros(B); fin = np.zeros(B); nb = int(math.ceil(H / 7))
        for b in range(B):
            st = rng.integers(0, n, nb); ixs = np.concatenate([(np.arange(7) + q) % n for q in st])[:H]; x = p[ixs]; cs = np.cumsum(x); hw = np.maximum.accumulate(np.maximum(cs, 0)); dds[b] = (hw - cs).max(); fin[b] = cs[-1]
            best = 0; cur = 0; mx = 0
            for v in cs:
                if v > best: best = v; cur = 0
                else: cur += 1; mx = max(mx, cur)
            dr[b] = mx
        return np.median(dds), np.percentile(dds, 95), np.percentile(dr, 95), float((fin < 0).mean()), float(np.median(fin))
    for nme in comp:
        if nme not in byn: continue
        c, r = byn[nme]; P, S = pnl(r["recs"], len(c["sets"]), REG[nme][1]); p, s = P.sum(0), S.sum(0)
        for stake in (.2, .3, .5):
            a = mc(p, s, stake, 100, 0.0); b2 = mc(p, s, stake, 100, .08)
            tee(f"R8|PFMC {nme} stake {stake}u H100: DD med/p95 {a[0]:.1f}/{a[1]:.1f}u drought p95 {a[2]:.0f}d P(final<0) {100*a[3]:.0f}% median {a[4]:+.1f}u | hc8: DD {b2[0]:.1f}/{b2[1]:.1f}u P(<0) {100*b2[3]:.0f}% median {b2[4]:+.1f}u")
    for cn, upto in (("P3L2G6", len(comp)), ("P3L2G6", 3), ("P3L2G6", 2)):
        P, S = ser[(cn, upto)]
        for stake in (.2, .3, .5):
            a = mc(P, S, stake, 100, 0.0); b2 = mc(P, S, stake, 100, .08)
            tee(f"R8|PFMC portfolio {cn} first {upto} sets stake {stake}u H100: DD med/p95 {a[0]:.1f}/{a[1]:.1f}u drought p95 {a[2]:.0f}d P(<0) {100*a[3]:.0f}% median {a[4]:+.1f}u | hc8: DD p95 {b2[1]:.1f}u P(<0) {100*b2[3]:.0f}% median {b2[4]:+.1f}u")
    for nme in comp:
        if nme in byn:
            c, r = byn[nme]; P, S = pnl(r["recs"], len(c["sets"]), REG[nme][1]); save_series("PF8_" + nme, P.sum(0), S.sum(0))
    # UD tier frontier (chain: <=1 shared player across ALL UD slips, cap 2/day) on the placeable-rank universe: slips/day vs ROI
    base = udb_sets()
    tiers = [("F0 UDB", []), ("F1 +4Fx3 T.54 RK4", [S_(4, "F", 3, .54, 4, "sr", "none", "hi")]), ("F2 +2Px3 T.53 RK5", [S_(2, "P", 3, .53, 5, "sr", "none", "hi")]),
             ("F3 +4Fx3 T.53 RK5 +3Fx3 T.54 RK4", [S_(4, "F", 3, .53, 5, "sr", "none", "hi"), S_(3, "F", 3, .54, 4, "sr", "none", "hi")]),
             ("F4 +5Fx2 T.54 RK5 +2Px3 T.52 RK6", [S_(5, "F", 2, .54, 5, "sr", "none", "hi"), S_(2, "P", 3, .52, 6, "sr", "none", "hi")]),
             ("F5 +4Fx4 T.52 RK6 +6Fx1 T.54 RK5", [S_(4, "F", 4, .52, 6, "sr", "none", "hi"), S_(6, "F", 1, .54, 5, "sr", "none", "hi")])]
    acc = []; fc = []
    for i, (lab, extra) in enumerate(tiers):
        acc = acc + extra; fc.append(mk8(f"UDF{i}", "ud_rank", base + acc, "chain"))
    fres = par8(fc); fb = {c["name"]: (c, r) for c, r in fres}
    tee("R8|UDFRONT UD-only tier frontier (chain, placeable-rank universe, sr key): cumulative tiers; marginal = slips added by the last tier only")
    prevP = prevS = None
    for i, (lab, extra) in enumerate(tiers):
        c, r = fb[f"UDF{i}"]; P, S = pnl(r["recs"], len(c["sets"]), "UD"); p, s = P.sum(0), S.sum(0)
        mrg = ""
        if prevP is not None:
            dp, ds_ = p - prevP, s - prevS; mv = met8(dp, ds_, nonpo)
            mrg = f" | marginal tier: {stats_line(mv)}"
        tee(f"R8|UDFRONT {lab}: regular days {stats_line(met8(p, s, nonpo))} | flag window {stats_line(met8(p, s, win))}{mrg}")
        prevP, prevS = p, s


def stage_MX():
    raw = setup8("underdog", None, flags=True)
    build_ds8("ud_none", raw, "r5hre", True, "none"); build_ds8("ud_rank", raw, "r5hre", True, "rank")
    build_ds8("udk_none", raw, "rankK", True, "none"); build_ds8("udk_rank", raw, "rankK", True, "rank"); R7.set_days(); nonpo, po, win = masks8()
    def pair(T, RK, key, mixed):
        d = S_(2, "P", 2, T, RK, key, "none", "hi")
        return [dict(d, ovmin=1, ovmax=1)] if mixed else [d]
    cfgs = []
    for ds in ("ud_none", "ud_rank", "udk_none", "udk_rank"):
        for T in (.54, .55, .56):
            for RK in (4, 5, 6, 7):
                for key in ("sr", "rav_hand_shr"):
                    for mixed in (0, 1):
                        cfgs.append(mk8(f"PAIR|{ds}|T{T}|RK{RK}|{key}|{'mixed' if mixed else 'plain'}", ds, pair(T, RK, key, mixed), "indep"))
            for key in ("sr", "rav_hand_shr"):
                for mixed in (0, 1):
                    cfgs.append(mk8(f"UDBX|{ds}|T{T}|RK5|{key}|{'mixed' if mixed else 'plain'}", ds, pair(T, 5, key, mixed) + [S_(4, "F", 1, T, 3, key, "none", "hi")], "chain"))
    tee(f"R8|MX cfgs {len(cfgs)}"); res = par8(cfgs); R_ = {}
    for c, r in res:
        P, S = pnl(r["recs"], len(c["sets"]), "UD"); R_[c["name"]] = (P.sum(0), S.sum(0))
    for fam in ("PAIR", "UDBX"):
        tee(f"R8|MXTAB {fam}: mean over T{{.54,.55,.56}} x RK x key cells; mixed vs plain; window = full Jan-Dec regular days for none-universes, flag window for placeable-rank universes")
        for ds in ("ud_none", "ud_rank", "udk_none", "udk_rank"):
            for key in ("sr", "rav_hand_shr"):
                row = {}
                for kind in ("plain", "mixed"):
                    L = [(R_[n]) for n in R_ if n.startswith(fam + "|" + ds + "|") and n.endswith(f"|{key}|{kind}")]
                    mask = win if ds.endswith("rank") else nonpo
                    ms = [met8(p, s, mask) for p, s in L]; ms = [m for m in ms if m]
                    row[kind] = ms
                if row["plain"] and row["mixed"]:
                    f_ = lambda ms: f"ROI {np.mean([m['roi'] for m in ms]):+.1f} (H1 {np.nanmean([m['h1'] for m in ms]) if not all(m['h1']!=m['h1'] for m in ms) else float('nan'):+.1f}/H2 {np.nanmean([m['h2'] for m in ms]):+.1f}) both>0 {100*np.mean([(m['h1']>0 and m['h2']>0) for m in ms]):.0f}% lose {np.mean([m['lose'] for m in ms]):.0f}% dd {np.mean([m['dd'] for m in ms]):.1f}u spd {np.mean([m['spd'] for m in ms]):.2f} cells {len(ms)}"
                    tee(f"R8|MXTAB {fam} {ds} {key}: PLAIN {f_(row['plain'])} || MIXED {f_(row['mixed'])}")
    for ds in ("ud_none", "ud_rank", "udk_none", "udk_rank"):
        for fam, rk in (("PAIR", "RK5"), ("UDBX", "RK5")):
            a = R_.get(f"{fam}|{ds}|T0.55|{rk}|sr|plain"); b = R_.get(f"{fam}|{ds}|T0.55|{rk}|sr|mixed")
            if a and b:
                mask = win if ds.endswith("rank") else nonpo
                q = R6.paired(a[0], a[1], b[0], b[1], mask); tee(f"R8|MXPAIR {fam} {ds} T.55 RK5 sr: mixed MINUS plain dROI {q['d_roi']:+.1f} [{q['lo']:+.1f},{q['hi']:+.1f}] P>0 {q['p']:.2f} | plain {stats_line(met8(a[0], a[1], mask))} | mixed {stats_line(met8(b[0], b[1], mask))}")
    global RAW8_PB, PB_CFGS; RAW8_PB = raw
    PB_CFGS = [("PAIRplain", pair(.55, 5, "sr", 0), "indep", 0), ("PAIRmixed", pair(.55, 5, "sr", 1), "indep", 0), ("UDBXplain", pair(.55, 5, "sr", 0) + [S_(4, "F", 1, .55, 3, "sr", "none", "hi")], "chain", 0), ("UDBXmixed", pair(.55, 5, "sr", 1) + [S_(4, "F", 1, .55, 3, "sr", "none", "hi")], "chain", 0)]
    with Pool(min(PROCS, 3)) as pl: outs = pl.map(pb_worker, list(range(1, NPB + 1)))
    real = {"PAIRplain": R_["PAIR|ud_none|T0.55|RK5|sr|plain"], "PAIRmixed": R_["PAIR|ud_none|T0.55|RK5|sr|mixed"], "UDBXplain": R_["UDBX|ud_none|T0.55|RK5|sr|plain"], "UDBXmixed": R_["UDBX|ud_none|T0.55|RK5|sr|mixed"]}
    for j, item in enumerate(PB_CFGS):
        vals = [o[j] for o in outs if o and o[j] is not None]; p, s = real[item[0]]; m = met8(p, s, nonpo)
        if vals and m: tee(f"R8|MXPB {item[0]}: real ROI {m['roi']:+.1f} (H1 {m['h1']:+.1f}/H2 {m['h2']:+.1f}, lose {m['lose']:.0f}%, dd {m['dd']:.1f}u, spd {m['spd']:.2f}) | placebo n {len(vals)} mean {np.mean(vals):+.1f} sd {np.std(vals):.1f} p95 {np.percentile(vals,95):+.1f} max {np.max(vals):+.1f} | real percentile {100*np.mean([v <= m['roi'] for v in vals]):.0f}%")
    for nme in ("PAIR|ud_none|T0.55|RK5|sr|mixed", "UDBX|ud_none|T0.55|RK5|sr|mixed", "UDBX|ud_none|T0.55|RK5|sr|plain"):
        p, s = R_[nme]; lo, hi, dd = R7.boot7(p * nonpo, s * nonpo); lo2, hi2, dd2 = R7.boot7(p * nonpo, s * nonpo, hc=.08)
        tee(f"R8|MXBOOT {nme}: boot90 ROI [{lo:+.1f},{hi:+.1f}] DD95 {dd:.1f}u | hc8 [{lo2:+.1f},{hi2:+.1f}] DD95 {dd2:.1f}u"); save_series("MX_" + nme.replace("|", "_"), p, s)


STAGES = {"MX": stage_MX, "U": stage_U, "BT": stage_BT, "SX": stage_SX, "PP": stage_PP, "NV": stage_NV, "PF": stage_PF}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R8|START stage {STG8} run {RUN8} DEND {DEND} procs {PROCS}")
    STAGES[STG8](); tee(f"R8|DONE stage {STG8} in {time.time()-t0:.0f}s")
