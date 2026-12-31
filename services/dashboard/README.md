# KubeGitOps dashboard

Streamlit console on port 8501. **Data is simulated by default** (one row per service per environment).

```bash
cd services/dashboard
pip install -r requirements.txt pytest==8.3.4
pytest tests -q
streamlit run app.py
```

## Optional live mode

Set `ARGOCD_SERVER` (`https://...`, with a certificate the container trusts) and `ARGOCD_TOKEN` (read-only account). Never commit them.
Only the application list is live; it shows one Argo app per environment. Workloads, alerts and events stay simulated.
`KUBECONFIG` live reading is not implemented.

The page has no login. Do not expose live mode publicly.

## On kind

```bash
docker build -t ghcr.io/abdullacaad/kubegitops-dashboard:0.1.0 services/dashboard
kind load docker-image ghcr.io/abdullacaad/kubegitops-dashboard:0.1.0 --name <cluster>
kubectl apply -k k8s/base
kubectl -n kubegitops port-forward svc/dashboard 8501:8501
```

Use port-forward: the NetworkPolicy does not open port 8501 to other pods, and there is no ingress rule.
The dev and staging overlays do not retag this image yet; it stays `0.1.0` there.
