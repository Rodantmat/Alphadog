#!/usr/bin/env python3
"""Runs fit_confidence_asof_batch.py (CB_STORE=v2 -> shadow tables through store_redirect) from the swap-backdata workflow."""
import os, runpy
HERE = os.path.dirname(os.path.abspath(__file__))
runpy.run_path(os.path.join(HERE, "fit_confidence_asof_batch.py"), run_name="__main__")
