-- Exercise 1: filter before sorting; resolve ties deterministically.
SELECT recipe_id, name, n_ingredients, avg_rating, valid_rating_count
FROM recipe_metrics WHERE valid_rating_count >= 5
ORDER BY avg_rating DESC, valid_rating_count DESC, recipe_id LIMIT 10;

-- Exercise 2: source scope and recipe scope are distinct populations.
SELECT (SELECT COUNT(*) FROM interactions) AS source_interactions,
       (SELECT SUM(interaction_count) FROM recipe_metrics) AS matched_interactions,
       (SELECT COUNT(*) FROM unmatched_interactions) AS unmatched_interactions;

-- Exercise 3: HAVING filters grouped results, not source rows.
SELECT recipe_id, COUNT(*) AS rows_per_id FROM recipes
GROUP BY recipe_id HAVING COUNT(*) > 1;

-- Exercise 4: original segments; counts distinguish all versus rated recipes.
SELECT ingredient_group, COUNT(*) AS recipe_count, COUNT(avg_rating) AS rated_recipes,
       SUM(missing_rating_flag) AS missing_recipes, AVG(avg_rating) AS mean_recipe_rating
FROM recipe_metrics GROUP BY ingredient_group
ORDER BY CASE ingredient_group WHEN '0-5' THEN 1 WHEN '6-10' THEN 2
    WHEN '11-15' THEN 3 WHEN '16-20' THEN 4 WHEN '20+' THEN 5 ELSE 6 END;

-- Exercise 5: compare the two weighting conventions without mixing their grains.
SELECT ingredient_group, AVG(avg_rating) AS mean_recipe_rating,
       SUM(rating_sum) / NULLIF(SUM(valid_rating_count),0) AS interaction_weighted_rating
FROM recipe_metrics GROUP BY ingredient_group ORDER BY ingredient_group;

-- Exercise 6: missing averages can have different causes.
SELECT CASE WHEN interaction_count=0 THEN 'No interactions' ELSE 'No valid stars' END AS reason,
       COUNT(*) AS recipes
FROM recipe_metrics WHERE avg_rating IS NULL GROUP BY reason ORDER BY reason;

-- Exercise 7: qualified list and a separate total, including the zero-result case.
WITH qualifying AS (
    SELECT recipe_id, name, avg_rating, valid_rating_count FROM recipe_metrics
    WHERE valid_rating_count >= 10 AND avg_rating < 3.5
)
SELECT * FROM qualifying ORDER BY avg_rating, recipe_id;
SELECT COUNT(*) AS qualifying_recipes FROM recipe_metrics
WHERE valid_rating_count >= 10 AND avg_rating < 3.5;

-- Exercise 8: CASE assigns the binary complexity group before aggregation.
WITH labeled AS (
    SELECT *, CASE WHEN n_ingredients <= 10 THEN 'Simple' ELSE 'Complex' END AS exercise_group
    FROM recipe_metrics
)
SELECT exercise_group, COUNT(*) AS recipes, AVG(avg_rating) AS mean_recipe_rating,
       100.0 * SUM(missing_rating_flag)/COUNT(*) AS missing_rating_pct
FROM labeled GROUP BY exercise_group ORDER BY exercise_group;

-- Exercise 9: zeros stay in interaction counts but never in valid-star averages.
SELECT COUNT(*) AS source_rows,
       COUNT(*) FILTER (WHERE raw_rating=0) AS zero_ratings,
       COUNT(*) FILTER (WHERE raw_rating IS NULL) AS missing_raw_ratings,
       COUNT(rating) AS valid_ratings FROM interactions;
SELECT COUNT(*) AS matched_rows,
       COUNT(*) FILTER (WHERE i.raw_rating=0) AS zero_ratings,
       COUNT(*) FILTER (WHERE i.raw_rating IS NULL) AS missing_raw_ratings,
       COUNT(i.rating) AS valid_ratings
FROM interactions i JOIN recipes r ON i.recipe_id=r.recipe_id;

-- Exercise 10: compute percentages from counts, and preserve full precision.
SELECT ingredient_group, missing_rating_count, recipe_count, missing_rating_pct
FROM segment_metrics ORDER BY missing_rating_pct DESC, ingredient_group LIMIT 1;
SELECT MAX(avg_recipe_rating)-MIN(avg_recipe_rating) AS segment_rating_spread
FROM segment_metrics;
