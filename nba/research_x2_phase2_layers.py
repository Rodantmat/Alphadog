#!/usr/bin/env python3
"""
X2 Phase 2 driver (research only): layers and signals on walk-forward base bands.
Base bands of each test window come from Phase 1 totals of EARLIER periods (nba_research.x2_bands_packed, the lossless companion
of x2_bands; SOURCE=bands) or are recomputed month by month from the leg table (SOURCE=recompute). Every other rank / trailing and
every signal column is stacked as a filter (thresholds = training-window quantiles only), up to 3 conditions.
Writes ONLY nba_research.x2_layers (rows of this APP + TAG are replaced), and only when WRITE=1.

Run: workflow nba-research-run.yml, script=research_x2_phase2_layers.py, env="APP=underdog WRITE=1".
All env options: nba/research/X2_ENGINE_SPEC_P2.md.
"""
import json
import os
import re
import warnings

import numpy as np
import pandas as pd

import research_x2_engine as E
import research_x2_engine_ext as X
import research_x2_phase1 as P1

ENV = os.environ
log = P1.log

DEFAULTS = dict(levels=("psl", "sl", "l", "all"), per_group=2, max_slots=60, min_n=40, min_days=20, min_layer_n=30, beam=40, top=3,
                max_k=3, maxn=100, min_signal_cover=0.3)

PROPS = sorted(P1.E_PROPS, key=len, reverse=True)
PROP_RE = re.compile(r"^(mkt_|pp_|dvp_)?(" + "|".join(PROPS) + r")(_(?:line|books|pover|move|l10_mean|l10_med|l10_min|l10_max|l10_sd|"
                     r"venue_mean|othervenue_mean|vsopp_mean))?$")
LINE_LEVEL = ("{p}_l10_mean", "{p}_l10_med", "{p}_venue_mean", "{p}_vsopp_mean", "mkt_{p}_line", "pp_{p}_line")
SKIP = {"game_date", "player_id", "season", "game_id", "team_id", "opp_team_id", "home_team_id", "away_team_id", "ref1_id", "ref2_id",
        "ref3_id"}
STATUS = {"out": 0, "doubtful": 1, "questionable": 2, "probable": 3, "available": 4, "notlisted": 5}


# ====================================================================================== signal features (pure)
def _numeric(frame):
    """numeric view of a signal table: booleans and injury statuses become numbers, position becomes three flags, other text is
    dropped; a column with an end-of-window twin (name_w) is dropped in favour of the twin (that is what is known at bet time)."""
    out = {}
    for c in frame.columns:
        if c in SKIP or c + "_w" in frame.columns:
            continue
        v = frame[c]
        if pd.api.types.is_bool_dtype(v) or pd.api.types.is_numeric_dtype(v):
            out[c] = v.astype("float32").values
        elif c.startswith("inj_status"):
            out[c] = v.astype(str).str.lower().str.replace(r"[^a-z]", "", regex=True).map(STATUS).astype("float32").values
        elif c == "position":
            for p in "GFC":
                out["position_" + p] = np.where(v.notna(), v.astype(str).str.upper().str.contains(p), np.nan).astype("float32")
        else:
            vals = set(v.dropna().astype(str).unique())
            if vals and vals <= {"t", "f", "True", "False"}:
                out[c] = v.map({"t": 1, "f": 0, "True": 1, "False": 0, True: 1, False: 0}).astype("float32").values
    return pd.DataFrame(out, index=frame.index)


def _gid(s):
    return s.astype(str).str.replace(r"\.0$", "", regex=True).str.lstrip("0")


def _take(table, rows):
    """rows of table (float32) by position; -1 = no match -> NaN."""
    a = table[np.maximum(rows, 0)].copy()
    a[rows < 0] = np.nan
    return a


