#!/usr/bin/env python3
"""
X2 PLACE7: placement-time pricing (research only, NBA). Is a sportsbook price stamped a few minutes after the app board usable,
given the owner places by hand after the pipeline finishes? See nba/research/X2_PLACE7_R1.md.
Reads nba_research / nba_market / nba_control and board-file history in git. Writes ONLY nba_research.x2_place7_out.
Run: nba-research-run.yml script=research_x2_place7.py env STAGE=all|place|hist
"""
import json, math, os, sys, time, traceback
from collections import defaultdict
import numpy as np
import pandas as pd
import psycopg

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nba_names as NN                      # noqa: E402
import research_x2_legs_build as B          # noqa: E402
import research_x2_settle as S              # noqa: E402

T0 = time.time()
STAGE = os.environ.get("STAGE", "all")
NBOOT = 2000
CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
CONN.execute("SET statement_timeout = '900s'")
OUT = "nba_research.x2_place7_out"
STAKE = {"prizepicks": 5, "underdog": 2, "fliff": 10, "sleeper": 5, "betr": 2}
STRUCTS = {"prizepicks": [("power", 2), ("power", 3), ("power", 4), ("flex", 2), ("flex", 3), ("flex", 4)],
           "underdog": [("standard", 2), ("flex", 3), ("flex", 4)],
           "betr": [("perfect", 2), ("perfect", 3), ("perfect", 4), ("flex", 2), ("flex", 3), ("flex", 4)],
           "sleeper": [("max", 2), ("max", 3), ("max", 4)], "fliff": [("max", 2), ("max", 3), ("max", 4)]}
PP_BE = 6 ** (-1 / 3)
UD_BE = 6.5 ** (-1 / 3)


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def q(sql, params=None):
    with CONN.cursor() as cur:
        cur.execute(sql, params)
        cols = [c.name for c in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)


def clean(v):
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float):
        return None if v != v else round(v, 4)
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    return v


def emit(section, **r):
    js = json.dumps({k: clean(v) for k, v in r.items()}, default=str)
    CONN.execute(f"INSERT INTO {OUT} (section, data) VALUES (%s, %s::jsonb)", (section, js))
    print("OUT", section, js, flush=True)


def boot(num, den, seed=5):
    """day-clustered 95% interval of sum(num)/sum(den)"""
    num, den = np.asarray(num, float), np.asarray(den, float)
    if len(num) < 2 or den.sum() == 0:
        return [None, None]
    ix = np.random.default_rng(seed).integers(0, len(num), (NBOOT, len(num)))
    with np.errstate(invalid="ignore", divide="ignore"):
        r = num[ix].sum(1) / den[ix].sum(1)
    return [float(np.nanquantile(r, .025)), float(np.nanquantile(r, .975))]


