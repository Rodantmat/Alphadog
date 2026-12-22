# AGENT_RANKING_LOG_ENTRY8 (rankings/trailings researcher, round 8)

Date: 2026-12-22. Engine: `nba/research_rank_r8.py` (v6). Pre-registration (frozen before any R8 number, commit a0c8754): `nba/research/AGENT_RANKING_LOG_ENTRY8_PREREG.md`. Raw output: `nba_research.x_rank_lines` tags r8ext2, r8ext4, r8agg1, r8pl2, r8pl4, r8diag, r8bands2, r8sx2, r8rk2, r8rk4, r8agg_rk, r8pp5, r8pp4. Tables: `nba_research.x_rank_r8_pool`, `nba_research.x_rank_r8_bands`. View: `nba_research.x_rank_r8_legs` (legs_graded UNION ALL legs_graded_live, non-playoff, graded). Nothing production was touched.

Method (same as r7): daily walk-forward requalification from legs strictly before the eval day, eval 2025-12-01..2026-12-21 (183 days, postseason 04-14..06-30 skipped), void-aware exact expectation (3.5% iid voids), UD flagged legs removed before ranking, plateau of 9 cells (T .54/.55/.56 x RK 3/4/5), 1u per slip, paired 5-day block bootstrap (3000 reps), White/Hansen reality check for multiplicity (selection bias about +5 pts for 7 candidates). Hold-out H = days >= 12-10, fresh F = days >= 12-17 (slices of the same walk-forward arrays, no refit).

## Verdict (headline)

1. Task 1: NO ADOPT. Shrunk-per-season rule (R2) with the bootstrap lower-bound tilt (Kpl3) and rav_hand_shr fill is SHADOW (UD2 dROI +15.5 [+0.3,+29.4], deflated +10.6, H dROI -2.0 fails the ADOPT gate; UD4 +16.9 [+3.7,+30.9], deflated +11.1, H +6.4). Builder rule stays. Real Kpl3 beats all placebos in the rav fill.
2. Task 2: per-prop-line rank bands and trailings carry essentially no cross-season persistence beyond chance. Table written; bands listed below.
3. Task 3: derived Sleeper/Fliff/Betr lines are about break-even at proxy payouts; donor derivation does not beat unqualified ranking. Payout-scale tables below.
4. Task 4: no technique survives multiplicity (all 11 REJECT).
5. PP5/PP4: no rule is positive and robust (rav fill is worse than base). Not adopted.

All hold-outs are tiny (about 30 slips per cell); every strategy including the reference lost money in H. The hold-out is a sign gate only.

## Task 1 (UD2/UD4, extended history, plateau cell-mean ROI %)

| Set | Rule | Key | base | rav_hand_shr |
|---|---|---|---|---|
| UD2 | BLD (builder) | K | +5.6 (25/26 +8.3, 26/27 -1.4, lose 45%, DD 33.7) | +14.1 (+13.2/+16.8, lose 39%, run 4.9, DD 21.6) |
| UD2 | BLD0 | K | +11.6 | +24.5 |
| UD2 | R1 | K | +15.4 (+11.3/+24.2) | +15.2 |
| UD2 | R2 | K | +10.7 | +17.1 |
| UD2 | BLD | Kpl3 | -1.8 | +22.8 |
| UD2 | BLD0 | Kpl3 | +6.5 | +32.3 |
| UD2 | R1 | Kpl3 | +8.1 | +27.9 |
| UD2 | R2 | Kpl3 | +9.2 | +29.8 (+26.7/+36.3, lose 33%, run 4.7, DD ~26) |
| UD4 | BLD | K | +9.1 | +16.3 (+14.5/+38.1 variant, lose 59%, run 7.0, DD 36.1) |
| UD4 | BLD0 | K | +13.6 | +19.8 |
| UD4 | R1 | K | +13.6 | +15.2 |
| UD4 | R2 | K | +7.6 | +18.5 |
| UD4 | BLD | Kpl3 | +5.7 | +28.9 |
| UD4 | BLD0 | Kpl3 | +7.8 | +33.7 (lose 52%, run 6.2, DD 20.7) |
| UD4 | R1 | Kpl3 | +14.1 | +29.1 |
| UD4 | R2 | Kpl3 | +8.6 | +32.9 (+33.4/+30.1, lose 51%, run 6.0, DD 17.6) |

