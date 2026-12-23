# AGENT STRUCTURE LOG R16 (AlphaDog NBA, Sonnet only)

Scripts: nba/research_structure_r16.py (stages VAR, GATE, PLC, FRONT), nba/research_structure_r16b.py (ELECT/SPEC). Workflow nba-research-run.yml only. No builder or other workflow touched. Tables: nba_research.x_structure_r16_lines/_cells/_series.
Runs: r16v (VAR), r16g (GATE), r16f (FRONT exposure caps), r16ft (FRONT explicit max slips/day), r16p (placebo, 31 seeds), r16b (ELECT + SPEC). Data to 2026-12-21, HO 12-10..12-21. Deflated = raw - 8 pts. All results are hindsight in-sample unless marked nested.

## 1. Day variance (R15 underestimate fixed)
Cause: R15 lumped shared-player slip pairs into the shared-games classes. Shared-player pairs have rho +0.21 (1 game) and +0.28..+0.34 (2+ games); games-only rho is about 0. Wide lists additionally need a global lambda of 1.2-1.3.

| model (wide P5 P12L10G24, LOMO pooled realised/predicted) | ratio |
|---|---|
| A global rho by games (R15) | 1.55 |
| B per type | 1.54 |
| C B + pair classes (shared player) | 1.31 |
| G C x global lambda | 1.03 |
| D C x lambda by slate-size regime | 1.04 |
| E C + common day factor | 1.06 |

- Cross-season ratio for model A: fit 25/26 -> test 26/27 1.19; fit 26/27 -> test 25/26 1.88; HO 1.87.
- Primary and P4 k.5 were already calibrated (LOMO 1.00-1.03).
- Regime lambdas (small/mid/large slate) flip across seasons (0.99/1.40/1.49 vs 1.42/0.93/1.27): regime NOT adopted, use global lambda.
- Block structure: lag-1 autocorr -0.12..-0.19 (no loss clustering); lag-7 +0.20..+0.34 in 26/27 (weekly cycle, small n). Day loss is bounded by stake, so Gaussian lower tail overstates risk; tail parity (5%) is the binding criterion.
- Vol-targeting (T 1.33u, cross-fitted by season): realised/target wide P5 1.08 (1.16 / 0.92), P4 k.5 1.05 (1.10 / 0.97); fixed stake gives 1.22/0.79 and 1.12/0.84. Mean stake 1.53u (p95 1.82u) wide, 1.09u (1.31u) P4.

SAFE core unit = min(pooled sd parity, worst-season sd parity, 5%-tail parity) vs live T.55 primary at 0.3u:

| book | spd | ROI (defl) | SAFE core unit | daily stake mean/p95/max | DD |
|---|---|---|---|---|---|
| N_emp<=2.0 | 2.8 | +25.8 (+17.8) | 0.421 | 0.93/1.26/1.26 | 7.7u |
| N_emp<=2.5 | 4.3 | +20.9 (+12.9) | 0.277 | 0.93/1.38/1.41 | 4.6u |
| N_emp<=3.0 | 6.1 | +22.8 (+14.8) | 0.200 | 0.93/1.25/1.45 | 4.4u |
| N_emp<=3.5 | 8.7 | +22.0 (+14.0) | 0.163 | 1.03/1.59/1.92 | 5.6u |
| risk R<=3.0 | 10.3 | +21.8 (+13.8) | 0.143 | 0.86/1.00/1.04 | 3.2u |
| risk R<=4.22 | 16.8 | +18.9 (+10.9) | 0.107 | 0.95/1.12/1.25 | 4.6u |
| uncapped P12L10G24 | 28.6 | +16.5 (+8.5) | 0.106 | 1.22/1.59/1.75 | 6.0u |
| P4 k.5 | 3.65 | +25.3 (+17.3) | 0.289 | 1.01/1.45/1.59 | 4.7u |
| P5 W2 k.3 | 4.8 | +24.7 (+16.7) | 0.195 | 0.78/1.05/1.44 | 3.2u |

Safe UD daily budget: mean 0.8-1.0u (up to about 1.2u at 10+ slips/day), p95 <= 1.4-1.6u, hard cap 1.5u. Live primary itself is 1.04u mean / 1.50u p95. R15 wide-book budget (1.40u) was about 13% too high.

## 2. P5 mechanism and the tr10 gate
tr10 = mean of last 10 earlier appearance-days of the same player/prop/side, >=6 prior days, gate >= .6 (R12 definition; as-of version used, R12 void look-ahead is small). 335,398 keys, 34% pass. Only 9% of P5 slips pass entirely.

