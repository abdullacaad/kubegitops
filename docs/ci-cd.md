# CI/CD & GitOps Promotion

Validation checks are consolidated into `.github/workflows/ci.yml` (no separate `validate.yml` needed).

## Pipeline Overview

```mermaid
flowchart LR
    PR[PR / Push main] --> CI[CI Workflow
ruff, yamllint, pytest, helm, kustomize]
    CI --> Build[Docker Matrix + Trivy
api, worker, frontend]
    Build -->|main push| GHCR[(GHCR Packages
sha + latest)]
    CI -->|workflow_run success| AutoDev[Auto-Promote dev
[skip ci]]
    Manual[workflow_dispatch] --> Promote[Promote Overlay
dev -> staging -> prod]
    AutoDev --> Argo[Argo CD Sync]
    Promote --> Argo
```

## GHCR Packages
- `ghcr.io/abdullacaad/kubegitops-api`
- `ghcr.io/abdullacaad/kubegitops-worker`
- `ghcr.io/abdullacaad/kubegitops-frontend`

## Promotion & Rollback
- **Flow**: `dev` (auto-promoted on `main` CI success) -> `staging` (`workflow_dispatch`) -> `prod` (`workflow_dispatch`, manual Argo CD sync).
- **Rollback**: Re-run `promote.yml` with the previous known-good `image_tag` or revert the overlay commit (`git revert <sha>`).

## Required Repo Settings & Secrets
- **Secrets**: None beyond automatic `GITHUB_TOKEN`.
- **Permissions**: Workflow uses `contents: read` / `packages: write` in `ci.yml` and `contents: write` in `promote.yml`; ensure Settings -> Actions -> General allows workflow read/write permissions if required by org policy.
