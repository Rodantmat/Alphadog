"""X2 projection error (research only, READ-ONLY on every existing table).
Why does the baseline not predict main-line outcomes? Writes only nba_research.x2_projerr_out (text lines).
env: STAGE=sample|all"""
import os, io, time
import numpy as np, pandas as pd, psycopg
from scipy.special import ndtri
from scipy.stats import rankdata

STAGE = os.environ.get("STAGE", "sample")
T0 = time.time()
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
OUT, SEC = [], "init"

def emit(s=""):
    print(s, flush=True)
    OUT.append((SEC, len(OUT), str(s)))

def sec(s):
    global SEC
    SEC = s
    emit("== " + s)

def table(df, floatfmt="%.4f", maxrows=400):
    if df is None or len(df) == 0:
        emit("(empty)"); return
    s = df.head(maxrows).to_csv(index=False, sep="|", float_format=floatfmt)
    for ln in s.strip().split("\n"):
        emit(ln)

def q(sql, params=None):
    with conn.cursor() as cur:
        buf = io.BytesIO()
        if params:
            sql = psycopg.ClientCursor(conn).mogrify(sql, params)
        with cur.copy("COPY (%s) TO STDOUT (FORMAT CSV, HEADER)" % sql) as cp:
            for chunk in cp:
                buf.write(bytes(chunk))
    buf.seek(0)
    return pd.read_csv(buf, low_memory=False)

# ---------------------------------------------------------------- data
if STAGE == "sample":
    MONTHS = [("2026-01-05", "2026-01-19")]
else:
    starts = pd.date_range("2024-10-01", "2026-12-01", freq="MS")
    MONTHS = [(str(a.date()), str((a + pd.offsets.MonthBegin(1)).date())) for a in starts]

LOG_COLS = 'nba_player_id::text pid, game_id::text gid, player_id::text rawpid, season, game_date::date gd, "min"::float mn, pts,reb,ast,fg3m,fg3a,fga,fgm,ftm,fta,oreb,dreb,stl,blk,tov,pf'
gl = pd.concat([q(f"select {LOG_COLS} from nba_stats.player_game_log where season>='2023-24' and \"min\">0"),
                q(f"select {LOG_COLS} from nba_stats.player_game_log_postseason where season>='2023-24' and \"min\">0")])
gl["gd"] = pd.to_datetime(gl["gd"]); gl["pid"] = gl["pid"].astype(str).str.replace("nba_", "")
gl = gl.drop_duplicates(["pid", "gid"]).sort_values(["pid", "gd"]).reset_index(drop=True)
st = pd.concat([q("select player_id::text rawpid, game_id::text gid, is_starter::text s from nba_stats.player_game_starter_status"),
                q("select player_id::text rawpid, game_id::text gid, is_starter::text s from nba_stats.player_game_starter_status_postseason")])
gl = gl.merge(st.drop_duplicates(["rawpid", "gid"]), on=["rawpid", "gid"], how="left")
gl["starter"] = gl["s"].astype(str).str.lower().isin(["t", "true", "1", "1.0"]).astype(float)
gl.loc[gl["s"].isna(), "starter"] = np.nan

def stat_cols(g):
    return {"points": g.pts, "rebounds": g.reb, "assists": g.ast, "threes_made": g.fg3m, "steals": g.stl, "blocks": g.blk, "turnovers": g.tov,
            "pra": g.pts + g.reb + g.ast, "pts_reb": g.pts + g.reb, "pts_ast": g.pts + g.ast, "reb_ast": g.reb + g.ast, "stocks": g.stl + g.blk,
            "fantasy_score": g.pts + 1.2 * g.reb + 1.5 * g.ast + 3 * g.stl + 3 * g.blk - g.tov,
            "fga": g.fga, "fg3a": g.fg3a, "fgm": g.fgm, "ftm": g.ftm, "fta": g.fta, "oreb": g.oreb, "dreb": g.dreb, "personal_fouls": g.pf,
            "two_pointers_made": g.fgm - g.fg3m, "two_pointers_attempted": g.fga - g.fg3a}
STATS = stat_cols(gl)
PROPS = list(STATS)
# naive references, strictly prior games
base = gl[["pid", "gd", "season", "mn", "starter"]].copy()
base["min_season"] = base.groupby(["pid", "season"])["mn"].transform(lambda s: s.shift(1).expanding().mean())
naive = []
for p, v in STATS.items():
    d = base[["pid", "gd"]].copy(); d["v"] = v.values.astype(float)
    g = d.groupby("pid")["v"]
    d["l10mean"] = g.transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    d["l10med"] = g.transform(lambda s: s.shift(1).rolling(10, min_periods=3).median())
    d["smean"] = d.groupby([d.pid, base.season])["v"].transform(lambda s: s.shift(1).expanding(min_periods=3).mean())
    d["prop"] = p
    naive.append(d[["pid", "gd", "prop", "smean", "l10mean", "l10med"]])
naive = pd.concat(naive, ignore_index=True)
naive = naive[naive.gd >= "2024-10-01"].drop_duplicates(["pid", "gd", "prop"])
act = base[["pid", "gd", "mn", "starter", "min_season"]].rename(columns={"mn": "act_min", "starter": "act_starter"}).drop_duplicates(["pid", "gd"])
act = act[act.gd >= "2024-10-01"]

