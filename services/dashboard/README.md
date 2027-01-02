# KubeGitOps dashboard

Streamlit console on port 8501.

## Data modes (in priority order)

1. **Live cluster** (default in Kubernetes): when a ServiceAccount token is
   mounted and `DASHBOARD_LIVE_DATA` is not `false`, the dashboard reads the
   Kubernetes API (`https://kubernetes.default.svc`, CA-verified) with a
   dedicated read-only ServiceAccount: Argo CD Applications in `argocd`,
   plus deployments, pods, services and events in `kubegitops-dev`,
   `kubegitops-staging` and `kubegitops-prod`. RBAC is get/list only, no
   secrets, no write verbs (`k8s/base/dashboard-rbac.yaml`, Helm
   `dashboard.rbac.create`). Alerts are derived from observed state
   (OutOfSync/Degraded apps, unready deployments, non-Running pods,
   restarts). Verified on a real kind cluster in CI, Kind integration
   run #6 (2 Jan 2027): 3 apps Synced/Healthy, 12 workloads Healthy,
   0 alerts, 20 events.
2. **Live Argo CD API**: set `ARGOCD_SERVER` (`https://...`) and
   `ARGOCD_TOKEN` (read-only account, never commit them). Only the
   application list is live; workloads, alerts and events stay simulated
   and the page says so.
3. **Simulated** (Docker Compose / local): deterministic sample data,
   labelled SIMULATED on the page.

The mounted ServiceAccount token is never sent to an overridden API URL.
`KUBERNETES_API_URL=http://127.0.0.1:8001` with `kubectl proxy` works for
local testing.

The page has no login. It is ClusterIP-only with no ingress rule; use
port-forward and do not expose live mode publicly.

## Run locally (simulated)

```bash
cd services/dashboard
pip install -r requirements.txt pytest==8.3.4
pytest tests -q
streamlit run app.py
```

## On kind (live)

```bash
kubectl apply -k k8s/overlays/dev
kubectl -n kubegitops-dev port-forward svc/dashboard-dev 8501:8501
# or Helm: helm install kubegitops charts/kubegitops -f charts/kubegitops/values-dev.yaml
```
