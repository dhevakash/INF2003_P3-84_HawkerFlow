#!/usr/bin/env bash
set -Eeuo pipefail
cd "$HOME/hawkerflow"
sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" COMPOSE_PROJECT_NAME=hawkerflow_production \
  docker compose -f compose.production.yaml -f compose.ec2.yaml run --rm --no-deps \
  -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" \
  -v "$HOME/hawkerflow-private:/run/hawkerflow-private:ro" app \
  python -m scripts.verify_release_preservation --private-directory /run/hawkerflow-private --evidence-directory evidence
