# Secure Docker App

[![Secure App CI](https://github.com/i-ttalo/secure-docker-app/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/i-ttalo/secure-docker-app/actions/workflows/ci.yml)
![Docker](https://img.shields.io/badge/Docker-Containers-2496ED?logo=docker&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-kind%20%2B%20Calico-326CE5?logo=kubernetes&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-Metrics-E6522C?logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-Dashboards-F46800?logo=grafana&logoColor=white)

**José Ítalo**, aspiring DevOps / Cloud / Security engineer, open to junior roles · [GitHub](https://github.com/i-ttalo)

I built this project to take a simple **Nginx → Flask → PostgreSQL** application through practical security improvements: hardened containers, network isolation, Kubernetes policies, secrets, CI security gates, and application and cluster observability. The focus is on **verifiable controls and documented trade-offs**, not production-readiness claims.

> **In short:** three-tier application · Docker Compose and kind/Calico · 4 application NetworkPolicies · 4 GitHub Actions CI jobs · custom Flask metrics and a 9-panel Grafana dashboard provisioned as code.
>
> **Scope:** Educational single-node lab, not a production deployment. Compose and Kubernetes have different controls and threat boundaries.

<!-- PORTFOLIO-STYLE-V1 -->

---

## What this project shows

| Skill | Where to see it |
| --- | --- |
| **Container security** | [Backend](backend/Dockerfile) and [Kubernetes frontend](frontend/Dockerfile.k8s) images; non-root execution, read-only filesystems, dropped capabilities |
| **Kubernetes operations** | [Deployments, Services, StatefulSet and PVC](k8s/) running on kind with Calico |
| **Network security** | [NetworkPolicies](k8s/) and the [source/destination matrix](#networkpolicy-matrix-kubernetes) with allowed and denied traffic tests |
| **Secrets handling** | Compose file-backed secret and read-only Kubernetes Secret volume, without committing password files |
| **DevSecOps / CI** | [GitHub Actions](.github/workflows/ci.yml): tests, lint, audits, Trivy, SBOMs, Kubeconform, Checkov and monitoring validation |
| **Observability** | [ServiceMonitor](monitoring/backend-servicemonitor.yaml), [Helm values](monitoring/values.yaml), [Grafana dashboard](monitoring/grafana/) and runtime screenshots |
| **Security decisions** | [STRIDE threat model](docs/THREAT_MODEL.md), [Kubernetes exceptions](k8s/SECURITY-EXCEPTIONS.md), documented limitations |

---


## Architecture

```mermaid
flowchart TB
    User["Local client / operator"] -->|"port-forward :8082"| Frontend

    subgraph KIND["Kubernetes lab · kind + Calico"]
      subgraph APP["Namespace: default"]
        Frontend["Nginx frontend · :8080<br/>UID 101 · read-only root FS"]
        Backend["Flask + Gunicorn · :5000<br/>2 workers · /metrics"]
        PG[("PostgreSQL 18<br/>StatefulSet + 1 GiB PVC")]
        Frontend -->|"Service backend · TCP 5000"| Backend
        Backend -->|"Service database · TCP 5432"| PG
      end
      subgraph OBS["Namespace: monitoring"]
        SM["ServiceMonitor"]
        Prom["Prometheus"]
        Graf["Grafana · 9-panel dashboard"]
        CM["Labeled dashboard ConfigMap"]
        SM -.->|"target discovery"| Prom
        Prom -->|"scrape /metrics · TCP 5000"| Backend
        Graf -->|"PromQL"| Prom
        CM -.->|"sidecar provisioning"| Graf
      end
    end
```

**How it works:** Nginx is the application's entry point. In Kubernetes, the frontend reaches Flask through the `backend` Service; only Flask reaches PostgreSQL through the headless `database` Service. Calico enforces the application's Kubernetes NetworkPolicies. Prometheus scrapes the Flask metrics endpoint through a ServiceMonitor; Grafana queries Prometheus. Access to the lab UIs uses local `kubectl port-forward` commands, not public ingress.

**Docker Compose alternative:** `localhost:8080 → Nginx → Flask → PostgreSQL`; only Nginx publishes a host port. The backend joins `frontend-network` and `backend-network`; PostgreSQL is confined to the backend network and uses persistent storage. Compose's security isolation is not equivalent to Kubernetes NetworkPolicy enforcement.

**Environment:** kind uses [Calico](https://docs.tigera.io/calico/latest/getting-started/kubernetes/kind) and a `192.168.0.0/16` Pod subnet. The monitoring stack is installed with Helm as release `monitoring` in namespace `monitoring`. The diagram shows the main application and monitoring paths; see the [NetworkPolicy matrix](#networkpolicy-matrix-kubernetes) for tested permissions.

---

## Security controls

| Area | Implementation |
|---|---|
| Container identity | Flask runs as UID 100 / GID 101 and Nginx as UID/GID 101 in Kubernetes |
| Container privileges | `runAsNonRoot`, `allowPrivilegeEscalation: false`, all capabilities dropped (backend and frontend) |
| Filesystem | Read-only root filesystem for Flask and Nginx, each with a writable `emptyDir` at `/tmp` (64 MiB limit) |
| Syscall isolation | `seccompProfile: RuntimeDefault` for backend and frontend |
| Kubernetes API exposure | Dedicated `backend-sa`; ServiceAccount token automount disabled on backend and frontend |
| Database secrets | Kubernetes Secret mounted read-only as a file; no plaintext password committed |
| Network segmentation | Four Kubernetes NetworkPolicies enforced in the Calico lab, including a scoped rule for Prometheus scraping |
| Persistence | PostgreSQL 18 StatefulSet and a 1 GiB PVC |
| CI security | Pytest, Ruff, Bandit, pip-audit, Docker security checks, Trivy image scans |
| Kubernetes security gates | Kubeconform schema validation and Checkov scanning against a reviewed baseline |
| Supply-chain visibility | CycloneDX SBOMs generated for the backend and both frontend images in GitHub Actions |
| Metrics exposure | `/api/metrics` returns 404 at Nginx in both Compose and Kubernetes; in Kubernetes, Prometheus is the only non-frontend source allowed to reach Flask |

NetworkPolicies are **layer 3/4 traffic controls**, not application authentication or authorization. Label-based permissions do not prove cryptographic workload identity.

---

## Hardening journey

The project evolved from a basic multi-container application into a more constrained Kubernetes lab. The comparison below describes implemented changes; it is **not** a claim of a penetration test or production certification.

| Earlier state / gap | Implemented improvement | Risk addressed |
| --- | --- | --- |
| Container runtime protections not consistently applied | Non-root users, read-only root filesystems, temporary writable mounts, dropped capabilities and seccomp | Limits privilege escalation and writable attack surface |
| Network paths relied on service connectivity alone | Calico NetworkPolicies with verified positive and negative connectivity tests | Restricts unintended lateral traffic |
| Backend lacked app-specific metrics | Flask counters and histograms with Gunicorn multiprocess aggregation | Improves visibility into request rate, errors and latency |
| Metrics could be reached via the frontend proxy path | Nginx returns 404 on `/api/metrics`; Prometheus has a scoped backend network allowance | Reduces inadvertent metric exposure via the frontend |
| Kubernetes frontend image was outside some CI checks | Separate Kubernetes Dockerfile build, runtime checks and Trivy scan in CI | Adds validation of the actual deployed frontend variant |
| Dashboards were created manually | Grafana sidecar provisions the dashboard from a versioned ConfigMap | Makes dashboard configuration reproducible |

**Security boundaries:** NetworkPolicies filter network traffic, not HTTP paths or application identities. An allowed workload can still communicate with the authorized backend port; `/metrics` does not have standalone authentication or TLS. See [known limitations](#known-limitations).

---

---

## NetworkPolicy matrix (Kubernetes)

| Source | Destination | Port | Expected result |
|---|---|---|---|
| `secure-frontend` | `secure-backend` | TCP 5000 | Allow |
| Prometheus Pod (namespace labeled `name=monitoring`) | `secure-backend` | TCP 5000 | Allow |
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

The Prometheus rule in `backend-ingress-networkpolicy.yaml` combines a `namespaceSelector` (`name: monitoring`) **and** a `podSelector` (`app.kubernetes.io/name: prometheus`, `app.kubernetes.io/instance: monitoring-kube-prometheus-prometheus`) in the same `from` entry, so both must match. Other Pods in the `monitoring` namespace, such as Grafana, cannot reach Flask directly.

The `k8s/labs/network-lab-*.yaml` files are **separate training exercises**, not part of the application deployment. Do not apply all manifests recursively, as these policies represent independent testing scenarios.

---

## Run with Docker Compose

**Requirements:** Docker and Docker Compose.

Compose needs no `.env` file. The database password is a [Compose secret](https://docs.docker.com/compose/how-tos/use-secrets/) read from `secrets/db_password.txt`, which PostgreSQL receives as `POSTGRES_PASSWORD_FILE` and Flask reads from `/run/secrets/db_password`. Create it once, before the first start:

```bash
mkdir -p secrets
chmod 700 secrets
openssl rand -hex 32 | tr -d '\n' > secrets/db_password.txt
chmod 644 secrets/db_password.txt
```

- **Directory `700`:** other users on the host cannot list or read the secret.
- **File `644`:** Compose bind-mounts the file with its host permissions, and Flask runs as a non-root UID that is not the file owner. Modes `600` or `640` make `/api/db-health` fail with a permission error.
- `secrets/` is listed in `.gitignore`; never commit it.
- PostgreSQL uses the password only when it initializes an empty volume. To change it later, update the role password in the database or recreate the `postgres-data` volume (this deletes the data).

```bash
docker compose up -d --build
docker compose ps
curl -i http://localhost:8080/api/health
curl -i http://localhost:8080/api/db-health
curl -i http://localhost:8080/api/metrics   # expected: HTTP 404 (blocked by Nginx)
```

Local file-backed Compose secrets are not equivalent to a managed production secret service.

---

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

The Kubernetes Deployments reference locally built image tags (backend `k8s-v5`, frontend `k8s-v6`), not publicly hosted images.

```bash
docker build \
  -t secure-app-backend:k8s-v5 \
  ./backend

docker build --pull \
  -f frontend/Dockerfile.k8s \
  -t secure-app-frontend:k8s-v6 \
  ./frontend

kind load docker-image secure-app-backend:k8s-v5 \
  --name secure-app-calico

kind load docker-image secure-app-frontend:k8s-v6 \
  --name secure-app-calico
```

The `k8s-v5` backend image includes `prometheus-client`, the `/metrics` endpoint and the Gunicorn multiprocess setup described in [Application metrics](#application-metrics). The `k8s-v6` frontend image blocks `/api/metrics` at Nginx.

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

`k8s/backend-service.yaml` carries the label `app: secure-backend-metrics` and a named port `http`; the ServiceMonitor in step 9 depends on both.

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
curl -i http://localhost:8082/api/metrics   # expected: HTTP 404 (blocked by Nginx)
```

Both health endpoints returned **HTTP 200** in the tested lab. Metrics are not published through the frontend; Prometheus reads them directly from the `backend` Service (see step 9).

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

---

## Observability with Prometheus, Grafana and Helm

The monitoring stack is the [`kube-prometheus-stack`](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack) Helm chart, installed as the release **`monitoring`** in the namespace **`monitoring`**. The release name matters: the ServiceMonitor label `release: monitoring` and the Prometheus Pod label used by the NetworkPolicy both derive from it.

**Additional requirement:** [Helm 3](https://helm.sh/docs/intro/install/).

### Files

| File | Purpose |
|---|---|
| `monitoring/values.yaml` | Helm values tuned for a single-node kind lab |
| `monitoring/backend-servicemonitor.yaml` | Tells Prometheus to scrape the Flask `backend` Service |
| `monitoring/grafana/dashboard-configmap.yaml` | Dashboard provisioned automatically by the Grafana sidecar |
| `monitoring/grafana/secure-app-kubernetes-overview-classic.json` | Same dashboard as classic JSON, for manual import |
| `monitoring/grafana/secure-app-kubernetes-overview.json` | Same dashboard in the Grafana v2 resource format (`dashboard.grafana.app/v2`) |

### Helm values summary

| Setting | Value | Reason |
|---|---|---|
| `alertmanager.enabled` | `false` | Alerting is out of scope for this lab |
| `kubeControllerManager`, `kubeScheduler`, `kubeEtcd`, `kubeProxy` | disabled | These control-plane endpoints are not reachable in a default kind cluster and would show as permanently `down` targets |
| `prometheus.prometheusSpec.retention` | `12h` | Short retention for a local lab |
| `prometheus.prometheusSpec.replicas` | `1` | Single-node cluster |
| `grafana.persistence.enabled` | `false` | Dashboards come from ConfigMaps; no state needs to survive restarts |
| `grafana.service.type` | `ClusterIP` | Grafana is reached only through `kubectl port-forward` |
| `grafana.rbac.namespaced` | `true` | Grafana's RBAC is limited to its own namespace |
| `grafana.sidecar.*.searchNamespace` | `monitoring` | Dashboards and datasources are loaded only from the `monitoring` namespace |
| `grafana.grafana.ini.plugins.preinstall_disabled` | `true` | Grafana starts without downloading plugins from the internet |
| `grafana.startupProbe` | up to 36 × 10 s | Gives Grafana enough time to start on a slow local node |
| `resources` | requests and limits set | Prometheus, Prometheus Operator and Grafana are bounded in CPU and memory |

### 9. Install the monitoring stack

Create the namespace and add the label that `backend-ingress-networkpolicy.yaml` expects. Without the `name=monitoring` label, Prometheus scrapes are blocked and the target appears as `down`.

```bash
CTX=kind-secure-app-calico

kubectl --context "$CTX" create namespace monitoring
kubectl --context "$CTX" label namespace monitoring name=monitoring

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --version 94.6.0 \
  --kube-context "$CTX" \
  --namespace monitoring \
  --values monitoring/values.yaml \
  --wait --timeout 10m

kubectl --context "$CTX" -n monitoring get pods
```

The chart is pinned to **94.6.0** (app version v0.95.2), the version tested in this lab. CI lints `monitoring/values.yaml` against the same version (`CHART_VERSION` in `.github/workflows/ci.yml`). To upgrade the chart, change both places together and check the chart's upgrade notes for CRD changes first.

### 10. Register the backend scrape target and the dashboard

```bash
kubectl --context "$CTX" apply -f monitoring/backend-servicemonitor.yaml
kubectl --context "$CTX" apply -f monitoring/grafana/dashboard-configmap.yaml
```

- The **ServiceMonitor** (in `monitoring`) selects Services in the `default` namespace labeled `app: secure-backend-metrics` and scrapes port `http` at `/metrics` every **15 s** with a **5 s** timeout.
- The **dashboard ConfigMap** has the label `grafana_dashboard: "1"`. The Grafana sidecar watches for that label and loads the dashboard without a manual import.

If the backend NetworkPolicy was applied before the Prometheus rule was added, apply it again:

```bash
kubectl --context "$CTX" apply -f k8s/backend-ingress-networkpolicy.yaml
```

### 11. Verify Prometheus scraping

```bash
kubectl --context "$CTX" -n monitoring port-forward \
  svc/monitoring-kube-prometheus-prometheus 9090:9090
```

Open <http://localhost:9090/targets> and check that the target `serviceMonitor/monitoring/secure-backend/0` is **UP**. The same check can be done with PromQL:

```promql
up{namespace="default", service="backend"}
```

Generate some traffic through the frontend port-forward from step 7 so the HTTP panels have data:

```bash
for i in $(seq 1 50); do
  curl -s -o /dev/null http://localhost:8082/api/health
done
```

### 12. Open Grafana

```bash
kubectl --context "$CTX" -n monitoring port-forward svc/monitoring-grafana 3000:80
```

Get the admin password that the chart generated:

```bash
kubectl --context "$CTX" -n monitoring get secret monitoring-grafana \
  -o jsonpath='{.data.admin-password}' | base64 -d; echo
```

Sign in at <http://localhost:3000> as `admin` and open **Dashboards → Secure App — Kubernetes Overview**. Do not reuse this password elsewhere and do not commit it.

### Application metrics

The Flask backend uses [`prometheus_client`](https://github.com/prometheus/client_python) and publishes two metrics:

| Metric | Type | Labels | Description |
|---|---|---|---|
| `secure_app_http_requests_total` | Counter | `method`, `endpoint`, `status` | Total HTTP requests |
| `secure_app_http_request_duration_seconds` | Histogram | `method`, `endpoint` | Request duration in seconds |

Implementation details:

- **Low-cardinality labels:** `endpoint` is the Flask route rule (such as `/health`), not the raw URL. Requests that match no route are recorded as `unmatched`, so random paths cannot create new time series.
- **Self-exclusion:** requests to `/metrics` are not counted, so Prometheus scrapes do not inflate the traffic metrics. Both behaviors are covered by `backend/test_app.py`.
- **Gunicorn multiprocess mode:** Gunicorn runs 2 workers, each with its own memory. `PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus` makes the workers write metrics to shared files, and `/metrics` merges them with `MultiProcessCollector`. `gunicorn.conf.py` calls `mark_process_dead` when a worker exits.
- **Entrypoint (`backend/entrypoint.sh`):** accepts only `/tmp/prometheus` as the metrics directory, creates it with mode `700`, deletes `*.db` files left by an earlier run, and then starts Gunicorn with `exec`. The directory sits on the `/tmp` `emptyDir`, so this works with the read-only root filesystem.

### Dashboard panels

*Secure App — Kubernetes Overview* (uid `ad2lfdp`) monitors the Pods `secure-backend-*`, `secure-frontend-*` and `postgres-0` in the `default` namespace.

| Panel | Source | What it shows |
|---|---|---|
| Running Pods | kube-state-metrics | Count of application Pods in phase `Running` |
| Ready Pods | kube-state-metrics | Count of application Pods with `Ready=true` |
| Container Restarts | kube-state-metrics | Restart counters per container |
| CPU Usage | cAdvisor | `rate(container_cpu_usage_seconds_total[5m])` per Pod |
| Memory Usage | cAdvisor | Working set memory per Pod, in MiB |
| Memory Limit Utilization (%) | cAdvisor + kube-state-metrics | Working set as a percentage of the container memory limit |
| HTTP Requests/sec | Flask `/metrics` | Request rate on the `backend` Service |
| HTTP 5xx Errors/sec | Flask `/metrics` | Rate of responses with status `5..` |
| HTTP Latency P95 | Flask `/metrics` | `histogram_quantile(0.95, …)` over the request duration histogram |

### Monitoring evidence

These screenshots are runtime evidence from the local kind/Calico lab, not generic Grafana or Prometheus examples.

**Grafana — Kubernetes and application overview**

![Secure App Grafana dashboard with nine Kubernetes and Flask monitoring panels](docs/images/grafana-dashboard.png)

*Nine panels covering Pod health, CPU and memory, container restarts, request rates, HTTP 5xx and P95 latency.*

**Prometheus — backend target health**

![Prometheus ServiceMonitor secure-backend target in UP state](docs/images/prometheus-targets.png)

*The `secure-backend` target was UP in the captured run. Prometheus scrapes `/metrics` at 15-second intervals.*

### Remove the monitoring stack

```bash
kubectl --context "$CTX" delete -f monitoring/grafana/dashboard-configmap.yaml
kubectl --context "$CTX" delete -f monitoring/backend-servicemonitor.yaml
helm uninstall monitoring --kube-context "$CTX" --namespace monitoring
kubectl --context "$CTX" delete namespace monitoring
```

`helm uninstall` does not remove the Prometheus Operator CRDs (`monitoring.coreos.com`). Delete them separately only if no other workload in the cluster uses them.

## DevSecOps pipeline

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on pushes and pull requests and defines four validation jobs.

```mermaid
flowchart LR
    PR["Push / pull request"] --> Tests["Tests + Ruff<br/>Bandit + pip-audit"]
    PR --> Images["Build 3 images<br/>runtime hardening + Trivy + SBOM"]
    PR --> K8S["Kubeconform + Checkov<br/>Kubernetes manifests"]
    PR --> MON["Dashboard JSON + ServiceMonitor<br/>Helm lint/template + schema checks"]
    Tests --> Review{"All checks pass?"}
    Images --> Review
    K8S --> Review
    MON --> Review
    Review -->|Yes| Merge["Eligible for merge"]
    Review -->|No| Fix["Investigate and fix"]
```


**Tests & Code Security**

1. Python tests (`pytest`), including the `/metrics` tests, and lint (`ruff`).
2. Docker Compose security validation (`scripts/check_compose_security.py`).
3. Static security analysis (`bandit`) and dependency audit (`pip-audit`), which also covers `prometheus-client`.

**Docker Build & Security Scan**

4. Builds the three images: backend, Compose frontend (`frontend/Dockerfile`) and Kubernetes frontend (`frontend/Dockerfile.k8s`).
5. Hardening checks: the backend and the Kubernetes frontend run read-only, as non-root, with all capabilities dropped. The Kubernetes frontend runs with the same restrictions as `frontend-deployment.yaml` (UID 101, `no-new-privileges`) and must serve `/` with HTTP 200 and return 404 for `/api/metrics`.
6. Nginx configuration validation (`nginx -t`) for both frontend images.
7. Trivy vulnerability scans of all three images, failing on HIGH/CRITICAL findings.
8. CycloneDX SBOM generation for all three images and artifact upload.

**Kubernetes Schema Validation**

9. Kubeconform (`-strict`, Kubernetes 1.37.0) validates the 10 application manifests in `k8s/`.
10. Checkov 3.4.14 scans `k8s/` (excluding `k8s/labs/` and the kind config) against `k8s/.checkov.baseline`, failing when new findings appear. Open findings and their justification are in [`k8s/SECURITY-EXCEPTIONS.md`](k8s/SECURITY-EXCEPTIONS.md).

**Observability Validation**

11. `scripts/check_monitoring.py` checks that the dashboard JSON files parse, that the JSON embedded in the ConfigMap matches the classic export, and that the ServiceMonitor's labels, namespace and port match `k8s/backend-service.yaml`.
12. `helm lint` checks `monitoring/values.yaml` against the pinned `kube-prometheus-stack` chart (94.6.0), and `helm template` renders it.
13. Kubeconform (`-strict`) validates the ServiceMonitor, the dashboard ConfigMap and the rendered chart. CRD kinds such as `ServiceMonitor` and `Prometheus` use JSON schemas from the [Datree CRDs-catalog](https://github.com/datreeio/CRDs-catalog).

A workflow step's presence does not establish that its latest GitHub Actions run passed.

---

## Threat model

See [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md) for the STRIDE-based threat register, implemented mitigations, test evidence, and residual risks. The current document primarily describes the **Docker Compose** architecture; its Kubernetes and monitoring trust boundaries should be documented separately.

---

## Project status

| Check | Evidence / status |
| --- | --- |
| Flask metrics tests | **6 passing** in the recorded local test session |
| Hardened Kubernetes frontend (`k8s-v6`) | **Validated locally and in kind:** non-root, read-only, `/` = 200, `/api/metrics` = 404 |
| Backend and PostgreSQL | **Validated in kind:** `/health` and `/db-health` returned HTTP 200 |
| Prometheus ServiceMonitor | **Target UP** in the captured runtime evidence |
| Grafana dashboard | **9 panels**, provisioned from a labeled ConfigMap in the running lab |
| Fresh-cluster end-to-end reproduction | **Not yet fully retested** after the latest integration |
| Production-grade security / availability | **Out of scope** for a single-node educational lab |

A successful CI workflow validates code and configuration, but does not by itself prove production safety or repeatability on every Kubernetes environment. Consult the [workflow runs](https://github.com/i-ttalo/secure-docker-app/actions) for the latest CI status.

---

## Known limitations

- The kind deployment is a **single-node local lab**, not a production availability or disaster recovery design.
- Local secrets and Kubernetes Secrets do not provide a complete production secrets-management system.
- No service-to-service mutual TLS or verified workload identity is configured in these manifests.
- Kubernetes policies are label-based and additive; additional policies or compromised authorized workloads may alter effective exposure.
- The sample deploy uses locally loaded application images rather than a signed and published release pipeline.
- Workloads still run in the `default` namespace; see the Checkov exceptions for the planned migration.
- `/metrics` has no authentication or TLS; access control relies on the backend NetworkPolicy and the Nginx `/api/metrics` block.
- The monitoring stack has no Alertmanager, no persistent storage for Prometheus or Grafana, and a 12-hour retention.
- The `monitoring` namespace has no NetworkPolicies of its own.
- PostgreSQL does not export database metrics; only its container resources are monitored.

---

## Roadmap

- [x] Add automated Kubernetes manifest validation (Kubeconform) and security scanning (Checkov) to CI.
- [x] Strengthen frontend runtime security settings.
- [x] Add application and cluster metrics with Prometheus and Grafana.
- [x] Block `/api/metrics` at the Nginx frontend in Compose and Kubernetes.
- [x] Pin the `kube-prometheus-stack` chart version and validate `monitoring/` in CI.
- [x] Build, test and scan the Kubernetes frontend image (`Dockerfile.k8s`) in CI.
- [ ] Add alerting rules (for example 5xx rate, P95 latency, restarts) and enable Alertmanager.
- [ ] Add a PostgreSQL exporter.
- [ ] Expand threat-model coverage to Kubernetes and monitoring trust boundaries.
- [ ] Add tests for network policy regressions.
- [ ] Migrate workloads to a dedicated namespace.
- [ ] Evaluate TLS, secret management, signing, and image provenance for a production-oriented deployment.

---

## Repository layout

```text
backend/                     Flask app, Dockerfile, tests, Gunicorn config, entrypoint
frontend/                    Nginx, static frontend, Compose and Kubernetes configs
k8s/                         Kubernetes workloads, Services, NetworkPolicies, kind config
k8s/labs/                    Isolated NetworkPolicy training exercises
k8s/.checkov.baseline        Reviewed Checkov findings baseline
k8s/SECURITY-EXCEPTIONS.md   Justification for open Checkov findings
monitoring/values.yaml       kube-prometheus-stack Helm values
monitoring/*servicemonitor   Prometheus scrape configuration for the backend
monitoring/grafana/          Grafana dashboard (ConfigMap and JSON exports)
scripts/                     Container, Compose and monitoring security checks
docs/THREAT_MODEL.md         STRIDE threat register
docs/images/              Grafana and Prometheus runtime screenshots
.github/workflows/ci.yml     GitHub Actions security pipeline
compose.yaml                 Docker Compose deployment
```

**Security note:** Never commit `secrets/`, local password files, kubeconfig credentials, the Grafana admin password, or exported Secret values.

---

## Tech stack

**Application:** Python, Flask, Gunicorn, Nginx, PostgreSQL 18
**Containers and orchestration:** Docker, Docker Compose, Kubernetes (kind), Calico, Helm
**Observability:** Prometheus, Prometheus Operator, Grafana, kube-state-metrics, cAdvisor
**DevSecOps:** GitHub Actions, Trivy, Checkov, Kubeconform, Bandit, pip-audit, CycloneDX SBOMs
**Other:** Linux / WSL2, Git, shell scripting

---

## About me

I'm **José Ítalo**, working toward my first role in **DevOps, Cloud or Cloud Security**. I built this lab to learn by implementing, testing and documenting security controls and observability rather than treating tool installation as proof of security.

- **GitHub:** [@i-ttalo](https://github.com/i-ttalo)
