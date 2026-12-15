"""Small synthetic fixtures test behavior; never presented as portfolio findings."""
import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from src.pipeline import ROOT, run


@pytest.fixture
def inputs(tmp_path):
    recipes = pd.DataFrame({
        'id': [1, 2, 3, 4, 5, 6], 'name': ['NA', 'b', 'c', 'd', 'e', None],
        'minutes': [0, 10, 30, 60, 120, 2000], 'n_ingredients': [5, 6, 11, 16, 20, 21],
        'n_steps': [1, 2, 3, 4, 5, 6], 'submitted': ['2008-01-01'] * 6})
    interactions = pd.DataFrame({
        'user_id': [10, 11, 12, 13, 14, 15, 16], 'recipe_id': [1, 1, 2, 3, 4, 6, 999],
        'date': ['2009-01-01'] * 7, 'rating': [0, 4, 5, 0, 2, 3, 1],
        'review': ['ok', 'ok', 'ok', None, 'ok', 'ok', 'outside subset']})
    rp, ip = tmp_path / 'recipes.csv', tmp_path / 'interactions.csv'
    recipes.to_csv(rp, index=False)
    interactions.to_csv(ip, index=False)
    return rp, ip, tmp_path / 'result'


def test_full_pipeline_against_hand_calculated_oracle(inputs):
    rp, ip, output = inputs
    metadata = run(rp, ip, output, strict_source=False)
    with duckdb.connect(str(output / 'data/processed/recipes.duckdb')) as con:
        rows = con.execute('SELECT recipe_id, avg_rating, interaction_count, valid_rating_count FROM recipe_metrics ORDER BY recipe_id').fetchall()
        assert rows == [(1, 4., 2, 1), (2, 5., 1, 1), (3, None, 1, 0),
                        (4, 2., 1, 1), (5, None, 0, 0), (6, 3., 1, 1)]
        assert con.execute("SELECT name FROM recipes WHERE recipe_id=1").fetchone()[0] == 'NA'
    assert metadata['kpis']['avg_recipe_rating'] == 3.5
    assert metadata['kpis']['missing_rating_pct'] == pytest.approx(100/3)
    assert metadata['kpis']['matched_interactions'] == 6
    assert metadata['kpis']['unmatched_interactions'] == 1
    report = json.loads((output / 'reports/validation.json').read_text())
    assert report['failed'] == 0


@pytest.mark.parametrize('values, expected', [
    ([None, -1, 0], ['Unclassified'] * 3),
    ([1, 5, 6, 10, 11, 15, 16, 20, 21], ['0-5', '0-5', '6-10', '6-10', '11-15', '11-15', '16-20', '16-20', '20+'])])
def test_original_boundaries(values, expected):
    with duckdb.connect() as con:
        statement = (ROOT / 'sql/03_recipe_metrics.sql').read_text().split(';')[0]
        con.execute(statement)
        assert [con.execute('SELECT complexity_segment(?)', [v]).fetchone()[0] for v in values] == expected


@pytest.mark.parametrize('problem', ['duplicate_id', 'missing_id', 'duplicate_interaction',
                                    'bad_rating', 'missing_interaction_id', 'negative_minutes', 'unclassified'])
def test_reject_bad_data_and_preserve_last_successful_outputs(inputs, problem):
    rp, ip, output = inputs
    run(rp, ip, output, strict_source=False)
    db_bytes = (output / 'data/processed/recipes.duckdb').read_bytes()
    csv_bytes = (output / 'tableau/exports/recipe_metrics.csv').read_bytes()
    r, i = pd.read_csv(rp), pd.read_csv(ip)
    if problem == 'duplicate_id':
        r.loc[1, 'id'] = 1
    elif problem == 'missing_id':
        r.loc[1, 'id'] = float('nan')
    elif problem == 'duplicate_interaction':
        i = pd.concat([i, i.iloc[[0]]], ignore_index=True)
    elif problem == 'bad_rating':
        i.loc[0, 'rating'] = 6
    elif problem == 'missing_interaction_id':
        i.loc[0, 'recipe_id'] = float('nan')
    elif problem == 'negative_minutes':
        r.loc[0, 'minutes'] = -1
    elif problem == 'unclassified':
        r.loc[0, 'n_ingredients'] = 0
    r.to_csv(rp, index=False)
    i.to_csv(ip, index=False)
    with pytest.raises(Exception):
        run(rp, ip, output, strict_source=False)
    assert (output / 'data/processed/recipes.duckdb').read_bytes() == db_bytes
    assert (output / 'tableau/exports/recipe_metrics.csv').read_bytes() == csv_bytes
    assert json.loads((output / 'reports/validation.json').read_text())['failed'] > 0


