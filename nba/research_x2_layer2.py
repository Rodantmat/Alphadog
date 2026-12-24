#!/usr/bin/env python3
"""X2 LAYER2 (research only): layers/signals on top of baseline-ranked bands, all apps.
STAGE=search (dev + validation only; test outcomes are blanked at load), STAGE=smoke (two months, pipeline check),
STAGE=test (runs ONLY the frozen SHORTLIST below, once). Writes only nba_research.x2_layer2_*. Reads x2_* research tables."""
import os, sys, json, time, io
import numpy as np, pandas as pd
from scipy.stats import norm
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_final as FN

STAGE = os.environ.get("STAGE", "smoke")
K = int(os.environ.get("K", "20"))
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
APPS = ["prizepicks", "underdog", "betr", "sleeper", "fliff"]
NEWAPP = ("sleeper", "fliff")
NS = [3, 5, 10, 20, 40]
FAMN = ["points", "rebounds", "assists", "threes", "combo", "defense", "fantasy", "shooting", "period", "other"]
FN.LEGCOLS = ("game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, mult, mult_src, mult_model, p_mkt, n_books, "
              "p_pin, hr5, hr10, hr20, mean10, sd10, mean20, min5, min10, rest_days, gp, spread, total, is_home, b2b, opp_b2b")

# (app, side, fam, rank key, N, layer) - FROZEN after the search stage, before the test stage
SHORTLIST = [
    ("prizepicks", "U", "threes", "sc", 20, "gap 0-.25"), ("prizepicks", "U", "threes", "sc", 40, "pb>=.55"),
    ("prizepicks", "O", "ALL", "hp", 20, "gap>.25sd & total_side_fav"), ("prizepicks", "B", "ALL", "hp", 5, "gap>0"),
    ("betr", "O", "points", "pb", 20, "agree_base_mkt"), ("betr", "U", "combo", "hp", 5, "spread>=10"),
    ("betr", "B", "ALL", "pb", 3, "spread>=10"), ("betr", "U", "threes", "hp", 40, "pb>=.55"), ("betr", "B", "defense", "pb", 5, "pb>=.55"),
    ("underdog", "B", "threes", "hp", 3, "disagree_base_mkt"), ("underdog", "B", "threes", "pb", 3, "mkt<.50"), ("underdog", "B", "combo", "hp", 20, "mkt>=.58"),
    ("sleeper", "O", "ALL", "sc", 5, "not_b2b & vol_low"), ("sleeper", "U", "ALL", "pb", 3, "mean10_side<0"), ("fliff", "U", "threes", "hp", 10, "hr5>=.8"),
]

PCOL = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes_made": "threes_made", "steals": "steals", "blocks": "blocks",
        "turnovers": "turnovers", "pra": "pra", "pts_reb": "pts_reb", "pts_ast": "pts_ast", "reb_ast": "reb_ast", "stocks": "stocks", "fantasy_points": "fantasy"}
PARTS = {"points": ["points"], "rebounds": ["rebounds"], "assists": ["assists"], "threes_made": ["threes_made"], "steals": ["steals"], "blocks": ["blocks"],
         "turnovers": ["turnovers"], "pra": ["points", "rebounds", "assists"], "pts_reb": ["points", "rebounds"], "pts_ast": ["points", "assists"],
         "reb_ast": ["rebounds", "assists"], "stocks": ["steals", "blocks"]}
def famof(p):
    if p.endswith(("_q1", "_q2", "_q3", "_q4", "_h1", "_h2")) or p.startswith("1h_"): return "period"
    if p == "points": return "points"
    if p in ("rebounds", "oreb", "dreb"): return "rebounds"
    if p == "assists": return "assists"
    if p == "threes_made": return "threes"
    if p in ("pra", "pts_reb", "pts_ast", "reb_ast"): return "combo"
    if p in ("steals", "blocks", "stocks"): return "defense"
    if p == "fantasy_points": return "fantasy"
    if p in ("fga", "fgm", "fta", "ftm", "threes_attempted", "two_pointers_attempted", "two_pointers_attempts", "two_pointers_made"): return "shooting"
    return "other"

SP = ["position", "starter_share_l10", "min_l1", "min_l5", "min_l10", "min_trend", "usg_l10", "usg_trend", "role_up", "role_down", "new_team", "age",
      "foul_trouble_rate_l20", "plus_minus_l10", "games_since_return", "days_rest", "g_last7", "team_three_in_4", "team_four_in_6", "team_rest_days",
      "opp_rest_days", "travel_km", "tz_change", "high_alt_venue", "team_season_game_no", "inj_status_w", "tm_out_n_w", "tm_q_n_w", "tm_vac_min_w",
      "tm_vac_min_new_w", "tm_vac_usg_w", "tm_vac_reb_w", "tm_vac_ast_w", "opp_out_n_w", "opp_vac_min_w", "opp_out_good_def_n_w",
      "opp_def_rtg_std", "opp_def_rtg_l10", "opp_pace_std", "opp_pace_l10", "team_pace_std", "opp_allow_pts_std", "opp_allow_reb_std", "opp_allow_ast_std", "opp_allow_fg3m_std"]
BASEP = ["points", "rebounds", "assists", "threes_made", "steals", "blocks", "turnovers"]
SP += [f"dvp_{p}" for p in BASEP]
SP += [f"{p}_{k}" for p in sorted(set(PCOL.values())) for k in ("l10_med", "l10_min", "l10_max", "venue_mean", "vsopp_mean")]
SP += [f"pp_{p}_move" for p in ["points", "rebounds", "assists", "threes_made", "steals", "blocks", "pra", "pts_reb", "pts_ast", "reb_ast"]]
SP += [f"mkt_{p}_line" for p in ["points", "rebounds", "assists", "threes_made", "steals", "blocks", "pra", "pts_reb", "pts_ast", "reb_ast"]]
SG = ["game_id", "slate_games", "blowout_p15", "crew_pf_vs_lg", "crew_fta_vs_lg", "crew_pts_vs_lg", "crew_pace_vs_lg", "crew_homew_vs_lg", "crew_min_games", "env_pace_ratio"]

