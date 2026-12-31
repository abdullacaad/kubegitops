# Observability

## Run with Docker Compose
```bash
make compose-up
make obs-up
```
- Prometheus: `http://localhost:9090`
- Alertmanager: `http://localhost:9093`
- Grafana: `http://localhost:3000` (replace `GF_SECURITY_ADMIN_PASSWORD` placeholder before any shared/exposed use)

## Run in Kubernetes
```bash
make monitoring-apply
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

## Dashboards & Alerts
- Dashboard: `observability/grafana/dashboards/kubegitops-overview.json` (provisioned automatically in Compose).
- Alerts: `ApiDown`, `HighErrorRate`, `HighLatency` (placeholder until latency histogram is exported), `WorkerDown`, `PodCrashLooping` (requires `kube-state-metrics`), `HpaMaxed`.

## Structured Log Querying
```bash
kubectl logs -n kubegitops-dev deploy/api-dev | jq -c 'select(.level == "ERROR" or .status_code >= 500)'
```

## Real Cluster Requirements
- Live scraping of `kubegitops-{dev,staging,prod}` services, `PodCrashLooping`, and `HpaMaxed` require a running cluster with `kube-state-metrics` and `metrics-server`.
