# X2 DEFECT7 R1 - two data defects: definition, reach, patch (2026-12-26)

Script: `nba/research_x2_defect7.py` (run 51927469237, commit 65b73414). Aggregates: `nba_research.x2_defect7_out`. Nothing else was written. The patch is prepared, not applied.

## Verdict
- **No election candidate selected a defect leg.** Under the defect definitions below, every candidate and combined set is identical before and after, in every season. No earlier headline number of these candidates changes.
- The defects matter to builders that use final score f2.1 on both sides (the correlation study, which already filters them).
- No stored 2026-12-25 forward pick used a defect leg.
- Production does not have the sentinel defect in its scored tables or builder pool.

## Defect 1: line -1 `double_double`
| app | rows | days | dates | legs/day |
|---|---|---|---|---|
| Underdog | 1,008 | 258 | 2024-11-04 to 2026-05-09 | 3.9 |
| Betr | 530 | 131 | 2025-11-23 to 2026-05-13 | 4.0 |

- Recognisable at capture by `line < 0`. Only `double_double`. No `line = 0` anywhere. The same rows are in `x2_legs` and `x2_settle_legs`; settlement (yes/no graded at 0.5) and `p_mkt` (about .50) are right. The score is wrong.
- Mean f2.1 p_win against hit rate: UD 24-25 Over .61 vs .47, Under .39 vs .53; UD 25-26 Over .63 vs .49, Under .37 vs .52; Betr 25-26 Over .65 vs .46, Under .35 vs .55. Unders are understated as much as Overs are overstated.
- Not present in `x2_daily_final`, `x2_daily_final2`, `x2_strict_price`, `x2_fwd_picks`, `x2_port2_legs`, `x2_fs_picks`. Baseline v2.2 rows carry no line.
- 2026-27 DFS double/triple-double legs are stored at 0.5 (correct). Sibling defect: their `p_mkt` is NULL, because sportsbooks post yes/no at -1, which does not match 0.5. That is a lost market anchor, not a wrong one, and the patch does not address it.

## Defect 2: discounted PrizePicks lines stored as regular
Rule (PrizePicks regular non-alt rows, capture-time fields only), any of: P(Over) from `p_mkt` >= .62; line at least 3 below the median of the other apps' regular lines; a second PrizePicks line for the same player-prop-day (spread >= 1.5) that is further from that median and more than 1.0 off.

| season | Over legs | Over hit | Over mean p_mkt | Over days | Under legs |
|---|---|---|---|---|---|
| 2024-25 | 40 | .775 | .686 | 30 | 2 |
| 2025-26 | 57 | .821 | .741 | 47 | 9 |
| 2026-27 | 7 | .714 | .528 | 7 | 2 |

- About 0.2-0.3 legs per board day in the Odds API history. The 2026-27 hits come from the gap rule alone with `p_mkt` near .53, so they may be capture-time differences rather than promos.
- 2026-27 rows with `special = 4` on a regular line (40) are the real line of a player who also has a flash sale (p_mkt .47-.53). They are not discounted and are left as they are.
- `x2_daily_final` / `final2` (12-23 to 12-25) have no `special = 4` row.
- Other siblings looked for: no other sentinel prop; no other 0.5-line anomaly besides yes/no markets priced by app multipliers; multi-line player-prop-days (spread >= 1.5) also exist on Pick6 (326 in 25-26), Underdog (66) and Betr (24) in 26-27, not treated as defects.

## Forward tracker (`x2_fwd_picks`), 2026-12-25
No line < 0 and no `special = 4`. Rows matched by the screening query are ordinary: 0.5 Under lines (Fliff blocks/steals/stocks, PrizePicks blocks), one 0.5 adjusted PrizePicks line (mikalbridges fta), and Underdog Jokic fantasy_points U 56.25 (other apps 54.5; fantasy scoring differs by app). Nothing was changed.

## Reach on the candidates
Method: same leg pools, slip builder, official settlement, stakes and metrics as X2_RISK7_R1. The pool ranking was re-run with defect legs removed before one-leg-per-player and ranking, so pools refill. Verification: the re-run without a filter returns the stored top 10 exactly (PrizePicks 4,820/4,820, Underdog 4,838/4,838, Betr 4,600/4,600). Fliff and Sleeper are price-aware pools with no sentinel line; the PrizePicks rule does not apply, so they are unchanged by construction.

