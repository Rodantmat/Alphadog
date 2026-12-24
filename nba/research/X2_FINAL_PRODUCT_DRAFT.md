# X2 FINAL PRODUCT - LIVING DRAFT

Written 2026-12-24 (about 19:45 UTC). Updated 2026-12-24 about 20:55 UTC. Research only. Nothing here places a bet or changes a live system.

**Labels.** `VI` = verified independently (second derivation or recompute from raw legs). `REP` = reproduced (stored result table matches the doc). `SS` = single study. `UV` = unverified. `PH` = placeholder, waiting for a stream.

**Terms.** Seasons are written 24-25, 25-26, 26-27. ROI is percent of stake. `[a, b]` is the interval as given by the source doc (mostly 90%). "Top20" means the 20 best-ranked legs of each day.

**How to read.** A later verification beats an earlier headline. All such corrections are in Appendix A.

## Does anything meet your ROI bar? NO.

- Bar: above 30% early season (to Nov 8), above 45% from Nov 9; 25-30% is a target, not a floor.
- PrizePicks, Underdog, Betr: nothing is near it.
- Only Fliff 2- and 3-pick slips are printed above it (+35.2, +50.4, 2026-27). The independent attack is now in (X2_FS_R1): **no proven, live-reproducible edge at or near the 30-45% target on Fliff or Sleeper.** One season, price-dependent; December alone 2-pick +20.0% to +20.3% with interval including zero and not surviving the number of cells tried. An independently written model on the same legs gets about -2%. Its judgment (not a measurement) of the true Fliff 2-pick value: about +8% per slip, range -15 to +35; Sleeper about 0.
- Nothing is certified for money. No forward pick stored before tip is known.

---

## 1. One-page summary

### Your targets (X2_OWNER_DIRECTIVES, exact words)
- 12-19: "ROI targets: above 50% per slip strategy, or at least above 25-30%; ideally 80-100% if the data allows."
- 12-20 (x2 wording): "the 25-30% ROI is a TARGET, not a floor".
- 12-22 23:36: "Over 30% until November 9 and over 45% after November 9, holding positivity on the 25/26season is a a plus."
- 12-22 14:04 (x2 wording): "a slip qualifies only if positive in 2025-26 AND 2026-27".
- 12-19: "Final election balances high ROI with VERY LOW FRUSTRATION: a small number of losing days, low drawdown, minimal droughts."
- 12-19 and 12-24: 6 to 30 slips a day, higher side preferred (25-30). 12-24 12:47: "The amount of slips is not mandatory but ideal".
- 12-24 12:25: "The only must is strong and reliable ROI!"

### Scorecard against those targets

| Target | Result today | Status |
|---|---|---|
| ROI above 45% (from Nov 9) | Nothing with a usable sample | Not met |
| ROI above 30% (to Nov 8) | Nothing with a usable sample | Not met |
| ROI 25-30% | Only small-sample or grouping-dependent slip cells | Not met |
| Positive in 25-26 AND 26-27 | Some leg selections, small (about +1 to +9); mostly intervals include zero | Partly |
| 25-30 slips a day | PP/UD/Betr about +3% (interval includes zero); five apps +16.6% on 2026-27 only, resting on Fliff | Not met |
| Low drawdown, short streaks | Best measured: 28-37% losing days, streak 3-5, on PP/Betr top lists (26-27, 61 days) | Partly, short sample |
| Forward evidence (pick stored before tip) | None yet | Not started |

### What is proven
- The market line is a better forecaster than our models, old and new (VI/REP). A second, independent engine is level with baseline v2.1 and also behind the line (X2_MLPRED_R1, SS).
- The old final numbers carried almost no information on posted lines (SS).
- Official void rules leave LESS results unchanged and improve MORE by 0.76 to 1.38 points (SS).
- Betting all regular legs blind loses on every app and side (VI for PP Under 26-27).
- Only about the top 10 LESS legs a day per app keep a same-sign edge; ranks 11-30 are about break-even (X2_DEPTH_R1, REP). No ordering extends this.

### What is not proven
- No rule is certified for money.
- PP/UD/Betr portfolios: none reliably positive out of sample at any slip count (X2_PORT_R1, REP).
- PrizePicks leg edge leans on whole-number lines (VI). At slip level the half-point variants differ by less than their intervals.
- Planning range for slip ROI stays about -5 to +10%.

### Best things found (none meets your bar)

| App | Candidate | 24-25 | 25-26 | 26-27 | 26-27 sample | Label |
|---|---|---|---|---|---|---|
| PrizePicks | Unders top20, whole lines allowed (leg ROI, pre-official) | +1.6 | +2.0 | +4.2 [-0.8, 8.5] | 1,114 graded, 62 days | VI |
| PrizePicks | same, official settlement, to 12-22 | +0.5 | +2.0 | +5.0 [0.3, 9.3] | 1,096 graded | REP |
| PrizePicks | Unders top10, official, to 12-22 | +0.8 | +3.0 | +8.8 [0.7, 16.5] | 548 graded | REP |
| PrizePicks | same top20, half-point lines only | -1.3 | +0.2 | -0.1 | 1,189 graded | VI |
| Betr | top5 Unders (reduced all-LESS table) | +5.8 (dev) | +3.6 (val) | +9.5 [-1.9, 20.7] (test) | 249 graded, 55 days | VI |
| Underdog | top15 Unders | +0.4 | +4.1 [0.9, 7.5] | +0.7 [-6.2, 7.4] | 835 | REP |
| Sleeper | 2-pick Max, top 10, price-aware (slip ROI) | - | - | +11.6 [-4.5, 29.3] | about 2 months | REP, lead only |
| Fliff | 2-pick Max, top 10, price-aware (slip ROI) | - | - | +35.2 [13.2, 58.9]; Dec +20 (interval includes zero) | about 2 months | not proven (X2_FS_R1) |

For Betr, "dev / val / test" are the study's own periods, not exactly the three seasons.

---

## 2. Prediction machine status

### 2.1 Old projections vs the line (X2_PROJ_ERROR, 3 seasons, 254,986 main-line legs, SS; points REP)

MAE, lower is better.

| Stat | Line | Old baseline | Old final | Season mean |
|---|---|---|---|---|
| Points (n 35,982) | 5.000 | 5.285 | 5.010 | 5.285 |
| Rebounds | 2.147 | 2.263 | 2.152 | - |
| Assists | 1.788 | 1.885 | 1.795 | - |
| PRA | 6.239 | 6.741 | 6.245 | - |

- Old baseline on posted lines: AUC .50-.51, calibration slope .02-.10. Market: AUC about .52, slope about 1.
- Best blend weights: market .96, baseline .03.
- Side picks hit 50-52.5%.
- X2_BASELINE_AUDIT: 26-27 PrizePicks regular legs, spread of probability fell from .134 (baseline) to .012 (final), correlation with results about 0 (SS).

### 2.2 Baseline v2 vs old vs line, 26-27 regular lines (table `x2_baseline_v2_eval`, formula v2.0, SS, no doc yet)

MAE on rows that have an old projection. "Core" uses box scores only. "Day" adds the injury report.

| Stat | Old | v2 core | v2 day | Line |
|---|---|---|---|---|
| Points (n 5,797) | 5.176 | 5.004 | 4.963 | 4.911 |
| Rebounds | 2.060 | 1.968 | 1.968 | 2.005 |
| Assists | 1.657 | 1.585 | 1.581 | 1.615 |
| Steals | .826 | .760 | .759 | .870 |
| Blocks | .818 | .742 | .748 | .852 |
| Turnovers | 1.131 | 1.088 | 1.090 | 1.123 |

v2 day vs line, all regular lines, by season (MAE core / day / line):

