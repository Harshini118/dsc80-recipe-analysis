# Build the dashboard in Tableau Public

**Status:** CSV exports and this build specification are complete. No `.twb`/`.twbx`,
published dashboard, or actual dashboard screenshot is included. These steps must
still be performed and visually checked in Tableau Public. This is not a workbook mockup.

Use the free [Tableau Public desktop app](https://www.tableau.com/products/public/download).
The instructions follow the desktop worksheet workflow; web-authoring labels can differ.
The official help documents [text-file connections](https://help.tableau.com/current/pro/desktop/en-us/examples_text.htm),
[calculated fields](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_create.htm),
[filters across worksheets](https://help.tableau.com/current/pro/desktop/en-us/filtering_global.htm),
and [dashboards](https://help.tableau.com/current/pro/desktop/en-us/dashboards_create.htm).

## 1. Generate and connect to the validated data

1. Run `python -m src.pipeline` from the repository root. Open `reports/validation.md`:
   it should report 24 passed, 0 failed. A failure means stop and investigate.
2. Open Tableau Public. Under Connect, choose **Text file** and open
   `tableau/exports/recipe_metrics.csv`.
3. Name the data source **Recipes**. Leave it as a single table. Do not physically
   join any other export to it: the aggregate files have different grains and would
   duplicate or repeat metrics. All filter-sensitive worksheets will use this source.
4. Verify numeric types for `minutes`, `n_ingredients`, `n_steps`, all counts,
   `avg_rating`, `rating_sum`, and `missing_rating_flag`. `recipe_id` should be a
   whole number **dimension** (right-click > Convert to Dimension). Set `submitted`
   to Date, and `ingredient_group`, `complexity`, `time_band` to string dimensions.
   The CSV's first 200 rows may not reveal every null; confirm avg_rating is decimal.
5. Check the data preview: 83,782 recipe rows. Empty avg_rating cells must remain
   Null, not zero. One empty recipe name is valid.

## 2. Define calculated fields on Recipes

Right-click in the Data pane > **Create Calculated Field**. If Tableau converts
underscores to spaces in captions, choose the matching field from its autocomplete.
Use the following formulas (all are aggregates except the dimension calculations).

| New field | Tableau formula | Meaning / format |
| --- | --- | --- |
| Total Recipes | `COUNTD([recipe_id])` | All in-scope recipes; whole number with separators |
| In-Scope Interactions | `SUM([interaction_count])` | All interactions for selected recipes, including zeros |
| Average Recipe Rating | `AVG([avg_rating])` | Equal weight per rated recipe; decimal, 3 places |
| Missing Rating Percentage | `AVG([missing_rating_flag])` | Missing recipes / all selected recipes; **Percentage**, 2 places |
| Rated Recipes | `COUNT([avg_rating])` | Non-null recipe averages |
| Missing Recipes | `SUM([missing_rating_flag])` | Number of recipes with no valid stars |
| Interaction-Weighted Rating | `SUM([rating_sum]) / SUM([valid_rating_count])` | Optional sensitivity metric, not the primary rating |

Create **Segment Order**:

```text
CASE [ingredient_group]
WHEN '0-5' THEN 1
WHEN '6-10' THEN 2
WHEN '11-15' THEN 3
WHEN '16-20' THEN 4
WHEN '20+' THEN 5
ELSE 6 END
```

Create **Rating Bin** (recipe-average distribution, not individual user stars):

```text
IF ISNULL([avg_rating]) THEN 'Missing'
ELSEIF [avg_rating] < 2 THEN '[1,2)'
ELSEIF [avg_rating] < 3 THEN '[2,3)'
ELSEIF [avg_rating] < 4 THEN '[3,4)'
ELSEIF [avg_rating] < 5 THEN '[4,5)'
ELSE '[5,5]' END
```

Create **Log10 Minutes Plus One**:

```text
LOG([minutes] + 1, 10)
```

Adding 1 preserves the zero-minute recipe when plotting on a log-transformed axis.
Label this axis explicitly; the values are not raw minutes. Do not discard outliers
or silently cap time. `time_band` is an optional, visible user filter.

## 3. Create KPI worksheets

1. Create a new worksheet named **KPI — Recipes**. Set Marks to Text. Drag
   **Total Recipes** to Text. Edit the label to show the value with “Recipes” below it.
   Use 24–30 pt for the value, 10–12 pt for its label; hide headers/gridlines.
2. Duplicate three times and replace the measure on Text to create:
   **KPI — In-Scope Interactions**, **KPI — Average Rating**, and **KPI — Missing %**.
3. These four cards all use Recipes and should respond to recipe filters.
   The unfiltered values are **83,782**, **234,428**, **4.625**, and **3.11%**.
4. Add an additional data source with **Data > New Data Source > Text file** and
   open `dashboard_kpis.csv`. Name this source **Global Reference**. Keep it separate;
   do not join or relate it to Recipes.
5. Create **KPI — Source Interactions (Unfiltered)** using Global Reference.
   Drag `total_source_interactions` to Text and set aggregation to **MIN**.
   Its value is **731,927**. Label it “Source interactions — unfiltered”. Add this
   explanation to the tooltip: “497,499 interactions refer to recipes outside the
   supplied recipe subset. Use In-Scope Interactions for recipe-filtered metrics.”
6. This fifth card is intentionally fixed. Do not apply recipe filters or dashboard
   actions to it. It satisfies the source-volume context without mislabeling the
   smaller matched count or pretending orphan rows can be recipe-filtered.

## 4. Average rating by ingredient segment

1. New worksheet **Rating by Complexity**; select Recipes as the source.
2. Drag `ingredient_group` to Columns and `avg_rating` to Rows. Change aggregation
   from SUM to **Average**. Set Marks to Bar.
3. Right-click ingredient_group > Sort > Sort By Field > **MIN(Segment Order)**,
   ascending. Check order is 0-5, 6-10, 11-15, 16-20, 20+.
4. Keep the y-axis fixed **0 to 5** to communicate the small practical spread. Add
   rating labels with 3 decimals so the small differences can still be inspected.
5. Add Total Recipes, Rated Recipes, Missing Recipes, and Missing Rating Percentage
   to Tooltip. Show the segment definition: “20+ means >20; 0-5 means 1 through 5”.
6. Title: **Average recipe ratings differ by only 0.086 points (all recipes)**.
   Because filters can change the spread, make this a subtitle marked “Unfiltered
   reference”, or use the neutral title **Average rating by ingredient count**.
   Do not leave a fixed numeric claim that appears to describe filtered results.

## 5. Rating distribution

1. New worksheet **Distribution of Recipe Averages** using Recipes.
2. Drag Rating Bin to Columns and Total Recipes to Rows. Set Marks to Bar.
3. Manually order bins `[1,2)`, `[2,3)`, `[3,4)`, `[4,5)`, `[5,5]`, `Missing`.
4. Use a neutral gray for Missing and the primary teal for rated bins. Add count
   labels and tooltip definitions. Keep Missing visible so counts sum to the KPI.
5. Title: **Distribution of average recipe ratings**. The last rated bin means
   exactly 5, not a 5–6-star range. Compare against `rating_distribution.csv`.

## 6. Ingredient complexity versus average rating

1. New worksheet **Ingredients vs Rating** using Recipes.
2. Drag `n_ingredients` to Columns and `avg_rating` to Rows; make both continuous
   and set aggregation to **Average**. Drag `recipe_id` to **Detail**. There must
   be one mark per rated recipe, not one mark per ingredient count.
3. Set Marks to Circle, opacity around 15%, size small. Put ingredient_group on Color.
   Fix rating y-axis to **1–5**. Add recipe_id, name, raw ingredient count, average
   rating, and valid_rating_count to Tooltip. Hide the color legend if duplicative.
4. Null ratings are naturally unplotted. Keep them in the source and KPI denominator.
   If Tableau shows a null indicator, use “Hide Indicator”, not a global data filter.
5. All 81,173 rated recipes can produce marks; overplotting and rendering time are
   expected. No sampling has been applied to the new CSV. The original time Plotly
   scatter is a separate 5,000-recipe sample and will not have identical marks.

## 7. Preparation time versus average rating

1. Duplicate Ingredients vs Rating and rename **Preparation Time vs Rating**.
2. Replace the x-axis field with **AVG(Log10 Minutes Plus One)**, keeping recipe_id
   on Detail. Do not apply a second logarithmic axis transform.
3. Rename the x-axis **log10(preparation minutes + 1)**. Add original minutes and
   time_band to the tooltip. Keep the y-axis 1–5.
4. Add a caption: “All recorded times retained, including 588 above one day and one
   zero-minute recipe. Use the visible time-band filter to explore sensitivity.”
   Mark those counts as unfiltered reference if filters are active.

## 8. Assemble a professional dashboard

1. **Dashboard > New Dashboard**. Fixed size **1200 × 900** (or Automatic after
   checking layout). Use a light background, dark text, teal primary color, orange
   for Complex, and gray for missingness. Avoid interpreting color as causation.
2. Add a vertical tiled container. Put the question at the top:
   **Does recipe complexity meaningfully influence user ratings?**
3. Add the four filter-sensitive KPI cards in a horizontal row. Place the global
   source-interaction card in a small context row beneath, clearly marked unfiltered.
4. Next row: Rating by Complexity beside Distribution of Recipe Averages.
5. Last row: Ingredients vs Rating beside Preparation Time vs Rating.
6. Add a footer: “Food.com course subset, 2008–2018. Original analysis: Harshini
   Kanakala and Jiya Sreejesh. Main rating is the mean of nonmissing recipe means.
   Observational association; no causal effect or equivalence established.”
7. Use 12–16 px padding, consistent fonts, descriptive tooltips, and restrained color.
   A narrow y-axis should never make the segment difference appear large.

## 9. Add and test interactive filters

1. On a Recipes worksheet, drag ingredient_group to Filters, select All, then
   **Show Filter**; set it to a multiple-values dropdown.
2. On that filter's menu choose **Apply to Worksheets > All Using This Data Source**.
   Confirm it reaches all four Recipes KPI sheets and all four charts, and excludes
   the Global Reference sheet.
3. Repeat for `complexity`, `time_band`, and optionally YEAR(submitted). Keep default
   selections at All. These describe recipes, not the dates of individual reviews.
4. On the dashboard, show the filter controls beside the title or in a compact
   sidebar. Use consistent labels: Ingredient Count, Simple/Complex, Recorded Time,
   Recipe Submission Year. A numeric minutes range is optional and needs an explicit
   label that it limits the entire recipe population and all related KPIs.
5. Optional: **Dashboard > Actions > Add Action > Filter**. Source = complexity bars;
   target = the four Recipes KPI cards and other Recipes charts; run on Select;
   clearing selection = Show All Values. Exclude the global source count card.
6. No-match selections should show blank rating KPIs, not zero stars. Add a caption
   “Blank means no eligible rated recipes”. Keep the All/Reset option obvious.

## 10. Acceptance checks before publishing

| Selection | Recipes | In-scope interactions | Mean rating | Missing % | Source interactions |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 83,782 | 234,428 | 4.625363317 | 3.114034% | 731,927 (fixed) |
| 0-5 only | 14,164 | 42,598 | 4.648165911 | 3.141768% | 731,927 (fixed) |
| 20+ only | 683 | 2,002 | 4.702204591 | 5.563690% | 731,927 (fixed) |

- Check that distribution counts equal Total Recipes, including Missing.
- Check the segment means/counts against `segment_metrics.csv`; reset filters first.
- Verify 20 ingredients belongs to 16-20 and 21 belongs to 20+.
- Inspect scatter marks with recipe_id in their tooltips. Confirm a five-star recipe
  plots as 5, not SUM of averages.
- Temporarily select Over 1440 minutes, inspect the population change, then reset.
- Export a screenshot only after checking the actual dashboard. Save it as
  `tableau/dashboard.png`; replace the README's status only after the workbook is real.
- Save a local packaged workbook (`.twbx`, if available in the installed version),
  and/or use **Server > Tableau Public > Save to Tableau Public** when you choose
  to publish. Public publishing exposes the data embedded in the workbook.
- Record the actual workbook path/URL and tests you performed. Until then, describe
  this work as **Tableau-ready data and dashboard specifications**.
