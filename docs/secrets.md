# Secrets Management

**Never commit real secrets to Git.** Only `k8s/base/secret.example.yaml` with placeholder values is tracked in this repository.

## Local Development (`kind` / `minikube`)
Create the secret directly in your target namespace:

```bash
kubectl create secret generic kubegitops-secrets   --namespace kubegitops-dev   --from-literal=API_TOKEN='dev-local-token'   --from-literal=WEBHOOK_SECRET='dev-webhook-secret'   --dry-run=client -o yaml | kubectl apply -f -
```

## GitOps Pattern (Sealed Secrets / External Secrets)
- **Bitnami Sealed Secrets (local/free)**: Encrypt a Kubernetes `Secret` offline using `kubeseal` and commit only the resulting `SealedSecret` manifest.
  ```bash
  kubeseal --format yaml < secret.yaml > sealed-secret.yaml
  ```
- **External Secrets Operator**: Sync secrets at runtime from a local or self-hosted store (e.g., Vault, SOPS + age) using `ExternalSecret` resources instead of storing plaintext values in Git.
