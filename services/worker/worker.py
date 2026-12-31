import json
import logging
import os
import signal
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": "worker",
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "extra") and isinstance(record.extra, dict):
            payload.update(record.extra)
        return json.dumps(payload)


def configure_logging() -> logging.Logger:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    log = logging.getLogger("kubegitops.worker")
    log.setLevel(level)
    log.handlers.clear()
    log.addHandler(handler)
    log.propagate = False
    return log


logger = configure_logging()


def write_heartbeat(heartbeat_file: Path) -> None:
    heartbeat_file.parent.mkdir(parents=True, exist_ok=True)
    heartbeat_file.write_text(datetime.now(timezone.utc).isoformat(), encoding="utf-8")


def process_job(job: Dict[str, Any]) -> Dict[str, Any]:
    job_id = job.get("job_id", "unknown")
    task = job.get("task", "noop")
    logger.info("job_processed", extra={"extra": {"job_id": job_id, "task": task}})
    return {"job_id": job_id, "task": task, "status": "done"}


def drain_queue_file(queue_file: Path) -> List[Dict[str, Any]]:
    if not queue_file.exists():
        return []
    raw_lines = [line.strip() for line in queue_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not raw_lines:
        return []

    queue_file.write_text("", encoding="utf-8")
    results: List[Dict[str, Any]] = []
    for line in raw_lines:
        try:
            job = json.loads(line)
        except json.JSONDecodeError:
            logger.warning("invalid_queue_entry", extra={"extra": {"entry": line}})
            continue
        results.append(process_job(job))
    return results


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            body = json.dumps({"status": "ok", "service": "worker"}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        return


def start_health_server(port: int) -> HTTPServer:
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def main() -> None:
    queue_file = Path(os.getenv("QUEUE_FILE", "/data/queue/jobs.jsonl"))
    heartbeat_file = Path(os.getenv("HEARTBEAT_FILE", "/tmp/worker.heartbeat"))
    poll_interval = float(os.getenv("POLL_INTERVAL_SECONDS", "2"))
    health_port = int(os.getenv("HEALTH_PORT", "8081"))

    stop_event = threading.Event()

    def handle_signal(signum: int, _frame: Any) -> None:
        logger.info("shutdown_signal_received", extra={"extra": {"signal": signum}})
        stop_event.set()

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    server = start_health_server(health_port)
    logger.info(
        "worker_started",
        extra={"extra": {"queue_file": str(queue_file), "health_port": health_port}},
    )

    try:
        while not stop_event.is_set():
            write_heartbeat(heartbeat_file)
            processed = drain_queue_file(queue_file)
            if not processed:
                logger.info("worker_idle_tick")
            stop_event.wait(poll_interval)
    finally:
        server.shutdown()
        server.server_close()
        logger.info("worker_stopped")


if __name__ == "__main__":
    main()
