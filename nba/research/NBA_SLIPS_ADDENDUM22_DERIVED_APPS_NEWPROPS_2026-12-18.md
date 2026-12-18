# Addendum 22 - Derived Sleeper/Fliff/Betr + this-season-only props (2026-12-18, 17:15 Bogota)

Realigned to owner directive 2026-12-18 16:43 Bogota: Fliff, Betr, Sleeper and this-season-only props are DERIVED from UD/PP and USED when positive. "WATCH only" labels in addendum 19 are WITHDRAWN.

## Correction
Earlier statement (15:54 Bogota) that Sleeper/Fliff derived replays were negative by arithmetic (~-35..-55%) was WRONG: it used off-line legs (mult 1.32-1.41). Matched regular lines since 2026-10-20: Sleeper ~1.78, Fliff ~1.83, UD ~1.786. Fliff Under avg 1.787, Sleeper Under 1.788.

## Derived Under rebounds (UD history repriced; DERIVE env in research_stack_check.py: CP=1.788 per leg; Sleeper size bonus 1.0797/1.102/1.1742/1.2755; Betr Perfect 3/6/10/20)
| App | Stack | Power2 w | Power3 w | P3 Nov8+ | P3 Jul-Nov6 | P3 last | P3 older |
|---|---|---|---|---|---|---|---|
| Sleeper | opp_b2b top160 | +9.1 | +21.8 | +28.6 | + | +2.9 | +50.3 |
| Fliff | opp_b2b top160 | +9.1 | +12.8 | +19.1 | +52.4 | -4.7 | +39.2 |
| Betr | opp_b2b top160 | +2.4 | +18.4 | +25.0 | +60.0 | 0.0 | +46.2 |
Status: candidates (used). Gates still open: placebo, DB5, drawdown on derived pricing. Flex columns in those runs are UD-priced, ignore.

## Real Sleeper/Fliff laygrid scans (SC, real mult) - no row positive in both current blocks (Over rows +0..+3% weighted, n=48, cur_pre negative). Not dropped; derived route used.

## This-season-only props, real graded legs (SC single-leg, top2/top3 per day, positive in both current blocks, n>=60)
- PP Over oreb: top2 w +21.3 (post +22.8 / pre +10.3, n=98); top3 w +14.0.
  Gates (PP, 49 days): Power2 +36.6 w, Power3 +54.2 w; without best 5 days P2 +9.1 / P3 +11.6; placebo x100 mean -17.2/-13.9, max +30.3/+45.8; maxDD 8u (P2) / 13u (P3); longest losing run 5d / 13d. Only on PP (no oreb line on other apps).
- UD Over fantasy_score (40 days): hit_rate_est P2 +46.1 w, P3 +103.5 w; without best 5 days P2 +0.0, P3 +30.0; placebo max +55/+86.5; maxDD 4u/10u. score_roi rank weak.
- UD oreb: no UD board for oreb (run returned zeros).
Status: candidates to validate; small samples (35-49 days), no prior season.

## AMENDMENTS (17:56 Bogota)
- Sleeper Over fantasy_score lead (+134..+308%) WITHDRAWN: artifact of flat 1.788 pricing on legs whose real mult is ~1.03. Real-mult pricing (DERIVE=sleeper_real, product of leg mult x size bonus): Power2 -17.5, Power3 -16.6 weighted, negative in both current blocks.
- Real-mult Q1 scans (Sleeper/Fliff/UD, 38 days): Under points_q1 Power3 Sleeper +26.9/+48.7, Fliff +53.7 weighted, post +28..+56, pre +1.5..+2.7; BUT without best 5 days -30..-50 and placebo max +73..+120 -> fragile, NOT elected; kept in band register for re-test as days accrue. Over points_q1 Sleeper P2 +21.7 (earlier run) not reproduced in gated run. rebounds_q1/assists_q1: no row positive in both blocks. UD Q1: none.
- Derived Under rebounds Power3 gates (357 days, UD history repriced; DERIVE flat 1.788/leg, Sleeper size bonus, Betr Perfect): Sleeper +27.9 w (no5 +21.0, placebo max +13.7, maxDD 22.1u, LR 17d); Fliff +18.5 (no5 +12.0, placebo max +5.3, maxDD 27.1u); Betr +24.4 (no5 +17.6, placebo max +10.6, maxDD 24.0u). All beat placebo; second half weak (+6.9/-1.0/+3.9); 79% losing days. Status: CANDIDATES (used).
- Injury layering (layinj, UD history repriced Sleeper, 47 stacks): 0 positive in all 4 season blocks.
- Round 10 research: Q1 props driven by starting lineup/role changes; books lag on late lineup news; teams on 2nd night of B2B look heavy-legged early (supports sg_opp_b2b); Under baseline only ~51.3% (KOOGA 10,838 graded props). To do: starting-lineup signal for Q1 lines.

## Open
Sleeper/Fliff fantasy_score and Q1 lines: derive via PP/UD-ranked selection mapped onto each app's own lines; gates on derived pricing; more online research rounds; update master plan time estimates.
