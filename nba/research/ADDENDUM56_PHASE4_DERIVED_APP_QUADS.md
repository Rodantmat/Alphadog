# ADDENDUM 56 - Phase 4: derived Fliff / Sleeper / Betr quads (2026-12-19, ~14:08 Bogota)

Runs 50526795501 (fliff), 50526798174 (sleeper), 50526800856 (betr): UD legs (EQUIV=1, 336 days) priced with each app's derived multipliers, anchor Under.rebounds+Over.points, hit_rate_est. Derived, not real boards. Nothing certified.

| App (derived) | Best composition | Mean | p_RC | SPA-like | WF top5 (2026-27) vs family |
|---|---|---|---|---|---|
| Fliff | anchor + Over rebounds + Over reb_ast, P4 (F4 t 4.33) | +63.5% | 0.100 | 0.04 | quad +37.7% vs +44.6%; triple +52.6% vs +34.7% |
| Sleeper | same quad, P4 (F4 t 4.33) | +75.5% | 0.075 | 0.04 | quad +51.8% vs +52.1%; triple +64.7% vs +40.6% |
| Betr | same quad, P4 (F4 t 4.33) | +60.9% | 0.110 | 0.04 | quad +57.8% vs +43.0%; triple +60.1% vs +38.4% |

## Read
- All three derived apps pick the same four-bucket cluster as Underdog: Under rebounds, Over points, Over rebounds, Over reb_ast. Evidence is the same UD legs re-priced, so not independent confirmation.
- p_RC 0.075-0.11 (above 0.05): not significant after counting the search; anchor conditioning makes it worse.
- Walk-forward: within-family ranking does not persist (corr about 0); family mean positive on 2026-27 but anchor chosen on full data.
- Derived Power 4 pays a high flat multiplier; real Sleeper/Fliff/Betr rules for these structures must be confirmed (only about 48 real days on Sleeper/Fliff, none on Betr) before use.
