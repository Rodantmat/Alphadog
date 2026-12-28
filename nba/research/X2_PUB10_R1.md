# X2 PUB10 R1: publisher for the final research sets (DRY stage only)

Written 2026-12-28 UTC. Nothing was switched on. No write to nba_score, nba_friend, nba_jessi or nba_config. No existing workflow, grader, builder, worker or screen file was edited. The publisher is in no scheduled workflow.

## 1. What exists
- `nba/x2_publish_slips.py` (commit be274b91). DRY by default. LIVE needs env PUB_MODE=LIVE and `nba_config.classification_config` key `x2_live` = `{"on": true}` (row absent today, so it refuses).
- `nba/research_x2_pub10.py`: certification wrapper (DRY only).
- `nba_research.x2_pub_dry` and `nba_research.x2_pub_dry_legs`: dry rows (36 rows, src='daily', 12-25/26/27).
- Sets: UV2 (R80), UVF4 (Underdog Flex-4, max 2/day), F2 (Fliff top-10, ranked by R40/R65), F3 (Fliff favourites, R79), PP3P and PP4F (R82), S1 (Sleeper, R81, marked FALLBACK). Candidate names `X2_<set>_<n>`.

## 2. Certification

| set | dates replayed (publisher dry) | legs equal? | ROI replay vs published (26-27) | hand grade |
|---|---|---|---|---|
| UV2 (R80) | 12-25/26/27 | 12-27 vs tracker stored slips: 4/4 identical. vs slate8: no (random pairing, other seed) | 25.42 vs 25.44; profit 89.96 vs 90.04; slips 176.96 = | 12-25 loss ok |
| UVF4 | 12-25/26/27 | vs slate8: identical, all 3 dates (no tracker slips exist) | 64.53 vs 64.54; 92.92 vs 92.94; 72 = | 11-21 win 4/4 14.80x ok; 12-26 loss ok |
| F2 | 12-25/26/27 | vs slate8: identical; 12-27 legs all in tracker picks | 30.96 = ; 405.52 = | 12-25 win 3.33x ok |
| F3 (R79) | 12-25/26/27 | vs tracker stored 12-27: 1/1 identical; vs slate8 identical | 25.38 = ; 172.60 = | not done separately (same structure as F2) |
| PP3P (R82) | 12-25/26/27 | vs tracker stored 12-27: 3/3 identical. vs slate8: no (seed) | 29.71 = ; 147.05 = | 12-26 win 6x ok |
| PP4F (R82) | 12-25/26/27 | vs tracker stored 12-27: 2/2 identical. vs slate8: no (seed) | 43.82 = ; 152.80 = | 12-26 win 4/4 6x ok |
| S1 (R81) | 12-25/26/27 | **12-27 NOT identical**: tracker stored 4, rebuilt 3, 5 legs only stored, 3 only rebuilt | 8.83 = ; 68.01 = | 12-25 loss ok; 12-26 win 2.11 arithmetic only (Q1 legs not checkable) |

Notes on the table:
- The ROI column is a local re-run of slate8's builder on pools extracted from the DB (all 60 season days to 12-22, 100 draws), not the publisher's daily path. The publisher's own dry grader was compared with slate8's net on every slip of every draw: 0 mismatches on all seven sets.
- To the cent: F2, F3, PP3P, PP4F, S1 match. UV2 differs by $0.08 and UVF4 by $0.02 in profit. Slip counts match. Likely cause is payout floor-to-cent on multipliers rounded by the text extract; not verified.
- **Not completed: the 10 earlier dates through the publisher's mapping into the dry table.** Workflow run 52196037506 (research_x2_pub10.py, started 00:35 UTC) was still running at about 02:25 UTC and had written no src='hist' rows. When it ends, grep its log for `R|ROI`, `R|REPLAY`, `R|DRYTABLE`, `R|FAILED`.
- S1 on 12-27: the live pool moved after the tracker stored its slips. LIVE mode uses the stored slips where they exist, so research and production would agree there; the dry rows use the rebuilt ones.
- Screen view SQL run on the dry table: 36 rows, 0 hidden.
- The order quoted UV2 +26.8 and F2 +28.0. Those are void-mode figures (V4 doc: UV2 26.8, F2 27.7, P5a 27.0, P5b 40.4). The table above is drop mode, "today" era. The portfolio doc puts the honest forward expectation near +6%, far below these replays.

