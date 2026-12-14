"""Runs build_whole_number_hp.py against the TWIN store (CMAP_TWIN=1): reads final_hp_all_v2, writes final_hp_derived_v2 derivation whole_number.
Env: WN_FROM, WN_TO (YYYY-MM-DD), WN_WRITE=1 to write (default dry run). Runs AFTER the final final_hp_v2 chain (it prices from the final rungs)."""
import os, runpy, sys
os.environ["CMAP_TWIN"] = "1"
os.environ.setdefault("WN_PERIODS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_whole_number_hp.py"), run_name="__main__")