Reality check / pre-registered verdicts (paired dROI vs K+BLD in the same fill):
- K+R2 REJECT both fills. K+R1 base SHADOW (UD2 +9.9 [+0.7,+19.0] deflated +4.3; UD4 +5.0 [-3.3,+12.0] deflated -0.6). BLD0 variants are SHADOW/REJECT but admit 26/27-only props, so they are not owner-conformant.
- Kpl3+R2 rav: SHADOW (above). Kpl3+BLD0 rav: dROI +18.1/+17.8, deflated +13.2/+12.1, but H dROI -13.3/-0.8, REJECT. Kpl3+R1 rav: +13.7 [-0.6,+27.6] / +13.2 [-0.4,+26.8], REJECT.
- Kpl3 with the builder rule in base fill is worse than K (dROI -7.5 UD2, -3.2 UD4): qualification is starved (r8diag: eligible legs/day 8-11 for K vs 0-6 for Kpl3 in 12-10..12-21; hold-out -55%/-85% with rav fill).
- Placebos (BLD rule, rav fill): UD2 real Kpl3 +22.7 vs Kpl3pl1-3 +7.1/+8.9/+4.1, Krand +7.1/+13.7. UD4 real +29.0 vs +6.0/+14.5/+2.6, Krand +11.3/-0.5. Real beats every placebo, modest evidence of information in p_lcb.
- References on the extended history: UD2 K+BLD rav +14.2 (H -10.6, fresh -40.1); UD2 base +5.5 (H -25.7); UD4 rav +15.9 (H -17.7); UD4 base +8.5 (H -43.9).

Decision: SHADOW R2+Kpl3+rav_hand_shr (UD2 and UD4). Do not replace the builder.

## Task 2 (per prop family x side x line type, bands and trailings)

Table `nba_research.x_rank_r8_bands` (flags keep_near = both seasons >= -2% ROI with n>=30, keep_pos = both > 0). Windows t3/t5/t10/t20 and tsw (1/.25/.25/.1).
- Leg-level ROI of the K-top-5 legs is negative on both apps (UD -9.5%, PP -7.6%).
- Single-rank bands r01..r10 (n>=30 both seasons): PP 235 tested, 15 near-breakeven in both, 10 positive in both (chance 12.9 expected); UD 247 tested, 4 near-breakeven, 4 positive (chance 6.2). Across-season ROI correlation 0.153 (PP) / 0.100 (UD). No persistence beyond chance.
- PP bands positive or near-breakeven in both seasons (25/26 | 26/27): points Under r02 +11.7/+17.9; steals Under r04 +3.8/+14.0; pts_reb Under r08 +1.9/+14.6; turnovers Over r03 -0.7/+15.3; pts_reb Under r01 -0.3/+11.2; stocks Under r02 +0.9/+9.9; rebounds Over r09 +3.8/+6.5; stocks Under r07 +2.9/+7.1; pts_ast Under r06 +0.8/+7.8; steals Under r02 +6.5/+1.1; assists Under r02 +6.3/+1.1; pts_ast Under r08 +4.1/+1.1; points Under cum<=3 +2.6/+2.3.
- UD: rebounds Under r01 +0.8/+21.4; reb_ast Over r03 +4.5/+6.2; points Over r01 +4.5/+3.0; pts_reb Under r02 +0.2/+1.5.
- Trailings (UD rank<=5 AUC, 25/26|26/27): t3 .505|.564, t5 .505|.580, t10 .512|.601, t20 .520|.606, tsw .521|.608. Trailing>.7 bands ROI -8..-10 in 25/26 and about 0 in 26/27 (t10..tsw +1.7/+2.1/+1.6); trailing<=.3 very negative (-30..-50 in 26/27). Trailing bands positive in both seasons: UD 19 of 756, PP 18 of 598, mostly Under lower_payout assists/rebounds/pra.
- Walk-forward monthly band selection (rank<=5 legs, Jan-Dec 2026): UD prop x side x ltp diff -0.8 [-2.8,+1.3] (placebo -0.1); UD line bucket +1.4 [-3.3,+5.9]; PP prop x side x ltp +1.4 [-1.4,+4.0]; PP line-bucket pooled +4.0 [+0.5,+7.0] P>0 .97 (selected -3.6% vs all -7.6%, placebo +0.5 +-2.0). That PP line-bucket result is the only modest signal, and the selected ROI is still negative. "Both seasons positive" rules leave n too small to test.
- Verdict: KEEP flags are stored for the owner list, but none is a basis for a rule.

