#!/bin/bash
set -e

WORKERS=${1:-1}

echo "🛠️ Building the API Gateway (Spring Boot)..."

# 1. Navigate to the gateway folder (relative to this script's location)
cd "$(dirname "$0")/../gateway" || exit 1

# 2. Run the Maven clean build (skipping tests for a faster boot)
mvn clean package -DskipTests

# 3. Navigate back to the project root
cd ..

echo "✅ Gateway build successful."
echo "🚀 Starting Distributed Media Pipeline with $WORKERS worker(s)..."

# 4. Spin up the Docker containers
docker compose -f infra/docker/docker-compose.yml up -d --build --scale worker=$WORKERS

echo "✨ Stack is up."
echo "Gateway:   http://localhost:8080"
echo "RabbitMQ:  http://localhost:15672"
echo "MinIO:     http://localhost:9001"