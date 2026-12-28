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