def months(lo, hi):
    return [(str(p), str(p + 1)) for p in pd.period_range(lo, hi, freq="M")]

def load_month(c, B, PAR, m, nxt, stage):
    w = f"game_date >= '{m}-01' AND game_date < '{nxt}-01' AND game_date < DATE '2026-12-31'"
    if stage in ("search", "smoke") and m >= "2026-10": w += " AND game_date <= '2026-11-30'"
    L = FN.load_legs(c, w)
    if not len(L): return None
    # strict protocol: blank outcomes that belong to a test window before anything looks at them
    test = ((L.d >= "2026-10-01") & ~L.app.isin(NEWAPP)) | ((L.d >= "2026-12-01") & L.app.isin(NEWAPP))
    if stage != "test": L.loc[test, "won"] = np.nan
    P = PAR.get(m)
    L = FN.build(L, B, PAR["phid"])
    if P is not None: hp, be, _ = FN.final_of(L, FN.deser(P["c"]), FN.deser(P["r"]), P["design"])
    else: hp, be = np.full(len(L), np.nan), FN.breakevens(L)
    o = (L.side == "O").values
    L["pb"] = np.where(o, L.p_adj, 1 - L.p_adj); L["hp"] = hp; L["be"] = be
    src = L.mult_src.values; app = L.app.values; lt = L.ltype.values
    el = (((app == "prizepicks") & (lt == "regular")) | ((app == "betr") & (lt == "regular"))
          | ((app == "underdog") & np.isin(src, ["captured", "price_derived"])) | (np.isin(app, NEWAPP) & (src == "captured")))
    el &= np.isfinite(L.be.values) & L.won.notna().values
    # cross-app facts from the whole board of the day, before the eligibility cut
    reg = L[L.ltype == "regular"][["d", "nk", "prop", "app", "line"]].drop_duplicates(["d", "nk", "prop", "app"])
    ag = reg.groupby(["d", "nk", "prop"]).line.agg(["median", "size"]).rename(columns={"median": "xline", "size": "xapps"})
    L = L[el].join(ag, on=["d", "nk", "prop"])
    keep = ["d", "app", "nk", "pid", "prop", "line", "side", "ltype", "won", "be", "pb", "hp", "p_mkt", "n_books", "p_pin", "hr5", "hr10", "hr20",
            "mean10", "sd10", "mean20", "min5", "min10", "rest_days", "gp", "spread", "total", "is_home", "b2b", "opp_b2b", "z", "has", "xline", "xapps"]
    L = L[keep].reset_index(drop=True)
    if not len(L): return None
    sp = FN.q(c, f"SELECT game_date d, player_id pid, game_id sgid, {','.join(x for x in SP)} FROM nba_research.x2_signals_player WHERE {w}")
    sg = FN.q(c, f"SELECT game_date d, {','.join(SG)} FROM nba_research.x2_signals_game WHERE {w}")
    sp = sp.merge(sg.rename(columns={"game_id": "sgid"}), on=["d", "sgid"], how="left")
    sp["pid"] = pd.to_numeric(sp.pid.astype(str).str.replace("nba_", ""), errors="coerce")
    sp = sp.dropna(subset=["pid"]).drop_duplicates(["d", "pid"])
    av = B["av"][["d", "pid", "e_min"]]
    L["pid"] = L.pid.astype(float)
    sp["pid"] = sp.pid.astype(float)
    L = L.merge(sp, on=["d", "pid"], how="left").merge(av.assign(pid=av.pid.astype(float)), on=["d", "pid"], how="left")
    # collapse prop-specific columns into one column per leg
    n = len(L); prop = L["prop"].values.astype(str)
    for name in ("l10_med", "l10_min", "l10_max", "venue_mean", "vsopp_mean"):
        v = np.full(n, np.nan)
        for p, col in PCOL.items():
            s = prop == p
            if s.any(): v[s] = L[f"{col}_{name}"].values[s].astype(float)
        L["p_" + name] = v
    mv = np.full(n, np.nan); ml = np.full(n, np.nan); dvp = np.full(n, np.nan); alw = np.full(n, np.nan)
    AL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m"}
    for p in np.unique(prop):
        s = prop == p; col = PCOL.get(p)
        if col and f"pp_{col}_move" in L: mv[s] = L[f"pp_{col}_move"].values[s].astype(float)
        if col and f"mkt_{col}_line" in L: ml[s] = L[f"mkt_{col}_line"].values[s].astype(float)
        parts = PARTS.get(p)
        if parts:
            dvp[s] = sum(L[f"dvp_{k}"].values[s].astype(float) for k in parts)
            if all(k in AL for k in parts): alw[s] = sum(L[f"opp_allow_{AL[k]}_std"].values[s].astype(float) for k in parts)
    L["pp_move"] = mv; L["mkt_line"] = ml; L["dvp_p"] = dvp; L["allow_p"] = alw
    drop = [x for x in L.columns if x.startswith(("dvp_", "pp_", "mkt_", "opp_allow_")) and x not in ("dvp_p", "pp_move", "mkt_line")]
    drop += [f"{p}_{k}" for p in set(PCOL.values()) for k in ("l10_med", "l10_min", "l10_max", "venue_mean", "vsopp_mean")] + ["sgid"]
    L = L.drop(columns=[x for x in drop if x in L.columns])
    for col in L.columns:
        if L[col].dtype == np.float64 and col not in ("pid", "be"): L[col] = L[col].astype(np.float32)
    return L

def tobool(s):
    return s.astype(str).isin(["t", "True", "true", "1", "1.0"]).values

