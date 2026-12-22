# AGENT STRUCTURE LOG R8 (slip structure-finder, round 8)
Engine: nba/research_structure_r8.py (sha 07392a2d..). Tables: nba_research.x_structure_r8_lines / x_structure_r8_series. Runs: r8u r8sx r8bt r8pp r8nv r8pf r8mx. Eval window Jan 1 - Dec 16 2026, 149 regular days, playoffs excluded, real voids, 1u/slip.
Pointer: this file is the R8 log; R7 = AGENT_STRUCTURE_LOG_R7.md.

## Headline
- UDB (2Px2 + 4Fx1, T.55) is the only set that is positive in both seasons and survives placebo (real +18.0 vs placebo mean -0.8, p95 +8.5, percentile 100%).
- On the PLACEABLE-only UD universe (no prediction/hidden legs) evidence exists only for 54 days (2026-10-20..12-16, 26/27 only; ud_line_flags history starts 2026-10-20). 25/26 cannot be tested.
- 6-30 slips/day at >25% ROI is NOT supported. ROI falls as slips/day rise. Best honest: ~3-6 slips/day at +15..+19%.

## Task 1: UDB on placeable universe (54 flag days, chain = UD-rule compliant, mean T.54-.56)
Flag share: regular legs 30.9% pred/hide, lower_payout 67.0%, higher_payout 39.2%. Hit rate lower_payout pred .516 vs ok .580.
| rank key | fill key | all-legs rank | placeable rank (builder v3.6) |
| r5hre (not live-reproducible) | sr | +29.9 | +26.5 |
| r5hre | rav_hand_shr | +33.4 | +22.6 |
| rankK (hd*mm, live) | sr | +23.5 | +9.0 |
| rankK | rav_hand_shr | +30.4 | +7.3 |
Placeable-rank - all-legs paired dROI: r5hre sr -3.4 (P>0 .40); r5hre rav_hand +5.3 (.68); rankK sr -11.7 (.19); rankK rav_hand -19.3 (.09).
Stats-also-placeable ("all") universe is weak: rankK ~0..+8.
Builder reality (placeable-rank UDBR, chain): 2.7-2.9 slips/day, bets every day, lose 46-50%, run 5, DD 14u (window) / 22u (149d). Full 149d ROI +15.5 (H1 +13.9 / H2 +18.7); flag window +18.7. UDHR (rav_hand fill) +21.9 (H1 +23.9/H2 +18.1) over 149d, +18.1 on window.
Honest read: rank key matters more than fill key. With the live key rankK, placeable-rank UDB is +5..+13 on 54 days, CI spans 0. rav_hand_shr helps in the all-legs universe, not reliably in the placeable one. Recommend keep builder v3.6; expect +5..+15, not +18.

## Task 2: Betr forced mix (>=1 Over), measured Betr tables, PP regular legs
Break-even iid p*: 3P .5503, 4F .5503, 5F .5425, 6F .5456, 5P .5493. Qualified PP pool T.55 RK5: 23.2 legs/day, only 1.97 Over/day (hit .524 vs Under .548); >=1 qualified Over on 137/148 days (T.57: 0.74 Over/day, 42/148 days).
Break-even Under hit given Over hit (5F, 1 Over): Over .52 -> Under .548; Over .50 -> .554; Over .56 -> .538. 6F 1 Over: .551. 3P 2 Over+1 Under needs Under .616.
Mean ROI >=1 Over: 3P +10.7, 4F +4.0, 5F +2.2, 6F +31.3, but H1 -16..-60 / H2 +20..+96 (both-halves-positive 0-22% of cells). Verdict reject/no data. Needs: Betr board history (line, side, multiplier, graded result) and real payout table incl. all-Under discount (harvester blocked by Turnstile).

