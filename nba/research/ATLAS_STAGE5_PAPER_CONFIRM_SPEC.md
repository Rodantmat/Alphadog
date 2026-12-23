# ATLAS STAGE 5 - TASK 1: READ-ONLY PAPER-CONFIRMATION SPEC (Underdog same-game slips)

Status: spec only. Nothing is placed, submitted, funded or changed. The reader opens the Underdog pick slip builder, adds the legs listed below, READS what the app displays, logs it, and clears the slip. No credentials are typed, printed or logged.

## 0. Why (what stage 4 could not settle)
| open item | what is known | what this spec reads |
|---|---|---|
| Opposing-team same-game Flex/Power payout | 72 stored ud_live_slips with >=2 legs in one event_id paid the standard table (3/3 = 3.25, 6/6 = 25.0, 3 of 4 = 1.40) | the payout table the app SHOWS for a same-game slip vs the same table for a matched no-same-game control slip |
| Same-team slips | zero stored slips (about 700 checked); Underdog help pages say an entry needs >=2 different teams and that payouts on correlated plays can be cut (documented for NFL) | accepted or blocked, exact message, and the payout table shown if accepted |
| 2-different-teams rule | web help text only | the exact trigger (when adding the 2nd leg, on review, or on submit) and message text, for P2, F3, F4, F6 |
| Per-leg multipliers when a second same-game leg is added | unknown | per-leg multiplier BEFORE and AFTER adding the second leg of the same game (this detects a silent correlation adjustment) |

Display is not settlement. A shown table can differ from what is paid; the stored-slip evidence (72 same-game slips paid standard) is the only settlement evidence, so a clean read here raises confidence but the same-team rows stay shadow until a placed slip exists (owner decision, out of scope).

## 1. Preconditions
1. A slate day with >= 4 games and >= 3 games with two or more eligible regular-line legs (UD board, line_type regular or lower_payout; NO Prediction legs, NO hidden legs, NO higher_payout; goblin-style special lines never).
2. App/web build and device logged (field `client`). Same client for the whole session. Same reader for the whole session.
3. Do the whole matrix within 20 minutes, then repeat slips A1, A3, A5, B1 once more 5 minutes later (line-move / multiplier-drift check, field `repeat_of`).
4. No stake is confirmed. If the app forces an entry amount to show the payout, enter the minimum and DO NOT press the final submit/confirm button.

## 2. Test matrix (one row = one slip drafted, read, logged, cleared)
Leg selection rule (same every time): from the day's board take the pool the research uses (UD, regular + lower_payout, ranked by hit_rate_est x multiplier, top 70). Choose legs by the rule in the "selection" column. Use DIFFERENT players in every slip. Record player, team, opponent, event, prop, side, line, line_type, per-leg multiplier.

| id | structure | legs and teams | game relation | control (matched) | expected app behaviour (model under test) |
|---|---|---|---|---|---|
| A1 | Power 2 (Standard) | 2 legs, Under+Under, one from each team | same game, opposing teams | A2 | accepted, standard table: 3.5 x prod(leg mult / 1.7857) |
| A2 | Power 2 | 2 legs from 2 different games, per-leg multipliers within +-5% of A1 | no same game | - | same formula |
| A3 | Flex 3 | opposing pair (UU) + 1 filler from a third game, 3 different teams | 1 same-game pair | A4 | 3/3 = 3.25 x prod mm, 2/3 = 1.09 x prod mm(won) |
| A4 | Flex 3 | 3 legs, 3 different games | none | - | same |
| A5 | Flex 4 | two opposing pairs (UU or mixed sides allowed) in two games | 2 same-game pairs | A6 | 4/4 = 7.2 x prod mm, 3/4 = 1.5 x prod mm(won) |
| A6 | Flex 4 | 4 legs, 4 different games | none | - | same |
| A7 | Flex 5 | one opposing pair + 3 fillers from 3 other games | 1 pair | A8 | 5/5 = 10, 4/5 = 2.5 (x mm) |
| A8 | Flex 5 | 5 different games | none | - | same |
| A9 | Flex 6 | two opposing pairs + 2 fillers | 2 pairs | A10 | 6/6 = 25, 5/6 = 2.6, 4/6 = 0.25 (x mm) |
| A10 | Flex 6 | 6 different games | none | - | same |
| B1 | Flex 3 | 2 legs SAME team, same game, + 1 leg other team (>=2 teams satisfied) | same-team pair | A4 | UNKNOWN: accepted? cut? |
| B2 | Flex 3 | 3 legs same team | same team x3 | - | blocked by 2-different-teams rule |
| B3 | Power 2 | 2 legs same team | same team | - | blocked |
| B4 | Flex 4 | 2 legs team X + 2 legs team Y, all one game (one game, both teams, 2 each) | same game, both teams | A6 | accepted? payout? |
| B5 | Flex 4 | 3 legs team X + 1 leg other team | same team x3 + 1 | A6 | UNKNOWN |
| B6 | Flex 6 | 4 legs same team + 2 other teams | same team x4 | A10 | UNKNOWN |
| C1 | Power 2 | the SAME player twice (two props) | same player | - | blocked (sanity of the read protocol) |
Prediction legs: do NOT include them anywhere (stage-2 rule: not in Flex; Power/Standard only on owner instruction).

