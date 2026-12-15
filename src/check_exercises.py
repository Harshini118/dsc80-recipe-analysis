"""Execute all read-only exercise solutions against the actual project database."""
import json
import re

import duckdb

from src.pipeline import ROOT


def main():
    text = (ROOT / 'SQL_EXERCISE_SOLUTIONS.sql').read_text()
    groups = re.split(r'-- Exercise (\d+):', text)
    results = {}
    with duckdb.connect(str(ROOT / 'data/processed/recipes.duckdb'), read_only=True) as con:
        for index in range(1, len(groups), 2):
            number, body = groups[index], groups[index+1]
            # Strip the explanatory first line left after splitting its comment prefix.
            statements = body.split('\n', 1)[1]
            outputs = []
            for statement in statements.split(';'):
                if statement.strip():
                    frame = con.execute(statement).df()
                    outputs.append(json.loads(frame.to_json(orient='records')))
            results[number] = outputs
    coverage = results['2'][0][0]
    if coverage['source_interactions'] != coverage['matched_interactions'] + coverage['unmatched_interactions']:
        raise ValueError('Exercise 2: interaction coverage does not reconcile')
    if results['3'][0]:
        raise ValueError('Exercise 3: duplicate recipe IDs found')
    if len(results) != 10:
        raise ValueError('Expected ten exercise groups')
    path = ROOT / 'reports/sql_exercise_results.json'
    path.write_text(json.dumps(results, indent=2) + '\n')
    print(f'Executed all 10 exercise solutions ({sum(map(len, results.values()))} SELECT statements): {path}')


if __name__ == '__main__':
    main()
