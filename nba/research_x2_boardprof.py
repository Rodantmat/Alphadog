#!/usr/bin/env python3
"""X2 BOARDPROF: board profiles (research only; writes only nba_research.x2_boardprof_*).
STAGE=profiles  step 1: day features from the pre-tip board (NO outcome column is read), clustering, rules, day table, picks of the menu.
STAGE=devval    step 2 on development (<= 2026-01-31) and validation (2026-02-01..06-30), reported separately.
STAGE=final     the pre-registered rules in PREREG on 2026-27, once."""
import io, os, sys, json, time, signal
import numpy as np, pandas as pd
from scipy.cluster.hierarchy import linkage, fcluster
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
STAGE = os.environ.get("STAGE", "profiles")
T0 = time.time(); RNG = np.random.default_rng(20261224)
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def season(d): return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))

import psycopg
C = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); C.execute("SET statement_timeout='600s'")
def q(sql):
    b = io.BytesIO()
    with C.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(x)
    b.seek(0); return pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=[""])
def put(table, cols, rows, where=None):
    with C.cursor() as cur:
        cur.execute(f"CREATE TABLE IF NOT EXISTS nba_research.{table} ({cols})")
        cur.execute(f"DELETE FROM nba_research.{table}" + (f" WHERE {where}" if where else ""))
        with cur.copy(f"COPY nba_research.{table} FROM STDIN") as cp:
            for r in rows: cp.write_row(r)

APPS = ("prizepicks", "underdog", "betr", "sleeper", "fliff")
REG = ("regular", "higher", "lower", "higher_payout", "lower_payout")
FAMSQL = ("CASE WHEN prop='points' THEN 'pts' WHEN prop='rebounds' THEN 'reb' WHEN prop='assists' THEN 'ast' "
          "WHEN prop IN ('threes_made','threes_attempted') THEN 'thr' WHEN prop IN ('pra','pts_reb','pts_ast','reb_ast') THEN 'combo' "
          "WHEN prop IN ('steals','blocks','stocks','dreb','oreb') THEN 'def' ELSE 'oth' END")
FAMMAP = dict(points="pts", rebounds="reb", assists="ast", threes_made="thr", threes_attempted="thr", pra="combo", pts_reb="combo",
              pts_ast="combo", reb_ast="combo", steals="def", blocks="def", stocks="def", dreb="def", oreb="def")

# ====================================================================== STEP 1
def slate_features():
    s = q("SELECT game_date d, total, spread_home sp, home_b2b hb, away_b2b ab, home_out_n_w ho, away_out_n_w ao, home_vac_min_w hv, "
          "away_vac_min_w av, home_q_n_w hq, away_q_n_w aq, opening_weeks ow, post_allstar pa, is_playoffs po, is_playin pi FROM nba_research.x2_signals_game WHERE game_date>='2024-10-01'")
    t = lambda c: s[c].astype(str).isin(["t", "True"]).astype(float)
    s["asp"] = s.sp.abs(); s["blow"] = np.where(s.asp.notna(), (s.asp >= 10).astype(float), np.nan); s["close"] = np.where(s.asp.notna(), (s.asp <= 4).astype(float), np.nan)
    s["b2b"] = (t("hb") + t("ab")) / 2; s["out"] = (s.ho + s.ao) / 2; s["vac"] = (s.hv + s.av) / 2; s["qn"] = (s.hq + s.aq) / 2
    s["ow"], s["pa"], s["po"] = t("ow"), t("pa"), np.maximum(t("po"), t("pi"))
    g = s.groupby("d")
    F = pd.DataFrame(dict(g_n=g.size().astype(float), g_total=g.total.mean(), g_total_sd=g.total.std().fillna(0), g_abs_spread=g.asp.mean(),
                          g_blowout_share=g.blow.mean(), g_close_share=g.close.mean(), g_b2b_share=g.b2b.mean(), g_out_per_team=g.out.mean(),
                          g_vac_min=g.vac.mean(), g_quest_per_team=g.qn.mean()))
    cal = g[["ow", "pa", "po"]].max()
    return F, cal

