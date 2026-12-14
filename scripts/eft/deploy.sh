#!/usr/bin/env bash
# Se ejecuta en EC2 con el rol de la instancia y el mismo proyecto Compose que EP3.
set -euo pipefail
export REGISTRY_BASE="$1" EFT_IMAGE_TAG="$2"
: "${EFT_ENV_FILE:?Indica el archivo .env absoluto de EP3}"
: "${COMPOSE_PROJECT_NAME:?Usa el proyecto Compose activo de EP3}"
files=(--env-file "$EFT_ENV_FILE" -f compose.yaml -f compose.ep3.yaml -f compose.llm.yaml -f compose.eft.yaml)
docker compose "${files[@]}" config -q
docker compose "${files[@]}" pull front gateway dominio carga ia-1 ia-2
docker compose "${files[@]}" up --no-build -d --wait --wait-timeout 180
curl --fail --silent --show-error http://127.0.0.1:8080/api/health
