#!/usr/bin/env python3
"""
Load the baseline ladder artifact (singles + combos + periods) into Postgres.

The previous production load was singles-only, which left 1,660 board legs (44% of the 2026-03-15
slate) with no baseline probability. This loader takes whatever props the artifact contains and
records what it loaded in nba_score.baseline_ladder_runs, so the freshness gates can refuse to
publish a slate that is missing combos.

Ladder rows carry (player_id, game_id, prop, period, line) with p_more / p_less / p_raw and the cell
metadata (role_tier, var_band, used_emp, anchor, offset). Several rungs can land on the same line for
integer stats (COMPASS fact 16: rung is a cell dimension) - that is by design; we keep the rung
NEAREST THE ANCHOR deterministically rather than whichever row happened to arrive last.

Env: DATABASE_URL, LOAD_ASOF=YYYY-MM-DD
"""
import json
import os
import urllib.request
from collections import defaultdict

import psycopg

RAW = "https://raw.githubusercontent.com/Rodantmat/Alphadog/main/nba/data/"


def fetch(name):
    try:
        with urllib.request.urlopen(urllib.request.Request(RAW + name, headers={"User-Agent": "alphadog"}), timeout=300) as r:
            return json.load(r)
    except Exception as exc:  # noqa: BLE001
        print(f"  {name}: {exc}")
        return None


