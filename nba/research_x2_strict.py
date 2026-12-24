#!/usr/bin/env python3
"""X2 STRICT: how much later than the app board were the sportsbook prices behind x2_legs.p_mkt, and what changes under
"price captured at or before the leg's own board snapshot" (the rule of x2_daily_final.strict_price).
Writes only nba_research.x2_strict_*. The builder (research_x2_legs_build) is imported unchanged and supplies the reads,
capture selection, source rule and de-vig. Study code is imported unchanged (redirect borrowed from research_x2_rerun).
env PART = price | mkt | final | studies (STUDIES=under,betr,... MODES=stored,strict)
x2_strict_price holds ONLY legs whose stored price used a row later than the board; every other leg: strict = stored."""
import os, sys, re, json, math, time, subprocess
from datetime import date, timedelta
import numpy as np, pandas as pd
import psycopg
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
T0 = time.time()
def log(*a): print(f"[strict {time.time()-T0:6.0f}s]", *a, flush=True)
_connect = psycopg.connect; _execute = psycopg.Cursor.execute; _copy = psycopg.Cursor.copy
R_ = "nba_research."
BOOKCOLS = ["p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px"]
CERT = ["2024-11-15", "2025-01-15", "2025-02-20", "2025-03-12", "2025-04-10", "2025-11-20", "2025-12-10", "2026-01-15", "2026-03-11", "2026-04-15"]
KEY = ["game_date", "app", "name_key", "prop", "line", "side"]

def clean(v):
    if isinstance(v, dict): return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [clean(x) for x in v]
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float) and not math.isfinite(v): return None
    return v

def raw():
    c = _connect(os.environ["DATABASE_URL"], autocommit=True)
    with c.cursor() as cur: _execute(cur, "SET statement_timeout='900s'")
    return c

_W = None; _N = 0
def writer(study, mode):
    global _W
    if _W is None:
        _W = raw()
        with _W.cursor() as cur:
            try: _execute(cur, f"CREATE TABLE IF NOT EXISTS {R_}x2_strict_out (study text, mode text, section text, row_no int, data jsonb, run_ts timestamptz DEFAULT now())")
            except psycopg.Error as ex: log("create race", ex)
            _execute(cur, f"DELETE FROM {R_}x2_strict_out WHERE study=%s AND mode=%s", (study, mode))
    return _W

def save(study, mode, rows):
    global _N
    if not rows: return
    w = writer(study, mode)
    with w.cursor() as cur, _copy(cur, f"COPY {R_}x2_strict_out (study,mode,section,row_no,data) FROM STDIN") as cp:
        for s, r in rows:
            cp.write_row((study, mode, s, _N, json.dumps(clean(r), default=str))); _N += 1

def emit(study, mode, section, **r):
    print("XS|" + study + "|" + mode + "|" + section + "|" + json.dumps(clean(r), default=str), flush=True)
    save(study, mode, [(section, r)])

def season(d): return "2024-25" if d < date(2025, 7, 1) else "2025-26" if d < date(2026, 7, 1) else "2026-27"

