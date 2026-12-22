# AGENT_RANKING_LOG - ENTRY 6 (rankings/trailings research, round 6)

Engine: nba/research_rank_r6.py (commit b2aaf145). Tags r6q1 r6q2 r6eq1 r6live4 r6q1m r6der1 r6po1 (+ earlier REQ1=0 runs) in nba_research.x_rank_lines.
All ROI = per 1u slip, exact void handling, 178 eval days 2025-12-01..2026-12-16, playoff days skipped. T/RK plateau = 9 cells (T .54-.56 x RK 3-5): in-sample for T/RK.

## 0. Headline (read this first)
1. The round-5 +20-25% for rav_hand_shr came from an engine qualification rule that the live builder does NOT use. Builder qualify() only considers buckets with >=1 leg in 2025-26; the engine's pooled rule also qualifies 26/27-only props (double_double, fantasy_score, q1/h1 period props). Builder-faithful (REQ1=1) plateau, rank K, F2:
   UD2 base +6.7 [-8,+22] | rav_hand_shr +15.6 [+1,+32] (25/26 +13.2, 26/27 +23.0, 9/9 cells both>0, lose 38%, run 4.9, DD 21.6)
   UD4 base +9.8 [-7,+28] | rav_hand_shr +16.6 [-1,+37] (25/26 +14.5, 26/27 +44.5, 9/9 both>0, lose 59%, run 7.0, DD 36.1)
   Paired rav_hand_shr minus base: UD2 +9.7 [-0.6,+20.6] P.94; UD4 +6.4 [-5.0,+18.3] P.82.
2. Strict owner rule (n1>=30, v1>=T, n2>=15, v2>=T): NOTHING qualifies in 25/26; 26/27 only: UD2 -6.8, UD4 -46 (REQ1=2, r6q2). Strict dual-season qualification is not supportable by current data.
3. Owner target >25-30% is not supported. Honest expectation after deflation: +5..+10 UD2/UD4.
4. rav does NOT help PP (PP5 base +8.5 vs rav +2.3; PP4 +6.6 vs -1.0; paired -6.4/-7.7, P .19/.12).
5. Forward test is 6 gradable days only. Builder-faithful (r6live4, REQ1=1): UD2 rav -25.9% (18 slips), base -42.6%; UD4 rav +12.4% (10 slips), base +4.2%. SE ~ +-60 pts: no evidence either way.

## 1. rav_hand_shr builder spec (live fields only)
Per day, after: team known, flag drop (ud_line_flags prediction/hide) BEFORE ranking, line_type in (regular,lower_payout), playoff skip.
 qualify() (extend): from history (legs_graded, EXCLUDING postseason legs/dates), per (side,prop,line_type) bucket b and rank cell r=min(rank_in_bucket_that_day, qb):
   n_b, v_b = avg(won*mm) pooled; keep B60 rule: n>=60, v>=T, 26/27 veto (n2>=15 and v2<T), AND builder block-1 rule (c1>=1). qb = best RK-limited cutoff.
   cellstat[b,r] = (n, sum(won*mm)); pv = sum/n, 0.5 if n=0.
 Per candidate leg: hd = board_roi.hit_rate_d if not null else hit_rate_est; mm = mult/1.7857; K = hd*mm; roi = hd*mult-1.
   hand = board_roi.score_roi (STORED, exact; do not recompute). shr = 0.4*pv + 0.3 + 1e-4*K.
   Rank over the day's pool (after filters): ra = rank0 of hand desc, rb = rank0 of shr desc, ties by (-hd, pid).
   key = -(ra+rb) + 1e-6*K. Sort desc, ties (-hd, pid). Leg must pass qualify() (rank_in_bucket <= qb).
 Fill: cap 2 legs/player/day, <=1 shared player between slips of a set, distinct team per slip, 3 slips/set (UD2 T.55 RK4; UD4 T.55 RK4 or T.54 RK5).
 SQL sketch: pool = board_roi b join ud_line_flags f using(key) where f.flag is null; r = row_number() over(partition by side,prop,line_type order by hd*mm desc, pid); hand rank = rank() over(order by score_roi desc, hd desc, pid); shr rank over(order by .4*pv+.3+1e-4*K desc, hd desc, pid).
Equivalence: pure-python spec vs numpy engine, 178/178 days leg Jaccard 1.0000 identical slips 1.0000 in 8/8 combos (UD2/UD4 x T.55 RK4/T.54 RK5 x rav/base), REQ1=1 (r6eq1; UD2 T.55 RK4 rav +17.2, base +9.4; UD4 +17.3/+9.6).
Live-vs-history: stored score_roi == .55*score_certified+.45*clip(60+300*(.7*roi+.3*roi_floor),0,100) exactly (mad 0). Emulation with constant floor 0.0162 differs mad .07-.09, max ~3 -> UD2 leg Jaccard .857 (4/7 days identical), UD4 1.000. Noise test (hand+N(0,.1/1.0)): all within +-1.6 pts, CIs include 0 -> immaterial; BUT builder must use stored score_roi. Replay-format rows before 12-16 (fitted hre, hd populated) vs live-form: regime test leg Jaccard .76 (UD2) / .75 (UD4), ROI diff +4.9 [-0.6,+10.7] / +0.2 [-7.3,+7.9].

