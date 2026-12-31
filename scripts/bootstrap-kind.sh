#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="kubegitops"
APPLY_ARGOCD=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-argocd)
      APPLY_ARGOCD=true
      shift
      ;;
    *)
      echo "Unknown flag: $1" >&2
      exit 1
      ;;
  esac
done

if ! kind get clusters | grep -qx "${CLUSTER_NAME}"; then
  cat <<'EOF' | kind create cluster --name "${CLUSTER_NAME}" --config=-
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
name: kubegitops
nodes:
  - role: control-plane
    kubeadmConfigPatches:
      - |
        kind: InitConfiguration
        nodeRegistration:
          kubeletExtraArgs:
            node-labels: "ingress-ready=true"
    extraPortMappings:
      - containerPort: 80
        hostPort: 80
        protocol: TCP
      - containerPort: 443
        hostPort: 443
        protocol: TCP
EOF
else
  echo "kind cluster '${CLUSTER_NAME}' already exists; skipping creation."
fi

kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/kind/deploy.yaml
kubectl wait --namespace ingress-nginx   --for=condition=ready pod   --selector=app.kubernetes.io/component=controller   --timeout=180s

for ns in kubegitops-dev kubegitops-staging kubegitops-prod argocd; do
  kubectl create namespace "${ns}" --dry-run=client -o yaml | kubectl apply -f -
done

if [[ "${APPLY_ARGOCD}" == "true" ]]; then
  kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
  kubectl wait --for=condition=available --timeout=300s deployment/argocd-server -n argocd
  kubectl apply -f argocd/projects/kubegitops-project.yaml
  kubectl apply -f argocd/app-of-apps.yaml
fi