def signal_features(legs, player, game):
    """leg-aligned matrix of every signal column. player join: game_date + numeric player_id; game join: game_date + game_id.
    Per-prop columns collapse to the leg's own prop; level-type ones also as a side-signed distance from the line; home_/away_
    game columns become own_/opp_. -> (float32 legs x F, names)."""
    n = len(legs)
    date = pd.to_datetime(legs.game_date).dt.strftime("%Y-%m-%d").values
    over = np.where(legs.side.values == "O", 1.0, -1.0).astype(np.float32)
    line = legs.line.values.astype(np.float32)
    names, cols = [], []

    def add(name, v):
        names.append(name)
        cols.append(np.asarray(v, np.float32))

    if player is not None and len(player):
        p = player.copy()
        p["game_date"] = pd.to_datetime(p.game_date).dt.strftime("%Y-%m-%d")
        p["_pid"] = pd.to_numeric(p.player_id.astype(str).str.replace("nba_", "", regex=False), errors="coerce")
        p = p[p._pid.notna()].drop_duplicates(["game_date", "_pid"]).reset_index(drop=True)
        key = pd.MultiIndex.from_arrays([p.game_date, p._pid.astype(np.int64)])
        lid = pd.to_numeric(legs.player_id, errors="coerce").fillna(-1).astype(np.int64)
        rows = key.get_indexer(pd.MultiIndex.from_arrays([date, lid]))
        num = _numeric(p.drop(columns="_pid"))
        groups, plain = {}, []
        for c in num.columns:
            m = PROP_RE.match(c)
            if m:
                groups.setdefault((m.group(1) or "") + "{p}" + (m.group(3) or ""), {})[m.group(2)] = c
            else:
                plain.append(c)
        M = num[plain].to_numpy(np.float32)
        A = _take(M, rows)
        for k, c in enumerate(plain):
            add("sig:" + c, A[:, k])
        prop = legs["prop"].values.astype(str)
        for tmpl, by_prop in sorted(groups.items()):
            v = np.full(n, np.nan, np.float32)
            for pr, c in by_prop.items():
                sel = np.flatnonzero(prop == pr)
                if len(sel):
                    v[sel] = _take(num[c].to_numpy(np.float32)[:, None], rows[sel])[:, 0]
            label = tmpl.replace("{p}", "prop")
            add("sig:" + label, v)
            if tmpl in LINE_LEVEL:
                add("sig:" + label + "_vs_line", over * (v - line))
    if game is not None and len(game):
        g = game.copy()
        g["game_date"] = pd.to_datetime(g.game_date).dt.strftime("%Y-%m-%d")
        g["_g"] = _gid(g.game_id)
        g = g.drop_duplicates(["game_date", "_g"]).reset_index(drop=True)
        key = pd.MultiIndex.from_arrays([g.game_date, g._g])
        rows = key.get_indexer(pd.MultiIndex.from_arrays([date, _gid(legs.game_id).values]))
        num = _numeric(g.drop(columns="_g"))
        A = _take(num.to_numpy(np.float32), rows)
        at = {c: k for k, c in enumerate(num.columns)}
        home = legs.is_home.values.astype(np.float32) if "is_home" in legs.columns else np.full(n, np.nan, np.float32)
        for c in num.columns:
            if c.startswith("away_") and "home_" + c[5:] in at:
                continue
            if c.startswith("home_") and "away_" + c[5:] in at:
                h, a = A[:, at[c]], A[:, at["away_" + c[5:]]]
                for lab, x, y in (("own", h, a), ("opp", a, h)):
                    add(f"gm:{lab}_{c[5:]}", np.where(home == 1, x, np.where(home == 0, y, np.nan)))
            else:
                add("gm:" + c, A[:, at[c]])
    M = np.column_stack(cols) if cols else np.zeros((n, 0), np.float32)
    return M, names


def feature_matrix(ctx, sig=None, sig_names=()):
    """ranks / trailings then signals -> (names, float32 legs x columns)."""
    names = list(ctx.R) + list(sig_names)
    M = np.empty((ctx.N, len(names)), np.float32)
    for k, v in enumerate(ctx.R.values()):
        M[:, k] = v
    if len(sig_names):
        M[:, len(ctx.R):] = sig
    return names, M


# ====================================================================================== layer search, walk-forward
class _Acc:
    """per-day totals of one policy (or of one of its neighbour variants) stitched over test folds."""

    def __init__(self, D, S):
        self.p, self.n = np.zeros((D, S), np.float32), np.zeros(D, np.float32)
        self.bp, self.bn = np.zeros((D, S), np.float32), np.zeros(D, np.float32)
        self.wins = self.live = 0
        self.folds = 0


def _by_day(ctx, idx):
    d = ctx.d[idx]
    n = np.bincount(d, minlength=ctx.D).astype(np.float32)
    p = np.zeros((ctx.D, ctx.K + 1), np.float32)
    np.add.at(p, d, ctx.pnl[idx])
    return p, n


