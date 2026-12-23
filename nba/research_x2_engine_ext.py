#!/usr/bin/env python3
"""
X2 engine extension (research only): shared pieces for the phase 2 (layers), phase 3 (slips) and phase 4 (portfolio) drivers,
plus the gates the phase 1 engine did not have. No DB access except the two small writer helpers at the bottom.
Spec and launch commands: nba/research/X2_ENGINE_SPEC_P2.md. Imports research_x2_engine (unchanged).

  python research_x2_engine_ext.py          unit tests (engine_ext and the three drivers on synthetic data)
  python research_x2_engine_ext.py bench    speed benchmark on synthetic data
"""
import hashlib
import itertools
import json
import math
import sys
import time
import zlib
from statistics import NormalDist

import numpy as np
import pandas as pd

import research_x2_engine as E
from research_x2_pricing import NotAllowed, NotOffered, slip_payout

SUB_PERIODS = {"all": [0, 1, 2, 3, 4], "2425": [0], "2526": [1], "26A": [2], "26B": [3, 4], "26B1": [3], "26B2": [4], "2627": [2, 3, 4]}
# share of legs substituted or pulled at the pages' first open, 2026-10-20..11-23 (nba/NBA_HONEST_REBUILD.md, 2026-11-24 16:00)
MEASURED_PULL = {"prizepicks": 0.209, "underdog": 0.241, "sleeper": 0.126, "fliff": 0.146, "betr": 0.313}


# ====================================================================================== folds
def month_folds(dates, min_train_days=40):
    """one test fold per calendar month after the first training block. Train = every day before test_from."""
    dates = np.asarray(dates, dtype=str)
    seg = E.fold_of_days(dates, min_train_days)
    out = []
    for k in range(1, int(seg.max()) + 1 if len(seg) else 1):
        d = dates[seg == k]
        out.append(dict(fold=d[0][:7], test_from=str(d[0]), test_to=str(d[-1])))
    return out


def period_folds(dates, day_per):
    """folds that match the per-period totals of x2_bands_packed: test one base period, train on the earlier base periods."""
    dates = np.asarray(dates, dtype=str)
    out = []
    for p in range(1, len(E.BASE_PERIODS)):
        d = dates[day_per == p]
        if len(d) and (day_per < p)[day_per >= 0].any():
            out.append(dict(fold=E.BASE_PERIODS[p], test_from=str(d[0]), test_to=str(d[-1]), train_periods=list(range(p))))
    return out


def fold_days(dates, fold):
    """(train day mask, test day mask) over the calendar."""
    dates = np.asarray(dates, dtype=str)
    return dates < fold["test_from"], (dates >= fold["test_from"]) & (dates <= fold["test_to"])


# ====================================================================================== context
class Ctx:
    """one app's prepared legs with everything shared by the drivers. Y[0] = real outcomes, Y[1..K] = strict shuffles
    (inside day x prop x line_type x side x multiplier bucket)."""

    def __init__(self, df, dates, R, k_placebo=20, seed=7):
        self.df, self.R = df, R
        self.dates = np.asarray(dates, dtype=str)
        self.D, self.N, self.K = len(self.dates), len(df), k_placebo
        self.d = df.d.values.astype(np.int64)
        self.dec = df.dec.values.astype(np.float64)
        self.tie = E.tie_hash(df)
        y = df.y.values.astype(np.int8)
        sh = E.Shuffler(E.shuffle_strata(df), seed)
        self.Y = np.vstack([y] + [sh(y) for _ in range(k_placebo)]).astype(np.int8)
        self.pnl = np.where(self.Y == 1, self.dec - 1, np.where(self.Y == 0, -1.0, 0.0)).astype(np.float32).T      # N x (1+K)
        self.day_per = E.day_periods(df, self.D)
        self._gid, self._pos = {}, {}

    def groups(self, level):
        if level not in self._gid:
            self._gid[level] = E.group_ids(self.df, level)
        return self._gid[level]

    def positions(self, level, rank):
        """1-based in-day position of every leg inside its level group by the named rank (0 = not ranked). int32."""
        key = (level, rank)
        if key not in self._pos:
            gid, _ = self.groups(level)
            order, pos = E.rank_positions(gid, self.d, self.R[rank], self.tie)
            out = np.zeros(self.N, np.int32)
            out[order] = pos + 1
            self._pos[key] = out
        return self._pos[key]

    def group_index(self, level, prop, side, line_type):
        _, lab = self.groups(level)
        m = (lab["prop"] == prop) & (lab.side == side) & (lab.line_type == line_type)
        return int(np.flatnonzero(m.values)[0]) if m.any() else -1

    def group_mask(self, level, prop, side, line_type):
        gid, _ = self.groups(level)
        return gid == self.group_index(level, prop, side, line_type)

    def band_mask(self, spec):
        """all legs (every day) of ranks i..j of the spec's rank inside its group."""
        pos = self.positions(spec["level"], spec["rank_key"])
        return self.group_mask(spec["level"], spec["prop"], spec["side"], spec["line_type"]) & (pos >= spec["i"]) & (pos <= spec["j"])


# ====================================================================================== walk-forward base band selection
def best_bands(cnt, pnl, min_n=40, min_days=20, edges=E.STORE_EDGES):
    """cnt / pnl: groups x rank positions (training totals; cnt[g, p] = days that had a leg at position p).
    Best band i..j (edges only) per group by z = profit / sqrt(n) among bands with profit > 0.
    Returns dict of arrays i, j (1-based), n, roi, z (z = -inf when the group has no positive tested band)."""
    G, L = cnt.shape
    e = [x - 1 for x in edges if x <= L]
    I, J = np.array([(a, b) for a in e for b in e if b >= a]).T
    c = np.zeros((G, L + 1))
    p = np.zeros((G, L + 1))
    np.cumsum(cnt, axis=1, out=c[:, 1:])
    np.cumsum(pnl, axis=1, out=p[:, 1:])
    n = c[:, J + 1] - c[:, I]
    pr = p[:, J + 1] - p[:, I]
    days = cnt[:, I]
    with np.errstate(invalid="ignore", divide="ignore"):
        z = np.where((n >= min_n) & (days >= min_days) & (pr > 0), pr / np.sqrt(np.maximum(n, 1)), -np.inf)
        b = np.argmax(z, axis=1)
        g = np.arange(G)
        return dict(i=I[b] + 1, j=J[b] + 1, n=n[g, b].astype(int), roi=pr[g, b] / np.maximum(n[g, b], 1), z=z[g, b])


def jaccard(a, b):
    u = np.count_nonzero(a | b)
    return np.count_nonzero(a & b) / u if u else 0.0


def _pick_diverse(ctx, cands, train_mask_legs, per_group, max_overlap):
    """cands of one group (dicts with z), keep the best `per_group` whose training legs overlap less than max_overlap."""
    kept, masks = [], []
    for c in sorted(cands, key=lambda c: (-c["z"], c["rank_key"])):
        m = ctx.band_mask(c) & train_mask_legs
        if any(jaccard(m, x) > max_overlap for x in masks):
            continue
        kept.append(c)
        masks.append(m)
        if len(kept) == per_group:
            break
    return kept


def _finish(ctx, found, fold, per_group, max_slots, max_overlap):
    train_days, _ = fold_days(ctx.dates, fold)
    tm = train_days[ctx.d]
    out = []
    for (level, prop, side, lt), cands in sorted(found.items()):
        cands = sorted(cands, key=lambda c: (-c["z"], c["rank_key"]))[:max(12, 4 * per_group)]
        for r, c in enumerate(_pick_diverse(ctx, cands, tm, per_group, max_overlap), 1):
            out.append(dict(c, fold=fold["fold"], test_from=fold["test_from"], test_to=fold["test_to"],
                            slot=f"{level}|{prop}|{side}|{lt}|#{r}"))
    out.sort(key=lambda c: (-c["z"], c["slot"]))
    return out[:max_slots] if max_slots else out


