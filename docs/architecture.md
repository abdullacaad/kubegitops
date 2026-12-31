# KubeGitOps Architecture

Local-first GitOps platform on free/open-source tooling (kind/minikube, no paid cloud). Locally verified: tests, lint, YAML, Helm and Kustomize rendering. Live-cluster sync/scaling/scraping still needs a real cluster.

## Runtime
```mermaid
flowchart LR
    User --> Ingress[Ingress NGINX kubegitops.local]
    Ingress --> Frontend[Frontend nginx :8080]
    Ingress -->|/api| API[API FastAPI :8000]
    Frontend -->|/api proxy| API
    Worker[Worker Python :8081] --> Queue[(Queue file / simulated jobs)]
    Prometheus --> API
    Prometheus --> Worker
    Grafana --> Prometheus
    Prometheus --> Alertmanager
```

## GitOps flow
```mermaid
flowchart LR
    Dev[Commit] --> Git[GitHub repo]
    Git --> Argo[Argo CD app-of-apps / ApplicationSet]
    Argo --> DevEnv[kubegitops-dev auto-sync]
    Argo --> Staging[kubegitops-staging auto-sync]
    Argo --> Prod[kubegitops-prod manual sync]
```

## CI and promotion
```mermaid
flowchart LR
    Push --> CI[GitHub Actions: lint, test, helm, kustomize]
    CI --> Build[Docker build matrix]
    Build --> Trivy[Trivy scan]
    Trivy --> GHCR[GHCR SHA-tagged images]
    GHCR --> Promote[Promote workflow updates overlay tag]
    Promote --> Argo[Argo CD reconciliation]
```

## Components
| Component | Technology | Purpose |
|---|---|---|
| API | FastAPI :8000 | /health /ready /metrics, /api/items, JSON logs |
| Worker | Python :8081 | Simulated/queue jobs, heartbeat, graceful SIGTERM |
| Frontend | nginx :8080 | Static UI, /api proxy |
| Packaging | Helm `charts/kubegitops` | Values per environment, HPA, ingress |
| Environments | Kustomize base + dev/staging/prod | Replicas, tags, resources per env |
| GitOps | Argo CD | AppProject, Applications, ApplicationSet, app-of-apps |
| CI/CD | GitHub Actions + GHCR + Trivy | Build, scan, push, promote by tag |
| Observability | Prometheus/Grafana/Alertmanager | Metrics, dashboard, alerts |
| Local cluster | kind | Bootstrap/teardown/verify scripts |

## Decisions and trade-offs
- Git as source of truth: auditable rollback, but manual cluster edits get overwritten.
- Build once, promote by immutable tag: consistent artefacts, needs tagging discipline.
- Helm + Kustomize both included to demonstrate both workflows; that duplicates some config to keep consistent.
- Local-first: zero cloud cost, but networking/storage/identity differ from managed production.
- Secrets: example-only manifest plus sealed/external-secrets pattern documented; no real secrets committed.

## Production gaps
HA control plane, TLS/DNS, IAM/RBAC hardening, pod security, real secret management, backed-up storage, disaster recovery, image signing/provenance, admission policy, centralised logs/tracing, SLOs/on-call routing, load/chaos testing, supported upgrade process.
