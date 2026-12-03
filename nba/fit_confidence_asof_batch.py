#!/usr/bin/env python3
"""
CONFIDENCE MODEL AS OF EVERY DATE, IN ONE RUN (owner 2026-11-30 22:13 PT: the back data is rebuilt with the LIVE formula).
Live P2B refits nba_score.confidence_model every morning with nba/build_confidence_v3.py on every graded leg before the slate (P2A grades
yesterday at 03:30, the refit runs ~08:05). Replaying that per date costs 10-16 min each (424 history dates = ~90 h). This driver does the SAME
computation for many cutoffs at once:
  - the graded population is materialised ONCE with build_confidence_v3's own SQL (tmp_graded, the market temp tables, PROP_SQL per prop),
    capped at the last cutoff;
  - for each cutoff D the frame is cut to game_date < D (exactly what C3_ASOF = D does in the builder) and build_confidence_v3.confidence_of()
    is called on that subset (f_vol / f_exp are per-player aggregates of the subset, as in the live fit);
  - the cell gate, the separation at the 5% / 95% extremes, the 2000-leg minimum, the 0.40 cap with redistribution, the 0.04 floor share and
    the 29-point budget are the builder's code, copied line for line below (the builder keeps them inside main()).
Writes (CB_WRITE=1) one dated set per cutoff into nba_score.confidence_model (as_of_date = D), the builder's C3_ASOF format; build_final_hp
reads the latest set dated <= its slate.
Env: DATABASE_URL, CB_DATES (FROM:TO or comma list), CB_SEASONS (comma list, as C3_SEASONS), CB_STORE (v2 = parallel store through
store_redirect | prod = production tables, read-only unless CB_WRITE), CB_WRITE (1 = write), CB_COMPARE (1 = compare each cutoff with the
live snapshot in nba_score.model_params_history for that date).
Validation: CB_STORE=prod CB_COMPARE=1 CB_DATES=2026-11-30 must reproduce the live 2026-11-30 model.
"""
import datetime as dt
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
STORE = os.environ.get("CB_STORE", "v2")
if STORE == "v2":
    import store_redirect  # noqa: E402
    store_redirect.activate()
import psycopg  # noqa: E402
import build_confidence_v3 as C3  # noqa: E402

FACTOR_COLS = C3.FACTOR_COLS


def dates():
    s = os.environ.get("CB_DATES") or ""
    if ":" in s:
        a, b = (dt.date.fromisoformat(x) for x in s.split(":"))
        return [a + dt.timedelta(days=i) for i in range((b - a).days + 1)]
    return [dt.date.fromisoformat(x) for x in s.split(",") if x]


def fit(d):
    """build_confidence_v3.main() from 'rung_dist' to the deductions, unchanged. Returns (ded, sep) or None (cell gate not met: the
    builder writes nothing and the previous model stays in force)."""
    d = d.copy()
    d["rung_dist"] = pd.cut(np.abs(d["ladder_offset"].fillna(0)), [-1, 0, 2, 5, 20],
                            labels=["anchor", "near", "mid", "tail"]).astype(str)
    d["confidence"] = C3.confidence_of(d, attach=True)
    cell_keys = ["prop", "role_tier", "rung_dist", "kind"]
    cell = d.groupby(cell_keys, observed=True).agg(
        n=("won", "size"), hit=("won", "mean"), hp=("final_hp", "mean")).reset_index()
    cell = cell[cell["n"] >= 300].copy()
    if len(cell) < 30:
        return None
    sep = {}
    for c in FACTOR_COLS:
        v = d[c].astype(float)
        lo_cut, hi_cut = v.quantile(0.05), v.quantile(0.95)
        if hi_cut - lo_cut < 1e-6:
            sep[c] = 0.0
            continue
        hi_m = d[v >= hi_cut]
        lo_m = d[v <= lo_cut]
        if len(hi_m) < 2000 or len(lo_m) < 2000:
            sep[c] = 0.0
            continue
        g_hi = abs(float(hi_m["won"].mean()) - float(hi_m["final_hp"].mean()))
        g_lo = abs(float(lo_m["won"].mean()) - float(lo_m["final_hp"].mean()))
        sep[c] = max(g_lo - g_hi, 0.0)
    tot = sum(sep.values())
    if tot <= 0:
        ded = np.full(len(FACTOR_COLS), 0.0)
    else:
        DEDUCT_BUDGET = 29.0
        share = np.array([sep[c] / tot for c in FACTOR_COLS])
        CAP = 0.40
        for _ in range(10):
            over = share > CAP
            if not over.any():
                break
            excess = (share[over] - CAP).sum()
            share[over] = CAP
            room = ~over
            if not room.any() or share[room].sum() <= 0:
                break
            share[room] += excess * (share[room] / share[room].sum())
        FLOOR_SHARE = 0.04
        share = np.maximum(share, FLOOR_SHARE)
        share = share / share.sum()
        ded = share * DEDUCT_BUDGET
    return ded, sep


