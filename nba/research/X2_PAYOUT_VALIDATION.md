# X2 PAYOUT VALIDATION: independent check of payout and multiplier logic (2026-12-23)

Repo read at commit 0b82a24. Truth used: X2_APP_QUOTES_READ_2026-12-23.md, X2_FLIFF_PAYOUT_READ_2026-12-23.md, X2_PRICING_CERT.md, stored PrizePicks quotes (nba_market.pp_quote, pp_mined_leg, nba_score.live_slip_quotes), nba_config rules. Nothing was submitted, no workflow run, no table written, no existing file changed.

ROI points below = change in return per 100 staked at a 56% leg rate. "Overstated" = our code pays or shows more than the app.

## 1. Defects, ordered by money impact on what is wired or shown

| # | Defect | Where | Effect |
|---|---|---|---|
| D1 | Underdog 4-pick Flex one-miss priced 1.5; app pays 1.4 | nba/final_slips_build.py:71 and :862 (grader of screen slips); research_structure_r2.py:23; research_structure_r8.py:414; research_pool_slips.py:17; research_x_deep_data.py:556; research_x_deep_comp.py:561; research_x_deep_comp2.py:616 | Overstated 3.1 pts on every 4F slip. Primary (2P x2 + 4F x1) about 1 pt. Affects realized profit of any 4F slip with exactly 3 hits, and every UD 4F research ROI |
| D2 | Same-game / same-team cuts missing | final_slips_build.py (grader, UD and PP); main_ui/pricing.js (UD, Fliff) | UD two opposing picks of one game x0.963 (one reading; quote history down to 0.855): about -4 pts on an affected 2P or 4F slip. PP 4-pick Flex same game is quoted 5 / 1.25 instead of 6 / 1.5 on 11 of 58 quotes: -17.6 pts on an adjusted slip, about -3 expected per same-game 4F. PP 5-pick Flex same game: no Flex cut seen (91 unadjusted, 1 adjusted on Power only) |
| D3 | Final Underdog slips on the screen ignore the per-leg modifiers | view nba_score.final_slips_screen sets factor=1 for underdog; main_ui/slips.js:765 and :773 pass it as leg_factor, overriding the board value | Display only (grading uses the modifiers). Underdog final slips, December: 2P 12 of 16 slips had modifiers, mean absolute error of the shown multiplier 13%; 4F 4 of 13, 4%. Range of true product 0.70 to 1.60. Example 12-22: UD2X6_1 shows 3.5x, app math 2.43x. Found by code read and stored rows, not by rendering the screen |
| D4 | Fliff "5F" graded as a Flex with the PrizePicks table; Fliff offers no Flex | final_slips_build.py:73-74, :870 | The product does not exist. FL5_1 on 12-21 (4 of 5) is booked +1 unit; a real 5-pick Max loses -1. Stake is 0 (shadow) |
| D5 | Sleeper "5F" graded with the PrizePicks Flex table | same lines | Sleeper pays by its own leg multipliers; the booked result is not what the app pays. Direction unknown. Stake 0 (shadow) |
| D6 | Power slips graded with the Flex table (structure is ignored for PrizePicks, Sleeper, Fliff) | final_slips_build.py:870-872 | Confirmed row: P2, 12-21, PrizePicks Power 3, 2 of 3 hits, booked profit 0 (paid 1.0x); app pays nothing (-1). +41 pts expected on a 3P, +46 on a 4P. No current SPECS set is Power on these apps, so only one-off rows (P2) are hit; SL4 / FL4 happened to have 2 of 4 |
| D7 | Grader has no 6-pick table for PrizePicks and no 5/6 Flex for Underdog | final_slips_build.py:862-863 | A 6-pick would grade -1. Not used by current sets |
| D8 | PrizePicks 2-pick Flex with a goblin/demon returns 0 | DB pp_payout_v3 + flex_alt_tiers (sizes 3-6 only); main_ui/pricing.js:99 | PrizePicks does quote it. Not used by current sets (regular legs) |
| D9 | PrizePicks per-slip adjusted quotes not modelled | all code | See section 4 |

