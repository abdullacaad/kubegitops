# KubeGitOps Runbook

Local setup, deployment, verification, promotion, rollback, teardown and troubleshooting. No paid cloud account is required. This platform has been verified locally (tests, lint, Helm/Kustomize rendering); live-cluster behaviour must be verified on your own kind/minikube cluster.

## Prerequisites
Git, Docker (running), kubectl, Helm, kind. Check: `git --version`, `docker compose version`, `kubectl version --client`, `helm version`, `kind --version`.

```bash
git clone https://github.com/abdullacaad/kubegitops.git
cd kubegitops
./scripts/validate.sh
```

## Quickstart: Docker Compose
```bash
make compose-up        # frontend :8080, api :8000, worker :8081
curl http://localhost:8000/health
curl http://localhost:8000/ready
curl http://localhost:8000/metrics
make obs-up            # prometheus :9090, grafana :3000, alertmanager :9093
make compose-down
```

## One-command kind bootstrap
```bash
make kind-up           # scripts/bootstrap-kind.sh: kind cluster + ingress-nginx + namespaces
kubectl get nodes
kubectl get pods -A
```
Install Argo CD and apply the app-of-apps as described in [argocd.md](argocd.md), then:
```bash
make argocd-apply
kubectl get applications -n argocd
make verify
```

## Environments
Kustomize overlays `k8s/overlays/{dev,staging,prod}` (namespaces `kubegitops-dev/-staging/-prod`) are reconciled by Argo CD; dev/staging auto-sync, prod is manual. Preview with `make kustomize-dev` (or staging/prod). Direct `kubectl apply -k k8s/overlays/dev` is for local recovery only — Git stays the source of truth. The prod overlay is production-style local configuration, not a production deployment.

Helm alternative: `make helm-lint`, `make helm-template`, or `helm upgrade --install kubegitops charts/kubegitops -f charts/kubegitops/values-dev.yaml`. Do not manage the same resources with Helm and Argo CD/Kustomize at once.

Monitoring in cluster: `make monitoring-apply` (namespace from `k8s/monitoring/`).

## Access (port-forward)
```bash
kubectl port-forward -n kubegitops-dev svc/frontend 8080:8080
kubectl port-forward -n kubegitops-dev svc/api 8000:8000
kubectl port-forward -n argocd svc/argocd-server 8082:443   # https://localhost:8082
kubectl get svc -A   # confirm exact service names/namespaces for grafana/prometheus
```
Argo CD initial admin password: `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d` — change it, delete the secret, never commit it. Ingress hosts are per environment (`dev.kubegitops.local`, `staging.kubegitops.local`, `prod.kubegitops.local` — a shared host is rejected by the ingress-nginx admission webhook when more than one environment exists) and need `/etc/hosts` entries pointing at the cluster ingress (kind maps it to host port 8080).

## Promotion
CI builds, scans (Trivy) and pushes images to GHCR with SHA tags. Promote a tested tag dev -> staging -> prod via the Promote workflow (Actions tab, choose environment + tag) or locally `./scripts/promote.sh staging <tag>`, review the overlay commit, let Argo CD sync, verify health before promoting further. See [ci-cd.md](ci-cd.md).

## Rollback
- Preferred: `git revert <bad-commit> && git push` — Argo CD reconciles back.
- Argo CD: `argocd app history kubegitops-dev` then `argocd app rollback kubegitops-dev <id>`, then record the intended state in Git.
- Promote the previous known-good image tag again.
- Emergency only: `kubectl rollout undo deployment/api -n kubegitops-dev`, then fix Git so Argo CD does not restore the faulty version.

## Teardown
```bash
make kind-down
make compose-down
make obs-down
```

## Troubleshooting
| Symptom | Check | Action |
|---|---|---|
| ImagePullBackOff | `kubectl describe pod` | Verify GHCR image name/tag; make packages public or add pull secret |
| CrashLoopBackOff | `kubectl logs <pod> --previous` | Fix config/startup error |
| Pending | `kubectl describe pod`, events | Resources/scheduling |
| Argo OutOfSync/Degraded | `kubectl get applications -n argocd` | Review Git diff, sync, check probes/images |
| Ingress unreachable | hosts entry, ingress-nginx pods | Fix the per-environment host resolution |
| HPA not scaling | metrics-server installed? | Install metrics-server on kind |
| Prometheus no targets | targets page, service labels/ports | Fix scrape config — see [observability.md](observability.md) |
| Grafana no data | datasource URL | Verify Prometheus DNS |
| Helm/Kustomize render fails | `make validate` | Fix values/patch targets |

## Security checklist
- [ ] No real secrets in Git (see [secrets.md](secrets.md)); example secret is placeholder-only
- [ ] Argo CD admin password changed, initial secret deleted
- [ ] Grafana admin password changed from the documented local placeholder
- [ ] Immutable SHA image tags for promotion; Trivy findings reviewed
- [ ] Non-root containers, resource limits, probes, NetworkPolicy reviewed
- [ ] TLS/auth/RBAC/backups added before any non-local exposure
