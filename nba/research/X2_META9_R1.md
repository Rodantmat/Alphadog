# X2 META9 R1 - learning directly on leg outcome, leg value and slip value (round 9)

Research only, paper only, NBA. Script `nba/research_x2_meta9.py` (main run; batch 2 with env `BATCH2=1`). Tables `nba_research.x2_meta9_out`, `x2_meta9_b2`, `x2_meta9_smoke` (smoke, can be dropped). 2026-27 has been read many times; none of it is untouched.

## Verdict
No learner beats the current Underdog rule or finds a PrizePicks / Betr set. Fliff: nothing beats the published rank. Sleeper: one paper-only candidate, a plain blend with a win-chance floor, above S1 in both halves but not significant after the search. No set reaches >30% to Nov 8 and >45% from Nov 9 with evidence.

## Method
- Base of every comparison: f2.1 win chance x multiplier (p_win / break-even), same days, one leg per player. On Underdog Lower this is the UV rule (main run UV 2-pick 26-27 +28.9 [7,49] here, +25.4 in X2_SLATE8; Flex-4 +77.6 [34,131] here, +64.5 there: other pairing and builder settings).
- Monthly expanding walk-forward, from 2024-12. Dev = 2024-25 + 2025-26 to 01-31; val = rest of 2025-26; then 2026-27. Sleeper / Fliff: 2026-27 only, H1 / H2.
- 1,090,047 legs, 5 apps, 63 rankers, 1,890 leg cells + 800 day-abstention cells; batch 2 about 47 scores x Underdog / Sleeper / Fliff. Day-clustered bootstrap; family-wise outcome shuffle (200); random-ranker control.
- Closed earlier and not rerun: plain per app/side ML on features (LEGRANK), residual and offset models (RESID, MODEL, FINAL), per-stat distributions / NB / zero-inflated / quantile (MLPRED, DIST), correlation slip builder (CORR7), signals and day gates (SIG8, SLATE7), Underdog isotonic recalibration (UDCAL8).

## Ledger
Differences are leg ROI points against the base, top 10 per day, with 95% intervals. "Best" = the PP/UD/BE cell with the highest worst-of-three. "Sig" = cells whose 26-27 interval is wholly above / below zero.

|Angle|Variants|Mean diff PP/UD/BE dev / val / 26-27|Best cell: dev; val; 26-27|Sig 26-27 up/down|Verdict|
|-|-|-|-|-|-|
|Stacking f2.1 with other rankers and features (logit, offset; top-weighted, top-only)|8|-0.1 / +1.3 / -3.9|UD UO rank stack +1.9 [-1,4]; +1.0 [-4,6]; +7.5 [-3,17]|0/10|NO GAIN|
|Boosting with f2.1 offset (monotone, free, no offset)|4|+0.3 / +1.1 / -1.6|PP UO +0.6 [-3,5]; +3.5 [-2,9]; +3.0 [-4,9]|0/2|NO GAIN|
|Value target (net return of the leg), L2 and Huber|3|-1.0 / +1.6 / -2.8|PP UO +0.5 [-4,5]; +0.4 [-6,6]; +2.0 [-5,9]|0/3|NO GAIN|
|Recalibration per app x side x stat (Platt x2, beta, isotonic)|4|-1.8 / +0.4 / -1.6|PP UO -0.1; +0.7; -0.2|0/0|NO GAIN|
|Bagged-model lower / upper bound|4|-2.2 / +0.7 / -4.1|PP U +0.2; +4.5; +0.8 [-5,7]|0/4|NO GAIN|
|Model disagreement: lower bound, veto, only-disagree|11|-1.6 / +0.9 / -0.8|UD UO +2.0 [-2,6]; +0.8 [-4,6]; +1.0 [-8,9]|1/2|NO GAIN|
|Closing-line move as ML target (2024-26 window vs close)|4|0.0 / +1.7 / -0.3|BE U +0.8 [-2,4]; +2.2 [0,4]; +1.5 [-1,4]|0/1|NO GAIN|
|Direct top-k ROI weight search (learning to rank within a day), top 5/10/20 and a stability penalty|4|-1.6 / +0.1 / -8.8|BE U +3.7; +0.5; -1.2|0/12|NO GAIN (overfits; hurts 26-27)|
|Ensembles: mean, geomean, median, min, max, pairs, rank averaging|18|+1.1 / +1.4 / -2.4|PP UO p_win+market +1.0 [-1,3]; +1.0 [-3,5]; +1.5 [0,3]|0/7|NO GAIN (PP/UD/BE)|
|Day abstention (play only if n legs clear EV threshold)|800 cells|kept-day ROI minus all-day ROI, best dev pick per app/side: dev +3.5..+5.4; val -3.8..+2.0; 26-27 -0.2..+0.6 (26-27 keeps 95-100% of days)|-|-|NO GAIN|
|Random ranker (control)|1|-8.2 / -4.5 / -9.8|-|0/4|control behaves|

Family-wise shuffle, PP/UD/BE: several dev cells pass (p < .05); the smallest val p is about .10 and the smallest 26-27 p about .29 in the main run (batch 2 has one Underdog cell at p .01 over a losing base, below). Dev wins do not carry.

Probability quality (log-loss gain vs f2.1, x 1e-4): best is the mean of f2.1 + stack + boost + recalibration: dev -0.1, val +1.9, 26-27 +1.2. Nothing material.

