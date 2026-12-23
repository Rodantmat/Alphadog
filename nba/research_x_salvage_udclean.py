#!/usr/bin/env python3
"""RESEARCH: Underdog clean-price re-grade. Production tables are read only. Writes only nba_research.x_ud_clean_legs and nba_research.x_salvage_*.
1) reprice Underdog 26/27 legs stored at exactly the standard multiplier from the pre-tip board snapshot (drop lower/higher legs with none);
2) run the ORIGINAL engines unchanged with their reads redirected to the clean copies and their writes redirected to x_salvage_* names;
3) print old vs corrected metrics. Variants: stored (stored score), pit (pre-tip inputs only), win (stored score, decision-window/morning price only)."""
import os, sys, re, io, subprocess, tempfile, textwrap, time, datetime as dt, unicodedata, collections
import numpy as np, pandas as pd, psycopg

HERE = os.path.dirname(os.path.abspath(__file__))
STD = 25.0 / 14.0
T0 = time.time()
URL = os.environ["DATABASE_URL"]

SITE = r'''
import os
V = os.environ.get("XVARIANT")
if V:
    import re, psycopg
    LOG = os.environ["XLOG"]
    RL = re.compile(r"nba_research\.legs_graded_live\b"); RG = re.compile(r"nba_research\.legs_graded\b"); RB = re.compile(r"nba_score\.board_roi\b")
    WRITTEN = set(); SEEN = set()
    def note(k):
        if k not in SEEN:
            SEEN.add(k); open(LOG, "a").write(k + "\n")
    def fix(query):
        if isinstance(query, bytes): s = query.decode()
        elif isinstance(query, str): s = query
        else: s = query.as_string(None)
        o = s
        head = s.lstrip().lower()
        write = head.startswith(("insert", "delete", "create", "drop", "update", "truncate", "alter", "copy"))
        if write:
            m = re.match(r"(?:insert\s+into|delete\s+from|create\s+(?:unlogged\s+)?table(?:\s+if\s+not\s+exists)?|create\s+(?:unique\s+)?index(?:\s+if\s+not\s+exists)?\s+\S*\s*on|drop\s+table(?:\s+if\s+exists)?|update|truncate(?:\s+table)?|alter\s+table(?:\s+if\s+exists)?|copy)\s+([\w.\"]+)", head)
            tgt = m.group(1) if m else ""
            if tgt.startswith("nba_research.x_") and not tgt.startswith("nba_research.x_salvage"):
                WRITTEN.add(tgt)
            elif tgt.startswith("nba_") and not tgt.startswith("nba_research.x_salvage"):
                if head.startswith("create"): s = "select 1"
                else: raise RuntimeError("blocked write to " + tgt)
        for t in sorted(WRITTEN, key=len, reverse=True):
            s = re.sub(re.escape(t) + r"\b", "nba_research.x_salvage_rg" + V + "_" + t.split(".x_", 1)[1], s)
        s = re.sub(r"nba_research\.x_final_(series|lines)\b", lambda m: "nba_research.x_salvage_rg" + V + "_final_" + m.group(1), s)
        for rx, nm in ((RL, "live"), (RG, "graded"), (RB, "board")):
            if rx.search(s):
                s = rx.sub("nba_research.x_salvage_v_%s_%s" % (nm, V), s); note("read-" + nm)
        return s if s != o else query
    def wrap(cls, name):
        f = getattr(cls, name)
        def g(self, query, *a, **k): return f(self, fix(query), *a, **k)
        setattr(cls, name, g)
    for C in (psycopg.Cursor, psycopg.ServerCursor, psycopg.ClientCursor):
        for n in ("execute", "executemany", "copy", "stream"):
            if n in C.__dict__: wrap(C, n)
'''


def say(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


C = None
def q(sql, p=None):
    cur = C.execute(sql, p); cols = [d.name for d in cur.description]
    return pd.DataFrame(cur.fetchall(), columns=cols)


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)\.?$", "", s.strip())
    return re.sub(r"[^a-z0-9]", "", s)