def _roi(p, n):
    s = n.sum()
    return p.sum(0) / s if s else np.full(p.shape[1], np.nan)


def run_layers(ctx, names, M, specs, folds, opts=None, progress=None):
    """specs: walk-forward base bands (select_bases_*). -> frame: one row per slot x choice x fold (choice 0 = base without
    layers), plus fold='WF' rows with the stitched test results and one __RUN__ row."""
    o = dict(DEFAULTS, **(opts or {}))
    col = {c: k for k, c in enumerate(names)}
    fold_of = {f["fold"]: f for f in folds}
    cache, rows, acc, nbr = {}, [], {}, {}
    y = ctx.Y[0]
    for si, spec in enumerate(sorted(specs, key=lambda s: (s["fold"], s["slot"]))):
        f = fold_of[spec["fold"]]
        train_d, test_d = X.fold_days(ctx.dates, f)
        train, test = train_d[ctx.d], test_d[ctx.d]
        base = ctx.band_mask(spec)
        tr, te = np.flatnonzero(base & train), np.flatnonzero(base & test)
        gkey = (spec["fold"], spec["level"], spec["prop"], spec["side"], spec["line_type"])
        if gkey not in cache:
            if len(cache) and next(iter(cache))[0] != spec["fold"]:
                cache.clear()
            uni = np.flatnonzero(ctx.group_mask(spec["level"], spec["prop"], spec["side"], spec["line_type"]) & train)
            cache[gkey] = (uni, X.column_profile(M, uni), {})
        uni, profile, memo = cache[gkey]
        skip = {col[spec["rank_key"]]} if spec["rank_key"] in col else set()
        C, meta = X.build_conditions(M, profile, tr, o["min_layer_n"], skip)
        recipes, info = X.stack_search(C, meta, ctx.pnl[tr], y[tr], o["min_layer_n"], o["max_k"], o["beam"], o["top"])
        base_tr = dict(conds=[], n=len(tr), roi=info["base_roi"], uplift=0.0, placebo_p=float("nan"))
        bp, bn = _by_day(ctx, te)
        for choice, r in enumerate([base_tr] + recipes):
            conds = r["conds"]
            idx = te[X.cond_mask(M, te, conds, uni, memo)] if conds else te
            p, n = _by_day(ctx, idx)
            up = _roi(p, n) - _roi(bp, bn)
            yy = y[idx]
            key = (spec["slot"], choice)
            a = acc.setdefault(key, _Acc(ctx.D, ctx.K + 1))
            a.p += p
            a.n += n
            a.bp += bp
            a.bn += bn
            a.wins += int((yy == 1).sum())
            a.live += int((yy >= 0).sum())
            a.folds += 1
            rows.append(dict(
                fold=spec["fold"], test_from=f["test_from"], test_to=f["test_to"], slot=spec["slot"], choice=choice,
                level=spec["level"], prop=spec["prop"], side=spec["side"], line_type=spec["line_type"], rank_key=spec["rank_key"],
                i=spec["i"], j=spec["j"], layers=json.dumps([[names[c], op, q] for c, op, q in conds]), k=len(conds),
                n_train=r["n"], roi_train=r["roi"], base_roi_train=info["base_roi"], uplift_train=r["uplift"],
                placebo_p_train=r["placebo_p"], p_best_search=info["p_search"] if conds else np.nan, n_test=len(idx),
                hit_test=(yy == 1).sum() / max((yy >= 0).sum(), 1), roi_test=_roi(p, n)[0], base_n_test=len(te),
                base_roi_test=_roi(bp, bn)[0], uplift_test=up[0],
                placebo_p_test=((up[1:] >= up[0]).sum() + 1) / (ctx.K + 1) if conds and len(idx) and ctx.K else np.nan))
            if conds:
                for label, (s2, c2) in X.neighbour_variants(spec, conds).items():
                    j2 = te if (s2["i"], s2["j"]) == (spec["i"], spec["j"]) else np.flatnonzero(ctx.band_mask(s2) & test)
                    j2 = j2[X.cond_mask(M, j2, c2, uni, memo)]
                    v = nbr.setdefault(key, {}).setdefault(label, np.zeros(4))
                    v += (ctx.pnl[j2, 0].sum(), len(j2), bp[:, 0].sum(), bn.sum())
        if progress and (si % 50 == 49 or si == len(specs) - 1):
            progress(f"layers: {si + 1}/{len(specs)} slot-folds, {len(rows):,} rows")
    test_any = np.zeros(ctx.D, bool)
    for f in folds:
        test_any |= X.fold_days(ctx.dates, f)[1]
    wf, ups, null_pos, real_pos, daily = [], [], np.zeros(ctx.K), 0, []
    for (slot, choice), a in sorted(acc.items()):
        p, n, bp, bn = a.p[test_any], a.n[test_any], a.bp[test_any], a.bn[test_any]
        roi, broi = _roi(p, n), _roi(bp, bn)
        up = roi - broi
        lo, hi = E.block_bootstrap_ci(p[:, :1], n[:, None], 7, 1000) if n.sum() else (np.array([np.nan]), np.array([np.nan]))
        ex3 = E.roi_ex_best(p[:, :1], n[:, None], 3)[0] if len(n) > 3 else np.nan
        nv = [v[0] / v[1] - v[2] / v[3] > 0 for v in nbr.get((slot, choice), {}).values() if v[1] and v[3]]
        level, prop, side, lt, _ = slot.split("|")
        wf.append(dict(fold="WF", test_from=folds[0]["test_from"], test_to=folds[-1]["test_to"], slot=slot, choice=choice,
                       level=level, prop=prop, side=side, line_type=lt, n_test=int(n.sum()), hit_test=a.wins / max(a.live, 1),
                       roi_test=roi[0], base_n_test=int(bn.sum()), base_roi_test=broi[0], uplift_test=up[0],
                       placebo_p_test=((up[1:] >= up[0]).sum() + 1) / (ctx.K + 1) if choice and ctx.K else np.nan,
                       boot_lo=lo[0], boot_hi=hi[0], roi_ex3=ex3, neigh_pos=float(np.mean(nv)) if nv else np.nan, folds=a.folds))
        if choice and n.sum() >= o["min_layer_n"]:
            real_pos += up[0] > 0
            null_pos += np.nan_to_num(up[1:], nan=-1.0) > 0
            daily.append(a.p[test_any, 0])
    out = pd.DataFrame(rows + wf)
    if wf:
        run = dict(fold="WF", slot="__RUN__", choice=-1, n_test=int(real_pos), folds=len(folds))
        if ctx.K:
            run["placebo_p_test"] = X.run_placebo_p(real_pos, null_pos)
        if daily:
            rc = X.reality_check(np.array(daily).T, B=1000)
            run.update(p_rc=rc["p_rc"], p_spa=rc["p_spa"])
        out = pd.concat([out, pd.DataFrame([run])], ignore_index=True)
    return out