def features(D, thr):
    """signed, side-aligned features and the layer masks. thr: thresholds learned on development rows only."""
    f = lambda c: pd.to_numeric(D[c], errors="coerce").values.astype(float)
    sg = np.where(D.side.values == "O", 1.0, -1.0); o = sg > 0
    line = f("line"); pb = f("pb"); pm = f("p_mkt"); has = D.has.astype(bool).values
    gapz = np.where(has, -sg * f("z"), np.nan)
    emin = f("e_min"); m10 = f("min10"); m5 = f("min5"); dm = emin - m10; dm5 = m5 - m10
    sd_rel = f("sd10") / np.maximum(f("mean10"), .5)
    cons = -sg * (line - f("xline")); cons = np.where(f("xapps") >= 2, cons, np.nan)
    mkl = -sg * (line - f("mkt_line"))
    spread = f("spread"); tot = f("total")
    m_fav = sg * (f("mean10") - line) / np.maximum(f("sd10"), .5); m20 = sg * (f("mean20") - line)
    med = sg * (f("p_l10_med") - line); ven = sg * (f("p_venue_mean") - line); vso = sg * (f("p_vsopp_mean") - line)
    floor = np.where(o, f("p_l10_min") > line, f("p_l10_max") < line)
    key = D["prop"].values.astype(str)
    dvpm = pd.Series(key).map(thr["dvp_med"]).values.astype(float); alwm = pd.Series(key).map(thr["alw_med"]).values.astype(float)
    dvr = sg * (f("dvp_p") / np.where(dvpm > 0, dvpm, np.nan) - 1); alr = sg * (f("allow_p") / np.where(alwm > 0, alwm, np.nan) - 1)
    lq1 = pd.Series(key).map(thr["line_q1"]).values.astype(float); lq2 = pd.Series(key).map(thr["line_q2"]).values.astype(float)
    q = D.inj_status_w.astype(str).str.lower().str.startswith(("question", "doubt")).values
    vac = f("tm_vac_min_w"); ovac = f("opp_vac_min_w")
    cpts = f("crew_pts_vs_lg"); cpf = f("crew_pf_vs_lg"); cfta = f("crew_fta_vs_lg"); cpace = f("crew_pace_vs_lg")
    dt = pd.to_datetime(D.d); dow = dt.dt.dayofweek.values; mon = dt.dt.month.values
    gp = f("gp"); slate = f("slate_games"); usg = f("usg_l10"); age = f("age")
    pos = D.position.astype(str).values
    mv = sg * f("pp_move"); hr5 = f("hr5"); hr10 = f("hr10"); hr20 = f("hr20"); nb = f("n_books"); pp = f("p_pin")
    drest = f("days_rest"); trest = f("team_rest_days"); orest = f("opp_rest_days")
    good = pb >= .55
    mm = D.assign(g=good).groupby(["d", "app", "pid", "side"], sort=False).g.transform("sum").values
    L = {}
    def a(n, m): L[n] = np.asarray(m, bool)
    a("gap>0", gapz > 0); a("gap>.25sd", gapz > .25); a("gap>.5sd", gapz > .5); a("gap>.9sd", gapz > .9); a("gap<0", gapz < 0); a("gap 0-.25", (gapz > 0) & (gapz <= .25))
    a("pb>=.55", pb >= .55); a("pb>=.60", pb >= .60); a("pb>=.65", pb >= .65); a("pb<.52", pb < .52)
    a("emin>=min10+2", dm >= 2); a("emin>=min10+4", dm >= 4); a("emin<=min10-2", dm <= -2); a("emin<=min10-4", dm <= -4); a("emin~min10", np.abs(dm) < 2)
    a("minutes_fav_side", sg * dm >= 2); a("minutes_against_side", sg * dm <= -2)
    a("min5>=min10+2", dm5 >= 2); a("min5<=min10-2", dm5 <= -2)
    a("emin>=32", emin >= 32); a("emin26-32", (emin >= 26) & (emin < 32)); a("emin20-26", (emin >= 20) & (emin < 26)); a("emin<20", emin < 20)
    a("lastmin_big", f("min_l1") - f("min_l10") >= 5); a("lastmin_small", f("min_l1") - f("min_l10") <= -5)
    a("questionable", q); a("not_questionable", ~q); a("tm_out0", f("tm_out_n_w") == 0); a("tm_out>=2", f("tm_out_n_w") >= 2); a("tm_out>=4", f("tm_out_n_w") >= 4)
    a("vac>=20", vac >= 20); a("vac>=45", vac >= 45); a("vac<5", vac < 5); a("vac_new>=15", f("tm_vac_min_new_w") >= 15); a("vac_usg_hi", f("tm_vac_usg_w") >= thr["vacusg"])
    a("vac_side_fav", np.where(o, vac >= 25, vac < 10)); a("tm_q>=2", f("tm_q_n_w") >= 2); a("tm_q0", f("tm_q_n_w") == 0)
    a("opp_out>=2", f("opp_out_n_w") >= 2); a("opp_vac>=30", ovac >= 30); a("opp_vac<5", ovac < 5); a("opp_gooddef_out", f("opp_out_good_def_n_w") >= 1)
    a("starter", f("starter_share_l10") >= .8); a("bench", f("starter_share_l10") <= .2); a("swing_role", (f("starter_share_l10") > .2) & (f("starter_share_l10") < .8))
    a("role_up", tobool(D.role_up)); a("role_down", tobool(D.role_down)); a("new_team", tobool(D.new_team))
    a("back_from_absence", f("games_since_return") <= 3)
    a("b2b", tobool(D.b2b)); a("not_b2b", ~tobool(D.b2b)); a("opp_b2b", tobool(D.opp_b2b)); a("rest>=2d", drest >= (3 if os.environ.get("REST_VER", "2") == "1" else 2)); a("rest_1d", drest == (2 if os.environ.get("REST_VER", "2") == "1" else 1))
    a("3in4", tobool(D.team_three_in_4)); a("4in6", tobool(D.team_four_in_6)); a("player_g7>=4", f("g_last7") >= 4); a("player_g7<=2", f("g_last7") <= 2)
    a("rest_adv", trest > orest); a("rest_disadv", trest < orest); a("travel>1500", f("travel_km") > 1500); a("no_travel", f("travel_km") < 50)
    a("tz_change", np.abs(f("tz_change")) >= 2); a("altitude", tobool(D.high_alt_venue))
    a("spread>=10", np.abs(spread) >= 10); a("spread<=4", np.abs(spread) <= 4); a("spread4-10", (np.abs(spread) > 4) & (np.abs(spread) < 10))
    a("fav>=6", spread <= -6); a("dog>=6", spread >= 6); a("total>=235", tot >= 235); a("total<=222", tot <= 222); a("total_side_fav", np.where(o, tot >= 232, tot <= 225))
    a("blowout_hi", f("blowout_p15") >= thr["blow_hi"]); a("blowout_lo", f("blowout_p15") <= thr["blow_lo"]); a("blowout_starter", (np.abs(spread) >= 10) & (emin >= 28))
    a("oppdef_weak", f("opp_def_rtg_std") >= thr["def_hi"]); a("oppdef_strong", f("opp_def_rtg_std") <= thr["def_lo"]); a("opppace_fast", f("opp_pace_std") >= thr["pace_hi"]); a("opppace_slow", f("opp_pace_std") <= thr["pace_lo"])
    a("opp_dvp_fav", dvr >= .05); a("opp_dvp_unfav", dvr <= -.05); a("opp_allow_fav", alr >= .03); a("opp_allow_unfav", alr <= -.03)
    a("oppform_side", sg * (f("opp_def_rtg_l10") - f("opp_def_rtg_std")) >= 2); a("opppace_side", sg * (f("opp_pace_l10") - thr["pace_med"]) >= 1.5)
    a("home", tobool(D.is_home)); a("away", ~tobool(D.is_home))
    a("ref_pts_side", sg * cpts >= .5); a("ref_pts_against", sg * cpts <= -.5); a("ref_pf_side", sg * cpf >= thr["pf_abs"]); a("ref_pf_against", sg * cpf <= -thr["pf_abs"])
    a("ref_fta_side", sg * cfta >= thr["fta_abs"]); a("ref_pace_side", sg * cpace >= thr["cpace_abs"]); a("ref_pace_against", sg * cpace <= -thr["cpace_abs"]); a("ref_homew_player", np.where(tobool(D.is_home), 1, -1) * sg * f("crew_homew_vs_lg") > 0)
    a("vol_low", sd_rel <= thr["vol_lo"]); a("vol_high", sd_rel >= thr["vol_hi"])
    a("hr5>=.6", hr5 >= .6); a("hr5>=.8", hr5 >= .8); a("hr5<=.2", hr5 <= .2); a("hr10>=.6", hr10 >= .6); a("hr10>=.7", hr10 >= .7); a("hr10<=.4", hr10 <= .4); a("hr20>=.55", hr20 >= .55); a("hr20>=.65", hr20 >= .65); a("hr_cold_then_hot", (hr20 >= .55) & (hr5 <= .4))
    a("mean10_side>0", m_fav > 0); a("mean10_side>.5sd", m_fav > .5); a("mean10_side<0", m_fav < 0); a("mean20_side>0", m20 > 0); a("median_side>0", med > 0); a("median_side<0", med < 0)
    a("venue_side>0", ven > 0); a("vsopp_side>0", vso > 0); a("vsopp_side<0", vso < 0); a("l10_never_lost", floor)
    a("has_mkt", np.isfinite(pm)); a("no_mkt", ~np.isfinite(pm)); a("mkt>=.52", pm >= .52); a("mkt>=.55", pm >= .55); a("mkt>=.58", pm >= .58); a("mkt<.50", pm < .50); a("mkt.48-.52", (pm >= .48) & (pm <= .52))
    a("base_over_mkt+.03", pb - pm >= .03); a("base_over_mkt+.08", pb - pm >= .08); a("base_under_mkt-.03", pb - pm <= -.03); a("agree_base_mkt", (pb >= .52) & (pm >= .52)); a("disagree_base_mkt", (pb >= .52) & (pm < .49))
    a("pin>=.53", pp >= .53); a("pin<.50", pp < .50); a("books>=4", nb >= 4); a("books<=1", ~(nb >= 2))
    a("line_softer_than_apps", cons >= .5); a("line_same_as_apps", cons == 0); a("line_harder_than_apps", cons <= -.5)
    a("line_softer_than_mktline", mkl >= .5); a("line_eq_mktline", mkl == 0); a("line_harder_than_mktline", mkl <= -.5)
    a("ppmove_toward_side", mv >= .5); a("ppmove_against_side", mv <= -.5); a("ppline_unmoved", mv == 0)
    a("line_low", line <= lq1); a("line_mid", (line > lq1) & (line < lq2)); a("line_high", line >= lq2); a("line_integer", line == np.round(line))
    a("same_player_2+good", mm >= 2); a("same_player_3+good", mm >= 3); a("only_leg_of_player", mm == 1)
    a("gp<8", gp < 8); a("gp8-25", (gp >= 8) & (gp < 25)); a("gp>=25", gp >= 25); a("gp>=50", gp >= 50)
    a("oct_nov", np.isin(mon, [10, 11])); a("dec_jan", np.isin(mon, [12, 1])); a("feb_on", np.isin(mon, [2, 3, 4, 5, 6])); a("team_games<10", f("team_season_game_no") <= 10)
    a("slate<=4", slate <= 4); a("slate5-8", (slate >= 5) & (slate <= 8)); a("slate>=9", slate >= 9)
    for i, n in enumerate(["mon", "tue", "wed", "thu", "fri", "sat", "sun"]): a("dow_" + n, dow == i)
    a("weekend", dow >= 5)
    a("usg_hi", usg >= thr["usg_hi"]); a("usg_lo", usg <= thr["usg_lo"]); a("usg_trend_side", sg * f("usg_trend") > thr["usgtr"])
    a("age<=23", age <= 23); a("age>=32", age >= 32); a("pos_G", pos == "G"); a("pos_F", pos == "F"); a("pos_C", pos == "C")
    a("foul_prone", f("foul_trouble_rate_l20") >= thr["foul_hi"]); a("plusminus_neg", f("plus_minus_l10") <= -4); a("plusminus_pos", f("plus_minus_l10") >= 4)
    # composition: all pairs of a fixed (a priori) list of 20 layers
    core = ["gap>.25sd", "minutes_fav_side", "vac_side_fav", "not_questionable", "agree_base_mkt", "line_softer_than_apps", "not_b2b", "spread<=4",
            "opp_dvp_fav", "hr10>=.6", "mean10_side>0", "vol_low", "starter", "total_side_fav", "ref_pts_side", "mkt>=.52", "line_low", "gp>=25", "median_side>0", "has_mkt"]
    pairs = {f"{x} & {y}": (x, y) for i, x in enumerate(core) for y in core[i + 1:]}
    # re-weights: alternative orderings instead of filters (name -> (base key, score))
    nz = lambda v: np.nan_to_num(v, nan=0.0)
    hp = f("hp"); sc = hp / f("be") - 1
    R = {"rw_gap": ("hp", hp + .03 * np.clip(nz(gapz), -2, 2)), "rw_pb_mkt": ("pb", np.where(np.isfinite(pm), (pb + pm) / 2, pb)),
         "rw_hp_pb": ("hp", (hp + pb) / 2), "rw_sc_cons": ("sc", sc + .05 * np.clip(nz(cons), -2, 2)), "rw_pb_hr10": ("pb", pb + .06 * (np.nan_to_num(hr10, nan=.5) - .5)),
         "rw_pb_notq": ("pb", pb - .05 * q), "rw_pb_vac": ("pb", pb + .02 * sg * np.clip(nz(vac) / 30, 0, 2)), "rw_pb_min": ("pb", pb + .02 * sg * np.clip(nz(dm) / 4, -1, 1)),
         "rw_pb_blow": ("pb", pb - .02 * (np.abs(nz(spread)) >= 10)), "rw_pb_dvp": ("pb", pb + .1 * np.clip(nz(dvr), -.2, .2)), "rw_pb_ref": ("pb", pb + .01 * sg * np.clip(nz(cpts), -2, 2)),
         "rw_pb_vol": ("pb", .5 + (pb - .5) * np.clip(1.2 - .4 * np.nan_to_num(sd_rel, nan=.5), .5, 1.2)), "rw_pb_cons": ("pb", pb + .03 * np.clip(nz(cons), -2, 2)),
         "rw_hp_mkt": ("hp", np.where(np.isfinite(pm), .5 * hp + .5 * pm, hp))}
    return L, pairs, R

