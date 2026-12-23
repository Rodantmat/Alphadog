# X2 LEAKAGE AUDIT: model columns used in slip backtests (2026-12-23, research only)

Extends `SEASON_BAR_P5_LEAKAGE.md`. Script `nba/audit_x2_leak.py`, rows in `nba_research.x2_leak_lines`. Nothing else was created or changed.
"Rebuilt" = game_date <= 2026-12-16 (rows built 12-16/17, after the games). "Live" = `legs_graded_live`, 12-17..12-21, not voided.

## 1. Bottom line
1. No post-game result was found reaching the fitted coefficients. No proof of zero leakage: the live sample is 5 days and not every input was traced line by line.
2. `hit_rate_est` in the rebuild is NOT the formula that ran live on 12-17..22. Live ran the legacy formula; the rebuild used layer D/F.
3. Underdog price-ranked results are badly inflated: discounted lines that existed only at close were priced at the default 1.7857.
4. Underdog 2024-25 has no multipliers in the archive, so price-based ROI there cannot be determined.

## 2. Verdict per column and app
| Column | PrizePicks | Underdog | Sleeper | Fliff | Betr |
|---|---|---|---|---|---|
| hit_prob, score_certified | no outcome leakage found; matches live within noise | contaminated through leg set (close-only lines) | no outcome leakage found; matches live | same as Sleeper | not audited |
| hit_rate_est, hit_rate_d | formula match not tested (live hit_rate_d is NULL, so legacy inferred) | wrong formula AND leg/price defect | wrong formula | wrong formula | not audited |
| roi, roi_floor, EV (est x mult) | inherits the estimate formula; goblin/demon prices modelled | CONTAMINATED, large | inherits the estimate formula | inherits the estimate formula | not audited |
| score_roi | hand score in live, fitted score in replay | CONTAMINATED, large (price) | differs from live | differs from live | not audited |
| mult (line price) | window match not measurable (no stored price) | defective default on close-only legs; 2024-25 not determinable | 99.97% equals window price | 99.58% equals window price | not audited |

## 3. Code path of the 12-16 build
Chain: baseline ladder -> cmap3 weekly map -> PL1 prop layer + rc1 + LL layers -> final_hp -> board_scored -> `replay_board_roi.mjs` (replays `board.js` roiSnapshot) -> board_roi -> legs_graded. Store swapped into production by `switch_formula_v2.py` on 12-16.

| Input | Read | As-of? |
|---|---|---|
| Game logs in baseline | `baseline/build_baseline_ladder.py` line 100 `GAME_DATE < ASOF` | yes |
| Rolling rates in mix layer | `baseline_mix_layer.py`, shifted one game | yes |
| Mix coefficients | `research_bm_build.py`: trains on months before the applied month | yes (sweet-spot configs picked on all seasons) |
| LL / bin / tier / player layers | `research_ll_build.py`, `_bl_`, `_bt_`, `_pr_`, `_bf_`: month m from months < m | yes (frozen tier cuts use the whole window, features only) |
| rc1 recal | `recal_fit_v1.mjs`: month delta assigned before that month is added | yes |
| cmap3 | weekly maps; repo audit 12-01 T2 12/12 pass | yes (audit not re-run) |
| roi_coef, roi_f_map, score coefficients | weekly, `tr = gd < Monday` | yes |
| PL1 constants (`prop_layer_v1.py` ~27-63) | hard-coded; several chosen on 2026-27 data through 12-05..12-13 | NO: design hindsight inside the audit window |
| Layer D/F form, prop lists, temperatures | chosen on data through about 12-04..12-13 | NO: design hindsight |
| Injury report | baseline 09:00 ET; availability delta cut 13:15 PT | mostly; early tips may see a post-tip report (not quantified) |
| Roster for past dates | reconstructed (AS20) | not verifiable |
| Lines and prices | `score_board_legs.py` ~160-200 keeps window AND close rows; replay price cap (`replay_board_roi.mjs`) is off for back seasons and excludes later-fetched close prices | NO |
| Same-game or later outcomes in fitted tables | none found | - |

