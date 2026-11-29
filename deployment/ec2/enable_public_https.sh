#!/usr/bin/env bash
set -Eeuo pipefail
cd "$HOME/hawkerflow"
python3 - <<'PY'
import json
from pathlib import Path
r=json.loads(Path('evidence/phase7e_account_rotation.json').read_text())
assert r['passed'] and r['accounts_rotated']==r['obsolete_tokens_rejected']==54
PY
sudo openssl x509 -in /etc/letsencrypt/live/hawkerflow-ip/cert.pem -noout -checkend 86400
sudo openssl verify -CApath /etc/ssl/certs -untrusted /etc/letsencrypt/live/hawkerflow-ip/chain.pem \
  -purpose sslserver -verify_ip 3.27.224.75 /etc/letsencrypt/live/hawkerflow-ip/cert.pem
test "$(curl --silent --output /dev/null --write-out '%{http_code}' http://127.0.0.1:8080/api/ready)" = 200
sudo install -m 0644 deployment/nginx/hawkerflow-ip.conf /etc/nginx/sites-available/hawkerflow
sudo ln -s /etc/nginx/sites-available/hawkerflow /etc/nginx/sites-enabled/hawkerflow
sudo unlink /etc/nginx/sites-enabled/hawkerflow-holding
if ! sudo nginx -t; then
    sudo unlink /etc/nginx/sites-enabled/hawkerflow
    sudo ln -s /etc/nginx/sites-available/hawkerflow-holding /etc/nginx/sites-enabled/hawkerflow-holding
    exit 1
fi
sudo systemctl reload nginx
curl --fail --silent --output /dev/null https://3.27.224.75/
echo 'Public HTTPS enabled; trusted certificate and private readiness checks passed.'
