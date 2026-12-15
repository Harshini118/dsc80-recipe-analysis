-- HAVING filters groups after GROUP BY. Any returned ID is a problem.
CREATE VIEW duplicate_recipe_ids AS
SELECT recipe_id, COUNT(*) AS occurrences
FROM recipes GROUP BY recipe_id HAVING COUNT(*) > 1;

-- Full-row duplicates and repeated user/recipe pairs are different concepts.
CREATE VIEW duplicate_interaction_pairs AS
SELECT user_id, recipe_id, COUNT(*) AS occurrences
FROM interactions GROUP BY user_id, recipe_id HAVING COUNT(*) > 1;

-- These interactions belong to recipes outside the supplied recipe subset.
-- Preserve them in interactions; exclude them from recipe-specific metrics.
CREATE VIEW unmatched_interactions AS
SELECT i.* FROM interactions i
LEFT JOIN recipes r ON i.recipe_id = r.recipe_id
WHERE r.recipe_id IS NULL;
