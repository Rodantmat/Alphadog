#!/usr/bin/env python3
"""
PARITY OF final_hp ON PAST LIVE DAYS (owner 2026-11-30 20:29 PT: "run the last 5 days ... they should be exactly the same, zero drifting").

The stored final_hp of slate D is written by P2A on the morning of D+1 (build_final_hp.py, FE_DATE=D, FE_WRITE=1). This audit runs the
CURRENT build_final_hp.py, unedited, for D with the model state that run had:
  - nba_score.confidence_model and nba_score.ladder_calibration_asof as snapshotted for D (nba_score.model_params_history; the refits
    replace these tables every morning, so today's copies are not the ones that priced D);
  - the confidence-tier cutpoints read from final_hp rows dated <= D (what was on record that morning; conf_tier only);
  - every other input (baseline_history, board_rung_keys, rung_market, board_snapshots, conformal / tier tables, final_hp_board_cal
    tunables) is the production table, as is.
Writes go ONLY to scratch twins (nba_score._pf_final_hp, nba_score._pf_final_hp_derived); production is never written. Then the scratch
rows are compared leg by leg with nba_score.final_hp for D (and final_hp_derived's routed rows).
Env: DATABASE_URL, PF_DATES (comma list).
"""
import os
import re
import runpy
import sys

import psycopg
import psycopg.rows

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_real_connect = psycopg.connect
STATE = {"d": None}

_W = re.compile(r"^\s*(DELETE|INSERT)\b", re.I)


def rewrite(q):
    if not isinstance(q, str):
        q = q.as_string(None) if hasattr(q, "as_string") else str(q)
    q = re.sub(r"\bnba_score\.confidence_model\b", "nba_score._pf_confidence_model", q)
    q = re.sub(r"\bnba_score\.ladder_calibration_asof\b", "nba_score._pf_ladder_calibration_asof", q)
    if _W.match(q):
        q = re.sub(r"\bnba_score\.final_hp_derived\b", "nba_score._pf_final_hp_derived", q)
        q = re.sub(r"\bnba_score\.final_hp\b", "nba_score._pf_final_hp", q)
    elif "FROM nba_score.final_hp\n" in q and "count(*)" in q and "confidence::float8" in q:   # the tier cutpoints (conf_cutpoints)
        q = q.replace("FROM nba_score.final_hp\n", f"FROM (SELECT * FROM nba_score.final_hp WHERE game_date <= DATE '{STATE['d']}') _fh\n")
    assert not re.search(r"^\s*(DELETE|INSERT|UPDATE)\b[^;]*\bnba_score\.final_hp(_derived)?\b", q, re.I | re.S), "refused: production write"
    return q


class _Cur(psycopg.Cursor):
    def execute(self, query, params=None, **kw):
        return super().execute(rewrite(query), params, **kw)

    def executemany(self, query, params_seq, **kw):
        return super().executemany(rewrite(query), params_seq, **kw)


def _connect(*a, **k):
    k.setdefault("cursor_factory", _Cur)
    return _real_connect(*a, **k)


COLS_NUM = ["baseline_hp", "final_hp", "cal_shift", "score", "edge", "confidence", "c_exist", "c_quality", "c_market", "anchor", "ladder_offset", "n_uncertain"]
COLS_TXT = ["conf_tier", "prop_tier", "band", "phase", "cal_chain", "game_id", "season"]


