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
| `bluefin-zfs-storage` | Bluefin ZFS Storage & Disks | Fleet-wide OpenZFS pool topology, physical disk & SMART health, ARC/IOPS analytics, datasets, snapshots, replication, and CSI PVC mapping. | 9 |
| `bluefin-zfs-pools` | Bluefin ZFS Pools & VDEVs | Node-scoped pool topology, guided/expert vdev wizard with CLI preview, OpenZFS 2.3 RAIDZ expansion, Fast Dedup, scrubs, resilvers, and checkpoints. | 5 |
| `bluefin-zfs-disks` | Bluefin ZFS Disks & Hardware | SES enclosure bay map with locate LEDs, disk inventory (`by-id`, SMR, NVMe wear), S.M.A.R.T. diagnostics, and thermal/power controls. | 4 |
| `bluefin-zfs-datasets` | Bluefin ZFS Datasets, Encryption & CSI | Dataset/zvol tree, property inheritance editor, native encryption (TPM2/Tang-Clevis/Vault/K8s Secret), space treemap, and CSI StorageClasses. | 5 |
| `bluefin-zfs-protection` | Bluefin ZFS Snapshots & Replication | Declarative CRD snapshot policies, CSI quiescing, Time-Machine file browser & diff, safe rollback, and cross-cluster raw-encrypted replication. | 4 |
| `bluefin-zfs-analytics` | Bluefin ZFS Analytics & System | ARC/L2ARC telemetry, per-vdev IOPS & latency heatmaps, TXG/ZIL commit analytics, safe FIO benchmarker, and Bluefin `openzfs` sysext audit. | 5 |

26 reusable ZFS card presets (`kc-card-preset-v1`) are also published under `card-presets/`. See [docs/zfs-dashboard-spec.md](docs/zfs-dashboard-spec.md) for the full CRD, CSI-agnostic, SSE, GitOps, and MCP contract.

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