PROP2MKT = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes", "steals": "player_steals", "blocks": "player_blocks",
            "turnovers": "player_turnovers", "stocks": "player_blocks_steals", "pra": "player_points_rebounds_assists", "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists",
            "reb_ast": "player_rebounds_assists", "points_q1": "player_points_q1", "rebounds_q1": "player_rebounds_q1", "assists_q1": "player_assists_q1", "points_h1": "player_points_h1",
            "pra_h1": "player_1h_pts_+_rebs_+_asts", "fantasy_score": "player_fantasy_points", "double_double": "player_to_record_a_double_double", "triple_double": "player_triple_double"}
KEY = ["d", "pid", "prop", "line", "side"]


def stat_frame():
    G = q("""select replace(player_id::text,'nba_','') pid, game_date d, min::float8 mn, coalesce(pts,0)::float8 pts, coalesce(reb,0)::float8 reb, coalesce(ast,0)::float8 ast, coalesce(fg3m,0)::float8 fg3m,
        coalesce(stl,0)::float8 stl, coalesce(blk,0)::float8 blk, coalesce(tov,0)::float8 tov from nba_stats.player_game_log where game_date>=date '2024-10-01'""")
    G = G[G.mn.fillna(0) > 0].drop_duplicates(["pid", "d"]).sort_values(["pid", "d"]).reset_index(drop=True)
    P = q("""select replace(player_id::text,'nba_','') pid, game_date d, period::text period, coalesce(pts,0)::float8 pts, coalesce(reb,0)::float8 reb, coalesce(ast,0)::float8 ast
        from nba_stats.player_period_log where game_date>=date '2024-10-01' and period::text in ('1','2')""").drop_duplicates(["pid", "d", "period"])
    s = {"points": G.pts, "rebounds": G.reb, "assists": G.ast, "threes_made": G.fg3m, "steals": G.stl, "blocks": G.blk, "turnovers": G.tov, "stocks": G.stl + G.blk,
         "pra": G.pts + G.reb + G.ast, "pts_reb": G.pts + G.reb, "pts_ast": G.pts + G.ast, "reb_ast": G.reb + G.ast,
         "fantasy_score": G.pts + 1.2 * G.reb + 1.5 * G.ast + 3 * G.stl + 3 * G.blk - G.tov}
    tens = sum((x >= 10).astype(int) for x in (G.pts, G.reb, G.ast, G.stl, G.blk))
    s["double_double"] = (tens >= 2).astype(float); s["triple_double"] = (tens >= 3).astype(float)
    S = {k: (G.pid, G.d, np.asarray(v, float)) for k, v in s.items()}
    for per, names in (((["1"]), ("points_q1", "rebounds_q1", "assists_q1", None)), ((["1", "2"]), ("points_h1", "rebounds_h1", "assists_h1", "pra_h1"))):
        a = P[P.period.isin(per)].groupby(["pid", "d"], as_index=False)[["pts", "reb", "ast"]].sum().sort_values(["pid", "d"])
        for nm, v in zip(names, (a.pts, a.reb, a.ast, a.pts + a.reb + a.ast)):
            if nm: S[nm] = (a.pid, a.d, np.asarray(v, float))
    return S


def trailing(L):
    """share of the last 10 / 20 earlier games that went Over the line (games strictly before the leg date)."""
    S = stat_frame(); t10 = np.full(len(L), np.nan); t20 = np.full(len(L), np.nan)
    for prop, sub in L.groupby("prop"):
        if prop not in S: continue
        pid, d, v = S[prop]
        hist = {}
        frame = pd.DataFrame({"pid": np.asarray(pid), "d": np.asarray(d), "v": v})
        for k, g in frame.groupby("pid", sort=False): hist[k] = (np.array([x.toordinal() for x in g.d]), g.v.to_numpy())
        for i, p, day, line in zip(sub.index, sub.pid, sub.d, sub.line):
            h = hist.get(p)
            if h is None: continue
            j = np.searchsorted(h[0], day.toordinal())
            if j < 3: continue
            a = h[1][max(0, j - 20):j]; t20[i] = (a > line).mean(); t10[i] = (a[-10:] > line).mean()
    return t10, t20


def fit_logit(X, y, l2=1.0):
    b = np.zeros(X.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        H = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - p) - l2 * b); b += step
        if np.abs(step).max() < 1e-7: break
    return b


