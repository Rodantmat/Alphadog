#!/usr/bin/env python3
"""
X2 Underdog day-level exposure caps on the frozen rule ud_mixU_std2_k10_v1. Research only.
The data, walk-forward band selection, ranking, slip fill rules and payout tables are NOT copied: the top part of
research_x2_ud_shadow.py (everything before its "shadow mode" section) is executed unchanged in MODE=pack, which writes nothing.
Writes only nba_research.x2_ud_caps_out.  env: SAMPLE_FROM / SAMPLE_TO (evaluate those days only), WRITE=0 dry run.
"""
import json
import math
import os
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = open(os.path.join(_HERE, "research_x2_ud_shadow.py")).read()
_MARK = "# ====================================================================== shadow mode"
assert _SRC.count(_MARK) == 1
os.environ["MODE"] = "pack"
WRITE_OUT = os.environ.get("WRITE", "1") == "1"
exec(compile(_SRC.split(_MARK)[0], "research_x2_ud_shadow.py", "exec"), globals())

# ---------------------------------------------------------------- v1 grading / stats (same formulas as run_pack)
day_era = np.array([0 if x < "2026-02-20" else 1 if x < "2026-07-30" else 2 for x in dates])
TABS = {False: table([(STD_TODAY, FLEX_TODAY)] * 3, "standard"), True: table(ERAS, "standard")}
PRICES = [("today", False), ("era", True)]
PERS = [("2024-25", lambda p: p == 0), ("2025-26", lambda p: p == 1), ("26A", lambda p: p == 2),
        ("26B", lambda p: p == 3), ("2026-27", lambda p: p >= 2)]


def grade(items, era):
    if not items:
        return np.zeros(0)
    days = np.array([it[0] for it in items], np.int64)
    L_ = np.array([it[1] for it in items], np.int64)
    res = y[L_]
    hit, miss, void = res == 1, res == 0, res == -1
    r = 2 - void.sum(1)
    base = TABS[era][day_era[days], r, miss.sum(1)]
    v = np.minimum(5000.0, np.floor(base * np.where(hit, mult[L_], 1.0).prod(1) * 100 + 1e-6) / 100)
    return np.where(r < 2, 1.0, v)


def arrays(items, pay):
    days = np.array([it[0] for it in items], np.int64)
    return np.bincount(days, weights=pay - 1, minlength=D), np.bincount(days, minlength=D).astype(float)


def block_ix(n, B=4000, block=7, seed=7):
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n, (B, int(math.ceil(n / block))))
    return (starts[:, :, None] + np.arange(block)).reshape(B, -1)[:, :n] % n


def stats(p, s, dm):
    idx = np.flatnonzero(dm & (s > 0))
    if not len(idx):
        return None
    pd_, sd_ = p[idx], s[idx]
    eq = np.cumsum(pd_)
    peak = np.maximum.accumulate(np.r_[0.0, eq])[1:]
    dt = dates[idx].astype("datetime64[D]")
    streak = best = 0
    for v in pd_:
        streak = streak + 1 if v < -1e-9 else 0
        best = max(best, streak)
    top, last, drought = 0.0, dt[0], 0
    for t, e in zip(dt, eq):
        if e > top + 1e-9:
            top, last = e, t
        else:
            drought = max(drought, int((t - last).astype(int)))
    order = np.argsort(-pd_)
    wo = {k: (pd_[order[k:]].sum() / sd_[order[k:]].sum() if sd_[order[k:]].sum() else np.nan) for k in (3, 5)}
    return dict(slips=int(sd_.sum()), days=len(idx), spd=sd_.sum() / len(idx), u=pd_.sum(), roi=pd_.sum() / sd_.sum(),
                ld=int((pd_ < -1e-9).sum()), streak=best, dd=float((peak - eq).max()), drought=drought, wo3=wo[3], wo5=wo[5])


# ---------------------------------------------------------------- day selection with caps, pairings
def pick_day(order, K, P, T, G):
    out, pc_, tc, gc = [], Counter(), Counter(), Counter()
    for i in order:
        if len(out) == K:
            break
        t = team[i]
        if (P and pc_[player[i]] >= P) or (T and t is not None and tc[t] >= T) or (G and gc[game[i]] >= G):
            continue
        out.append(i)
        pc_[player[i]] += 1
        if t is not None:
            tc[t] += 1
        gc[game[i]] += 1
    return out