def select_bases_recompute(ctx, folds, levels=("psl", "sl", "l", "all"), ranks=None, min_n=40, min_days=20, maxn=100, per_group=2,
                           max_slots=60, max_overlap=0.6, log=None):
    """best bands per group on TRAINING days of each fold, recomputed from the leg table (no screening on later data)."""
    names = list(ranks or ctx.R)
    found = [dict() for _ in folds]
    D = ctx.D
    fold_train = [np.flatnonzero(fold_days(ctx.dates, f)[0]) for f in folds]
    y = ctx.Y[0]
    for level in levels:
        gid, lab = ctx.groups(level)
        G = len(lab)
        big = np.bincount(gid, minlength=G) >= min_n
        for k, name in enumerate(names):
            order, pos = E.rank_positions(gid, ctx.d, ctx.R[name], ctx.tie)
            m = (pos < maxn) & big[gid[order]] if len(order) else np.zeros(0, bool)
            order, pos = order[m], pos[m]
            if not len(order):
                continue
            key = (gid[order] * D + ctx.d[order]) * maxn + pos
            cnt = np.bincount(key, minlength=G * D * maxn).reshape(G, D, maxn)
            pnl = np.bincount(key, weights=E.leg_pnl(y[order], ctx.dec[order]), minlength=G * D * maxn).reshape(G, D, maxn)
            for fi, days in enumerate(fold_train):
                r = best_bands(cnt[:, days].sum(1), pnl[:, days].sum(1), min_n, min_days)
                for g in np.flatnonzero(np.isfinite(r["z"])):
                    l = lab.iloc[g]
                    key_ = (level, l["prop"], l.side, l.line_type)
                    found[fi].setdefault(key_, []).append(dict(level=level, prop=l["prop"], side=l.side, line_type=l.line_type,
                                                               rank_key=name, i=int(r["i"][g]), j=int(r["j"][g]), n_train=int(r["n"][g]),
                                                               roi_train=float(r["roi"][g]), z=float(r["z"][g])))
            if log and k % 100 == 99:
                log(f"base selection {level}: {k + 1}/{len(names)} ranks")
    return [c for f, fold in zip(found, folds) for c in _finish(ctx, f, fold, per_group, max_slots, max_overlap)]


def select_bases_packed(ctx, packed, folds, min_n=40, min_days=20, per_group=2, max_slots=60, max_overlap=0.6, log=None):
    """same choice from phase 1 packed totals (frame level, prop, side, line_type, rank_key, blob): each fold uses ONLY the base
    periods before its test period. Rank keys that the current frame cannot rebuild are skipped and counted."""
    found = [dict() for _ in folds]
    missing = set()
    for row in packed.itertuples(index=False):
        if row.rank_key not in ctx.R:
            missing.add(row.rank_key)
            continue
        if ctx.group_index(row.level, row.prop, row.side, row.line_type) < 0:
            continue
        a = E.unpack_positions(row.blob)
        if not a.shape[2]:
            continue
        for fi, f in enumerate(folds):
            tr = a[:, f["train_periods"], :].sum(axis=1)
            r = best_bands(tr[0][None, :], tr[3][None, :], min_n, min_days)
            if np.isfinite(r["z"][0]):
                key_ = (row.level, row.prop, row.side, row.line_type)
                found[fi].setdefault(key_, []).append(dict(level=row.level, prop=row.prop, side=row.side, line_type=row.line_type,
                                                           rank_key=row.rank_key, i=int(r["i"][0]), j=int(r["j"][0]),
                                                           n_train=int(r["n"][0]), roi_train=float(r["roi"][0]), z=float(r["z"][0])))
    if log and missing:
        log(f"{len(missing)} phase 1 rank keys cannot be rebuilt here (other SIGNALS / EXTRA_RANKS setting?): {sorted(missing)[:8]}")
    return [c for f, fold in zip(found, folds) for c in _finish(ctx, f, fold, per_group, max_slots, max_overlap)]


# ====================================================================================== filter conditions (train thresholds only)
QUANTILE_CONDS = (("ge", 0.5), ("ge", 0.75), ("le", 0.5), ("le", 0.25))


def threshold(values, q):
    v = values[np.isfinite(values)]
    return float(np.quantile(v, q)) if len(v) else float("nan")


def apply_cond(v, op, thr):
    with np.errstate(invalid="ignore"):
        return v >= thr if op == "ge" else v <= thr if op == "le" else v == thr


def column_profile(X, universe):
    """per column: (binary values or None, quantiles {q: thr}) from the universe (training legs) only."""
    out = []
    for c in range(X.shape[1]):
        v = X[universe, c].astype(np.float64)
        v = v[np.isfinite(v)]
        if len(v) < 30:
            out.append(None)
            continue
        s = np.sort(v)
        if s[0] == s[-1]:
            out.append(None)
        elif np.count_nonzero(np.diff(s)) == 1:
            out.append(("bin", (float(s[0]), float(s[-1]))))
        else:
            out.append(("num", {q: float(s[int(q * (len(s) - 1))]) if q in (0, 1) else float(np.quantile(s, q)) for _, q in QUANTILE_CONDS}))
    return out


def build_conditions(X, profile, rows, min_n=30, skip=()):
    """-> (bool matrix rows x M, list of (col, op, q, thr)) for conditions that keep between min_n and len(rows)-1 legs."""
    cols, meta = [], []
    Xs = X[rows]
    for c, p in enumerate(profile):
        if p is None or c in skip:
            continue
        v = Xs[:, c]
        cand = [("is", b, b) for b in p[1]] if p[0] == "bin" else [(op, q, p[1][q]) for op, q in QUANTILE_CONDS]
        for op, q, thr in cand:
            m = apply_cond(v, op, np.float32(thr))
            k = np.count_nonzero(m)
            if min_n <= k < len(rows):
                cols.append(m)
                meta.append((c, op, q, float(thr)))
    C = np.array(cols, bool).T if cols else np.zeros((len(rows), 0), bool)
    return C, meta


def cond_mask(X, rows, conds, universe, memo=None):
    """apply [(col, op, q)] to rows with thresholds computed from universe (training legs); memo caches them per universe."""
    m = np.ones(len(rows), bool)
    for c, op, q in conds:
        if op == "is":
            thr = q
        elif memo is None:
            thr = threshold(X[universe, c].astype(np.float64), q)
        else:
            thr = memo.get((c, q))
            if thr is None:
                thr = memo[(c, q)] = threshold(X[universe, c].astype(np.float64), q)
        m &= apply_cond(X[rows, c], op, np.float32(thr))
    return m


