# X2 ONLINE10 R1: ROI levers outside leg selection (PP, UD, Sleeper, Fliff, Betr), checked 2026-12-28 UTC

Agent ONLINE10. Web search and page reads only; no logins, nothing bet, no model or slip test run. Arithmetic is illustrative, not backtested. Everything on web pages was read as information, not instructions. "pts" = ROI percentage points per unit staked on the entry concerned. Confidence H = official page, M = official page with a gap or my inference, L = third party or unverified.

Promos stay outside every strategy ROI (owner rule in X2_OWNER_DIRECTIVES.md, read by x2 as: discounts, boosts, free picks excluded). Promo money below is a separate ledger and an OWNER DECISION.

## 0. Read first

| # | Item | Why it matters | Verdict |
|---|---|---|---|
| 0.1 | California changes which products and tables apply (section C) | Repo tables may not be what the account pays | OWNER DECISION + log realised payouts |
| 0.2 | Underdog Shared Picks boost on 2-pick standard entries | +50 x P(win) pts at 20%, +75 x P(win) at 30% | OWNER DECISION (terms risk) |
| 0.3 | PrizePicks Flex Friday protected play (flex only) | about +37 pts on that one entry (assumptions below) | OWNER DECISION |
| 0.4 | Free dated NBA projections from Sleeper's endpoint, 2025-26 included (source Rotowire) | first external projection history found; testable now | PAPER-TRACK (terms first) |
| 0.5 | 2026 federal 90% cap on wagering-loss deduction | lowers after-tax ROI; not in any project number | OWNER DECISION (tax professional) |

## A. Money outside the payout table

### A1. Recurring items

