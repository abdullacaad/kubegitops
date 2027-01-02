"""Day 3 observability wiring: Grafana dashboard + alert routing manifests."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_grafana_dashboard_copies_stay_identical():
    # Kustomize cannot read outside k8s/monitoring, so the dashboard JSON is
    # copied there; the Compose copy under observability/ must not drift.
    compose = json.loads(
        (ROOT / "observability/grafana/dashboards/kubegitops-overview.json").read_text()
    )
    k8s = json.loads((ROOT / "k8s/monitoring/kubegitops-overview.json").read_text())
    assert k8s == compose
    assert k8s["uid"] == "kubegitops-overview"


def test_prometheus_routes_alerts_to_alertmanager():
    manifest = (ROOT / "k8s/monitoring/prometheus.yaml").read_text()
    assert "alerting:" in manifest
    assert "alertmanager.monitoring.svc.cluster.local:9093" in manifest
    assert "alert: ApiDown" in manifest


def test_grafana_dashboard_is_mounted_where_provider_looks():
    manifest = (ROOT / "k8s/monitoring/grafana.yaml").read_text()
    assert "path: /etc/grafana/dashboards" in manifest
    assert "mountPath: /etc/grafana/dashboards" in manifest
    assert "name: grafana-dashboards" in manifest
    kustomization = (ROOT / "k8s/monitoring/kustomization.yaml").read_text()
    assert "kubegitops-overview.json" in kustomization
