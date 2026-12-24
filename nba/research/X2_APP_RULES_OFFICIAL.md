# X2 app rules from the operators' own pages (NBA player picks)

All pages read 2026-12-24 (several through a fetch tool that returns a stored copy from that day and summarises; wording below is paraphrase). No login, no account, nothing submitted. No settled entry was checked.
Confidence: **high** = operator's current rules page says it explicitly; **medium** = operator page implies it; **low** = third party only or not found.

## Bottom line

LESS/Under on a player who plays and then exits early is **graded on the final box score** (a normal result) on all five apps' published rules. None of them publishes a void for Unders. The "Under voided" worst case in X2_R5TEST_R1 is not supported by any published rule.
Open risks: (a) PrizePicks' discretionary DNP, including wording about "very limited activity"; (b) operators' sole-discretion void clauses; (c) NBA thresholds that live only in the in-app scoring chart (not read).

## PrizePicks

Sources:
- A. "DNPs, Reboots, and Ties", updated 2026-10-19: https://www.prizepicks.com/help-center/dnps-reboots-and-ties
- B. "Reboots": https://www.prizepicks.com/reboots
- C. "NBA Reboot Policy" 2023-24 (PDF): https://cdn.prod.website-files.com/64b5f8bfc12b3ec8aef889d7/65371d4892bdb24d857cb984_NBA%20Reboot%20Policy.pdf
- D. 2023 NBA Reboot rules (PDF): https://assets.website-files.com/5c777b25f39dfe05e88c3dda/63f7ae219610a0870bf9b11c_2023%20NBA%20Reboot%20Promotion%20Rules%20(1).pdf
- E. Terms of Service (effective 2026-08-03, updated 2026-10-19): https://www.prizepicks.com/help-center/terms-of-service
- F. "Player Picks": https://www.prizepicks.com/help-center/player-picks
- G. Scoring providers, updated 2026-10-19: https://www.prizepicks.com/help-center/official-scoring-providers
- H. NBA fantasy scoring article, 2025-07-10: https://www.prizepicks.com/playbook-article/how-to-play-prizepicks-nba-fantasy-scoring-system
- I. Payouts help page (older, 2025-02): https://prizepicks.com/help-center/payouts

| Topic | Rule | Source | Conf. |
|---|---|---|---|
| DNP | Not a second played = DNP, MORE and LESS alike; pick removed, lineup drops one size | A | high |
| DNP, extra clauses | PrizePicks may DNP/change/remove any projection at sole discretion. A's FAQ also describes DNPs as covering a player who saw very limited activity. No NBA minute threshold published on these pages (A points to the in-app scoring chart) | A | high that the clauses exist; NBA use unknown |
| Early exit (Reboot), MORE | Full-game pick, player leaves in 1H, no 2H return: treated as DNP, lineup drops one size. Automatic. 2023-24 PDF: any reason, and also no return in OT; a line already cleared counts as a win | B, C | high |
| Early exit, LESS | Not rebooted. A: a LESS pick can still win. B's FAQ: says the LESS pick "still wins". C and D (2023, 2023-24): LESS plays not affected | A, B, C, D | high that LESS is never voided; see conflict |
| Exclusions | 1H, 2H, 1Q, 4Q, season/series boards; stats measured within a set number of attempts or part of a game | B | high |
| Goblin/demon | Not mentioned in the policy | B | medium (no difference) |
| Combos (NBA) | 2023-24 PDF: any NBA player in the combo leaving early triggers it (MORE). Current NBA FAQ silent | C | medium |
| Ties | Exact hit = tied projection; drops one size like a DNP | A | high |
| Void fallback | Power 6>5>4>3>2; 2-Power > refund. Flex 6>5>4>3; 3-Flex > 2-Power; 2-Flex > refund. If all remaining players are same team: refund | A, B, I | high |
| Restrictions | At least 2 teams; same player once unless Stacks; limits by member/sport/stat at sole discretion; may cancel lineups or projections for clear error or fraud. No LESS-only rule found | E, F | high for stated; LESS-only absence medium (ToS not all visible) |
| Stat corrections | No fixed window; clear and obvious errors may be applied retroactively at discretion | E, G | high |
| Overtime | No statement found for full-game, 2H or 4Q picks | - | unknown |
| Fantasy score | PTS 1, REB 1.2, AST 1.5, BLK 3, STL 3, TO -1 | H | high |