def pit_probability(L):
    """pre-tip only: earlier game logs, window market consensus, multiplier; logistic fit on earlier months only."""
    t10, t20 = trailing(L)
    over = (L.side.str.lower() == "over").to_numpy()
    s10 = np.where(over, t10, 1 - t10); s20 = np.where(over, t20, 1 - t20)
    M = q("select game_date d, player, market_key, line::float8 line, p_over_median::float8 po from nba_market.market_consensus where snapshot_label='window' and game_date>=date '2025-10-01'")
    M["pn"] = M.player.map(norm); M["mk"] = M.market_key.str.replace("_alternate$", "", regex=True)
    M = M.drop_duplicates(["d", "pn", "mk", "line"])
    j = L[["d", "pn", "prop", "line"]].copy(); j["mk"] = j["prop"].map(PROP2MKT)
    j = j.merge(M[["d", "pn", "mk", "line", "po"]], on=["d", "pn", "mk", "line"], how="left")
    pm = np.where(over, j.po.to_numpy(float), 1 - j.po.to_numpy(float))
    imp = np.clip((0.5357 * STD) / L["mult"].to_numpy(float), 0.02, 0.98)
    lg = lambda p: np.log(np.clip(p, .03, .97) / (1 - np.clip(p, .03, .97)))
    has_t = np.isfinite(s20); has_m = np.isfinite(pm)
    X = np.column_stack([np.ones(len(L)), np.where(has_t, lg(np.where(has_t, s20, .5)), 0), np.where(has_t, lg(np.where(has_t, s10, .5)), 0), has_t.astype(float),
                         np.where(has_m, lg(np.where(has_m, pm, .5)), 0), has_m.astype(float), lg(imp), over.astype(float)])
    y = L.won.to_numpy(float)
    ok = np.isfinite(y) & ~L.voided.to_numpy(bool) & np.array([d >= dt.date(2025, 10, 1) for d in L.d])
    month = np.array([d.year * 100 + d.month for d in L.d])
    base = np.where(has_m, pm, imp)
    p = np.where(has_t, 0.5 * np.where(has_t, s20, 0) + 0.5 * base, base)
    for m in np.unique(month):
        tr = ok & (month < m); te = month == m
        if tr.sum() >= 3000:
            b = fit_logit(X[tr], y[tr]); p[te] = 1 / (1 + np.exp(-(X[te] @ b)))
            say(f"PIT month {m}: train {tr.sum()} coef {np.round(b,3).tolist()}")
    say(f"PIT coverage: trailing {has_t.mean():.2f} market {has_m.mean():.2f}")
    return np.clip(p, .01, .99)


def cols_of(table):
    return [r[0] for r in C.execute("select column_name from information_schema.columns where table_schema=%s and table_name=%s order by ordinal_position", table.split(".")).fetchall()]


def copy_df(table, df):
    cols = ",".join(f'"{c}"' for c in df.columns)
    with C.cursor() as cur:
        with cur.copy(f"copy {table} ({cols}) from stdin") as cp:
            for row in df.astype(object).where(df.notna(), None).itertuples(index=False, name=None): cp.write_row(row)


