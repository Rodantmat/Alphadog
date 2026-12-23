# X2 audit: suspect market probability (p_mkt) in nba_research.x2_legs (2026-12-23)

Read-only audit. Nothing else was changed.

## 1. Verdict
**Real.** 1,084 legs carry a p_mkt taken wholly or partly from a different Bovada market. All are 2026-27, game dates 10-20..11-04; 1,081 are rebounds, 3 assists.

## 2. Cause
- ParlayAPI sent Bovada combo markets under the single-stat key (captures up to 11-04): `player_rebounds` also held "Total Points and Rebounds", "Total Rebounds and Assists" and "Total Points, Rebounds and Assists"; `player_assists` held "Total Points and Assists"; `player_points` held "Total Made 3 Points Shots" (no affected x2 leg found). From 11-05 the keys are correct.
- `nba/capture_parlay_props.py` normalize(): line 284 maps by `market_key` only; the text filter at lines 293-300 rejects quarters/halves/team markets but never compares the `market` text with the stat.
- Those rows went to `nba_market.board_snapshots` (16-char event_id = ParlayAPI; 32-char = Odds API). `nba/research_x2_legs_build.py` pull_board (lines 229-233, called at 254) reads both sources, and lines 485-486 keep one row per (date, player, market, line, book, side) after sorting on market_key alone, so a bad price can win over or stand in for the true one.
- Not the cause: player-name matching, alternate-rung mapping, period markets. Other books' market text checked in the payloads matched its key (FanDuel "N+" rows arrive at line 0 and are skipped).
- The same board rows feed the live market term (build_rung_market) for those dates. Not audited here.

## 3. Extent (legs with a wrong p_mkt)
| app | n_books=1 | 2 | 3+ | total | share of 2026-27 priced legs | share of 2026-27 priced rebounds |
|---|---|---|---|---|---|---|
| prizepicks | 366 | 10 | 16 | 392 | 0.24% | 1.6% |
| underdog | 217 | 6 | 16 | 239 | 0.24% | 1.6% |
| sleeper | 198 | 5 | 17 | 220 | 0.21% | 1.4% |
| betr | 191 | 4 | 6 | 201 | 0.23% | 1.6% |
| fliff_sb | 0 | 2 | 16 | 18 | 0.02% | 0.2% |
| fliff | 0 | 2 | 12 | 14 | 0.02% | 0.1% |
| pick6, and all of 2024-25 / 2025-26 | 0 | 0 | 0 | 0 | 0 | 0 |

- Inside 10-20..11-04, single-book priced rebounds: Underdog 8.8%, PrizePicks 10.6%, Betr 15.5%, Sleeper 16% wrong.
- Mean error where a true Bovada price exists: about 0.26 (one book), 0.16-0.21 (diluted in multi-book legs).
- Multi-book check, all seasons (3+ books, one book more than 0.20 from the others): DK/FD/MGM/Pinnacle/Novig/ProphetX 0 legs; Bovada 48 in 10-20..11-04 (all 48 are caught by the flag), 4 in 2025-26 (not investigated), 0 elsewhere.
- The form test (z = (line - mean10)/sd10 >= 2 on the priced side with p >= 0.40) is NOT a defect detector: it also fires on legitimate main lines after role changes (Underdog 2024-25: 309 of 318 far-z one-book legs). Single-book 10-20..12-22 hits by app/book/month are mostly Bovada October (PrizePicks 88, Sleeper 29, Underdog 8, Betr 2), falling later; it misses most bad legs (z often below 2).

## 4. Twenty traced examples (Underdog rebounds Over, priced by Bovada only)
p = x2 p_mkt, m10 = 10-game mean, right side = raw Bovada item matched (stored in board_snapshots as player_rebounds).

