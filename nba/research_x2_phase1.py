#!/usr/bin/env python3
"""
X2 Phase 1 driver: every rank and trailing x app x prop x side x line type, every top N and band i..j, with honesty gates.
Reads nba_research.x2_legs (and optionally x2_signals_player / x2_signals_game). Writes ONLY nba_research.x2_bands,
x2_bands_placebo, x2_bands_packed (rows of this APP + TAG are replaced), and only when WRITE=1.

Run: workflow nba-research-run.yml, script=research_x2_phase1.py, env="APP=underdog WRITE=1".
All env options: nba/research/X2_ENGINE_SPEC.md.
"""
import io
import os
import time
import warnings

import numpy as np
import pandas as pd
import psycopg

import research_x2_engine as E

T0 = time.time()
ENV = os.environ


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def flag(name, default):
    return ENV.get(name, "1" if default else "0") not in ("0", "", "false")


def options():
    kw = dict(maxn=int(ENV.get("MAXN", 100)), min_n=int(ENV.get("MIN_N", 40)), min_days=int(ENV.get("MIN_DAYS", 20)),
              min_period_n=int(ENV.get("MIN_PERIOD_N", 10)), near=float(ENV.get("NEAR", -0.03)), k_placebo=int(ENV.get("K", 20)),
              include_modelled=flag("INCLUDE_MODELLED", False), include_default=flag("INCLUDE_DEFAULT", False),
              include_promo=flag("INCLUDE_PROMO", False), pp_half_only=flag("PP_HALF_ONLY", True),
              exclude_late=flag("EXCLUDE_LATE", False), min_mins_to_tip=float(ENV.get("MIN_MINS", 0)),
              half_life_days=float(ENV.get("HALF_LIFE", 180)), season_factor=float(ENV.get("SEASON_FACTOR", 0.5)),
              b_split=ENV.get("B_SPLIT") or None, band_store=ENV.get("BAND_STORE", "compact"), boot_b=int(ENV.get("BOOT", 1000)),
              wf_min_train_days=int(ENV.get("WF_TRAIN_DAYS", 40)), base_dec=float(ENV["BASE_DEC"]) if ENV.get("BASE_DEC") else None,
              one_line_per_player=flag("ONE_PER_PLAYER", False))
    return E.Opts(**kw)


def read_sql(conn, sql):
    """COPY -> CSV -> pandas (compact for large tables)."""
    buf = io.BytesIO()
    with conn.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER true)") as cp:
        for chunk in cp:
            buf.write(chunk)
    buf.seek(0)
    df = pd.read_csv(buf, low_memory=False)
    for c in df.columns:                                   # postgres booleans arrive as t / f
        if not pd.api.types.is_numeric_dtype(df[c]) and len(df[c].dropna()) and set(df[c].dropna().unique()) <= {"t", "f"}:
            df[c] = df[c].map({"t": True, "f": False})
    return df


def columns_of(conn, table):
    s, t = table.split(".")
    return [r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s "
                                       "ORDER BY ordinal_position", (s, t)).fetchall()]


def where_dates():
    w = ""
    for env, op in (("FROM", ">="), ("TO", "<=")):
        v = ENV.get(env)
        if v:
            pd.Timestamp(v)                                  # validates the date
            w += f" AND game_date {op} '{v}'"
    return w


def load_legs(conn, app, colmap):
    table = ENV.get("TABLE", "nba_research.x2_legs")
    have = columns_of(conn, table)
    want = [a for a in dict(E.COLMAP, **colmap).values() if a in have]
    want += [c for c in ENV.get("EXTRA_RANKS", "").split(",") if c and c in have and c not in want]
    appcol = colmap.get("app", "app")
    return read_sql(conn, f"SELECT {', '.join(want)} FROM {table} WHERE {appcol} = '{app}'" + where_dates())


# signal columns used as extra ranks when SIGNALS=1 (SIGNALS=all takes every numeric column)
PLAYER_SIGNALS = ["min_l3", "min_trend", "role_jump_min", "starter_share_l10", "usg_l5", "usg_trend", "foul_trouble_rate_l20", "days_rest",
                  "travel_km", "tz_change", "opp_pace_l10", "opp_def_rtg_l10", "team_pace_l10", "tm_vac_min_w", "tm_vac_usg_w",
                  "tm_vac_min_new_w", "opp_vac_min_w", "opp_out_def_quality_w"]
