# Secrets Management

**Never commit real secrets to Git.** Only `k8s/base/secret.example.yaml` with placeholder values is tracked in this repository. CI enforces this with a blocking Trivy secret scan.

The API consumes `kubegitops-secrets` through an optional `secretRef`, so it starts before the secret exists and picks the keys up on restart once it does.

## Local Development (`kind` / `minikube`)
Create the secret directly in your target namespace:

```bash
kubectl create secret generic kubegitops-secrets \
  --namespace kubegitops-dev \
  --from-literal=API_TOKEN='<your-token>' \
  --from-literal=WEBHOOK_SECRET='<your-secret>' \
  --dry-run=client -o yaml | kubectl apply -f -
```

## GitOps pattern: Sealed Secrets (verified Day 4)
Bitnami Sealed Secrets encrypts a `Secret` against the cluster controller's public key. Only the ciphertext (`SealedSecret`) goes in Git; the controller decrypts it in-cluster. This flow is exercised end to end in the kind-integration workflow: pinned controller install, `kubeseal` a throwaway secret, apply only the `SealedSecret`, verify the decrypted `Secret` keys exist and the API pod sees `API_TOKEN` (values are never printed).

```bash
# One-time per cluster: install the pinned controller
kubectl apply -f https://github.com/bitnami-labs/sealed-secrets/releases/download/v0.39.1/controller.yaml

# Seal (plaintext never leaves your machine)
kubectl create secret generic kubegitops-secrets \
  --namespace kubegitops-dev \
  --from-literal=API_TOKEN='<your-token>' \
  --from-literal=WEBHOOK_SECRET='<your-secret>' \
  --dry-run=client -o yaml > /tmp/plain-secret.yaml
kubeseal --format yaml < /tmp/plain-secret.yaml > sealed-secret.yaml
rm /tmp/plain-secret.yaml

# Commit sealed-secret.yaml; Argo CD applies it like any other manifest
kubectl apply -f sealed-secret.yaml
```

Notes:
- Default strict scope: a `SealedSecret` only decrypts under its own name and namespace.
- Back up the controller's sealing key (`kubectl get secret -n kube-system -l sealedsecrets.bitnami.com/sealed-secrets-key`) or a rebuilt cluster cannot decrypt existing ciphertext.
- External Secrets Operator is the alternative when secrets already live in a store such as Vault; it syncs at runtime instead of storing ciphertext in Git.