sig = q("""select game_date gd, player_id::text pid, n_season_games, starter_share_l10, min_l5, min_l10, min_trend,
  days_rest, games_since_return, team_games_missed_just_before, tm_vac_min_w, tm_vac_usg_w, tm_out_rot_n_w, inj_status_w,
  opp_def_rtg_std, opp_pace_std, opp_out_n_w, usg_l5, usg_l10 from nba_research.x2_signals_player""")
sig["gd"] = pd.to_datetime(sig["gd"]); sig["pid"] = sig.pid.astype(str).str.replace("nba_", ""); sig = sig.drop_duplicates(["gd", "pid"])
emit(f"logs {len(gl):,} naive {len(naive):,} signals {len(sig):,}  t={time.time()-T0:.0f}s")

def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))

def ladder_median(f, col):
    """f: Over rows (gd,pid,prop,line,p). Median = line where P(over) crosses .5 (logit-linear); also nearest rung for fallback."""
    f = f[["gd", "pid", "prop", "line", col]].dropna().sort_values(["gd", "pid", "prop", "line"])
    f["z"] = logit(f[col])
    k = ["gd", "pid", "prop"]
    f["z"] = f.groupby(k)["z"].cummin()
    nx = f.groupby(k)[["line", "z"]].shift(-1)
    cr = f[(f.z >= 0) & (nx.z < 0)].copy()
    cr["med"] = cr.line + (nx.loc[cr.index, "line"] - cr.line) * (cr.z / (cr.z - nx.loc[cr.index, "z"]))
    cr = cr.drop_duplicates(k)[k + ["med"]]
    f["az"] = f.z.abs()
    near = f.sort_values("az").drop_duplicates(k)[k + ["line", col]].rename(columns={"line": "nl", col: "np"})
    return near.merge(cr, on=k, how="left")[k + ["med", "nl", "np"]]

LEGCOLS = "game_date gd, season, app, player_id, prop, line::float line, left(upper(side),1) side, line_type, playable::text playable, won::text won, stat_actual::float actual, p_mkt::float p_mkt, n_books, sd20::float sd20, min5::float min5, min10::float min10, spread::float spread, b2b::text b2b"
MAIN, ALT, SCOV = [], [], []
for a, b in MONTHS:
    lg = q(f"""select {LEGCOLS} from nba_research.x2_legs where app in ('prizepicks','underdog') and game_date>=%s and game_date<%s
              and line_type in ('regular','goblin','demon','higher_payout','lower_payout') and player_id is not null""", (a, b))
    if not len(lg):
        continue
    lg["gd"] = pd.to_datetime(lg["gd"]); lg["pid"] = lg.player_id.astype("int64").astype(str)
    lg["prop"] = lg.prop.replace({"fantasy_points": "fantasy_score"})
    lg = lg[lg.prop.isin(PROPS) & (lg.playable.astype(str).str[0] != "f")]
    fh = q("""select game_date gd, player_id::text pid, prop, line::float line, left(side,1) side, anchor::float anchor, baseline_hp::float bhp, final_hp::float fhp
              from nba_score.final_hp where game_date>=%s and game_date<%s""", (a, b))
    fh["gd"] = pd.to_datetime(fh["gd"]); fh["pid"] = fh.pid.astype(str).str.replace("nba_", "")
    fh["prop"] = fh.prop.replace({"fantasy_points": "fantasy_score"})
    bh = q("""select game_date gd, player_id::text pid, prop, proj_min::float proj_min, rate36::float rate36 from nba_score.baseline_history
              where game_date>=%s and game_date<%s and proj_min is not null and coalesce(period,'FULL')='FULL'""", (a, b))
    bh["gd"] = pd.to_datetime(bh["gd"]); bh["pid"] = bh.pid.astype(str).str.replace("nba_", "")
    bh = bh.drop_duplicates(["gd", "pid", "prop"])
    ov = fh[fh.side == "O"]
    bm = ladder_median(ov, "bhp").rename(columns={"med": "bmed", "nl": "bnl", "np": "bnp"})
    fm = ladder_median(ov, "fhp").rename(columns={"med": "fmed", "nl": "fnl", "np": "fnp"})
    anc = ov.drop_duplicates(["gd", "pid", "prop"])[["gd", "pid", "prop", "anchor"]]
    nrung = ov.groupby(["gd", "pid", "prop"]).size().rename("nrung").reset_index()
    j = lg.merge(fh[["gd", "pid", "prop", "line", "side", "bhp", "fhp"]].drop_duplicates(["gd", "pid", "prop", "line", "side"]),
                 on=["gd", "pid", "prop", "line", "side"], how="left")
    SCOV.append(j.assign(hit=j.bhp.notna(), whole=(j.line % 1 == 0)).groupby(["season", "app", "line_type", "prop", "whole"]).hit.agg(["size", "sum"]).reset_index())
    reg = j[j.line_type == "regular"].copy()
    # main line per gd/pid/prop/app
    reg["dist"] = (reg.p_mkt - .5).abs().fillna(1.0)
    medl = reg.groupby(["gd", "app", "pid", "prop"]).line.transform("median")
    reg["dist2"] = (reg.line - medl).abs()
    key = reg.sort_values(["dist", "dist2", "line"]).drop_duplicates(["gd", "app", "pid", "prop"])[["gd", "app", "pid", "prop", "line"]]
    reg = reg.merge(key, on=["gd", "app", "pid", "prop", "line"])
    reg = reg.merge(bm, on=["gd", "pid", "prop"], how="left").merge(fm, on=["gd", "pid", "prop"], how="left") \
             .merge(anc, on=["gd", "pid", "prop"], how="left").merge(nrung, on=["gd", "pid", "prop"], how="left").merge(bh, on=["gd", "pid", "prop"], how="left")
    MAIN.append(reg)
    alt = j[(j.line_type != "regular") & j.bhp.notna()]
    ALT.append(alt[["gd", "season", "app", "prop", "side", "line_type", "won", "p_mkt", "bhp", "fhp"]])
    emit(f"month {a}: legs {len(lg):,} final_hp {len(fh):,} main {len(reg):,}  t={time.time()-T0:.0f}s")