# =========================================================== PART price
def price():
    import research_x2_legs_build as LB
    import nba_names as NN
    c = raw()
    with c.cursor() as cur:
        _execute(cur, f"DROP TABLE IF EXISTS {R_}x2_strict_price")
        _execute(cur, f"""CREATE TABLE {R_}x2_strict_price (game_date date, app text, name_key text, prop text, line real, side text, snapshot_ts timestamptz,
            p_stored real, p_strict real, n_books_stored smallint, n_books smallint, lost boolean, unmatched boolean, late_min real,
            {', '.join(x + ' real' for x in BOOKCOLS)})""")
        _execute(cur, f"DROP TABLE IF EXISTS {R_}x2_strict_dates")
        _execute(cur, f"""CREATE TABLE {R_}x2_strict_dates (game_date date, season text, app text, legs int, priced int, late int, lost int, unmatched int,
            changed int, rebuild_diff int, rebuild_max double precision, forced_diff int, forced_checked int, mtt_med real, snap_med timestamptz)""")
    L_ = LB.Logs(c)
    with c.cursor() as cur:
        _execute(cur, "SELECT full_name, abbreviation FROM nba_ref.teams"); teams = dict(cur.fetchall())
        _execute(cur, f"SELECT DISTINCT game_date FROM {R_}x2_legs ORDER BY 1"); days = [r[0] for r in cur.fetchall()]
    teams.update({"Los Angeles Clippers": "LAC", "LA Clippers": "LAC"})
    if os.environ.get("ONLY"): days = [date.fromisoformat(x) for x in os.environ["ONLY"].split(",")]
    pidcache = {}
    chunks = [days[i:i + 5] for i in range(0, len(days), 5)]
    for chunk in chunks:
        a, b = chunk[0], chunk[-1]
        books = LB.pull_board(c, a, b, LB.BOOKS)
        for k in ("snapshot_ts", "fetched_at", "commence_time"): books[k] = LB.ts(books[k])
        legs = LB.q(c, f"""SELECT game_date, app, name_key, player_id, prop, line::float8 line, side, snapshot_ts, commence_time, mins_to_tip,
                   p_mkt::float8 p_mkt, n_books FROM {R_}x2_legs WHERE game_date BETWEEN %s AND %s""", (a, b))
        legs["snapshot_ts"] = LB.ts(legs.snapshot_ts); legs["commence_time"] = LB.ts(legs.commence_time)
        cal = LB.q(c, "SELECT game_date, game_datetime_utc t FROM nba_calendar.games WHERE game_date BETWEEN %s AND %s", (a, b))
        other = LB.q(c, """SELECT game_date, snapshot_label lab, snapshot_ts, count(*) n FROM nba_market.board_snapshots WHERE game_date BETWEEN %s AND %s
                   AND bookmaker = ANY(%s) AND snapshot_label <> 'window' GROUP BY 1,2,3""", (a, b, LB.BOOKS))
        appb = LB.q(c, """SELECT game_date, bookmaker book, min(snapshot_ts) s0, max(snapshot_ts) s1, min(fetched_at) f0, max(fetched_at) f1 FROM nba_market.board_snapshots
                   WHERE game_date BETWEEN %s AND %s AND bookmaker = ANY(%s) AND snapshot_label='window' GROUP BY 1,2""", (a, b, LB.DFS + ["fliff"]))
        out_p, out_d, timing = [], [], []
        for d in chunk:
            G = legs[legs.game_date == d]
            B = books[books.game_date == d].copy()
            tips = [t for t in [G.commence_time.min(), B.commence_time.min()] if pd.notna(t)]
            tips += [pd.Timestamp(t).tz_convert("UTC") for t in cal[cal.game_date == d].t if t is not None and t == t]
            first = min(tips) if tips else pd.NaT
            if len(B):
                sn = LB.season_of(d)
                for p in B.player.unique():
                    if (p, sn) not in pidcache:
                        k = NN.norm_name(p); pid = L_.resolve(k, sn) if k and " + " not in str(p) else None
                        pidcache[(p, sn)] = str(int(pid)) if pid is not None and pid == pid else k
                B["who"] = [pidcache[(p, sn)] for p in B.player]
                B["tip"] = B.commence_time; B["first_tip"] = first
                B["tip"] = LB.ts(B.tip); B["first_tip"] = LB.ts(B.first_tip)
                live = B.event_id.astype(str).str.startswith("live-")
                B["stamp"] = B.fetched_at.where(live, B.snapshot_ts)

            def bookmap(rawdf):
                if not len(rawdf): return {}
                x = LB.select_capture(rawdf)
                pr = pd.to_numeric(x.price, errors="coerce").astype(float)
                with np.errstate(divide="ignore", invalid="ignore"):
                    x["ip"] = np.where(pr > 0, 100 / (pr + 100), -pr / (-pr + 100))
                x = x[pr.notna() & (pr > -100000) & (pr != 0)].copy()
                if not len(x): return {}
                x["base"] = x.market_key.map(LB.base_market); x["s"] = x.side.map(LB.side_of)
                x = LB.one_quote_per_side(x, ["game_date", "who", "base", "line", "book"]).copy()
                x["prop"] = x.base.map(LB.prop_of)
                w = x.set_index(["who", "prop", "line", "book", "s"])
                w = w[~w.index.duplicated()][["ip", "cap"]].unstack("s")
                if ("ip", "O") not in w or ("ip", "U") not in w: return {}
                w = w.dropna(); res = {}
                for (who, prop, line, bk), o, u, co, cu in zip(w.index, w[("ip", "O")], w[("ip", "U")], w[("cap", "O")], w[("cap", "U")]):
                    res.setdefault((who, prop, round(float(line), 2)), []).append((o / (o + u), max(co, cu), bk))
                return res

            full = bookmap(B)
            stamps = B.stamp.dropna().drop_duplicates().sort_values().reset_index(drop=True) if len(B) else pd.Series([], dtype="datetime64[ns, UTC]")
            cache = {}
            def asof(ts):
                i = int(stamps.searchsorted(ts, side="right"))
                if i not in cache: cache[i] = bookmap(B[B.stamp <= ts]) if i else {}
                return cache[i]

            force = str(d) in CERT
            st = {}
            for r in G.itertuples(index=False):
                S = st.get(r.app)
                if S is None: S = st[r.app] = dict(legs=0, priced=0, late=0, lost=0, unmatched=0, changed=0, rebuild_diff=0, rebuild_max=0.0, forced_diff=0, forced_checked=0)
                S["legs"] += 1
                if r.p_mkt != r.p_mkt: continue
                S["priced"] += 1
                pid = r.player_id
                k = (str(int(pid)) if pid is not None and pid == pid else r.name_key, r.prop, round(float(r.line), 2))
                x = full.get(k); ov = r.side == "O"
                nbs = None if r.n_books != r.n_books else int(r.n_books)
                if not x:
                    S["unmatched"] += 1
                    out_p.append((d, r.app, r.name_key, r.prop, float(r.line), r.side, None if pd.isna(r.snapshot_ts) else r.snapshot_ts.to_pydatetime(),
                                  float(r.p_mkt), None, nbs, None, True, True, None) + (None,) * 7)
                    continue
                m = float(np.mean([p for p, _, _ in x])); m = m if ov else 1 - m
                dv = abs(m - r.p_mkt)
                if dv > 1e-5: S["rebuild_diff"] += 1
                S["rebuild_max"] = max(S["rebuild_max"], dv)
                late = pd.isna(r.snapshot_ts) or any(cap > r.snapshot_ts for _, cap, _ in x)
                ok = None
                if late or force:
                    ok = [] if pd.isna(r.snapshot_ts) else [z for z in asof(r.snapshot_ts).get(k, []) if z[1] <= r.snapshot_ts]
                if force and not late:
                    S["forced_checked"] += 1
                    fm = float(np.mean([z[0] for z in ok])) if ok else np.nan
                    fm = fm if ov else 1 - fm
                    if not abs(fm - r.p_mkt) <= 1e-5: S["forced_diff"] += 1
                if not late: continue
                S["late"] += 1
                lm = None if pd.isna(r.snapshot_ts) else (max(cap for _, cap, _ in x) - r.snapshot_ts).total_seconds() / 60
                ps, cols, n = None, [None] * 7, None
                if ok:
                    mm = float(np.mean([z[0] for z in ok])); ps = mm if ov else 1 - mm; n = len(ok)
                    for p, _, bk in ok:
                        col = LB.BOOKCOL.get(bk)
                        if col: cols[BOOKCOLS.index(col)] = float(p if ov else 1 - p)
                    if abs(ps - r.p_mkt) > 1e-5: S["changed"] += 1
                else:
                    S["lost"] += 1
                out_p.append((d, r.app, r.name_key, r.prop, float(r.line), r.side, None if pd.isna(r.snapshot_ts) else r.snapshot_ts.to_pydatetime(),
                              float(r.p_mkt), ps, nbs, n, ps is None, False, lm) + tuple(cols))
            for app, S in st.items():
                g = G[G.app == app]
                med = g.snapshot_ts.quantile(.5) if g.snapshot_ts.notna().any() else None
                mtt = (first - med).total_seconds() / 60 if med is not None and pd.notna(first) else None
                out_d.append((d, season(d), app, S["legs"], S["priced"], S["late"], S["lost"], S["unmatched"], S["changed"], S["rebuild_diff"], S["rebuild_max"],
                              S["forced_diff"], S["forced_checked"], mtt, None if med is None else med.to_pydatetime()))
            # capture timing facts
            bk = []
            if len(B):
                src = np.where(B.event_id.astype(str).str.startswith("live-"), "live", np.where(B.event_id.astype(str).str.len() == 32, "oddsapi", "parlayapi"))
                lag = (B.fetched_at - B.snapshot_ts).dt.total_seconds() / 60
                for s_, g in B.assign(src=src, lag=lag).groupby("src"):
                    mins = sorted(set(g.stamp.dt.floor("min").dropna()))
                    bk.append(dict(src=s_, rows=len(g), stamps=[str(x) for x in mins[:40]], n_stamps=len(mins), fetch_minus_snap_med=float(g.lag.median()),
                                   events=int(g.event_id.nunique()), markets=int(g.market_key.nunique()), books=int(g.book.nunique())))
            oth = [dict(lab=r.lab, ts=str(r.snapshot_ts), n=int(r.n)) for r in other[other.game_date == d].itertuples(index=False)]
            oth = sorted(oth, key=lambda z: z["ts"])
            ab = {r.book: [str(r.s0), str(r.s1), str(r.f0), str(r.f1)] for r in appb[appb.game_date == d].itertuples(index=False)}
            appsnap = {app: str(G[G.app == app].snapshot_ts.quantile(.5)) for app in st if G[G.app == app].snapshot_ts.notna().any()}
            timing.append(("timing", dict(d=str(d), season=season(d), first_tip=str(first), books=bk, other_labels=dict(n=len(oth), first=oth[:3], last=oth[-3:]), apps=appsnap, app_rows=ab)))
        with c.cursor() as cur:
            if out_p:
                with _copy(cur, f"COPY {R_}x2_strict_price (game_date,app,name_key,prop,line,side,snapshot_ts,p_stored,p_strict,n_books_stored,n_books,lost,unmatched,late_min,{','.join(BOOKCOLS)}) FROM STDIN") as cp:
                    for r in out_p: cp.write_row(r)
            with _copy(cur, f"COPY {R_}x2_strict_dates FROM STDIN") as cp:
                for r in out_d: cp.write_row(r)
        save("price", "all", timing)
        log(a, b, "legs", sum(r[3] for r in out_d), "priced", sum(r[4] for r in out_d), "late", sum(r[5] for r in out_d), "lost", sum(r[6] for r in out_d),
            "rebuild_diff", sum(r[9] for r in out_d), "forced", sum(r[11] for r in out_d), "/", sum(r[12] for r in out_d))
    with c.cursor() as cur:
        _execute(cur, f"CREATE INDEX x2_strict_price_k ON {R_}x2_strict_price (game_date, app, name_key, prop, line, side)")
        _execute(cur, f"ANALYZE {R_}x2_strict_price")
        _execute(cur, f"SELECT season, app, sum(priced), sum(late), sum(lost), sum(unmatched), sum(rebuild_diff), sum(forced_diff), sum(forced_checked) FROM {R_}x2_strict_dates GROUP BY 1,2 ORDER BY 1,2")
        for r in cur.fetchall(): log("SUM", r)
        _execute(cur, f"SELECT pg_size_pretty(pg_total_relation_size('{R_}x2_strict_price'))"); log("size", cur.fetchone()[0])