def epoch(s):
    return (pd.to_datetime(s, utc=True) - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()


def pkey(mk):
    return B.prop_of(B.base_market(mk))


# ============================================================================================ 2026-27 legs
def load_legs():
    L = q("""SELECT game_date::text d, app, name_key nk, prop, line::float8 line, side, line_type, is_alt, mult::float8 mult,
             coalesce(team,'') team, game_id, snapshot_ts, commence_time, stat_actual::float8 stat, side_status, special,
             prediction_market pm, playable FROM nba_research.x2_legs
             WHERE game_date >= '2026-10-20' AND app IN ('prizepicks','underdog','betr','sleeper','fliff')
             AND side_status = 1 AND special IN (0,3)""")
    K = ["d", "app", "nk", "prop", "line", "side"]
    P = q("""SELECT game_date::text d, app, name_key nk, prop, line::float8 line, side, p_win::float8 p_s, p_win_latest::float8 p_l
             FROM nba_research.x2_final2_v WHERE game_date >= '2026-10-20' AND app IN ('prizepicks','underdog','betr','sleeper','fliff')""")
    T = q("""SELECT game_date::text d, app, name_key nk, prop, line::float8 line, side, late_min::float8 late_min
             FROM nba_research.x2_strict_price WHERE game_date >= '2026-10-20'""")
    St = q("""SELECT game_date::text d, app, name_key nk, prop, line::float8 line, side, status FROM nba_research.x2_settle_legs
              WHERE game_date >= '2026-10-20'""")
    for X in (L, P, T, St):
        X["line"] = X.line.astype(float).round(2)
    for X in (P, T, St):
        X.drop_duplicates(K, inplace=True)
    L = L.merge(P, on=K, how="left").merge(T, on=K, how="left").merge(St, on=K, how="left")
    log(f"legs loaded {len(L)} scored {L.p_s.notna().sum()} status {L.status.value_counts().to_dict()}")
    L["mult"] = L.mult.astype(float).fillna(1.0)
    for c in ("stat", "late_min", "p_s", "p_l"):
        L[c] = L[c].astype(float)
    return L


def playable(L):
    a = L.app
    ok = L.playable.astype(bool) & L.status.isin(["W", "L", "V", "T"])
    ok &= np.where(a == "prizepicks", (L.line_type == "regular") & ~L.is_alt.astype(bool) & ((L.line % 1 - .5).abs() < 1e-3), True)
    ok &= np.where(a == "underdog", (L.special == 0) & (L.pm != True) & ~L.is_alt.astype(bool), True)  # noqa: E712
    ok &= np.where(a == "betr", (L.special == 0) & (L.line_type == "regular"), True)
    ok &= np.where(a.isin(["sleeper", "fliff"]), L.special == 0, True)
    return L[ok].copy()


def break_even(app, mult):
    return np.select([app == "prizepicks", app == "betr", app == "underdog"],
                     [np.full(len(app), PP_BE), np.full(len(app), PP_BE), UD_BE / mult], 1 / mult)


# ============================================================================================ timeline
def timeline(L):
    bk = q("""SELECT game_date::text d, extract(epoch FROM min(snapshot_ts))::float8 bmin, extract(epoch FROM max(snapshot_ts))::float8 bmax
              FROM nba_market.board_snapshots WHERE game_date >= '2026-10-20' AND snapshot_label='window'
              AND bookmaker IN ('draftkings','fanduel','betmgm','betrivers','bovada','williamhill_us','betonlineag','fanatics')
              GROUP BY 1""")
    p3 = q("""SELECT run_key::text d, extract(epoch FROM max(finished_at))::float8 fin, extract(epoch FROM min(claimed_at))::float8 claim
              FROM nba_control.pipeline_runs WHERE pipeline='P3' AND run_key::text >= '2026-10-20' GROUP BY 1""")
    p3["d"] = p3.d.str[:10]
    p3 = p3.drop_duplicates("d")
    cl = q("""SELECT game_date::text d, bookmaker app, extract(epoch FROM max(fetched_at))::float8 close_ts FROM nba_market.board_snapshots
              WHERE game_date >= '2026-10-20' AND snapshot_label='close' AND bookmaker IN ('prizepicks','underdog','sleeper','fliff')
              GROUP BY 1,2""")
    L["snap"] = epoch(L.snapshot_ts)
    L["tip"] = epoch(L.commence_time)
    day = L.groupby(["d", "app"]).agg(board=("snap", "median"), tip=("tip", "min")).reset_index()
    day = day.merge(bk, on="d", how="left").merge(p3, on="d", how="left").merge(cl, on=["d", "app"], how="left")
    for c in ("board", "tip", "bmin", "bmax", "fin", "close_ts"):
        day[c] = day[c].astype(float)
    day["per"] = np.where(day.d < "2026-11-22", "to 11-21", "from 11-22")
    for (app, per), g in day.groupby(["app", "per"]):
        f = lambda s: [float(x) for x in np.nanquantile(s, [.1, .5, .9])] if s.notna().any() else None
        emit("timeline", app=app, period=per, days=len(g), board_utc_hour=f((g.board % 86400) / 3600),
             book_stamp_minus_board_min=f((g.bmax - g.board) / 60), first_book_stamp_minus_board_min=f((g.bmin - g.board) / 60),
             p3_finish_minus_board_min=f((g.fin - g.board) / 60), p3_finish_minus_book_min=f((g.fin - g.bmax) / 60),
             close_minus_board_min=f((g.close_ts - g.board) / 60), first_tip_minus_board_min=f((g.tip - g.board) / 60),
             first_tip_minus_finish_min=f((g.tip - g.fin) / 60), days_book_after_finish=int((g.bmax > g.fin).sum()),
             days_with_finish=int(g.fin.notna().sum()), days_with_close=int(g.close_ts.notna().sum()))
    return day


# ============================================================================================ later snapshots
def close_lines():
    """{(d, app, nk, prop, side): {line: (mult, is_alt)}} from the DB close snapshot. app fliff = Fliff SPORTSBOOK close (proxy)."""
    C = q("""SELECT game_date::text d, bookmaker app, market_key mk, player, side, line::float8 line, multiplier::float8 mult
             FROM nba_market.board_snapshots WHERE game_date >= '2026-10-20' AND snapshot_label='close'
             AND bookmaker IN ('prizepicks','underdog','sleeper','fliff')""")
    out = defaultdict(dict)
    nm, pm = {}, {}
    for r in C.itertuples(index=False):
        if r.player not in nm:
            nm[r.player] = NN.norm_name(r.player)
        if r.mk not in pm:
            pm[r.mk] = (pkey(r.mk), r.mk.endswith("_alternate") or r.mk.endswith("_promo"))
        prop, alt = pm[r.mk]
        out[(r.d, r.app, nm[r.player], prop, "O" if r.side == "Over" else "U")][round(float(r.line), 2)] = (r.mult, alt)
    have = set(zip(C.d, C.app))
    log(f"close rows {len(C)}")
    return out, have


def git_captures(L, day):
    """later board captures committed in git: {(d, app): [(ts, {key: {line: alt}})]} strictly after the leg board, before first tip"""
    import research_x2_play as P
    P.git("fetch", "--filter=blob:none", "--shallow-since=2026-10-17", "origin", "main")
    out = defaultdict(list)
    for app in ("prizepicks", "underdog", "betr", "sleeper"):
        try:
            caps = P.index_captures(app)
            ts = np.array([c[0] for c in caps])
            want = []
            for r in day[day.app == app].itertuples(index=False):
                if not (r.board == r.board and r.tip == r.tip):
                    continue
                for i in np.where((ts > r.board + 90) & (ts < r.tip))[0]:
                    want.append((r.d, r.board, int(i)))
            emit("git_index", app=app, commits=len(caps), later_captures=len(want), days_with_any=len({w[0] for w in want}),
                 days=int((day.app == app).sum()),
                 offsets_min_quantiles=[float(x) for x in np.quantile([(ts[i] - b) / 60 for _, b, i in want], [0, .1, .25, .5, .75, .9, 1])]
                 if want else None)
            oids = list({caps[i][1] for _, _, i in want})
            for j in range(0, len(oids), 30):
                P.fetch_blobs(oids[j:j + 30])
            cache = {}
            for d, board, i in want:
                oid = caps[i][1]
                if (oid, d) not in cache:
                    try:
                        ents = P.extract(app, json.loads(P.blob(oid)), d, defaultdict(int))
                    except Exception as e:  # noqa: BLE001
                        log(f"extract fail {app} {d} {type(e).__name__} {e}"[:200])
                        ents = []
                    m = defaultdict(dict)
                    for k, s, alt, promo, st, _why in ents:
                        if st != "N" and not promo:
                            ln = round(k[2] / 100, 2)
                            m[(k[0], k[1], s)][ln] = m[(k[0], k[1], s)].get(ln, True) and alt
                    cache = {(oid, d): m}
                if len(cache[(oid, d)]):
                    out[(d, app)].append((float(ts[i]), cache[(oid, d)]))
            log(f"git {app} done")
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            emit("error", where="git " + app, err=f"{type(e).__name__}: {e}"[:400])
    return out


def state_of(lines, line, alt_leg):
    """lines {line: alt} at a later snapshot -> (state, new line)"""
    if line in lines:
        return "same", line
    main = [x for x, a in lines.items() if not a] or (list(lines) if alt_leg else [])
    if not main:
        return "gone", None
    return "moved", min(main, key=lambda x: (abs(x - line), x))


def add_availability(L, day, C, have_close, G):
    cs, cl, cm, gs, go = [], [], [], [], []
    short = defaultdict(lambda: defaultdict(int))
    fin = {(r.d, r.app): r.fin for r in day.itertuples(index=False)}
    for r in L.itertuples(index=False):
        k = (r.nk, r.prop, r.side)
        if (r.d, r.app) in have_close:
            m = C.get((r.d, r.app) + k, {})
            st, nl = state_of({x: v[1] for x, v in m.items()}, r.line, bool(r.is_alt))
            cs.append(st)
            cl.append(np.nan if nl is None else nl)
            v = m.get(nl, (None,))[0] if nl is not None else None
            cm.append(np.nan if v is None else float(v))
        else:
            cs.append("noclose")
            cl.append(np.nan)
            cm.append(np.nan)
        first = None
        for ts, m in G.get((r.d, r.app), []):
            if ts <= r.snap + 90 or ts >= r.tip or not m:
                continue
            st, nl = state_of(m.get(k, {}), r.line, bool(r.is_alt))
            off = (ts - r.snap) / 60
            b = next((n for lim, n in ((5, "000-005"), (10, "005-010"), (20, "010-020"), (30, "020-030"), (60, "030-060"), (120, "060-120"))
                      if off <= lim), "120+")
            short[(r.app, b)][st] += 1
            f = fin.get((r.d, r.app), np.nan)
            f = np.nan if f is None else f
            if first is None and ((f == f and ts >= f - 120) or (f != f and off >= 20)):
                first = (st, off)
        gs.append(first[0] if first else None)
        go.append(first[1] if first else np.nan)
    L["cstate"], L["cline"], L["cmult"] = cs, cl, cm
    L["gstate"], L["goff"] = gs, go
    for (app, b), v in sorted(short.items()):
        n = sum(v.values())
        emit("horizon_git", app=app, minutes_after_board=b, leg_checks=n, same=v["same"] / n, moved=v["moved"] / n, gone=v["gone"] / n)
    for app, g in L.groupby("app"):
        h = g[g.cstate != "noclose"]
        if not len(h):
            continue
        mv = h[h.cstate == "moved"]
        delta = mv.cline - mv.line
        better = np.where(mv.side == "U", delta > 0, delta < 0)          # new line easier for our side
        gg = g[g.gstate.notna()]
        both = gg[(gg.gstate == "same") & (gg.cstate != "noclose")]
        emit("close_state", app=app, legs=len(h), same=float((h.cstate == "same").mean()), moved=float((h.cstate == "moved").mean()),
             gone=float((h.cstate == "gone").mean()), moved_easier=float(better.mean()) if len(mv) else None,
             abs_move={str(k): int(v) for k, v in delta.abs().round(1).value_counts().head(8).items()},
             gone_void_share=float((h[h.cstate == "gone"].status == "V").mean()) if (h.cstate == "gone").any() else None,
             git_first_after_finish={str(k): int(v) for k, v in g.gstate.value_counts().items()},
             git_first_offset_med=float(np.nanmedian(g.goff)) if g.goff.notna().any() else None,
             git_same_then_close_same=float((both.cstate == "same").mean()) if len(both) else None)
    W = q("""SELECT game_date::text d, market_key mk, player, side, line::float8 line FROM nba_market.board_snapshots
             WHERE game_date >= '2026-10-20' AND snapshot_label='window' AND bookmaker='fliff'""")
    nm, pm = {}, {}
    for v in W.player.unique():
        nm[v] = NN.norm_name(v)
    for v in W.mk.unique():
        pm[v] = pkey(v)
    have = {(r.d, nm[r.player], pm[r.mk], "O" if r.side == "Over" else "U", round(float(r.line), 2)) for r in W.itertuples(index=False)}
    F = L[L.app == "fliff"]
    emit("fliff_proxy", window_pickem_legs=len(F), found_in_sportsbook_window_same_line=float(np.mean(
        [(r.d, r.nk, r.prop, r.side, r.line) in have for r in F.itertuples(index=False)])) if len(F) else None)


def settle_cols(L):
    """outcome at the board line (status) and at the close line for legs that moved (status_new, mult_new)"""
    st, mu = L.status.values.copy(), L.mult.values.copy()
    for i, r in enumerate(L[["cstate", "cline", "cmult", "side", "stat", "status", "app"]].itertuples(index=False)):
        if r.cstate != "moved":
            continue
        if r.app in ("underdog", "sleeper") and r.cmult == r.cmult:
            mu[i] = r.cmult
        if r.status in ("W", "L", "T"):
            if r.stat != r.stat:
                st[i] = "V"
            elif abs(r.stat - r.cline) < 1e-6:
                st[i] = "T"
            else:
                st[i] = "W" if (r.stat > r.cline) == (r.side == "O") else "L"
    L["status_new"], L["mult_new"] = st, mu
    return L


# ============================================================================================ selection and evaluation
def select(X, col, n):
    """top n per (d, app) by col, one leg per player; X already side-filtered. Returns rows with rank rk."""
    Y = X[X[col].notna()].sort_values(["d", "app", col, "nk", "prop", "line"], ascending=[True, True, False, True, True, True])
    Y = Y.drop_duplicates(["d", "app", "nk"])
    Y = Y.assign(rk=Y.groupby(["d", "app"]).cumcount() + 1)
    return Y[Y.rk <= n]


def flat_returns(S_, mode):
    st = S_.status.values if mode == "board" else S_.status_new.values
    mu = S_.mult.values if mode == "board" else S_.mult_new.values
    be = break_even(S_.app.values, mu.astype(float))
    ok = np.isin(st.astype(str), ["W", "L"])
    if mode == "drop":
        ok = ok & (S_.cstate.values == "same")
    if mode == "new":
        ok = ok & (S_.cstate.values != "noclose") & (S_.cstate.values != "gone")
    ret = np.where(st == "W", 1 / be - 1, -1.0)
    return ok, ret, (st == "W")


def flat_stats(S_, mode):
    if not len(S_):
        return dict(n=0)
    ok, ret, win = flat_returns(S_, mode)
    f = pd.DataFrame({"d": S_.d.values[ok], "r": ret[ok], "w": win[ok].astype(float), "n": 1.0})
    if not len(f):
        return dict(n=0)
    g = f.groupby("d")[["r", "w", "n"]].sum()
    m = f.assign(m=f.d.str[5:7]).groupby("m")[["r", "n"]].sum()
    return dict(n=len(f), days=len(g), hit=float(f.w.mean()), roi=float(f.r.mean()), ci=boot(g.r, g.n),
                month={k: [round(float(v.r / v.n), 4), int(v.n)] for k, v in m.iterrows()})


def make_slips(rows, size):
    """disjoint slips in rank order, each leg once, at least 2 teams"""
    left = list(rows)
    out = []
    while len(left) >= size:
        slip = [left.pop(0)]
        i = 0
        while len(slip) < size and i < len(left):
            cand = left[i]
            if len(slip) == size - 1 and cand["team"] and all(s["team"] == cand["team"] for s in slip):
                i += 1
                continue
            slip.append(left.pop(i))
        if len(slip) == size:
            out.append(slip)
    return out


def day_runs(days, pnl, won):
    """days in order: pnl per day in $, won = day had a winning slip"""
    cum = np.cumsum(pnl)
    dd = float(np.max(np.maximum.accumulate(np.maximum(cum, 0)) - cum)) if len(cum) else 0.0

    def longest(mask):
        best = cur = 0
        for v in mask:
            cur = cur + 1 if v else 0
            best = max(best, cur)
        return best
    return dict(dd=dd, lose_streak=longest([p < -1e-9 for p in pnl]), drought=longest([not w for w in won]),
                lose_days=float(np.mean([p < -1e-9 for p in pnl])) if len(pnl) else None, profit=float(cum[-1]) if len(cum) else 0.0)


def slip_eval(S_, app, structure, size, mode):
    """per-day table of disjoint slips: n, ret (net units), wins"""
    rows = defaultdict(list)
    for r in S_.sort_values(["d", "rk"]).itertuples(index=False):
        st, mu = (r.status, r.mult) if mode == "board" else (r.status_new, r.mult_new)
        if mode == "new" and r.cstate in ("noclose", "gone"):
            continue
        rows[r.d].append({"status": st, "mult": float(mu), "team": r.team, "game_id": r.game_id, "player": r.nk,
                          "side": "less" if r.side == "U" else "more", "line_type": "standard"})
    out = []
    for d in sorted(rows):
        n = ret = wins = 0
        for sl in make_slips(rows[d], size):
            try:
                y = S.settle_slip(app, structure, sl)
            except Exception:  # noqa: BLE001
                continue
            n += 1
            ret += y - 1
            wins += y > 1 + 1e-9
        if n:
            out.append((d, n, ret, wins))
    return pd.DataFrame(out, columns=["d", "n", "ret", "wins"])


def slip_row(T, app):
    if not len(T):
        return dict(slips=0)
    m = T.assign(m=T.d.str[5:7]).groupby("m")[["ret", "n"]].sum()
    return dict(slips=int(T.n.sum()), per_day=float(T.n.mean()), days=len(T), roi=float(T.ret.sum() / T.n.sum()), ci=boot(T.ret, T.n),
                month={k: round(float(v.ret / v.n), 4) for k, v in m.iterrows()},
                **day_runs(T.d, (T.ret * STAKE[app]).values, (T.wins > 0).values))


SIDES = {"LESS": ["U"], "MORE": ["O"], "BOTH": ["U", "O"]}


def gap_columns(L, day):
    g = {(r.d, r.app): max(0.0, (r.bmax - r.board) / 60) if r.bmax == r.bmax else 0.0 for r in day.itertuples(index=False)}
    gap = np.array([g.get((d, a), 0.0) for d, a in zip(L.d, L.app)])
    L["gap"] = np.where(L.late_min.notna(), L.late_min, gap)
    be = break_even(L.app.values, L.mult.values)
    for D in (0, 2, 5, 10, 20):
        p = L.p_l.where((L.gap <= D) & (D > 0), L.p_s)
        L[f"ev{D}"] = p / be - 1
    for a, g_ in L.groupby("app"):
        diff = (g_.p_l - g_.p_s).abs()
        emit("price_diff", app=a, legs=len(g_), own_late=float(g_.late_min.notna().mean()), p_changes_over_001=float((diff > .001).mean()),
             mean_abs_change_when_changed=float(diff[diff > .001].mean()) if (diff > .001).any() else 0.0,
             gap_q=[float(x) for x in np.quantile(g_.gap, [.1, .5, .9, 1])],
             share_gap_le={str(D): float((g_.gap <= D).mean()) for D in (2, 5, 10, 20)})
    return L


def run_rules(L, day):
    fin = {(r.d, r.app): r.fin for r in day.itertuples(index=False)}
    bmax = {(r.d, r.app): r.bmax for r in day.itertuples(index=False)}
    combined = defaultdict(dict)
    for app, A in L.groupby("app"):
        for side, sv in SIDES.items():
            X = A[A.side.isin(sv)]
            for N in (5, 10, 20):
                sel = {D: select(X, f"ev{D}", N) for D in (0, 2, 5, 10, 20)}
                for D, s in sel.items():
                    for mode in ("board", "new", "drop"):
                        emit("flat", app=app, side=side, top=N, D=D, mode=mode, **flat_stats(s, mode))
                    s2 = s[s.d >= "2026-11-22"]
                    for mode in ("board", "new"):
                        emit("flat_1122", app=app, side=side, top=N, D=D, mode=mode, **flat_stats(s2, mode))
                acc = defaultdict(list)
                rng = np.random.default_rng(3)
                for k in range(40):
                    r_ = select(X.assign(rnd=rng.random(len(X))), "rnd", N)
                    for mode in ("board", "new"):
                        acc[mode].append(flat_stats(r_, mode).get("roi", np.nan))
                    if k < 10:
                        for stru, size in STRUCTS[app]:
                            if size <= N:
                                T = slip_eval(r_, app, stru, size, "board")
                                if len(T):
                                    acc[f"{stru}{size}"].append(T.ret.sum() / T.n.sum())
                emit("random", app=app, side=side, top=N, **{m: float(np.nanmean(v)) for m, v in acc.items()})
                for D in (0, 10):
                    for mode in ("board", "new"):
                        for stru, size in STRUCTS[app]:
                            if size > N:
                                continue
                            T = slip_eval(sel[D], app, stru, size, mode)
                            emit("slip", app=app, side=side, top=N, D=D, mode=mode, struct=f"{stru}{size}", **slip_row(T, app))
                            if N == 10 and size == 2 and stru in ("power", "standard", "perfect", "max"):
                                combined[(side, D, mode)][app] = T
                a, b = sel[10], sel[0]
                K = ["d", "nk", "prop", "line", "side"]
                ka = set(map(tuple, a[K].values))
                kb = set(map(tuple, b[K].values))
                for tag, s, other, keep in (("latest_only", a, kb, False), ("strict_only", b, ka, False), ("shared", a, kb, True)):
                    m = s[np.array([(tuple(v) in other) == keep for v in s[K].values], dtype=bool)]
                    if not len(m):
                        continue
                    lk = np.array([bmax.get((d, app), np.nan) > fin.get((d, app), np.nan) for d in m.d], dtype=bool)
                    lk = lk & ((m.p_l - m.p_s).abs() > 1e-6).values
                    h = m[m.cstate != "noclose"]
                    mv = m[m.cstate == "moved"]
                    emit("decomp", app=app, side=side, top=N, group=tag, legs=len(m), price_after_pipeline_finish=float(lk.mean()),
                         same_at_close=float((h.cstate == "same").mean()) if len(h) else None,
                         moved_at_close=float((h.cstate == "moved").mean()) if len(h) else None,
                         gone_at_close=float((h.cstate == "gone").mean()) if len(h) else None,
                         board=flat_stats(m, "board"), new=flat_stats(m, "new"), same_only=flat_stats(m, "drop"),
                         moved_only_board=flat_stats(mv, "board"), moved_only_new=flat_stats(mv, "new"))
        log(f"rules {app}")
    for (side, D, mode), parts in combined.items():
        T = pd.concat([t.assign(p=t.ret * STAKE[a], stk=t.n * STAKE[a]) for a, t in parts.items() if len(t)])
        g = T.groupby("d")[["p", "stk", "wins"]].sum().reset_index()
        emit("combined", side=side, D=D, mode=mode, apps=sorted(parts), roi=float(g.p.sum() / g.stk.sum()), ci=boot(g.p, g.stk),
             staked_per_day=float(g.stk.mean()), days=len(g), **day_runs(g.d, g.p.values, (g.wins > 0).values))


def run_fs(L):
    """X2_FS_R1 price-aware Fliff / Sleeper picks as stored (published and strict), with availability"""
    F = q("SELECT variant, app, d::text d, rk, name_key nk, prop, line::float8 line, side, mult::float8 mult FROM nba_research.x2_fs_picks")
    F["line"] = F.line.astype(float).round(2)
    F["mult"] = F.mult.astype(float)
    K = ["d", "app", "nk", "prop", "line", "side"]
    cols = K + ["team", "game_id", "status", "status_new", "mult_new", "cstate"]
    M = F.merge(L[cols].drop_duplicates(K), on=K, how="inner")
    emit("fs_match", picks=len(F), matched=len(M))
    for (v, app), g in M.groupby(["variant", "app"]):
        for N in (5, 10, 20):
            s = select(g.assign(o=-g.rk), "o", N)
            h = s[s.cstate != "noclose"]
            for mode in ("board", "new", "drop"):
                emit("fs_flat", app=app, variant=v, top=N, mode=mode, same_at_close=float((h.cstate == "same").mean()) if len(h) else None,
                     **flat_stats(s, mode))
            for mode in ("board", "new"):
                for stru, size in STRUCTS[app]:
                    emit("fs_slip", app=app, variant=v, top=N, mode=mode, struct=f"{stru}{size}",
                         **slip_row(slip_eval(s, app, stru, size, mode), app))


def spot_check(L):
    """3 slips rebuilt from the raw rows: PrizePicks / Underdog / Sleeper, latest rule, top 10"""
    for app, stru, size, d in (("prizepicks", "power", 3, "2026-12-10"), ("underdog", "standard", 2, "2026-12-15"),
                               ("sleeper", "max", 3, "2026-11-12")):
        s = select(L[(L.app == app) & (L.d == d)], "ev10", 10)
        rows = [{"status": r.status, "mult": float(r.mult), "team": r.team, "player": r.nk, "game_id": r.game_id, "side": r.side,
                 "line_type": "standard"} for r in s.itertuples(index=False)]
        sl = make_slips(rows, size)
        if not sl:
            continue
        legs = []
        for x in sl[0]:
            r = s[s.nk == x["player"]].iloc[0]
            raw = q("""SELECT stat_actual::float8 st FROM nba_research.x2_legs WHERE game_date=%s AND app=%s AND name_key=%s
                       AND prop=%s AND abs(line - %s) < 0.001 AND side=%s""", (d, app, r["nk"], r["prop"], float(r["line"]), r["side"]))
            cl = q("""SELECT market_key, line::float8 line FROM nba_market.board_snapshots WHERE game_date=%s AND bookmaker=%s
                      AND snapshot_label='close' AND nba_ref.norm_name(player)=%s AND side=%s""",
                   (d, app, r["nk"], "Over" if r["side"] == "O" else "Under"))
            cl = cl[[pkey(k) == r["prop"] and not k.endswith("_alternate") for k in cl.market_key]]
            legs.append(dict(player=r["nk"], prop=r["prop"], side=r["side"], line=r["line"],
                             stat_raw=None if not len(raw) else raw.st.iloc[0], status=r["status"], mult=r["mult"], p_strict=r["p_s"],
                             p_latest=r["p_l"], gap=r["gap"], close_state=r["cstate"], close_line=r["cline"],
                             raw_close_lines=sorted(cl.line.tolist())))
        emit("spot", app=app, d=d, struct=f"{stru}{size}", paid=S.settle_slip(app, stru, sl[0]), legs=legs)


def guard(name, fn, *a):
    try:
        return fn(*a)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        emit("error", where=name, err=f"{type(e).__name__}: {e}"[:600])
        return None


def stage_place():
    L = playable(load_legs())
    emit("pool", **{a: [int(len(g)), int(g.d.nunique()), int(g.p_s.notna().sum())] for a, g in L.groupby("app")})
    day = timeline(L)
    C, have = close_lines()
    G = guard("git", git_captures, L, day) or {}
    add_availability(L, day, C, have, G)
    L = settle_cols(L)
    L = gap_columns(L, day)
    guard("spot", spot_check, L)
    guard("fs", run_fs, L)
    guard("rules", run_rules, L, day)


# ============================================================================================ book price against app line at T
APPMAP = {"prizepicks": "prizepicks", "underdog": "underdog", "betr_us_dfs": "betr", "betr": "betr", "sleeper": "sleeper"}
NOTBOOK = ["prizepicks", "prizepicks_promo", "underdog", "sleeper", "betr", "betr_us_dfs", "pick6", "fliff"]


def stage_hist():
    months = [str(p) for p in pd.period_range("2024-10", "2026-12", freq="M") if not ("2026-07" <= str(p) <= "2026-09")]
    res, legs, speed = [], [], []
    nm, pm = {}, {}

    def norm(s):
        for v in s.unique():
            if v not in nm:
                nm[v] = NN.norm_name(v)
        return s.map(nm)

    def props(s):
        for v in s.unique():
            if v not in pm:
                pm[v] = pkey(v)
        return s.map(pm)
    for m in months:
        d0 = m + "-01"
        d1 = str((pd.Period(m, freq="M") + 1).start_time.date())
        K = q("""SELECT game_date::text d, snapshot_label lab, bookmaker b, market_key mk, player, line::float8 line,
                 (max(price) FILTER (WHERE side='Over'))::float8 o, (max(price) FILTER (WHERE side='Under'))::float8 u
                 FROM nba_market.board_snapshots WHERE game_date >= %s AND game_date < %s AND snapshot_label IN ('window','close')
                 AND NOT (bookmaker = ANY(%s)) AND side IN ('Over','Under') AND (commence_time IS NULL OR snapshot_ts < commence_time)
                 GROUP BY 1,2,3,4,5,6""", (d0, d1, NOTBOOK))
        if not len(K):
            continue
        K = K.dropna(subset=["o", "u"]).copy()
        if not len(K):
            continue
        o, u = K.o.values.astype(float), K.u.values.astype(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            io = np.where(o > 0, 100 / (o + 100), -o / (-o + 100))
            iu = np.where(u > 0, 100 / (u + 100), -u / (-u + 100))
        K["p"] = io / (io + iu)
        K["nk"], K["prop"], K["line"] = norm(K.player), props(K.mk), K.line.round(2)
        K = K.groupby(["d", "lab", "b", "nk", "prop", "line"]).p.mean().reset_index()
        K = K.groupby(["d", "lab", "nk", "prop", "line"]).p.agg(["mean", "size"]).reset_index()
        K = K[K["size"] >= 2].rename(columns={"mean": "fair"})
        A = q("""SELECT game_date::text d, snapshot_label lab, bookmaker b, market_key mk, player, side, line::float8 line,
                 multiplier::float8 mult FROM nba_market.board_snapshots WHERE game_date >= %s AND game_date < %s
                 AND snapshot_label IN ('window','close') AND bookmaker = ANY(%s) AND market_key NOT LIKE '%%alternate'
                 AND market_key NOT LIKE '%%promo' AND (commence_time IS NULL OR snapshot_ts < commence_time)""", (d0, d1, list(APPMAP)))
        O = q("""SELECT DISTINCT ON (game_date, name_key, prop) game_date::text d, name_key nk, prop, stat_actual::float8 stat
                 FROM nba_research.x2_legs WHERE game_date >= %s AND game_date < %s AND stat_actual IS NOT NULL""", (d0, d1))
        if not len(A) or not len(O):
            continue
        A["app"], A["nk"], A["prop"], A["line"] = A.b.map(APPMAP), norm(A.player), props(A.mk), A.line.round(2)
        A["s"] = np.where(A.side == "Over", "O", "U")
        A = A.drop_duplicates(["d", "lab", "app", "nk", "prop", "s", "line"])
        A = A.merge(O, on=["d", "nk", "prop"], how="inner")
        season = "2024-25" if m < "2025-07" else "2025-26" if m < "2026-07" else "2026-27"
        for T in ("window", "close"):
            a = A[A.lab == T]
            k = K[K.lab == ("window" if season == "2026-27" else T)]
            x = a.merge(k[["d", "nk", "prop", "line", "fair"]], on=["d", "nk", "prop", "line"], how="inner")
            if not len(x):
                continue
            be = break_even(x.app.values, x.mult.astype(float).fillna(1.0).values)
            p = np.where(x.s == "O", x.fair, 1 - x.fair)
            x = x.assign(edge=p - be, be=be, season=season, at=T)
            x = x[x.stat != x.line].copy()
            x["won"] = np.where(x.s == "O", x.stat > x.line, x.stat < x.line).astype(float)
            for app, dd in a.groupby("app").d.nunique().items():
                res.append((season, T, app, int(dd)))
            legs.append(x[x.edge >= .02][["season", "at", "app", "d", "nk", "s", "edge", "be", "won", "fair"]])
        if season != "2026-27":
            kw, kc = K[K.lab == "window"], K[K.lab == "close"]
            mv = kw.merge(kc, on=["d", "nk", "prop", "line"], suffixes=("_w", "_c"))
            mv = mv[(mv.fair_c - mv.fair_w).abs() >= .03]
            aw = A[A.lab == "window"].merge(mv[["d", "nk", "prop", "line", "fair_w", "fair_c"]], on=["d", "nk", "prop", "line"])
            aw = aw[(aw.s == "O") == (aw.fair_c > aw.fair_w)]
            ac = A[A.lab == "close"].groupby(["d", "app", "nk", "prop", "s"]).line.agg(lambda v: set(v)).rename("lines").reset_index()
            z = aw.merge(ac, on=["d", "app", "nk", "prop", "s"], how="left")
            z["st"] = ["gone" if not isinstance(ls, set) else ("same" if v in ls else "moved") for ls, v in zip(z.lines, z.line)]
            for app, g in z.groupby("app"):
                speed.append((season, app, len(g), int((g.st == "same").sum()), int((g.st == "moved").sum()), int((g.st == "gone").sum())))
        log(f"hist {m}")
    if speed:
        sp = pd.DataFrame(speed, columns=["season", "app", "n", "same", "moved", "gone"]).groupby(["season", "app"]).sum().reset_index()
        for r in sp.itertuples(index=False):
            emit("speed", season=r.season, app=r.app, book_moves_3pts=int(r.n), app_same=r.same / r.n, app_moved=r.moved / r.n,
                 app_gone=r.gone / r.n)
    days = pd.DataFrame(res, columns=["season", "at", "app", "days"]).groupby(["season", "at", "app"]).days.sum()
    X = pd.concat(legs, ignore_index=True)
    for (season, T, app), g in X.groupby(["season", "at", "app"]):
        nd = int(days.loc[(season, T, app)])
        for th in (.02, .03, .05):
            h = g[g.edge >= th]
            for dedupe in ("all_legs", "one_per_player"):
                k = h.sort_values("edge", ascending=False).drop_duplicates(["d", "nk"]) if dedupe == "one_per_player" else h
                if not len(k):
                    continue
                ret = np.where(k.won == 1, 1 / k.be - 1, -1.0)
                t = pd.DataFrame({"d": k.d.values, "r": ret, "n": 1.0}).groupby("d").sum()
                emit("edge", season=season, T=T, app=app, th=th, legs_set=dedupe, legs=len(k), per_day=len(k) / nd, days=nd,
                     hit=float(k.won.mean()), fair=float(np.where(k.s == "O", k.fair, 1 - k.fair).mean()), be=float(k.be.mean()),
                     roi=float(ret.mean()), ci=boot(t.r, t.n), less_share=float((k.s == "U").mean()))


def main():
    CONN.execute(f"CREATE TABLE IF NOT EXISTS {OUT} (id bigserial PRIMARY KEY, section text, data jsonb, at timestamptz DEFAULT now())")
    if STAGE in ("all", "place"):
        CONN.execute(f"DELETE FROM {OUT} WHERE section NOT IN ('speed','edge')")
        guard("place", stage_place)
    if STAGE in ("all", "hist"):
        CONN.execute(f"DELETE FROM {OUT} WHERE section IN ('speed','edge')")
        guard("hist", stage_hist)
    emit("done", stage=STAGE, seconds=time.time() - T0)


if __name__ == "__main__":
    main()
