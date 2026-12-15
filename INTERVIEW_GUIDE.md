# Interview guide: understand and defend this project

Use this guide with the code open and the real database available. The original
analysis belongs to **Harshini Kanakala and Jiya Sreejesh**. SQL, validation, Tableau
preparation, and the documented statistical recheck are AI-assisted extensions.
A native Tableau dashboard has not yet been built. Describe your own contribution
accurately and practice making the modifications at the end without AI assistance.

## 1. Follow one recipe through the complete workflow

The project asks whether recipes with more ingredients receive different average
ratings. Ingredient count is our practical proxy for complexity. It is available
before a user rates a recipe, but it cannot capture skill, taste, or presentation.

There are two source CSVs. Recipes has 83,782 rows: one row describes a recipe.
Interactions has 731,927 rows: one row records a user's review/rating event. Recipe
`id` matches interaction `recipe_id`. A recipe can have many interactions. Also,
497,499 source interactions refer to recipes outside our supplied recipe subset.
We retain them in the source table and report them explicitly, rather than
pretending every source row joined successfully.

Imagine a recipe has ratings 0, 4, and 5. Zero means no star value under the course
methodology. We retain three interactions but calculate the average from 4 and 5:
**3 interactions, 2 valid ratings, 9 rating sum, 4.5 average**. If a recipe has only
zeros, its average is missing. If it has no interactions at all, its average is
also missing, but these are different reasons. We keep the recipe in both cases.
The real data have 2,608 recipes in the first situation and one in the second.

We then assign each recipe an ingredient-count segment. The recipe-level table
still has exactly 83,782 rows. We compute segment means by averaging recipe averages,
so each rated recipe counts once. We export this table for Tableau and separate
small summary tables for reconciliation. Independent pandas code recalculates the
same recipe/segment numbers and compares them with SQL. A failure writes evidence
and stops the replacement of previously valid data.

The main commands, from the repository root after installing requirements:

```bash
python -m src.pipeline
python -m src.statistical_analysis
python -m pytest -q
```

## 2. Why DuckDB?

DuckDB runs SQL inside a local Python process and stores the analytical database
in one file. It reads CSVs directly, handles grouped calculations efficiently, and
requires no server or account. This dataset fits a local analytical workflow.
Pandas provides a familiar, independently written calculation to reconcile results.
We did not need a distributed system, cloud warehouse, orchestration platform, or API.

The maintained pipeline only needs pandas and DuckDB. Pytest is for automated tests;
SciPy and scikit-learn are for rechecking the recovered statistical methods.
The old Plotly visualizations remain preserved HTML and do not require regenerating.

## 3. Read every important SQL query

SQL usually reads as: choose columns, identify tables, restrict source rows, group,
calculate, restrict groups, and order. Written clause order is not the same as
logical evaluation order. Start with FROM/JOIN, then WHERE, GROUP BY, HAVING,
SELECT, ORDER BY when reasoning about a grouped query.

### sql/01_import.sql — raw and typed tables

`CREATE TABLE raw_recipes AS SELECT * FROM read_csv(?)` reads a file and stores its
columns. `*` means all columns. `?` is a bound parameter: Python supplies a path
without building SQL by concatenating text. `all_varchar=true` keeps raw data as
text for inspection; `nullstr=''` makes an empty cell SQL NULL.

`CAST(id AS BIGINT) AS recipe_id` converts recipe IDs to whole numbers and gives
that output column a meaningful name. BIGINT accommodates large IDs. INTEGER is
sufficient for ingredient/step counts. Dates are explicitly DATE; ratings use DOUBLE.
CAST raises an error on malformed input rather than silently turning it into NULL.

`NULLIF(CAST(rating AS DOUBLE), 0)` returns NULL if the original value equals zero;
otherwise it returns the numeric rating. The source zero is still available in
`raw_rating`, so we can verify the transformation. We do not use `WHERE rating>0`
on the interaction table, because that would remove zero-rating interaction rows
from interaction counts.

