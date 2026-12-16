"""Validação estática dos arquivos de observabilidade (monitoring/).

Complementa o Kubeconform e o helm lint verificando a consistência entre
arquivos que essas ferramentas não comparam entre si.
"""

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MONITORING = ROOT / "monitoring"
GRAFANA = MONITORING / "grafana"

errors = []


def check(condition, message):
    if condition:
        print(f"PASS: {message}")
    else:
        print(f"FAIL: {message}")
        errors.append(message)


def load_yaml(path):
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def load_json(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def main():
    # Helm values
    values = load_yaml(MONITORING / "values.yaml")
    check(isinstance(values, dict), "values.yaml é um mapeamento YAML válido")
    check(
        values.get("grafana", {}).get("sidecar", {})
        .get("dashboards", {}).get("searchNamespace") == "monitoring",
        "sidecar do Grafana busca dashboards no namespace monitoring",
    )

    # Dashboards JSON
    classic = load_json(GRAFANA / "secure-app-kubernetes-overview-classic.json")
    v2 = load_json(GRAFANA / "secure-app-kubernetes-overview.json")
    uid = classic.get("uid")
    check(bool(uid) and bool(classic.get("title")), "dashboard clássico tem uid e title")
    check(
        v2.get("apiVersion", "").startswith("dashboard.grafana.app/v2"),
        "dashboard v2 usa apiVersion dashboard.grafana.app/v2",
    )
    check(v2.get("metadata", {}).get("name") == uid, "dashboard v2 tem o mesmo uid do clássico")

    # ConfigMap do dashboard
    configmap = load_yaml(GRAFANA / "dashboard-configmap.yaml")
    metadata = configmap.get("metadata", {})
    check(
        metadata.get("labels", {}).get("grafana_dashboard") == "1",
        "ConfigMap tem o label grafana_dashboard: \"1\"",
    )
    check(metadata.get("namespace") == "monitoring", "ConfigMap está no namespace monitoring")
    for key, raw in configmap.get("data", {}).items():
        try:
            embedded = json.loads(raw)
        except json.JSONDecodeError as exc:
            check(False, f"JSON embutido em {key} é válido ({exc})")
            continue
        check(embedded == classic, f"JSON embutido em {key} é idêntico ao dashboard clássico")

    # ServiceMonitor x Service do backend
    monitor = load_yaml(MONITORING / "backend-servicemonitor.yaml")
    service = load_yaml(ROOT / "k8s" / "backend-service.yaml")
    spec = monitor.get("spec", {})
    check(
        monitor.get("metadata", {}).get("labels", {}).get("release") == "monitoring",
        "ServiceMonitor tem o label release: monitoring",
    )
    selector = spec.get("selector", {}).get("matchLabels", {})
    service_labels = service.get("metadata", {}).get("labels", {})
    check(
        bool(selector) and all(service_labels.get(k) == v for k, v in selector.items()),
        "seletor do ServiceMonitor corresponde aos labels do Service backend",
    )
    service_ns = service.get("metadata", {}).get("namespace", "default")
    check(
        service_ns in spec.get("namespaceSelector", {}).get("matchNames", []),
        f"namespaceSelector inclui o namespace do Service ({service_ns})",
    )
    port_names = {p.get("name") for p in service.get("spec", {}).get("ports", [])}
    for endpoint in spec.get("endpoints", []):
        check(endpoint.get("port") in port_names, f"porta '{endpoint.get('port')}' existe no Service")

    if errors:
        print(f"\n{len(errors)} verificação(ões) falharam.")
        return 1
    print("\nTodas as verificações de observabilidade passaram!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