def stack_search(C, meta, pnl, y, min_n=30, max_k=3, beam=40, top=3, max_overlap=0.7):
    """AND of up to max_k conditions on the base legs. C: legs x M bool; pnl: legs x (1+K); y: real outcome codes.
    Stage 1 scores every single condition; stage 2 searches all 1..max_k subsets of the best `beam` singles (one per column).
    Score = uplift * sqrt(n). Returns (list of recipes best first, info). info['p_search'] = share of shuffles whose best
    score over the SAME search is at least the real best (luck of searching)."""
    n0, S = pnl.shape
    info = dict(base_n=n0, base_roi=float(pnl[:, 0].mean()) if n0 else float("nan"), p_search=float("nan"), tested=0)
    if not n0 or not C.shape[1] or top <= 0:                   # top 0 = base only, no recipes (it used to mean "no limit")
        return [], info
    base = pnl.mean(0)
    hit = (y == 1).astype(np.float32)
    live = (y >= 0).astype(np.float32)
    A = np.column_stack([np.ones(n0, np.float32), live, hit, pnl.astype(np.float32)])
    Cf = np.ascontiguousarray(C.astype(np.float32))

    def score(T):                                            # combos x stats -> combos x S scores
        with np.errstate(invalid="ignore", divide="ignore"):
            up = T[:, 3:] / T[:, :1] - base[None, :]
            sc = up * np.sqrt(T[:, :1])
        sc[T[:, 0] < min_n] = -np.inf
        return up, sc

    T1 = Cf.T @ A
    up1, sc1 = score(T1)
    best = sc1.max(0)
    info["tested"] = int((T1[:, 0] >= min_n).sum())
    keep, used = [], set()
    for i in np.argsort(-sc1[:, 0], kind="stable"):
        if not np.isfinite(sc1[i, 0]):
            break
        if meta[i][0] in used:
            continue
        used.add(meta[i][0])
        keep.append(int(i))
        if len(keep) == beam:
            break
    combos, stats = [(i,) for i in range(C.shape[1])], [T1]
    W = len(keep)
    for a in range(W - 1):
        if max_k < 2:
            break
        ma = C[:, keep[a]]
        rows = np.flatnonzero(ma)
        rest = Cf[np.ix_(rows, keep[a + 1:])]
        combos += [(keep[a], keep[b]) for b in range(a + 1, W)]
        stats.append(rest.T @ A[rows])
        if max_k >= 3:
            for bb in range(W - a - 2):
                r2 = rows[rest[:, bb] > 0]
                if len(r2) < min_n:
                    continue
                b = a + 1 + bb
                combos += [(keep[a], keep[b], keep[m]) for m in range(b + 1, W)]
                stats.append(Cf[np.ix_(r2, keep[b + 1:])].T @ A[r2])
    T = np.vstack(stats)
    up, sc = score(T)
    best = np.maximum(best, sc.max(0))
    info["tested"] += int((T[len(T1):, 0] >= min_n).sum())
    info["p_search"] = float(((best[1:] >= best[0]).sum() + 1) / S) if S > 1 else float("nan")
    out, masks = [], []
    for k in np.argsort(-sc[:, 0], kind="stable"):
        if not (np.isfinite(sc[k, 0]) and up[k, 0] > 0 and T[k, 3] > 0):
            if not np.isfinite(sc[k, 0]) or up[k, 0] <= 0:
                break
            continue
        m = np.ones(n0, bool)
        for c in combos[k]:
            m &= C[:, c]
        if any(jaccard(m, x) > max_overlap for x in masks):
            continue
        masks.append(m)
        out.append(dict(conds=[(meta[c][0], meta[c][1], meta[c][2]) for c in combos[k]], n=int(T[k, 0]), roi=float(T[k, 3] / T[k, 0]),
                        hit=float(T[k, 2] / max(T[k, 1], 1)), uplift=float(up[k, 0]),
                        placebo_p=float(((up[k, 1:] >= up[k, 0]).sum() + 1) / S) if S > 1 else float("nan")))
        if len(out) == top:
            break
    return out, info


def neighbour_variants(spec, conds, step=0.1):
    """label -> (spec, conds): quantiles moved one step, one condition dropped, band edges moved by 2."""
    out = {}
    for k, (c, op, q) in enumerate(conds):
        if op != "is":
            for dq in (-step, step):
                nq = round(q + dq, 4)
                if 0 < nq < 1:
                    out[f"q{k}{dq:+.2f}"] = (spec, conds[:k] + [(c, op, nq)] + conds[k + 1:])
        if len(conds) > 1:
            out[f"drop{k}"] = (spec, conds[:k] + conds[k + 1:])
    for name, di, dj in (("j-2", 0, -2), ("j+2", 0, 2), ("i-2", -2, 0), ("i+2", 2, 0)):
        i, j = max(1, spec["i"] + di), max(1, spec["j"] + dj)
        if i <= j and (i, j) != (spec["i"], spec["j"]):
            out[name] = (dict(spec, i=i, j=j), conds)
    return out


# ====================================================================================== slips: rules, composition, grading
Exposure2 = E.Exposure                  # the engine's exposure rules now carry max_per_team themselves
UD_SG_SENSITIVITY = 0.855               # lowest same-game Standard ratio in Underdog's own quotes (X2_PRICING_CERT v2.2)


def rules_for(app, **kw):
    """engine rules, plus the Underdog default of one leg per game (different games: payout = table x product of modifiers).
    one_per_game=False is the same-game sensitivity run only; price it with opts ud_sg_factor (make_legs)."""
    if app == "underdog":
        kw.setdefault("one_per_game", True)
    return E.app_rules(app, **kw)


def structures_for(app):
    """structures the app offers under the confirmed rules (X2_PRICING_CERT, app quotes 2026-12-23)."""
    out = list(E.APP_CFG[app]["structures"])
    if app == "underdog":                                   # Standard 4-6: research only, weighed because the owner wants all sizes
        out[2:2] = [("standard", n) for n in (4, 5, 6)]
    return out


def structure_flag(app, structure, n=0):
    if app == "sleeper" and structure == "flex":
        return "flex pricing unconfirmed"
    if app == "underdog" and structure == "standard":
        return ("research only: Standard 4-6 not owner-approved" if n >= 4
                else "standard 3: owner-approved for rebound unders only")
    return ""


def pool_filter(L, app, structure, n, order):
    """legs allowed for this structure (Underdog 3-pick Standard: rebound Unders only)."""
    if app == "underdog" and structure == "standard" and n == 3:
        return [i for i in order if L.prop[i] == "rebounds" and L.side[i] == "less"]
    return order


def slip_legs(L, row):
    games = {}
    return [dict(line_type=L.line_type[i], mult=L.mult[i], side=L.side[i], team=L.team[i], game_id=games.setdefault(L.game[i], len(games)))
            for i in row]


def price_key(L, row):
    """everything of a slip that can change its price: leg attributes and which legs share a game or a team."""
    games, teams = {}, {}
    return tuple((L.line_type[i], L.mult[i], L.side[i], games.setdefault(L.game[i], len(games)),
                  None if L.team[i] is None else teams.setdefault(L.team[i], len(teams))) for i in row)


_PAY = {}


def payout_of(L, structure, row, res, mode="conservative"):
    """slip_payout for legs `row` with outcome codes res (1 hit, 0 miss, -1 void); cached on everything that prices it.
    L.opts (make_legs) goes to the pricing module. A slip the app does not take raises (the rules must prevent it)."""
    opts = getattr(L, "opts", None)
    key = (L.app, structure, mode, tuple(sorted(opts.items())) if opts else None, price_key(L, row), tuple(res))
    v = _PAY.get(key)
    if v is None:
        if len(_PAY) > 1_000_000:
            _PAY.clear()
        v = _PAY[key] = slip_payout(L.app, structure, slip_legs(L, row), [{1: "hit", 0: "miss", -1: "void"}[int(r)] for r in res],
                                    mode, opts)
    return v


def slip_ev(L, structure, row, p, mode="conservative"):
    """exact EV multiple of one slip from independent leg probabilities p (same order as row)."""
    ev = 0.0
    for res in itertools.product((1, 0), repeat=len(row)):
        w = 1.0
        for r, pi in zip(res, p):
            w *= pi if r else 1 - pi
        if w > 0:
            ev += w * payout_of(L, structure, row, res, mode)
    return ev


def addleg_slips(L, order, structure, rules, p, sizes, mode="conservative", min_ev=None):
    """slips whose size is chosen by the add-a-leg rule: start at the smallest legal size, add the next legal leg only while the
    exact EV rises (all-or-nothing: exactly p_new > M_old / M_new). p: array of leg probabilities over the frame."""
    ex = Exposure2(L, dict(rules))
    sizes = sorted(sizes)
    out, rest = [], list(order)
    while len(rest) >= sizes[0]:
        cur = E._fill(sizes[0], rest, ex)
        if cur is None:
            break
        ev = slip_ev(L, structure, cur, [p[i] for i in cur], mode)
        for n in sizes[1:]:
            add = next((i for i in rest if i not in cur and ex.leg_ok(i, cur) and ex.slip_ok(cur + [i])), None)
            if add is None or len(cur) + 1 != n:
                break
            new = slip_ev(L, structure, cur + [add], [p[i] for i in cur + [add]], mode)
            if new <= ev:
                break
            cur, ev = cur + [add], new
        used = set(cur)
        rest = [i for i in rest if i not in used]
        if min_ev is None or ev >= min_ev:
            ex.add(cur)
            out.append(cur)
    return out


COMPOSITIONS = ("chunk", "wheel", "one_game", "mix_prop", "mix_side", "greedy_ev")


