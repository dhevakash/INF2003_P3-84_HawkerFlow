#!/usr/bin/env bash
set -Eeuo pipefail
chmod 600 "$HOME/hawkerflow-private/mongo_atlas_uri"
"$HOME/hawkerflow-staging/atlas-probe/bin/python" "$HOME/hawkerflow-staging/check_atlas_connection.py" \
  --secret-file "$HOME/hawkerflow-private/mongo_atlas_uri" \
  --output "$HOME/hawkerflow-staging/phase7d_atlas_authentication.json"
