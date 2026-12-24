# X2 RESID R1: market-anchored residual model for the final-hp stage (research only, 2026-12-24)

Script `nba/research_x2_resid.py` (workflow `nba-research-run.yml`, env `STAGE=sample|all POP=reg|alt`). Results `nba_research.x2_resid_out` (about 6 MB; runs `reg_priced`, `reg_unpriced_ppud`, `reg_unpriced_other`, `reg_app`, `alt_priced`, `alt_unpriced`, `alt_app`; `*_sample` runs are pipeline tests, ignore them).

## Verdict
- **Regular lines with a market price: no feature group adds information beyond the price.** None passed the pre-holdout rule (day-block 95% interval above zero). The only stable gain over the raw price is a recalibration (intercept and slope, mostly the Under tilt): +3.2 / +4.4 / +4.7 (1e-4 log loss) pre / 2025-26 / 2026-27.
- **Adding every as-of feature makes the priced model worse on the hold-out** (-24 LR, -15 GBM, -19 blend against the recalibrated price, intervals below zero).
- **PrizePicks/Underdog regular lines with no market price** carry a small signal: AUC 0.52 against 0.50, about what the market itself has on priced PP/UD lines. It does not reach break-even.
- Matrix bands that hold in both seasons are reproduced by ordering on the market price (Unders). They do not beat a same-price shuffle.

## Method
- One row per (date, player, prop, line), oriented to Over. Offset = logit(de-vigged p_mkt), else logit(0.5). `fliff_sb` and yes/no long shots are excluded.
- Monthly expanding walk-forward from 2024-12; a row sees only earlier dates. Ridge LR (lambda 200) and LightGBM (15 leaves, 200 rounds) on the offset; fixed, not tuned. Recalibration on earlier out-of-sample predictions only.
- Each group alone is compared with a reference: priced = intercept + slope on the price; unpriced = prop family, line size and low-line flags (no features).
- Hold-out = 2026-10-20 to 12-22, both walk-forward and frozen (trained before 2026-10-01). Not pristine: earlier X2 work has looked at these dates.

Populations (rows / graded): priced 232,379 / 224,095; unpriced PP-or-UD 82,970 / 74,467; unpriced other apps 25,268 / 24,074; alternates priced 646,774; alternates unpriced 740,331.

## As-of audit
| input | status |
|---|---|
| form, hit rates, minutes (x2_legs, x2_signals) | strictly earlier games (certified) |
| player / prop past residual | built here from earlier dates only |
| injuries `_w` | last report before window time and first tip |
| spread, total | window (2024-26), morning (2026-27), before tip |
| book and cross-app lines | same-day window snapshots before tip; apps differ by minutes; `late_capture` legs were not removed (small risk) |
| referees 2024-26 | box-score crew: **not proven as-of**, tested alone, left out of joint models |
| old baseline_hp / final_hp | built after the fact: **not proven as-of**, tested alone, left out |

## Feature groups, priced regular lines
Log-loss change against the recalibrated price, units 1e-4 (positive = better), 95% day-block interval; AUC change in brackets. n = 164,921 pre, 44,245 hold-out.

| group | pre (2024-12..2026-09) | 2026-27 hold-out |
|---|---|---|
| a line vs own mean/median | -0.5 [-1.7, 0.7] (-.0004) | 0.6 [-0.9, 2.1] (+.0004) |
| b minutes trend / role | -1.8 [-5.2, 1.6] (-.0004) | -0.7 [-3.1, 1.7] (.0000) |
| c book disagreement, sharp-line gap | -0.3 [-1.1, 0.5] (+.0001) | -2.7 [-4.4, -1.2] (-.0014) |
| d cross-app line gap | -0.9 [-2.1, 0.2] (-.0004) | -0.6 [-2.5, 1.3] (-.0008) |
| e rest / b2b / travel | -0.8 [-3.2, 1.6] (+.0005) | -1.9 [-5.8, 2.0] (-.0015) |
| f spread / total / blowout | 1.1 [-0.7, 2.8] (+.0014) | -3.0 [-6.7, 0.3] (-.0032) |
| g opponent / pace / DvP | 0.8 [-0.5, 2.1] (+.0011) | -2.6 [-5.7, 0.4] (-.0024) |
| h teammates out / usage | -2.1 [-4.0, -0.2] (-.0016) | -1.2 [-4.4, 1.9] (-.0008) |
| i referee | -0.5 [-1.2, 0.3] (-.0007) | -0.9 [-2.7, 0.9] (-.0011) |
| j prop, app, tier, season day | -3.2 [-5.5, -1.0] (-.0028) | -2.9 [-5.7, -0.2] (-.0018) |
| k old baseline / final hp | 0.4 [-0.4, 1.2] (+.0005) | 0.5 [-1.5, 2.5] (-.0004) |
| l historical hit rate | -0.6 [-2.0, 0.7] (-.0006) | -0.2 [-2.0, 1.5] (-.0004) |

