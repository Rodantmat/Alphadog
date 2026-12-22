# AGENT FACTORS LOG - ENTRY 7 (round 7: owner phase-3 signals, layering, tiredness)

Engine: nba/research_factors7.py (modes rules, adj, layer, leguni, export). Tables: nba_research.x_factors_rules_r7, x_factors_flags_r7, x_factors_out (tags f7*).

## Verdict
- 32 pre-registered slip rules (29 owner-phase-3 + 3 tiredness) on UD and PP: 0 PASS, 0 SHADOW, 32 KILL on both apps. Cells beating >=90% of placebos: UD 11/128, PP 10/96 = chance.
- hre adjusters (requalified +-0.02): noise/contradictory. Only OD3 is a near-miss (WATCH, amended criterion, see below).
- Layers (rank cut -> factor -> calibration): ordering effects <=1.9 ROI points (noise). CAL gain on UD2x3 equals its permuted-label placebo. Rank cut +2.3 (UD4x3) / +5.5 (UD4x3RL55), CIs span 0.
- Leg-level effects exist for a few rules (TI3, OD3 etc., 1-4 pts) but selection by hre*mm already absorbs them inside qualified pools, so slip ROI is not improved.
- Nothing alters live slips. Shadow flags only.

## Pre-registration (written before results)
FACTORS ROUND 7 - written and committed BEFORE any round-7 result was seen; rule list = RULES in nba/research_factors7.py.

## Design (fixed)
- Engine = round 2-6 (honest monthly walk-forward qualification, ev=hre*mm, top-15 universe, UD placeable-only via ud_line_flags, playoff days skipped, test window 2026-01..12 = 25/26 Jan-Jun + 26/27 Oct-Dec). Baselines reproduce round 6 (placeable UD4x3 +11.5, UD2x3 +0.6, UD4x3RL55 +8.5, UD2x3RL55 +7.7).
- Structures: UD4x3 T.545 RK4 (primary), UD2x3, UD4x3RL55, UD2x3RL55; PP5x6 T.54/.55/.56 (primary T.55).
- Every rule = ONE flag + ONE pre-registered primary action. demote = flagged legs moved to the bottom of the day's order (qualified buckets fixed); boost = hre +0.02 (key +0.02*mm). Opposite action logged as EXPLORATORY, not counted. No thresholds tuned.
- All features strictly as-of (prior games / prior days / 21:30 UTC injury snapshot / morning game lines). Not used: current-game data, x_online_inj (after P3), closing lines (except LM2/LM3, declared EX-POST only).
- Placebo: 15 random flag sets with the same prevalence per side (8 for adjusters). Paired day-bootstrap 90% CI (B=1000) for delta vs baseline and for real-minus-placebo-mean.
- Leg-level evidence per rule: flagged vs control residual (won-hre), day-bootstrap CI, by season.

## Rules (29 + 3 tired = 32; id: hypothesis -> action)
REF1 Under points-family, high prior-crew FTA tercile -> demote | REF2 Over assists, low prior-crew PF -> demote | REF3 Over points-family, low crew FTA -> demote
TR1 Over, own b2b and opp rested -> demote | TR2 Over, opp b2b and own rested -> boost | TR3 Under, own b2b -> boost
MT1 Over, last-3 min <= 85% of L10 (L10>=20) -> demote | MT2 Under same -> boost | MT3 Over, last-3 min >= 115% L10 -> boost
RC1 Over after starter promotion -> boost | RC2 Over after demotion to bench -> demote
US1 Under with decayed on/off usage lift >= +0.30 sd from fresh-out teammates (L10 min>=18; half-life 20 games over last 60; shrink n/(n+4)) -> demote | US2 Over same -> boost | US3 Over with lift <= -0.30 sd -> demote
PT1 Under, total>=230 and both teams fast -> demote | PT2 Over, total<=224 and pace slow -> demote | PT3 Over, total>=232 and pace fast -> boost
LM1 Over, game total dropped >=1.5 morning->window -> demote (placeable; 25/26 only) | LM2 prop consensus line moved against the side window->close -> demote (EX-POST) | LM3 moved for -> boost (EX-POST)
HA1 venue split unfavourable >=0.25 sd -> demote | HA2 favourable -> boost
OD1 Over vs toughest-5 defence for the prop family (L15) -> demote | OD2 Under vs softest-5 -> demote | OD3 Over vs softest-5 -> boost
BL1 Over, heavy-minutes (L10>=30), |spread|>=9 -> demote | BL2 Under same -> boost
TI1 Over, b2b and >=105 min in last 3 games -> demote | TI2 Over, >=4 own games in last 7 days -> demote | TI3 Under, b2b and >=4 games in 7 days -> boost | TI4 Under in injury-return games (first 3 back after >=3 missed team games) -> demote | TI5 Over, last-3 minutes avg >=36 -> demote
Referee: derived from nba_stats.game_officials (prior-crew PF/FTA terciles via f4.ref_features). nba_ref.official_tendency has a single built_at (not as-of) so would leak and is NOT used. Honest Referee workflow untouched.

