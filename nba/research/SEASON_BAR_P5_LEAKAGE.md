# SEASON_BAR P5: leakage trace of the 12-16/17 rebuild (checked 2026-12-23 ~06:10 UTC, read-only)

## Verdict
1. **No sign that game results dated on or after the game reached the probability chain** (code plus stored as-of columns). This is a trace, not a recompute: the future-performance leak test of NBA_HONEST_REBUILD section 8 was NOT re-run on the 12-16 store.
2. **Rebuilt values are NOT what was known before tip.** They differ materially from the values captured at the time, and the rebuilt history uses layers the live worker does not.
3. **Hindsight remains in design choices, lines and strategy selection.** Backtest ROI on rebuilt data is not an out-of-sample number.
4. **Clean pre-tip values exist only from 12-17 (5 days of hit_rate_est).** P4, CAP6, CAP10 and PP core cannot be scored on clean inputs yet. UD primary has no logged live slips to grade.

## What was rebuilt
- Back data 24/25 and 25/26: the day builder replayed date by date with the LIVE formula (BT_HONEST=0, BT_ROSTER=as20; NBA_ONE_FRAME_REBUILD section 6 supersedes the honest-recipe plan). Production swap 12-16; board_scored built_at 12-16 07-08Z, board_roi 12-16/17.
- The month-end tier and league-constant leaks of the old batch harness do not apply to a day build: build_baseline_ladder.py line 100 cuts players, teams and teams_adv to GAME_DATE < ASOF before the recipe runs.

## Input by input
| input | dated on/after the game used? | evidence | residual hindsight |
|---|---|---|---|
| Baseline training window | No | line 100 cut; TRAIN = the two earlier seasons | none found |
| LL0 baseline mix | No (monthly coefficients, game logs shift(1)) | baseline_mix_layer.py, earlier months only in the study code | which props get it was chosen on all 3 seasons |
| Ladder calibration as-of | No | ladder_calibration_asof by as_of_date | - |
| Board-centred calibration | No | n_train grows with as_of_date: 20k (2024-11-09), 97k, 190k, 343k, 566k, 755k (2026-03-15), 852k flat from 10-23 | recipe chosen on all seasons |
| cmap3 | No (weekly, labels < as_of) | calib_map_v3.py; 112 weekly sets 2024-11-04..12-21 | families and identity cells chosen on all seasons |
| LL1/2/3/5/6 layers | No (month m fitted on months < m) | research_ll/bl/bt/pr/bf_build.py | PL1 constants, LL6 temperature and the wired prop list fitted or chosen on all 3 seasons |
| ROI layer D coefficients | No (weekly Monday, legs < Monday) | research_roi_coef_build.py `tr = df[df.gd < W]`; roi.js loads max(asof) <= date; none before 12-30-2024 (p = final_hp) | layer form picked on 26/27 test results |
| Layer F map | No (earlier weeks) | research_roi_f_build.py `tr = D < W`; first map 2025-04-07 | chosen on the same data; NOT applied live |
| Score coefficients (score_roi) | No (header: earlier weeks only; loaded as-of; fit loop not audited line by line) | research_roi_score_build.py | chosen on the same data; NOT applied live |
| Certified score / confidence | No outcomes: final_hp plus confidence; confidence sets dated (C3_ASOF) | ONE_FRAME section 7 | - |
| Multipliers | No results used. **Back seasons are read uncapped** from backfilled snapshot tables; live-season replays capped at build time | replay_board_roi.mjs | picks latest row by label preference; which label wins was not verified. PrizePicks goblin/demon factors for old seasons are modelled later |
| Lines / board membership | **Yes, later than bet time (not results):** history holds window AND close rows | score_board_legs.py line 181; 2026-01-15 UD points: 104 of 372 rows exist only in the close snapshot; 7-day UD sample 25/26 21%, 26/27 7% | legs that were not offered at decision time can be selected |
| Injuries | Cut-offs 09:00 ET (baseline) and 16:15 ET (P3 delta) | build_availability_delta.py | games tipping before 16:15 ET may see a post-tip report |
| Minutes / rosters | No actual game minutes; roster = AS20 rule on past games | build_baseline_ladder.py | roster is a reconstruction |
| Graded leg set (research) | DNP legs are absent from legs_graded | 0 DNP rows | a backtest never picks a player who then sat |