def build():
    global C
    C = psycopg.connect(URL, autocommit=True); C.execute("SET statement_timeout = 0")
    parts = []
    for pr, src, t in ((1, "graded", "nba_research.legs_graded"), (2, "live", "nba_research.legs_graded_live"), (3, "board", "nba_score.board_roi")):
        extra = "won::float8 won, coalesce(voided,false) voided" if src == "live" else ("won::float8 won, false voided" if src == "graded" else "null::float8 won, false voided")
        a = q(f"select game_date d, player_id::text pid_raw, prop::text prop, line::float8 line, side::text side, line_type::text line_type, mult::float8 mult, hit_rate_est::float8 hit_rate_est, {extra} from {t} where app='underdog'")
        a["pr"] = pr; a["source"] = src; parts.append(a); say(src, len(a))
    A = pd.concat(parts, ignore_index=True)
    A["pid"] = A.pid_raw.str.replace("nba_", "", regex=False)
    L = A.sort_values("pr", kind="stable").drop_duplicates(KEY).reset_index(drop=True)
    N = q("select replace(player_id::text,'nba_','') pid, full_name from nba_ref.players")
    nm = dict(zip(N.pid, N.full_name.map(norm))); L["pn"] = L.pid.map(nm)
    cur26 = np.array([d >= dt.date(2026, 7, 1) for d in L.d])
    need = cur26 & (np.abs(L["mult"].to_numpy(float) - STD) < .0005)
    days = sorted(set(L.d[need]))
    say(f"keys {len(L)}; 26/27 keys stored at the standard multiplier {need.sum()} on {len(days)} days")
    snaps = []
    for day in days:
        s = q("""select player, regexp_replace(market_key,'_alternate$','') mk, lower(side) sd, line::float8 line, multiplier::float8 modi, snapshot_label lab, snapshot_ts ts
                 from nba_market.board_snapshots where game_date=%s and bookmaker='underdog' and multiplier is not null and snapshot_ts<commence_time""", (day,))
        if len(s) == 0: continue
        s["d"] = day; snaps.append(s)
    s = pd.concat(snaps, ignore_index=True); s["pn"] = s.player.map(norm)
    s["pri"] = s.lab.map({"window": 1, "morning": 2, "routine": 3}).fillna(4)
    s = s.sort_values(["pri", "ts"], ascending=[True, False]).drop_duplicates(["d", "pn", "mk", "sd", "line"])
    j = L[["d", "pn", "prop", "line", "side"]].copy(); j["mk"] = j["prop"].map(PROP2MKT); j["sd"] = j.side.str.lower()
    j = j.merge(s[["d", "pn", "mk", "sd", "line", "modi", "lab"]], on=["d", "pn", "mk", "sd", "line"], how="left")
    assert len(j) == len(L)
    found = j.modi.notna().to_numpy()
    lt = L.line_type.to_numpy()
    newm = np.where(need & found, j.modi.to_numpy(float) * STD, L["mult"].to_numpy(float))
    src = np.where(~need, "unchanged", np.where(found, j.lab.fillna("").to_numpy(object), np.where(lt == "regular", "no_snapshot_regular", "dropped")))
    L["mult_old"] = L["mult"]; L["mult"] = newm; L["price_src"] = src
    changed = need & found & (np.abs(newm - L.mult_old.to_numpy(float)) > .0005)
    for lab, m in (("to Nov 8", np.array([dt.date(2026, 10, 1) <= d <= dt.date(2026, 11, 8) for d in L.d])), ("Nov 9-Dec 16", np.array([dt.date(2026, 11, 9) <= d <= dt.date(2026, 12, 16) for d in L.d])), ("Dec 17+", np.array([d >= dt.date(2026, 12, 17) for d in L.d]))):
        for t in ("lower_payout", "higher_payout", "regular"):
            mm = m & (lt == t)
            say(f"REPRICE|{lab}|{t}|rows {mm.sum()}|stored at std {(mm&need).sum()}|real price differs {(mm&changed).sum()}|source {dict(collections.Counter(src[mm&need]))}")
    drop = L.price_src == "dropped"
    K = L[~drop].copy().reset_index(drop=True)
    K["p_pit"] = pit_probability(K)
    C.execute("drop table if exists nba_research.x_ud_clean_legs cascade")
    C.execute("""create table nba_research.x_ud_clean_legs(game_date date, player_id text, prop text, line double precision, side text, line_type text, mult double precision, mult_old double precision,
                 price_src text, hit_rate_est double precision, p_pit double precision, won double precision, voided boolean, source text)""")
    copy_df("nba_research.x_ud_clean_legs", K[["d", "pid_raw", "prop", "line", "side", "line_type", "mult", "mult_old", "price_src", "hit_rate_est", "p_pit", "won", "voided", "source"]].rename(columns={"d": "game_date", "pid_raw": "player_id"}))
    C.execute("create index on nba_research.x_ud_clean_legs(game_date, prop, line, side)")
    say("x_ud_clean_legs rows", len(K), "dropped", int(drop.sum()))
    C.execute("drop table if exists nba_research.x_salvage_ud_map")
    C.execute("create table nba_research.x_salvage_ud_map(d date, pid text, prop text, line double precision, side text, mult double precision, price_src text, p_pit double precision)")
    M = L[KEY + ["mult", "price_src"]].merge(K[KEY + ["p_pit"]], on=KEY, how="left")
    copy_df("nba_research.x_salvage_ud_map", M[KEY + ["mult", "price_src", "p_pit"]])
    C.execute("create index on nba_research.x_salvage_ud_map(d, pid, prop, line, side)"); C.execute("analyze nba_research.x_salvage_ud_map")
    for short, table in (("graded", "nba_research.legs_graded"), ("live", "nba_research.legs_graded_live"), ("board", "nba_score.board_roi")):
        cols = cols_of(table)
        for v in ("stored", "pit", "win"):
            sel = []
            for c in cols:
                if c == "mult": e = "m.mult"
                elif c == "breakeven": e = "case when m.price_src='unchanged' then l.breakeven else 1.0/nullif(m.mult,0) end"
                elif v == "pit" and c in ("hit_prob", "hit_rate_est", "hit_rate_d"): e = "m.p_pit"
                elif v == "pit" and c == "score_certified": e = "100*m.p_pit"
                elif v == "pit" and c in ("roi", "roi_floor", "score_roi"): e = "m.p_pit*m.mult-1"
                elif c == "roi": e = "case when m.price_src='unchanged' then l.roi else l.hit_rate_est*m.mult-1 end"
                else: e = f'l."{c}"'
                sel.append(f'({e}) as "{c}"')
            t = f"nba_research.x_salvage_ud_{short}_{v}"
            where = "l.app='underdog' and m.price_src<>'dropped'" + (" and m.price_src not in ('close','no_snapshot_regular')" if v == "win" else "")
            C.execute(f"drop table if exists {t} cascade")
            C.execute(f"create table {t} (like {table} including defaults)")
            C.execute(f"""insert into {t} ({",".join(f'"{c}"' for c in cols)}) select {",".join(sel)} from {table} l join nba_research.x_salvage_ud_map m
                on m.d=l.game_date and m.pid=replace(l.player_id::text,'nba_','') and m.prop=l.prop::text and m.line=l.line::float8 and m.side=l.side::text where {where}""")
            C.execute(f"create index on {t}(app, game_date)"); C.execute(f"create index on {t}(game_date, player_id, prop)"); C.execute(f"analyze {t}")
            cl = ",".join(f'"{c}"' for c in cols)
            C.execute(f"create or replace view nba_research.x_salvage_v_{short}_{v} as select {cl} from {table} where app<>'underdog' union all select {cl} from {t}")
            say("built", t, C.execute(f"select count(*) from {t}").fetchone()[0])