M = pd.concat(MAIN, ignore_index=True); A = pd.concat(ALT, ignore_index=True)
del MAIN, ALT
for d in (M, A):
    d["won"] = d.won.astype(str).str[0].str.lower().map({"t": 1.0, "f": 0.0, "1": 1.0, "0": 0.0})

sec("JOIN coverage: share of x2_legs rows with final_hp on the exact line (by season/app/line_type)")
C = pd.concat(SCOV)
c = C[C.line_type == "regular"].groupby(["season", "app", "whole"])[["size", "sum"]].sum().reset_index(); c["rate"] = c["sum"] / c["size"]; table(c)
c = C.groupby(["season", "app", "line_type"])[["size", "sum"]].sum().reset_index(); c["rate"] = c["sum"] / c["size"]; table(c)
c = C[C.line_type == "regular"].groupby(["prop"])[["size", "sum"]].sum().reset_index(); c["rate"] = c["sum"] / c["size"]; table(c)

M = M.merge(naive, on=["pid", "gd", "prop"], how="left").merge(act, on=["pid", "gd"], how="left").merge(sig, on=["gd", "pid"], how="left")
M = M[M.actual.notna() & M.act_min.notna()].reset_index(drop=True)
_pm = M.pivot_table(index=["gd", "app", "pid", "prop", "line"], columns="side", values="p_mkt")
if {"O", "U"} <= set(_pm.columns):
    emit(f"p_mkt side check: mean(p_over + p_under) = {(_pm['O'] + _pm['U']).mean():.4f} on {(_pm['O'] + _pm['U']).notna().sum():,} priced lines")
_calc = pd.Series(np.nan, index=M.index)
_g = gl[["pid", "gd"]]
for _p, _v in STATS.items():
    _k = _g.assign(v=_v.values.astype(float)).drop_duplicates(["pid", "gd"])
    _ix = M.index[M["prop"] == _p]
    if len(_ix):
        _calc.loc[_ix] = M.loc[_ix, ["pid", "gd"]].merge(_k, on=["pid", "gd"], how="left").v.values
emit("stat check: share of rows where log-derived stat equals x2_legs.stat_actual, by prop")
table(pd.DataFrame({"prop": M["prop"], "eq": np.isclose(_calc, M.actual)}).groupby("prop").eq.agg(["size", "mean"]).reset_index())
sd = M.sd20.where(M.sd20 > 0, np.sqrt(M.line + 1.0))
M["sd"] = np.clip(sd, 0.8, None)
# baseline projection: ladder crossing, else invert the nearest rung with the player's sd
for pre in ("b", "f"):
    inv = M[pre + "nl"] + M.sd * ndtri(np.clip(M[pre + "np"].astype(float), .02, .98))
    M[pre + "src"] = np.where(M[pre + "med"].notna(), "ladder", np.where(inv.notna(), "inverted", "none"))
    M[pre + "med"] = M[pre + "med"].fillna(inv).clip(lower=0)
M["B"], M["F"], M["L"] = M.bmed, M.fmed, M.line
M["RAW"] = M.proj_min * M.rate36 / 36.0
M.loc[M["prop"] == "threes_made", "RAW"] = np.nan  # rate36 for threes is not a made-per-36 rate
p_over_mkt = np.where(M.side == "O", M.p_mkt, 1 - M.p_mkt)
M["p_mkt_o"] = p_over_mkt
M["MK"] = (M.L + M.sd * ndtri(np.clip(p_over_mkt, .02, .98))).clip(lower=0)

# one row per player/prop/day (Over row). PrizePicks preferred for the pooled table
O = M[M.side == "O"].copy()
U = M[M.side == "U"]
onlyu = U.merge(O[["gd", "app", "pid", "prop"]], on=["gd", "app", "pid", "prop"], how="left", indicator=True)
onlyu = onlyu[onlyu._merge == "left_only"].drop(columns="_merge")
if len(onlyu):
    o2 = onlyu.copy(); o2["side"] = "O"; o2["won"] = 1 - o2.won
    for c_ in ("bhp", "fhp", "p_mkt"):
        o2[c_] = 1 - o2[c_]
    O = pd.concat([O, o2], ignore_index=True)
O["p_mkt"] = O.p_mkt_o
O["ov"] = np.where(O.actual > O.L, 1.0, np.where(O.actual < O.L, 0.0, np.nan))
O["apri"] = (O.app != "prizepicks").astype(int)
P = O.sort_values("apri").drop_duplicates(["gd", "pid", "prop"]).copy()
P = P[P.B.notna()]
emit(f"main rows {len(M):,}; over rows {len(O):,}; unique player/prop/day with a baseline projection {len(P):,}")

