"""LL0 BASELINE MIX LAYER (FE_BASE_MIX=1). ONE function for live and back data.
apply_ll0(df, conn, gl=None, invert=False): df has columns prop, player_id, game_id, game_date, anchor, proj_min, rate36, p_more (Over probability of the rung; p_less = 1 - p_more).
For each row: month coefficients from nba_score.baseline_mix_coef (kind C weights, kind D weights, kind B beta) of the row's game month; a month without coefficients leaves the row unchanged.
mC, mD = sum_w w * signal * proj_min / 36 (signals 'anchor' = anchor, 'prod' = rate36, others = as-of rolling per-36 rates from nba_stats.player_game_log, shift(1) semantics: only games strictly before the row's game).
x = (mC - mD) / sqrt(max(mD, 0.05) + 0.5);  p' = sigmoid(logit(p_more) + beta * x).  invert=True undoes it exactly (p = sigmoid(logit(p') - beta*x)).
A target game that is not in the log yet (live slate) gets a dummy row appended, so its signals are the state after the last logged game - identical to what the same row gets once the game is in the log."""
import numpy as np, pandas as pd

COL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "blocks": "blk", "steals": "stl", "turnovers": "tov", "fga": "fga",
       "fg3a": "fg3a", "ftm": "ftm", "personal_fouls": "pf", "fgm": "fgm", "fta": "fta", "oreb": "oreb", "dreb": "dreb"}
# COMPOSITES: stat = sum of component game-log stats; proj_min = mean of the component rows' proj_min, rate36 = sum of mult * component rate36 (component rows come from ctx or df)
COMP = {
    "pra": ([("points", 1.0), ("rebounds", 1.0), ("assists", 1.0)], lambda g: g["pts"] + g["reb"] + g["ast"]),
    "pts_reb": ([("points", 1.0), ("rebounds", 1.0)], lambda g: g["pts"] + g["reb"]),
    "pts_ast": ([("points", 1.0), ("assists", 1.0)], lambda g: g["pts"] + g["ast"]),
    "reb_ast": ([("rebounds", 1.0), ("assists", 1.0)], lambda g: g["reb"] + g["ast"]),
    "stocks": ([("steals", 1.0), ("blocks", 1.0)], lambda g: g["stl"] + g["blk"]),
    "fantasy_score": ([("points", 1.0), ("rebounds", 1.2), ("assists", 1.5), ("steals", 3.0), ("blocks", 3.0), ("turnovers", -1.0)],
                      lambda g: g["pts"] + 1.2 * g["reb"] + 1.5 * g["ast"] + 3.0 * g["stl"] + 3.0 * g["blk"] - g["tov"]),
}
GL_SQL = ("select nba_player_id::text pid, game_id::text gid, season, game_date::date gd, \"min\"::float mn, pts,reb,ast,fg3m,fg3a,blk,stl,tov,fga,fgm,ftm,fta,oreb,dreb,pf "
          "from nba_stats.player_game_log where season>='2023-24' and \"min\">0")


def load_log(conn):
    gl = pd.read_sql(GL_SQL, conn); gl["gd"] = pd.to_datetime(gl["gd"])
    return gl.sort_values(["pid", "gd", "gid"]).reset_index(drop=True)


def signals(gl, stat):
    per36 = gl[stat] / gl["mn"] * 36.0
    df = pd.DataFrame({"pid": gl["pid"], "gid": gl["gid"]})
    st = gl[stat]; mn = gl["mn"]
    for n in (5, 10, 20, 40, 60):
        sm = st.groupby(gl["pid"]).transform(lambda s: s.shift(1).rolling(n, min_periods=3).sum())
        mm = mn.groupby(gl["pid"]).transform(lambda s: s.shift(1).rolling(n, min_periods=3).sum())
        df["l%d" % n] = sm / mm * 36.0
    for a in (0.04, 0.08, 0.16, 0.30):
        df["e%02d" % int(a * 100)] = per36.groupby(gl["pid"]).transform(lambda s: s.shift(1).ewm(alpha=a, adjust=False, min_periods=3).mean())
    sm = st.groupby([gl["pid"], gl["season"]]).transform(lambda s: s.shift(1).expanding(min_periods=3).sum())
    mm = mn.groupby([gl["pid"], gl["season"]]).transform(lambda s: s.shift(1).expanding(min_periods=3).sum())
    df["std"] = sm / mm * 36.0
    return df


def _season_of(d):
    y = d.year if d.month >= 10 else d.year - 1
    return "%d-%s" % (y, str(y + 1)[-2:])


def load_coef(conn, props):
    c = pd.read_sql("select prop, mo::date mo, kind, signal, w from nba_score.baseline_mix_coef where prop = any(%s)", conn, params=(list(props),))
    c["mo"] = pd.to_datetime(c["mo"]).dt.strftime("%Y-%m")
    return c