def compose(L, order, n, comp, rules, p=None):
    """one day's ranked pool -> list of slips of size n. Same compositions as the engine, under Exposure2."""
    rules = dict(rules)
    if comp == "greedy_ev":
        order = sorted(order, key=lambda i: -(p[i] * L.dec_[i] if p is not None else L.ev[i]))
        comp = "chunk"
    elif comp in ("mix_prop", "mix_side"):
        attr = L.prop if comp == "mix_prop" else L.side
        order = E._interleave(order, lambda i: attr[i])
        comp = "chunk"
    elif comp == "one_game":
        rules["one_per_game"] = True
        comp = "chunk"
    ex = Exposure2(L, rules)
    out, rest = [], list(order)
    core = []
    if comp == "wheel":
        if n < 2 or len(rest) < n:
            return out
        core = next(([i] for i in rest if ex.leg_ok(i, [])), [])
        if not core:
            return out
        ex.r.update(max_leg_slips=None, max_shared_players=None)
        rest = [i for i in rest if i not in core]
    elif comp != "chunk":
        raise ValueError("unknown composition %s" % comp)
    while len(rest) >= n - len(core):
        s = E._fill(n, rest, ex, core)
        if s is None:
            break
        ex.add(s)
        out.append(s)
        used = set(s) - set(core)
        rest = [i for i in rest if i not in used]
    return out


def make_legs(df, app, opts=None):
    """engine leg view; opts = pricing-module options used by every payout of these legs."""
    L = E.Legs(df, app)
    L.opts = dict(opts) if opts else None
    L.dec_ = df.dec.values.astype(float).tolist()
    return L


def gone_mask(tie, d, rate, seed=11):
    """reproducible random pull: the same leg is gone for every strategy."""
    if not rate:
        return np.zeros(len(tie), bool)
    x = (np.asarray(tie, np.uint64) * np.uint64(2654435761) + np.asarray(d, np.uint64) * np.uint64(40503) + np.uint64(seed * 7919))
    x ^= x >> np.uint64(13)
    x *= np.uint64(0x9E3779B97F4A7C15)
    x ^= x >> np.uint64(29)
    return (x % np.uint64(1_000_000)).astype(np.float64) < rate * 1_000_000


def shrunk_structure(app, structure, n):
    """structure used when a slip shrinks to n legs, or None (drop)."""
    allowed = set(structures_for(app))
    if (structure, n) in allowed:
        return structure
    base = {"prizepicks": "power", "underdog": "standard", "sleeper": "max", "fliff": "max", "betr": "perfect"}[app]
    return base if (base, n) in allowed else None


def resolve_gone(L, app, structure, slips, order, gone, fallback, rules):
    """apply the leg-gone rule to one day's slips. fallback: sub (next ranked unused leg of the same strategy, same goblin/demon
    class; shrink when none) | shrink | drop. Never leaves a slip under 2 legs. Returns [(structure, legs)]."""
    out, used = [], {i for s in slips for i in s}
    players = [{L.player[i] for i in s} for s in slips]
    for si, s in enumerate(slips):
        lost = [i for i in s if gone[i]]
        if not lost:
            out.append((structure, list(s)))
            continue
        if fallback == "drop":
            continue
        cur = [i for i in s if not gone[i]]
        if fallback == "sub":
            ex = Exposure2(L, dict(rules))
            for k, o in enumerate(slips):
                if k != si:
                    ex.add(list(o))
            for g in lost:
                for i in order:
                    if i in used or gone[i] or L.line_type[i] != L.line_type[g] or not ex.leg_ok(i, cur):
                        continue
                    if structure == "standard" and app == "underdog" and len(s) == 3 and not (L.prop[i] == "rebounds" and L.side[i] == "less"):
                        continue
                    cand = cur + [i]
                    if len(cand) == len(s) and not ex.slip_ok(cand):
                        continue
                    cur = cand
                    used.add(i)
                    break
        st = shrunk_structure(app, structure, len(cur)) if len(cur) >= 2 else None
        if (st == "standard" and app == "underdog" and len(cur) == 3
                and not all(L.prop[i] == "rebounds" and L.side[i] == "less" for i in cur)):
            st = None                                       # a bigger slip may not shrink into a 3-pick Standard that is not allowed
        teams = [L.team[i] for i in cur]
        if st and not (rules.get("min_teams") and rules["min_teams"] > 1 and None not in teams and len(set(teams)) < rules["min_teams"]):
            out.append((st, cur))
    return out