sec("T1 what is anchor / how the projection was recovered")
x = P.dropna(subset=["anchor"])
emit(f"anchor==line share {np.mean(np.isclose(x.anchor, x.L)):.3f}; mean|anchor-line| {np.mean(np.abs(x.anchor-x.L)):.3f}; mean|anchor-B| {np.mean(np.abs(x.anchor-x.B)):.3f}; mean|anchor-RAW| {np.nanmean(np.abs(x.anchor-x.RAW)):.3f}")
table(P.groupby(["season", "bsrc"]).size().rename("n").reset_index())
emit(f"rungs per ladder median {P.nrung.median()}; final projection: mean|F-line| {np.mean(np.abs(P.F-P.L)):.3f} vs mean|B-line| {np.mean(np.abs(P.B-P.L)):.3f}")

PRED = [("line", "L"), ("mktmed", "MK"), ("base", "B"), ("final", "F"), ("raw", "RAW"), ("smean", "smean"), ("l10mean", "l10mean"), ("l10med", "l10med")]
rng = np.random.default_rng(7)

def boot_diff(df, a, b, n=600):
    d = (df[a] - df[b]).groupby(df.gd).agg(["sum", "size"])
    if len(d) < 3:
        return (np.nan, np.nan)
    ix = rng.integers(0, len(d), (n, len(d)))
    v = d["sum"].values[ix].sum(1) / d["size"].values[ix].sum(1)
    return tuple(np.percentile(v, [2.5, 97.5]))

def t1(df, by):
    rows = []
    for k, g in df.groupby(by):
        g = g.dropna(subset=["L", "B", "F", "smean", "l10mean", "l10med"])
        if len(g) < 100:
            continue
        r = dict(zip(by, k if isinstance(k, tuple) else (k,))); r["n"] = len(g)
        for nm, c_ in PRED:
            h = g[g[c_].notna()]
            r["mae_" + nm] = (h.actual - h[c_]).abs().mean()
        g2 = g.assign(eB=(g.actual - g.B).abs(), eL=(g.actual - g.L).abs())
        r["B-L_lo"], r["B-L_hi"] = boot_diff(g2, "eB", "eL")
        for nm, c_ in PRED[1:]:
            h = g[g[c_].notna()]
            e = (h.actual - h[c_]).abs(); l = (h.actual - h.L).abs(); ne = ~np.isclose(e, l)
            r["closer_" + nm] = (e[ne] < l[ne]).mean() if ne.sum() else np.nan
        for nm, c_ in [("line", "L"), ("base", "B"), ("raw", "RAW"), ("smean", "smean")]:
            r["bias_" + nm] = (g[c_] - g.actual).mean()
        for nm, c_ in [("line", "L"), ("mktmed", "MK"), ("base", "B"), ("raw", "RAW"), ("l10mean", "l10mean")]:
            h = g[g[c_].notna()]
            r["corr_" + nm] = np.corrcoef(h[c_], h.actual)[0, 1]
        rows.append(r)
    return pd.DataFrame(rows).sort_values("n", ascending=False) if rows else pd.DataFrame()

def show_t1(res, by):
    if not len(res):
        emit("(empty)"); return
    table(res[by + ["n"] + [f"mae_{n}" for n, _ in PRED] + ["B-L_lo", "B-L_hi"]], "%.3f")
    table(res[by + [f"closer_{n}" for n, _ in PRED[1:]]], "%.3f")
    table(res[by + ["bias_line", "bias_base", "bias_raw", "bias_smean", "corr_line", "corr_mktmed", "corr_base", "corr_raw", "corr_l10mean"]], "%.3f")

sec("T1 MAE / closer-than-line / bias (predicted-actual) / corr, by prop (all seasons)"); show_t1(t1(P, ["prop"]), ["prop"])
sec("T1 same by prop x season"); show_t1(t1(P, ["prop", "season"]), ["prop", "season"])
sec("T1 same by app"); show_t1(t1(O[O.B.notna()], ["app", "prop"]), ["app", "prop"])

def pick_hit(df, col="B"):
    d = df[col] - df.L
    h = np.where(d > 0, df.ov, 1 - df.ov)
    h = np.where((np.abs(d) < 1e-9) | d.isna(), np.nan, h)
    return pd.Series(h, index=df.index)

P["hitB"] = pick_hit(P, "B"); P["hitF"] = pick_hit(P, "F"); P["hitMK"] = pick_hit(P, "MK"); P["hitRAW"] = pick_hit(P, "RAW")
P["dB"] = P.B - P.L; P["adB"] = P.dB.abs(); P["adz"] = P.adB / P.sd
P["bk_units"] = pd.cut(P.adB, [-.001, .5, 1, 2, 3, 1e9], labels=["0-0.5", "0.5-1", "1-2", "2-3", "3+"])
P["bk_sd"] = pd.cut(P.adz, [-.001, .1, .25, .5, .75, 1e9], labels=["0-.1sd", ".1-.25", ".25-.5", ".5-.75", ".75+"])
def hr(df, by):
    g = df.dropna(subset=["hitB"]).groupby(by, observed=True).hitB.agg(["size", "mean"]).reset_index()
    g["se"] = np.sqrt(g["mean"] * (1 - g["mean"]) / g["size"])
    return g.rename(columns={"size": "n", "mean": "hit"})
