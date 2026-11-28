# Project Bluefin KubeStellar Dashboards

Curated [KubeStellar Console](https://github.com/kubestellar/console) dashboards for [Bluefin Server](https://github.com/projectbluefin/server).

All content is **config-only** — dashboards are `kc-dashboard-v1` JSON files defining card layouts and configurations, structured to match [`kubestellar/console-marketplace`](https://github.com/kubestellar/console-marketplace).

## Repository Structure

```text
dashboards/
├── registry.json                      # Main registry (items + presets arrays)
├── dashboards/                        # Full dashboard exports (kc-dashboard-v1)
│   ├── bluefin-server-overview/
│   │   └── dashboard.json
│   ├── bluefin-homelab-control-plane/
│   │   └── dashboard.json
│   ├── bluefin-security-posture/
│   │   └── dashboard.json
│   └── bluefin-fleet-observability/
│       └── dashboard.json
├── card-presets/                      # Individual card presets (kc-card-preset-v1)
├── themes/                            # Custom console themes
├── scripts/
│   └── validate.py                    # Static schema, grid, and registry validator
└── .github/
    ├── ISSUE_TEMPLATE/
    │   └── new-dashboard.md
    └── workflows/
        └── validate-json.yml
```

## Available Dashboards

| ID | Name | Description | Cards |
|---|---|---|---|
| `bluefin-server-overview` | Bluefin Server Overview | Cluster health, node conditions, compute utilization, OS upgrades, pod issues, and event stream for Bluefin Server nodes. | 6 |
| `bluefin-homelab-control-plane` | Bluefin Homelab Control Plane | Control plane health, containerd runtime, Argo CD, Argo Workflows, Envoy Gateway, and cert-manager. | 6 |
| `bluefin-security-posture` | Bluefin Server Security Posture | Security issues, runtime attestation, SBOMs, Trivy scans, RBAC, and network policies. | 6 |
| `bluefin-fleet-observability` | Bluefin Fleet Observability | OpenTelemetry status, active alerts, CPU/memory trends, hardware health, and GPU overview. | 6 |

## Using with KubeStellar Console

1. Open KubeStellar Console on your Bluefin Server cluster.
2. Import any `dashboards/<id>/dashboard.json` directly via **Import Dashboard**, or point your console marketplace registry URL at:
   ```
   https://raw.githubusercontent.com/projectbluefin/dashboards/main/registry.json
   ```

## Validation

Run the local validator before opening a pull request:

```bash
python3 scripts/validate.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for submission guidelines.