INT_COLS = ["choice", "i", "j", "k", "n_train", "n_test", "base_n_test", "folds"]
TEXT_COLS = ["fold", "test_from", "test_to", "slot", "level", "prop", "side", "line_type", "rank_key", "layers"]
REAL_COLS = ["roi_train", "base_roi_train", "uplift_train", "placebo_p_train", "p_best_search", "hit_test", "roi_test",
             "base_roi_test", "uplift_test", "placebo_p_test", "boot_lo", "boot_hi", "roi_ex3", "neigh_pos", "p_rc", "p_spa"]


def typed(out):
    """fixed column set and dtypes for x2_layers."""
    out = out.reindex(columns=["source"] + TEXT_COLS + INT_COLS + REAL_COLS)
    for c in INT_COLS:
        out[c] = out[c].astype("Int64")
    for c in REAL_COLS:
        out[c] = out[c].astype(float)
    for c in ["source"] + TEXT_COLS:
        out[c] = out[c].astype(object).where(out[c].notna(), None)
    return out.astype({c: object for c in INT_COLS}).replace({pd.NA: None})


# ====================================================================================== driver
UD_DEFAULT_SEASONS = ("2024-07-01", "2026-06-30")          # 2024-25 and 2025-26
UD_DEFAULT_HAIRCUT = 0.017                                   # sensitivity on those modifiers (X2_UD_REGULAR_AUDIT)
UD_DEFAULT_NOTE = ("UD default regular lines 2024-26 taken at 1.0x; that era's table was smaller (2-pick 3x), so grading at "
                   "today's table means today's product on past boards")


