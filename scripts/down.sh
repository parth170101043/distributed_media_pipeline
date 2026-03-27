#!/bin/bash
set -e

echo "Stopping Distributed Media Pipeline..."
docker compose -f infra/docker/docker-compose.yml down -v --remove-orphans
echo "All containers and volumes removed."