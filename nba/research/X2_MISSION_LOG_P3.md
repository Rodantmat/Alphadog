# X2 MISSION LOG, PART 3 (continuation of X2_MISSION_LOG.md and _P2.md; read all as one document)

Directives file (single source, re-read at every check): nba/research/X2_OWNER_DIRECTIVES.md

## Events 01:25-02:35 Bogota, 2026-12-23
- 01:27: an owner interrupt (Chrome on the wrong computer) killed five running agents (x2_legs, leakage audit, signals, payout probe, payout validation). Restarted as new agents at about 01:47 after the owner asked to use agents again.
- Chrome: browser deviceId b8956785-b6af-446b-bb96-42d7184b8e48 = wife's PC DESKTOP-ELPMOMG (Windows 10, platformVersion 10.0.0), where the apps are logged in. The other connected browser (9d60bd5a...) is the owner's laptop (Windows 11). This chat's tab group on the wife's PC holds Fliff, Underdog and Betr tabs; left open and logged in by the owner's order.
- Claude in Chrome cannot open app.prizepicks.com (site refused by the tool): PrizePicks quotes must come through the repo quote path in Actions.

## Results
| Item | Result | File |
|---|---|---|
| Fliff payout (in app) | Max only, no Flex/SuperFlex; payout = floor2(product of leg multipliers), 5/5 exact at 2-6 picks, different games; same-game slips pay 0.72-0.91 of the product (not constant) -> backtests use one leg per game | X2_FLIFF_PAYOUT_READ_2026-12-23.md |
| Underdog payout (in app) | Standard 3.5/6.5/12/20/35; Flex 3: 3.25/1.09, 4: 7.2/1.4, 5: 10/2.5, 6: 25/2.6/0.25; table x product of modifiers; same-team 2-pick becomes a Prediction (no Flex, 2.87-3.55x); same-team pair inside 3-4 picks: Flex x0.90; the x on the pick button is not the modifier | X2_APP_QUOTES_READ_2026-12-23.md |
| Betr payout (in app) | Perfect 3/6/10/20/35; Flex 2: 2/0.5, 3: 3/1, 4: 6/1.5, 5: 10/2/0.4, 6: 20/1.5/1; all-LESS identical today | same |
| Leakage audit | No post-game result found in fitted coefficients. Backtests still invalid: (1) Underdog close-only lower_payout legs at default 1.7857 = 79% of EV-positive Underdog legs 11-09..12-16 (verified by SQL: 2,081 of 2,619; stored flat ROI +28.2% vs -8.4% for the rest); (2) history rebuilt with a different hit_rate_est formula (layer D/F) from the live one. Invalidated: wired Underdog sets, P3 Underdog sets, ADDENDUM72 pools. Not supported: PrizePicks finals, Sleeper/Fliff/Betr derived stacks. Of 78 PASS-SOLID rows in x_rerun_bands: 18 UD invalid, 24 depend on the estimate formula, 36 neither disproven nor confirmed. Inferred, unverified: main-ui worker deployed 12-22 18:34 changes the live estimate formula from the 12-23 build (other chat's area; reported to owner) | X2_LEAKAGE_AUDIT.md |
| Signal tables | nba_research.x2_signals_player 108,291 rows x 286 cols (0 duplicate keys, verified), x2_signals_game 3,079 games x 187 cols; 2024-10-22..2026-12-22. Caveats: 2024-26 officials are box-score crews; tracking signals excluded (source stale); 2026-27 game lines morning only; player line movement 2026-27 only | X2_SIGNALS_CERT.md |
| x2_legs (building, not certified) | 2.99M rows at 02:32. Regular lines hit 0.486-0.505 in every app-season. `mult` is a payout MODIFIER for prizepicks/underdog/pick6 (regular = 1.0) and a per-leg decimal for sleeper/fliff; betr mult NULL (table). Apps present: prizepicks, underdog, betr (real board 2025-26 and 2026-27), sleeper, fliff, fliff_sb (unidentified), pick6 | X2_LEGS_CERT.md (pending) |
| Database | 79 GB at 00:55, 81 GB at 02:00 and 02:32; x2 tables about 150 MB in total | |

## Running at 02:35
x2_legs build and certification; payout validation (paused on a WebFetch permission prompt only the owner can answer); Phase 1 engine harness (nba/research_x2_engine.py, research_x2_phase1.py, X2_ENGINE_SPEC.md).

## Open defects reported to the owner (not changed by x2)
- nba/final_slips_build.py lines 71 and 862: Underdog 4-pick Flex one-miss 1.5x; the app pays 1.4x.
- nba/main_ui/pricing.js overstates some Sleeper 5-pick Flex full hits (pricing agent).
- Underdog Prediction rule: owner rule says no Prediction legs in Flex; same-team pairs trigger Prediction pricing.
- Source defects: nba_stats.player_tracking_detail_asof stale since 2026-11-16; nba_ref.players birth_date empty; PrizePicks snapshot_ts sometimes old.

## Next
Check 4 at 03:05 Bogota: certify x2_legs (flat ROI through per-leg equivalents, reconciliation with legs_graded_live), confirm the engine tests, launch Phase 1 per app.