def admit_ud_default(raw, colmap=None):
    """Underdog only (X2_UD_REGULAR_AUDIT): 2024-25 / 2025-26 rows with mult_src default, line_type regular and not is_alt are
    real 1.0x legs. They are relabelled so the engine's default gate (INCLUDE_DEFAULT stays off) lets exactly this subset
    through; every other default row stays excluded. Adds ud_def = 1 on the admitted rows."""
    cm = dict(E.COLMAP, **(colmap or {}))
    need = [cm[c] for c in ("game_date", "line_type", "mult_src", "mult", "is_alt")]
    src = cm["mult_src"]
    if src not in raw.columns or not (raw[src] == "default").any():
        return raw.assign(ud_def=np.float32(0))
    miss = [c for c in need if c not in raw.columns]
    if miss:
        raise ValueError(f"cannot apply the Underdog default-line rule, columns missing: {miss}")
    day = pd.to_datetime(raw[cm["game_date"]]).dt.strftime("%Y-%m-%d")
    alt = raw[cm["is_alt"]].map(lambda v: str(v).strip().lower() not in ("false", "f", "0", "0.0"))   # unknown counts as alt
    m = ((raw[cm["mult_src"]] == "default") & (raw[cm["line_type"]] == "regular") & ~alt.astype(bool)
         & (day >= UD_DEFAULT_SEASONS[0]) & (day <= UD_DEFAULT_SEASONS[1])).to_numpy()
    raw = raw.copy()
    raw.loc[m, cm["mult"]] = 1.0
    raw.loc[m, cm["mult_src"]] = "table_constant"
    raw["ud_def"] = m.astype(np.float32)
    return raw


def ud_default_on(app):
    return app == "underdog" and ENV.get("UD_DEFAULT_REGULAR", "1") != "0"


def prepare_context(conn, app, opts):
    """leg table -> Ctx with the same rank registry Phase 1 builds (same gates and SIGNALS switch)."""
    colmap = dict(x.split(":", 1) for x in ENV.get("COLMAP", "").split(",") if ":" in x)
    raw = P1.load_legs(conn, app, colmap)
    log(f"{app}: {len(raw):,} rows from x2_legs")
    if not len(raw):
        raise SystemExit("no rows for this app")
    if ud_default_on(app):
        raw = admit_ud_default(raw, colmap)
        log(f"Underdog default regular lines admitted at 1.0x: {int(raw.ud_def.sum()):,}. {UD_DEFAULT_NOTE}")
    extra = [c for c in ENV.get("EXTRA_RANKS", "").split(",") if c]
    if ENV.get("SIGNALS", "0") != "0":
        raw, sig = P1.add_signals(conn, raw, ENV["SIGNALS"])
        extra += sig
    df, info = E.prepare_legs(raw, app, opts, colmap)
    del raw
    if not len(df):
        raise SystemExit("no usable legs after the gates")
    dates = info.pop("dates")
    log(f"prepared: {info} | {dates[0]}..{dates[-1]}")
    R = E.rank_registry(df, extra=[c for c in extra if c in df.columns])
    # float64 kept: a narrower type would change tie order and so the Phase 1 bands
    ctx = X.Ctx(df, dates, R, int(ENV.get("K", 20)))
    return ctx


def load_signal_matrix(conn, ctx):
    have_p = P1.columns_of(conn, "nba_research.x2_signals_player")
    have_g = P1.columns_of(conn, "nba_research.x2_signals_game")
    if not have_p and not have_g:
        log("signal tables absent: ranks only")
        return feature_matrix(ctx)
    w = P1.where_dates()
    player = P1.read_sql(conn, f"SELECT * FROM nba_research.x2_signals_player WHERE true{w}") if have_p else None
    game = P1.read_sql(conn, f"SELECT * FROM nba_research.x2_signals_game WHERE true{w}") if have_g else None
    M, names = signal_features(ctx.df, player, game)
    cover = np.isfinite(M).mean(0) if len(names) else np.zeros(0)
    keep = cover >= float(ENV.get("MIN_COVER", DEFAULTS["min_signal_cover"]))
    log(f"signals: {len(names)} columns built, {int(keep.sum())} with coverage >= {DEFAULTS['min_signal_cover']}; "
        f"legs matched to a player row {np.isfinite(M[:, 0]).mean() if len(names) else 0:.0%}")
    return feature_matrix(ctx, M[:, keep], [n for n, k in zip(names, keep) if k])


