# AGENT RANKING LOG ENTRY 12 (round 12, Sonnet agent)

Script: nba/research_rank_r12_sonnet_agent.py (imports research_rank_r11_agent chain). Pool table nba_research.x_rank_r12_pool, lines nba_research.x_rank_lines tags r12rk / r12agg_*. No builders, production tables or other workflows touched.
Engine: R11 rank chain, 9-cell plateau (T .54/.55/.56 x RK 3/4/5), exact void-aware settlement, ns=3, CAP=2, SHARE=1. "default" = iid 3.5% void; "PV" = settled with the status-aware per-app void probability.
HONESTY: every number below is in-sample on the 25/26 + 26/27 history except the 12-10..12-21 hold-out (HO), which is a short sign check only. Gate parameters (tr10>=.6) come from R12-ROI on the same days. All candidate families are deflated with the whole-family reality check (R7.reality_check). pv live calibration uses ~50 listed player-days per app, so it is small.

## 1. Gate x rav x mvw3b2 (task 1): they do NOT stack
UD tr10>=.6 gate (trg6) vs the veto (mvw3b2) and drop-Questionable (a08q), all on rav fill, plateau, default settlement. dROI = vs rav.

| Set | rav ref | mvw3b2 | mvw3b2&a08q | trg6 | trg6&mvw3b2 | trg6&mvw3b2&a08q |
|---|---|---|---|---|---|---|
| UD2 ROI | +14.2 | +23.1 | +24.5 | +18.6 (26/27 -0.9) | +13.0 | +14.3 |
| UD4 ROI | +15.9 | +24.8 | +26.6 | +14.8 (26/27 -11.6) | n/a (dROI vs rav -10.1 for trg6&mvw3b2) | n/a (-9.6 for trg6&a08q) |

Note: rav|a08q alone is UD4 +20.0 (26/27 +30.9). trg6 fails the both-season rule on UD2 (26/27 -0.9) and on UD4.
Stack decomposition (R12STACK, fill rav): UD2 trg6 +4.4, mvw3b2 +8.9, both -1.3 (additive +13.3, stack ratio -0.09); marginal of mvw3b2 on top of trg6 -5.9 [-14.0,+2.0]. UD4: trg6 -1.2, mvw3b2 +8.8, both -10.1. mvw3b2 with a08q: stack ratio .83-.91, a08q adds +1.4 / +2.4 (CI includes 0) on top of mvw3b2. mvw3b2 with pvv35: ratio .73-.89, adds ~0.
Conclusion: the gate and the market veto are the same effect (both cut thin-edge legs; they remove the same legs), and the gate shrinks volume (spd 2.4 -> 2.1) and has hold-out +7..+14 only because that window is 12 days. REJECT the gate for rav fill. Random size-matched placebos of the gate: rand_trg6 dROI -5.3 / -12.1 vs real +4.4 on rav (real beats placebo on UD2 only).
Hold-out (12-10..21) is NEGATIVE for the whole mvw3b2 family (-22 to -27) while the gate and tr5 are positive; this is the same warning as R11 and is a 12-day window.

