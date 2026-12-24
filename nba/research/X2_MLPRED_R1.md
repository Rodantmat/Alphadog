# X2 MLPRED R1: trained prediction engine for the main stats (research only, started 2026-12-24)

Script `nba/research_x2_mlpred.py` (workflow `nba-research-run.yml`, env `STAGE=tune|sample|full|curves`). Writes only `nba_research.x2_mlpred_*`.

## Status
| stage | state |
|---|---|
| script | written, being tested locally on synthetic data |
| tune (dates before 2026-10-01 only) | not run |
| sample (short run, writes nothing) | not run |
| full walk-forward, benchmark against the line, leak audit, storage | not run |
| curves (history length, recency, retraining frequency, market-informed variant) | not run |

No result is claimed yet.
