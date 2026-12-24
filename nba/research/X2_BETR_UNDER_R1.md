# X2 BETR UNDER R1 (research only) - PRE-REGISTRATION, written before validation and the final test

Script `nba/research_x2_betr_under.py`. Only the development stage (2025-26 through 2026-01-31, 67 Betr days) has been run at this point.
Original rule, unchanged: top 5 Betr regular UNDER legs a day, all props, one leg per player, ranked by final HP (voids stay in the ranking).

## Candidates (from development data only)
| id | rule | dev legs | dev hit | dev flat ROI |
|---|---|---|---|---|
| O | original top 5 | 304 | 58.2% | +5.8% |
| C1 | top 5 by final HP among legs where baseline P >= 55.03% AND market-anchor P >= 50% | 310 | 59.4% | +7.9% |
| C2 | same agreement filter, top 15 | 909 | 57.7% | +4.7% |
| C3 | top 3 by final HP | 178 | 59.6% | +8.2% |
| C4 | top 5 with a PrizePicks/Underdog line present and Betr line >= its median | 305 | 57.4% | +4.3% |
| C5 | top 10 with baseline expected minutes >= 26 | 608 | 57.6% | +4.6% |

About 130 rules were looked at on development data, so dev figures of the candidates are optimistic.
Not carried forward: HP thresholds (>= 57% hit 52.8%), per-prop standardised HP, line-shopping ranking, caps per team/game.

## Choice rule for validation (2026-02-01 to end of 2025-26), fixed now
Choose the candidate with the highest validation flat ROI among those averaging at least 3 legs a day, but only if it beats the original's
validation ROI by at least 1.0 point. Otherwise the chosen rule is the original.

## Validation result and THE CHOICE (committed before the final test was run)
2026-02-01 to end of 2025-26, 111 days. Flat ROI: O +3.6% (505 legs, hit 57.0%), C1 +2.3, C2 +1.2, C3 +2.0, C4 +1.5, C5 +2.0.
No candidate beats the original by 1 point. **Chosen rule = O, the unchanged original.** The final test is therefore one rule, run once.
(Controls in validation: market-only top 5 +4.8, baseline-only top 5 +6.0, all Betr Unders -5.1.)

## Note on the final test
2026-27 had already been looked at when the original rule was found (+11.1% reported earlier), so it is not untouched for rule O.
