-- Paths are bound by Python, not inserted into SQL strings.
-- Keep the original text fields for auditing. An empty CSV cell becomes NULL.
CREATE TABLE raw_recipes AS SELECT * FROM read_csv(?, header=true, all_varchar=true, nullstr='');
CREATE TABLE raw_interactions AS SELECT * FROM read_csv(?, header=true, all_varchar=true, nullstr='');

-- CAST fails on malformed numbers instead of silently replacing them with NULL.
-- Constraints are added only after the source-quality checks pass.
CREATE TABLE recipes AS
SELECT CAST(id AS BIGINT) AS recipe_id, name,
       CAST(minutes AS BIGINT) AS minutes,
       CAST(n_ingredients AS INTEGER) AS n_ingredients,
       CAST(n_steps AS INTEGER) AS n_steps,
       CAST(submitted AS DATE) AS submitted
FROM raw_recipes;

CREATE TABLE interactions AS
SELECT CAST(user_id AS BIGINT) AS user_id,
       CAST(recipe_id AS BIGINT) AS recipe_id,
       CAST(date AS DATE) AS interaction_date,
       CAST(rating AS DOUBLE) AS raw_rating,
       NULLIF(CAST(rating AS DOUBLE), 0) AS rating
FROM raw_interactions;
