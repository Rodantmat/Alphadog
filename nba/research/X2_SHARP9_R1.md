# X2 SHARP9 R1: sportsbook-side data (round 9)

Script `nba/research_x2_sharp9.py` (workflow nba-research-run.yml). Results `nba_research.x2_sharp9_out`, use run_id 52063342016.
Periods: dev = 2024-25 + 2025-26 to 01-31; val = rest of 2025-26; 2026-27 has been read many times before. Sleeper/Fliff have 2026-27 only: first half / second half (cut 11-21). Intervals are day-clustered 95%. Playable legs only. Flat leg ROI: PP/Betr .5503, UD multiplier / .5358, Sleeper/Fliff win x decimal price - 1.
Runs 52054650751 (Sleeper/Fliff flat ROI inflated: decimal price divided by break-even) and 52058526986 (lacks the last two checks) are superseded.

## Variants counted
Ladder leg selection 1,830 (app x ranker/filter x side x top 4/10/20 per day); logit models 10; raw-capture de-vig 1,125 (935 scored); PrizePicks quote cells 135; ledger rules 4 per app.

## Ledger rows
| angle | data | variants | best result (95%) per period | shuffle null | verdict |
|---|---|---|---|---|---|
| Alternate-ladder probability at the app line as anchor | board_snapshots ladders 2024-10 on, 11 books, 3.27M leg-sides (ladder 93%, single-line 61%) | 1,830 cells | log loss vs single-line p_mkt: dev +.0003 worse, val +.0006 worse, 26-27 tie. Exact-rung: -.0001 dev, 0 val, -.0003 [-.0005,-.0000] 26-27. f2.1 p_win beats ladder where no single line exists by .002-.006 | - | NO GAIN |
| Ladder + shape added to p_win (logit) | same | 10 models | log-loss change vs recalibrated p_win: dev -.0001 [-.0002,-.0000], val -.0001 [-.0003,+.0000], 26-27 -.0004 [-.0007,-.0001] | - | NO GAIN (probability edge too small to change picks: top-10 ROI not consistently above p_win) |
| Ladder shape / disagreement as filter or tie-break | same | in the 1,830 | dev-best flat ROI, dev / val / 26-27: PP (low ladder dispersion, top4) +4.0 [-1.3,+8.9] / +6.4 [-2.1,+14.8] / +1.0 [-9.5,+10.8]; UD (ladder edge>.03 Under top4) +11.8 [+2.6,+20.9] / +28.3 [-2.9,+57.5] (32 legs) / +8.2 [-31.9,+46.0] (19 legs); Betr (high dispersion top4) +15.1 [+3.2,+26.5] / +3.1 [-4.8,+10.7] / +1.7 [-8.2,+11.0]; Sleeper h1/h2 +0.8 / -7.3; Fliff +6.1 / +3.6 [-4.3,+11.5] | p: PP .02, UD .00, Betr .00 (dev only); Sleeper .71, Fliff .45 | NO GAIN (dev winners do not beat base p_win afterwards) |
| CLV of the leg (ladder close minus window) | ladders 2024-10..2026-06; no close snapshot in 2026-27 | - | predictable at build: corr .15 dev / .14 val, sign right 62% / 60% (top decile 73% / 71%); log loss gain from ladder window to close .0020 / .0025 | - | Predictable, NO GAIN: predicted CLV adds nothing to log loss beyond the other inputs |
| Realized CLV inside p_win top 10 (hindsight, not usable at build) | same | - | positive vs negative CLV legs, flat ROI: PP dev +6.1 vs -10.7, val +10.1 vs -11.0; UD dev +12.5 vs -3.4, val +4.5 vs +0.1; Betr val +9.7 vs -9.8 | - | diagnostic only |
| Line move morning to window | board_snapshots | - | no 'morning' snapshot label found (sampled every 6th day); the 'move' input was zero everywhere | - | NOT TESTABLE: morning sportsbook snapshots |
| Raw multi-book captures: 5 de-vig methods, 16 book weightings, age/width/min-book filters | parlay_props_captures 10-20..11-21, 31 days, 31k priced legs | 1,125 | selected on first half, read on second, flat ROI: PP -8.3 [-23.4,+9.0], UD -7.6 [-20.8,+2.4], Sleeper -24.5 [-41.9,-7.2], Fliff -11.1 [-28.7,+6.7], Betr -3.9 [-27.0,+20.5]; no weighting beats p_mkt log loss in both halves | p: PP .48, UD .69, SL .51, FL .29 (Betr .00 on first half, negative after) | NO GAIN |
| Best single reference book per stat | same | 4 books x 5 stats | none significantly better than p_mkt. Lowest difference: points Novig -.0004, assists ProphetX -.0022, threes Pinnacle -.0008, PRA Pinnacle -.0017, rebounds none | - | NO GAIN (samples 160-720 legs per cell) |
| PrizePicks quote shading on standard legs | pp_quote 09-21 on, ~22,900 different-game all-standard quotes | - | 1 quote differs from the standard table | - | NOT TESTABLE: no shading on standard legs exists |
| Goblin/demon legs priced by the quoted factor (standard + goblin/demon 2-leg quotes) | pp_quote, 26,639 matched leg-days, 61 days | 135 | first half all cells negative (best -39.6); second half best goblin all +1.5 [-12.5,+9.0] | - | NO GAIN |
| Production ledger rankings (p x mult, p, gate_pass, gate_cell) | price_shop_ledger, 2026-10..12, 59 days | 4 rules x 5 apps | best: Betr p top10 +3.2 [-5.7,+11.0]; UD gate_cell +3.1 [-7.3,+12.6]; Sleeper gate_cell +2.3 [-8.7,+12.8]; Fliff gate_cell +1.8 [-7.6,+9.9]; PP all negative | - | NO GAIN |
| ud_leg_clv / leg_clv | ud_leg_clv 2024-10..2026-04; leg_clv 5,629 rows to 2026-04 | - | no 2026-27 rows; CLV was rebuilt from board_snapshots instead (above) | - | NOT TESTABLE for 2026-27: CLV ledger rows |

