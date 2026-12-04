# Secure Docker App

A hands-on **DevSecOps and Kubernetes network security lab** built around a three-tier Nginx → Flask → PostgreSQL application. The project demonstrates container hardening, network segmentation, persistent storage, secrets handling, vulnerability scanning, software supply-chain visibility, and security-focused CI.

> **Scope:** This is a learning and portfolio project, not a production-ready deployment. Controls and validation differ between Docker Compose and Kubernetes.

## Architecture

### Docker Compose

```text
Client → localhost:8080 → Nginx → Flask → PostgreSQL
                            |       |
                    frontend-network  backend-network
                                            |
                                    Persistent volume
```

The Compose deployment publishes only Nginx to the host. The backend connects to both isolated Docker networks, while PostgreSQL is reachable through the backend network.

### Kubernetes (kind + Calico)

```text
                    port-forward :8082
                            |
                     secure-frontend
                       Nginx :80
                            |
                    TCP 5000 (allowed)
                            v
                       Service: backend
                            |
                     secure-backend
                       Flask :5000
                            |
                    TCP 5432 (allowed)
                            v
                    Service: database
                       (headless)
                            |
                   StatefulSet: postgres
                            |
                   PVC: postgres-data (1Gi)
```

The Kubernetes lab uses a dedicated **kind** cluster with **Calico** as its CNI. `kind-calico-config.yaml` disables kind's default CNI and configures `192.168.0.0/16` as the Pod subnet. Calico must be installed separately before deploying workloads.

## Security controls

| Area | Implementation |
|---|---|
| Container identity | Flask runs as UID 100 / GID 101 in Kubernetes |
| Container privileges | `runAsNonRoot`, `allowPrivilegeEscalation: false`, all capabilities dropped |
| Filesystem | Read-only Flask root filesystem with a writable `emptyDir` mounted at `/tmp` (64 MiB limit) |
| Syscall isolation | `seccompProfile: RuntimeDefault` for the Flask container |
| Kubernetes API exposure | Dedicated `backend-sa` with automatic ServiceAccount token mounting disabled |
| Database secrets | Kubernetes Secret mounted read-only as a file; no plaintext password committed |
| Network segmentation | Four Kubernetes NetworkPolicies enforced in the Calico lab |
| Persistence | PostgreSQL 18 StatefulSet and a 1 GiB PVC |
| CI security | Pytest, Ruff, Bandit, pip-audit, Docker security checks, Trivy image scans |
| Supply-chain visibility | CycloneDX SBOMs generated for backend and frontend in GitHub Actions |

NetworkPolicies are **layer 3/4 traffic controls**, not application authentication or authorization. Label-based permissions do not prove cryptographic workload identity.

## NetworkPolicy matrix (Kubernetes)

| Source | Destination | Port | Expected result |
|---|---|---|---|
| `secure-frontend` | `secure-backend` | TCP 5000 | Allow |
| `secure-backend` | `postgres` | TCP 5432 | Allow |
| `secure-frontend` | `postgres` | TCP 5432 | Deny |
| Unlabeled/unauthorized test Pod | `secure-backend` | TCP 5000 | Deny |
| Unlabeled/unauthorized test Pod | `postgres` | TCP 5432 | Deny |
| Frontend and backend | CoreDNS Pods | UDP/TCP 53 | Allow |

Application policies:

- `k8s/backend-ingress-networkpolicy.yaml`
- `k8s/backend-egress-networkpolicy.yaml`
- `k8s/frontend-egress-networkpolicy.yaml`
- `k8s/database-networkpolicy.yaml`

The `k8s/labs/network-lab-*.yaml` files are **separate training exercises**, not part of the application deployment. Do not apply all manifests recursively, as these policies represent independent testing scenarios.

## Run with Docker Compose

**Requirements:** Docker and Docker Compose.

```bash
cp .env.example .env
# Configure the required local environment values.
# Follow the local secrets setup used by compose.yaml;
# never commit .env or the secrets/ directory.
docker compose up -d --build
docker compose ps
curl -i http://localhost:8080/api/health
curl -i http://localhost:8080/api/db-health
```

Check `compose.yaml` and `.env.example` for the precise secret-file requirements before starting a fresh environment. Local file-backed Compose secrets are not equivalent to a managed production secret service.

## Deploy to Kubernetes (kind + Calico)

**Requirements:** Docker, `kind`, `kubectl`, and `openssl`. Commands below assume the `default` namespace and an isolated lab machine.

### 1. Create the kind cluster

```bash
kind create cluster --name secure-app-calico --config k8s/kind-calico-config.yaml
kubectl --context kind-secure-app-calico get nodes
```

### 2. Install Calico

