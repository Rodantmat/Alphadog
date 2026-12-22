# AGENT EXTRA LOG - ROUND 8 (2026-12-22 23:10-23:45Z; continuation of AGENT_EXTRA_LOG.md; treat as one document)
Scope: compatibility of recheck/tracker/adaptive/health with builder v3.7 (SPECS), live-row hygiene, cron timing, Betr grading, repo visibility, scheduler design. Builder logic NOT changed except grade() (item 4).

## 1. v3.7 compatibility (evidence = workflow run LOGS)
- Re-check (RECHECK_T=60 DRY=1 DATE=2026-12-22 ANYSTATUS=1), run 51194774793, 23:11Z, v3.7 on main: success. `RECHECK|2026-12-22|dry=1|slips=6|to_process=6|T=[60]` then `summary|processed=6|legs_out_flagged=0|questionable_legs=0|legs_changed=0|unmatched_snapshot_names=0`; board snapshot step OK. final_slips_recheck.py has a SPECS shim (`_sets()` builds the flat map, `hasattr(B,"SETS")` legacy fallback); tracker has the same shim (`B.SPECS` -> sets, multi-stage names UDBR_S2/UDBR_F4).
- Earlier failure seen in logs: run 51193318509 (23:04Z, other agent's FORCEOUT test) died with `AttributeError: module 'final_slips_build' has no attribute 'SETS'` at recheck line 27 = pre-shim file; the shim landed before the 23:08 run (51194143213 success) and the 23:11 run above. No further error.
- Tracker DRY + builder MODE=selfcheck: see section 7 (results appended at the end of the round).
- Builder DRY on 12-22 under v3.7 (run 51196078167, another agent): v3.7 would build UD2 x3, UD2X6 x1, PP5 x3, different PP5 legs vs the live 22:15Z rows (live: PP5 T=.55 RK5 sort=sr; v3.7: T=.54 RK4) -> confirms why the 12-22 rows must stay v3.6 (first snapshot wins).

## 2. 12-22 live rows repaired (hygiene on our own table)
- PP5_1 leg 1 and PP5_3 leg 0 (pid 1642865 Under points 20.5, inserted by the 23:00:05Z T=60 re-check swap of pid 1629001, status questionable, hre .548 -> .539) had no player/tier/line_type/event_id because the swap ran before the recheck got `B.enrich`. UPDATE of those two legs only (jsonb_set merge): player='Yaxel Lendeborg' (nba_ref.players), tier='R', line_type='regular', event_id='live-prizepicks-2026-12-22-NBA_game_29uM5GIefqTOwFzTmoK87DtT' (pp_board_row newest run pp_payout_map_20261222T214421Z: Points 20.5 standard, that game). Verify query: 6 rows, 0 legs with a null player/tier/line_type/event_id.
- Note: the same replacement pid sits in two PP5 slips (shared player count 1 = allowed by the <=1 rule).

## 3. Cron / double-insert check
- Rows for 12-22: exactly 6 (UD2_1..3, PP5_1..3), all built_at 22:15:07Z (adaptive workflow_run trigger, nba_research.x_extra_adaptive decision 'run', inserted=6). 22:19:22Z manual gate test said 'skip: final_slips already has 6 builder rows'. No v3.7 row exists for 12-22 (v3.7 dry run above would differ). No double insert.
- 22:20Z builder cron: could not be located. The run list is flooded (100 newest runs = ~25 min of history under the all-agent traffic), so the cron firing time is unobservable via list; DB evidence only shows it inserted nothing (rows all 22:15Z). 23:00Z re-check: recheck log ts 23:00:05Z with T=60 -> consistent with an on-time cron (or a manual dispatch; log has no AUTO marker - suggestion: store `auto` in the recheck json). 23:30Z re-check: not due at the time of writing.
- Mitigation for observability: x_extra_health already warns when no slip is re-checked 45 min before tip.

## 4. Betr grading
- Bug: grade() priced Betr through shrink_profit -> table lookup missed -> profit -1 => every BT slip a loss. Patch (commit 9ad7264): after hits/voids are computed, `if app == "betr"` -> status='void_review', hits/voids stored, profit NULL, never counted. Synthetic test (mock conn, all legs hit): BT4 -> void_review hits=4; UD2_1 hit 2/2 -> graded +2.50. Not touched: unsupported-prop path.
- MODE=grade run on main (23:23Z) graded the 12-18..12-21 rows: 43 graded, 1 void_review (BT4 12-21).

### First graded results (unit stake 1 per slip, profit per builder shrink_profit; all rows built AFTER the games, i.e. backfill/IN-SAMPLE, not live-honest; n tiny)
| app | cand | slips | slips>0 | profit (u) | ROI |
|---|---|---|---|---|---|
| underdog | UD2 (S2) | 12 | 4 | +4.09 | +34.1% |
| underdog | UD4 (F4) | 6 | 2 | -2.95 | -49.2% |
| prizepicks | PP5 (F5) | 13 | 4 | -3.80 | -29.2% |
| sleeper | SL5 | 1 | 1 | +1.00 | +100% (n=1) |
| fliff | FL5 | 1 | 1 | +1.00 | +100% (n=1) |
| betr | BT4 | 0 graded | - | - | void_review |
| legacy rows (U4, UV1-6, P2, SL4, FL4) | | 10 | | +6.45 | not comparable (old candidates) |
- Legacy P2 (PP Power 3) is graded with the Flex table (2/3 -> 0.0 instead of a Power loss): legacy only, flag.
- Honest reading: nothing here is evidence for or against a set; first live-honest row is 12-22 (built 22:15Z before the 00:00Z tip), graded 12-23 15:05Z.

## 5. Repo visibility / cost
- GET https://api.github.com/repos/Rodantmat/Alphadog (unauthenticated, 200) -> "private": false; github.com/Rodantmat/Alphadog 200. The repo IS PUBLIC. Standard GitHub-hosted runner minutes are free for public repos regardless of the plan; the $4 plan does not meter these runs. Consequences: (a) minute-cost notes in workflow headers ('Team plan 3000 min') are moot while public; (b) everything committed and every Actions log is world-readable (secrets are masked, but research notes, slips and thresholds are public); (c) scheduled workflows on public repos are best-effort (the P3 header already recorded 4 h late / dropped runs) and are auto-disabled after 60 days without repo activity. Making it private would start metering (Team plan includes 3000 min/month; the log estimates ~300 min/month for the re-check chain alone, but the many research runs would exceed it) - owner decision. No path filters applied.

## 6. Design (not created): Cloudflare Worker cron scheduler
- Worker `alphadog-nba-scheduler` (or a scheduled handler on the existing worker) with cron triggers (UTC): builder dispatch 22:20, re-check 22:00/22:30/23:00/23:30/00:00/00:30 (the AUTO=1 script already decides per slip), grade 15:05, tracker 15:35, health 15:50/23:20. scheduled(event) maps event.cron -> {workflow_file, inputs} and POSTs https://api.github.com/repos/Rodantmat/Alphadog/actions/workflows/<file>/dispatches {ref:'main', inputs:{env:'AUTO=1'}}; headers Authorization Bearer <PAT>, Accept application/vnd.github+json, User-Agent set. Token: fine-grained PAT, repo Alphadog only, Actions: read/write, longest lifetime (owner rule: non-expiring/longest), stored as a Worker secret (never in repo). Workflow files need `workflow_dispatch` (all have it); the re-check workflow's AUTO flag is currently set from `github.event_name == 'schedule'`, so the dispatch must pass inputs env 'AUTO=1' and the workflow line `AUTO: ${{ ... }}` needs `|| contains(inputs.env,'AUTO=1')` (tiny change in nba-final-recheck.yml, owner of that file = this front).
- Safety: same idempotence as today (re-check once per T label; builder ON CONFLICT DO NOTHING + adaptive gate). Keep the GitHub crons as fallback. Log each dispatch result to KV or D1 (status code, ts) and have the health row compare dispatch ts vs run start (measures lateness). Retry once on non-204.
- Cost: Cloudflare Workers Free includes cron triggers (limited number per account, ~10-15 invocations/day here, far under 100k requests/day, 10 ms CPU each) = $0 extra; already inside the owner's $5 Workers plan. GitHub side: dispatched runs of a public repo are free minutes; but a dispatched run still queues behind the runner pool (observed 'pending' 1-5 min today under 8+ agents' load), so the Worker removes cron lateness (45+ min), not queue time.
- Risk: the PAT with actions:write can start any workflow: scope to this repo, rotate on suspicion; the Worker should only dispatch an allow-list of workflow files.

