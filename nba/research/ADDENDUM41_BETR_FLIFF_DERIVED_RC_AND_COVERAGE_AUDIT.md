# Addendum 41 - Betr / Fliff derived Reality Checks and Phase 3 coverage audit (2026-12-19, nothing certified)

## Results
- Betr (derived from UD, DERIVE=betr, allb 216 stacks, 212 days; run 50463654507): best by mean Under assists hit_rate_est M4 +11.8%, p_RC = 1.00; best by t Under steals t 1.00, p_SPA 1.00. Nothing. (Betr payouts are derived from UD history, so this also bounds a Betr-only variant.)
- Fliff (real Fliff payouts, DERIVE=fliff_real, laygrid 720 stacks, 48 days; run 50463657500): best by mean Under PRA streak N40 hit_rate_est M2 +52.2%, t 2.36, p_RC = 0.69 / p_SPA 0.685. Also Under rebounds streak hit_rate_est M2 +40.1% (t 2.30), Under points shr30 +36.5% (t 1.54). Thin 48-day sample, many stacks, p_RC 0.69: nothing certified; kept as low-confidence Fliff leads.

## Coverage audit of Phase 3 vs original directive signal list
Tested (Addenda 9-41): rankings and trailings grids (allb, laygrid, trailings tr10/40/160, streak, shr30), referee, rest days, starter/role, minutes, line-vs-trailing gap, home/away, opponent, pace-type, consensus rank (cons_edge/gap/p), window-to-close line movement (validation only), multiple-testing correction (Reality Check, SPA), per-leg cluster tests, derived Sleeper/Fliff/Betr.
Not yet tested / limited:
1. Injury-report-conditioned signals at P3 time (teammate-out usage shifts): the starter table is post-game, so a clean test needs historical injury-report snapshots (availability unknown; to check if stored).
2. Tiredness: back-to-back / 3-in-4 / travel distance (rest days tested; travel and schedule density not).
3. Game-script signals: spread / total from nba_market.game_lines_* (blowout minutes risk) interacting with Under props.
4. Player-form signals beyond trailing hit rate (recent minutes trend, shot-volume trend).
5. Rung/alt-line market (nba_market.rung_market) as distribution-shape signals.
Conclusion: Phase 3 is NOT yet exhaustive. Next: items 3, 2, 5 are testable from stored data; item 1 needs a data availability check.