def thresholds(D):
    dev = D[(D.d < "2026-02-01") | (D.app.isin(NEWAPP) & (D.d < "2026-11-10"))]
    f = lambda c: pd.to_numeric(dev[c], errors="coerce")
    qq = lambda c, p: float(f(c).quantile(p))
    sdr = f("sd10") / np.maximum(f("mean10"), .5)
    return dict(dvp_med=f("dvp_p").groupby(dev["prop"]).median().dropna().to_dict(), alw_med=f("allow_p").groupby(dev["prop"]).median().dropna().to_dict(),
                line_q1=f("line").groupby(dev["prop"]).quantile(.33).to_dict(), line_q2=f("line").groupby(dev["prop"]).quantile(.67).to_dict(),
                vacusg=qq("tm_vac_usg_w", .8), blow_hi=qq("blowout_p15", .75), blow_lo=qq("blowout_p15", .25), def_hi=qq("opp_def_rtg_std", .67), def_lo=qq("opp_def_rtg_std", .33),
                pace_hi=qq("opp_pace_std", .67), pace_lo=qq("opp_pace_std", .33), pace_med=qq("opp_pace_std", .5),
                pf_abs=float(f("crew_pf_vs_lg").abs().quantile(.6)), fta_abs=float(f("crew_fta_vs_lg").abs().quantile(.6)), cpace_abs=float(f("crew_pace_vs_lg").abs().quantile(.6)),
                vol_lo=float(sdr.quantile(.33)), vol_hi=float(sdr.quantile(.67)), usg_hi=qq("usg_l10", .75), usg_lo=qq("usg_l10", .25), usgtr=float(f("usg_trend").abs().quantile(.5)),
                foul_hi=qq("foul_trouble_rate_l20", .8))

