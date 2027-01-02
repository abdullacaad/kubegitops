"""Data layer for the dashboard. No Streamlit imports.

Simulated data is deterministic and labelled simulated in the UI. When the
dashboard runs in a cluster with a read-only ServiceAccount, the live
snapshot below reads real Argo CD Application and Kubernetes state.
"""
import json
import os
import ssl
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


# ---------------------------------------------------------------------------
# Live cluster access (read-only, stdlib only; drafted by Claude, Day 2)
#
# RBAC needed by the dashboard ServiceAccount (get/list only):
#   argocd namespace:        applications.argoproj.io
#   kubegitops-<env>:        deployments.apps, pods, services, events
# ---------------------------------------------------------------------------
IN_CLUSTER_URL = "https://kubernetes.default.svc"
TOKEN_FILE = "/var/run/secrets/kubernetes.io/serviceaccount/token"
CA_FILE = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
ARGO_APPS_PATH = "/apis/argoproj.io/v1alpha1/namespaces/argocd/applications"

EVENT_LIMIT = 20
_SERVICE_LABELS = ("app.kubernetes.io/component", "app.kubernetes.io/name", "app")


def in_cluster():
    """True when a ServiceAccount token is mounted."""
    return os.path.isfile(TOKEN_FILE)


def _service_of(labels=None, name=""):
    """Map labels, then the object name, to one of SERVICES."""
    candidates = [(labels or {}).get(key) for key in _SERVICE_LABELS] + [name]
    for value in filter(None, candidates):
        if value in SERVICES:
            return value
        for part in value.split("-"):
            if part in SERVICES:
                return part
    return "Unknown"


def _matches(selector, labels):
    return bool(selector) and all(labels.get(k) == v for k, v in selector.items())


def parse_pods(payload, env):
    rows = []
    for item in payload.get("items") or []:
        meta = item.get("metadata") or {}
        status = item.get("status") or {}
        containers = status.get("containerStatuses") or []
        reasons = [
            ((c.get("state") or {}).get(kind) or {}).get("reason")
            for c in containers
            for kind in ("waiting", "terminated")
        ]
        name = meta.get("name") or "Unknown"
        labels = meta.get("labels") or {}
        rows.append({
            "name": name,
            "env": env,
            "service": _service_of(labels, name),
            "labels": labels,
            "phase": status.get("phase") or "Unknown",
            "restarts": sum(c.get("restartCount") or 0 for c in containers),
            "reason": next((r for r in reasons if r), status.get("reason") or ""),
        })
    return rows


def parse_deployments(payload, env, pods=(), services=None):
    """pods: output of parse_pods. services: raw Service list payload."""
    rows = []
    for item in payload.get("items") or []:
        meta = item.get("metadata") or {}
        spec = item.get("spec") or {}
        status = item.get("status") or {}
        name = meta.get("name") or "Unknown"
        desired = spec.get("replicas")
        if desired is None:
            desired = status.get("replicas") or 0
        ready = status.get("readyReplicas") or 0
        selector = (spec.get("selector") or {}).get("matchLabels") or {}
        running = sum(
            1 for p in pods
            if p["env"] == env and p["phase"] == "Running"
            and _matches(selector, p["labels"])
        )
        service = _service_of(meta.get("labels"), name)
        if service == "Unknown":
            template = spec.get("template") or {}
            pod_labels = (template.get("metadata") or {}).get("labels") or {}
            for svc in (services or {}).get("items") or []:
                if _matches((svc.get("spec") or {}).get("selector"), pod_labels):
                    svc_meta = svc.get("metadata") or {}
                    service = _service_of(svc_meta.get("labels"), svc_meta.get("name") or "")
                    break
        if desired == 0:
            state = "Unknown" if "replicas" not in spec else "ScaledToZero"
        elif ready >= desired:
            state = "Healthy"
        elif ready == 0:
            state = "Degraded"
        else:
            state = "Progressing"
        rows.append({
            "env": env,
            "deployment": name,
            "ready": f"{ready}/{desired}",
            "pods_running": running,
            "service": service,
            "status": state,
        })
    return rows


