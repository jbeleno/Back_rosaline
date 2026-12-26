#!/usr/bin/env bash
#
# Despliegue en Ubuntu con nginx y systemd: `bash deploy.sh`, con el repo en /var/www/fastapi-ecommerce
# y el `.env` de producción en backend_tienda/. Se detiene al primer fallo.

set -euo pipefail

APP_USER="ubuntu"
APP_GROUP="www-data"
APP_DIR="/var/www/fastapi-ecommerce/backend_tienda"
SERVICE_NAME="fastapi-ecommerce"
LOG_DIR="/var/log/${SERVICE_NAME}"
NGINX_SITE="/etc/nginx/sites-available/${SERVICE_NAME}.conf"

if [ ! -f "$APP_DIR/.env" ]; then
  echo "Falta $APP_DIR/.env: créalo a partir de .env.example antes de desplegar" >&2
  exit 1
fi

if ! grep -qx 'ENVIRONMENT=production' "$APP_DIR/.env"; then
  echo "Pon ENVIRONMENT=production en $APP_DIR/.env: sin eso no se comprueba que la configuración sea segura" >&2
  exit 1
fi

if grep -qs 'proxy_add_x_forwarded_for' "$NGINX_SITE"; then
  echo "En $NGINX_SITE, X-Forwarded-For tiene que ser \$remote_addr, como en nginx.conf:" >&2
  echo "con \$proxy_add_x_forwarded_for cada cual elige su IP y se salta los límites de intentos" >&2
  exit 1
fi

echo "[1/6] Dependencias del sistema"
sudo apt-get update -y
sudo apt-get install -y nginx git curl
if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin sh
fi

echo "[2/6] Carpetas"
sudo mkdir -p "$LOG_DIR" "$APP_DIR/medios"
sudo chown -R "$APP_USER":"$APP_GROUP" "$LOG_DIR" "$APP_DIR"
sudo chmod 640 "$APP_DIR/.env"

echo "[3/6] Python y dependencias"
sudo -u "$APP_USER" uv sync --frozen --no-dev --group prod --project "$APP_DIR"

echo "[4/6] Migraciones, con la API parada: el código anterior no entiende el esquema nuevo"
sudo systemctl stop "$SERVICE_NAME" 2>/dev/null || true
(cd "$APP_DIR" && sudo -u "$APP_USER" .venv/bin/alembic upgrade head)

echo "[5/6] Servicio"
sudo install -o root -g root -m 644 "$APP_DIR/fastapi-ecommerce.service" "/etc/systemd/system/${SERVICE_NAME}.service"
sudo systemctl daemon-reload
sudo systemctl enable --now "$SERVICE_NAME"

echo "[6/6] Nginx"
# Solo la primera vez: después ya lleva el dominio y el certificado que añadió certbot
if [ ! -f "$NGINX_SITE" ]; then
  sudo install -o root -g root -m 644 "$APP_DIR/nginx.conf" "$NGINX_SITE"
fi
sudo ln -sf "$NGINX_SITE" "/etc/nginx/sites-enabled/${SERVICE_NAME}.conf"
sudo nginx -t
sudo systemctl reload nginx

curl --fail --silent --show-error --retry 10 --retry-delay 1 --retry-all-errors \
  --unix-socket "/run/${SERVICE_NAME}/${SERVICE_NAME}.sock" http://localhost/health
echo
echo "Desplegado. Registros: journalctl -u ${SERVICE_NAME} -f"
