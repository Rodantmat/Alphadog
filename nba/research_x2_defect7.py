#!/usr/bin/env python3
"""X2 DEFECT7: reach of two data defects (line -1 double_double; discounted PrizePicks lines stored as regular) on the election
candidates. Same pools (nba_research.x2_port2_legs / x2_fs_picks), slip builder, settlement and metrics as research_x2_risk7.
Variants: stored (= risk7), rebuilt (pool ranking re-run, no filter: verification), fix (defect legs removed, pool refilled),
broad (upper bound: also every PrizePicks / Underdog / Betr regular line >= 1.5 from the other apps' median).
Writes only nba_research.x2_defect7_out. Doc: nba/research/X2_DEFECT7_R1.md."""
import json, os, sys
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_port2 as P2
import research_x2_risk7 as R7
import research_x2_final as F

OUT_T = "nba_research.x2_defect7_out"
log = R7.log


def emit(section, **r):
    R7.emit(section, **r)


def refs(conn):
    """per posted line: other apps' median regular line and the PrizePicks probability of Over at that line."""
    C = F.q(conn, "SELECT game_date::text d, name_key nk, prop, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) cons FROM nba_research.x2_legs "
                  "WHERE app NOT IN ('prizepicks','pick6') AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE "
                  "AND coalesce(special,0)=0 AND line>0 GROUP BY 1,2,3")
    M = F.q(conn, "SELECT game_date::text d, name_key nk, prop, line::float8 line, max(CASE WHEN side='O' THEN p_mkt ELSE 1-p_mkt END) po "
                  "FROM nba_research.x2_legs WHERE app='prizepicks' AND line_type='regular' AND is_alt IS NOT TRUE AND p_mkt IS NOT NULL GROUP BY 1,2,3,4")
    # PrizePicks: two regular lines of one player-prop-day >= 1.5 apart -> the one nearest the other apps is the real one
    D = F.q(conn, "SELECT DISTINCT game_date::text d, name_key nk, prop, line::float8 line FROM nba_research.x2_legs WHERE app='prizepicks' "
                  "AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE")
    g = D.groupby(["d", "nk", "prop"]).line
    D = D[(g.transform("max") - g.transform("min") >= 1.5)].merge(C, on=["d", "nk", "prop"], how="inner")
    D["dist"] = (D.line - D.cons).abs()
    D["second"] = (D.dist > D.groupby(["d", "nk", "prop"]).dist.transform("min") + 1e-9) & (D.dist > 1.0)
    D = D[D.second][["d", "nk", "prop", "line"]]
    D["second"] = True
    log("refs: consensus", len(C), "pp probabilities", len(M), "pp second lines", len(D))
    return C, M, D


def flag(X, ref):
    """adds neg, disc_p, disc_gap, disc_2nd, fix, broad. Only capture-time fields: line, p_mkt, other lines of the same slate."""
    C, M, D = ref
    X = X.copy()
    X["line"] = X.line.astype(float).round(2)
    n = len(X)
    X = X.merge(C, on=["d", "nk", "prop"], how="left").merge(M.assign(line=M.line.round(2)), on=["d", "nk", "prop", "line"], how="left")
    X = X.merge(D.assign(line=D.line.round(2)), on=["d", "nk", "prop", "line"], how="left")
    assert len(X) == n
    pp = X.app == "prizepicks"
    gap = X.line - X.cons
    X["neg"] = X.line < 0
    X["disc_p"] = pp & (X.po >= .62)
    X["disc_gap"] = pp & (gap <= -3)
    X["disc_2nd"] = pp & X.second.eq(True)
    X["fix"] = X.neg | X.disc_p | X.disc_gap | X.disc_2nd
    X["broad"] = X.fix | (X.app.isin(["prizepicks", "underdog", "betr"]) & (gap.abs() >= 1.5))
    return X.drop(columns=["second"])