## 2. Status-aware void model (task 2)
Model: monthly as-of ridge-logistic of P(no game row) on status, first-listing lateness (<12h before tip), missed previous team game, minutes tier, hours-to-tip bucket, reason class, team reliability (EB, k=20). Unlisted legs constant .011. Per-app live calibration factor applied in PV settlement.
History validation (as-of, 2025-12+; predicted vs actual DNP): Questionable n1502 .484/.448; Doubtful .970/.990; Probable .060/.062; Available .070/.079; Q late-listed .571/.539; Q early .433/.395; Q missed prev game .399/.369; Q played prev .558/.518; Q m10>=28 .437/.391; Q m10<20 .580/.533.
Live validation (12-17..12-21, player-day level): UD obs .250 vs pred .312 (factor .80); PP .216/.288 (.75); SL .192/.269 (.71); FL .192/.269 (.71). Model over-predicts by 20-30% live. Small n.
Used as veto (pvv thresholds), as EV key (K*(1-pv) = Kpv), and as fill (rav_hpv).
Results, UD2 rav fill, default settlement: pvv10 (= a08q) +16.7, pvv35 ~+17.8 (UD4), pvv55 +13.5-15.0, K|Kpv|rav_hpv +17.4 (UD2) / +18.7 (UD4), both seasons positive; dROI vs rav +2.7..+3.2, deflated -1.2. Not distinguishable from drop-Questionable (a08q). pvv adds nothing on top of mvw3b2 (marginal +0.4 [-2.3,+3.3]). PP: pvv35 adds -0.6..-1.2 on top of keepwf_def. EV key helps PP (see below) through settlement-consistent ranking: K|Kpv|base|keepwf_def PP4 +19.6 / PP5 +22.8 vs keepwf_def +16.9 / +15.4.
Leg-level residuals (won - hd on K-top5 eval legs): own-Q/D Over 25/26 +.005 (n528), 26/27 +.049 (n115); own-Q/D Under +.021 / -.029; teammate-Q Over +.001/+.004; pv>.2 any +.013/+.016. So there is no hit-rate penalty for Questionable players who play: the cost is purely void, handled by settlement not ranking.

## 3. Online research (task 4; WebSearch / Parallel only)
Findings: Questionable plays ~45-56%, Probable 86-97%, Doubtful 1-5%; listed late (<12h before tip) plays 47% vs 60% early; missed previous game plays more (65.7% vs 47.4%); a Q player who plays loses ~1.8 min (~6%), per-minute rate unchanged; high minutes tier plays more; team reporting reliability varies; status changes cluster in the last 2 hours; teammate usage gains mostly on late news; Underdog/PrizePicks void a DNP (2-pick refunds, bigger entries drop a tier). Sources include The Seam/seamfantasy (48.7%), mysports.ai (55.6%; late 47.3% vs early 59.8%), fivevsfive (44%), tipofflab (49%), swishrank (60%), koogaprops/sznlab void rules; simscore 46.9% ruled out.
Top 3 techniques tested:
| Technique | Test | Verdict |
|---|---|---|
| A. late-listing x missed-prev x minutes tier x team reliability (pv model) | pvv / Kpv / rav_hpv | calibrates well on history, over-predicts live 20-30%; ranking gain only via EV key on PP; SHADOW |
| B. Questionable minutes trim | leg-level residual won-hd | REJECT (no residual) |
| C. teammate-Q usage / stack avoidance | tmq0 veto (41% of legs), qover | tmq0 base PP5 +20.5 / holdout +43 but rav|tmq0 +15.9 with 26/27 -9.2, too broad and unstable; qover +15.5 vs rav +15.9 nothing; REJECT |

