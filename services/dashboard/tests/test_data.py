import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data  # noqa: E402


def test_apps_cover_all_services_and_envs():
    assert len(data.get_apps()) == len(data.ENVS) * len(data.SERVICES)


def test_env_filter():
    assert {a["env"] for a in data.get_apps("prod")} == {"prod"}


def test_unknown_env_rejected():
    with pytest.raises(ValueError):
        data.get_apps("qa")


def test_data_is_deterministic():
    assert data.get_apps() == data.get_apps()


def test_summary_counts():
    assert data.summary() == {"total": 12, "synced": 10, "healthy": 10, "degraded": 1, "alerts": 3}


def test_empty_summary():
    assert data.summary([], [])["total"] == 0


def test_prod_workload_replicas():
    api = data.get_workloads("prod")[0]
    assert api["ready"] == "3/3"


def test_alerts_filtered_by_env():
    assert [a["severity"] for a in data.get_alerts("staging")] == ["critical"]


def test_parse_argo():
    item = {"metadata": {"name": "kubegitops-dev"},
            "status": {"sync": {"status": "Synced", "revision": "abcdef123"}, "summary": {"images": ["r/api:dev"]}}}
    app = data.parse_argo({"items": [item]})[0]
    assert (app["env"], app["health"], app["revision"], app["image_tag"]) == ("dev", "Unknown", "abcdef1", "dev")


def test_live_requires_https():
    with pytest.raises(ValueError):
        data.fetch_live_apps("http://argo.local", "x")


# --- Live cluster data (Day 2, drafted by Claude) ---
import io  # noqa: E402
import json  # noqa: E402

DEPLOYMENTS = {"items": [{
    "metadata": {"name": "kubegitops-api", "labels": {"app": "api"}},
    "spec": {"replicas": 2, "selector": {"matchLabels": {"app": "api"}}},
    "status": {"readyReplicas": 1},
}]}
PODS = {"items": [
    {"metadata": {"name": "api-1", "labels": {"app": "api"}},
     "status": {"phase": "Running", "containerStatuses": [{"restartCount": 0}]}},
    {"metadata": {"name": "api-2", "labels": {"app": "api"}},
     "status": {"phase": "Running", "containerStatuses": [
         {"restartCount": 3, "state": {"waiting": {"reason": "CrashLoopBackOff"}}}]}},
]}
EVENTS = {"items": [
    {"type": "Normal", "reason": "Pulled", "lastTimestamp": "2027-01-01T10:00:00Z",
     "involvedObject": {"name": "kubegitops-api-abc"}},
    {"type": "Warning", "reason": "BackOff", "eventTime": "2027-01-01T10:00:00.500000Z",
     "involvedObject": {"name": "kubegitops-worker-abc"}},
]}
LIVE_APPS = {"items": [
    {"name": "api-dev", "service": "api", "env": "dev",
     "sync": "OutOfSync", "health": "Degraded"},
    {"name": "api-prod", "service": "api", "env": "prod",
     "sync": "Synced", "health": "Healthy"},
]}


class FakeOpener:
    def __init__(self):
        self.requests = []

    def __call__(self, request, timeout=None, context=None):
        self.requests.append(request)
        url = request.full_url
        if url.endswith("/applications"):
            body = LIVE_APPS
        elif url.endswith("/deployments"):
            body = DEPLOYMENTS
        elif url.endswith("/pods"):
            body = PODS
        elif url.endswith("/events"):
            body = EVENTS
        else:
            body = {"items": []}
        return io.BytesIO(json.dumps(body).encode())


@pytest.fixture()
def live_isolate(monkeypatch, tmp_path):
    monkeypatch.delenv("KUBERNETES_API_URL", raising=False)
    monkeypatch.delenv("KUBERNETES_TOKEN", raising=False)
    monkeypatch.setattr(data, "TOKEN_FILE", str(tmp_path / "token"))
    monkeypatch.setattr(data, "CA_FILE", str(tmp_path / "ca.crt"))
    monkeypatch.setattr(data, "parse_argo", lambda payload: payload["items"])


def test_parse_pods_and_deployments():
    pods = data.parse_pods(PODS, "dev")
    assert [p["restarts"] for p in pods] == [0, 3]
    assert data.parse_deployments(DEPLOYMENTS, "dev", pods) == [{
        "env": "dev", "deployment": "kubegitops-api", "ready": "1/2",
        "pods_running": 2, "service": "api", "status": "Progressing",
    }]


def test_live_missing_fields():
    row = data.parse_deployments({"items": [{}]}, "dev")[0]
    assert (row["ready"], row["status"], row["service"]) == ("0/0", "Unknown", "Unknown")
    pod = data.parse_pods({"items": [{}]}, "dev")[0]
    assert (pod["phase"], pod["restarts"]) == ("Unknown", 0)
    assert data.parse_events({}, "dev") == []


def test_derived_alerts():
    pods = data.parse_pods(PODS, "dev")
    workloads = data.parse_deployments(DEPLOYMENTS, "dev", pods)
    alerts = data.derive_alerts(LIVE_APPS["items"], workloads, pods)
    assert [a["alert"] for a in alerts] == [
        "ApplicationOutOfSync", "ApplicationDegraded",
        "DeploymentNotReady", "PodRestarts",
    ]
    assert alerts[-1]["severity"] == "critical"


def test_healthy_state_has_no_alerts():
    pods = data.parse_pods({"items": [{"status": {"phase": "Succeeded"}}]}, "dev")
    assert data.derive_alerts([LIVE_APPS["items"][1]], [], pods) == []


def test_live_events_sorted_and_capped():
    rows = data.parse_events(EVENTS, "dev")
    assert [r["service"] for r in rows] == ["worker", "api"]
    assert rows[0]["level"] == "WARN"
    assert len(data.parse_events({"items": EVENTS["items"] * 20}, "dev")) == 20


def test_fetch_all_envs(live_isolate):
    opener = FakeOpener()
    snap = data.fetch_cluster_snapshot(api_url="http://test", token="t", opener=opener)
    assert snap["source"] == "kubernetes"
    assert {w["env"] for w in snap["workloads"]} == set(data.ENVS)
    assert len(snap["apps"]) == 2
    assert len(snap["events"]) == 6
    assert len(opener.requests) == 13
    assert opener.requests[0].get_header("Authorization") == "Bearer t"


def test_fetch_env_filter_and_env_var_override(live_isolate, monkeypatch):
    monkeypatch.setenv("KUBERNETES_API_URL", "http://test/")
    opener = FakeOpener()
    snap = data.fetch_cluster_snapshot("dev", opener=opener)
    assert [a["env"] for a in snap["apps"]] == ["dev"]
    assert {w["env"] for w in snap["workloads"]} == {"dev"}
    assert all("kubegitops-prod" not in r.full_url for r in opener.requests)
    assert opener.requests[0].full_url == "http://test" + data.ARGO_APPS_PATH


def test_mounted_token_not_sent_to_override(live_isolate):
    with open(data.TOKEN_FILE, "w", encoding="utf-8") as handle:
        handle.write("secret")
    assert data.in_cluster()
    opener = FakeOpener()
    data.fetch_cluster_snapshot("dev", api_url="http://test", opener=opener)
    assert opener.requests[0].get_header("Authorization") is None


def test_fetch_invalid_env_and_not_in_cluster(live_isolate):
    assert not data.in_cluster()
    with pytest.raises(ValueError):
        data.fetch_cluster_snapshot("qa", opener=FakeOpener())
