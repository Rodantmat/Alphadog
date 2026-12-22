# FACTORS ROUND 6 - PRE-REGISTRATION (written BEFORE any round-6 result was seen)

Front: factors-and-layers. Method change: ONE per-leg probability model, tested as a layer with a small fixed rule list. No grid-fitting of layer parameters after seeing results.

## Model (fixed)
- Universe: engine legs = top-15 legs per (day, side, prop, line_type) by hit_rate_est (same universe as rounds 2-5, so the baseline reproduces). UD placeable-only (legs matching an ud_line_flags prediction_market/hide row at the same date/player/prop/line are removed BEFORE ranking; flags exist only from 2026-10-20); skip playoff days (no game-log rows).
- Target: won (exact void: voided legs are not in legs_graded). Separate regularised logistic regression per side (Over / Under), L-BFGS (numpy/scipy; no sklearn in the runner).
- BASE block (never penalised): logit(hre), log(mm), log(rank in bucket), prop-family one-hot, line_type one-hot. FACTOR block (L2, lambda=200 on summed loss, standardised columns): player trailing stat means L5/L10/L20/season vs line as z-scores (side-signed), empirical clear rates L10/L20 and gap vs hre, volatility, minutes L5/L10/L20 and trend, games played, rest, b2b, home, game total, own spread, implied team total, opponent defence/pace/rebound proxies, teammates-out minutes (as-of 21:30 UTC injury snapshots), restricted-return/ret flags, role, promo/demo, altitude, tz, density, road sequence, z20 x family interactions.
- M0 = BASE block only (recalibrated hre). M1 = BASE + FACTOR. Incremental information = logloss(M0) - logloss(M1).
- Walk-forward: refit at every month start on all legs with date < month start; pre-2025-12 and months with <6000 training legs per side fall back to hre. Test window = 2026-01..2026-12 (25/26 Jan-Jun, 26/27 Oct-Dec), identical to rounds 3-5.
- Placebo model: same pipeline but training labels permuted within strata (side, prop family, line_type, hre-bin of 20 quantiles) -> keeps hre/fam/price relations, destroys feature->outcome relations. 10 seeds. (Extra variant M1+XO, official x_online_inj teammates-out features, evaluated LL-only: its report time (05:15PM ET) is later than the P3 build.)

## Slip-level layers (exactly these, 7 per structure; nothing added after seeing results)
Structures UD: UD4x3 T.545 RK4 (3 x 4-pick Flex), UD2x3 T.54 RK5 (3 x 2-pick), UD4x3RL55 and UD2x3RL55 (T.55, regular+lower_payout). PP (own model, regular line only): PP5x6 T.54 / T.55 / T.56, RK5.
Qualification = monthly walk-forward both-season rule, key ev = p*mm (UD) or p (PP), same engine as round 4/5 (baseline must reproduce).
- R1 blend requalified w=.25 : p = .75 hre + .25 pm
- R2 blend requalified w=.5
- R3 model requalified w=1
- R4 FQ rerank by pm*mm inside baseline-qualified buckets
- R5 FQ rerank by (.5 hre + .5 pm)*mm
- R6 VETO: legs in the day's baseline-qualified pool with pm in the bottom 10% (within-day rank)
- R7 VETO: bottom 10% of (pm - hre) within the day's qualified pool (model disagreement)
Placebo for every cell: the permuted-label model, 10 seeds, same transformation. Paired day-bootstrap 90% CI (B=1000) for real delta vs baseline.

## Verdict rule (fixed)
adopt-candidate: CI low > 0 AND delta>0 in both 25/26 and 26/27 AND delta > placebo p90 AND beat >= 90% AND same layer has delta>0 on >=3 of 4 UD structures (>=2 of 3 PP). shadow: delta>0 both seasons and beat >= 80%. else reject.
Multiplicity: 28 UD cells (7 layers x 4) and 21 PP cells; with p90 placebo bar about 10% pass by chance (about 2.8 UD cells); a layer is only credible if the count of passing cells clearly exceeds that and signs agree across structures.
Info test (task 2): logloss M0 - M1 with day-bootstrap 90% CI per season, per prop family, on (a) all feature-ok legs, (b) qualified pools of UD2x3 / UD4x3; compared with the placebo-model distribution of the same quantity (overfit cost).
Playoffs (task 4): playoff-date legs have no game-log rows (no features, no team) -> dropped, model never scores them; builder rule skip playoff days + exclude postseason legs from training.