Conflict: B says a LESS pick on a rebooted player "still wins" (could read as automatic win); A says it can still win; B also says a line cleared before the exit is graded normally (LESS loses). Treat as normal grading (the conservative reading). A settled LESS on an early-exit player who finished over the line cannot exist (over = cleared), so in practice both readings give the same result except where the reading would matter not at all for our box-score grade.
Reboot text also differs: B's NBA block says it reverts like a DNP in one place and like a tie or DNP in another (same effect).

## Underdog Fantasy (Pick'em)

Sources:
- A. "What happens if my player gets injured?": https://help.underdogsports.com/en/articles/11146189-what-happens-if-my-player-gets-injured
- B. "Rescues": https://help.underdogsports.com/en/articles/16910268-rescues
- C. Rescues Promotion terms, updated 2026-10-15: https://assets.underdogfantasy.com/web/RescuesTermsandConditions.html
- D. "What happens if my player doesn't play?", 2026-08-26: https://help.underdogsports.com/en/articles/8923389-what-happens-if-my-player-doesn-t-play
- E. Tie/voided selection: https://help.underdogsports.com/en/articles/10982402-what-happens-in-the-event-of-a-tie-voided-selection
- F. Flexed payouts (void reversion): https://help.underdogsports.com/en/articles/13161362-pick-em-flex-flexed-payouts
- G. Standard and Flex payouts, 2026-09-25: https://help.underdogsports.com/en/articles/13780101-pick-em-standard-flex-entry-payouts
- H. NBA scoring: https://help.underdogsports.com/en/articles/10361785-pick-em-scoring-nba
- I. Partial game stats: https://help.underdogsports.com/en/articles/10361660-partial-game-stats
- J. Player limits: https://help.underdogsports.com/en/articles/10993883-pick-em-restrictions-limited-player
- K. Correlated picks: https://help.underdogsports.com/en/articles/11010091-correlated-picks-how-stacking-players-affects-your-payout-multiplier
- L. Fantasy Terms of Use v8.1 (effective 2026-11-23): https://legal.underdogsports.com/?g=42203
- M. Launch post, 2024-02-12 (search snippet only): https://x.com/UnderdogCFB/status/1757132869346996595

| Topic | Rule | Source | Conf. |
|---|---|---|---|
| DNP | Basketball: player does not play (active or not) = void. Partial-game pick voids if he misses the whole game; 1Q/1H not voided if he plays later; 2H/4Q void if ruled out before the period and does not play in it | D, I | high |
| Early exit (Rescue), HIGHER | Plays 1H, no 2H, full-game: the **whole entry may be refunded** plus a Gimme Pick. It is not a leg void. Standard: no refund if another pick lost. Flex: only if the entry would otherwise pay nothing. NBA players at Underdog's discretion; customers selected at its discretion; cash or bonus funds | A, B, C | high |
| Early exit, LOWER | Not covered; graded on final stats | A, B, C ("higher" only) | high |
| Ties | Tie = void | E, F | high |
| Void fallback | Standard: size steps down to the number of live picks. Flex: 8>7>6>5>4>3; 3-Flex > 2-pick Standard (3.5x). One live pick or one team left: refund. A voided modifier pick loses the max-payout boost | E, F, G | high |
| Restrictions | Dollar limits per single player's projections and per entry; correlated picks reprice the multiplier; entries need 2+ teams (implied by E); may disqualify/refuse for ineligibility or fraud. No LOWER-only rule found | E, J, K, L | medium |
| Stat corrections | Results as tabulated by Underdog; need not follow later league changes; may fix its own errors. No minute window published | L | high |
| Overtime | Full-game includes OT (FTM, FGA, 3PA, TO named); quarter points exclude OT; 1H/1Q require the period completed | H, I | high for named; 4Q/2H in OT unclear |
| Fantasy score | PTS 1, REB 1.2, AST 1.5, BLK 3, STL 3, TO -1 | H | high |

Conflicts: F lists 3-pick Flex as 3x; G lists 3.25x (G is dated, F looks stale). Some third-party summaries call Rescue a leg protection; the operator pages say entry refund.

## Sleeper (Picks)

Sources:
- A. "NBA Injury Insurance", page date 2026-03-06: https://support.sleeper.com/en/articles/9869439-nba-injury-insurance
- B. "Sleeper Player Picks Rules", 2026-02-13: https://support.sleeper.com/en/articles/9047931-sleeper-player-picks-rules
- C. "Flex Contests", 2026-02-02: https://support.sleeper.com/en/articles/9261402-sleeper-player-picks-flex-contests
- D. "Stats Explained", 2026-10-01: https://support.sleeper.com/en/articles/6262990-sleeper-player-picks-stats-explained

