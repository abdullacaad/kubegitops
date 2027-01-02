# KubeGitOps Flagship Sprint (started 1 Jan 2027)

Goal: turn KubeGitOps from a well-structured but cluster-unverified platform
into a real, verified deployment with evidence. Quality over quantity,
roughly five days. Nothing is claimed verified until a command output, a CI
run, or a screenshot proves it. Simulated data stays labelled simulated
until it is replaced with real data.

## Environment reality (Day 1)

The agent VM has no Docker daemon and no docker/kubectl/helm/kind binaries
installed, so a kind cluster cannot run there. Proof:
`docs/evidence/day1-local-environment.txt` (kind fails with
`exec: "docker": executable file not found in $PATH`).
kubectl/helm/kubeconform binaries were downloaded for local manifest
validation (`docs/evidence/day1-local-validation.txt`). The real cluster
evidence comes from GitHub Actions, where Docker is available:
`.github/workflows/kind-integration.yml` creates a kind cluster, loads the
built images, installs ingress-nginx, metrics-server and Argo CD, syncs the
app-of-apps from GitHub, smoke-tests, checks Prometheus scraping, and
demonstrates a rollback. Evidence is uploaded as a workflow artifact.

## Day 1 — real cluster in CI (this change)

- [x] Prove local VM cannot run kind (no Docker), record output
- [x] Local validation with downloaded tools: 20 pytest, ruff, yamllint,
      helm lint/template, kubectl kustomize for base/dev/staging/prod/
      monitoring, kubeconform strict (17/17, 17/17, 17/17, 17/17, 10/10;
      Helm 11/11 per values file), actionlint on the new workflow
- [x] Fix a real bug found by inspection: frontend nginx proxied to
      `api:8000`, which only resolves in Docker Compose. In Kubernetes the
      API service is `api-dev`/`api-staging`/`api-prod`, so the frontend
      to API path would have failed on a real cluster. `API_UPSTREAM` is
      now substituted at container start; overlays and the Helm chart set
      it per environment
- [x] Pin ingress-nginx/Argo CD/metrics-server versions in
      `scripts/bootstrap-kind.sh` (was floating `main`/`stable`), use
      server-side apply for Argo CD CRDs, add metrics-server for the HPA
- [x] Add `kind-integration` GitHub Actions workflow: kind cluster, image
      build + load under overlay tags, Argo CD app-of-apps sync (dev and
      staging automatic, prod manual through the Application operation),
      rollout checks in all three environments, ingress + port-forward
      smoke tests, Prometheus `up=1` scrape check, bad-image rollback
      demo with GitOps auto-sync paused and restored, evidence artifact
- [x] CI + kind-integration green: CI run #30 and Kind integration run #3
      on 1a54fd9, 1 Jan 2027
      (https://github.com/abdullacaad/kubegitops/actions/runs/53170471590).
      Argo CD Synced/Healthy in dev/staging/prod, smoke tests, Prometheus
      up=1, rollback demo passed. README limitations updated to match.

## Day 2 — dashboard on real data (done 2 Jan 2027)

- [x] Live reads: Argo CD Application status and Kubernetes
  deployment/pod/service/event state across dev/staging/prod, in-cluster
  ServiceAccount with read-only RBAC (get/list, no secrets), clearly
  labelled simulated fallback for local Compose use. Alerts derived from
  observed state.
- [x] Dashboard added to the Helm chart (templates/dashboard.yaml,
  liveData/rbac toggles; 16 kinds rendered per values file)
- [x] Verified on the real kind cluster in CI: Kind integration run #6
  (https://github.com/abdullacaad/kubegitops/actions/runs/53263482515)
  dashboard pod read 3 apps Synced/Healthy, 12 workloads Healthy,
  0 alerts, 20 events; CI #34 and Promote #34 green; 29 pytest local.
  Run #5 first failed on a real bug: the Argo CD AppProject did not
  whitelist ClusterRole/ClusterRoleBinding, fixed in 05dfda7.
- [x] Screenshot of the rendered live dashboard: run #6 caught the
  Streamlit loading skeleton, so scripts/screenshot-dashboard.mjs (CDP,
  waits for the LIVE banner) replaced it; Kind run #8 captured the real
  rendered console, saved as docs/screenshots/dashboard-live.png.
  Simulated screenshots stay labelled simulated.

## Day 3 — observability that fires (done 2 Jan 2027)

- [x] Grafana dashboard verified against real Prometheus data in CI: the
  dashboard JSON is now mounted in-cluster (configMapGenerator), the Grafana
  API search finds `kubegitops-overview`, a datasource-proxy query returns
  `up=1` for the dev API, and every panel query executes. Prometheus now
  has an `alerting:` section pointing at Alertmanager (it was missing, so
  alerts could never have been delivered).
- [x] Alertmanager routing tested with a forced alert: GitOps auto-sync
  paused (parent first), api-dev scaled to zero, ApiDown fired in
  Prometheus and arrived in Alertmanager, then the API was restored and
  reported `up=1` again. Alertmanager still uses a null receiver, so this
  proves delivery to Alertmanager, not notification to a human.
- [x] HPA load test: in-cluster HTTP load against svc/api-dev scaled the
  dev API above its starting replica count via metrics-server;
  `kubectl get hpa` before/after and pod metrics are in the evidence
  artifact.
- [x] Verified green: Kind integration run #11
  (https://github.com/abdullacaad/kubegitops/actions/runs/53272863155),
  CI #41 and Promote #41 on 58d5dd3; 32 pytest local. Two real failures
  first: CI #40 hit a Docker Hub 502 building the api image, and Kind #10
  timed out because Promote had advanced main past the workflow checkout,
  so dev pods pulled an image tag never loaded into kind — the workflow
  now also tags/loads image tags from main HEAD overlays.

## Day 4 — delivery hardening

- Image promotion proven end to end: CI SHA tag promoted dev to staging by
  Git commit, Argo CD sync observed; prod manual sync gate demonstrated
- Trivy gate review (currently CRITICAL only), SBOM or provenance if free
  tooling allows, NetworkPolicy enforcement check with a CNI that enforces
  it (kindnet does not; document or switch CNI in CI)
- Secrets: replace example secret flow with sealed-secrets or
  external-secrets local demo, or document why not

## Day 5 — evidence pack and write-up

- `docs/evidence/` curated: Argo CD applications, pods per environment,
  Prometheus targets, rollback log, HPA scaling, alert firing
- README rewritten around verified claims only, architecture diagram
  checked against reality, runbook tested step by step from a clean clone
  in CI
- Final LinkedIn post with a thumbnail showing the inside (real Argo CD /
  kubectl / dashboard evidence), no hashtags, no emojis

## Rules for every day

- Local tests and CI results reported separately, exact counts and run links
- Never label simulated as real; never fake a screenshot
- Fix red workflows inside the sprint before claiming a milestone
