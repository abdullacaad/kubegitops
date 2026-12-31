#!/usr/bin/env bash
set -euo pipefail

ENVS=("kubegitops-dev" "kubegitops-staging" "kubegitops-prod")

for ns in "${ENVS[@]}"; do
  echo "=== Namespace: ${ns} ==="
  if ! kubectl get namespace "${ns}" >/dev/null 2>&1; then
    echo "Namespace ${ns} not found; skipping."
    continue
  fi
  kubectl get pods,svc,ingress,hpa -n "${ns}" || true
done

echo ""
echo "=== Health check via port-forward (run in another terminal) ==="
echo "kubectl port-forward -n kubegitops-dev svc/api-dev 8000:8000"
echo "curl -sf http://127.0.0.1:8000/health && curl -sf http://127.0.0.1:8000/ready"
