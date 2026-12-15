-- Each average gives each rated RECIPE equal weight.
CREATE TABLE segment_metrics AS
SELECT ingredient_group, COUNT(*) AS recipe_count,
       COUNT(avg_rating) AS rated_recipe_count,
       SUM(missing_rating_flag) AS missing_rating_count,
       100.0 * SUM(missing_rating_flag) / COUNT(*) AS missing_rating_pct,
       AVG(avg_rating) AS avg_recipe_rating,
       SUM(interaction_count) AS matched_interactions,
       SUM(valid_rating_count) AS valid_rating_count,
       SUM(rating_sum) / NULLIF(SUM(valid_rating_count), 0) AS interaction_weighted_rating
FROM recipe_metrics GROUP BY ingredient_group;

CREATE TABLE dashboard_kpis AS
SELECT COUNT(*) AS total_recipes,
       (SELECT COUNT(*) FROM interactions) AS total_source_interactions,
       SUM(interaction_count) AS matched_interactions,
       (SELECT COUNT(*) FROM unmatched_interactions) AS unmatched_interactions,
       AVG(avg_rating) AS avg_recipe_rating,
       SUM(missing_rating_flag) AS missing_rating_count,
       100.0 * SUM(missing_rating_flag) / COUNT(*) AS missing_rating_pct,
       SUM(valid_rating_count) AS valid_rating_count,
       SUM(rating_sum) / NULLIF(SUM(valid_rating_count), 0) AS interaction_weighted_rating
FROM recipe_metrics;

-- Five bins of recipe averages, not raw user ratings. Include missing separately.
CREATE TABLE rating_distribution AS
SELECT CASE WHEN avg_rating IS NULL THEN 'Missing'
            WHEN avg_rating < 2 THEN '[1,2)'
            WHEN avg_rating < 3 THEN '[2,3)'
            WHEN avg_rating < 4 THEN '[3,4)'
            WHEN avg_rating < 5 THEN '[4,5)'
            ELSE '[5,5]' END AS rating_bin,
       COUNT(*) AS recipe_count
FROM recipe_metrics GROUP BY rating_bin;
