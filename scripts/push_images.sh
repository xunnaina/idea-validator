#!/usr/bin/env bash
# Usage: push_images.sh <tag>. Builds and pushes one image per service.
set -euo pipefail
TAG=${1:?tag required}; REGISTRY=${REGISTRY:-registry}
for d in services/*/; do n=$(basename "$d")
  docker build -t "$REGISTRY/$n:$TAG" "$d" && docker push "$REGISTRY/$n:$TAG"
done