# ------------------------------------------------------------------ selection
def make_pool(idx, day, key, cap=300):
    idx = idx[np.isfinite(key[idx])]
    order = np.lexsort((idx, -key[idx], day[idx])); idx = idx[order]
    d = day[idx]
    if not len(idx): return idx
    start = np.flatnonzero(np.r_[True, d[1:] != d[:-1]]); r = np.arange(len(idx)) - np.repeat(start, np.diff(np.r_[start, len(idx)]))
    return idx[r < cap]

def select(pool, mask, day, pday):
    """one leg per player-day among masked legs (best ranked); returns rows (sorted by day, rank) and their in-day rank."""
    idx = pool if mask is None else pool[mask[pool]]
    if not len(idx): return idx, idx
    idx = idx[~pd.Series(pday[idx]).duplicated().values]
    d = day[idx]
    start = np.flatnonzero(np.r_[True, d[1:] != d[:-1]]); r = np.arange(len(idx)) - np.repeat(start, np.diff(np.r_[start, len(idx)]))
    keep = r < NS[-1]
    return idx[keep], r[keep]

def daysums(idx, day, Y, nd):
    S = np.zeros((nd, Y.shape[1])); C = np.zeros(nd)
    if len(idx):
        d = day[idx]; start = np.flatnonzero(np.r_[True, d[1:] != d[:-1]])
        S[d[start]] = np.add.reduceat(Y[idx], start, axis=0); C[d[start]] = np.diff(np.r_[start, len(idx)])
    return S, C

def agg(S, C, w):
    wc = w * C; W = wc.sum()
    R = (w @ S) / W
    return R, W

def compare(Sl, Cl, Sb, Cb, w):
    """ROI of layer, base, uplift and day-clustered z of the uplift, per outcome column."""
    Rl, Wl = agg(Sl, Cl, w); Rb, Wb = agg(Sb, Cb, w)
    u = (w[:, None] * (Sl - Cl[:, None] * Rl)) / Wl - (w[:, None] * (Sb - Cb[:, None] * Rb)) / Wb
    D = max(int(((Cb > 0) & (w > 0)).sum()), 2)
    se = np.sqrt((u * u).sum(0) * D / (D - 1))
    up = Rl - Rb
    return Rl, Rb, up, np.where(se > 1e-9, up / np.maximum(se, 1e-9), 0.0)

def bh(p, q=.10):
    o = np.argsort(p); m = len(p)
    ok = p[o] <= q * (np.arange(1, m + 1) / m)
    out = np.zeros(m, bool)
    if ok.any(): out[o[: np.flatnonzero(ok).max() + 1]] = True
    return out