## 4. Result tables (rank-engine plateau; ROI% ; seasons; HO = 12-10..12-21; lose% = losing days; run = longest losing run (days); DD = max drawdown in units of stakes)
UD (rav = rank-average fill, base = builder replica fill). spd = slips/day.
| App/struct | Spec | spd | ROI | 25/26 | 26/27 | HO | lose% | run | DD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| UD2 | builder base | 2.40 | +5.5 | +8.3 | -1.8 | -25.7 | | | | ref |
| UD2 | rav | 2.81 | +14.2 | +13.2 | +16.9 | -10.6 | 46 | 6 | 19.3 | ref (R11 shadow) |
| UD2 | rav+mvw3b2&a08q | 2.81 | +24.5 (PV +25.6) | +28.9 | +13.1 | -21.8 | 44 | 5 | 19.3 | ADOPT-to-shadow (defl +7.7; but HO negative, so SHADOW) |
| UD2 | rav+mvw3b2 | 2.81 | +23.1 | +26.9 | +13.1 | -27.4 | 45 | 5 | 20.6 | SHADOW (R11) |
| UD2 | rav+trg6 | 2.68 | +18.6 | +24.8 | -0.9 | +7.4 | 45 | 5 | 18.4 | REJECT |
| UD2 | K\|Kpv\|rav_hpv | 2.81 | +17.4 | +19.2 | +12.8 | -6.7 | 46 | 6 | 22.5 | SHADOW (low) |
| UD4 | rav | 2.40 | +15.9 | +14.5 | +23.1 | -17.7 | 59 | 7 | 33.1 | ref |
| UD4 | rav+mvw3b2&a08q | 2.37 | +26.6 | +28.3 | +17.9 | -23.3 | 57 | 5 | 12.8 | ADOPT-to-shadow (defl +6.7, DD 12.8) |
| UD4 | rav+mvw3b2 | 2.39 | +24.8 | +27.3 | +11.8 | -26.9 | 60 | 7 | 20.5 | SHADOW |
| UD4 | rav+mvw3b2&pvv35 | 2.37 | +23.7 | +24.7 | +18.6 | -23.3 | 57 | 7 | 15.2 | SHADOW |
| UD4 | rav+trg6 | 2.12 | +14.8 | +17.7 | -11.6 | -8.2 | 60 | 6 | 24.7 | REJECT |
PP (base fill; keepwf_def = veto-clean keep-list):
| App/struct | Spec | spd | ROI | 25/26 | 26/27 | HO | lose% | run | DD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| PP5 | builder base | 2.45 | +5.2 | +4.8 | +6.3 | -12.3 | 66 | 12 | 40.9 | ref |
| PP5 | keepwf_def | 1.65 | +15.4 | +9.5 | +47.2 | -15.1 | 67 | 11 | 33.4 | SHADOW |
| PP5 | K\|Kpv\|keepwf_def (EV key) | 1.65 | +22.8 | +19.1 | +42.7 | -9.1 | 62 | 21 | 36.8 | SHADOW (defl +5.7; PV-settled +24.5 defl +7.3) |
| PP5 | base+tmq0 | 2.14 | +20.5 | +16.3 | +32.9 | +43.3 | 61 | 7 | 21.3 | REJECT (rav variant 26/27 -9.2; placebo risk) |
| PP5 | mveto3 | 2.46 | +13.7 | +9.3 | +27.0 | +28.0 | 62 | 13 | 47.3 | weak (R11) |
| PP4 | builder base | 2.76 | +1.3 | +3.0 | -3.2 | -48.0 | 63 | 12 | 46.6 | ref |
| PP4 | keepwf_def | 2.21 | +16.9 | +14.8 | +25.7 | -25.3 | 55 | 6 | 31.2 | SHADOW (defl +5.4) |
| PP4 | K\|Kpv\|keepwf_def | 2.21 | +19.6 | +19.0 | +22.1 | -18.8 | 55 | 6 | 29.7 | SHADOW (defl +8.0, best PP) |
| PP4 | keepwf_def&mveto3 | 2.21 | +18.8 | +16.4 | +28.3 | -27.3 | 57 | 11 | 27.3 | SHADOW (defl +7.2, HO neg) |
PP stack: keepwf_def and mveto3 stack ratio .63-.81, marginal of mveto3 +2.2..+2.4 (CI includes 0); pvv35 adds nothing (.92 / .88). trg6 on PP: REJECT (PP5 +2.1, PP4 -3.0 vs rav).
Mask coverage: pvv removes ~4.1% of top legs; a08q ~4.1%; qover 2.3%; trg6 keeps 30.6%; tmq0 removes 41%.

## 5. Other structures (rank-engine; keepwf_def / combos only on the specs in the S list)
UD (base, rav refs): UD3 base +1.8, rav +5.7; UD5 base -2.4, rav +2.5; UD6 base +2.3 (26/27 -49.5), rav +8.6 (26/27 -3.9). The gate/veto combo trg6&mvw3b2&a08q is negative on UD3/UD5/UD6 (+2.2/-8.5/-28.0 on rav). mvw3b2 alone and a08q alone were not run on UD3/5/6 (S list held only the combo); a gap, queue for round 13. No UD3/5/6 candidate: REJECT.
PP: PP2 base -10.4, keepwf_def +3.8 (25/26 +3.6, 26/27 +4.3, deflated +6.8, hold-out -54); PP3P base -0.4, keepwf_def +16.5 (25/26 +8.8, 26/27 +40.3, deflated +6.0); PP3F base -9.0, keepwf_def -0.3; PP6 base +28.1 (25/26 +20.8, 26/27 +53.8, holdout +30.6; n tiny, rav -23 worse), keepwf_def +18.6 (hold-out -54). keepwf_def lifts every PP structure vs base except PP6 and PP3F stays about 0. PP2/PP3P/PP3F/PP6 hold-outs are all deeply negative or based on very few slips: SHADOW PP3P only, rest REJECT.

