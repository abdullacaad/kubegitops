# KubeGitOps Progress

Six planned steps plus Step 7 (dashboard) complete (31 Dec 2026). Built step by step by prompting free AIs in rotation; the repository owner directed the work and did not personally write every AI-generated line.

| Step | Scope | AI used | Status |
|---|---|---|---|
| 1 | API/worker/frontend services, Dockerfiles, Compose, tests | Gemini (Claude limited until 5:40 AM) | Complete |
| 2 | K8s base, Kustomize overlays dev/staging/prod, Helm chart, secrets docs | Gemini | Complete |
| 3 | Argo CD AppProject/Applications/ApplicationSet/app-of-apps, kind scripts | Gemini | Complete |
| 4 | GitHub Actions CI (lint/test/helm/kustomize/build/Trivy/GHCR) + promote workflow | Gemini | Complete |
| 5 | Prometheus/Grafana/Alertmanager, dashboard, k8s/monitoring, compose overlay | Gemini | Complete |
| 6 | Runbook, architecture, validate.sh, LICENSE, CONTRIBUTING, final README/Makefile | ChatGPT (Gemini limit reset 03:26, Claude limited) | Complete |
| 7 | Streamlit GitOps dashboard, k8s base manifests, Compose, CI | Claude | Code complete; cluster unverified |

Gemini conversation: https://gemini.google.com/app/e937fcbef735c02d
ChatGPT conversation: https://chatgpt.com/c/6b357742-5f28-83e8-8f1e-50c3493a874d

## Local verification (actually run)
- 20 pytest passed (API + worker + dashboard data layer, re-verified locally after Step 7 merge)
- ruff check passed; yamllint passed
- helm lint passed; helm template rendered (11 kinds, dev values; all values files in validate.sh)
- kubectl kustomize passed: base, dev/staging/prod overlays (15 kinds each), argocd (6 kinds), k8s/monitoring (10 kinds)
- Grafana dashboard JSON valid (4 panels); bash -n passed on scripts
- Fixes applied during verification: Kustomize configMapGenerator merge replaced with JSON6902 patches; prod overlay duplicate `patches` key merged and patch namespace/indentation fixed; ApplicationSet conditional moved to templatePatch; unused import and long CI line fixed

## Step 7 checks
Claude sandbox: Streamlit AppTest with filters passed, `/_stcore/health` returned ok. Re-verified locally after merge: 20 pytest, ruff, yamllint, kubectl kustomize (base/overlays/argocd/monitoring), helm lint.
Not run: docker build, docker compose, Trivy, live cluster.

## Needs a real cluster (not claimed verified)
Argo CD sync/reconciliation, ingress routing, HPA scaling (metrics-server), Prometheus scraping/alert firing, GHCR pulls, rollback on a live cluster.
Dashboard pods on kind, its live Argo CD mode, the Docker image build and the updated GitHub Actions run are also unverified.

## CI fix (31 Dec 2026 evening)
Promote workflow failure root cause: literal newline inside the regex character class in scripts/promote.sh caused a Python SyntaxError. Fixed to `[^"\s]+`; dashboard image added to dev/staging/prod overlay image lists so promotion covers all four services. Verified promote.sh in a temporary git repo (dev overlay tags updated, exit 0). Pushed as fdadd5f. CI + Promote re-run pending verification.

## Flagship Sprint Day 1 (1 Jan 2027)
Started the ~5-day flagship sprint (plan: docs/flagship-sprint.md) to turn
KubeGitOps into a real, verified deployment. The agent VM has no Docker, so
kind cannot run there (proof: docs/evidence/day1-local-environment.txt);
real-cluster evidence runs in GitHub Actions instead.
- Downloaded kubectl v1.31.4 / helm v3.16.4 / kubeconform v0.6.7 / kind
  v0.25.0 for local validation: 20 pytest passed, ruff clean, yamllint
  clean, helm lint + template (11/11 kubeconform strict per values file),
  kubectl kustomize base/dev/staging/prod (17/17 each) and monitoring
  (10/10), actionlint clean. Log: docs/evidence/day1-local-validation.txt
- Bug found and fixed: frontend nginx proxied to `api:8000` (Compose-only
  DNS); in Kubernetes the service is api-dev/-staging/-prod. API_UPSTREAM
  is now substituted at container start and set per overlay and in Helm.
- scripts/bootstrap-kind.sh: pinned ingress-nginx controller-v1.11.3,
  Argo CD v2.13.3 (server-side apply for CRDs), metrics-server v0.7.2.
- New workflow .github/workflows/kind-integration.yml: real kind cluster in
  CI, images built and loaded under overlay tags, Argo CD app-of-apps sync
  (dev/staging automatic, prod manual), rollouts in all environments,
  ingress + port-forward smoke tests, Prometheus up=1 scrape check,
  bad-image rollback demo, evidence artifact upload.