| Stat | 24-25 | 25-26 | 26-27 |
|---|---|---|---|
| Points | 5.263 / 5.238 / 5.149 | 5.049 / 5.020 / 4.944 | 5.017 / 4.969 / 4.920 |
| Rebounds | 2.363 / 2.352 / 2.366 | 2.196 / 2.186 / 2.209 | 1.972 / 1.970 / 2.008 |
| Assists | 1.907 / 1.913 / 1.917 | 1.857 / 1.848 / 1.853 | 1.591 / 1.586 / 1.616 |
| PRA | 6.571 / 6.538 / 6.359 | 6.400 / 6.344 / 6.194 | 6.366 / 6.308 / 6.182 |

A model that beats the line on MAE for low counts (rebounds, steals, blocks) has not beaten it on betting. The line is a price point, not a mean, so low counts flatter a mean projection.

### 2.3 Calibration and ranking on posted lines (v2.0 eval, SS)

| App, season | Slope old / v2 core / v2 day / market | AUC old / v2 day / market | Log loss old / v2 day / market |
|---|---|---|---|
| PrizePicks 24-25 | .019 / .074 / .119 / 1.076 | .504 / .513 / .519 | .739 / .704 / .693 |
| PrizePicks 25-26 | .061 / .132 / .164 / .892 | .511 / .514 / .517 | .736 / .704 / .693 |
| PrizePicks 26-27 | .021 / .208 / .249 / 1.237 | .501 / .519 / .523 | .741 / .701 / .692 |
| Underdog 25-26 | .062 / .053 / .071 / 1.187 | .512 / .513 / .521 | .735 / .705 / .692 |
| Underdog 26-27 | .145 / .207 / .246 / .742 | .526 / .522 / .522 | .735 / .702 / .692 |
| Sleeper 26-27 | .131 / .597 / .649 / 1.142 | .524 / .547 / .559 | .732 / .695 / .687 |
| Fliff 26-27 | .142 / .472 / .581 / 1.162 | .524 / .547 / .559 | .728 / .692 / .687 |
| Betr 25-26 | .096 / .063 / .087 / .830 | - | - |
| Betr 26-27 | .049 / .266 / .351 / 1.174 | .507 / .525 / .536 | .733 / .696 / .689 |

- v2 is clearly better than old. The market is still ahead on log loss everywhere.
- On box scores (not on lines) calibration is honest: a "70%+" group said 78.4% and hit 78.4% (X2_THIN_R1); full-game slope 1.01 (X2_DIST_R1). SS.

### 2.4 What the line knows that we do not
- Minutes and teammate news. Minutes error: old projection 4.74 vs last-5 average 4.59 (X2_PROJ_ERROR, SS).
- Given actual minutes, the line-vs-baseline gap shrinks from .167 to .011 (X2_PROJ_ERROR, SS).
- X2_AVAIL_R1 (n 45,305): minutes MAE old 4.908, last-5 4.757, injury-aware at line time 4.381, later cut 4.369, oracle 4.301. This closes 53% of the old-to-line gap. Main lines: MAE line 4.324 vs ours 4.455 (n 234,675). Blending adds 0.
- Lead only: "model minutes up 4 or more" hit .554 (25-26) and .672 (26-27). Not certified.
- **What the line knows (X2_DISTILL_R1, REP).** Gap = line minus baseline, main props, 2026-27: own data explains about 20% (20-28% across periods); adding line history about +14-16 points (36%); later injury news about 1 point; spread/total about nothing; about 57-63% unexplained. The history correction improves log loss (-0.0047) and MAE (-0.024) on main props, makes thin props worse, and **does not improve the top picks**.
- **Later cut-offs and lineups (X2_LATE_R1, REP).** Gap to the line 2026-27: standard cut -0.068, tip-30 -0.067, tip-30 with actual starters -0.055. Minutes MAE 4.470 / 4.388 / 4.266. Boards are captured about 16:20 ET; 91% of PP legs are still usable at 17:30, about 28% at 20:00. No late-news bet rule held.
- **Minutes (X2_R6TEST_R1, REP).** 45% / 48% / 51% of losing PP LESS top-20 legs had 4+ minutes above expectation (dev / val / 26-27). With actual minutes ROI would be +44 / +38 / +47%: a ceiling using future information, **not** attainable. All other ideas in that round failed. Minutes upside-risk model: PH (X2_MINRISK_R1).

### 2.5 Certification and "same formula every day"

Current formula is **v2.2 for the full history** (table check 20:54 UTC).

| Item | State | Label |
|---|---|---|
| X2_BASELINE_V2.md says | v2.0 NOT certified; v2.1 replay 42 of 42 identical; "v2.2 removes that rule; its rebuild started 19:51 UTC and must pass the same replay". **It does not state that v2.2 is certified** | SS |
| v2.2 history (`x2_baseline_v2_runs`) | ok, 254,064 rows, 20:20 UTC | REP |
| v2.2 rows | CORE 127,126 (486 dates, to 12-25); DAY 127,192 (485 dates, to 12-23) | REP |
| v2.2 replay | 46 runs ok, 0 value differences, 0 unequal rows | REP |
| v2.2 refit check (2026-11) | 0 differences | REP |
| v2.2 live 12-25 CORE | written 20:22 UTC | REP |
| Scorecard | v2.0 only | SS |
| Read by live P1/P2/P3, final scoring, slip screen | No | SS |
| Daily x2 scoring (X2_DAILY_SCORING) | wired, additive; history = live identical on 5 dates with the same inputs; still on the `x2_base2` baseline | SS |

- PH: certification statement for v2.2.
- **Price timing:** on 12-23 sportsbook quotes are stamped 21:25-21:26 UTC, after the app boards (21:18-21:22). Under the strict rule 14,348 of 20,696 priced legs lose their price (max HP difference .118). The back data used the later prices, so price-based back-tests may not be available live. PH: X2_STRICT_R1.
- **12-25:** first tip 17:00 UTC; the automatic chain will probably score after it, so that game is at risk.

### 2.5b Second prediction engine (X2_MLPRED_R1, REP)

| 2026-27 | v2.1 | New engine | 50/50 blend | Line |
|---|---|---|---|---|
| Minutes MAE | 4.428 | 4.415 | 4.407 | - |
| Points MAE, all rows | 4.471 | 4.487 | 4.471 | - |
| Half-point points MAE | 5.016 | 4.997 | 5.002 | 4.944 |
| Half-point PRA MAE | 6.304 | 6.305 | 6.295 | 6.175 |

Engine level with the baseline; blend 0.1-0.3% better CRPS (not pre-registered); line ahead on points and combos; 0 of 81 LESS cells above zero on ten main props. PrizePicks top20 26-27: blend -2.2 [-6.8, 2.5], v2.1 -3.7. Recommendation there: keep v2.1-line formula; more modelling on the same inputs looks close to exhausted.

### 2.6 New final scoring (X2_FINAL_R1, built on the x2_base2 prototype, not v2; SS)

| Season slice (log loss, lower better) | Design c | Market recalibrated |
|---|---|---|
| slice 1 | .64140 | .64167 |
| slice 2 | .59482 | .59555 |
| slice 3 | .60204 | .60527 |

The ranking gain is only on unpriced markets. It was not reproduced for the new markets (X2_NEWMKT_R1) and the profit bands were not confirmed (X2_VERIFY_R1). Slice names: see X2_FINAL_R1.

---

## 3. Leg-level results per app and side

### 3.1 Break-even per leg

| App / slip | Break-even hit rate |
|---|---|
| PrizePicks Power 2 / 3 / 4 / 5 / 6 | 57.74 / 55.03 / 56.23 / 54.93 / 54.66% |
| PrizePicks Flex 3 / 4 / 5 / 6 | 57.74 / 55.03 / 54.25 / 54.21% |
| Underdog 2-pick / selection study | 53.45 / 53.58% |
| Betr standard / all-LESS reduced | 55.03 / 56.65% |
| Sleeper, Fliff | 1 / multiplier, per leg |

### 3.2 All regular legs, flat, official settlement (X2_SETTLE_R1; SS; PP LESS REP, 26-27 VI)