GAME_SIGNALS = ["crew_pf_vs_lg", "crew_fta_vs_lg", "crew_pts_vs_lg", "crew_pace_vs_lg", "blowout_p15"]
PROP_SIGNALS = {"sig_l10_mean": "{p}_l10_mean", "sig_l10_med": "{p}_l10_med", "sig_l10_sd": "{p}_l10_sd",
                "sig_venue_mean": "{p}_venue_mean", "sig_vsopp_mean": "{p}_vsopp_mean", "sig_dvp": "dvp_{p}"}


def add_signals(conn, raw, mode):
    """left join of the as-of signal tables; returns (frame, extra rank columns)."""
    if not len(raw):
        return raw, []
    have = columns_of(conn, "nba_research.x2_signals_player")
    if not have:
        log("x2_signals_player absent: no signals")
        return raw, []
    props = sorted(raw["prop"].dropna().unique())
    plain = [c for c in PLAYER_SIGNALS if c in have]
    prop_cols = [t.format(p=p) for t in PROP_SIGNALS.values() for p in props if t.format(p=p) in have]
    if mode == "all":
        skip = {"game_date", "player_id", "season", "game_id", "team_id", "opp_team_id"}
        types = dict(conn.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_schema='nba_research' AND "
                                  "table_name='x2_signals_player'").fetchall())
        perprop = {t.format(p=p) for t in PROP_SIGNALS.values() for p in E_PROPS}
        plain = [c for c in have if c not in skip and c not in perprop and types[c] in ("real", "smallint", "integer", "boolean",
                                                                                         "double precision")]
    cols = list(dict.fromkeys(["game_date", "player_id"] + plain + prop_cols))
    s = read_sql(conn, f"SELECT {', '.join(cols)} FROM nba_research.x2_signals_player WHERE true" + where_dates())
    s = s.drop_duplicates(["game_date", "player_id"])
    s["_pid"] = pd.to_numeric(s.player_id, errors="coerce")
    raw = raw.assign(_pid=pd.to_numeric(raw.player_id, errors="coerce"))
    raw = raw.merge(s.drop(columns="player_id"), on=["game_date", "_pid"], how="left", suffixes=("", "_sig")).drop(columns="_pid")
    extra = []
    new = {}
    for name, tmpl in PROP_SIGNALS.items():
        v = np.full(len(raw), np.nan)
        for p in props:
            c = tmpl.format(p=p)
            if c in raw.columns:
                m = (raw["prop"] == p).values
                v[m] = pd.to_numeric(raw.loc[m, c], errors="coerce").values
        new[name] = v
        extra.append(name)
    for c in plain:
        col = c + "_sig" if c + "_sig" in raw.columns else c
        new["sig_" + c] = pd.to_numeric(raw[col], errors="coerce").astype(float).values
        extra.append("sig_" + c)
    raw = pd.concat([raw.drop(columns=[c for c in set(prop_cols + plain) if c in raw.columns and c not in E.COLMAP]),
                     pd.DataFrame(new, index=raw.index)], axis=1)
    g_have = columns_of(conn, "nba_research.x2_signals_game")
    gc = [c for c in GAME_SIGNALS if c in g_have]
    if gc:
        g = read_sql(conn, f"SELECT game_date, game_id, {', '.join(gc)} FROM nba_research.x2_signals_game WHERE true" + where_dates())
        g = g.drop_duplicates(["game_date", "game_id"]).rename(columns={c: "sig_" + c for c in gc})
        g["_g"] = g.game_id.astype(str).str.lstrip("0")
        raw["_g"] = raw.game_id.astype(str).str.replace(r"\.0$", "", regex=True).str.lstrip("0")
        raw = raw.merge(g.drop(columns="game_id"), on=["game_date", "_g"], how="left").drop(columns="_g")
        extra += ["sig_" + c for c in gc]
    log(f"signals joined: {len(extra)} columns, matched {np.isfinite(new['sig_l10_med']).mean():.0%} of legs on the prop median")
    return raw, extra


E_PROPS = ["points", "rebounds", "assists", "threes_made", "steals", "blocks", "turnovers", "pra", "pts_reb", "pts_ast", "reb_ast",
           "stocks", "fantasy"]

# ---------------------------------------------------------------------------------------------------- output tables
BAND_COLS = ["tag", "app", "level", "prop", "side", "line_type", "rank_key", "kind", "i", "j", "n", "days", "voids", "hit", "avg_mult",
             "roi", "roi_w", "n_eff"] + [f"{a}_{s}" for s in E.ROI_SETS if s != "all" for a in ("roi", "n")] + [
             "bar_pass", "pos_both", "roi_ex3", "boot_lo", "boot_hi", "neigh_pos", "t", "p_raw", "p_by", "null_max_t", "placebo_p"]