def main():
    # SLATE DEFAULT (fixed 2026-09-23). Was a hardcoded "2026-03-15": a hand run without LOAD_ASOF
    # loaded a March-2026 ladder as if it were today's. P2 always passes LOAD_ASOF, so this guards
    # manual runs and replays only - but a wrong ladder loaded silently is the expensive kind of wrong.
    from datetime import datetime, timedelta, timezone
    from zoneinfo import ZoneInfo
    asof = os.environ.get("LOAD_ASOF") or datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()   # round 2: real PT clock
    docs = []
    # LOCAL FIRST (2026-09-25). The merge step writes nba/data/nba_baseline_ladder_<asof>.json on this
    # runner seconds before this step; fetching it back over raw.githubusercontent.com went through a
    # CDN that caches for minutes - the rehearsal of 2026-01-15 got a 404 on the file it had just
    # committed and only found the 'latest' copy. The legacy _combos / _periods names are gone: the
    # merge folds them into the one file, so those fetches only ever produced 404 noise.
    from pathlib import Path
    import gzip
    for name in (f"nba_baseline_ladder_{asof}.json", f"nba_baseline_ladder_{asof}.json.gz", "nba_baseline_ladder_latest.json"):
        local = Path("nba/data") / name
        if name.endswith(".gz"):   # the dated record is gzipped since round 2 (P2B#18); not served over the CDN path
            if not local.exists():
                continue
            with gzip.open(local, "rt", encoding="utf-8") as g:
                d = json.load(g)
        else:
            d = json.loads(local.read_text()) if local.exists() else fetch(name)
        if d and (d.get("meta") or {}).get("asof") == asof:
            docs.append((name, d))
            print(f"  loaded {name} ({'local' if local.exists() else 'http'}): {len(d.get('ladder') or [])} rows")
            break   # the two names carry the same content; one is enough
    if not docs:
        raise SystemExit(f"ABORT: no baseline artifact found for {asof}")

    # merge, keeping the rung nearest the anchor for each (player, game, prop, period, line)
    best = {}
    meta = {}
    for name, d in docs:
        meta = d.get("meta") or meta
        for r in d.get("ladder") or []:
            key = (str(r.get("player_id")), str(r.get("game_id")), r.get("prop"),
                   r.get("period") or "FULL", float(r.get("line")))
            off = abs(float(r.get("offset") or 0))
            cur = best.get(key)
            if cur is None or off < cur[0]:
                best[key] = (off, r)
    rows = [r for _, r in best.values()]
    props = sorted({r.get("prop") for r in rows})
    players = len({str(r.get("player_id")) for r in rows})
    print(f"merged: {len(rows)} rows | {len(props)} props | {players} players")
    print("props:", ", ".join(props))

    combo_props = {"pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "fantasy_score", "double_double"}
    # LOAD_ONLY_PROPS (replay store only): a partial back-data load of the named props - rows of other props for that date stay
    # untouched; only these props are deleted and rewritten for the date (same builder path, same LL0 gate, just fewer props).
    _only = [x.strip() for x in (os.environ.get("LOAD_ONLY_PROPS") or "").split(",") if x.strip()]
    if _only:
        if (os.environ.get("LOAD_TABLE") or "") != "nba_score.baseline_history_v2":
            raise SystemExit("REFUSED: LOAD_ONLY_PROPS is for the replay store only")
        rows = [r for r in rows if r.get("prop") in _only]
        props = sorted({r.get("prop") for r in rows})
        print(f"LOAD_ONLY_PROPS {_only}: {len(rows):,} rows kept")
    elif not (combo_props & set(props)):
        raise SystemExit("ABORT: artifact has no combo props - refusing to load a singles-only slate")

    # REPLAY TARGET (owner 2026-11-20 20:58 PT: the same pipeline for every date). LOAD_TABLE sends a replayed slate to the parallel store
    # (nba_score.baseline_history_v2) instead of production; LOAD_PRUNE=1 keeps, as prune_baseline_to_board does for production a day later,
    # only the rungs some board carried that day (a prop no board carried keeps its full ladder). Default: production, unpruned, unchanged.
    TABLE = os.environ.get("LOAD_TABLE") or "nba_score.baseline_history"
    if TABLE not in ("nba_score.baseline_history", "nba_score.baseline_history_v2"):
        raise SystemExit(f"REFUSED: unknown target table {TABLE!r}")
    conn = psycopg.connect(os.environ["DATABASE_URL"])   # NOT autocommit: delete+insert must be atomic.
    if os.environ.get("LOAD_PRUNE") == "1":
        keys = set(); kprops = set()
        for pid, pr, per, ln in conn.execute("""SELECT player_id::text, prop, coalesce(period, 'FULL'), line::float8 FROM nba_market.board_rung_keys
                                                WHERE game_date = %s""", (asof,)):
            keys.add((pid, pr, per, float(ln))); kprops.add((pr, per))
        n0 = len(rows)
        rows = [r for r in rows if ((r.get("prop"), r.get("period") or "FULL") not in kprops)
                or (str(r.get("player_id")), r.get("prop"), r.get("period") or "FULL", float(r.get("line"))) in keys]
        print(f"pruned to the board: {len(rows):,} of {n0:,} rungs kept ({len(keys):,} board keys)")
    if TABLE != "nba_score.baseline_history":
        conn.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} (LIKE nba_score.baseline_history INCLUDING DEFAULTS)")
        conn.execute(f"CREATE INDEX IF NOT EXISTS baseline_history_v2_date ON {TABLE} (game_date, prop)")
        conn.commit()
    # LL0 BASELINE MIX LAYER (owner main guide 2026-12-04/08/09: ONE formula for live and back data). The props listed in
    # nba/baseline_mix_props.txt (or env FE_BASE_MIX_PROPS, used by tests) get nba/baseline_mix_layer.apply_ll0 applied to
    # p_more / p_less right here, for production slates AND replays (this loader serves both), always starting from the
    # untouched ladder value which is stored in p_pre_ll0. Empty list / missing file = no change at all (default OFF).
    _pf = Path("nba/baseline_mix_props.txt")
    _raw = os.environ.get("FE_BASE_MIX_PROPS")
    if not _raw:
        _raw = _pf.read_text() if _pf.exists() else ""
    _ll0_props = [x.strip() for x in _raw.replace("\n", ",").split(",") if x.strip() and not x.strip().startswith("#")]
    for r in rows:
        r["p_pre_ll0"] = None
    if _ll0_props:
        import sys as _s2
        _s2.path.insert(0, "nba")
        import pandas as _pd
        import baseline_mix_layer as _L
        _df = _pd.DataFrame([{"i": i, "prop": r.get("prop"), "player_id": str(r.get("player_id")), "game_id": str(r.get("game_id")),
                              "game_date": r.get("game_date") or asof, "anchor": r.get("anchor"), "proj_min": r.get("proj_min"),
                              "rate36": r.get("rate36"), "p_more": r.get("p_more"), "period": r.get("period") or "FULL"} for i, r in enumerate(rows)])
        _full = _df[_df["period"] == "FULL"]
        _sub = _full[_full["prop"].isin(_ll0_props) & _full["p_more"].notna()].reset_index(drop=True)
        _new = _L.apply_ll0(_sub, conn, ctx=_full)
        _n0 = 0
        for _i, _pn, _x in zip(_new["i"], _new["p_more"], _new["ll0_x"]):
            if _x == _x:
                rows[int(_i)]["p_pre_ll0"] = rows[int(_i)]["p_more"]
                rows[int(_i)]["p_more"] = float(_pn); rows[int(_i)]["p_less"] = 1.0 - float(_pn); _n0 += 1
        print(f"LL0 baseline mix: {_n0:,} rungs moved ({len(_sub):,} candidates) for props {_ll0_props}", flush=True)
    if conn.execute("SELECT 1 FROM information_schema.columns WHERE table_schema='nba_score' AND table_name=%s AND column_name='p_pre_ll0'",
                    (TABLE.split(".")[1],)).fetchone() is None:
        conn.execute(f"ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS p_pre_ll0 float8")
    conn.execute("SET statement_timeout = 0")            # A failed insert after a committed delete once
    with conn.cursor() as cur:                            # emptied the table - never again.
        # 🔴 ONE BASELINE STORE (owner decision 2026-09-24: one set per day, the last run overwrites).
        # This used to write nba_score.baseline_ladder - a SECOND table for the same concept, while the
        # season backfill wrote nba_score.baseline_history, and the two diverged: the same slate held
        # 118,759 rows in one and 113,357 in the other, built from different inputs three days apart.
        # Everything downstream that matters reads baseline_history (build_final_hp, the calibration
        # chain, the prop universe, the backsims) - so P2 writing elsewhere meant that on opening night
        # final_hp would have found NO baseline for the slate and P2 would have certified red after a
        # successful build. The slate is DELETED BY DATE and rewritten: a rerun replaces, never stacks.
        # PERIOD CONVENTION: full-game rungs carry period 'FULL' - verified 2026-09-24 on dates across
        # both seasons (2024-10-22, 2025-01-15, 2025-04-13, 2025-10-21, 2026-04-10: 'FULL', never NULL).
        # An earlier version of this comment asserted NULL and was WRONG; the unique index treats NULL
        # as a distinct key from 'FULL', so writing NULL here would have duplicated every rung.
        import sys
        sys.path.insert(0, "nba")
        from nba_season import current_season
        from datetime import date as _date
        season = current_season(_date.fromisoformat(asof))
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (TABLE,))
        if _only:
            cur.execute(f"DELETE FROM {TABLE} WHERE game_date = %s AND prop = ANY(%s)", (asof, _only))
        else:
            cur.execute(f"DELETE FROM {TABLE} WHERE game_date = %s", (asof,))
        cur.executemany(f"""INSERT INTO {TABLE}
            (season, game_date, player_id, game_id, prop, period, line, anchor, ladder_offset, p_more, p_less, p_raw,
             role_tier, var_band, used_emp, ladder_steps, recipe, proj_min, rate36, p_pre_ll0, loaded_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, now())""",
            [(season, r.get("game_date") or asof, str(r.get("player_id")), str(r.get("game_id")),
              r.get("prop"), (r.get("period") or "FULL"), r.get("line"), r.get("anchor"), r.get("offset"),
              r.get("p_more"), r.get("p_less"), r.get("p_raw"), r.get("role_tier"), r.get("var_band"),
              r.get("used_emp"), meta.get("ladder_steps"), (meta.get("recipe") or "")[:120],
              r.get("proj_min"), r.get("rate36"), r.get("p_pre_ll0")) for r in rows])
        if TABLE != "nba_score.baseline_history":
            conn.commit(); print(f"replay loaded into {TABLE}: {len(rows):,} rows"); conn.close(); print("DONE"); return
        cur.execute("DELETE FROM nba_score.baseline_ladder_runs WHERE asof = %s", (asof,))
        cur.execute("""INSERT INTO nba_score.baseline_ladder_runs
            (asof, slate_games, players, rows, props, history_seasons, current_season,
             factor_fits, role_minutes_multiplier, source_file, loaded_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, now())""",
            (asof, meta.get("slate_games"), players, len(rows), props,
             [str(x) for x in (meta.get("history_seasons") or [])] or None, season,   # the season the ROWS carry (round-2 P2B#18: meta said 2025-26 on 2026-10-20)
             json.dumps(meta.get("factor_fits") or {}), json.dumps(meta.get("role_minutes_multiplier") or {}),
             ", ".join(n for n, _ in docs)))
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("""SELECT coalesce(period,'FULL') AS period, count(*), count(DISTINCT prop),
                              count(*) FILTER (WHERE proj_min IS NULL)
                       FROM nba_score.baseline_history WHERE game_date = %s GROUP BY 1 ORDER BY 2 DESC""", (asof,))
        for per, n, np_, nnull in cur.fetchall():
            print(f"  {per:<6} {n:>8} rows  {np_:>3} props  proj_min NULL: {nnull}")
    conn.close()
    print("DONE")


if __name__ == "__main__":
    main()