sec("T1 does baseline-vs-line disagreement pick the winning side: hit rate (n) by size, stat units; side split")
table(hr(P, ["bk_units"])); table(hr(P, ["bk_sd"]))
P["lean"] = np.where(P.dB > 0, "Over", "Under")
table(hr(P, ["lean", "bk_sd"])); table(hr(P, ["season", "bk_sd"]))
sec("T1 hit rate by prop x size (stat units)"); table(hr(P, ["prop", "bk_units"]))
sec("T1 hit rate by prop x size (sd units)"); table(hr(P, ["prop", "bk_sd"]))
sec("T1 share of actual overs (line bias) by prop x season")
table(P.groupby(["prop", "season"]).ov.agg(["size", "mean"]).reset_index())
sec("T1 pick hit rate: base vs final vs raw vs market-implied median, by season")
table(P.groupby("season")[["hitB", "hitF", "hitRAW", "hitMK"]].mean().reset_index())
table(P.groupby("season")[["hitB", "hitF", "hitRAW", "hitMK"]].count().reset_index())

# ------------------------------------------------------------ T2
sec("T2 minutes: projection accuracy (one row per player/day, rows with proj_min)")
D = P[P.proj_min.notna()].drop_duplicates(["gd", "pid"])
rows = []
for s_, g in list(D.groupby("season")) + [("all", D)]:
    g = g.dropna(subset=["min10", "min5", "min_season"])
    rows.append({"season": s_, "n": len(g), **{f"mae_{c_}": (g[c_] - g.act_min).abs().mean() for c_ in ["proj_min", "min5", "min10", "min_season"]},
                 **{f"bias_{c_}": (g[c_] - g.act_min).mean() for c_ in ["proj_min", "min10"]},
                 "share_absdiff6plus": ((g.proj_min - g.act_min).abs() >= 6).mean()})
table(pd.DataFrame(rows), "%.3f")

sec("T2 oracle ceiling: MAE with actual minutes plugged in (base props with proj_min) vs oracle per-minute rate at projected minutes")
rows = []
Pm = P[P.proj_min.notna() & (P.proj_min > 5)]
for k, g in list(Pm.groupby("prop")) + [("ALL", Pm)]:
    g = g.dropna(subset=["min10", "rate36"]); g = g[g.min10 > 5]
    if len(g) < 100:
        continue
    r = g.act_min / g.proj_min
    rows.append({"prop": k, "n": len(g), "mae_base": (g.actual - g.B).abs().mean(), "mae_base_actualmin": (g.actual - g.B * r).abs().mean(),
                 "mae_line": (g.actual - g.L).abs().mean(), "mae_line_actualmin": (g.actual - g.L * g.act_min / g.min10).abs().mean(),
                 "mae_oracle_rate_projmin": (g.actual - g.actual / g.act_min * g.proj_min).abs().mean(),
                 "r2_min_on_errB": np.corrcoef(g.actual - g.B, (g.act_min - g.proj_min) * g.rate36 / 36)[0, 1] ** 2,
                 "r2_min_on_errL": np.corrcoef(g.actual - g.L, (g.act_min - g.min10) * g.rate36 / 36)[0, 1] ** 2})
table(pd.DataFrame(rows), "%.3f")

sec("T2 did the LINE already reflect the minutes change? corr / slope with (actual_min - min_season)")
g = P[P.proj_min.notna()].dropna(subset=["min_season", "smean", "min10"])
dm = g.act_min - g.min_season
for nm, v in [("line-season_mean", (g.L - g.smean) / g.sd), ("base-season_mean", (g.B - g.smean) / g.sd), ("actual-season_mean", (g.actual - g.smean) / g.sd)]:
    emit(f"{nm}: corr with minutes change {np.corrcoef(v, dm)[0,1]:.3f}  slope per 10 min (sd units) {np.polyfit(dm, v, 1)[0]*10:.3f}  n={len(g):,}")
g = P[P.proj_min.notna()]
emit(f"(line-base)/sd vs (actual_min - proj_min): corr {np.corrcoef((g.L - g.B) / g.sd, g.act_min - g.proj_min)[0,1]:.3f} n={len(g):,}")
g2 = g.assign(bk=pd.cut((g.L - g.B) / g.sd, [-99, -.5, -.25, -.1, .1, .25, .5, 99]))
table(g2.groupby("bk", observed=True).apply(lambda t: pd.Series({"n": len(t), "actmin_minus_projmin": (t.act_min - t.proj_min).mean(), "actmin_minus_min10": (t.act_min - t.min10).mean(), "over_line_rate": t.ov.mean(), "resid_actual_minus_line_sd": ((t.actual - t.L) / t.sd).mean()}), include_groups=False).reset_index(), "%.3f")

def yes(s):
    return s.astype(str).str[0].str.lower().isin(["t", "1"])

