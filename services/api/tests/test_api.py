import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main  # noqa: E402

client = TestClient(main.app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "api"


def test_ready():
    res = client.get("/ready")
    assert res.status_code == 200
    assert res.json()["status"] == "ready"


def test_metrics_prometheus_format():
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "text/plain" in res.headers["content-type"]
    assert "kubegitops_api_http_requests_total" in res.text
    assert "kubegitops_api_items_current" in res.text


def test_get_items():
    res = client.get("/api/items")
    assert res.status_code == 200
    items = res.json()
    assert isinstance(items, list)
    assert len(items) >= 2


def test_create_item_and_list():
    before = len(client.get("/api/items").json())
    res = client.post("/api/items", json={"name": "deploy-ingress", "status": "queued"})
    assert res.status_code == 201
    created = res.json()
    assert created["name"] == "deploy-ingress"
    assert created["status"] == "queued"
    assert "id" in created

    after = len(client.get("/api/items").json())
    assert after == before + 1


def test_create_item_rejects_blank_name():
    res = client.post("/api/items", json={"name": "   "})
    assert res.status_code == 400
