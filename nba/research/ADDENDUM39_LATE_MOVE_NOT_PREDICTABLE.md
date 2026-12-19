# Addendum 39 - Is the late consensus move predictable at P3? (2026-12-19, Phase 3, nothing certified)

Run 50458294820 (research_clv3.py): UD Under rebounds regular legs with window+close match and >=10 prior games, n = 3,364 (through 2026-06-13). Features use prior games only (no leakage).

| Feature | corr with Under-side move | Bucket spread (mean move / down>2pts share) |
|---|---|---|
| gap = line - trail10 reb | r = -0.041 | not recovered from truncated log (corr is the verdict) |
| mindelta = last-game min - trail10 min | r = -0.029 | +0.15 / +0.19 / +0.22 pts across buckets; dn2 11-12%, up2 15-20% |
| rest days | r = -0.013 | +0.07 .. +0.32 pts; dn2 11-16% |

Verdict: the late move (which Addendum 36/37 showed predicts outcomes) is NOT predictable from these prior-game features. It stays a validation-only signal; it does not become a P3-time filter. Injury/starter-news features at P3 time remain untested (the starter table is post-game, so it cannot be used without leakage; would need the injury-report snapshots). Addendum 37 options A/B/C (late re-check) remain proposals, not implemented.

Next: Sleeper Under steals leg-level check, PP Under rebounds cons_edge cluster test, Betr derived check, research round 17.
