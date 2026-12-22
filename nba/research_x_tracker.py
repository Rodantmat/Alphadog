#!/usr/bin/env python3
"""Shim so nba-research-run.yml (script regex ^(research|audit|certify)_...) can run nba/final_slips_tracker.py (same env: DRY=1 HAIRCUT K H START)."""
import os, runpy
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "final_slips_tracker.py"), run_name="__main__")
