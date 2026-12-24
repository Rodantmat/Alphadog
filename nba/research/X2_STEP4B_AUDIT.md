# X2 step 4b audit: does the day-of injury adjustment reach the final hit probability?

Audit date 2026-12-24. Read-only on production. Nothing below has been applied. Test script `nba/research_x2_step4b_test.py`; results in `nba_research.x2_step4b_out` (built 2026-12-24 06:57Z).

## 1. Verdict: TRUE (negligible exception)

The adjustment is computed and written to the board's `baseline_hp`, then the displayed and selected probability is replaced by a number that never saw it.

| Step | Where | What happens |
|---|---|---|
| Computed | `nba/build_availability_delta.py` -> `nba_score.availability_delta` (old_hp, new_hp) | Minutes of newly OUT / IN players reallocated; log-odds shift. P3 step "Availability delta" (`nba-p3-afternoon-light.yml` about lines 674-681) |
| Applied | `nba/score_board_legs.py:304-331` | Rows with move <= 0.15 and reason not `now_out*` replace `baseline_hp` (line 331) |
| Carried briefly | `score_board_legs.py:341-372` | As-of calibration on the adjusted baseline gives `final_hp` |
| **Replaced** | `score_board_legs.py:374-399` (call line 390, overwrite line 394) | `final_hp_board_cal.board_legs` value overwrites `final_hp`; `cal_shift` recomputed as logit(final) - logit(adjusted base) |
| Source of the replacement | `nba/final_hp_board_cal.py:156-195` | Exact leg: stored `nba_score.final_hp` row. Otherwise: chain on that day's rungs from `final_hp` / `final_hp_derived`, also unadjusted |
| Why unadjusted | `nba/build_final_hp.py:525-536` | Reads `baseline_history.p_more/p_less`; no reference to `availability_delta` |
| Order | P3 workflow | Market refresh of `final_hp` (line 640) runs BEFORE the delta is built (line 674) |
| Rewrite | `nba-p2a-results.yml:360-382` | Next morning rebuilds yesterday's `final_hp`, also without the delta |

Exception: legs where `board_legs` returns nothing (no stored row and prop outside `PROPS`, or no standard line) keep the adjusted as-of value. About 0.07% of adjusted exact legs differ from unadjusted.

Since: step 4b exists from 2026-10-23. Back data is affected the same way (`board_scored.baseline_hp` carries the delta on every sampled date that has delta rows; `final_hp` does not).

## 2. Evidence (live slates built before tip)

12-17 to 12-22, exact legs: 68,603. Adjusted: 20,033 (29.2%). Board `baseline_hp` carries the adjustment on 100% of them; `final_hp` is unadjusted on 99.93%.

Carrying it through would change the final value on 78.32% of adjusted legs. Mean absolute gap .0105, p95 .0491, gap >= .02 on 14.2%, >= .05 on 4.9%.

| App | Adjusted legs | Would change | Mean gap | p95 | >= .02 | >= .05 |
|---|---|---|---|---|---|---|
| PrizePicks | 11,770 | 80% | .0121 | .0588 | 17.5% | 6.4% |
| Underdog | 8,263 | 76% | .0081 | .0332 | 9.5% | 2.8% |

| Prop | n | Mean gap | >= .02 | >= .05 | Fix changes |
|---|---|---|---|---|---|
| points | 3,130 | .0068 | 9% | 3.0% | 52% |
| rebounds | 2,323 | .0083 | 6.2% | 2.8% | 98% |
| pra | 2,144 | .0047 | 5.1% | 2.1% | 53% |
| pts_reb | 1,987 | .0058 | 6.2% | 2.9% | 64% |
| pts_ast | 1,718 | .0051 | 5.5% | 2.2% | 61% |
| threes | 1,628 | .0115 | 15.9% | 2.2% | 99% |
| reb_ast | 1,454 | .0068 | 6.3% | 3.1% | 90% |
| assists | 1,364 | .0085 | 8.8% | 3.5% | 88% |
| steals | 983 | .014 | 21.4% | 4.0% | 100% |
| stocks | 824 | .0162 | 26.2% | 5.5% | 100% |
| blocks | 535 | .0143 | 22.1% | 4.5% | 94% |
| fantasy_score | 267 | .049 | 82% | 40% | |
| turnovers | 172 | .025 | 41% | 17% | |

Low-volume props (fga, fgm, fta, ftm, rebound splits, fouls and similar, n 34-170) show mean gaps of about .033-.039. double_double .016, triple_double .0047.

