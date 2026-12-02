"""CALIBRATION MAP v1 (formula_version 'cmap1') - the single hierarchical as-of map that replaces the stacked chain.

final_hp = sigmoid( map_cell( logit(baseline_hp), d ) )      d = (line - L0) / sqrt(max(L0, 1)),  L0 = the board's standard line
map_cell(z, d) = c0 + c1 z + sum_j c_j relu(z - knot_j) + c_d d + c_dz d z        (11 numbers per cell)
Cells form a hierarchy (global > side > family,side > prop,side > prop,side,line-type); each cell is fitted by penalised
Newton (ridge K per level) TOWARD ITS PARENT'S numbers, so a thin cell is its parent and a fat cell departs. NO caps anywhere.

DETERMINISM (owner rule): the set for as_of_date D is fitted ONLY from labels with game_date < D, rows are sorted by a total
order before fitting, the Newton iteration count/tolerance are fixed -> the same D always gives bit-identical numbers.
build_final_hp for date X reads the set with the greatest as_of_date <= X; nothing else. Every row carries formula_version.

This module is pure (no printing, no DB access). The chain/K below are the P5 defaults and are replaced by the winner of the
P6 granularity sweep (see nba/research/NBA_CALIBRATION_PROGRAM_2026-12-01_V2.md) before anything is wired into production.
"""
import numpy as np, pandas as pd

FORMULA_VERSION = "cmap1"
KNOTS = np.array([-3.0, -1.5, -0.6, 0.0, 0.6, 1.5, 3.0])
NPAR = 4 + len(KNOTS)
FAM = {"points": "vol", "rebounds": "vol", "assists": "vol", "threes_made": "vol", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo",
       "reb_ast": "combo", "steals": "rare", "blocks": "rare", "turnovers": "rare", "stocks": "rare"}
CHAIN = [("side",), ("fam", "side"), ("prop", "side"), ("prop", "side", "lt")]
KS = [3000.0, 1500.0, 600.0, 300.0, 150.0]          # global, then one per level of CHAIN
E = 1e-4
AS_OF_DOW = 0            # sets are fitted as-of every MONDAY; a day uses the set of the Monday on/before it (fixed rule, same for every day)
MIN_TRAIN = 100000       # a set exists only when at least this many labelled legs precede its as_of date; earlier days have NO set -> identity map
MAX_ITER = 40
TOL = 1e-8


def basis(z, d):
    return np.c_[np.ones(len(z)), z, np.maximum(z[:, None] - KNOTS[None, :], 0), d, d * z]


IDENTITY = np.zeros(NPAR); IDENTITY[1] = 1.0


def sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def fit(X, y, prior, k):
    th = prior.copy()
    for _ in range(MAX_ITER):
        p = sig(X @ th)
        g = X.T @ (y - p) - k * (th - prior)
        H = -(X.T * (p * (1 - p))) @ X - k * np.eye(X.shape[1])
        s = np.linalg.solve(H, g); th = th - s
        if np.abs(s).max() < TOL:
            break
    return th


def prepare(df):
    """df needs: game_date, prop, side, line, l0, hp (baseline_hp). Returns the frame with z, d, fam, lt."""
    df = df.copy()
    df["hp"] = df["hp"].astype("float64").clip(E, 1 - E)
    df["z"] = np.log(df.hp / (1 - df.hp))
    df["d"] = (df.line - df.l0) / np.sqrt(np.maximum(df.l0, 1.0))
    df["fam"] = df.prop.map(FAM)
    r_ = np.minimum(np.maximum(np.abs(np.round(df.line - df.l0)), 1), 3).astype(int)
    df["lt"] = np.where(np.abs(df.line - df.l0) < 1e-9, "R", np.where(df.line < df.l0, "G", "D") + pd.Series(r_, index=df.index).astype(str))
    return df