# =========================================================== shared helpers
def boot(d, *arrs, n=4000, seed=1):
    """day-clustered bootstrap of mean(arr) per array, same resamples (rows with NaN skipped per array)"""
    code = pd.factorize(d)[0]; D = code.max() + 1 if len(code) else 0
    if D < 5: return [(None, None)] * len(arrs)
    ix = np.random.default_rng(seed).integers(0, D, (n, D)); out = []
    for a in arrs:
        m = np.isfinite(a)
        s = np.bincount(code[m], weights=a[m], minlength=D); k = np.bincount(code[m], minlength=D)
        v = s[ix].sum(1) / np.maximum(k[ix].sum(1), 1)
        out.append((float(np.quantile(v, .025)), float(np.quantile(v, .975))))
    return out

def strict_merge(c, L, dkey="d", nk="nk"):
    """attach p_strict / n_books_strict to a legs frame (strict = stored unless the leg is in x2_strict_price)"""
    import research_x2_final as F
    S = F.q(c, f"SELECT game_date {dkey}, app, name_key {nk}, prop, line, side, p_strict, n_books nbs, 1 hit_ FROM {R_}x2_strict_price")
    keys = [dkey, "app", nk, "prop", "line", "side"]
    for T in (L, S): T["line"] = T.line.astype(float).round(2)
    j = L.merge(S.drop_duplicates(keys), on=keys, how="left")
    assert len(j) == len(L)
    late = j.hit_.notna().values
    j["ps"] = np.where(late, j.p_strict.astype(float), j.p_mkt.astype(float))
    j["nbs"] = np.where(late, j.nbs.astype(float), j.n_books.astype(float))
    j["late"] = late
    return j