| App | LESS 24-25 / 25-26 / 26-27 | MORE 24-25 / 25-26 / 26-27 |
|---|---|---|
| PrizePicks | -7.02 (83,085) / -6.19 (101,879) / -6.03 (57,453) | -9.96 / -10.70 / -11.02 |
| Underdog | -4.14 / -3.46 / -3.00 | -9.24 / -9.94 / -10.90 |
| Betr | - / -5.79 / -6.04 | - / -12.13 / -14.67 |
| Sleeper | - / - / -8.55 | - / - / -14.16 |
| Fliff | -5.84 (one figure) | -12.32 (one figure) |
| Fliff sportsbook | -5.47 (one figure) | -13.56 (one figure) |

26-27 PrizePicks Under hit rate: .5171.

### 3.3 Frozen selections, official settlement (X2_SETTLE_R1, REP where marked in 1)

| App | Selection | 24-25 | 25-26 | 26-27 [interval] (n) |
|---|---|---|---|---|
| PrizePicks | LESS top10 | 0.78 [-3.2, 4.8] (1,978) | 2.96 [-1.1, 6.9] (1,929) | 8.76 [0.7, 16.5] (548) |
| PrizePicks | LESS top20 | 0.51 | 1.99 | 4.95 [0.3, 9.3] (1,096) |
| PrizePicks | R23 rule | -1.54 | -0.65 | 13.59 [5.3, 21.6] (548) |
| PrizePicks | R25 new markets MORE top5 | - | - | 15.13 [4.9, 25.3] (262) |
| PrizePicks | MORE top20 | -3.51 | 0.38 | 0.76 |
| Underdog | LESS top15 | 0.44 | 4.10 [0.9, 7.5] (3,001) | 0.65 [-6.2, 7.4] (835) |
| Betr | top5 | - | 4.45 [-1.6, 10.5] (809) | 9.47 [-1.5, 21.1] (249) |
| Betr | MORE top5 | - | -2.29 | 5.82 |

The 26-27 highs (13.6, 15.1) are picked from many rules on 61-62 days. Do not treat them as edges.

### 3.4 Whole lines vs half-point lines

**PrizePicks / Betr, half-point only with the list refilled (before > after, official, X2_SETTLE_R1, SS):**

| Selection | 24-25 | 25-26 | 26-27 |
|---|---|---|---|
| PP top10 | 0.8 > -3.2 | 3.0 > 1.2 | 8.8 > 1.5 |
| PP top20 | 0.5 > -2.5 | 2.0 > 0.1 | 4.9 > 0.6 |
| PP R23 | - | - | 13.6 > 12.8 |
| PP R25 | - | - | 15.1 > -4.1 |
| Betr top5 | - | 4.4 > 4.0 | 9.5 > 7.1 |

**X2_VERIFY_R2 (pre-official grading, VI):**

| Test, PrizePicks | 24-25 | 25-26 | 26-27 |
|---|---|---|---|
| top20, whole allowed | +1.6 | +2.0 | +4.2 |
| top20, half-point only | -1.3 | +0.2 | -0.1 |
| refined top10, half-point only | +0.3 | +1.2 | +0.7 |

- Betr top5 half-point only, 26-27: +7.1 [-3.2, 17.4].
- Whole lines push 16-19% of the time. Counting a push as a loss: original -1.8, refined +2.3.
- Whole lines have no general hit-rate advantage. When a tie steps the slip down, a whole leg is worth less (X2_SETTLE_R1: flat 4.7 vs 5.1; 3-pick Power value 8.7 vs 16.1).

### 3.5 Rank depth (26-27, PrizePicks Unders, X2_VERIFY_R2, VI)

| Legs per day | 5 | 10 | 15 | 20 | 30 |
|---|---|---|---|---|---|
| Original ranking | +6.0 | +8.0 | +4.6 | +4.2 | +2.4 |
| Refined ranking | +7.3 | +8.1 | +4.2 | +3.9 | +2.4 |

**All apps and seasons (X2_DEPTH_R1, LESS, one leg per player a day, flat ROI 24-25 / 25-26 / 26-27; REP):**

| App | Top 10 | Larger depth | Distinct players in season at larger depth | Verdict |
|---|---|---|---|---|
| PrizePicks | +0.8 / +3.0 / +8.8 | top30: 0.0 / +0.9 / +3.0 | 392 / 419 / 317 | ranks 21-30 lost in all 3 seasons |
| Underdog | +2.0 / +4.9 / +5.1 | top30: +0.5 / +1.9 / +1.5 | 421 / 415 / 304 | ranks 11-20 about zero |
| Betr | - / +3.4 / +1.6 | top25: - / +2.1 / +1.0 | - / 366 / 260 | 2 seasons |
| Sleeper (top 20) | - | - / - / -4.4 | 263 | no edge at any depth |
| Fliff (top 20) | - | - / - / -1.5 | 270 | no edge at any depth |

No app or depth has a 95% lower bound above zero in every season (all seasons pooled, Underdog top10 is +3.6 with lower bound +1.0; my query). MORE: only Betr top 5 passes (+3.9 / +6.9).

**Slip capacity a day (one leg per player per app; each leg once / twice; full 2026-27 slates, arithmetic only):**

| Legs per app | 2-pick | 3-pick | 4-pick | 5-pick | 6-pick |
|---|---|---|---|---|---|
| 10 (where the edge is) | 5 / 10 | 3 / 6 | 2 / 5 | 2 / 4 | 1 / 3 |
| 20 | 10 / 20 | 6 / 13 | 5 / 10 | 4 / 8 | 3 / 6 |
| 25 (Betr) | 12 / 25 | 8 / 16 | 6 / 12 | 5 / 10 | 4 / 8 |
| 30 (PP, UD) | 15 / 30 | 10 / 20 | 7 / 15 | 6 / 12 | 5 / 10 |

Top 10 on three apps = about 9 three-pick slips a day (18 with legs twice). The pre-registered depths give 28 (56), with diluted ROI and repeated players across apps.

### 3.6 Other leg findings by app

| App | Finding | Number | Label |
|---|---|---|---|
| PrizePicks | all Unders / market-only ranking (26-27) | -6.1 / -2.3 | SS |
| PrizePicks | goblin and demon at real quotes, MORE | demon -33.8, goblin -5.0 | SS |
| PrizePicks | mirror Over selection 26-27 | +0.1 | SS |
| Underdog | mirror selection 26-27 | +3.6 [-2.5, 9.6] | SS |
| Underdog | unpriced pool U1, December | +2.0 [-8.7, 12.1], 202 legs | REP |
| Sleeper | mirror 26-27 | -4.7 [-8.9, -0.5] | SS |
| Sleeper | fantasy Unders S5, December only, about 14,800 cells searched | +26.7 [12.0, 40.7], 102 legs; dev +8.6 | REP, not an edge |
| Fliff | mirror 26-27 | -1.8 | SS |
| Fliff | F1 pool, December | +7.7 [-9.0, 25.4] (7.3 after repair) | REP |
| Betr | dev / val / final | +5.8 / +3.6 / +9.5 [-2.3, 20.4] | SS |
| All | pooled defensive unpriced Unders top10, December | +19.8 [4.2, 35.3], 183 graded | REP, **not an edge** (all seasons: -1.5 to +1.9) |

---

## 4. Tested and did NOT help

