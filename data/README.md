# Data acquisition and provenance

1. Open the [course dataset description](https://dsc80.com/proj04/recipes-and-ratings/).
2. Follow its [download folder](https://drive.google.com/drive/folders/15965zA-g3QbfFqEIzLzk5ICPn4yGzHmr).
3. Download these exact two CSVs into `data/raw/`:
   - [RAW_recipes.csv](https://drive.google.com/file/d/11lCqrYREhlwB7L2XkHVaJL14gLPeCC4w/view)
   - [interactions.csv](https://drive.google.com/file/d/1U3vRB33n7pOMuS4PcOxm6oJNLxdYeFkf/view)
4. Run `python -m src.pipeline` from the repository root.

The script verifies SHA-256 fingerprints against `source_manifest.json` and checks
actual CSV row counts against the historical references. It then calculates metrics
from source rows, without substituting historical metric values. `RAW_interactions.csv`
is an alternate name used on the course page; the actual Drive file is `interactions.csv`.
Use `--interactions` if you retain another local name. Do not use the larger Kaggle
files, silently filter a different release, or change the manifest to hide a mismatch.

The recipe file is 110,646,747 bytes with 83,782 rows and 12 columns. The interaction
file is 228,304,841 bytes with 731,927 rows and 5 columns. Both contain records since
2008, but interactions include many recipe IDs outside the recipe subset. The course
page's wording about coverage does not match the observed join coverage; the validation
report reconciles every interaction as matched or unmatched.

`raw/` contains unmodified sources. `processed/recipes.duckdb` is generated locally,
with raw text tables, typed analytical tables, and quality views. Both directories are
ignored in Git. List-like recipe fields remain strings and no `eval` is used. Optional
text missing cells (1 name, 70 descriptions, 169 reviews) are reported rather than
invented or imputed. All IDs and structural analysis fields are complete in this snapshot.

The CSV exports contain recipe metadata and aggregate counts, not user IDs or reviews.
Respect original data-source terms and collaborator attribution when redistributing.