## 6. Derived Sleeper / Fliff slip level (task 3)
Sleeper and Fliff have far fewer than 30 graded days, so slips are derived: legs chosen from the UD or PP pool, restricted to legs the app lists at the SAME line, settled on the app's own outcomes with the PP-Flex payout proxy (payouts unconfirmed) and known live voids. Only the live window exists (25/26 = nan; one season, so the "positive in both seasons" rule cannot be met).
| Source | Struct | ref base | ref rav | best candidate (all 26/27 only) |
|---|---|---|---|---|
| PP -> Sleeper | X2 | -12.9 | -13.7 | rav+keepwf_def&mveto3 +10.9 (hold -22) |
| PP -> Sleeper | X3F | -7.5 | -16.0 | rav+keepwf_def&mveto3 +12.4 |
| PP -> Sleeper | X4F | -9.2 | -14.5 | base+keepwf_def&pvv35 +20.6, +keepwf_def&mveto3 +18.5 |
| PP -> Sleeper | X5F | -7.1 | -18.1 | rav+keepwf_def&mveto3 +19.9 (CI wide) |
| PP -> Fliff | X2 | -13.3 | -12.7 | rav+keepwf_def&mveto3 +10.9 |
| PP -> Fliff | X3F | -7.2 | -14.5 | rav+keepwf_def&mveto3 +10.0 |
| PP -> Fliff | X4F | -6.8 | -14.2 | base+keepwf_def&pvv35 +19.3 |
| PP -> Fliff | X5F | +0.7 | -13.4 | base+mveto3 +18.2 |
| UD -> Sleeper | X2 / X3F / X4F / X5F | -20.9 / -20.2 / -11.6 / +11.7 | -31.4 / -24.2 / -27.4 / -18.7 | a08q/pvv35 on X5F +15.9 (hold-out -100) |
| UD -> Fliff | X2 / X3F / X4F / X5F | -14.4 / -12.4 / +4.1 / +21.1 | -15.9 / -19.3 / -7.9 / -16.4 | a08q/pvv35 X5F +20.8-21.9 (hold-out -92) |
Reading: the PP keep-list (keepwf_def) turns the derived PP->Sleeper/Fliff books from about -7..-13% to about +10..+20% in the live window, but this is one short window, CIs are wide (e.g. X4F dROI +29.7 [+2.6,+59.0] for base+keepwf_def&pvv35 is the only CI that clears 0 at 5%), payouts are the PP proxy, and hold-outs are negative. UD-derived books are negative except X5F (very few slips; hold-out -92..-100). Verdict: PP-derived keep-list on Sleeper/Fliff = SHADOW (log only, no stake decision); UD-derived = REJECT.

## 7. Next 5 ideas
1. Replay the PP keepwf_def + Kpv rows from the P3-time injury snapshot once logged (spec section), to test point-in-time pv rather than as-of reconstruction.
2. Run mvw3b2 alone and a08q alone on UD3/UD5/UD6 and PP2/PP3 (missing from this round) plus Power structures.
3. Recalibrate pv per app weekly from live voids and test whether the factor (.71-.80) is stable; add a late-news (<2h) feature when scratch timestamps are logged.
4. Test the hold-out failure of mvw3b2 on a longer window: forward-log it 30 days and compare with keepwf_def (positive hold-out on PP4).
5. Sleeper/Fliff: obtain confirmed payout tables and >=30 graded days, then replace the PP-Flex proxy and re-run X2..X5F with the keep-list.