| Tested | Result | Source |
|---|---|---|
| Layers on top of ranking | 250,544 cells, 0 of 15 rules with interval above zero; hurting layers found 6,792 times vs 89 helping | X2_LAYER2_R1 |
| Gates | No gated minus ungated above zero on 7 selections. Core gates only reduce losses on unranked pools (PP U -6.3 to -2.2, PP O -11.9 to -6.7, Betr U -6.4 to -3.4, Betr O -15.3 to -7.3) | X2_GATES_R1 |
| News timing | 0 of 368 cells positive in both seasons | X2_NEWS_R1 |
| Sharp line moves | 54-55% hit, which is break-even | X2_SHARPMOVE_R1 |
| Entry timing | PP -9.1 to -9.4 at all times; UD -6.4; Sleeper -11.2; Betr -8.4; 2 of 136 cells positive both seasons | X2_TIMING_R1 |
| Alternate lines | No cell survives multiple-testing correction; PP demon modelled +12.1 vs real -9.9 | X2_ALT_R1 |
| Player profiles | 0 of 10 rules above zero; projection gain at most 0.3% MAE | X2_PROFILE_R1 |
| Board profiles | No profile separates; 8 switch rules all include zero | X2_BOARDPROF_R1 |
| Bad-day rules | Bad days not predictable (46 features, correlation -.04) | X2_BADDAYS_R1 |
| Distribution shapes | Keep the current one | X2_DIST_R1 |
| Thin projection on lines | Beats v2 on 0 of 236 cells; 0 of 11 selections survive correction | X2_THINLINE_R1 |
| Residual features over price | No group beats the price (n 164,921 / 44,245) | X2_RESID_R1 |
| Period markets | Nothing survives; watch list only | X2_PERIOD_R1 |
| Untested-cell sweep | 298 cells, none above zero (19 of 285 positive) | X2_UNTESTED_R1 |
| Model ranking profit | None holds across periods | X2_MODEL_R1 |
| Low-count defensive Overs/Unders by hit rate | Loses on all five apps (PP -21.4 [-29.6, -14.0]) | X2_DEFENSE_R1 |
| Underdog Unders by edge; Sleeper +82% | Not supported; Sleeper result was a simulation artefact (-7% without it) | X2_STRESS_R1 |
| Line-gap betting | Not profitable | X2_LEADS_R1 |
| New ideas (R5) | None survives | X2_R5TEST_R1 |
| Pooled defence, all seasons | +1.9 [-1.5, 5.4] | X2_R5TEST_R1 |
| Step 4b fix (injury adjustment) | Defect real; fix gain tiny (log loss -.0008 all, -.0027 adjusted; 44,674 legs) | X2_STEP4B_AUDIT |
| Online projections | No public projection beats closing props | X2_ONLINE_R4-R6 |
| Blocks, arena, referee, star, calendar, line-move trading, best line across apps (14 variants) | None beats the plain ranking; playoffs Under is a watch item | X2_R6TEST_R1 |
| Signal defects fixed (minutes spread, injury time zone, traded team, rest gate) | No earlier conclusion flips; volatility and rest tests null. Injury 'cells to avoid' hold in direction (leads for avoidance, not an edge) | X2_SIGFIX_R1 |
| Later cut-offs, lineups, late-news rules | Little of the gap; no rule | X2_LATE_R1 |
| Thin projection on posted lines | 0 of 11 survive | X2_THINLINE_R1 |
| Line-gap correction as a re-ranker | No top-N gain | X2_DISTILL_R1 |
| Second ML engine | Level with baseline | X2_MLPRED_R1 |

---

## 5. Slips

### 5.1 Payout tables used

| App | Power (2,3,4,5,6 picks) | Flex |
|---|---|---|
| PrizePicks | 3 / 6 / 10 / 20 / 37.5x | 2: 0.5 miss tier; 3: 3/1; 4: 6/1.5; 5: 10/2/0.4; 6: 25/2/0.4 |
| Underdog (standard) | 3.5 / 6.5 / 12 / 20 / 35x | 3: 3.25/1.09; 4: 7.2/1.4; 5: 10/2.5; 6: 25/2.6/0.25 |
| Betr | 3 / 6 / 10 / 20 / 35x | dynamic 3/1, 6/1.5, 10/2/0.4, 20/1.5/1 |

The PrizePicks Flex list is as recorded in the study notes; its first entry (2/0.5) is its 2-pick Flex. In-app values are not all confirmed (section 7).

### 5.2 Structures, 2 to 6, season chosen on 25-26 then shown on 26-27 (X2_SLIPSIM_R1, half-point lines, SS)

Each cell is 25-26 > 26-27 ROI.