Close-snapshot lines and design hindsight are the two ways later information enters.

## 4. The formula difference
Legacy formula (`_mf_study_fs` buckets by side, interpolated, then blend toward 0.88 x breakeven with weight min(.85, .4+.5*|ln(be/.56)|)), recomputed on 12-12, 12-13 and 12-18..21 (Fliff, Sleeper, Underdog):

| Set | exact match to stored hit_rate_est |
|---|---|
| live (Fliff 10,067 / Sleeper 17,645 / UD 10,973 legs) | 100.00% each |
| rebuilt | 0.00-0.02% (mean abs diff .029-.032) |

Cause (from git history): deployed worker v1.6.10 (12-02) predates layer D (12-04); next version 12-22 18:34 -05:00. From the next afternoon build the live estimate should change to layer D without F. That was inferred, not checked against deployed code; CHECK IT before trusting any threshold.

Share of legs with estimate >= .60 (rebuilt stored / legacy on the same legs): Fliff 10.67 / 4.43, Sleeper 15.95 / 12.75, UD 14.21 / 11.94.

**Fliff 10% vs 1%:** (a) `final_legs_refresh.py` grades only main props; the ungraded Fliff live legs (2,106) are 21.4% >= .60, so the live BOARD is 5.03%, graded live 1.10%; (b) the remaining 9.75% vs 5.03% is the formula. Multiplier mix is nearly identical.

**No look-ahead advantage in probabilities:** on 65,424 identical legs 11-24..29, original pre-tip values vs rebuild: multipliers identical; rebuilt correlations with won are not better beyond noise (UD hit_prob -.014 [-.031,-.001], UD score_certified +.008 [.001,.016], Fliff score_roi -.016 [-.035,-.002]). The rebuilt top end states much higher estimates.

## 5. Statistics
### 5a. Correlation with won inside multiplier buckets (rebuilt 11-09..12-16 / same, window-only / live)
| app, column | rebuilt | window-only | live |
|---|---|---|---|
| UD hit_rate_est | .188 [.165,.208] | .098 [.085,.113] | .013 [-.057,.077] |
| UD hit_prob | .183 | .085 | .017 |
| UD roi | .186 | .095 | .013 |
| UD score_roi | .130 | .052 | .017 |
| PP hit_rate_est | .042 | .042 | .042 |
| Sleeper hit_rate_est | .023 | .022 | .018 |
| Fliff hit_rate_est | .021 | .020 | .017 |

UD calibration slope (hit_rate_est): 1.00 / .78 / .24. UD window-only still contains 3,861 default-priced lower_payout legs, so its remaining gap to live is not clean evidence of anything else.

### 5b. Top N per day, flat ROI % (rebuilt / window-only / live)
| rank | PP | UD | Sleeper | Fliff |
|---|---|---|---|---|
| hit_rate_est top10 | -14.1/-13.3/-5.7 | -0.9/-8.2/-8.4 | -8.5/-9.0/-11.4 | +0.3/+0.0/+3.6 |
| hit_rate_est top50 | -11.1/-11.2/-8.3 | -10.4/-15.5/-13.4 | -10.9/-11.5/-8.1 | -1.4/-1.9/-0.9 |
| roi top10 | -8.3/-10.7/-13.5 | +23.2/-0.1/+0.1 | -1.9/-6.3/-22.9 | +3.6/+4.3/-9.0 |
| roi top50 | -9.5/-9.7/+4.7 | +13.3/-9.1/-21.7 | -4.3/-5.7/-16.5 | -1.2/-1.8/-14.4 |
| score_roi top50 | (-9..0 all) | +13.1/-11.2/-18.0 | (live -9..-18) | (live -9..-18) |

Top 20 and other columns are in `x2_leak_lines` sec='TOP'. Five live days: intervals are wide.