def ok_pair(a, b):
    return player[a] != player[b] and game[a] != game[b] and team[a] is not None and team[b] is not None and team[a] != team[b]


def gp(s):
    return tuple(sorted((game[s[0]], game[s[1]])))


def spread_pairs(legs):
    """Most slips first (always draw from the most loaded games), then as few repeated game-pairs as possible."""
    rem = [i for i in legs if team[i] is not None]
    rank = {i: n for n, i in enumerate(legs)}
    slips, seen, used_gp = [], set(), Counter()

    def valid(a, b):
        return ok_pair(a, b) and frozenset((player[a], player[b])) not in seen

    while len(rem) > 1:
        load = Counter(game[i] for i in rem)
        for a in sorted(rem, key=lambda i: (-load[game[i]], rank[i])):
            c = [b for b in rem if b != a and valid(a, b)]
            if c:
                b = min(c, key=lambda b_: (-load[game[b_]], used_gp[gp((a, b_))], rank[b_]))
                break
        else:
            break
        s = sorted((a, b), key=rank.get)
        slips.append(s)
        seen.add(frozenset((player[a], player[b])))
        used_gp[gp(s)] += 1
        rem = [i for i in rem if i not in s]

    def cost():
        c = Counter(gp(s) for s in slips)
        return sum(n * (n - 1) for n in c.values())

    improved = True
    while improved and cost():
        improved = False
        for x in range(len(slips)):
            for z in range(x + 1, len(slips)):
                a, b = slips[x]
                c, d_ = slips[z]
                for n1, n2 in (((a, c), (b, d_)), ((a, d_), (b, c))):
                    old = (slips[x], slips[z])
                    others = {frozenset(player[i] for i in s) for k, s in enumerate(slips) if k not in (x, z)}
                    k1, k2 = frozenset(player[i] for i in n1), frozenset(player[i] for i in n2)
                    if not (ok_pair(*n1) and ok_pair(*n2)) or k1 == k2 or k1 in others or k2 in others:
                        continue
                    before = cost()
                    slips[x], slips[z] = sorted(n1, key=rank.get), sorted(n2, key=rank.get)
                    if cost() < before:
                        improved = True
                        break
                    slips[x], slips[z] = old
    return slips


def build_caps(pools, K, P, T, G, pairing):
    items, filled = [], []
    for day_, order in pools.items():
        legs = pick_day(order, K, P, T, G)
        slips = compose(legs, 2, "chunk") if pairing == "chunk" else spread_pairs(legs)
        items += [(day_, s) for s in slips]
        filled.append((day_, len(legs), len(set(legs) - set(order[:K]))))
    return items, filled


def exposure(items, mask_days):
    pl, tm_, gm = Counter(), Counter(), Counter()
    for day_, s in items:
        if mask_days[day_]:
            for i in s:
                pl[(day_, player[i])] += 1
                tm_[(day_, team[i])] += 1
                gm[(day_, game[i])] += 1
    if not pl:
        return {}
    v = np.array(list(pl.values()))
    return dict(p_avg=float(v.mean()), p_max=int(v.max()), p_multi=float((v > 1).mean()),
                t_avg=float(np.mean(list(tm_.values()))), t_max=int(max(tm_.values())),
                g_avg=float(np.mean(list(gm.values()))), g_max=int(max(gm.values())))


# ---------------------------------------------------------------- run
mix = build_mix(MODEL_RANKS)[0]
POOLS = day_pools(mix)
SF, ST = os.environ.get("SAMPLE_FROM"), os.environ.get("SAMPLE_TO")
sample = bool(SF and ST)
if sample:
    POOLS = {k: v for k, v in POOLS.items() if SF <= str(dates[k]) <= ST}
    log(f"SAMPLE {SF}..{ST}: {len(POOLS)} pool days")

v1 = build(POOLS, 10, 2, "standard", "chunk")
mine = build_caps(POOLS, 10, None, None, None, "chunk")[0]
assert [(a, list(b)) for a, b in v1] == [(a, list(b)) for a, b in mine], "no-cap variant differs from v1 construction"
log(f"no-cap slips identical to v1 build: {len(v1)}")
if not sample:
    for lab, want_n, want_u in (("2026-27", 266, 26.5), ("2025-26", 815, 70.0)):
        sel = dict(PERS)[lab]
        p, s = arrays(mine, grade(mine, False))
        dm = test & sel(day_per)
        got = (int(s[dm].sum()), round(float(p[dm].sum()), 2))
        log(f"REPRO {lab}: slips {got[0]} units {got[1]:+} (expected {want_n} {want_u:+})")
        if got[0] != want_n or abs(got[1] - want_u) > 0.01:
            raise SystemExit("REPRODUCTION FAILED - stopping")

