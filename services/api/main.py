import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": "api",
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "extra") and isinstance(record.extra, dict):
            payload.update(record.extra)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def configure_logging() -> logging.Logger:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger("kubegitops.api")
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)
    root.propagate = False
    return root


APP_ENV = os.getenv("APP_ENV", "local")
QUEUE_FILE = os.getenv("QUEUE_FILE", "")
logger = configure_logging()

app = FastAPI(title="KubeGitOps API", version="0.1.0")

# In-memory store and simple Prometheus counters
ITEMS: List[Dict[str, str]] = [
    {"id": "seed-1", "name": "bootstrap-cluster", "status": "ready"},
    {"id": "seed-2", "name": "sync-argocd-apps", "status": "pending"},
]
METRICS: Dict[str, int] = {
    "http_requests_total": 0,
    "items_created_total": 0,
}
START_TIME = time.time()


class ItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    status: str = Field(default="pending", min_length=1, max_length=32)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    start = time.perf_counter()
    METRICS["http_requests_total"] += 1
    response: Response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        "http_request",
        extra={
            "extra": {
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "env": APP_ENV,
            }
        },
    )
    return response


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "api", "env": APP_ENV}


@app.get("/ready")
def ready() -> JSONResponse:
    return JSONResponse(
        status_code=200,
        content={"status": "ready", "items_count": len(ITEMS)},
    )


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    uptime = round(time.time() - START_TIME, 2)
    lines = [
        "# HELP kubegitops_api_http_requests_total Total HTTP requests handled.",
        "# TYPE kubegitops_api_http_requests_total counter",
        f"kubegitops_api_http_requests_total {METRICS['http_requests_total']}",
        "# HELP kubegitops_api_items_created_total Total items created via POST /api/items.",
        "# TYPE kubegitops_api_items_created_total counter",
        f"kubegitops_api_items_created_total {METRICS['items_created_total']}",
        "# HELP kubegitops_api_items_current Current number of items in memory.",
        "# TYPE kubegitops_api_items_current gauge",
        f"kubegitops_api_items_current {len(ITEMS)}",
        "# HELP kubegitops_api_uptime_seconds Process uptime in seconds.",
        "# TYPE kubegitops_api_uptime_seconds gauge",
        f"kubegitops_api_uptime_seconds {uptime}",
    ]
    return "\n".join(lines) + "\n"


@app.get("/api/items")
def list_items() -> List[Dict[str, str]]:
    return ITEMS


@app.post("/api/items", status_code=201)
def create_item(payload: ItemCreate) -> Dict[str, str]:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Item name cannot be blank")

    item = {
        "id": str(uuid4()),
        "name": name,
        "status": payload.status.strip() or "pending",
    }
    ITEMS.append(item)
    METRICS["items_created_total"] += 1

    if QUEUE_FILE:
        try:
            qpath = Path(QUEUE_FILE)
            qpath.parent.mkdir(parents=True, exist_ok=True)
            with qpath.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"job_id": item["id"], "task": item["name"]}) + "\n")
        except OSError as exc:
            logger.warning("queue_enqueue_failed", extra={"extra": {"error": str(exc)}})

    logger.info("item_created", extra={"extra": {"item_id": item["id"], "name": item["name"]}})
    return item
