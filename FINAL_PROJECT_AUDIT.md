# Final project audit

Audit date: December 15, 2026. Local checkout of
[Harshini118/dsc80-recipe-analysis](https://github.com/Harshini118/dsc80-recipe-analysis),
starting at commit `a973d39e8ae15aa0420959965340fde00b5b49ea` on branch
`portfolio-extension`. `origin` is
`https://github.com/Harshini118/dsc80-recipe-analysis.git`. Before this audit,
`origin/HEAD` and `origin/main` were the same commit. No other remote branches
were present. This file records the commands that were actually run.

There is no `AGENTS.md` in this project. Original collaborators remain
**Harshini Kanakala** and **Jiya Sreejesh**. The original report (`index.md`),
Jekyll config, five Plotly HTML files, and Git history were not rewritten.

## Business objective and technologies

The question is whether ingredient count, used as a proxy for recipe complexity,
is associated with average Food.com ratings. The result is descriptive. It does
not estimate causation, engagement, conversion, or business uplift, and it does
not show that a more complex model is meaningfully better than predicting the
training-set mean.

Original work uses Python, pandas, scikit-learn, Plotly, and Jekyll/GitHub Pages.
The extension uses DuckDB SQL, an independent pandas reconciliation, pytest, and
Tableau-ready CSV exports plus construction instructions. A Tableau workbook was
not built.

## Repository tree that this audit expects to publish

```text
.gitignore
README.md
FINAL_PROJECT_AUDIT.md
INTERVIEW_GUIDE.md
SQL_EXERCISE_SOLUTIONS.sql
_config.yml
index.md
requirements.txt
requirements-dev.txt
requirements-lock.txt
assets/.gitkeep
assets/aggregate_plot.html
assets/ingredients_scatter.html
assets/missingness_plot.html
assets/rating_dist.html
assets/time_scatter.html
data/README.md
data/source_manifest.json
data/processed/.gitkeep
data/raw/.gitkeep
notebooks/README.md
notebooks/original_recovered.ipynb
reports/DELIVERY_SUMMARY.md
reports/column_profiles.json
reports/file_inventory.md
reports/findings.md
reports/original_README.md
reports/original_assets.json
reports/original_notebook_outputs.json
reports/pytest_results.xml
reports/repository_audit.md
reports/sql_exercise_results.json
reports/statistical_results.json
reports/validation.json
reports/validation.md
sql/01_import.sql
sql/02_quality.sql
sql/03_recipe_metrics.sql
sql/04_dashboard.sql
src/__init__.py
src/check_exercises.py
src/pipeline.py
src/statistical_analysis.py
tableau/BUILD_GUIDE.md
tableau/DATA_DICTIONARY.md
tableau/exports/.gitkeep
tests/test_pipeline.py
```

Local files kept on disk and excluded from Git are listed under "Included and
excluded files" below.

## Dataset provenance and row counts

Sources are the DSC 80 course files linked from
<https://dsc80.com/proj04/recipes-and-ratings/> and the course Drive folder
<https://drive.google.com/drive/folders/15965zA-g3QbfFqEIzLzk5ICPn4yGzHmr>.
They are a course subset of the Food.com data in Majumder et al., 2019
(<https://aclanthology.org/D19-1613/>). The larger Kaggle release is not a
substitute. SHA-256 values are in `data/source_manifest.json` and were rechecked
on this run.

| File | Rows | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| `data/raw/RAW_recipes.csv` | 83,782 | 110,646,747 | `6e66238e6c8f581d5f2d24f9cd4db80a77dc58cce5d915a6ec860185ce29fbbc` |
| `data/raw/interactions.csv` | 731,927 | 228,304,841 | `cd88c461e45e53c1b18316d923dcaa654e59eb5c90de34fc5c0331fdb5e4af46` |

Processed counts from this run, calculated by the pipeline rather than copied
into the code:

| Quantity | Value |
| --- | ---: |
| Recipes | 83,782 |
| Source interactions | 731,927 |
| Interactions whose recipe ID is in the recipe file | 234,428 |
| Interactions outside that subset | 497,499 |
| Valid nonzero ratings on matched recipes | 219,393 |
| Zero ratings in the full interaction file | 51,832 |
| Recipes with no usable average | 2,609 (3.114034041%) |
| Mean of nonmissing recipe averages | 4.625363316968487 |
| Interaction-weighted mean of matched valid ratings | 4.679866723186246 |
| Maximum minus minimum of the five segment means | 0.08552427234177795 |

These match the previously verified reference figures. The README prints some of
them to nine decimal places (mean 4.625363317, spread 0.085524272, missingness
3.114034%). That is rounding of the same values, not a different result.

Recipe `submitted` dates run from 2008-01-01 through 2018-12-04. Interaction
dates run from 2008-01-01 through 2018-12-20.

## Geographic coverage

Geographic coverage is unknown. The recipe columns are name, id, minutes,
contributor_id, submitted, tags, nutrition, n_steps, steps, description,
ingredients, and n_ingredients. The interaction columns are user_id, recipe_id,
date, rating, and review. There is no country, region, city, or coordinate field.
`contributor_id` and `user_id` are identifiers, not locations.

## Cleaning, SQL, KPIs, and verified findings

Cleaning, enforced in `src/pipeline.py` and the SQL scripts:

1. Load every raw CSV column as text. Empty cells become NULL. Numeric and date
   casts fail on malformed values instead of becoming silent nulls.
2. Reject duplicate recipe IDs, duplicate full rows, missing interaction
   identifiers or dates, ratings outside the integers 0 through 5, and negative
   minutes, ingredient counts, or step counts. Do not delete repeated
   user/recipe pairs automatically. This snapshot has 0 such pairs.
3. Convert raw rating 0 to NULL with `NULLIF`, and keep the interaction row.
4. Aggregate interactions to one row per recipe ID, then LEFT JOIN to recipes so
   every recipe remains, including the one recipe with no interactions.
5. Segment ingredients with the original right-closed `pd.cut` bins. The label
   `20+` means **more than 20**. The value 20 is in `16-20`. Zero and negative
   counts are `Unclassified`. This file has no zero-ingredient recipes.
6. Rebuild the same recipe and segment metrics in pandas and compare them to
   DuckDB at tolerance `1e-12`.

SQL roles:

- `sql/01_import.sql`: load both CSVs and cast recipe and interaction fields.
- `sql/02_quality.sql`: duplicate IDs, repeated user/recipe pairs, and
  interactions that do not match the recipe subset.
- `sql/03_recipe_metrics.sql`: segment labels, per-recipe aggregation, and the
  recipe-level LEFT JOIN.
- `sql/04_dashboard.sql`: segment KPIs, one global KPI row, and rating bins.

Primary KPI: unweighted mean of recipe-level average ratings. Each rated recipe
counts once. Interaction-weighted rating is a sensitivity metric. Missingness is
the share of recipes with no positive star rating. Segment spread is the maximum
segment mean minus the minimum segment mean.

| Label | Meaning | Recipes | Rated | Missing | Mean of recipe averages |
| --- | --- | ---: | ---: | ---: | ---: |
| 0-5 | (0, 5] | 14,164 | 13,719 | 445 | 4.648165911 |
| 6-10 | (5, 10] | 41,623 | 40,373 | 1,250 | 4.616680319 |
| 11-15 | (10, 15] | 22,810 | 22,103 | 707 | 4.622962223 |
| 16-20 | (15, 20] | 4,502 | 4,333 | 169 | 4.634880667 |
| 20+ | (20, infinity) | 683 | 645 | 38 | 4.702204591 |

The original report's group counts are the rated-recipe counts. Its "about 0.08"
spread is the rounded table (4.70 − 4.62). Full precision is 0.085524272 points.

Of the 2,609 missing recipe averages, 2,608 recipes have interactions that are
all zero-star or otherwise invalid, and 1 recipe has no interactions. One recipe
has 0 minutes. 588 recipes exceed 1,440 minutes. The maximum is 1,051,200
minutes. Those rows are retained.

Statistical rerun (`src/statistical_analysis.py`, seed 42), matching the prior
verified results:

- KS statistic 0.005733374344, p-value 0.591239932503, on 54,092 simple and
  27,081 complex nonmissing recipe averages. Failure to reject is not proof that
  the distributions are the same. Ties make the continuous KS p-value approximate.
- Missingness permutation: observed ingredient-count difference 0.254226614;
  0 of 1,000 shuffles were as extreme; corrected p-value
  1/1,001 = 0.000999001. This is evidence against a simple independence claim.
  It does not identify MAR or MNAR.
- Baseline RMSE 0.635878819 on 64,938 train / 16,235 test rows. Train-mean
  benchmark RMSE 0.635854877.
- Final RMSE 0.631214344 on 64,937 train / 16,235 test rows. Train-mean
  benchmark RMSE 0.631402769. Best grid parameter was `fit_intercept=True`.
- The cohorts differ because `steps_per_minute` is undefined at 0 minutes. The
  RMSE gap is not a controlled improvement.
- Corrected fairness permutation: simple RMSE 0.638306534, complex RMSE
  0.616891386, 105/500 extremes, p-value 106/501 = 0.211576846.

## Reconciliation

Every source interaction is either matched to a supplied recipe ID or counted in
`unmatched_interactions`: 234,428 + 497,499 = 731,927. The recipe metric table
has one row per recipe ID. Pandas and DuckDB agree on every recipe metric and
every segment metric within `1e-12`, including nulls. Each of the four CSV
exports was written and read back before it replaced the previous file. A failed
run writes a failure report and does not replace the last successful database or
exports. This real-data run had 24 passing checks and 0 failures
(`reports/validation.md`, run `2026-12-15T10:11:04Z`).

The rebuilt DuckDB file hash is
`5db1d2d8566d5f614d9751953fe3d439e2aaa6a4b6b0336075216a002091240d`. An earlier
local database hash was
`7ff8ebce77313c5309d194fa676929a81e33bcd57457e556e138e5479ee37b79`. The query
results above did not change. The database file itself is not treated as a
stable artifact and is not committed.

## Commands actually executed

Environment: macOS, Python 3.14.8, new local `.venv`, packages from
`requirements-dev.txt`. `python -m pip check` reported no broken requirements.
Installed versions that matter here: duckdb 2.0.1, pandas 3.1.2, pytest 9.2.0,
scipy 1.18.1, scikit-learn 1.10.0, numpy 2.5.5. A fresh resolve moved
`narwhals` from 2.30.0 to 2.31.0 and `scikit-learn` from 1.9.1 to 1.10.0
relative to the December 3 lock file. `requirements-lock.txt` was updated to
those installed versions. The statistical numbers did not change.

| Command | Exit | Result |
| --- | ---: | --- |
| `python -m src.pipeline` | 0 | 24 passed, 0 failed. KPIs printed as above. |
| `python -m src.statistical_analysis` | 0 | KS, RMSE, and corrected permutation values reproduced. |
| `python -m src.check_exercises` | 0 | 10 exercise groups, 13 SELECT statements, coverage check passed. |
| `python -m pytest -q --junitxml=reports/pytest_results.xml` | 0 | 16 passed in 1.75s at 2026-12-15T02:11:30-08:00. 0 failed, 0 skipped. |
| `python -m pip check` | 0 | No broken requirements. |
| `git diff --check` | 0 | No whitespace errors in the tracked diff. |

No source-code correction was required. The only content edits for this audit
are the lock pins, a publication pointer in `reports/DELIVERY_SUMMARY.md`, this
file, and one inventory line.

## Application and dashboard testing

No web application was launched. No browser interaction was performed. The five
Plotly files were not opened in a browser. Pytest confirmed they still match
`reports/original_assets.json`. README setup was the same `venv` plus
`requirements-dev.txt` sequence listed above, followed by the pipeline,
statistical script, and pytest. `python -m src.check_exercises` is documented
from the interview guide and was run as well.

## Tableau status

Tableau is not functional in this repository. What exists is:

- four regenerated CSVs in `tableau/exports/`
- `tableau/BUILD_GUIDE.md`
- `tableau/DATA_DICTIONARY.md`

There is no `.twb` or `.twbx`, no published Tableau Public URL, and no dashboard
screenshot. None of those were created during this audit. Tableau Public was not
opened, and no dashboard click, filter, or worksheet was tested.

## Original work versus the extension

Original, preserved: `index.md`, `_config.yml`, `assets/*.html`, and the commit
history. Authors on the report are Harshini Kanakala and Jiya Sreejesh.
`reports/original_README.md` is an archive of the pre-extension README. Its links
to `index.md` and `assets/` are the original root-relative links, so they do not
resolve from inside `reports/`. The published root `README.md` links were checked
and resolve. `notebooks/original_recovered.ipynb` is the notebook deleted in
commit `b2d9c9c`, recovered from `5d05964`, with outputs removed. It still
contains the historical fairness bug and unseeded permutation tests. It was not
executed.

AI-assisted extension: SQL scripts, `src/`, tests, Tableau instructions, interview
guide, exercise solutions, validation reports, and this audit. Generated code was
executed on the course files. That is evidence the scripts ran, not evidence that
the author already independently mastered every extension.

The original report states 731,927 user interactions next to 83,782 recipes. It
does not say all of those interactions match this recipe subset. This extension
must not be described that way either. Only 234,428 match.

## Fairness-permutation bug

The recovered notebook computes group RMSEs correctly, then shuffles labels,
calls `reset_index(drop=True)`, and assigns that Series onto test rows that still
carry their original nonconsecutive index. Pandas aligns by index, so many test
rows lose the shuffled label and some labels land on the wrong rows. Historical
p-values (report 0.562, saved notebook output 0.598) are not reproducible
inferences. `src/statistical_analysis.py` shuffles a NumPy array by position,
keeps every test row, and uses seed 42. The corrected p-value is 0.211576846.
That result was reproduced on this run. It tests one RMSE-gap definition. It is
not a demonstration of fairness.

## Bugs, assumptions, limitations, and remaining work

No pipeline, test, or exercise failure occurred on this run. Assumptions that
still limit the claim:

- The course CSVs match the manifest hashes and the historical row counts. Git
  never stored the original raw files, so those hashes cannot prove the
  classmates' exact original download byte for byte. They are the files the
  course page points to, and the metrics match the recovered notebook outputs.
- Ratings are observational, mostly 4–5 stars, and users choose which recipes to
  rate. Ingredient count is not measured effort.
- The `20+` segment has 645 rated recipes. Uncertainty is not equal across groups.
- KS independence and continuous-distribution assumptions are strained by ties
  and by multiple ratings nested in recipes and users.
- Original baseline and final models do not use the same eligible rows.
- Preparation-time outliers stay in the data. A dashboard filter would be a view
  choice, and no such dashboard exists yet.

Remaining work: build and visually check the dashboard in Tableau Public using
`tableau/BUILD_GUIDE.md`, then add the real workbook URL only after that check.
Anyone presenting this project still needs to be able to explain the join split,
the segment boundaries, the fairness index bug, and which parts were original
versus AI-assisted.

## Included and excluded files

Committed on purpose: the tree in the first section, including SQL, Python,
tests, requirements, the source manifest, the interview guide, SQL exercise
solutions, Tableau instructions, and the validation reports regenerated by this
run.

Intentionally not committed:

- `data/raw/RAW_recipes.csv` (106 MB) and `data/raw/interactions.csv` (218 MB).
  These are the raw downloads, including user IDs and review text.
- `data/processed/recipes.duckdb` (about 173 MB), including its embedded raw
  tables.
- `.venv/`, `__pycache__/`, `.pytest_cache/`, and `*.pyc`.
- The four Tableau CSVs. `recipe_metrics.csv` is 7.7 MB and contains every
  recipe name and structural field from the course extract. The other three are
  tiny aggregates already printed in the README and `reports/findings.md`.
  GitHub could store 7.7 MB, but this public repository already ignores `*.csv`,
  the original project removed datasets, and redistribution of the full
  recipe-level extract is not clearly allowed by the course or Food.com terms.
  Regenerate all four with `python -m src.pipeline` after downloading the two
  source files as described in `data/README.md`. Download instructions stay in
  the README. No raw user interaction file is uploaded.
- No credentials, tokens, or private keys were found in the files reviewed for
  commit. A search for common secret patterns in the project tree, excluding the
  raw CSVs, database, and virtual environment, returned no matches.

`git add .` was not used.

## Exact Mac setup

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
# Place RAW_recipes.csv and interactions.csv in data/raw/ first.
# See data/README.md for the course Drive files and expected hashes.
python -m src.pipeline
python -m src.statistical_analysis
python -m src.check_exercises
python -m pytest -q --junitxml=reports/pytest_results.xml
python -m pip check
git diff --check
```

Python used here: 3.14.8. Core SQL and pandas need only `requirements.txt`.
Statistics and tests need `requirements-dev.txt`.

## Resume bullets supported by this run

- Reconciled 83,782 Food.com recipes with 731,927 interactions in DuckDB and pandas, separating 234,428 matched interactions from 497,499 outside the recipe subset and measuring 2,609 missing recipe averages (3.114%).
- Reproduced a 0.0855-point spread across five ingredient-count means and the original KS result (statistic 0.0057, p = 0.591) with 24 data checks and 16 passing tests, without treating the small rating gap as a causal or business effect.

## What still needs independent understanding

The extension was built and rechecked with AI assistance. Before using it as
portfolio evidence, be able to explain without reading a script: why most source
interactions do not join to this recipe file; why `20+` excludes 20; how zero
ratings become missing while the interaction is kept; what the original fairness
code aligned incorrectly; why baseline and final RMSE are not a model-improvement
claim; and that Tableau instructions are not a working dashboard.