def run_engine(v, name, script, env, sitedir):
    log = os.path.join(sitedir, f"log_{v}_{name}")
    e = dict(os.environ); e.update(env); e.update(XVARIANT=v, XLOG=log)
    e["PYTHONPATH"] = sitedir + os.pathsep + e.get("PYTHONPATH", "")
    t = time.time()
    try:
        r = subprocess.run([sys.executable, "-u", os.path.join(HERE, script)], env=e, capture_output=True, text=True, timeout=3000)
        rc, tail = r.returncode, (r.stdout[-600:] + r.stderr[-1500:])
    except subprocess.TimeoutExpired:
        rc, tail = -1, "timeout"
    reads = open(log).read().split() if os.path.exists(log) else []
    say(f"ENGINE|{v}|{name}|rc {rc}|{time.time()-t:.0f}s|redirected {sorted(set(reads))}")
    if rc: print(tail, flush=True)


def metrics(df):
    out = {}
    df = df.sort_values("d")
    for lab, lo, hi in (("A", "2026-10-01", "2026-11-08"), ("B", "2026-11-09", "2026-12-31"), ("2627", "2026-10-01", "2026-12-31"), ("2526", "2025-10-01", "2026-04-13")):
        x = df[(df.d >= dt.date.fromisoformat(lo)) & (df.d <= dt.date.fromisoformat(hi)) & (df.staked > 0)]
        st = x.staked.sum()
        cs = x.profit.cumsum().to_numpy()
        dd = float((np.maximum.accumulate(np.maximum(cs, 0)) - cs).max()) if len(cs) else 0.0
        out[lab] = (100 * x.profit.sum() / st if st else float("nan"), int(round(x.n.sum())), len(x), int((x.profit < -1e-9).sum()), dd)
    return out


SETS = [("PRIMARY", "Live primary (UDBR+UDHR)"), ("P4", "P4 4-set book"), ("CAP6", "Count cap 6"), ("CAP10", "Count cap 10"), ("UD2_TR10_N3", "Trailing-gate 2P"), ("GATE_GA", "GATE_GA"), ("PRIM_VEBX_T53", "PRIM_VEBX_T53")]