### sql/02_quality.sql — duplicates and coverage

`SELECT recipe_id, COUNT(*) ... GROUP BY recipe_id HAVING COUNT(*)>1` creates one
result row per ID and shows IDs occurring more than once. `GROUP BY` makes the
groups, `COUNT(*)` measures group size, and **HAVING** filters after aggregation.
A source-row filter belongs in **WHERE** instead.

The interaction-pair query groups by both user_id and recipe_id to find repeated
pairs. A repeated pair is not automatically an exact duplicate: the user might have
submitted separate events. The full-row duplicate check includes every raw field,
including date and review text. This snapshot has neither repeated pairs nor
full-row duplicates. The pipeline fails on exact duplicates rather than silently
changing the data.

The unmatched view uses `interactions i LEFT JOIN recipes r ON i.recipe_id=r.recipe_id`.
Aliases `i` and `r` shorten column references. A LEFT JOIN keeps every row on the
left; where no recipe matches, the recipe columns are NULL.
`WHERE r.recipe_id IS NULL` selects those unmatched events. We do not attach them
to invented recipes. They remain in source volume and are excluded from recipe metrics.

### sql/03_recipe_metrics.sql — segments, aggregation, and joining

The small `complexity_segment(n)` macro wraps a CASE expression so the exact
production segment logic can be tested at its boundaries. A macro here is a named
SQL expression, not a new algorithm.

`CASE WHEN n>0 AND n<=5 THEN '0-5' ...` checks conditions in order and returns the
first matching label. The original `pd.cut` used right-closed intervals. The actual
boundaries are `(0,5]`, `(5,10]`, `(10,15]`, `(15,20]`, and `(20,infinity)`.
The original label “20+” means **strictly more than 20**. Zero is unclassified.
No actual source recipe has zero ingredients. Do not change these boundaries simply
to make the labels sound more natural; changes require a new analysis definition.

`WITH per_recipe AS (...)` is a Common Table Expression (CTE). It names the intermediate
calculation so the final query is readable. It is not an extra permanent table.
Inside it, `GROUP BY recipe_id` gives exactly one aggregate row for each ID:

- `COUNT(*)`: all interactions, including rows with missing/zero ratings.
- `COUNT(rating)`: only nonmissing valid star values.
- `COUNT(*) FILTER (WHERE raw_rating=0)`: zero-rating interaction count.
- `SUM(rating)`: total valid stars.
- `AVG(rating)`: valid stars divided by their nonmissing count.

`recipes r LEFT JOIN per_recipe p ON r.recipe_id=p.recipe_id` keeps every recipe.
Because both sides are unique at recipe grain, the result has one row per recipe.
Aggregating first also makes it harder to accidentally average repeated recipe
averages from a raw one-to-many join, which would overweight popular recipes.

`COALESCE(p.interaction_count,0)` substitutes zero when a recipe has no matching
interaction aggregate. Zero is appropriate for a count. We **do not** substitute
zero for a missing average: that would invent a very low rating.
`CASE WHEN p.avg_rating IS NULL THEN 1 ELSE 0 END` creates the missingness indicator.
The time-band CASE adds display categories without deleting or capping times.

### sql/04_dashboard.sql — segment and global metrics

`GROUP BY ingredient_group` makes one row per ingredient segment. `COUNT(*)` now
counts recipes, because the input table is at recipe grain. `COUNT(avg_rating)`
counts rated recipes. `AVG(avg_rating)` gives each rated recipe equal weight.
`100.0 * SUM(missing_rating_flag)/COUNT(*)` is a percentage; the decimal constant
makes the intended fractional calculation clear.

`SUM(rating_sum)/NULLIF(SUM(valid_rating_count),0)` weights every valid interaction
equally. `NULLIF` prevents a zero denominator from representing a valid rating.
The result differs from the mean of recipe means because recipe review volumes differ.