def composition():
    base = f"FROM nba_research.x2_legs WHERE playable AND line_type<>'promo' AND app IN {APPS}"
    a = q(f"WITH k AS (SELECT game_date d, app, name_key nk, game_id gid, prop, line, {FAMSQL} fam, count(*) n, "
          "bool_or(side='O') o, bool_or(side='U') u, count(*) FILTER (WHERE line_type='goblin') gob, count(*) FILTER (WHERE line_type='demon') dem, "
          "count(*) FILTER (WHERE line_type NOT IN ('regular','goblin','demon')) modl, count(p_mkt) priced, count(*) FILTER (WHERE b2b) b2b "
          f"{base} GROUP BY 1,2,3,4,5,6,7) "
          "SELECT d, app, sum(n) legs, count(DISTINCT nk) players, count(DISTINCT gid) games, count(DISTINCT (nk,prop)) pp, "
          "sum(n) FILTER (WHERE fam='pts') pts, sum(n) FILTER (WHERE fam='reb') reb, sum(n) FILTER (WHERE fam='ast') ast, sum(n) FILTER (WHERE fam='thr') thr, "
          "sum(n) FILTER (WHERE fam='combo') combo, sum(n) FILTER (WHERE fam='def') def, sum(n) FILTER (WHERE fam='oth') oth, "
          "sum(gob) gob, sum(dem) dem, sum(modl) modl, sum(priced) priced, sum(b2b) b2b, count(*) AS keys, count(*) FILTER (WHERE o AND NOT u) moreonly FROM k GROUP BY 1,2")
    t = q(f"WITH k AS (SELECT game_date d, app, name_key nk, count(*) n {base} GROUP BY 1,2,3), r AS (SELECT d, app, n, row_number() OVER (PARTITION BY d, app ORDER BY n DESC) rn FROM k) "
          "SELECT d, app, sum(n) FILTER (WHERE rn<=10)::float/sum(n) conc FROM r GROUP BY 1,2")
    a = a.merge(t, on=["d", "app"]).fillna(0)
    F = pd.DataFrame(dict(d=a.d, app=a.app, n_legs=a.legs, n_players=a.players, players_per_game=a.players / a.games.clip(lower=1), props_per_player=a.pp / a.players,
                          ladder=a.legs / a.pp))
    for c in ("pts", "reb", "ast", "thr", "combo", "def", "oth", "gob", "dem", "modl", "priced", "b2b"):
        F["sh_" + c] = a[c] / a.legs
    F["sh_moreonly"] = a.moreonly / a["keys"]; F["top10_conc"] = a.conc
    return F

def baseline_legs():
    """the study's own loader/feature code; no outcome column is selected."""
    import research_x2_verify as V
    V.init()
    V.LEGSQL = ("SELECT game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, mult, mult_src, mult_model, p_mkt, n_books, "
                "is_home, snapshot_ts snap, late_capture late, game_id FROM nba_research.x2_legs WHERE {w} AND playable "
                f"AND line_type IN {REG} AND app IN {APPS}")
    raw, B = V.load("game_date BETWEEN '2024-10-01' AND '2026-12-31'", outcomes=True)
    PHID = json.loads(V.q("SELECT data::text d FROM nba_research.x2_final_out WHERE section='params' ORDER BY data->>'month' DESC LIMIT 1").d[0])["phid"]
    months = V.q("SELECT data->>'month' m FROM nba_research.x2_final_out WHERE section='params' ORDER BY 1").m.tolist()
    L = V.features(raw, B, PHID)
    L["be"] = V.be_all(L)
    L["p_side"] = np.where(L.side == "O", L.p_adj, 1 - L.p_adj)
    L = L[L.d.str[:7] >= months[0]]
    log("baseline legs", len(L), L.d.min(), L.d.max(), "first param month", months[0])
    return L[["d", "app", "nk", "prop", "line", "side", "ltype", "p_side", "p_mkt", "be", "hp_ok"]].reset_index(drop=True)

def board_gaps(L):
    R = L[L.ltype.isin(["regular", "higher", "lower"])]
    U = R[(R.side == "O") & R.p_side.notna()].drop_duplicates(["d", "app", "nk", "prop", "line"])
    g = U.groupby(["d", "app"])
    F = pd.DataFrame(dict(base_over_mean=g.p_side.mean() - .5, base_sd=g.p_side.std(), base_under_strong=g.p_side.apply(lambda x: (x <= .42).mean()),
                          base_over_strong=g.p_side.apply(lambda x: (x >= .58).mean())))
    M = R[(R.side == "O") & R.p_mkt.notna()]; g = M.groupby(["d", "app"])
    F = F.join(pd.DataFrame(dict(mkt_over_mean=g.p_mkt.mean() - .5, mkt_far_share=g.p_mkt.apply(lambda x: ((x - .5).abs() > .04).mean()))), how="outer")
    reg = R[R.ltype == "regular"].drop_duplicates(["d", "app", "nk", "prop"])
    j = reg[reg.app == "prizepicks"].merge(reg[reg.app == "underdog"], on=["d", "nk", "prop"], suffixes=("_p", "_u"))
    j["df"] = (j.line_p - j.line_u).abs()
    j["ne"] = (j.df > .01).astype(float); j["rel"] = j.df / j.line_u.clip(lower=1)
    x = j.groupby("d").agg(xa_line_differs=("ne", "mean"), xa_line_rel_gap=("rel", "mean"), xa_overlap=("ne", "size"))
    x["xa_overlap"] = x.xa_overlap / reg[reg.app == "prizepicks"].groupby("d").size().reindex(x.index)
    return F.reset_index(), x