| Topic | Rule | Source | Conf. |
|---|---|---|---|
| DNP | Basketball: 0:00 minutes | B | high |
| Early exit, MORE | Leaves in 1H, no 2H: voided as DNP; but a line already reached is a win. Any 2H time = normal grading. Reduced minutes from recovery do not count | A | high |
| Early exit, LESS | Graded; win if the stat finished under the line | A | high |
| Period props / combos | Not addressed | A | unknown |
| Ties | Push = pick voided | B | high |
| Void fallback | Adjusted payout as if the pick were not there; 3+ live picks repriced; Flex left with 2 = 2-pick Max; 2-pick losing one = refund; one team left = refund. Flex needs 3+ picks and at least 1.25x | A, B, C | high |
| Restrictions | 2-8 picks, multiple teams; may void/change/remove any pick at sole discretion; 5% per-user share of a pool. No LESS-only rule found | B | high / medium |
| Stat corrections | Applied if made within 30 minutes of game end | B | high |
| Overtime | Quarter markets exclude OT; 2H markets include OT | D | high |
| Fantasy score | PTS 1, REB 1.2, AST 1.5, BLK 3, STL 3, TO -1 | D | high |

## Betr (Picks)

Sources:
- A. House Rules (page shows 2026-10-17): https://help.betr.app/en/articles/9461972-betr-picks-house-rules
- B. Injury Insurance: https://help.betr.app/en/articles/9828715-betr-injury-insurance-promotions
- C. "Voids, Cancellations & Refunds", 2026-09-03: https://help.betr.app/en/articles/16804702-voids-cancellations-refunds
- D. "What happens if my player gets injured?", 2026-05-07: https://help.betr.app/en/articles/9461951-what-happens-if-my-player-gets-injured
- E. Ties: https://help.betr.app/en/articles/10974345-how-are-selections-resulting-in-a-tie-handled
- F. Picks Terms (updated 2025-06-24): https://www.betr.app/terms-and-conditions/picks
- G. Flex vs Perfect, 2026-09-28: https://help.betr.app/en/articles/16805326-what-is-the-difference-between-flex-play-and-perfect-play

| Topic | Rule | Source | Conf. |
|---|---|---|---|
| DNP | NBA: zero minutes = void | A | high |
| Early exit, MORE (Revive) | Injury in 1H, not one second in 2H: voided by the next day; payouts on revived picks are **play-through cash**; a "promotion"; full-game; no preseason/All-Star; NBAP excluded | B | high |
| Early exit, LESS | Graded on the projection; not revived | B, C, D | high |
| Ties | Entry reverts a size; 2-pick with one tie stays valid if two teams remain and pays on the other pick | A, E | high (2-pick wording vs "2-pick voided" table differs) |
| Void fallback | Perfect 8>...>2; Flex 10>...>2; a 2-pick with a void is refunded; one team left = refund | A, C | high |
| Restrictions | 2+ teams; may void/change/remove any projection; may reject or limit amounts and refuse selections (Terms). No LESS-only rule found in pages read (our stored quotes showed a lower all-LESS table; see X2_BETR_CERT.md) | A, F | medium |
| Stat corrections | House Rules: corrections within 60 minutes of game end applied. Terms: results on the feed at game end, not changed by later corrections, errors excepted | A, F | conflict (minor) |
| Overtime | Not stated in pages read | - | unknown |
| Fantasy score | 3PM 3, 2PM 2, FTM 1 (equals points 1), REB 1.2, AST 1.5, BLK 3, STL 3, TO -1 | A | high |
| Flex table | 2: 2/0.5; 3: 3/1; 4: 6/1.5; 5: 10/2/0.4; 6: 20/1.5/1 | G | high |

## Fliff

Sources:
- A. Pick'em Contest Rules v2.0, 2026-10-05: https://www.getfliff.com/fliff-pickem-contest-rules
- B. Sports Prediction Rules (sportsbook style), 2026-11-10: https://getfliff.com/sports-prediction-rules
- C. Fliff post on an NFL early-injury void of OVERs (search title only; page not fetchable): https://x.com/fliff/status/1966245021629428134