The KPI query has no GROUP BY, so its aggregate result is a single global row.
Subqueries such as `(SELECT COUNT(*) FROM interactions)` supply the source-wide
total while the main query aggregates recipe-level metrics. This deliberately
keeps **731,927 source interactions** distinct from **234,428 matched interactions**.

The distribution query uses CASE to assign each recipe average to a bin and
GROUP BY to count recipes. It gives NULL its own Missing category. It is a
distribution of **recipe averages**, not a count of individual 1–5-star reviews.

## 4. Understand each KPI and its denominator

| KPI | Calculation | Verified full-population value |
| --- | --- | ---: |
| Total Recipes | Number of unique recipe IDs | 83,782 |
| Source Interactions | All original interaction rows, even unmatched IDs | 731,927 |
| In-Scope Interactions | Sum of interaction_count across selected recipes | 234,428 |
| Average Recipe Rating | Mean of nonmissing recipe averages | 4.625363317 |
| Missing Rating Percentage | Missing means / all recipes × 100 | 3.114034% |
| Interaction-Weighted Rating | Valid matched star sum / valid matched star count | 4.679866723 |

The Tableau formula `AVG(missing_rating_flag)` returns a proportion. Format it as
Percentage. The exported `missing_rating_pct` already multiplies by 100; formatting
that numeric column as a Tableau Percentage would multiply it again.

The source-interaction card is intentionally unfiltered because orphan interactions
have no recipe metadata to filter. The four recipe KPIs and recipe charts filter
together using one recipe-level data source. Never sum a global count repeated across
recipe rows or physically join the aggregate exports into that recipe table.

## 5. Explain the dashboard without claiming it is finished

The exact steps are in `tableau/BUILD_GUIDE.md`. Four recipe KPIs sit above segment
bars, a recipe-average distribution, ingredient/rating scatter, and time/rating scatter.
A separate source-volume card provides unfiltered context. Ingredient count,
Simple/Complex, time band, and submission year are useful filters. Submission year
filters recipes, not the dates when reviews occurred.

The mean-by-segment bar axis stays 0–5. Labels make the 0.086-point range inspectable
without visually exaggerating it. Scatter plots put recipe_id on Detail so there is
one point per rated recipe, with opacity to show overplotting. Preparation time uses
`log10(minutes+1)` to retain the zero-minute record and display extreme times.

Until you build and check it in Tableau Public, say: “I prepared validated,
Tableau-ready datasets and a detailed dashboard specification.” After building it,
verify both unfiltered and filtered KPI values against the acceptance table before
claiming interactive dashboard implementation or adding screenshots.

## 6. How validation works

A test is useful when it can catch a plausible error, not merely repeat the code.
The pipeline's 24 real-data checks include source fingerprints and historical row
counts, uniqueness, duplicate inspection, completeness, ranges, zero handling,
join coverage, all recipe and segment metrics, boundary cases, missingness, KPIs,
distribution totals, and every CSV's complete round-trip contents. Some extra INFO
rows describe findings rather than pass/fail requirements.

Pandas reads the CSVs independently, converts zero to NaN, groups interactions,
and merges with `validate='one_to_one'`. `pd.cut` supplies an independent segment
implementation. We compare recipe IDs, missing masks, counts, sums, means, and group
metrics. Floating-point arithmetic may differ by a tiny amount because of evaluation
order, so numeric tolerance is `1e-12`; an actual changed rating is far larger.
CSV round-trip checks reload what Tableau will see rather than trusting an export call.

The 16 pytest tests use a tiny, explicitly synthetic fixture with hand-calculated
expected results, every segment boundary, bad data, malformed schema, wrong source
identity, deliberate export corruption, a deliberately changed pandas result, real
export fingerprints, and preservation of the historical report/Plotly files. Failure
cases confirm that previous successful database/CSV files are retained.

Read `reports/validation.md` for human-readable PASS/FAIL evidence and
`validation.json` for hashes, dependency versions, schema, and machine-readable checks.
Production checks use explicit if/raise logic; pytest assertions check test outcomes.
A skipped integration test means the real pipeline has not been verified in that
environment. It does not mean the real data passed.