P["errz"] = (P.actual - P.B).abs() / P.sd
P["large"] = P.errz >= P.groupby("prop").errz.transform(lambda s: s.quantile(.8))
P["eBz"] = (P.actual - P.B).abs() / P.sd; P["eLz"] = (P.actual - P.L).abs() / P.sd
P["aspread"] = P.spread.abs()
defq = P.opp_def_rtg_std.quantile([.2, .8]).values; paceq = P.opp_pace_std.quantile([.2, .8]).values
FAC = {
    "POST minutes surprise |act-min10|>=6": (P.act_min - P.min10).abs() >= 6,
    "POST minutes up >=6 vs min10": (P.act_min - P.min10) >= 6,
    "POST minutes down >=6 vs min10": (P.act_min - P.min10) <= -6,
    "POST minutes collapse <=-12": (P.act_min - P.min10) <= -12,
    "POST started but usually bench": (P.act_starter == 1) & (P.starter_share_l10 < .3),
    "POST benched but usually starter": (P.act_starter == 0) & (P.starter_share_l10 > .7),
    "teammates out >=25 vac min": P.tm_vac_min_w >= 25,
    "teammates out >=50 vac min": P.tm_vac_min_w >= 50,
    "vacated usage top quintile": P.tm_vac_usg_w >= P.tm_vac_usg_w.quantile(.8),
    "usual bench (starter share<.3)": P.starter_share_l10 < .3,
    "usual starter (share>.7)": P.starter_share_l10 > .7,
    "questionable/doubtful/probable himself": P.inj_status_w.isin(["Questionable", "Doubtful", "Probable"]),
    "back to back": yes(P.b2b),
    "rest 3+ days": P.days_rest >= 4,
    "spread >=10 (blowout risk)": P.aspread >= 10,
    "opp defense best quintile": P.opp_def_rtg_std <= defq[0],
    "opp defense worst quintile": P.opp_def_rtg_std >= defq[1],
    "opp pace top quintile": P.opp_pace_std >= paceq[1],
    "opp pace bottom quintile": P.opp_pace_std <= paceq[0],
    "early season (<10 games)": P.n_season_games < 10,
    "return from absence (<=3 games since 3+ out)": (P.games_since_return <= 3) | (P.team_games_missed_just_before >= 2),
    "role change |min5-min10|>=4": (P.min5 - P.min10).abs() >= 4,
    "role up min5-min10>=4": (P.min5 - P.min10) >= 4,
    "role down min5-min10<=-4": (P.min5 - P.min10) <= -4,
    "low minutes player (min10<20)": P.min10 < 20,
    "single book / unpriced": P.n_books.fillna(0) <= 1,
}
sec("T2 causes: prevalence, share of baseline large misses (top 20% |err|/sd per prop), pick hit and errors present vs absent")
rows = []
for nm, f in FAC.items():
    f = f.fillna(False).astype(bool)
    a, b = P[f], P[~f]
    if len(a) < 50:
        continue
    prev = f.mean(); sh = f[P.large].mean()
    rows.append({"factor": nm, "n": len(a), "prev": prev, "share_of_large": sh, "lift": a.large.mean() / b.large.mean(), "excess_share": sh - prev,
                 "hit_pres": a.hitB.mean(), "hit_abs": b.hitB.mean(), "B-L_mae_sd_pres": (a.eBz - a.eLz).mean(), "B-L_mae_sd_abs": (b.eBz - b.eLz).mean(),
                 "(B-L)/sd_pres": (a.dB / a.sd).mean(), "(B-L)/sd_abs": (b.dB / b.sd).mean(),
                 "(act-L)/sd_pres": ((a.actual - a.L) / a.sd).mean(), "(act-L)/sd_abs": ((b.actual - b.L) / b.sd).mean(),
                 "(act-B)/sd_pres": ((a.actual - a.B) / a.sd).mean(), "over_rate_pres": a.ov.mean(), "lean_over_pres": (a.dB > 0).mean()})
table(pd.DataFrame(rows).sort_values("excess_share", ascending=False), "%.3f")

sec("T2 OLS in sd units: what predicts (actual - line) beyond the line, and what explains (base - line). Standardized coefficients")
X = pd.DataFrame({
    "base_minus_line": P.dB / P.sd, "l10mean_minus_line": (P.l10mean - P.L) / P.sd, "smean_minus_line": (P.smean - P.L) / P.sd,
    "min_trend_l5_l10": P.min5 - P.min10, "tm_vac_min": P.tm_vac_min_w, "tm_vac_usg": P.tm_vac_usg_w, "b2b": yes(P.b2b).astype(float),
    "abs_spread": P.aspread, "opp_def_rtg": P.opp_def_rtg_std, "opp_pace": P.opp_pace_std, "return_from_absence": FAC["return from absence (<=3 games since 3+ out)"].fillna(False).astype(float),
    "early_season": FAC["early season (<10 games)"].fillna(False).astype(float), "starter_share": P.starter_share_l10, "mktmed_minus_line": (P.MK - P.L) / P.sd})
X = X.replace([np.inf, -np.inf], np.nan)
def ols(y, cols, label):
    Z = X[cols]; m = y.notna() & Z.notna().all(axis=1)
    if m.sum() < 200:
        return
    Z = Z[m]; s = Z.std().replace(0, 1); Zs = ((Z - Z.mean()) / s).values; Zs = np.c_[np.ones(len(Zs)), Zs]
    yy = y[m].values; beta = np.linalg.lstsq(Zs, yy, rcond=None)[0]; res = yy - Zs @ beta
    XtXi = np.linalg.pinv(Zs.T @ Zs); g = pd.DataFrame(Zs * res[:, None]).groupby(P.gd[m].values).sum().values
    se = np.sqrt(np.diag(XtXi @ (g.T @ g) @ XtXi))
    emit(f"--- {label}: n={m.sum():,} R2={1 - res.var() / yy.var():.4f}")
    table(pd.DataFrame({"var": cols, "coef_per_1sd": beta[1:], "t": beta[1:] / se[1:]}), "%.4f")
