#!/usr/bin/env bash
# Todo lo que tiene que pasar antes de publicar: estilo, tipos, capas, pruebas y la imagen.
# Necesita uv y Docker. Usa un PostgreSQL propio, que borra al acabar.
set -euo pipefail
cd "$(dirname "$0")/backend_tienda"

paso() {
  printf '\n— %s\n' "$*"
  "$@"
}

paso uv sync --frozen
paso uv run ruff check .
paso uv run ruff format --check .
paso uv run mypy
paso uv run lint-imports

base="rosaline-comprobar-$$"
trap 'docker rm --force "$base" >/dev/null 2>&1 || true' EXIT
paso docker run --rm --detach --name "$base" --publish 127.0.0.1::5432 \
  --env POSTGRES_USER=rosaline --env POSTGRES_PASSWORD=rosaline --env POSTGRES_DB=rosaline_test postgres:18-alpine
# Por TCP: mientras se inicializa, PostgreSQL solo atiende por el socket
for _ in {1..60}; do
  docker exec "$base" pg_isready --quiet --host 127.0.0.1 --username rosaline && break
  sleep 1
done
puerto=$(docker port "$base" 5432/tcp | cut -d: -f2)
export TEST_POSTGRES_URL="postgresql://rosaline:rosaline@127.0.0.1:$puerto/rosaline_test"
paso uv run pytest --cov

paso docker build --tag rosaline-backend .
printf '\nTodo en verde.\n'
