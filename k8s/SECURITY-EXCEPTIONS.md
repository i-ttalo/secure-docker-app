# Kubernetes Security Exceptions

## Context

The Secure App Kubernetes deployment is tested locally using kind and Calico.

Security scanning is performed using Checkov 3.4.14. Existing findings are recorded in `.checkov.baseline`, allowing the CI pipeline to fail when new violations are introduced.

The baseline does not represent remediation or approval for production use.

## Current Security Baseline

- Passed checks: 255
- Existing findings: 16
- Initial findings: 30
- Reduction: 46.7%

## Outstanding Findings

| Checkov ID | Count | Explanation | Planned remediation |
|---|---:|---|---|
| CKV_K8S_21 | 6 | Resources currently use the default namespace. | Migrate workloads, Services, Secrets, ServiceAccounts and NetworkPolicies to a dedicated namespace. |
| CKV_K8S_40 | 3 | Containers use non-root UIDs below the scanner's recommended threshold. | Evaluate higher UIDs and filesystem permissions before changing runtime identities. |
| CKV_K8S_15 | 3 | IfNotPresent supports local images loaded into the kind cluster. | Review image pull policy when migrating to a container registry. |
| CKV_K8S_43 | 3 | Kubernetes manifests reference image tags instead of immutable digests. | Publish images to a registry and pin their immutable digests. |
| CKV_K8S_22 | 1 | PostgreSQL currently uses a writable root filesystem. | Test a read-only root filesystem with appropriate writable volume mounts. |

## Risk Management

These 16 findings remain open and should not be interpreted as secure configurations.

The baseline is specific to the current local development environment. It must be reviewed before any production deployment.

Baseline updates require review and justification. CI must not regenerate the baseline automatically.

## Security Controls Implemented

- Non-root container execution
- Linux capabilities dropped
- Privilege escalation disabled
- Seccomp RuntimeDefault
- Read-only root filesystem for backend and frontend
- CPU and memory requests and limits
- Readiness and liveness probes
- Kubernetes NetworkPolicies
- Database credentials provided through Kubernetes Secrets
- Automated schema validation using Kubeconform
- Automated configuration scanning using Checkov

## Validation Evidence

- Kubeconform validated 10 Kubernetes manifests.
- Checkov reduced findings from 30 to 16.
- Negative testing detected 20 new configuration findings.
- Checkov returned exit code 1 for the deliberately insecure manifest.
- Backend, frontend and PostgreSQL completed successful Kubernetes rollouts.
- The application database health endpoint returned `{"database":"connected"}`.

## Future Improvements

1. Introduce a dedicated Kubernetes namespace.
2. Publish and pin container images by digest.
3. Evaluate higher container UIDs.
4. Harden the PostgreSQL writable filesystem configuration.
5. Review and reduce the baseline as findings are remediated.
