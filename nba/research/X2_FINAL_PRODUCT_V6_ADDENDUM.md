# X2 FINAL PRODUCT - V6 addendum (rounds 10 and 11, and going live)

Continuation of X2_FINAL_PRODUCT_DRAFT.md + _V2 + _V3 + _V4 + _V5. The six files are one document.
NBA only. Written 2026-12-28, about 11:30 UTC, from local notes. No database, web, repo push or workflow was used to write it, so no figure here was re-run.
"Coordinator check" means the notes say the coordinator re-checked it; "agent's figure" means they say he did not.

## 45. What is live (switched on 2026-12-28 04:02 UTC)

The owner ordered it on 12-27 (19:11, 23:01, 23:03 Bogota). This replaces "nothing in production changed" of V5.

**Switch.** nba_config.classification_config, key x2_live: on, since 2026-12-28, six sets, no cap (no max_unit).
The first real publish was due after P3 on 12-28 (about 21:15 UTC; first tip 00:30 UTC 12-29). The notes do not yet report it.

**Six sets**

| set | app | what it is | structure | 26-27 backtest ROI % | slips/day | max DD at $1 | losing days % |
|---|---|---|---|---|---|---|---|
| UV2 | Underdog | Unders, top 10 by f2.1 value | 2-pick Standard, 3.5x times leg multipliers | +26.8 | 2.9 | $15 | 45 |
| UVF4 | Underdog | same pool | 4-pick Flex, at most 2 a day | +64.5 | 1.5 | $6.5 | 62 |
| F2 | Fliff | published top 10 | 2-pick, product of multipliers | +28.0 | 2.8 | $11.7 | 42 |
| F3 | Fliff | favourite Unders | 2-pick | +25.4 | 1.7 | $3.1 | 35 |
| PP3P | PrizePicks | anchor legs | 3-pick Power | +29.7 | 1.8 | $18 | 65 |
| PP4F | PrizePicks | anchor legs | 4-pick Flex | +43.8 | 1.6 | $9.4 | 59 |

ROI is from the deployment spec; slips/day and losing days from SLATE8, drawdown from FALLBACK10 (both on a slightly different base build, section 53). Section 46 says what to expect instead.
Sleeper S1 (about +7) is the fallback set and is not published unless x2_live.sets names it. Betr has no set.

**Rules**
- Underdog at most 7 slips a day. No Power above 2 picks. No single-leg slips. Saved slips never change.
- Only X2_ rows show while on; old slips are hidden but stay recorded.
- Publishing refuses without a fresh scored pool and after the first tip. Fliff publishes from the legs job.
- Owner: all apps; he places the slips himself.
- Jessi: PrizePicks, Sleeper, Fliff; the owner's same legs, best 4 per app, never above $3 a slip.
- Jon: PrizePicks, Sleeper, Fliff, Underdog; first 4 per app Tier 1, rest Tier 2; no stake, counted in units. Save works; earlier history is kept.
- "Best first" order: UVF4, UV2, PP4F, PP3P, F2, F3, S1, then slip number.
- Page versions recorded: owner v1.8.2, Jon v1.12.0, Jessi v1.6.1.

**Stake ladder** (owner 12-27 23:54; kept 12-28 00:10)
- Dollar total of graded X2 slips since the switch: levels 25 / 50 / 100 / 200 / 400 / 800 give $1 / 2 / 4 / 8 / 16 / 32 / 64 a slip; below 25, $1.
- The unit is fixed per day from the previous close, steps down when the total falls back under a level, is the same for all apps, and has no cap. Jessi follows it up to $3.
- It replaced "+$1 per $25" before the first slip.

**Leg gone, locked, started or player out** (FALLBACK10 as built)
A substitute is the next leg of the set's own stored list: a player the set has not used that day, a different game and team from the remaining legs, never the other side of a player in another X2 slip.

| set | plan when no (or not enough) substitute |
|---|---|
| UV2, F2, F3 | substitute, else drop |
| UVF4 | one gone: 3-pick Flex; two gone, one sub: 3-pick Flex; two gone, none: 2-pick Standard |
| PP3P | 2-pick Power |
| PP4F | 3-pick Power, never 3-pick Flex; two gone: one sub + 3-pick Power |