def derive_alerts(apps, workloads, pods):
    """Alerts derived only from observed state."""
    alerts = []

    def add(severity, row, alert, detail):
        alerts.append({
            "severity": severity,
            "env": row.get("env", "Unknown"),
            "service": row.get("service", "Unknown"),
            "alert": alert,
            "detail": detail,
        })

    for app in apps:
        name = app.get("name", "Unknown")
        if app.get("sync") == "OutOfSync":
            add("warning", app, "ApplicationOutOfSync", f"{name} is OutOfSync")
        if app.get("health") == "Degraded":
            add("critical", app, "ApplicationDegraded", f"{name} health is Degraded")

    for workload in workloads:
        ready, desired = (int(n) for n in workload["ready"].split("/"))
        if ready < desired:
            add("critical" if ready == 0 else "warning", workload, "DeploymentNotReady",
                f"{workload['deployment']}: {ready}/{desired} replicas ready")

    for pod in pods:
        reason = f" ({pod['reason']})" if pod["reason"] else ""
        crashing = pod["reason"] == "CrashLoopBackOff" or pod["phase"] == "Failed"
        severity = "critical" if crashing else "warning"
        if pod["phase"] not in ("Running", "Succeeded"):
            add(severity, pod, "PodNotRunning",
                f"{pod['name']}: phase {pod['phase']}{reason}")
        if pod["restarts"] > 0:
            add(severity, pod, "PodRestarts",
                f"{pod['name']}: {pod['restarts']} restart(s){reason}")
    return alerts


def _newest_first(events):
    return sorted(events, key=lambda e: e["time"].rstrip("Z"), reverse=True)[:EVENT_LIMIT]


def parse_events(payload, env):
    rows = []
    for item in payload.get("items") or []:
        meta = item.get("metadata") or {}
        obj = item.get("involvedObject") or {}
        when = (
            (item.get("series") or {}).get("lastObservedTime")
            or item.get("lastTimestamp")
            or item.get("eventTime")
            or item.get("firstTimestamp")
            or meta.get("creationTimestamp")
            or ""
        )
        reason = item.get("reason") or "Unknown"
        rows.append({
            "time": when,
            "env": env,
            "service": _service_of(name=obj.get("name") or ""),
            "level": "WARN" if item.get("type") == "Warning" else "INFO",
            "message": f"{reason}: {item.get('message') or ''} [{obj.get('name') or 'Unknown'}]",
        })
    return _newest_first(rows)


def fetch_cluster_snapshot(env="all", api_url=None, token=None, ca_file=None,
                           timeout=5, opener=None):
    """Read one snapshot from the Kubernetes API. Errors propagate to caller.

    opener has the signature of urllib.request.urlopen. For local testing,
    run `kubectl proxy` and set KUBERNETES_API_URL=http://127.0.0.1:8001.
    The mounted ServiceAccount token is never sent to an overridden URL.
    """
    if env != "all" and env not in ENVS:
        raise ValueError(f"unknown env: {env!r}")
    url = (api_url or os.environ.get("KUBERNETES_API_URL") or IN_CLUSTER_URL).rstrip("/")
    token = token or os.environ.get("KUBERNETES_TOKEN")
    default_target = url == IN_CLUSTER_URL
    if not token and default_target and in_cluster():
        with open(TOKEN_FILE, encoding="utf-8") as handle:
            token = handle.read().strip()
    if not ca_file and default_target and os.path.isfile(CA_FILE):
        ca_file = CA_FILE
    context = ssl.create_default_context(cafile=ca_file) if url.startswith("https://") else None
    opener = opener or urllib.request.urlopen

    def get(path):
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(url + path, headers=headers)
        with opener(request, timeout=timeout, context=context) as response:
            return json.load(response)

    selected = ENVS if env == "all" else (env,)
    apps = [a for a in parse_argo(get(ARGO_APPS_PATH)) if a.get("env") in selected]
    workloads, pods, events = [], [], []
    for current in selected:
        namespace = f"kubegitops-{current}"
        core = f"/api/v1/namespaces/{namespace}"
        env_pods = parse_pods(get(f"{core}/pods"), current)
        workloads += parse_deployments(
            get(f"/apis/apps/v1/namespaces/{namespace}/deployments"),
            current, env_pods, get(f"{core}/services"),
        )
        pods += env_pods
        events += parse_events(get(f"{core}/events"), current)

    return {
        "apps": apps,
        "workloads": workloads,
        "alerts": derive_alerts(apps, workloads, pods),
        "events": _newest_first(events),
        "source": "kubernetes",
    }