def pick_bases(conn, ctx, app, o):
    source = ENV.get("SOURCE", "bands")
    if source == "bands" and ud_default_on(app) and ENV.get("BANDS_INCLUDE_DEFAULT", "0") != "1":
        raise SystemExit("Underdog: these legs include the default regular lines, Phase 1 bands built without them rank a different "
                         "board. Use SOURCE=recompute, or run Phase 1 with INCLUDE_DEFAULT=1 and set BANDS_INCLUDE_DEFAULT=1, "
                         "or set UD_DEFAULT_REGULAR=0")
    if source == "bands":
        tag = ENV.get("BANDS_TAG", "p1")
        if not P1.columns_of(conn, "nba_research.x2_bands_packed"):
            raise SystemExit("x2_bands_packed does not exist: run Phase 1 with WRITE=1 first, or SOURCE=recompute")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", tag):
            raise SystemExit("bad BANDS_TAG")
        cur = conn.execute("SELECT level, prop, side, line_type, rank_key, blob FROM nba_research.x2_bands_packed WHERE app=%s AND "
                           "tag=%s", (app, tag))
        packed = pd.DataFrame(cur.fetchall(), columns=["level", "prop", "side", "line_type", "rank_key", "blob"])
        packed = packed[packed.level.isin(o["levels"])]
        if not len(packed):
            raise SystemExit(f"no packed bands for {app} tag {tag}")
        folds = X.period_folds(ctx.dates, ctx.day_per)
        log(f"phase 1 packed group-ranks: {len(packed):,}; folds {[f['fold'] for f in folds]}")
        specs = X.select_bases_packed(ctx, packed, folds, o["min_n"], o["min_days"], o["per_group"], o["max_slots"], log=log)
    elif source == "recompute":
        folds = X.month_folds(ctx.dates, int(ENV.get("WF_TRAIN_DAYS", 40)))
        log(f"month folds: {[f['fold'] for f in folds]}")
        pick = ENV.get("RANKS", "all")
        ranks = None if pick == "all" else [k for k in ctx.R if any(k.startswith(p) for p in pick.split(","))]
        specs = X.select_bases_recompute(ctx, folds, o["levels"], ranks, o["min_n"], o["min_days"], o["maxn"], o["per_group"],
                                         o["max_slots"], log=log)
    else:
        raise SystemExit("SOURCE must be bands or recompute")
    return specs, folds, source


def options_from_env():
    o = dict(DEFAULTS)
    for env, key in (("BASES_PER_GROUP", "per_group"), ("MAX_SLOTS", "max_slots"), ("MIN_N", "min_n"), ("MIN_DAYS", "min_days"),
                     ("MIN_LAYER_N", "min_layer_n"), ("BEAM", "beam"), ("TOP", "top"), ("MAX_K", "max_k"), ("MAXN", "maxn")):
        if ENV.get(env):
            o[key] = int(ENV[env])
    if ENV.get("LEVELS"):
        o["levels"] = tuple(x for x in ENV["LEVELS"].split(",") if x in E.LEVELS)
    return o


def main():
    import psycopg
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    app = ENV["APP"].strip().lower()
    if app not in E.APP_CFG:
        raise SystemExit(f"APP must be one of {list(E.APP_CFG)}")
    tag, o = ENV.get("TAG", "p2"), options_from_env()
    conn = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    ctx = prepare_context(conn, app, P1.options())
    specs, folds, source = pick_bases(conn, ctx, app, o)
    if not folds or not specs:
        raise SystemExit(f"no walk-forward base bands ({len(folds)} folds, {len(specs)} bases): more history or lower MIN_N / MIN_DAYS")
    log(f"{len(specs)} base bands over {len(folds)} folds (source={source})")
    names, M = load_signal_matrix(conn, ctx)
    log(f"{len(names)} filter columns; searching")
    out = run_layers(ctx, names, M, specs, folds, o, progress=log)
    out["source"] = source
    wf = out[(out.fold == "WF") & (out.slot != "__RUN__")]
    pd.set_option("display.width", 250)
    for c in (0, 1):
        s = wf[wf.choice == c]
        log(f"choice {c}: {len(s)} policies, test legs {int(s.n_test.sum()):,}, pooled ROI "
            f"{(s.roi_test.fillna(0) * s.n_test).sum() / max(s.n_test.sum(), 1):+.3f}")
    print(wf[wf.choice > 0].sort_values("boot_lo", ascending=False).head(20)[
        ["slot", "choice", "n_test", "hit_test", "roi_test", "base_roi_test", "uplift_test", "placebo_p_test", "boot_lo", "roi_ex3",
         "neigh_pos"]].round(3).to_string(index=False), flush=True)
    print(typed(out).query("slot == '__RUN__'")[["n_test", "placebo_p_test", "p_rc", "p_spa"]].to_string(index=False), flush=True)
    if P1.flag("WRITE", False):
        write_layers(conn, typed(out), app, tag)
    else:
        log("dry run (WRITE=1 to store)")
    log("DONE")