## 3. What to read, per slip (field -> where in the app)
| field | what to record | note |
|---|---|---|
| slip_id, ts_utc, day, client, app_version | identifiers | one row per drafted slip; repeat reads get `repeat_of` |
| structure | Standard(Power)/Flex and pick count | exact label shown |
| leg_1..leg_6 | player, team, opponent, event/game id, prop, side, line, line_type, per-leg multiplier shown on the leg card | per-leg multiplier in the legs list, not the slip summary |
| add_state | for the 2nd same-game leg: per-leg multipliers of ALL legs before and after adding it (`mult_before_json`, `mult_after_json`) | detects silent correlation adjustment |
| accepted | accepted / blocked-at-add / blocked-at-review / blocked-at-submit-unknown | if the block only appears at submit, STOP and log `unknown_until_submit`; do not submit |
| message_text | exact text of any warning, banner, toast, disabled-button reason, "correlated"/"same game"/"payout adjusted" label | verbatim, with the screenshot id |
| payout_table | Power: "pays x" for all correct. Flex: every row shown (all correct, n-1, n-2 ...) with multiplier value | the numbers exactly as shown (2 decimals) |
| to_win_at_stake | stake entered and the "to win" shown (use the same stake for every slip) | cross-check of payout_table x stake |
| screenshot | file path under nba/research/paper_confirm/ (one full-slip screenshot per row) | name `<day>_<slip_id>.png` |
| reader_note | anything unexpected | free text |

## 4. Derived columns (computed afterwards from the log, not read)
- `mm_i = leg_multiplier_i / 1.7857`; `exp_full = table_top x prod(mm_i)`; `exp_part = table_k x prod(mm of won legs)` (use the legs' own multipliers; the won-legs product is evaluated for the cheapest-two and median subsets and reported as a range).
- `ratio_full = shown_full / exp_full`, `ratio_part = shown_part / exp_part`.
- `d_vs_control = shown_table(stack slip) - shown_table(control slip)` after scaling by the leg-multiplier product ratio (control chosen with the same multiplier product within +-5%).
- `mult_shift = max_i |mult_after_i / mult_before_i - 1|` for the second same-game leg.

## 5. Decision rules (fixed before reading)
| outcome | rule | consequence for the research |
|---|---|---|
| Opposing same-game slips: all ratios within +-0.5% of 1 and `d_vs_control` within +-0.5% on >= 8 of 9 matched pairs, `mult_shift` <= 0.5%, no correlation wording | CONFIRMED standard display | stack results stand on the standard table (as modelled); forward shadow stays valid |
| Any opposing same-game slip shows a lower table or shifted multiplier | CUT | record the cut table per structure; re-run stage 5 with the cut table (PP cuts already modelled: Flex3 2/3 1.0 -> 0.75, Flex4 6/1.5 -> 5/1.25, Power2 3.0 -> 2.9) before any further staking; shadow only |
| B2 / B3 / C1 not blocked | rule not enforced at slip level | do NOT build same-team slips; ask whether the block occurs at submit; no placing |
| B1 / B4 / B5 / B6 accepted with standard table | same-team displayed standard | still SHADOW (display only); a placed slip would be needed to claim settlement |
| B1 / B4 / B5 / B6 accepted with a cut table or blocked | same-team REJECT confirmed | remove all `s2_*`, `a3_*` (team any), `a4_*`, `a5_*` families from the candidate list |
| The block fires only at submit | UNRESOLVED | log `unknown_until_submit`; owner decides whether one minimum placed test is wanted (not done here) |

## 6. Logging format
CSV, one row per drafted slip: `nba/research/paper_confirm/ud_same_game_<YYYY-MM-DD>.csv`, header in `nba/research/ATLAS_STAGE5_PAPER_CONFIRM_TEMPLATE.csv`. Optional table (research prefix): `nba_research.x_atlas5_paper_confirm` with the same columns plus `payout_table_json`, `mult_before_json`, `mult_after_json`. The reader writes only these files/tables and nothing else.

Example row (illustrative values only, not read from the app):
`2026-12-23,A3,2026-12-23T18:05:00Z,web-chrome,v?,Flex3,"Player1|TEAM1|TEAM2|EV1|points|U|22.5|regular|1.82","Player2|TEAM2|TEAM1|EV1|rebounds|U|8.5|regular|1.79","Player3|TEAM3|TEAM4|EV2|assists|U|5.5|regular|1.85",,,,accepted,"",3.25|1.09,,10,32.5,A3.png,""`

## 7. Safety and scope
- Read-only: no submit, no deposit, no payment screen, no account setting changes; clear the slip at the end of each row.
- No credentials in the log, screenshots cropped to the slip area (no account/balance header).
- Do not touch production tables (live_slips, ud_live_slips, ui_*), other workflows, or the owner's real entries.
- If the app shows a login/OTP prompt, stop: the OTP path is owner-controlled (see app-login-codes memory); do not retry.

## 8. Appendix: Sleeper / Fliff payout confirmation (same read protocol, no placing)
SL/FL stage-4 figures use the PP Flex table as a proxy. Minimal read: for Flex/Power with 2..6 picks on one app, draft one slip with no same-game pair and one with one opposing same-game pair; read the per-outcome payout multipliers shown and the per-leg multipliers; log with the same columns (`app` = sleeper|fliff). Sleeper picks are app-only (BlueStacks setup in the owner's memory); Fliff via the web page centre phone screen. Until read, SL/FL ROI rows stay "unconfirmed payout, shadow only".
