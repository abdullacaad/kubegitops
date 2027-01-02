"""Day 4 delivery hardening: promotion, gates, policies, CI supply chain."""

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SHA = "a" * 40


def _overlay_tree(tmp_path):
    for env in ("dev", "staging", "prod"):
        overlay = tmp_path / "k8s" / "overlays" / env
        overlay.mkdir(parents=True)
        (overlay / "kustomization.yaml").write_text(
            "images:\n"
            '  - name: ghcr.io/abdullacaad/kubegitops-api\n'
            '    newTag: "0.1.0"\n'
            '  - name: ghcr.io/abdullacaad/kubegitops-worker\n'
            '    newTag: "0.1.0"\n'
        )
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy(ROOT / "scripts" / "promote.sh", scripts / "promote.sh")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    return tmp_path


def _promote(tree, env, tag):
    return subprocess.run(
        ["bash", "scripts/promote.sh", env, tag],
        cwd=tree,
        capture_output=True,
        text=True,
    )


def test_promote_updates_all_images(tmp_path):
    tree = _overlay_tree(tmp_path)
    result = _promote(tree, "staging", SHA)
    assert result.returncode == 0, result.stderr
    overlay = (tree / "k8s/overlays/staging/kustomization.yaml").read_text()
    assert overlay.count(f'newTag: "{SHA}"') == 2


def test_promote_same_tag_is_idempotent_noop(tmp_path):
    tree = _overlay_tree(tmp_path)
    assert _promote(tree, "dev", SHA).returncode == 0
    again = _promote(tree, "dev", SHA)
    assert again.returncode == 0, again.stderr
    assert "already at" in again.stdout


def test_promote_rejects_invalid_tag(tmp_path):
    tree = _overlay_tree(tmp_path)
    for bad in ("-leading-dash", "has space", "semi;colon", "a" * 129):
        assert _promote(tree, "dev", bad).returncode != 0, bad


def test_prod_promotion_requires_tag_in_staging(tmp_path):
    tree = _overlay_tree(tmp_path)
    refused = _promote(tree, "prod", SHA)
    assert refused.returncode != 0
    assert "not in staging" in refused.stderr
    assert _promote(tree, "staging", SHA).returncode == 0
    assert _promote(tree, "prod", SHA).returncode == 0


def test_prod_application_has_no_automated_sync():
    prod = (ROOT / "argocd/applications/kubegitops-prod.yaml").read_text()
    assert "automated:" not in prod
    for env in ("dev", "staging"):
        app = (ROOT / f"argocd/applications/kubegitops-{env}.yaml").read_text()
        assert "automated:" in app


def test_networkpolicies_cover_every_workload():
    policies = (ROOT / "k8s/base/networkpolicy.yaml").read_text()
    assert "kubegitops-default-deny-ingress" in policies
    for name in ("frontend", "api", "worker", "dashboard"):
        assert f"app.kubernetes.io/name: {name}" in policies
    # The old from-less API rule let anyone in; every ingress rule must now
    # name its sources.
    assert "kubernetes.io/metadata.name: monitoring" in policies
    assert "kubernetes.io/metadata.name: ingress-nginx" in policies
    assert policies.count("- from:") == 5


def test_ci_pushes_long_sha_and_gates_high_severity():
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    # Promote writes the full 40-char SHA into overlays; CI must push that
    # exact tag or overlays point at images that do not exist in GHCR.
    assert "type=sha,format=long" in ci
    assert "severity: HIGH,CRITICAL" in ci
    assert "imagetools inspect" in ci
    assert "scanners: secret" in ci
    assert "cyclonedx" in ci


def test_actions_are_sha_pinned_and_dependabot_watches_them():
    for workflow in (ROOT / ".github/workflows").glob("*.yml"):
        for line in workflow.read_text().splitlines():
            if "uses:" in line:
                ref = line.split("@", 1)[1].split()[0]
                assert len(ref) == 40 and all(
                    c in "0123456789abcdef" for c in ref
                ), f"{workflow.name}: {line.strip()}"
    dependabot = (ROOT / ".github/dependabot.yml").read_text()
    assert "github-actions" in dependabot
    assert "docker" in dependabot
    assert "pip" in dependabot


def test_auto_promote_only_from_same_repo_pushes():
    promote = (ROOT / ".github/workflows/promote.yml").read_text()
    assert "workflow_run.event == 'push'" in promote
    assert "head_repository.full_name == github.repository" in promote


def test_api_consumes_secret_optionally():
    deployment = (ROOT / "k8s/base/api-deployment.yaml").read_text()
    assert "secretRef:" in deployment
    assert "name: kubegitops-secrets" in deployment
    assert "optional: true" in deployment