def relativise(X, seas, hist):
    """features whose level is mostly a season effect are replaced by (value - median of the previous 20 board days); else dropped."""
    def eta(v):
        m = np.isfinite(v) & hist
        if m.sum() < 100 or np.nanstd(v[m]) < 1e-9: return 1.0
        x, s = v[m], seas[m]
        return sum((s == k).sum() * (x[s == k].mean() - x.mean()) ** 2 for k in np.unique(s)) / ((x - x.mean()) ** 2).sum()
    out, notes = {}, {}
    for c in X.columns:
        v = X[c]
        if eta(v.values) <= .10: out[c] = v; notes[c] = "raw"; continue
        r = v - v.shift(1).rolling(20, min_periods=8).median()
        if eta(r.values) <= .10: out[c + "_rel"] = r; notes[c] = "rel20"
        else: notes[c] = "dropped(season-bound)"
    return pd.DataFrame(out, index=X.index), notes

def kmeans(Z, k, rng, n_init=4, it=40):
    best = None
    for _ in range(n_init):
        c = Z[rng.integers(len(Z))][None]
        for _ in range(1, k):
            d2 = ((Z[:, None] - c[None]) ** 2).sum(2).min(1); c = np.vstack([c, Z[rng.choice(len(Z), p=d2 / d2.sum())]])
        for _ in range(it):
            lab = ((Z ** 2).sum(1)[:, None] - 2 * Z @ c.T + (c ** 2).sum(1)).argmin(1)
            new = np.array([Z[lab == j].mean(0) if (lab == j).any() else c[j] for j in range(k)])
            if np.allclose(new, c): break
            c = new
        sse = ((Z - c[lab]) ** 2).sum()
        if best is None or sse < best[0]: best = (sse, c, lab)
    c = best[1]
    return lambda A: ((A ** 2).sum(1)[:, None] - 2 * A @ c.T + (c ** 2).sum(1)).argmin(1)
def gmm(Z, k, rng, it=40):
    a = kmeans(Z, k, rng, 2)(Z); R = np.eye(k)[a]
    for _ in range(it):
        nk = R.sum(0) + 1e-6; mu = R.T @ Z / nk[:, None]; var = np.maximum(R.T @ (Z ** 2) / nk[:, None] - mu ** 2, .1); w = nk / nk.sum()
        def lp(A): return np.log(w) - .5 * (((A[:, None] - mu[None]) ** 2 / var[None]).sum(2) + np.log(var).sum(1))
        l = lp(Z); l -= l.max(1, keepdims=True); R = np.exp(l); R /= R.sum(1, keepdims=True)
    return lambda A: lp(A).argmax(1)
def ward(Z, k, rng):
    lab = fcluster(linkage(Z, "ward"), k, criterion="maxclust") - 1
    c = np.array([Z[lab == j].mean(0) if (lab == j).any() else Z.mean(0) + 1e3 for j in range(k)])
    return lambda A: ((A ** 2).sum(1)[:, None] - 2 * A @ c.T + (c ** 2).sum(1)).argmin(1)
METHODS = dict(kmeans=kmeans, gmm=gmm, ward=ward)

def ari(a, b):
    n = len(a); t = np.zeros((a.max() + 1, b.max() + 1)); np.add.at(t, (a, b), 1)
    c2 = lambda x: (x * (x - 1) / 2).sum()
    s, sa, sb = c2(t), c2(t.sum(1)), c2(t.sum(0)); e = sa * sb / (n * (n - 1) / 2); m = (sa + sb) / 2
    return float((s - e) / (m - e)) if m != e else 0.0