## Task 3 (derived Sleeper/Fliff/Betr, 26/27 only, proxy payout)

Proxy payouts: PP Flex (5-pick 10/ 4-pick 2.0/ 3-pick 0.4; 4-pick table 6/1.5); Betr all-or-nothing 2/3/4 picks = 3/6/10. Donor = history from PP, UD or PPUD used to qualify cells; NONE = rank by hd, no donor. ROI at payout scale 1.0 with the break-even payout scale in brackets (full 0.7..1.1 series in r8sx2 R8SXS lines).

| Target | NONE | PP | UD | PPUD |
|---|---|---|---|---|
| Sleeper SL5 | -19.9 (1.248) | +1.5 (1.016) | -6.0 (1.036) | -15.4 (1.069) |
| Sleeper SL4 | +5.8 (0.945) | -4.6 (1.049) | -1.8 (1.031) | -1.7 (1.000) |
| Fliff FL5 | +20.8 (0.828) | -2.5 (1.034) | -12.5 (1.061) | -14.3 (1.012) |
| Fliff FL4 | +18.8 (0.841) | +9.2 (0.910) | -1.2 (1.000) | +1.2 (0.984) |
| Betr BT2 | -9.8 (1.108) | -0.2 (1.002) | -12.4 (1.142) | -10.2 (1.114) |
| Betr BT3 | +7.3 (0.932) | +3.7 (0.965) | -4.3 (1.044) | +11.1 (0.900) |
| Betr BT4 | +3.8 (0.964) | -9.7 (1.107) | +4.1 (0.960) | +6.8 (0.936) |

90% CIs are +-25..40 points; Betr rows are about 50 days with 100-160 slips per cell (UD standard-odds regular legs, flag-free, since no graded Betr board exists in 26/27). Per-prop leg ROI at payout x0.7..1.1 for every prop x side (R8PROP lines) show the typical SL5 leg ROI of -35 at 0.7x to +3 at 1.1x for top legs; derived-qualified legs are best for Under points (+1.0 at 1.0x, n=145), Under rebounds, Under stocks (+6.5, n=48). Verdict: derived lines are usable as shadow rankings, none clears break-even with confidence; donor qualification does not beat unqualified ranking. Payout is unconfirmed, so the break-even scales above are the useful number (FL4/FL5 NONE would stay positive down to 0.83-0.84x of the proxy).

## Task 4 (new ranking techniques, UD2/UD4, BLD rule, 11 candidates incl. Kpl3 reference)

Candidates: hierarchical shrinkage by player (Kh_p1/3) and opponent (Kh_o1/3) random effects, minutes-conditioned hit rate (Kmc1/3), minutes trend (Kmt1/2), rest/back-to-back adjusted trailing (Krs3), pace/team-strength tilt (Kps3). All REJECT. Best raw dROI vs (K,BLD): UD2 base +3.2 (deflated -6.3); UD2 rav Kmc3 +9.6 (deflated +0.7); UD4 base Kh_o1 +7.0 (deflated -3.5); UD4 rav Kmc3 +14.6 (deflated +3.4, p5 -4.1). Leg AUC among top-5-by-K legs (25/26|26/27): hd .546|.671, K .506|.526, ps .523|.663, pmc .518|.659, prs .523|.661, mts .495|.506, player RE .497|.480, opp RE .504|.497. Player RE mean-reverts (AUC <.5 in 26/27); a sign-flipped tilt would be post-hoc and is not tested. Base-fill minutes keys lose -15..-20.