## 7. Original statistical methods and findings

**Missingness permutation test.** H0: missing-average status is unrelated to ingredient
count. Statistic: missing recipes' mean ingredient count minus rated recipes' mean.
The observed difference is **0.254226614 ingredients**. Shuffle missing labels,
preserving the number missing, and calculate a two-sided absolute difference each time.
The seeded recheck has 0 out of 1,000 permutations at least as extreme. Using
`(extreme+1)/(permutations+1)` gives **0.000999001**, not zero probability.
This provides evidence of association with missingness. It cannot determine whether
unmeasured quality or exposure makes the data MNAR; observed dependence does not
prove the stronger MAR assumption either.

**KS test.** Compare nonmissing recipe-average distributions at <=10 versus >10
ingredients (54,092 versus 27,081 rated recipes). KS measures the largest vertical
difference between their empirical cumulative distributions. Statistic **0.005733374**,
p-value **0.591239933**: fail to reject equal distributions at 0.05. Many ratings are
tied, while the standard reference assumes continuous data; interpret the p-value
cautiously. Failure to reject does not prove identical distributions, no effect,
causation, or equivalence. The descriptive spread is also small on the 1–5 scale.

**Baseline regression.** StandardScaler followed by LinearRegression, with minutes
and ingredient count. A seeded 80/20 train/test split yields RMSE **0.635878819**.
RMSE is the square root of mean squared prediction error, measured in rating points;
it is not mean absolute error. A model always predicting its training mean has
RMSE **0.635854877** on that same test set, slightly better than this baseline.

**Final regression.** Add n_steps and steps_per_minute; zero minutes makes the ratio
undefined, so that rated row is excluded. GridSearchCV tests fit_intercept True/False
with five folds and default R-squared scoring. StandardScaler is inside the pipeline,
so it fits within training folds. Final test RMSE is **0.631214344**, versus a
train-mean benchmark of **0.631402769**. Different eligible cohorts make a direct
baseline-to-final improvement claim unreliable. No new superior algorithm is claimed.

**Fairness comparison.** The recovered code fits a separate unscaled linear model
and compares RMSE for Simple and Complex recipes: **0.638306534 / 0.616891386**,
a gap of **0.021415148**. Its original label-shuffling code misaligns reset indices
with original test-row indices. We corrected the permutation to operate by position,
used a fixed seed, and got 105 extreme permutations out of 500: plus-one
p-value **0.211576846**. This does not find significant evidence for this particular
gap; it does not establish universal fairness. The old report says 0.562 and the
saved notebook output says 0.598. Neither is silently reused as a verified result.

## 8. Analytical limits to volunteer when relevant

The data are observational and historical, not an experiment. Users self-select into
reviewing and mostly give high scores. Ingredient count is an imperfect complexity
measure. Exposure, taste, image quality, and user preferences are unavailable. Recipe
means based on one rating are less precise than means based on many, yet receive equal
weight in the main analysis. The >20 segment has only 645 rated recipes. Missingness
is associated with ingredients. There are 588 recorded times above a day and one zero;
we retain them and make view restrictions explicit. KS assumptions, user dependence,
unseeded original permutations, a fairness bug, and different model cohorts limit
inference. No causal lift, commercial impact, or improved customer satisfaction was
measured. A Tableau workbook still needs to be built.

## 9. Twenty-five realistic interview questions

1. **What question did you answer?** Whether ingredient-count complexity is associated
   with recipe ratings; segment means differ by only 0.085524 points.
2. **What was your contribution?** The SQL/DuckDB workflow, independent reconciliation,
   automated tests, Tableau-ready exports, and documentation are new extensions;
   the original analysis is coauthored with Jiya Sreejesh. Explain which parts you
   personally completed and learned, including AI assistance.
