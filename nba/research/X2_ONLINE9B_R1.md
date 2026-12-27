# X2_ONLINE9B_R1 - closing online pass (ONLINE9B, 2026-12-27 UTC)

Online research and closure checks only. No model or ROI test was run, no table was written, nothing was bet. Every test below is a proposal.

## Verdict
- 28 ideas logged: new and testable with stored data 5; partly closed 2; new but blocked by data 6; already closed or already known 15.
- The answer to "does any testable idea remain" is yes, five, all small. None has a source showing a verified edge on NBA pick'em. None comes near a proven route to the owner's bar.
- 30 Parallel_Search calls (about 90 queries). Spanish, Portuguese, Chinese, Japanese, Korean, Filipino, Greek, Turkish, French, Italian, Serbian, German and Lithuanian queries produced no method that was not already in X2_ONLINE9_R1 or the ledger.
- Closure was checked by regex over extracted docs, the SIG8, PROFILE, DISTILL and MATCH9 scripts and a few remote greps. Not every doc or research script was read in full. "New" means no hit was found. IDEA9B and MOVE9 had not published their docs at the time of writing.
- 2026-27 has already been read many times. Any test should fit on 2024-25, check on 2025-26, and treat 2026-27 as forward-only.

## New and testable with stored data

| id | idea | source | data needed | stored? | one-sentence test | closed? | pri |
|---|---|---|---|---|---|---|---|
| N1 | Arena scorekeeper factor for assists, blocks, steals, rebounds | van Bommel and Bornn, "Adjusting for scorekeeper bias in NBA box scores" https://link.springer.com/article/10.1007/s10618-017-0497-y ; https://journals.sagepub.com/doi/10.3233/JSA-200450 ; https://www.theringer.com/2020/01/21/nba/nba-home-court-assist-advantage | player game logs with venue | yes | build an as-of arena ratio per stat (controlling for the teams) and see whether hit minus p_win on those props moves with it in both seasons | no hit found; home/away (SIG8) is a different, coarser cut | P2 |
| N2 | Minimise days with no winner: pick the day's slips to maximise P(at least one wins), not slip EV one by one | Hunter, Vielma, Zaman https://arxiv.org/html/1604.01455v3 ; Haugh and Singal https://pubsonline.informs.org/doi/abs/10.1287/mnsc.2019.3528 | leg probabilities, same-game dependence, stored quotes | yes | greedy selection under the existing caps versus current selection; compare zero-win days, longest drought and ROI on 2025-26 | portfolio and exposure caps tested (PORT2, CLOSE9); this objective not found | P2 |
| N3 | Preseason minutes and usage as the October-November prior (new roles, rookies) | https://griffinhilly.com/singular/report.pdf | nba/data/nba_preseason_logs_2023_24 to 2026_27 | yes (files present) | among Oct-Nov legs, test whether preseason minutes minus the carryover minutes explains hit minus p_win | scraper docstring intends it as an opening prior; no result found, and no hit in load_baseline_history.py or fit_minutes_allocator.py (other code not checked) | P3; next usable live window is 2027-28 |
| N4 | Player effect of a previous game that went to overtime, alone and on a back-to-back | https://www.goatedbets.com/rest-rust-layoffs-study | game logs (game length) | yes | hit minus p_win for high-minute players after overtime, by stat and side | BADDAYS looked at same-day overtime only; ONLINE_R5 cites a team-level b2b-after-OT figure; the SIG8/R6TEST overtime flag bug concerns same-game OT; no player prior-game test found | P3 |
| N5 | History against the likely primary defender or defending team's matchup assignments | nba_api matchup endpoint, https://github.com/swar/nba_api | nba/data/nba_matchups_pergame_(season)_(month).json | yes (monthly shards) | as-of points and attempts per matchup minute against the opponent's usual primary defender, tested for an increment over p_win | MATCH9 did not load these shards; static defender ratings were tested and rejected (PRIOR_WORK_INDEX, N01). Small samples per pair and unknown lineups make a gain unlikely | P3 |

## Partly closed

| id | idea | source | note | pri |
|---|---|---|---|---|
| R1 | Previous night's league-wide over rate shifts tonight's over hit rate (book overreaction) | Management Science https://pubsonline.informs.org/doi/10.1287/mnsc.2022.00456 | BADDAYS tested yesterday's result and lag-1 autocorrelation of portfolio days (under 0.03); a leg-direction version on all props was not found. Stored. | P3 |
| R2 | Newer model families (mixture density, graph, transformer, tabular foundation) | ML sports literature found in search | MLPRED and LEGRANK found no outcome-model gain over the market-based p; these exact architectures were not run | low |

