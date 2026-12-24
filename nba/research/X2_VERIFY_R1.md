# X2 VERIFY R1: independent attempt to break X2_FINAL_R1 (research only, 2026-12-24)

Script `nba/research_x2_verify.py` (does not import `research_x2_final.py`). Results `nba_research.x2_verify_out`, stage `all`.

## Bottom line
- No leak found that explains the bands. The final-HP fit is walk-forward and reproducible.
- **No band is confirmed for money.** All five were chosen by looking at both 2025-26 and 2026-27; there is no untouched hold-out.
- B1 (PrizePicks all-prop Under top 20) is the best lead. It comes from the board-agnostic baseline; the market price alone does not produce it. It is flat/negative in 2024-25.
- B3 (PrizePicks demon threes) rests on modelled multipliers. Treat as unconfirmed; the real-quote evidence is negative and tiny.

## 1. Leakage audit
| check | result |
|---|---|
| Refit of every monthly model vs stored params, 19 months | coefficient difference 0, HP difference 1e-16; training data ends the day before the month. PASS |
| 20 random dates rebuilt with all data from that date on removed (177,160 legs) | max HP difference 1.1e-16, anchors identical. PASS (base2 and availability tables themselves were not rebuilt) |
| Calibration maps | walk-forward (code read) |
| Injury report published after the leg's snapshot (cut=2) | 0% in 2024-25 and 2025-26. 2026-27: PP 0.77%, UD 0.67%, Betr 0.87%, Fliff 0.91% (worst about 4.7 h), Sleeper 3.9% and fliff_sb 4.0% (0.84% over 30 min). Cause: `research_x2_avail.py:94` takes one per-game median snapshot from PP/UD legs |
| Sharp price time minus app board time | 0 in 2024-26. 2026-27 median: PP +2.2 min (11% over 5 min), UD +2.2, Sleeper +4.1, fliff_sb +4.2, Betr and Fliff -7.2. Small lookahead |
| Top-N selection | `research_x2_final.py` `main()`: `E = L[L.hp_ok & L.won.notna()]` drops voids before ranking. With voids kept, effect is small except B5 2026-27 (below) |
| Multipliers | PP goblin/demon: one model version applied to all dates from 2024-10, built after the fact. UD 2024-26 regular: 1.0 placeholder, current payout table applied to all seasons |
| `phi_defaults` | uses rows before 2025-07-01 for legs with no baseline (minor, 2024-25 only) |
| Model choices | ridge lambda tuned on 2025-07..2026-09 log loss, design picked on 2025-26. Not a leak into a fit, but the evaluation seasons were used |

Log loss replicated (24-25 / 25-26 / 26-27): final HP .64527 / .59482 / .60241; market .6459 / .59629 / .60651; baseline .65405 / .60455 / .61148.

## 2. The five bands
ROI = won / break-even - 1, one leg per player per day. `[95% day bootstrap]`. Controls are ROI by 24-25 / 25-26 / 26-27.

| band (be) | season | n | legs/day | hit | ROI | market only | baseline only | random | voids kept | same-price shuffle p |
|---|---|---|---|---|---|---|---|---|---|---|
| B1 PP all U top20 (.5503) | 24-25 | 3406 | 19.5 | .545 | -1.0% [-4.3, 2.3] | -1.7 | +0.9 | -5.1 | -1.3 | .36 |
| | 25-26 | 4115 | 19.7 | .560 | +1.8% [-0.9, 4.5] | +0.1 | +2.2 | -5.9 | +1.6 | .003 |
| | 26-27 | 1220 | 20 | .588 | +6.8% [2.0, 11.3] | -1.4 | +4.6 | -6.3 | +5.5 | .003 |
| B2 PP reb U top7 (.5503) | 24-25 | 1224 | | .550 | -0.1% | +0.8 | +2.6 | -2.0 | -1.1 | .45 |
| | 25-26 | 1463 | | .572 | +4.0% [-0.4, 8.2] | +1.2 | +0.9 | -5.4 | +3.7 | .003 |
| | 26-27 | 427 | | .571 | +3.8% [-4.7, 11.9] | +4.3 | +0.4 | -5.8 | +5.1 | .050 |
| B3 PP demon 3s O top3 | 24-25 | 525 | | .341 | -18.7% [-28, -9] | -17.1 | -20.9 | -32 | -17.1 | .18 |
| | 25-26 | 627 | | .477 | +6.3% [-2.6, 15] | -1.1 | +3.0 | -36 | +5.7 | .003 |
| | 26-27 | 183 | | .503 | +10.9% [-5.6, 27] | +6.2 | +5.6 | -44 | +10.4 | .020 |
| B4 Betr all U top5 (.5503) | 25-26 | 885 | | .577 | +4.9% [-1.0, 10.9] | +2.7 | +3.9 | -5.5 | +4.0 | .010 |
| | 26-27 | 270 | | .611 | +11.1% [0.3, 21.8] | +8.4 | +7.7 | -6.4 | +8.6 | .007 |
| B5 UD all U top15 by score (.536; .498 in 26-27 mix) | 24-25 | 2619 | | .538 | +0.4% [-3.3, 4.0] | +1.3 | +0.9 | -2.1 | +0.4 | .66 |
| | 25-26 | 3133 | | .556 | +3.7% [0.6, 6.8] | +3.9 | +2.8 | -2.4 | +3.9 | .010 |
| | 26-27 | 915 | | .507 | +2.1% [-3.7, 8.4] | -5.6 | +0.0 | -10.5 | +0.7 (voids 23%) | .040 |