SUM_COLS = ["tag", "app", "level", "prop", "side", "line_type", "rank_key", "tests", "real_pos", "plc_pos_mean", "plc_pos_max",
            "p_pos_count", "real_bar", "plc_bar_mean", "plc_bar_max", "p_bar_count", "real_both", "plc_both_mean", "plc_both_max",
            "p_both_count", "max_z", "plc_max_z_mean", "plc_max_z_q95", "wf_folds", "wf_best_n", "wf_best_roi", "wf_pos_n", "wf_pos_roi"]
PACK_COLS = ["tag", "app", "level", "prop", "side", "line_type", "rank_key", "blob"]
TEXT = {"tag", "app", "level", "prop", "side", "line_type", "rank_key", "kind"}
INTS = {"i", "j", "n", "days", "voids", "tests", "real_pos", "real_bar", "real_both", "wf_folds", "wf_best_n", "wf_pos_n"} | {
    f"n_{s}" for s in E.ROI_SETS}
BOOLS = {"bar_pass", "pos_both"}


def ddl(table, cols):
    def typ(c):
        return "text" if c in TEXT else "int" if c in INTS else "boolean" if c in BOOLS else "bytea" if c == "blob" else "real"
    return f"CREATE TABLE IF NOT EXISTS nba_research.{table} (" + ", ".join(f'"{c}" {typ(c)}' for c in cols) + ")"


def clean(v, c):
    if v is None or (isinstance(v, (float, np.floating)) and not np.isfinite(v)):
        return None
    if c in INTS:
        return int(v)
    if c in BOOLS:
        return bool(v)
    if isinstance(v, np.floating):
        return float(v)
    return v


def write(conn, app, tag, tables):
    with conn.transaction():
        with conn.cursor() as cur:
            for table, cols, df in tables:
                cur.execute(ddl(table, cols))
                cur.execute(f"DELETE FROM nba_research.{table} WHERE app = %s AND tag = %s", (app, tag))
                if not len(df):
                    continue
                q = ", ".join(f'"{c}"' for c in cols)
                with cur.copy(f"COPY nba_research.{table} ({q}) FROM STDIN") as cp:
                    for row in df[cols].itertuples(index=False, name=None):
                        cp.write_row([clean(v, c) for v, c in zip(row, cols)])
    for table, _, df in tables:
        size = conn.execute(f"SELECT pg_size_pretty(pg_total_relation_size('nba_research.{table}'))").fetchone()[0]
        log(f"wrote {len(df):,} rows to nba_research.{table} (table now {size})")


def app_summary(summary, bands, family, k):
    """one row (level = rank_key = __ALL__) with the run totals of real vs luck."""
    row = dict(level="__ALL__", prop=E.ALL, side=E.ALL, line_type=E.ALL, rank_key="__ALL__", tests=family)
    for c in ("real_pos", "plc_pos_mean", "real_bar", "plc_bar_mean", "real_both", "plc_both_mean", "wf_best_n", "wf_pos_n"):
        row[c] = summary[c].sum()
    row["max_z"], row["wf_folds"] = summary.max_z.max(), summary.wf_folds.max()
    for c in ("plc_max_z_mean", "plc_max_z_q95"):
        row[c] = summary[c].max()
    for a in ("best", "pos"):
        n = summary[f"wf_{a}_n"]
        row[f"wf_{a}_roi"] = (summary[f"wf_{a}_roi"].fillna(0) * n).sum() / n.sum() if n.sum() else np.nan
    return pd.DataFrame([row])


def show(bands, family):
    pd.set_option("display.width", 250)
    cols = ["level", "prop", "side", "line_type", "rank_key", "i", "j", "n", "days", "hit", "avg_mult", "roi", "roi_2526", "roi_26A",
            "roi_26B", "boot_lo", "roi_ex3", "placebo_p", "p_by"]
    log(f"family {family:,} bands; expected max null t {E.expected_max_null_t(family):.2f}; best real t {bands.t.max():.2f}; "
        f"rows with p_by<=0.05: {(bands.p_by <= 0.05).sum()}")
    for title, sub in (("BAR PASS (A>30%, B>45%)", bands[bands.bar_pass]), ("POSITIVE 2025-26 AND 2026-27", bands[bands.pos_both]),
                       ("BEST ROI", bands)):
        print(f"--- {title}: {len(sub):,} rows; top 15 by bootstrap lower bound", flush=True)
        if len(sub):
            s = sub.sort_values("boot_lo", ascending=False).drop_duplicates(["prop", "side", "line_type", "rank_key"]).head(15)
            print(s[cols].round(3).to_string(index=False), flush=True)