## New but blocked by missing data

| id | idea | source | what is missing | free capture would need | before lock? |
|---|---|---|---|---|---|
| B1 | Public attention fade: spike in a player's Wikipedia pageviews | https://www.reading.ac.uk/web/files/economics/emdp202110.pdf ; API https://wikimedia.org/api/rest_v1/metrics/pageviews/api-spec.json | pageviews and a player-to-article map | daily pull of prior-day views (history from 2015-07, so it can be backfilled); generic User-Agent | yes, previous day's views |
| B2 | Underdog Flex: with a modifier above 1, the one-loss payout depends on which leg lost | https://help.underdogsports.com/en/articles/8974208-shifted-payouts ; https://help.underdogsports.com/en/articles/13161362-pick-em-flex-flexed-payouts | the per-losing-leg amounts; the help pages give no formula | read the in-app entry details on a few boosted Flex quotes; then check settlement and the value ranker | yes (shown at entry) |
| B3 | PrizePicks team picks inside player lineups, priced against sharp game lines | https://www.prizepicks.com/playbook-article/stack-player-team-picks-lineup-how-to | team-pick multipliers (game lines are stored) | capture team-pick quotes with timestamps; Power only and needs player picks, per the article | yes |
| B4 | College and summer-league priors for rookies | https://journals.sagepub.com/doi/full/10.1177/1527002520959138 | college and summer-league box scores and a name map | one-off pull before each season | yes |
| B5 | Coach pre-game quotes and minutes limits as text | https://statyx.io/nba-props/courtwatch ; https://presserwire.com/nba/availability | timestamped news text | forward-only capture with first-seen time; terms of each site not checked. MATCH9 tested injury-report wording only | partly |
| B6 | Public bet share and reverse line movement on props | https://www.elitepicks.ai/articles/why-public-money-percentages-mislead-on-player-props | prop bet and money shares | no free source found | n/a |

Seen again and already in X2_ONLINE9_R1, so not counted: rotation stints for lineup plus-minus and possession simulation (ONLINE9 rows 25, 43; https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/endpoints/gamerotation.md , https://arxiv.org/html/2601.15000 ); per-game tracking and potential assists (row 45).

## Already closed or already known

| id | idea | closed by |
|---|---|---|
| C1 | Today's line ranked against the player's own earlier lines (https://www.goatedbets.com/hot-hand-streaks-study) | line versus own means: SIG8 line_vs_mean10/20/season, PROFILE own_line_vs_mean40; the rank form is a near-duplicate |
| C2 | Confirmed-starter feed (daily_lineups JSON, late release) | LATE_R1 (known; live capture still missing) |
| C3 | Parimutuel second-stage blend and discounted Harville | X2_RESID_R1 and stacking work |
| C4 | Leg-count optimum (Whelan) | STRUCT8 |
| C5 | Kelly with uncertain edge, Bayesian drawdown control | stakes fixed by owner; X2_CLOSE9_R1 |
| C6 | Sequential e-value stop rule | CUSUM with calibrated threshold in the forward registry |
| C7 | Survival or hazard model for fouls and exits | PLAYER9, MINRISK |
| C8 | Over bias seen on prediction markets | PMKT, BANDS8 |
| C9 | Opponent volume allowed versus player share | matchup work (SIG8, MATCH9); exact closing line not re-verified |
| C10 | Home/away rebounding | SIG8, TRAIL8 |
| C11 | Favourite-longshot bias in props | ALT_R1, LEADS_R1 |
| C12 | Tip time | PLAYER9 |
| C13 | Around the All-Star break | SIG8 post_allstar flag (pre-break games not seen separately) |
| C14 | New team after a trade | MATCH9 |
| C15 | Median versus mean skew | X2_BASE2_R1 |

## Method note from the academic search
A 2023-2025 line of work finds that apparent sports-market inefficiencies often fail to persist from season to season (Winkelmann and co-authors, https://journals.sagepub.com/doi/full/10.1177/15270025231204997 ). This supports keeping any N1-N5 hit on the forward registry before it is used.