lab_ = lambda x: "-" if x is None else str(x)
KEYS = [(K, P, T, G, pr) for pr in ("chunk", "spread") for K in (10, 6, 8, 12, 16) for P in (None, 1, 2)
        for T in (None, 1, 2, 3) for G in (None, 2, 3, 4)]
BOOT = {}
for lab, sel in PERS:
    idx = np.flatnonzero(test & sel(day_per))
    BOOT[lab] = (idx, block_ix(len(idx))) if len(idx) else None

base_arr = {}      # (K, price) -> day profit / slips of the uncapped chunk rule at the same K
OUT = []
for n_done, (K, P, T, G, pr) in enumerate(KEYS):
    items, filled = build_caps(POOLS, K, P, T, G, pr)
    name = f"K{K} P{lab_(P)} T{lab_(T)} G{lab_(G)} {pr}"
    for pn, era in PRICES:
        p, s = arrays(items, grade(items, era))
        if (P, T, G, pr) == (None, None, None, "chunk"):
            base_arr[(K, pn)] = (p, s)
        for lab, sel in PERS:
            dm = test & sel(day_per)
            st_ = stats(p, s, dm)
            if st_ is None:
                continue
            fl = [(n, dp) for day_, n, dp in filled if dm[day_]]
            st_.update(fill=float(np.mean([a for a, _ in fl])), replaced=float(sum(b for _, b in fl) / max(1, sum(a for a, _ in fl))))
            st_.update(exposure(items, dm))
            if lab in ("2025-26", "2026-27", "26A", "26B") and BOOT[lab]:
                idx, ix = BOOT[lab]
                num, den = p[idx][ix].sum(1), s[idx][ix].sum(1)
                good = den > 0
                r = num[good] / den[good]
                st_["lo"], st_["hi"] = float(np.quantile(r, 0.05)), float(np.quantile(r, 0.95))
                # paired: same resampled days for the uncapped rule at the same K (10 = v1)
                bp, bs = base_arr[(K, pn)]
                bn, bd = bp[idx][ix].sum(1), bs[idx][ix].sum(1)
                g2 = good & (bd > 0)
                diff = num[g2] / den[g2] - bn[g2] / bd[g2]
                st_["d_lo"], st_["d_hi"] = float(np.quantile(diff, 0.05)), float(np.quantile(diff, 0.95))
                st_["d_roi"] = float(st_["roi"] - bp[idx].sum() / bs[idx].sum())
            OUT.append((name, pn, lab, st_))
    if n_done % 60 == 0:
        log(f"{n_done + 1}/{len(KEYS)} {name}")

for name, pn, lab, s in OUT:
    if pn == "today" and name in ("K10 P- T- G- chunk", "K10 P1 T- G- chunk", "K10 P1 T1 G2 chunk", "K10 P1 T- G- spread"):
        md(f"{name} {lab}: slips {s['slips']} spd {s['spd']:.2f} u {s['u']:+.1f} roi {100 * s['roi']:+.1f}% ld {s['ld']}/{s['days']} "
           f"streak {s['streak']} dd {s['dd']:.1f} legs/player {s.get('p_avg', 0):.2f} max {s.get('p_max')}")

if WRITE_OUT and not sample:
    def clean(v):
        out = {}
        for a, b in v.items():
            out[a] = None if b != b else round(float(b), 5)
        return json.dumps(out)
    conn.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_ud_caps_out (section text, variant text, pricing text, period text,"
                 " v jsonb, run_at timestamptz default now())")
    with conn.transaction():
        conn.execute("DELETE FROM nba_research.x2_ud_caps_out")
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO nba_research.x2_ud_caps_out (section, variant, pricing, period, v) VALUES ('variant',%s,%s,%s,%s)",
                            [(n, pn, l, clean(s)) for n, pn, l, s in OUT])
    log(f"stored {len(OUT)} rows")
log("DONE")