### 5c. Underdog price defect
- Rebuilt 11-09..12-16: close-only legs are 12.2% of legs but 77.1% of EV>=1 legs (2,020); 1,998 carry 1.7857. EV>=1 ROI +27.5% stored vs -3.5% on window legs.
- 11-18/21/24/27 lower_payout default, close-only, EV>=1 (n=396): hit .755; stored ROI +34.8%; at the real close price (1.196) -13.2%.
- Share of EV>=1 legs at default, with ROI default vs priced: 2026-10 55% (+51 vs -23); 11: 80% (+30 vs -12); 12: 68% (+21 vs -8).
- 2024-10..2025-05: every non-regular UD leg is default-priced. 2025-06..2026-06: none.
- Close-only shares, 2026 window: PP .4%, UD 12.2%, SL 7.8%, FL 9.9%. 2025-26 sample: PP 21.8%, UD 17.9%. 2024-25 sample: PP 11.9%, UD 24.0%. Those lines were not playable at bet time.

## 6. Previously reported "passing" families
| Family | Status |
|---|---|
| P3 Underdog 2-pick sets | INVALIDATED (P4) |
| Stored-score UD wired sets (FINAL_CANDIDATES UD rows: live primary, P4 book, caps, GA, vetoes) | INVALIDATED as measured; `SEASON_BAR_UD_CLEAN.md` re-graded seven on corrected prices, none clears the bar. UD2 trailing gate keeps the most (B +25). Sets not re-graded there: not determined |
| FINAL_CANDIDATES PrizePicks (Core, Keep-list) | NOT SUPPORTED for live use: stored estimate (not the live formula), modelled alternate prices, in-sample selection. No leakage shown; not re-tested |
| Sleeper / Fliff 3P and 6F stacks, derived SL/FL/BT rows (ADDENDUM70) | NOT DETERMINABLE: unconfirmed payouts; derived rows reuse UD legs (same price and close-line exposure) and the stored estimate |
| ADDENDUM72 pool sets | INVALIDATED for Underdog (lower_payout in pools) and for the proxy apps; PP set not supported (in-sample and oracle, superseded by ADDENDUM73) |
| ADDENDUM73 walk-forward figures | same inputs as 72, so the Underdog figures carry the price defect; not re-run |
| SEASON_BAR_P1 | same search as x_rerun_bands, same split below |
| SEASON_BAR_P2 | does not rank by hit_rate_est and drops defective UD alternates (its line 94). Still standing only as an in-sample/forward-test result on rebuilt legs with close-only lines; PP alternates modelled |

### x_rerun_bands, 78 PASS-SOLID rows
`research_x_rerun_season.py` reads `board_roi` (rebuilt) and relabels every Underdog 1.7857 leg as `regular` (line 797). In legs_graded 11-09..12-16 that puts 11,333 lower_payout legs beside 7,899 true regular ones, so even "regular only" UD rows are exposed.

| Group | Rows | Status |
|---|---|---|
| Underdog, any | 18 | INVALIDATED as measured (defective price/label); not re-run |
| Non-UD, rank or gate uses hit_rate_est / hit_rate_d / roi / roi_floor / score_roi | 24 (PP 15, BT 6, SL 2, FL 1) | NOT VALID FOR LIVE: formula differs from what ran; not re-run |
| Non-UD, no estimate-formula dependence | 36 (PP 18, SL 11, BT 5, FL 2) | NOT DISPROVEN by this audit, NOT CONFIRMED: chosen from over 40,000 in-sample configurations, universe includes close-only lines, PP alternates modelled, SL/FL history prices modelled; P1's strict placebo gave real/shuffled of only 1.3x-1.8x for PP, SL, FL |

Note: slips in these rows are few (about 35-65 period A, 70-115 period B).

## 7. Not determined
- Exact size of design hindsight (PL1 constants, layer D/F form, prop lists).
- Effect of injury-report timing and reconstructed rosters.
- Betr; PrizePicks formula match; DNP legs absent from graded sets.
- Whether small leakage exists below what 5 live days can detect.
- No refit of any calibration was run: the fits are already as-of by construction.

## 8. What to do before trusting a backtest
1. Restrict to the decision-window line and price (`x_bettime_legs`), for Underdog never the default multiplier.
2. Score history with the SAME estimate formula the live worker will run.
3. Re-run the 36 and 24 groups on that basis, then judge only on days logged pre-tip (from 12-17).
