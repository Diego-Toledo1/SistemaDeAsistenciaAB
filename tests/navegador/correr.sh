#!/bin/bash
# Prueba de navegador contra el servidor de desarrollo, en una base temporal
# que se crea y se borra aquí. Uso: tests/navegador/correr.sh [carpeta de capturas]
set -euo pipefail
cd "$(dirname "$0")/../.."
BASE=asistencia_navegador
CAPTURAS="${1:-.ui-check}"
mkdir -p "$CAPTURAS"
exec 9>"${TMPDIR:-/tmp}/asistencia-navegador.lock"
flock -n 9 || { echo "Ya hay otra corrida en curso."; exit 1; }
case "$(docker context inspect --format '{{.Endpoints.docker.Host}}') ${DOCKER_HOST:-}" in
  "unix://"*" "|"unix://"*" unix://"*) ;;
  *) echo "Solo se permite un Docker local."; exit 1 ;;
esac
sql() { docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U postgres -d postgres -c "$1"; }
limpiar() {
  docker rm -f asistencia-navegador >/dev/null 2>&1 || true
  sql "DROP DATABASE IF EXISTS $BASE WITH (FORCE)" >/dev/null 2>&1 || true
}
docker compose up -d --wait db >/dev/null 2>&1
TRABAJO=$(docker compose exec -T db printenv DB_NAME)
if [ -z "$TRABAJO" ] || [ "$TRABAJO" = "$BASE" ]; then
  echo "La base de trabajo se llama $BASE: no se toca."
  exit 1
fi
trap limpiar EXIT
limpiar
DUENO=$(docker compose exec -T db printenv DB_OWNER_USER)
APP=$(docker compose exec -T db printenv DB_APP_USER)
sql "CREATE DATABASE $BASE OWNER $DUENO"
sql "REVOKE ALL ON DATABASE $BASE FROM PUBLIC; GRANT CONNECT ON DATABASE $BASE TO $APP"
docker compose exec -T db psql -q -U postgres -d $BASE -c "GRANT USAGE ON SCHEMA public TO $APP;
  ALTER DEFAULT PRIVILEGES FOR ROLE $DUENO IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO $APP;
  ALTER DEFAULT PRIVILEGES FOR ROLE $DUENO IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO $APP"
docker compose run --rm -T -e DB_NAME=$BASE manage manage.py migrate -v 0
CODIGO=$(docker compose run --rm -T -e DB_NAME=$BASE manage tests/navegador/sembrar.py | tail -1)
[[ "$CODIGO" =~ ^[2-9A-HJ-NP-Z]{8}$ ]] || { echo "No se pudo sembrar la base."; exit 1; }
docker compose run -d --rm --name asistencia-navegador -p 127.0.0.1:8001:8000 -e DB_NAME=$BASE web >/dev/null
for _ in $(seq 40); do curl -fs -o /dev/null http://localhost:8001/celular/activar/ && break; sleep 0.5; done
curl -fs -o /dev/null http://localhost:8001/celular/activar/ || { echo "El servidor no arrancó."; docker logs asistencia-navegador; exit 1; }
read -r SESION EMPLEADO FECHA < <(docker compose run --rm -T -e DB_NAME=$BASE manage tests/navegador/sesion_panel.py | tail -1)
[[ "$SESION" =~ ^[a-z0-9]{32}$ && "$EMPLEADO" =~ ^[0-9]+$ && "$FECHA" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || { echo "No se pudo crear la sesión del panel."; exit 1; }
CODIGO="$CODIGO" CAPTURAS="$CAPTURAS" node tests/navegador/pantallas.cjs
for cual in bien mal; do
  docker compose run --rm -T -e DB_NAME=$BASE manage tests/navegador/excel_importar.py $cual > "$CAPTURAS/importar-$cual.xlsx"
done
EXCEL_BIEN="$CAPTURAS/importar-bien.xlsx" EXCEL_MAL="$CAPTURAS/importar-mal.xlsx" \
  SESION_PANEL="$SESION" EMPLEADO_PANEL="$EMPLEADO" FECHA_PANEL="$FECHA" CAPTURAS="$CAPTURAS" node tests/navegador/panel.cjs
