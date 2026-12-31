#!/usr/bin/env bash
# Local validation: skips missing tools with a warning, fails on real failures.
set -u
cd "$(dirname "$0")/.." || exit 1
PASS=0; FAIL=0; SKIP=0
run() { echo; echo "==> $1"; shift; if "$@"; then echo "PASS"; PASS=$((PASS+1)); else echo "FAIL" >&2; FAIL=$((FAIL+1)); fi; }
skip() { echo; echo "==> $1"; echo "WARNING: $2 not installed; skipping." >&2; SKIP=$((SKIP+1)); }
have() { command -v "$1" >/dev/null 2>&1; }

if have python3; then run "pytest" python3 -m pytest services/api/tests services/worker/tests services/dashboard/tests -q; else skip pytest python3; fi
if have ruff; then run "ruff" ruff check services/api services/worker; else skip ruff ruff; fi
if have yamllint; then run "yamllint" yamllint -c .yamllint.yml .github/workflows k8s argocd observability docker-compose.yml docker-compose.observability.yml; else skip yamllint yamllint; fi
if have helm; then
  run "helm lint" helm lint charts/kubegitops
  for v in values.yaml values-dev.yaml values-staging.yaml values-prod.yaml; do
    run "helm template $v" helm template kubegitops charts/kubegitops -f "charts/kubegitops/$v" >/dev/null
  done
else skip "helm checks" helm; fi
if have kubectl; then
  for p in k8s/base k8s/overlays/dev k8s/overlays/staging k8s/overlays/prod argocd k8s/monitoring; do
    run "kubectl kustomize $p" kubectl kustomize "$p" >/dev/null
  done
else skip "kustomize checks" kubectl; fi
if have docker && docker compose version >/dev/null 2>&1; then
  run "docker compose config" docker compose config >/dev/null
else skip "docker compose config" docker; fi

echo; echo "Passed: $PASS  Failed: $FAIL  Skipped: $SKIP"
[ "$FAIL" -eq 0 ] || exit 1
echo "Validation completed successfully."