## 2. Robustness (REQ1=1, K rank, F2, plateau)
UD2: rav_hand 15.6 | rav_sr(fitted) 12.2 (paired +3.5 [-1.8,+9.0]) | rav_hd 11.5 (+4.3 [+1.2,+7.6]) | rav_k 11.1 (+4.5 [+1.2,+7.8]).
UD4: rav_hand 16.6 | rav_sr 15.0 (+0.9 [-6.7,+8.4]) | rav_hd 12.8 (+4.2 [-0.6,+9.0]) | rav_k 18.5 (-2.2 [-5.6,+1.1]).
hd+shr only (no score_roi) = rav_hd_shr: UD2 -4.3, UD4 -4.2 pts vs hand, CI includes 0 for UD4. Fitted vs hand not material. Edge is mostly the shr bucket-prior component with any ranker. Fill-variant spread is smaller than CI width.
Universe check (REQ1=0): excluding turnovers (25/26-only, not on current boards) and props with single-season data (std no-turnover) rav gain disappears (UD2 +8.2 base vs +8.3 rav). So gain depends on DD/fantasy/period props, which have little 25/26 evidence.

## 3. PP and Sleeper/Fliff
PP5/PP4 regular standard only, rank hd, plateau 12 cells: PP5 base +8.5 (25/26 +5.2, 26/27 +17.3, lose 73%, run 15, DD 48); rav +2.3. PP4 base +6.6 (lose 58%, DD 48); rav -1.0. Do not use rav on PP. "standard odds" check not historically testable (history only has line_type regular).
Derived Sleeper/Fliff from UD pool (PP-flex proxy pay, only 26/27 from 2026-10-20, 19-24 active days, same-line share 47%/59%): SL5 base +35.8 -> rav +72.7; FL5 +35.5 -> +66.8; SL4 +28.5 -> +65.0; FL4 +21.0 -> +60.1. Proxy pay, 25/26 untestable, qualification only on ~1 season: NOT trustworthy, do not deploy beyond shadow.

## 4. Playoffs (REQ1=0 engine, UD rav_hand_shr all-days / playoff-window days)
 skip playoff days (ps): UD2 +24.9 / n.a.; UD4 +20.5 / n.a.
 naive, no rule (pf):    UD2 +13.2 / -28.6; UD4 +17.5 / -14.1
 exclude playoff legs from stats, trade playoffs (xs): UD2 +18.8 / -6.5; UD4 +17.2 / -16.3
 separate playoff buckets (sep): UD2 +22.9 / +10.8; UD4 +20.9 / +27.7 (only 47 playoff days of one postseason: exploratory)
 Playoff legs left in stats cost regular days 2.3 pts (UD2, P .09); xs/sep restore regular days exactly.
 BUILDER RULE: skip playoff days (calendar ~Apr 13..Jun 30 or date in player_game_log_postseason) AND exclude postseason legs from qualify() stats.

## 5. Forward test / data state
Live board days 2026-12-16..12-22 (7). 12-16..12-21 gradable from player_game_log. legs_graded ends 12-16 and nba_stats.player_period_log ends 12-10 -> qualification history is frozen; q1/h1 props are ungradable live. final_slips 12-18..21 are all "pending" (never graded) and legs lack `player` (pre-v3.6). Per-slip results above (section 0 item 5) are tiny samples. Re-run when >=30 live days are graded.
PREREQS before shipping: (a) refresh legs_graded daily from player_game_log; (b) grade final_slips; (c) postseason exclusion; (d) store per-day candidate pool snapshot to allow exact replay.

## 6. Verdict table (plateau, REQ1=1 builder-faithful unless noted; slips/day = 3 per set)
| app | set | key | slips/d | ROI | 25/26 | 26/27 | lose days | run | DD | verdict |
| UD | UD2 | rav_hand_shr | 3.0 | +15.6 [+1,+32] | +13.2 | +23.0 | 38% | 4.9 | 21.6 | best candidate; deflate to +5..+10; run as primary only at small stake, rest shadow |
| UD | UD2 | base K | 3.0 | +6.7 | +8.3 | +2.5 | 45% | 4.4 | 33.4 | current builder; 26/27 weak |
| UD | UD4 | rav_hand_shr | 2.7 | +16.6 [-1,+37] | +14.5 | +44.5 | 59% | 7.0 | 36.1 | candidate, CI touches 0; high variance |
| UD | UD4 | base K | 2.7 | +9.8 | +10.6 | +1.8 | 60% | 7.8 | 36.9 | current |
| UD | UD2/UD4 | strict owner rule | 2.4/1.3 | -6.8 / -46 | none | -6.8 / -46 | 54%/76% | - | - | reject |
| PP | PP5 | base hd | ~3 | +8.5 | +5.2 | +17.3 | 73% | 15.4 | 47.6 | keep base, low confidence |
| PP | PP5/PP4 | rav_hand_shr | - | +2.3 / -1.0 | +2.2 | +2.7 | - | - | - | reject |
| SL/FL | 5/4 | rav (derived) | - | +67..+73 / +60..+65 (proxy) | n/a | 26/27 only | - | - | - | untrusted; shadow only |
