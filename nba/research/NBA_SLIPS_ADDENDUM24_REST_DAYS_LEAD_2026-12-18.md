# Addendum 24: UD Under rebounds, player's own team on short rest (sg_rest_d_lo) (2026-12-18 19:15 Bogota)

Phase 3 remains OPEN (owner 17:59). This is a LEAD, not certified. No composition started.

## Signal
sg_rest_d_lo = negated days since player's team last game (capped 5): fewest rest days (back-to-back second night) ranks first. As-of, no look-ahead (research_sigranks5.py). Stack: `Under|rebounds|sg_rest_d_lo|N|hit_rate_est or score_roi|M` on UD history (EQUIV, DISTINCT, STRUCT, PLN=100). Run: restgrid (STACKSET=restgrid), UD run 50413098092.

## Plateau (UD, Power, all cuts N 15..100, both rank types positive in all four season blocks)
| N, rank, struct | Weighted ROI | Nov 8+ | Jul-Nov 6 | Last | Older | Full ROI | maxDD | Losing days | no-best-5 |
|---|---|---|---|---|---|---|---|---|---|
| top20 hit_rate P2 | +24.8 | +25 | +87 | -1 | +76 | +38.3 | 13.0u | 60% | +35.4 |
| top40 hit_rate P2 | +24.6 | +25 | +87 | +10 | +48 | +30.7 | 9.5u | 63% | +27.6 |
| top40 hit_rate P3 | +35.7 | +35 | +73 | +12 | +88 | +49.3 | 19.5u | 77% | +42.2 |
| top100 hit_rate P2 | +20.1 | +25 | +87 | +7 | +28 | +21.1 | 11.5u | 65% | +18.0 |

## Derived re-price (UD history, DERIVE flat pricing, top40 hit_rate_est)
| App | P3 weighted | P3 full ROI | P3 maxDD | P2 weighted | P2 full ROI | P2 maxDD |
|---|---|---|---|---|---|---|
| Sleeper | +28.8 | +41.8 | 22.1u | +13.8 | +19.3 | 14.3u |
| Fliff | +19.3 | +31.3 | 27.1u | (see run 50414157145) | | |
| Betr | +25.2 | +37.8 | 24.0u | +6.8 | +12.0 | 18.0u |
Runs: Sleeper 50414152985, Fliff 50414157145, Betr 50414160714. Derived apps are regular legs priced from UD regular lines only (Addendum 22 rules).

## Cross-checks
- PP does NOT replicate (run 50413102138): full-history ROI ~0, no-best-5 negative, drawdown 37-45u. The effect looks UD-line-specific.
- Placebo z 2.2-3.9 across the grid; best placebo run below observed in most cells.
- Multiple testing: ~1,400+ stacks tried (BH/DSR-style correction pending): treat as candidate-to-replicate. Last-season block weak (-1..+12).
- Overlap with the earlier opp_b2b / rest_gap Under rebounds leads NOT yet measured (composition overlap rule applies later).

## Other round results (no candidates)
sig4/sig5 N=160 and N=40 on UD and PP: nothing qualifying beyond this rest-days family and baseline. sig6 (starters, referee crews): UD Under points crew_fta_lo top40 P2 Pw +18.8 (SD +11.0, placebo max +7.1, no5 +7.8, last -8) = secondary lead to re-test. Minutes/foul/3-in-4/opp-3PA signals: none.
