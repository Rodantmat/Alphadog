#!/usr/bin/env python3
"""X2 ONLINE7: first tests of the gaps left by the exhaustion audit (nba/research/X2_ONLINE7_R1.md). Read only.
T1 cross-app price anchor (devig of two-sided Sleeper/Fliff multipliers at the same line)
T2 exchange / Pinnacle anchor vs all-book mean   T3 low-count line cells   T4 cross-app routing   T5 skew flag, weekend."""
import io
import os

import numpy as np
import pandas as pd
import psycopg

import research_x2_settle as ST  # settle_slip + payout tables (imported, not edited)

BE = {"prizepicks": 0.5503, "betr": 0.5503, "underdog": 0.5358}
STAKE = {"prizepicks": 5, "underdog": 2, "fliff": 10, "sleeper": 5, "betr": 2}
APPS = ["prizepicks", "underdog", "sleeper", "fliff", "betr"]
KEY = ["game_date", "name_key", "prop", "line"]
RNG = np.random.default_rng(7)
NV = 0


def copy_df(con, sql):
    buf = io.BytesIO()
    with con.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH CSV HEADER") as cp:
        for d in cp:
            buf.write(bytes(d))
    buf.seek(0)
    return pd.read_csv(buf, low_memory=False)


def boot(day, num, den):
    g = pd.DataFrame({"d": np.asarray(day), "a": np.asarray(num), "b": np.asarray(den)}).groupby("d")[["a", "b"]].sum()
    a, b, n = g.a.to_numpy(float), g.b.to_numpy(float), len(g)
    if n < 2:
        return (np.nan, np.nan, np.nan, n)
    i = RNG.integers(0, n, (2000, n))
    r = a[i].sum(1) / b[i].sum(1)
    return (a.sum() / b.sum(), np.percentile(r, 2.5), np.percentile(r, 97.5), n)


def leg_line(tag, d):
    global NV
    NV += 1
    d = d[d.status.isin(list("WLTV"))]
    if len(d) == 0:
        print(f"{tag} | n=0")
        return
    r, lo, hi, nd = boot(d.game_date, d.profit, np.ones(len(d)))
    wl = d[d.status.isin(["W", "L"])]
    hit = (wl.status == "W").mean() if len(wl) else np.nan
    print(f"{tag} | n={len(d)} days={nd} hit={hit*100:.1f} roi={r*100:+.1f} [{lo*100:+.1f},{hi*100:+.1f}]", flush=True)


def periods(d):
    yield "26-27", d[d.season3 == "26-27"]
    yield "OctNov", d[(d.season3 == "26-27") & (d.game_date < "2026-12-01")]
    yield "Dec", d[d.game_date >= "2026-12-01"]


def top(d, col, k, minv=None):
    """top k per day, one leg per player. Selection happens before results are looked at."""
    x = d[d[col].notna()]
    if minv is not None:
        x = x[x[col] >= minv]
    x = x.sort_values(["game_date", col, "name_key", "prop"], ascending=[True, False, True, True])
    x = x.drop_duplicates(["game_date", "name_key"])
    return x.groupby("game_date").head(k)


# ------------------------------------------------------------------------------------------------ slips
def day_slip(legs, size):
    """first `size` legs of an already ranked day, needing two teams."""
    pick = []
    for r in legs.itertuples(index=False):
        if len(pick) == size - 1 and len({p.team for p in pick} | {r.team}) < 2:
            continue
        pick.append(r)
        if len(pick) == size:
            return pick
    return None


def settle(app, struct, pick):
    L = [{"status": p.status, "mult": float(p.m), "team": p.team, "game_id": p.game_id, "side": "less" if p.side == "U" else "more",
          "player": p.name_key} for p in pick]
    return ST.settle_slip(app, struct, L)