3. **Why use SQL if you know pandas?** SQL expresses grouping and joins directly;
   an independent pandas calculation provides a useful reconciliation check.
4. **Why DuckDB?** Local analytical SQL over CSVs, no server, one portable database.
5. **What is the grain of each table?** Recipes and recipe_metrics: one recipe;
   interactions: one event; segment_metrics: one segment; dashboard_kpis: one row.
6. **Which join did you use and why?** A left join from recipes to preaggregated
   interaction metrics retains recipes without valid ratings.
7. **Did all interactions match recipes?** No: 234,428 matched; 497,499 were outside
   the recipe subset, and together they reconcile to all 731,927 source rows.
8. **How do you prevent join fanout?** Verify recipe keys are unique, group interactions
   to one row per key, and assert the final recipe count and interaction reconciliation.
9. **Why convert zeros to missing?** The original/course convention treats zero as no
   selected stars; including zeros would depress valid rating averages.
10. **COUNT(*) versus COUNT(rating)?** The first counts rows; the second excludes
    null ratings. They answer interaction-volume and valid-rating questions respectively.
11. **WHERE versus HAVING?** WHERE filters source rows; HAVING filters aggregated groups.
12. **What is a CTE?** A named intermediate query that makes transformations readable.
13. **Does COALESCE belong on missing averages?** No. It can turn missing counts into
    zero, but assigning zero to an unrated recipe would invent a rating.
14. **Recipe-weighted versus interaction-weighted mean?** Mean recipe averages give
    each rated recipe equal weight; total stars/valid count weights popular recipes more.
15. **What are the five boundaries?** (0,5], (5,10], (10,15], (15,20], and >20; the
    historical 20+ label excludes exactly 20.
16. **Why is the historical 0.08 claim imprecise?** It uses rounded group means.
    Full precision gives 0.085524272, or about 0.086 points.
17. **What does 3.114% missing mean?** 2,609 of all 83,782 recipes lack a valid average;
    mostly they have review events whose star values are all zero.
18. **What does p=0.591 tell you?** The KS test fails to reject equal distributions
    under its assumptions; it does not prove no effect or equivalence.
19. **Why not report permutation p=0?** A finite simulation saw no extreme samples;
    plus-one correction reports limited Monte Carlo resolution honestly.
20. **How did you validate AI-generated code?** Real-data execution, independent pandas
    calculations, a hand-worked fixture, corruption tests, boundary tests, and recorded hashes.
21. **What would you do if SQL and pandas disagree?** Check population, join keys,
    missing-value rules, grain, boundaries, and weighting before changing code or expectations.
22. **What does the dashboard currently deliver?** Validated CSVs and a precise Tableau
    build guide; no native or published workbook yet.
23. **How should filters affect KPIs?** Recipe filters update recipe charts and recipe
    KPIs; the full source-interaction count stays explicitly unfiltered.
24. **What did you find in the fairness code?** Reset group-label indices were aligned
    to nonconsecutive test indices. Positional shuffling preserves all intended rows.
25. **What would you improve next?** Finish and verify Tableau, compare models on one
    common test cohort, and explore rating-count sensitivity without claiming causal impact.

## 10. Ten hands-on SQL exercises

Use the project's **actual** database, created by the pipeline. Start an interactive
Python session from the repository root:

```python
import duckdb
con = duckdb.connect('data/processed/recipes.duckdb', read_only=True)
con.sql('SELECT * FROM recipe_metrics LIMIT 5').show()
```

Run SQL using `con.sql("""your query""").show()`. Attempt these before reading
`SQL_EXERCISE_SOLUTIONS.sql`. Each solution is SELECT-only and runs on the real database.

1. List the ten highest-rated recipes that have at least five valid ratings. Include
   name, ingredient count, average, and rating count. Use recipe_id to break ties.
2. Count all source interactions, matched interactions, and unmatched interactions
   in one result. Verify the last two add to the first.
3. Return any duplicate recipe IDs using GROUP BY and HAVING. What does an empty
   result mean, and what additional missing-ID check is still needed?
