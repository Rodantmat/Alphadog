# AGENT RANKING LOG, ENTRY 11 (round 11, Sonnet 5.5, 2026-12-23)

Pre-registration: nba/research/AGENT_RANKING_LOG_ENTRY11_PREREG.md. Code: nba/research_rank_r11_agent.py. Shadow spec: nba/research/SPEC_RANK_R11_SHADOW.md.
Outputs: nba_research.x_rank_lines (tags r11, r11agg, r11aggud), x_rank_r11_pool, x_rank_r11_keep. Only UD and PP were run at slip level (SL/FL/Betr lack enough days).

## Headline
- No ADOPT. Leg-level (G1) every new ranking idea fails: B01, C02, A15, dist, mr, blends add nothing over hit-rate recalibration (p0).
- Only market-veto and void-aware masks survive as SHADOW leads. The strongest is the weighted-consensus market veto (mvw3/mvw3b2) on UD with rav fill.
- Status-aware void model (live voids: Questionable legs void 41% UD, 45% PP): dropping own Questionable legs on UD rav fill is +13 ROI vs builder, deflated +9.5. This rests on the void model, so SHADOW only.

## UD (rav fill unless noted; ROI per slip in pct)
| Candidate | Set | ROI | 25/26 | 26/27 | dROI vs builder | dROI vs rav | deflated | lose% | run | DD | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| builder base | UD2 | +5.5 | +8.3 | -1.8 | 0 | -8.7 | | 52 | 8 | 27.9 | ref |
| builder base | UD4 | +8.5 | +10.5 | -1.5 | 0 | -7.4 | | 60 | 5 | 30.4 | ref |
| rav fill | UD2 | +14.2 | +13.2 | +16.9 | +8.7 | 0 | | 45 | 6 | 19.0 | ref |
| rav fill | UD4 | +15.9 | +14.5 | +23.1 | +7.4 | 0 | | 60 | 7 | 33.1 | ref |
| rav + mvw3b2 | UD2 | +23.1 | +26.9 | +13.1 | +17.6 | +8.9 | +5.8 | 45 | 5 | 20.6 | SHADOW |
| rav + mvw3b2 | UD4 | +24.8 | +27.3 | +11.8 | +16.3 | +8.8 | +3.5 | 60 | 7 | 20.5 | SHADOW |
| rav + mvw3 | UD2 | +23.1 | +26.3 | +14.9 | +17.6 | +8.9 | +5.8 | 44 | 5 | 15.1 | SHADOW |
| rav + mveto3 | UD2 / UD4 | +21.4 / +23.6 | +25.1 / +25.3 | +11.7 / +14.8 | +15.9 / +15.1 | +7.2 / +7.6 | +4.1 / +2.3 | 47 / 59 | 9 / 9 | 20.9 / 21.4 | REJECT (hold -15 on UD2) |
| rav + mveto6 | UD2 / UD4 | +18.8 / +18.0 | +20.2 / +18.2 | +15.2 / +17.1 | +13.3 / +9.6 | +4.6 / +2.1 | +1.5 / -3.2 | 43 / 60 | 6 / 7 | 18.5 / 33.1 | SHADOW (UD4 not significant) |
| rav + mvm6b2 | UD2 / UD4 | +20.3 / +20.3 | +21.8 / +20.5 | +16.4 / +19.5 | +14.8 / +11.8 | +6.0 / +4.4 | +2.9 / -1.0 | 44 / 61 | 5 / 7 | 14.8 / 27.3 | REJECT (UD4 deflated) |
| rav + drop Questionable (PV void model) | UD2 / UD4 | +17.5 / +21.6 | +17.7 / +19.3 | +17.0 / +33.1 | +13.4 / +12.6 | +3.3 / +5.5 | +9.6 / +9.5 | 45 / 57 | 6 / 8 | 19.7 / 35.0 | SHADOW (void model dependent) |
| rav + C02 joint shrink | UD2 / UD4 | +21.8 / +19.5 | +22.1 / +20.1 | +20.9 / +16.7 | +16.3 / +11.0 | +7.6 / +3.6 | +4.4 / -1.8 | 42 / 61 | 6 / 9 | 25.1 / 39.2 | REJECT at leg level (dLL -4.7) |
Size-matched random veto on rav: dROI vs rav -2.6/-1.1 (UD2), -2.3/-3.5 (UD4); the real veto is +8.8 to +8.9 vs rav. The family-wide reality check vs builder: UD2 raw +17.6, deflated +5.8; UD4 raw +16.6, deflated +3.8. Versus rav fill the family deflates to -1.6 / -4.5, so the gain over rav alone is not certified by the reality check.