Why low kappa wins: priority-source concentration.

| P5 P12L10G24 group | ROI at 1u | n |
|---|---|---|
| core (BD,HD,B57,H57) | +20.4 | 1069 |
| fill | +27.4 | 527 |
| volume (rest) | -0.3 | 2814 |
| all | +8.0 | 4410 |

| P5 P6L5G12 W2 | admitted ROI (n) | core share | excluded ROI |
|---|---|---|---|
| kappa .3 | +24.5 (741) | 74% | +3.3 |
| kappa .5 | +15.7 | 66% | +2.9 |
| kappa 1.0 | +9.4 | - | - |

The gate is NOT the mechanism: inside core, allpass +22.2 / hasfail +18.5 / nanonly +25.3; regression coefficient for allpass +0.050 [-0.139,+0.247]; shuffled-flag placebo exceeds only 34-55%.

Gated books (thr .6):

| book | eval-day ROI (defl) | 25/26 | 26/27 | all-day ROI | spd | note |
|---|---|---|---|---|---|---|
| GA Wa k.5 | +36.3 (+28.3) | +31.7 | +44.9 | +27.5 | 3.5 | HO +87.1 (n 21) |
| GA Wa k.3 | +37.8 | - | - | - | 1.95 | |
| GA Wb k.3 | +40.4 | - | - | - | 1.6 | |
| GB phi .25 Wa k.5 | +27.2 | - | - | - | 7.9 | |

Threshold surface (GA Wa k.5): thr .55 +23.7 / .60 +36.3 / .65 +45.5 eval days; all days +18.4 / +27.5 / +18.2. The all-day peak at the pre-chosen .6 looks like selection.

Nested (month walk-forward, 101 eval days: 42 in 25/26, 59 in 26/27):

| book | spd | ROI (defl) | 25/26 | 26/27 | HO | DD | drought |
|---|---|---|---|---|---|---|---|
| gated nested ROI-rule (42 configs, thr .6) | 4.49 | +30.7 (+22.7) | +25.7 | +39.2 | +70.2 (n 30) | 19.6u | 29d |
| gated nested LOWDD | 2.08 | +38.0 (+30.0) | +26.0 | +59.8 | - | 13.9u | 38d |
| R15 P4 nested (same process) | - | +23.5 (+15.5) | +24.6 | +22.0 | +68.2 | 26.7u | 26d |
| R15 P5 P6L5G12 nested LOWDD | - | +25.7 (+17.7) | +34.2 | +19.6 | +48.3 | 17.2u | 18d |

Paired: gated vs live T.55 primary +10.4 [-13.7,+34.5]; vs R15 P4 nested +7.2 [-7.1,+21.5] (P .80); vs R15 P5 LOWDD +5.0 [-17.7,+27.9]. All CIs include 0.

Placebo (r16p, 31 seeds, tr10 shuffled within month, prop, side; seed 0 real):

| metric | real | best of 30 shuffled | shuffled median | real beats |
|---|---|---|---|---|
| eval-day ROI | +36.3 | +27.4 | about +8 | 30/30 |
| nested ROI-rule | +30.7 | +26.1 | about +8 | 30/30 |
| nested LOWDD | +38.0 | +31.1 | about +9 | 30/30 |
| all-day ROI | +27.5 | +33.6 | about +8 | 29/30 |

Reading: the real gate carries information vs a random flag with the same marginal (p about 0.03), but a shuffled gate throws away the best slips, so shuffled books (about +8) sit far under the ungated P4 family (+25). The gate does not beat ungated P4 with significance (paired CI includes 0, profit per day lower: dProfit -0.37u/day for GA Wa k.5 at equal core unit). Verdict: SHADOW only. It qualifies in both seasons (25/26 +25.7, 26/27 +39.2 nested) but 26/27 gain rests on few slips (177 for LOWDD).

## 3. Max slips/day frontier on UD (explicit cap, TRUNC: first N slips by priority of the P12L10G24 list)
Results, tier W0 (flat 1/.5/.25/.1). SD-parity core unit and resulting daily stake:

| max/day | spd | ROI (defl) | 25/26 | 26/27 | HO | lose % | run | drought | DD(1u) | core unit | daily stake mean/p95 | deflated verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 | 6.0 | +22.4 (+14.4) | +24.3 | +19.0 | +41.4 | 51 | 5 | 48d | 22.0u | 0.203 | 1.16/1.22u | POS, CI+ |
| 8 | 8.0 | +21.5 (+13.5) | +22.3 | +19.9 | +44.5 | 50 | 5 | 48d | 31.7u | 0.165 | 1.17/1.32u | POS, CI+ |
| 10 | 10.0 | +20.1 (+12.1) | +20.2 | +20.0 | +48.9 | 56 | 6 | 46d | 42.7u | 0.147 | 1.19/1.47u | POS, CI+ |
| 12 | 12.0 | +19.4 (+11.4) | +19.8 | +18.4 | +42.0 | 55 | 6 | 34d | 44.6u | 0.137 | 1.21/1.50u | POS |
| 15 | 14.9 | +20.1 (+12.1) | +21.5 | +17.1 | +39.7 | 55 | 6 | 44d | 47.5u | 0.126 | 1.22/1.55u | POS, CI+ |
| 18 | 17.9 | +18.7 (+10.7) | +19.7 | +16.5 | +36.1 | 55 | 5 | 46d | 52.4u | 0.124 | 1.28/1.61u | POS |
| 20 | 19.8 | +18.4 (+10.4) | +19.4 | +16.0 | +34.5 | 57 | 6 | 37d | 50.1u | 0.122 | 1.30/1.64u | POS |
| 24 | 23.6 | +17.4 (+9.4) | +18.4 | +15.2 | +31.8 | 54 | 6 | 46d | 53.3u | 0.118 | 1.33/1.70u | POS |
| 27 | 26.4 | +16.7 (+8.7) | +17.6 | +14.6 | +31.8 | 55 | 6 | 46d | 57.1u | 0.118 | 1.36/1.73u | POS |
| 30 | 28.8 | +16.4 (+8.4) | +17.4 | +14.1 | +30.6 | 54 | 6 | 46d | 57.7u | 0.117 | 1.38/1.76u | POS |

Every tested count 6..30 is positive deflated in both seasons; the ROI falls about 0.25 pt per extra slip/day, so more slips/day only buy profit if stake is not scaled down. With stake tiers at SD parity the daily stake stays 1.16-1.38u, so profit per day is flat to falling past about 10/day.
Tiers (deflated at N6 / N15 / N30): W0 +14.4/+12.1/+8.4; W2 (core-heavy) +14.6/+11.9/+6.7; W1 +14.2/+12.7/+10.6 (best tier at 18+/day); POS (positional) +14.2/+11.3/+7.7; P4only caps itself at 10.4 spd, +13.8 constant (+CI). DD in 1u units is large past 8/day (32u at N8, 58u at N30); only stake-tiered use is acceptable.
Marginal ROI by admission position in the N30 list: 1-3 +16.9, 4-6 +31.0, 7-9 +21.3, 10-12 +1.6 (defl -6.4), 13-15 +19.8, 16-18 -1.6, 19-24 +3.0, 25-30 -7.5 (defl -15.5). Slips 25-30 are negative deflated; 10-12 and 16-24 are about zero. Economic edge sits in positions 1-9 and 13-15.
Exposure-cap family (r16f; P/L/G caps (N, .8N, 2N), 17.4-44.8 spd): every N6..N30 positive deflated; W0 +10.1..+5.8, W1 +12.0..+8.9, W2 +8.5..+3.3, POS +7.2..+5.1.

## 4. Combined all-apps election table
Stake rule: core unit = SAFE scale; daily stake caps checked 1.0/1.25/1.5/2.0/none.