## Task 3: Sleeper/Fliff break-even top multipliers (builder cell T.55 RK5 sr, own-board days, n small; UDLINE pooled = 139-144 days)
Break-even / +10% / +20% required top payout:
| structure | Sleeper own-cell | UDLINE pooled |
| 2P | 2.78/3.06/3.34 | 3.49/3.83/4.18 |
| 3P | 5.35/5.89/6.42 | 6.14/6.75/7.36 |
| 4P | 9.62/10.59/11.55 | 10.29/11.32/12.35 |
| 5P | 11.0/12.1/13.2 | 17.2/18.9/20.6 |
| 6P | 13.0/14.3/15.6 | 35.4/38.9/42.4 |
| 3F top | 3.10/3.64/4.17 | 3.71/4.32/4.93 |
| 4F top | 5.31/6.28/7.24 | 6.0/7.03/8.06 |
| 5F top | 6.00/7.10/8.20 | 8.49/10.21/11.93 |
| 6F top | 9.20/10.50/11.80 | 22.45/25.99/29.52 |
Fliff own cell: 4P 10.71/11.79/12.86; 4F 5.79/6.86/7.93; 5F 6.10/7.20/8.30; 6F 9.40/10.70/12.00.
Per-leg own multipliers on qualified legs (n~410): Sleeper mean 1.808 (p10 1.71, p90 1.93), Fliff mean 1.860 (1.77-2.00), UD same legs 1.786. 76% Unders.
Built-in ROI (3Fx3..6Fx3, own mult): Sleeper 3F +1.8, 4F +10.7, 5F +13.5, 6F +77.5 (33 slips jackpot); Fliff 3F +9.8, 4F +15.0, 5F +29.3, 6F +107.5. Public pages (Sleeper) give no payout table; owner must confirm the real table from the app. 25/26 not testable (no own-board history).

## Task 4: PP robust search (648 configs, smoothness + nested walk-forward)
Strict smoothness pass: only 5Fx3/hre/both +11.7 (min +1.0, lose 71%, DD 51u). Low-frustration weak passes: 3Px3/hre/both +9.6 (lose 59%, 2.8 spd), 4Fx3 hre both +5.9. Over-only pools (3P +32.6, 5P +66.8) are H1-negative/H2-positive: reject. Under-only no better than both. Nested walk-forward: rank-corr ~0, selection not positive (ALL roi-crit -11). Nothing beats zero robustly. Best shadow: PP5F T.57 RK5 (PP5F57 +18.3 over 118 days, H1 +24.0 / H2 +0.9, lose 64%, dd 23.5u, 1.5 spd) and PP3P57 +10.7 (H1 +13.8/H2 +2.8). PP5F T.55 +4.0 (dd 80u): reject.

## Task 5: Novel structures (marginal over UDB, chain)
- 3Fx1/2 top legs: -32..+4; best 3Fx2 RK2 T.58 +3.8 (placebo pct 80%). Reject. UD3TR = +4.2 (H2 +62.8 on 6 days only).
- 2P higher_payout Overs: +10..+15 but H1 +27..+39 / H2 -22..-30. Reject.
- Mixed O+U pairs chained after UDB: -7.6..+3.4. Independent mixed 2Px2 +27.6 (H1 +10.0/H2 +59.9) vs plain pair +20.8 (MX): mixed - plain dROI +6.7 [-14.2,+26.4] P>0 .71 on all-legs key; sign flips with ranking/fill key (rav_hand: plain +25.2 vs mixed +3.5; placeable-rank: -7.8). Placebo pct 100%. UDBX (pair + 4Fx1) mixed +22.8 vs plain +18.0 (dROI +4.7, P>0 .70), boot90 [+9.9,+36.2]. Verdict SHADOW only; not robust to key.
- Under+Under pairs -6..-16. 4F 2O+2U -17..+10. Insurance 5F/6F x1: T.55 negative; T.57 jackpot with H1/H2 flip. Reject.
- No variant adds meaningful ROI on top of UDB.

