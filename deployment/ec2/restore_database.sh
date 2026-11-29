#!/usr/bin/env bash
set -Eeuo pipefail
cd "$HOME/hawkerflow"
dc() { sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" COMPOSE_PROJECT_NAME=hawkerflow_production docker compose -f compose.production.yaml -f compose.ec2.yaml "$@"; }
dc pull mariadb
dc up -d --wait --wait-timeout 180 mariadb
sha=$(python3 -c 'import json,pathlib; print(json.loads((pathlib.Path.home()/"hawkerflow-staging/phase7b_manifest_20261129T061429Z.json").read_text())["mariadb"]["sha256"])')
sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" COMPOSE_PROJECT_NAME=hawkerflow_production \
  bash deployment/restore_mariadb_backup.sh "$HOME/hawkerflow-staging/phase7b_mariadb_20261129T061429Z.sql" "$sha"
dc run --rm --no-deps -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output evidence/phase7d_restored.json
dc run --rm --no-deps -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" app python -m scripts.audit_customer_email_reconciliation --output evidence/phase7d_customers_restored.json
python3 - <<'PY'
import json
from pathlib import Path
root, staging = Path.cwd(), Path.home()/'hawkerflow-staging'
before = json.loads((staging/'phase7d_source_before.json').read_text())
after = json.loads((root/'evidence/phase7d_restored.json').read_text())
assert len(after['mariadb']['tables']) == 14 and len(after['mariadb']['views']) == 2
assert before['mariadb']['tables'] == after['mariadb']['tables'], 'SQL records/schema/auto-increment differ'
assert before['mariadb']['views'] == after['mariadb']['views'], 'SQL views differ'
for name, original in before['mongodb']['collections'].items():
    for key in ('count','fingerprint_sha256','validator_sha256','indexes','validation_level','validation_action'):
        assert original[key] == after['mongodb']['collections'][name][key], (name,key)
original = json.loads((staging/'phase7d_customers_before.json').read_text())['customers']
current = json.loads((root/'evidence/phase7d_customers_restored.json').read_text())['customers']
assert len(current) == 50 and original == current
assert all(row['desired_email_pair'] and row['expected_name'] for row in current.values())
result = {'passed':True,'sql_tables':14,'sql_views':2,'all_records_schema_indexes_constraints_and_auto_increment_match':True,
          'all_50_reconciled_customer_account_fields_match':True,'atlas_matches_fresh_local_snapshot':True,
          'source_sql_version':before['mariadb']['version'],'target_sql_version':after['mariadb']['version'],
          'sql_row_counts':{name:table['content']['count'] for name,table in after['mariadb']['tables'].items()},
          'mongo_counts':{name:table['count'] for name,table in after['mongodb']['collections'].items()}}
(root/'evidence/phase7d_restore_verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
PY
