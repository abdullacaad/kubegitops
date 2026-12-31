# Contributing to KubeGitOps

1. Fork, branch, keep changes focused. Never commit real secrets, tokens or keys.
2. Run `./scripts/validate.sh` and `python -m pytest services/api/tests services/worker/tests` before a PR.
3. Deployment state lives in Git: change Helm values, Kustomize overlays or Argo CD definitions, not undocumented cluster edits.
4. PRs explain what/why, include tests for behaviour changes, and update docs when commands, ports or workflows change.
5. Report security concerns privately to the repository owner.
6. Contributions are licensed under the MIT License.
