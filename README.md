# Recipe Ratings Analysis — SQL and dashboard extension

**Does recipe complexity meaningfully influence user ratings?**

Original analysis by **Harshini Kanakala and Jiya Sreejesh**, preserved in
[index.md](index.md), the [published report](https://harshini118.github.io/dsc80-recipe-analysis/),
and all five interactive Plotly files in [assets/](assets/).
This fork originates from [Jiya's repository](https://github.com/jiyasreejesh/dsc80-recipe-analysis).

This extension adds a reproducible DuckDB/SQL workflow, independent pandas reconciliation,
Tableau-ready exports, automated tests, and an interview guide. The business question is
whether recipe complexity is useful for understanding satisfaction or prioritizing recipe
content. Ratings alone do not measure engagement, conversion, or business value.

**Tableau status:** datasets and exact construction instructions are complete. A functional
native Tableau workbook, published dashboard, and dashboard screenshots have **not** been
created. Do not describe this work as a completed Tableau dashboard.

## Verified results

Computed from the official course CSVs on December 3, 2026; see
[generated findings](reports/findings.md), [validation](reports/validation.md), and
[statistical results](reports/statistical_results.json).

| Metric | Verified value |
| --- | ---: |
| Recipes / unique recipe IDs | 83,782 |
| Interactions in the complete source file | 731,927 |
| Interactions matching supplied recipes | 234,428 |
| Interactions outside the recipe subset | 497,499 |
| Mean of nonmissing recipe averages | 4.625363317 |
| Matched interaction-weighted mean rating | 4.679866723 |
| Recipes with missing average ratings | 2,609 / 3.114034% |
| Maximum minus minimum segment mean | 0.085524272 points |

| Original ingredient label | Total recipes | Rated recipes | Missing | Mean of recipe averages |
| --- | ---: | ---: | ---: | ---: |
| 0-5 | 14,164 | 13,719 | 445 | 4.648165911 |
| 6-10 | 41,623 | 40,373 | 1,250 | 4.616680319 |
| 11-15 | 22,810 | 22,103 | 707 | 4.622962223 |
| 16-20 | 4,502 | 4,333 | 169 | 4.634880667 |
| 20+ | 683 | 645 | 38 | 4.702204591 |

These labels preserve the original `pd.cut` boundaries: `(0,5]`, `(5,10]`,
`(10,15]`, `(15,20]`, `(20,infinity)`. Thus zero is excluded, and **20 belongs
to 16-20**, despite the ambiguous historical label “20+”. The actual data have
no zero-ingredient recipes. The original report's group counts are counts of
**rated** recipes, not all recipes. Its “about 0.08” spread comes from the rounded
table (4.70 − 4.62); the full-precision spread is 0.085524272, approximately **0.086**
(or **0.09** rounded to two decimals).

The KS test reproduces statistic **0.005733374**, p-value **0.591239933**.
It fails to reject equal distributions; this does not prove equivalence or causation.
The seeded missingness permutation test gives **0/1,000** permutations as extreme
as observed; the corrected Monte Carlo estimate is **1/1,001 = 0.000999001**.
Original baseline/final RMSEs reproduce as **0.635878819 / 0.631214344**, but use
slightly different eligible cohorts and barely differ from train-mean benchmarks.
The corrected fairness permutation p-value is **0.211576846**, with limitations
explained in the [repository audit](reports/repository_audit.md).

## Data sources and setup

The [DSC 80 dataset page](https://dsc80.com/proj04/recipes-and-ratings/)
links to the [official course download folder](https://drive.google.com/drive/folders/15965zA-g3QbfFqEIzLzk5ICPn4yGzHmr).
Download **RAW_recipes.csv** and **interactions.csv** from that folder into
`data/raw/`. The course page sometimes calls the latter `RAW_interactions.csv`;
the actual provided file and original notebook use `interactions.csv`.
If your download has the former name, rename it or pass `--interactions`.

These are course-provided subsets of the Food.com data used in
[Majumder et al., 2019](https://aclanthology.org/D19-1613/).
The [larger Kaggle release](https://www.kaggle.com/datasets/shuyangli94/food-com-recipes-and-user-interactions)
is **not interchangeable** with these files. We do not silently derive or substitute
another subset. Source SHA-256 hashes, byte sizes, and reference row counts are in
[data/source_manifest.json](data/source_manifest.json). Raw files are about 339 MB
combined and are not committed. The local working copy supplied with this delivery
already has the downloads; the portable ZIP excludes raw data and the database.

Recipe data: 12 columns describing names, IDs, time, authors, dates, tags,
nutrition, steps, description, ingredients, and ingredient counts. Interaction data:
5 columns (`user_id`, `recipe_id`, `date`, `rating`, `review`). Reviews and
list-like text fields are retained as raw strings for inspection, not parsed or
used as features. [Column profiles](reports/column_profiles.json) list every raw
column's type and missing count and every analytical table's type.

## Run locally

Use Python 3.11 or newer. From this repository's root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
# Download the two course CSVs into data/raw/ first.
python -m src.pipeline
python -m src.statistical_analysis
python -m pytest -q --junitxml=reports/pytest_results.xml
```

On Windows, activate with `.venv\Scripts\activate`.
For the core SQL/pandas workflow only, install `requirements.txt`; the statistics
and tests need the extra packages in `requirements-dev.txt`.
[requirements-lock.txt](requirements-lock.txt) records the exact environment used
here (Python 3.14.8/macOS ARM); the ranged requirements are more portable.

For alternative local file locations, use:

```bash
python -m src.pipeline --recipes /path/to/RAW_recipes.csv --interactions /path/to/interactions.csv
```

`--output /path/to/result` writes a separate database, report, and export folder.
The statistical script uses the default repository output. For the actual database
SQL exercises, see [INTERVIEW_GUIDE.md](INTERVIEW_GUIDE.md).

## Processing and SQL methodology

1. Fingerprint inputs and verify source identity. Load raw CSV columns as strings;
   cast relevant numbers/dates explicitly. Empty cells become NULL. Invalid casts fail.
2. Profile missing fields, exact duplicate rows, recipe IDs, user/recipe pairs,
   feature ranges, and unmatched interactions. Reject invalid IDs, duplicate rows,
   invalid ratings, and negative structural features. Never silently deduplicate.
3. Convert zero ratings to NULL using `NULLIF`. Keep those rows in interaction
   counts. The complete file has 51,832 zero ratings; 15,035 match our recipes.
4. Aggregate interaction counts, valid-rating counts, sums, and means per recipe
   in a CTE; LEFT JOIN to recipes. This is equivalent to the original left-merge
   then group/mean method for unique recipe IDs, while guaranteeing recipe grain.
5. Assign the original ingredient segments using `CASE WHEN`. Aggregate recipe
   counts, nonmissing means, missing percentages, and review-weighted sensitivity
   metrics. Each recipe gets equal weight in the main average.
6. Independently rebuild recipe and segment metrics with pandas. Reconcile joins,
   all recipe results, KPI values, segments, and every exported row and column.
7. Publish the validated database and four CSVs. Failed runs return a nonzero exit
   code, write a failure report, and preserve previously validated outputs.

SQL files are numbered in execution order:

- [01_import.sql](sql/01_import.sql): `SELECT`, explicit casts, source tables, `NULLIF`.
- [02_quality.sql](sql/02_quality.sql): `WHERE`, `GROUP BY`, `HAVING`, unmatched `LEFT JOIN`.
- [03_recipe_metrics.sql](sql/03_recipe_metrics.sql): `CASE WHEN`, CTE, aggregates, recipe join.
- [04_dashboard.sql](sql/04_dashboard.sql): segment KPIs, global reconciliation, distribution bins.

## Tableau dashboard preparation

Open [tableau/BUILD_GUIDE.md](tableau/BUILD_GUIDE.md) for exact calculated fields,
worksheet construction, filter scope, formatting, and acceptance checks. Exported files:

| File in tableau/exports/ | Grain / purpose |
| --- | --- |
| recipe_metrics.csv | One row per recipe; primary interactive dashboard source |
| segment_metrics.csv | One row per complexity segment; independent verification |
| dashboard_kpis.csv | One row; global reference including all source interactions |
| rating_distribution.csv | One row per rating bin, including Missing; verification |

Use recipe-level data for charts and filter-sensitive KPI cards. Keep the full source
interaction total explicitly labeled as an **unfiltered** context card. It includes
497,499 interactions for other recipes and cannot honestly be filtered using this
recipe subset. The dashboard plan also includes an in-scope interaction card, rating
by segment, distribution of recipe averages, ingredient scatter, and preparation-time
scatter. The four CSVs contain no user IDs or review text.

## Validation and reproducibility

The full data run passes **24 checks** with **0 failures**; the automated suite passes
**16 tests**. Tests include a hand-calculated fixture with zero ratings, an unrated
recipe, an orphan interaction, and all five segments, plus deliberate failure cases
for bad data, changed exports, and disagreement between implementations.

Pandas and DuckDB agree at `1e-12` numeric tolerance; missing masks and counts also
agree. Checks use explicit conditionals rather than production `assert`, so Python's
optimization flags cannot disable them. Reports include dependency versions, input
and output hashes, raw column missingness, and typed schemas. All historical charts
and `index.md` are protected by hash checks. Review actual evidence in
[validation.md](reports/validation.md) and [pytest_results.xml](reports/pytest_results.xml).
When source data are unavailable, the integration test skips explicitly; synthetic
test results alone are not presented as verification of real data.

## Original work, recovery, and responsible AI use

The original report, Jekyll configuration, and Plotly assets remain unchanged.
The original README is archived in [reports/original_README.md](reports/original_README.md).
The original notebook was deleted in commit `b2d9c9c`; we recovered its last version
from commit `5d05964` as [notebooks/original_recovered.ipynb](notebooks/original_recovered.ipynb).
Only saved outputs were removed from that copy to keep it small; original source
and markdown remain intact, including outdated statements and historical mistakes.
Run the maintained scripts for corrected validation. Saved numeric/text output
evidence is preserved in [reports/original_notebook_outputs.json](reports/original_notebook_outputs.json).
No separate original `.py` source, requirements, random seeds for permutation tests,
or raw CSVs exist in Git history.

The SQL workflow, validation, Tableau preparation, statistical recheck, and learning
documents are new, AI-assisted extensions. Generated code was executed against the
real course files and checked with independent calculations and adversarial tests.
This is evidence of tested functionality, not a claim that AI output is automatically
correct or that the author already independently mastered every extension.

## Limitations

- Observational, older Food.com data; user self-selection and overwhelmingly high
  ratings limit generalization. Ingredients are a proxy for complexity, not measured effort.
- Missingness relates to ingredient count; this rejects a simple independence claim
  but does not prove MAR or MNAR. Of 2,609 missing means, 2,608 have interactions but
  only zero ratings; just one has no interactions.
- The >20 group has only 645 rated recipes; uncertainty and exposure differ by group.
  No causal effect or business uplift is estimated.
- Many tied ratings violate the standard continuous KS assumption. A nonsignificant
  result is not an equivalence test. Recipe/user dependence is not fully modeled.
- All preparation-time outliers are retained to preserve the original data: one zero,
  588 over 1,440 minutes, maximum 1,051,200. Dashboard filters are explicit view choices.
- The original fairness permutation has an index-alignment defect; corrected shuffling
  changes its p-value. Failure to find a gap is not proof of fairness.
- Original models use different eligible cohorts; the RMSE difference is not a
  controlled estimate of improvement. Train-mean benchmarks show little predictive gain.
- A native Tableau dashboard remains to be built and visually verified in Tableau Public.

## Repository map

```text
assets/                    original Plotly HTML (unchanged)
index.md, _config.yml      original published analysis/configuration (unchanged)
data/                      sources, manifest, ignored raw CSVs and DuckDB database
sql/                       four executable transformation/quality scripts
src/                       pipeline and statistical rerun
notebooks/                 recovered original notebook and recovery notes
tests/                     behavioral, failure, and preservation checks
tableau/                   build guide, dictionary, ignored generated CSVs
reports/                   audit, generated validation/findings, test evidence
INTERVIEW_GUIDE.md          walkthrough, 25 Q&A, exercises, interview pitch
SQL_EXERCISE_SOLUTIONS.sql  solutions for 10 actual-database exercises
```