- Verified green: CI run #30 and Kind integration run #3 on 1a54fd9
  (https://github.com/abdullacaad/kubegitops/actions/runs/53170471590).
  Real kind cluster in CI: Argo CD app-of-apps Synced/Healthy in dev,
  staging and prod (prod manual sync), rollouts in all environments,
  ingress + port-forward smoke tests passed, Prometheus up=1 for the dev
  API, bad-image rollback demo passed with GitOps restored, evidence
  artifact uploaded.
- Two real bugs found by the cluster runs and fixed: (1) kind ingress host
  ports 80/443 collide on GitHub runners, moved to 8080/8443; (2) all
  environments shared ingress host kubegitops.local, rejected by the
  ingress-nginx admission webhook for staging/prod — hosts are now
  dev/staging/prod.kubegitops.local, and Argo CD ignores HPA-managed
  Deployment replicas so scaling does not read as drift.
Days 2-5: dashboard on real Argo CD/Kubernetes data + Helm dashboard,
Grafana/alert firing + HPA load test, promotion end to end + policy
hardening, evidence pack + README rewrite. Detail in docs/flagship-sprint.md.

## Flagship Sprint Day 2 (2 Jan 2027)
Dashboard on real data + Helm dashboard. Built via AI rotation: Claude
drafted the live-cluster data layer, Gemini drafted the Helm dashboard
template (probe/selector bugs fixed during integration), ChatGPT reviewed
the RBAC design (cross-environment read is intentional; no-login page
documented as a limitation, ClusterIP/port-forward only).
- services/dashboard/data.py: fetch_cluster_snapshot reads Argo CD
  Applications + deployments/pods/services/events in all three
  environments via the Kubernetes API (stdlib only, CA-verified, mounted
  token never sent to an overridden URL). Alerts derived from observed
  state. Simulated fallback stays labelled; Argo-API-only mode kept.
- Read-only RBAC (get/list, no secrets): Kustomize base
  dashboard-rbac.yaml (per-env ServiceAccount/ClusterRole/Binding via
  nameSuffix) and Helm templates/dashboard.yaml (dashboard.enabled,
  liveData, rbac.create toggles; chart now renders 16 kinds).
- Real bug found by the cluster: Kind run #5 failed sync because the
  Argo CD AppProject did not whitelist ClusterRole/ClusterRoleBinding.
  Fixed in argocd/projects/kubegitops-project.yaml (05dfda7).
- Verified: 29 pytest local (was 20), ruff/yamllint clean, helm
  lint/template all values, kubectl kustomize all overlays (20 kinds
  each), Streamlit AppTest simulated mode. GitHub CI #34 passed,
  Promote #34 passed, Kind integration run #6 passed
  (https://github.com/abdullacaad/kubegitops/actions/runs/53263482515):
  dashboard pod read 3 Argo CD apps Synced/Healthy, 12 workloads
  Healthy, 0 derived alerts, 20 events. Evidence artifact downloaded;
  dashboard-live-summary.txt matches. The CI screenshot caught the
  Streamlit loading skeleton, so scripts/screenshot-dashboard.mjs now
  drives Chrome over CDP and waits for the rendered banner (best-effort
  step; retest on next kind run).
Days 3-5 next: Grafana/alert firing + HPA load, promotion + hardening,
evidence pack. Detail in docs/flagship-sprint.md.

## Flagship Sprint Day 3 (2 Jan 2027)
Observability that fires. Claude drafted the verification design (first in
rotation, no limit hit); names/timing adapted during integration.
- Real gaps found and fixed: k8s Prometheus had no `alerting:` section (alerts
  could never reach Alertmanager), and the Grafana dashboard JSON was never
  mounted in-cluster (provider pointed at an empty directory). Dashboard JSON
  now via configMapGenerator in k8s/monitoring (copy kept identical to the
  Compose one by a test), Grafana provider path /etc/grafana/dashboards.
- Kind workflow Day 3 steps: Grafana API search + datasource-proxy up=1 +
  every panel query executes; forced ApiDown (pause auto-sync parent-first,
  scale api-dev to zero, alert fires in Prometheus and arrives in
  Alertmanager, restore to up=1); HPA load test (in-cluster curl loadgen
  against svc/api-dev, ready replicas rise above the starting count,
  hpa before/after in evidence artifact).
- Failures first, fixed in-cycle: CI #40 Docker Hub 502 on the api image
  build; Kind #10 Argo sync timeout — Promote had advanced main past the
  workflow checkout, so dev pods pulled a tag never loaded into kind. The
  workflow now also tags/loads image tags read from main HEAD overlays.
- Verified: 32 pytest local (was 29), ruff clean, kubectl kustomize all
  overlays/monitoring (11 kinds), helm lint, workflow shell syntax checked.
  GitHub CI #41 + Promote #41 + Kind integration #11 all green on 58d5dd3
  (https://github.com/abdullacaad/kubegitops/actions/runs/53272863155).
  Alertmanager receiver is still null: delivery to Alertmanager is proven,
  human notification is not.
Days 4-5 next: promotion end-to-end + hardening, evidence pack.
