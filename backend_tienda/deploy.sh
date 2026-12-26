#!/usr/bin/env bash
#
# Script de despliegue para FastAPI en AWS EC2 (Ubuntu 22.04)
# Ejecutar con: bash deploy.sh
#
# Requisitos:
#  - Usuario con permisos sudo (ej. ubuntu)
#  - Repositorio ya clonado en /var/www/fastapi-ecommerce (o la ruta elegida)
#  - Archivo .env configurado con las credenciales de producción

set -euo pipefail

APP_USER="ubuntu"
APP_GROUP="www-data"
APP_ROOT="/var/www/fastapi-ecommerce"
APP_DIR="$APP_ROOT/backend_tienda"
VENV_PATH="$APP_DIR/.venv"
SERVICE_NAME="fastapi-ecommerce"
SYSTEMD_UNIT="/etc/systemd/system/${SERVICE_NAME}.service"
NGINX_SITE="/etc/nginx/sites-available/${SERVICE_NAME}.conf"
NGINX_SITE_LINK="/etc/nginx/sites-enabled/${SERVICE_NAME}.conf"
SOCKET_PATH="/run/${SERVICE_NAME}.sock"
LOG_DIR="/var/log/${SERVICE_NAME}"

echo "[1/8] Actualizando paquetes del sistema..."
sudo apt-get update -y
sudo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y

echo "[2/8] Instalando dependencias del sistema..."
sudo apt-get install -y nginx git curl
if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin sh
fi

echo "[3/8] Preparando estructura de directorios..."
sudo mkdir -p "$APP_ROOT" "$LOG_DIR" /run
sudo chown -R "$APP_USER":"$APP_GROUP" "$APP_ROOT" "$LOG_DIR"

echo "[4/8] Instalando Python y dependencias..."
sudo -u "$APP_USER" uv sync --frozen --no-dev --group prod --project "$APP_DIR"

echo "[5/8] Copiando archivos de configuración..."
sudo install -o root -g root -m 640 "$APP_DIR/fastapi-ecommerce.service" "$SYSTEMD_UNIT"
sudo install -o root -g root -m 640 "$APP_DIR/nginx.conf" "$NGINX_SITE"

if [ ! -f "$APP_DIR/.env" ]; then
  echo "⚠️  No se encontró $APP_DIR/.env. Copiando .env.example como base..."
  cp "$APP_DIR/.env.example" "$APP_DIR/.env"
  echo "⚠️  IMPORTANTE: Edita $APP_DIR/.env y configura las variables de entorno antes de continuar"
fi

echo "[6/8] Aplicando migraciones de base de datos..."
source "$VENV_PATH/bin/activate"
cd "$APP_DIR"
# Aplicar migraciones de Alembic
alembic upgrade head || {
    echo "⚠️  Error al aplicar migraciones. Verifica la configuración de DATABASE_URL en .env"
    echo "   Si es la primera vez, crea la migración inicial con: alembic revision --autogenerate -m 'initial_schema'"
}
deactivate

echo "[7/8] Habilitando servicio systemd..."
sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE_NAME"
sudo systemctl restart "$SERVICE_NAME"

echo "[8/8] Configurando Nginx..."
sudo ln -sf "$NGINX_SITE" "$NGINX_SITE_LINK"
sudo nginx -t
sudo systemctl reload nginx

echo "✅ Despliegue completado. Revisa los logs en $LOG_DIR o con 'journalctl -u ${SERVICE_NAME} -f'"

