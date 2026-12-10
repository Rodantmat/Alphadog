"""Build the cmap3 calibration sets into the ISOLATED twin nba_score.calib_map_v3_v2, fitted from board_scored_v2 (LL0 baseline) + cal_truth.
Runs the production builder swap_build_calib_map_v3.py UNCHANGED under store_redirect with CMAP_TWIN=1 (calib_map_v3 and board_scored both
redirect to their _v2 twins), so the shared production calib_map_v3 is never touched. Idempotent: existing as-of sets are skipped unless CB_REDO=1.
Env passes through: CB_FROM, CB_TO, CB_REDO, CB_SET_FROM."""
import os, sys, runpy
os.environ["CMAP_TWIN"] = "1"
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import store_redirect
assert "calib_map_v3" in store_redirect.TABLES and "board_scored" in store_redirect.TABLES
store_redirect.activate()
print("CMT|redirect active; tables:", ",".join(store_redirect.TABLES), flush=True)
runpy.run_path(os.path.join(here, "swap_build_calib_map_v3.py"), run_name="__main__")
