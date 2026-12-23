# SPEC STRUCTURE R16 FORWARD TEST (frozen; patch text only, no builders or workflows changed)

Frozen on 2026-12-22 from AGENT_STRUCTURE_LOG_R16.md. Data counted from the first slip after freeze. Regular days only.

## Sets and stakes
| set | app | core unit | daily cap | status |
|---|---|---|---|---|
| T.55 primary P3L2G6 | UD | 0.300u | 1.5u | LIVE (unchanged) |
| P4 k.5 W0 P6L5G12 | UD | 0.289u | 1.5u | shadow, stake 0 |
| P5 W2 k.3 P6L5G12 | UD | 0.195u | 1.25u | shadow, stake 0 |
| N_emp<=3.0 wide P12L10G24 | UD | 0.200u | 1.25u | shadow, stake 0 |
| gated core GA Wa k.5 (tr10>=.6 as-of, >=6 prior days) | UD | 0.300u | 1.25u | shadow, stake 0 |
| gated core GA Wb k.3 | UD | 0.514u | 1.5u | shadow, stake 0 |
| PP core P6L5G12 | PP | 0.100u | 0.5u | shadow, stake 0 (optional pilot 0.1u) |
| Fliff native core | FL | 0.100u | 0 | shadow, stake 0 |
| Sleeper, Betr | - | 0 | 0 | rejected |
UD total daily stake across live sets <= 1.5u. No max-slips-per-day above 15 is staked; counts 16-30 stay shadow at stake 0.

## Pass/fail at 100/200/300 slips (ROI on 1u slips, 7-day block bootstrap; PASS = 95th pct under ROI 0; FAIL = 5th pct under deflated -8 pts)
| set | N | PASS if ROI >= | FAIL if ROI < | DD alarm | losing-day run alarm | power (defl) |
|---|---|---|---|---|---|---|
| T.55 primary | 100 | +29.4% | -19.9% | 9.2u | 8 | 14% |
| T.55 primary | 200 | +19.7% | -11.9% | 12.2u | 9 | 22% |
| T.55 primary | 300 | +17.2% | -7.1% | 14.4u | 9 | 23% |
| P4 k.5 | 100 | +30.1% | -11.5% | 7.2u | 7 | 25% |
| P4 k.5 | 200 | +21.9% | -3.3% | 9.2u | 8 | 37% |
| P4 k.5 | 300 | +16.7% | +0.5% | 10.1u | 8 | 53% |
| P5 W2 k.3 | 100 | +27.3% | -12.2% | 4.4u | 7 | 26% |
| P5 W2 k.3 | 200 | +19.4% | -3.1% | 5.6u | 8 | 42% |
| P5 W2 k.3 | 300 | +15.5% | +0.4% | 6.2u | 9 | 54% |
| N_emp<=3.0 wide | 100 | +40.9% | -28.3% | 6.2u | 8 | 15% |
| N_emp<=3.0 wide | 200 | +28.4% | -14.4% | 8.1u | 9 | 23% |
| N_emp<=3.0 wide | 300 | +24.1% | -8.0% | 9.3u | 10 | 26% |
| gated GA Wa k.5 | 100 | +43.7% | -22.5% | 8.0u | 6 | 19% |
| gated GA Wa k.5 | 200 | +31.9% | -10.9% | 10.5u | 6 | 24% |
| gated GA Wa k.5 | 300 | +26.0% | -5.9% | 12.3u | 7 | 32% |
| gated GA Wb k.3 | 100 | +27.5% | -9.6% | 11.9u | 10 | 28% |
| gated GA Wb k.3 | 200 | +20.1% | -0.6% | 15.2u | 12 | 44% |
| gated GA Wb k.3 | 300 | +16.7% | +1.9% | 17.2u | 12 | 55% |
| PP core | 100 | +42.4% | -37.4% | 2.6u | 13 | 8% |
| PP core | 200 | +28.9% | -22.0% | 3.6u | 16 | 11% |
| PP core | 300 | +23.1% | -17.2% | 4.2u | 17 | 13% |
DD alarms are in actual units at each set's core unit.
Median calendar days to reach N slips: primary 29/58/87, P4 28/55/82, P5 W2 21/42/63, wide 17/33/50, GA Wa 32/62/94, GA Wb 72/145/217, PP 27/54/81.

## Decision rules
- PASS at a checkpoint: the set is promoted one step (shadow -> pilot at 0.5 of its core unit -> full), only if ROI >= PASS tau and both calendar months with data are non-negative.
- FAIL: ROI < FAIL tau, or a DD/run alarm fires -> set dropped to stake 0 permanently.
- Between: continue to the next checkpoint. Power is low (14-55% under deflated truth), so most sets will end 'continue' at 100 and 200; only 300 is decisive for P4 and P5 (power 53-54%).
- Variance alarm: realised/predicted day variance (model C x lambda 1.2) over any trailing 30 days > 2.0 cuts the daily cap by 25%.
- Any set must also be compared with the live primary on the same days (paired block bootstrap); promote above the primary only if the paired CI lower bound > 0.
- Gate rule frozen: tr10 = mean over the last 10 earlier appearance-days of same player/prop/side, >=6 prior days, threshold .6, as-of (void days not NaN). No threshold or kappa re-tuning during the test.
- Underdog rules unchanged (no Power over 2 picks, Prediction legs not in Flex, no single-leg slips, <=1 shared player between slips). Sleeper/Fliff payouts remain unconfirmed.
