# Data validation report

Run: 2026-12-15T10:11:04.088412+00:00

**24 passed; 0 failed.**

| Status | Check | Evidence |
| --- | --- | --- |
| PASS | Source identity: RAW_recipes.csv | 6e66238e6c8f581d5f2d24f9cd4db80a77dc58cce5d915a6ec860185ce29fbbc |
| PASS | Source identity: interactions.csv | cd88c461e45e53c1b18316d923dcaa654e59eb5c90de34fc5c0331fdb5e4af46 |
| PASS | Original recipes row count | observed=83,782; reference=83,782 |
| PASS | Original interactions row count | observed=731,927; reference=731,927 |
| PASS | Recipe IDs unique and nonmissing | 83,782 recipes |
| PASS | Full-row duplicates: raw_recipes | 0 duplicate rows; no automatic deduplication |
| PASS | Full-row duplicates: raw_interactions | 0 duplicate rows; no automatic deduplication |
| PASS | Required recipe features complete and nonnegative | minutes, n_ingredients, n_steps |
| PASS | Interaction identifiers and dates complete | 731,927 rows inspected |
| PASS | Rating domain | Only integer ratings 0 through 5 or missing permitted |
| PASS | Zero ratings converted, positive ratings preserved | zero ratings=51,832 |
| INFO | Repeated user/recipe pairs | 0 pairs; retained, not assumed duplicates |
| PASS | SQL vs pandas: every recipe | 83,782 rows; numeric tolerance 1e-12; nulls included |
| PASS | SQL vs pandas: all segment metrics | 5 rows; numeric tolerance 1e-12; nulls included |
| PASS | Interaction join reconciles without fanout | 234,428 matched + 497,499 outside recipe subset = 731,927 source rows |
| PASS | Recipe join retains one row per recipe | 83,782 rows |
| PASS | Missing means exactly no valid ratings | 2,609 missing recipe averages |
| PASS | All recipes assigned an original segment | Original pd.cut excludes n_ingredients=0; never silently include it |
| PASS | Every segment boundary, zero, negative and null | [(None, 'Unclassified'), (-1, 'Unclassified'), (0, 'Unclassified'), (1, '0-5'), (5, '0-5'), (6, '6-10'), (10, '6-10'), (11, '11-15'), (15, '11-15'), (16, '16-20'), (20, '16-20'), (21, '20+'), (100, '20+')] |
| PASS | Global KPI means and missingness reconcile | mean=4.625363316968; missing=2,609 (3.114034041%) |
| INFO | Missing-rating breakdown | 1 recipes with no interactions; 2,608 with interactions but no valid star ratings |
| INFO | Preparation-time outliers retained | 1 zero-minute recipes; 588 over 1 day; maximum=1,051,200 minutes |
| PASS | Distribution conserves all recipes | Includes a separate Missing bin |
| PASS | Export round-trip: recipe_metrics | 83,782 rows; numeric tolerance 1e-12; nulls included |
| PASS | Export round-trip: segment_metrics | 5 rows; numeric tolerance 1e-12; nulls included |
| PASS | Export round-trip: dashboard_kpis | 1 rows; numeric tolerance 1e-12; nulls included |
| PASS | Export round-trip: rating_distribution | 6 rows; numeric tolerance 1e-12; nulls included |

Source hashes, dependency versions, and output hashes are in `validation.json`.
Historical statistical results are audited separately in `repository_audit.md`.
