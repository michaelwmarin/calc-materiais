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
        proxy_set_header Host \$http_host;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }"
else
    FRONTEND_HEALTH_BLOCK=""
fi

# Authentication endpoints share the stricter per-IP limit
AUTH_BLOCKS=""
for AUTH_ENDPOINT in login register verify-2fa forgot-password reset-password; do
    AUTH_BLOCKS="${AUTH_BLOCKS}
    location = ${BASE_PREFIX}/api/auth/${AUTH_ENDPOINT} {
        limit_req zone=auth_limit burst=10 nodelay;
        limit_req_status 429;
        client_max_body_size 64k;
        proxy_pass http://calcmateriais_backend/api/auth/${AUTH_ENDPOINT};
        proxy_set_header Host \$http_host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
"
done

cat > /etc/nginx/conf.d/default.conf <<EOF
limit_req_zone \$binary_remote_addr zone=auth_limit:10m rate=10r/m;
limit_req_zone \$binary_remote_addr zone=api_limit:10m rate=120r/m;

# The password reset token travels in the URL: keep it out of the logs
map \$request \$log_request {
    default          \$request;
    "~*[?&]token="   "\$request_method \$uri [token omitido]";
}
map \$http_referer \$log_referer {
    default          \$http_referer;
    "~*[?&]token="   "[token omitido]";
}
log_format no_token '\$remote_addr - \$remote_user [\$time_local] "\$log_request" '
                    '\$status \$body_bytes_sent "\$log_referer" "\$http_user_agent"';

upstream calcmateriais_backend {
    server backend:8000;
}

upstream calcmateriais_frontend {
    server frontend:3000;
}

server {
    listen 80;
    server_name _;
    server_tokens off;
    access_log /var/log/nginx/access.log no_token;

    location = /health {
        proxy_pass http://calcmateriais_backend/health;
        proxy_set_header Host \$http_host;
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
    access_log /var/log/nginx/access.log no_token;
    client_max_body_size 1m;

    ssl_certificate /etc/nginx/certs/server.crt;
    ssl_certificate_key /etc/nginx/certs/server.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;
    ssl_session_timeout 1d;
    ssl_session_cache shared:SSL:10m;
    ssl_session_tickets off;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Frame-Options "DENY" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
    add_header Cross-Origin-Opener-Policy "same-origin" always;
    # Next.js inlines its bootstrap scripts in the static pages, hence 'unsafe-inline'
    add_header Content-Security-Policy "default-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; object-src 'none'; img-src 'self' data: blob:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'" always;

    location = /health {
        proxy_pass http://calcmateriais_backend/health;
        proxy_set_header Host \$http_host;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

${FRONTEND_HEALTH_BLOCK}

${AUTH_BLOCKS}
    location ${API_LOCATION} {
        limit_req zone=api_limit burst=60 nodelay;
        limit_req_status 429;
        proxy_pass http://calcmateriais_backend/api/;
        proxy_set_header Host \$http_host;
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
        proxy_set_header Host \$http_host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF

exec nginx -g "daemon off;"