Variants: fix (the definitions above) and broad (upper bound: also drops every PrizePicks/Underdog/Betr regular line 1.5 or more from the other apps' median, which is not a defect claim). 18 candidates x 2 filters. 2026-27 has been read many times and is not a fresh test.

Pooled over available seasons; rows with "-" for 24-25 and 25-26 are 2026-27 only (Betr starts 25-26). Drawdown, runs and droughts are over slip groupings; droughts are in days without a winning slip.

| candidate | slips/day | ROI % before = after [95%] | 24-25 | 25-26 | 26-27 | max DD $ | losing run | drought | losing days % | defect legs selected | ROI % broad filter |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD 2-pick, no prediction legs, once | 4.6 | +6.5 [1.2, 12.2] | +0.5 | +10.6 | +12.0 | 102 | 10 | 21 | 53 | 0 of 3998 | +6.7 |
| UD 2-pick, no prediction legs, twice | 8.9 | +6.4 [1.1, 12.2] | +0.5 | +10.2 | +12.7 | 171 | 10 | 21 | 48 | 0 of 7674 | +6.7 |
| UD 2-pick, as drafted (with prediction legs) | 4.6 | +6.0 [0.6, 11.6] | +0.5 | +10.6 | +8.7 | 102 | 10 | 21 | 53 | 0 of 3988 | +6.2 |
| Fliff 2-pick Max | 4.7 | +33.6 [10.5, 56.4] | - | - | +33.6 | 129 | 3 | 2 | 40 | 0 of 436 | +33.6 |
| Sleeper 2-pick Max | 4.6 | +10.0 [-5.2, 25.5] | - | - | +10.0 | 88 | 5 | 2 | 48 | 0 of 478 | +10.0 |
| PP 4F half refilled | 1.7 | -0.3 [-10.8, 10.8] | -12.2 | +6.7 | +14.3 | 244 | 12 | 39 | 66 | 0 of 2232 | +0.0 |
| PP 5F half refilled | 1.1 | +7.1 [-10.5, 26.3] | -1.7 | +12.1 | +18.6 | 158 | 13 | 60 | 70 | 0 of 1445 | +7.3 |
| PP 4F half not refilled | 1.1 | +6.6 [-9.0, 22.9] | -4.4 | +8.9 | +25.1 | 102 | 7 | 43 | 56 | 0 of 1048 | +5.5 |
| PP 5F half not refilled (draft mix) | 1.0 | +35.2 [-3.4, 73.8] | +43.9 | +22.7 | +64.4 | 59 | 9 | 69 | 67 | 0 of 585 | +33.2 |
| PP 4F whole allowed | 1.6 | +5.9 [-5.0, 16.9] | -3.6 | +8.2 | +28.4 | 163 | 10 | 41 | 62 | 0 of 2148 | +5.7 |
| PP 5F whole allowed | 1.1 | +8.9 [-7.6, 26.9] | -2.4 | +18.1 | +16.2 | 127 | 10 | 60 | 66 | 0 of 1385 | +8.4 |
| Betr 4F reduced | 1.6 | -6.6 [-18.5, 6.6] | - | -6.0 | -8.3 | 64 | 9 | 38 | 61 | 0 of 1008 | -5.0 |
| Betr 4F standard | 1.6 | +4.3 [-9.0, 18.8] | - | +5.0 | +2.2 | 45 | 9 | 38 | 60 | 0 of 1008 | +6.0 |
| Betr 3 Perfect reduced | 2.6 | -6.5 [-17.2, 5.1] | - | -5.4 | -9.6 | 116 | 10 | 34 | 64 | 0 of 1419 | -5.5 |
| Betr 3 Perfect standard | 2.6 | +1.9 [-9.8, 14.6] | - | +3.1 | -1.5 | 88 | 7 | 34 | 56 | 0 of 1419 | +3.0 |
| C PP+UD+BE legs x3 (13.7) | 13.7 | +5.5 [-0.5, 11.9] | +1.9 | +6.4 | +12.4 | 329 | 10 | 21 | 54 | 0 of 13718 | +5.8 |
| E +Fliff+Sleeper (18.3) | 18.3 | +21.3 [6.5, 35.4] | - | - | +21.3 | 189 | 4 | 1 | 41 | 0 of 2483 | +21.8 |
| F +Fliff+Sleeper (22.9) | 22.9 | +19.6 [4.8, 34.2] | - | - | +19.6 | 242 | 5 | 1 | 41 | 0 of 3070 | +20.6 |

- "defect legs selected" counts legs in one slip grouping. Zero everywhere.
- Broad filter: at most +2.7 points on 13.7 in 26-27 (+12.4 to +15.1) and +1.0 on 22.9 (+19.6 to +20.6); pooled 13.7 +5.5 to +5.8. The largest single moves are Betr 4-Flex in 26-27 (reduced -8.3 to -2.2, standard +2.2 to +9.0), with intervals on the difference that include zero. PrizePicks 5F not refilled pooled falls +35.2 to +33.2. These are sensitivities, not corrections.
- Published figures reproduced: 13.7 +5.5 / $329, 18.3 +21.3 / $189, 22.9 +19.6 / $242, Underdog 2-pick +6.0 (with prediction legs) and +6.5 (without), Fliff +33.7, Sleeper +10.0.
- mult7 candidates: the Underdog alt-Under rule can meet only one sentinel leg in history (2025-01-07, higher-payout Under at -1, value -0.46, below the +0.03 threshold). Its Over twin scores +0.53 but no elected rule is on that side. Fliff favourite Unders have no sentinel line. Both unchanged.
- Random-leg controls were not re-run (their rows are in X2_RISK7_R1).

Spot check, 3 slips against `x2_legs` + `x2_settle_legs`: all 10 legs match on line, side and status, legs in different games. UD 2025-11-24 2-pick W,W net +$5.00; PrizePicks 2025-11-23 4-Flex 2 of 4 net -$5.00; Betr 2026-03-06 4-Flex 3 of 4 net +$0.50.

## Production (read-only, 2026-10-20 to 12-25)
- `nba_score.board_scored`, `board_roi` (builder pool), `final_hp`, `final_hp_derived`: no row with line <= 0; double-doubles are all at 0.5. `legs_graded`, `legs_graded_live`: none. `final_slips`: no double-double, negative-line or promo leg matched.
- `score_board_legs.py` drops `double_double` with line < 0. `nba_market.board_snapshots` holds such rows from sportsbooks only (DraftKings 6,068, FanDuel 5,722, Caesars 5,336, Fanatics 4,645, BetMGM 3,953, Bovada 390), so those sportsbook double-double quotes are not used in scoring.
- Promo: `archive_live_boards.py` files PrizePicks flash lines under `prizepicks_promo` (52 snapshot rows, 20 distinct keys, none also stored as a standard row at the same line). `board_scored` has 18 `prizepicks_promo` rows; none reach `board_roi`.
- To watch: 29 `board_roi` PrizePicks regular rows sit 3 or more below the Underdog/Sleeper/Fliff median (20 Over, 9 Under), about 0.05%. Examples: 2026-12-01 player 1642878 points 5.5 vs 9.5 and PRA 10.5 vs 17.5; 2026-11-25 player 1626157 points 20.5 vs 23.5. They look like capture-time differences, not promos.

## Patch (not applied)
Patched copies: `/home/claude/r7/defect7/patched/`. Diff: `/home/claude/r7/defect7/defect7.patch`. Checked: all three compile and the diff applies to the versions read (x2_final2 95f15b05, x2_daily_final c9981dbc, x2_legs_daily 20296c78). **Not executed against data.**

What it does: (a) line <= 0 gets no probability and no score, `play_ok` false, and leaves future monthly training; (b) discounted PrizePicks rows get `special = 6`, so `play_ok` is false. It changes no line, price or probability. The flag is set on whatever date the legs job's play step runs for, so a grade or backfill run of a past date flags that date too.

Before applying:
- Anything that excludes by `special IN (1,2,4)` (for example the `clean` variant in research_x2_risk7) does not exclude 6. `special = 0` tests do.
- Whether the forward tracker reads `special` was not checked.
- (b) also flags a second line or a 3-point gap that may be a late line move; the cost is losing a playable leg.
- Stored f2.1 history and already-fitted monthly parameters still include the sentinel rows. The X2_FINAL2 evaluation figures were not recomputed.

```diff
--- a/nba/x2_final2.py
+++ b/nba/x2_final2.py
@@ -227,7 +227,10 @@
     pair = us & np.isfinite(a.qo.values) & np.isfinite(a.qu.values); me = np.where(o, a.qo.values, a.qu.values); out["xp"] = np.where(pair, logit(np.where(pair, me / np.where(pair, a.qo.values + a.qu.values, 1.), .5)), 0.); out["pair"] = pair.astype(float)
     out["xu"] = np.where(us & ~pair, logit(np.nan_to_num(qq, nan=.5)), 0.); out["unp"] = (us & ~pair).astype(float)
     be = F.breakevens(pd.DataFrame({"app": app, "ltype": lt, "mult": m, "mult_model": L.mult_model.values.astype(float)})); sb = app == "fliff_sb"; be = np.where(sb & np.isfinite(m) & (m > 0), 1 / np.where(sb & (m > 0), m, 1.), be); out["be"] = np.where((app == "pick6") & (lt == "regular"), BE0["pick6"], be)
-    out["ltype"] = lt; return out
+    out["ltype"] = lt
+    bad = line <= 0                                     # sentinel line (yes/no markets stored as -1): not a line, the leg is unscoreable (X2_DEFECT7_R1)
+    out.loc[bad, ["ok", "ok_latest"]] = False; out.loc[bad, ["p_base", "p_corr", "p_tie"]] = np.nan
+    return out
 
 # ------------------------------------------------------------------ model: ridge logistic anchored on the market
 COLS = ["one", "zm", "zd", "xp", "pair", "xu", "unp", "z", "cg"]
--- a/nba/x2_daily_final.py
+++ b/nba/x2_daily_final.py
@@ -399,6 +399,10 @@
     pm, ps = strict_price(c, D, L, first)
     hist = score_frame(L, B, P, av_by_rank, rank)
     S = score_frame(L.assign(p_mkt=pm, n_books=np.where(np.isfinite(pm), L.n_books, np.nan)), B, P, av_by_rank, rank)
+    bad = L.line.values.astype(float) <= 0               # sentinel line (yes/no stored as -1): row kept, no probability and no score (X2_DEFECT7_R1)
+    for z in (S, hist):
+        for k in ("hp", "score", "p_core", "p_adj"):
+            if k in z: z[k] = np.where(bad, np.nan, z[k])
     now2 = pd.Timestamp.now(tz="UTC")
     if live: keep = (tip > now2).values
     with c.transaction(), c.cursor() as cur:
@@ -446,7 +450,7 @@
             with c.transaction():
                 c.execute(f"""UPDATE {R}{t} f SET side_status=l.side_status, special=l.special, prediction_market=l.prediction_market, evidence_ts=l.evidence_ts,
                     play_ok = CASE WHEN l.side_status IS NULL THEN NULL ELSE l.side_status=1 AND l.special=0 AND NOT coalesce(l.prediction_market, false)
-                                   AND NOT l.is_alt AND coalesce(f.snapshot_ts < f.tip_utc, false) END, play_rank = NULL
+                                   AND NOT l.is_alt AND l.line > 0 AND coalesce(f.snapshot_ts < f.tip_utc, false) END, play_rank = NULL
                     FROM {F.LEGS} l WHERE f.game_date=%s AND l.game_date=%s AND l.app=f.app AND l.name_key=f.name_key AND l.prop=f.prop AND l.line=f.line
                     AND l.side=f.side::text AND l.playable AND l.line_type<>'promo'""", (D, D))
                 c.execute(f"""UPDATE {R}{t} f SET play_rank = r.rn FROM (SELECT ctid AS id, least(row_number() OVER (PARTITION BY app, side ORDER BY score DESC, name_key, prop, line), 32767) AS rn
--- a/nba/x2_legs_daily.py
+++ b/nba/x2_legs_daily.py
@@ -181,7 +181,7 @@
 
 # ---------------------------------------------------------------- playability columns (nba/research/X2_PLAY_R1.md)
 # side_status 1 open (stated by the app), 2 unknown (field absent / not in the board file / not audited), 3 closed or not offered
-# special     0 none, 1 goblin, 2 demon, 3 adjusted_odds, 4 flash/promo, 5 boost/discount/Betr tier
+# special     0 none, 1 goblin, 2 demon, 3 adjusted_odds, 4 flash/promo, 5 boost/discount/Betr tier, 6 discounted line stored as regular
 PLAY_COLS = ["side_status", "special", "prediction_market", "evidence_ts"]
 RAW_APPS = ("prizepicks", "underdog", "betr", "sleeper")
 _PLAY = {"mod": None, "since": None, "caps": {}}
@@ -418,12 +418,38 @@
     return {"rows": n, "updated": updated, "left_unfilled": n - len(rows), "open_unknown_closed": {a: v[1:] for a, v in summ.items()}}
 
 
+# A PrizePicks "regular" row that is really a discounted line (nba/research/X2_DEFECT7_R1.md). Capture-time fields only: line, p_mkt, the other
+# lines of the same slate. special = 6, so play_ok is false downstream. A flag only: no line, price or probability is changed.
+DISCOUNT_SQL = """
+WITH cons AS (SELECT name_key, prop, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) AS c FROM nba_research.x2_legs
+              WHERE game_date=%(d)s AND app NOT IN ('prizepicks','pick6') AND line_type='regular' AND is_alt IS NOT TRUE
+                AND playable IS NOT FALSE AND coalesce(special,0)=0 AND line>0 GROUP BY 1,2),
+pp AS (SELECT name_key, prop, line, max(CASE WHEN side='O' THEN p_mkt ELSE 1-p_mkt END) AS po FROM nba_research.x2_legs
+       WHERE game_date=%(d)s AND app='prizepicks' AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE GROUP BY 1,2,3),
+r AS (SELECT pp.*, cons.c, max(line) OVER w - min(line) OVER w AS spread, min(abs(line - cons.c)) OVER w AS best
+      FROM pp LEFT JOIN cons USING (name_key, prop) WINDOW w AS (PARTITION BY pp.name_key, pp.prop)),
+bad AS (SELECT name_key, prop, line FROM r WHERE po >= 0.62 OR line - c <= -3
+        OR (spread >= 1.5 AND abs(line - c) > best + 1e-9 AND abs(line - c) > 1.0))
+UPDATE nba_research.x2_legs t SET special=6 FROM bad
+WHERE t.game_date=%(d)s AND t.app='prizepicks' AND t.line_type='regular' AND t.is_alt IS NOT TRUE AND t.special=0
+  AND t.name_key=bad.name_key AND t.prop=bad.prop AND t.line=bad.line"""
+
+
+def mark_discounted(conn, d):
+    """run on every play step: apps inserted later add consensus lines. Returns rows newly flagged."""
+    ensure_play_cols(conn)
+    with conn.cursor() as cur:
+        cur.execute(DISCOUNT_SQL, {"d": d})
+        return cur.rowcount
+
+
 def play_step(conn, d, final=False, vacuum=False):
     """never breaks the legs job"""
     t0 = datetime.now(timezone.utc)
     try:
         info = fill_play(conn, d, final)
-        if info["rows"]:
+        info["discounted_flagged"] = mark_discounted(conn, d)
+        if info["rows"] or info["discounted_flagged"]:
             runlog(conn, d, "playcols", "ok", t0, n=info.get("updated", 0), detail=info)
             if vacuum:
                 conn.execute("VACUUM nba_research.x2_legs")
```

## One-off SQL to mark history
```sql
-- one-off, additive, no deletes; NOT executed. 1 = sentinel line, 2 = discounted line stored as regular
ALTER TABLE nba_research.x2_legs ADD COLUMN IF NOT EXISTS defect smallint;
ALTER TABLE nba_research.x2_final2_scores ADD COLUMN IF NOT EXISTS defect smallint;
UPDATE nba_research.x2_legs SET defect=1 WHERE line<=0 AND defect IS NULL AND game_date<'2026-12-25';
UPDATE nba_research.x2_final2_scores SET defect=1 WHERE line<=0 AND defect IS NULL AND game_date<'2026-12-25';
WITH cons AS (SELECT game_date, name_key, prop, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) AS c FROM nba_research.x2_legs
   WHERE app NOT IN ('prizepicks','pick6') AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE AND coalesce(special,0)=0 AND line>0 GROUP BY 1,2,3),
pp AS (SELECT game_date, name_key, prop, line, max(CASE WHEN side='O' THEN p_mkt ELSE 1-p_mkt END) AS po FROM nba_research.x2_legs
   WHERE app='prizepicks' AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE GROUP BY 1,2,3,4),
r AS (SELECT pp.*, cons.c, max(line) OVER w - min(line) OVER w AS spread, min(abs(line-cons.c)) OVER w AS best
   FROM pp LEFT JOIN cons USING (game_date, name_key, prop) WINDOW w AS (PARTITION BY pp.game_date, pp.name_key, pp.prop)),
bad AS (SELECT game_date, name_key, prop, line FROM r WHERE po>=0.62 OR line-c<=-3 OR (spread>=1.5 AND abs(line-c)>best+1e-9 AND abs(line-c)>1.0))
UPDATE nba_research.x2_legs t SET defect=2 FROM bad WHERE t.game_date=bad.game_date AND t.name_key=bad.name_key AND t.prop=bad.prop AND t.line=bad.line
  AND t.app='prizepicks' AND t.line_type='regular' AND t.is_alt IS NOT TRUE AND t.defect IS NULL AND t.game_date<'2026-12-25';
```
Readers of history then filter `defect IS NULL` (or `line > 0` on `x2_final2_v`, which does not expose the new column).