feats = [c_ for c_ in X.columns if c_ != "mktmed_minus_line"]
ols((P.actual - P.L) / P.sd, ["base_minus_line"], "actual-line on base-line only")
ols((P.actual - P.L) / P.sd, feats, "actual-line on all pre-game factors")
ols((P.actual - P.L) / P.sd, feats + ["mktmed_minus_line"], "actual-line on factors + market price skew (priced rows)")
ols(P.dB / P.sd, [c_ for c_ in feats if c_ != "base_minus_line"], "base-line on factors")

# ------------------------------------------------------------ T3
def irls(X, y, ridge=1e-6, it=30):
    w = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-np.clip(X @ w, -30, 30))); W = p * (1 - p) + 1e-9
        H = (X * W[:, None]).T @ X + ridge * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - p) - ridge * w); w += step
        if np.abs(step).max() < 1e-7:
            break
    return w

def metrics(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4); n1 = y.sum(); n0 = len(y) - n1
    if n1 < 10 or n0 < 10:
        return None
    w = irls(np.c_[np.ones(len(p)), logit(p)], y)
    r = rankdata(p)
    return {"n": len(y), "slope": w[1], "intercept": w[0], "auc": (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0),
            "brier": np.mean((p - y) ** 2), "logloss": -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)), "base_rate": y.mean(), "mean_p": p.mean()}

def calib(df, by):
    rows = []
    for k, g in df.groupby(by):
        g = g.dropna(subset=["won", "bhp", "fhp"])
        for sub, h in (("all", g), ("priced", g.dropna(subset=["p_mkt"]))):
            for nm in ("bhp", "fhp", "p_mkt"):
                if nm == "p_mkt" and sub == "all":
                    continue
                m = metrics(h[nm].values, h.won.values) if len(h) >= 200 else None
                if m:
                    rows.append({**dict(zip(by, k if isinstance(k, tuple) else (k,))), "set": sub, "pred": nm, **m})
    return pd.DataFrame(rows)

M["alt"] = "main"
A["alt"] = np.where(A.line_type.isin(["goblin", "lower_payout"]), "easy(goblin/low)", "hard(demon/high)")
Am = M.sort_values("app", key=lambda a: (a != "prizepicks")).drop_duplicates(["gd", "pid", "prop", "line", "side"])[["gd", "season", "app", "prop", "side", "won", "p_mkt", "bhp", "fhp", "alt"]]
ALLC = pd.concat([Am, A[Am.columns]], ignore_index=True)
sec("T3 calibration/discrimination main vs alt, pooled by side x season"); table(calib(ALLC, ["alt", "season", "side"]))
sec("T3 by alt-class x prop (both sides pooled, all seasons)"); table(calib(ALLC, ["alt", "prop"]))
sec("T3 main lines by prop x side"); table(calib(Am, ["prop", "side"]))
sec("T3 main lines by prop x side x season (priced set only)"); t = calib(Am, ["prop", "season", "side"]); table(t[t.set == "priced"] if len(t) else t, maxrows=600)

sec("T3 walk-forward blend: logit(over) ~ a + w_base*logit(baseline) + w_mkt*logit(market); train = strictly earlier months")
W = O.dropna(subset=["ov", "bhp", "fhp", "p_mkt"]).sort_values("apri").drop_duplicates(["gd", "pid", "prop"]).sort_values("gd").reset_index(drop=True)
W["mo"] = W.gd.dt.strftime("%Y-%m")
MOS = sorted(W.mo.unique())
def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def wf(g, cols):
    out = np.full(len(g), np.nan); Xg = np.c_[np.ones(len(g)), np.column_stack([logit(g[c_].values) for c_ in cols])]
    y = g.ov.values; mo = g.mo.values
    for m_ in MOS:
        te = mo == m_; tr = mo < m_
        if te.sum() == 0 or tr.sum() < 500:
            continue
        w = irls(Xg[tr], y[tr], ridge=1.0)
        out[te] = 1 / (1 + np.exp(-(Xg[te] @ w)))
    return out

def blend(g, label, rows):
    g = g.reset_index(drop=True)
    if len(g) < 800:
        return
    y = g.ov.values
    r = {"group": label, "n": len(g)}
    for base_col, tag in (("bhp", "base"), ("fhp", "final")):
        Xf = np.c_[np.ones(len(g)), logit(g[base_col]), logit(g.p_mkt)]
        w = irls(Xf, y, ridge=1e-3)
        p = 1 / (1 + np.exp(-(Xf @ w))); H = np.linalg.pinv((Xf * (p * (1 - p))[:, None]).T @ Xf)
        sc = pd.DataFrame(Xf * (y - p)[:, None]).groupby(g.gd.values).sum().values
        se = np.sqrt(np.diag(H @ (sc.T @ sc) @ H))
        r.update({f"w_{tag}": w[1], f"se_{tag}": se[1], f"w_mkt_with_{tag}": w[2]})
    pm, pb, pf = wf(g, ["p_mkt"]), wf(g, ["bhp", "p_mkt"]), wf(g, ["fhp", "p_mkt"])
    pbo = wf(g, ["bhp"])
    ok = ~np.isnan(pm)
    if ok.sum() >= 300:
        r["n_oos"] = int(ok.sum())
        r["ll_const"] = ll(np.full(ok.sum(), y[ok].mean()), y[ok]).mean()
        r["ll_base_only"] = ll(pbo[ok], y[ok]).mean()
        r["ll_mkt"] = ll(pm[ok], y[ok]).mean()
        for tag, pp in (("base", pb), ("final", pf)):
            d = pd.DataFrame({"gd": g.gd[ok], "d": ll(pp[ok], y[ok]) - ll(pm[ok], y[ok])})
            r[f"ll_{tag}+mkt"] = ll(pp[ok], y[ok]).mean()
            s = d.groupby("gd").d.agg(["sum", "size"]); ix = rng.integers(0, len(s), (600, len(s)))
            v = s["sum"].values[ix].sum(1) / s["size"].values[ix].sum(1)
            r[f"d_{tag}_lo"], r[f"d_{tag}_hi"] = np.percentile(v, [2.5, 97.5])
    rows.append(r)