def slip_smoke(df, info, app, R, opts):
    pools = {}
    for name in ("p_mkt", "edge_mkt", "hr10"):
        if name in R:
            for k in (8, 20):
                pools[f"{name}:top{k}"] = E.pool_by_day(df, E.band_mask(df, None, 1, k, "all", score=R[name]), R[name])
    res, _, _, _ = E.run_slip_grid(df, app, info["dates"], pools, compositions=("chunk", "greedy_ev"), k_placebo=opts.k_placebo,
                                   opts=opts)
    if len(res):
        log(f"slip smoke: {len(res)} strategies; walk-forward top10 {res.attrs['walk_forward']}")
        print(res.sort_values("roi", ascending=False).head(15)[["pool", "composition", "structure", "n", "slips", "slips_per_day", "roi",
              "losing_days", "longest_losing_streak", "max_drawdown", "longest_drought", "roi_ex3", "placebo_p"]].round(3).to_string(
              index=False), flush=True)


def main():
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    app = ENV["APP"].strip().lower()
    if app not in E.APP_CFG:
        raise SystemExit(f"APP must be one of {list(E.APP_CFG)}")
    tag = ENV.get("TAG", "p1")
    opts = options()
    colmap = dict(x.split(":", 1) for x in ENV.get("COLMAP", "").split(",") if ":" in x)
    conn = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    raw = load_legs(conn, app, colmap)
    log(f"{app}: {len(raw):,} rows from x2_legs")
    if not len(raw):
        raise SystemExit("no rows for this app")
    extra = [c for c in ENV.get("EXTRA_RANKS", "").split(",") if c]
    mode = ENV.get("SIGNALS", "0")
    if mode != "0":
        raw, sig = add_signals(conn, raw, mode)
        extra += sig
    df, info = E.prepare_legs(raw, app, opts, colmap)
    del raw
    dates = info.pop("dates")
    log(f"prepared: {info} | {dates[0]}..{dates[-1]} | by season {df.season.value_counts().to_dict()} | "
        f"flat ROI all legs {E.leg_pnl(df.y.values, df.dec.values).mean():+.3f}")
    if not len(df):
        raise SystemExit("no usable legs after the gates")
    R = E.rank_registry(df, extra=[c for c in extra if c in df.columns])
    pick = ENV.get("RANKS", "all")
    if pick != "all":
        R = {k: v for k, v in R.items() if any(k == p or k.startswith(p) for p in pick.split(","))}
    levels = tuple(x for x in ENV.get("LEVELS", "psl,sl,l,all").split(",") if x in E.LEVELS)
    log(f"{len(R)} rank / trailing quantities, levels {levels}, K={opts.k_placebo} placebo shuffles")
    eng = E.LegBandEngine(df, dates, opts)
    bands, summary, blobs, family = eng.run(R, levels, log=log)
    log(f"done: {family:,} bands tested, {len(bands):,} rows qualify; totals real vs luck {eng.placebo_totals}")
    if len(summary):
        summary = pd.concat([app_summary(summary, bands, family, opts.k_placebo), summary], ignore_index=True)
        print(summary.head(1).T.to_string(), flush=True)
    if len(bands):
        show(bands, family)
        cap = int(ENV.get("MAX_ROWS", 120000))
        if len(bands) > cap:
            order = bands.sort_values(["bar_pass", "pos_both", "placebo_p", "boot_lo"], ascending=[False, False, True, False]).index[:cap]
            log(f"row cap: keeping {cap:,} of {len(bands):,} rows (every band stays recomputable from x2_bands_packed)")
            bands = bands.loc[order]
    blobs = pd.DataFrame(blobs, columns=["level", "prop", "side", "line_type", "rank_key", "blob"])
    log(f"packed blobs: {len(blobs):,}, {blobs.blob.map(len).sum() / 1e6:.1f} MB")
    if flag("WRITE", False):
        for x in (bands, summary, blobs):
            x["tag"], x["app"] = tag, app
        write(conn, app, tag, [("x2_bands", BAND_COLS, bands.reindex(columns=BAND_COLS)),
                               ("x2_bands_placebo", SUM_COLS, summary.reindex(columns=SUM_COLS)),
                               ("x2_bands_packed", PACK_COLS, blobs.reindex(columns=PACK_COLS))])
    else:
        log("dry run (WRITE=1 to store)")
    if flag("SLIPS", False):
        slip_smoke(df, {"dates": dates}, app, R, opts)
    log("DONE")


if __name__ == "__main__":
    main()
