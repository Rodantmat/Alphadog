# X2_IDEA9B_R1 - internal consistency of the market (price thin lines from liquid ones)

Date 2026-12-27. Script nba/research_x2_idea9b.py. Final numbers come from workflow runs 52071952608 (increment, quintiles, coherence, 65-game, regime, fixed candidates), 52071954568 (2-pick search) and 52077161475 (filters on elected / rebuilt sets). Earlier runs of the script had a bug (game-log ids are nba_<id>, so the game log joined to nothing) and are void.

Periods: PrizePicks / Underdog / Betr dev to 2026-01-31, val 2026-02..06, then 2026-27. Sleeper / Fliff (one season) H1 to 2026-11-20, H2 after. 2026-27 has been read many times by this project. Brackets are day-clustered 95% intervals, ROI in %.

Legs: regular playable main lines, no alternates, goblin/demon, promo, defect or prediction-market legs. About 1.10 million leg-sides. Sportsbook-implied means come from the stored market probability. Implied minutes = market-implied pts/reb/ast means divided by per-minute rates (projection or last-10), then compared with projected, last-5 or last-10 minutes.

## 1. Ledger

|angle|data used|variants tried|best result, 95% interval per season|shuffle null|verdict|
|-|-|-|-|-|-|
|1 Implied minutes (6 forms), per app, stat, side; signal and veto/filter on p_win, p_win x mult, p_mkt, elected sets|x2_legs, baseline v2, player game log|part of 137,709 2-pick variants, 936 set filters, 114 increment tests|Increment over p_win (implied minus last-5, all legs): t=2.8; hit rate at z>1 +1.0 / +1.5 / +0.8 pp dev/val/26-27. Slips: fixed rule "thin legs z>1" PP 2-Power -18.2 [-25,-12] / -21.3 [-33,-10] / -34.5 [-55,-13]. Best searched cell Fliff H1 +75.3 [-1,159], H2 -9.9 [-59,42]; Sleeper H1 +63.6 [27,97], H2 -9.4 [-42,25]|Sleeper p=.03, Fliff p<.03 (G=40); both fail H2|NO GAIN for slips. Small stable probability increment (model-feature candidate)|
|2 Cross-stat tilt (book minus projection, in sd) carried to thin props|same|same search and filters|Thin legs increment t=+2.1, val hit -0.7 pp. 3PM coefficient negative in dev and val (t=-2.6), gone in 26-27|per-app best-cell nulls in section 3|NO GAIN|
|3 Team-total consistency (player lines summed / implied team total; rebounds, assists vs team averages)|x2_legs spread/total, team game log|480 quintile cells plus TR signals|No stable Under gradient. Only same-sign cases: Betr rebounds q5 vs q1 56.6/53.0, 56.2/50.5, 53.0/49.3 (dev/val/26-27); Sleeper raw points 52.7/45.8, 51.5/47.6 (H1/H2). Intervals of q5 include 53.5 or lower. Increment: dev positive, val and 26-27 worse out of sample. Betr best cell dev +9.5, val -15.6 [-29,-1], 26-27 -31.6 [-47,-16]|Betr TR_cov p=.15; Underdog TR_raw p=.03, then val -0.7 [-26,25], 26-27 -0.1 [-29,30]|NO GAIN|
|4 Combo vs sum of parts, same app and across apps|x2_legs|G_same, G_cross, two flat forms in search, filters, increments|Increment t=0.0 (same app), +0.8 (across apps). No searched cell confirms|see section 3|NO GAIN (agrees with X2_UNTESTED family 6, X2_R5TEST 6A/6B)|
|5 65-game award threshold, Feb-Apr|player and team game logs|40 leg cells, 12 availability cells|"Tight" stars (0-3 games of slack) play 95% vs 86-88% for non-stars. Underdog Under hit 55.8 [50.1,61.6] (24-25), 53.3 [46.8,59.7] (25-26), p_win 51.3-51.4; PrizePicks 53.7 [48.8,58.7], 52.8 [46.5,58.9]|not run|NO GAIN (at most break-even; watch Feb-Apr 2027)|
|6 Scoring regime before / after 2026-12-01|team game log, x2_legs|8 league windows, Over hit and line/projection by app x stat|2026-27 Nov vs Dec 1-25: points 112.4 / 112.1, FTA 23.5 / 23.9, fouls 21.0 / 20.9, possessions 100.6 / 100.5. No change. Underdog points Over 48.6 [43,54] to 54.0 [45,62] (n=100)|not run|NO GAIN (no shift visible; 25 days)|
|7 Same player, same app: lines or multipliers that contradict (single vs combo)|x2_legs|134 cells with 100+ legs per period|0 cells with leg EV above -1% in every period|not needed (no hit)|NO GAIN|
|Fixed plain rules (implied minutes, tilt, team, combo; all apps, all 2-6 structures)|as above|168 risk rows|1 row positive in all periods: Fliff 5-pick, H1 +36 [-100,225], H2 +45 [-100,206]|not run|NO GAIN|

