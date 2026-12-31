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
