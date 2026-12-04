"""Projection / apply variants for the hinge map (research helpers, pure functions; the cmap2 module is not touched).
raw(cells, df)  : sigmoid(basis @ theta) of the deepest cell, NO monotone projection
cur(cells, df)  : calib_map_v2.apply_set (production projection: average of running max / running min over [-4, 4])
pav(cells, df)  : isotonic (pool-adjacent-violators) projection of each fitted curve on a z grid in [-4, 4] (d bucketed to .25), tails as fitted"""
import numpy as np, pandas as pd
import calib_map_v2 as C

ZG = np.round(np.arange(-4, 4.0001, 0.05), 4)


def _theta_rows(cells, df):
    th = np.tile(cells[(0, ())][0], (len(df), 1))
    for li, cols in enumerate(C.CHAIN, start=1):
        keys = list(zip(*[df[c].values for c in cols]))
        for i, k in enumerate(keys):
            c = cells.get((li, k))
            if c is not None:
                th[i] = c[0]
    return th


def raw(cells, df):
    th = _theta_rows(cells, df)
    return C.sig(np.einsum("ij,ij->i", C.basis(df.z.values, df.d.values), th))


def cur(cells, df):
    return C.apply_set(cells, df)


def pav_1d(y):
    out_v, out_w = [], []
    for a in y:
        out_v.append(float(a)); out_w.append(1.0)
        while len(out_v) > 1 and out_v[-2] > out_v[-1]:
            tw = out_w[-2] + out_w[-1]; tv = (out_v[-2] * out_w[-2] + out_v[-1] * out_w[-1]) / tw
            out_v[-2:] = [tv]; out_w[-2:] = [tw]
    res = []
    for a, b in zip(out_v, out_w):
        res += [a] * int(round(b))
    return np.array(res)


def pav(cells, df):
    th = _theta_rows(cells, df)
    z = df.z.values; db = np.round(df.d.values * 4) / 4
    out = C.sig(np.einsum("ij,ij->i", C.basis(z, df.d.values), th))
    ids = pd.Series(list(map(tuple, np.round(th, 12)))).factorize()[0]
    inr = np.abs(z) <= 4.0
    keyf = pd.Series(ids * 1000 + (db * 4).astype(int) + 500)
    pos = np.flatnonzero(inr)
    for kk, idx in keyf[inr].groupby(keyf[inr]).indices.items():
        ii = pos[idx]
        g = np.einsum("ij,ij->i", C.basis(ZG, np.full_like(ZG, db[ii[0]])), np.tile(th[ii[0]], (len(ZG), 1)))
        out[ii] = C.sig(np.interp(z[ii], ZG, pav_1d(g)))
    return out