rows = []
blend(W, "ALL", rows)
for k, g in W.groupby("prop"):
    blend(g, k, rows)
for k, g in W.groupby("season"):
    blend(g, "season " + k, rows)
table(pd.DataFrame(rows), "%.5f")

sec("T3b where does baseline add information beyond market: same blend inside situations")
Wk = W[["gd", "pid", "prop"]].merge(P[["gd", "pid", "prop", "adz", "dB"]], on=["gd", "pid", "prop"], how="left")
W["adz"] = Wk.adz.values; W["dB"] = Wk.dB.values
SIT = {"disagree>=.25sd": W.adz >= .25, "disagree>=.5sd": W.adz >= .5, "disagree>=.5sd lean Over": (W.adz >= .5) & (W.dB > 0), "disagree>=.5sd lean Under": (W.adz >= .5) & (W.dB < 0),
       "teammates out>=25": W.tm_vac_min_w >= 25, "teammates out>=50": W.tm_vac_min_w >= 50, "no teammates out (<10)": W.tm_vac_min_w < 10,
       "back to back": yes(W.b2b), "early season": W.n_season_games < 10, "return from absence": (W.games_since_return <= 3) | (W.team_games_missed_just_before >= 2),
       "role change": (W.min5 - W.min10).abs() >= 4, "bench": W.starter_share_l10 < .3, "starter": W.starter_share_l10 > .7, "blowout>=10": W.spread.abs() >= 10,
       "single book": W.n_books <= 1, "3+ books": W.n_books >= 3, "underdog row": W.app == "underdog", "prizepicks row": W.app == "prizepicks"}
rows = []
for nm, f in SIT.items():
    blend(W[f.fillna(False)], nm, rows)
table(pd.DataFrame(rows), "%.5f")

# ------------------------------------------------------------ T4
sec("T4 pre-game board_scored (built before tips) vs later-rebuilt final_hp, 2026-12-17..22")
bs = q("""select game_date gd, app, player_id::text pid, prop, line::float line, left(side,1) side, baseline_hp::float b0, final_hp::float f0, built_at::text built0
          from nba_score.board_scored where game_date between '2026-12-17' and '2026-12-22' and app in ('prizepicks','underdog')""")
fh = q("""select game_date gd, player_id::text pid, prop, line::float line, left(side,1) side, baseline_hp::float b1, final_hp::float f1, built_at::text built1
          from nba_score.final_hp where game_date between '2026-12-17' and '2026-12-22'""")
for d in (bs, fh):
    d["pid"] = d.pid.astype(str).str.replace("nba_", ""); d["gd"] = pd.to_datetime(d.gd)
j = bs.merge(fh, on=["gd", "pid", "prop", "line", "side"])
emit(f"board_scored rows {len(bs):,}, joined to final_hp {len(j):,}")
if len(j):
    t = j.groupby("gd").apply(lambda g: pd.Series({"n": len(g), "built_pre": g.built0.min()[:19], "built_post": g.built1.min()[:19],
        "base_same(<.001)": ((g.b0 - g.b1).abs() < .001).mean(), "base_meanabs": (g.b0 - g.b1).abs().mean(), "base_p99abs": (g.b0 - g.b1).abs().quantile(.99),
        "final_same(<.001)": ((g.f0 - g.f1).abs() < .001).mean(), "final_meanabs": (g.f0 - g.f1).abs().mean()}), include_groups=False).reset_index()
    table(t)
    jj = j.merge(M[["gd", "pid", "prop", "line", "side", "app", "won"]], on=["gd", "app", "pid", "prop", "line", "side"]).dropna(subset=["won"])
    if len(jj) > 100:
        emit(f"main lines graded n={len(jj):,}: logloss base pre {ll(jj.b0, jj.won).mean():.5f} rebuilt {ll(jj.b1, jj.won).mean():.5f}; final pre {ll(jj.f0, jj.won).mean():.5f} rebuilt {ll(jj.f1, jj.won).mean():.5f}")
        ch = jj[(jj.b0 - jj.b1).abs() > .005]
        emit(f"legs where base moved >.005: {len(ch):,}; share moved TOWARD outcome {np.mean(np.where(ch.won==1, ch.b1>ch.b0, ch.b1<ch.b0)) if len(ch) else np.nan:.3f}")
    else:
        emit(f"graded main-line matches in this run: {len(jj)}")

# ------------------------------------------------------------ persist (x2 table only)
with conn.cursor() as cur:
    cur.execute("create table if not exists nba_research.x2_projerr_out (run text, section text, ord int, line text)")
    cur.execute("delete from nba_research.x2_projerr_out where run=%s", (STAGE,))
    with cur.copy("copy nba_research.x2_projerr_out (run,section,ord,line) from stdin") as cp:
        for s_, o_, l_ in OUT:
            cp.write_row((STAGE, s_, o_, l_))
print("done", len(OUT), f"t={time.time()-T0:.0f}s")