## PP (base fill; rav fill is negative on PP)
| Candidate | Set | ROI | 25/26 | 26/27 | dROI vs builder | deflated | lose% | run | DD | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| builder base | PP5 | +5.2 | +4.8 | +6.3 | 0 | | 66 | 12 | 40.9 | ref |
| builder base | PP4 | +1.3 | +3.0 | -3.2 | 0 | | 63 | 12 | 46.7 | ref |
| mveto3 | PP5 / PP4 | +13.7 / +7.2 | +9.3 / +6.7 | +27.0 / +8.7 | +8.5 / +6.0 | -6.9 / -6.2 | 62 / 59 | 13 / 9 | 47.3 / 46.6 | SHADOW |
| mveto3 books>=2 | PP5 / PP4 | +12.6 / +5.4 | +10.3 / +4.1 | +19.4 / +8.8 | +7.4 / +4.1 | -8.0 / -8.0 | 63 / 59 | 7 / 9 | 39.0 / 51.9 | SHADOW |
| keepwf_def (as-of keep list, defence) | PP5 / PP4 | +15.4 / +16.9 | +9.5 / +14.8 | +47.2 / +25.7 | +10.2 / +15.6 | -5.2 / +3.5 | 67 / 55 | 11 / 6 | 33.4 / 31.2 | SHADOW lead (PP5 p5 < 0); placebo keep -8.7 / -20.7 |
| keepwf_mtrend | PP5 / PP4 | +16.4 / +7.7 | +12.5 / +7.7 | +32.3 / +7.7 | +11.2 / +6.4 | -4.2 / -5.7 | 63 / 57 | 11 / 5 | 28.5 / 25.1 | REJECT |
| drop Questionable (PV) | PP5 / PP4 | | | | +1.7 / +1.2 | -1.5 / -2.1 | | | | REJECT |
Random-veto placebos on PP: dROI +0.2 to +3.5 (PP5), -2.0 to +2.6 (PP4). Family deflated PP5 -4.2 / PP4 +3.5.

## SL / FL / Betr
Not run at slip level (insufficient graded days). Spec covers them only as a watch item.

## Task results
- B01 per-book accuracy-weighted consensus: weights add nothing (b01w vs b01p about 0.0 dLL; PP -0.4 [-1.0,+0.2]). Power devig is worse than multiplicative (PP -3.0 [-4.3,-1.8], UD -2.6 [-3.9,-1.4]). Exact-line consensus vs hd: UD -12.3, PP -13.9 (hd is better). Blend 25/75 with p0: UD +0.4 [-1.0,+1.9], PP +0.3 (noise). Coverage: UD 70% of legs, PP 69%; >=2 books 59% of PP legs. REJECT, slip level also REJECT.
- C02 joint EB shrink over rank neighbours: dLL UD -4.7 [-8.9,-0.4], PP -2.0; own-cell control -11.5 / -5.4. Slip level looks good on rav (+16.3 / +11.0) but that is the rav effect, not C02. REJECT.
- A15 vol x line distance, dist, minutes x rate (mr): all dLL between -2 and +0.2, CIs include 0. REJECT. Raw normal-probability and mr probability are about -400 x1e4 vs hd.
- A08 void-aware EV. Live void rates (12-17..12-21, injury status at cut): UD Questionable 118/290 = 40.7%, Doubtful 17/17, none 1.0%; PP Questionable 45.5%; Sleeper 31.3%; Fliff 32.4%. Engine default of iid 3.5% hides this. With a status-aware void model, dropping own Questionable legs is +13 on UD rav (deflated +9.5), nothing on PP. SHADOW (needs live void validation; builder vetoes only Out+Doubtful).
- K01 per-player rung choice (UD): 32.6% of legs have >=2 rungs; k01a/k01b are +7.0 / +6.2 (UD2) vs rav but negative vs rav on both sets. REJECT.
- Task 2 market veto only on legs with >=2 books: it gives no improvement over the unrestricted veto (UD2 mveto3b2 +13.7 vs mveto3 +15.9; PP the same). Shadow spec written (SPEC_RANK_R11_SHADOW.md).
- Task 3 keep-list with enrichment (minutes trend, role, rest, defence): static both-season tables find 0 to 3 positive cells per dimension, excess over placebo at most +2 sd (UD def cum<=5: 3 cells, +1.9; mtrend cum<=3 +0.8). As-of keep lists: UD all REJECT; PP keepwf_def is the one lead (see table).
- Task 4 online research (top 10 tested): power devig, accuracy weights, normal-distribution probability, mean-median skew, rate trend, minutes x rate projection, model/market blend 75/25 and 50/50, rest, role, teammate-out lag (via role/mtrend). Sources: shaanchanchani sportsbook accuracy study, StatPick, OddsShopper, Rotowire picks tool, Stokastic. None beat the closing line quantitatively and none passes here.

## Limits
Single live season, 26/27 is small (UD about 3.8k legs, 1.3k with exact-line consensus). Hold-out is a sign gate only. Void model is estimated from 5 live days. B01 exact-line coverage is 55 to 74 percent. UD slip numbers are for rav fill; the builder uses base fill.

## Handoff: next 5 ideas
1. Run the shadow track for UD rav + mvw3b2 (and PP mveto3) for 30 graded days; review gate in the spec.
2. Questionable-leg void-aware rule in the T-60/T-30 re-check (void rate 31 to 45 percent) with live void logging.
3. Line-move open-to-close trailing (needs close snapshots, not stored today).
4. PP-specific fill (rav hurts PP): test a fill built from mveto3-clean legs.
5. SL/FL slip-level once there are 30+ graded days; reuse this agg.