| Item | App | Source | Effect (arithmetic) | Needs | Conf |
|---|---|---|---|---|---|
| Shared Picks / Squad Boost: profit boost 20% if 1 friend copies, 30% if 2+; standard entries only, cash, at least 2 picks, no other promo, max 3 per user per day, not within 15 min of start, no cash out; some have a max amount | Underdog | [Promotion types](https://help.underdogsports.com/en/articles/17746490-promotion-types-details), [Squad Boost](https://help.underdogfantasy.com/en/articles/13591258-shared-picks-squad-boost) | 2-pick 3.5x: profit 2.5 becomes 3.0 (3.25). Break-even per leg 53.45% to 50.0% (48.5%). At P(win)=0.31: +15.5 (+23) pts. At $2 x 3 a day = $6 covered: about +$0.93 (+$1.40) a day | App must show it in CA; a second real person copying; max amount | H rule, L availability |
| Swipe screen: automatic profit boost (20% per product page) on entries built inside it | Underdog | [Swipe](https://help.underdogfantasy.com/en/articles/10847106-swipe-games), [Pick'em page](https://www.underdogsports.com/games/pickem) | 2-pick: +50 x P(win) pts, but only players the swipe deck offers, so P may be lower than the engine's | Check whether engine legs appear there, and the max | M |
| Spin to Win: reels of popular players, sometimes a +50% boost | Underdog | [Spin to Win](https://help.underdogsports.com/en/articles/17342431-spin-to-win-how-it-works) | player choice is restricted and random; most entries get no boost | none | H |
| Playback: share of entry fees returned as bonus cash for selected users/periods (example 5%) | Underdog | [Playback](https://help.underdogsports.com/en/articles/8974179) | +5 pts x bonus value on covered volume when offered | watch account | M |
| Flex Friday protected play: one flex entry each Friday, a loss returns as bonus lineups; capped at a shown maximum | PrizePicks | [Promo page](https://www.prizepicks.com/promos/flex-friday), [return notice, from 2026-06-05](https://www.prizepicks.com/playbook-article/flex-friday-protected-play-is-back-promo). An older page at /flex-friday shows a 40% boost instead; check the app | 3-pick flex, p=0.58: P(0 or 1 hit)=0.381. Bonus lineup worth about 0.98 per $1 if used on a 6x power 3 with p=0.58 (5 x 0.195). Added: 0.381 x 0.98 = +37 pts on that entry; at $5 about $1.9 a week | opt in; record max | M |
| Profit boost tokens | PrizePicks | [Boosts](https://www.prizepicks.com/promos/profit-boosts) | adds b x (M-1) x P(win). b=50%, 3-pick 6x, p=.58: +49 pts | frequency unknown, log it | M |
| Discounted lines (Taco Tuesday), Flash Sales, Guarantee Picks, Missions | PrizePicks | [Promotional offers](https://www.prizepicks.com/help-center/promotional-offers) | excluded by owner rule | none | H |
| Early Payout / cash out once 2 players from different teams have started. Chart estimates: 2of3 3.2x, 2of4 2.75x, 3of4 5.25x, 4of5 10.4x, 5of6 19.6x | PrizePicks | [Payouts](https://www.prizepicks.com/help-center/payouts) | versus power top prize the offer equals holding only if the remaining leg p is 0.53, 0.525 (3of4), 0.52, 0.52. Holding is slightly better for p near 0.58; cash out helps only when the leg has re-priced below those | log live offers (forward) | M |
| Super Squads (2-5 friends): promo meter; Squad Bank returns an unpublished share of fees and winning profits weekly to one random member | Sleeper | [Super Squads](https://support.sleeper.com/en/articles/12100267-super-squads) | rakeback-like, size unpublished | log | M |
| Pools: 100x to top VS score or the guaranteed VS multiplier, higher of the two; small beginner pools 3x | Sleeper | [Pools](https://support.sleeper.com/en/articles/9047931) | 2-3 picks at $5 rarely contend; treat as zero | none | M |
| Extra Prize Payout: after guaranteed Contest Score payouts, the rest of the prize pool is split among winners | Fliff Pick'em | [Rules](https://www.getfliff.com/fliff-pickem-contest-rules), [Winnings](https://fliff.zendesk.com/hc/en-us/articles/28262784287378-When-will-I-receive-my-winnings) | realised payout is at or above the product table; size unknown. Project maths omits it | owner records it on every settled entry | H exists, size unknown |
| Daily $1 free entry (one page says when balance is empty) | Fliff | [Pick'em](https://getfliff.com/pickem) | under $1 a day of free entry value | none | L |
| XP loyalty (play-money games only); Fliff Cash sweepstakes (playthrough 1x-20x, $50 min redemption) | Fliff | [Play-through](https://fliff.zendesk.com/hc/en-us/articles/21474489587730-Play-Through-Conditions) | zero for this owner: sweepstakes side not available in CA (C) | none | M |
| Boosted picks, No Sweat / Protected promos, Place and Get, Mystery Multiplier, invite-only 1x deposit matches | Betr | [Promo rules](https://help.betr.app/en/articles/11944192), [matches](https://help.betr.app/en/articles/10003501) | account-specific; Betr Bucks expire in 30 days | log offers | M |
| No standing cash-value loyalty programme found for PrizePicks, Underdog pick'em (Gladiator is drafts only), Sleeper, Betr (Betr Ballers Club mentioned by a third party, not read) | all | searches | 0 | none | L-M |

### A2. One-off money (only if that account is new or never deposited; owner status unknown)

| App | Offer | Playthrough | Source |
|---|---|---|---|
| PrizePicks | play $5, get $50 in lineups; deposit bonus lineups 1 to 5 by size | 1x deposit; bonus expires 90 days | [Offers](https://www.prizepicks.com/help-center/promotional-offers) |
| Underdog | play $5-10, get $50 bonus entries (entries of 2x or more; profit only); deposit match | help says deposit 3x, bonus 1x, 14 days; match terms say 1x unless stated (conflict, read the offer) | [Deposit match](https://help.underdogsports.com/en/articles/10813609) |
| Sleeper | 100% match up to $100 | 1x deposit+match in 30 days | [WSN, third party](https://www.wsn.com/dfs/bonuses/sleeper) |
| Betr | 50% match up to $100 plus free entry up to $50 (to 2027-01-30) | 1x | [Betr](https://help.betr.app/en/articles/19079366) |
| Referrals | PrizePicks up to 10 per 30 days; Betr $20 each side (to 12-31); Sleeper up to 20 friends | varies | [Betr refer](https://help.betr.app/en/articles/14357255) |

Upper total if every one were unused: roughly $250-300 of one-time value. It does not repeat.

Coverage of volume: boosts and protection are capped (3 a day, one a week, per-offer maxima). At the owner's stakes the covered share of daily volume is small except Underdog Shared Picks. Referral or household schemes: Underdog allows separate family accounts but forbids sharing them, and its terms ban multi-accounting and bonus abuse ([duplicate accounts](https://help.underdogfantasy.com/en/articles/10738711-duplicate-accounts)). Do not build a plan on extra accounts.

## B. Other game types on the same projections

| Game | App | Payout / break-even | NBA / CA | Use of a small edge | Verdict |
|---|---|---|---|---|---|
| Streaks: 2 opening picks then one at a time to 11, cash out after each; base 3, 6, 10, 20, 35, 65, 120, 225, 425, 1000x for 2 (3x) to 11, adjusted by each pick's multiplier; no promos; max 3 live; [rules](https://help.underdogsports.com/en/articles/11007684) | UD | break-even per leg: 2: 57.7%, 3: 55.0%, 4: 56.2%, 5-10: about 55%, 11: 53.4%. Standard table is better at 2, 3, 4 and equal from 5 to 8 | CA not confirmed | picks can come from different days: a 5-streak of the daily rank-1 leg pays 20x. Illustration: 20 x .58^5 - 1 = +31% vs 20 x .565^5 - 1 = +15% for a same-day top five | PAPER-TRACK; testable (stored legs, chain replay, shuffle null) |
| Champions: share of winners' points, fee x multiplier; about $1 a point typically, less on popular picks; boosts allowed (paid as bonus cash) | UD | [points](https://help.underdogsports.com/en/articles/10743467-how-are-champions-points-calculated), [differences](https://help.underdogsports.com/en/articles/10730924-payout-differences-and-discrepancies) | the CA pick'em product | unpopular legs pay more per point; project has no field-ownership data | NOT TESTABLE (field results); owner logs $ per point |
| Rivals, Ladders, Team Picks / prediction legs | UD | not analysed beyond existing repo notes | CA unverified | no data | NOT TESTABLE |
| P2P leaderboard above the minimum table (power 3/6/10/20/37.5) | PP (CA) | [potential outcomes](https://www.prizepicks.com/help-center/potential-outcomes): paid the higher of guarantee and leaderboard | yes | free upside, small; record it | HAVE (log) |
| Live Squares / in-game projections | PP, UD, Sleeper | no lines stored | yes | see F | NOT TESTABLE |
| Group Play (P2P) | Betr | [Group Play](https://help.betr.app/en/articles/9740768) | some states | field unknown | NOT TESTABLE |
| Sportsbook-style markets, Fliff Streaks | Fliff | sweepstakes coin | not CA | none | NO GAIN |
| Pick'em leaderboard competitions | Sleeper | [competitions](https://support.sleeper.com/en/articles/15179938) | NBA varies | bonus on volume, not edge | NO GAIN at these stakes |

## C. Rules that change the maths

| Item | App | Source | Effect | Conf |
|---|---|---|---|---|
| CA Attorney General opinion (2025-07) calls pick'em incl. P2P illegal betting; suit against DraftKings 2026-12-21; PrizePicks sued 12-23 over its CA Arena game with a settlement filed the same day | all, CA | [OAG](https://oag.ca.gov/news/press-releases/attorney-general-bonta-sues-draftkings-operating-illegal-sports-gambling), [PPC Land](https://ppc.land/prizepicks-was-sued-over-its-california-game-a-deal-was-filed-the-same-day) | access and product can change mid-season; balance at risk | H news |
| CA pick'em product: Underdog = Champions only; PrizePicks = peer-group with minimum guarantee; Fliff Pick'em yes, sweepstakes no (Penal Code 337o, 2026-01-01); Sleeper and Betr picks list CA | per app | [UD availability](https://help.underdogsports.com/en/articles/8923390-pick-em-drafts-availability), [337o](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=PEN&sectionNum=337o), [Sleeper](https://support.sleeper.com/en/articles/12454375-where-can-i-play-ios), [Betr](https://help.betr.app/en/articles/9461963-which-states-does-betr-operate-in) | Underdog backtests on the standard table may not describe CA payouts | H |
| Location: must be physically in an eligible state; VPN banned | all | [PP VPN](https://www.prizepicks.com/help-center/vpn) | no entries from outside an eligible state | H |
| Underdog standard 3.5/6.5/12/20/35/65/120; flex all-hit 3.25/6/10/25 (3-6); max 5000x; dollar limits per player and entry, pending-count limits | UD | [limits](https://help.underdogsports.com/en/articles/10993883) | 4-flex all-hit 6x here vs 7.2x stored in repo (flagged by earlier rounds) | H |
| Same-team/game can cut payout; team picks Power only, need 2+ player picks, no promos; 2-pick tie with 1 correct pays 1.5x | PP | [payouts](https://www.prizepicks.com/help-center/payouts) | see X2_APP_RULES_OFFICIAL.md | H |
| In-game entries are not voided for playing time or injury | Sleeper, UD | [Sleeper](https://support.sleeper.com/en/articles/6998002), [UD](https://help.underdogsports.com/en/articles/10361705) | removes void protection | H |
| Tax: from 2026 only 90% of wagering losses deductible federally, only if itemising, up to winnings; not repealed as of 2026-12-24. California does not conform | all | [IRS Pub 529](https://www.irs.gov/publications/p529), [FTB](https://ftb.ca.gov/about-ftb/data-reports-plans/summary-of-federal-income-tax-changes), [status](https://claritytaxcounsel.com/guides/90-percent-gambling-loss-rule) | example: losses $6,000 on a year netting $1,500: $600 disallowed, federal taxable $2,100. Without itemising no loss deduction. How pick'em entries net into winnings is not settled here | H rule; not tax advice |

## D. Account longevity

| Point | Source | Meaning |
|---|---|---|
| PrizePicks sets max entry per member, sport and stat at its discretion; users report cuts to $5 without notice, including people with modest profit or Friday-promo-only play | [upside.tools](https://upside.tools/research/prizepicks-limited-max-entry) (L), [PP offers](https://www.prizepicks.com/help-center/promotional-offers) | at a $5 stake a $5 cap does not bind; a cap below $5 or per-stat cuts would |
| Triggers reported for sportsbooks: beating the closing line, hitting stale lines after news, promo-only play; DFS reported as less aggressive | [bonusbetbankroll](https://bonusbetbankroll.com/guides/sportsbook-account-limits/), [parlayersfs](https://parlayersfs.com/blog/why-sportsbooks-limit-winning-bettors-and-how-to-avoid-it) (both L) | late-news entries and boost-only use are the patterns to expect attention on |
| Underdog limits per player and per entry; Fliff may cap redemptions (sweepstakes) and selections | [UD](https://help.underdogsports.com/en/articles/8974264) | plan assumes small stakes; scaling is not guaranteed |
| What long-term winners do about limits: no reliable account found beyond general advice | third party | no tested method; verdict NOT TESTABLE |

## E. Free external projections with history

| Source | Gives | History | Automated use | Verdict |
|---|---|---|---|---|
| Sleeper `api.sleeper.com/projections/nba/{season}/{week}?season_type=regular` (company field: rotowire) | per player-game: seconds (minutes), pts, reb, ast, shooting, blk, stl | yes: a 2025-26 week 10 page returned dated rows with stats (one read, partial view). Third parties report this and last season ([HowardDB](https://github.com/JakesEmporium/HowardDB/pull/65), [courtside](https://github.com/naedtan/courtside/pull/37)) | undocumented endpoint; [docs](https://docs.sleeper.com/) say the public API is free for non-commercial use, under 1000 calls a minute; Rotowire rights not checked | PAPER-TRACK; best new test data |
| [DARKO](https://www.darko.app) | next-game minutes and stats, CSV | ratings back to 1996-97; no dated pre-game projection archive confirmed | [terms](https://www.darko.app/assistant-terms): non-commercial charts; bulk data by permission | ask before capture |
| [ND Horizon Leo](https://ndhorizon.com/data-feed) | minutes, pts, reb, ast; frozen at tip; graded CSV | 2026-27 only | CC BY 4.0 (cleanest licence) | PAPER-TRACK forward; accuracy unproven |
| [Drop Coverage](https://thedropcoverage.com/api) | JSON projections and lines; members' fields open until 2027-01-01 | box scores and trends from last season; projection history not stated | free with link-back | low priority |
| [DFF](https://www.dailyfantasyfuel.com/nba/projections), [FanDuel Research](https://fanduel.com/research/nba/fantasy/dfs-projections), RotoWire optimiser | fantasy points, CSV | none found | terms not read | NOT TESTABLE |
| [Dimers](https://www.dimers.com/terms-of-service), [RotoGrinders](https://rotogrinders.com/terms-of-service) | projections | none free | terms forbid scraping | do not automate |

Blend evidence: a Kalshi NBA props study gave its model weight 0.44 beside the market and still lost after fees ([akilatrades](https://github.com/akilatrades/sports-market-maker/blob/main/docs/nba-model.md)); a small project anchored to DraftKings prices beat them on log loss in 76% of resamples ([benlu27177](https://github.com/benlu27177/nba_parlay)); [hoopvantage](https://hoopvantage.com/backtest) finds no gain against closing game lines, some against opening. Project tests so far found model blends add nothing, so expect little.

Test design for the Sleeper data: (1) leakage first: rows seen carried update stamps after the game date, so check that projected minutes do not react to overtime, blowouts or in-game injuries (courtside reports none); (2) join by player-date to 2025-26 legs; (3) feature = (projection - line) / player sd, added to the market-anchored probability; fit on earlier dates only; (4) date and player shuffle nulls; (5) judge log loss and top-K hit rate.

## F. In-game, live, second half

PrizePicks Live Squares, Underdog in-game projections and Sleeper in-game contests (second-half markets include overtime) exist for NBA. How lines are set is not published. No evidence of softness found; live markets are reported to carry more margin than pre-game (third party). Nothing stored to test. NOT TESTABLE.

## G. Other apps (information only; state lists not verified line by line)

| App | NBA table | Note |
|---|---|---|
| Dabble | all-in 2:3, 3:6, 4:10, 5:20, 6:40, 7:80, 8:150 | 31 states + DC ([rules](https://help.dabblefantasy.com/en/articles/12051143-general-game-rules)); 6+ picks above PP/UD tables |
| Vivid Picks | 2:3, 3:5.5, 4:10, 5:20, 6:30, social boost up to 6x | [payouts](https://www.vividpicks.com/payouts) |
| DraftKings Pick6, ParlayPlay, Splash, Chalkboard, Boom | dynamic or P2P | Pick6 is under CA suit |
| Kalshi / Novig exchanges (not pick'em) | single-leg taker fee about 0.07 p(1-p) / 0.03 p(1-p): break-even about 51.75% / 50.75% at even price | far lower margin than any pick'em; CA status contested ([Kalshi guide](https://www.hitanalytics.xyz/blog/kalshi-nba-player-props-guide-2026-27), third party) |

Underdog's 3.5x stays the best base 2-pick seen.

## H. Lists

Testable with stored data: (1) Underdog Streak chain of daily top legs vs same-day 5/6-pick; (2) boost and protected-play arithmetic applied to existing 2-pick/flex strategy results, kept in a separate ledger; (3) Sleeper/Rotowire projection feature on 2025-26, after the terms decision.

Needs forward capture: cash-out offers, Champions dollars per point, PrizePicks group payout, Fliff Extra Prize, promo offers and their maxima, realised payout vs table (stored placements so far: 3 PrizePicks rows from 2026-10-25, none for the other apps).

Owner decisions / actions: confirm per app what the CA account shows (format, table, Shared Picks, Streaks, Swipe); log realised payouts and every offer; decide whether promo money is tracked (never mixed into strategy ROI); decide on Sleeper projection capture given terms; ask a tax professional about the 90% rule and itemising; weigh CA legal and balance risk (withdrawing regularly limits risk, it is not an ROI gain).

Verdict count: no item here is ADOPT for strategy ROI. Nothing was tested; all effects are rule arithmetic.
