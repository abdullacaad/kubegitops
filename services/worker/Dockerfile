FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    QUEUE_FILE=/data/queue/jobs.jsonl \
    HEARTBEAT_FILE=/tmp/worker.heartbeat \
    HEALTH_PORT=8081

RUN groupadd -r workeruser && useradd -r -g workeruser -d /app -s /sbin/nologin workeruser \
    && mkdir -p /app /data/queue \
    && chown -R workeruser:workeruser /app /data/queue

WORKDIR /app
COPY --chown=workeruser:workeruser worker.py .

USER workeruser
EXPOSE 8081

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8081/health')"

CMD ["python", "worker.py"]