def grade_many(L, structure, slips, Y, mode="conservative"):
    """slips: S x n matrix; Y: (1+K) x legs outcome codes. -> (1+K) x S payout multiples. slip_payout is called once per distinct
    (priced attributes, result pattern)."""
    S, n = slips.shape
    if not S:
        return np.zeros((len(Y), 0))
    ids, reps = np.empty(S, np.int64), []
    seen_key = {}
    for s, row in enumerate(slips.tolist()):
        key = price_key(L, row)
        k = seen_key.get(key)
        if k is None:
            k = seen_key[key] = len(reps)
            reps.append(row)
        ids[s] = k
    pw = 3 ** np.arange(n)
    code = ((Y[:, slips] + 1) * pw).sum(axis=2)                      # (1+K) x S
    full = ids[None, :] * 3 ** n + code
    u, inv = np.unique(full, return_inverse=True)
    vals = np.empty(len(u))
    for k, x in enumerate(u.tolist()):
        sid, c = divmod(x, 3 ** n)
        res = [(c // 3 ** i) % 3 - 1 for i in range(n)]
        vals[k] = payout_of(L, structure, reps[sid], res, mode)
    return vals[inv.reshape(full.shape)]


# ====================================================================================== metrics
def period_metrics(P, S, day_per):
    """P/S: days x strategies (profit units / slips). One row per strategy with every period's figures."""
    V = P.shape[1]
    out = {}
    for name, ps in SUB_PERIODS.items():
        m = np.isin(day_per, ps)
        suf = "" if name == "all" else "_" + name
        p, s = P[m], S[m]
        tot = s.sum(0)
        with np.errstate(invalid="ignore", divide="ignore"):
            out["slips" + suf] = tot.astype(int)
            out["spd" + suf] = tot / m.sum() if m.sum() else np.zeros(V)
            out["profit" + suf] = p.sum(0)
            out["roi" + suf] = p.sum(0) / tot
        if m.sum():
            r = E.risk_metrics(p, s)
            for k_, k in (("losing_days", "losing_days"), ("losing_share", "losing_share"), ("streak", "longest_losing_streak"),
                          ("maxdd", "max_drawdown"), ("drought", "longest_drought")):
                out[k_ + suf] = r[k]
            out["roi_ex3" + suf] = E.roi_ex_best(p, s, 3)
        else:
            for k_ in ("losing_days", "losing_share", "streak", "maxdd", "drought", "roi_ex3"):
                out[k_ + suf] = np.full(V, np.nan)
    return pd.DataFrame(out).astype(float)


def past_positive_roi(P, S, dates, folds):
    """ROI counting a fold only when the strategy's OWN ROI on all earlier folds was positive (play it or not, walk-forward)."""
    V = P.shape[1]
    cp, cs = np.zeros(V), np.zeros(V)
    tp, ts = np.zeros(V), np.zeros(V)
    for f in folds:
        _, te = fold_days(dates, f)
        play = (cs > 0) & (cp > 0)
        tp += np.where(play, P[te].sum(0), 0)
        ts += np.where(play, S[te].sum(0), 0)
        cp += P[te].sum(0)
        cs += S[te].sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return tp / ts, ts


# ====================================================================================== run-level gates
def run_placebo_p(real, null):
    """run-level placebo p-value: (1 + shuffles at least as large as the real statistic) / (K + 1)."""
    null = np.asarray(null, float)
    return float((1 + (null >= real - 1e-12).sum()) / (len(null) + 1))


def reality_check(X, block=7, B=1000, seed=7, chunk=2000):
    """White's reality check and Hansen's SPA (consistent) on daily performance X (days x strategies, benchmark 0 = not betting),
    circular block bootstrap. Returns dict(p_rc, p_spa, best)."""
    T, V = X.shape
    X = np.asarray(X, np.float64)
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(T / block))
    starts = rng.integers(0, T, (B, nb))
    idx = ((starts[:, :, None] + np.arange(block)[None, None, :]) % T).reshape(B, -1)[:, :T]
    W = np.zeros((B, T), np.float64)
    np.add.at(W, (np.repeat(np.arange(B), T), idx.ravel()), 1.0 / T)
    mean = X.mean(0)
    boot_max_rc, boot_max_spa = np.full(B, -np.inf), np.full(B, -np.inf)
    stat_rc, stat_spa = -np.inf, -np.inf
    rt = math.sqrt(T)
    for c0 in range(0, V, chunk):
        Xc, m = X[:, c0:c0 + chunk], mean[c0:c0 + chunk]
        bm = W @ Xc                                                  # B x v
        om = (rt * (bm - m)).std(axis=0)
        om = np.where(om > 1e-12, om, np.inf)
        stat_rc = max(stat_rc, float((rt * m).max()))
        stat_spa = max(stat_spa, float((rt * m / om).max()))
        boot_max_rc = np.maximum(boot_max_rc, (rt * (bm - m)).max(1))
        g = np.where(m >= -om / rt * math.sqrt(2 * math.log(math.log(max(T, 3)))), m, 0.0)      # Hansen's recentring
        boot_max_spa = np.maximum(boot_max_spa, (rt * (bm - g) / om).max(1))
    stat_spa = max(stat_spa, 0.0)
    return dict(p_rc=float((1 + (boot_max_rc >= stat_rc).sum()) / (B + 1)),
                p_spa=float((1 + (np.maximum(boot_max_spa, 0) >= stat_spa).sum()) / (B + 1)) if stat_spa > 0 else 1.0,
                best=int(np.argmax(mean)))


def sharpe(P, S=None):
    """daily Sharpe per column over the days with a bet (profit per unit staked that day)."""
    P = np.asarray(P, float)
    S = np.ones_like(P) if S is None else np.asarray(S, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where(S > 0, P / S, 0.0)
        n = (S > 0).sum(0)
        m = r.sum(0) / n
        v = ((r - m) ** 2 * (S > 0)).sum(0) / np.maximum(n - 1, 1)
        return np.where((n > 2) & (v > 1e-12), m / np.sqrt(v), 0.0)


def deflated_sharpe(returns, sr_std_trials, n_trials):
    """Bailey / Lopez de Prado: probability that the observed daily Sharpe beats the expected best of n_trials null trials."""
    r = np.asarray(returns, float)
    T = len(r)
    if T < 10 or r.std(ddof=1) <= 0:
        return float("nan")
    sr = r.mean() / r.std(ddof=1)
    z = (r - r.mean()) / r.std(ddof=0)
    skew, kurt = float((z ** 3).mean()), float((z ** 4).mean())
    sr0 = sr_std_trials * E.expected_max_null_t(n_trials)
    den = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    return float(NormalDist().cdf((sr - sr0) * math.sqrt(T - 1) / math.sqrt(max(den, 1e-9))))


def pbo_cscv(X, n_blocks=10, metric="sharpe"):
    """probability of backtest overfitting (CSCV): share of half/half day splits in which the in-sample best strategy ranks at or
    below the median out of sample. X: days x strategies (profit per day)."""
    T, V = X.shape
    if V < 2 or T < n_blocks * 2:
        return float("nan")
    parts = np.array_split(np.arange(T), n_blocks)
    n = np.array([len(p) for p in parts], float)
    s1 = np.array([X[p].sum(0) for p in parts])
    s2 = np.array([(X[p] ** 2).sum(0) for p in parts])
    below = total = 0
    for pick in itertools.combinations(range(n_blocks), n_blocks // 2):
        pick = list(pick)
        rest = [k for k in range(n_blocks) if k not in pick]

        def perf(ix):
            m = s1[ix].sum(0) / n[ix].sum()
            if metric != "sharpe":
                return m
            v = s2[ix].sum(0) / n[ix].sum() - m * m
            return np.where(v > 1e-12, m / np.sqrt(np.maximum(v, 1e-12)), 0.0)

        best = int(np.argmax(perf(pick)))
        oos = perf(rest)
        rank = (oos < oos[best]).sum() + 0.5 * ((oos == oos[best]).sum() - 1) + 1          # 1..V
        below += (rank / (V + 1)) <= 0.5
        total += 1
    return below / total


def longest_underwater(pnl):
    cum = np.cumsum(pnl)
    peak = np.maximum(np.maximum.accumulate(cum), 0)
    best = run = 0
    for u in cum < peak - 1e-9:
        run = run + 1 if u else 0
        best = max(best, run)
    return best


def underwater_q95(pnl, horizon=165, B=1000, block=5, seed=7, q=0.95):
    """simulated 95th percentile of the longest under-water run over a season, resampling the strategy's own betting days."""
    pnl = np.asarray(pnl, float)
    if not len(pnl):
        return float("nan")
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(horizon / block))
    idx = ((rng.integers(0, len(pnl), (B, nb))[:, :, None] + np.arange(block)) % len(pnl)).reshape(B, -1)[:, :horizon]
    cum = np.cumsum(pnl[idx], axis=1)
    peak = np.maximum(np.maximum.accumulate(cum, axis=1), 0)
    under = cum < peak - 1e-9
    run = np.zeros(B)
    best = np.zeros(B)
    for t in range(horizon):
        run = np.where(under[:, t], run + 1, 0)
        np.maximum(best, run, out=best)
    return float(np.quantile(best, q))


def apply_stop(pnl, limit):
    """slump stop rule: bet until the current under-water run exceeds `limit` betting days, then stop. -> (profit, days played)."""
    cum = peak = 0.0
    run = 0
    for t, x in enumerate(pnl):
        cum += x
        if cum >= peak - 1e-9:
            peak, run = max(peak, cum), 0
        else:
            run += 1
            if run > limit:
                return cum, t + 1
    return cum, len(pnl)


def slump_rule(pnl, stk, dates, folds, horizon=165, B=500):
    """walk-forward slump rule: the limit is simulated from days before the last third of the folds, then applied to the rest."""
    if len(folds) < 3:
        return dict(under_q95=underwater_q95(pnl[stk > 0], horizon, B), stop_triggered=None, stop_profit=None, hold_profit=None)
    cut = folds[2 * len(folds) // 3]["test_from"]
    d = np.asarray(dates, str)
    train, test = (d < cut) & (stk > 0), (d >= cut) & (stk > 0)
    q = underwater_q95(pnl[train] if train.sum() > 10 else pnl[stk > 0], horizon, B)
    kept, days = apply_stop(pnl[test], q)
    return dict(under_q95=q, stop_triggered=bool(days < test.sum()), stop_profit=float(kept), hold_profit=float(pnl[test].sum()))


# ====================================================================================== season weighting fitted on leg log loss
def season_index(seasons):
    return np.array([int(str(s)[:4]) for s in seasons], dtype=np.int64)


def fit_weights(df, dates, folds, hs=(15, 30, 60, 120, 240, 480, 960), ss=(0.2, 0.35, 0.5, 0.7, 0.85, 1.0), prior_k=10.0,
                key=("name_key", "prop", "side", "line_type")):
    """weight w = 0.5^(age_days / h) * s^(seasons back). The estimator for a leg = (sum w*y of the same player-prop-side-type on
    EARLIER days + prior_k * p_mkt) / (sum w + prior_k). For each fold, (h, s) with the lowest log loss on days before the fold.
    Returns (list per fold of dict(fold, h, s, loss), loss table (h,s) x day)."""
    dates = np.asarray(dates, str)
    g = df[df.y >= 0]
    day = g.d.values.astype(np.int64)
    y = g.y.values.astype(float)
    cal = np.array(dates, dtype="datetime64[D]").astype(np.int64)
    t = (cal - cal.min())[day].astype(float)
    si = season_index(g.season.values)
    si -= si.min()
    kid = g.groupby(list(key), sort=False, dropna=False).ngroup().values.astype(np.int64)
    u, inv = np.unique(kid * 100000 + day, return_inverse=True)
    uk = u // 100000
    first = np.searchsorted(uk, uk)                                    # first cell of the same key
    cell_first = np.zeros(len(u), np.int64)
    cell_first[inv] = np.arange(len(g))
    ct, cs_ = t[cell_first], si[cell_first]
    n_cell = np.bincount(inv, minlength=len(u)).astype(float)
    y_cell = np.bincount(inv, weights=y, minlength=len(u))
    p0 = g.p_mkt.values.astype(float)
    p0 = np.where(np.isfinite(p0), p0, 0.5)
    grid = [(h, s) for h in hs for s in ss]
    loss = np.zeros((len(grid), len(dates)))
    cnt = np.bincount(day, minlength=len(dates)).astype(float)
    for gi, (h, s) in enumerate(grid):
        B = 0.5 ** (-ct / h) * s ** (-cs_.astype(float))
        cw = np.r_[0.0, np.cumsum(n_cell * B)]
        cy = np.r_[0.0, np.cumsum(y_cell * B)]
        i = np.arange(len(u))
        A = 1.0 / B                                                     # 0.5^(t/h) * s^season of the cell itself
        sw = np.maximum(cw[i] - cw[first], 0) * A
        sy = np.maximum(cy[i] - cy[first], 0) * A
        p = np.clip((sy[inv] + prior_k * p0) / (sw[inv] + prior_k), 0.01, 0.99)
        loss[gi] = np.bincount(day, weights=-(y * np.log(p) + (1 - y) * np.log(1 - p)), minlength=len(dates))
    out = []
    for f in folds:
        tr, _ = fold_days(dates, f)
        tot = loss[:, tr].sum(1) / max(cnt[tr].sum(), 1)
        b = int(np.argmin(tot))
        out.append(dict(fold=f["fold"], h=grid[b][0], s=grid[b][1], loss=float(tot[b])))
    return out, pd.DataFrame(loss, index=pd.MultiIndex.from_tuples(grid, names=["h", "s"]))


def day_weight(dates, as_of, h, s):
    """weights of days relative to the fold start as_of (days on or after as_of get 0)."""
    d = np.array(dates, dtype="datetime64[D]")
    ref = np.datetime64(as_of)
    age = (ref - d).astype(int)
    si = np.array([int(str(x)[:4]) - (int(str(x)[5:7]) < 9) for x in dates])
    cur = int(as_of[:4]) - (int(as_of[5:7]) < 9)
    return np.where(age > 0, 0.5 ** (np.maximum(age, 0) / h) * s ** np.maximum(cur - si, 0), 0.0)


def shrink_factor(t):
    """empirical Bayes factor max(0, 1 - 1/Var(t)) across the strategy family."""
    t = np.asarray(t, float)
    t = t[np.isfinite(t)]
    v = t.var(ddof=1) if len(t) > 1 else 0.0
    return max(0.0, 1.0 - 1.0 / v) if v > 0 else 0.0


# ====================================================================================== compact storage
def pack(obj_arrays):
    """dict name -> numpy array, zlib compressed."""
    head = [[k, a.dtype.str, list(a.shape)] for k, a in obj_arrays.items()]
    h = json.dumps(head).encode()
    return zlib.compress(np.int32(len(h)).tobytes() + h + b"".join(np.ascontiguousarray(a).tobytes() for a in obj_arrays.values()), 6)


def unpack(blob):
    raw = zlib.decompress(bytes(blob))
    n = int(np.frombuffer(raw[:4], np.int32)[0])
    off = 4 + n
    out = {}
    for name, dt, shape in json.loads(raw[4:4 + n]):
        size = int(np.prod(shape)) * np.dtype(dt).itemsize
        out[name] = np.frombuffer(raw[off:off + size], dtype=dt).reshape(shape)
        off += size
    return out


def short_id(*parts):
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:14]


def _pg_type(s):
    if s.name == "blob":
        return "bytea"
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if pd.api.types.is_integer_dtype(s):
        return "int"
    if pd.api.types.is_float_dtype(s):
        return "real"
    return "text"


def pg_value(v):
    """NaN / NA / inf -> NULL, numpy scalars -> python."""
    if v is None or (not isinstance(v, (str, bytes)) and pd.isna(v)):
        return None
    if isinstance(v, (float, np.floating)) and not math.isfinite(v):
        return None
    return v.item() if isinstance(v, np.generic) else v


def write_table(conn, table, frame, app, tag, log=print):
    """replace the rows of (app, tag) in nba_research.<table>; the table is created from the frame's dtypes."""
    if not table.startswith("x2_"):
        raise ValueError("only x2_ tables")
    cols = list(frame.columns)
    q = ", ".join(f'"{c}"' for c in cols)
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(f"CREATE TABLE IF NOT EXISTS nba_research.{table} (" + ", ".join(f'"{c}" {_pg_type(frame[c])}' for c in cols) + ")")
            for c in cols:
                cur.execute(f'ALTER TABLE nba_research.{table} ADD COLUMN IF NOT EXISTS "{c}" {_pg_type(frame[c])}')
            cur.execute(f"DELETE FROM nba_research.{table} WHERE app = %s AND tag = %s", (app, tag))
            with cur.copy(f"COPY nba_research.{table} ({q}) FROM STDIN") as cp:
                for row in frame.itertuples(index=False, name=None):
                    cp.write_row([pg_value(v) for v in row])
    size = conn.execute(f"SELECT pg_size_pretty(pg_total_relation_size('nba_research.{table}'))").fetchone()[0]
    log(f"wrote {len(frame):,} rows to nba_research.{table} (table now {size})")


# ====================================================================================== tests
def _eq(a, b, tol=1e-9):
    assert abs(a - b) < tol, (a, b)


def run_tests():
    dates = (pd.Timestamp("2026-10-20") + pd.to_timedelta(np.arange(100), "D")).strftime("%Y-%m-%d").values

    f = month_folds(dates, 40)
    assert [x["fold"] for x in f] == ["2026-11", "2026-12", "2027-01"] or f[0]["test_from"] == dates[40]
    for x in f:
        tr, te = fold_days(dates, x)
        assert not (tr & te).any() and dates[tr].max() < dates[te].min()
    per = np.r_[np.full(20, 2), np.full(40, 3), np.full(40, 4)]
    pf = period_folds(dates, per)
    assert [x["fold"] for x in pf] == ["26B1", "26B2"] and pf[0]["train_periods"] == [0, 1, 2]
    print("ok  month and period folds never overlap train and test")

    cnt = np.full((2, 4), 30.0)
    pnl = np.array([[6.0, 5.0, -8.0, -8.0], [-1.0, -1.0, -1.0, -1.0]])
    r = best_bands(cnt, pnl, min_n=30, min_days=20)
    assert (r["i"][0], r["j"][0], r["n"][0]) == (1, 2, 60) and not np.isfinite(r["z"][1])
    _eq(r["roi"][0], 11 / 60)
    assert best_bands(cnt, pnl, min_n=100, min_days=20)["z"][0] == -np.inf
    print("ok  best band per group (known answer)")

    X = np.zeros((200, 3), np.float32)
    X[:, 0] = np.arange(200)
    X[:, 1] = np.arange(200) % 2
    X[:, 2] = 5
    prof = column_profile(X, np.arange(100))
    assert prof[2] is None and prof[1][0] == "bin"
    _eq(prof[0][1][0.5], 49.5)                                    # thresholds from the universe (first 100) only
    C, meta = build_conditions(X, prof, np.arange(100, 200), min_n=10)
    assert all(m[0] != 0 or m[1] == "ge" for m in meta)           # test rows are all above the training quantiles
    m = cond_mask(X, np.arange(100, 200), [(0, "le", 0.5)], np.arange(100))
    assert not m.any()
    assert cond_mask(X, np.arange(10), [(1, "is", 1.0)], np.arange(100)).sum() == 5
    print("ok  conditions use training quantiles only")

    rng = np.random.default_rng(3)
    n = 3000
    C = rng.random((n, 25)) < 0.5
    y = (rng.random(n) < np.where(C[:, 3] & C[:, 7], 0.75, 0.45)).astype(np.int8)
    Y = np.vstack([y] + [rng.permutation(y) for _ in range(20)])
    pnl = np.where(Y == 1, 0.87, -1.0).T
    meta = [(c, "is", 1.0, 1.0) for c in range(25)]
    out, info = stack_search(C, meta, pnl, y, min_n=50, top=2)
    assert sorted(c[0] for c in out[0]["conds"]) == [3, 7] and info["p_search"] <= 1 / 21 + 1e-9
    both = C[:, 3] & C[:, 7]
    assert out[0]["n"] == both.sum()
    _eq(out[0]["roi"], pnl[both, 0].mean(), 1e-4)
    _eq(out[0]["uplift"], pnl[both, 0].mean() - pnl[:, 0].mean(), 1e-4)
    base = np.ones(n, bool)
    df_ = pd.DataFrame(dict(y=y.astype(float), dec=1.87, d=np.arange(n) % 20, prop="points", line_type="regular", side="O", mult=1.0))
    ref = E.layer_search(df_, base, {f"c{i}": C[:, i] for i in range(25)}, 3, 50, 0)
    _eq(float(ref.set_index("layers").loc["c3 & c7"].roi), out[0]["roi"], 1e-4)
    noise = rng.integers(0, 2, n).astype(np.int8)
    Yn = np.vstack([noise] + [rng.permutation(noise) for _ in range(20)])
    _, inf_n = stack_search(C, meta, np.where(Yn == 1, 0.87, -1.0).T, noise, min_n=50)
    assert inf_n["p_search"] > 1 / 21
    print("ok  stacked-filter search finds the planted pair and matches the engine's brute force")

    nv = neighbour_variants(dict(i=1, j=5), [(0, "ge", 0.5), (1, "is", 1.0)])
    assert nv["q0+0.10"][1][0] == (0, "ge", 0.6) and nv["drop1"][1] == [(0, "ge", 0.5)] and nv["j+2"][0]["j"] == 7 and "j-2" in nv
    print("ok  neighbour variants")

    # slips
    syn, inf = E.prepare_legs(E.synthetic(20000, 60), "underdog", E.Opts(), trailing=False)
    L = make_legs(syn, "underdog")
    R = E.rank_registry(syn)
    pool = E.pool_by_day(syn, np.ones(len(syn), bool), R["p_mkt"])
    order = pool[min(pool)]
    rules = rules_for("underdog")
    for comp in COMPOSITIONS:
        sl = compose(L, order, 3, comp, rules)
        assert sl and all(len(s) == 3 and len({L.player[i] for i in s}) == 3 and len({L.team[i] for i in s}) == 3 for s in sl), comp
        if comp == "one_game":
            assert all(len({L.game[i] for i in s}) == 3 for s in sl)
        if comp == "wheel":
            assert len({s[0] for s in sl}) == 1
    bad = pool_filter(L, "underdog", "standard", 3, order)
    assert all(L.prop[i] == "rebounds" and L.side[i] == "less" for i in bad) and pool_filter(L, "underdog", "flex", 3, order) == order
    Y = np.vstack([syn.y.values.astype(np.int8), np.roll(syn.y.values.astype(np.int8), 7)])
    slips = np.array(compose(L, order, 4, "chunk", rules))
    a = grade_many(L, "flex", slips, Y)
    b = E.grade_slips(L, "flex", slips)
    assert np.allclose(a[0], b) and np.allclose(a[1], E.grade_slips(L, "flex", slips, Y[1]))
    print("ok  compositions (team, game, rebound-under rules) and vectorised grading equals the engine's")

    class G:                                   # one game: legs 0, 1 are team-mates, leg 2 is their opponent
        app, opts = "underdog", None
        line_type, side, mult = ["standard"] * 3, ["more"] * 3, [1.0] * 3
        game, team, player, prop, spread = ["g"] * 3, ["A", "A", "B"], list("xyz"), ["points"] * 3, [0.0] * 3
    assert rules_for("underdog")["one_per_game"] and not rules_for("underdog", one_per_game=False)["one_per_game"]
    assert not rules_for("betr")["one_per_game"] and rules_for("fliff")["one_per_game"]
    assert compose(G, [0, 1, 2], 2, "chunk", rules_for("underdog")) == []
    assert compose(G, [0, 1, 2], 2, "chunk", rules_for("underdog", one_per_game=False)) == [[0, 2]]
    _eq(payout_of(G, "standard", [0, 2], (1, 1)), 3.37)
    G.opts = dict(ud_sg_factor=UD_SG_SENSITIVITY)
    _eq(payout_of(G, "standard", [0, 2], (1, 1)), 2.99)                       # opts are part of the cache key
    G.opts = None
    _eq(payout_of(G, "standard", [0, 2], (1, 1)), 3.37)
    try:
        payout_of(G, "standard", [0, 1], (1, 1))
        raise AssertionError("same-team 2-pick priced")
    except NotAllowed:
        pass
    assert payout_of(G, "flex", [0, 1, 2], (1, 1, 1)) < 3.25                  # team is passed: same-team pair cuts Flex
    assert {s for s, _ in structures_for("fliff")} == {"max"}
    try:
        slip_payout("fliff", "flex", slip_legs(G, [0, 2]), ["hit", "hit"])
        raise AssertionError("Fliff Flex priced")
    except NotOffered:
        pass
    print("ok  Underdog one leg per game, team-aware pricing, same-game sensitivity opts, Fliff Max only")

    class T:                                                       # toy legs: modifiers 1.0 and 0.5
        app = "underdog"
        line_type, side = ["standard"] * 4, ["more"] * 4
        mult, game = [1.0, 1.0, 1.0, 0.5], ["a", "b", "c", "d"]
        team, player, prop = ["A", "B", "C", "D"], list("wxyz"), ["points"] * 4
        spread = [0.0] * 4
    _eq(slip_ev(T, "standard", [0, 1], [0.6, 0.6]), 3.5 * 0.36)
    # add-a-leg: third leg joins iff p > M_old / M_new = 3.5 / 6.5
    for p3, size in ((0.54, 3), (0.53, 2)):
        _PAY.clear()
        s = addleg_slips(T, [0, 1, 2], "standard", rules_for("underdog", max_shared_players=None, min_teams=1), [0.6, 0.6, p3, 0.6], [2, 3])
        assert len(s[0]) == size, (p3, s)
    print("ok  slip EV and the add-a-leg rule (p > M_old / M_new)")

    tie, d = np.arange(200000), np.arange(200000) % 100
    g = gone_mask(tie, d, 0.2)
    assert abs(g.mean() - 0.2) < 0.01 and (g == gone_mask(tie, d, 0.2)).all() and not gone_mask(tie, d, 0).any()

    class U:
        app = "underdog"
        line_type, side, mult = ["standard"] * 8, ["more"] * 8, [1.0] * 8
        game, team, player = list("abcdefgh"), list("ABCDEFGH"), list("pqrstuvw")
        prop, spread = ["points"] * 8, [0.0] * 8
    U.line_type = ["standard"] * 8
    gone = np.zeros(8, bool)
    gone[1] = True
    ru = rules_for("underdog")
    sl = [[0, 1, 2], [3, 4, 5]]
    assert resolve_gone(U, "underdog", "flex", sl, list(range(8)), gone, "sub", ru) == [("flex", [0, 2, 6]), ("flex", [3, 4, 5])]
    assert resolve_gone(U, "underdog", "flex", sl, list(range(8)), gone, "shrink", ru) == [("standard", [0, 2]), ("flex", [3, 4, 5])]
    assert resolve_gone(U, "underdog", "flex", sl, list(range(8)), gone, "drop", ru) == [("flex", [3, 4, 5])]
    assert resolve_gone(U, "underdog", "standard", [[0, 1]], list(range(2)), gone, "shrink", ru) == []      # never one leg
    U.line_type = ["standard", "goblin"] + ["standard"] * 6                                                    # class is preserved
    assert resolve_gone(U, "underdog", "flex", [[0, 1, 2]], list(range(8)), gone, "sub", ru) == [("standard", [0, 2])]
    assert shrunk_structure("prizepicks", "flex", 2) == "flex" and shrunk_structure("fliff", "max", 2) == "max"
    print("ok  leg-gone rules: sub same class / shrink / drop, never a single leg")

    P = np.array([[1.0], [-1], [-1], [2]])
    S = np.ones((4, 1))
    pm = period_metrics(P, S, np.array([1, 1, 3, 4]))
    _eq(pm.roi.iloc[0], 0.25)
    _eq(pm.roi_2526.iloc[0], 0.0)
    _eq(pm.roi_26B.iloc[0], 0.5)
    _eq(pm.maxdd.iloc[0], 2.0)
    assert pm.streak.iloc[0] == 2 and pm.slips_26A.iloc[0] == 0 and pm.drought.iloc[0] == 2
    wf, st = past_positive_roi(np.array([[1.0], [-1], [2]]), np.ones((3, 1)), dates[:3],
                               [dict(fold=str(i), test_from=dates[i], test_to=dates[i]) for i in range(3)])
    _eq(wf[0], -1.0)                                              # day 2 played (past +1), day 3 not (past 0)
    assert st[0] == 1
    print("ok  per-period metrics and past-positive walk-forward")

    _eq(run_placebo_p(5, [1, 2, 6]), 0.5)
    rng = np.random.default_rng(1)
    noise = rng.normal(0, 1, (200, 40))
    edge = noise.copy()
    edge[:, 5] += 0.6
    a, b = reality_check(noise, B=400), reality_check(edge, B=400)
    assert a["p_rc"] > 0.05 and a["p_spa"] > 0.05 and b["p_rc"] < 0.02 and b["p_spa"] < 0.02 and b["best"] == 5
    assert reality_check(-np.abs(noise), B=100)["p_spa"] == 1.0
    print("ok  White reality check and Hansen SPA (noise passes, planted edge detected)")

    r = rng.normal(0.3, 1, 300)
    one, many = deflated_sharpe(r, 0.1, 2), deflated_sharpe(r, 0.1, 100000)
    assert one > 0.99 and many < one and deflated_sharpe(rng.normal(0, 1, 300), 0.1, 1000) < 0.5
    assert pbo_cscv(edge) < 0.05 and pbo_cscv(noise) > 0.2
    good_then_bad = np.zeros((100, 2))
    good_then_bad[:50, 0], good_then_bad[50:, 0] = 1, -1
    assert pbo_cscv(good_then_bad + rng.normal(0, .01, (100, 2)), 2) == 1.0
    print("ok  deflated Sharpe and probability of backtest overfitting")

    assert longest_underwater([1, -1, -1, 0.5, 2, -1]) == 3
    assert underwater_q95(np.ones(20), 100, 50) == 0 and underwater_q95(-np.ones(20), 100, 50) == 100
    assert apply_stop([1, -1, -1, -1, 5], 2) == (-2.0, 4) and apply_stop([1, -1, 5], 2) == (5.0, 3)
    print("ok  under-water simulation and slump stop rule")

    # season weights: a player whose rate flips between seasons should get a low carry-over
    rows = []
    for season, start, p in (("2025-26", "2025-11-01", 0.9), ("2026-27", "2026-11-01", 0.1)):
        for k in range(60):
            day = str((pd.Timestamp(start) + pd.Timedelta(days=k)).date())
            for who in range(10):
                rows.append((day, season, f"a{who}", "points", "O", "regular", float(rng.random() < p), 0.5))
    wdf = pd.DataFrame(rows, columns="game_date season name_key prop side line_type y p_mkt".split())
    wdates = np.unique(wdf.game_date.values.astype(str))
    wdf["d"] = np.searchsorted(wdates, wdf.game_date.values.astype(str))
    res, loss = fit_weights(wdf, wdates, [dict(fold="x", test_from=wdates[-1], test_to=wdates[-1])], hs=(30, 960), ss=(0.05, 1.0))
    assert res[0]["s"] == 0.05
    # brute force check of one (h, s) cell
    last = wdf[wdf.d == len(wdates) - 1]
    tot = 0.0
    for row in last.itertuples():
        past = wdf[(wdf.name_key == row.name_key) & (wdf.d < row.d)]
        age = (pd.Timestamp(row.game_date) - pd.to_datetime(past.game_date)).dt.days.values
        w = 0.5 ** (age / 30) * np.where(past.season.values == row.season, 1.0, 0.05)
        p = np.clip(((w * past.y.values).sum() + 10 * 0.5) / (w.sum() + 10), .01, .99)
        tot += -(row.y * math.log(p) + (1 - row.y) * math.log(1 - p))
    _eq(float(loss.loc[(30, 0.05)].iloc[-1]), tot, 1e-6)
    w = day_weight(["2025-11-01", "2026-11-01", "2026-11-11", "2026-11-21"], "2026-11-21", 10, 0.5)
    _eq(w[2], 0.5)
    _eq(w[1], 0.25)
    assert w[3] == 0 and 0 < w[0] < 1e-6
    assert shrink_factor(rng.normal(0, 1, 5000) * 2) > 0.7 and shrink_factor(rng.normal(0, .9, 5000)) == 0
    print("ok  season weights fitted on log loss (brute force equal), EB shrink")

    assert [pg_value(v) for v in (None, np.nan, pd.NA, np.float32(1.5), float("inf"), "a", b"x", np.int64(3))] == [
        None, None, None, 1.5, None, "a", b"x", 3]
    a = dict(x=np.arange(5, dtype=np.int32), y=np.ones((2, 3), np.float32))
    b = unpack(pack(a))
    assert (b["x"] == a["x"]).all() and (b["y"] == a["y"]).all() and short_id("a", 1) == short_id("a", 1) != short_id("a", 2)
    print("ok  compact blob round trip")

    import research_x2_phase2_layers as P2
    import research_x2_phase3_slips as P3
    import research_x2_phase4_portfolio as P4
    P2.run_tests()
    P3.run_tests()
    P4.run_tests()
    print("X2 engine extension: all unit tests passed")


def bench(n_legs=100_000, days=300):
    import research_x2_phase2_layers as P2
    import research_x2_phase3_slips as P3
    import research_x2_phase4_portfolio as P4
    t = time.time
    t0 = t()
    df, info = E.prepare_legs(E.synthetic(n_legs, days), "underdog", E.Opts())
    R = E.rank_registry(df)
    ctx = Ctx(df, info["dates"], R)
    print(f"prepare + {len(R)} ranks + 20 shuffles on {len(df):,} legs, {days} days: {t() - t0:.1f}s")
    folds = month_folds(info["dates"])
    t0 = t()
    specs = select_bases_recompute(ctx, folds, max_slots=20, per_group=1)
    print(f"walk-forward base selection ({len(folds)} folds): {t() - t0:.1f}s, {len(specs)} slot-folds")
    t0 = t()
    rng = np.random.default_rng(0)
    names, X = P2.feature_matrix(ctx, rng.normal(0, 1, (ctx.N, 250)).astype(np.float32), [f"sig{i}" for i in range(250)])
    lay = P2.run_layers(ctx, names, X, specs, folds)
    dt = t() - t0
    print(f"layer search {len(specs)} slot-folds x {len(names)} columns: {dt:.1f}s ({dt / max(len(specs), 1):.2f}s per slot-fold), "
          f"{len(lay)} rows")
    t0 = t()
    res = P3.run_slips(ctx, names, X, lay, "underdog", dict(P3.DEFAULTS, max_policies=10, ks=(8, 16), pull_rate=0.2))
    st = res["strategies"]
    dt = t() - t0
    print(f"slip grid: {len(st)} strategies, {int(st.slips.sum()):,} slips: {dt:.1f}s ({dt / max(len(st), 1) * 1000:.0f} ms each)")
    t0 = t()
    strat = P4.decode(res["strategies"], res["daily"], res["sets"], res["legs"], "underdog")
    out = P4.run_portfolio(strat, dict(P4.DEFAULTS, budgets=(6, 12, 30), max_budget=30))
    print(f"portfolio: {len(strat['meta'])} strategies, 3 budgets: {t() - t0:.1f}s, {len(out)} rows")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "bench":
        bench(*(int(x) for x in sys.argv[2:]))
    else:
        run_tests()