Fliff Flex is not priced (payout table not mapped). Fliff slips here use a different game for every leg (same-game price not mapped).

## 2. Filters on the current sets

Signal = best filter on the first period out of about 70 per set and structure; "p" = chance that dropping the same share of legs at random does as well out of dev.

|set|unfiltered|best-dev filter|filtered|p|
|-|-|-|-|-|
|UV 2-pick, rebuilt (today's table)|14.8 / 0.3 / 12.2|cross-app flat combo gap|16.3 / 1.0 / 13.7 (removes under 1% of legs)|.03, not material|
|UV Flex-4, rebuilt|18.5 / -7.3 / 21.5|team ratio veto|22.4 / -14.2 / 26.3|.74; 0 of 70 beat unfiltered everywhere|
|Fliff published top 10, 2-pick|23.8 / 39.2|implied minus projected minutes veto|32.9 / 41.3|.32|
|Sleeper published top 10, 2-pick (S1)|14.4 / 5.5|implied minus projected > 0|46.6 / -58.1|1.0|
|Fliff favourite Unders, rebuilt|11.1 / -4.2|implied minus last-5 > 0|24.8 / -6.0|.77|
|PrizePicks anchor, rebuilt|power-3 1.7 / -26.4|cross-app gap > 0|15.1 / -40.0|.73|

Nothing adds to the current sets. The rebuilt UV, favourite-Under and anchor sets are my reconstructions and do not reproduce the product-draft figures (anchor and favourites badly so); only the Fliff top 10 and S1 match them. So the anchor is effectively untested here. Underdog as paid, rebuilt UV 2-pick: unfiltered -1.6 / -1.2 / +12.2, filtered -0.3 / -0.6 / +13.7. Flex is at today's table only.

## 3. Shuffle nulls (2-pick search, best signal cell per app, G=40)

|app|signal|dev / H1|p|later|
|-|-|-|-|-|
|PrizePicks|team points tilt|+6.9|.20|-|
|Underdog|team ratio|+28.6|.03|-0.7, -0.1|
|Betr|team ratio|+9.5|.15|-15.6, -31.6|
|Sleeper|implied minutes (PRA)|+63.6|.03|-9.4|
|Fliff|implied minutes (PRA)|+75.3|<.03|-9.9|

The fast search is a screen: it pairs consecutive ranks and does not enforce the two-team rule or Fliff same-game pricing. Nothing is adopted from it. Set filters and fixed rules use the settlement module.

## 4. Two leads, neither on a current set, neither adopted

Both use implied minutes minus last-5 minutes, on older Under rankings (x2_port2_legs). Random-drop p=.01 for each, but 16 set-structures were tested.

|lead|period|slips/day|ROI [95%]|max drawdown $|losing-day run|drought days|unfiltered ROI|
|-|-|-|-|-|-|-|-|
|Underdog Flex-4, veto below -0.5 sd ($2)|dev|2.0|+11.8 [-3,27]|58|11|7|-3.1|
| |val|1.9|+28.7 [3,57]|22|8|3|-18.4|
| |26-27|2.0|-2.7 [-33,30]|51|17|7|-16.8|
|Betr Flex-4, keep signal > 0 ($2)|dev|1.4|+21.5 [-11,55]|17|3|6|-8.0|
| |val|1.2|+19.9 [-11,54]|22|4|8|+0.7|
| |26-27|1.6|+9.4 [-22,43]|24|7|6|-6.6|

## 5. Checks and files

Spot check: 7 legs on 4 dates against box scores, all statuses agree (e.g. Gafford PRA U24 lost at 41; Grimes PRA U28.5 won at 28; DiVincenzo 3PM O2.5 lost at 2).

Files: nba/research_x2_idea9b.py, this document. No database tables created.