## Verdict rule (fixed)
PASS: primary structure delta>0 in BOTH seasons AND paired CI low>0 AND beats >=90% of placebos AND real-minus-placebo CI low>0 AND >=3/4 UD (>=2/3 PP) structures delta>0 in both seasons AND leg-level residual has the hypothesised sign in BOTH seasons AND >=100 flagged pool legs.
SHADOW: same structure/season/leg-sign conditions, mean beat >=80%. Else KILL. Multiplicity: 32 rules x 4 UD structures = 128 cells, ~10% beat p90 by chance. UD2x3 baseline is a low draw (placebo reshuffles average +10), so real-minus-placebo is the number that matters.
Adjusters (MODE=adj): hre +-0.02, REQUALIFIED walk-forward, secondary. Layering (MODE=layer): RC = keep top 70% of each qualified bucket; F = demote of a named rule; CAL = walk-forward recalibration of hre (side x family x line_type x hre-decile, shrink n/(n+300)); all orderings of 1-3 layers; placebos = random-flag F, permuted-label CAL, random-cut RC; ordering effect = (A->B) - (B->A).

## Slip-level results, Underdog (primary structure UD4x3 T.545 RK4)
| rule | family | action | pool N 25/26 / 26/27 | slip delta all [90% CI] | 25/26 | 26/27 | beat plc | real-minus-plc [CI] | universe leg dRes pt (all [CI]; 25/26; 26/27) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| REF1 | referee | dem | 251 / 0 | -2.5 [-10.5,+6.0] | -3.1 | +0.0 | 53% | +2.1 [-5.9,+10.4] | -1.38 [-2.50,-0.21]; -1.01; -3.26 | KILL |
| REF2 | referee | dem | 35 / 0 | +0.0 [+0.0,+0.0] | +0.0 | +0.0 | 13% | +0.0 [+0.0,+0.1] | -2.48 [-5.30,+0.39]; -3.34; +5.86 | KILL (rare) |
| REF3 | referee | dem | 115 / 0 | +0.0 [+0.0,+0.0] | +0.0 | +0.0 | 20% | -0.1 [-0.6,+0.4] | -0.28 [-1.86,+1.34]; +0.20; -2.37 | KILL |
| TR1 | team rest/b2b | dem | 193 / 10 | -1.4 [-5.0,+0.9] | -1.7 | +0.0 | 13% | -1.4 [-4.8,+1.1] | -0.75 [-2.20,+0.66]; -1.82; +2.40 | KILL |
| TR2 | team rest/b2b | boost | 160 / 3 | +1.2 [+0.0,+3.7] | +1.5 | +0.0 | 100% | +2.4 [+0.7,+4.5] | +0.72 [-0.70,+2.12]; +1.23; -0.85 | KILL |
| TR3 | team rest/b2b | boost | 600 / 56 | -1.1 [-17.1,+16.3] | -0.7 | -3.3 | 100% | +9.6 [-1.4,+21.0] | +0.91 [-0.28,+2.07]; +1.86; -2.14 | KILL |
| MT1 | minutes trend | dem | 102 / 9 | +0.0 [-0.9,+0.9] | +0.0 | +0.0 | 47% | +0.4 [-0.6,+1.4] | -2.17 [-4.02,-0.52]; -1.36; -4.68 | KILL |
| MT2 | minutes trend | boost | 142 / 17 | -8.2 [-18.3,+1.5] | -7.7 | -10.5 | 33% | -4.2 [-13.6,+5.5] | +0.87 [-1.04,+2.73]; +0.24; +2.89 | KILL |
| MT3 | minutes trend | boost | 51 / 3 | +0.0 [+0.0,+0.0] | +0.0 | +0.0 | 53% | +0.5 [-0.2,+1.3] | +1.03 [-0.77,+2.98]; +2.11; -1.76 | KILL (rare) |
| RC1 | role change | boost | 46 / 5 | -1.5 [-4.5,+0.0] | -1.9 | +0.0 | 20% | -0.8 [-3.3,+0.8] | +0.42 [-1.40,+2.27]; +0.22; +0.89 | KILL (rare) |
| RC2 | role change | dem | 38 / 7 | +0.0 [-0.9,+0.9] | +0.0 | +0.0 | 27% | +0.2 [-0.8,+1.2] | -2.28 [-4.74,+0.36]; -0.52; -7.22 | KILL (rare) |
| US1 | usage redistribution | dem | 493 / 48 | -4.0 [-15.4,+7.9] | -1.9 | -12.3 | 67% | +4.9 [-4.2,+13.5] | -0.41 [-1.61,+0.79]; -1.08; +2.66 | KILL |
| US2 | usage redistribution | boost | 125 / 6 | +2.3 [+0.0,+5.6] | +2.9 | +0.0 | 87% | +2.3 [+0.5,+4.9] | +0.13 [-1.12,+1.34]; +0.37; -0.72 | KILL |
| US3 | usage redistribution | dem | 70 / 1 | +1.6 [+0.0,+4.8] | +2.0 | +0.0 | 67% | +1.1 [-0.4,+3.4] | -0.97 [-2.67,+0.91]; -1.08; -0.23 | KILL (rare) |
| PT1 | pace x total | dem | 206 / 25 | -8.3 [-18.5,+1.2] | -7.8 | -10.5 | 33% | -2.5 [-12.3,+6.5] | -0.26 [-1.78,+1.37]; -0.96; +3.67 | KILL |
| PT2 | pace x total | dem | 131 / 5 | +0.4 [+0.0,+1.1] | +0.5 | +0.0 | 80% | +0.4 [-0.7,+1.4] | -0.73 [-2.39,+0.98]; -1.94; +2.68 | KILL |
| PT3 | pace x total | boost | 151 / 6 | -1.3 [-4.1,+0.1] | -1.6 | +0.0 | 47% | -0.2 [-2.7,+1.7] | +0.20 [-1.14,+1.33]; +1.16; -4.24 | KILL |
| LM1 | line movement | dem | 201 / 0 | -0.4 [-1.1,+0.0] | -0.5 | +0.0 | 27% | -0.5 [-1.4,+0.2] | -2.00 [-3.44,-0.64]; -2.00; n/a | KILL (25/26 only) |
| LM2 | line movement | dem | 708 / 0 | -6.1 [-18.6,+6.8] | -7.7 | +0.0 | 7% | -7.6 [-18.1,+3.8] | -4.01 [-4.96,-2.94]; -4.01; n/a | KILL (ex-post) |
| LM3 | line movement | boost | 351 / 0 | +0.7 [-9.5,+10.7] | +0.9 | +0.0 | 73% | +3.5 [-6.0,+13.2] | +3.87 [+2.98,+4.83]; +3.87; n/a | KILL (ex-post) |
| HA1 | home/away split | dem | 830 / 77 | -21.4 [-34.4,-9.2] | -16.0 | -44.0 | 13% | -13.6 [-22.6,-3.8] | -0.83 [-1.49,-0.13]; -1.00; -0.14 | KILL |
| HA2 | home/away split | boost | 788 / 72 | -8.2 [-22.7,+6.9] | -4.7 | -23.1 | 47% | -3.2 [-15.0,+8.6] | +0.21 [-0.43,+0.77]; +0.40; -0.55 | KILL |
| OD1 | opp defence rank | dem | 161 / 8 | +0.4 [+0.0,+1.3] | +0.5 | +0.0 | 80% | +1.3 [+0.3,+2.6] | -1.71 [-2.75,-0.67]; -2.05; -0.48 | KILL |
| OD2 | opp defence rank | dem | 469 / 54 | -6.3 [-15.9,+3.9] | -5.6 | -10.0 | 33% | -1.0 [-10.7,+8.9] | -0.61 [-1.57,+0.37]; -0.87; +0.39 | KILL |
| OD3 | opp defence rank | boost | 264 / 18 | +1.8 [-0.8,+5.5] | +2.9 | -2.7 | 93% | +3.0 [+0.6,+5.8] | +1.38 [+0.34,+2.43]; +1.65; +0.38 | KILL slip rule; WATCH via hre-adjuster |
| BL1 | blowout | dem | 239 / 5 | +0.0 [+0.0,+0.0] | +0.0 | +0.0 | 20% | -0.1 [-0.5,+0.2] | -1.25 [-2.73,+0.40]; -1.43; -0.55 | KILL |
| BL2 | blowout | boost | 394 / 14 | -7.1 [-18.2,+4.5] | -9.6 | +3.3 | 60% | +0.6 [-10.0,+11.9] | +1.18 [-0.38,+2.94]; +1.24; +0.91 | KILL |
| TI1 | tired/condition | dem | 36 / 0 | -1.8 [-5.5,+0.0] | -2.3 | +0.0 | 0% | -1.6 [-5.0,+0.3] | -0.66 [-3.57,+2.34]; +0.63; -4.49 | KILL (rare) |
| TI2 | tired/condition | dem | 322 / 12 | -0.1 [-4.8,+4.5] | -0.1 | +0.0 | 73% | +1.1 [-2.4,+4.9] | -0.93 [-1.91,+0.15]; -0.21; -3.48 | KILL |
| TI3 | tired/condition | boost | 256 / 19 | -9.8 [-19.8,+0.3] | -13.5 | +5.0 | 13% | -6.8 [-15.0,+0.9] | +3.56 [+1.77,+5.15]; +3.46; +3.93 | KILL slip rule; LEG-WATCH |
| TI4 | tired/condition | dem | 149 / 28 | -0.9 [-9.2,+7.8] | +1.1 | -9.1 | 53% | +1.1 [-6.9,+9.0] | -1.10 [-3.17,+1.02]; -1.96; +1.69 | KILL |
| TI5 | tired/condition | dem | 126 / 3 | +0.0 [+0.0,+0.0] | +0.0 | +0.0 | 53% | +0.5 [+0.0,+1.1] | +0.99 [-0.41,+2.57]; +1.18; +0.51 | KILL |