def main():
    ds = sorted(dates())
    seasons = [s.strip() for s in os.environ["CB_SEASONS"].split(",") if s.strip()]
    write = os.environ.get("CB_WRITE") == "1"
    compare = os.environ.get("CB_COMPARE") == "1"
    if STORE == "prod" and write:
        raise SystemExit("REFUSED: CB_STORE=prod never writes")
    conn = psycopg.connect(os.environ["DATABASE_URL"], application_name="fit_confidence_asof_batch")
    conn.execute("SET statement_timeout = 0")
    conn.execute("SET jit = off")   # same as build_confidence_v3.main(): JIT made the board_tiers_v2 aggregate run 50+ min instead of ~1
    t0 = time.time()
    last = ds[-1]
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS tmp_graded")
        cur.execute("""
            CREATE TEMP TABLE tmp_graded AS
            SELECT o.game_date, o.line, o.side, m.player_id,
                   replace(replace(o.market_key,'player_',''),'_alternate','') AS prop,
                   lower(regexp_replace(o.player,'[^A-Za-z]','','g')) AS nm,
                   CASE WHEN o.side='Over' THEN (o.leg_result='over_win')::int
                        ELSE (o.leg_result='under_win')::int END AS won
            FROM nba_market.board_outcomes o
            JOIN nba_ref.player_name_map m
              ON m.norm_name = nba_ref.norm_name(o.player)
            WHERE o.leg_result IN ('over_win','under_win') AND o.game_date < %s::date""", (last,))
        cur.execute("CREATE INDEX ON tmp_graded (game_date, player_id, prop, line, side)")
        cur.execute("ANALYZE tmp_graded")
        n_g = cur.execute("SELECT count(*) FROM tmp_graded").fetchone()[0]
    conn.commit()
    print(f"CB|graded legs before {last}: {n_g:,} ({time.time() - t0:.0f}s)", flush=True)
    C3.materialise_market(conn)
    props = [r[0] for r in conn.execute(
        "SELECT DISTINCT prop FROM nba_score.final_hp WHERE season = ANY(%s) ORDER BY 1", (seasons,)).fetchall()]
    frames = []
    for prop in props:
        part = pd.read_sql(C3.PROP_SQL, conn, params=(seasons, prop, prop))
        if not part.empty:
            frames.append(part)
        print(f"CB|loaded {prop:<18}{len(part):>9,}", flush=True)
    full = pd.concat(frames, ignore_index=True)
    full["_gd"] = pd.to_datetime(full["game_date"]).dt.date
    print(f"CB|frame {len(full):,} legs ({time.time() - t0:.0f}s)", flush=True)
    if write:
        # the undated definition rows (2.9 x 10) are not the live rule: dated sets replace them (build_final_hp reads dated sets only once any exist)
        conn.execute("DELETE FROM nba_score.confidence_model WHERE as_of_date IS NULL")
        conn.commit()
    n_w = n_skip = 0
    worst = 0.0
    for D in ds:
        sub = full[full["_gd"] < D]
        r = fit(sub) if len(sub) else None
        if r is None:
            n_skip += 1
            print(f"CB|{D}|legs={len(sub):,}|cell gate not met - no model (the previous one stays in force)", flush=True)
            continue
        ded, sep = r
        line = " ".join(f"{c.replace('f_', '')}={v:.4f}" for c, v in zip(FACTOR_COLS, ded))
        print(f"CB|{D}|legs={len(sub):,}|{line}", flush=True)
        if compare:
            snap = conn.execute("""SELECT row->>'factor', (row->>'deduction')::float8, (row->>'separation')::float8 FROM nba_score.model_params_history
                                   WHERE source_table = 'nba_score.confidence_model' AND as_of_date = %s""", (D,)).fetchall()
            if snap:
                sm = {f: (dd, ss) for f, dd, ss in snap}
                diffs = [abs(round(float(v), 4) - sm[c][0]) for c, v in zip(FACTOR_COLS, ded) if c in sm]
                sdiff = [abs(round(float(sep[c]), 6) - sm[c][1]) for c in FACTOR_COLS if c in sm]
                worst = max(worst, max(diffs))
                print(f"CB_COMPARE|{D}|max_abs_deduction_diff={max(diffs):.4f}|max_abs_separation_diff={max(sdiff):.6f}|"
                      + " ".join(f"{c.replace('f_', '')}:{sm[c][0]:.4f}" for c in FACTOR_COLS if c in sm), flush=True)
            else:
                print(f"CB_COMPARE|{D}|no live snapshot", flush=True)
        if write:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM nba_score.confidence_model WHERE as_of_date = %s", (D,))
                cur.executemany("""INSERT INTO nba_score.confidence_model
                    (factor, deduction, separation, base, floor, as_of_date) VALUES (%s,%s,%s,%s,%s,%s)""",
                    [(c, round(float(v), 4), round(float(sep[c]), 6), 99.0, 55.0, D) for c, v in zip(FACTOR_COLS, ded)])
            conn.commit()
            n_w += 1
    print(f"CB|DONE|cutoffs={len(ds)}|written={n_w}|no_model={n_skip}|worst_compare_diff={worst:.4f}|{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