| Structure | PrizePicks top20 | Betr top7 (reduced table) | Underdog top15 (today's table) |
|---|---|---|---|
| Power 2 | -7.5 > -5.2 | -6.0 > 4.7 | 7.3 > 2.5 |
| Power 3 | 1.2 > -14.7 | 0.4 > 52.4 | - |
| Power 4 | 10.4 > -21.1 | -19.1 > 30.6 | - |
| Power 5 | 14.1 > 28.8 | -11.2 > 12.5 | - |
| Power 6 | 21.1 > -18.5 | 57.5 > 518.8 | - |
| Flex 2 | -13.8 > -12.0 | -15.2 > -8.2 | - |
| Flex 3 | -6.7 > -11.6 | -11.5 > 9.3 | 6.0 > -2.6 |
| Flex 4 | 9.2 > -5.5 | -19.8 > 9.0 | 14.2 > 1.3 |
| Flex 5 | 12.2 > 23.7 | -13.8 > 5.2 | 26.9 > 19.8 |
| Flex 6 | 19.6 > 8.7 | 43.8 > 253.1 | 42.0 > -4.6 |

Big numbers (518.8, 253.1) come from very few hits. They are variance, not ROI you can expect.

Underdog standing rule: no Power above 2 picks (your approved exception: 3-pick Standard on top rebound Unders). Sleeper and Fliff: no slip study yet.

### 5.3 Composed slips, official settlement, PrizePicks-style top20 (X2_SETTLE_R1, SS)

Each cell 24-25 / 25-26 / 26-27.

| Structure | Half-point LESS only | All lines |
|---|---|---|
| Power 2 | -8.7 / -6.7 / -5.0 | -9.2 / -7.1 / 2.0 |
| Power 3 | -6.8 / 1.2 / -16.6 | -15.8 / 0.4 / 12.4 |
| Power 4 | -14.3 / 11.3 / -22.6 | -16.2 / 11.2 / 20.7 |
| Power 5 | -19.7 / 16.5 / 21.2 | -31.4 / 1.5 / 20.9 |
| Power 6 | -35.2 / 20.2 / -58.8 | -1.3 / 29.2 / -6.6 |
| Flex 2 | -14.6 / -12.7 / -11.5 | -13.6 / -11.0 / -6.4 |
| Flex 3 | -12.1 / -6.7 / -11.6 | -14.7 / -6.9 / 0 |
| Flex 4 | -6.1 / 9.5 / -6.3 | -11.4 / 5.0 / 19.4 |
| Flex 5 | -3.3 / 13.2 / 19.8 | -10.5 / 6.1 / 24.4 |
| Flex 6 | -21.9 / 18.5 / -12.7 | 1.9 / 22.1 / 10.8 |

No pool is consistently ahead. The swings between these two columns show how noisy slip ROI is.

**Grouping luck (VI, X2_VERIFY_R2):** 4-pick Flex with random groupings, mean by season: -8.1 [-16.7, 1.2], +2.6 [-5.5, 10.0], +0.8 [-11.5, 12.1].

### 5.4 Losing days, streaks, drawdown

| Selection (26-27 unless said) | Flat leg ROI | Losing days | Longest streak | Max drawdown | Slips/day | 4-Flex slip ROI in same study | Source |
|---|---|---|---|---|---|---|---|
| PP top20 | +5.0 [0.1, 9.5] | 33% | 5 | $72 | 3.2 | +35 [11, 59] - disputed, do not use | X2_BADDAYS_R1 |
| PP top10 | +8.6 | 28% | 3 | $48 | 1.3 | +64 [18, 117] - same caution | X2_BADDAYS_R1 |
| Betr top5 | +9.5 | 37% | 3 | - | - | +8 [-29, 45] | X2_BADDAYS_R1 |
| UD top15 | +1.5 [-4.7, 8.0] | 49% | 9 | - | - | -5 | X2_BADDAYS_R1 |
| PP top20 Flex4 slips, 25-26 | - | 83 of 151 days | 11 | 42.5 units | 3.0 | +9.2 [-4.1, 22.1] | X2_SLIPSIM_R1 |
| PP top20 Flex4 slips, 26-27 | - | 32 of 49 days | 4 | 16.5 units | 3.4 | -5.5 [-17.3, 6.3] | X2_SLIPSIM_R1 |

- The only lever found against bad days is spreading across apps: losing days 26% vs 33% (X2_BADDAYS_R1, SS).
- Even with a real edge, losing days are common: at 56% per leg, 4-Flex has 53% losing days and a 24% chance the season loses; at 58%, 48% and 2% (X2_BADDAYS_R1, SS).

### 5.5 Correlation and exposure

| Finding | Number | Source |
|---|---|---|
| Same player, different prop | correlated +7 to 13.5 (SLIPSIM); PrizePicks +8.8 to 11.3 (VERIFY_R2) | SS / VI |
| Other pairs | about 0 | X2_SLIPSIM_R1 |
| Underdog player cap | no ROI cost; drawdown 49 to 37 units | X2_UD_CAPS |
| Underdog team cap | costs 5-8 points | X2_UD_CAPS |
| Joint drawdown across apps, cross-app repeats | not computed | X2_SLIPSIM_R1 |

Standing rules applied or to apply: PrizePicks half-point only, player in at most 2 slips; Underdog drop a slip sharing 2+ players; Sleeper/Fliff 4+; skip PP/Sleeper/Fliff slips with average spread above 8; no single-leg slips. Stakes: PP $5, UD $2, Fliff $10, Sleeper $5, Betr $2. You place and submit yourself.

### 5.6 Volume frontier (December only; "legs above break-even per day"; realised ROI; X2_GATES_R1, SS)

| App | All pools: legs / players per day, ROI | Core gates: legs / players, ROI | Core 2-pick ... 6-pick slips/day (2/3/4/5/6) |
|---|---|---|---|
| PrizePicks | 63 / 38, +4.0 | 61 / 37, +3.4 | 17.9 / 9.9 / 5.9 / 3.3 / 1.3 |
| Underdog | 69 / 41, -10.9 | 41 / 26, 0 | 12.6 / 7.2 / 4.1 / 2.2 / 0.9 |
| Betr | 51 / 27, -0.3 | 50 / 27, -0.3 | 12.4 / 6.8 / 4.1 / 2.2 / 0.9 |
| Sleeper | 31 / 24, +2.5 | 15 / 12, +10.7 | 5.2 / 2.7 / 1.4 / 0.7 / 0.2 |
| Fliff | 35 / 29, -1.4 | 7 / 6, +16.9 | 2.4 / 1.1 / 0.5 / 0.1 / 0.1 |

One leg per player across apps gives about 28 two-pick or 18 three-pick slips (ungated 36 / 23). Counting apps separately about 50 / 28. All at about break-even. The +10.7 and +16.9 are tiny December samples.

### 5.7 Portfolio

- X2_SLIPSIM_R1 (SS): PP Flex4 + Betr top7 Power3 + UD Flex4 = about 6.4 slips/day (25-26) and 7.2 (26-27). ROI +7.6 to +10.2% (25-26), +2.2 to +3.7% (26-27).
**X2_PORT_R1 (REP; average of 60 random groupings; PrizePicks = half-point refilled).** ROI % [95%]. VAL = Feb-Jun 2026.

| Portfolio | Slips/day (26-27) | 24-25 | 25-26 (incl. development) | VAL | 26-27 | 26-27 losing days / streak / max DD $ |
|---|---|---|---|---|---|---|
| opt5 (UD 2-pick top5 + Betr 5-pick) | 5 | +4.7 | +11.4 | -2.8 | -0.7 [-18.9, 18.5] | 70% / 10 / 98 |
| opt10 | 11 | +2.9 | +17.0 | +1.3 | -5.7 [-23.3, 13.1] | 60% / 7 / 187 |
| opt20 | 21 | +2.1 | +8.4 | -0.1 | +2.4 [-8.2, 14.2] | 55% / 5 / 151 |
| opt30 | 30 | +2.6 | +6.7 | +0.6 | +3.2 [-7.5, 13.8] | 54% / 5 / 157 |
| opt40 (adds PP Flex6) | 38 | +1.6 | +6.0 | -1.3 | +1.8 [-7.0, 10.3] | 56% / 5 / 209 |
| five apps (opt20 + Sleeper + Fliff) | 30 | +2.1 | +8.4 | -0.1 | +16.6 [6.8, 27.0] | 39% / 4 / 133 |

2024-25 has no Betr. Five apps differs from opt20 only in 2026-27 (no earlier Sleeper/Fliff history). 40 slips is the highest tested.

**Fliff / Sleeper lead, December split (post hoc; 2-pick unless said):**

| Slips | Oct-Nov (partly in-sample) | 12-01..12-22 (clean) |
|---|---|---|
| Fliff top10 | +42.9 [14, 72] | +22.1 [-11, 57] |
| Fliff top20 | +19.6 [2, 40] | +21.1 [-4, 45] |
| Fliff 3-pick top10 | +59.3 [2, 122] | +28.9 [-25, 86] |
| Sleeper top10 | +14.9 [-5, 35] | +4.0 [-24, 35] |
| Sleeper top20 | +3.5 [-8, 15] | +12.1 [-7, 32] |

Rests on captured Sleeper/Fliff multipliers, assumed same-game cuts and every slip being accepted. 
**Independent attack (X2_FS_R1, SS; its figures not spot-checked here).**

| Check | Result |
|---|---|
| Replication (same probability model, not independent confirmation) | pass: Fliff 2-pick 31.4 [9, 54] all, 20.3 [-13, 56] Dec; Sleeper 2-pick 11.5 [-6, 29], 4.6 Dec |
| Strict price rule | Fliff pass (30.4 / Dec 22.3); Sleeper fail (no sportsbook price after 11-21) |
| Stale lines, voids, news | Fliff pass |
| Concentration | Sleeper fail, Fliff weak (ranks 11-30 lose; without top 10 players flat leg ROI 13.1 -> 5.1) |
| Ranking by price and market only | Fliff -2, Sleeper -24 (all) |
| Out of sample and multiple testing | fail |
| Acceptance, limits, payout at placement | cannot tell |

It proposes paper-track rules FS-F2 (primary: Fliff top10, 2-pick Max, strict prices), FS-F5, FS-S5; **not added to the forward registry**. Pass bar: 60 game days, 500 graded legs, lower bound above zero, beating random at p < .01. Even a pass would not show 30-45%.

## 6. Decisions for you (all options side by side)

### (a) PrizePicks line rule

A = half-point only, list refilled (current standing rule). B = whole lines allowed. C = half-point only, no refill. T = whole allowed, tie-aware ranking.

| ROI % | Period | A | B | C | T |
|---|---|---|---|---|---|
| Portfolio "best PrizePicks" (Flex 5, top 30), 2.4-2.9 slips/day | 24-25 | -6.6 | -9.1 | -7.6 | -6.5 |
| same | 25-26 | +11.5 | +13.2 | +18.4 | +14.4 |
| same | Feb-Jun 26 | -1.5 | +15.0 | +4.0 | +5.3 |
| same | 26-27 | +1.9 [-14, 18] | +6.5 [-13, 26] | +17.3 [-6, 40] | +8.2 [-11, 29] |
| Flex 4, top 20 | 24-25 / 25-26 / 26-27 | -11.8 / +7.6 / -6.6 | -11.0 / +8.1 / +6.3 | -16.3 / +15.2 / +9.9 | 26-27 +2.0 |
| Power 3, top 20 | 24-25 / 25-26 / 26-27 | -10.1 / +5.3 / -10.3 | -10.5 / +9.0 / +2.9 | -13.8 / +14.2 / +5.9 | 26-27 -5.4 |
| Leg ROI top20, official (SETTLE) | 24-25 / 25-26 / 26-27 | -2.5 / 0.1 / 0.6 | 0.5 / 2.0 / 4.9 | hit 54.0 / 56.2 / 57.8 (ROI PH) | PH |
| Slips/day, Flex 4 top20, 26-27 | | 3.0 | 2.9 | 1.5 | - |
| Cost | | weaker legs fill the list | breaks your 11-20 rule; pushes | about half the slips | breaks the rule |

All 26-27 intervals include zero and all four lose in 24-25. C and T were added after the development run (before the out-of-sample run). Forward registry: R30/R31 = C, R32/R33 = A, R39 = T.

### (b) Slips a day vs ROI and drawdown (26-27 unless said)

| Option | Slips/day | ROI % | Feb-Jun ROI % | Losing days | Max DD $ | Note |
|---|---|---|---|---|---|---|
| Top 10 legs/app, each once (3-pick capacity) | about 9 | leg ROI PP +8.8 / UD +5.1 / Betr +1.6 | - | - | - | capacity, not simulated |
| opt5 | 5 | -0.7 | -2.8 | 70% | 98 | |
| opt10 | 11 | -5.7 | +1.3 | 60% | 187 | |
| opt20 | 21 | +2.4 | -0.1 | 55% | 151 | |
| opt30 | 30 | +3.2 | +0.6 | 54% | 157 | best of the three-app sets at 25-30 |
| opt40 | 38 | +1.8 | -1.3 | 56% | 209 | |
| five apps | 30 | +16.6 | -0.1 (no Sleeper/Fliff) | 39% | 133 | rests on Fliff |

Past the top 15-20 legs a day the added legs are worse. More slips cut dependence on a few slips; they do not create edge. Exposure caps mostly change slip count and dollar drawdown, not ROI.

### (c) Which apps to play

| App | Best leg evidence | Slip evidence (X2_PORT_R1) | Main unknowns | If dropped |
|---|---|---|---|---|
| PrizePicks | top10 +0.8 / +3.0 / +8.8 | Flex 4 A -6.6, B +6.3 (26-27) | DNP threshold, OT, line rule | lose volume |
| Underdog | top10 +2.0 / +4.9 / +5.1 | 2-pick +1.7 / +6.6 / +5.1; 4 Flex +2.7 / +14.9 / +12.3 (no out-of-sample interval above zero) | 4 Flex 1.4x vs 1.2x | lose the only set at or above zero in all 3 seasons |
| Sleeper | legs negative by baseline ranking | 2-pick +11.6 [-4.5, 29.3], one season | Flex tiers, fantasy scoring of props | lose a weak lead |
| Fliff | legs negative by baseline ranking | 2-pick +35.2 [13.2, 58.9], one season | X2_FS_R1: not proven; paper-track only; limits and acceptance unknown | lose a lead worth paper-tracking |
| Betr | top10 - / +3.4 / +1.6; top5 +9.5 | every structure negative in Feb-Jun and 26-27 (one half-point Flex 6 cut excepted) | all-LESS price | lose diversification |

Options: all five / PP + UD / UD + Sleeper + Fliff / UD only / no money until forward tracking passes. No app meets your bar.

### (d) Structures per app (ROI % 24-25 / 25-26 / 26-27, random grouping, one leg per game and team; PP = half-point refilled)

| App | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|
| PP Power | -14.8 / -5.3 / -12.3 **loses** | -10.1 / +5.3 / -10.3 | -20.0 / +5.3 / -18.1 | -22.9 / +20.0 / -20.8 | -17.7 / +7.3 / -29.3 |
| PP Flex | -17.6 / -11.7 / -16.0 **loses** | -15.6 / -5.0 / -12.9 **loses** | -11.8 / +7.6 / -6.6 | -12.1 / +16.8 / -2.6 | -9.8 / +11.9 / -17.1 |
| Underdog (2 Standard; 3+ Flex) | +1.7 / +6.6 / +5.1 | -4.3 / +2.1 / +2.4 | +2.7 / +14.9 / +12.3 | -2.5 / +12.6 / +10.2 | +15.6 / +34.3 / +7.9 |
| Betr Perfect (25-26 / 26-27) | -10.9 / -13.9 **loses** | -3.0 / -8.0 | -4.0 / -7.6 | +3.4 / -18.4 | +4.0 / -17.4 |
| Betr Flex (25-26 / 26-27) | -17.5 / -19.0 **loses** | -10.8 / -12.9 **loses** | -4.5 / -7.1 | -1.7 / -7.1 | +4.4 / -6.6 |
| Sleeper Max (26-27) | +10.9 | +28.9 | +33.1 | +44.1 | +130.5 |
| Sleeper Flex (26-27, tiers unconfirmed) | - | +10.4 | +27.3 | +31.5 | +91.0 |
| Fliff Max (26-27; no Flex) | +35.2 | +48.3 | +67.5 | +56.8 | +75.7 |

Bigger sizes have very wide intervals. Betr uses the all-LESS table (with the normal table opt30 is +1.9 Feb-Jun, +4.8 26-27).

### (e) Switch the live pipeline to baseline v2 / new final scoring

| Option | Gain measured | Cost / risk |
|---|---|---|
| Keep the old pipeline | none | keeps near-zero-information numbers and known defects |
| Patch step 4b only | log loss -.0008 (all), -.0027 (adjusted) | changes the final number on 78% of adjusted legs; needs back-data rebuild |
| Switch baseline to v2 (after certification) | e.g. 26-27 points MAE 5.176 > 4.963; PP slope .021 > .249 | still behind market; not certified; rebuild of downstream history |
| v2 plus new final scoring (design c) | log loss at most .0032 better than market recalibration (x2_base2 version) | design not yet rebuilt on v2; profit not confirmed |
| Run v2 in shadow beside the old | evidence without risk | time |

Today: history is v2.2 (section 2.5), certification not stated; the x2 daily scoring still uses `x2_base2`; switching it means refitting final HP on v2 and rebuilding back data.

Your 12-24 01:56 words: "wire the data online and scoped fix the back data with the new formula so all the days have the same formula results!" The x2 side is built additively; the live switch is still yours.

### (f) Old-data retirement (X2_RETIREMENT_PLAN; database 84.5 GB, REP; nothing deleted)

| Option | Frees | Condition |
|---|---|---|
| Delete nothing | 0 | - |
| Step A: 6 duplicate indexes | 9,308 MB (re-measured 20:54 UTC, 9.1 GB) | can be rebuilt |
| Step B: tables B1-B6 | 1,212 + 667 + 281 + 86 + 144 + 466 MB (about 2.8 GB) | precondition checklist, trash schema first |
| A + B ("safe now") | about 11.9 GB | same |
| Step C: after the switch | 8,453 + 10,364 + 15,711 MB (about 33.7 GB) | v2 certified, live readers moved |
| Step D | about 2.8 GB | see plan |

Recovery route: trash schema, then export to a GitHub release, then a restore test. The repo is public, so decide whether exports may go there. x2_base2 is not yet superseded. Your 13:05 words: "Extremely careful to do not delete anything important without a chance to recover it".

### (g) ROI board: goblins and demons without a real quote (X2_PPMULT_R1, SS)

Live check (12-17 to 12-23): 36 of 36 demons shown positive, with a captured quote, were negative at the real quote (mean factor shown 3.33x, real 2.29x; leg ROI +3.2% > -11.8%). The ROI board shows 168 demons and 226 goblins as positive.

| Option | Effect | Cost |
|---|---|---|
| Hide unquoted alternates from "positive" | no false positives from estimates | fewer rows |
| Show as estimate with the corrected estimator | error .252 > .181 MAE | still an estimate |
| Capture more quotes | real numbers | about 2.7 h serial, 20 min with 8 shards; top 300 about 10 min |
| Leave as is | - | shows bets that are negative at the real quote |

### (h) Parked defects in the old pipeline (all OPEN)

| Defect | Effect | Fix now? Cost of waiting |
|---|---|---|
| Step 4b injury adjustment dropped | small (see e) | patch written, not applied |
| D1 Underdog 4-pick Flex one-miss 1.5 vs app 1.4 | overstates by 3.1 points | wrong ROI shown |
| D2 / D3 same-game cuts and Underdog modifiers missing | overstated payouts | wrong ROI |
| D4 Fliff "5F" graded as a Flex that does not exist | wrong grading | wrong history |
| D5 / D6 / D7 Sleeper 5F uses PP table; Power graded with Flex table; no 6-pick table | wrong grading | wrong history |
| D8 PP 2-Flex goblin/demon pays 0 | wrong grading | wrong history |
| D9 per-slip adjusted quotes not modelled | payout error | wrong ROI |
| Parlay props capture maps by market key only | mislinked prices (builder now excludes) | new bad rows |
| Injury snapshot time 1 hour late in daylight saving | wrong as-of time | affects news studies (v2 uses file name time) |

Options: fix all / fix grading and payout only (D1-D9) / leave until the switch.

### (i) Forward tracking before any money (X2_FORWARD_REGISTRY, X2_FORWARD_LOG)

R1-R39 are frozen (39 rules). The forward log (16:30 UTC) reports no pick stored before tip; no pick dated 12-24 or later is in the table (12-24 has no games). R26-R29 cannot be computed daily; R10 and R13-R25 are not scored. 12-22 (maybe already seen) and 12-23 are not clean. On 12-25 the first tip (17:00 UTC) is before the capture window (about 21:20), so that day adds nothing pre-tip.

| Option | What you learn | Cost |
|---|---|---|
| No tracking, start money now | nothing | stake at risk on unproven rules |
| 30 slate days | pipeline works; ROI interval still very wide | little evidence on ROI |
| About 108-160 slate days (study estimates for Under rules) | first fair test of PP / Betr Unders | most of a season |
| R12: 140 slate days | its own test | most of a season |
| R1-R3: 875-1,030 slate days (3,500 legs) | firm answer | several seasons |

### (j) Forward-log a lineup feed?

Upper bound from actual starters: minutes MAE another 0.10-0.15 lower, gap to the line 0.012-0.024 smaller. It cannot be back-tested honestly.

| Option | What you get | Cost / risk |
|---|---|---|
| No | nothing changes | none |
| Log one source whose terms allow it, judge after 30-40 game days | the only honest test | terms of RotoWire and others **not read**; may forbid automated use |
| Use NBA-hosted feeds | free | nba.com terms limit NBA statistics to news or private non-commercial use, **not for gambling**; one test of cdn.nba.com returned 403. The same terms question touches NBA data already in use: your call |
| Paid or keyed feeds | cleaner terms | excluded (no extra cost, no new accounts) |

### (k) Capture sportsbook prices before the boards (strict rule)?

| Option | Effect | Cost |
|---|---|---|
| Capture books before the app boards | live matches back-test from then on | extra Odds API pull or a re-ordered job; **credits are shared with your other sports and no doc estimates the cost** |
| Adopt strict rule, refit and rebuild | honest history | most legs lose their price on the 12-23 pattern (14,348 of 20,696) |
| Keep history price rule | no work | price-based results may not be available live |
| Wait for X2_STRICT_R1 | size of the effect known | time |

---

## 7. Data reliability

### Defects and status

| Defect | Status |
|---|---|
| Bovada prices mislinked (1,084 legs) | excluded in builder; capture script still open |
| Legs repair: 68,812 rows on 40 dates | fixed (REP) |
| Builder broken 17:21-17:33 UTC 12-24 | fixed (commit 8f77873) |
| v2.0 position taken from later box scores (at most 390 CORE rows) | fixed in v2.1; replay in progress |
| v2 team taken only from last game played | fixed in v2.2 (in test) |
| COLAUDIT: min_std is a mean, rest_days mislabelled, rest gate off by one, market probability from 11 books vs 7 columns, row-existence leaks | open |
| Leakage audit | no outcome leak in coefficients; Underdog price-ranked results inflated by close-only lines; hit-rate-estimate formula mismatch |
| Price coverage | PP goblin/demon multipliers 24-26 are modelled; UD 24-25 main lines are placeholder 1.0; Betr has no per-leg multipliers |
| Old payout defects D1-D9 | open (section 6h) |

### Certification

| Item | Result |
|---|---|
| Daily legs chain | 62/62 days passed; not a price test |
| Baseline v2.2 | history, 46 replays, refit check clean; certification not stated in the doc |
| Settlement | 82/82 unit tests; 3,918,895 settled rows (REP) |
| Pricing | proven: PP all-standard different games, UD fantasy different games, Betr regular. Fliff has no Flex in app; Fliff same game pays below product (.72-.91); UD same-team cuts |
| Betr app | verdict "NOT MAPPED" (BETR_CERT) |

### Process incidents
An agent used git/gh outside the bridge; a second Chrome tab group on a desktop; disk filled; agents stopped 02:20 to 10:49 on 12-24.

### Still unverified

| Item | State |
|---|---|
| Underdog 4-pick Flex one-miss 1.4x vs 1.2x | in-app read 12-23 and help page show 1.4x (7.2/1.4). The 1.2x claim is third party. Re-read in app before money |
| PrizePicks did-not-play threshold (discretionary) | open |
| Overtime rules per app | open |
| Sleeper rules and payouts | partly; fantasy scoring confirmed |
| Fliff fantasy scoring (blocks 1, steals 1, turnovers -2), same-game void chain | open |
| Betr all-LESS price at placement | Oct quotes show reduced; 12-24 screen shows standard; not verified at placement |
| PrizePicks payouts in app | not read |
| PH: in-app read | blocked |

---

## 8. Risks

| Risk | Fact | Source |
|---|---|---|
| Legal (California) | Attorney General opinion (July 2025) on fantasy operators; lawsuit and warning 2026-12-21. Effect on your use not determined | X2_ONLINE_R4-R6 |
| Account limits | entry limits vary; $5 caps reported anecdotally | X2_ONLINE_R4-R6 |
| Payout changes | Underdog 4-Flex cut reported (2026-11-25, third party); book restrictions 2026-10-16, effect on pick apps unknown | X2_ONLINE_R4-R6 |
| Small edge, high variance | at 56% per leg, 24% chance a season loses | X2_BADDAYS_R1 |
| Multiple testing | hundreds of thousands of cells searched; forward registry has 39 rules. Some will look good in 26-27 by chance | X2_LAYER2_R1, X2_FORWARD_REGISTRY |
| Dependence on whole lines | best PP numbers vanish on half-point lines | X2_VERIFY_R2 |
| Short current season | 26-27 is about 62 slate days here | X2_VERIFY_R2 |

---

## 9. Open streams and placeholders

| Stream | File | State |
|---|---|---|
| Strict price timing | X2_STRICT_R1 | PH |
| Independent attack on the Fliff/Sleeper lead | X2_FS_R1 | landed: not proven (section 5.7); paper-track rules not yet registered |
| Minutes upside-risk model | X2_MINRISK_R1 | PH |
| Unpriced-leg edge across three seasons | X2_UNPR_R1 | PH |
| Baseline v2.2 certification statement | X2_BASELINE_V2 | PH |
| In-app read (Underdog 4-pick Flex 1.4x vs 1.2x; PrizePicks did-not-play threshold) | - | blocked: the chat's tab group no longer exists in Chrome on your second PC; both unconfirmed |
| Forward results | X2_FORWARD_LOG | accruing |

---

## Appendix A. Corrections between studies (later wins)

| # | Earlier | Later |
|---|---|---|
| 1 | NEWMKT: +19.8 December pooled defence | unproven; -1.5 to +1.9 over 24-26 / all seasons (BADDAYS, R5TEST) |
| 2 | UNDER_R1: top20 +4.3, agree50 +8.3 | half-point only -0.1 and +0.7 (VERIFY_R2); SETTLE refill top20 4.9 > 0.6, top10 8.8 > 1.5 |
| 3 | UNDER_R1: agree50 filter helps | adds nothing; plain top10 +8.0 (VERIFY_R2) |
| 4 | SLIPSIM: 4-Flex +9.2 then -5.5 | grouping luck; random groupings +2.6 / +0.8 (VERIFY_R2) |
| 5 | NEWS: sharp-move lead 55.7-57.9% | was an injury subset; all legs 54-55% (SHARPMOVE) |
| 6 | FINAL_R1: profit bands | not confirmed; demon-3s band was an artefact of modelled multipliers (real -6.7%) (VERIFY_R1) |
| 7 | Pre-repair numbers | repair moves little (RERUN); recalibration lower edge -.05 (RESID); Fliff F1 7.7 > 7.3 |
| 8 | BASE2: goblin/demon slope .92-.95 | likely a pooling artefact; within type .47 / .71 (ALT) |
| 9 | R5TEST: worst case if early-exit Unders were voided | not the rule; published rules grade them (APP_RULES, SETTLE) |
| 10 | FINAL_R1: unpriced-market ranking gain | not reproduced for new markets (NEWMKT) |
| 11 | PRICING_CERT v1 / simulator: Underdog 4-Flex 6x top tier | app read 7.2x / 1.4x; live builder still pays 1.5 |
| 12 | Betr all-LESS reduced (October quotes) | screen 12-22 / 12-24 shows standard; open |
| 13 | STRESS target: Sleeper +82% | artefact; -7% |
| 14 | "Fliff Flex" | not offered |
| 15 | LEGS_DAILY certification | never tested prices (LEGS_REPAIR) |

Added in this update: (i) the +35% PrizePicks 4-pick Flex figure is not supported by the portfolio study; (ii) a LESS edge exists only in about the top 10 legs a day per app, not in any number of legs; (iii) baseline history is now v2.2, not v2.0/v2.1; (iv) the retirement step A size is 9,308 MB (9.1 GB), not 9.3 GB.

## Appendix B. Contradictions

**Resolved or restated**
1. PP top20 4-Flex 26-27 (+35 vs -5.5 vs +0.8 vs -6.3): X2_PORT_R1's 60 groupings give A -6.6, B +6.3, C +9.9. Nothing supports +35; do not use it. The rest differ by grouping, pool and ranking.
2. 3-pick Power 26-27 half-point vs all lines (-16.6 vs +12.4, SETTLE): with random groupings -10.3 [-23, 3] vs +2.9 [-14, 22]. Smaller gap, intervals overlap: noise plus refill.
3. Retirement step A size: the six indexes measure 9,308 MB now, matching the plan. The 6.9 GB log figure is not reproduced.

**Unresolved**
4. Betr all-LESS price at placement (reduced vs standard).
5. Underdog 4-Flex: third-party 1.2x vs in-app 1.4x on 12-23.
6. Studies rank PrizePicks differently: X2_PORT_R1 by the unadjusted base2 probability (break-even .542); X2_DEPTH_R1 / SETTLE by the availability-adjusted one (.5503). Their A/B/C numbers are not like for like.
7. Fliff and Sleeper legs are negative by baseline ranking (DEPTH) but slips are positive by price-aware ranking (PORT). X2_FS_R1: the gain comes from our final HP in one functional form; only 29% of picks survive removing HP. Not settled as an edge.
8. X2_DEPTH_R1 found half vs whole legs no consistent difference inside top 20; X2_VERIFY_R2 found the PP edge sits on whole lines.

## Appendix C. Spot checks run for this draft (read-only SQL)

| # | Check | Result |
|---|---|---|
| 1 | verify2 original top20 by season | 1.59 / 2.05 / 4.23 [-0.44, 8.99]: match |
| 2 | verify2 half-point top20 and top10 | -1.32 / 0.16 / -0.05; 0.31 / 1.23 / 0.71: match |
| 3 | verify2 N=10 26-27 | 7.98; refined 8.12 [0.48, 15.67]: match |
| 4 | verify2 Betr top5 | 5.80 / 3.63 / 9.47 [-1.88, 20.66], 249: match |
| 5 | verify2 random 4-Flex | -8.13 / 2.57 / 0.80: match |
| 6 | settle flat PP LESS | -7.02 / -6.19 / -6.03 with n: match |
| 7 | own recompute, PP regular Under 26-27 from x2_legs | n 57,453, hit .5171, -6.03: match (VI) |
| 8 | gates selections | PP20 4.95, PP10 8.76, Betr5 9.03 (245), UD15 1.23, pooled 11.9 and 19.79: match |
| 9 | newmkt final pooled defence | +19.79 [4.23, 35.33], 183; dev +10.48: match |
| 10 | slipsim PP top20 Flex4 | 9.21 / -5.50, drawdown 42.5 / 16.5: match |
| 11 | baddays selections | PP20 4.95, PP10 8.56, Betr5 9.47, UD15 1.54, DEF10 24-25 -1.54: match |
| 12 | apps3 U1, S5, F1 | 1.95 / 26.74 / 7.69: match |
| 13 | points MAE | 5.000 / 5.011 / 5.285, n 35,982: match |
| 14 | own recompute Betr top5 from legs | 275 legs, 249 graded, .6024, +9.47: match (VI) |
| 15 | settled rows; repaired rows | 3,918,895; 68,812 on 40 dates: match |
| 16 | database size | 84.0 GB: match |
| 17 | baseline v2 rows | now v2.1, 122,755 per layer: differs from the v2.0 doc because of the newer rebuild |
| 18 | verify2 half-point top20 n (26-27) | 1,236 vs 1,238: the list was refilled |

Not read for this draft: X2_ONLINE_R1-R3, engine specs, mission logs, prior-work index, raw backfill notes. No doc exists for X2_DAILY_SCORING. Several minor docs were read for their verdicts only.

**Checks added in this update (stored tables, small SQL, about 20:50 UTC)**

| # | Check (table) | Result |
|---|---|---|
| 19 | x2_depth_out: PP top10 / top30 by season | +0.8 / +3.0 / +8.8; 0.0 / +0.9 / +3.0: match |
| 20 | x2_depth_out: UD top10 / top30; Betr top25; Sleeper, Fliff top20 | +2.0/+4.9/+5.1, +0.5/+1.9/+1.5; +2.1/+1.0; -4.4, -1.5: match |
| 21 | x2_port_out: opt5-opt40 ROI, slips, drawdown, losing days, streak | match |
| 22 | x2_port_out: PrizePicks A / B / C / tie, all periods | match |
| 23 | x2_port_out: five apps +16.6; Fliff +35.2 [13.2, 58.9]; Sleeper +11.6 | match |
| 24 | x2_port_out: UD 2 / Flex 3 / Flex 4, Sleeper and Fliff Max 2-4 (26-27) | match |
| 25 | x2_mlpred_eval: PP top20 26-27 blend and v2 | -2.2 [-6.8, 2.5], -3.7: match |
| 26 | x2_mlpred_eval: minutes, points MAE; half-point gap points +0.058, PRA +0.120 | match |
| 27 | x2_distill_out: gap R2 own / hist / full; hist log loss | 20 / 36 / 37%; -0.0047: match |
| 28 | x2_late_out: minutes MAE and gap by cut, 26-27 | 4.470/4.388/4.266; -0.068/-0.067/-0.055: match |
| 29 | x2_r6test_out: losers with 4+ extra minutes; oracle ceiling | 44.9/48.2/51.2%; 44.0/38.3/47.2: match |
| 30 | x2_sigfix_out: volatility and corrected rest tests | 0 passed: match |
| 31 | x2_sigfix_out: injury avoid-cell sizes (-10.8 / -7.5 / -5.8) | **not reproduced**: the doc names no cell; stored pooled PP Under differences for 2+ teammates questionable are -1.8 / -4.1 / -2.2 (tz variant -2.0 / -3.3 / -2.7). Direction agrees |
| 32 | x2_baseline_v2_runs / rows: v2.2 history, replays | 254,064 rows; 46 ok, 0 different: match |
| 33 | pg_index sizes; database size | 9,308 MB; 84.5 GB |

Not checked: capacity table, Fliff/Sleeper December split (the study computed it locally), X2_LATE_R1 late-news rules, X2_THINLINE_R1 and X2_DAILY_SCORING figures. The A/B/C/T slips-per-day and T Flex4 / Power3 cells come from X2_PORT_R1 and its table, not separately re-checked.