## Slip-level results, PrizePicks (primary PP5x6 T.55), rules with enough pool legs
| rule | action | pool N 25/26 / 26/27 | slip delta [CI] | 25/26 | 26/27 | beat | real-minus-plc [CI] | verdict |
|---|---|---|---|---|---|---|---|---|
| REF1 | dem | 175 / 54 | +4.4 [-6.3,+15.6] | +6.3 | -2.8 | 93% | +5.9 [-3.5,+15.6] | KILL |
| TR3 | boost | 420 / 130 | -7.6 [-20.1,+4.7] | -8.7 | -3.6 | 27% | -3.1 [-13.2,+6.5] | KILL |
| HA1 | dem | 444 / 159 | -2.0 [-16.3,+12.5] | -1.6 | -3.3 | 40% | +1.1 [-8.0,+10.3] | KILL |
| HA2 | boost | 426 / 153 | -12.2 [-25.0,+0.5] | -3.5 | -44.4 | 27% | -5.7 [-14.8,+3.3] | KILL |
| MT2 | boost | 94 / 43 | +1.9 [-4.8,+8.4] | +4.0 | -6.1 | 93% | +4.0 [-3.3,+10.7] | KILL |
| PT1 | dem | 132 / 49 | +2.4 [-5.8,+11.0] | +2.8 | +0.8 | 93% | +3.8 [-4.5,+12.1] | KILL |
| TI3 | boost | 190 / 48 | +0.0 [-9.0,+8.1] | -2.2 | +7.8 | 40% | +0.3 [-8.2,+7.8] | KILL |
| TI4 | dem | 103 / 71 | -0.9 [-7.9,+6.3] | +1.2 | -8.5 | 53% | +1.6 [-4.5,+7.8] | KILL |
| BL2 | boost | 217 / 78 | -11.2 [-20.7,-2.0] | -11.1 | -11.4 | 7% | -5.7 [-13.5,+1.4] | KILL |
| OD2 | dem | 290 / 119 | -9.5 [-22.2,+3.1] | -4.6 | -27.5 | 7% | -6.9 [-17.5,+4.5] | KILL |
| US1 | dem | 370 / 72 | -4.7 [-16.6,+6.5] | -5.2 | -3.0 | 33% | -2.0 [-10.1,+6.3] | KILL |
| LM2 | dem | 383 / 0 | +6.1 [-7.4,+21.0] | +7.8 | +0.0 | 80% | +4.8 [-7.4,+16.9] | KILL (ex-post) |