STRUCTS = {"prizepicks": [("2P", "power", 2), ("3P", "power", 3), ("3F", "flex", 3), ("4F", "flex", 4)],
           "betr": [("2P", "perfect", 2), ("3P", "perfect", 3), ("3F", "flex", 3), ("4F", "flex", 4)],
           "underdog": [("2P", "standard", 2), ("3F", "flex", 3), ("4F", "flex", 4)],
           "sleeper": [("2P", "max", 2), ("3P", "max", 3), ("3F", "flex", 3), ("4F", "flex", 4)],
           "fliff": [("2P", "max", 2), ("3P", "max", 3)]}


def dd_stats(s):
    """s = daily dollar P&L series ordered by date."""
    eq = s.cumsum().to_numpy()
    peak = np.maximum.accumulate(np.maximum(eq, 0))
    mdd = float((peak - eq).max()) if len(eq) else 0
    lose = drought = a = b = 0
    hi = 0.0
    for v, e in zip(s.to_numpy(), eq):
        a = a + 1 if v < 0 else 0
        lose = max(lose, a)
        if e > hi + 1e-9:
            hi, b = e, 0
        else:
            b += 1
        drought = max(drought, b)
    return mdd, lose, drought, float((s < 0).mean() * 100)


def slips(tag, P, col):
    """one slip a day per app and structure from the ranking `col`; combined book = all apps of a structure."""
    combined = {}
    for app in APPS:
        d = P[(P.app == app) & (P.season3 == "26-27")]
        d = top(d, col, 12)
        if not len(d):
            continue
        for nm, struct, size in STRUCTS[app]:
            rows = []
            for day, g in d.groupby("game_date"):
                pick = day_slip(g, size)
                if pick is None or any(p.status not in ("W", "L", "T", "V") for p in pick):
                    continue
                try:
                    m = settle(app, struct, pick)
                except Exception as e:  # payout not offered
                    print("skip", app, nm, type(e).__name__, str(e)[:80])
                    break
                rows.append((day, (m - 1) * STAKE[app], STAKE[app]))
            if not rows:
                continue
            x = pd.DataFrame(rows, columns=["d", "pl", "st"])
            combined.setdefault(nm, []).append(x)
            slip_line(f"{tag} {app} {nm}", x)
    for nm, lst in combined.items():
        x = pd.concat(lst).groupby("d", as_index=False)[["pl", "st"]].sum()
        slip_line(f"{tag} COMBINED {nm} ({len(lst)} apps)", x)


