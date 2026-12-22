# AGENT_STRUCTURE_LOG (front: slip strategy and structure) - started 2026-12-22

Engine: nba/research_structure_sweep.py (pool method of research_pool_slips.py, generalised). Results table: nba_research.x_structure_res (run s1 = stage-1 grid 5.5k cfgs, s2a = ladders, s2b = modifiers).
Every config is evaluated twice: IS = qualification on 25/26 AND 26/27 (owner rule, in-sample), OOS = qualification on 25/26 ONLY, evaluated on 26/27 days only (true out-of-sample, ~50 days, noisy).
Apps: UD = Underdog legs/UD payouts; PP = PrizePicks regular legs; SLX = Sleeper/Fliff PROXY (UD regular legs, PP table, UNCONFIRMED); BT = Betr PROXY (PP regular legs, Power 3/6/10, UNCONFIRMED). Sort: hre = hit_rate_est, v = in-bucket value (uses the same seasons' outcomes = optimistic in IS), ev = hre x MM.

## 2026-12-22 STAGE 1 - size x slips/day x T x RK x sort (5,472 cfgs x IS/OOS)
- Sizes 5/6 with 1-3 slips/day show IS ROI 50-80% but 80-95% losing days, runs 20-58d: pure variance, rejected on frustration (and sort=v inflates IS).
- Slips/day beyond ~6-8 adds nothing (pool exhausts: ns 12/18/24/30 identical to ns 8 for most cfgs); the cap-2-per-player + <=1 shared rule is the binding limit, not ns.
- UD 2-pick Power x3 is the most robust shape (lowest losing-day share). Verdict: ns 3 for 2-pick, 3-6 for 4/5-pick.
## 2026-12-22 STAGE 2a - mixed ladders x sort (1,056 cfgs)
- UD 2P x3 sort ev T.54 RK5: IS +23.5 (25/26 +17.0, 26/27 +46.4), lose 35%, run 7, dd 29u; OOS +21.9 (lose 42%, run 4, dd 24u). Baseline hre T.535 RK4: +17.8 / OOS +17.1 (lose 48%, run 7).
- UD 4F x3 ev T.54 RK3: IS +27.3 (18.1 / 61.4) lose 57% run 8 dd 21u; OOS +30.3 lose 59% run 4 dd 12u. Baseline 4F x6: IS +19.4, lose 58%, dd 31u.
- PP 5F x4 v T.53 RK3: IS +27.3 (22.8 / 43.0) lose 61% run 8 dd 38u; OOS +25.3 lose 64% run 6 dd 14u. Baseline 5F x6 hre T.54 RK5: +11.5, lose 63%, dd 52.8u.
- PP mixed 3P x3 + 5F x3 v T.53 RK3: IS +18.4 (14.9 / 30.4) lose 44% run 6 dd 37u; OOS +16.5 lose 54% run 5 dd 41u -> lowest losing-day share for PP.
- SLX (proxy) 3P x3 v T.54 RK5: IS +20.0 (12.3 / 48.8) lose 57% run 8 dd 27u; OOS +13.9. BT (proxy) 3P x12 v T.53 RK3: IS +10.3 (8.5 / 16.1) lose 43% run 5 dd 75u; OOS +11.4 lose 40% run 3; BT 3P x3 + 4P x3 v T.54 RK3: IS +10.9, lose 45%, OOS +10.5.
## 2026-12-22 STAGE 2b - min avg v, adaptive slip count, fallback tier, stake weighting (15 bases)
- None of minv / adaptive / fallback / stake weighting changes losing-day share by more than ~3 points. Best effects: UD 4F x3 ev + tertile stake: ROI 27.3 -> 35.7 (OOS 30.3 -> 30.8), lose 57 -> 60, dd 21 -> 26 (higher ROI, not lower frustration). SLX 3P x3 v + adaptive ad3 + tert stake: IS 25.8 vs 20.0 (OOS 18.6 vs 13.9).
- Fallback tier (looser T for extra slips) did not reach any top list (dilutes edge).
- Frustration is set by structure: 2-pick Power ~35-40% losing days, 3P ~55%, 4F ~57-60%, 5F ~61-64%, mixed 2P+4F 46-50%, mixed 3P+5F (PP) 44%.
## Caveats
sort=v is partly in-sample in IS (OOS column is the fair check). OOS covers ~50 days of 26/27 only. Sleeper/Fliff/Betr payouts are proxies. No cross-config overlap enforcement.
## Next 5 ideas
1. Overlap-aware cross-structure portfolio (UD 2P x3 ev + UD 4F x3 ev share <=1 player) to measure real combined losing days.
2. Walk-forward qualification refreshed weekly (rather than 25/26-only) for a fairer 26/27 test.
3. Rank-offset diversification: slip i starts from candidate offset i to cut correlated losing days.
4. Day-of-week / board-size gating (skip days with few qualified legs) using strength tertiles over more history.
5. Re-run on confirmed Sleeper/Fliff/Betr payout tables once mapped.


## 2026-12-22 ROUND 2 - leak audit, walk-forward, overlap portfolios, causal skipping, void correction (engine nba/research_structure_r2.py; table nba_research.x_structure_r2, runs r2a r2b)
Method: modes IS (full-sample both seasons, owner rule), ISw (same IS pool, only days >= 2026-01-01), WFA (strict monthly walk-forward: qualify on all days before the month, n>=60, v>=T, both seasons pooled), WFB (WFA + 26/27 prior n>=15 must also have v>=T), OOS (qualify 25/26 only, eval 26/27). WF window = 149 days (Jan-Dec 2026; 25/26 part = Jan-Jun, 26/27 = Jul-Dec). Sort keys: hre, rf (roi_floor), sr (score_roi), ev (hre x MM, pre-day), v (in-bucket value: IS = full-sample = leaky; WF = prior days only). Void model of the online agent (p=3.5% independent, slip shrinks to n-1 structure, refund <2 legs), 30 Monte Carlo paths; the online agent's non-oracle evaluator did NOT exist when this ran, so "v35" = oracle minus modelled voids. ALL numbers below are v35 unless marked v0.
### 1. Leak audit (answer: yes, sort v leaks; ev/rf/sr do not. The larger problem is IS qualification itself)
| Set | IS sort v (round-1 lead) | IS sort ev/hre | ISw (same days as WF) | WFA honest | WFB | 25/26 WFA | 26/27 WFA |
|---|---|---|---|---|---|---|---|
| UD 2P x3 T.54 RK5 | +19.0 (v) | +22.4 ev / +18.2 hre | +23.3 ev | +3.3 ev / -5.2 hre / +2.3 rf / +6.7 sr | +2.7 ev | -7.4 | +22.2 |
| UD 4F x3 T.54 RK3 | +27.6 (v) | +24.8 ev | +27.2 ev | +15.4 ev / +0.4 hre / +19.9 rf / +21.6 sr | +14.2 ev / +23.1 sr | +5.8 ev / +11.9 sr | +34.1 ev / +40.2 sr |
| PP 5F x4 T.53 RK3 | +24.9 (v) | +1.5 hre | +3.1 hre | +3.6 hre / +1.8 rf / +5.3 sr / -2.6 v | +1.5 v / -1.3 hre | -0.9 hre | +12.9 hre |
| PP 3P x3 + 5F x3 T.53 RK3 | +17.1 (v) | -8.0 hre | -3.0 hre | -3.4 hre / +1.1 sr / -3.9 v | -5.5 | -11.7 | +12.9 |
- sort v in IS adds +23 to +25 points for PP and +1 to +8 for UD vs hre/ev; in WF the same sort gives -2.6 (PP5x4) and +5.1 (UD2x3). So the round-1 PP leads (+27.3, +18.4) were leakage; PP has NO honest edge in this structure grid (WFA +1..+5%, 25/26 negative).
- ev (hre x MM) is pre-day and not leaky as a sort. The inflation in UD ISw (+23-27) vs WFA (+3-15) comes from the IS qualification, which sees the evaluated days.
- UD 2P x3 honest WF is small (+3 to +7, 25/26 negative); the OOS number (qualify 25/26 only, eval 26/27) +21 ev is a single favourable 48-day window (WFA 26/27 +22 agrees, 25/26 WFA -7).
- UD 4F x3 is the only lead that survives: WFA +15.4 ev (+19.9 rf, +21.6 sr), both halves positive, losing days 56-64%, DD 18-26u, OOS +27.
- min-n sensitivity (WFA): UD4x3 ev n30 +29.2, n60 +15.4, n120 +6.1, n200 +10.5; UD2x3 ev +19.7/+3.3/+2.9/+8.5; PP5x4 +6.4/+3.6/+0.9/-0.5; PP3P+5F -3.0/-3.4/-2.5/-3.2 -> ROI is noisy in n; strict n>=60 is the fair figure.
### 2. Overlap-aware portfolios (<=1 shared player between ANY two slips of the app/day, player cap 2 over whole app/day; WFA, v35; sort ev UD, hre PP unless noted)
| Portfolio | slips/day | ROI | 25/26 | 26/27 | losing days | longest losing run | max DD | longest no-new-high drought (days) | ISw ROI (leaky) |
|---|---|---|---|---|---|---|---|---|---|
| UD 2Px3 alone | 3.0 | +3.3 | -7.4 | +22.2 | 50% | 7.8d | 44.5u | 97 | +23.3 |
| UD 4Fx3 alone | 3.0 | +15.4 | +5.8 | +34.1 | 64% | 8.6d | 23.7u | 55 | +27.2 |
| UD 2Px3 then 4Fx3 | 5.8 | +0.3 | -4.8 | +9.9 | 58% | 7.3d | 71.2u | 103 | +15.1 |
| UD 4Fx3 then 2Px3 | 5.9 | +0.3 | -5.9 | +11.8 | 58% | 7.6d | 53.7u | 128 | +20.9 |
| UD 2Px3 then 4Fx3, sort sr | 5.8 | +11.5 | +8.2 | +17.6 | 49% | 6.4d | 29.7u | 31 | +14.2 |
| UD 4Fx3 then 2Px3, sort sr | 5.9 | +7.4 | +3.6 | +14.3 | 51% | 7.3d | 40.4u | 75 | +16.0 |
| UD ADD72 2Px3 + 4Fx6 | 8.7 | +4.7 | +4.8 | +4.6 | 53% | 6.5d | 76.0u | 87 | +15.8 |
| PP 5Fx4 | 4.0 | +3.6 | -0.9 | +12.9 | 69% | 10.5d | 55.0u | 110 | +3.1 |
| PP 3Px3 + 5Fx3 | 5.8 | -3.4 | -11.7 | +12.9 | 56% | 8.1d | 131.1u | 142 | -3.0 |
| PP 3Px3 + 5Fx3, sort sr | 5.8 | +1.1 | -10.0 | +22.9 | 53% | 6.4d | 114.6u | 138 | +13.0 |
- The overlap rule costs ROI: combining two structures drops each (UD 2P+4F ev +0.3 vs alone +3.3 / +15.4) because the second structure gets the leftover (worse) legs and a shared-player budget of 1. Two ADD72 sets cannot be added up as if independent (ADD72 combined +18.8 in-sample sum vs +4.7 true overlap-aware WF).
- Frustration is not improved by mixing in WF: losing days 49-58% (UD) and 53-56% (PP), runs 6-8d, droughts (no new equity high) 30-140 days. Longest-drought is the sharper frustration measure: UD 4Fx3 alone 55d, UD 2P+4F sr 31d (best), PP everything >100d.
- Sort sr (stored score_roi) gives the best WF UD portfolio (2P then 4F: +11.5, both halves positive, DD 29.7u, drought 31d), but sort sr was not better than ev for every single structure; treat as shadow, one evaluation window.
### 3. Board-strength day skipping and stake tiers (causal: day strength = mean of top-6 hre in the day's pool; thresholds = expanding quantiles of PRIOR days only, >=20 days of history; slip tiers = expanding tertiles of prior slips' avg ev; WFA, v35)
| Set | none | skip bottom 20% days | skip bottom 33% | skip bottom 50% | slip stake tier .5/1/1.5 | day tier | skip20 + slip tier |
|---|---|---|---|---|---|---|---|
| UD 2Px3 ev | +3.3 (lose 50, DD 44.5, 25/26 -7.4) | +16.8 (44, DD 10.1, 25/26 +7.0, 26/27 +40.7) | +13.1 (45, 15.2) | +15.6 (44, 13.1) | +4.9 | +7.1 | +20.7 (51, 14.2) |
| UD 4Fx3 ev | +15.4 (64, DD 23.7, 25/26 +5.8) | +15.9 (66, 16.5; 25/26 -0.1) | +18.0 (70, 17.9) | +21.7 (69, 15.1) | +23.0 (65, 36.6; 25/26 +6.9) | +18.2 | +34.3 (68, 23.5; 26/27 +105) |
| PP 5Fx4 hre | +3.6 | +3.6 | +3.6 | +3.7 | +5.7 | +2.9 | +5.7 |
| PP 3P+5F hre | -3.4 | -4.7 | -4.7 | -6.0 | -5.4 | -3.7 | -6.3 |
- Skipping low-strength days helps UD 2Px3 most (WFA +3.3 -> +16.8, DD 44.5 -> 10.1, drought 97 -> 15d, 25/26 flips to +7) and helps UD 4F x3 modestly; Strength measured by v (prior outcomes) instead of hre is worse (+13 -> -3), i.e. use the hre-based pre-day strength.
- Slip stake tiers raise UD 4F ROI (+15 -> +23) but also DD (23.7 -> 36.6u); the +34/+38 combined results are driven by a +105-118% 26/27 half on few days, noisy. No tier/skip helps PP. Single window, ~150 days, ROI SE ~ +/-9 pts: shadow, not adopt.
### 4. Void / non-oracle correction (online agent's model, applied to every row; v0 vs v35 identical sets)
Typical cost 1.2 to 3.5 ROI pts (UD4x3 ev WFA +17.4 -> +15.4; PP5x4 +4.0 -> +3.6; UD2x3 +3.1 -> +3.3 within MC noise); lose-day share +1-3 pts, longest run +0.5-1.2d. A real DNP-row evaluator is still needed (not found in nba/ at run time).
### Verdict table (honest = WFA, v35; in-sample = IS sort v/ev as in round 1)
| App | Structure | spd | In-sample ROI | Honest WFA ROI | 25/26 WF | 26/27 WF | Losing days | Run | DD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| UD | 4-pick Flex x3, sort ev T.54 RK3 | 3.0 | +27.3 | +15.4 | +5.8 | +34.1 | 64% | 8.6d | 23.7u | ADOPT (only lead that holds; also +19.9 rf, +21.6 sr) |
| UD | 2-pick Std x3 ev T.54 RK5 | 3.0 | +23.5 | +3.3 | -7.4 | +22.2 | 50% | 7.8d | 44.5u | SHADOW (fails 25/26 in WF) |
| UD | 2P x3 + skip bottom-20% days | 3.0 on kept days | +23.3 | +16.8 | +7.0 | +40.7 | 44% | 3.3d | 10.1u | SHADOW (best frustration profile; single window, causal) |
| UD | 2P x3 then 4F x3 sort sr, overlap-aware | 5.8 | +14.2 | +11.5 | +8.2 | +17.6 | 49% | 6.4d | 29.7u | SHADOW |
| UD | 2P+4F sort ev, overlap-aware | 5.8 | +15.1 | +0.3 | -4.8 | +9.9 | 58% | 7.3d | 71.2u | REJECT |
| PP | 5-pick Flex x4 (v T.53 RK3) | 4.0 | +27.3 (v, leaky) | +3.6 hre | -0.9 | +12.9 | 69% | 10.5d | 55u | REJECT (v leak; honest ~0) |
| PP | 3P x3 + 5F x3 | 5.8 | +18.4 (v, leaky) | -3.4 | -11.7 | +12.9 | 56% | 8.1d | 131u | REJECT |
| PP | 5-pick Flex x6 T.54 RK5 (ADD72) | 5.9 | +11.5 | +1.0 (+4.8 sr) | +1.9 | -0.8 | 65% | 10.7d | 90.5u | REJECT as edge; ADD72 PP number is in-sample |
## Next 5 ideas
1. Non-oracle evaluator with real DNP legs (join board_outcomes to legs_graded) and rerun UD 4Fx3 / UD 2Px3+skip.
2. Weekly walk-forward qualification and expanding-window stability of the UD 4F bucket list (which buckets drive it).
3. Skip-day rule with the hre strength fixed from a 1-parameter prior (e.g. top-6 mean hre >= x) validated on 25/26 -> 26/27.
4. Bootstrap CIs (day-block) for UD 4Fx3 WFA and UD 2Px3+skip.
5. UD 4F x3 plus sr sort / rf sort ensemble (rank average) walk-forward.



## 2026-12-22 ROUND 3 - honest PP/SLX hunt, skip-rule validation, bootstrap CIs, rank-average, overlap portfolios (engine nba/research_structure_r3.py; tables nba_research.x_structure_r3 + x_structure_r3_lines; runs r3a r3b r3c r3d)
Protocol: strict monthly walk-forward (WFA: qualify on all prior days, n>=nmin, v>=T), 149 eval days Jan-Dec 2026 (H1 = Jan-Jun = 25/26 part, H2 = Jul-Dec = 26/27 part), pre-day sort keys only, modelled 3.5% voids (30 MC paths, "v35") for every number below unless marked v0. WFB = WFA + 26/27 prior n>=15 and v>=T. New sort keys: blt = (.8 hre + .2 trWinW) x mm (ranking agent blend), trw, hg = hre + .05 tanh(gap20), rk:a+b = rank-average (percentile in the day's pool). CIs = day-block bootstrap (7-day blocks, 2000 resamples), they do NOT include selection effects. SLX = Sleeper/Fliff PROXY (UD regular legs, PP payout table, payouts unconfirmed; Sleeper/Fliff own boards have only 54 days, so n>=60 walk-forward on their own legs is impossible). Betr not run (no payout mapping).
### 1. PP and SLX hunt (3,456 configs: sizes 2-6 x Power/Flex x T .53/.55/.57 x RK 3/5 x ns 3/6 x nmin 60/120 x 8 sorts, WFA v0)
- PP: median ROI -1.4, 46% of configs >0, 18.8% positive in BOTH halves (coin-flip null ~25%). SLX: median -1.4, 11.6% both halves. corr(H1 ROI, H2 ROI) across configs = -0.34 (PP) / -0.11 (SLX): which config wins in one half tells nothing about the other, i.e. picking the best config is mostly selection of noise. Select-by-H1 best config (PP6P x3 T.57 sr) goes +139% -> -100% in H2.
- Structural signal that IS stable: mean ROI over all configs rises with size: PP 2P -7.5, 3P +1.7, 3F -8.7, 4P -6.4, 4F +1.2, 5P +3.3, 5F +4.7, 6P +12.6, 6F +12.2 (SLX the same pattern). That is what a thin leg edge (~56.5-57% hit vs break-even 54-55% for 3/5/6P) looks like under the payout ladder; it is also the highest-variance end (6P: 86-96% losing days, losing runs 17-50 days).
- Sort keys (mean ROI): sr +4.2 / rk:hre+sr+rf +4.2 / rk:sr+rf +4.0 / hre +1.3 / rf +1.3 / blt -0.3 / trw -0.6 / hg -2.4 on PP: the ranking agent's trailing blend does NOT help under honest WF; trw alone is worst.
- Best both-half-positive finals (WFA v35, T.55 RK5 unless noted): PP 6P x3 hre +58.1 (H1 +40 / H2 +95.5; boot90 [+3,+118]; ex-best-5-days +15.8; lose 86%, run 43d, DD 135u, drought 81d); PP 5F x3 hre +17.6 (H1 +13.5 / H2 +26.0; lose 72%, run 9, DD 31.8u, drought 79d); PP 6F x3 hre +43.0 (lose 79%, run 18, DD 89u). With sr instead of hre the same sets drop to +14.5 (6F), +14.1 (6P), +4.0 (5F): the hre-only sets are the selected tail, not an expectation. Honest expectation for PP 5-6 pick ~ the grid mean (+5 to +12%), not the selected +40-58%.
- SLX (proxy, unconfirmed payouts): 6P x6 T.55 RK3 sr +68.4 (H2 +222, jackpot-driven; boot [+6.7,+143.5]; lose 86%); 6F x6 sr +41.5 (boot [+1.8,+90.6]; lose 77%, run 10, DD 43u); 5F x3 rk:sr+rf +26.1 (H1 +28.3 / H2 +20.2, lose 65%, run 10, DD 17.2u, drought 27d); 5F x3 sr +24.1. Same selection caveat. Verdict: SHADOW only, no real stake until payouts are confirmed.
### 2. UD skip-weak-days rule: does NOT validate
- Day strength (mean top-6 hre of the day pool) is NON-STATIONARY: H1 average ~.54, H2 lower. A threshold fixed on H1 (q10..q50 = .5376-.5420) skips 78-80% of H2 days (kept 10-14 of 54); a threshold fixed on H2 (.5235-.5333) skips almost nothing in H1. The round-2 "skip bottom 20%" with an expanding quantile actually kept only 38-48 of 149 days (it skips most of H2 because later days are weaker than the accumulated history), so it is a regime/day-count filter, not a 20% skip.
- Cross-window (train quantile on one half, apply to the other, both ways, 2-fold CV), UD 2P x3: none +3.3 (ev) -> CV-skip -0.4 to +2.5 for every q and every sort; UD 4F x3: none +15.4 (ev) -> +12.3..+14.0, sr +21.6 -> +12.1..+15.3. Random-skip null on the kept days: p = 0.07-0.43 (mostly 0.1-0.3), never below 0.07, 8 test windows of 10-14 days. Reverse direction (H2 threshold -> H1) is a no-op. Bootstrap 90% CI for CV-skip 2P: [-18,+18]. Verdict: REJECT the skip rule as an edge. The round-2 +16.8 (2P) came from betting ~1/3 of days over a favourable stretch (causal-lo20: +16.7, 48 days, boot95 [-6.3,+40.2], P>0 .92).
### 3. Bootstrap CIs (WFA v35, all days, 7-day blocks)
| Set | ROI | 95% CI | P(ROI>0) |
|---|---|---|---|
| UD 4F x3 ev | +15.4 | [-1.3, +32.1] | .96 |
| UD 4F x3 sr | +21.6 | [+1.5, +42.6] | .98 |
| UD 4F x3 rk:sr+rf | +19.6 | [-3.9, +43.9] | .95 |
| UD 2P x3 ev | +3.3 | [-17.8, +24.0] | .63 |
| UD 2P x3 sr | +6.7 | [-11.2, +24.3] | .76 |
| UD 2P x3 rk:sr+rf | +5.2 | [-14.1, +23.8] | .70 |
| UD 2P x3 ev, causal lo20 (48 days) | +16.7 | [-6.3, +40.2] | .92 |
(CIs are for ONE pre-chosen config; they ignore that sorts/structures were chosen from a grid.)
### 4. Rank-average of sr and rf (and ev): adds nothing reliable
UD 4F x3: sr +21.6, rf +19.9, ev +15.4, rk:sr+rf +19.6 (DD 50.5u, worse), rk:ev+sr+rf +23.8 (DD 28.0u, boot [+6.1,+42.5]); mean over 9 sort keys +16.2, hre alone +0.4, blt +5.4. UD 2P x3: rk:sr+rf +5.2 vs sr +6.7, rf +2.3, ev +3.3. UD 5F x3: rk:sr+rf +15.2 vs sr +9.3, rf +16.5, ev +15.6. Conclusion: any payout-aware key (ev, rf, sr) beats hre by ~15-20 points on 4F/5F; the rank-average is within noise of the best single key. 3F x3 and 5F x3 are also positive (+6 / +16).
### 5. Overlap-aware portfolios (UD, 480 ladder x sort configs, WFA; <=1 shared player between any two slips, player cap 2): grid mean ROI +7.4, 88% of configs >0, 48% positive in both halves
| Portfolio (T .54; RK 2P 5, others 3) | sort | spd | ROI | H1 | H2 | losing days | run | DD | drought | boot90 / note |
|---|---|---|---|---|---|---|---|---|---|---|
| 5F x3 + 4F x3 | rk:ev+sr+rf | 5.7 | +14.9 | +11.8 | +21.4 | 56% | 5d | 23.0u | 23d | [+5.5,+25.1] P>0 1.00; WFB +14.3 |
| 4F x3 + 2P x2 | rk:ev+sr+rf | 4.9 | +14.0 | +7.9 | +25.4 | 47% | 5d | 34.9u | 52d | [+1.3,+26.0]; WFB +13.9 |
| 2P x3 + 4F x3 | sr | 5.8 | +11.5 | +8.2 | +17.6 | 49% | 6d | 29.7u | 31d | [+2.5,+20.7]; WFB +12.7 |
| 4F x3 + 2P x1 | rk:ev+sr+rf | 3.9 | +21.6 | +13.5 | +36.9 | 52% | 7d | 26.0u | 37d | [+7.1,+35.5] |
| 4F x2 + 2P x1 | rk:ev+sr+rf | 2.9 | +19.6 | +5.4 | +45.9 | 53% | 7d | 34.9u | 71d | [+0.6,+38.6] |
| 4F x3 + 5F x1 | sr | 3.9 | +17.7 | +12.4 | +28.4 | 61% | 8d | 33.3u | 66d | [+2.4,+34.1] |
| 4F x3 alone | rf | 3.0 | +19.9 | +12.5 | +34.2 | 62% | 7d | 17.9u | 24d | [+6.0,+33.7] |
- Mixing lowers losing-day share by ~10-15 points vs 4F alone (47-52% vs 56-64%) at equal-or-lower ROI; the shortest droughts come from 5F+4F (23d) and 4F alone with rf (24d). Fewest losing days overall: 2P x3 sr (44%, but ROI +6.7 CI includes 0).
- Combos with causal skip (lo20/lo33, 38-48 betting days) show 37-52% losing days, DD 7-15u, drought 5-25d and ROI +20..+68 in screen+rerun, but those are the skip artefact of section 2 plus selection among 1,440 variants: NOT honest, not recommended.
### 6. Per-app final set (honest WFA v35 unless noted; in-sample selection flagged)
| App | Set | spd | ROI | H1 / H2 | losing days | run | DD | drought | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| UD | 4F x3 (T.54 RK3), sort sr or rf or rk:ev+sr+rf (honest family mean ~+16, selected best +20..+24) | 3.0 | +20 | +12 / +34 | 56-62% | 6-7d | 18-28u | 24-64d | ADOPT (only single set with CI mostly >0) |
| UD | 2P x3 + 4F x3, sort sr | 5.8 | +11.5 (WFB +12.7) | +8 / +18 | 49% | 6d | 29.7u | 31d | ADOPT as low-frustration variant |
| UD | 4F x3 + 2P x2, sort rk:ev+sr+rf | 4.9 | +14.0 | +8 / +25 | 47% | 5d | 34.9u | 52d | SHADOW (alt) |
| UD | 5F x3 + 4F x3, sort rk:ev+sr+rf | 5.7 | +14.9 | +12 / +21 | 56% | 5d | 23.0u | 23d | SHADOW (best DD/drought) |
| UD | 2P x3 alone | 3.0 | +3.3..+6.7 | -7 / +22..+31 | 44-50% | 7d | 37-45u | 96d | REJECT as edge (CI includes 0) |
| UD | skip-weak-days rule | - | no gain | - | - | - | - | - | REJECT |
| PP | best honest: 5F x3 T.55 RK5 hre | 2.9 | +17.6 (sr +4.0) | +13.5 / +26.0 | 72% | 9d | 31.8u | 79d | SHADOW tiny stake only; expectation closer to +5 |
| PP | 6P x3 T.55 RK5 hre | 2.9 | +58 selected (grid mean 6P +12.6) | +40 / +95 | 86% | 43d | 135u | 81d | REJECT on frustration (jackpot driven) |
| SL/FL (proxy) | 5F x3 T.55 RK5 rk:sr+rf | 2.8 | +26.1 (grid mean 5F +4.9) | +28 / +20 | 65% | 10d | 17.2u | 27d | SHADOW (payouts unconfirmed) |
| Betr | not run | - | - | - | - | - | - | - | none |
- Honest ROI standard error is roughly +/-9-12 points (149 days); every winner above was chosen from a grid on the same days, so shave 5-10 points. Droughts are in betting days without a new equity high.
## Next 5 ideas (round 4)
1. Pool-level leg hit rates by structure size to confirm the 5F/6P thin-edge story directly (leg value by RK/bucket vs payout break-even), instead of via slip ROI.
2. Why is the day-strength series falling from H1 to H2? check bucket qualification drift and hre calibration (a regime, not a skip signal).
3. Confirm Sleeper/Fliff/Betr payout tables, then evaluate on their own boards as days accrue (54 days now; n>=60 per bucket needs ~2 more months).
4. Nested walk-forward for config choice (choose sort/structure on prior months only) to put an honest number on the selection step.
5. Real DNP/void evaluator (board_outcomes join) replacing the 3.5% model.



## 2026-12-22 ROUND 4 - nested walk-forward of the config-choice step, wide UD grid, PP/SLX payout-aware keys + Over/Under + prop-group pools, stake plan (engine nba/research_structure_r4.py; tables nba_research.x_structure_r3 runs r4ud/r4ud2/r4pp/r4slx + x_structure_r4_lines)
Protocol: every config = strict monthly WFA series (qualification on days before the month, n>=60; Jan-Dec 2026, 149 days; H1 = Jan-Jun, H2 = Jul-Dec), profit = mean of 8 void-MC paths (3.5% voids; "v8"). NESTED step: for each month from March on (>=45 days of history), pick config(s) by a criterion computed ONLY on days before that month (roi / tstat / minhalf / roll60; k = 1 config or equal-weight top-10), then take that month's profit. Nested window = Mar-Dec 2026 (~96 betting days; H1 part is only Mar-Jun). Comparators in the same window: mean config ROI (= random pick), best config in hindsight (IN-SAMPLE). Stake: day-block bootstrap (7d blocks, 2000) 95th pct of max drawdown at 1u/slip -> stake multiplier so DD95 <= 20u. Sleeper/Fliff own boards: still 54 days (to 2026-12-16), n>=60 walk-forward impossible -> proxy only (UD regular legs, PP payout table; UNCONFIRMED). Betr not run.
### 1. UD grid (2,182 cfgs: sizes 2P/3F/4F/5F/6F x T .53-.56 x RK 2-5 x ns 2/3/4/6 x sorts ev/sr/rf/rk:ev+sr+rf; 902 mixed ladders (pairs, 6 triples); all payout-aware keys, overlap-aware, cap 2, <=1 shared)
- Whole grid: mean ROI +7.2, median +7.1, 77% of configs > 0, 53% positive in BOTH halves, corr(H1,H2 ROI across configs) = +0.23 (round 3 PP/SLX were -0.34/-0.11). UD has a real, broad edge; config skill persists weakly.
- T is the strongest knob: singles mean ROI T.53 +3.1 / T.54 +0.8 / T.55 +9.9 / T.56 +9.4 (66/58/87/80% >0); mixed ladders T.54 +3.6 (67% >0) vs T.55 +15.0 (98% >0). The LIVE builder uses T .54 -> T .55 is the single most valuable change found (ensemble of 4 cfgs 2Px3+4Fx3: T.54 +3.1 [boot90 -5.9,+12.2], T.55 +14.8 [+6.4,+24.2]).
- Sort keys (mean ROI): sr +9.2, rk:ev+sr+rf +8.1, rf +4.6, ev +3.0. RK: 3 +9.9, 5 +7.9, 4 +3.8, 2 +2.8. ns (single): 3 +7.3, 2 +6.2, 4 +5.4, 6 +4.4 (more slips dilute).
- Family means (n=64 unless noted; singles): 4Fx3 +13.0 (94% >0), 4Fx2 +12.4, 4Fx4 +11.7, 2Px3 +11.3 (100% >0), 2Px2 +10.7, 2Px4 +10.2, 6Fx3 +9.7, 4Fx6 +9.2, 2Px6 +7.6; 3F weakest (nested-window mean cfg ROI 3Fx3 +3.8, 3Fx4 +0.8, 3Fx6 -0.6; not worth it). Mixed (n=8, T.54/.55 x RK3/5 x sr/rk): 4Fx1+2Px2 +17.1 (100% >0), 2Px1+4Fx2 +15.4, 4Fx2+2Px1 +15.1, 2Px2+4Fx1 +15.1, 6Fx1+4Fx2 +17.2 (75% >0, 6F = jackpot variance), 5Fx3+4Fx3 +11.4 (n=11), 2Px3+4Fx3 +8.0 (n=11; deployed shape, dragged by T.54), 4Fx3+2Px3 +11.2. Standard-2 and Flex 4 are the engine; 5F good at RK4-5 T.55; 3F weak; 6F positive but 70%+ losing days and 25d+ runs.
### 2. NESTED walk-forward (the honest estimate of "choose config on prior data, trade next month")
| Group | criterion | k | ROI | H1 (Mar-Jun) / H2 | lose | run | DD | drought | days | random-pick ROI same window |
|---|---|---|---|---|---|---|---|---|---|---|
| UD ALL (2,182) | tstat | 10 | +12.0 [boot90 +1.5,+22.6] | +0.1 / +25.1 | 56% | 4 | 14.0u | 31 | 96 | +6.9 |
| UD ALL | tstat | 1 | +6.9 | -4.2 / +24.2 | 63% | 10 | 32.8u | 70 | 94 | +6.9 |
| UD ALL | roi | 10 | +16.8 [-14.7,+52.2] | -16.5 / +51.3 | 65% | 6 | 25.8u | 45 | 95 | +6.9 |
| UD ALL | roi | 1 | +37.6 | -29.9 / +99.9 | 72% | 10 | 41.4u | 40 | 85 | +6.9 (picks 6Fx2 jackpot, 1.8 slips/day: noise) |
| UD mixed ladders | tstat | 10 | +11.0 [-0.0,+21.8] | +1.7 / +19.6 | 57% | 5 | 15.8u | 29 | 96 | +9.2 |
| UD mixed ladders | roi | 10 | +20.5 [-2.2,+42.1] | -5.4 / +48.7 | 59% | 8 | 15.3u | 17 | 96 | +9.2 |
| UD singles | tstat | 10 | +11.8 [-1.4,+25.8] | -3.2 / +28.1 | 54% | 4 | 24.2u | 44 | 96 | +5.3 |
| UD family 4Fx3 (choose T, RK, sort) | roi | 10 | +12.2 | +3.0 / +21.3 | 52% | 4 | 8.7u | 20 | 95 | +13.1 |
| UD family 2Px3 | roi | 10 | +13.7 | -3.3 / +27.0 | 49% | 6 | 15.5u | 31 | 96 | +15.9 |
| UD family 2Px2 / 2Px4 | roi | 10 | +11.6 / +11.2 | -4.2 / +2.5 | 49% / 52% | 7 / 6 | 15.5 / 13.1u | 34 / 28 | 96 | +19.9 / +11.8 |
- Read: the whole PROCEDURE (grid -> pick on prior months) delivers about +12% (95%-ish CI lower bound ~0..+2) at ~4 slips/day, ~56% losing days, DD 14u, which is essentially the grid average + ~5 points; the per-month rank correlation of the criterion with next-month ROI is only +0.06..+0.10 (UD) and negative inside a family (-0.08..-0.16 for 2P). Picking the "best" config adds little over averaging a family: the edge is in the family/threshold, not in the exact config. H1 (Mar-Jun) nested ROI is ~0 for single picks, i.e. the 25/26 half is weaker than 26/27 for every selector.
- Fixed references (no selection, T.54, as in the live builder before this round): 2Px3+4Fx3 sr RK5/3 +11.5 (H1 +8.0 / H2 +18.0, lose 51%, run 7, DD 27.7u, drought 29d); 4Fx3 sr RK3 +19.3 (H1 +9.6 / H2 +38.2, lose 60%); 5Fx3+4Fx3 rk +13.3 (DD 19.6u, drought 23d). Their neighbours (RK4, RK5/5, rk key) are +5, 0, -3 -> the T.54 live set is on a lucky spike; the T.55 neighbourhood is flat-good (see 3).
### 3. UD candidate table (full-window WFA, v8; "ENS" = equal-weight mean of the 4-8 configs RK{3,5} x sort{sr,rk:ev+sr+rf} = honest, selection-free neighbourhood; single configs are IN-SAMPLE picks)
| Set | spd | ROI | H1 / H2 | lose | run | DD (1u/slip) | drought | boot90 ROI | stake for DD95<=20u |
|---|---|---|---|---|---|---|---|---|---|
| ENS 2Px2+4Fx1 T.55 | 3.0 | +21.9 | +17.6 / +29.8 | 51% | 5 | 16.6u | 28 | [+9.8,+34.5] | 0.64u/slip |
| ENS 4Fx1+2Px2 T.55 | 3.0 | +18.8 | +13.8 / +27.8 | 52% | 4 | 17.0u | 25 | [+7.4,+31.4] | 0.68u/slip |
| ENS 2Px3 T.55 | 3.0 | +15.2 | +7.6 / +29.0 | 50% | 4 | 13.1u | 27 | [+5.0,+25.8] | 0.70u/slip |
| ENS 4Fx3 T.55 | 2.8 | +15.5 | +14.2 / +18.3 | 61% | 7 | 18.3u | 80 | [+3.9,+29.0] | 0.72u/slip |
| ENS 4Fx2+2Px1 T.55 | 2.9 | +15.3 | +13.3 / +19.1 | 56% | 5 | 16.3u | 29 | [+4.3,+26.7] | 0.65u/slip |
| ENS 2Px3+4Fx3 T.55 | 5.7 | +14.8 | +11.2 / +22.1 | 52% | 4 | 21.1u | 55 | [+6.4,+24.2] | 0.50u/slip |
| ENS 5Fx3+4Fx3 T.55 | 5.3 | +15.3 | +14.3 / +17.9 | 59% | 8 | 36.4u | 85 | [+3.9,+27.7] | 0.38u/slip |
| same sets at T.54 (ENS): 2Px3+4Fx3 / 4Fx1+2Px2 / 2Px3 / 4Fx3 / 5F+4F / 2Px2+4Fx1 | | +3.1 / +15.4 / +6.3 / +9.8 / +6.3 / +8.3 | H1 -3.1 / +3.7 / -7.5 / +0.3 / +3.2 / -6.1 | 48-60% | | 28-83u | 78-98 | boot90 lower bounds -9..+1.5 | 0.24-0.52u |
| single IN-SAMPLE 4Fx1+2Px2 sr T.55 RK5 | 3.0 | +21.5 | +15.8 / +31.8 | 46% | 4 | 17.8u | 25 | [+9.7,+33.9] | 0.70u/slip |
| single IN-SAMPLE 2Px3+4Fx3 sr T.55 RK5 | 5.8 | +16.9 | +13.8 / +23.1 | 52% | 7 | 27.4u | 41 | [+7.3,+26.4] | 0.45u/slip |
| single IN-SAMPLE 5Fx3 sr T.55 RK5 | 2.9 | +28.2 | +22.3 / +41.4 | 62% | 6 | 12.8u | 20 | [+11.9,+45.0] | 0.70u/slip |
| live-before-r4: 2Px3+4Fx3 sr T.54 RK5/3 | 5.8 | +11.5 | +8.0 / +18.0 | 51% | 7 | 27.7u | 29 | [+2.3,+20.6] | 0.37u/slip |
- Low-frustration winner (honest ~+15..+19): UD 4F x1 + 2P x2 (or 2P x2 + 4F x1) at T .55 = 3 slips/day, ~51% losing days, runs 4-5d, droughts 25-28d, DD 17u at 1u. Lowest-drought single configs: 2Px1+4Fx2 T.55 RK5 sr (drought 14d, DD 15.4u), 5Fx3 sr T.55 RK5 (drought 20d, DD 12.8u; 62% losing days though, single pick).
- Overlap-aware honesty: all mixed ladders are built with the shared-player rule, so the profits are real combined numbers, not sums.
### 4. PP (2,072 cfgs; sizes 2-6 Power/Flex x T .53/.55/.57 x RK 3/5 x ns 3/6 x keys hre/sr/rk:sr+rf/v; pools: all, Over-only, Under-only, scoring props, reb/ast props, small props; mixed 3P+5F etc; goblin/demon excluded) - NO honest edge
- Mean ROI -3.2, median -5.4, 35% >0, 12% both halves, corr(H1,H2) -0.07. Keys (mean): hre -1.4, sr -2.7, rk:sr+rf -2.7, v -5.8 (payout-aware keys do not help: PP payouts are flat, leg hit rate is all there is). Pools: scoring props +5.0 (driven by 6P jackpots), all +0.4, Under -0.3, reb/ast -6.5, Over-only -10.1, small props -10.6; per-prop singles (points/reb/ast/pra/3pm) n.a. or negative. Structure means: 6F +6.9, 6P +5.0, 5F -1.0, 3P -1.8, 5P -2.9, 4F -3.4, 2P -5.3, 4P -8.5, 3F -9.0.
- NESTED (95-day window): ALL tstat k=10 -24.0 (boot90 [-45,-3]); ALL roi k=10 -52.5; keys sr+rk tstat k=10 -12.9; per structure 5F tstat k=10 -7.3, 4F -5.8, 3P -6.8, 6P -40, 6F -12. Criterion-vs-next-month rank correlation NEGATIVE (-0.06..-0.26): winners mean-revert. Random pick in the window is -1.3 (ALL).
- Best low-frustration PP in-sample (flagged): PP_sm 3P x6 T.55 RK3 sr +15.0 (lose 66%, DD 21.6u, drought 27d, only 119 days); PP 3P x6 hre +10.9 (lose 49%, run 5, DD 69.6u); PP 5F x3 T.55 RK5 hre +17.9 (H1 +15.0/H2 +23.8, lose 72%, DD 31.7u, boot90 [+0.2,+37.9], nested-window +6.4 with H1 -12.8) = the only PP set with both halves positive and decent CI, but its neighbours average about 0 -> expectation +5.
### 5. Sleeper/Fliff PROXY (1,308 cfgs, UD legs + PP payout table; UNCONFIRMED payouts; own boards 54 days, not usable)
- Mean ROI -4.0, 34% >0, 10% both halves, corr(H1,H2) +0.03. Pools: all +1.1, Under-only +8.1 (53% >0), Over-only -21.4 (11% >0). NESTED: ALL tstat k=10 -4.1 (boot90 [-22,+16]); roi k=10 +29.4 on only 38 days (H2 n.a., boot [-76,+148]) = noise; 5F tstat k=10 +0.1.
- Fixed SLX 5Fx3 T.55 RK5 sr: +23.8 (H1 +24.1 / H2 +23.1, lose 68%, DD 14.9u, drought 44d, boot90 [+6.9,+41.0]) = the only proxy set with a clean profile but it was picked in round 3 from the grid (grid mean +4.9); stake 0.62u for DD95<=20u. Verdict stays SHADOW.
### 6. Final per-app table (nested / honest numbers; IN-SAMPLE items flagged)
| App | Set | spd | ROI | H1 / H2 | lose | run | DD @1u | drought | Verdict | Stake (DD95<=20u) |
|---|---|---|---|---|---|---|---|---|---|---|
| UD | whole procedure (grid -> top-10 by tstat on prior months), NESTED | 4.1 | +12.0 [+1.5,+22.6] | +0.1 / +25.1 (Mar-Jun / Jul-Dec) | 56% | 4 | 14.0u | 31 | honest estimate for the procedure | 0.73u/slip |
| UD | 4F x1 + 2P x2, T.55, RK3-5, sr or rk key (neighbourhood mean, selection-free) | 3.0 | +18.8 [+7.4,+31.4] (ensemble; family chosen in-sample from ~110 families) | +13.8 / +27.8 | 52% | 4 | 17.0u | 25 | ADOPT (T .55) | 0.68u/slip |
| UD | 2P x3 + 4F x3, T.55, RK5/3, sr (ENS) | 5.7 | +14.8 [+6.4,+24.2] | +11.2 / +22.1 | 52% | 4 | 21.1u | 55 | ADOPT as replacement of live T.54 set | 0.50u/slip |
| UD | 4F x3 alone T.55 RK3-5 (ENS) | 2.8 | +15.5 [+3.9,+29.0] | +14.2 / +18.3 | 61% | 7 | 18.3u | 80 | SHADOW (more losing days) | 0.72u/slip |
| UD | 5F x3 + 4F x3 T.55 (ENS) | 5.3 | +15.3 [+3.9,+27.7] | +14.3 / +17.9 | 59% | 8 | 36.4u | 85 | SHADOW | 0.38u/slip |
| UD | live set before r4 (2P x3 + 4F x3 sr T.54 RK5/3) | 5.8 | +11.5 [+2.3,+20.6] (T.54 ENS +3.1) | +8.0 / +18.0 | 51% | 7 | 27.7u | 29 | REPLACE by T.55 version | 0.37u/slip |
| PP | 5F x3 T.55 RK5 hre | 2.9 | +17.9 in-sample pick; neighbours ~0; NESTED PP procedure -24 (tstat k=10) | +15.0 / +23.8 | 72% | 9 | 31.7u | 84 | SHADOW only, no stake | 0.38u/slip if ever staked |
| SL/FL | 5F x3 T.55 RK5 sr (proxy) | 2.8 | +23.8 in-sample pick (grid mean +4.9); NESTED procedure -4.1 | +24.1 / +23.1 | 68% | 10 | 14.9u | 44 | SHADOW (payouts unconfirmed, own boards 54 days) | 0.62u/slip |
| Betr | not run (no payout mapping) | - | - | - | - | - | - | - | none | - |
- Stake plan reading: "stake" = units per slip that keep the bootstrap 95th-percentile max drawdown over ~150 betting days at 20u; e.g. UD 4F x1 + 2P x2 at 0.68u/slip = 2.0u/day staked, expected +0.38u per betting day, DD95 20u, historical DD 11.5u. Running both UD 2P x3 + 4F x3 (T.55) at 0.50u/slip = 2.9u/day. Do NOT stack UD sets: they share the <=1-player rule only inside a set.
### Caveats
Nested window is ~96 betting days (Mar-Dec), the H1 part only Mar-Jun; ROI SE ~ +/-9-12 points; configs and families were chosen from one history, the nested step only removes the config-choice optimism, not the family/threshold choice (T .55 beats .54 on the same days). Void model is still 3.5% iid; ranking/composition agents' board_roi sort keys (sr/rf) are stored values (non-leaky pre-day). Sleeper/Fliff/Betr payouts unconfirmed.
### Next 5 ideas (round 5)
1. Switch the live builder (nba/final_slips_build.py) UD sets to T .55 and shadow-log UD4F x1 + 2P x2 (T .55 RK5 sr) for ~30 days; compare real graded results with the ENS numbers.
2. Why does the T .53/.54 -> .55 step flip UD (+0.8 -> +9.9 singles)? Inspect which buckets enter at .54 and lose (likely small-n props / RK4-5 tails) and replace the flat T with a per-bucket lower-confidence-bound (v - z*se) qualification, then nested-test it.
3. Real DNP/void evaluator and re-run of UD ENS sets.
4. 5F/6F variance control: UD 5F x3 sr T.55 RK5 has +28 but 62% losing days; test 5F x2 + 2P x2 mixed and stake caps.
5. When Sleeper/Fliff reach 60+ days (about 2026-12-29 to 2027-01-10 per bucket history), repeat the nested step on their own boards and confirmed payout tables.


## 2026-12-22 ROUND 5 - why T.55 > T.54, LCB/EB qualification, PP leak-free hunt, own-board Sleeper/Fliff, UD line types, slips/day x stake (engine nba/research_structure_r5.py; lines in nba_research.x_structure_r5_lines runs r5q r5lt r5s r5pp r5sl)
Same protocol as r4 (strict monthly WFA, n>=60, both seasons pooled, mean of 8 void paths, ENS = mean of RK{3,5} x sort{sr, rk:ev+sr+rf}). Engine reproduces r4 exactly (ENS 2Px3+4Fx3 T.55 +14.8 / DD 21.1u; T.54 +3.1). New: sum-of-squares in the prior snapshots for LCB (v - z*se >= T) and empirical-Bayes (shrunk toward pool mean, k legs) qualification.
### 1. Why T.55 beats T.54 (leg-level diagnosis, rank<=5, prior-day-only bucket stats, n>=60)
| prior bucket v | legs | prior mean | REALIZED next-month leg value |
|---|---|---|---|
| <.50 | 16,681 | .468 | .487 |
| .50-.52 | 6,909 | .510 | .502 |
| .52-.54 | 5,066 | .529 | .507 |
| **.54-.55 (T.54 only band)** | 2,001 | .545 | **.5005** |
| .55-.56 | 1,062 | .555 | .513 |
| .56-.58 | 1,246 | .568 | .519 |
| .58-.62 | 1,293 | .596 | .539 |
| >.62 | 115 | .655 | .478 (n small) |
- Realized = 0.30 + 0.39 x prior-v (OLS, 34k legs; RK<=3: 0.36): a bucket's prior value is shrunk ~60% next month. The curve is monotone in prior-v, so there is NO cliff at .55: the T.54 band realizes .5005, the >=.55 legs .523 (diff +.022, se ~.014, 1.5 sigma). The ENS jump (+9.3 -> +17.5 mean over 5 families; both-halves share .40 -> 1.00) is mostly the removal of a 2,001-leg band that realizes ~.50 (UD 2-pick break-even is v=.5345, so that band is a pure loser) plus luck in which buckets sit on the line (T.54 neighbours T.56 +14.6, T.57 +21.2, T.58 +16.9, T.60 +20.8: all >> T.54).
- Worst T.54-only buckets (shortfall vs .54): Over reb_ast regular -12.3u, Under assists higher_payout -10.7u, Under points regular -8.9u, Over assists regular -8.7u, Under rebounds regular -8.2u, Under rebounds higher_payout -5.7u: small-n / higher_payout tails, as suspected.
- Prior-n does not rescue it: v>=.55 realizes .509 (n<120), .537 (120-250), .512 (250-500), .509 (500+) - no n gradient, so n-based shrinkage has little to work with.
### 2. Qualification rule grid (29 rules x 5 families x 4 cfgs = 580 cfgs; mean ENS ROI over the 5 families 2Px3+4Fx3, 4Fx1+2Px2, 2Px2+4Fx1, 2Px3, 4Fx3)
| Rule | mean ROI | H1 / H2 | families both halves>0 | spd | lose | DD@1u |
|---|---|---|---|---|---|---|
| plain T.54 (live before r4) | +9.3 | -2.1 / +30.0 | 40% | 3.55 | 54% | 40.3u |
| **plain T.55** | **+17.5** | +13.6 / +24.7 | 100% | 3.51 | 53% | **17.8u** |
| plain T.56 | +14.6 | +10.7 / +22.5 | 100% | 3.36 | 53% | 25.0u |
| plain T.57 | +21.2 | +12.6 / +59.5 | 100% | 3.03 (147 days) | 57% | 27.3u |
| plain T.58 | +16.9 | +9.3 / +66.7 | 100% | 2.77 | 57% | 24.5u |
| plain T.60 | +20.8 | +13.9 / +77.4 | 100% | 2.44 (80-106 days) | 46% | 26.4u |
| LCB T.55 z.5 | +16.6 | +12.5 / +26.2 | 100% | 3.23 | 56% | 25.5u |
| LCB T.54 z1.0 | +15.4 | +6.9 / +43.0 | 100% | 3.03 | 54% | 23.4u |
| LCB T.53 z1.5 | +14.5 | +10.4 / +57.7 | 100% | 3.22 | 55% | 19.6u |
| LCB T.52 z1.0 | +15.4 | +6.4 / +31.7 | 80% | 3.52 | 55% | 35.2u |
| EB T.55 k50 | +13.9 | +10.3 / +21.2 | 100% | 3.36 | 57% | 26.8u |
| EB T.54 k50 / k150 | +16.5 / +7.8 | +7.4 / +33.0 ; +7.2 / +8.6 | 80% / 100% | 3.5 | 54-59% | 31-33u |
- Verdict: LCB and EB do NOT beat plain T.55 on ROI or drawdown (best LCB T.53 z1.5 +14.5 with DD 19.6u is a smoothed T.55-equivalent; everything LCB/EB below T.54-equivalent strength is worse). Higher plain T (.57-.60) raises ROI but H2 explodes (+60..+150) on 80-147 betting days (pool gets thin, jackpot MM legs) and DD at 1u rises 25-27u -> not more edge per unit risk. T.55 has the smallest DD and the lowest H1/H2 spread of every rule. KEEP T=.55 (T.57 is the one worth shadow-logging as a volume-light upgrade).
- NESTED rule choice (choose rule per family from the 29 on prior months only, crit roi/tstat, k=1/5): ROI +11 to +19 per family (mean of 5 families, tstat k5: +14.5), rank-corr(crit, next month) -0.01..-0.12; fixed plain T.55 over the same window averages +17.0 (13.4 / 19.5 / 25.7 / 17.7 / 8.8). Choosing the rule adds nothing: pre-register T.55.
- Stake with 8-pt ROI haircut (DD95 recomputed after subtracting 8% of staked): 2Px3+4Fx3 T.55 raw DD95@1u 39.7u -> 63.6u (stake .50 -> .31); 4Fx1+2Px2 T.55 29.6u -> 41.3u (.68 -> .48).
### 3. UD line types at T.55 (regular / lower_payout / higher_payout; MM-aware pay with the true per-leg mult; ENS mean over 5 families)
| Pool | ROI | H1 / H2 | spd | lose | DD@1u | note |
|---|---|---|---|---|---|---|
| all (live) | +17.5 | +13.6 / +24.7 | 3.51 | 53% | 17.8u | baseline |
| **regular + lower_payout** | **+19.1** | +16.2 / +24.7 | 3.47 | 51% | 18.4u | best, both halves |
| regular only | +13.3 | +16.0 / +7.5 | 3.48 | 55% | 25.1u | |
| regular + higher_payout | +12.0 | +13.7 / +8.4 | 3.53 | 56% | 24.6u | higher_payout hurts |
| lower_payout only | +34.1 | -38.6 / +71.7 | 1.79 | 60% | 14.4u | thin, H1 negative: no |
| higher_payout only | -9.9 | -9.7 / -11.1 | 2.59 | 65% | 49.8u | reject |
- Qualified-pool leg values (T.55, RK5): regular .530 (3,631 legs; Under .544, Over .505), lower_payout .528 (286 legs, hit 58%, mean MM .92; Under .582 on 117 legs), higher_payout .510 (1,089 legs, hit 49%, MM 1.04; Under .495 loses, Over .556 on 275 legs). At T.56 the ranking is identical (reg+lower +16.5 vs all +14.6, higher only -12.3). Higher_payout Under is the losing pocket: the +4% MM does not pay for a 49% hit rate.
### 4. Slips/day x stake, DD95 <= 20u (T.55 ENS ladders; stake = 20 / bootstrap DD95 at 1u; "hc" = same with an 8-pt ROI haircut = honest)
| Ladder | spd | ROI [boot90] | H1 / H2 | lose | stake raw / hc (u/slip) | exp u/day raw / hc |
|---|---|---|---|---|---|---|
| 2Px1+4Fx2 | 2.9 | +22.4 [+10.2,+34.5] | +20.1 / +26.8 | 56% | .69 / .51 | +.45 / +.21 |
| **2Px2+4Fx1** | 3.0 | +21.9 [+9.8,+34.5] | +17.6 / +29.8 | 51% | .64 / .49 | +.42 / +.20 |
| 2Px4 | 4.0 | +17.4 [+8.7,+26.1] | +13.5 / +24.3 | 58% | .66 / .47 | +.45 / +.18 |
| 2Px3+4Fx3 (live) | 5.7 | +14.8 [+6.4,+24.2] | +11.2 / +22.1 | 52% | .50 / .31 | +.43 / +.12 |
| 2Px2+4Fx2 | 3.9 | +14.4 | +11.5 / +19.9 | 55% | .53 / .36 | +.30 / +.09 |
| 4Fx3 | 2.9 | +16.7 | +17.6 / +14.9 | 61% | .67 / .46 | +.33 / +.12 |
| 2Px3 | 3.0 | +15.4 | +7.8 / +28.9 | 48% | .57 / .41 | +.26 / +.09 |
| 2Px6 / 4Fx6 | 5.9 / 5.6 | +8.2 / +12.0 | | | .51 / .35 | +.25 / +.24 raw |
- Slips/day beyond ~3 does not buy profit at a fixed DD: ladders with 4-7 slips/day have lower ROI per slip (+8..+15 vs +22), higher DD per unit and hence a smaller allowed stake; expected profit/day at DD95=20u is flat at ~+.43u raw for 3 to 6 slips/day, and +.12 hc for the live 5.7-slip set vs +.20 hc for 3 slips (2Px2+4Fx1). 1 slip/day sets (5Fx1 +41%, 2Px1, 4Fx1) have low DD but 0.07-0.30u/day hc, and 5Fx1's ROI is a 1-slip jackpot sample.
### 5. PrizePicks, leak-free (hre / sr only, no in-bucket 'v'; 1,344 cfgs: pool all/Under/Over x 2P,3P,4P,3F,4F,5F,6F x T .55-.60 + LCB x RK 3/5 x ns 3/6)
- Overall mean +11.3 / median +0.9 / 53% > 0; but Over-only pool (+35.9) has NO 25/26 days (buckets only qualify from ~Jul-Aug: 0% both-halves) -> fails the owner's two-season rule, ignore. All-pool: mean +5.4, both-halves 29%; Under-only +0.0, 19%.
- Structure x pool means (both halves share): all-pool 6F +21.2 (52%), 4F +9.0 (29%), 4P +7.1 (18%), 3P +7.0 (55%), 5F +3.4 (36%), 2P -3.5 (3%), 3F -4.7 (11%); Under 6F +15.9, 5F +4.8, 3P +3.2, 4F -0.4, 2P -7.4, 3F -7.5, 4P -6.6. 2P/3F are structurally negative at any T.
- Rules: T.60 +29.4 (n=100) T.58 +22.4 T.56 +9.1 T.57 +9.0 T.55 +3.2 (LCB T.54 z1 +14.7); higher T only raises ROI by thinning to ~1.7 slips/day, 36-54 days.
- Best neighbourhoods with both halves >0 (ENS over RK x key, IN-SAMPLE family pick): 6Fx3 all-pool T.55 +23.7 (H1 +14.7 / H2 +42.3, lose 74%, run 11, DD 46.6u, drought 78d); 6Fx3 LCB T.52 z1 +27.4 (+25.6 / +30.5, lose 72%, DD 32.9u); 6Fx6 T.55 +21.2 (lose 67%, DD 31.7u); 3Px6 T.60 +25.0 (+25.9 / +24.2, 54 days, spd 1.6, lose 72%, DD 14.4u); 4Fx3 T.58 +16.3 (121 days). All 6F results are 25x-jackpot driven (70%+ losing days, DD 30-47u at 1u).
- NESTED (95 days, ~chosen on prior months): ALL tstat k10 -0.4, roi k10 +5.4 (H1 -27.9 / H2 +36.6); hre-only tstat k10 -9.8; Under k10 -2.1/-7.9; Power-only +0.2; Flex-only -1.4; 2-4 pick roi k10 +7.3 (H1 -12.1), tstat k10 -5.1; T>=.57 -11.3..+1.7. Rank-corr(criterion, next month) -0.01..-0.12 everywhere: winners mean-revert. Best bootstrap on a 6F set: boot90 [+23,+95] (in-sample pick, 134 days) - still not honest.
- VERDICT PP: still no honest, low-frustration edge. 2-4 pick structures fail (2P/3F negative, 4P/4F ~+7..9 with 18-29% both-halves); the only recurrent positive neighbourhood is 6-pick Flex (jackpot, 70%+ losing days, DD>=30u at 1u), and it does not survive nested selection. Keep PP shadow (PP5 as built is fine as a shadow); optional second shadow 6Fx3 all-pool T.55.
### 6. Sleeper / Fliff own boards
- legs_graded has 54 graded days for each (2026-10-20 to 2026-12-16); nba_score.board_roi has 59 board days to 2026-12-21 (60th board day = 12-22), grading lags ~5 days, so 60 graded days arrive ~12-23. Weekly walk-forward (nmin 30, PP table proxy, legs with mult 1.7-2.1 = standard-price legs): evaluation window 11-16..12-16 = ~24 betting days. Sleeper std: mean ROI -4.0 (33% of 30 cfgs >0); Fliff std: +17.8 (73%); the 'all mult' variant gives +260..+630% = artifact (near-certain low-mult legs priced at the standard payout), discard. 24 days -> SE > +/-40 points: no verdict, NOT enough.
- Date: a monthly walk-forward with n>=60 per bucket and a ~30-day evaluation needs ~60 history days + 30 OOS days = about 2027-01-20 for a first read; a 45-day eval (boot-CI width ~+/-20) about 2027-02-10. Own payout tables still unconfirmed, so even then PP-table proxy ROI is not a bankable number.
### 7. Final verdict table and builder parameter changes
| App | Set | spd | ROI (honest = after nested/haircut remark) | 25/26 | 26/27 | lose | run | DD@1u | stake (DD95<=20u, hc) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| UD | 2Px2 + 4Fx1, T.55, sr, regular+lower_payout pools (ENS RK3/5; family chosen in-sample from ~110) | 3.0 | ~+19..+22 raw, ~+11..+14 after 8-pt haircut | +17.6 | +29.8 | 51% | 5 | 16.6u | 0.49u | ADOPT |
| UD | 2Px3 + 4Fx3, T.55 (current builder v3.3) | 5.7 | +14.8 [+6.4,+24.2] | +11.2 | +22.1 | 52% | 4 | 21.1u | 0.31u (builder uses 0.5 -> DD95 ~32u) | KEEP as fallback, cut stake to 0.3 |
| UD | whole-procedure nested (rule+family chosen on prior months) | 3-4 | +11..+15 | ~+1 (Mar-Jun) | +25 | 52-56% | 4-6 | 9-14u | | honest estimate |
| UD | higher_payout only | 2.6 | -9.9 | -9.7 | -11.1 | 65% | | 49.8u | | REJECT, drop from pool |
| PP | 6Fx3 all-pool T.55 (neighbourhood) | 2.4 | +23.7 in-sample; nested ~0 | +14.7 | +42.3 | 74% | 11 | 46.6u | 0.2u | SHADOW only |
| PP | 2-4 pick any | 3 | -5..+9, nested -5..+7 | mixed | | 55-80% | | | | REJECT |
| SL/FL | own boards | | no verdict (24 eval days) | | | | | | | SHADOW, re-test ~2027-01-20 |
| Betr | none | | | | | | | | | none |
Builder changes recommended for nba/final_slips_build.py: (a) keep T=.55 (do NOT lower to .54; do not add LCB/EB); (b) UD line types: pass lts ["regular","lower_payout"] (exclude higher_payout) for the UD pools; (c) replace UD2 x3 + UD4 x3 by UD2 x2 + UD4 x1 (slips/day 3), keep sort sr, RK 5 (UD2) / 3 (UD4); (d) stake UD 0.5u/slip with 3 slips/day (DD95 ~20u even with the 8-pt ROI haircut; the old 5.7-slip set at 0.5u has DD95 ~32u under the same haircut); (e) PP/SL/FL stay shadow, no stake.
Caveats: ENS ROI SE ~+/-9-12 points; T/line-type/family were chosen on the same 149 days (nested only removes config-choice optimism); H2 numbers at T>=.57 rest on <=100 betting days; void model iid 3.5%.
### Next 5 ideas (round 6)
1. Shadow-log UD2x2+UD4x1 (T.55, reg+lower) vs live UD2x3+UD4x3 for 30 days; compare graded results with these ENS numbers.
2. Bucket-level shrinkage on realized/prior slope (0.39): rank slip legs by the shrunk value (prior-v*.4 + pool mean*.6) instead of sr to test whether it beats sr as the fill key.
3. Under/Over x line-type interaction: UD Under higher_payout loses (.495); test excluding that pocket only, and Under-only 2P.
4. Real DNP/void evaluator (board_outcomes join) replacing the iid 3.5% model.
5. Re-run Sleeper/Fliff own-board WFA on 2027-01-20 with confirmed payout tables.


## Round 6 (2026-12-22) - exact-v3.5 replay, pockets, tiers, MC, real voids
Script: nba/research_structure_r6.py. Output table nba_research.x_structure_r6_lines (runs r6g2, r6x2, r6t2, r6m, r6v2). Window Jan-Dec 12 2026 (DEND 12-12, grading lag), 145 betting days, nested window 92 days. In-sample caveats flagged below.

### Two data findings that matter more than any structure choice
1. POSTSEASON. r2-r5 silently dropped legs with no exact (pid,date) game-log team, which removed Apr 14-Jun 13 2026 playoffs. A faithful replay that includes them loses about 9 ROI pts for every set. The live builder has no such filter. The engine here defaults to SKIPPO=1 (drops 2026-04-14..06-30 from stats and eval). Live rule needed: skip playoff days or exclude postseason legs from the bucket stats. All numbers below exclude the postseason.
2. RANK KEY. Qualification and selection rank by coalesce(hit_rate_d, hre)*mm (v3.5 builder) is clearly worse than hre alone (r5hre, what r2-r5 used). Mean ROI over 7 reference sets, real voids: r5hre +13.4, hre*mm (clean_e) +6.1, builder -0.8. Exact v3.5 params replayed with the builder rank: -6.8 ROI (H1 -16.3, H2 +12.9). Same params with r5hre rank: +6.1.
Sanity: engine in r5-compat mode reproduces r5 (2Px3+4Fx3 +15.4 vs r5 +14.8).

### Task 1: exact v3.5 vs r5 recommendations (ROI pts, 90% paired block bootstrap)
- B (2Px2+UD4x1, T.55, sr, regular+lower_payout, independent pools) minus A (v3.5: UD4x3 T.545 RK4 ev, b2 veto, all line types), same rank r5hre: +11.3 [-7.5,+30.8] P>0 .82; builder rank: -1.3 [-20.6,+18.3]; clean_e +6.1 [-11.1,+23.3].
- B with r5hre rank vs actual v3.5 (A with builder rank): +24.1 [+0.5,+48.2] P>0 .95.
- Old v3.3 chain 2Px3+4Fx3 minus A: about +3 (r5hre, clean_e), +0.2 builder. Adding a shadow UD2x3 to A: ~0 (r5hre), +9.2 [+0.4,+17.7] builder.
- Fill key matters more than T or structure. Grid marginals (60 cfgs each): sr +6.8, ev +3.8, shr +5.5, rav_sr_shr +17.1, rav_ev_shr +18.8 (both halves positive, DD 28 vs 37-56). The ev key (v3.5's) is worst, 4Fx3 sr minus ev +13 [+2,+25]. CAVEAT: rav keys use the .4/.3 shrinkage constants from r5's diagnostic on the same data, so they are in-sample-ish. Nested walk-forward over a universe including rav keys: ROI k5 +16.8 (selection-rank corr vs next month only 0 to +.27).
- Best simple, less-fitted sets (r5hre rank, real voids): B +17.4 (H1 +11.2 H2 +29.6, lose 52%, run 5, DD 23u), C 4Fx3 alone T.55 RK3 sr reg+lo +11.6, H 2Px2+4Fx1 rav_sr_shr +19.9 (H1 +19.5 H2 +20.7, lose 49%, run 6, DD 25.7u), H4 4Fx3 rav_sr_shr RK3 +20.3 (H1 +22.0 H2 +16.1, lose 59%, run 7, DD 29.1u). H vs A: builder +28.9 [+6.6,+49.8]; r5hre +13.8 [-3.9,+32.4]. H4 vs A: builder +26.9 [+7.9,+46.7].
- Boot90 ROI: A r5hre [-9.5,+22.8]; B [+1.1,+34.1]; H [+3.0,+37.7]; H4 [+0.9,+41.5]. Per-set SE is about +-10-15 pts: nothing here is proof, only a ranking.
- ADOPT: switch the rank key to hre (hit_rate_est) for both stats and live; T.55; regular+lower_payout; 2Px2+4Fx1 (independent pools); fill key rav_sr_shr as SHADOW first (in-sample caveat), sr as the primary until 2 months live. UD4x3 alone at T.545/ev is the weakest option, not the fallback.

### Task 2: pocket and key
- Exclude Under higher_payout only (unhi) vs none: 2Px2+4Fx1 -0.5 [-5.8,+5.1]; 4Fx3 -1.4 [-7.7,+4.8]. Exclude all higher_payout: -2.4 [-8.3,+3.4] / -4.0 [-10.5,+2.8]. unhi minus hi: +1.9 [-0.3,+5.2] / +2.6 [-0.0,+6.0]. Marginals: excl hi +10.7, unhi +10.9, ovhi +10.5, lo +10.0, none +10.0. Nothing is supported; unhi is marginally the best of the exclusions but not distinguishable from none. Qualified-pool leg values at T.55: Under/lower_payout .606 (60 legs), Under/regular .542, Under/hi .510, Over/hi .531, Over/regular .503, Over/lower .451. Keep regular+lower_payout as a coarse filter, no finer pocket cut.
- Bucket-shrinkage key (shr = .4*pv+.3) alone: no better than sr (2Px2+4Fx1 +2.8 [-22.6,+28.4]; 4Fx3 -11.2 [-33.5,+11]) and DD is worse (47-65u). Shrinkage only helps inside the rank-average (rav_*) key.

### Task 3: more slips/day (disjoint pools, T tiers, r5hre rank, cumulative)
- Tier 0 (T.55, 3 slips/day) is the only tier with a clear edge. rav_sr_shr 4Fx3: tier0 +19.2 (3.0/d); +tier1 T.54 cum +16.6 [+4.1,+30.0] (5.9/d, marginal +14.1, DD 43.7u); +tier2 cum +8.9 (8.8/d; marginal -6.9); tier3 +8.5 (11.6/d); tier4 +7.7 (14.5/d, boot [+0.5,+15.0]).
- 2Px2+4Fx1 shape (m2): +15.4 (3.9/d), +tier1 +12.2 (7.9/d), 11.7/d +6.6, 15.5/d +7.6, 19.3/d +6.6. 2P-heavy m2/L2 reaches 24.7/d at -0.9.
- ev key disjoint tiers are about 0 to +10 and noisy (tier2 marginal +35 is noise). Chain/indep modes: cum ROI +7 to +14 at 9-15/d with DD 90-145u.
- Frontier: ROI about +19 at 3/d, +16 at 6/d (CI above 0), +8 to +11 at 9-15/d, ~0 beyond 20/d. 6-30 slips/day at >25% is NOT supported. The honest ceiling is ~6/day at +12 to +17%. Tier 2+ should be shadow only.

### Task 4: Monte Carlo (stake per slip in u; 1u = unit; blocks of 7 days; hc8 = 8pt ROI haircut; H = horizon days)
Max drawdown median/p95 (u), horizon 100 days, hc8 (honest) : 
- A v3.5 (r5hre) 0.3u 11.5/22.6, 0.5u 19.2/37.6, 0.7u 26.9/52.7; P(final<0) 55%.
- B 2Px2+4Fx1 sr 0.3u 8.9/17.3, 0.5u 14.8/28.8, 0.7u 20.7/40.3; P(final<0) 23%; losing run p95 7d; drought (days below high) med 45, p95 97.
- C 4Fx3 sr 0.3u 9.7/19.2, 0.5u 16.2/31.9, 0.7u 22.7/44.7; P(final<0) 41%; losing run p95 14d.
- H4 4Fx3 rav 0.3u 8.5/16.8, 0.5u 14.1/27.9, 0.7u 19.7/39.1; P(final<0) 21%; losing run p95 17d.
- No haircut (hc0) B: 0.3u 7.2/13.5, 0.5u 12.0/22.5, 0.7u 16.8/31.5; P(final<0) 9%.
- At 0.7u even the best set has P(DD>20u) 55% (hc8, H100). 0.3u keeps P(DD>20u) <=10% except A and C; 0.5u needs a 40u+ bankroll. Droughts of 3+ months below the high-water mark are normal (p95 ~100d at H100). Recommend 0.3u per slip (UD2 and UD4 alike) until live evidence.

### Task 5: real DNP/void evaluator
- Void leg = board_roi leg with no legs_graded row (same line) AND no game-log row. 12,242 of 385,433 legs (11,868 of 367,816 ex-postseason). Whole-board rank<=5 3.65%; qualified pools 3.0-3.3% (Over 2.2-2.6%, Under 3.5-3.6%; steals 4.95%, turnovers 5.1%; lower_payout 1-2%, higher_payout 4.1%).
- Actual slips: void legs 2.7-3.6% of legs, 7.7-13.8% of slips contain one (4F-heavy 12-14%). The 3.5% iid model is about right overall.
- Effect on ROI (none / iid / real): A +8.0/+6.5/+6.1; B +23.9/+21.7/+17.4; C +25.7/+22.1/+11.6; D +17.9/+16.1/+9.6; H +19.6/+18.5/+19.9; H4 +21.4/+19.0/+20.3. Void cost about 2-8 pts; real vs iid differences up to 10 pts for single sets are slip-composition noise (SE 10-15).
- Facts: legs_graded excludes DNP legs and has no min=0 rows; playoff legs lack game-log rows; ~21% of ungraded legs with a log row are key duplicates, not voids (the evaluator handles this).

### Caveats
Rav-key constants in-sample. Nested window 92 days only. Postseason excluded (live must match). DEND 12-12. Shared scratch dir /home/claude/w had other agents' same-name files (build.py, log.md, r5.py), possibly overwritten.

### Next
1) Patch builder rank to hre; 2) shadow H (rav_sr_shr) beside B for 2 months, then paired test; 3) add postseason rule; 4) real-void evaluator into live pnl; 5) out-of-sample check of rav constants from Jan-Jun fit only on Jul-Dec.

## Round 7 (2026-12-22): see nba/research/AGENT_STRUCTURE_LOG_R7.md (continuation file, size limit). Headline: UD skip playoff days and exclude playoff legs from bucket stats (+6..+13 ROI pts); PP5Fx3 hre T.55 RK5 stays SHADOW (+4.0, only smooth cell, nested negative); Sleeper/Fliff 5Fx3 shadow (+17..+18 on 32 days, break-even payout scale .85); Betr none; best portfolio UDB (3/d, +18.7, DD 23u, stake .3u), more slips/day lowers ROI (5.3/d +12.4, DD 61u).
