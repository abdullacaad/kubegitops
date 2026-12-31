"""Data layer for the dashboard. No Streamlit imports; simulated data is deterministic."""
import json
import urllib.request

ENVS = ("dev", "staging", "prod")
SERVICES = ("api", "worker", "frontend", "dashboard")
REPLICAS = {"dev": (1, 1, 1, 1), "staging": (2, 1, 1, 1), "prod": (3, 2, 2, 1)}
TAGS = {"dev": "dev", "staging": "staging", "prod": "0.1.0"}
REVISIONS = {"dev": "9f3c2a1", "staging": "4b7e8d0", "prod": "1a2b3c4"}
# (service, env) -> (sync, health); anything not listed is Synced and Healthy
ISSUES = {
    ("worker", "dev"): ("OutOfSync", "Progressing"),
    ("api", "staging"): ("Synced", "Degraded"),
    ("frontend", "prod"): ("OutOfSync", "Healthy"),
}
ALERTS = (
    ("critical", "staging", "api", "PodCrashLooping", "api container restarted 6 times in 10 minutes"),
    ("warning", "dev", "worker", "RolloutProgressing", "worker rollout has not finished after 5 minutes"),
    ("warning", "prod", "frontend", "ArgoOutOfSync", "frontend differs from Git"),
)
EVENTS = (
    ("10:42:07", "prod", "frontend", "WARN", "Live manifest drifted from Git; waiting for manual sync"),
    ("10:40:51", "staging", "api", "ERROR", "Readiness probe failed with HTTP 503"),
    ("10:38:19", "staging", "api", "INFO", "Sync to 4b7e8d0 succeeded"),
    ("10:31:02", "dev", "worker", "INFO", "Sync started for 9f3c2a1"),
    ("10:12:44", "prod", "api", "INFO", "Sync to 1a2b3c4 succeeded"),
)


def _envs(env):
    if env in (None, "all"):
        return ENVS
    if env not in ENVS:
        raise ValueError(f"unknown environment: {env}")
    return (env,)


def get_apps(env="all"):
    apps = []
    for e in _envs(env):
        for service in SERVICES:
            sync, health = ISSUES.get((service, e), ("Synced", "Healthy"))
            apps.append({"name": f"{service}-{e}", "service": service, "env": e, "sync": sync,
                         "health": health, "revision": REVISIONS[e], "image_tag": TAGS[e]})
    return apps


def get_workloads(env="all"):
    rows = []
    for e in _envs(env):
        for service, desired in zip(SERVICES, REPLICAS[e]):
            health = ISSUES.get((service, e), ("", "Healthy"))[1]
            ready = desired if health == "Healthy" else desired - 1
            port = {"api": 8000, "worker": 8081, "frontend": 8080, "dashboard": 8501}[service]
            rows.append({"env": e, "deployment": service, "ready": f"{ready}/{desired}",
                         "pods_running": ready, "service": f"{service}:{port}", "status": health})
    return rows


def get_alerts(env="all"):
    keys = ("severity", "env", "service", "alert", "detail")
    wanted = _envs(env)
    return [dict(zip(keys, a)) for a in ALERTS if a[1] in wanted]


def get_events(env="all"):
    keys = ("time", "env", "service", "level", "message")
    wanted = _envs(env)
    return [dict(zip(keys, ev)) for ev in EVENTS if ev[1] in wanted]


def summary(apps=None, alerts=None):
    apps = get_apps() if apps is None else apps
    alerts = get_alerts() if alerts is None else alerts
    return {"total": len(apps),
            "synced": sum(a["sync"] == "Synced" for a in apps),
            "healthy": sum(a["health"] == "Healthy" for a in apps),
            "degraded": sum(a["health"] == "Degraded" for a in apps),
            "alerts": len(alerts)}


def parse_argo(payload):
    """Map an Argo CD application list response to dashboard rows."""
    apps = []
    for item in payload.get("items") or []:
        name = item["metadata"]["name"]
        status = item.get("status", {})
        images = status.get("summary", {}).get("images", [])
        env = next((e for e in ENVS if name.endswith(f"-{e}")), "unknown")
        apps.append({"name": name, "service": name, "env": env,
                     "sync": status.get("sync", {}).get("status", "Unknown"),
                     "health": status.get("health", {}).get("status", "Unknown"),
                     "revision": status.get("sync", {}).get("revision", "")[:7],
                     "image_tag": ", ".join(sorted({i.rsplit(":", 1)[-1] for i in images}))})
    return apps


def fetch_live_apps(server, token, timeout=5):
    if not server.startswith("https://"):
        raise ValueError("ARGOCD_SERVER must start with https://")
    request = urllib.request.Request(f"{server.rstrip('/')}/api/v1/applications",
                                     headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return parse_argo(json.load(response))