# =========================================================== PART mkt: is the later price more accurate?
def mkt():
    import research_x2_final as F
    c = F.conn()
    L = F.q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, p_mkt, n_books, won, line_type lt FROM {R_}x2_legs WHERE p_mkt IS NOT NULL AND won IS NOT NULL AND playable AND line_type<>'promo'")
    J = strict_merge(c, L); del L
    J["season"] = np.where(J.d < "2025-07-01", "2024-25", np.where(J.d < "2026-07-01", "2025-26", "2026-27"))
    J["y"] = J.won.astype(float); o = J.side == "O"
    for col in ("p_mkt", "ps"): J[col + "_o"] = np.where(o, J[col], 1 - J[col])
    J["yo"] = np.where(o, J.y, 1 - J.y)
    pr = {a: i for i, a in enumerate(["prizepicks", "underdog", "betr", "sleeper", "fliff", "fliff_sb", "pick6"])}
    J["pr"] = J.app.map(pr).fillna(9)
    U = J.sort_values(["pr", "lt"], kind="stable").drop_duplicates(["d", "nk", "prop", "line"])
    def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    groups = [("pooled_unique", U, [])] + [("app", J.sort_values("lt", kind="stable").drop_duplicates(["app", "d", "nk", "prop", "line"]), ["app"])] + [("regular_unique", U[U.lt == "regular"], [])]
    for name, T, extra in groups:
        for k, g in T.groupby(["season"] + extra):
            a = ll(g.p_mkt_o.values, g.yo.values); has = np.isfinite(g.ps_o.values)
            b = np.where(has, ll(np.nan_to_num(g.ps_o.values, nan=.5), g.yo.values), np.nan)
            diff = np.where(has, b - a, np.nan)
            ci = boot(g.d.values, diff)[0]
            tag = dict(group=name, key=list(k))
            z = g.late.values
            emit("mkt", "cmp", "logloss", **tag, n=len(g), n_late=int(z.sum()), n_strict=int(has.sum()), n_lost=int((~has).sum()),
                 ll_stored_all=a.mean(), ll_stored_common=a[has].mean() if has.any() else None, ll_strict_common=np.nanmean(b) if has.any() else None,
                 diff_common=np.nanmean(diff) if has.any() else None, diff_lo=ci[0], diff_hi=ci[1],
                 n_late_priced=int((z & has).sum()), diff_late=float(np.nanmean(diff[z & has])) if (z & has).any() else None,
                 ll_stored_lost=a[~has].mean() if (~has).any() else None, ll_stored_kept=a[has].mean() if has.any() else None)
    edges = np.array([0, .3, .4, .45, .48, .5, .52, .55, .6, .7, 1.01])
    for s, g in U.groupby("season"):
        for col in ("p_mkt_o", "ps_o"):
            h = g[g[col].notna()]
            b = edges[np.searchsorted(edges, h[col].values, side="right") - 1]
            t = pd.DataFrame(dict(b=b, p=h[col].values, y=h.yo.values)).groupby("b").agg(n=("y", "size"), pred=("p", "mean"), hit=("y", "mean"))
            ece = float(((t.hit - t.pred).abs() * t.n).sum() / t.n.sum())
            emit("mkt", "cmp", "calib", season=s, price="stored" if col == "p_mkt_o" else "strict", n=int(t.n.sum()), ece=ece, maxgap=float((t.hit - t.pred).abs().max()),
                 bins=[[float(i), int(r.n), round(float(r.pred), 4), round(float(r.hit), 4)] for i, r in t.iterrows()])

