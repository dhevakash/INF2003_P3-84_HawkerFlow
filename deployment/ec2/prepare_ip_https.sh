#!/usr/bin/env bash
# Initial IP certificate issuance while the application remains publicly closed.
set -Eeuo pipefail
umask 077
test "$(dpkg --print-architecture)" = arm64
sudo python3 -m venv /opt/hawkerflow-certbot
sudo /opt/hawkerflow-certbot/bin/pip install --disable-pip-version-check --only-binary=:all: 'certbot==5.10.0'
sudo /opt/hawkerflow-certbot/bin/certbot --version
sudo install -d -m 0755 /var/www/hawkerflow-acme/.well-known/acme-challenge
sudo install -d -m 0700 /var/lib/hawkerflow-certbot-staging
sudo install -d -m 0755 /etc/letsencrypt/renewal-hooks/deploy
sudo tee /etc/letsencrypt/renewal-hooks/deploy/hawkerflow-nginx >/dev/null <<'EOF'
#!/bin/sh
set -eu
/usr/sbin/nginx -t
/usr/bin/systemctl reload nginx
EOF
sudo chmod 0755 /etc/letsencrypt/renewal-hooks/deploy/hawkerflow-nginx
if [[ ! -e "$HOME/hawkerflow-private/nginx_holding.pre7e.conf" ]]; then
    sudo cp /etc/nginx/sites-available/hawkerflow-holding "$HOME/hawkerflow-private/nginx_holding.pre7e.conf"
    sudo chmod 0600 "$HOME/hawkerflow-private/nginx_holding.pre7e.conf"
fi
sudo tee /etc/nginx/sites-available/hawkerflow-holding >/dev/null <<'EOF'
server {
    listen 80 default_server;
    server_name 3.27.224.75;
    server_tokens off;
    location ^~ /.well-known/acme-challenge/ {
        root /var/www/hawkerflow-acme;
        default_type text/plain;
        try_files $uri =404;
    }
    location / { return 503; }
}
EOF
sudo nginx -t
sudo systemctl reload nginx
sudo /opt/hawkerflow-certbot/bin/certbot certonly --staging \
    --config-dir /var/lib/hawkerflow-certbot-staging/config \
    --work-dir /var/lib/hawkerflow-certbot-staging/work \
    --logs-dir /var/lib/hawkerflow-certbot-staging/logs \
    --non-interactive --agree-tos --register-unsafely-without-email \
    --webroot --webroot-path /var/www/hawkerflow-acme --preferred-challenges http \
    --required-profile shortlived --ip-address 3.27.224.75 --cert-name hawkerflow-ip
sudo /opt/hawkerflow-certbot/bin/certbot certonly \
    --non-interactive --agree-tos --register-unsafely-without-email \
    --webroot --webroot-path /var/www/hawkerflow-acme --preferred-challenges http \
    --required-profile shortlived --ip-address 3.27.224.75 --cert-name hawkerflow-ip
sudo tee /etc/systemd/system/hawkerflow-certbot-renew.service >/dev/null <<'EOF'
[Unit]
Description=Renew HawkerFlow short-lived IP certificate
Wants=network-online.target
After=network-online.target nginx.service
[Service]
Type=oneshot
ExecStart=/opt/hawkerflow-certbot/bin/certbot renew --quiet
MemoryMax=256M
CPUQuota=50%
EOF
sudo tee /etc/systemd/system/hawkerflow-certbot-renew.timer >/dev/null <<'EOF'
[Unit]
Description=Check HawkerFlow certificate renewal four times daily
[Timer]
OnCalendar=*-*-* 00,06,12,18:00:00
RandomizedDelaySec=15m
Persistent=true
[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now hawkerflow-certbot-renew.timer
sudo /opt/hawkerflow-certbot/bin/certbot renew --cert-name hawkerflow-ip --dry-run --run-deploy-hooks
sudo openssl x509 -in /etc/letsencrypt/live/hawkerflow-ip/cert.pem -noout -issuer -dates -ext subjectAltName -fingerprint -sha256
echo 'Trusted certificate prepared; application still publicly closed.'