The kind config **does not install Calico**. Install the Tigera operator, CRDs, and the Calico `Installation` custom resource using the [official Calico-on-kind guide](https://docs.tigera.io/calico/latest/getting-started/kubernetes/kind). The lab was tested using Calico **v3.33.0** and the Pod CIDR **`192.168.0.0/16`**; ensure the Calico IP pool CIDR matches the cluster config.

Verify Calico is healthy before proceeding:

```bash
kubectl --context kind-secure-app-calico get tigerastatus
kubectl --context kind-secure-app-calico get pods -n calico-system
kubectl --context kind-secure-app-calico get nodes
```

### 3. Build and import application images

The Kubernetes Deployments reference locally built image tags, not publicly hosted images.

```bash
docker build \
  -t secure-app-backend:k8s-v4 \
  ./backend

docker build --pull \
  -f frontend/Dockerfile.k8s \
  -t secure-app-frontend:k8s-v4 \
  ./frontend

kind load docker-image secure-app-backend:k8s-v4 \
  --name secure-app-calico

kind load docker-image secure-app-frontend:k8s-v4 \
  --name secure-app-calico
```

### 4. Create an independent test database Secret

```bash
umask 077
PASSWORD_FILE=$(mktemp)
openssl rand -hex 32 | tr -d '\n' > "$PASSWORD_FILE"
kubectl --context kind-secure-app-calico -n default create secret generic db-password \
  --from-file=db_password="$PASSWORD_FILE"
rm -f "$PASSWORD_FILE"
unset PASSWORD_FILE
```

Use a **different password** from other clusters or production environments. The Kubernetes manifests expect a Secret named `db-password` with a key named `db_password`.

### 5. Deploy the workloads in dependency order

```bash
CTX=kind-secure-app-calico
kubectl --context "$CTX" apply -f k8s/database-service.yaml
kubectl --context "$CTX" apply -f k8s/database-statefulset.yaml
kubectl --context "$CTX" rollout status statefulset/postgres --timeout=180s

kubectl --context "$CTX" apply -f k8s/backend-serviceaccount.yaml
kubectl --context "$CTX" apply -f k8s/backend-service.yaml
kubectl --context "$CTX" apply -f k8s/backend-deployment.yaml
kubectl --context "$CTX" rollout status deployment/secure-backend --timeout=180s

kubectl --context "$CTX" apply -f k8s/frontend-deployment.yaml
kubectl --context "$CTX" rollout status deployment/secure-frontend --timeout=180s
```

### 6. Apply application NetworkPolicies

```bash
kubectl --context "$CTX" apply -f k8s/database-networkpolicy.yaml
kubectl --context "$CTX" apply -f k8s/backend-ingress-networkpolicy.yaml
kubectl --context "$CTX" apply -f k8s/backend-egress-networkpolicy.yaml
kubectl --context "$CTX" apply -f k8s/frontend-egress-networkpolicy.yaml
kubectl --context "$CTX" get networkpolicies
```

These examples select Pods by label within the `default` namespace; their effective permissions can change if additional NetworkPolicies are created.

### 7. Verify application health

Run in one terminal:

```bash
kubectl --context "$CTX" port-forward deployment/secure-frontend 8082:8080
```

Then, in another terminal:

```bash
curl -i http://localhost:8082/api/health
curl -i http://localhost:8082/api/db-health
```

Both endpoints returned **HTTP 200** in the tested lab.

### 8. Negative connectivity tests

Create a test Pod **after** the cluster is healthy:

```bash
kubectl --context "$CTX" run db-unauthorized \
  --image=busybox:1.36 --labels=app=unauthorized \
  --command -- sleep 3600
kubectl --context "$CTX" wait --for=condition=Ready pod/db-unauthorized --timeout=120s
kubectl --context "$CTX" exec db-unauthorized -- \
  wget -qO- -T 3 http://backend:5000/health
```

The unauthorized call to Flask timed out in the tested lab. A direct TCP attempt from the unauthorized Pod to PostgreSQL also timed out. The frontend's direct attempt to connect to `database:5432` timed out, while `/api/db-health` still returned HTTP 200 through the authorized application path.

```bash
kubectl --context "$CTX" delete pod db-unauthorized --ignore-not-found
```

A timeout alone can have several causes; interpret negative tests alongside DNS checks, positive-control tests, and the applicable NetworkPolicies.

## CI/CD

The existing `.github/workflows/ci.yml` runs on pushes and pull requests and contains:

1. Python tests (`pytest`) and lint (`ruff`).
2. Static security analysis (`bandit`) and dependency audit (`pip-audit`).
3. Docker Compose security validation.
4. Backend/frontend Docker builds and container hardening checks.
5. Nginx configuration validation.
6. Trivy vulnerability scans of both images, failing on detected HIGH/CRITICAL findings.
7. CycloneDX SBOM generation and artifact upload.

**Planned:** validate Kubernetes manifests and network security policy requirements in CI. A workflow step's presence does not establish that its latest GitHub Actions run passed.

## Threat model

See [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md) for the STRIDE-based threat register, implemented mitigations, test evidence, and residual risks. The current document primarily describes the **Docker Compose** architecture; its Kubernetes trust boundaries should be documented separately.

## Known limitations

- The kind deployment is a **single-node local lab**, not a production availability or disaster recovery design.
- The Nginx Kubernetes Deployment does not yet include the same hardened `securityContext` documented for Flask.
- Local secrets and Kubernetes Secrets do not provide a complete production secrets-management system.
- No service-to-service mutual TLS or verified workload identity is configured in these manifests.
- Kubernetes policies are label-based and additive; additional policies or compromised authorized workloads may alter effective exposure.
- The sample deploy uses locally loaded application images rather than a signed and published release pipeline.
- Kubernetes configuration and security validation are not yet part of the existing CI workflow.

## Roadmap

- [ ] Add automated Kubernetes manifest and NetworkPolicy validation to CI.
- [ ] Expand threat-model coverage to Kubernetes trust boundaries.
- [ ] Add tests for network policy regressions.
- [x] Strengthen frontend runtime security settings.
- [ ] Improve logging, alerting, and operational documentation.
- [ ] Evaluate TLS, secret management, signing, and image provenance for a production-oriented deployment.

## Project layout

```text
backend/                 Flask app, Dockerfile, tests
frontend/                Nginx, static frontend, config
k8s/                     Kubernetes workloads, Services, NetworkPolicies, kind config
k8s/labs/                Isolated NetworkPolicy training exercises
scripts/                 Local container and Compose security checks
docs/THREAT_MODEL.md      STRIDE threat register
.github/workflows/ci.yml GitHub Actions security pipeline
compose.yaml             Docker Compose deployment
```

**Security note:** Never commit `.env`, local password files, kubeconfig credentials, or exported Secret values.
