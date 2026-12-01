#!/usr/bin/env bash
set -euo pipefail
IP=167.99.233.125
if ! id civcollector >/dev/null 2>&1; then
    useradd --system --user-group --home-dir /var/lib/civcollector --shell /usr/sbin/nologin civcollector
fi
install -d -m 755 /opt/civcollector
install -d -m 750 -o civcollector -g civcollector /var/lib/civcollector
install -d -m 700 /var/backups/civcollector
install -m 644 /root/civ-deploy/telemetry_server.py /root/civ-deploy/telemetry_dashboard.html /root/civ-deploy/telemetry_project.html /opt/civcollector/
install -m 644 /root/civ-deploy/telemetry_storage.py /opt/civcollector/telemetry_storage.py
install -m 644 /root/civ-deploy/backup.py /opt/civcollector/backup.py
if [ ! -e /var/lib/civcollector/collector.sqlite ]; then
    install -m 600 -o civcollector -g civcollector /root/civ-deploy/collector.sqlite /var/lib/civcollector/collector.sqlite
fi
cat > /etc/systemd/system/civcollector.service <<'UNIT'
[Unit]
Description=Civ Auto Player data collector
After=network.target
[Service]
User=civcollector
Group=civcollector
WorkingDirectory=/opt/civcollector
ExecStart=/usr/bin/python3 -u /opt/civcollector/telemetry_server.py --database /var/lib/civcollector/collector.sqlite serve --port 8765
Environment=TELEMETRY_MAX_DATABASE_MB=1024
Environment=TELEMETRY_SUMMARIES_ONLY=1
Restart=on-failure
RestartSec=5
StateDirectory=civcollector
StateDirectoryMode=0750
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/civcollector
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
CapabilityBoundingSet=
MemoryHigh=96M
MemoryMax=160M
TasksMax=48
[Install]
WantedBy=multi-user.target
UNIT
cat > /etc/systemd/system/civcollector-backup.service <<'UNIT'
[Unit]
Description=Back up Civ collector database
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /opt/civcollector/backup.py
UMask=0077
Nice=10
UNIT
cat > /etc/systemd/system/civcollector-backup.timer <<'UNIT'
[Unit]
Description=Daily Civ collector snapshot
[Timer]
OnCalendar=*-*-* 05:00:00 UTC
RandomizedDelaySec=600
Persistent=true
[Install]
WantedBy=timers.target
UNIT
install -d -m 755 /var/www/letsencrypt/.well-known/acme-challenge
cat > /etc/nginx/conf.d/civ-limits.conf <<'NGINX'
limit_req_zone $binary_remote_addr zone=civ_rate:10m rate=20r/s;
limit_conn_zone $binary_remote_addr zone=civ_connections:1m;
server_tokens off;
NGINX
cat > /etc/nginx/sites-available/civcollector <<NGINX
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name $IP;
    location /.well-known/acme-challenge/ { root /var/www/letsencrypt; }
    location / { return 308 https://$IP\$request_uri; }
}
NGINX
if [ -L /etc/nginx/sites-enabled/default ]; then unlink /etc/nginx/sites-enabled/default; fi
ln -sfn /etc/nginx/sites-available/civcollector /etc/nginx/sites-enabled/civcollector
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable
nginx -t
systemctl enable --now nginx
systemctl reload nginx
python3 -m venv /opt/certbot
/opt/certbot/bin/pip install --quiet 'certbot>=5.4'
/opt/certbot/bin/certbot --version
/opt/certbot/bin/certbot certonly --non-interactive --agree-tos --register-unsafely-without-email \
    --preferred-profile shortlived --webroot --webroot-path /var/www/letsencrypt --ip-address "$IP" \
    --deploy-hook 'systemctl reload nginx'
cat >> /etc/nginx/sites-available/civcollector <<NGINX
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name $IP;
    ssl_certificate /etc/letsencrypt/live/$IP/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$IP/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:CivTLS:2m;
    client_max_body_size 2m;
    client_body_timeout 20s;
    client_header_timeout 15s;
    keepalive_timeout 15s;
    access_log off;
    add_header Strict-Transport-Security "max-age=86400" always;
    location / {
        limit_req zone=civ_rate burst=40 nodelay;
        limit_req_status 429;
        limit_conn civ_connections 16;
        proxy_pass http://127.0.0.1:8765;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
        proxy_send_timeout 30s;
        proxy_request_buffering on;
    }
}
NGINX
cat > /etc/systemd/system/civ-certbot-renew.service <<'UNIT'
[Unit]
Description=Renew Civ collector HTTPS certificate
[Service]
Type=oneshot
ExecStart=/opt/certbot/bin/certbot renew --quiet --deploy-hook "systemctl reload nginx"
UNIT
cat > /etc/systemd/system/civ-certbot-renew.timer <<'UNIT'
[Unit]
Description=Check short-lived HTTPS certificates twice daily
[Timer]
OnCalendar=*-*-* 00,12:00:00 UTC
RandomizedDelaySec=1800
Persistent=true
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now civcollector civcollector-backup.timer civ-certbot-renew.timer
nginx -t
systemctl reload nginx
systemctl start civcollector-backup.service
systemctl is-active civcollector nginx
curl --fail --silent "https://$IP/health"
echo