| set | app | spd | ROI (defl) | 25/26 | 26/27 | HO | lose % | run | drought | DD | core unit | daily stake mean/p95/max | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T.55 primary P3L2G6 (live) | UD | 3.48 | +17.5 (+9.5) | +19.6 | +13.4 | +39.8 | 56 | 6 | 21d | 5.2u | 0.300 | 1.04/1.50/1.80u | LIVE, stake 0.3u |
| P4 k.5 W0 P6L5G12 | UD | 3.65 | +25.3 (+17.3) | +24.6 | +27.0 | +71.2 | 51 | 5 | 21d | 4.7u | 0.289 | 1.01/1.45/1.59u | SHADOW, stake 0 |
| N_emp<=3.0 wide P12L10G24 | UD | 6.09 | +22.8 (+14.8) | +26.9 | +15.2 | +50.7 | 55 | 8 | 30d | 4.4u | 0.200 | 0.93/1.25/1.45u | SHADOW, stake 0 |
| P5 W2 k.3 P6L5G12 | UD | 4.81 | +24.7 (+16.7) | +27.9 | +19.4 | +45.4 | 53 | 7 | 18d | 3.2u | 0.195 | 0.78/1.05/1.44u | SHADOW, stake 0 |
| gated core GA Wa k.5 | UD | 3.51 | +27.5 (+19.5) | +23.3 | +44.9 | +87.1 | 47 | 4 | 37d | 6.1u | 0.300 | 0.78/1.20/1.35u | SHADOW, stake 0 |
| gated + 25% ungated fill | UD | 7.95 | +21.2 (+13.2) | +19.1 | +28.6 | +65.7 | 49 | 6 | 39d | 8.9u | 0.217 | 0.88/1.39/1.63u | SHADOW, stake 0 |
| gated core GA Wb k.3 | UD | 1.66 | +26.5 (+18.5) | +18.2 | +62.2 | +39.6 | 53 | 9 | 40d | 9.3u | 0.514 | 0.79/1.03/1.41u | SHADOW, stake 0 |
| PP core P6L5G12 | PP | 4.00 | +15.3 (+7.3) | +16.0 | +13.7 | -8.6 | 63 | 8 | 67d | 3.0u | 0.100 | 0.23/0.49/0.55u | SHADOW, pilot <=0.1u optional |
| Fliff native core (proxy payout) | FL | 3.77 | +3.2 (-4.8) | n/a | +3.2 | +15.4 | 51 | 4 | 49d | 0.7u | 0.100 | 0.23/0.25/0.25u | SHADOW stake 0 |
| Sleeper native | SL | 2-3 | -24..-31 | - | - | - | - | - | - | - | 0 | 0 | REJECT |
| Betr (PP legs) | BT | 2.5-4 | +3..+5 (-5..-3) | - | - | - | - | - | - | - | 0 | 0 | REJECT |

Per-app caps: UD total 1.5u/day (cap 1.25u costs nothing: P4 +25.0, p95 1.16u; cap 1.0u lowers P4 to +20.6 and N_emp3.0 to +22.7); PP 0.5u/day; Fliff 0; Sleeper 0; Betr 0. Combined daily total mean/p95/max:

| combination | spd | ROI (defl) | 25/26 | 26/27 | HO | daily stake mean/p95/max | DD | corr to PP |
|---|---|---|---|---|---|---|---|---|
| UD primary alone | 3.48 | +17.5 | +19.6 | +13.4 | +39.8 | 1.04/1.50/1.80u | 5.2u | - |
| primary + PP 0.1u | 7.17 | +17.2 | +19.0 | +13.5 | +25.4 | 1.25/1.75/2.15u | 5.7u | +0.06 |
| P4 k.5 alone | 3.65 | +25.3 | +24.6 | +27.0 | +71.2 | 1.01/1.45/1.59u | 4.7u | - |
| P4 k.5 + PP 0.1u | 7.34 | +23.6 (+15.6) | +23.1 | +24.8 | +46.7 | 1.22/1.80/1.95u | 4.3u | +0.14 |
| N_emp3.0 + PP 0.1u | 9.78 | +21.5 (+13.5) | +24.8 | +15.0 | +31.6 | 1.14/1.48/1.60u | 4.6u | +0.18 |
| P5 W2 k.3 + PP 0.1u | 8.50 | +22.7 (+14.7) | +25.2 | +18.4 | +29.1 | 0.99/1.43/1.99u | 3.0u | +0.14 |

PP added at 0.1u dilutes ROI and hurts HO; keep PP at stake 0 unless the pilot is explicitly wanted.

## 5. Forward-test spec: see SPEC_STRUCTURE_R16_FORWARD.md.

## Limits
Hindsight kappa and config selection; nested versions are the honest numbers. Gated 26/27 edge rests on few slips. Sleeper/Fliff payouts unconfirmed. 25/26 for Fliff is not available. Block bootstrap uses 7-day blocks; weekly lag-7 autocorrelation not modelled in the SPEC.

## Next 5 ideas
1. Run the 12-day HO + live accrual of the gated core and P4 k.5 as true shadow forward data (the only unbiased test left).
2. Position-based admission: drop admission positions 10-12 and 16-30 (marginal ROI <= 3) and check a cap by position instead of by count, nested.
3. Variance model E (common day factor) plus lambda 1.2 as the live budget engine; test stake tiers by slate size without regime lambda.
4. Gate used as a stake multiplier (not a filter) on core slips, nested, to keep the P4 slip count.
5. Weekly-cycle (lag-7) check on day pnl in 26/27 with more weeks of data before any day-of-week stake tilt.
