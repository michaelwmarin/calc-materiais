#!/bin/sh
set -eu

RAW_BASE_PATH="${BASE_PATH:-}"
# Normalize BASE_PATH: empty string for root, or "/prefix" without trailing slash
BASE_PREFIX=$(printf '%s' "$RAW_BASE_PATH" | sed 's:/*$::')
if [ "$BASE_PREFIX" = "/" ]; then
    BASE_PREFIX=""
elif [ -n "$BASE_PREFIX" ] && [ "${BASE_PREFIX#/}" = "$BASE_PREFIX" ]; then
    BASE_PREFIX="/$BASE_PREFIX"
fi

API_LOCATION="${BASE_PREFIX}/api/"
HEALTH_LOCATION="${BASE_PREFIX}/health"
APP_LOCATION="${BASE_PREFIX:-/}"

if [ -n "$BASE_PREFIX" ]; then
    FRONTEND_HEALTH_BLOCK="    location = ${HEALTH_LOCATION} {
        proxy_pass http://calcmateriais_frontend${HEALTH_LOCATION};
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }"
else
    FRONTEND_HEALTH_BLOCK=""
fi

cat > /etc/nginx/conf.d/default.conf <<EOF
limit_req_zone \$binary_remote_addr zone=auth_limit:10m rate=10r/m;

upstream calcmateriais_backend {
    server backend:8000;
}

upstream calcmateriais_frontend {
    server frontend:3000;
}

server {
    listen 80;
    server_name _;

    location = /health {
        proxy_pass http://calcmateriais_backend/health;
        proxy_set_header Host \$host;
    }

    location / {
        return 301 https://\$host\$request_uri;
    }
}

server {
    listen 443 ssl;
    http2 on;
    server_name _;

    server_tokens off;
    client_max_body_size 10m;

    ssl_certificate /etc/nginx/certs/server.crt;
    ssl_certificate_key /etc/nginx/certs/server.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;
    ssl_session_timeout 1d;
    ssl_session_cache shared:SSL:10m;
    ssl_session_tickets off;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;

    location = /health {
        proxy_pass http://calcmateriais_backend/health;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

${FRONTEND_HEALTH_BLOCK}

    location = ${BASE_PREFIX}/api/auth/login {
        limit_req zone=auth_limit burst=10 nodelay;
        proxy_pass http://calcmateriais_backend/api/auth/login;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location = ${BASE_PREFIX}/api/auth/register {
        limit_req zone=auth_limit burst=10 nodelay;
        proxy_pass http://calcmateriais_backend/api/auth/register;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location ${API_LOCATION} {
        proxy_pass http://calcmateriais_backend/api/;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 60s;
    }

    location ${APP_LOCATION} {
        proxy_pass http://calcmateriais_frontend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF

exec nginx -g "daemon off;"
