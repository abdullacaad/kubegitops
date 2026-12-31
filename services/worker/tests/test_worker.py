import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import worker  # noqa: E402


def test_process_job():
    result = worker.process_job({"job_id": "job-1", "task": "sync-repo"})
    assert result == {"job_id": "job-1", "task": "sync-repo", "status": "done"}


def test_drain_queue_file(tmp_path: Path):
    qfile = tmp_path / "jobs.jsonl"
    qfile.write_text(
        json.dumps({"job_id": "1", "task": "build"}) + "\n"
        + "not-json\n"
        + json.dumps({"job_id": "2", "task": "deploy"}) + "\n",
        encoding="utf-8",
    )
    results = worker.drain_queue_file(qfile)
    assert len(results) == 2
    assert results[0]["job_id"] == "1"
    assert results[1]["job_id"] == "2"
    assert qfile.read_text(encoding="utf-8") == ""


def test_drain_queue_file_missing(tmp_path: Path):
    qfile = tmp_path / "missing.jsonl"
    assert worker.drain_queue_file(qfile) == []


def test_write_heartbeat(tmp_path: Path):
    hb = tmp_path / "sub" / "worker.heartbeat"
    worker.write_heartbeat(hb)
    assert hb.exists()
    assert len(hb.read_text(encoding="utf-8").strip()) > 0
