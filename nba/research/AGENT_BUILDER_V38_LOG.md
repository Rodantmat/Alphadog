# Builder v3.8 and default-screen hookup (2026-12-22)

## v3.7-unchanged proof (research_x_v38_verify.py, PART=core), ALL PASS
| date | run |
|---|---|
| 12-21 | 51235431090 |
| 12-22 | 51243311631 |
| 12-14 | 51244554073 |

Each date: OLD==OLD control, DRY output of every v3.7 line byte-identical, plan() rows and hygiene counters identical, candidate selfcheck OK, leakage poison test changed=0 / future rows=0.

DRY slips per set (12-14 / 12-21 / 12-22)
- v3.7: UDBR 2/3/0, UDHR 2/2/0, UD4 1/2/0, UD2 3/3/3, UD4X2 1/1/0, UD2X6 4/6/1, SHXH 2/3/0, SHXN 2/2/0, PP5 0/3/3
- v3.8 shadow: UDG2 2/6/0, UDG4 0/1/0, UDG2N 7/10/2, UDG4N 2/4/0, UDB59 0/0/0, UDH59 0/0/0, UDB57 0/1/0, UDH57 0/0/0, UDBD 2/3/0, UDHD 1/2/0

Post-push selfcheck of production nba/final_slips_build.py (DATE=2026-12-21): run 51245514425, RESULT OK violations=0.
Its audit of older stored rows still lists UD prediction legs in rows such as 12-18 and 12-22 UD2 (shadow rows; not changed).

## Commits
- builder 0ae6a91, recheck c7e6cca, tracker cfb73d0
- screen e512093, fadf98d, a81e0b0, d093b6c, 4de9342, e47dc73, a2fa21b (main UI v1.6.13)

## Default screen
- Today's PRIMARY (UDBR/UDHR) final rows are shown without a flag; shadow rows still need ?src=final. Cap 1.5u a day; identical slips listed once.
- 12-22 had no PRIMARY rows, so none show. Warm run 51246530314: v1.6.13, live snapshot ok, 14 slips, 0 final.
- Why rows did not draw on 12-22: flag-gated; the flagged snapshot held 6 shadow slips whose Place by (4:00 PM PT) had passed, and the client drops started final slips.
- At the $1 Underdog unit 0.3u is $0.30, under the $1 minimum; the card says it cannot be entered.
- Not tested: a PRIMARY row drawn live (none exists yet); no click-through in a real browser.

## Not wired as playable
- P4 k.5 book, count caps 6/10: research books have no "<=1 shared player between slips" rule; no leg-level parity with the research engine; caps of 6/10 at 0.3u exceed 1.5u.
- PP keep-list + EV key: needs walk-forward keep cells and a void model; results are a 9-cell average.
- PP core 4F/5F: research sources use key hre / pp_excl / b2; the builder's PP4F57/PP5F57 use key sr. No parity test.
- Sleeper / Fliff same-game 3-pick: qualification not in the builder; research verdicts LOG ONLY / REJECT; payouts unconfirmed.

## Rollback (newest first)
    git revert --no-edit a2fa21b e47dc73 4de9342 d093b6c a81e0b0 fadf98d e512093   # screen
    git revert --no-edit cfb73d0 c7e6cca 0ae6a91                                   # builder v3.7
    git push
