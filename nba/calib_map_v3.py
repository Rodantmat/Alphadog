"""CALIBRATION MAP v3 (formula_version 'cmap3') - CANDIDATE. ONE formula for ALL props. Same estimator, hierarchy, ridge K and weekly as-of rule as cmap2
(nba/calib_map_v2.py, reused unchanged for basis / fit / fit_set / sets), with two changes chosen by data:
 (1) the 18 other props join through families (thin props shrink toward their family, then toward the global fit; NO caps, K-shrinkage only);
 (2) the monotone projection is isotonic (pool-adjacent-violators) on a z grid inside the data range [-4, 4], d bucketed at .05 (walk-forward on real legs:
     same accuracy as the other variants, guaranteed monotone; research_calib_proj_wf_v3.py). Tails beyond +-4 are left as fitted.
DETERMINISM: identical to cmap2 (sets fitted only from labels < as_of Monday; total-order sort; fixed Newton). PAV is exact arithmetic on a fixed grid.
Stored in nba_score.calib_map_v3. Pure module (no printing, no DB)."""
import numpy as np, pandas as pd
import calib_map_v2 as C2
from calib_map_v2 import basis, sig, fit, fit_set, KNOTS, NPAR, CHAIN, KS, E, AS_OF_DOW, MIN_TRAIN, asof_for, cells_from_rows, Z_LO, Z_HI

FORMULA_VERSION = "cmap3"
FAM = dict(C2.FAM)
FAM.update({p: "attempt" for p in ("fga", "fg3a", "fta", "fgm", "ftm", "two_pointers_made", "two_pointers_attempted")})
FAM.update({p: "board" for p in ("oreb", "dreb", "personal_fouls")})
FAM.update({p: "split" for p in ("points_q1", "points_h1", "rebounds_q1", "assists_q1", "rebounds_h1", "assists_h1", "threes_made_q1", "threes_made_h1")})
FAM.update({"fantasy_score": "fant"})
# 2026-12-13 new count-ladder props (NB rolling baselines, already near-calibrated): candidates for twin cells; wire only if every season is negative (re-graded at the final chain)
FAM.update({"pra_h1": "split", "pra_q1": "split", "dunks": "split"})
# double_double / triple_double: NOT calibrated by cmap3 (2026-12-13). The rolling-rate binary baseline (swap_build_dd_baseline.py) is already calibrated
# (board Over 26-27: hp .1408 vs hit .1403); the thin-data cmap cells made it worse (ll Over .3442 -> .3476, Under .3836 -> .3895, 26-27 board legs).
# Identity map = one formula back + live. Revisit when more board legs accrue (wire rule: every season negative).
# 2026-12-15 per-(prop,side) IDENTITY cells: two_pointers_made Over. Family-shrunk cell moved Over AWAY from the hit rate (26-27, ladder 0: baseline .4323 / real .4526 / cmap3 .4051;
# ll .69088 -> .69806 worse, Under improves .69418 -> .68968 so Under keeps the map). Same formula back + live (identity on this cell). Re-grade when more legs accrue.
IDENT_SIDES = {("two_pointers_made", "Over")}
D_STEP = 0.05
ZG = np.round(np.arange(Z_LO, Z_HI + 1e-9, 0.05), 4)


def prepare(df):
    df = df.copy()
    df["hp"] = df["hp"].astype("float64").clip(E, 1 - E)
    df["z"] = np.log(df.hp / (1 - df.hp))
    df["d"] = (df.line - df.l0) / np.sqrt(np.maximum(df.l0, 1.0))
    df["fam"] = df.prop.map(FAM)
    r_ = np.minimum(np.maximum(np.abs(np.round(df.line - df.l0)), 1), 3).astype(int)
    df["lt"] = np.where(np.abs(df.line - df.l0) < 1e-9, "R", np.where(df.line < df.l0, "G", "D") + pd.Series(r_, index=df.index).astype(str))
    return df


def _pav(y):
    v = []; w = []
    for a in y:
        v.append(float(a)); w.append(1)
        while len(v) > 1 and v[-2] > v[-1]:
            tw = w[-2] + w[-1]; tv = (v[-2] * w[-2] + v[-1] * w[-1]) / tw
            v[-2:] = [tv]; w[-2:] = [tw]
    return np.repeat(v, w)


def pav_prob(th, z, d):
    """th (n,NPAR) per-row cell parameters. Inside |z|<=4: value from the isotonic projection (on ZG, at d rounded to D_STEP) of the cell's fitted logit curve;
    outside: the fitted curve itself. Same result for the same inputs on any day."""
    raw = np.einsum("ij,ij->i", basis(z, d), th)
    out = raw.copy()
    inr = (z >= Z_LO) & (z <= Z_HI)
    if not inr.any():
        return sig(out)
    db = np.round(d / D_STEP).astype(np.int64)
    uth, tid = np.unique(np.round(th, 12), axis=0, return_inverse=True)
    tid = np.asarray(tid).reshape(-1)
    key = tid.astype(np.int64) * 100000 + (db + 50000)
    idx = np.flatnonzero(inr)
    order = idx[np.argsort(key[idx], kind="mergesort")]
    ks = key[order]
    cuts = np.flatnonzero(np.diff(ks)) + 1
    for g in np.split(order, cuts):
        i0 = g[0]
        dd = np.full_like(ZG, db[i0] * D_STEP)
        curve = basis(ZG, dd) @ th[i0]
        out[g] = np.interp(z[g], ZG, _pav(curve))
    return sig(out)


def apply_set(cells, df):
    th = np.tile(cells[(0, ())][0], (len(df), 1))
    for li, cols in enumerate(CHAIN, start=1):
        keys = list(zip(*[df[c].values for c in cols]))
        for i, k in enumerate(keys):
            c = cells.get((li, k))
            if c is not None:
                th[i] = c[0]
    return pav_prob(th, df.z.values, df.d.values)


def apply_for_dates(sets_by_asof, df):
    out = sig(df.z.values.copy())
    asof = np.array([asof_for(g) for g in df.game_date.values])
    for a in sorted(set(asof)):
        cells = sets_by_asof.get(a)
        if cells is None:
            continue
        m = asof == a
        out[m] = apply_set(cells, df[m])
    return out


def fit_asof(df, as_of_date):
    tr = df[pd.to_datetime(df["game_date"]) < pd.Timestamp(as_of_date)]
    return fit_set(tr)