| leg | matched market and price |
|---|---|
| 10-25 Sabonis O19.5 p.616 m10 11.8 | R+A 19.5 -190/+145 |
| 10-30 Antetokounmpo O16.5 p.583 m10 9.6 | R+A 16.5 -165/+125 |
| 10-23 Drummond O11.5 p.575 m10 4.8 | PTS+REB 11.5 -160/+120 |
| 10-23 M.Robinson O11.5 p.592 m10 5.4 | PTS+REB 11.5 -170/+130 |
| 10-30 Dybantsa O7.5 p.408 m10 2.0 | R+A 7.5 +130/-170 |
| 10-30 B.Miller O9.5 p.446 m10 4.5 | R+A 9.5 +110/-145 |
| 11-02 D.Daniels O9.5 p.660 m10 4.6 | R+A 9.5 -240/+175 |
| 10-30 Adebayo O12.5 p.575 m10 8.2 | R+A 12.5 -160/+120 |
| 10-23 Towns O15.5 p.490 m10 11.3 | R+A 15.5 -110/-120 |
| 10-30 K.George O7.5 p.575 m10 3.4 | R+A 7.5 -160/+120 |
| 10-31 D.Daniels O9.5 p.640 m10 5.5 | R+A 9.5 -215/+160 |
| 10-30 J.Richardson O4.5 p.609 m10 0.8 | R+A 4.5 -185/+140 |
| 10-30 Hart O12.5 p.425 m10 8.8 | R+A 12.5 +120/-160 |
| 11-02 J.Brown O9.5 p.616 m10 5.9 | R+A 9.5 -190/+145 |
| 10-31 Kuminga O7.5 p.520 m10 4.0 | R+A 7.5 -125/-105 |
| 10-23 Markkanen O9.5 p.459 m10 6.1 | R+A 9.5 +105/-135 |
| 10-31 Coward O9.5 p.459 m10 6.1 | R+A 9.5 +105/-135 |
| 11-02 Gobert O13.5 p.417 m10 10.2 | R+A 13.5 +125/-165 |
| 11-02 Adebayo O11.5 p.575 m10 8.2 | R+A 11.5 -160/+120 |
| 10-30 Towns O15.5 p.480 m10 12.2 | R+A 15.5 -105/-125 |

## 5. Impact (bad legs removed and re-ranked; only 10-20..11-20 can change)
### (a) Flat ROI %, rank = p_mkt x per-leg decimal, 2026-27 to Nov 8 (26A); bad = bad legs in the base selection
| app | top10 before -> after (bad of n) | top20 before -> after (bad of n) |
|---|---|---|
| prizepicks | -13.5 -> -10.1 (11/190) | -5.3 -> -4.3 (11/380) |
| underdog | +3.9 -> +5.3 (18/190) | -4.1 -> -0.5 (18/380) |
| sleeper | **-36.2 -> -7.1 (122/190)** | **-37.1 -> -8.4 (179/380)** |
| betr (1.843 assumed) | +0.8 -> +2.3 (2/120) | -3.0 -> -1.5 (3/240) |
| fliff | -0.3 -> +3.3 (4/130) | -10.5 -> -7.5 (5/260) |
| fliff_sb | -4.5 -> -2.3 (5/190) | -9.0 -> -7.3 (6/380) |

Periods 2425, 2526 and 26B: unchanged (no bad leg).

Sleeper edge (p_mkt - 1/mult), stress-test windows:
| window, top K | hit / break-even / ROI before | after |
|---|---|---|
| SEL top16 | 31.7 / 40.1 / -30.2 | 46.1 / 50.2 / -9.3 |
| SEL top6 | 27.7 / 34.7 / -34.6 | 44.4 / 49.9 / -15.1 |
| TEST top16 / top6 | 52.6 / 52.5 / -0.5 and 57.9 / 52.0 / +9.1 | same |

Model blend (x2_model_legs, 26A), top10 / top20 ROI %: PrizePicks -2.2/-2.7 -> -0.5/-0.3; Underdog -34.3/-22.7 -> -37.9/-24.5; Sleeper -41.2/-38.8 -> -30.9/-29.4; Fliff and Betr unchanged. Removal only; the model was not refit.

### (b) Underdog regular-line Unders, top 16 by edge
| period | n | before | after |
|---|---|---|---|
| 2425 | 3300 | 54.27 | 54.27 |
| 2526 | 3256 | 55.07 | 55.07 |
| 26A | 282 | 59.57 | 59.57 |
| 26B | 483 | 55.69 | 55.69 |

No bad leg enters this selection.

### Do earlier conclusions change?
- Underdog Unders +1.4 points over break-even on regular lines: **no change**.
- Model top-10 near break-even: **no change** for PrizePicks, Betr, Fliff; Underdog 26A stays negative (long-shot problem, separate); Sleeper stays far below break-even.
- Rank / trailing bands at luck level: bands were **not recomputed**. PrizePicks/Underdog pooled bands have 16 affected days out of roughly 500, so a change is unlikely. Sleeper (and other 2026-27-only) bands ranked on p_mkt or edge for 26A/SEL **should be rerun**.
- "Sleeper edge not supported": verdict holds, but its SEL numbers (-8.4 points excess) were half artifact (-4.1 after), and the Sleeper edge rules frozen on SEL were chosen on contaminated rows. Sleeper hr20 results do not use p_mkt.

