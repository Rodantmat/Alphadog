# ADDENDUM69 - Realignment 2026-12-22 00:00 Bogota (owner: do not wait for pipelines; finish everything else)

Owner message 2026-12-22 00:00 Bogota: "Don't wait for pipelines, run them if needed and finish everything else that does not depend on them. Realign with directives and get everything finished." Directive file re-read in full (original + every appended directive through 12-19 15:00; 25-30% ROI is a target, not a floor, per 12-20 18:04). Memory slip rules re-read (UD: no Power >2 picks, no Prediction legs in Flex, no single-leg slips).

## Results run 00:00-00:10 Bogota (UD regular, walk-forward: train older+last, evaluate current season; caps player 4 / game 8; thr .54)
| Structure | N/day | ROI | Units | Max DD | Longest losing run | Losing days | Since Nov 7 | Last season |
|---|---|---|---|---|---|---|---|---|
| 2-pick Power | 4 | -11.7% | -53 | 77u | 9d | 64% | -45.9% | +0.4% |
| 2-pick Power | 8 | -8.6% | -76 | 113u | 12d | 66% | -30.9% | -1.8% |
| 2+4 mix | 10 | +4.5% | +49 | 76u | 12d | 55% | -20.6% | +14.2% |
| 2+4 mix | 12 | +5.0% | +64 | 90u | 12d | 58% | -18.3% | +12.8% |
Same numbers with and without SKIPOLD for the 2-pick runs (the walk-forward test set is current + last season either way).
Conclusion: UD 2-pick Power is negative out-of-sample; mixing it into the 4-pick Flex lowers ROI (+13.7..+17.5% for 4-pick Flex alone).

## Payout mapping research (online, 2026-12-22)
- Sleeper: Flex only from 3 picks, 1 miss allowed (2 misses from 5 picks), minimum Flex multiplier 1.25x; payout = entry fee x VS Score, i.e. priced per pick; Sleeper publishes NO fixed table (sources: Sleeper support Flex article; Lines.com Dec 2026; Lineup Hall).
- Fliff: Max, Flex (1 loss) and SuperFlex (2 losses); Contest Multiplier = product of per-selection multipliers; payout = score; Flex only from 3 selections (Fliff rules/glossary).
- Consequence: Sleeper and Fliff Flex payouts are NOT a static per-structure table. They can only be priced from the real per-slip quote shown in the app. The derived Sleeper/Fliff Flex results (using the PP table) are therefore not valid prices. Needs owner access: build real slips in the Sleeper and Fliff apps (as done for UD, 269 quotes) to capture per-slip payouts.

## Standing candidate table (nothing certified; multiple-testing certification still fails: best p_RC 0.12-0.18)
| App | Best candidate | ROI | Max DD | Status |
|---|---|---|---|---|
| UD | 4-pick Flex, Under.turnovers (thr .58) N=6/8/12 | +12.7 / +13.7 / +17.5% | 35 / 56 / 83u | positive, below target, negative since Nov 7 (29 days, small sample) |
| UD | 4-pick Flex, 8 buckets (thr .54) N=10/14 | +14.9 / +13.7% | 72 / 100u | positive |
| PP | none (regular 2/4/5/6 Flex/Power all negative; goblin/demon no positive slice on 42 days) | - | - | nothing positive |
| Sleeper, Fliff | derived 4-pick Flex +6.5-6.9% but payouts unmapped | - | - | not priceable |
| Betr | efficient main lines; alt lines unpriceable | - | - | out until per-line multipliers mapped |
Shadow tracking (parallel, approved): 13 graded slips -4.73u (12-18..12-20), 8 void_review, 11 pending (12-21). Grader patched (bcbf345c): missing player row with team game loaded = DNP void.
