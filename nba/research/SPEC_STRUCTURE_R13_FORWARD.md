# SPEC_STRUCTURE_R13_FORWARD (round 13, 2026-12-22) - PATCH TEXT ONLY, the builder is NOT edited by this agent

Purpose: freeze a 30-graded-day forward test of the T.57 / T.59 UD sets and the depth-aware variant, as SHADOW (stake 0 in production; the owner may add the stake column after the election).

## 1. SPECS entries to ADD to nba/final_slips_build.py (shadow, one dict per set; same schema as UDBR/UDHR)
```python
    # --- structure r13 forward test (frozen 2026-12-22; shadow only; evidence nba/research/AGENT_STRUCTURE_LOG_R13.md) ---
    # T.59 core, joint caps P3L2G6 (same cap shape as the primary chain)
    dict(name="UDB59", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(2, 2, 6), prior=[],        stages=[(2, 2, .59, 5, "sr"), (4, 1, .59, 3, "sr")]),
    dict(name="UDH59", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(3, 2, 6), prior=["UDB59"], stages=[(2, 2, .59, 5, "rav_hand_shr"), (4, 1, .59, 3, "rav_hand_shr")]),
    # T.57 core, joint caps P4L3G8
    dict(name="UDB57", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(3, 3, 8), prior=[],        stages=[(2, 2, .57, 5, "sr"), (4, 1, .57, 3, "sr")]),
    dict(name="UDH57", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(4, 3, 8), prior=["UDB57"], stages=[(2, 2, .57, 5, "rav_hand_shr"), (4, 1, .57, 3, "rav_hand_shr")]),
    # depth-aware (3-level) variant: per set, T = .59 if the set's own qualified pool (same RK, excl higher_payout) has >= D legs today, else .57 if >= D, else .55 (D = 20 pool legs)  -> needs the new key  tdepth=(D, [.59,.57,.55])
    dict(name="UDBD", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(3, 3, 8), prior=[],        stages=[(2, 2, .55, 5, "sr"), (4, 1, .55, 3, "sr")],                 tdepth=(20, [.59, .57, .55])),
    dict(name="UDHD", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(4, 3, 8), prior=["UDBD"], stages=[(2, 2, .55, 5, "rav_hand_shr"), (4, 1, .55, 3, "rav_hand_shr")], tdepth=(20, [.59, .57, .55])),
```
Notes: (a) caps tuples follow the builder convention (player, leg, game) incl. prior sets; the research engine applies ONE joint cap to all slips of the chain by priority, so before any stake is set run the existing MODE=selfcheck dry parity (research engine vs builder on the last 10 board days) and require identical slip sets for >= 9 of 10 days; (b) `tdepth` is a new optional key: in qualify/plan, when present, compute for each stage the bucket pool at T=.59, .57 (highest first) and use the first T whose pool has >= D candidate legs on the build day (pool = legs that pass qualification at that T, same RK, placeable only, after hygiene removal); fall back to .55; log the chosen T per stage in payout_note; (c) no stake is attached (0.0) - stakes after election: UDB59/UDH59 0.3u each only if the owner elects the T.59 set; UDB57/UDH57 0.2u each; UDBD/UDHD 0.3u each.

## 2. Forward-test record (research workflow, never the builder)
Table nba_research.x_structure_r13_shadow(game_date, set_name, slip_id, legs jsonb, T_used numeric, pool_depth int, stake_core numeric, result text, net_units numeric, graded_at). Written once per day from the final-slips board snapshot AFTER the injury-report board (same snapshot the live builder uses; first snapshot wins). Grading = same void-aware settlement as nba_score.final_slips grade. Daily paired series: S(T57), S(T59), S(depth) minus S(primary T.55) at 1u/slip, same days.

## 3. Frozen review gate (do not change after the first forward day)
- Start: first build day after the election; length: 30 GRADED regular-season days with >= 1 slip in the set (calendar playoffs/All-Star break skipped); evaluate ONCE at day 30, then again at day 60.
- Metrics per set: ROI (1u), deflated ROI (raw - 8 pts), losing-day %, longest losing run, in-season drought (days under the high-water, off-season removed), max DD (1u), paired dROI vs the live primary T.55 with 7-day block bootstrap 90% CI.
- PROMOTE to primary (or a 0.2-0.3u production stake) only if ALL hold: raw ROI >= +10; deflated ROI > 0; paired dROI vs primary >= +2 with P(>0) >= 0.80; losing days <= 55%; in-season drought <= 40 days; no single day contributes > 35% of net profit; the set also passed the day-30 hold-out of the previous 11 days not being negative.
- DROP if at day 30: ROI < 0, or paired dROI < -3, or losing run >= 9, or in-season drought > 60 days.
- Otherwise CONTINUE to day 60 with the same rules; no parameter (T, D, caps, RK, key) may be changed during the test. Any change = a new test with a new name and a new 30-day clock.
- Size reality check (frozen): T.57/T.59 had only 16-21 bet days and 42-64 slips in 2026-27 history; expect 2-3 slips/day on T.59 and fewer than 1 slip/day on thin Oct-Nov-type boards. 30 graded days can only reject large failures, not prove a +5 edge.