- "Random" is always-Under (Over for B3) at random within the band's pool.
- Against all regular Unders on the same app-days (B1 -6.4 / -6.2 / -6.1; B2 -2.7 / -5.8 / -5.5; B4 -5.8 / -6.0; B5 -3.8 / -3.5 / -10.6) the Under bands are more than the general Under tilt.
- All five beat (iii) random and (iv) the same-price shuffle in 2025-26 and 2026-27. None of B1, B2, B3, B5 beats the shuffle in 2024-25.

## 3. Payout reality
**B1 / B2, PrizePicks structures** (per-leg break-even: Power 2/3/4/5/6 = .577/.550/.562/.549/.547; Flex 3/4/5/6 = .577/.550/.543/.542).

| | B1 25-26 | B1 26-27 | B2 25-26 | B2 26-27 |
|---|---|---|---|---|
| clears | Power 3,5,6; Flex 4,5,6 | all | Power 3,4,5,6; Flex 4,5,6 | Power 3,4,5,6; Flex 4,5,6 |
| fails | Power 2,4; Flex 3 | none | Power 2; Flex 3 | Power 2; Flex 3 |
| best (6-pick Flex) | +3.3% | +8.4% | +5.5% | +5.4% |

In 2024-25, B1 clears only 5 and 6 Flex (+0.4%, +0.5%).

**B3.** Multipliers: 2024-25 525 modelled / 0 captured; 2025-26 627 / 0; 2026-27 177 modelled / 6 captured (2 days). The 6 real quotes: hit .50, ROI -6.7% (real mean multiplier 1.083 v model 1.274). Re-selecting the top 3 among quoted legs only (86 legs, 30 days): hit .302, break-even .336, ROI -11.4% [-39, +17].

**B4.** The study assumes the normal Betr table (3-pick 6x). `X2_APP_QUOTES_READ_2026-12-23` shows the normal table on all-LESS 3 and 5 picks; a reduced all-LESS table was seen in October quotes. Unresolved. Under the reduced table (2025-26 / 2026-27): 2-pick -4.3 / +1.3; 3-pick +1.9 / +7.9; 4-pick 0.0 / +5.9; 5-pick +2.9 / +8.9; 6-pick +2.6 / +8.6; 3-pick flex -2.5 / +3.2.

**B5.** Current table (24-25 / 25-26 / 26-27): 2-pick +0.7 / +4.0 / +2.3; 3-pick +0.4 / +3.7 / +2.1; 5-pick -2.0 / +1.2 / -0.4. ASSUMED older table (2-pick 3x, 3-pick 6x): 2-pick -6.8 / -3.8 / -5.3; 3-pick -2.2 / +1.0 / -0.6. The era table was not verified, and the 2024-26 regular multiplier is a placeholder, so real ROI on skewed Unders was probably lower.

## 4. Multiple testing
Re-run of the study matrix: 4,544 cells built, 1,762 with at least 40 legs in both 2025-26 and 2026-27. A "pass" = ROI above 0 and above the null mean + 1.645 sd in both seasons. 200 shuffles per null.

| null | observed passes | chance mean / p95 / max | max-T family-wise p<.05 | BH q<.05 | BH q<.10 |
|---|---|---|---|---|---|
| same-price shuffle | 46 | 0.7 / 4 / 10 | 13 | 35 | 51 |
| random in cell (weaker) | 71 | 0.7 | 48 | 67 | |

Per band, same-price null:

| band | z 25-26 / 26-27 | family-wise p | BH q | verdict |
|---|---|---|---|---|
| B1 | 4.01 / 4.61 | .005 | <.001 | survives |
| B2 | 2.95 / 1.81 | .17 | .058 | marginal |
| B3 | 2.89 / 2.31 | .035 | .016 | survives only on modelled multipliers |
| B4 | 2.15 / 2.74 | .065 | .030 | borderline |
| B5 | 2.48 / 1.64 | .28 | .094 | does not survive family-wise |

Limits: the family is this matrix only (earlier X2 searches are not counted, so corrections are too lenient); the shuffle permutes within app, so cross-app correlation is lost. B1 and B2 overlap (rebounds were 44% of B1 in 2025-26) and are not independent evidence.

## 5. Stability
ROI after removing the best 3 / best 5 days:

| band | 24-25 | 25-26 | 26-27 |
|---|---|---|---|
| B1 | -1.9 / -2.4 | +1.0 / +0.6 | +5.0 / +3.8 |
| B2 | -1.5 / -2.5 | +3.1 / +2.6 | -0.2 / -2.2 |
| B3 | -21.4 / -23.2 | +4.5 / +3.3 | +5.2 / +1.2 |
| B4 | n/a | +3.6 / +2.7 | +6.9 / +4.6 |
| B5 | -0.4 / -0.9 | +2.9 / +2.5 | -0.8 / -2.2 |

- Months (positive / total, 24-25 / 25-26 / 26-27): B1 2/7, 6/9, 3/3. B2 3/7, 6/9, 3/3. B3 1/7, 6/9, 2/3. B4 25-26 6/8, 26-27 2/3. B5 3/7, 6/9, 2/3.
- Home and away are both positive for every band in 2025-26 and 2026-27 except B5 2026-27 away (-2.4%).
- Prop mix changes sharply in 2026-27. B1: rebounds 44% -> 10%, with fantasy points 17% and FGA 13% (both negative). B4 and B5 are mostly new quarter/half/steals markets, and B5 2026-27 is largely `higher` lines. So the 2026-27 result is the same rule on different bets, not a repeat of the same bets.

## Not verified
- base2 and availability tables were not rebuilt; only their code was read.
- PP multiplier model training data; Underdog era payouts; current Betr all-LESS table.
- Slip-level correlation; whether lines were still available when a slip would be entered.
- Referee and other x2 signals are outside the final HP and were not audited.