def load_ranked(conn, hi, ref):
    """research_x2_port2.load_ranked with the defect filter applied BEFORE one-leg-per-player and ranking. -> {variant: pool}."""
    B = F.load_base(conn, f"game_date BETWEEN '2024-10-01' AND '{hi}'")
    PHID = F.phi_defaults(B)
    games = F.q(conn, f"SELECT game_date d, player_id pid, game_id FROM nba_research.x2_base2 WHERE game_date<='{hi}'").drop_duplicates(["d", "pid"])
    games["pid"] = games.pid.astype(float)
    games["d"] = games.d.astype(str).str[:10]
    parts = {v: [] for v in ("rebuilt", "fix", "broad")}
    for m in pd.period_range("2024-10", hi[:7], freq="M"):
        a, b = str(m.start_time.date()), min(str(m.end_time.date()), hi)
        raw = F.q(conn, "SELECT l.game_date d, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult, "
                        "l.mult_src, l.mult_model, l.p_mkt, l.n_books, l.team, l.game_id game_leg, s.status::text status "
                        "FROM nba_research.x2_legs l JOIN nba_research.x2_settle_legs s USING (game_date, app, name_key, prop, line, side) "
                        f"WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.playable IS NOT FALSE AND l.line_type='regular' AND l.is_alt IS NOT TRUE "
                        "AND l.app IN ('prizepicks','underdog','betr') AND l.player_id IS NOT NULL")
        if not len(raw):
            continue
        raw["d"] = raw.d.astype(str).str[:10]
        raw = raw[~((raw.d >= "2026-09-01") & (raw.d < "2026-10-20"))]
        if not len(raw):
            continue
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
        L = F.build(raw, B, PHID)
        L = L[np.isfinite(L.p_adj) & ((L.side == "U") | (L.app == "betr"))].copy()
        L["p"] = np.where(L.side == "O", L.p_adj, 1 - L.p_adj)
        L["d"] = L.d.astype(str).str[:10]
        L = flag(L, ref)
        L = L.sort_values(["d", "app", "side", "p", "nk", "prop", "line"], ascending=[True, True, True, False, True, True, True], kind="stable")
        for v in parts:
            Y = L if v == "rebuilt" else L[~L[v]]
            Y = Y.drop_duplicates(["d", "app", "side", "nk"]).copy()
            Y["rank"] = Y.groupby(["d", "app", "side"]).cumcount() + 1
            parts[v].append(Y[Y["rank"] <= 40][["app", "side", "d", "rank", "nk", "pid", "prop", "line", "mult", "p", "status", "team", "game_leg",
                                                "neg", "disc_p", "disc_gap", "disc_2nd", "fix", "broad"]])
        log("ranked", m)
    out = {}
    for v, p in parts.items():
        X = pd.concat(p, ignore_index=True)
        X["pid"] = X.pid.astype(float)
        X = X.merge(games, on=["d", "pid"], how="left")
        X["game"] = X.game_id.where(X.game_id.notna(), X.game_leg)
        out[v] = P2.norm_game(X.drop(columns=["game_id", "game_leg"]))
    return out


def add_flags(X, fl):
    n = len(X)
    X = X.drop(columns=[c for c in ("pm", "ss", "sp") if c in X]).copy()
    X["line"] = X.line.astype(float).round(2)
    X = X.merge(fl, on=["app", "d", "side", "nk", "prop", "line"], how="left")
    assert len(X) == n
    return X


def day_series(Bt, stake, net, mask):
    X = Bt.daily(stake, net, np.zeros(len(stake), bool))
    return pd.DataFrame(dict(s=X["S"].mean(0)[mask], n=X["N"].mean(0)[mask]), index=Bt.days[mask])


def paired(a, b):
    """ROI(b) - ROI(a) with a day-clustered paired bootstrap."""
    j = a.join(b, how="outer", lsuffix="a", rsuffix="b").fillna(0)
    j = j[(j.sa > 0) | (j.sb > 0)]
    W = P2.BOOT(len(j))
    d = (W @ j.nb.values) / (W @ j.sb.values) - (W @ j.na.values) / (W @ j.sa.values)
    return dict(diff=float(j.nb.sum() / j.sb.sum() - j.na.sum() / j.sa.sum()), dlo=float(np.quantile(d, .025)), dhi=float(np.quantile(d, .975)))


