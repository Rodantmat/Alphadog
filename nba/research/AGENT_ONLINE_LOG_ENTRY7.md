# ENTRY 7 - online researcher round 6 (2026-12-22)

## Task 1 - cron diagnosis
- Old crons 21:35 / 22:05 of nba-online-status never fired (only dispatches). Other repo crons on 12-22 fired 6-21 min late (shadow-track 22:21, recheck 22:21, builder 22:32).
- Fix: workflow rewritten: crons :07/:37 (21:37, 22:07, 22:37, 23:07, 23:37, 00:07), weekend afternoons, plus event chain (workflow_run on P3, builder, adaptive, recheck). Spacing guard 12 min; trigger label stored as x_online_status meta row status='trigger'.
- Confirmed: event-driven fires work (22:31:58Z run triggered by builder, plus others skipped by guard). Cron outcomes: 21:35 missed, 22:05 missed, 22:07 n/a (file pushed 22:15), 22:37 not fired as of 22:45Z, 23:07/23:37/00:07 pending - check `select * from nba_research.x_online_status where status='trigger' and detail like 'schedule:%'`.
- Fallback = workflow_run chain (live). T-120/-60/-30 are derived retroactively from the archive so they do not depend on cron timing.

## Task 2 - injury feed
research_online6_inj_live.py: live pull of latest official PDF -> x_online_inj_live (insert-only); derive -> x_online_inj_t anchors T120/T60/T30/BUILD/P3. Runs as step 2 of the status workflow when a snapshot was written.

## Task 3 - availability layer (research_online6_avail.py, x_online_avail)
Official report vs player_game_log, rotation (L10 min>=15), BUILD 22:20Z: veto Out+Doubtful precision 100% (n=1408), recall 60.5% (stars 71.9%). Questionable sat 45% (n=777), = 15% of sits. 23.5% of sits unlisted late scratches. Recall by anchor: T120 55.4, T60 59.7, T30 63.2, P3-time 59.2 (1h archive lag costs ~1.3pp). ESPN Out covers 84-90% of official Out/Doubtful; official is primary. Builder v3.7: use avail_asof, live-pull latest PDF, treat NOT_YET_SUBMITTED teams as unknown.

## Task 4 - flags (research_online6_flags.py, x_online_flags, nba-online-flags.yml)
Event-driven after builder/adaptive; per final_slips leg. 12-22 first rows: 21 legs, cons<.52 4, own_Q 2. Adoption rule unchanged from entry 6 (days after 2026-12-22, n>=60, delta>=0 both halves, 90% CI excl 0, <=2/20 placebos).

## Task 5 - ideas (research_online6_ideas.py, x_online6_out tag r6_ideas), R5 framework, in-sample
UD4 base 621 slips ROI +30.2; UD2 636 slips +20.7. dU = delta units, pl = placebos>=actual of 20.
| idea | UD4 | UD2 | verdict |
|---|---|---|---|
| Blowout spread>=8 Over veto | +43.7 (pl 2/20; +25.6/+18.1) CI incl 0 | +10.8 (3/20) | SHADOW |
| spread>=10 / >=12 | +12.9 / -19.5 | +1.8 / +2.1 | REJECT |
| Blowout Under boost | -17 / -80 | -10 / -31 | REJECT |
| HOT L5/L20>=1.2 Over veto | -14.9 | -21.1 (20/20) | REJECT |
| HOT >=1.3 Over veto | +14.0 (5/20; +8/+6) | -0.7 | weak, SHADOW-watch |
| COLD Over boost | -22.6/-63.9 | +5.5/-56.3 | REJECT |
| HOT Under boost | b03 +24.1 (0/20) first -28.5 | -20.4 / -124.6 | REJECT (unstable) |
| Team b2b Over veto | -12.6 | +34.1 (1/20; +31.6/+2.5) CI incl 0 | SHADOW UD2 only |
| 3-in-4 Over veto | +13.3 | +28.7 CI [+8,+56] (1/20; +25/+3) | SHADOW |
| 4-in-6 Over veto | -9.1 | +33.9 (0/20; 26/27 0 flagged) | SHADOW 25/26 only |
| Opp b2b Over boost | -13.6 / -68 | -9.9 / -63 | REJECT |
| Tip<19:00 ET Over veto | -1.8 | +47.1 CI [+10,+94] (0/20; +13/+34) | SHADOW UD2 |
| Tip<17:00 ET Over veto | +24.0 CI [+2.6,+53.6] (2/20; +4/+20; 55 legs) | +19.7 (0/20; +6.5/+13.2) | SHADOW (best, both apps, both seasons) |
| Tip<19:00 Under boost | -46.6 | +22/+42 | REJECT (inconsistent) |
| Travel east shift | untestable: nba_ref.arenas.timezone is null | same | needs tz map (team->tz hardcode) |
| CLV / line moves | untestable: x_board_hourly 5 rows | | needs a forward hourly board snapshot |
Web research: blowout rest (StatsBench), streak regression mostly noise (statz.ai), CLV via no-vig consensus (OddsShopper), VSIN schedule angles are team-level only. Nothing adopted; all in-sample.

## Next
1. Check scheduled-run rows after 23:07/23:37/00:07. 2. Add tz hardcode and rerun TRAV. 3. Add tip-time (<17:00/<19:00 ET Over) flag columns to x_online_flags for forward tracking. 4. Rerun ESPN truth agreement after 12-22 games finish.
