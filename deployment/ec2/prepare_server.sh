#!/usr/bin/env bash
# Idempotent preparation for the authorised existing Ubuntu EC2 host.
set -Eeuo pipefail
umask 077
test "$(dpkg --print-architecture)" = arm64
. /etc/os-release
test "$ID" = ubuntu && test "$VERSION_ID" = 24.04
sudo -n env DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a apt-get update -qq
sudo -n env DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a apt-get upgrade -y -o Dpkg::Options::=--force-confold
sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ca-certificates curl nginx ufw
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<'EOF'
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: arm64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo -n apt-get update -qq
sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker nginx

if [[ $(awk '/^MemTotal:/ {print $2}' /proc/meminfo) -lt 3145728 && $(awk '/^SwapTotal:/ {print $2}' /proc/meminfo) -eq 0 ]]; then
    test ! -e /swapfile.hawkerflow
    test "$(df --output=avail -B1 / | tail -1)" -gt 4294967296
    sudo install -m 0600 /dev/null /swapfile.hawkerflow
    sudo fallocate -l 1G /swapfile.hawkerflow
    sudo mkswap /swapfile.hawkerflow >/dev/null
    sudo swapon /swapfile.hawkerflow
    printf '/swapfile.hawkerflow none swap sw 0 0\n' | sudo tee -a /etc/fstab >/dev/null
    printf 'vm.swappiness=10\n' | sudo tee /etc/sysctl.d/90-hawkerflow-swap.conf >/dev/null
    sudo sysctl -q -p /etc/sysctl.d/90-hawkerflow-swap.conf
fi

# Allow the established SSH source first. A timer disables UFW if a new SSH
# connection cannot be verified; cancel the timer only from that new connection.
read -r peer peer_port server server_port <<<"${SSH_CONNECTION:?SSH source required}"
python3 -c 'import ipaddress,sys; ipaddress.ip_address(sys.argv[1]); assert 1 <= int(sys.argv[2]) <= 65535' "$peer" "$server_port"
sudo ufw default deny incoming >/dev/null
sudo ufw default allow outgoing >/dev/null
sudo ufw allow from "$peer" to any port "$server_port" proto tcp comment 'HawkerFlow administrator SSH' >/dev/null
sudo ufw allow 80/tcp >/dev/null
sudo ufw allow 443/tcp >/dev/null
if ! sudo systemctl is-active --quiet hawkerflow-firewall-rollback.timer; then
    sudo systemd-run --quiet --unit=hawkerflow-firewall-rollback --on-active=5m /usr/sbin/ufw disable
fi
sudo ufw --force enable >/dev/null

# No public application proxy until HTTPS and credential rotation in Phase 7E.
sudo tee /etc/nginx/sites-available/hawkerflow-holding >/dev/null <<'EOF'
server {
    listen 80 default_server;
    server_name _;
    server_tokens off;
    location / { return 503; }
}
EOF
if [[ -L /etc/nginx/sites-enabled/default ]]; then
    sudo unlink /etc/nginx/sites-enabled/default
fi
if [[ ! -e /etc/nginx/sites-enabled/hawkerflow-holding ]]; then
    sudo ln -s /etc/nginx/sites-available/hawkerflow-holding /etc/nginx/sites-enabled/hawkerflow-holding
fi
sudo nginx -t
sudo systemctl reload nginx
sudo docker version --format 'Docker server {{.Server.Version}} {{.Server.Arch}}'
sudo docker compose version
free -b
df -B1 /
if [[ -e /var/run/reboot-required ]]; then echo 'REBOOT_REQUIRED'; else echo 'NO_REBOOT_REQUIRED'; fi
echo 'Preparation finished. Verify a fresh SSH connection and cancel firewall rollback timer.'
