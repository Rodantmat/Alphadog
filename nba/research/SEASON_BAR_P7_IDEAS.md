# SEASON BAR, PART 7: the sourced ideas on pre-tip inputs (research only)

## Interim 1 (06:45 UTC): no results yet, run in progress
No set is confirmed or rejected yet. The run (workflow 51263887845, script nba/research_x_deep_ideas7.py) has finished loading and is building features. Results land in nba_research.x_deep_ideas_log / _cells with run='p7', one app at a time, Underdog first.

nba_research.x_bettime_legs does not exist yet, so legs come straight from the decision-window snapshots.

## Inputs (all known before tip)
- Legs: the app's own decision-window snapshot, latest row before tip per line, with its real multiplier (Underdog, Sleeper) or price (Fliff). PrizePicks and Betr use standard lines only at the payout-table price. PrizePicks goblin/demon is left out because the snapshots carry no multiplier.
- Outcomes: player game log. No play or a push voids the leg.
- Rankings: game logs before the date; window book prices (de-vigged); morning game lines; BUILD-time injury report; morning app lines for line moves; earlier window boards for on-board trailing records.
- Model: own logistic model, refit each month on earlier months only, no market input.
- Not used: board_roi, legs_graded, hit_rate_est or any rebuilt score.

## Tests
Every idea on three base rankings (market EV, model EV, blend EV) and on Over only / Under only; 2 to 6 legs, Power and Flex, split stake, power-if-edge; 1, 3, 6, 10 slips a day, volume-scaled, half-stake fills, Kelly stake. At most 2 slips per player, no two slips share 2+ players, two teams per slip. Underdog Power for 2 legs only. 30 outcome shuffles of the same slips, weekly walk-forward, 13 day-profile walk-forwards.

Pass = A (opening to Nov 8) > 30%, B (Nov 9 on) > 45%, 12+ and 30+ slips, and 25/26 positive where the app has a 25/26 board.

Payouts unconfirmed: Sleeper (product of multipliers, flex shares), Betr.

## Coverage of the 128 ideas
| Group | Tested | Not tested, and why |
|---|---|---|
| R01-R25 rankings | R01-R15, R19-R25 | R16-R18 are rebuilt scores; R16 is replaced by own model x multiplier |
| T01-T19 trailings | all | - |
| L01-L35 signals | 33 | L17 starter change (no starter field), L23 referee crew (no pre-tip assignments used). L22 is big/small slate only |
| C01-C20 composition | C01-C09, C11, C13, C14, C17, C19, C20; C10, C12 (cap 2), C15 are the standing rules | C16 round robin breaks the shared-player rule; C18 goblin/demon multipliers cannot be verified |
| S01-S10 structure | S01-S09 (S04 as day profiles) | S10 app routing |
| G01-G19 gates | G01-G07, G10, G12, G13, G15, G17 | G08, G09, G11, G14, G16, G18, G19 not yet |