## Added value over the f2.1 top 10 (paired by day, flat ROI points)
| ranker | app | dev | val | 26-27 |
|---|---|---|---|---|
| p_win + predicted CLV | Underdog, both sides | +0.8 [-0.9,+2.3] | +2.0 [-0.4,+4.4] | +1.0 [-1.6,+3.8] |
| p_win + predicted CLV | PrizePicks, both sides | +1.3 [-0.3,+2.9] | +2.4 [-0.1,+5.0] | -2.0 [-5.3,+1.4] |
| p_win + ladder + shape model | Underdog, both sides | -2.9 [-5.6,-0.1] | +1.5 [-2.9,+5.8] | +1.5 [-4.0,+7.8] |
| p_win + ladder + shape model | PrizePicks, Under | -2.8 [-5.2,-0.2] | +2.6 [-1.7,+6.5] | +3.9 [-2.8,+11.1] |
| p_win + ladder + shape model | Sleeper, both sides (first half / second half) | - | -0.4 [-8.6,+8.1] | +12.7 [+2.7,+22.6] |
| single-line p_mkt as ranker | Underdog, both sides | -4.7 [-7.8,-1.4] | -4.3 [-11.4,+2.7] | -5.2 [-12.5,+2.2] |

Dev is in-sample for the CLV and model coefficients. No row is positive with an interval above zero in two periods. Nothing is added to UV 2-pick, UV Flex-4, Fliff top-10/favourites, the PrizePicks anchor or Sleeper S1.

## Underdog 2-pick as paid (3x before 2026-02-20), p_win top 12 legs, $2
| side | period | days | slips/day | ROI | max drawdown | losing-day run | drought |
|---|---|---|---|---|---|---|---|
| both | dev | 315 | 5.8 | -4.2 [-10.2,+1.7] | $202 | 7 | 3 |
| both | val | 111 | 5.7 | +4.6 [-7.6,+16.8] | $53 | 7 | 2 |
| both | 26-27 | 63 | 5.1 | -16.3 [-33.4,+3.4] | $150 | 9 | 4 |
| Under | dev | 315 | 5.8 | -3.8 [-9.9,+2.0] | $187 | 7 | 3 |
| Under | val | 111 | 5.7 | +6.3 [-5.8,+18.6] | $49 | 7 | 2 |
| Under | 26-27 | 54 | 4.3 | +5.3 [-14.4,+24.5] | $43 | 6 | 5 |

The run's other Underdog 2-pick structure rows use today's 3.5x in all periods.

## Hand checks (3 slips against nba_stats.player_game_log)
| slip | legs (actual vs line, side) | script payout | by hand |
|---|---|---|---|
| Underdog flex 4, 2026-11-21 | Marshall 3PM 0 U0.5 W; Hunter 2 U1.5 L; Henderson 0 U1.5 W; Murphy no log, void | 1.59x | 3-pick 1-miss 1.09 x 1.34 x 1.09 = 1.59x |
| PrizePicks flex 3, 2026-04-04 | Adebayo blocks 0 U0.5 W; Hardaway PRA 15 U15.5 W; Jenkins P+A 30 U24.5 L | 1.00x | 2 of 3 = 1x |
| Betr power 2, 2026-11-25 | Herro 3PM 3 U3.0 push; Antetokounmpo AST 4 U6 W | 1.00x | push, refunded |

Ladder probability spot check (Hardaway PRA 15.5, 2026-04-04): raw two-sided 14.5 quotes de-vig to about .52, the one-sided 15.5 over is .55 raw; fitted P(over 15.5) .49. Consistent.

## Pinnacle-type captures
Value not shown (no book or weighting beats p_mkt in both halves), so no daily capture is proposed.