Line or price worse: Underdog and Fliff swap on a worse line; Sleeper swaps if worse by more than 1; PrizePicks keeps up to 0.5 worse, swaps at 1 or more, swaps a goblin unless still priced positive, keeps a demon at the same line. Multiplier drift alone never swaps. These line rules rest on thin samples.

**Texts.** Sent after the X2 publish to owner, Jessi and Jon, once a day each: "AlphaDog Slips are ready", Yesterday Results by app, Accumulated. Counts restarted at zero for all three. An ALERT goes if there are no slips in the last hour before the first tip. A ready text is not re-sent for an app published later.

**Grading.** X2 rows use the x2 settlement, after last night's results (about 11:45 UTC, fallback 15:13). Saved copies are graded too.

**Rollback.** Set x2_live to {"on": false}. Publishing stops and pages return to the old behaviour. Published X2 rows stay recorded, hidden, and are still rechecked and graded. Do not revert the grader (final_slips_build.py) while X2 rows are pending.

**Proof before the switch.** The real live path ran on the runner for 12-25/26/27 (slips identical to the dry run, 15/15 grades equal); 10 earlier dates matched 113/113 slips. Screen recheck crons can miss very early slates. The live scoring still has the missing-price fault (section 50).

## 46. Honest expectation per set (newest view only)

All of these are judgement ranges, not measurements. ROI is percent of stake.

| set | plan on | reasons |
|---|---|---|
| UV2 | +10 (0 to +25) | Three seasons positive at today's payouts (+9 / +10 / +25-26), but see the two cautions below. As paid at the time, the older seasons were -5.7 / +1.4. |
| UVF4 | +25 (0 to +50) | Same cautions; as paid 16.3 / 21.2. Without its 5 best slips the three seasons read 13 / 21 / -16. Wide interval on 26-27: +64.5 [-5,148]. |
| F2 | +8 (-8 to +20) | 60 days only, no spring or playoff data. Our own probability claims 7.1 where 28.3 was realised. |
| F3 | about -3 to +6 (lowered from +8) | A bet that books are wrong on low lines. Its key overclaims 2 to 7 points in general and 18 to 22 when picked for disagreeing with books. Placed legs hit 76.9 against break-even 71.0, +5.9 [-1.3,12.9]. |
| PP3P, PP4F | about zero to slightly positive (not +30 to +44) | Anchor legs hit about 59-60% where the app price says 53.4% and consensus 52.7% (break-even 55.0%); no stored price explains it. Chance the true leg rate is above 55%: 50-60%. Plan on 54-56%. |

**Cautions that apply to Underdog**
- CORRECTION to "three seasons support": in 26-27, 51% of the Underdog legs are first-quarter or first-half props, which do not exist in the older seasons, and 94-97% of those have no book price. Past seasons do NOT validate today's legs directly.
- The live filtered pool does hold in 26-27: period legs in the top 10 hit 58.8 vs claim 59.1 (break-even 53.5), leg ROI +10.6 [0.2,21.4]. Unfiltered high-value candidates missed badly (45% vs 52%): never relax the filters. Full-game legs with multiplier below 1 overclaimed (seen after looking; no rule change came of it).

