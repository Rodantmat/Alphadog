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
