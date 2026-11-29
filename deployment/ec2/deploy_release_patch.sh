#!/usr/bin/env bash
set -Eeuo pipefail
cd "$HOME/hawkerflow"
dc() { sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" COMPOSE_PROJECT_NAME=hawkerflow_production docker compose -f compose.production.yaml -f compose.ec2.yaml "$@"; }
dc build app
dc up -d --no-build --wait --wait-timeout 120 app
sudo install -m 0644 deployment/nginx/hawkerflow-ip.conf /etc/nginx/sites-available/hawkerflow
sudo nginx -t
sudo systemctl reload nginx
curl --fail --silent --output /dev/null http://127.0.0.1:8080/api/ready
echo 'Release compatibility patch deployed; database volume unchanged.'