Not wrong: nba/build_ud_slip_engine.py:59-65 and ud_live_slip_engine.py:494 use 1.4; build_slip_engine.py PP tables are exact. nba/final_books.py holds no payout table; its UD books are held (UD_BOOKS_HOLD) and its rows are graded by final_slips_build.

Which shown ROIs used a wrong table: Underdog primary, P4, CAP6, CAP10 research figures (r2/r6 pricing) use 1.5 = yes, overstated. PrizePicks core 4F/5F tables = correct (same-game cut not applied to 4F). Sleeper and Fliff sets = proxy tables, not the apps' payouts.

## 2. Verdict per app x structure, live code

VX = valid exact, VC = valid conservative, W = wrong, U = untested / modelled. "Grader" = final_slips_build. "Engines/UI" = slip engines, DB pp_payout_v3, main_ui/pricing.js (board and built slips; D3 applies to final UD slips).

| App / structure | App pays (12-23 or quotes) | Grader | Engines / DB / UI |
|---|---|---|---|
| UD Standard 2 | 3.5 x modifiers | VX different games; W same game | VX different games (screen W on final slips, D3) |
| UD Standard 3 / 4 / 5 / 6 | 6.5 / 12 / 20 / 35 | no table (3+ would use Flex: W) | VX different games |
| UD Flex 3 | 3.25 / 1.09 | VX | VX |
| UD Flex 4 | 7.2 / 1.4 | W (1.5) | VX |
| UD Flex 5 / 6 | 10/2.5; 25/2.6/0.25 | no table | VX |
| UD same team | 2-pick = Prediction price; 3+ Flex x0.90 | builder forces distinct teams | not applied (W if hand-built) |
| PP Power 2-6 standard, different games | 3 / 6 / 10 / 20 / 37.5 | W for 3+ (D6) | VX |
| PP Flex 2-6 standard | 2/0.5; 3/1; 6/1.5; 10/2/0.4; 25/2/0.4 | 2 = 3x only; 3, 4, 5 VX; 6 missing | VX |
| PP same game Power 2 / 3 | usually 3 / 6, some 2.9, 2.8 / 5.75 | not applied | VC (2.8, 5.75) |
| PP same game Flex 3 / 4 | 3/1 or 3/0.75; 6/1.5 or 5/1.25 | W when adjusted | VC (always low table) |
| PP same game 4-6 Power, 5-6 Flex | base (one 5P quote 19.5) | VX for 5-6 Flex | VX |
| PP goblin/demon Power 2-6 | per quote | U (grader has no factor) | U: modelled; small check median -7% to +1%, some slips up to +11% over |
| PP goblin/demon Flex 3-6 | per quote | U | VC (median never above quote in the small check) |
| PP goblin/demon Flex 2 | quoted by app | U | W (0) |
| Betr Perfect 2-6 (Power) | 3/6/10/20/35 | no profit (void_review) | VX |
| Betr Dynamic 2-6 (Flex) | 2/0.5; 3/1; 6/1.5; 10/2/0.4; 20/1.5/1 | no profit | VX |
| Betr all-LESS | app paid the normal table on 12-23; lower table measured in Oct | none | VC |
| Sleeper Max 2-6 | leg product x size bonus (about 1.08/1.04/1.12/1.12) | W for 3+ (Flex table) | U: central estimate, not conservative |
| Sleeper Flex 3-6 | no fixed table; per-entry | W (PP table) | U: share model |
| Fliff Max 2-6 | floor2(product of decimal odds) | W (table, not product) | VX different games; W same game (app x0.72-0.91, not applied) |
| Fliff Flex | does not exist | W (FL5) | returns none (correct) |

DB functions pp_slip_power, pp_slip_flex2 and sleeper_slip_payout are older laws not used by the live path. board_payout_conversion_rules (MLB, 2026-09-10) is superseded and no .py/.js in nba/ reads it.

## 3. Earlier research: what is affected

