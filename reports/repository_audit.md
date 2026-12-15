# Repository audit and discrepancy log

Inspected on December 3, 2026 at upstream commit
`a973d39e8ae15aa0420959965340fde00b5b49ea` in
[Harshini118/dsc80-recipe-analysis](https://github.com/Harshini118/dsc80-recipe-analysis).
This is a fork of Jiya Sreejesh's repository. Both original collaborators,
Harshini Kanakala and Jiya Sreejesh, remain credited. No remote writes were made.

## Materials inspected

All current tracked files, all 20 commit summaries and file changes, the README,
`index.md`, `_config.yml`, `.gitignore`, all five Plotly HTML files, the live
[published report](https://harshini118.github.io/dsc80-recipe-analysis/), and the
last committed notebook source and saved numeric/text outputs were inspected.
The published HTML was retrieved successfully and contains the current report.

The current branch has no notebook or raw datasets. Commit `b2d9c9c` deletes
`template (1).ipynb`; commit `5d05964` contains its last version. The
`reports/original_notebook_outputs.json` evidence file records that commit's full
hash and cell outputs. The recovered notebook keeps its original source/markdown,
with outputs removed. No CSVs were ever tracked in the inspected history, despite
commit messages about removing data. No separate Python source or dependency file
was found. The original runtime versions are unknown.

The [official course page](https://dsc80.com/proj04/recipes-and-ratings/)
links to the actual CSVs in its shared Drive folder. Those files were downloaded
through the connected Google Drive tools and fingerprinted. The recipe rows and
interaction rows match the notebook outputs. Independent recalculation also matches
all five segment means and rated-recipe counts, missingness, KS values, and model
errors. This strongly supports using these as the original inputs; the absent original
input hashes prevent proving historical byte-for-byte identity.

## Original methods recovered

- Left merge recipes `id` to interactions `recipe_id`; replace zero ratings with
  NaN; group by ID and calculate a mean; map to one row per original recipe.
- `pd.cut` uses `[0,5,10,15,20,infinity]`, default right-closed bins, default
  `include_lowest=False`; labels are `0-5`, `6-10`, `11-15`, `16-20`, `20+`.
- Missingness: difference in mean ingredients (missing minus rated), 1,000 unseeded
  permutations, two-sided absolute-statistic comparison, no plus-one correction.
- KS: `scipy.stats.ks_2samp` on nonmissing recipe averages, <=10 versus >10 ingredients.
- Baseline: scaled `minutes`, `n_ingredients`, LinearRegression; 80/20 split, seed 42.
- Final: additionally `n_steps`, `n_steps/minutes`; infinities replaced with NaN;
  drop incomplete rows; same split seed; 5-fold GridSearchCV over fit_intercept True/False
  with the estimator's default R-squared scoring (not RMSE scoring).
- Fairness: a separate unscaled LinearRegression on final features; RMSE by <=10/>10;
  500 unseeded permutations of group labels.

## Claims reconciled

| Topic | Historical evidence | Recalculation / interpretation |
| --- | --- | --- |
| Dataset scale | 83,782 recipes / 731,927 interactions | Both verified independently from actual CSVs |
| Join coverage | Not explicitly discussed | Only 234,428 interactions match; 497,499 refer to recipes outside supplied metadata |
| Missing averages | 2,609 / about 3.1% | Verified: 3.114034041%; 2,608 all-zero-interaction recipes plus 1 with no interaction |
| Segment counts | Report says “Number of recipes” | Actually nonmissing averages: 13,719 / 40,373 / 22,103 / 4,333 / 645 |
| Segment boundaries | Labels imply 0 included and 20+ includes 20 | Code excludes 0 and puts 20 in 16-20; reproduced exactly |
| Rating spread | About 0.08 | Rounded table: 4.70−4.62 = 0.08; full precision: 0.085524272342, rounds to 0.09 at 2 decimals |
| Missingness p | Report 0.001; saved notebook output 0.0; notebook prose says no dependence | Saved 0 means no extreme permutations, not probability zero. Seeded rerun: 0/1,000; plus-one p=0.000999001. Evidence against independence, not proof of a missing-data mechanism |
| KS | 0.0057 / 0.5912 | Exactly reproduced as 0.005733374344 / 0.591239932503, subject to ties/independence caveats |
| Baseline/final RMSE | 0.636 / 0.631 | 0.635878818563 / 0.631214344075 reproduced; original test cohorts differ |
| Fairness group RMSE | 0.638 / 0.617 | Exactly reproduced as 0.638306533890 / 0.616891386055 |
| Fairness permutation p | Report 0.562; saved notebook 0.598 | Original alignment bug and unseeded randomness prevent trusting either as reproducible inference. Corrected seed-42 run: 105/500 extremes; plus-one p=106/501=0.211576846 |

### Fairness bug

`results` keeps the nonconsecutive original indices from `X_test`.
The original code shuffles group labels and calls `reset_index(drop=True)`, then
assigns that Series to a copy of `results`. Pandas aligns the labels by index,
not position. This leaves many test rows without a shuffled label and assigns
labels to the wrong subset. Group RMSEs computed before that assignment are valid;
the permutation p-value is compromised. The new script uses NumPy arrays with
positional shuffling, retains every test row, and records a seed and permutation
count. It intentionally does not force the result to match historical numbers.

### Model comparison

One rated recipe has zero preparation minutes. Baseline eligibility includes it,
while final eligibility excludes it because steps_per_minute is undefined. The
seeded splits therefore use different rows (baseline 64,938 train; final 64,937).
Both have 16,235 test rows, but row membership differs. Their RMSE difference alone
is not a controlled improvement claim. The train-mean benchmarks are 0.635854877
and 0.631402769 respectively: structural features add little predictive value.
No new model superiority is claimed.

## Plotly asset audit

All assets remain byte-for-byte unchanged (hashes in `original_assets.json`).

| File | Actual saved chart |
| --- | --- |
| rating_dist.html | Histogram of 83,782 recipe averages, including missing values in its input |
| ingredients_scatter.html | Box plot by five ingredient groups, not a scatter plot; overwritten in notebook cell 12 |
| time_scatter.html | Scattergl, fixed 5,000-recipe sample from seed 42 |
| aggregate_plot.html | Line of mean rating for each exact ingredient count, not five-segment bars |
| missingness_plot.html | Histogram of 1,000 original unseeded permutation statistics |

The report captions sometimes describe earlier plots that were overwritten by later
notebook cells. This extension records the difference without rewriting the artifacts.
The new Tableau instructions explicitly specify the desired scatter plots and segment bars.

## Remaining limits

A native Tableau workbook and screenshot have not been produced. The exports and build
instructions are ready. Statistical permutation reruns are intentional corrected,
seeded extensions, not exact replays of unrecorded randomness. The full original code
is recoverable, but the original environment, stochastic draws, and raw input hashes
were never saved. A new source version triggers fingerprint/count failures and must
be investigated before updating the manifest; do not update it just to obtain a PASS.