def test_wrong_source_identity_fails(inputs):
    rp, ip, output = inputs
    with pytest.raises(ValueError):
        run(rp, ip, output)
    report = json.loads((output / 'reports/validation.json').read_text())
    assert any(r['check'].startswith('Source identity') and r['status'] == 'FAIL' for r in report['checks'])


def test_malformed_schema_has_failure_report(inputs):
    rp, ip, output = inputs
    pd.DataFrame({'wrong': [1]}).to_csv(rp, index=False)
    with pytest.raises(Exception):
        run(rp, ip, output, strict_source=False)
    assert 'Pipeline completed' in (output / 'reports/validation.md').read_text()


def test_detect_corrupt_export(inputs, monkeypatch):
    rp, ip, output = inputs
    original = pd.DataFrame.to_csv
    def corrupt(frame, path, *args, **kwargs):
        if Path(path).name == 'recipe_metrics.csv':
            frame = frame.copy()
            frame.loc[0, 'avg_rating'] = 1.0
        return original(frame, path, *args, **kwargs)
    monkeypatch.setattr(pd.DataFrame, 'to_csv', corrupt)
    with pytest.raises(ValueError):
        run(rp, ip, output, strict_source=False)
    assert 'FAIL | Export round-trip: recipe_metrics' in (output / 'reports/validation.md').read_text()


def test_detect_sql_pandas_disagreement(inputs, monkeypatch):
    import src.pipeline as pipeline
    original = pipeline.pandas_reference
    def changed(*args):
        p, i = original(*args)
        p.loc[0, 'avg_rating'] = 1.0
        return p, i
    monkeypatch.setattr(pipeline, 'pandas_reference', changed)
    with pytest.raises(ValueError):
        run(*inputs, strict_source=False)
    assert 'FAIL | SQL vs pandas: every recipe' in (inputs[2] / 'reports/validation.md').read_text()


def test_real_course_data_validation():
    report_path = ROOT / 'reports/validation.json'
    database = ROOT / 'data/processed/recipes.duckdb'
    source_files = [ROOT / 'data/raw/RAW_recipes.csv', ROOT / 'data/raw/interactions.csv']
    if not all(p.exists() for p in [report_path, database, *source_files]):
        pytest.skip('Run python -m src.pipeline for the integration validation first')
    report = json.loads(report_path.read_text())
    assert report['mode'] == 'official course data'
    assert report['failed'] == 0
    # A stored PASS is insufficient: outputs must still match their recorded hashes.
    from src.pipeline import sha256
    for path in source_files:
        assert sha256(path) == report['sources'][path.name]['sha256']
    for table, info in report['exports'].items():
        assert sha256(ROOT / f'tableau/exports/{table}.csv') == info['sha256']
    with duckdb.connect(str(database), read_only=True) as con:
        assert con.execute('SELECT COUNT(*) FROM recipe_metrics').fetchone()[0] == report['kpis']['total_recipes']
        assert con.execute('SELECT COUNT(*) FROM interactions').fetchone()[0] == report['kpis']['total_source_interactions']


def test_original_report_and_plotly_files_are_preserved():
    from src.pipeline import sha256
    hashes = json.loads((ROOT / 'reports/original_assets.json').read_text())
    for file, digest in hashes.items():
        assert sha256(ROOT / file) == digest
