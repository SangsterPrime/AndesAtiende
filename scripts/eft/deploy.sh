#!/usr/bin/env bash
# Se ejecuta en EC2 con el rol de la instancia y el mismo proyecto Compose que EP3.
set -euo pipefail
export REGISTRY_BASE="$1" EFT_IMAGE_TAG="$2"
: "${EFT_ENV_FILE:?Indica el archivo .env absoluto de EP3}"
: "${COMPOSE_PROJECT_NAME:?Usa el proyecto Compose activo de EP3}"
files=(--project-name "$COMPOSE_PROJECT_NAME" --env-file "$EFT_ENV_FILE" -f compose.yaml -f compose.ep3.yaml -f compose.llm.yaml -f compose.eft.yaml)
if [[ -f compose.approved.yaml ]]; then files+=(-f compose.approved.yaml); fi
sudo -n env "REGISTRY_BASE=$REGISTRY_BASE" "EFT_IMAGE_TAG=$EFT_IMAGE_TAG" docker compose "${files[@]}" config -q
sudo -n env "REGISTRY_BASE=$REGISTRY_BASE" "EFT_IMAGE_TAG=$EFT_IMAGE_TAG" docker compose "${files[@]}" pull front gateway dominio carga ia-1 ia-2
sudo -n env "REGISTRY_BASE=$REGISTRY_BASE" "EFT_IMAGE_TAG=$EFT_IMAGE_TAG" docker compose "${files[@]}" up --no-build -d --wait --wait-timeout 180 db carga ia-1 ia-2 dominio front gateway rabbitmq
# El worker no sirve HTTP ni tiene healthcheck; comprobar su estado de proceso por separado.
sudo -n env "REGISTRY_BASE=$REGISTRY_BASE" "EFT_IMAGE_TAG=$EFT_IMAGE_TAG" docker compose "${files[@]}" up --no-build -d --no-deps llm-worker
sudo -n env "REGISTRY_BASE=$REGISTRY_BASE" "EFT_IMAGE_TAG=$EFT_IMAGE_TAG" docker compose "${files[@]}" ps --status running --services llm-worker | grep -Fx llm-worker
curl --fail --silent --show-error http://127.0.0.1:8080/api/health
