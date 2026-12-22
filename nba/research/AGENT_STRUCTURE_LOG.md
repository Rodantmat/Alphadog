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