### UV Flex-4 under the multiplier read in the app (separate line; certified replay unchanged)
| 4/4 base | ROI 26-27 | profit |
|---|---|---|
| 7.2 (assumed, certified) | 64.53% | 92.92 |
| 7.03 (6.55x shown on 1.71/1.80/1.74/1.77) | 62.01% | 89.30 |

72 slips, 7 hit 4/4, 22 hit 3/4 (paid 1.4x, as seen in the app). One in-app reading only.

### PrizePicks legs in different games
The tested build guarantees it: `research_x2_forward.py` line 2502 and slate8 `build_app` refuse a second leg from a game already in the slip. Past slips that would break it: **0** (dry rows 6 PP3P + 4 PP4F, tracker stored 3 + 2, and the 26-27 replay). One gap: a leg with no game id is keyed `solo~team`, so two opponents could both pass. 115 of 53,022 anchor-pool legs lack a game id; they reach the top 20 only on 12-11 (single game), where no 3 or 4 leg slip can form. The publisher adds no second guard of its own.

## 3. Production row shape
Columns written: game_date, app, cand, structure, legs, stake, payout_note, board_built_at, built_at, status.
- Multiplier units: production stores a standard PrizePicks/Underdog leg as 1.7857142857, x2 as 1.0. The publisher multiplies UD and PP by 25/14. Sleeper and Fliff are real decimal multipliers, unchanged.
- Sides O/U become Over/Under. Prop names are mapped (fantasy_points to fantasy_score, 1h PRA to pra_h1, double/triple double).
- **Cannot be filled:** leg keys hand, ev, pv, rl, sr, ph; hre for Fliff and Sleeper; event_id and game when the board has no match (1 of 8 F2 legs); legs_orig and recheck. There are no deep-link columns; links derive from event_id.
- **stake column:** production holds units (0.1 to 0.3) with profit per 1 unit. The publisher writes the owner's dollar unit (1.0 today). The screen ignores it for PLAY/PRIMARY rows.
- payout_note: `PRIMARY/X2 ...` for Underdog, `PLAY/X2 ...` otherwise (S1 `PLAY/X2-FALLBACK`), with `books=X2 set= rule= pay=`.

## 4. Stakes, caps, profiles
- Owner 12-27: $1 per slip, +$1 per $25 accumulated, owner and Jessi; Jon no stake; Underdog up to 7 a day; Jessi and Jon get the owner's slips.
- Owner unit: production `unit_per_app.unit_for` (config stake_unit, linear from 11-25, every 25 units) = $1. It counts only slips he placed.
- Jessi: her page's `ladderAll` gives **$2** today (36.08 units accumulated). That total is from her own engine's system slips. **Owner decision:** does "Jessi's stake" mean $1 now or $2? X2 slips do not feed her ladder.
- Production counts units, the owner said dollars. Identical at a $1 unit, different after.
- Jessi and Jon pages do not read final_slips. The `profiles` column exists only in the dry table. Showing X2 slips to them needs page or worker changes not covered here.
- "Best 4 first" across sets (UVF4, UV2, PP4F, PP3P, F2, F3, S1) is my proposal, not an owner rule.
- No leg fallback for X2 rows: `final_slips_recheck.py` lines 124-128 only flags non-builder candidates.

## 5. Grader changes needed (production grader not changed)
File `nba/final_slips_build.py`. What is wrong for X2 rows today:

| line | branch | problem |
|---|---|---|
| 71-74 PAY, 862 UDF | Underdog Flex-4 miss-one 1.5 | app paid 1.4 |
| 838-841 stat dict | full-game props only | points_q1, rebounds_q1, points_h1, pra_h1, fantasy_score and others go to void_review (848-850) |
| 863, 869-872 shrink_profit | PrizePicks 3-pick uses the Flex table | 3-Power must be 6x all-hit else 0; one void gives 2-pick 3x |
| 871 `if n == 2` | flat 3.0 for Sleeper/Fliff 2-pick | must be the product of the two leg multipliers, floored to 2 decimals (Fliff) |

Proposed patch: grade `X2_` rows with the same function the research used, and leave every other row on the current code. Insert in `grade()`; settle from `nba_research.x2_settle_legs` as the dry grader does.