Online research: CMU capstone team15 (stat.cmu.edu/capstoneresearch/460files_s25/team15.pdf; mixed-effects with athlete/team intercepts and rest slopes, game plus/minus not props); statz.ai rest-days note (qualitative, market prices the obvious); WPI thesis (previous-4-game stats and minutes, no hierarchical Bayes); Walsh & Joshi arXiv 2303.06021 (calibration-based selection, cited in r7); arXiv 2405.10453 found, not read. None reports prop-ROI gains, consistent with our null.

## PP5/PP4 (rule on the PP board, plateau cell mean, extended history)

| Set | Rule | base ROI (25/26, 26/27, H, lose, run, DD) | rav ROI (25/26, 26/27, H) |
|---|---|---|---|
| PP5 | BLD | +4.9 (+4.7, +4.4, -12.3, 73%, 16.4, 49.4) | -0.9 (+0.0, -3.4, -43.2) |
| PP5 | BLD0 | +7.2 (+4.7, +13.2, -7.9, 73%, 16.4, 48.7) | -0.5 (+0.0, -2.0, -10.3) |
| PP5 | R1 | +5.1 (+1.6, +12.7, -12.5) | +0.4 (+2.0, -3.5, +3.9) |
| PP5 | R2 | +3.5 (+1.9, +7.4, +1.5) | +4.2 (+7.5, -4.4, -9.1) |
| PP5 | DER0 | +7.7 (+1.6, +21.1, -9.3) | +0.2 (+2.0, -4.3, +1.4) |
| PP4 | BLD | +1.2 (+3.0, -3.3, -48.0, 60%, 8.9, 48.9) | -5.5 (-2.5, -13.1, -54.7) |
| PP4 | BLD0 | +4.5 (+3.0, +8.0, -30.8) | -1.6 (-2.5, +0.4, -2.5) |
| PP4 | R1 | +3.3 (+1.5, +7.0, -35.3) | -5.7 |
| PP4 | R2 | +1.8 (-1.8, +10.1, -25.4) | -5.1 |
| PP4 | DER0 | +3.8 (+1.5, +8.8, -32.2) | -4.6 |

All PP cells have pooled CIs spanning zero (about [-13,+26]); rav_hand_shr hurts on PP, confirming r6/r7. No PP rule adopted; no multiplicity-adjusted run was done for PP because no cell is positive with a CI above zero.

## Limitations

- EXT view: live legs (after the legs_graded cut) lack hit_rate_d, so the engine falls back to hit_rate_est for them; 12-10..12-15 rows have hd.
- Hold-out is about 12 days / 30 slips per cell, and every variant lost money in it, so it can only veto.
- Task 3 is 26/27 only with proxy payouts (Sleeper/Fliff real payouts unconfirmed); Betr uses UD legs, not a Betr board.
- K-rank>40 legs get a neutral (untilted) K in mode_rk (approximation).
- A first WF placebo in the bands mode permuted within strata and was invalid (it kept the selection signal); replaced by a random-band placebo, rerun as r8bands2. First sx run crashed on non-contiguous bucket ids (fixed with `refact`). Run 51191997093 failing was another actor's research_online7.py.
- Multiplicity: 7 candidates in Task 1 (bias about +5), 11 in Task 4; other tasks are descriptive.

## Handoff: next 5 ideas

1. Keep R2+Kpl3+rav_hand_shr in shadow on UD2/UD4 and re-evaluate when 30+ more days exist (needs H dROI >= 0 in both sets).
2. Fix Kpl3 qualification starvation under the builder rule (compute qualification from K, rank by Kpl3 within qualified cells) and test that as one pre-registered candidate.
3. Try a sign-corrected player-RE tilt only as a pre-registered candidate on 27/28 data (mean reversion seen in 26/27).
4. Obtain real Sleeper/Fliff/Betr payout tables and graded boards; replace proxies; rerun Task 3 with scale 1.0.
5. PP line-bucket walk-forward selection (+4.0 [+0.5,+7.0]) deserves a pre-registered replication with a longer window.