## 7. Selfcheck / tracker DRY results
(appended below)
- Builder MODE=selfcheck on v3.7 (run 51197191354, 23:30Z, main incl. the grade patch): `SELFCHECK|RESULT OK violations=0` (rules asserted on a dry run). Read-only audit of final_slips: 50 slips, 44 pre-v3.6 backfill rows missing fields / built after the slate date (expected), 26 slips with 47 violations = all in legacy rows (UD prediction legs in UV4-UV6 etc.); the six live 12-22 rows have none.
- Tracker (TRACKER=1 DRY=1, run 51195051379, 23:15Z): success, imports v3.7 via the SPECS shim. WF references: PP5 129 slips replay +19.4% (mu_ref +17.9%), SL5 27 slips -20.0%, FL5 26 slips +58.5%; 'live-honest graded slips=0 of 0 (rest built after first tip / BACKFILL, excluded)' -> the newly graded 12-18..12-21 rows do not enter x_tracker/CUSUM (correct). DRY rows=698, nothing written. Daily owner table step: 'no graded slips yet' (ran before grade; first real row 12-23 15:35Z).
- 23:30Z re-check: at ~23:31Z no T=30 stamp yet on the six rows (only 60@23:00:05Z). Either late or not fired; to be read on the next round (query: select recheck from nba_score.final_slips where game_date='2026-12-22').

## Flags
1. Concurrency group nba-final-slips keeps only ONE pending run: concurrent dispatches by several agents cancelled two of this round's runs (grade, selfcheck) and they had to be re-dispatched; check the DB after each dispatch rather than assuming.
2. Legacy P2 (Power 3) graded with the Flex table; legacy rows UV*/U4/BT4 are pre-v3.6 and non-comparable; do not use them in any ROI claim.
3. Recheck json lacks an `auto` marker (cannot tell cron from manual): suggest adding it (recheck file, not builder).
