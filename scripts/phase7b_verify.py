"""Recompute Phase 7B archive, restore, schema and Atlas evidence checks."""
import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def verify(manifest_path):
    manifest = load(manifest_path)
    source = load('evidence/phase7b_source_before.json')
    after = load('evidence/phase7b_source_after.json')
    final = load('evidence/phase7b_source_final.json')
    restored_sql = load('evidence/phase7b_restored_mariadb.json')['mariadb']
    restored_mongo = load('evidence/phase7b_restored_mongodb.json')['mongodb']
    runtime = load('evidence/phase7b_restore_runtime.json')
    atlas = load('evidence/phase7b_atlas_diff.json')
    checks = {}
    for kind in ('mariadb', 'mongodb'):
        path = ROOT / 'backups' / manifest[kind]['file_name']
        checks[f'{kind}_archive_hash'] = (path.is_file() and path.stat().st_size == manifest[kind]['bytes']
                                           and sha256(path) == manifest[kind]['sha256'])
    checks['source_sql_unchanged'] = all(all(
        source['mariadb']['tables'][name].get(key) == after['mariadb']['tables'][name].get(key)
        for key in source['mariadb']['tables'][name])
        for name in source['mariadb']['tables'])
    checks['source_sql_preserved_after_restore'] = all(
        source['mariadb']['tables'][name]['content'] == final['mariadb']['tables'][name]['content']
        for name in source['mariadb']['tables'])
    checks['source_mongo_unchanged'] = all(all(
        source['mongodb']['collections'][name][key] == after['mongodb']['collections'][name][key]
        for key in ('count', 'fingerprint_sha256', 'validator_sha256', 'indexes'))
        for name in source['mongodb']['collections'])
    checks['source_mongo_preserved_after_restore'] = all(
        source['mongodb']['collections'][name]['fingerprint_sha256'] ==
        final['mongodb']['collections'][name]['fingerprint_sha256']
        for name in source['mongodb']['collections'])
    sql = source['mariadb']
    checks['fourteen_tables'] = sql['table_count'] == restored_sql['table_count'] == 14
    checks['table_names'] = set(sql['tables']) == set(restored_sql['tables'])
    for name, expected in sql['tables'].items():
        actual = restored_sql['tables'].get(name, {})
        for key in ('content', 'primary_key', 'foreign_keys', 'unique_constraints',
                    'indexes', 'checks', 'columns', 'auto_increment_next'):
            checks[f'sql_{name}_{key}'] = expected[key] == actual.get(key)
    checks['all_tables_transactional_innodb'] = all(
        after['mariadb']['tables'][name]['storage_engine'] == 'InnoDB'
        and restored_sql['tables'][name]['storage_engine'] == 'InnoDB'
        for name in sql['tables'])
    checks['view_names'] = set(sql['views']) == set(restored_sql['views'])
    checks['view_definitions'] = sql['views'] == restored_sql['views']
    checks['view_and_advanced_queries_executed'] = (set(runtime['sql_views_executed']) ==
        {'v_branch_sales', 'v_item_sales'} and runtime['ranking_query_rows'] > 0)
    checks['auto_increment_probe'] = (runtime['auto_increment_probe']['generated_id'] >
        runtime['auto_increment_probe']['previous_max_id'] and
        runtime['auto_increment_probe']['row_rolled_back'])
    checks['constraint_rejections'] = all(runtime['constraint_rejection'].values())
    mongo = source['mongodb']
    checks['three_collections'] = (set(mongo['collection_names']) ==
        set(restored_mongo['collection_names']) == {'reviews', 'profiles', 'external_examples'})
    for name, expected in mongo['collections'].items():
        actual = restored_mongo['collections'].get(name, {})
        for key in ('count', 'fingerprint_sha256', 'validator_sha256', 'indexes',
                    'validator_matches_authoritative'):
            checks[f'mongo_{name}_{key}'] = expected[key] == actual.get(key)
    checks['yelp_1000_unique'] = (restored_mongo['collections']['external_examples']['count'] == 1000
                                  and restored_mongo['collections']['external_examples']
                                  ['dataset_summary']['unique_source_rows'] == 1000)
    checks['atlas_check_read_only'] = (atlas['read_only'] and atlas['source_unchanged_during_check']
                                      and atlas['atlas_unchanged_during_check'])
    checks['atlas_source_matches_backup'] = all(
        atlas['local_snapshot']['collections'][name]['fingerprint_sha256'] ==
        mongo['collections'][name]['fingerprint_sha256'] for name in mongo['collections'])
    result = {'checks': checks, 'passed': sum(checks.values()), 'total': len(checks),
              'all_passed': all(checks.values()),
              'table_counts': {name: row['content']['count'] for name, row in sql['tables'].items()},
              'collection_counts': {name: row['count'] for name, row in mongo['collections'].items()},
              'database_versions': {'mariadb': sql['version'], 'mongodb_local': mongo['version'],
                                    'mongodb_atlas': load('evidence/phase7b_atlas_comparison.json')
                                    ['destination_server']['version']},
              'backup': manifest, 'atlas_document_differences': atlas['document_differences']}
    target = ROOT / 'evidence' / 'phase7b_verification.json'
    target.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({'passed': result['passed'], 'total': result['total'],
                      'all_passed': result['all_passed'],
                      'failed_checks': [name for name, value in checks.items() if not value]}))
    return result['all_passed']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(0 if verify(args.manifest) else 1)
