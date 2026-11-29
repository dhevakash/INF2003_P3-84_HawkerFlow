#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
test "$(id -u)" -ne 0
install -d -m 700 "$HOME/hawkerflow-staging" "$HOME/hawkerflow-private"
sudo -n env DEBIAN_FRONTEND=noninteractive apt-get update -qq
sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-venv ca-certificates
if [[ ! -x "$HOME/hawkerflow-staging/atlas-probe/bin/python" ]]; then
    python3 -m venv "$HOME/hawkerflow-staging/atlas-probe"
fi
"$HOME/hawkerflow-staging/atlas-probe/bin/python" -m pip install --disable-pip-version-check --only-binary=:all: 'pymongo==4.19.0' 'dnspython==2.9.1'
echo 'Isolated Atlas verifier runtime prepared.'
