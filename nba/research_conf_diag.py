#!/usr/bin/env python3
"""Diagnostic: run build_confidence_v3 through store_redirect in REPORT-ONLY mode (C3_SAMPLE=1) with full traceback, to find why
replay_downstream step=confidence failed twice (2026-12-06, runs 47598175971 / 47605524994, logs unreadable)."""
import os
import runpy
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import store_redirect  # noqa: E402

store_redirect.activate()
os.environ.setdefault("C3_SAMPLE", "1")
os.environ["C3_SEASONS"] = os.environ.get("C3_SEASONS", "2024-25,2025-26,2026-27")
t0 = time.time()
try:
    runpy.run_path(os.path.join(HERE, "build_confidence_v3.py"), run_name="__main__")
    print(f"DIAG|OK after {time.time() - t0:.0f}s", flush=True)
except SystemExit as e:
    print(f"DIAG|SystemExit {e.code} after {time.time() - t0:.0f}s", flush=True)
except BaseException:
    print(f"DIAG|EXC after {time.time() - t0:.0f}s", flush=True)
    traceback.print_exc()
    sys.stdout.flush()
    sys.exit(1)
