# Argo CD on Local `kind`

## 1. Install Argo CD
```bash
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl wait --for=condition=available --timeout=300s deployment/argocd-server -n argocd
```

## 2. Access UI & Admin Password
```bash
kubectl port-forward svc/argocd-server -n argocd 8080:443
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo
```

## 3. Apply Project & App-of-Apps
```bash
kubectl apply -f argocd/projects/kubegitops-project.yaml
kubectl apply -f argocd/app-of-apps.yaml
```

## 4. Sync, Promotion & Rollback
- **Manual sync (`prod`)**: `argocd app sync kubegitops-prod` (or via UI).
- **Promotion (`dev` -> `staging` -> `prod`)**: Update `newTag` in `k8s/overlays/staging/kustomization.yaml` and commit/push, then promote to `k8s/overlays/prod/kustomization.yaml` and sync `kubegitops-prod`.
- **Rollback**: `argocd app rollback kubegitops-prod <revision>` or revert the offending Git commit (`git revert <sha>`) and let Argo CD reconcile.
- **Optional Argo CD Image Updater**: Not required for Step 3; can be installed later to automate digest/tag commits on `dev` and `staging`.
