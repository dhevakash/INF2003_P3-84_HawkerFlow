#!/usr/bin/env bash
set -Eeuo pipefail
cd "$HOME/hawkerflow"
dc() { sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" COMPOSE_PROJECT_NAME=hawkerflow_production docker compose -f compose.production.yaml -f compose.ec2.yaml "$@"; }
dc up -d --no-build --wait --wait-timeout 180 app
curl --fail --silent --output /dev/null http://127.0.0.1:8080/api/ready
dc run --rm --no-deps -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" app python -m scripts.verify_ec2_operations --base-url http://app:8000 --output evidence/phase7d_api_checks.json
dc run --rm --no-deps -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" app python -m scripts.verify_phase5c_atlas_app --base-url http://app:8000 --output evidence/phase7d_atlas_api_checks.json
dc run --rm --no-deps -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output evidence/phase7d_production_final.json
python3 - <<'PY'
import json
from pathlib import Path
root = Path.cwd()
before = json.loads((root/'evidence/phase7d_restored.json').read_text())
after = json.loads((root/'evidence/phase7d_production_final.json').read_text())
assert before['mariadb']['tables'] == after['mariadb']['tables']
assert before['mariadb']['views'] == after['mariadb']['views']
for name, original in before['mongodb']['collections'].items():
    for key in ('count','fingerprint_sha256','validator_sha256','indexes','validation_level','validation_action'):
        assert original[key] == after['mongodb']['collections'][name][key], (name,key)
print('All restored SQL records/metadata and Atlas application documents preserved after smoke tests.')
PY
