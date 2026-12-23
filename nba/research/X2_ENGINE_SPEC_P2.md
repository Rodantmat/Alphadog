# X2 engine, part 2: layers, slips, portfolio (research only)

Extends `research_x2_engine.py` / `research_x2_phase1.py` (imported, not edited). Workflow `nba-research-run.yml`, inputs `script` and `env` (space-separated `KEY=VALUE`).

| File | Content |
|---|---|
| `research_x2_engine_ext.py` | shared code: walk-forward bases, stacked filters, compositions, pricing calls, pull rules, metrics, gates, table writer, unit tests, benchmark |
| `research_x2_phase2_layers.py` | layers and signals -> `nba_research.x2_layers` |
| `research_x2_phase3_slips.py` | composition and structure -> `x2_slips_strategies`, `_daily`, `_sets`, `_legs`, `_runs` |
| `research_x2_phase4_portfolio.py` | election across apps -> `x2_portfolios` |

Tests: `python research_x2_engine_ext.py` (runs all four modules' tests). Benchmark: `python research_x2_engine_ext.py bench`.

## Launch order

One app per run for phases 2 and 3. Phase 4 reads the stored phase 3 rows of all apps.

```
script=research_x2_phase2_layers.py    env="APP=underdog SOURCE=recompute WRITE=1"
script=research_x2_phase3_slips.py     env="APP=underdog WRITE=1"
script=research_x2_phase4_portfolio.py env="APPS=prizepicks,underdog,sleeper,fliff,betr WRITE=1"
```

For apps other than Underdog, phase 2 may use `SOURCE=bands` (reads `x2_bands_packed`, needs Phase 1 with `WRITE=1`). Phase 3 `LAYERS=table` needs phase 2 stored under `LAYERS_TAG` (default `p2`). `WRITE=0` (default) is a dry run. A write replaces the rows of the same app + `TAG`.

Underdog sensitivity (same game allowed), separate tag, not fed to phase 4:

```
script=research_x2_phase3_slips.py env="APP=underdog UD_SAME_GAME=1 TAG=p3sg WRITE=1"
```

## Rules built in

| Topic | Rule |
|---|---|
| Walk-forward | base bands, filter thresholds, pool order, portfolio members and season weights use only days before the test fold |
| Underdog | one leg per game (payout = table x product of modifiers); one player per team; Standard 2 and 3 (3 = rebound Unders only), Flex 3-6 |
| Underdog default lines | `mult_src=default`, `line_type=regular`, not `is_alt`, 2024-07-01..2026-06-30: taken at 1.0x. Every other default row stays excluded. `roi_haircut` regrades the same slips with those modifiers x 0.983 |
| Caveat | Underdog's 2024-26 table was smaller (2-pick 3x). Earlier seasons graded at today's table mean "today's product on past boards" (`grading_note`) |
| PrizePicks | half-point lines only; goblin / demon priced by the pricing module in conservative mode; class preserved on substitution |
| Betr | `roi` conservative (lower all-LESS table), `roi_central`; `all_less_share`, `roi_allless`, `roi_allless_central` over all-LESS slips |
| Sleeper | `roi` conservative, `roi_central`; Flex flagged unconfirmed |
| Fliff | Max only, one leg per game |
| Excluded | promo / discounted legs, default and missing multipliers (except the Underdog subset and Betr, which has no multiplier) |
| Leg gone | random pull at the measured rate (PP 20.9%, UD 24.1%, Sleeper 12.6%, Fliff 14.6%, Betr 31.3%), seeded; `sub`, `shrink` or `drop`; never a 1-leg slip |

The central, haircut and all-LESS columns re-price the slips chosen under conservative; selection and phase 4 use conservative only.

## Environment

Common: `APP`, `TAG`, `WRITE`, `FROM`, `TO`, `K` (placebo shuffles, 20), `WF_TRAIN_DAYS` (40), `SIGNALS`, `EXTRA_RANKS`, `UD_DEFAULT_REGULAR` (1), and Phase 1's gates (`PP_HALF_ONLY`, `MIN_MINS`, `EXCLUDE_LATE`).

| Phase | Variable (default) |
|---|---|
| 2 | `SOURCE` bands / recompute (bands), `BANDS_TAG` (p1), `BANDS_INCLUDE_DEFAULT`, `LEVELS`, `BASES_PER_GROUP` (2), `MAX_SLOTS` (60), `MIN_N` (40), `MIN_DAYS` (20), `MIN_LAYER_N` (30), `BEAM` (40), `TOP` (3), `MAX_K` (3), `MAXN` (100), `MIN_COVER` (0.3) |
| 3 | `LAYERS` table / base / inline (table), `LAYERS_TAG` (p2), `KS` (6,10,16), `COMPS`, `MAX_POLICIES` (60), `MIXES`, `FALLBACKS` (sub), `PULL_RATE` (measured), `PULL_SEED` (11), `P_SOURCE` (blend), `MODE` (conservative), `MIN_SLIPS_STORE` (1), `MIN_DAYS_STORE` (1), `LOW_SAMPLE_SLIPS` (100, flag only), `RANDOM_SEEDS` (200, random-leg control; 0 = off), `FIXED_POOLS` (1, pre-declared pools needing no selection), `FIXED_COMPS` (chunk,wheel,addleg), extra tables `x2_slips_pools` and `x2_slips_structures`, `BOOT` (500), `MAX_SLIPS_STRATEGY_DAY`, `MAX_AVG_SPREAD` (0 = off), `UD_SAME_GAME` (0), `UD_DEFAULT_HAIRCUT` (0.017) |
| 4 | `APPS`, `SLIPS_TAG` (p3), `SOURCE` table / inline, `BUDGETS` (6..30), `MAX_BUDGET` (60), `HOLD_TOL` (0.02), `MIN_TRAIN_DAYS` (40), `MIN_TRAIN_SLIPS` (30), `MIN_TRAIN_BET_DAYS` (10), `BY_Q` (1.0 = report only), `SHORTLIST` (400), `TRIES` (12), `MAX_MEMBERS` (60), `CORR_MAX` (0.6), `MAXDD_PER_SLIP` (2.0), `MAX_STREAK` (7), `MAX_DROUGHT` (30), `CAP_PLAYER` (3), `CAP_GAME` (8), `CAP_LEG` (2), `CAP_PROP_SHARE` (0.6), `CAP_DIR_SHARE` (0.75), `WEIGHTS` fit / fixed, `WEIGHT_APP` (underdog), `HALF_LIFE`, `SEASON_FACTOR` |

The limits and caps in phase 4 are the builder's defaults, not owner rules.

## Gates

Per strategy: placebo p (outcomes shuffled within day x prop x line type x side x multiplier bucket), Benjamini-Yekutieli p, EB shrink, block bootstrap interval, ROI without the 3 best days, deflated Sharpe, simulated 95th-percentile under-water run and the slump stop rule, past-positive walk-forward ROI. Per run (`x2_slips_runs`): placebo p of the count of positive / bar-passing strategies and of the best t, White reality check, Hansen SPA, PBO (CSCV), expected maximum null t.

## Smoke test

One app, one month, `WRITE=0`. It checks that the code runs on real data; its numbers mean nothing.

```
script=research_x2_phase2_layers.py    env="APP=underdog SOURCE=recompute FROM=2026-11-01 TO=2026-11-30 WF_TRAIN_DAYS=15 MIN_N=30 MIN_DAYS=8 MAX_SLOTS=12 LEVELS=sl,l"
script=research_x2_phase3_slips.py     env="APP=underdog LAYERS=inline FROM=2026-11-01 TO=2026-11-30 WF_TRAIN_DAYS=15 MIN_N=30 MIN_DAYS=8 MAX_SLOTS=12 LEVELS=sl,l MAX_POLICIES=10 KS=8,16"
script=research_x2_phase4_portfolio.py env="SOURCE=inline APPS=underdog FROM=2026-11-01 TO=2026-11-30 WF_TRAIN_DAYS=15 MIN_N=30 MIN_DAYS=8 MAX_SLOTS=12 LEVELS=sl,l MAX_POLICIES=10 KS=8 BUDGETS=6,12 MAX_BUDGET=12 MIN_TRAIN_DAYS=5 MIN_TRAIN_SLIPS=5 MIN_TRAIN_BET_DAYS=5"
```

## Not covered

- Line movement: "take the better line / line gone" is modelled only as a random pull.
- Season weights fitted on log loss drive phase 4 selection only; phases 2 and 3 report unweighted periods.
- Stake sizing (1 unit per slip); sequential monitors (SPRT / e-values) beyond the slump stop rule.
- Underdog same-team "Prediction" slips, PrizePicks same-player stacks and reboots, Betr EDGE, Sleeper 7-8 picks, slips over 6 legs.
- Model scores absent from `x2_legs` enter only through `EXTRA_RANKS`.
- Spread > 8 skip is off unless `MAX_AVG_SPREAD` is set.
- `SOURCE=bands` screens group ranks on full history; `SOURCE=recompute` is the stricter walk-forward.