Sign-stable coefficients (90%+ of folds) exist (vacated usage -, own b2b -, minutes-up -, total +, altitude +, gap to Pinnacle line +) but give no out-of-sample gain. Pinnacle-line gap covers only 1% of priced rows. By app and prop family, scattered |z| >= 2 cells appear (for example opponent/pace on rebounds in the hold-out, +6.8, z 2.9); about as many as chance gives over that many tests. Full tables: sections `group_by_app`, `group_by_family`, `coef`.

## Feature groups, unpriced PP/UD regular lines (against prop/line base rates)
| group | pre | hold-out |
|---|---|---|
| c book / main-line gap | +4.1 [1.6, 6.5] | -1.5 [-7.1, 4.2] |
| d cross-app gap | +2.6 [0.5, 4.9] | +3.3 [-6.1, 12.8] |
| k old hp (not as-of) | +1.7 [0.6, 2.9] | -0.5 [-10.8, 9.3] |
| a b e f g h j l | none above zero | none above zero |

All as-of features together: blend +7.5 [3.5, 11.3] in 2025-26 and +10.6 [3.9, 17.4] on the hold-out against the reference. Against a flat 50%: AUC 0.524 and 0.520; hold-out log loss +9.3 [-1.9, 20.4]. Frozen versions show no gain.

## Multiple testing
60 group tests on pre-holdout data (12 groups x 5 populations). With Holm, only tests on **unpriced alternates** survive. No regular-line test survives; the best is c on unpriced PP/UD (z 3.16, p 0.0016, needed about 0.0009).

## Alternates (goblin / demon / higher / lower) - separate run
- Priced: no group survives. All-feature blend on the hold-out +0.8 [-9.4, 10.2] against the price.
- Unpriced: large gains over the ladder-position reference (hold-out AUC 0.834 to 0.839; old hp, form, hit rate, book lines). Ladder position does most of the work and the app multiplier prices it: PrizePicks picks above break-even hit 30.5 / 28.4 / 42.9% against 29.9 / 27.9 / 42.9% implied (modelled multipliers, biased low).
- Underdog priced alternates, picks above per-leg break-even: 2024-25 56.4% v 52.1 (n 4,163; multipliers derived from price), 2025-26 54.3 v 54.8 (641), 2026-27 52.0 v 47.8 (404, interval 45.6-58.4). Not held in both seasons.
- The alternate top-N matrix is not usable: a fixed 53.45 / 55.03 bar and a within-day shuffle mean nothing across ladder rungs.

## Final models against the market (regular, priced)
| model | 2025-26 | hold-out |
|---|---|---|
| recalibrated price (chosen: no survivors) | +4.4 [1.9, 6.9], AUC .5226 v .5225 | +4.7 [0.3, 8.9], .5585 v .5586 |
| all features, blend | +5.8 [2.3, 9.5], .5263 | -14.0 [-21.4, -6.8], .5538 |
| all features, LR frozen | +2.0 [-4.1, 8.6] | -9.0 [-17.8, -0.5] |

Market AUC by app (priced): PrizePicks .518 pre / .520 hold-out, Underdog .519 / .526, Betr .519 / .534, Sleeper .558, Fliff .558. The pooled hold-out AUC is higher because Sleeper and Fliff post off-centre lines that their multipliers already price.

Calibration, chosen model, hold-out deciles (predicted / hit): .391/.365, .441/.448, .463/.451, .473/.472, .481/.480, .488/.480, .496/.486, .505/.505, .521/.524, .572/.587.