| Script | How it priced | Affected result family and direction |
|---|---|---|
| research_structure_r2 / r6 / r8+ (and final_books engine, FINAL_CANDIDATES UD figures) | UD 4F 7.2/1.5; UD Power only 2-pick 3.5; PP correct; no same-game cut | UD primary (+16.3/+16.1 listed): about 1 pt high. 4F-only sets (e.g. Veto 4F +24.2): about 3 pts high (x modifier). P4 / CAP6 / CAP10 (+21.9, +21.5, +21.1 listed): between 1 and 3 pts high depending on 4F share. Estimates, not re-run |
| research_x_rerun_season.py | UD 1.4 and same-team x0.90: correct. PP correct incl. same game. Sleeper: size bonus / share / "published" 3-6-10-20-35 and a fictional "classic". Fliff Flex = PP table. Lines 797 and 953 relabel any UD leg at 1.7857 to regular | Fliff Flex families: void (product does not exist). Sleeper published/classic families: not the app. Relabel: no effect on December live legs (0 of 6,847 lower_payout rows are at 1.7857); would overstate where a 1.7857 default sits on a discounted line. Fliff power has no same-game cut: high |
| research_x_deep_data*.py | UD 4F 1.5; line ~509 forces UD regular modifiers to 1.0; drops alternates whose factor "contradicts" the label (lines 91-93), which also drops real Less-side alternates; Sleeper product x0.92 + round robin; Fliff Flex = PP table; Betr uses PP table | UD 4F high by about 3 pts; UD regular mis-priced where modifier differs from 1 (either way); Sleeper low/unreliable; Fliff Flex void |
| research_x_deep_comp.py / comp2 | UD 4F 1.5; UD same-game factor derived against 4-pick bases 10 and 6 (app: 12 and 7.2); Sleeper size bonus 1.17 / 1.2755 for 5 / 6 (current 1.12 central); Betr Perfect only (correct); Fliff Max only (correct structure) | UD 4F high; UD same-game factor unreliable; Sleeper 5 / 6 Max high by about 4% / 14% of payout |
| research_final_yardstick.py | Sleeper: published table x own-multiplier ratios; UD/PP from the r-series | Sleeper rows ("3P stack Sleeper table", 6F stack): not what the app pays. Fliff "6F stack": 6F Flex does not exist. "Payout confirmed: yes" on UD rows is not true for 4F |

## 4. PrizePicks quotes (stored; no fresh run)

In-app read was not possible. nba-pp-payout-map.yml writes production pricing tables (pp_mined_leg, pp_quote, flex_alt_tiers) and reads the proxy credential, so it was not run; nba-pp-try.yml only times board reads and gives no price. Latest all-standard successful quote: 2026-12-21; latest mined leg: 2026-12-22 20:44 UTC.

All-standard, status 200, different games, all time:

| Picks | Quotes | Power | Flex | Exceptions |
|---|---|---|---|---|
| 2 | 4,703 | 3 | 2/0.5 | none (to 11-27) |
| 3 | 4,809 | 6 | 3/1 | none (to 12-13) |
| 4 | 4,692 | 10 | 6/1.5 | none (to 12-13) |
| 5 | 4,652 | 20 | 10/2/0.4 | none (to 12-21) |
| 6 | 4,036 | 37.5 | 25/2/0.4 | one: 33.5 and 20/2.25/0.4 |

Same game, all standard: 2: 41 at 3, 6 at 2.9, 1 at 2.8. 3: Power mostly 6 (5.75 on 8); Flex partial 1.0 or 0.75. 4: 47 unadjusted, 11 at 5/1.25. 5: 91 unadjusted, 1 Power 19.5 (12-19). 6: 136 unadjusted.

The 12-10 quote of 33.5 (flag power_adj = flex_adj = true): six different games, all Unders on low lines (Steals 0.5; Threes 2.5; four Blocked Shots 0.5). It is not same game and not a table change (37.5 / 25 before and after through 12-21). It is PrizePicks' own per-slip adjustment; the low-line Under mix is the likely trigger but that is an inference from one quote. Since 12-01 the only other adjusted quote is the 12-19 same-game 5-pick (19.5).

