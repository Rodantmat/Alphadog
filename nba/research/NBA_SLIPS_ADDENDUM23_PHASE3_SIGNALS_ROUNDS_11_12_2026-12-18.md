# Addendum 23: Phase 3 signals, rounds 11-12 (2026-12-18, Bogota times)
> SUPERSEDED in part by Addendum 28 (2026-12-19): the first-rank cut did not bind in the current season, so signal "leads" in this addendum reduce to the baseline. Multiple-testing: see Addenda 31-32.

Owner directive 17:59: do not move to another step/phase before the current one is covered exhaustively (online research, expansion, methods, techniques). Phase 4 composition is ON HOLD. A scheduled check text that said "start Phase 4" is superseded.

## Online research round 11-12 (findings)
- Minutes first, then rebound chances (StatPro, PropsEdge, OddsShopper): player reaching median minutes drives Over rate; blowout risk and foul trouble cut minutes.
- Officials: secondary context only (WagerLens 2026-10); game-level foul averages do not map to one player's line.
- Travel: eastward travel raises scoring/assists (Hasbany et al 2023; Pradhan 2022); 3 time zones west, 3-in-4 are significant fatigue factors (arXiv).
- Altitude: visitors at DEN/UTA fade late (ESPN speed data); Unders on visiting scoring.
- Q1 props: starting-lineup news is the single most important input; role change hits hard.
- Home/away over-rate gap is small (KOOGA 18,999 props: home 47.7% vs road 49.7%).
- Multiple testing: Harvey-Liu BHY haircut, Bailey-Lopez de Prado DSR/PBO, Benjamini-Hochberg: count ALL stacks tried (~430 before this round; +~1,000 in sig4/sig5).

## New as-of signal builders (no look-ahead)
- research_sigranks4.py: sg_min_trend, sg_min_lvl, sg_min_vol, sg_pf_rate, sg_p3in4, sg_opp3in4, sg_opp_3pa, sg_opp_oreb, sg_own_oreb (+ *_lo).
- research_sigranks5.py: sg_away, sg_alt, sg_alt_home, sg_road_len, sg_rest_d (+ *_lo).
- Env: SIG4=1 / SIG5=1, STACKSET=sig4|sig5, SIGN=first-rank cut (N).

## Results so far
- UD sig4, N=160 (run 50406779326): 125 stacks scored, 0 positive in both current blocks. Signals did not bind (identical rows): N=160 too loose; re-run at N=40.
- PP sig4, N=160 (run 50406785316): only Under assists P3 positive in current blocks (+35.5 / +41.2) but full-history SD ROI -10.3%, 85% losing days, no-best-5-days -17.4%, identical across signals. NOT a candidate.
- In flight: UD sig4 N=40 (50409198616), PP sig4 N=40 (50409990885), UD/PP sig5 N=160 (50408765117, 50408769656).

## Status
No new candidate from signals batch 4. Phase 3 remains open: next are N=40 reads, derived re-pricing for Sleeper/Fliff/Betr, multiple-testing correction, referee register, starter/role signals.