def main():
    conn = F.conn()
    ref = refs(conn)
    L, _ = R7.load(conn, F)
    L["d"] = L.d.astype(str).str[:10]
    fl = F.q(conn, "SELECT app, game_date::text d, side, name_key nk, prop, line::float8 line, bool_or(prediction_market) pm, min(side_status) ss, "
                   "max(special) sp FROM nba_research.x2_legs WHERE game_date>='2026-10-01' AND app IN ('prizepicks','underdog','betr','fliff','sleeper') "
                   "AND line_type='regular' GROUP BY 1,2,3,4,5,6")
    fl["line"] = fl.line.astype(float).round(2)
    bett = L[L.app.isin(["prizepicks", "underdog", "betr"])]
    hi = bett.d.max()
    R = load_ranked(conn, hi, ref)
    stored = flag(L, ref)
    cols = ["app", "side", "d", "rank", "nk", "pid", "prop", "line", "mult", "p", "status", "team", "game", "neg", "disc_p", "disc_gap", "disc_2nd", "fix", "broad"]
    POOLS = {"stored": stored}
    for v in ("rebuilt", "fix", "broad"):
        # Fliff / Sleeper: price-aware picks, the multiplier carries the price. Stored pool kept; only line<0 (none) could apply.
        keep_fs = stored[stored.app.isin(["fliff", "sleeper"]) & (~stored.neg)]
        X = add_flags(R[v], fl)
        POOLS[v] = pd.concat([X, keep_fs], ignore_index=True)

    # ---- pool reach: defect legs by app x side x season at ranks 1-10, and rebuild check
    for v in ("stored", "fix", "broad"):
        X = POOLS[v]
        t = X[X["rank"] <= 10].copy()
        t["season"] = np.where(t.d < "2025-07-01", "24-25", np.where(t.d < "2026-07-01", "25-26", "26-27"))
        for (app, side, se), g in t.groupby(["app", "side", "season"]):
            emit("pool", var=v, app=app, side=side, season=se, legs=len(g), neg=int(g.neg.sum()), disc_p=int(g.disc_p.sum()), disc_gap=int(g.disc_gap.sum()),
                 disc_2nd=int(g.disc_2nd.sum()), fix=int(g.fix.sum()), broad=int(g.broad.sum()))
    s10 = POOLS["stored"]; r10 = POOLS["rebuilt"]
    key = ["app", "side", "d", "nk", "prop", "line"]
    for app in ("prizepicks", "underdog", "betr"):
        a = s10[(s10.app == app) & (s10["rank"] <= 10)][key]
        b = r10[(r10.app == app) & (r10["rank"] <= 10)][key]
        emit("rebuild_check", app=app, stored=len(a), rebuilt=len(b), same=len(a.merge(b, on=key)))
    for app in ("prizepicks", "underdog", "betr"):
        a = POOLS["rebuilt"]; a = a[(a.app == app) & (a["rank"] <= 10)]
        for r in a[a.fix].itertuples():
            emit("removed", app=app, d=r.d, side=r.side, rank=int(r.rank), nk=r.nk, prop=r.prop, line=float(r.line), status=r.status, neg=bool(r.neg),
                 p=bool(r.disc_p), gap=bool(r.disc_gap), second=bool(r.disc_2nd))

    lib = P2.compile_c()
    mk = {}

    def pool_for(v, var):
        if (v, var) not in mk:
            X = POOLS[v]
            V = R7.variants(X)
            mk[(v, var)] = P2.make_pools(V[var][cols])
        return mk[(v, var)]

    jobs = [(n, c, var, std, 99, 10 ** 6, None) for n, c, var, std in R7.SINGLE if not n.startswith("CTL")]
    jobs += [(n, c, "base", False, cc, T, only) for n, c, cc, T, only in R7.COMB if n.startswith(("C ", "E ", "F "))]
    spots = 0
    for name, comps, var, std, c, T, only in jobs:
        base_series = {}
        for v in ("stored", "rebuilt", "fix", "broad"):
            P = pool_for(v, var)
            Bt = R7.Built(P2.Sim(P, lib), P, comps, c, T)
            stake, net, full = Bt.values(std)
            X = Bt.daily(stake, net, full)
            I = Bt.B["I"]
            used = I[I >= 0]
            for per, m in R7.per_masks(Bt.days, only):
                r = R7.summarize(Bt.days, X, m, boot=False)
                if not r:
                    continue
                inm = I[m[Bt.B["day"]] & (Bt.B["gr"] == 0)]
                inm = inm[inm >= 0]
                extra = dict(legs_selected=int(len(inm)), legs_fix=int(P.df.fix.values[inm].astype(bool).sum()), legs_broad=int(P.df.broad.values[inm].astype(bool).sum()))
                se = day_series(Bt, stake, net, m)
                if v == "stored":
                    base_series[per] = se
                else:
                    extra.update(paired(base_series[per], se))
                emit("res", name=name, var=v, period=per, **{k: r[k] for k in ("roi", "lo", "hi", "profit", "staked", "mdd", "l1", "dr_win", "lose_day", "spd", "days")}, **extra)
            if v == "fix" and name in ("PP 4F half refilled", "Betr 4F reduced", "UD 2-pick, no prediction legs, once") and spots < 3:
                # a slip of grouping 0 from a day whose pool the filter changed (else any day)
                A_ = POOLS["rebuilt"]; A_ = A_[(A_["rank"] <= 10) & A_.fix & (A_.app == P.df.app.values[used[0]])]
                cand = np.flatnonzero((Bt.B["gr"] == 0) & np.isin(Bt.days[Bt.B["day"]], A_.d.unique()))
                if not len(cand):
                    cand = np.flatnonzero(Bt.B["gr"] == 0)
                s = cand[len(cand) // 2]
                ix = [i for i in I[s] if i >= 0]
                emit("spot", name=name, stake=float(stake[s]), net=float(net[s]), legs=[[P.df.d[i], P.df.app[i], P.df.nk[i], P.df["prop"][i], float(P.df.line[i]),
                                                                                         "O" if P.A["over"][i] else "U", float(P.df.mult[i]), P.df.status[i]] for i in ix])
                spots += 1
        log("done", name)

    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {OUT_T}")
        cur.execute(f"CREATE TABLE {OUT_T} (id serial, section text, data jsonb)")
        with cur.copy(f"COPY {OUT_T} (section, data) FROM STDIN") as cp:
            for r in R7.ROWS:
                cp.write_row(r)
    if not conn.autocommit:
        conn.commit()
    log("DONE rows", len(R7.ROWS))


if __name__ == "__main__":
    main()