Goblin/demon DB payout vs quotes since 12-01 (tiny samples, 1-9 slips per cell): Power median -7.5% to +1%, worst over-statement +11% (5-pick demon same game); Flex full-hit median never above the quote (0 to -25%).

## 5. Multiplier capture, per leg (window snapshots from 2026-10-01)

| App | Stored in board_snapshots | Is it what the app pays on? | Placeholders / defaults Oct / Nov / Dec |
|---|---|---|---|
| Underdog | multiplier = payout modifier (not the button "x") | Yes, correct field. Live board_roi.mult = modifier x 1.7857; grader divides it back | Rows 55,800 / 163,572 / 95,908. Exactly 1.00: 8,465 / 9,954 / 3,979 (main lines in Dec 9.9%). Exactly 0.5 (the minimum): 179 / 438 / 633, not checked in app |
| PrizePicks | no multiplier; price -137 or 100 | Price is a placeholder, not a payout. Factor comes from model pp_leg_price | multiplier null on all 97,999 / 225,671 / 152,927 rows |
| Sleeper | per-side multiplier 1.01-9.52 | Yes (slip = product x bonus) | no 1.00 / 1.7857 / null: 39,501 / 103,177 / 72,645 rows |
| Fliff | American price only | Converted correctly (-133 = 1.752, -120 = 1.833, -105 = 1.952). Feed's decimal is not stored | price on all rows; junk extremes to -999905 (decimal about 1.000) |
| Betr | neither price nor multiplier | No per-leg number; table by tier | null on all 22,862 / 140,176 / 97,875 rows. Betr's "0.5" placeholder is a LINE value; the harvester removes it (betr_harvest_cloud.py:50-55); 0.5 on points lines: 2 / 1 / 1 |

nba_research.legs_graded_live (December only):

| App, type | Legs | At 1.7857 | Note |
|---|---|---|---|
| UD regular | 515 | 515 | legitimate modifier 1.00 |
| UD lower_payout | 6,847 | 0 | range 1.010-1.777 (no defect rows) |
| UD higher_payout | 2,735 | 0 | 1.804-8.30 |
| PP regular | 5,971 | 5,960 | correct reference value |
| PP goblin | 10,892 | 59 | 1,490 (13.7%) sit at the model floor 1.097 (factor 0.6143); quoted minimum is 0.6333, so about 3% low (conservative) |
| PP demon | 11,276 | 125 | whether these exact-1.0 factors are real is unverified |
| Sleeper | 14,946 | 0 | median 1.82 |
| Fliff | 8,846 | 0 | median 1.833; 53% in 1.75-1.95, rest 1.09-6.30 although all labelled regular |

Model factor vs PrizePicks' quoted factor, same day, same leg:

| Date | Kind | n | Median error (model / quote - 1) | Median absolute |
|---|---|---|---|---|
| 12-21 | goblin | 95 | -3.0% | 3.0% |
| 12-21 | demon under 1.5 / 1.5-2.5 / 2.5+ | 43 / 57 / 67 | -5.4% / -3.4% / -11.4% | 5.4% / 9.8% / 12.6% |
| 12-20 | goblin | 78 | mean -2.1% | 3.0% |
| 12-20 | demon | 128 | mean +5.4% | 8.3% (90th percentile 38%) |

So a single demon factor can be far off; goblins are slightly conservative.

Underdog scraper note: scrape_underdog_board.py (about lines 325-345) replaces a modifier of exactly 1.00 with 0.5 / probability, capped at 1.0. The in-app reading says legs showing 1.00 pay the exact table, so any replaced value below 1 understates by up to about 3% (conservative). Stored rows cannot separate these from real 0.97-0.99 modifiers.

PrizePicks Less on goblins/demons is offered where allowed_wager_types says so (archive_live_boards.py:142-160). On those the factor runs the other way (demon Less below 1, goblin Less above 1). That is not a capture error.

## 6. Not verified
- Underdog opposing same-game factor rests on one in-app reading plus quote history.
- No fresh PrizePicks quote; no in-app PrizePicks read.
- ROI corrections to research are estimates from the table difference, not re-runs.
- Same-game share of past Underdog final slips is unknown: rows before 12-22 store no event_id.
