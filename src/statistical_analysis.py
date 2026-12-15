"""Recheck recovered statistical methods; requires requirements-dev.txt."""
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.pipeline import ROOT, sha256


def rmse(actual, predicted):
    return float(np.sqrt(mean_squared_error(actual, predicted)))


def main():
    db = ROOT / 'data/processed/recipes.duckdb'
    with duckdb.connect(str(db), read_only=True) as con:
        # Retain source order for the original seeded train/test split.
        df = con.execute('''SELECT r.* FROM recipe_metrics r JOIN
            (SELECT CAST(id AS BIGINT) AS recipe_id, rowid AS source_order FROM raw_recipes) s
            USING (recipe_id) ORDER BY s.source_order''').df()
    result = {'seed': 42, 'database_sha256': sha256(db), 'method_status':
              'KS and models follow recovered code; permutation tests use explicit seeds and positional assignment.'}
    simple = df.loc[df.n_ingredients <= 10, 'avg_rating'].dropna()
    complex_ = df.loc[df.n_ingredients > 10, 'avg_rating'].dropna()
    ks = ks_2samp(simple, complex_)
    result['ks'] = dict(statistic=float(ks.statistic), p_value=float(ks.pvalue),
                        simple_n=len(simple), complex_n=len(complex_),
                        caution='Ratings have many ties; the standard KS continuous-distribution p-value is approximate here. Failure to reject is not proof of equivalence.')
    rng = np.random.default_rng(42)
    ingredients = df.n_ingredients.to_numpy()
    missing = df.avg_rating.isna().to_numpy()
    observed = float(ingredients[missing].mean() - ingredients[~missing].mean())
    extreme = 0
    for _ in range(1000):
        shuffled = rng.permutation(missing)
        difference = ingredients[shuffled].mean() - ingredients[~shuffled].mean()
        extreme += abs(difference) >= abs(observed)
    result['missingness'] = dict(observed_difference=observed, permutations=1000,
        extreme_count=int(extreme), p_value=(int(extreme) + 1) / 1001,
        convention='Two-sided; (extreme+1)/(permutations+1), unlike unseeded historical code.')
    baseline = ['minutes', 'n_ingredients']
    final = ['minutes', 'n_ingredients', 'n_steps', 'steps_per_minute']
    df['steps_per_minute'] = df.n_steps / df.minutes.replace(0, np.nan)
    for name, features in [('baseline', baseline), ('final', final)]:
        model_df = df.dropna(subset=features + ['avg_rating'])
        xtrain, xtest, ytrain, ytest = train_test_split(model_df[features], model_df.avg_rating,
                                                       test_size=0.2, random_state=42)
        pipeline = Pipeline([('scaler', StandardScaler()), ('model', LinearRegression())])
        if name == 'final':
            grid = GridSearchCV(pipeline, {'model__fit_intercept': [True, False]}, cv=5)
            grid.fit(xtrain, ytrain)
            model = grid.best_estimator_
        else:
            model = pipeline.fit(xtrain, ytrain)
        result[name] = dict(train_rows=len(xtrain), test_rows=len(xtest),
            rmse=rmse(ytest, model.predict(xtest)),
            train_mean_benchmark_rmse=rmse(ytest, np.repeat(ytrain.mean(), len(ytest))))
        if name == 'final':
            result[name]['best_params'] = grid.best_params_
            # Recovered fairness model is an unscaled LinearRegression.
            predictions = LinearRegression().fit(xtrain, ytrain).predict(xtest)
            errors = (ytest.to_numpy() - predictions) ** 2
            groups = xtest.n_ingredients.to_numpy() <= 10
            simple_rmse = float(np.sqrt(errors[groups].mean()))
            complex_rmse = float(np.sqrt(errors[~groups].mean()))
            observed_gap = simple_rmse - complex_rmse
            extreme = 0
            for _ in range(500):
                # Shuffle positionally: do not align reset labels to original row indices.
                shuffled = rng.permutation(groups)
                gap = np.sqrt(errors[shuffled].mean()) - np.sqrt(errors[~shuffled].mean())
                extreme += abs(gap) >= abs(observed_gap)
            result['fairness'] = dict(simple_rmse=simple_rmse, complex_rmse=complex_rmse,
                observed_gap=observed_gap, extreme_count=int(extreme), permutations=500,
                p_value=(int(extreme)+1)/501,
                caution='Corrected positional permutation; historical code aligns reset labels to nonconsecutive test indices. This tests one error-gap definition, not universal fairness.')
    result['model_comparison_caution'] = 'Original baseline and final models use different eligible rows because zero minutes makes steps_per_minute undefined. Their RMSE difference is not a controlled improvement estimate.'
    (ROOT / 'reports/statistical_results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
