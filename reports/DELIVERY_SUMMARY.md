# Delivery summary

The extension was implemented in this local checkout on branch `portfolio-extension`.
The December 3, 2026 delivery itself was not pushed. Publication of the later
verified tree is recorded in `FINAL_PROJECT_AUDIT.md`. The portable ZIP includes source, documentation,
original artifacts, validation evidence, and Tableau-ready CSVs. It excludes the raw
CSV downloads, generated DuckDB database, caches, and `.git` history. The local
working copy retains the real raw data and database for immediate inspection.

## Completed work

- Audited the full current repository, published report, saved charts, and Git history.
- Recovered the original deleted notebook with both collaborators credited; preserved
  original report/Plotly files and an exact archived copy of the original README.
- Implemented four SQL scripts plus a Python runner using DuckDB and independent pandas.
- Profiled all raw columns, enforced key/range rules, reconciled join coverage and metrics.
- Exported four validated Tableau CSV files and wrote an exact dashboard construction guide.
- Reproduced original KS/model metrics, corrected and documented fairness label shuffling,
  and recorded seeded permutation rechecks separately from historical results.
- Added 16 automated tests, 25 interview Q&A, 10 executable SQL exercises with separate
  solutions, five independent modification exercises, and a 90-second project explanation.

## Verified numbers

| Metric | Result |
| --- | ---: |
| Source recipes | 83,782 |
| Source interactions | 731,927 |
| Matched interactions | 234,428 |
| Outside-subset interactions | 497,499 |
| Missing recipe means | 2,609 (3.114034041%) |
| Mean recipe rating | 4.625363316968 |
| Maximum-minus-minimum segment mean | 0.085524272342 |
| KS statistic / p-value | 0.005733374344 / 0.591239932503 |
| Baseline / final model RMSE | 0.635878818563 / 0.631214344075 |
| Corrected seeded fairness p-value | 0.211576846307 |

The original report's “0.08” is based on rounded segment means; use about 0.086
points for a precise supported claim. The original report's segment counts refer
to rated recipes. Only one recipe has no interactions; the other 2,608 missing means
have interaction events without any valid star rating.

## Execution evidence and remaining work

`python -m src.pipeline`: **24 checks passed, 0 failed** on real course files.
`python -m src.statistical_analysis`: reproduced KS and original model errors;
seeded/corrected permutation results recorded in statistical_results.json.
`python -m src.check_exercises`: **10 exercises / 13 SELECT statements executed**.
`python -m pytest -q --junitxml=reports/pytest_results.xml`: **16 passed, 0 failed**.
Python byte-compilation and `git diff --check` also passed.

A native Tableau workbook, published dashboard, and dashboard screenshot are **not
complete**. Build and verify them using `tableau/BUILD_GUIDE.md`; do not list an
interactive Tableau dashboard as an accomplishment yet. The full source interaction
count must stay visibly unfiltered, distinct from the filter-sensitive matched count.

Historical limitations include an unseeded missingness test, mismatched notebook/report
permutation p-values, a fairness-index alignment bug, tied ratings in the KS test,
and different baseline/final eligible cohorts. See repository_audit.md for evidence.
No statistical result was changed merely to match a historical claim. Very small
floating-point differences across runs are expected and checked within 1e-12 tolerance.

## Exact local run instructions

From the project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m src.pipeline
python -m src.statistical_analysis
python -m src.check_exercises
python -m pytest -q --junitxml=reports/pytest_results.xml
```

For an extracted ZIP, first follow data/README.md to download the exact two source
CSVs into data/raw/. They are already present in the supplied local working copy.
Use the standard requirements files for a portable install; requirements-lock.txt
records the exact Python 3.14/macOS environment tested here.

## Tableau completion

Connect recipe_metrics.csv as one table, create four recipe-filtered KPI cards and
four charts, and keep a separate dashboard_kpis.csv source for the fixed source-volume
card. Add recipe complexity, time-band, and submission-year filters. Follow the guide's
calculated fields, worksheet steps, and three acceptance populations before saving or
publishing a real workbook. Then update the README with its actual URL and screenshot.

## Two supported Google XYZ-style resume bullets

- Reconciled 83,782 recipes and 731,927 source interactions using DuckDB SQL and pandas,
  identifying 2,609 missing recipe averages (3.114%) and separating 234,428 matched interactions.
- Verified a 0.0855-point rating spread across five recipe-complexity segments by implementing
  24 data checks and 16 passing tests, and exported four Tableau-ready datasets.

These describe completed, verified work without claiming a completed Tableau dashboard,
causal impact, or individual ownership of collaborators' original analysis. Use them only
once you can explain the implementation and accurately describe your own contribution.

## Files

See file_inventory.md for the complete created/modified/generated file list.