def main():
    import signal; signal.alarm(int(os.environ.get("MAX_MIN", "30")) * 60)
    c = FN.conn()
    B = FN.load_base(c, "game_date BETWEEN '2024-10-01' AND '2026-12-31'"); log("base", len(B["t"]))
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params'"); rows = [r[0] for r in cur.fetchall()]
    PAR = {r["month"]: r for r in rows}; PAR["phid"] = rows[-1]["phid"]
    if STAGE == "search": ms = months("2024-10", "2026-06") + months("2026-10", "2026-11")
    elif STAGE == "test": ms = months("2026-10", "2026-12")
    else: ms = months("2026-01", "2026-01") + months("2026-02", "2026-02") + months("2026-11", "2026-11")
    parts = []
    for m, nxt in ms:
        x = load_month(c, B, PAR, m, nxt, STAGE)
        if x is not None: parts.append(x); log(m, len(x))
    D = pd.concat(parts, ignore_index=True); del parts, B
    D = D[D.won.notna()].sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    if STAGE == "test":
        with c.cursor() as cur:
            cur.execute("SELECT data FROM nba_research.x2_layer2_out WHERE section='thr'"); thr = cur.fetchone()[0]
    else: thr = thresholds(D)
    L, PAIRS, RW = features(D, thr); log("rows", len(D), "layers", len(L), "pairs", len(PAIRS), "reweights", len(RW))
    fam = D["prop"].map({p: famof(p) for p in D["prop"].unique()}).values
    days = np.array(sorted(D.d.unique())); day = np.searchsorted(days, D.d.values); nd = len(days)
    pday = pd.factorize(pd.MultiIndex.from_arrays([D.d, D.pid.fillna(-1), D.app]))[0]
    be = D.be.values.astype(float); y = D.won.values.astype(float)
    keys = {"pb": D.pb.values.astype(float), "hp": D.hp.values.astype(float)}; keys["sc"] = keys["hp"] / be - 1
    if STAGE == "test": return run_test(c, D, L, PAIRS, RW, fam, days, day, pday, y, be, keys)
    # ---- outcome matrix: column 0 real, 1..K shuffled within day x app x side x family x price bucket
    rng = np.random.default_rng(11)
    grp = pd.factorize(pd.MultiIndex.from_arrays([D.d, D.app, D.side, fam, np.round(be / .02)]))[0]
    base_order = np.argsort(grp, kind="stable")
    k = K if STAGE == "search" else 3
    Y = np.empty((len(D), k + 1), np.float32); Y[:, 0] = y
    for j in range(1, k + 1):
        perm = np.lexsort((rng.random(len(D)), grp)); col = np.empty(len(D)); col[base_order] = y[perm]; Y[:, j] = col
    Y = Y / be[:, None].astype(np.float32) - 1
    log("outcomes ready")
    app = D.app.values; side = D.side.values
    isnew = np.isin(days.astype(str), []) 
    ds = days.astype(str)
    seas = np.where(ds < "2025-07-01", .5, 1.0)        # owner: older season weighted lower in development
    cells = []; meta = []; stats = []
    def add(ap, sd, fm, key, ln, kind, sel, rk, base, per):
        for N in NS:
            s = sel[rk < N]; bidx, brk = base; b = bidx[brk < N]
            if len(s) < 40 or len(b) < 40: continue
            Sl, Cl = daysums(s, day, Y, nd); Sb, Cb = daysums(b, day, Y, nd)
            res = {}
            for pn, w, mn, md in per:
                nl = Cl[w > 0].sum(); dl = int((Cl[w > 0] > 0).sum())
                if nl < mn or dl < md: res = None; break
                Rl, Rb, up, z = compare(Sl, Cl, Sb, Cb, w)
                hit = float(y[s][w[day[s]] > 0].mean()); hitb = float(y[b][w[day[b]] > 0].mean())
                res[pn] = (Rl, Rb, up, z, nl, dl, hit, hitb, float(be[s][w[day[s]] > 0].mean()))
            if res is None: continue
            meta.append((ap, sd, fm, key, N, ln, kind))
            d, v = res["dev"], res["val"]
            stats.append(np.stack([d[2], d[3], v[2], v[3], d[0], v[0]]).astype(np.float32))
            cells.append((d[4], d[5], d[6], d[7], d[8], float(d[0][0]), float(d[1][0]), float(d[2][0]), float(d[3][0]),
                          v[4], v[5], v[6], v[7], v[8], float(v[0][0]), float(v[1][0]), float(v[2][0]), float(v[3][0])))
    for ap in APPS:
        am = app == ap
        if not am.any(): continue
        if ap in NEWAPP:
            per = [("dev", ((ds >= "2026-10-01") & (ds < "2026-11-10")) * 1.0, 60, 10), ("val", ((ds >= "2026-11-10") & (ds <= "2026-11-30")) * 1.0, 40, 10)]
        elif STAGE == "smoke":
            per = [("dev", (ds < "2026-02-01") * 1.0, 40, 10), ("val", ((ds >= "2026-02-01") & (ds < "2026-07-01")) * 1.0, 30, 10)]
        else:
            per = [("dev", np.where(ds < "2026-02-01", seas, 0.0), 150, 50), ("val", ((ds >= "2026-02-01") & (ds < "2026-07-01")) * 1.0, 60, 25)]
        for sd in ("U", "O", "B"):
            sm = am if sd == "B" else am & (side == sd)
            for fm in ["ALL"] + FAMN:
                rows = np.flatnonzero(sm if fm == "ALL" else sm & (fam == fm))
                if len(rows) < 500: continue
                for key in ("pb", "hp", "sc"):
                    pool = make_pool(rows, day, keys[key])
                    if len(pool) < 300: continue
                    base = select(pool, None, day, pday)
                    for ln, m in L.items():
                        if not m[pool[::50]].any() and not m[pool].any(): continue
                        sel, rk = select(pool, m, day, pday)
                        add(ap, sd, fm, key, ln, "single", sel, rk, base, per)
                    if fm == "ALL":
                        for ln, (a1, a2) in PAIRS.items():
                            sel, rk = select(pool, L[a1] & L[a2], day, pday)
                            add(ap, sd, fm, key, ln, "pair", sel, rk, base, per)
                        for ln, (bk, s) in RW.items():
                            if bk != key: continue
                            sel, rk = select(make_pool(rows, day, s), None, day, pday)
                            add(ap, sd, fm, key, ln, "reweight", sel, rk, base, per)
                log(ap, sd, fm, "cells", len(cells))
    cols = ["d_n", "d_days", "d_hit", "d_hit_base", "d_be", "d_roi", "d_roi_base", "d_up", "d_z", "v_n", "v_days", "v_hit", "v_hit_base", "v_be", "v_roi", "v_roi_base", "v_up", "v_z"]
    R = pd.concat([pd.DataFrame(meta, columns=["app", "side", "fam", "rk", "topn", "layer", "kind"]), pd.DataFrame(cells, columns=cols)], axis=1)
    S = np.stack(stats)                                  # cells x 6 x (k+1)
    d_up, d_z, v_up, v_z, d_roi, v_roi = (S[:, i, :] for i in range(6))
    # ---- survival rules, applied identically to the real column and every shuffled column
    def rule(j, direction, mode):
        zd = direction * d_z[:, j].astype(float); valid = np.abs(d_z[:, j]) > 0
        conf = (direction * v_up[:, j] > 0) & (direction * v_z[:, j] >= 1.0) & (direction * d_up[:, j] > 0)
        if mode == "bh":
            sel = np.zeros(len(zd), bool); iv = np.flatnonzero(valid); sel[iv[bh(norm.sf(zd[iv]))]] = True
        elif mode == "bh_app":
            sel = np.zeros(len(zd), bool)
            for ap in APPS:
                iv = np.flatnonzero(valid & (R.app.values == ap))
                if len(iv): sel[iv[bh(norm.sf(zd[iv]))]] = True
        else: sel = zd >= {"z2": 2.0, "z25": 2.5, "z3": 3.0}[mode]
        return sel & conf
    fdr = []
    for direction, dn in ((1, "help"), (-1, "hurt")):
        for mode in ("bh", "bh_app", "z2", "z25", "z3"):
            real = rule(0, direction, mode); null = [rule(j, direction, mode) for j in range(1, k + 1)]
            for ap in APPS + ["ALL"]:
                am = np.ones(len(R), bool) if ap == "ALL" else (R.app.values == ap)
                nc = [int((x & am).sum()) for x in null]
                fdr.append(dict(dir=dn, mode=mode, app=ap, tested=int(am.sum()), passed=int((real & am).sum()), null_mean=float(np.mean(nc)), null_p95=float(np.quantile(nc, .95))))
            if mode in ("bh", "bh_app", "z25"): R[f"{dn}_{mode}"] = real
        # positive-ROI version: the layered rule itself is above break-even on development and validation
        for mode in ("z2", "z25"):
            real = rule(0, direction, mode) & (d_roi[:, 0] > 0) & (v_roi[:, 0] > 0) if direction > 0 else None
            if real is None: continue
            for ap in APPS + ["ALL"]:
                am = np.ones(len(R), bool) if ap == "ALL" else (R.app.values == ap)
                nc = [int((rule(j, 1, mode) & (d_roi[:, j] > 0) & (v_roi[:, j] > 0) & am).sum()) for j in range(1, k + 1)]
                fdr.append(dict(dir="help_profit", mode=mode, app=ap, tested=int(am.sum()), passed=int((real & am).sum()), null_mean=float(np.mean(nc)), null_p95=float(np.quantile(nc, .95))))
            R[f"profit_{mode}"] = real
    # best single statistic of the whole search, real against shuffled
    both = lambda j: np.where((v_up[:, j] > 0) & (v_z[:, j] >= 1), d_z[:, j], -9)
    maxz = dict(real=float(both(0).max()), null=[float(both(j).max()) for j in range(1, k + 1)])
    for r in fdr:
        if r["app"] == "ALL" or STAGE == "smoke": log("FDR", r)
    log("MAXZ", maxz["real"], sorted(maxz["null"])[-3:])
    # ---- layer main effect per app x side: mean uplift over the pooled-family cells, against the same number under shuffles
    main = []
    a = (R.fam.values == "ALL") & (R.kind.values == "single")
    for (ap, sd, ln), ix in R[a].groupby(["app", "side", "layer"]).indices.items():
        iv = np.flatnonzero(a)[ix]
        du = d_up[iv].mean(0); vu = v_up[iv].mean(0)
        main.append(dict(app=ap, side=sd, layer=ln, cells=int(len(iv)), d_up=float(du[0]), v_up=float(vu[0]), d_roi=float(d_roi[iv, 0].mean()), v_roi=float(v_roi[iv, 0].mean()),
                         d_pct=float((du[1:] < du[0]).mean()), v_pct=float((vu[1:] < vu[0]).mean()),
                         d_sd0=float(du[1:].std()), v_sd0=float(vu[1:].std()), d_mu0=float(du[1:].mean()), v_mu0=float(vu[1:].mean())))
    with c.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_layer2_cells, nba_research.x2_layer2_out, nba_research.x2_layer2_main")
    save_df(c, "nba_research.x2_layer2_main", pd.DataFrame(main).round(5))
    keep = (R.fam == "ALL") & (R.kind != "pair") | (R.d_z.abs() > 2) | R[[x for x in R.columns if x.startswith(("help", "hurt", "profit"))]].any(axis=1)
    if len(R[keep]) > 350000: keep = R[[x for x in R.columns if x.startswith(("help", "hurt", "profit"))]].any(axis=1) | (R.d_z.abs() > 2.5)
    save_df(c, "nba_research.x2_layer2_cells", R[keep].round(5))
    with c.cursor() as cur:
        cur.execute("CREATE TABLE nba_research.x2_layer2_out (section text, data jsonb)")
        for sec, obj in [("thr", thr), ("fdr", fdr), ("maxz", maxz), ("meta", dict(stage=STAGE, cells=int(len(R)), saved=int(keep.sum()), k=k, layers=len(L), pairs=len(PAIRS), reweights=len(RW), rows=int(len(D))))]:
            cur.execute("INSERT INTO nba_research.x2_layer2_out VALUES (%s,%s)", (sec, json.dumps(obj)))
        cur.execute("SELECT pg_total_relation_size('nba_research.x2_layer2_cells')/1048576, pg_total_relation_size('nba_research.x2_layer2_main')/1048576"); log("MB", cur.fetchone())
    log("done cells", len(R))