# =========================================================== PART final: HP / score rankings stored vs strict (x2_daily_final's hp_hist vs hp)
def final():
    import research_x2_final as F
    c = F.conn()
    with c.cursor() as cur:
        cur.execute(f"SELECT data FROM {R_}x2_final_out WHERE section='params'")
        P = {r[0]["month"]: r[0] for r in cur.fetchall()}
    res = []
    for m0, m1 in (("2026-10-01", "2026-10-31"), ("2026-11-01", "2026-11-30"), ("2026-12-01", "2026-12-31")):
        w = f"game_date BETWEEN '{m0}' AND '{m1}'"
        B = F.load_base(c, w); L = F.load_legs(c, w)
        if not len(L) or not len(B["t"]): continue
        L = L.reset_index(drop=True); L["rid"] = np.arange(len(L))
        J = strict_merge(c, L.copy()).sort_values("rid").reset_index(drop=True)
        month = m0[:7]; par = P[max(k for k in P if k <= month)]
        L["line"] = J.line
        out = L[["d", "app", "nk", "prop", "line", "side", "lt", "won"]].copy()
        for tag, legs in (("stored", L), ("strict", L.assign(p_mkt=J.ps.values, n_books=J.nbs.values))):
            S = F.build(legs, B, par["phid"])
            hp, be, sc = F.final_of(S, F.deser(par["c"]), F.deser(par["r"]), par["design"])
            out["hp_" + tag] = hp; out["sc_" + tag] = sc; out["pm_" + tag] = legs.p_mkt.values.astype(float)
            out["be"] = be; out["ltype"] = S.ltype.values
        res.append(out); log("final month", month, len(out), "max |hp diff|", float(np.nanmax(np.abs(out.hp_stored - out.hp_strict))))
    E = pd.concat(res, ignore_index=True)
    both = E.hp_stored.notna() & E.hp_strict.notna(); dd = (E.hp_stored - E.hp_strict).abs()
    emit("final", "cmp", "hpdiff", legs=len(E), both=int(both.sum()), moved_001=int((dd[both] > .001).sum()), moved_01=int((dd[both] > .01).sum()), moved_03=int((dd[both] > .03).sum()),
         max=float(dd[both].max()), mean=float(dd[both].mean()), lost_hp=int((E.hp_stored.notna() & E.hp_strict.isna()).sum()))
    E["y"] = pd.to_numeric(E.won, errors="coerce")
    windows = [("2026-27", "2026-10-01", "2026-12-31"), ("2026-10..11", "2026-10-01", "2026-11-30"), ("2026-12", "2026-12-01", "2026-12-31")]
    pools = [("U_regular", (E.side == "U") & (E.ltype == "regular"), 20), ("all_sides", E.ltype.notna(), 20), ("U_regular", (E.side == "U") & (E.ltype == "regular"), 10)]
    for pname, mask, N in pools:
        for app in ["prizepicks", "underdog", "sleeper", "betr", "fliff", "fliff_sb"]:
            M = E[mask & (E.app == app) & np.isfinite(E.be)]
            for rank in ("score", "hp", "market"):
                picks = {}
                for tag in ("stored", "strict"):
                    col = {"score": "sc_", "hp": "hp_", "market": "pm_"}[rank] + tag
                    S = M[M[col].notna()].sort_values(["d", col, "nk", "prop", "line"], ascending=[1, 0, 1, 1, 1], kind="stable").drop_duplicates(["d", "nk"])
                    picks[tag] = S[S.groupby("d").cumcount() < N]
                for wn, lo, hi in windows:
                    a, b = (picks[t][(picks[t].d >= lo) & (picks[t].d <= hi)] for t in ("stored", "strict"))
                    if not len(a) or not len(b): continue
                    out = {}
                    for t, S in (("stored", a), ("strict", b)):
                        g = S[S.y.notna()]; ret = (g.y / g.be - 1).values
                        ci = boot(g.d.values, ret)[0]
                        out.update({f"n_{t}": len(g), f"hit_{t}": g.y.mean(), f"roi_{t}": ret.mean(), f"lo_{t}": ci[0], f"hi_{t}": ci[1]})
                    # paired difference: same day resamples
                    days = sorted(set(a.d) | set(b.d)); D = len(days)
                    agg = [S[S.y.notna()].assign(r=lambda z: z.y / z.be - 1).groupby("d").r.agg(["sum", "size"]).reindex(days).fillna(0).values for S in (a, b)]
                    if D >= 5:
                        ix = np.random.default_rng(1).integers(0, D, (4000, D))
                        v = [x[:, 0][ix].sum(1) / np.maximum(x[:, 1][ix].sum(1), 1) for x in agg]
                        out.update(diff_lo=np.quantile(v[1] - v[0], .025), diff_hi=np.quantile(v[1] - v[0], .975))
                    k = lambda S: set(zip(S.d, S.nk, S["prop"], S.line, S.side))
                    emit("final", "cmp", "rank", pool=pname, app=app, rank=rank, top=N, window=wn, same_picks=len(k(a) & k(b)), picks_stored=len(a), picks_strict=len(b), **out)

