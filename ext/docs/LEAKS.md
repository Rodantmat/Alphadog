# Leak classes: data we hold or could read that does not reach the app
Checked daily by ext/leak_audit.py (table cpdb.leak_audit). Every class found gets: cause, fix, guard. Never fix one product only.

| # | Class (found 2026-12-27/28) | Cause | Fix | Guard |
|---|---|---|---|---|
| 1 | Table held but the app cannot score it, never mined again | "nutrition present" = done | one rule cpdb.nut_missing / nut_rules.py in every collector | audit C1 fails on any script with its own rule |
| 2 | "No es fuente significativa de ..." rows left empty | parser | filled as declared zero (Res. 810 art. 10.7) | nutrition.completed records it |
| 3 | Every food ingredient list rejected by the second reader (7 kept of 5,256) | Python 3.14 workers start without the parent's word list | ob.pool() hands state over | worker refuses to start without it; reader_probe.py known answers; audit Y1/Y2 |
| 4 | Foods filed as "other" (tables never read) | product row lost its category | flags_job takes the stores' category; food_by_name | every move logged in cpdb.domain_moves |
| 5 | Another product's data shown (store-internal codes reused) | code collision with foreign barcodes | identity_guard.py hides, backs up, locks (cpdb.data_block) | daily |
| 6 | Per-portion numbers stored as per 100 g | column mix-up | exact portion factor between sizes -> suspect | daily |
| 7 | Single-ingredient foods rejected | gate wants a comma list | single_ingredient.py | daily |
| 8 | Failed downloads counted as read (~50k) | no retry | 3 tries, 2 days apart | audit L6 |
| 9 | Rejected reads threw their text away | not stored | v6.ing_rejected / v6.nut_read kept | re-score without new downloads |
| 10 | Scanned products waited in the general queue | no priority | scan_rescue.py every 3 h | audit L10 |

Rejected idea: copying data between pack sizes. Measured: sizes of the "same" product agree only about 50% of the time.
Biggest open gap: L8, food with no table whose stores only publish front pictures (29,120). Needs new photo sources, not better reading.

## 2026-12-28: raw data that was held and thrown away
| Class | What happened | Fix | Measured |
|---|---|---|---|
| L12 table parser | The words were read, the values dropped: only one table layout was understood. 21-label bench, the 11 with photos: 31 of 77 values | `nutri_parse2.py`: every nutrient name takes its numbers; unit read as 9, lost points, % daily value, both columns and the energy sum decide the meaning; sideways and upside-down photos; running text; old portion labels | 72 of 77 right, 5 absent, 0 wrong |
| L13 readings judged one by one | Klim read correctly five times and refused five times | `consensus_job.py`: all readings of a product together; one photo = one vote | 380 products filled; 95-98 % agreement per nutrient on 270 known tables |
| L14 store ingredient fields | Carulla "Componentes" refused for a missing full stop or a short list | field rules in `listing_ingredients_job.py` | 1,251 lists |
| L15 raw rows not kept | Only parsed values were stored, so a better parser needed the photo again | second reader stores every printed row in `v6.lines` | from now on |
| L16 maker pages | Coca-Cola Colombia publishes every table as text | `maker_cocacola.py`, weekly | 127 tables, 119 lists |
Zooming into the table was tested and did not help (same misses): not used.