def slip_line(tag, x):
    global NV
    NV += 1
    out = []
    for per, y in (("26-27", x), ("OctNov", x[x.d < "2026-12-01"]), ("Dec", x[x.d >= "2026-12-01"])):
        if len(y) < 2:
            continue
        r, lo, hi, n = boot(y.d, y.pl, y.st)
        out.append(f"{per} {r*100:+.1f} [{lo*100:+.0f},{hi*100:+.0f}] d={n}")
    mdd, lose, dr, pl = dd_stats(x.sort_values("d").pl)
    print(f"{tag} | {' ; '.join(out)} | maxDD=${mdd:.0f} losingRun={lose} drought={dr} losingDays={pl:.0f}% pl=${x.pl.sum():+.0f}", flush=True)


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"])
    con.read_only = True
    L = copy_df(con, """SELECT game_date,app,name_key,prop,line,side,mult,p_mkt,p_nov,p_px,p_pin,special,side_status,
        prediction_market,team,game_id,mean20,stat_actual FROM nba_research.x2_legs
        WHERE line_type='regular' AND NOT coalesce(is_alt,false) AND app IN ('prizepicks','underdog','sleeper','fliff','fliff_sb','betr')""")
    S = copy_df(con, "SELECT game_date,app,name_key,prop,line,side,status FROM nba_research.x2_settle_legs WHERE app IN ('prizepicks','underdog','sleeper','fliff','betr')")
    F = copy_df(con, """SELECT game_date,app,name_key,prop,line,side,p_win,break_even FROM nba_research.x2_final2_v
        WHERE game_date>='2025-10-01' AND app IN ('prizepicks','underdog','sleeper','fliff','betr')""")
    con.close()
    L["game_date"] = L.game_date.astype(str).str[:10]
    S["game_date"] = S.game_date.astype(str).str[:10]
    F["game_date"] = F.game_date.astype(str).str[:10]
    print("rows legs/settle/final2", len(L), len(S), len(F))
    K = KEY + ["app", "side"]
    L = L.drop_duplicates(K)
    S = S.drop_duplicates(K)
    F = F.drop_duplicates(K)

    # ---- cross-app anchor: two-sided decimal multipliers
    a = L[L.app.isin(["sleeper", "fliff", "fliff_sb"]) & (L.mult > 1)]
    a = a.pivot_table(index=KEY + ["app"], columns="side", values="mult", aggfunc="first").dropna().reset_index()
    a["pu"] = (1 / a.U) / (1 / a.U + 1 / a.O)
    a["co"] = np.where(a.app == "sleeper", "sleeper", "fliff")
    a = a.groupby(KEY + ["co"], as_index=False).pu.mean()
    w = a.pivot_table(index=KEY, columns="co", values="pu").reset_index()
    print("anchor keys", len(w), "both companies", int((w.fliff.notna() & w.sleeper.notna()).sum()) if "sleeper" in w else 0)

    P = L[L.app.isin(APPS)].merge(w, on=KEY, how="left").merge(S, on=K, how="left").merge(F, on=K, how="left")
    P["season3"] = np.where(P.game_date < "2025-10-01", "24-25", np.where(P.game_date < "2026-10-01", "25-26", "26-27"))
    for app in ["sleeper", "fliff"]:  # never anchor an app on itself
        if app not in P:
            P[app] = np.nan
    pu = np.where(P.app == "sleeper", P.fliff, np.where(P.app == "fliff", P.sleeper, P[["sleeper", "fliff"]].mean(axis=1)))
    P["xp"] = np.where(P.side == "U", pu, 1 - pu)
    print("POOL side_status/special counts 26-27:")
    print(P[P.season3 == "26-27"].groupby(["app", "side_status", "special", "prediction_market"], dropna=False).size().to_string())
    ok = (P.side_status.isna() | (P.side_status == 1))
    ok &= np.where(P.app == "prizepicks", P.special.isna() | P.special.isin([0, 3]),
                   np.where(P.app == "betr", P.special.isna() | (P.special == 0), True))
    ok &= ~((P.app == "underdog") & P.prediction_market.astype(str).isin(["t", "True", "1", "1.0"]))
    P = P[ok].copy()

    P["m"] = np.where(P.app.isin(["sleeper", "fliff", "underdog"]), P["mult"].fillna(1.0), 1.0)
    dec = np.where(P.app.isin(["sleeper", "fliff"]), P.m, P.m / P.app.map(BE).fillna(1))
    P["dec"] = dec
    P["profit"] = np.where(P.status == "W", P.dec - 1, np.where(P.status == "L", -1.0, 0.0))
    P = P[~(P.app.isin(["sleeper", "fliff"]) & ~(P["mult"] > 1))]
    P["x_ev"] = P.xp * P.dec - 1
    P["f_ev"] = P.p_win / P.break_even - 1
    P["mk_ev"] = P.p_mkt * P.dec - 1

    print("\n===== T1 cross-app anchor (2026-27, anchor = the other apps' two-sided multipliers at the same line)")
    for app in APPS:
        d = P[(P.app == app) & (P.season3 == "26-27")]
        x = d[d.xp.notna()]
        print(f"-- {app}: pool {len(d)} with anchor {len(x)} days {x.game_date.nunique()}")
        wl = x[x.status.isin(["W", "L"])]
        if len(wl):
            c = wl.groupby(pd.cut(wl.xp, [0, .45, .5, .53, .55, .57, .6, .65, 1]), observed=True).agg(n=("xp", "size"), p=("xp", "mean"), hit=("status", lambda s: (s == "W").mean()))
            print("   calibration", "; ".join(f"{i}: n={r.n} p={r.p*100:.1f} hit={r.hit*100:.1f}" for i, r in c.iterrows()))
        variants = [("random(all anchored)", x), ("top3 xEV", top(x, "x_ev", 3)), ("top10 xEV", top(x, "x_ev", 10)),
                    ("top10 xp", top(x, "xp", 10)), ("xEV>0 cap10", top(x, "x_ev", 10, 0.0)), ("xEV>0.03 cap10", top(x, "x_ev", 10, 0.03)),
                    ("xEV>0.08 cap10", top(x, "x_ev", 10, 0.08)), ("top10 f2.1 same legs", top(x, "f_ev", 10))]
        for nm, v in variants:
            for per, y in periods(v):
                leg_line(f"T1 {app} {nm} {per}", y)
    print("\n-- T1 slips: ranking = cross-app anchor EV")
    slips("T1x", P, "x_ev")
    print("\n-- control slips: ranking = f2.1 EV")
    slips("CTLf", P, "f_ev")

    print("\n===== T2 exchange anchor (Novig/ProphetX columns p_nov,p_px) and Pinnacle vs all-book mean, same legs, 26-27")
    P["sharp"] = P[["p_nov", "p_px"]].mean(axis=1)
    P["sh_ev"] = P.sharp * P.dec - 1
    P["pin_ev"] = P.p_pin * P.dec - 1
    for app in APPS:
        for src, col in (("exch", "sh_ev"), ("pinn", "pin_ev")):
            x = P[(P.app == app) & (P.season3 == "26-27") & P[col].notna()]
            if len(x) < 100:
                print(f"T2 {app} {src}: n={len(x)} too thin")
                continue
            print(f"-- {app} {src}: legs {len(x)} days {x.game_date.nunique()} {x.game_date.min()}..{x.game_date.max()}")
            for k in (3, 10):
                leg_line(f"T2 {app} top{k} by {src}", top(x, col, k))
                leg_line(f"T2 {app} top{k} by p_mkt same legs", top(x, "mk_ev", k))
            leg_line(f"T2 {app} {src}EV>0.03 cap10", top(x, col, 10, 0.03))
            leg_line(f"T2 {app} top10 p_mkt AND {src}EV>0", top(x[x[col] > 0], "mk_ev", 10))
            leg_line(f"T2 {app} top10 p_mkt AND {src}EV<=0", top(x[x[col] <= 0], "mk_ev", 10))
            leg_line(f"T2 {app} random", x)

    print("\n===== T3 low-count line cells, all seasons, all playable regular legs (no ranking)")
    lb = np.where(P.line >= 2.5, "2.5+", P.line.astype(str))
    P["cell"] = P.prop + " " + lb
    P.loc[(P.prop == "points") & (P.line >= 20), "cell"] = "points 20+"
    P.loc[(P.prop == "assists") & (P.line <= 3.5), "cell"] = "assists <=3.5"
    cells = ["steals 0.5", "steals 1.5", "blocks 0.5", "blocks 1.5", "threes_made 0.5", "threes_made 1.5", "threes_made 2.5+", "stocks 1.5", "stocks 2.5+", "points 20+", "assists <=3.5"]
    for cell in cells:
        for side in "UO":
            c = P[(P.cell == cell) & (P.side == side)]
            for (s3, app), y in c.groupby(["season3", "app"]):
                if len(y) >= 150:
                    wl = y[y.status.isin(["W", "L"])]
                    leg_line(f"T3 {cell} {side} {app} {s3} pmkt={wl.p_mkt.mean()*100:.1f}", y)

    print("\n===== T4 cross-app routing by f2.1 EV (25-26 and 26-27)")
    f = P[P.f_ev.notna() & (P.season3 != "24-25")]
    pooled = f.sort_values(["game_date", "f_ev"], ascending=[True, False]).drop_duplicates(["game_date", "name_key"])
    for k in (3, 10):
        for s3 in ("25-26", "26-27"):
            v = pooled[pooled.season3 == s3].groupby("game_date").head(k)
            leg_line(f"T4 pooled-apps top{k} {s3} mix={dict(v.app.value_counts())}", v)
            for app in APPS:
                y = f[(f.app == app) & (f.season3 == s3)]
                if len(y):
                    leg_line(f"T4 {app} only top{k} {s3}", top(y, "f_ev", k))
    for size in (2, 3):
        rows = {}
        for app in APPS:
            d = top(f[f.app == app], "f_ev", 12)
            for day, g in d.groupby("game_date"):
                pick = day_slip(g, size)
                if pick is None or any(p.status not in ("W", "L", "T", "V") for p in pick):
                    continue
                struct = {"prizepicks": "power", "underdog": "standard" if size == 2 else "flex", "betr": "perfect", "sleeper": "max", "fliff": "max"}[app]
                try:
                    allwin = settle(app, struct, [p._replace(status="W") for p in pick])
                    m = settle(app, struct, pick)
                except Exception:
                    continue
                pr = float(np.prod([p.p_win for p in pick]))
                rows.setdefault(day, []).append((pr * allwin - 1, m - 1, app))
        best = [(day, max(v)[1], max(v)[2]) for day, v in sorted(rows.items())]
        x = pd.DataFrame(best, columns=["d", "u", "app"])
        x["pl"], x["st"] = x.u * 5, 5
        for s3, y in (("25-26", x[x.d < "2026-10-01"]), ("26-27", x[x.d >= "2026-10-01"])):
            if len(y) > 2:
                r, lo, hi, n = boot(y.d, y.pl, y.st)
                mdd, lose, dr, pl = dd_stats(y.pl.reset_index(drop=True))
                print(f"T4 route best app daily {size}-pick {s3} | roi={r*100:+.1f} [{lo*100:+.0f},{hi*100:+.0f}] d={n} maxDD=${mdd:.0f} losingRun={lose} drought={dr} losingDays={pl:.0f}% apps={dict(y.app.value_counts())}")

    print("\n===== T5 skew flag on count props (mean20 above vs at/below the line), Under legs with p_mkt>=.52; and weekend")
    u = P[(P.side == "U") & P.prop.isin(["threes_made", "steals", "blocks", "stocks", "rebounds", "assists"]) & (P.p_mkt >= .52) & P.mean20.notna()]
    for (s3, app), y in u.groupby(["season3", "app"]):
        if len(y) >= 200:
            leg_line(f"T5 skew(mean>line) {app} {s3}", y[y.mean20 > y.line])
            leg_line(f"T5 noskew {app} {s3}", y[y.mean20 <= y.line])
    wk = pd.to_datetime(P.game_date).dt.dayofweek >= 4
    for app in APPS:
        for s3 in ("25-26", "26-27"):
            y = P[(P.app == app) & (P.season3 == s3) & P.f_ev.notna()]
            if len(y):
                t = top(y, "f_ev", 10)
                leg_line(f"T5 top10 FriSun {app} {s3}", t[wk.loc[t.index]])
                leg_line(f"T5 top10 MonThu {app} {s3}", t[~wk.loc[t.index]])

    print("\n===== SPOT CHECK (3 T1 picks, raw rows)")
    s = top(P[(P.app == "prizepicks") & (P.season3 == "26-27") & P.status.isin(["W", "L"])], "x_ev", 1).iloc[[3, 20, 40]]
    for r in s.itertuples():
        print("PICK", r.game_date, r.name_key, r.prop, r.line, r.side, "xp=%.4f" % r.xp, "status", r.status, "actual", r.stat_actual)
        raw = L[(L.game_date == r.game_date) & (L.name_key == r.name_key) & (L.prop == r.prop) & (L.line == r.line)]
        print(raw[["app", "side", "mult", "side_status", "special", "stat_actual"]].sort_values(["app", "side"]).to_string(index=False))
    print("\nVARIANT LINES PRINTED", NV)


if __name__ == "__main__":
    main()
