#!/usr/bin/env bash
set -Eeuo pipefail
cd "$HOME/hawkerflow"
dc() { sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" COMPOSE_PROJECT_NAME=hawkerflow_production docker compose -f compose.production.yaml -f compose.ec2.yaml "$@"; }
dc config --quiet
dc build --pull app
dc run --rm --no-deps app python -m pip check
dc run --rm --no-deps app python -c 'import platform,greenlet,pydantic_core,pymongo,sqlalchemy; assert platform.machine() in ("aarch64","arm64"); print("Native ARM64 imports passed")'
dc run --rm --no-deps -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" app python -c 'import json; from pathlib import Path; from app.nosql import mongo_db; from scripts.migrate_mongo_atlas import snapshot; data=snapshot(mongo_db()); Path("/code/evidence/phase7d_atlas_before.json").write_text(json.dumps(data,indent=2,default=str)); print("Read-only Atlas snapshot collected")'