def fit_set(tr):
    """tr: prepared labelled legs (column 'won'), ALREADY restricted to game_date < as_of. Returns {(level, cell_key): (theta, n)}."""
    tr = tr.sort_values(["game_date", "prop", "side", "line", "hp", "d", "won"], kind="mergesort").reset_index(drop=True)
    X = basis(tr.z.values, tr.d.values); y = tr.won.values.astype("float64")
    out = {(0, ()): (fit(X, y, IDENTITY, KS[0]), len(tr))}
    prev_cols, prev_map = None, None
    for li, cols in enumerate(CHAIN, start=1):
        grp = tr.groupby(list(cols), sort=True).indices
        cur = {}
        for key, idx in grp.items():
            key = key if isinstance(key, tuple) else (key,)
            if prev_cols is None:
                par = out[(0, ())][0]
            else:
                pk = tuple(tr[c].values[idx[0]] for c in prev_cols)
                par = prev_map.get(pk, out[(0, ())][0])
            cur[key] = fit(X[idx], y[idx], par, KS[li])
            out[(li, key)] = (cur[key], len(idx))
        prev_cols, prev_map = cols, cur
    return out


def fit_asof(df, as_of_date):
    """THE production entry point: the set for as_of_date uses labelled legs with game_date STRICTLY BEFORE as_of_date and nothing else."""
    d = pd.Timestamp(as_of_date)
    tr = df[pd.to_datetime(df["game_date"]) < d]
    return fit_set(tr)


Z_LO, Z_HI = -4.0, 4.0   # the data-supported range of logit(baseline_hp) (p .018-.982); the projection never looks at the unobserved extrapolated tails


def mono_prob(th, z, d):
    """Monotone-in-z map value = 0.5 * ( max_{z'<=z} g(z',d) + min_{z'>=z} g(z',d) ). Both terms are non-decreasing in z, so the average is too, and
    the upward bias of a running max is cancelled by the downward bias of a running min (a violation is replaced by its midpoint). g is piecewise
    linear in z' (breakpoints = KNOTS), so each extremum is attained at an end, a knot or z itself -> exact, vectorised, deterministic, identical for
    every cell and every day. th: (n,NPAR) per-row parameters; z,d: (n,). Returns probabilities."""
    def g(zz):
        return np.einsum("ij,ij->i", basis(zz, d), th)
    gz = g(z)
    hi = np.where(z >= Z_LO, np.maximum(gz, g(np.full_like(z, Z_LO))), gz)
    lo = np.where(z <= Z_HI, np.minimum(gz, g(np.full_like(z, Z_HI))), gz)
    for kn in KNOTS:
        gk = g(np.full_like(z, kn))
        hi = np.where((kn <= z) & (kn >= Z_LO), np.maximum(hi, gk), hi)
        lo = np.where((kn >= z) & (kn <= Z_HI), np.minimum(lo, gk), lo)
    return sig(0.5 * (hi + lo))


def apply_set(cells, df):
    """df prepared (no labels needed). Deepest available cell wins; falls back up the hierarchy. Returns calibrated probability array."""
    th = np.tile(cells[(0, ())][0], (len(df), 1))
    for li, cols in enumerate(CHAIN, start=1):
        keys = list(zip(*[df[c].values for c in cols]))
        for i, k in enumerate(keys):
            c = cells.get((li, k))
            if c is not None:
                th[i] = c[0]
    # levels are nested (each level's columns contain the previous level's), so the deepest existing cell refines an existing parent
    return mono_prob(th, df.z.values, df.d.values)


def asof_for(day):
    """The as_of_date of the set a game_date uses: the Monday on or before it (deterministic, identical rule for back data and live)."""
    d = pd.Timestamp(day).normalize()
    return (d - pd.Timedelta(days=(d.dayofweek - AS_OF_DOW) % 7)).date()


def cells_from_rows(rows):
    """rows: iterable of (level, cell_key_json, theta_list, n_train) of ONE as_of_date -> the {(level, key tuple): (theta ndarray, n)} dict apply_set expects."""
    import json
    return {(int(lv), tuple(json.loads(ck))): (np.asarray(th, dtype="float64"), int(n)) for lv, ck, th, n in rows}


def apply_for_dates(sets_by_asof, df):
    """THE production apply: df prepared (game_date, prop, side, line, l0, hp, z, d, fam, lt). Each row uses the set of asof_for(game_date); a day with no
    set (fewer than MIN_TRAIN labelled legs before its Monday) gets the identity map. Returns probabilities in df order."""
    out = sig(df.z.values.copy())
    asof = np.array([asof_for(g) for g in df.game_date.values])
    for a in sorted(set(asof)):
        cells = sets_by_asof.get(a)
        if cells is None:
            continue
        m = asof == a
        out[m] = apply_set(cells, df[m])
    return out