## Task 6: Portfolio (exposure caps player/leg/game, regular days, placeable-rank chain)
| portfolio | ROI | H1 | H2 | lose | run | DD | spd |
| UDBR | +15.5 | +13.9 | +18.7 | 50% | 5 | 21.9u | 2.9 |
| UDBR+UDHR nocap | +18.7 | +18.9 | +18.4 | 52% | 8 | 28.0u | 5.8 |
| +UDCR nocap | +14.0 | +13.6 | +15.1 | 57% | 10 | 47.2u | 8.2 |
| all 9 sets nocap | +11.8 | +11.6 | +12.2 | 56% | 10 | 88u | 16.3 |
| P3L2G6 UDBR+UDHR | +18.3 | +19.3 | +16.2 | 55% | 6 | 18.5u | 3.5 |
| P3L2G6 +UDCR+UD3TR | +19.5 | +19.7 | +19.0 | 56% | 6 | 16.9u | 3.6 |
| P3L2G6 +PP5F57 | +18.7 | +19.2 | +17.7 | 54% | 7 | 20.4u | 4.4 |
| P2L2G5 +PP5F57 | +20.8 | +23.3 | +15.6 | 52% | 7 | 20.4u | 4.2 |
| P3L2G6 all 9 | +17.1 | +20.3 | +10.9 | 54% | 7 | 35.4u | 6.0 |
UD tier frontier (F0 UDB +15.5 / 2.9 spd; F1 +4Fx3 +5.7 / 5.5; F2 +2Px3 +5.8 / 8.5; F3 +3.0 / 13.3; F4 +2.6 / 17.4; F5 +2.2 / 21.0): marginal tiers are ~0 or negative. More slips/day dilutes ROI.
Monte Carlo (100 days, P(final<0)): UDBR 0.3u/slip DD p95 12.2u, P(<0) 6%; UDHR 0.3u DD p95 9.3u P(<0) 2%; portfolio P3L2G6 first 3 sets 0.3u: DD p95 11.7u, P(<0) 3%, median +20.3u; hc8 (8-day haircut) P(<0) 13%. UDCR/UD3TR/PP5F/SL5/FL5 alone: P(<0) 38-45%, median ~0.
Recommended: UDBR + UDHR (+UDCR optional) under cap P3L2G6, stake 0.3-0.5u/slip, about 3.5 slips/day, ROI +18..+19 (honest deflated +8..+14). PP5F57/SL5/FL5 at 0.1-0.2u shadow only.

## Final verdict table
| app | structure | slips/day | ROI | 25/26 | 26/27 | lose days | run | max DD | verdict |
| UD | UDBR (2Px2+4Fx1 T.55) | 2.9 | +15.5 | +13.9 | +18.7 | 50% | 5 | 21.9u | ADOPT |
| UD | UDHR (rav_hand fill) | 2.9 | +21.9 | +23.9 | +18.1 | 43% | 5 | 23.3u | ADOPT (with UDBR, caps) |
| UD | UDBR+UDHR P3L2G6 | 3.5 | +18.3 | +19.3 | +16.2 | 55% | 6 | 18.5u | ADOPT |
| UD | UDCR 4Fx3 RK3 | 2.7 | +2.9 | +2.9 | +3.0 | 60% | 5 | 32.7u | REJECT |
| UD | UD3TR | 1.6 | +4.2 | +1.6 | +62.8 | 49% | 7 | 20.3u | REJECT |
| UD | mixed pair UDBX | 2.9 | +22.8 | +11.2 | +44.7 | 45% | 5 | 14.5u | SHADOW |
| PP | PP5F T.57 | 1.5 | +18.3 | +24.0 | +0.9 | 64% | 15 | 23.5u | SHADOW |
| PP | PP3P T.57 | 2.7 | +10.7 | +13.8 | +2.8 | 61% | 10 | 51.0u | SHADOW |
| PP | PP5F T.55 | 2.7 | +4.0 | +2.5 | +8.0 | 76% | 20 | 80.6u | REJECT |
| Sleeper | 5F proxy | 1.6 | +17.9 | na | +17.9 | 67% | 8 | 12.9u | SHADOW (needs real table) |
| Fliff | 5F proxy | 1.7 | +17.2 | na | +17.2 | 66% | 7 | 12.3u | SHADOW (needs real table) |
| Betr | forced-mix >=1 Over | 1.3-1.9 | n/a | flips | flips | 56-95% | - | - | REJECT (no data) |

## Handoff
- Owner must confirm real Sleeper/Fliff payout tables; compare with the break-even table above.
- ud_line_flags history will grow; re-run stage U after ~120 flag days to test placeable universe with 25/26 absent but more 26/27 days.
- Adopt rank key hd*mm (live-faithful); do not rely on r5hre.
## Next 5 ideas
1. Re-run placeable UDB when >=120 flag days exist; check whether rav_hand_shr beats sr.
2. Log own-board Sleeper/Fliff legs daily with real payout, to build a validation set.
3. Betr board harvester (bypass Turnstile or manual capture) for Over/Under mix validation.
4. Per-day confidence gating for UDB (skip days with thin qualified pool) tested walk-forward.
5. Stake sizing by pool depth (0.3u normal, 0.5u when qualified legs >= median) under caps.