def apply_ll0(df, conn, gl=None, invert=False, ctx=None):
    """returns a copy of df with p_more replaced (p_less is the caller's 1 - p_more). Adds columns ll0_x, ll0_beta for audit."""
    out = df.copy(); out["ll0_x"] = np.nan; out["ll0_beta"] = np.nan
    if gl is None: gl = load_log(conn)
    out["_mo"] = pd.to_datetime(out["game_date"]).dt.strftime("%Y-%m")
    props = [p for p in out["prop"].unique() if p in COL or p in COMP]
    ctxdf = ctx if ctx is not None else df   # component rows (prop, player_id, game_id, proj_min, rate36) for the composites
    coef = load_coef(conn, props)
    for prop in props:
        sel = out["prop"] == prop; d = out[sel]
        cp = coef[coef["prop"] == prop]
        if cp.empty or d.empty: continue
        # dummy rows for games not in the log yet (live slate): state after the last logged game
        # signals of every LOGGED game (state before it) + one terminal row per player (state after his last logged game, gd = 2100-01-01).
        # A target game that is in the log uses its own row; a target game that is NOT in the log (live slate, or a DNP / min=0 game in back data) uses the
        # first logged game strictly after its date (its state = after the last game before the target date) or the terminal row: same rule live and back.
        term = gl.groupby("pid", as_index=False).tail(1).copy()
        term["gid"] = "__terminal__"; term["gd"] = pd.Timestamp("2100-01-01"); term["mn"] = np.nan
        for c in ["pts", "reb", "ast", "fg3m", "fg3a", "blk", "stl", "tov", "fga", "fgm", "ftm", "fta", "oreb", "dreb", "pf"]: term[c] = np.nan
        g2 = pd.concat([gl, term[gl.columns]], ignore_index=True).sort_values(["pid", "gd", "gid"]).reset_index(drop=True)
        if prop in COMP:
            g2["_stat"] = COMP[prop][1](g2); sg = signals(g2, "_stat")
        else:
            sg = signals(g2, COL[prop])
        sg["gd_"] = g2["gd"].values; sg["season_"] = g2["season"].values
        keys = d[["player_id", "game_id", "game_date"]].drop_duplicates().rename(columns={"player_id": "pid", "game_id": "gid", "game_date": "gd"})
        keys["pid"] = keys["pid"].astype(str); keys["gid"] = keys["gid"].astype(str); keys["gd"] = pd.to_datetime(keys["gd"])
        have = set(zip(gl["pid"], gl["gid"]))
        keys["logged"] = [(a, b) in have for a, b in zip(keys["pid"], keys["gid"])]
        k1 = keys[keys["logged"]].merge(sg.drop(columns=["gd_"]), on=["pid", "gid"], how="left")
        k1 = k1.drop(columns=["season_"])
        k0 = keys[~keys["logged"]].sort_values("gd")
        if len(k0):
            sg["gd_"] = pd.to_datetime(sg["gd_"]).astype("datetime64[ns]"); k0["gd"] = pd.to_datetime(k0["gd"]).astype("datetime64[ns]")
            sa = sg.sort_values("gd_").rename(columns={"gid": "gid_src"})
            k0 = pd.merge_asof(k0, sa, left_on="gd", right_on="gd_", by="pid", direction="forward", allow_exact_matches=False).drop(columns=["gd_", "gid_src"])
            # season-to-date resets each season: a target in a season other than the source row's season has no std yet (same as the first game of a season in the log)
            k0.loc[[_season_of(x) != s for x, s in zip(k0["gd"], k0["season_"])], "std"] = np.nan
            k0 = k0.drop(columns=["season_"])
        ks = pd.concat([k1, k0], ignore_index=True).drop(columns=["gd", "logged"])
        m = d.assign(pid=d["player_id"].astype(str), gid=d["game_id"].astype(str)).merge(ks, on=["pid", "gid"], how="left")
        if prop == "fantasy_score":
            # six components rarely all on the board: pm = mean of AVAILABLE component pm; a missing component rate36 = as-of l60 per-36 of the game log (same rule as research_comp_grid / research_bm_build)
            comps = COMP[prop][0]; _GC = {"points": "pts", "rebounds": "reb", "assists": "ast", "steals": "stl", "blocks": "blk", "turnovers": "tov"}
            pmc = []; r36 = np.zeros(len(m)); have_ = set(zip(gl["pid"], gl["gid"]))
            logged_ = np.array([(a, b) in have_ for a, b in zip(m["pid"], m["gid"])])
            for cp_, mult in comps:
                cc = ctxdf[(ctxdf["prop"] == cp_) & ctxdf["proj_min"].notna() & ctxdf["rate36"].notna()]
                cc = cc.assign(pid=cc["player_id"].astype(str), gid=cc["game_id"].astype(str)).drop_duplicates(["pid", "gid"])[["pid", "gid", "proj_min", "rate36"]]
                cc = cc.rename(columns={"proj_min": "_pmc", "rate36": "_rc"})
                mm_ = m[["pid", "gid"]].merge(cc, on=["pid", "gid"], how="left")
                sgc = signals(g2, _GC[cp_])[["pid", "gid", "l60"]]; sgc["gd_"] = g2["gd"].values
                f1 = m[["pid", "gid"]].merge(sgc[["pid", "gid", "l60"]], on=["pid", "gid"], how="left")["l60"].values
                fill = np.where(logged_, f1, np.nan)
                if (~logged_).any():
                    k0_ = m.loc[~logged_, ["pid", "gid", "game_date"]].assign(gd=lambda x: pd.to_datetime(x["game_date"]).astype("datetime64[ns]"), _ix=np.where(~logged_)[0]).sort_values("gd")
                    sa_ = sgc.assign(gd_=pd.to_datetime(sgc["gd_"]).astype("datetime64[ns]")).sort_values("gd_").drop(columns=["gid"])
                    k0_ = pd.merge_asof(k0_, sa_, left_on="gd", right_on="gd_", by="pid", direction="forward", allow_exact_matches=False)
                    fill[k0_["_ix"].values] = k0_["l60"].values
                rc = mm_["_rc"].values.astype(float); rc = np.where(np.isnan(rc), fill, rc)
                r36 = r36 + mult * rc; pmc.append(mm_["_pmc"].values.astype(float))
            pmarr = np.vstack(pmc); allnan = np.isnan(pmarr).all(axis=0)
            m["proj_min"] = np.where(allnan, np.nan, np.nanmean(np.where(np.isnan(pmarr), 0.0, pmarr) + 0.0, axis=0) * 0 + np.nansum(pmarr, axis=0) / np.maximum((~np.isnan(pmarr)).sum(axis=0), 1))
            m["rate36"] = r36
        elif prop in COMP:
            comps = COMP[prop][0]; m["_pm"] = 0.0; m["_r36"] = 0.0
            for cp_, mult in comps:
                cc = ctxdf[(ctxdf["prop"] == cp_) & ctxdf["proj_min"].notna() & ctxdf["rate36"].notna()]
                cc = cc.assign(pid=cc["player_id"].astype(str), gid=cc["game_id"].astype(str)).drop_duplicates(["pid", "gid"])[["pid", "gid", "proj_min", "rate36"]]
                cc = cc.rename(columns={"proj_min": "_pmc", "rate36": "_rc"})
                m = m.merge(cc, on=["pid", "gid"], how="left")
                m["_pm"] = m["_pm"] + m["_pmc"] / len(comps); m["_r36"] = m["_r36"] + mult * m["_rc"]
                m = m.drop(columns=["_pmc", "_rc"])
            m["proj_min"] = m["_pm"]; m["rate36"] = m["_r36"]
        pm = m["proj_min"].values / 36.0
        F = {"anchor": m["anchor"].values, "prod": m["rate36"].values * pm}
        for c in ["l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"]: F[c] = m[c].values * pm
        mC = np.full(len(m), np.nan); mD = np.full(len(m), np.nan); beta = np.full(len(m), np.nan)
        mo = m["_mo"].values
        for mm_, g in cp.groupby("mo"):
            ix = np.where(mo == mm_)[0]
            if not len(ix): continue
            C = g[g["kind"] == "C"]; D = g[g["kind"] == "D"]; B = g[g["kind"] == "B"]
            if C.empty or D.empty or B.empty: continue
            mC[ix] = sum(w * F[s][ix] for s, w in zip(C["signal"], C["w"]))
            mD[ix] = sum(w * F[s][ix] for s, w in zip(D["signal"], D["w"]))
            beta[ix] = float(B["w"].iloc[0])
        x = (mC - mD) / np.sqrt(np.clip(mD, 0.05, None) + 0.5)
        ok = ~np.isnan(x) & ~np.isnan(beta)
        p = np.clip(m["p_more"].values.astype(float), 1e-4, 1 - 1e-4); z = np.log(p / (1 - p))
        zn = z - beta * x if invert else z + beta * x
        pn = np.where(ok, 1 / (1 + np.exp(-zn)), m["p_more"].values)
        out.loc[sel, "p_more"] = pn
        out.loc[sel, "ll0_x"] = np.where(ok, x, np.nan); out.loc[sel, "ll0_beta"] = np.where(ok, beta, np.nan)
    return out.drop(columns=["_mo"])