Mean gap by date 12-17..12-22: .015, .0061, .0055, .0094, .0115, .0429 (12-22: 36% of adjusted legs move >= .05).

12-23 (separate SQL): 4,683 PrizePicks and 2,747 Underdog adjusted exact legs; board `final_hp` equals stored `final_hp` on 100%. Over all `final_hp` rows that had a delta of at least .002: 16,170 rows, 0 carry `new_hp`, 16,170 carry `old_hp`.

## 3. Test on graded legs

(a) = value used today (recomputed with `build_final_hp`'s own code; matches stored `final_hp` on 99.91% of live exact legs). (b) = same code with the delta applied to `p_more/p_less`. (c) = market probability. Differences are b minus a (log loss: negative is better), bootstrap 95% intervals.

### 3.1 Honest window: live pre-tip, 12-17..12-22 (6 slates, 42 games, 44,674 graded legs, 13,594 adjusted)

| Set | n | LL a | LL b | Slope a / b | AUC a / b | dLL [95%] |
|---|---|---|---|---|---|---|
| all exact | 44,674 | .55867 | .55784 | .966 / .979 | .7759 / .7767 | -.00083 [-.00178, -.00009] |
| adjusted (fresh absence) | 13,594 | .55002 | .54729 | .999 / 1.046 | .7825 / .7854 | -.00273 [-.00573, -.00034] |
| not adjusted | 31,080 | identical | identical | | | 0 |
| adjusted up | 8,623 | | | | | -.00271 [-.00554, -.00025] |
| adjusted down | 4,426 | | | | | -.00319 [-.00675, -.00051] |
| standard line | 8,075 | .68894 | .68872 | | | -.00022 [-.00073, .00026] noise |
| standard line, adjusted | 2,226 | | | | | -.00079 [-.0026, .0011] noise |

AUC gain: all +.00082 [.0002, .00158]; adjusted +.00295 [.00115, .0048].

With market probability:

| Set | n | LL a / b / c | Slope a / b / c | AUC a / b / c | c minus a LL [95%] |
|---|---|---|---|---|---|
| all | 14,879 | .68243 / .68164 / .67536 | .762 / .789 / 1.107 | .5875 / .5888 / .6049 | -.00707 [-.01316, -.00114] |
| adjusted | 4,310 | .68477 / .68207 / .67578 | .673 / .753 / 1.122 | .5848 / .5891 / .6044 | -.009 [-.027, .0083] |

By app: PrizePicks (33,100) dLL -.0009 [-.00178, -.00015], adjusted -.00298 [-.0053, -.00079]. Underdog (25,559) -.00074 [-.00187, .0001] noise, adjusted -.00241 [-.00587, .00038] noise.

Top-N hit rate, standard line, a / b: N5 .533 / .500; N10 .600 / .617; N20 .558 / .575. No difference beyond noise. Market on the legs that have it: N5 .567, N10 .633, N20 .625.

An additive log-odds variant applied after calibration was worse or noise (all exact dLL +.00084 [-.0018, .0036]), so the adjustment belongs on the baseline input.

**Answer: (b) is better than (a), beyond noise on log loss and AUC for adjusted legs, but small; no top-N gain; the market is still clearly ahead. Six slates only.**

### 3.2 Replay 10-20..12-16 (weak proxy, do not rely on it)

The delta was recomputed there on today's pruned ladders, and on live days such a recompute reproduces the stored `new_hp` only 1-2% of the time (74% on 12-17). It agrees in direction: adjusted 58,250 legs dLL -.00181 [-.0035, -.00058].

A rerun using the STORED delta for all dates (`X2_STORED_ALL=1`, run 51619302622, output table `nba_research.x2_step4b_out_stored`) had not finished when this report was written. Stored history deltas were built 2026-12-03, so even that is not a pre-tip record.

### 3.3 Injury snapshot timestamp

The scraper stamps ET wall time with a fixed -05:00; the cut-offs in `build_availability_delta.py` (09:00 ET, 16:15 ET) use the same convention, so the two cancel. The live cut-off logic is not affected (and December is standard time).

## 4. Proposed minimal patch (NOT applied)

Revert by removing `FE_AVAIL_DELTA`. `score_board_legs.py` needs no change. The diff applies cleanly (dry run) to the files as read on 2026-12-24; Python and P3 YAML parse. It has NOT been executed.

```diff
--- a/.github/workflows/nba-p3-afternoon-light.yml
+++ b/.github/workflows/nba-p3-afternoon-light.yml
@@ -630,6 +630,15 @@
               print(f"P2B {slate}: {st}" + ("" if st == "success" else " - ::warning:: P2B did not succeed"))
           EOF
 
+      - name: Availability delta (which teams changed since the day-before report)
+        if: ${{ steps.d.outputs.has_games == '1' && steps.d.outputs.late != '1' }}
+        env:
+          DATABASE_URL: ${{ secrets.DATABASE_URL }}
+          DELTA_ASOF: ${{ steps.d.outputs.asof }}
+          DELTA_FROM: "baseline"
+          DELTA_TO: "phase1"
+        run: python nba/build_availability_delta.py
+
       # 3b) MARKET REFRESH of final_hp (strategy §31ac). The history scored every leg with a book count per rung; live final_hp
       #     is built by P2B in the morning, before any sportsbook line exists. Re-running the SAME builder on the SAME inputs plus
       #     today's rung_market (the ParlayAPI window capture above) gives the leg its market term from the books visible NOW.
@@ -646,6 +655,7 @@
           DATABASE_URL: ${{ secrets.DATABASE_URL }}
           FE_DATE: ${{ steps.d.outputs.asof }}
           FE_WRITE: "1"
+          FE_AVAIL_DELTA: "1"
           WN_DATE: ${{ steps.d.outputs.asof }}
           WN_WRITE: "1"
           # ONE FORMULA (go-live 2026-12-16): identical to the back-data replay env
@@ -671,15 +681,6 @@
             echo "market refresh OFF (classification_config['market_feed'].refresh_final_hp) - final_hp stays as P2B built it (market-free scoring, the twin references)"
           fi
 
-      - name: Availability delta (which teams changed since the day-before report)
-        if: ${{ steps.d.outputs.has_games == '1' && steps.d.outputs.late != '1' }}
-        env:
-          DATABASE_URL: ${{ secrets.DATABASE_URL }}
-          DELTA_ASOF: ${{ steps.d.outputs.asof }}
-          DELTA_FROM: "baseline"
-          DELTA_TO: "phase1"
-        run: python nba/build_availability_delta.py
-
       # BETR'S WINDOW BOARD BEFORE THE SCORER (2026-10-19, owner: Fliff and Betr wired like the other apps). The harvest dispatched
       # above lands and archives a few minutes after P3 started; without this wait the scorer ran first and Betr's decision-moment
       # legs were never scored. Bounded (tunable classification_config['p3_betr_wait'], and never past first tip - 14 min), stops the
--- a/nba/build_final_hp.py
+++ b/nba/build_final_hp.py
@@ -537,6 +537,22 @@
                             conn, params=(prop, _per, season, _base, _per, FE_DATE, FE_DATE, _per))
             if FE_POSTSEASON and len(h):
                 h = h[h["game_id"].astype(str).str[:3].isin(["004", "005"])].copy()
+            # X2 step 4b: the day-of availability delta goes INTO final_hp (same filter score_board_legs step 3 uses)
+            if os.environ.get("FE_AVAIL_DELTA", "0") == "1" and len(h):
+                a = pd.read_sql("""SELECT game_date::text AS gd, player_id::text AS pid, round(line::numeric, 1)::float8 AS ln,
+                                          side, new_hp::float8 AS new_hp
+                                   FROM nba_score.availability_delta
+                                   WHERE prop = %s AND (%s = '' OR game_date = NULLIF(%s,'')::date)
+                                     AND abs(new_hp - old_hp) <= 0.15 AND coalesce(reason, '') NOT LIKE 'now_out%%'""",
+                                conn, params=(prop, FE_DATE, FE_DATE))
+                key = pd.MultiIndex.from_arrays([h["game_date"].astype(str), h["player_id"].astype(str), h["line"].astype(float).round(1)])
+                for side, col in (("Over", "p_more"), ("Under", "p_less")):
+                    m = a[a["side"] == side].drop_duplicates(["gd", "pid", "ln"], keep="last").set_index(["gd", "pid", "ln"])["new_hp"]
+                    v = m.reindex(key).to_numpy(dtype=float)
+                    hit = ~np.isnan(v)
+                    h[col] = np.where(hit, v, h[col].astype(float))
+                    if hit.any():
+                        print(f"    {prop}: availability delta applied to {int(hit.sum()):,} {side} rungs", flush=True)
             # INVARIANT (2026-09-26, answers the sweep's T26-11/A0): every row this build writes carries
             # prop = the LABEL (`points_q1` for a Q1 rung, `points` only for a FULL rung), so the upsert
             # key (game_date, player_id, prop, line, side) can never collide across periods - a Q1 5.5
--- a/.github/workflows/nba-p2a-results.yml
+++ b/.github/workflows/nba-p2a-results.yml
@@ -361,6 +361,7 @@
         env:
           DATABASE_URL: ${{ secrets.DATABASE_URL }}
           FE_WRITE: "1"
+          FE_AVAIL_DELTA: "1"
           # ONE FORMULA (go-live 2026-12-16): identical to the back-data replay env
           FE_CMAP_VER: "3"
           FE_SCORE_MODE: pure
```

## 5. Risks

- **Back data must be rebuilt in the same change window** or days will mix formulas. Delta rows exist for 347 dates (2024-10-26 onward). `nba-final-hp-rebuild.yml` and any other rebuild path used needs `FE_AVAIL_DELTA: "1"` (not in the diff; only P3 and P2A are). Then re-score `board_scored` and dependent ROI.
- **Calibration.** `cmap3` is fitted on `board_scored.baseline_hp`, which already includes the delta where it existed, but is applied to the unadjusted baseline; the patch makes training and serving consistent. `roi_coef` is fitted on unadjusted `final_hp` (via `board_roi_v2`) and should be refitted after the rebuild. Fit sources of the prop / bin / tier / player layers were not verified.
- **Downstream.** Board UI, `board_roi`, `final_slips_build.py`, `final_books.py`, live slip engines and whole-number / deep legs read `final_hp` and inherit the change. Patching only `score_board_legs.py` would split the board from the slip engines, so it is not proposed. Slip strategies were certified on unadjusted back data.
- **Silent absence.** If `market_feed.refresh_final_hp` is off, or the market refresh fails or passes its 8-minute limit (soft step, per-prop commits), some or all of the slate stays unadjusted, or mixed. P2B's morning `final_hp` is unadjusted by design.
- **Step order.** The delta step is not soft; moved earlier, its failure now also stops the market refresh (it already stopped scoring).
- `final_hp.baseline_hp` will store the adjusted value; anything treating it as the raw baseline sees a change.
- Existing defects in the delta builder remain (a player dropped from a later report keeps the old status; recomputation on pruned ladders does not reproduce stored values). Rebuilds must use the stored rows, which the patch does.
- Apply between slates, never while P2A / P2B / P3 is running.

## 6. Verification on the next live build

P3 log shows "availability delta applied to N rungs" and the market refresh step succeeds. Then (replace the date):

```sql
with a as (select player_id::text pid, prop, line::float8 ln, side, old_hp::float8 o, new_hp::float8 n
           from nba_score.availability_delta
           where game_date = '2026-12-26' and coalesce(reason,'') not like 'now_out%'
             and abs(new_hp-old_hp) <= 0.15 and abs(new_hp-old_hp) >= 0.002)
select count(*) legs,
       count(*) filter (where abs(f.baseline_hp-a.n) < 6e-4) adjusted,
       count(*) filter (where abs(f.baseline_hp-a.o) < 6e-4) unadjusted
from a join nba_score.final_hp f on f.game_date = '2026-12-26' and f.player_id::text = a.pid
  and f.prop = a.prop and f.line::float8 = a.ln and f.side = a.side;
```

Expected: adjusted = legs, unadjusted = 0 (today on 12-23: 0 and 16,170). Also check board `final_hp` = stored `final_hp` for those legs, and rerun after the next morning's P2A.

## 7. Recommendation

**Apply, together with a back-data rebuild and a re-fit of `roi_coef` (and any layer found to be fitted on `final_hp`).** It is a consistency fix with a small measured gain on affected legs. Do not expect better top-N or slip results from it.

## 8. Not verified

- The claim's exact figures (0.7503 vs 0.7543 on 8,578 legs). Direction agrees: baseline log loss .5935 adjusted vs .5961 unadjusted on live exact legs.
- Fit sources of the prop / bin / tier / player layers.
- Effect on slips or money.
- The patch in execution; rebuild paths other than P3, P2A and `nba-final-hp-rebuild.yml`.
- 12-23 is in the SQL evidence only, not in the graded test.
- The stored-delta replay (unfinished).
