.PHONY: help test lint validate compose-up compose-down obs-up obs-down monitoring-apply helm-lint helm-template kustomize-dev kustomize-staging kustomize-prod kind-up kind-down argocd-apply verify

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'

test: ## Run unit tests for api and worker
	pytest services/api/tests services/worker/tests services/dashboard/tests -v

lint: ## Run ruff and yamllint checks
	ruff check services/api services/worker
	yamllint -c .yamllint.yml .github k8s charts argocd docker-compose.yml

validate: ## Run full local validation script
	bash scripts/validate.sh

validate-manifests: helm-lint kustomize-dev kustomize-staging kustomize-prod ## Validate Helm and Kustomize manifests
	kubectl kustomize k8s/base > /dev/null
	kubectl kustomize argocd > /dev/null

compose-up: ## Build and start all services with Docker Compose
	docker compose up --build -d

compose-down: ## Stop and remove containers, networks, and volumes
	docker compose down -v

obs-up: ## Start observability stack with Docker Compose
	docker compose -f docker-compose.observability.yml up -d

obs-down: ## Stop observability stack and remove volumes
	docker compose -f docker-compose.observability.yml down -v

monitoring-apply: ## Apply Kubernetes monitoring stack
	kubectl apply -k k8s/monitoring

helm-lint: ## Lint the Helm chart
	helm lint charts/kubegitops

helm-template: ## Render Helm chart templates locally
	helm template kubegitops charts/kubegitops -f charts/kubegitops/values-dev.yaml

kustomize-dev: ## Render Kustomize dev overlay
	kubectl kustomize k8s/overlays/dev

kustomize-staging: ## Render Kustomize staging overlay
	kubectl kustomize k8s/overlays/staging

kustomize-prod: ## Render Kustomize prod overlay
	kubectl kustomize k8s/overlays/prod

kind-up: ## Bootstrap local kind cluster with ingress-nginx
	bash scripts/bootstrap-kind.sh

kind-down: ## Delete local kind cluster
	bash scripts/teardown-kind.sh

argocd-apply: ## Apply Argo CD project and app-of-apps manifests
	kubectl apply -f argocd/projects/kubegitops-project.yaml
	kubectl apply -f argocd/app-of-apps.yaml

verify: ## Inspect Kubernetes resources per environment
	bash scripts/verify.sh