def write_layers(conn, out, app, tag):
    frame = out.copy()
    for c in INT_COLS:
        frame[c] = pd.array(frame[c], dtype="Int64")
    frame.insert(0, "app", app)
    frame.insert(0, "tag", tag)
    X.write_table(conn, "x2_layers", frame, app, tag, log)


# ====================================================================================== unit tests
def run_tests():
    legs = pd.DataFrame(dict(game_date=["2026-11-01"] * 4, player_id=[1, 1, 2, 3], game_id=["0022600001"] * 4,
                             prop=["points", "rebounds", "points", "points"], line=[10.5, 5.5, 20.5, 8.5], side=["O", "U", "U", "O"],
                             is_home=[1.0, 1.0, 0.0, np.nan]))
    player = pd.DataFrame(dict(game_date=["2026-11-01"] * 2, player_id=["1", "2"], points_l10_mean=[14.0, 18.0],
                               rebounds_l10_mean=[7.0, 3.0], dvp_points=[1.1, 0.9], dvp_rebounds=[1.2, 0.8], min_l3=[30.0, 20.0],
                               inj_status=["Out", None], inj_status_w=["Probable", "NotListed"], position=["G", "C"],
                               prev_city=["x", "y"], mkt_points_line=[11.5, None]))
    game = pd.DataFrame(dict(game_date=["2026-11-01"], game_id=["22600001"], home_pace_l10=[101.0], away_pace_l10=[97.0],
                             total=[230.0]))
    M, names = signal_features(legs, player, game)
    at = {n: M[:, k] for k, n in enumerate(names)}
    assert np.allclose(at["sig:prop_l10_mean"], [14, 7, 18, np.nan], equal_nan=True)
    assert np.allclose(at["sig:prop_l10_mean_vs_line"], [3.5, -1.5, 2.5, np.nan], equal_nan=True)
    assert np.allclose(at["sig:dvp_prop"], [1.1, 1.2, 0.9, np.nan], equal_nan=True)
    assert np.allclose(at["sig:mkt_prop_line_vs_line"], [1.0, np.nan, np.nan, np.nan], equal_nan=True)
    assert "sig:inj_status" not in at and np.allclose(at["sig:inj_status_w"][:3], [3, 3, 5]) and "sig:prev_city" not in at
    assert np.allclose(at["gm:own_pace_l10"], [101, 101, 97, np.nan], equal_nan=True)
    assert np.allclose(at["gm:opp_pace_l10"], [97, 97, 101, np.nan], equal_nan=True) and np.allclose(at["gm:total"], 230)
    print("ok  signal join: keys, per-prop collapse, line distance, own/opp, window twin replaces later report")

    # end to end on synthetic legs with a planted signal that lifts under legs
    rng = np.random.default_rng(5)
    raw = E.synthetic(30000, 90)
    sig = rng.random(len(raw)).astype(np.float32)
    lift = (sig > 0.75) & (raw.side == "U") & raw.won.notna()
    raw.loc[lift & (rng.random(len(raw)) < 0.5), "won"] = 1.0
    raw["planted"] = sig
    df, info = E.prepare_legs(raw, "underdog", E.Opts(), trailing=False)
    R = E.rank_registry(df.drop(columns="planted"))
    R = {k: R[k] for k in ("p_mkt", "edge_mkt", "hr10", "mult_lo")}
    ctx = X.Ctx(df, info["dates"], R, 5)
    folds = X.month_folds(info["dates"], 40)
    specs = X.select_bases_recompute(ctx, folds, ("sl",), per_group=1, max_slots=6)
    assert specs and all(s["test_from"] > info["dates"][39] for s in specs)
    names, M = feature_matrix(ctx, df[["planted"]].to_numpy(np.float32), ["sig:planted"])
    out = run_layers(ctx, names, M, specs, folds, dict(min_layer_n=30, beam=8, top=2))
    wf = out[(out.fold == "WF") & (out.slot.str.contains(r"\|U\|", na=False))]
    best = wf[wf.choice == 1]
    assert len(best) and best.uplift_test.mean() > 0.05, best
    used = out[(out.choice == 1) & out.slot.str.contains(r"\|U\|", na=False) & (out.fold != "WF")].layers
    assert used.str.contains("sig:planted").mean() >= 0.5, used.tolist()
    base = out[(out.choice == 0) & (out.fold != "WF")]
    assert (base.n_test == base.base_n_test).all() and (base.uplift_test.fillna(0) == 0).all()
    assert (out.slot == "__RUN__").sum() == 1 and len(typed(out.assign(source="t")).columns) == 1 + len(TEXT_COLS + INT_COLS + REAL_COLS)

    # no look-ahead: flipping every outcome from the last fold on changes neither the bases nor the recipes chosen for it
    last = folds[-1]["test_from"]
    raw2 = raw.copy()
    m = raw2.game_date >= last
    raw2.loc[m, "won"] = 1 - raw2.loc[m, "won"]
    df2, info2 = E.prepare_legs(raw2, "underdog", E.Opts(), trailing=False)
    ctx2 = X.Ctx(df2, info2["dates"], {k: ctx.R[k] for k in ctx.R}, 5)
    specs2 = X.select_bases_recompute(ctx2, folds, ("sl",), per_group=1, max_slots=6)
    assert [s for s in specs2 if s["fold"] == folds[-1]["fold"]] == [s for s in specs if s["fold"] == folds[-1]["fold"]]
    out2 = run_layers(ctx2, names, M, specs2, folds, dict(min_layer_n=30, beam=8, top=2))
    a = out[(out.fold == folds[-1]["fold"])].sort_values(["slot", "choice"]).layers.tolist()
    b = out2[(out2.fold == folds[-1]["fold"])].sort_values(["slot", "choice"]).layers.tolist()
    assert a == b
    # packed-totals selection equals the recompute when the fold boundary is a period boundary
    pf = X.period_folds(info["dates"], ctx.day_per)
    if pf:
        eng = E.LegBandEngine(df, info["dates"], E.Opts(maxn=20, min_n=20, min_days=5, k_placebo=0, boot_b=10, near=-9))
        blobs = pd.DataFrame(eng.run(R, ("sl",))[2])
        a = X.select_bases_packed(ctx, blobs, pf, min_n=20, min_days=5, per_group=1, max_slots=0)
        b = X.select_bases_recompute(ctx, pf, ("sl",), min_n=20, min_days=5, maxn=20, per_group=1, max_slots=0)
        key = lambda s: (s["fold"], s["slot"], s["rank_key"], s["i"], s["j"], s["n_train"])
        assert sorted(map(key, a)) == sorted(map(key, b))
    u = pd.DataFrame(dict(game_date=["2025-01-01", "2026-01-01", "2026-11-01", "2025-01-01", "2025-01-01", "2025-01-01"],
                          line_type=["regular"] * 3 + ["lower_payout", "regular", "regular"], mult_src=["default"] * 5 + ["captured"],
                          mult=[1.0, 1.0, 1.0, 1.0, 1.0, 1.05], is_alt=[False, False, False, False, True, False]))
    a = admit_ud_default(u)
    assert a.ud_def.tolist() == [1, 1, 0, 0, 0, 0] and a.mult_src.tolist() == ["table_constant"] * 2 + ["default"] * 3 + ["captured"]
    assert u.mult_src.iloc[0] == "default"
    print("ok  Underdog default regular lines: only 2024-26 non-alt regular rows are admitted")
    print("ok  layers: planted signal recovered out of sample; base rows unchanged; no look-ahead; packed = recompute")


if __name__ == "__main__":
    main()