| Topic | Pick'em (A) | Sportsbook style (B) | Conf. |
|---|---|---|---|
| DNP | Inactive or does not appear: void, OVER and UNDER alike | No action | high |
| Early exit | 1 second played = all selections active. No NBA injury clause | Player takes part = all picks have action | high that rules give no protection |
| Early exit LESS / MORE | Both graded normally | Both graded normally | high for LESS; medium for MORE (C shows discretionary OVER voids, NFL) |
| Same game | If any selection of a game is void, **all selections from that game are void** | SGP: any push or no action pushes the whole SGP | high |
| Game threshold | NBA stats official after 43 minutes of play | 5 minutes or less of game time left unless decided; pre-game picks include OT; quarter must complete | high |
| Ties/push | Push selection removed | Push returns single stake; non-runner in parlay | medium (pick'em) / high |
| Void fallback | Recalculated on remaining multipliers. 2-pick with a void: the survivor pays if it won, otherwise refund. Flex/SuperFlex under 3 remaining: refund. Other entries under 2: refund | Parlay drops the leg | high |
| Restrictions | 2+ athletes from 2+ teams; obvious errors = no action | May correct settlements at discretion | high |
| Stat corrections | Later official corrections generally not applied | Fliff may correct at discretion | high |
| Fantasy score (basketball) | PTS 1, REB 1.2, AST 1.5, BLK 1, STL 1, TO -2 (table also lists win/loss bonus +8/-8) | - | medium (which contests use this table is unclear) |

Fliff fantasy score differs from the other four apps.

## Changes during the data period (2024-25 to 2026-27)

| App | What is known |
|---|---|
| PrizePicks | NBA Reboot was MORE-only in Feb 2023 and 2023-24 (PDFs) and is now. 2024-25 and 2025-26 texts not retrieved (support posts of 2025-02 and 2026-02 confirm the 1H / no-2H trigger). "NBA Reboots are back" post dated 2026-10-20 (search snippet). ToS and DNP page updated 2026-10-19 |
| Underdog | NBA Rescue launched 2024-02-12. Current terms 2026-10-15 (Higher only). Whether the 2024 version also said Higher only: not verified. Terms of Use updated 2026-11. Cancel replaced by Cash Out |
| Sleeper | Current NBA page dated 2026-03-06; earlier text not retrieved |
| Betr | Revive start date not published; Picks Terms 2025-06-24 |
| Fliff | Pick'em v2.0 2026-10-05; sportsbook rules 2026-11-10; earlier versions not retrieved |

Web archive was blocked, so no page-by-page history comparison was possible.

## Summary table

| App | Situation | MORE / Over | LESS / Under | Conf. |
|---|---|---|---|---|
| PrizePicks | DNP (no second played) | Void, size drops | Void, size drops | high |
| PrizePicks | 1H exit, no 2H, full game | Reboot: size drops (unless line already cleared) | Graded (not voided) | high |
| PrizePicks | Exit later, or period prop | Graded | Graded | high |
| Underdog | DNP | Void | Void | high |
| Underdog | 1H exit, no 2H, full game | Graded; entry may be refunded (Rescue, discretionary) | Graded | high |
| Sleeper | DNP | Void | Void | high |
| Sleeper | 1H exit, no 2H | Voided as DNP (win if already reached) | Graded | high |
| Betr | DNP (0 minutes) | Void | Void | high |
| Betr | 1H injury exit, no 2H | Revive: void, paid as play-through cash | Graded | high |
| Fliff pick'em | DNP | Void, and all picks of that game | Void, and all picks of that game | high |
| Fliff pick'em | Any early exit after 1 second | Graded | Graded | high (LESS) |
| Fliff sportsbook style | DNP / early exit | No action / graded | No action / graded | high / high |

## Still to confirm from settled entries or in-app

1. PrizePicks: a settled LESS on a player who left early with very few minutes (graded or DNP?), and the NBA in-app scoring chart's DNP threshold.
2. PrizePicks: overtime treatment of full-game, 2H and 4Q picks.
3. Underdog: a settled Lower on a 1H exit (expected: graded).
4. Sleeper: period props and combos under injury insurance.
5. Betr: whether Revive is still running at bet time; all-LESS price.
6. Fliff: whether the same-game void chain is applied as written.

## Modelling notes (not rules)

- LESS back-grading needs no early-exit change.
- MORE: PrizePicks and Sleeper = remove the leg; Betr = remove the leg but value any payout below cash; Underdog = entry refund only under the Rescue conditions, not a leg removal; Fliff = no change.
- Fliff void must remove every leg of the same game.
