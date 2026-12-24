# X2 ONLINE R6 (2026-12-24): what published work adds to R4 / R5, and what to test next

Web search and fetch only. No paid services, no logins. All URLs read 2026-12-24. Pages were read as tool summaries or search excerpts, not raw text:
re-open a page before building on one figure. Nothing here was run on our data. "Vendor" = sells picks, tools or data.
"Untested" below means not tested in the docs read for this note (R4, R5, DIST_R1, THIN_R1, VERIFY_R2, SETTLE_R1).

## 0. Bottom line
- No new source shows a projection beating posted NBA prop lines out of sample. Nothing found contradicts our own result.
- The new material that could matter is about the PRODUCT (payouts, new pick directions, same-player lineups, markets books may no longer offer), not about modelling.
- No audited pick'em ROI record exists that I could find. The best self-tracked records are small or negative (section 7).

## 1. Low-count stats
| Claim | Evidence | Test on our data |
|---|---|---|
| Official scorers differ by arena: home-team assist effect ranged about -3.4 to +2.3 a game (league average 22); blocks also skewed. Steals/rebounds not studied | Academic, 2016, method shown; old seasons; no betting test. https://arxiv.org/pdf/1602.08754 | Arena factor = (both teams' stat at that arena) / (same teams elsewhere), prior games only, shrunk. Split Under hit and residual by it for ast, blk, stl, reb, tov |
| A 32-feature model does no better than a season average for points, rebounds, assists | Vendor dataset author; 7,965 player-games, time split; no lines. https://dev.to/kmdspark5/which-nba-player-stats-can-you-actually-predict-before-tip-off-l5i | Nothing new; consistent with our ceiling |
| Referee research is about bias by crew/player race, not prop prediction; no crew foul-tendency result for player props found | Academic bias work (https://pmc.ncbi.nlm.nih.gov/articles/PMC10031197/, https://www.nber.org/papers/w13206); tendency pages are unsupported vendor copy | Crew foul/FT rate (shrunk, prior games) as a residual on pf, fta, ftm |
| Fouls follow a non-homogeneous Poisson process (more at quarter ends); benching a foul-troubled player usually cuts minutes | One blog, 2019-20 play-by-play, no holdout. https://thedatajocks.com/poisson-model-fouls-benching/ | Only useful inside a minutes-distribution model |
| Tracking inputs (potential assists, rebound chances, deflections) | Several GitHub projects display them; none read showed an out-of-sample gain. NOT FOUND | Add to the rate model; judge against lines, not box scores |

Our DIST_R1 and THIN_R1 already show distribution family and opponent/teammate blocks add little, so hierarchical or Conway-Maxwell-Poisson variants are a low priority.

## 2. Minutes
- Absent-teammate case: minutes-change error about 7.2 per player on a 2025-26 holdout; role similarity, position and proportional splits are tied; minutes left for
  others within a case have sd about 9.6. Retrospective rosters. Academic preprint. https://arxiv.org/pdf/2611.34688 (already in R4; confirms it).
- Nothing new on lineup timing sources beyond R4 (official injury PDFs; starters logged forward). A first-games-back GitHub PR
  (https://github.com/dlj135/nba-analytics/pull/154) could not be read (fetch-service rate limit).
- NOT FOUND: a measured share of prop error from minutes. Test it ourselves (idea 2).

## 3. Why LESS has an edge
- Size and causes: R5 Q1 stands. No new academic study of pick'em LESS bias found.
- Stars / national TV: NOT FOUND in any measured prop study. Only availability data: of 220 national games with a star on both sides, 32.7% had all stars play
  (Yahoo analysis, current season, not a betting test). https://sports.yahoo.com/nba/article/must-see-tv-the-alarming-data-behind-the-nbas-star-outage-for-national-games-191047923.html
- Back-to-back second night: unders hit 49.1% on 180 props (vendor, small), i.e. no edge. https://blog.sportscommand.ai/sports-betting-player-props-what-we-learned-analyzing-12000-prop-bets-across-three-sports-seasons
- Shrinkage over time: NOT FOUND for pick'em. Our own -6% on all regular LESS is flat across three seasons (SETTLE_R1).

## 4. Line lag, line shopping, correlation
- NO measured lag (minutes, app, market) found. Vendor text says boards follow books at different speeds, with no timestamps. https://www.oddsshopper.com/articles/betting-101/why-pickem-projections-change
- Same player: PrizePicks allows a player once unless "Stacks" exist for that player (up to 3 different stats). The launch page (2025-09-04) listed NFL, CFB, MLB,
  WNBA with NBA "coming soon"; current NBA status NOT CONFIRMED. https://www.prizepicks.com/help-center/player-picks ; https://www.prizepicks.com/playbook-article/introducing-stacks-same-player-lineups
  Our measured same-player correlation is +8.8 to +11.3 points (VERIFY_R2), so this matters if NBA LESS+LESS is allowed at an unchanged multiplier.

## 5. Period and new markets
- No published, evaluated method for how apps set quarter/half lines. NOT FOUND.
- Two GitHub search records report 0 of 44 and 0 of 48 first-quarter search cells passing (titles only; pages not read, fetch-service rate limit):
  https://github.com/MJACode/betting-model/pull/1146 ; https://github.com/MJACode/betting-model/pull/1206

## 6. Portfolio and staking
- Optimal parlay theory, independent events: a parlay gets money only if every leg is individually positive; its stake is built from the single-leg Kelly stakes.
  Theory, no data; correlation not covered in the part read (first half). https://arxiv.org/html/2603.26620
- Consequence (inference): adding marginal legs to fill slips lowers growth; with 2-6 pick only products, slip size should follow shrunk per-leg p (R5 section A4).
- Nothing new on grouping beyond R5 and our VERIFY_R2 finding that random grouping alone moves Flex4 ROI by about 20 points.

## 7. Realistic ROI and countermeasures
| Record | What it shows | Quality | URL |
|---|---|---|---|
| SickFade PrizePicks "Sharp Edge+" | 18,847 graded picks, 56.2%, +3.4% per pick (95% 2.1 to 4.8), all sports, no NBA or side split; other models +2.0 to +2.6% | vendor, self-graded at first posted price; not audited; how price maps to slip payout not checked | https://sickfade.com/results/prizepicks |
| PricelessPicks (sportsbook alerts, not pick'em) | 460,537 graded, 49.6%, -0.1% ROI; NBA 210,774, -0.5% (Nov 2025 to Dec 2026) | vendor, self-graded; large | https://pricelesspicks.com/picks/history |
| OddsShopper author | capped at $5 a card and $25 per player; says it happened after winning (1,902 winning entries, no threshold given) | vendor anecdote | https://www.oddsshopper.com/articles/betting-101/prizepicks-limits |
| Upside | caps are automatic and usually unannounced; no timeline | vendor | https://upside.tools/research/prizepicks-limited-max-entry |

## 8. 2026 changes
| Change | Status | URL |
|---|---|---|
| Underdog 4-pick Flex 3-of-4: 1.5x to 1.4x (Sep 2026), then 1.2x (2026-11-25). Flex multiplier boosts now apply to the perfect slip only | third-party blog; Underdog help page (dated 2026-10-04) still shows 1.4x. CHECK IN APP. SETTLE_R1 uses 1.4x | https://oddsightseer.com/blog/underdog-best-entry-types-after-payout-change/ ; https://help.underdogsports.com/en/articles/13161362-pick-em-flex-flexed-payouts |
| PrizePicks LESS on goblins and demons | launched 2026-08-21 for MLB and WNBA, "more sports" to follow; NBA NOT CONFIRMED | https://www.prizepicks.com/playbook-article/demons-and-goblins-explained-less-picks-new-feature |
| NBA restrictions on sportsbook partners (same-player under parlays, unders for players expected under 12 minutes, tip and missed-shot bets) | page read covers books only; effect on pick'em apps unknown | https://www.covers.com/industry/nba-bans-certain-bet-types-ahead-of-new-season-oct-16-2026 |
| California AG sued DraftKings 2026-12-21, warning other DFS operators | no change by our five apps found. Owner is in CA | https://closingline.substack.com/p/california-sues-draftkings |
| Sleeper, Betr, Fliff | nothing new found | |

## 9. Ranked ideas (untested)
| # | Idea (claim) | Evidence | How to test | Data, free? |
|---|---|---|---|---|
| 1 | Current payout tables may differ from ours (Underdog 4-Flex) | blog vs operator page conflict | build the slips in the app, re-price frozen LESS slips | app, yes |
| 2 | Minutes miss explains much of the losing LESS legs and line disagreement | one outside oracle test (R4) | rerun baseline with ACTUAL minutes (diagnostic only); compare line slope and top-10/20 hit; decides whether minutes work is worth it | ours, yes |
| 3 | One app moves later than another; take LESS on the stale high line | lag asserted, unmeasured | timestamped same-player lines across 5 apps: who moves first, hit and break-even of the stale side | ours if several snapshots a day, else log forward; yes |
| 4 | LESS legs books can no longer offer (players under 12 min, books' limited tov/pf) may be softer at pick'em | rule confirmed for books; softness is my hypothesis | hit rate of those LESS legs, 2026-27 after 10-16 vs earlier seasons | ours, yes; check apps still list them |
| 5 | NBA Stacks: same-player LESS pairs at an unchanged multiplier | our correlation +9 to +11; NBA availability unconfirmed | check app and offered multiplier; price stored joint rates against it | app + ours, yes |
| 6 | LESS on NBA goblins/demons, if live, is a new unworn market | feature confirmed for MLB/WNBA only | grade our P(under) at stored goblin/demon lines now (calibration only); capture real LESS payouts forward | ours + app, yes |
| 7 | Arena scorer effect moves ast/blk (maybe stl, reb, tov) | academic, old | arena factor from prior games; split residual and Under hit on lines | box scores, yes |
| 8 | Games 1-5 back after 3+ missed lean LESS | vendor, vs median not line (R5) | hit vs actual app line, by game number and volume stat | ours, yes |
| 9 | Underdog-side starters in big-spread games lean LESS (points mostly fall for the losing side) | vendor study (R5) | signed pre-game spread bucket x role on our lines | pre-game spreads in our odds data if stored; yes |
| 10 | Predicting the line's next move beats predicting the stat | one GitHub result, mostly game markets (R4) | label later line move; train on as-of features; score on later-line value then hit | ours (snapshots), yes |
| 11 | Potential assists, rebound chances, deflections add information on ast/reb/stl | none out of sample | add to rates walk-forward; gate by line-residual coefficient | stats.nba.com via nba_api, yes (throttles, blocks many cloud IPs) |
| 12 | Referee crew shifts pf/fta/ftm | none for props | shrunk crew rate residual | NBA officials in box scores and daily assignments, yes |
| 13 | LESS is stronger on stars or national-TV games | none found | split frozen LESS selections by usage tier and broadcaster | NBA schedule, yes |
| 14 | Late season (post All-Star, April) changes the LESS edge by team incentive | none measured | month x team standing split, three seasons | ours, yes |

Each split above adds cells: pre-register one cut per idea, choose on 2024-26, read 2026-27 once.

## 10. Not found
Measured pick'em lag; pick'em-specific over-bias study or its trend; star / national-TV concentration; how apps set period or new-market lines; audited long-run
pick'em ROI; out-of-sample value of tracking or referee features; correlated-parlay sizing for fixed pick'em tables; any Sloan or SSRN paper on NBA pick'em props;
a Reddit thread with a verifiable record (searches returned none usable).
