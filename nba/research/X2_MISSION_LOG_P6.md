# X2 MISSION LOG, PART 6 (continuation of X2_MISSION_LOG.md, _P2 .. _P5; read all as one document)

Directives (re-read at every check): nba/research/X2_OWNER_DIRECTIVES.md

## Results 05:50-07:55 Bogota, 2026-12-23
### Walk-forward probability model (X2_MODEL_R1.md; nba/research_x2_model.py; nba_research.x2_model_p, x2_model_results, view x2_model_legs)
Blend, top 10 legs/day, legs priced by 2+ books, flat ROI % (2024-25 / 2025-26 / 26A / 26B): PrizePicks -2.0 / +1.3 / +2.1 / -9.1; Underdog -0.7 / +2.3 / +0.6 / -4.4; Betr - / +4.3 / -5.2 / -0.5; Sleeper - / - / -14.3 / -7.5; Fliff - / - / -6.2 / -6.4. Models beat shuffles (4-6 points) on PP, UD, Betr but land near break-even and negative since Nov 9. Form, projection, minutes, referee, pace add no money value over a calibrated market price. The 2+ books filter was added after first results. No model selection has a 95% interval above zero in every period.

### p_mkt defect (X2_PMKT_AUDIT.md)
Through 2026-11-04 ParlayAPI sent Bovada points+rebounds, rebounds+assists, PRA under player_rebounds and points+assists under player_assists; nba/capture_parlay_props.py maps by market_key only (line 284). 1,084 x2_legs rows had a wrong p_mkt (PP 392, UD 239, Sleeper 220, Betr 201, Fliff 14, fliff_sb 18), all 2026-10-20..11-04. FIX APPLIED to nba_research.x2_legs at about 07:05 Bogota: for prop in (rebounds, assists) and those dates, Bovada removed, p_mkt recomputed from the other book columns (NULL where Bovada was the only book), n_books decremented (also removes Bovada's legitimate rows for those 16 days, about 22,800 legs). Not fixed (other chat's area, reported to owner): the capture script and the live market term for those dates. Model tables were fitted before the fix. Conclusions unchanged for PP/UD/Betr; Sleeper to Nov 8 top-10 by edge moves -36.2% -> -7.1%.

### Model-rank slips (x2_slips_strategies tag p3model; strategies with 100+ slips)
| App | strategies | positive without pulls | positive in all periods | bootstrap lower bound > 0 |
|---|---|---|---|---|
| Underdog | 2,562 | 282 | 29 | 9 |
| PrizePicks | 4,078 | 43 | 1 | 0 |
| Betr | 3,544 | 109 | 0 | 0 |
None survives the family correction (p_by 1.0).

### Underdog 2-pick Unders validation (X2_UD_MODEL_CHECK.md; x2_udcheck_out)
Pool 'mix:under~L0' = ensemble of 7 walk-forward Under base-band slots re-picked monthly (regular lines; about 1% of legs from model scores). Independent rebuild, no pulls, 2-pick Standard, K 10, chunk: today's table +7.9% (5.9 / 8.6 / 11.8 / 9.1); era tables -1.2% (-8.0 / 0.1 / 11.8 / 9.1); era + 1.7% haircut -3.8%. 2026-27 pooled +10.0% on 266 slips, 95% interval [-6.5, +26.8]; with possibly mislinked early-season slips dropped +7.3%. Legs hit 55.3% vs 53.45% break-even today (+1.8 points [0.3, 3.5]). 2026-27 risk: 4.5 slips per playing day, 31 losing days of 59, longest losing streak 5, max drawdown 15.5u, drought 17 days. Cell chosen after seeing all periods; choosing month by month from earlier results loses 6.7%. 3-pick rebound-Under wheels: NOT SUPPORTED (2024-25 -9% to -11% without pulls). VERDICT: UNDETERMINED; needs about 1,460 new slips for +10%, 5,850 for +5%. Frozen rule for paper tracking at the end of X2_UD_MODEL_CHECK.md.

### Sleeper rerun on corrected data (tags p1fix, p3fix)
1,437 strategies with 100+ slips: 48 positive without pulls, 23 beat random and placebo, 21 positive in both periods, 1 bar pass. Best in preferred sizes: 'fixed:hr10|defense' top 6, 2-pick Max chunk: 124 slips, 2.1/day, +8.6% (26A +31, 26B +12; Nov 9-30 +28, December -5), bootstrap [+3, +24], placebo p .05, random -35%, 16 losing days, streak 4, drawdown 5.6u, drought 20 days; central pricing +15%.

## Standing leads (none proven; none near the owner's bar)
1. Underdog regular-line Unders, 2-pick Standard, one leg per game: about +7% to +10% per slip in 2026-27, 4-5 slips/day.
2. Sleeper steals/blocks/stocks by recent hit rate, top 6, 2-pick Max: about +9% to +11%, 2-3 slips/day, one season.
3. PrizePicks points line-gap >= 1.0 and Betr line-gap with book lean: about break-even to +4%.

## Running at 07:55
Cross-app defense-props family test (agent; X2_DEFENSE_R1.md). Database 82 GB.

## Owner decisions pending
- Live pricing defects (X2_PAYOUT_VALIDATION.md): leave with the other chat / x2 patches / hold placing.
- Next direction (options given 05:50): keep searching / paper-track frozen leads / play Sleeper lead small / change target / prices and promos.