**Relative strength** (POOL11, agent's figures; chance true ROI > 0 / > 5% after a 5-point execution haircut): UV2 .93/.79, UVF4 .86/.74, F3 .86/.69, F2 .84/.67, PP4F .62/.46, PP3P .55/.37. POOL11 predates HIGHP11, so its F3 figure is likely generous.

**Execution**
- About 35 minutes before tip only 61% of UV2 legs are still at our line (20% worse, 16% gone, 3% better). Place soon after publish.
- PrizePicks: about 15 minutes after the 21:19 capture 13% of picks have no standard line and 5% moved; by about 20 minutes before tip 28% and 13%. Near-tip placing with the fallback takes 3-Power from 33 to 25 and 4-Flex from 34 to 28 (intervals include 0). Place PrizePicks first.
- Underdog and Fliff: 2-5% gone, little effect.

**Figures that later work corrected. Do not quote the old ones.**
| old figure | now |
|---|---|
| Underdog Flex-4 quote pays 7.03x, "2.4% less" | WITHDRAWN: reading error. Stored quotes and in-app reads give 7.2x / 1.4x (screen 12-28: 6.55/10.92 = 7.2/12). No PAID amount has been checked. |
| Price repair adds +6.9 [-3.8,+17.3], chance .90 | Not supported leg by leg: leg estimate -0.5 [-9.5,+8.7], chance about .46 (section 50). |
| Three seasons support the Underdog sets | Half the legs are now period props (above). |
| PrizePicks adjusted_odds payout unread / may overstate anchor ROI | Closed: of 20,352 different-game quotes, 1 paid below the standard table. Same-game slips are sometimes cut. A quote is not a placed entry. |
| Chance of a losing season 11% / 31% (given to the owner 12-27) | Those varied pairings only. With days resampled at a +6% edge: flat $1 28%; +$1/$25 no cap 43%, cap $3 36%, cap $5 40%. |
| Lower Underdog bound "10% lower minutes error is worth +23 to +50" | Used actual minutes (hindsight). A real minutes model gave no gain (MIN10). |
| S_ALL +54.4% (old Sleeper) | Staked slips only (29 of 72); all 72 = +24.3%. |

**Season as a whole** (computed 12-28 00:04 Bogota, BEFORE the round 11 corrections; assumed edges UV2 5, UVF4 10, F2 8, F3 5, PP 4 and 4): 98 regular days + 27 playoff days, about 1,190 slips. All six, flat $1: median $64, 5th-95th -$110 to $259, 27% chance of ending negative. On the live doubling ladder: median $8, negative 43.5%, drawdown median $150 (95th $2,177). ALLOC11 (later, also assumed edges) has the live ladder at median $16, 5th percentile -$90, losing seasons 36%. The ladder is the owner's decision: reported once, not to be re-argued.
PrizePicks and Fliff have never been tested in playoffs. Past Underdog from April 15: +7.2% and +9.2%.

Also not priced anywhere: in California Underdog ("Champions") and PrizePicks ("Arena") are peer-to-peer pools, so shown amounts are "up to". The study assumes fixed multipliers. The owner says paid amounts are very close; no paid entry has been reconciled.

## 47. Every study of rounds 10 and 11

Location: "repo:" = nba/research/ file with the commit if the notes give one; "local:" = scratch folder under /home/claude/. Where the notes do not confirm a push, it says so.

### Round 10
| study | question | one-line result | verdict | document |
|---|---|---|---|---|
| BLIND10 | red team: what did we assume | pool-format payout, boosts, eligibility, tax never priced | items sent to BTEST10 / owner | repo: X2_BLIND10_R1.md (push not stated); local: r10/blind10 |
| ONLINE10 | economics beyond leg picking | promos, streaks, peer-to-peer; no test | ideas only | X2_ONLINE10_R1.md (push not stated); local: r10/online10 |
| DEPLOYMAP10 | what must change to go live | old grader and screen wrong for X2 structures | map | local: r10/deploymap10 |
| In-app reads | real payouts and placeability | Fliff legs under 1.5x accepted; 2-pick pays the product | Fliff placeable | notes only |
| BTEST10 T1-T13 | late lines, two builds, drift, bootstrap, best line, cross-app, recency, quotas, promos, streaks, adjusted odds | nothing adopted | NO GAIN / NOT TESTABLE; T10 owner; T13 closed | repo: X2_BTEST10_R1.md (dda5b49) |
| HEAD10 | ceilings and where ROI is lost | 25-30 slips at +30% not supported; PP anchor and F3 negative on our own claims | diagnostics | local: r10/head10 (NOT pushed) |
| MIN10 | pre-tip minutes model | minutes error down 3 to 4%, log loss and ROI not | NO GAIN | repo: X2_MIN10_R1.md (50a39df) |
| FALLBACK10 | sub, drop or shrink per set | adopted plan of section 45; Sleeper sub about equal to drop | ADOPTED (live) | local: r10/fallback10 (notes: not pushed) |
| PUB10 | publisher replay | within $0.08 per set | certified | repo: X2_PUB10_R1.md; local: r10/pub10 |
| DEPA / DEPB / rehearsal | build publisher, grader, pages, texts | deployed | live | local: r10/depa, r10/depb |
| SLOLD10 | were the old Sleeper strategies good | none earns a daily slip; best +61.2 [10,119] at 0.4 a day, p about .38 | paper only | X2_SLOLD10_R1.md, local: r10/slold10 |
| DAY10 | season day by day | 638 slips to 12-26, ROI +29.1% on the +$1/$25 ladder; 12-23 rebuilt after the fact | report | local: r10/season_table.txt |
| VARY / VAR11 | fewer losing days, smaller drawdown | about 290 variations; ROI in first half does not predict second (corr -0.05); max 2 a set best of many | NO GAIN / PAPER | local: r10/var11 (X2_VAR11_R1.md) |
| Ladder study | ladder shapes and caps | a ladder never raises ROI; faster means wider outcomes | owner chose doubling | local: r10/var11 (q7.py), r10/rest |

### Round 11
| study | question | one-line result | verdict | document |
|---|---|---|---|---|
| POOL11 | pooled residual in ranking; which sets are real | no ranking gain in 108 variants; UV2 strongest, PP weakest | NO GAIN; pause rule PAPER | local: r11/pool |
| LEGMON11 | leg-level live monitor | corr with later ROI +0.01, p .70; pooled rule blind to fading | NO GAIN | local: r11/legmon |
| FADE11 | pause rule for a fading edge | works in simulation; cost money on real Underdog history (checked) | PAPER | local: r11/fade |
| PROXY11 | rebuild PP and Fliff sets on past seasons | no stand-in tracks them (overlap 4-23%) | NEGATIVE | local: r11/proxy |
| OFFER11 | does what the menu offers carry signal | 1 of 115 cells, about chance | NO GAIN | repo: X2_OFFER11_R1.md (9baf358) |
| SHADE11 | where the PP anchor edge comes from | unexplained by any price (leg rates checked) | NO GAIN | local: r11/shade |
| SPLIT11 | which books are on each side | adds nothing (label shuffle p .14 / .10) | NO GAIN | repo: X2_SPLIT11_R1.md (c269f76) |
| COMBO11 | price combo props from parts | nothing added; both Underdog sets -1.7 [-6.9,+3.3] | NO GAIN | local: r11/combo |
| PERIOD11 | period markets as own family | stopped (stuck on a web prompt); main questions answered elsewhere | STOPPED, partly open | none |
| Grading check | are 1H/1Q legs graded | yes to 12-26; only 12-11 wholly ungraded | OK | notes |
| UNDER11 | PrizePicks Under lean | +0.8 to +1.8 points, real but too small | NO GAIN | local: r11/under |
| LOWCNT11 | separate low-count value pool | better probability, no pool pays; adding to six cuts ROI | NO GAIN | repo: X2_LOWCNT11_R1.md (83ac4162) |
| ATTRIB11 | what drives set profit | surplus over our claims large on F2 (ranks 1-5) | finding | local: r11/attrib |
| UD pool check | do claims hold in the live pool | yes; only full-game multiplier <1 overclaims | coordinator check | local: r11/coord |
| DYNLEG11 | choose slip size by the day | nothing beyond "bigger slips" (p .06-.22) | NO GAIN | local: r11/dynleg |
| MULT11 | low multipliers; UVF4 as 4-pick Standard | part 1 no gain; Standard +23.4 [6.8,40.8] alone | NO GAIN / PAPER | local: r11/mult |
| LATE11 | late season, deadline, tanking | 36 overlays flat | NO GAIN | repo: X2_LATE11_R1.md (cd76c0d) |
| HIGHP11 | are 65%+ claims honest | p_win yes; F3 key no | NO GAIN; F3 lowered | local: r11/highp |
| TIMING11 | re-rank on later prices | UV2 -1.3 [-5.1,2.1], UVF4 -5.9 [-13.9,1.5] | NO GAIN | local: r11/timing |
| STEAL11 | low-line steals/blocks Unders | not replicated on past seasons | NO GAIN | local: r11/steal |
| UDPAY11 | real Underdog tables | Flex-4 7.2x / 1.4x, 4-pick Standard 12x, 2-pick 3.5x (coordinator check) | CLOSED | local: r11/udpay |
| ALLOC11 | stake split by cautious edges | supports PP option B or C; Underdog tilt depends on beliefs | PAPER / owner | local: r11/alloc |
| LOWLINE11 | general Under lean at low lines | no; exposed the price drift | NO GAIN | local: r11/lowline |
| DRIFT11 | why p_win drifted | book prices dropped since 11-22 | FAULT CONFIRMED | local: r11/drift |
| FAULT11 | same fault on two past seasons | restore by the pre-set rule (later re-read) | restore | local: r11/fault |
| REPAIR11 | patch and clean-up | prepared | waiting for owner | local: r11/repair |
| PERBASE11 | period baselines after 12-10 | complete | NO FAULT | local: r11/perbase |
| LINEMON11 | app line move as monitor | real, but cannot judge a set | NO GAIN; PP health line PAPER | local: r11/linemon |
| ODDSFAIL11 | odds step fails completely | slips blocked until 60 min before tip; patch prepared | waiting for owner | local: r11/oddsfail |
| PPGONE11 | PP picks gone before tip | execution cost measured | NO GAIN as rule | local: r11/ppgone |
| RESTATE11 | rejected sets with price restored | none rescued | NO GAIN | local: r11/restate |
| PERMOD11 | own model for period legs | better log loss, worse picks (UV2 25.4 to 16.3) | NO GAIN | local: r11/permod |
| PARADOX11 | why accuracy did not give better picks | luck (p .11) | price recommendation stood | local: r11/paradox |
| BLEND11 | Sleeper blend on untouched cells | +2.1 [-3.2,+7.4]; fails | NOT CONFIRMED | local: r11/blend |
| TRACK11 | daily paper tracker | judging needs 340+ days a line; not deployed | monthly report instead | local: r11/track |
| EVAL11 | lower-noise way to compare rules | new standard (section 51) | adopted for research | local: r11/eval |
| COHIT11 | do legs hit together | independent across games | NO GAIN | local: r11/cohit |
| REF11 | referee effects | closed without a run (earlier no gain) | CLOSED | none |

## 48. Closed families (do not repeat) and what would reopen each

This adds to V5 section 40, which stays closed.

| family | reopen only if |
|---|---|
| Hierarchical pooling of residual edge | a full new season of residuals |
| Outcome monitors on legs; price-move monitor as edge judge | a real dead stretch exists to test on, or 3-5 point effects become measurable with close prices |
| Stand-ins for PP anchor / Fliff favourites from sportsbooks | timestamped Sleeper/Fliff history for past seasons |
| Where the anchor edge comes from (price shade) | closing prices captured near tip (owner OK) |
| Menu selection, listing, rounding signals | a new menu field is stored |
| Book identity on split lines | per-book last-update times are stored |
| Combo props from parts; app-menu contradictions | period-combo model (never done) or a new combo market |
| Under lean (PP, low lines), steals/blocks de-vig | a new season disagrees with the two past ones |
| Low-count value pool, count/zero-inflated pricing as a pool | the blend starts to pay without its top 5 slips |
| Choosing size or structure by the day | never on the same data; a new structure or payout table |
| Late-season / trade window / team status overlays | PrizePicks/Fliff spring data exists (none now) |
| Shrinking F3 to books, agreement filters (they leave no slips) | many more days with Fliff prices |
| Re-ranking or dropping on later prices; waiting to publish | 26-27 close snapshots exist |
| Early/late placement rule for PP gone legs | logs of the PP board after publish |
| New period model replacing p_win | it wins on picks, not only log loss, on fresh days |
| Sleeper blend; rescue of Sleeper/Betr sets | a new, pre-registered rule on new data |
| Same-game / cross-game correlation structuring | pairs that show a non-zero interval (only shared players do) |
| Referee / foul effects | crews known before pick time and a new hypothesis |
| Minutes model, boosted-availability minutes | timestamped confirmed starters |
| Late-posted lines, two builds, best line by slip EV, cross-app allocation, recency weighting, EV quota, streak chain | new intraday capture for the untested apps (Sleeper/Fliff late lines) |

## 49. Paper ideas still open (none deployed, none proven)

About 100 slate days remain this season. "Days" are slate days; where the files give none it says so.

| idea | evidence | days needed |
|---|---|---|
| UVF4 as 4-pick Standard | realised +23.4 [6.8,40.8], three seasons up; leg estimate +8.0 [+3.3,+13.9]. Alone 36.2 to 59.6, losing days 60% to 80%, drawdown about double. In all six at planning edge: ROI 8.4 to 11.3, losing days 53% to 55%. As paid by date +13.6 [-1.7,29.4]. | 340+ (TRACK11); EVAL11 structure table: 280 for +10 pts, 1,100 for +5 |
| Max 2 slips a set (F2, F3, PP) | realised +2.9 [-0.1,+6.0] six sets; leg estimate +4.9 [-0.0,+9.7]; second half only +0.6; best of about 290 | 270 (VAR11); 420+ (TRACK11); 116 for +5 (EVAL11) |
| Book price on full-game legs only | pooled 18.2 vs 17.5 all vs 10.6 keep; 26-27 34.7 vs 29.3 vs 28.3; found after looking; no patch; compare forward only after the repair decision | 440 for +17, 2,600 for +7 (TRACK11, P2 v P4) |
| Fliff 2-pick weight doubled | losing days -3.9 [-8.5,-0.2], ROI -0.5 | not computed |
| Pooled pause rule | pause if flat ROI <= -47/-27/-20/-17/-13/-11% after 15/30/45/60/90/125 betting days | insurance; does not prove |
| Drawdown pause rule (FADE11) | pause at about $45 below peak (flat shadow), resume about $26 above low. Honest: 31% false alarm (up to 40% with drift), cost $7.3 at +15%; catches death at day 30 97% (+$56), day 60 91% (+$31); cost only on real Underdog | insurance |
| F3 re-ranked with zero-heavy blend | +9.5 [-3.6,22.6], 50 days | not computed |
| UV2 drop legs the blend marks down | +2.9 [0.2,5.8], 1 of about 150, validation about 0 | not computed |
| Drop full-game multipliers < 0.95 | leg estimate +11.0, undecided | 710 for +5 |
| Sleeper S1: promote newly added stat | +7.7 [+0.3,+15.5], 1 of about 42, second half small | not computed |
| PP health line (share of picks whose line moves our way) | 12% vs 4% random; not an edge judge | not applicable |
| Round 9 leftovers (V5 section 41): Fliff catch-and-shoot, PP Cut boost, game cap 50%, Betr legs, seasonal watches | as V5; the Sleeper blend is now DROPPED | not computed |
| Old Sleeper NS105, NS109, S_ALL, S_T1 | SLOLD10 | not computed |

Still open as research: a period model for combos (PERIOD11), a fresh-angle pass with Gemini (quota errors so far), the weekly forward tracker, and a monthly after-the-fact report of the TRACK11 lines.

## 50. The missing-price fault

**Status: WAITING FOR THE OWNER (asked 12-28 about 08:4x UTC). Nothing changed.**

**Cause.** Since 11-22 the sportsbook prices are captured 1 to 4 minutes AFTER the app boards (still before scoring). The strict time rule treats them as too late and drops the same-line book price for PrizePicks, Underdog, Sleeper and the Fliff sportsbook. Live days too: 12-25 to 12-27 had no strict price at all (12-27: 12,769 of 14,735 dropped as late). The price is known before publishing, so using it is honest.

**Effect.**
- Accuracy is better with the price: pooled log loss -5.3e-4 [-7.4,-3.3].
- Picks are not shown to be better. 11-22..12-22 Underdog replay: change -20 [-53,+4] (DRIFT11). Four periods, UV2+UVF4: without / with 6.7/14.1, 8.5/16.9, 39.7/55.5, 15.3/-1.5.
- The realised +6.4 [-4.1,+17.3] of the EVAL11 re-read sits in Flex-4 legs hitting together (read as luck by COHIT11); leg estimate -0.5 [-9.5,+8.7].
- With the price the claimed edge on selected Underdog legs shrinks 30-60%.
- Newest recommendation (EVAL11): repair as a correctness fix, not a ROI gain; NOT urgent; not on the first live day.

**Prepared repair** (r11/repair): move the odds step before the board step in nba-p3-afternoon-light.yml (timeout 10 to 4 minutes). One commit, [skip ci]; do not dispatch to test. No push 21:00-23:30 UTC. Verify on the first normal run that every book stamp precedes the app boards and strict count equals latest.

**Stored-price clean-up** (separate approval). DEADLINE 2027-01-01 13:23 UTC, when the monthly refit would read empty prices for 11-22 to 12-27. Aim 12-30. 207,617 rows (strict, 11-22..12-23, 30 slates) and 25,739 rows (final2, 12-25..27), with backup and rollback script; each further slate run in the old order adds rows (move last_bad). If the January model is fitted before the clean-up it will not refit by itself. Never re-run the odds capture after the boards on a slate day.

**Related outage fix** (r11/oddsfail, five files, independent): if the odds step fails completely, X2 legs stay not ready until 60 minutes before tip. No total failure in 32 live slates. Suggested from 12-29.

## 51. How rules are judged from now on (r11/eval/STANDARD.md, research standard only)

- For each arm, take its own slips' legs: weighted hit rate minus a price-only break-even (Underdog .5345/m, Fliff 1/m, PrizePicks .55). Never our own probability.
- Turn that leg rate into the expected ROI of the actual slips (real payout, day factor .016). Compare arms by paired bootstrap over days.
- GAIN: leg interval above 0 AND realised difference positive. LOSS: the mirror. Else UNDECIDED.
- If the gap between realised and leg estimate excludes 0: no verdict until it is explained.
- Always print both, plus days, losing days, drawdown. Changes of size or structure: also show day factor 0 and .05 (under .05 it reads structure changes about 5 points low).
- Rule and number of variants written first. A rule found on a window is not confirmed on it.
- Fix sample size and three looks in advance (bounds 3.47 / 2.45 / 2.00). If it cannot be reached this season, do not start the count.
- Days for 80% power at +3 / +5 / +10 points: structure 3,100 / 1,100 / 280; probability change 9,100 / 3,300 / 820; slip cap 320 / 116 / 29; leg filter 2,000 / 710 / 180.

**Tail check for any probability change** (gate of 12-28): log loss must not be worse on ALL legs, on the daily TOP 20, and on POSITIVE-VALUE legs. Reason: several more accurate probabilities gave worse picks in 26-27.

Nothing new is deployed without the owner's approval (production break fixes excepted and reported).

## 52. Open owner decisions

| # | decision | options | numbers |
|---|---|---|---|
| 1 | Price repair and clean-up | approve / postpone; clean-up has the 01-01 13:23 UTC deadline | section 50 |
| 2 | PrizePicks sets | A keep on ladder / B flat $1 / C paper | see below |
| 3 | Closing-price capture for anchor legs, 2-3 weeks | yes / no (or wait about 2 months of graded legs) | about 10 Odds API credits a day, exact cost to confirm |
| 4 | Outage fix (ODDSFAIL11) | deploy from 12-29 / leave; manual pre-tip run covers it | section 50 |
| 5 | UVF4 as 4-pick Standard | keep Flex / switch (switching needs an exception to the no-Power-above-2 rule, section 53) | section 49 |
| 6 | Pause rule as insurance | none / pooled / drawdown | section 49 |
| 7 | One boosted slip a day (BTEST10 T10, +25% boost) | use / not | adds to that set: UV2 +11, UVF4 +27, F2 +12, F3 +18, PP3P +17, PP4F +22 ROI points (dollars at old stakes) |
| 8 | Game cap 50% | keep 34% / loosen | Preferred: about +2 slips a day, ROI +3.5 [-2.1,9.3], profit +343 [144,554] at the old stakes |
| 9 | Underdog paid-amount check | 3-5 settled winners, shown vs paid | would confirm the 7.2x table |
| 10 | Forward captures | PP board at +5/+15/+60 min; books' last-update time; confirmed starters (needs a DunkAPI account); spread/total at build | enable the tests of section 48 |
| 11 | Small production tidy-ups | period-log reload; alert if quarters_last < box_last | low priority |
| 12 | Outside the model | eligibility in his location; tax at volume (from 2026 only 90% of losses deductible federally, per ONLINE10) | for owner / accountant |

**Decision 2 numbers** (ALLOC11, assumed edges; median / 5th percentile / losing seasons / drawdown 95th, dollars on the live ladder):
- A keep (today): 16 / -90 / 36% / 2,244
- B flat $1, counted in the ladder total: 33 / -84 / 29% / 1,823
- B flat $1, not counted: 61 / -98 / 30% / 1,764
- C paper: 36 / -47 / 22% / 1,765
- Harsh beliefs: A -8, B -1, C +12. If PrizePicks is as good as its backtest: A 17,854, B 12,046, C 10,646.
- Flat $1 everywhere: A median 95, 5th -76, losing 19%; C 96, -38, 12%.

Not open: the ladder and the six sets (owner 12-28 00:10: "Leave the one we got").

## 53. Contradictions between the files (listed, not resolved)

1. Fliff top-10 substitute depth: FALLBACK10 says 5; the built publisher uses 10 for every set except F3 (whole list).
2. Past-season Underdog ROI: PROXY11 gives UV2 +9/+10/+25 and UVF4 +24/+33/+61; SLATE8 gives +8.8/+9.6/+25.4 and +27.8/+34.9/+64.5; ATTRIB11 says UVF4 +28/+35.
3. 26-27 set ROI differs by base build: UV2 25.4 (SLATE8), 26.3 (ATTRIB11), 26.8 (graded), 27.5 (ungraded), 28.5 (PLAYER9, FEAT9); F2 31.0 vs 28.0 vs 28.3; MATCH9 has UVF4 base +49 vs +64.5.
4. PROXY11 says "plan on past-season figures" for Underdog; ATTRIB11, later, says past seasons do not validate today's legs.
5. Underdog Flex-4: help page 6x against in-app 7.2x (BLIND10); ATTRIB11 calls 6x vs 7.2x open; UDPAY11 closes 7.2x; VAR11 still shows "paid 2.4% less". No paid amount read.
6. Price repair: FAULT11 +6.9 [-3.8,+17.3], EVAL11 re-read realised +6.4 [-4.1,+17.3]. PARADOX11 says "recommendation stands"; EVAL11, later, lowers it to not urgent. The REPAIR11 runbook still says "today 12-28, push by 20:45 UTC".
7. F3 planning: +3..+8 (SLATE8), +8 (ATTRIB11), about -3..+6 (HIGHP11). The season simulations used 5.
8. PrizePicks planning: +4 (SLATE8 and season simulation), 2 (MULT11), about zero to slightly positive (SHADE11).
9. Season risk: season simulation says 43.5% negative on the live ladder, ALLOC11 36% (different worlds and edges).
10. VAR11 labels "+$1 per $25, no cap" as LIVE; the doubling ladder replaced it the same night. The deployment spec and owner answer of 19:53 also describe the old ladder.
11. DEPB report says Jessi's unit is the owner's unit; the later switch notes and text code cap her at $3. Whether the stored row stake or only her page and text are capped should be checked.
12. BTEST10 counts 20,352 quotes for adjusted_odds; the coordinator note says about 20,350.
13. FADE11 headline 18% false alarm and $1 cost against the honest 31% and $7.3 (use the latter).
14. Anchor slips must have legs in different games (same-game tables are cut). The files do not say this was verified for legs within one published PP slip.
15. Standing rule "Underdog: no Power above 2 picks" (11-23) against the 4-pick Standard idea (all legs must hit, i.e. a Power-type entry) in MULT11 and UDPAY11. The files do not reconcile them.

### Resolved by the coordinator, 12-28 11:3x UTC
- Items 5, 6: UDPAY11 (7.2x / 1.4x, 12x) and EVAL11 (repair not urgent, not on 12-28) are the current view. The runbook's "push today" is void: earliest 12-29, only with the owner's yes.
- Item 11: Jessi's page caps the bet at $3 (jessi worker v1.6.1 and later).
- Item 14: the publisher's opponent_guard refuses any slip with two legs of one game or team, or a leg with no known game, for all sets including PrizePicks.
- Item 15: the owner's rule stands (Underdog: above 2 picks must be Flex, 11-02; one 3-pick Standard approved as an exception 11-20). A 4-pick Standard therefore needs him to lift the rule first. Closed as a recommendation, kept only as a number.
- Item 1: the publisher keeps 10 substitutes for the Fliff top-10 set against 5 studied; only the order of use matters, no change proposed.