## Empirical: rebuilt vs captured before tip
Captured = ui_slips_snapshot legs built before tip (displayed final_hp). Rebuilt = today's board_roi on the same leg. PrizePicks and other apps pooled; only legs that were in slips. board_roi captured live before 12-16 was overwritten, so hit_rate_est itself has no older pre-tip copy.

| captured period | legs matched (graded) | mean abs diff | same within 0.15 pt | differ > 5 pts | hit | captured mean p | rebuilt mean p | log loss captured / rebuilt / rebuilt hit_rate_est | corr with result: captured / rebuilt / est |
|---|---|---|---|---|---|---|---|---|---|
| 10-25..11-21 | 673 (654) | 7.9 pts | 2% | 57% | .514 | .640 | .570 | .7274 / .6947 / .6800 | .106 / .103 / .158 |
| 11-22..12-01 | 317 (303) | 3.9 | 4% | 27% | .508 | .566 | .542 | .6762 / .6758 / .6795 | .209 / .192 / .164 |
| 12-02..12-15 | 374 (282) | 2.1 | 9% | 11% | .606 | .551 | .559 | .6807 / .6842 / .6718 | .077 / .047 / .124 |

Reading: the rebuilt final_hp does not rank outcomes better than the captured one (no look-ahead advantage visible). The log-loss gain in the first period is calibration (the captured formula over-claimed). hit_rate_est ranks somewhat better in 2 of 3 periods on small samples (SE of each correlation about .04-.06).

Rebuilt vs live formula: live board_roi (12-18, 12-20, 12-22) has hit_rate_d NULL, meaning no layer F, and score_roi is the old hand blend. Rebuilt history (e.g. 12-15) has F applied on 100% of rows and fitted score_roi.

Top-end check, regular lines, legs with estimate >= .57 (predicted -> hit):
| app | 25/26 | 26/27 to 11-08 | 11-09..12-16 | live 12-17..21 |
|---|---|---|---|---|
| Underdog | .604 -> .528 (n 2,532) | .615 -> .588 (325) | .611 -> .537 (505) | no legs |
| PrizePicks | .592 -> .500 (194) | .589 -> .476 (82) | .586 -> .546 (99) | 4 legs |

The estimates over-claim at the top where strategies pick.

## Wired strategies
| strategy | rebuilt inputs it depends on | clean-input score |
|---|---|---|
| UD primary (UDBR/UDHR) | hit_rate_est x multiplier rank; bucket qualification on legs_graded (hit_rate_d); UDHR fill also certified score | **none**: no UDBR/UDHR slips found in final_slips 12-18..22 |
| P4 k.5 | same, via research engine on legs_graded; UD books on hold (mispriced lower_payout history) | **none** |
| CAP6 / CAP10 | same | **none** |
| PP core 4F/5F (P6L5G12) | hit_rate_est rank and qualification, regular lines (close-only rows apply; no goblin/demon prices) | **none** (no graded PP4F/5F book slips) |

Other live-logged slips, graded 12-18..12-21 (inputs captured before tip; bucket qualification still comes from rebuilt history). Per slip, 1u:
| app | set | graded slips | profit u | ROI |
|---|---|---|---|---|
| Underdog | UD2 shadow 2P | 12 | +4.09 | +34% |
| Underdog | all logged cands (incl. UD4, U4, UV1-6) | 25 | +9.09 | +36% (+12% without the single +6.2 slip) |
| PrizePicks | P2 and PP5 shadow | 14 | -3.80 | -27% |
| Sleeper | SL4, SL5 | 2 | 0.00 | 0% |
| Fliff | FL4, FL5 | 2 | 0.00 | 0% |
| Betr | BT4 | 0 (void_review) | - | - |
Four days; no conclusion either way.

The pre-tip-input alternative (no hit_rate_est at all, research_x_deep_comp2.py, SEASON_BAR_P3.md) tests different rankers, not these strategies: Underdog 0 strict passers, PrizePicks 1 with 24/25 at -51%, others 0.

## What would settle it
1. Keep an append-only copy of board_roi at each P3 (today it is upserted and was overwritten by the replay).
2. Re-run the future-performance leak test on the 12-16 final_hp.
3. Rebuild one backtest with window-only lines and multipliers, layer F and fitted score off (as live).
4. Judge the wired strategies forward from 12-17.

No production, builder or screen changes were made.
