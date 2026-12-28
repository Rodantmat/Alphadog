# Round 11 results (coordinator log)
## POOL11 - done 12-28. Agent's figures, NOT yet re-checked by the coordinator
- Pooled residual added to ranking: NO GAIN in all six sets (108 variants; UV2/UVF4 0 of 18 positive in all three seasons). CLOSED.
- Chance true ROI > 0 / > 5% after a 5-pt execution haircut: UV2 .93/.79, UVF4 .86/.74, F3 .86/.69, F2 .84/.67, PP4F .62/.46, PP3P .55/.37. Priors are a judgement. UV2 strongest, PrizePicks sets weakest.
- Watching one set alone needs hundreds of slips. Pooled pause rule: PAPER, owner decision, not deployed. Pause all if flat-stake ROI <= -47/-27/-20/-17/-13/-11% after 15/30/45/60/90/125 betting days (56% caught at true -10%, 2% false at +6%). Simulated without streaks or drift.
- Next: leg-level monitor -> LEGMON11.
## LEGMON11 - done 12-28. Agent's figures
- Leg-level monitor: failed its pre-set gate (corr with later slip ROI +0.01, 49 checkpoints, p .70). NO GAIN. Not proof it is useless: no dead season in history to detect.
- Pooled pause rule reproduced from raw replay (56% -> 61% caught at -10%, independent days). But blind to fading: +15% dying to -10% at betting day 30 -> paused 4% by day 125, at day 60 -> 0%. Never catches one dead set of six. False pauses 12-31% at long-run +6% under drift assumptions. Stays PAPER; DO NOT propose to owner as is.
- Next: rolling 45-60 day rule (FADE11); price-move monitor without outcomes (needs closing data, 24-25 and 25-26 only).
## FADE11 - done 12-28. Verdict PAPER. CHECKED by coordinator
- Rule: pause all when flat $1 shadow is ~$45 below peak; keep paper tracking; resume when paper profit minus 5% of stake is ~$26 above its low. Never on ladder dollars.
- Coordinator reran every variation and rebuilt the drawdown trigger separately on the same resampled days: agrees (30% vs 31% healthy +15% seasons paused, independent days).
- CAUTION: the headline averages (18% false alarm, $1 cost at +15%) lean on 10/20-day blocks of one 60-day window that mean-reverts. Independent days: 31% false alarm, cost $7.3; with drift up to 40%. Use these as the honest figures.
- Caught, independent days no offset: dies day 30 97%, gain $56; day 60 91%, gain $31. Mix: 88% / $70, 79% / $42.
- Real Underdog 24-25 and 25-26: only cost money ($2 and $15 flat; $16 and $31 ladder); 25-26 paused in 79% of pairings, all false.
- No rule sees one dead set of six. Not proposed for deployment; owner may choose it as insurance.
- (My first normal-day check used sd 8.54 for all worlds; at +15% the rescaled sd is 7.06, so its 70% was too high.)
## PROXY11 - done 12-28. Agent's figures, not re-checked
- NEGATIVE: no stand-in tracks PP3P, PP4F, F2, F3 (overlap 4-23%, daily corr -.09 to +.18). Past seasons say nothing for or against them: four of six live sets rest on ~60 days, no spring or playoff evidence.
- UD sets real on 3 seasons: UV2 +9/+10/+25, UVF4 +24/+33/+61. Plan on past-season figures; after Dec 27: UV2 +10/+4, UVF4 +30/+6 (24-25/25-26).
- PP anchor legs hit 59.9% where DK+FD say 52.7%: the edge, if real, sits in what Sleeper/Fliff know beyond the books.
- No stable slate-size pattern. Next: SHADE11 (is that gap the source, and is it predictable).
## OFFER11 - done 12-28. Doc pushed by agent (9baf358). Agent's figures, not re-checked
- NO GAIN: 115 menu cells, 1 passed (chance level 20%). Six slip overlays, none with interval above 0 on live sets; best "line better than usual book" +2.0 [-2.9,+7.0].
- PAPER at most: Sleeper S1 fallback, promote newly added stat +7.7 [+0.3,+15.5], one of ~42 reads, second half small.
- Lead: books split on a line -> residual vs p_win z 3-4 in 25-26 -> SPLIT11 (which books on which side, inside p_win).
- player_period_log gap known (loader ends 12-10).
## SHADE11 - done 12-28. Headline leg rates rechecked by coordinator (coord/anc.py)
- PP anchor legs hit ~59-60% while app price says 53.4% and consensus 52.7%; break-even 55.0%. No stored price explains it. Rank 11-20 legs drop to ~51%.
- Shade vs DK+FD is real but tiny and vanishes against all-book consensus. Not modelable; no past stand-in. Blended rankings all worse than live.
- Agent's judgement: P(true leg rate > 55%) 50-60%; plan on 54-56% = PP ROI near zero to slightly positive, not +34%.
- Settle: closing-price capture near tip for anchor legs, 2-3 weeks. NEEDS OWNER OK (shared Odds API credits / production capture). Or ~2 months graded legs.
## DISC11 - done 12-28. Doc pushed by agent (b79cb7f). Agent's figures, not re-checked
- NO GAIN adopted. p_win well calibrated by line type, skew, zero-heavy stats. Count model only helps when fitted on zero-heavy stats (pooled log loss -6.5e-4 [-9.0,-3.9]; dev flat).
- PAPER: Fliff favourites (F3) re-ranked with zero-heavy blend +9.5 [-3.6,22.6], 50 days. PAPER: UV2 drop legs marked down +2.9 [0.2,5.8], 1 of ~150 variants, val ~0.
- Next: LOWCNT11, separate low-count value pool across apps.
## Waiting on owner (asked 12-28 ~06:05 UTC): PrizePicks sets A keep / B flat $1 / C paper; OK for closing-price capture (~10 Odds API credits a day, exact cost to confirm). NOTHING changes until he answers.
# Forever backlog (coordinator). Status: OPEN / RUNNING / CLOSED
1 DISC11 count-shape pricing: discreteness, integer vs half lines, zero inflation, skew, mean vs median - CLOSED (no gain; two PAPER)
2 POOL11 hierarchical pooling of residual edge; which live sets are real; when to retire or scale a set - CLOSED (no ranking gain; pause rule PAPER, needs owner)
3 OFFER11 which legs get offered: selection, rounding, who copies whom, first listing, thin menus - CLOSED (no gain)
4 PROXY11 PP anchor and Fliff favourites rebuilt from sportsbooks on 24-25 and 25-26, and playoffs - CLOSED (stand-ins fail; 4 of 6 sets have 60 days only)
5 Gemini new-angle pass (quota error 429 at 05:15 UTC 12-28, retry each check) - OPEN
6 COMBO11 joint model of two stats of one player (copula) for combo props - RUNNING
7 Quarter-1 / first-half markets as their own rank family (small lines, separate model) - OPEN
8 Rank by probability that p_win is right (conformal selection), not by p_win - OPEN
9 Leg reuse across apps: same leg on two apps, exposure vs edge - OPEN
10 Dynamic number of legs by available edge that day - OPEN (partly covered by EV quota)
11 Foul rate / referee crew effect on low-count stats - OPEN (check crew data is pre-tip)
12 Live forward evidence: tracker rules R76-R85 plus live X2 results, weekly - RUNNING from 12-28
13 LEGMON11 leg-level live monitor: hits minus claimed probability on every candidate leg - CLOSED (no gain; season-to-date pause rule blind to fading)
14 FADE11 rolling-window pause rule for a fading edge, pooled and per app - CLOSED (PAPER; insurance only, costs in real UD seasons)
15 Near-tip sharp price move toward/against the pool's legs as an outcome-free edge monitor - BLOCKED (no 26-27 close snapshots; predicted CLV already no gain, SHARP9)
16 SHADE11 where the PP anchor and Fliff edge comes from: Sleeper/Fliff price minus sportsbooks - CLOSED (edge unexplained by any price; closing-price test needs owner)
17 SPLIT11 when books split on a line: which books on which side, fed into p_win - RUNNING
18 UNDER11 PrizePicks Under lean, three seasons, multi-season PP set - RUNNING
19 CLOSECAP closing prices of the day's anchor legs, capture design + credit cost - NEEDS OWNER
20 LOWCNT11 low-count legs value pool, all apps, zero-heavy blend against each app's price - RUNNING