def save_df(c, name, df):
    typ = {"b": "boolean", "i": "integer", "u": "integer", "f": "real"}
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {name}")
        cur.execute(f"CREATE TABLE {name} ({', '.join(f'{x} ' + typ.get(df[x].dtype.kind, 'text') for x in df.columns)})")
        buf = io.StringIO(); df.to_csv(buf, index=False, header=False)
        with cur.copy(f"COPY {name} FROM STDIN (FORMAT csv)") as cp: cp.write(buf.getvalue())

# ------------------------------------------------------------------ final test: only the frozen shortlist, once
def run_test(c, D, L, PAIRS, RW, fam, days, day, pday, y, be, keys):
    rng = np.random.default_rng(23); app = D.app.values; side = D.side.values; nd = len(days); ds = days.astype(str)
    ret = y / be - 1
    Y = ret[:, None]
    bucket = np.round(be / .02)
    out = []
    def boot(S, C, B=4000):
        i = np.flatnonzero(C > 0); pick = i[rng.integers(0, len(i), (B, len(i)))]
        return S[pick].sum(1) / C[pick].sum(1)
    for no, (ap, sd, fm, key, N, ln) in enumerate(SHORTLIST):
        am = (app == ap) if sd == "B" else (app == ap) & (side == sd)
        rows = np.flatnonzero(am if fm == "ALL" else am & (fam == fm))
        window = (ds >= "2026-12-01") if ap in NEWAPP else (ds >= "2026-10-01")
        rows = rows[window[day[rows]]]
        if ln in RW: pool = make_pool(rows, day, RW[ln][1]); mask = None
        else:
            pool = make_pool(rows, day, keys[key])
            mask = None if ln == "none" else (L[PAIRS[ln][0]] & L[PAIRS[ln][1]] if ln in PAIRS else L[ln])
        sel, rk = select(pool, mask, day, pday); s = sel[rk < N]
        bs, br = select(make_pool(rows, day, keys[key]), None, day, pday); b = bs[br < N]
        for per, w in (("test", window), ("to_nov9", window & (ds <= "2026-11-09")), ("after_nov9", window & (ds > "2026-11-09"))):
            sp = s[w[day[s]]]; bp = b[w[day[b]]]
            if len(sp) < 5: continue
            S, C = daysums(sp, day, Y, nd); Sb, Cb = daysums(bp, day, Y, nd); S = S[:, 0]; Sb = Sb[:, 0]
            r = dict(no=no, app=ap, side=sd, fam=fm, rk=key, topn=N, layer=ln, period=per, n=int(len(sp)), days=int((C > 0).sum()), per_day=float(len(sp) / max((C > 0).sum(), 1)),
                     hit=float(y[sp].mean()), be=float(be[sp].mean()), roi=float(ret[sp].mean()), base_n=int(len(bp)), base_hit=float(y[bp].mean()), base_roi=float(ret[bp].mean()))
            if per == "test":
                x = boot(S, C); r["roi_lo"], r["roi_hi"] = float(np.quantile(x, .025)), float(np.quantile(x, .975))
                i = np.flatnonzero((C > 0) | (Cb > 0)); pk = i[rng.integers(0, len(i), (4000, len(i)))]
                up = S[pk].sum(1) / np.maximum(C[pk].sum(1), 1) - Sb[pk].sum(1) / np.maximum(Cb[pk].sum(1), 1)
                r["uplift"] = r["roi"] - r["base_roi"]; r["up_lo"], r["up_hi"] = float(np.quantile(up, .025)), float(np.quantile(up, .975))
                # controls: random players of the same app-side-family days; same-price legs of the same app-days
                allrows = rows[w[day[rows]]]
                by_day = pd.Series(allrows).groupby(day[allrows]).indices
                by_px = pd.Series(allrows).groupby([day[allrows], bucket[allrows]]).indices
                need = pd.Series(day[sp]).value_counts()
                need_px = pd.Series(list(zip(day[sp], bucket[sp]))).value_counts()
                R1 = np.zeros(1000); R2 = np.zeros(1000)
                pdd = {dd: (allrows[ix], pd.factorize(pday[allrows[ix]])[0]) for dd, ix in by_day.items()}
                for dd, k_ in need.items():
                    rr, pl = pdd[dd]; npl = pl.max() + 1
                    order = np.argsort(pl, kind="stable"); st = np.searchsorted(pl[order], np.arange(npl)); cnt = np.bincount(pl, minlength=npl)
                    take = min(k_, npl)
                    who = np.argsort(rng.random((1000, npl)), axis=1)[:, :take]
                    leg = rr[order[st[who] + (rng.random(who.shape) * cnt[who]).astype(int)]]
                    R1 += ret[leg].sum(1)
                for (dd, bb), k_ in need_px.items():
                    rr = allrows[by_px[(dd, bb)]]
                    who = np.argsort(rng.random((1000, len(rr))), axis=1)[:, :min(k_, len(rr))]
                    R2 += ret[rr[who]].sum(1)
                R1 /= len(sp); R2 /= len(sp)
                r.update(rand_mean=float(R1.mean()), rand_p95=float(np.quantile(R1, .95)), p_rand=float((R1 >= r["roi"]).mean()),
                         price_mean=float(R2.mean()), price_p95=float(np.quantile(R2, .95)), p_price=float((R2 >= r["roi"]).mean()))
            out.append(r); log("TEST", json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}))
    with c.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_layer2_test (run_ts timestamptz DEFAULT now(), data jsonb)")
        for r in out: cur.execute("INSERT INTO nba_research.x2_layer2_test (data) VALUES (%s)", (json.dumps(r),))
    log("test done", len(out))

if __name__ == "__main__":
    main()