All other rules were also run on PP and are KILL (see nba_research.x_factors_rules_r7).

## Universe leg-level evidence (UD top-15, stratified-control residual, pooled [CI]; 25/26; 26/27)
| Rule | Pooled | 25/26 | 26/27 |
|---|---|---|---|
| REF1 | -1.38 [-2.50,-0.21] | -1.01 | -3.26 |
| MT1 | -2.17 [-4.02,-0.52] | -1.36 | -4.68 |
| HA1 | -0.83 [-1.49,-0.13] | -1.00 | -0.14 |
| OD1 | -1.71 [-2.75,-0.67] | -2.05 | -0.48 |
| OD3 | +1.38 [+0.34,+2.43] | +1.65 | +0.38 |
| TI3 | +3.56 [+1.77,+5.15] | +3.46 | +3.93 (placebo pct 100/100) |

TI3 (Under, b2b, >=4 games in 7d) replicates on PP: +3.88 [+1.68,+5.96] (+2.97/+6.51). OD3 on PP +1.90 [+0.62,+3.20] (+1.99/+1.60).
Inside baseline-qualified pools these vanish or reverse (TI3 UD4x3 pool 25/26 -1.8pt; PP5x6 pool 25/26 -5.6pt; MT3 pool -10.8pt).

## Line movement
Close snapshot exists only to 2026-06-13, so LM tests are 25/26 only. LM1 (placeable total drop >=1.5, Over): UD -2.00pt [-3.44,-0.64], PP -0.53, slip delta ~0. LM2/LM3 (window->close, ex-post, NOT placeable): UD -4.01/+3.87, PP -3.89/+2.68. Consistent with ADDENDA 37/39 (late move predictive, not predictable at P3).

