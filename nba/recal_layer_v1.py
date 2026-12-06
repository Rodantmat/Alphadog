#!/usr/bin/env python3
"""
NBA PROP-LINE PHASE - RC1 recalibration layer, live path (same formula as nba/recal_fit_v1.mjs, which fits/writes the offsets).

    final_hp_new = sigmoid( logit(clip(final_hp, .02, .98)) + delta[prop, month, side, lbin(line), hbin(final_hp)] )

delta for month M was fit ONLY on months < M (nba_score.recal_c_v1). For a date whose month has no row the latest earlier month is used;
if the prop has no rows (or fewer than 3 months of history) the layer is the identity. Edges: nba_score.recal_c_edges_v1.
FE_PROP_LAYER=1 turns it on together with the PL1 layer (default OFF).
"""
import os
import numpy as np

PROPS = {"points", "pra", "pts_ast", "pts_reb"}
HE = [0.45, 0.5, 0.55, 0.6, 0.7]
_CACHE = {}


def enabled():
    return os.environ.get("FE_PROP_LAYER", "0") == "1"


def _load(conn, prop):
    c = _CACHE.get(prop)
    if c is None:
        e = conn.execute("SELECT edges FROM nba_score.recal_c_edges_v1 WHERE prop=%s", (prop,)).fetchall()
        edges = [float(x) for x in e[0][0]] if e else None
        tab = {}
        if edges:
            for m, side, lb, hb, dl in conn.execute("SELECT month, side, lbin, hbin, delta FROM nba_score.recal_c_v1 WHERE prop=%s", (prop,)).fetchall():
                tab[(m.strftime("%Y-%m"), side, int(lb), int(hb))] = float(dl)
        months = sorted({k[0] for k in tab})
        c = _CACHE[prop] = (edges, tab, months)
    return c


def apply(conn, prop, d):
    """d: DataFrame with game_date, side, line, final_hp. Returns (new final_hp array, n_changed)."""
    out = d["final_hp"].to_numpy(dtype=float).copy()
    if not enabled() or prop not in PROPS or d.empty:
        return out, 0
    edges, tab, months = _load(conn, prop)
    if not edges or not months:
        return out, 0
    ed = np.asarray(edges)
    n_chg = 0
    mcache = {}
    for i, (gd, side, line) in enumerate(zip(d["game_date"], d["side"], d["line"].astype(float))):
        ym = gd.strftime("%Y-%m")
        mm = mcache.get(ym)
        if mm is None:
            prev = [m for m in months if m <= ym]
            mm = mcache[ym] = prev[-1] if prev else ""
        if not mm:
            continue
        p = min(0.98, max(0.02, out[i]))
        hb = int(np.sum(np.asarray(HE) <= out[i]))
        lb = int(np.sum(ed <= line))
        dl = tab.get((mm, side, lb, hb))
        if not dl:
            continue
        z = float(np.log(p / (1 - p))) + dl
        out[i] = 1.0 / (1.0 + np.exp(-np.clip(z, -20, 20)))
        n_chg += 1
    return out, n_chg
