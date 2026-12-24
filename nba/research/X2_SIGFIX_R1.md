# X2 SIGFIX R1 - signal-table fixes and re-tests (2026-12-24)

Written by the coordinating session from the agent's hand-back (the agent used its pushes on code). Script: `nba/research_x2_sigfix.py` (frozen test list in its header, commit da3a751, before the single 2026-27 read). Commits: da3a751, fd02097 (signals), 4df3341 (layer2), bcc5354 (:30 fix). Results: `nba_research.x2_sigfix_out` (22,915 rows), evidence `nba_research.x2_sigfix_evidence` (1,285 rows). Source audit: `X2_COLAUDIT_R1.md`.

## Fixes (columns ADDED to nba_research.x2_signals_player; nothing overwritten)
1. Minutes spread: `min_std` is the season-to-date MEAN (kept). Added `min_season_mean`, `min_season_sd` (ddof=1, prior games only), `min_l10_sd`. 225/225 recomputed rows match. Old value averages 20-21; true sd about 5-6.
2. Injury time zone: 32 `*_tzfix` columns; 530,551 of 1,750,419 snapshots retimed. Player-days with any injury column changed: 5,460 / 5,646 / 917 by season. Hourly-named files are timed at :30 (convention from research_x2_avail.py).
3. Traded, not yet debuted: `team_fix`, `opp_fix`, `game_id_fix`, `is_home_fix`, `team_changed` (102 / 103 / 0 rows).
4. Layer-2 rest gates: `REST_VER` in research_x2_layer2.py (default corrected; `=1` reproduces the old output).
5. `x2_legs.rest_days` is calendar days since the last game: 1 = back-to-back. Table unchanged.

## Re-tests (dev = 2024-25 + 2025-26 to 01-31; validation = rest of 2025-26; 2026-27 read once)
A. Minutes volatility (never tested before): NOT supported. Beyond price: 204 cells, 9 survive dev correction, 0 pass validation. Beyond the baseline ranking: 0 pass. Sleeper/Fliff dev signal reversed in 2026-27. Flat ROI: both volatile and stable thirds lose on PrizePicks, Underdog and Betr in every period.
B. Corrected rest gates: no usable rest layer (0 helping cells of 4,109). Small same-sign back-to-back lean toward LESS (PP +2.8 / +2.6 / +1.4 ROI points inside vs outside), far too small to beat break-even.
C. Time-zone fix: conclusions unchanged (flips 0.35-0.48% of gate flags). Addition: layer-2 injury 'cells to avoid' largely hold on 2026-27 (2+ teammates questionable: -10.8 / -7.5 / -5.8 pts; 2+ teammates out -3.3 / -3.6 / -2.5; 15+ newly vacated minutes -7.5 / -6.7 / -4.5; 45+ vacated minutes -6.0 / -4.4 / -5.4; good opposing defender out -5.6 / -4.8 / -5.1). These are leads for avoidance, not an edge; cells are nested and the dates were seen before.
D. Team/opponent fix: 0 legs exist on the changed rows; nothing moves.

No earlier conclusion flips.

## Not verified
- `SIGFIX.backfill()` hook at the end of research_x2_signals.py has not run on real data (that script drops the table).
- Corrected injury values were not independently recomputed (only the timestamp rule, by SQL).
- Only residual group h and the new volatility group were re-run.
- x2_signals_player grew 111 MB -> 255 MB (update bloat).