## hre adjusters
OD3 UD4x3 +5.3 (6.8/4.7), UD2x3 +4.2 (6.5/-0.3), RL55 +2.2 (1.3/6.3), UD2x3RL55 +3.4 (3.7/2.9): WATCH under an amended universe-level leg criterion (flagged as amended). MT3 (+5.0/+2.8/+2.4/+4.5) rejected: pool leg evidence opposite sign. TR1/TI5 only UD2x3. HA1 UD4x3 +11.6 but 26/27 -15.9. Rest noise. Gains are requalification reshuffles.

## Layers (order: rank cut RC, factor F, calibration CAL; UD)
| Structure | F | Layer | delta ROI [CI] (25/26, 26/27) | vs placebo |
|---|---|---|---|---|
| UD4x3 | none | RC | +2.3 [-3.5,+8.1] (+1.6/+5.1) | beat 73% |
| UD4x3 | none | CAL | -5.1 (26/27 -27.2) | beat 7% |
| UD2x3 | none | CAL | +12.5 [-3.9,+29.3] | placebo mean +12.4; real-minus-plc +0.2 |
| UD4x3RL55 | none | RC | +5.5 [-1.0,+12.5] (+5.1/+7.9) | beat 73% |
| UD4x3 | OD3 | F | +1.8 [-0.5,+5.5] (+2.9/-2.7) | beat 93%, real-minus-plc +3.0 [+0.7,+6.2] |
| UD4x3 | OD3 | RC->F | +3.7 [-2.2,+10.1] (+4.5/+0.2) | beat 87%, rmp +4.9 [-0.6,+10.7] |
| UD4x3 | OD3 | F->CAL | -8.2 [-30.7,+14.9] (-3.0/-29.6) | beat 7% |
| UD4x3 | OD3 | RC->F->CAL | -3.6 (-0.2/-18.0) | beat 0% |
| UD2x3 | OD3 | F->CAL | +10.0 [-6.5,+27.7] (+15.3/-0.6) | rmp -2.6 [-11.7,+6.6] |
| UD4x3RL55 | OD3 | RC->F | +4.6 [-1.6,+10.8] (+3.6/+9.7) | beat 53%, rmp +0.9 |
| UD4x3 | TI3 | F | -9.8 | |
| UD2x3 | TI3 | F->CAL | +16.1 vs CAL alone +12.5 | rmp +2.8 [-6.3,+12.0] |

