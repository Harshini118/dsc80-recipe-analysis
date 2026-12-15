"""Run with python -m src.pipeline. SQL owns transforms; pandas checks independently."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXPORTS = ('recipe_metrics', 'segment_metrics', 'dashboard_kpis', 'rating_distribution')


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as file:
        for block in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


class Checks:
    def __init__(self):
        self.rows = []

    def check(self, name, condition, detail):
        self.rows.append(dict(check=name, status='PASS' if bool(condition) else 'FAIL', detail=str(detail)))

    def note(self, name, detail, status='INFO'):
        self.rows.append(dict(check=name, status=status, detail=str(detail)))

    @property
    def failed(self):
        return any(row['status'] == 'FAIL' for row in self.rows)

    def write(self, directory, metadata):
        directory.mkdir(parents=True, exist_ok=True)
        result = dict(metadata, checks=self.rows,
                      passed=sum(r['status'] == 'PASS' for r in self.rows),
                      failed=sum(r['status'] == 'FAIL' for r in self.rows))
        (directory / 'validation.json').write_text(json.dumps(result, indent=2, default=str) + '\n')
        lines = ['# Data validation report', '', f"Run: {metadata['run_utc']}", '',
                 f"**{result['passed']} passed; {result['failed']} failed.**", '',
                 '| Status | Check | Evidence |', '| --- | --- | --- |']
        for row in self.rows:
            safe = lambda s: str(s).replace('|', '/').replace('\n', ' ')
            lines.append(f"| {row['status']} | {safe(row['check'])} | {safe(row['detail'])} |")
        lines += ['', 'Source hashes, dependency versions, and output hashes are in `validation.json`.',
                  'Historical statistical results are audited separately in `repository_audit.md`.']
        (directory / 'validation.md').write_text('\n'.join(lines) + '\n')


def sql(con, filename):
    con.execute((ROOT / 'sql' / filename).read_text())


def equal_frames(checks, name, actual, expected, sort):
    try:
        pd.testing.assert_frame_equal(
            actual.sort_values(sort).reset_index(drop=True),
            expected.sort_values(sort).reset_index(drop=True),
            check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)
    except AssertionError as exc:
        checks.check(name, False, str(exc)[:1200])
    else:
        checks.check(name, True, f'{len(actual):,} rows; numeric tolerance 1e-12; nulls included')


def pandas_reference(recipes_path, interactions_path):
    # Same empty-cell convention as DuckDB; strings such as "NA" stay text.
    r = pd.read_csv(recipes_path, keep_default_na=False, na_values=[''],
                    usecols=['id', 'name', 'minutes', 'n_ingredients', 'n_steps', 'submitted'])
    i = pd.read_csv(interactions_path, keep_default_na=False, na_values=[''],
                    usecols=['user_id', 'recipe_id', 'rating'])
    i['clean_rating'] = i['rating'].replace(0, float('nan'))
    grouped = i.groupby('recipe_id').agg(
        interaction_count=('rating', 'size'), valid_rating_count=('clean_rating', 'count'),
        avg_rating=('clean_rating', 'mean'), rating_sum=('clean_rating', 'sum'))
    grouped['zero_rating_count'] = i['rating'].eq(0).groupby(i['recipe_id']).sum()
    p = r.rename(columns={'id': 'recipe_id'}).merge(grouped, on='recipe_id', how='left', validate='one_to_one')
    for col in ['interaction_count', 'valid_rating_count', 'zero_rating_count', 'rating_sum']:
        p[col] = p[col].fillna(0)
    p['missing_rating_flag'] = p['avg_rating'].isna().astype(int)
    p['ingredient_group'] = pd.cut(p['n_ingredients'], [0, 5, 10, 15, 20, float('inf')],
        labels=['0-5', '6-10', '11-15', '16-20', '20+']).astype('string').fillna('Unclassified')
    return p, i


def run(recipes_path, interactions_path, output, strict_source=True):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    reports = output / 'reports'
    export_dir = output / 'tableau' / 'exports'
    export_dir.mkdir(parents=True, exist_ok=True)
    checks = Checks()
    metadata = dict(run_utc=datetime.now(timezone.utc).isoformat(),
                    mode='official course data' if strict_source else 'test fixture (not portfolio results)',
                    dependencies={k: importlib.metadata.version(k) for k in ['duckdb', 'pandas']})
    db = output / 'data' / 'processed' / 'recipes.duckdb'
    db.parent.mkdir(parents=True, exist_ok=True)
    # Build to a temporary DB. A failed run never replaces a working database.
    temp = db.with_name('recipes.build.duckdb')
    if temp.exists():
        temp.unlink()
    con = duckdb.connect(str(temp))
    try:
        inputs = {'RAW_recipes.csv': Path(recipes_path), 'interactions.csv': Path(interactions_path)}
        metadata['sources'] = {name: dict(sha256=sha256(path), bytes=path.stat().st_size)
                               for name, path in inputs.items()}
        if strict_source:
            manifest = json.loads((ROOT / 'data' / 'source_manifest.json').read_text())
            for name in inputs:
                checks.check(f'Source identity: {name}',
                             metadata['sources'][name]['sha256'] == manifest['files'][name]['sha256'],
                             metadata['sources'][name]['sha256'])
        # Import separately because each CSV path is a bound SQL parameter.
        statements = (ROOT / 'sql' / '01_import.sql').read_text().split(';')
        parameters = iter([str(Path(recipes_path).resolve()), str(Path(interactions_path).resolve())])
        for statement in statements:
            if statement.strip():
                con.execute(statement, [next(parameters)] if '?' in statement else None)
        sql(con, '02_quality.sql')
        count = lambda query: con.execute(query).fetchone()[0]
        nr, ni = count('SELECT COUNT(*) FROM recipes'), count('SELECT COUNT(*) FROM interactions')
        if strict_source:
            for table, observed, file in [('recipes', nr, 'RAW_recipes.csv'), ('interactions', ni, 'interactions.csv')]:
                expected = manifest['files'][file]['rows']
                checks.check(f'Original {table} row count', observed == expected, f'observed={observed:,}; reference={expected:,}')
        checks.check('Recipe IDs unique and nonmissing', count('SELECT COUNT(*) FROM duplicate_recipe_ids') == 0
                     and count('SELECT COUNT(*) FROM recipes WHERE recipe_id IS NULL') == 0, f'{nr:,} recipes')
        for table in ['raw_recipes', 'raw_interactions']:
            duplicates = count(f'SELECT COUNT(*) FROM {table}') - count(f'SELECT COUNT(*) FROM (SELECT DISTINCT * FROM {table})')
            checks.check(f'Full-row duplicates: {table}', duplicates == 0, f'{duplicates:,} duplicate rows; no automatic deduplication')
            columns = con.execute(f'DESCRIBE {table}').fetchall()
            profile = []
            for column, dtype, *_ in columns:
                # Names come from DESCRIBE; double-quote to handle CSV column names safely.
                quoted = '"' + column.replace('"', '""') + '"'
                profile.append(dict(column=column, raw_type=dtype,
                                    missing=count(f'SELECT COUNT(*) FROM {table} WHERE {quoted} IS NULL')))
            metadata.setdefault('column_profiles', {})[table] = profile
        for table in ['recipes', 'interactions']:
            metadata.setdefault('typed_schemas', {})[table] = con.execute(f'DESCRIBE {table}').fetchall()
        checks.check('Required recipe features complete and nonnegative', count('''SELECT COUNT(*) FROM recipes WHERE
            minutes IS NULL OR n_ingredients IS NULL OR n_steps IS NULL
            OR minutes < 0 OR n_ingredients < 0 OR n_steps < 0''') == 0, 'minutes, n_ingredients, n_steps')
        checks.check('Interaction identifiers and dates complete', count('''SELECT COUNT(*) FROM interactions
            WHERE user_id IS NULL OR recipe_id IS NULL OR interaction_date IS NULL''') == 0, f'{ni:,} rows inspected')
        checks.check('Rating domain', count('''SELECT COUNT(*) FROM interactions
            WHERE raw_rating IS NOT NULL AND (raw_rating < 0 OR raw_rating > 5 OR raw_rating != floor(raw_rating))''') == 0,
            'Only integer ratings 0 through 5 or missing permitted')
        checks.check('Zero ratings converted, positive ratings preserved', count('''SELECT COUNT(*) FROM interactions
            WHERE (raw_rating = 0 AND rating IS NOT NULL) OR
            (raw_rating > 0 AND rating IS DISTINCT FROM raw_rating) OR
            (raw_rating IS NULL AND rating IS NOT NULL)''') == 0,
            f"zero ratings={count('SELECT COUNT(*) FROM interactions WHERE raw_rating=0'):,}")
        checks.note('Repeated user/recipe pairs', f"{count('SELECT COUNT(*) FROM duplicate_interaction_pairs'):,} pairs; retained, not assumed duplicates")
        if checks.failed:
            raise ValueError('Source validation failed; see reports/validation.md')
        con.execute('ALTER TABLE recipes ADD PRIMARY KEY (recipe_id)')
        sql(con, '03_recipe_metrics.sql')
        sql(con, '04_dashboard.sql')
        actual = con.execute('SELECT * FROM recipe_metrics ORDER BY recipe_id').df()
        p, i = pandas_reference(recipes_path, interactions_path)
        cols = ['recipe_id', 'interaction_count', 'valid_rating_count', 'avg_rating', 'rating_sum',
                'zero_rating_count', 'missing_rating_flag', 'ingredient_group']
        equal_frames(checks, 'SQL vs pandas: every recipe', actual[cols], p[cols], ['recipe_id'])
        expected_segments = p.groupby('ingredient_group', observed=True).agg(
            recipe_count=('recipe_id', 'size'), rated_recipe_count=('avg_rating', 'count'),
            missing_rating_count=('missing_rating_flag', 'sum'), avg_recipe_rating=('avg_rating', 'mean'),
            matched_interactions=('interaction_count', 'sum'), valid_rating_count=('valid_rating_count', 'sum'),
            rating_sum=('rating_sum', 'sum')).reset_index()
        expected_segments['missing_rating_pct'] = 100 * expected_segments['missing_rating_count'] / expected_segments['recipe_count']
        expected_segments['interaction_weighted_rating'] = (expected_segments['rating_sum'] /
            expected_segments['valid_rating_count'].replace(0, float('nan')))
        expected_segments = expected_segments.drop(columns='rating_sum')
        seg = con.execute('SELECT * FROM segment_metrics').df()
        equal_frames(checks, 'SQL vs pandas: all segment metrics', seg[expected_segments.columns], expected_segments, ['ingredient_group'])
        unmatched = count('SELECT COUNT(*) FROM unmatched_interactions')
        matched = int(actual.interaction_count.sum())
        expected_matched = int(i.recipe_id.isin(p.recipe_id).sum())
        checks.check('Interaction join reconciles without fanout', matched == expected_matched and matched + unmatched == ni,
                     f'{matched:,} matched + {unmatched:,} outside recipe subset = {ni:,} source rows')
        checks.check('Recipe join retains one row per recipe', len(actual) == nr and actual.recipe_id.is_unique, f'{len(actual):,} rows')
        checks.check('Missing means exactly no valid ratings', actual.avg_rating.isna().equals(actual.valid_rating_count.eq(0)),
                     f'{int(actual.avg_rating.isna().sum()):,} missing recipe averages')
        checks.check('All recipes assigned an original segment', not actual.ingredient_group.eq('Unclassified').any(),
                     'Original pd.cut excludes n_ingredients=0; never silently include it')
        values = [None, -1, 0, 1, 5, 6, 10, 11, 15, 16, 20, 21, 100]
        expected = ['Unclassified'] * 3 + ['0-5', '0-5', '6-10', '6-10', '11-15', '11-15', '16-20', '16-20', '20+', '20+']
        labels = [con.execute('SELECT complexity_segment(?)', [v]).fetchone()[0] for v in values]
        checks.check('Every segment boundary, zero, negative and null', labels == expected, f'{list(zip(values, labels))}')
        kpis = con.execute('SELECT * FROM dashboard_kpis').df().iloc[0]
        checks.check('Global KPI means and missingness reconcile',
            abs(kpis.avg_recipe_rating - p.avg_rating.mean()) < 1e-12
            and kpis.missing_rating_count == p.avg_rating.isna().sum()
            and abs(kpis.missing_rating_pct - 100 * p.avg_rating.isna().mean()) < 1e-12,
            f'mean={kpis.avg_recipe_rating:.12f}; missing={int(kpis.missing_rating_count):,} ({kpis.missing_rating_pct:.9f}%)')
        checks.note('Missing-rating breakdown',
            f"{count('SELECT COUNT(*) FROM recipe_metrics WHERE interaction_count=0'):,} recipes with no interactions; "
            f"{count('SELECT COUNT(*) FROM recipe_metrics WHERE interaction_count>0 AND valid_rating_count=0'):,} with interactions but no valid star ratings")
        checks.note('Preparation-time outliers retained',
            f"{count('SELECT COUNT(*) FROM recipes WHERE minutes=0'):,} zero-minute recipes; "
            f"{count('SELECT COUNT(*) FROM recipes WHERE minutes>1440'):,} over 1 day; "
            f"maximum={count('SELECT MAX(minutes) FROM recipes'):,} minutes")
        checks.check('Distribution conserves all recipes', count('SELECT SUM(recipe_count) FROM rating_distribution') == nr,
                     'Includes a separate Missing bin')
        reports.mkdir(parents=True, exist_ok=True)
        (reports / 'column_profiles.json').write_text(json.dumps(dict(raw=metadata['column_profiles'], typed=metadata['typed_schemas']), indent=2)+'\n')
        # Round-trip every export, including all rows and columns, before publishing.
        staging = export_dir / '.staging'
        staging.mkdir(exist_ok=True)
        metadata['exports'] = {}
        for table in EXPORTS:
            order = 'recipe_id' if table == 'recipe_metrics' else ('ingredient_group' if table == 'segment_metrics' else 'rating_bin' if table == 'rating_distribution' else 'total_recipes')
            frame = con.execute(f'SELECT * FROM {table} ORDER BY {order}').df()
            path = staging / f'{table}.csv'
            frame.to_csv(path, index=False, float_format='%.15g', date_format='%Y-%m-%d')
            loaded = pd.read_csv(path, keep_default_na=False, na_values=[''])
            # CSV stores dates as strings; normalize only date representation.
            for col in frame.columns:
                if pd.api.types.is_datetime64_any_dtype(frame[col]):
                    frame[col] = frame[col].dt.strftime('%Y-%m-%d')
            equal_frames(checks, f'Export round-trip: {table}', loaded, frame, [order])
            metadata['exports'][table] = dict(rows=len(loaded), sha256=sha256(path))
        if checks.failed:
            raise ValueError('Reconciliation failed; see reports/validation.md')
        metadata['kpis'] = {k: v.item() if hasattr(v, 'item') else v for k, v in kpis.items()}
        metadata['segment_spread'] = float(seg.avg_recipe_rating.max() - seg.avg_recipe_rating.min())
        lines = ['# Verified findings', '', 'Generated by `python -m src.pipeline` from the source CSVs.', '',
                 f'- Recipes: {nr:,}; source interactions: {ni:,}.',
                 f'- Matched interactions: {matched:,}; interactions outside the recipe subset: {unmatched:,}.',
                 f'- Mean of rated recipe averages: {kpis.avg_recipe_rating:.12f}.',
                 f'- Missing recipe averages: {int(kpis.missing_rating_count):,} ({kpis.missing_rating_pct:.9f}%).',
                 f"- Maximum minus minimum segment mean: {metadata['segment_spread']:.12f} points.", '',
                 '| Original label | All recipes | Rated recipes | Missing recipes | Mean rating |',
                 '| --- | ---: | ---: | ---: | ---: |']
        for label in ['0-5', '6-10', '11-15', '16-20', '20+']:
            group_rows = seg.loc[seg.ingredient_group.eq(label)]
            if group_rows.empty:
                continue
            row = group_rows.iloc[0]
            lines.append(f'| {label} | {int(row.recipe_count):,} | {int(row.rated_recipe_count):,} | {int(row.missing_rating_count):,} | {row.avg_recipe_rating:.9f} |')
        lines += ['', '`0-5` means (0,5]; `20+` means (20,infinity), matching the recovered notebook.',
                  'These are descriptive associations. Statistical results and limitations are documented separately.']
        con.close()
        temp.replace(db)
        for table in EXPORTS:
            (staging / f'{table}.csv').replace(export_dir / f'{table}.csv')
        staging.rmdir()
        (reports / 'findings.md').write_text('\n'.join(lines) + '\n')
        return metadata
    except Exception as exc:
        checks.check('Pipeline completed', False, f'{type(exc).__name__}: {exc}')
        raise
    finally:
        con.close()
        checks.write(reports, metadata)
        if temp.exists():
            temp.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recipes', type=Path, default=ROOT / 'data/raw/RAW_recipes.csv')
    parser.add_argument('--interactions', type=Path, default=ROOT / 'data/raw/interactions.csv')
    parser.add_argument('--output', type=Path, default=ROOT)
    args = parser.parse_args()
    result = run(args.recipes, args.interactions, args.output)
    print(json.dumps(dict(kpis=result['kpis'], segment_spread=result['segment_spread']), indent=2))
    print(f'Validation report: {args.output / "reports/validation.md"}')


if __name__ == '__main__':
    main()