def report(v):
    for tag, t in (("old", "nba_research.x_final_series"), (v, f"nba_research.x_salvage_rg{v}_final_series")):
        if C.execute("select to_regclass(%s)::text", (t,)).fetchone()[0] is None: say("NO SERIES", t); continue
        for sid, label in SETS:
            df = q(f"select d, profit, staked, n from {t} where run='fc1' and app='UD' and setid=%s", (sid,))
            if len(df) == 0: say(f"MET|{tag}|{sid}|none"); continue
            m = metrics(df)
            say(f"MET|{tag}|{sid}|" + "|".join(f"{k}: roi {m[k][0]:+.1f} slips {m[k][1]} days {m[k][2]} losing {m[k][3]} dd {m[k][4]:.1f}" for k in ("A", "B", "2627", "2526")))
            for k in m:
                C.execute("insert into nba_research.x_salvage_ud_metrics values (%s,%s,%s,%s,%s,%s,%s,%s)", (tag, label, k, None if m[k][0] != m[k][0] else float(m[k][0]), m[k][1], m[k][2], m[k][3], m[k][4]))


def p3_report(v):
    new = f"nba_research.x_salvage_rg{v}_deep_comp_results"
    if C.execute("select to_regclass(%s)::text", (new,)).fetchone()[0] is None: say("no P3 results", v); return
    cols = 'app,comp,struct,gate,"roi_A","roi_B",roi_2526,"n_A","n_B",n_2526,losing_days_2627,days_2627,maxdd_2627,maxdd_2526'
    sv = q("select app,comp,struct,gate from nba_research.x_deep_comp_survivors where app ilike 'underdog' and pass_strict::text in ('1','t','true','1.0')")
    old = q(f"select {cols} from nba_research.x_deep_comp_results where app ilike 'underdog'")
    nw = q(f"select {cols} from {new} where app ilike 'underdog'")
    k = ["app", "comp", "struct", "gate"]
    m = sv.merge(old, on=k, how="left").merge(nw, on=k, how="left", suffixes=("_old", "_new"))
    ok = (m.roi_A_new > 30) & (m.roi_B_new > 45)
    say(f"P3|{v}|passers {len(m)}|still pass A>30 and B>45 {int(ok.sum())}|of those 25/26>0 {int((ok & (m.roi_2526_new > 0)).sum())}|all UD rows passing on clean {int(((nw.roi_A > 30) & (nw.roi_B > 45)).sum())} of {len(nw)}")
    for _, r in m.iterrows():
        say(f"P3ROW|{v}|{r.comp}|{r.struct}|{r.gate}|old A {r.roi_A_old:.0f} B {r.roi_B_old:.0f} 2526 {r.roi_2526_old:.0f}|new A {r.roi_A_new:.0f} B {r.roi_B_new:.0f} 2526 {r.roi_2526_new:.0f} slips {r.n_A_new}/{r.n_B_new}/{r.n_2526_new} losing {r.losing_days_2627_new}/{r.days_2627_new} dd {r.maxdd_2627_new}")


def main():
    global C
    steps = os.environ.get("STEPS", "build,eng,p3").split(",")
    if "build" in steps: build()
    else:
        C = psycopg.connect(URL, autocommit=True); C.execute("SET statement_timeout = 0")
    sitedir = tempfile.mkdtemp(); open(os.path.join(sitedir, "sitecustomize.py"), "w").write(SITE)
    C.execute("create table if not exists nba_research.x_salvage_ud_metrics(variant text, setname text, win text, roi double precision, slips int, days int, losing_days int, max_dd double precision)")
    C.execute("delete from nba_research.x_salvage_ud_metrics")
    variants = os.environ.get("VARIANTS", "stored,pit,win").split(",")
    if "eng" in steps:
        for v in variants:
            for name, env in (("struct", dict(PART="struct")), ("roi0", dict(PART="roi", VETO="0", APP="underdog", MODES="STUDY", RUN="fc_roi0")), ("prim", dict(PART="prim", VETO="1", RUN="fc_prim"))):
                run_engine(v, name, "research_final_yardstick.py", env, sitedir)
            report(v)
    if "p3" in steps:
        for v in variants:
            run_engine(v, "p3", "research_x_deep_comp.py", dict(NPLAC=os.environ.get("NPLAC", "1")), sitedir)
            try: p3_report(v)
            except Exception as e: say("P3 report failed", repr(e)[:500])
    say("DONE")


if __name__ == "__main__": main()