Closing-line move: predictable only weakly (correlation .085-.098 per app-season; top vs bottom predicted decile differ by 0.6-0.9 probability points of move). Hit rate bottom / top decile: PrizePicks .495/.518 and .502/.515, Underdog .497/.507 and .488/.508, Betr .480/.523. Too small to pay.

Dev-chosen variants as slips, 26-27: Underdog st_rank_pool 2-pick +9.4 vs base +28.9, Flex-4 +20.2 vs +77.6. PrizePicks chosen ensembles: 2-pick and Flex-4 -7 to +2. Betr st_rank_pool 3-pick +18.7 [-12,55] vs base +16.0.

## Batch 2 (from the first batch's finding)
Finding: on Sleeper and Fliff, f2.1 x multiplier picks long multipliers (hit 37-41%, about -6% per leg) and almost any averaging helps. So: multiplier exponent 0-1.5 x blend weight with baseline p_base 0-1 (30), multiplier caps, win-chance floors, anchor/market blends, and a walk-forward daily chooser (`wf_day` best past cell, `wf_avg` mean of the five best). Compared with the elected lists (`x2_fs_picks` A_pub) on the same days.

|Angle|Result (2-pick slips, 26-27)|Against chance / current|Verdict|
|-|-|-|-|
|Underdog exponent / cap / floor / blend|best on H1 then H2: 2-pick `wf_avg` +52.5 to -0.6; UO floor .55 +31.3 to +9.5 (base H2 +4.5 / +16.7)|UO floor .55 leg p_family .01 vs a base that loses on UO|NO GAIN: keep UV|
|Fliff exponent / cap / floor / blend|fixed cells top out at floor .5 blend +27.2 [5,48] vs published +33.4 [10,58]|no fixed cell beats published|NO GAIN|
|Fliff walk-forward exponent (`wf_avg`)|U +49.9 [21,78], UO +50.4 [16,85] on 33 days (all after Nov 9); published +31.1 / +33.5 from Nov 9 on 47-day list|leg level, same days vs published: -2.7 [-13,7] U, +0.7 [-10,10] UO|NO GAIN at leg level; slip gap is from other days and pairing|
|Sleeper blend (p_win+p_base)/2 x multiplier, floor p_win >= .45 or .50|see risk rows|leg level vs published U: +8.3 [-2,18] (H1 +9.5, H2 +7.1); family p .41; `wf` choosers fail (-10, -13 vs published)|PAPER TRACK, not adopt|

## Risk rows: the Sleeper candidate (Lower, top 10, $5, 26-27, 53 days)
"pub" = the current published list, Lower, same days.

|Set|slips/d|ROI % [95%]|H1 / H2|to Nov 8|from Nov 9 [95%]|max DD $ median / 95th|losing runs 1st/2nd|losing days %|drought|
|-|-|-|-|-|-|-|-|-|-|
|2-pick, floor .45|2.9|+29.4 [3,58]|+31.3 / +27.3|+12.5|+35.0 [1,69]|55 / 93|4 / 3|45|3.5|
|2-pick, floor .50|2.9|+25.4 [5,48]|+16.2 / +35.5|+9.6|+30.8 [4,60]|54 / 86|3.5 / 3|42|3|
|2-pick, pub (current S1)|2.9|+7.1 [-12,27]|+16.3 / -2.7|+3.9|+8.1 [-13,31]|87 / 122|5.5 / 4|49|4|
|3-pick, floor .45|1.9|+48.1 [-7,119]|+69.9 / +20.8|+27.6|+54.7 [-13,148]|77 / 120|6 / 5|66|6|
|3-pick, pub|1.9|+23.3 [-11,62]|+39.5 / +4.2|+21.4|+23.9 [-16,70]|100 / 127|8 / 5|64|8|

Both-sides version of the 2-pick: floor .45 +19.5 [-4,45], floor .50 +22.6 [2,45], pub +6.0 [-13,25]. Bankroll: at least the 95th-percentile drawdown plus a day's stake (about $110 for the 2-pick).

Why paper only: one season, two months; chosen among about 47 scores; family-wise p .41; correlation of H1 and H2 ROI across scores is only 0.19 (U) and -0.11 (UO), so the H1 pick holding in H2 is weak evidence; below the >30 / >45 bar. The effect on a portfolio was not computed. It would replace S1 only.

## Checks
- Settlement self-check passed (run start). Random-ranker control negative.
- Independent SQL recompute, Sleeper Lower top 10, 10-20 to 12-25: base -6.0% per leg (script -6.2), 50/50 blend +5.5% (script +5.6); 620 legs, 62 days.
- Three slips by hand, 2026-12-19, floor .45 legs against `nba_stats.player_game_log`: Claxton U17.5 pts+reb (6+4=10, W) + Sexton U1.5 threes (0, W) = 1.84 x 2.15, $5 pays $19.78; Claxton + Kessler U2.5 1Q reb (graded W) = $19.60 (1.84 x 2.13); Claxton + Reaves U11.5 reb+ast (4+8=12, L) pays 0. The 1Q leg's stat was not re-checked (period table ends 12-10). These are pairs of the listed legs; the builder's own pairings are random and not stored.

## Not testable from stored data
Multiplier effects on Underdog before 2026-27 (stored multipliers are 1.0 placeholders); closing-line target in 2026-27 (no close snapshot); more than one season for Sleeper / Fliff.