```python
# top of grade(): pend query unchanged. Inside the loop, before the player_game_log pass:
if cand.startswith("X2_"):
    import research_x2_settle as SE
    st_map = {(n, p, round(float(l), 2), s): v for n, p, l, s, v in conn.execute(
        "select name_key, prop, line::float8, side::text, coalesce(combo_status, status)::text "
        "from nba_research.x2_settle_legs where game_date=%s and app=%s", (d, app)).fetchall()}
    legs2 = []
    for i, lg in enumerate(legs):
        res = st_map.get((lg["nk"], lg["x2prop"], round(float(lg["line"]), 2), "O" if lg["side"] == "Over" else "U"))
        if res is None: break
        m = lg["mult"] / (25 / 14) if app in ("underdog", "prizepicks") else lg["mult"]
        legs2.append(dict(status="V" if res == "N" else res, team=lg.get("team"), game_id=lg.get("game"), mult=m,
                          side="more" if lg["side"] == "Over" else "less", player=i, line_type="standard"))
    if len(legs2) == len(legs):
        structure = X2_STRUCT[cand.rsplit("_", 1)[0]]   # research structure per set, from x2_publish_slips SETS / slate8 sets()
        mult = float(SE.settle_slip(app, structure, legs2, mode="conservative"))
        conn.execute("update nba_score.final_slips set status='graded', hits=%s, voids=%s, profit=%s, graded_at=now() "
                     "where game_date=%s and app=%s and cand=%s", (sum(x["status"] == "W" for x in legs2),
                     sum(x["status"] in ("V", "T") for x in legs2), mult - 1.0, d, app, cand))
    continue
```
The patch is not tested. It needs two things the stored legs do not carry today: the x2 keys (`nk`, `x2prop`; the publisher drops them before insert) and the `X2_STRUCT` map. Both are small publisher changes to make with the patch. Also required: `x2_settle_legs` filled daily (I did not verify which scheduled job does it). `nba_stats.player_period_log` ends 12-10, so grading Q1/H1 from it is not possible.
Also: the build's fixed tables are used by other production sets; do not change PAY line 72 for them without an owner decision.

Screen `nba/main_ui/final_slips.js`: line 7 `UD_DAY_SLIPS=5` must be 7; line 6 flat dollars (PP 5, UD 2, Sleeper 5, Fliff 10) must follow the $1 ladder.

## 6. Timing
- Build per date 16-29 s; about 60-100 s with mapping, plus about 60 s runner setup.
- 12-27: x2 live ok 20:15:12 and 20:28:46 UTC, live_fliff 20:25:21, final2 20:31:43; tracker picks 20:24:48-20:25:47; first tip 20:30.
- As a step after the tracker: ready about 20:27-20:28 on that day, 2-3 minutes before tip.
- To gain time: publish PP/UD/Sleeper right after the first live pass (about 20:17) with the publisher's own build, then Fliff after live_fliff (about 20:27). A set already published is never rebuilt, so two builds never mix. Cost: the tracker's later slips can differ from the published ones (seen on S1), which breaks research = production.
- Gap: the current code publishes whatever Fliff pool exists on the first run and never updates it. An app filter per run (env) is needed before splitting the runs.

## 7. Switch-on and rollback (for coordinator review; nothing executed)
Not ready to switch on. Prerequisites:
1. Grader patch above (with the two publisher changes).
2. Screen: UD cap 7, dollar ladder.
3. Old strategies off. On 12-27 PRIMARY rows UDBR_S2 (2) and UDHR_S2 (1) would show and use Underdog cap.
4. A caller. Nothing invokes LIVE today, and the research workflow refuses the publisher's file name. Add to `.github/workflows/nba-x2-daily-scoring.yml` after the tracker step, with `continue-on-error: true` (the refusal exits non-zero):
```yaml
      - name: Publish X2 slips
        if: always() && steps.g.outputs.fwd == '1'
        continue-on-error: true
        timeout-minutes: 8
        env:
          DATABASE_URL: ${{ secrets.DATABASE_URL }}
          PUB_MODE: LIVE
          PYTHONHASHSEED: "0"
        run: python -u nba/x2_publish_slips.py
```
5. Owner answers: Jessi $1 or $2; "best first" order; S1 included or not.

Switch-on, one statement:
```sql
insert into nba_config.classification_config(config_key, config_json, notes)
values ('x2_live', '{"on": true}', 'X2 publisher live')
on conflict (config_key) do update set config_json = excluded.config_json, updated_at = now();
```
(`on conflict` assumes config_key is unique; check first.) Optional `"apps": ["ud","pp"]` is compared with long app names in the code, so use `["underdog","prizepicks"]`.

Rollback, one statement: `update nba_config.classification_config set config_json='{"on": false}', updated_at=now() where config_key='x2_live';`
This stops new rows only. Rows already inserted stay on screen; removing them (`cand like 'X2\_%' and status='pending'`) is a delete the owner must approve. Slips he saved must not be touched.
