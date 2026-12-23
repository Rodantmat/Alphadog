# X2 MISSION LOG, PART 7 (continuation of X2_MISSION_LOG.md, _P2 .. _P6; read all as one document)

Directives (re-read at every check): nba/research/X2_OWNER_DIRECTIVES.md

## Results 07:55-09:35 Bogota, 2026-12-23
### Cross-app defense-props family (X2_DEFENSE_R1.md; x2_defense_out, x2_defense_legfacts) - NOT SUPPORTED
One rule fixed in advance on every app (steals/blocks/stocks, top 6 by hr10, one leg per game, 2-pick all-or-nothing, no simulated pulls). ROI % by period (2024-25 / 2025-26 / to Nov 8 / Nov 9-30 / December / all): PrizePicks -16.7 / -24.1 / -3.4 / -33.5 / -41.5 / -21.4; Underdog -25.7 / -32.0 / -22.3 / -13.9 / -9.9 / -25.7; Sleeper - / - / -22.8 / +12.5 / -26.8 / -10.4; Fliff - / - / -11.0 / +19.1 / -33.7 / -5.4; Betr - / -27.5 / -50.8 / -29.4 / -35.0 / -29.8. Pooled top-6 legs: -7.3 points vs break-even [-8.9, -5.8]. Selected legs hit 51.2%, books' probability 51.1%, break-even 58.8%. Sleeper and Fliff pick the same exact leg 93% of the time (one observation, not two). The earlier Sleeper lead (+8.6% in the driver) flips to -10.4% under this independent rule; ties at the cut-off (median 7 legs tied) decide the slips. SLEEPER LEAD REMOVED.

### Ten untested families (X2_UNTESTED_R1.md; x2_untested_cells, x2_untested_out) - ALL NOT SUPPORTED
Forward flat ROI %, pooled across apps (all / A to Nov 8 / B from Nov 9): softest line across apps -3.7 / -5.0 / -3.4; fantasy and combos -4.5 / -2.0 / -5.4; teammate out or returning -4.9 / +14.0 (282 legs, CI -4.9..33) / -6.1; early-season carry-over -5.5 / -4.5 / -7.3; referee crews -7.3 / -1.7 / -9.0; period props -7.9 / - / -7.9; rest and schedule -9.0 / -4.7 / -9.9; blowout and spread -10.8 / -6.3 / -12.3; role change -13.5 / -16.6 / -12.4; correlated same-game pairs (2-pick slips, PP / Betr) -32.5 / -34.3. Of 285 cells with 100+ forward legs, 19 positive, none with an interval above zero. Apps already move lines for teammate-out and role changes. Rules were fixed in the script before run 1; three settings changed for run 2 (all families negative in both).

## STATE AT 09:35 BOGOTA (for whoever continues)
Everything in the owner's directive that the back data can test has been run on clean pre-tip data with real prices:
| Step | Result |
|---|---|
| Rankings and trailings, 264 quantities, per app x prop x side x line type x depth | luck level; -5% to -9% per leg forward |
| Layers and signals | no out-of-sample uplift |
| Walk-forward probability models | break-even at best; negative since Nov 9 |
| Composition and structure, every 2-6 Power/Flex | nothing survives the family correction |
| Line gaps, real-quote goblins/demons, Betr above-break-even legs | break-even or negative, or too rare |
| Defense props family; ten further families | not supported |
Nothing meets the owner's bar (2026-27 ROI > 30% to Nov 8 and > 45% from Nov 9). Nothing is a proven positive strategy.

ONE LEAD LEFT (unproven): Underdog regular-line Unders, 2-pick Standard, one leg per game, pool 'mix:under~L0' K 10 chunk: 2026-27 +10.0% on 266 slips [-6.5, +26.8] (+7.3% without possibly mislinked early-season slips); legs 55.3% vs 53.45% break-even; 4.5 slips per playing day; 31 losing days of 59; longest losing streak 5; max drawdown 15.5u; drought 17 days. Needs about 1,460 new slips to confirm +10%. Frozen rule at the end of X2_UD_MODEL_CHECK.md.

## Open items for the owner (reported, not acted on)
1. Direction: paper-track the Underdog rule / play it small / leave it; change the target; or stop the slip search.
2. Live pricing defects D1-D8 (X2_PAYOUT_VALIDATION.md): Underdog 4-pick Flex one-miss 1.5 vs 1.4 in nba/final_slips_build.py lines 71 and 862; final Underdog slips on the screen ignore per-leg modifiers; no same-game cuts; Fliff/Sleeper "5F" graded on tables the apps do not pay; Power graded with the Flex table.
3. nba/capture_parlay_props.py maps Bovada markets by key only (line 284): mislinked combo markets through 2026-11-04 also fed the live market term for those dates.
4. Inferred, unverified: main-ui worker deployed 2026-12-22 18:34 (-05:00) changes the live hit-rate formula from the 12-23 build (X2_LEAKAGE_AUDIT.md).
5. Source defects: nba_stats.player_tracking_detail_asof stale since 2026-11-16; nba_ref.players birth_date empty; PrizePicks snapshot_ts sometimes old; no usable 'window' game lines in 2026-27.

## x2 objects
27 tables prefixed nba_research.x2_ (1,857 MB in total; largest x2_legs 967 MB, x2_model_p 235 MB, x2_bands 123 MB, x2_bands_packed 115 MB, x2_signals_player 111 MB). Database 82 GB (79 GB at 00:55). Scripts nba/research_x2_*.py and nba/audit_x2_*.py; reports nba/research/X2_*.md. No production object, builder, screen or pipeline was changed.

## No agents or runs are active at 09:35.