# =========================================================== PART studies: published studies unchanged, stored vs strict view
def child():
    import research_x2_rerun as RR
    study, mode = os.environ["STUDY"], os.environ["MODE"]
    RR.MODE = mode
    RR.emit = lambda section, **r: emit(study, mode, section, **r)
    RR.put = lambda rows: save(study, mode, rows)
    RR.writer = lambda: writer(study, mode)
    RR._rewrite = lambda sql: re.sub(r"nba_research\.x2_legs\b", "x2_legs_strict", sql) if mode == "strict" and isinstance(sql, str) else sql
    def connect(*a, **k):
        cn = _connect(*a, **k)
        with cn.cursor() as cur:
            if mode == "strict":
                _execute(cur, "SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' AND table_name='x2_legs' ORDER BY ordinal_position")
                cols = [r[0] for r in cur.fetchall()]
                over = {"p_mkt": "s.p_strict", "n_books": "s.n_books", **{x: "s." + x for x in BOOKCOLS}}
                sel = ", ".join(f'CASE WHEN s.game_date IS NOT NULL THEN {over[x]} ELSE l."{x}" END AS "{x}"' if x in over else f'l."{x}"' for x in cols)
                on = " AND ".join(f"l.{x} = s.{x}" for x in KEY)
                _execute(cur, "SET enable_nestloop = off")
                _execute(cur, f"CREATE TEMP VIEW x2_legs_strict AS SELECT {sel} FROM nba_research.x2_legs l LEFT JOIN nba_research.x2_strict_price s ON {on}")
            _execute(cur, "SET default_transaction_read_only = on")
            _execute(cur, "SET statement_timeout = '900s'")
        if not cn.autocommit: cn.commit()
        return cn
    writer(study, mode)
    psycopg.connect = connect; psycopg.Cursor.execute = RR._exec_patched; psycopg.Cursor.copy = RR._copy_patched
    RR.PARTS[study]()
    emit(study, mode, "done", seconds=round(time.time() - T0))

def studies():
    failed = []
    for s in os.environ["STUDIES"].split(","):
        for m in os.environ.get("MODES", "stored,strict").split(","):
            log("=== start", s, m)
            r = subprocess.run([sys.executable, "-u", os.path.abspath(__file__)], env=dict(os.environ, CHILD="1", STUDY=s, MODE=m, MAX_MIN="200"))
            log("=== end", s, m, "rc", r.returncode)
            if r.returncode: failed.append((s, m))
    log("failed", failed)
    if failed: sys.exit(1)

if __name__ == "__main__":
    if os.environ.get("CHILD") == "1": child()
    else:
        for p in os.environ.get("PART", "price").split(","):
            {"price": price, "mkt": mkt, "final": final, "studies": studies}[p]()
