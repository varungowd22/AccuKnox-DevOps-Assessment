# AccuKnox DevOps Assessment

A small DevOps project that containerizes the **Wisecow** app, deploys it to Kubernetes with Ingress, automates image build/push with GitHub Actions, and includes Python health-check scripts.

Wisecow is a tiny shell service: on each connection it returns an HTTP response containing a random `fortune` rendered by `cowsay`, served with `nc` (netcat) on port **4499**.

## Repository structure

```text
.
├── .github/workflows/ci-cd.yaml   # GitHub Actions: build & push image to GHCR
├── kubernetes/
│   ├── deployment.yaml            # 2 replicas, image from GHCR, port 4499
│   ├── service.yaml               # ClusterIP service, 80 -> 4499
│   └── ingress.yaml               # wisecow.local -> wisecow-service:80 (TLS)
├── scripts/
│   ├── system_health.py           # CPU/load, memory, disk health (stdlib only)
│   └── app_health_checker.py      # HTTP health check with retries
└── wisecow/
    ├── Dockerfile                 # ubuntu:22.04 + fortune-mod, cowsay, netcat
    └── wisecow.sh                 # the app: fortune | cowsay over nc on 4499
```

## Run locally with Docker

```bash
docker build -t wisecow ./wisecow
docker run --rm -p 4499:4499 wisecow
curl http://localhost:4499
```

Or pull the published image:

```bash
docker run --rm -p 4499:4499 ghcr.io/varungowd22/accuknox-devops-assessment:latest
curl http://localhost:4499
```

## Deploy to Kubernetes

Prerequisites: a cluster (minikube, kind, k3s, or cloud), `kubectl` configured, and an Ingress controller (e.g. ingress-nginx) for the Ingress resource.

```bash
kubectl apply -f kubernetes/deployment.yaml
kubectl apply -f kubernetes/service.yaml
kubectl apply -f kubernetes/ingress.yaml

kubectl get pods,svc,ingress
kubectl rollout status deployment/wisecow
```

Quick check without Ingress:

```bash
kubectl port-forward svc/wisecow-service 4499:80
curl http://localhost:4499
```

With Ingress, point `wisecow.local` at your Ingress controller (for local clusters, add it to `/etc/hosts`), then:

```bash
curl -k https://wisecow.local
```

> The Ingress references a TLS secret named `wisecow-tls`. Create it before applying, or remove the `tls:` block for plain HTTP testing:
>
> ```bash
> kubectl create secret tls wisecow-tls --cert=tls.crt --key=tls.key
> ```

## CI/CD (GitHub Actions)

`.github/workflows/ci-cd.yaml` runs on pushes and pull requests to `main`:

1. Checks out the repository.
2. Logs in to GitHub Container Registry (`ghcr.io`) using `GITHUB_TOKEN` (push events only).
3. Builds `./wisecow/Dockerfile` and pushes:
   - `ghcr.io/varungowd22/accuknox-devops-assessment:latest`
   - `ghcr.io/varungowd22/accuknox-devops-assessment:<commit-sha>`

Pull requests build the image without pushing, so broken Dockerfiles are caught before merge.

## Health-check scripts

Both scripts use only the Python 3 standard library — no `pip install` needed.

### System health

Reports load average, memory, and disk usage; exits non-zero when a threshold is exceeded (useful in cron/CI).

```bash
python3 scripts/system_health.py
python3 scripts/system_health.py --disk-path / --memory-threshold 90 --disk-threshold 90
python3 scripts/system_health.py --json
```

### Application health

Polls an HTTP endpoint with retries and exits `0` only when the expected status is returned.

```bash
python3 scripts/app_health_checker.py --url http://localhost:4499
python3 scripts/app_health_checker.py --url https://wisecow.local --insecure --retries 5 --interval 2
```

Run either script with `--help` for all options.

## Notes

- App port: `4499` (container) → Service `80` → Ingress `wisecow.local`.
- Deployment image: `ghcr.io/varungowd22/accuknox-devops-assessment:latest`.
