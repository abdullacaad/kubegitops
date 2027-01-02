# KubeGitOps

[![CI](https://github.com/abdullacaad/kubegitops/actions/workflows/ci.yml/badge.svg)](https://github.com/abdullacaad/kubegitops/actions/workflows/ci.yml)
[![Kind integration](https://github.com/abdullacaad/kubegitops/actions/workflows/kind-integration.yml/badge.svg)](https://github.com/abdullacaad/kubegitops/actions/workflows/kind-integration.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A full GitOps platform on free/local tooling only (kind/minikube, no paid cloud): three microservices plus a Streamlit dashboard, Helm + Kustomize, Argo CD app-of-apps, GitHub Actions CI with Trivy scanning and GHCR publishing, image-tag promotion across dev/staging/prod, and Prometheus/Grafana/Alertmanager observability.

## Architecture

```mermaid
flowchart LR
    User --> Ingress[Ingress NGINX kubegitops.local]
    Ingress --> Frontend[Frontend nginx :8080]
    Ingress -->|/api| API[API FastAPI :8000]
    Frontend -->|/api proxy| API
    Worker[Worker Python :8081] --> Queue[(Queue / simulated jobs)]
    Git[GitHub] --> Argo[Argo CD]
    Argo --> K8s[kind cluster: dev / staging / prod]
    Actions[GitHub Actions] --> GHCR[GHCR images]
    Actions -->|promote tag| Git
    Prometheus --> API
    Grafana --> Prometheus
```

## Scope checklist

- [x] Sample microservices: API, worker, frontend with Dockerfiles
- [x] Kubernetes manifests + Helm chart, Kustomize overlays dev/staging/prod
- [x] Argo CD Application/ApplicationSet, app-of-apps, sync policies, rollback procedure
- [x] GitHub Actions CI: lint, test, build, Trivy scan, GHCR push, GitOps promotion
- [x] Ingress, ConfigMaps, example-only Secret + sealed/external-secrets docs, namespaces, limits, probes, HPA, NetworkPolicy
- [x] Prometheus + Grafana dashboard/alerts, structured JSON logging
- [x] One-command kind bootstrap, verify, teardown scripts; Makefile
- [x] Tests/validation: unit tests, helm lint/template, kustomize rendering, CI checks
- [x] README, architecture and runbook docs
- [x] Streamlit GitOps dashboard: live cluster data in Kubernetes (read-only RBAC), simulated in Compose

## Dashboard

![KubeGitOps dashboard showing live cluster data](docs/screenshots/dashboard-live.png)

Live mode on a real kind cluster (Kind integration run #8): 3/3 Argo CD applications Synced and Healthy. The older simulated-mode screenshot is docs/screenshots/dashboard.png.


`docker compose up --build`, then open http://localhost:8501. In Compose it shows **simulated data, labelled as such**.
In Kubernetes (Kustomize overlays and the Helm chart) the dashboard reads **real cluster state**: Argo CD Application
sync/health, deployments, pods and events across dev/staging/prod, through a dedicated read-only ServiceAccount
(get/list only, no secrets). Alerts are derived from that observed state. Details: [services/dashboard/README.md](services/dashboard/README.md).

## Quickstart

Docker Compose:

```bash
make compose-up
curl http://localhost:8000/health
# frontend http://localhost:8080
make obs-up   # Prometheus :9090, Grafana :3000, Alertmanager :9093
make compose-down
```

Kubernetes on kind:

```bash
./scripts/validate.sh
make kind-up        # bootstrap kind + ingress-nginx
make argocd-apply   # after installing Argo CD, see docs/argocd.md
make verify
make kind-down
```

## Repository tree

```text
services/{api,worker,frontend,dashboard}/  services + Dockerfiles + tests
charts/kubegitops/                Helm chart + per-env values
k8s/base/                         base manifests
k8s/overlays/{dev,staging,prod}/  Kustomize overlays
k8s/monitoring/                   Prometheus/Grafana/Alertmanager manifests
argocd/                           AppProject, Applications, ApplicationSet, app-of-apps
.github/workflows/                ci.yml, promote.yml
observability/                    Prometheus rules, Grafana dashboard/provisioning
kind/  scripts/                   cluster config; bootstrap/verify/teardown/promote/validate
docs/                             architecture, runbook, argocd, ci-cd, observability, secrets
```

## Testing and validation

```bash
python -m pytest services/api/tests services/worker/tests services/dashboard/tests -q   # 32 tests
make lint
./scripts/validate.sh   # pytest, ruff, yamllint, helm, kustomize; skips missing tools
```

## Docs

- [Architecture](docs/architecture.md) · [Runbook](docs/runbook.md) · [Argo CD](docs/argocd.md)
- [CI/CD and promotion](docs/ci-cd.md) · [Observability](docs/observability.md) · [Secrets](docs/secrets.md)
- [Flagship sprint](docs/flagship-sprint.md) · [Progress](PROGRESS.md) · [Contributing](CONTRIBUTING.md)

## Honest limitations

Verified locally: 32 pytest, ruff, yamllint, `helm lint`/`helm template` (all values files), `kubectl kustomize` for base, all overlays, `argocd/` and `k8s/monitoring/`, kubeconform strict validation, dashboard JSON validity.
Verified on a real kind cluster in GitHub Actions ([Kind integration run #3](https://github.com/abdullacaad/kubegitops/actions/runs/53170471590), 1 Jan 2027): Argo CD app-of-apps sync (dev/staging automatic, prod manual), all four services running in dev/staging/prod, ingress and port-forward smoke tests, Prometheus scraping the API (`up=1`), and a bad-image rollback with GitOps auto-sync restored. Evidence is uploaded as a workflow artifact on each run; see [docs/flagship-sprint.md](docs/flagship-sprint.md).
Flagship Day 2 (2 Jan 2027): the dashboard's live mode is verified on the real kind cluster in CI
([Kind integration run #6](https://github.com/abdullacaad/kubegitops/actions/runs/53263482515)): the dashboard pod read
3 Argo CD applications (Synced/Healthy), 12 workloads (all Healthy) and 20 events through its read-only
ServiceAccount, with zero derived alerts. CI run #34 and Promote #34 also passed.
Flagship Day 3 (2 Jan 2027): observability verified on the real kind cluster in CI
([Kind integration run #11](https://github.com/abdullacaad/kubegitops/actions/runs/53272863155)):
the Grafana dashboard is provisioned in-cluster and its datasource returns live Prometheus data
(panel queries execute), a forced scale-to-zero made the ApiDown alert fire in Prometheus and
arrive in Alertmanager before the API was restored to `up=1`, and HTTP load from an in-cluster
load generator scaled the dev API above its starting replica count through the HPA
(metrics-server). CI run #41 and Promote #41 also passed.
Still not verified: GHCR image pulls from a cluster (CI loads locally built images into kind),
alert notification delivery beyond Alertmanager's null receiver.
The dashboard page itself has no login: it is ClusterIP-only with no ingress, so reach it by port-forward and do not expose it publicly.
Its ClusterRole is intentionally cluster-scoped read-only so one dashboard can show all three environments; it cannot write anything or read secrets.
The prod overlay is production-style local configuration. No real secrets are committed; Grafana/Argo CD local placeholder credentials must be changed before any non-local use.

## Licence

MIT — see [LICENSE](LICENSE).
