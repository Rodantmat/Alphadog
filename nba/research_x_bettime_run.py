#!/usr/bin/env python3
"""RESEARCH (writes only nba_research.x_bettime_*): run an existing research engine UNCHANGED on the bet-time leg table by rewriting its SQL.
MODE=bet (legs/board -> x_bettime views) | asis (stored tables, for comparison). Every other nba_research.x_* table an engine touches is redirected
to an x_bettime copy, so no other agent's table is written. TARGET=struct (wired strategies via research_final_yardstick.part_struct) or a script name."""
import os, re, sys, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import psycopg
MODE = os.environ.get("MODE", "bet"); TARGET = os.environ.get("TARGET", "struct"); TAG = os.environ.get("TAG", MODE)

def rw(q):
    if not isinstance(q, str): return q
    q = re.sub(r"nba_research\.x_(?!bettime)", f"nba_research.x_bettime_{TAG}_", q)
    if MODE == "bet":
        q = re.sub(r"nba_research\.legs_graded_live\b", "nba_research.x_bettime_v_lgl", q)
        q = re.sub(r"nba_research\.legs_graded\b", "nba_research.x_bettime_v_lg", q)
        q = re.sub(r"nba_score\.board_roi\b", "nba_research.x_bettime_v_board", q)
    if re.search(r"(?i)\b(insert\s+into|update|delete\s+from|drop\s+table|truncate|alter\s+table|create\s+(table|index|view)(\s+if\s+not\s+exists)?)\s+(nba_(?!research\.x_bettime)[a-z_]+\.)", q):
        raise RuntimeError("blocked write outside x_bettime: " + q[:200])
    return q

for cls in (psycopg.Connection, psycopg.Cursor):
    for name in ("execute", "executemany"):
        if name in cls.__dict__:
            def mk(orig):
                def f(self, query, *a, **k): return orig(self, rw(query), *a, **k)
                return f
            setattr(cls, name, mk(cls.__dict__[name]))

if TARGET == "struct":
    os.environ.setdefault("DEND", "2026-12-21")
    os.environ["RUNID"] = "p6_" + TAG
    import research_final_yardstick as Y
    Y.part_struct()
else:
    sys.argv = [os.path.join(HERE, TARGET)]
    runpy.run_path(sys.argv[0], run_name="__main__")