## 6. Exclusion predicate and rebuild
**Yes, rebuild p_mkt / n_books / p_bov** for 2026-10-20..11-04. In pull_board for the sportsbook pull add:
```sql
AND NOT (bookmaker='bovada' AND length(event_id)=16 AND game_date<='2026-11-04'
         AND market_key ~ '^player_(points|rebounds|assists)')
```
The Odds API rows remain; legs with no true source become unpriced. Fix capture_parlay_props.py to require the market text to match the key. (Separate, minor: after 11-05 ParlayAPI combo keys such as player_pts_rebs / player_rebs_asts are not in the code's default market_map, so those combos are dropped; any config override was not checked.)

Until rebuilt, **simple predicate** (over-excludes about 22,800 legs to remove 1,081; misses the 3 assists legs):
```sql
(p_bov IS NOT NULL AND prop='rebounds' AND game_date BETWEEN '2026-10-20' AND '2026-11-04')
```
**Precise predicate** (the 1,084 legs):
```sql
with bad as materialized (
 select distinct c.capture_date gd,
  regexp_replace(regexp_replace(translate(lower(regexp_replace(it->>'player','\s*\([A-Za-z]{2,4}\)\s*$','')),
    'àáâãäåçćčèéêëēėęìíîïīįñńņòóôõöōőøùúûüūůűýÿšśşžźżđģķļņŗţ','aaaaaaccceeeeeeeiiiiiinnnoooooooouuuuuuuyysssszzzdgklnrt'),
    '\m(jr|sr|ii|iii|iv|v)\M','','g'),'[^a-z]','','g') nk,
  split_part(it->>'market_key','_',2) prop, (it->>'line')::numeric::real line
 from nba_market.parlay_props_captures c,
      jsonb_array_elements(case when jsonb_typeof(c.payload)='array' then c.payload else '[]'::jsonb end) it
 where c.capture_date between '2026-10-19' and '2026-11-04' and c.label='window'
   and it->>'bookmaker'='bovada' and it->>'line' is not null
   and ((it->>'market_key' ~ '^player_rebounds(_alternate)?$' and it->>'market' !~* '^(total rebounds($| - )|rebounds milestones)')
     or (it->>'market_key' ~ '^player_assists(_alternate)?$' and it->>'market' !~* '^(total assists($| - )|assists milestones)'))),
oa as materialized (   -- clean Bovada devig from the Odds API rows (32-char event_id)
 select gd,nk,prop,line, avg(o/(o+u)) p from (
  select game_date gd,
   regexp_replace(regexp_replace(translate(lower(player),
    'àáâãäåçćčèéêëēėęìíîïīįñńņòóôõöōőøùúûüūůűýÿšśşžźżđģķļņŗţ','aaaaaaccceeeeeeeiiiiiinnnoooooooouuuuuuuyysssszzzdgklnrt'),
    '\m(jr|sr|ii|iii|iv|v)\M','','g'),'[^a-z]','','g') nk,
   split_part(market_key,'_',2) prop, line::real line, event_id,
   max(case when price>0 then 100.0/(price+100) else -price/(-price+100.0) end) filter (where side ilike 'o%') o,
   max(case when price>0 then 100.0/(price+100) else -price/(-price+100.0) end) filter (where side ilike 'u%') u
  from nba_market.board_snapshots
  where game_date between '2026-10-20' and '2026-11-04' and snapshot_label='window' and bookmaker='bovada'
    and length(event_id)=32 and market_key ~ '^player_(rebounds|assists)(_alternate)?$'
  group by 1,2,3,4,5) t
 where o is not null and u is not null group by 1,2,3,4),
x2_bad as (
 select l.game_date, l.app, l.name_key, l.prop, l.line, l.side
 from nba_research.x2_legs l
 join bad b on b.gd=l.game_date and b.nk=l.name_key and b.prop=l.prop and b.line=l.line
 left join oa on oa.gd=l.game_date and oa.nk=l.name_key and oa.prop=l.prop and oa.line=l.line
 where l.game_date between '2026-10-20' and '2026-11-04' and l.p_bov is not null
   and (oa.p is null or abs(l.p_bov - case when l.side='O' then oa.p else 1-oa.p end) > 0.005))
-- use: ... from nba_research.x2_legs l where not exists (select 1 from x2_bad k
--   where (k.game_date,k.app,k.name_key,k.prop,k.line,k.side)=(l.game_date,l.app,l.name_key,l.prop,l.line,l.side))
```
Limits: the flag reads the last stored payload per date (an earlier forced re-capture would not be seen); ties in the ranking here are broken by md5, so base figures differ by small amounts from other reports.
