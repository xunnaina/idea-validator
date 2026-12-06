#!/usr/bin/env bash
set -euo pipefail

echo "Waiting for evaluation job to complete..."
kubectl wait --for=condition=complete --timeout=120s job/eval-nightly -n idea-validator
kubectl logs job/eval-nightly -n idea-validator
