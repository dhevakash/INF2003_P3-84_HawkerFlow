"""Read-only preservation check after Phase 3 schema synchronisation.

Compare every pre-existing SQL column and every MongoDB document with the saved
before-state fingerprints. New columns are checked separately, since SELECT *
fingerprints necessarily change when a column is added.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

from sqlalchemy import CheckConstraint, UniqueConstraint, inspect, text
from sqlalchemy.dialects import mysql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import engine
from app.models import Base
from app.nosql import mongo_db
from scripts.integrate_datasets import fingerprint

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'database/documentation'


def main():
    before = json.loads((DOCS/'phase3-before-records.json').read_text())
    before_schema = json.loads((DOCS/'phase3-before-schema-audit.json').read_text())
    after_schema = json.loads((DOCS/'phase3-after-schema-audit.json').read_text())
    assert after_schema['sql_differences'] == []
    assert set(before['sql']) == set(after_schema['tables'])
    sql_results = {}
    type_differences = {}
    extra_columns = {}
    extra_constraints = {}
    dialect = mysql.dialect()
    def comparable(value):
        return (str(value).upper().replace(' ', '').replace('NUMERIC(', 'DECIMAL(')
                .replace('BOOL', 'TINYINT').replace('TINYINT(1)', 'TINYINT'))
    for name, table in Base.metadata.tables.items():
        observed = {col['name']:col for col in after_schema['tables'][name]['columns']}
        extra_columns[name] = sorted(set(observed)-set(table.c.keys()))
        observed_meta = after_schema['tables'][name]
        expected_checks = {constraint.name for constraint in table.constraints if isinstance(constraint, CheckConstraint)}
        actual_checks = {constraint['name'] for constraint in observed_meta['checks']}
        expected_unique = {tuple(constraint.columns.keys()) for constraint in table.constraints
                           if isinstance(constraint, UniqueConstraint)}
        actual_unique = {tuple(constraint['column_names']) for constraint in observed_meta['unique_constraints']}
        expected_fks = {(fk.parent.name, fk.column.table.name, fk.column.name) for fk in table.foreign_keys}
        actual_fks = {(tuple(fk['constrained_columns'])[0], fk['referred_table'], tuple(fk['referred_columns'])[0])
                      for fk in observed_meta['foreign_keys']}
        extra_constraints[name] = {'checks':sorted(actual_checks-expected_checks),
                                   'unique':sorted(actual_unique-expected_unique),
                                   'foreign_keys':sorted(actual_fks-expected_fks)}
        for column in table.columns:
            if column.name in observed:
                expected_type = comparable(column.type.compile(dialect=dialect))
                actual_type = comparable(observed[column.name]['type'])
                if expected_type != actual_type:
                    type_differences[f'{name}.{column.name}'] = {'declared':expected_type,'observed':actual_type}
    assert not any(extra_columns.values()), extra_columns
    assert not type_differences, type_differences
    assert not any(any(group for group in row.values()) for row in extra_constraints.values()), extra_constraints
    with engine.connect() as connection:
        preparer = connection.dialect.identifier_preparer
        for name, saved in before['sql'].items():
            old_columns = [column['name'] for column in before_schema['tables'][name]['columns']]
            statement = 'SELECT '+','.join(preparer.quote(col) for col in old_columns)+' FROM '+preparer.quote(name)
            now = fingerprint(connection.execute(text(statement)).mappings())
            sql_results[name] = {'before': saved, 'after_on_original_columns': now, 'preserved': now == saved}
        additions = {
            'branch_stock.reorder_level': connection.execute(text('SELECT COUNT(*) FROM branch_stock WHERE reorder_level <> 0 OR reorder_level IS NULL')).scalar_one(),
            'stock_receipts.reference': connection.execute(text("SELECT COUNT(*) FROM stock_receipts WHERE reference <> '' OR reference IS NULL")).scalar_one(),
            'stock_receipts.new_nullable_fields': connection.execute(text('SELECT COUNT(*) FROM stock_receipts WHERE request_key IS NOT NULL OR request_hash IS NOT NULL OR balance_after IS NOT NULL')).scalar_one(),
        }
    db = mongo_db()
    mongo_results = {}
    for name, saved in {**before['mongo'], 'external_examples':before['external_examples']}.items():
        now = fingerprint(db[name].find({}))
        mongo_results[name] = {'before': saved, 'after': now, 'preserved': now == saved}
    assert all(row['preserved'] for row in sql_results.values())
    assert all(row['preserved'] for row in mongo_results.values())
    assert all(value == 0 for value in additions.values())
    assert all(row.get('validator_matches') and not row.get('missing_indexes')
               for row in after_schema['mongo'].values())
    result = {'checked_at': datetime.now(timezone.utc).isoformat(),
              'method': 'Read-only full-record SHA-256 fingerprints of all original SQL columns and all MongoDB documents',
              'preserved': True, 'sql':sql_results, 'mongo':mongo_results,
              'unexpected_sql_columns':extra_columns, 'unexpected_sql_constraints':extra_constraints,
              'sql_type_differences':type_differences,
              'new_column_nondefault_rows':additions,
              'sql_schema_matches_model':True, 'mongo_validators_and_declared_indexes_match':True}
    path = DOCS/'phase3-preservation.json'
    path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'preserved':True,'sql_tables':len(sql_results),
                      'mongo_collections':len(mongo_results),
                      'new_column_nondefault_rows':additions}))


if __name__ == '__main__':
    main()
