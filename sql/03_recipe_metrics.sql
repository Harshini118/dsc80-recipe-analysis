-- Reproduce pd.cut(bins=[0,5,10,15,20,infinity]), right=True.
-- Zero is excluded in the original notebook. '20+' actually means >20.
CREATE MACRO complexity_segment(n) AS
CASE WHEN n > 0 AND n <= 5 THEN '0-5'
     WHEN n > 5 AND n <= 10 THEN '6-10'
     WHEN n > 10 AND n <= 15 THEN '11-15'
     WHEN n > 15 AND n <= 20 THEN '16-20'
     WHEN n > 20 THEN '20+'
     ELSE 'Unclassified' END;

-- The CTE produces one row per recipe ID before the LEFT JOIN.
-- COUNT(*) counts all interactions; COUNT(rating) ignores missing ratings.
CREATE TABLE recipe_metrics AS
WITH per_recipe AS (
    SELECT recipe_id, COUNT(*) AS interaction_count,
           COUNT(rating) AS valid_rating_count,
           COUNT(*) FILTER (WHERE raw_rating = 0) AS zero_rating_count,
           SUM(rating) AS rating_sum, AVG(rating) AS avg_rating
    FROM interactions GROUP BY recipe_id
)
SELECT r.*, complexity_segment(r.n_ingredients) AS ingredient_group,
       CASE WHEN r.n_ingredients <= 10 THEN 'Simple' ELSE 'Complex' END AS complexity,
       COALESCE(p.interaction_count, 0) AS interaction_count,
       COALESCE(p.valid_rating_count, 0) AS valid_rating_count,
       COALESCE(p.zero_rating_count, 0) AS zero_rating_count,
       COALESCE(p.rating_sum, 0) AS rating_sum, p.avg_rating,
       CASE WHEN p.avg_rating IS NULL THEN 1 ELSE 0 END AS missing_rating_flag,
       CASE WHEN r.minutes = 0 THEN 'Zero minutes'
            WHEN r.minutes <= 30 THEN '1-30 minutes'
            WHEN r.minutes <= 60 THEN '31-60 minutes'
            WHEN r.minutes <= 120 THEN '61-120 minutes'
            WHEN r.minutes <= 1440 THEN '121-1440 minutes'
            ELSE 'Over 1440 minutes' END AS time_band
FROM recipes r LEFT JOIN per_recipe p ON r.recipe_id = p.recipe_id;