4. Show each segment's total, rated, missing, and mean recipe rating, ordered by the
   original ingredient boundaries.
5. Calculate each segment's interaction-weighted rating beside its mean recipe
   rating. Explain why the results differ.
6. Find recipes whose average is missing and classify the reason as “No interactions”
   or “No valid stars”. Count each reason.
7. Find recipes with at least ten valid ratings and an average below 3.5. Include
   a separate count of how many qualify, even if none do.
8. Compare Simple and Complex recipes: recipe counts, mean recipe rating, and
   missing-rating percentage, using CASE in a CTE.
9. Produce source-wide counts for raw zero, missing, and valid ratings. Add a second
   query for matched recipes only. Explain why the zero counts differ.
10. Return the segment with the largest missing percentage and calculate the overall
    maximum-minus-minimum segment rating spread. Keep all precision until display.

To execute all ten checked solutions after you finish:

```bash
python -m src.check_exercises
```

Results are written to `reports/sql_exercise_results.json`. The script also checks
coverage reconciliation and the expected empty duplicate-ID result. Solutions use
no table mutation, so this practice cannot change the analytical database.

## 11. Five independent code modifications

1. **Add a 30-minute flag.** Add `quick_recipe_flag` to recipe_metrics using CASE.
   Extend the pandas reference and export comparison. Verify exactly 30 is included,
   31 excluded, and decide explicitly whether a zero-minute record should count.
2. **Add median recipe rating by segment.** Use DuckDB MEDIAN and pandas median.
   Reconcile both implementations. Explain why median may be uninformative when
   ratings cluster at 5. Do not replace the original mean findings.
3. **Add a no-interaction KPI.** Count interaction_count=0 separately from all-zero
   valid_rating_count=0 cases. Verify the two missingness reasons still sum to 2,609.
4. **Perform a minimum-rating-count sensitivity analysis.** Create a separate summary
   for recipes with at least five valid ratings. Report the excluded population,
   new segment means, and whether the spread changes. Preserve original outputs.
5. **Compare models on one common cohort.** Restrict both feature sets to the same
   eligible rows, split once, and compare both models plus a training-mean benchmark
   on identical test IDs. Explain why this supports a cleaner improvement comparison.

For each task: write the intended definition first, predict a boundary example,
change the implementation, update independent validation, run tests, and explain
why the result supports your conclusion. Treat these as learning tasks, not already
completed accomplishments.

## 12. A 90-second hiring-manager explanation

> My coauthored Food.com project asks whether more complex recipes receive different
> user ratings. I extended it into a reproducible analytics workflow using SQL in
> DuckDB, with Python and pandas for independent validation.
>
> I verified 83,782 recipes and 731,927 source interactions. An important reconciliation
> finding was that only 234,428 interactions matched the recipe subset. I preserved
> the remaining records in source totals and made that distinction explicit in the
> dashboard specification.
>
> Following the original method, I treated zero ratings as missing, calculated each
> recipe's average, and grouped recipes into five ingredient-count segments. I verified
> 2,609 missing recipe averages, or 3.114%. The segment means differ by about 0.086 rating
> points, which suggests a small descriptive relationship, without establishing causation.
>
> The pipeline passes 24 real-data checks, and the automated suite passes 16 tests,
> including independent pandas reconciliation and deliberate failure cases. I also
> reproduced the original KS and model results and documented an index-alignment bug
> in the fairness permutation code instead of forcing agreement with old claims.
>
> I prepared validated Tableau-ready CSVs and exact dashboard instructions; the native
> workbook is the next step. I used AI coding assistance, then checked the generated
> work through execution, independent calculations, and tests. The project demonstrates
> how I turn a business question into clear metrics, reconcile sources, and communicate
> limitations honestly.

Rehearse the pitch aloud and shorten it to your speaking pace. Use first-person
ownership only for work you actually completed, reviewed, and can now explain.