## Legs rated above break-even (walk-forward, hit rate, n, per day, 95% interval)
| rule | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| UD 2-pick 53.45 | 52.8 (4,001; 23) [51.3, 54.5] | 55.2 (2,695; 13) [53.2, 57.5] | 56.1 (576; 9.6) [51.8, 59.8] |
| PP 3P/4F 55.03 | 50.8 (356; 2) [44.3, 57.0] | 59.8 (470; 2.2) [55.9, 64.3] | 57.6 (165; 2.8) [48.9, 67.3] |
| Betr 54.25 | - | 55.2 (906; 5) [51.7, 58.6] | 52.7 (3,828; 72, 6% priced) [50.4, 55.1]; priced only 55.4 (240; 4.5) [48.8, 62.6] |
| Sleeper 1/mult, priced only | - | - | 53.7 v 50.6 (67) [40, 67] |
| Fliff 1/mult, priced only | - | - | 44.7 v 46.9 (273) [39, 51] |

- These picks are essentially the recalibrated price, not features.
- **Underdog 2024-26 regular multipliers are a 1.0 placeholder** (X2_LEGS_CERT C3). Real payouts on skewed Unders were probably lower, so UD results for those seasons overstate value.
- Unpriced Sleeper/Fliff legs must never be read as 50% legs (model picks hit about 40% against 44-47 break-even).
- PrizePicks does not hold in all three seasons.

## Owner matrix (per prop and side, top 1..20 a day; PP and UD; 1,000-draw shuffles, models not refitted)
| selection | cells | above bar in 2025-26 and 2026-27 (shuffle mean / p95) | also beat shuffle p<.05 both | beat same-price shuffle both |
|---|---|---|---|---|
| chosen model, all legs | 336 | 35 (6.0 / 10) | 4 | 2 |
| chosen model, priced | 286 | 34 (5.2 / 8) | 5 | 0 |
| all-feature model, priced | 286 | 23 (5.3 / 9) | 5 | 2 |

Cells are nested across N and correlated; about 1 of the "both" cells is expected by chance. All "both" bands are **Underdog Unders**, none PrizePicks:

| band | 2024-25 hit (n) | 2025-26 | 2026-27 |
|---|---|---|---|
| PRA U top 5 | 56.3 (844) p.01 | 56.6 (1,011) p.002 | 59.3 (231) p.03 |
| Rebounds U top 5 | 54.6 (775) p.15 | 55.1 (933) p.006 | 57.1 (170) p.002 |
| Rebounds U top 7 | 53.4 (1,039) | 54.4 (1,250) p.01 | 54.8 (208) p.04 |
| Points U top 5 | 53.6 (841) | 55.6 (1,010) p.001 | 58.6 (210) p.04 |
| Points U top 7 | 53.9 (1,175) | 54.5 (1,406) p.008 | 58.3 (276) p.02 |
| Pts+Reb U top 5 (all legs) | 53.5 (845) | 55.9 (969) p.006 | 58.6 (198) p.03 |
| Rebounds U top 15 (all legs) | 53.8 (1,919) | 53.8 (2,373) p.01 | 53.7 (352) p.04 |

The same multiplier caveat applies. PRA Under top 5 is the one band above the shuffle in all three seasons; it still does not beat a same-price shuffle.

## Ceiling observed
- Priced regular PP/UD: AUC about 0.52, set by the price. Nothing tested here moves it.
- Unpriced PP/UD regular: features reach about 0.52; top decile hits about 51% (below 53.45).
- A top slice of a few legs a day reaches 55-59% through price ordering, with wide intervals in 2026-27.

## Not verified / assumed
- Break-even rates taken as given; no slip-level correlation or payout check here.
- Underdog 2024-26 multipliers, PrizePicks goblin/demon multipliers, suspect single-book prices (X2_MODEL_R1).
- As-of status of 2024-26 referee crews and of board_scored.
- Hyper-parameters were not searched; a different model class could differ slightly.
- Not tested: line movement after the window, news arriving after the window, quarter-level or play-by-play inputs, a rebuilt minutes model (only raw minutes/role features were tested).
- p-values use a normal approximation to bootstrap z. No independent replication.
