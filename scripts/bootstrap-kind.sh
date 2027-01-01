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
        hostPort: 8080
        protocol: TCP
      - containerPort: 443
        hostPort: 8443
        protocol: TCP
EOF
else
  echo "kind cluster '${CLUSTER_NAME}' already exists; skipping creation."
fi

# Pinned versions (flagship sprint Day 1): no floating main/stable refs.
INGRESS_NGINX_VERSION="controller-v1.11.3"
ARGOCD_VERSION="v2.13.3"
METRICS_SERVER_VERSION="v0.7.2"

kubectl apply -f "https://raw.githubusercontent.com/kubernetes/ingress-nginx/${INGRESS_NGINX_VERSION}/deploy/static/provider/kind/deploy.yaml"
kubectl wait --namespace ingress-nginx   --for=condition=ready pod   --selector=app.kubernetes.io/component=controller   --timeout=180s

for ns in kubegitops-dev kubegitops-staging kubegitops-prod argocd; do
  kubectl create namespace "${ns}" --dry-run=client -o yaml | kubectl apply -f -
done

# metrics-server so the API HPA has real metrics on kind (needs insecure kubelet TLS on kind).
kubectl apply -f "https://github.com/kubernetes-sigs/metrics-server/releases/download/${METRICS_SERVER_VERSION}/components.yaml"
kubectl patch deployment metrics-server -n kube-system --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'

if [[ "${APPLY_ARGOCD}" == "true" ]]; then
  # Server-side apply: Argo CD CRDs are too large for client-side apply annotations.
  kubectl apply --server-side --force-conflicts -n argocd -f "https://raw.githubusercontent.com/argoproj/argo-cd/${ARGOCD_VERSION}/manifests/install.yaml"
  kubectl wait --for=condition=available --timeout=300s deployment/argocd-server -n argocd
  kubectl apply -f argocd/projects/kubegitops-project.yaml
  kubectl apply -f argocd/app-of-apps.yaml
fi
