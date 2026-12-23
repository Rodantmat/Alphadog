# SPEC_STRUCTURE_R14_BOOK (round 14, 2026-12-22) - PATCH TEXT ONLY. The builder, workflows and production slip tables are NOT edited by this agent.

Purpose: freeze a 30-graded-day forward test of the multi-strategy UD book (depth-aware primary + T.57 + 4F add-on + T.55 fill + as-of volume tier) with the effective-independent-bets budget, as SHADOW (stake 0 in production until the owner elects). Extends SPEC_STRUCTURE_R13_FORWARD.md (UDB59/UDH59, UDB57/UDH57, UDBD/UDHD stay as defined there).

## 1. Sets to ADD (shadow, same dict schema as UDBR/UDHR)
- UDBD/UDHD (depth g3 D20) and UDB57/UDH57: as in R13 spec.
- UDF4: 4F add-on: dict(name="UDF4", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, caps=(4,3,8), prior=["UDBD","UDHD","UDB57","UDH57"], stages=[(4, 2, .57, 5, "sr")])  # 4Fx2 T.57 RK5 key sr, excl higher_payout
- UDF4b: 4Fx2 T.55 RK5 key rav_hand_shr (second 4F add-on), same prior chain.
- UDB55/UDH55: the live primary sets act as T.55 fill (weight .5 in the shadow book only).
- Volume tier (as-of): UDV1 (4F x3 T.54 RK4 sr; 2P x4 T.54 RK5 sr), UDV1h (same with key rav_hand_shr), UDV2 (4F x6 T.52 RK7; 2P x10 T.52 RK7), UDV3 (4F x8 T.50 RK7; 2P x14 T.50 RK7). All use excl "AO|hi|0.50" = higher_payout excluded + a side allowed in a month only if its pooled trailing value (mean won*mm, rank<=RK, n>=60, strictly before the month) >= .50 (equals Under-only in all months of 2026, so the builder may implement it as "Under only" and log the pooled value per side per month). Optional mixed-side variant (M): excl "hi" (bucket-level as-of, both sides) = shadow ladder alternative.
- New builder key for qualification: `side_veto=(thr)`; if absent behaviour is unchanged (research uses a wrapper of qualify()).

## 2. Weights, caps, budget (frozen)
- Stake weights (multiples of the core unit): UDBD,UDHD,UDB57,UDH57 = 1; UDF4,UDF4b,UDB55,UDH55 = .5; UDV1/UDV1h = .25; UDV2,UDV3 = .1.
- Joint caps (player, leg, game) per book: BOOK-A (3.5-6/day) P6L5G12 with kappa .5-.75; BOOK-B (8/day) P6L5G12 + volume with kappa .4; BOOK-C (16/day) P6L5G12 + volume kappa .75; BOOK-D (28/day) P12L10G24 uncapped volume; team cap ceil(.6 G); identical leg sets deduped; higher priority never displaced.
- N_eff budget (pseudo-code): for the day's candidate slips (after caps), legs = distinct (pid,prop,side); m_g = number of legs per game g; N_eff = sum_g m_g / (1 + 0.15 (m_g - 1)); budget = kappa * N_eff; walk slips in priority order (source order, then build sequence) and admit a slip while used + weight <= budget; skipped slips are logged with reason "neff". kappa is part of the set name (e.g. BOOKA_k50) and may NOT change during the test.
- The four books and the primary are evaluated on the SAME days; every day logs the full uncapped candidate list so any kappa/cap can be replayed.

## 3. Forward-test records (research workflow only, never the builder)
- nba_research.x_structure_r14_shadow(game_date, book, set_name, slip_id, legs jsonb, t_used numeric, pool_depth int, weight numeric, kappa numeric, n_eff numeric, stake_core numeric, result text, net_units numeric, graded_at) - same snapshot as the live builder (after injury reports), first snapshot wins, same void-aware settlement.
- nba_research.x_slip_timing_log and x_day_depth_log (DDL in AGENT_STRUCTURE_LOG_R14.md, Task 3): first/last tip per slip, minutes from build to first tip, depth at T .59/.57/.55, n_eff, placed_at.
- Per-app shadow-at-0 tables: x_structure_r14_shadow_app(game_date, app, book, slip_id, legs jsonb, table_version text, predicted_payout_mult numeric, displayed_payout_mult numeric null, scale_used numeric, result, net_units): PP (confirmed tables, books PP4F59 w1 + PP4F57/PP5F57/PP5F59 w.5, P6L5G12), Fliff (3P/4P T.57 book, PP-proxy table x own mult, scale .9), Sleeper (3P/2P/4F T.57 book, support-page table x own mult), Betr (the PP book priced with the measured Betr tables). predicted vs displayed payout is filled when the owner (or a later in-app mapping job) confirms a slip; a table is "mapped" only when all 3 slips per structure agree within 1%.

## 4. Frozen review gate (do not change after the first forward day)
- Start: first build day after the election; length 30 GRADED regular-season days with >= 1 slip in the book; evaluate once at day 30 and at day 60.
- Metrics per book: ROI (1u core, weighted), deflated ROI (raw - 8), losing-day %, longest losing run, in-season drought (7-day gap cap), max DD (1u), staked units/day mean/p95/max, paired dROI vs the live primary T.55 (7-day block bootstrap 90% CI), no day > 35% of net profit.
- PROMOTE (stake 0.2-0.3u for BOOK-A/B, 0.1u BOOK-C, 0.05-0.1u BOOK-D) only if ALL hold: raw ROI >= +10; deflated ROI > 0; paired dROI >= +2 with P(>0) >= .80; losing days <= 55%; in-season drought <= 40 d (BOOK-A/B) or <= 50 d (C/D); longest run <= 7; the previous 11-day hold-out not negative.
- DROP at day 30 if ROI < 0, paired < -3, run >= 9, or drought > 60 d. Otherwise CONTINUE to day 60. No parameter (T, D, kappa, weights, caps, sources) may change during the test; a change = a new book name and a new 30-day clock.
- Size reality check (frozen): BOOK-A expects 3-6 slips/day, BOOK-B ~8, BOOK-C ~16, BOOK-D ~28; 30 days can only reject large failures, not prove a +5 edge. The N_eff kappa has been tuned on the same days it was evaluated on: the forward test is the arbiter.
- Depth stake rule (shadow only): weight x0.5 when the T.55 pool depth of the first set is < 10 legs on build day (rule B); the 1.5x deep-day rule is NOT carried forward.