Ordering effects (max abs): none-F 1.9 (UD4x3RL55 RC/CAL), OD3 1.9, TI3 2.1 (RC<->F on UD4x3RL55). All within noise. Adding CAL hurts UD4x3 in 26/27.

## Tiredness (minutes last 3, days since last, games in 7d, injury return)
TI1-TI5 tested as above. TI3 leg-level is the only robust signal (+3.6 pt, replicates PP) but slip-level KILL (UD4x3 -9.8 [-19.8,+0.3]; 25/26 -13.5, 26/27 +5.0). Web prior: Rotowire b2b study (2014-15): top players -5% points on 2nd night, small for <25 min players; arXiv 2611.34688: teammates absorb ~0.63 extra minutes when a core player is out, no forecast-error reduction.

## Shadow table x_factors_flags_r7
Rows: UD OD3 7,551 (WATCH-adj-nearmiss), UD TI3 3,408 (LEG-WATCH-slip-KILL), PP OD3 3,916, PP TI3 1,865. Forward rule (in x_factors_rules_r7.detail): kill if, over the next 60 placeable days, leg residual vs stratified control is not >0 in both new 26/27 months or real-minus-placebo CI low <=0; promote only if slip delta>0 both seasons, CI low>0, beat >=90% placebos. No live effect.

## Data caveats
market_consensus close and game_lines window only to 2026-06-13 (26/27 morning only), so LM is 25/26 only. nba_ref.official_tendency has a single built_at (leaks), not used. Qualified pools hold few flagged legs (50-800 in 25/26, 0-150 in 26/27), limiting power.

## Handoff, next ideas
1. Re-test OD3/TI3 forward in 60 days from the flag table. 2. Leg-level model with hre as offset only for flagged legs, not slip re-ranking. 3. Capture close snapshots in 26/27 to enable LM tests. 4. Pool-widening (RK5+) so flagged legs reach slips. 5. Power calc before any new rule: need >=100 flagged pool legs per season.