def stability(Z, seas, k, meth, rng, B):
    base = METHODS[meth](Z, k, rng)(Z); n = len(Z); bs = []
    for _ in range(B):          # moving-block bootstrap (5-day blocks): slates come in runs
        st = rng.integers(0, n - 5, n // 5 + 1); ix = (st[:, None] + np.arange(5)).ravel()[:n]
        bs.append(ari(base, METHODS[meth](Z[ix], k, rng)(Z)))
    cs = ari(METHODS[meth](Z[seas == "2024-25"], k, rng)(Z), METHODS[meth](Z[seas == "2025-26"], k, rng)(Z))
    return base, float(np.mean(bs)), float(cs)

def present_ok(lab, seas, k):
    return all(((lab == j) & (seas == s)).sum() >= 15 for j in range(k) for s in ("2024-25", "2025-26"))

def choose(Z, seas, rng, B):
    tab = []
    for meth in METHODS:
        for k in range(3, 13):
            lab, b, cs = stability(Z, seas, k, meth, rng, B)
            tab.append(dict(method=meth, k=k, boot=b, cross=cs, score=(b + cs) / 2, ok=present_ok(lab, seas, k), lab=lab))
    ok = [t for t in tab if t["ok"]] or tab
    return max(ok, key=lambda t: t["score"]), tab

def tree(X, y, k, depth=0, maxd=3, minleaf=25):
    cnt = np.bincount(y, minlength=k); node = dict(cls=int(cnt.argmax()), n=int(len(y)), purity=float(cnt.max() / len(y)))
    if depth >= maxd or node["purity"] > .93 or len(y) < 2 * minleaf: return node
    best = None
    for j in range(X.shape[1]):
        o = np.argsort(X[:, j], kind="stable"); x = X[o, j]; c = np.cumsum(np.eye(k)[y[o]], 0); n = len(y)
        nl = np.arange(1, n + 1); gl = nl - (c ** 2).sum(1) / nl
        r = c[-1] - c; nr = n - nl; gr = nr - (r ** 2).sum(1) / np.maximum(nr, 1)
        g = gl + gr; valid = (nl >= minleaf) & (nr >= minleaf) & np.r_[x[1:] > x[:-1], False]
        if valid.any():
            i = np.flatnonzero(valid)[g[valid].argmin()]
            if best is None or g[i] < best[0]: best = (g[i], j, (x[i] + x[i + 1]) / 2)
    if best is None: return node
    _, j, th = best; m = X[:, j] <= th
    node.update(feat=int(j), thr=float(th), lo=tree(X[m], y[m], k, depth + 1, maxd, minleaf), hi=tree(X[~m], y[~m], k, depth + 1, maxd, minleaf))
    return node

def walk(node, names, path, leaves):
    if "feat" not in node: leaves.append((node["cls"], path, node["n"], node["purity"])); return
    f = names[node["feat"]]
    walk(node["lo"], names, path + [(f, "<=", node["thr"])], leaves); walk(node["hi"], names, path + [(f, ">", node["thr"])], leaves)

def build_scope(scope, X, seas_all, hist):
    rng = np.random.default_rng(7)
    Xr, notes = relativise(X, seas_all, hist)
    Xr = Xr.loc[:, Xr[hist].notna().mean() > .9]
    cols = list(Xr.columns)
    cc = Xr[hist].corr().abs()
    for i, c in enumerate(list(cols)):
        if c in cols and any(cc.loc[c, o] > .9 for o in cols[:cols.index(c)]): cols.remove(c)
    cols = [c for c in cols if Xr[hist][c].std() > 1e-9]
    hidx = np.flatnonzero(hist & Xr[cols].notna().all(1).values); seas = seas_all[hidx]
    def zmat(cs):
        A = Xr[cs].values[hidx]; med = np.median(A, 0); sd = np.maximum(A.std(0), 1e-9); return np.clip((A - med) / sd, -3, 3)
    passes = []; dropped = []
    while True:                                   # pruning passes
        Z = zmat(cols); best, tab = choose(Z, seas, rng, 12)
        passes.append(dict(n_feat=len(cols), method=best["method"], k=best["k"], boot=round(best["boot"], 3), cross=round(best["cross"], 3)))
        log(scope, "pass", len(passes), passes[-1])
        if len(cols) <= 10 or len(passes) >= 14: break
        gains = []
        for c in cols:
            Z1 = zmat([x for x in cols if x != c]); _, b, cs = stability(Z1, seas, best["k"], best["method"], np.random.default_rng(11), 8)
            gains.append(((b + cs) / 2, c))
        ref = stability(Z, seas, best["k"], best["method"], np.random.default_rng(11), 8); ref = (ref[1] + ref[2]) / 2
        gains.sort(reverse=True)
        drop = [c for g, c in gains if g > ref + .02][:3]
        if not drop: break
        cols = [c for c in cols if c not in drop]; dropped += drop
    Z = zmat(cols)
    Zs = np.column_stack([rng.permutation(Z[:, j]) for j in range(Z.shape[1])])
    _, nb, ncs = stability(Zs, seas, best["k"], best["method"], rng, 20)       # shuffled-feature null
    meth, k, ref_lab = best["method"], best["k"], best["lab"]
    clean, runs, chk = 0, 0, []
    while clean < 10 and runs < 30:               # consecutive clean passes: same partition from a new seed
        lab = METHODS[meth](Z, k, np.random.default_rng(100 + runs))(Z); a = ari(ref_lab, lab); runs += 1; chk.append(round(a, 3))
        clean = clean + 1 if a >= .9 else 0
    lab = ref_lab
    X_raw = Xr[cols].values[hidx]
    root = tree(X_raw, lab, k)
    leaves = []; walk(root, cols, [], leaves)
    names = {}
    zm = pd.DataFrame(Z, columns=cols)
    for j in sorted(set(c for c, *_ in leaves)):
        m = zm[lab == j].mean(); top = m.abs().sort_values(ascending=False).index[:3]
        names[j] = f"{scope[:2].upper()}{j + 1}: " + ", ".join(("high " if m[t] > 0 else "low ") + t for t in top)
    A = Xr[cols]
    assign = np.full(len(Xr), "unclassified", dtype=object); cl = np.full(len(Xr), -1)
    for i in range(len(Xr)):
        node = root
        while "feat" in node:
            v = A.values[i, node["feat"]]
            if not np.isfinite(v): node = None; break
            node = node["lo"] if v <= node["thr"] else node["hi"]
        if node: assign[i] = names[node["cls"]]; cl[i] = node["cls"]
    fid = float(np.mean(cl[hidx] == lab))
    prof = []
    for j in names:
        rules = [" & ".join(f"{f} {op} {th:.4g}" for f, op, th in p) for c, p, n, pu in leaves if c == j]
        per = {s: int(((cl == j) & (seas_all == s)).sum()) for s in ("2024-25", "2025-26", "2026-27")}
        # per-profile bootstrap stability (Jaccard, Hennig)
        jac = []
        for b in range(30):
            st = rng.integers(0, len(Z) - 5, len(Z) // 5 + 1); ix = (st[:, None] + np.arange(5)).ravel()[:len(Z)]
            l2 = METHODS[meth](Z[ix], k, rng)(Z)
            jac.append(max(((lab == j) & (l2 == h)).sum() / max(((lab == j) | (l2 == h)).sum(), 1) for h in range(k)))
        prof.append(dict(name=names[j], rules=rules, days=per, jaccard=round(float(np.mean(jac)), 3),
                         centre={c: round(float(zm[lab == j][c].mean()), 2) for c in cols}))
    info = dict(scope=scope, method=meth, k=k, boot_ari=round(best["boot"], 3), cross_season_ari=round(best["cross"], 3), null_boot_ari=round(nb, 3),
                null_cross_ari=round(ncs, 3), passes=passes, dropped_by_pruning=dropped, features=cols, feature_notes=notes, clean_pass_runs=chk,
                clean_consecutive=clean, rule_fidelity=round(fid, 3), n_profiles_in_rules=len(names), n_hist_days=int(len(hidx)),
                table=[{x: (round(t[x], 3) if isinstance(t[x], float) else t[x]) for x in ("method", "k", "boot", "cross", "ok")} for t in tab], profiles=prof)
    return info, assign, cl, A

def step1():
    F, cal = slate_features(); log("slate days", len(F))
    Cm = composition(); log("composition", len(Cm))
    L = baseline_legs()
    G, xa = board_gaps(L)
    Cm = Cm.merge(G, on=["d", "app"], how="left")
    out, rows = [], []
    for scope in ("day", "prizepicks", "underdog"):   # betr has one history season: it cannot meet the two-season rule
        if scope == "day":
            p = Cm[Cm.app == "prizepicks"].set_index("d").drop(columns="app"); u = Cm[Cm.app == "underdog"].set_index("d").drop(columns="app")
            keep = ["players_per_game", "props_per_player", "ladder", "sh_pts", "sh_combo", "sh_def", "sh_oth", "sh_priced", "sh_moreonly", "top10_conc",
                    "base_over_mean", "base_sd", "base_under_strong", "mkt_over_mean", "mkt_far_share"]
            X = F.join(p[keep + ["sh_gob", "sh_dem", "n_players"]].add_prefix("pp_")).join(u[keep + ["sh_modl"]].add_prefix("ud_")).join(xa)
            X = X[p.reindex(X.index).n_legs.notna()]
        else:
            p = Cm[Cm.app == scope].set_index("d").drop(columns=["app", "n_legs"])
            X = F.join(p, how="inner")
        X = X.sort_index(); d = X.index.values.astype(str); seas = season(d); hist = seas != "2026-27"
        info, assign, cl, A = build_scope(scope, X, seas, hist)
        out.append(info)
        for i, day in enumerate(d):
            c = cal.loc[day] if day in cal.index else None
            flags = []
            md = day[5:]
            if c is not None and c.ow: flags.append("opening")
            if c is not None and c.po: flags.append("playoffs")
            if c is not None and c.pa and not c.po: flags.append("post_allstar")
            if "12-23" <= md <= "12-26": flags.append("christmas")
            if "03-22" <= md <= "04-15": flags.append("late_season")
            n = X.g_n.iloc[i]
            if n <= 4: flags.append("small_slate")
            if n >= 10: flags.append("big_slate")
            if X.g_blowout_share.iloc[i] >= .4: flags.append("blowout_heavy")
            if X.g_out_per_team.iloc[i] >= np.nanquantile(F.g_out_per_team, .8): flags.append("many_out")
            if X.g_b2b_share.iloc[i] >= .3: flags.append("many_b2b")
            rows.append((day, scope, str(seas[i]), assign[i], int(cl[i]), ",".join(flags),
                         json.dumps({k: round(float(v), 4) for k, v in A.iloc[i].items() if np.isfinite(v)})))
    put("x2_boardprof_days", "game_date date, scope text, season text, profile text, cluster int, flags text, features jsonb", rows)
    put("x2_boardprof_def", "scope text, data jsonb", [(o["scope"], json.dumps(o, default=str)) for o in out])
    for o in out:
        print("DEF", json.dumps({k: o[k] for k in ("scope", "method", "k", "boot_ari", "cross_season_ari", "null_boot_ari", "null_cross_ari", "rule_fidelity", "clean_consecutive", "n_hist_days", "features", "dropped_by_pruning")}))
        print("PASSES", o["scope"], json.dumps(o["passes"]), "checks", o["clean_pass_runs"])
        for p in o["profiles"]: print("PROFILE", o["scope"], p["name"], "|", p["days"], "| jac", p["jaccard"], "| RULES:", " OR ".join(p["rules"]))
    menu(L)

# ---------------------------------------------------------------- the pick menu (still no outcomes)
FAMS = ("ALL", "pts", "reb", "ast", "thr", "combo", "def")
def menu(L):
    L = L[L.ltype.isin(["regular", "higher", "lower"]) & L.hp_ok & np.isfinite(L.be) & L.p_side.notna()].copy()
    L["fam"] = L.prop.map(FAMMAP).fillna("oth"); L["ev"] = L.p_side / L.be
    frames = []
    def take(S, sel, key, N=40):
        S = S.sort_values(["d", key, "nk", "line"], ascending=[True, False, True, True], kind="stable").drop_duplicates(["d", "nk"])
        S = S.assign(rk=S.groupby("d").cumcount() + 1); S = S[S.rk <= N]
        frames.append(S[["d", "app", "nk", "prop", "line", "side", "rk", "be"]].assign(sel=sel))
    for app in ("prizepicks", "underdog", "betr"):
        A = L[L.app == app]
        if app != "prizepicks": A = A[A.ltype == "regular"]           # frozen definition for Underdog/Betr: regular lines
        for side in "UO":
            for fam in FAMS:
                S = A[A.side == side]
                if fam != "ALL": S = S[S.fam == fam]
                take(S, f"{app}|{side}|{fam}", "p_side", 40 if fam == "ALL" else 10)
    take(L[(L.side == "U") & (L.fam == "def") & (L.ltype == "regular")], "pooled|U|def", "ev", 10)
    M = pd.concat(frames, ignore_index=True)
    put("x2_boardprof_picks", "game_date date, app text, name_key text, prop text, line real, side text, rk smallint, be real, sel text",
        M[["d", "app", "nk", "prop", "line", "side", "rk", "be", "sel"]].astype(object).itertuples(index=False, name=None))
    log("menu picks", len(M))

# ====================================================================== STEP 2
FROZEN = dict(pp10=("prizepicks|U|ALL", 10), pp20=("prizepicks|U|ALL", 20), betr5=("betr|U|ALL", 5), ud15=("underdog|U|ALL", 15), def10=("pooled|U|def", 10))
SCOPES = dict(pp10=("day", "prizepicks"), pp20=("day", "prizepicks"), betr5=("day",), ud15=("day", "underdog"), def10=("day",))
def picks_with_outcomes(lo, hi):
    M = q(f"SELECT game_date d, app, name_key nk, prop, line, side, rk, be, sel FROM nba_research.x2_boardprof_picks WHERE game_date BETWEEN '{lo}' AND '{hi}'")
    W = q("SELECT game_date d, app, name_key nk, prop, line, side, max(won) won FROM nba_research.x2_legs "
          f"WHERE game_date BETWEEN '{lo}' AND '{hi}' AND playable AND line_type IN {REG} AND app IN {APPS} GROUP BY 1,2,3,4,5,6")
    for t in (M, W): t["line"] = t.line.astype(float).round(2)
    M = M.merge(W, on=["d", "app", "nk", "prop", "line", "side"], how="left")
    M["ret"] = M.won / M.be - 1
    return M

def labels(scope, lo, hi):
    D = q(f"SELECT game_date d, profile, flags FROM nba_research.x2_boardprof_days WHERE scope='{scope}' AND game_date BETWEEN '{lo}' AND '{hi}' ORDER BY 1")
    D["flags"] = D["flags"].fillna("")
    return D

def perm(lab, s, c, B=4000):
    """days ordered in time; lab int per day; s sum of returns, c count. between-profile statistic and per-profile (in minus out)."""
    K = lab.max() + 1; n = len(lab)
    def stats(L):                                      # L: (reps, n)
        S = np.stack([(L == j) @ s for j in range(K)], 1); Cn = np.stack([(L == j) @ c for j in range(K)], 1)
        tot = s.sum() / c.sum()
        mean = S / np.maximum(Cn, 1); out = (s.sum() - S) / np.maximum(c.sum() - Cn, 1)
        return (Cn * (mean - tot) ** 2).sum(1), np.where(Cn > 0, mean - out, 0)
    obs_b, obs_d = stats(lab[None])
    sh = np.array([RNG.permutation(lab) for _ in range(B)]); pb, pd_ = stats(sh)
    rot = np.array([np.roll(lab, i) for i in range(5, n - 5)]); rb, rd = stats(rot)    # circular shift keeps the runs of slates
    pv = lambda null, obs: (1 + (null >= obs - 1e-12).sum(0)) / (len(null) + 1)
    return float(pv(pb, obs_b[0])), float(pv(rb, obs_b[0])), pv(np.abs(pd_), np.abs(obs_d[0])), pv(np.abs(rd), np.abs(obs_d[0])), obs_d[0]

def boot_ci(s, c, B=4000):
    if len(s) < 5: return (np.nan, np.nan)
    ix = RNG.integers(0, len(s), (B, len(s))); v = s[ix].sum(1) / np.maximum(c[ix].sum(1), 1)
    return (float(np.quantile(v, .025)), float(np.quantile(v, .975)))

def analyse(D, day, emit, tag):
    """D: labels frame; day: frame d,sum,size,hits (one row per date). emits overall permutation p and per profile rows, and flag rows."""
    J = D.merge(day, on="d").sort_values("d").reset_index(drop=True)
    if len(J) < 30: return
    names, lab = np.unique(J.profile.values.astype(str), return_inverse=True)
    s, c, h = J["sum"].values.astype(float), J["size"].values.astype(float), J.hits.values.astype(float)
    p_sh, p_rot, pps, ppr, diff = perm(lab, s, c)
    emit("overall", days=len(J), legs=int(c.sum()), hit=h.sum() / c.sum(), roi=s.sum() / c.sum(), p_shuffle=p_sh, p_shift=p_rot, profiles=len(names), **tag)
    for j, nm in enumerate(names):
        m = lab == j; lo, hi = boot_ci(s[m], c[m])
        emit("profile", profile=nm, days=int(m.sum()), legs=int(c[m].sum()), hit=h[m].sum() / max(c[m].sum(), 1), roi=s[m].sum() / max(c[m].sum(), 1),
             lo95=lo, hi95=hi, minus_rest=diff[j], p_shuffle=pps[j], p_shift=ppr[j], **tag)
    fl = J["flags"].str.split(",")
    for f in ("opening", "christmas", "post_allstar", "late_season", "playoffs", "small_slate", "big_slate", "blowout_heavy", "many_out", "many_b2b"):
        m = fl.apply(lambda x: f in x).values
        if m.sum() < 8 or m.sum() > len(J) - 8: continue
        _, _, a, b, d2 = perm(m.astype(int), s, c, 2000); lo, hi = boot_ci(s[m], c[m])
        emit("flag", profile=f, days=int(m.sum()), legs=int(c[m].sum()), hit=h[m].sum() / max(c[m].sum(), 1), roi=s[m].sum() / max(c[m].sum(), 1),
             lo95=lo, hi95=hi, minus_rest=d2[1], p_shuffle=a[1], p_shift=b[1], **tag)

def day_table(M):
    G = M[M.won.notna()]
    return G.groupby("d").agg(sum=("ret", "sum"), size=("ret", "size"), hits=("won", "sum")).reset_index()

def emitter(stage, OUT):
    def clean(v):
        if isinstance(v, np.generic): v = v.item()
        if isinstance(v, float): return None if v != v else round(v, 4)
        return v
    def emit(sec, **r): OUT.append((stage, sec, len(OUT), json.dumps({k: clean(v) for k, v in r.items()}, default=str)))
    return emit

def save_out(stage, OUT):
    put("x2_boardprof_out", "stage text, section text, row_no int, data jsonb", OUT, where=f"stage='{stage}'")
    log("saved", stage, len(OUT))

def population(lo, hi):
    P = q(f"SELECT game_date d, app, side, {FAMSQL} fam, sum(won) hits, count(won) n FROM nba_research.x2_legs "
          f"WHERE game_date BETWEEN '{lo}' AND '{hi}' AND playable AND line_type IN {REG} AND app IN {APPS} AND won IS NOT NULL GROUP BY 1,2,3,4")
    return P

def step2(stage, lo, hi):
    OUT = []; emit = emitter(stage, OUT)
    M = picks_with_outcomes(lo, hi); LAB = {s: labels(s, lo, hi) for s in ("day", "prizepicks", "underdog")}
    log(stage, "picks", len(M), "graded", int(M.won.notna().sum()))
    # (b) frozen selections
    for nm, (sel, N) in FROZEN.items():
        day = day_table(M[(M.sel == sel) & (M.rk <= N)])
        for sc in SCOPES[nm]: analyse(LAB[sc], day, emit, dict(what="sel", name=nm, scope=sc))
    log("frozen done")
    # (a) population hit rates (roi column = hit - .5)
    P = population(lo, hi)
    for app in ("prizepicks", "underdog", "betr"):
        for side in "UO":
            for fam in ("ALL", "pts", "reb", "ast", "thr", "combo", "def"):
                x = P[(P.app == app) & (P.side == side)]
                if fam != "ALL": x = x[x.fam == fam]
                g = x.groupby("d")[["hits", "n"]].sum().reset_index()
                day = pd.DataFrame(dict(d=g.d, sum=g.hits - .5 * g.n, size=g.n, hits=g.hits))
                for sc in (("day",) if app == "betr" else ("day", app)): analyse(LAB[sc], day, emit, dict(what="pop", name=f"{app}|{side}|{fam}", scope=sc))
    log("population done")
    # (c) alternative selections inside profiles
    alts = [(s, N) for s in sorted(M.sel.unique()) for N in ((5, 10, 20, 40) if s.endswith("ALL") else (5, 10))]
    for sel, N in alts:
        day = day_table(M[(M.sel == sel) & (M.rk <= N)])
        app = sel.split("|")[0]
        for sc in (("day",) if app in ("pooled", "betr") else ("day", app)):
            J = LAB[sc].merge(day, on="d")
            for prof, g in J.groupby("profile"):
                c = g["size"].sum()
                if c < 30: continue
                emit("alt", scope=sc, profile=prof, sel=sel, N=N, days=len(g), legs=int(c), roi=g["sum"].sum() / c, hit=g.hits.sum() / c)
            fl = J["flags"].str.split(",")
            for f in ("christmas", "post_allstar", "late_season", "playoffs", "small_slate", "big_slate", "blowout_heavy", "many_out", "many_b2b", "opening"):
                g = J[fl.apply(lambda x: f in x)]; c = g["size"].sum()
                if c >= 30: emit("alt", scope=sc, profile="flag:" + f, sel=sel, N=N, days=len(g), legs=int(c), roi=g["sum"].sum() / c, hit=g.hits.sum() / c)
            c = J["size"].sum()
            emit("alt", scope=sc, profile="*ALL*", sel=sel, N=N, days=len(J), legs=int(c), roi=J["sum"].sum() / max(c, 1), hit=J.hits.sum() / max(c, 1))
    log("alternatives done")
    save_out(stage, OUT)

# pre-registered rules: (id, scope, profile-or-flag, base selection (sel, N), action: None = skip the day | (sel, N) = play instead). Filled and committed before STAGE=final.
UD15, PP10, PP20, DEF10 = ("underdog|U|ALL", 15), ("prizepicks|U|ALL", 10), ("prizepicks|U|ALL", 20), ("pooled|U|def", 10)
PREREG = [("R1", "day", "flag:blowout_heavy", UD15, ("underdog|U|ALL", 10)),
          ("R2", "day", "flag:many_out", UD15, ("underdog|U|reb", 10)),
          ("R3", "day", "flag:blowout_heavy", PP20, PP10),
          ("R4", "day", "flag:big_slate", UD15, ("underdog|O|ALL", 5)),
          ("R5", "day", "DA3", DEF10, ("pooled|U|def", 5)),
          ("R6", "day", "DA3", UD15, ("underdog|U|combo", 10)),
          ("R7", "day", "flag:many_out", DEF10, None),
          ("R8", "day", "flag:many_out", UD15, ("underdog|U|ALL", 5))]
def final():
    lo, hi = "2026-07-01", "2026-12-31"
    OUT = []; emit = emitter("final", OUT)
    M = picks_with_outcomes(lo, hi)
    def pick(sel, N): return day_table(M[(M.sel == sel) & (M.rk <= N)])
    for rid, scope, prof, base, act in PREREG:
        D = labels(scope, lo, hi)
        m = D["flags"].str.split(",").apply(lambda x: prof[5:] in x) if prof.startswith("flag:") else D.profile.str.startswith(prof + ":")
        on = set(D.d[m])
        B = pick(*base); R = B.copy()
        R = R[~R.d.isin(on)] if act is None else pd.concat([R[~R.d.isin(on)], pick(*act)[lambda x: x.d.isin(on)]])
        J = B[["d", "sum", "size"]].merge(R[["d", "sum", "size"]], on="d", how="left", suffixes=("_b", "_r")).fillna(0)
        ix = RNG.integers(0, len(J), (4000, len(J)))
        v = J.sum_r.values[ix].sum(1) / np.maximum(J.size_r.values[ix].sum(1), 1) - J.sum_b.values[ix].sum(1) / np.maximum(J.size_b.values[ix].sum(1), 1)
        roi = lambda T: T["sum"].sum() / max(T["size"].sum(), 1)
        inb = B[B.d.isin(on)]; ina = R[R.d.isin(on)]
        emit("rule", id=rid, scope=scope, profile=prof, base=list(base), action="skip" if act is None else list(act), days_total=len(B), days_in_profile=len(inb),
             base_roi=roi(B), rule_roi=roi(R), diff=roi(R) - roi(B), lo95=np.quantile(v, .025), hi95=np.quantile(v, .975), base_roi_in_profile=roi(inb),
             action_roi_in_profile=None if act is None else roi(ina), legs_in=int(inb["size"].sum()), hit_in=inb.hits.sum() / max(inb["size"].sum(), 1))
    for nm, (sel, N) in FROZEN.items():                      # descriptive: every profile on 2026-27
        day = pick(sel, N)
        for sc in SCOPES[nm]: analyse(labels(sc, lo, hi), day, emit, dict(what="sel", name=nm, scope=sc))
    for o in OUT:
        if o[1] == "rule": print("RULE", o[3])
    save_out("final", OUT)

if __name__ == "__main__":
    signal.alarm(int(os.environ.get("MAX_MIN", "22")) * 60)
    if STAGE == "profiles": step1()
    elif STAGE == "devval":
        step2("dev", "2024-10-01", "2026-01-31"); step2("val", "2026-02-01", "2026-06-30")
    else: final()
    log("done")
