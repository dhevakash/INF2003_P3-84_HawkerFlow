#!/usr/bin/env bash
set -Eeuo pipefail
cd "$HOME/hawkerflow"
dc() { sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" COMPOSE_PROJECT_NAME=hawkerflow_production docker compose -f compose.production.yaml -f compose.ec2.yaml "$@"; }
snapshot() { dc run --rm --no-deps -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output "evidence/$1"; }
snapshot phase7e_pre_restart.json
dc restart app
for attempt in $(seq 1 30); do
  if curl --fail --silent --output /dev/null http://127.0.0.1:8080/api/ready; then break; fi
  sleep 1
done
curl --fail --silent --output /dev/null http://127.0.0.1:8080/api/ready
snapshot phase7e_post_restart.json
python3 - <<'PY'
import json
from datetime import datetime,timezone
from pathlib import Path
p=Path('evidence')
a=json.loads((p/'phase7e_pre_restart.json').read_text())
b=json.loads((p/'phase7e_post_restart.json').read_text())
assert a['mariadb']['tables']==b['mariadb']['tables'] and a['mariadb']['views']==b['mariadb']['views']
assert a['mongodb']['collections']==b['mongodb']['collections']
r={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'passed':True,'all_sql_records_metadata_and_views_preserved':True,'all_mongo_documents_validators_indexes_preserved':True,'private_readiness_after_restart':200}
(p/'phase7e_restart_verification.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps(r))
PY