def compare(conn, d):
    q = f"""SELECT
      count(*) FILTER (WHERE s.player_id IS NOT NULL AND r.player_id IS NOT NULL) AS both_,
      count(*) FILTER (WHERE r.player_id IS NULL) AS only_stored,
      count(*) FILTER (WHERE s.player_id IS NULL) AS only_replay,
      {", ".join(f"count(*) FILTER (WHERE s.{c} IS DISTINCT FROM r.{c} AND s.player_id IS NOT NULL AND r.player_id IS NOT NULL) AS n_{c}, max(abs(s.{c} - r.{c})) AS mx_{c}" for c in COLS_NUM)},
      {", ".join(f"count(*) FILTER (WHERE s.{c} IS DISTINCT FROM r.{c} AND s.player_id IS NOT NULL AND r.player_id IS NOT NULL) AS n_{c}" for c in COLS_TXT)}
      FROM (SELECT * FROM nba_score.final_hp WHERE game_date = %(d)s) s
      FULL JOIN (SELECT * FROM nba_score._pf_final_hp WHERE game_date = %(d)s) r
        ON r.game_date = s.game_date AND r.player_id = s.player_id AND r.prop = s.prop AND r.line = s.line AND r.side = s.side"""
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(q, {"d": d})
        row = cur.fetchone()
    print(f"PFP|{d}|legs_both={row['both_']}|only_stored={row['only_stored']}|only_replay={row['only_replay']}", flush=True)
    bad = row["only_stored"] + row["only_replay"]
    for c in COLS_NUM:
        if row[f"n_{c}"]:
            print(f"PFP|{d}|{c}|legs_differ={row[f'n_{c}']}|max_abs={row[f'mx_{c}']}", flush=True)
            bad += row[f"n_{c}"]
    for c in COLS_TXT:
        if row[f"n_{c}"]:
            print(f"PFP|{d}|{c}|legs_differ={row[f'n_{c}']}", flush=True)
            if c != "conf_tier":
                bad += row[f"n_{c}"]
    dq = """SELECT count(*) FILTER (WHERE s.player_id IS NOT NULL AND r.player_id IS NOT NULL),
                   count(*) FILTER (WHERE r.player_id IS NULL), count(*) FILTER (WHERE s.player_id IS NULL),
                   count(*) FILTER (WHERE s.final_hp IS DISTINCT FROM r.final_hp OR s.confidence IS DISTINCT FROM r.confidence OR s.score IS DISTINCT FROM r.score)
            FROM (SELECT * FROM nba_score.final_hp_derived WHERE game_date = %(d)s AND derivation IN ('beyond_certified_depth','wn_neighbor')) s
            FULL JOIN (SELECT * FROM nba_score._pf_final_hp_derived WHERE game_date = %(d)s) r
              ON r.game_date = s.game_date AND r.player_id = s.player_id AND r.prop = s.prop AND r.line = s.line AND r.side = s.side
             AND r.derivation = s.derivation"""
    b2, os_, or_, nd = conn.execute(dq, {"d": d}).fetchone()
    print(f"PFP|{d}|derived_routed|both={b2}|only_stored={os_}|only_replay={or_}|value_differs={nd}", flush=True)
    bad += os_ + or_ + nd
    ex = conn.execute("""SELECT s.player_id, s.prop, s.line, s.side, s.final_hp, r.final_hp, s.confidence, r.confidence, s.cal_chain, r.cal_chain
                         FROM nba_score.final_hp s JOIN nba_score._pf_final_hp r ON r.game_date = s.game_date AND r.player_id = s.player_id
                           AND r.prop = s.prop AND r.line = s.line AND r.side = s.side
                         WHERE s.game_date = %s AND (s.final_hp IS DISTINCT FROM r.final_hp OR s.confidence IS DISTINCT FROM r.confidence)
                         LIMIT 6""", (d,)).fetchall()
    for e in ex:
        print(f"PFP_EXAMPLE|{d}|{e}", flush=True)
    print(f"PFP_VERDICT|{d}|" + ("IDENTICAL" if bad == 0 else "DIFFERENT"), flush=True)


def main():
    dates = [x.strip() for x in (os.environ.get("PF_DATES") or "").split(",") if x.strip()]
    admin = _real_connect(os.environ["DATABASE_URL"], autocommit=True)
    for t in ("final_hp", "final_hp_derived", "confidence_model", "ladder_calibration_asof"):
        admin.execute(f"CREATE TABLE IF NOT EXISTS nba_score._pf_{t} (LIKE nba_score.{t} INCLUDING ALL)")
    for d in dates:
        admin.execute("DELETE FROM nba_score._pf_final_hp WHERE game_date = %s", (d,))
        admin.execute("DELETE FROM nba_score._pf_final_hp_derived WHERE game_date = %s", (d,))
        for t in ("confidence_model", "ladder_calibration_asof"):
            admin.execute(f"TRUNCATE nba_score._pf_{t}")
            n = admin.execute(f"""INSERT INTO nba_score._pf_{t} SELECT (jsonb_populate_record(NULL::nba_score._pf_{t}, row)).*
                                  FROM nba_score.model_params_history WHERE source_table = %s AND as_of_date = %s""",
                              (f"nba_score.{t}", d)).rowcount
            print(f"PFP|{d}|state {t}: {n} rows from model_params_history", flush=True)
            if n == 0:
                raise SystemExit(f"no {t} snapshot for {d}")
        STATE["d"] = d
        os.environ.update({"FE_DATE": d, "FE_WRITE": "1"})
        os.environ.pop("FE_SEASONS", None)
        psycopg.connect = _connect
        try:
            runpy.run_path(os.path.join(HERE, "build_final_hp.py"), run_name="__main__")
        except SystemExit as e:
            if e.code not in (0, None):
                print(f"PFP|{d}|builder stopped: {e}", flush=True)
        finally:
            psycopg.connect = _real_connect
        compare(admin, d)
    admin.close()


if __name__ == "__main__":
    main()
