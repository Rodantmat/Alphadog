# ATLAS STAGE 6 - forward tracker patch PROPOSAL (text only, NOT applied, nothing scheduled)

## Finding (read 2026-12-23 from nba_research)
- x_atlas5_freeze_{ud,pp,sl,fl} hold the frozen DEFINITIONS only (UD: 3 "best3" P2 sets + 3 "stage4_owner" sets). No table holds forward slips or results of any frozen set.
- nba_research.shadow_slips (game_date, comp, structure, legs, status, hits, profit_ud ...) has 12 comps (UD_F3_REB, UD_PAIR_P2, UD_F4_PRA, CONS_*...) from 12-18 on; none is UD_S1..S4 or UD_C_*; no comp name contains an atlas set id.
- nba_research.legs_graded_live (underdog) ends 2026-12-21 (12-21: 2567 legs, 2522 graded). There are no 2026-12-22 rows yet, so no forward day exists to score.
- Inconsistency: ATLAS_STAGE5_FREEZE_SPEC.json lists UD_S1..S4 + 4 controls + UD_PRIMARY + PP_L1/SL_L1/SL_L2; the table x_atlas5_freeze_ud lists best3 (P2 o2_AN W3 RL, P2 o2_AN W3 ALL, P2 o2_UU W3 ALL) + owner (F4 o2x2_AN W1 ALL, F4 a3_UU W3 RL, F6 o2_UU W3 RL). The JSON is the binding spec (S1,S2,S3,S4 = the first four of those; a3_UU F4 and F6 are NOT in the JSON).
=> daily scoring of the frozen sets does NOT exist. Verdict: not being scored.

## Minimal patch (research-only, new file, no production table)
Idea: replay, not live capture. The stage-5 engine is deterministic given legs_graded_live (as-of hre, line, mult are stored at P-time). So a daily replay after grading reproduces exactly what would have been built (same as the frozen pool/ranking), with zero impact on builders.

1. New file nba/research_atlas6_fwd.py (starts with research_, so nba-research-run.yml accepts it). Env: DAY=YYYY-MM-DD (default yesterday), APP=underdog.
   - Load universe exactly as research_atlas5_s5.main() (prep_versions -> process -> make_ctx -> attach_games -> a4.load_env/attach_env).
   - Restrict days to >= 2026-12-22 for scoring (ctx.u.dord >= date(2026,12,22).toordinal()); history stays in the universe for as-of ranks.
   - For each frozen set in the JSON (read from nba/research/ATLAS_STAGE5_FREEZE_SPEC.json, no hard-coding): H,MA,MW,SG,TL,TE,RC = a4.build4(ctx, s3.pool(ctx,*pool), size, spec_def, rec=True); keep first ns slips per day; profit via a4.payvec4.
   - Controls UD_C_NAT/GS1/NAT4/GS14: same call with spec None / "gs1".
   - Write rows to nba_research.x_atlas6_fwd_slips (day, set_id, slip_no, legs jsonb [player_id, team, event, prop, side, line, line_type, leg_mult], n_legs, hits, profit_ud, tot_pre, spread_pre, built_from='replay', scored_at) and x_atlas6_fwd_day (day, set_id, slips, profit, roi_cum, losing_day).
   - Idempotent: delete only own rows for (day,set_id) before insert (own table; no production deletes).
2. Trigger: one daily run of nba-research-run.yml with script=research_atlas6_fwd.py after the previous day is graded (legs_graded_live won filled); NOT inside the P1/P2/P3 windows. Today it must be a Claude scheduled task or a manual dispatch; a workflow cron edit is not proposed here (other workflows are off limits).
3. Look dates (from the JSON): 2027-01-21 (30d), 2027-02-20 (60d), 2027-03-22 (90d) = scorer reads x_atlas6_fwd_day, runs the paired day-block bootstrap vs UD_C_NAT and UD_C_GS1.
4. Caveat to log: replay uses the as-of board stored in legs_graded_live; if a leg was swapped or voided after P-time it is excluded (same as the backtest). The stage-5 paper-confirm read (cut table / block) is still needed before any capital.
