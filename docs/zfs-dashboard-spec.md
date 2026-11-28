# Bluefin Server ZFS & CSI Dashboard Specification

This document defines the architecture, Kubernetes CRD contract, CSI-driver-agnostic abstraction, KubeStellar Console card catalog, SSE streaming endpoints, GitOps safety model, and MCP AI Mission tools backing the **Bluefin ZFS Dashboard Suite** (`bluefin-zfs-*`).

---

## 1. Design Goals & Competitive Parity

The suite is designed to match or exceed the capabilities of leading OpenZFS platforms — **TrueNAS SCALE + TrueCommand**, **45Drives Houston / Cockpit + Poolsman**, **Proxmox VE**, **Oracle ZFS Storage Appliance**, **HexOS**, **Unraid**, **napp-it / XigmaNAS / OMV**, **WebZFS / ZfDash**, **Sanoid / Syncoid / zrepl**, and **OpenEBS ZFS LocalPV** — while staying strictly scoped to **OpenZFS + Physical Disks + Kubernetes CSI** (no SMB/NFS/iSCSI NAS share UI).

### Core Architectural Decisions

| Area | Decision |
| :--- | :--- |
| **Control Plane** | **Hybrid CRD model** (`storage.bluefin.io/v1alpha1`): long-lived desired-state CRDs (`ZFSPool`, `ZFSBlockDevice`, `ZFSDataset`, `ZFSSnapshotPolicy`, `ZFSReplicationPipeline`) + ephemeral action/job CRDs (`ZFSJob`) for auditable, RBAC-gated imperative operations (scrub, trim, replace, RAIDZ expand, wipe, burn-in, locate LED blink, SMART self-test). |
| **CSI Integration** | **CSI-driver agnostic** (`csiDriver: "auto"`): maps ZFS datasets/zvols to Kubernetes `StorageClass`, `PV`, `PVC`, `VolumeSnapshotClass`, and `Pod` across **OpenEBS ZFS LocalPV** (`zfs.csi.openebs.io`), **democratic-csi** (`org.democratic-csi.zfs-*`), and raw host ZFS. |
| **GitOps Compatibility** | **GitOps-aware dual mode**: cards inspect Argo CD (`argocd.argoproj.io/instance`) and Flux (`kustomize.toolkit.fluxcd.io/name`) ownership labels. GitOps-managed CRDs open a YAML/Git patch export flow instead of fighting the GitOps controller; unmanaged CRDs and ephemeral `ZFSJob`s apply directly. |
| **Multi-Cluster Scope** | **Fleet-first Overview + Node-scoped Deep-Dives**: `bluefin-zfs-storage` aggregates across selected KubeStellar clusters/nodes; clicking any node or pool drills into the 5 deep-dive dashboards pre-filtered to `(cluster, node)`. Replication pipelines support cross-cluster targets. |
| **Encryption** | Native OpenZFS `aes-256-gcm` / `aes-256-ccm` with first-class **TPM2**, **Tang/Clevis**, **Kubernetes Secret**, **HashiCorp Vault**, **Passphrase**, and **Raw Keyfile** providers. |
| **Safety & Transparency** | Every mutating wizard or action renders a **Live CLI Command Preview** (`zpool`/`zfs`), runs dry-run validation where supported, enforces hardware/topology guardrails (SMR, USB, `ashift`, non-mirrored special vdevs, >80% capacity, dedup RAM), and requires typed confirmation for irreversible actions. |

---

## 2. Dashboard Suite Structure

| Dashboard ID | Scope | Purpose | Cards |
| :--- | :---: | :--- | :---: |
| `bluefin-zfs-storage` | Fleet | Primary command center: KPI stat blocks, pool topology, bay map, ARC, I/O latency, datasets, protection status, CSI PVC map, and `zed`/SMART alerts. | 9 |
| `bluefin-zfs-pools` | Node | Pool & VDEV deep-dive: topology tree, Guided/Expert pool wizard, OpenZFS 2.3 RAIDZ expansion & Fast Dedup, scrub/resilver/TRIM manager, checkpoints & feature flags. | 5 |
| `bluefin-zfs-disks` | Node | Hardware deep-dive: SES-2/3 enclosure bay map + locate LEDs, full disk inventory (`by-id`, SMR, NVMe wear, wipe/burn-in), S.M.A.R.T. diagnostics & self-tests, thermal/power controls. | 4 |
| `bluefin-zfs-datasets` | Node | Data & CSI deep-dive: dataset/zvol tree, property inheritance diff + workload presets, native encryption & key providers, space treemap, CSI StorageClass & VolumeSnapshot bindings. | 5 |
| `bluefin-zfs-protection` | Node / Fleet | Data protection deep-dive: RPO/scrub status, declarative snapshot retention policies + CSI quiescing, Time-Machine `.zfs` explorer/diff/rollback, cross-cluster raw-encrypted replication pipelines. | 4 |
| `bluefin-zfs-analytics` | Node | Performance & OS deep-dive: ARC/L2ARC breakdown, IOPS & latency heatmaps, TXG/ZIL commit analytics, safe FIO dataset benchmarker, Bluefin `openzfs` `systemd-sysext` & audit log. | 5 |

All 26 unique `card_type` components are also published individually under `card-presets/*.json` (`kc-card-preset-v1`) so operators can compose custom layouts in KubeStellar Console Studio.

---

## 3. Kubernetes CRD Contract (`storage.bluefin.io/v1alpha1`)

### 3.1 Desired-State CRDs

| Kind | Scope | Key `spec` Fields | Key `status` Fields |
| :--- | :---: | :--- | :--- |
| `ZFSBlockDevice` | Cluster | `nodeName`, `byIdPath`, `wwn`, `serial`, `powerPolicy` (`spindownMinutes`, `apmLevel`), `smartSchedule` (`shortCron`, `longCron`, `avoidScrubOverlap`) | `busType` (`nvme`/`sas`/`sata`/`usb`), `isSmr`, `firmware`, `tempC`, `nvmeWearPct`, `tbwBytes`, `smartHealth`, `enclosureSlot`, `locateLedOn`, `poolAssignment` |
| `ZFSPool` | Cluster | `nodeName`, `poolName`, `ashift`, `compatibility`, `autotrim`, `autoexpand`, `failmode`, `fastDedup` (`enabled`, `quota`), `vdevs[]` (`class`: `data`/`log`/`cache`/`special`/`dedup`/`spare`, `layout`: `mirror`/`raidz1`/`raidz2`/`raidz3`/`draid`/`stripe`, `devices[]`), `scrubSchedule`, `trimSchedule` | `health` (`ONLINE`/`DEGRADED`/`FAULTED`), `sizeBytes`, `allocBytes`, `freeBytes`, `fragPct`, `compressRatio`, `dedupRatio`, `activeScan` (`type`, `pct`, `etaSeconds`, `repairedBytes`), `vdevStatuses[]` (`read`/`write`/`cksum` errors), `featureFlags[]` |
| `ZFSDataset` | Cluster | `nodeName`, `poolRef`, `path`, `type` (`filesystem`/`volume`), `volSize`, `properties` (`compression`, `recordsize`, `volblocksize`, `atime`, `sync`, `copies`, `dedup`, `direct`, `quota`, `refquota`, `reservation`), `encryption` (`enabled`, `cipher`, `keyProvider`: `tpm2`/`tang-clevis`/`kubernetes-secret`/`hashicorp-vault`/`passphrase`/`raw-keyfile`, `keyRef`) | `usedBytes`, `referencedBytes`, `usedBySnapshotsBytes`, `usedByChildrenBytes`, `compressRatio`, `encryptionRoot`, `keyStatus` (`available`/`unavailable`), `inheritedProperties{}`, `csiVolumeRef` |
| `ZFSSnapshotPolicy` | Namespaced | `targetSelector` (`nodeName`, `datasetPatterns[]`, `excludePatterns[]`), `recursive`, `retention` (`frequent`, `hourly`, `daily`, `weekly`, `monthly`, `yearly`), `csiQuiesce` (`enabled`, `preHook`, `postHook`), `useBookmarks` | `lastRunTime`, `snapshotsCreated`, `snapshotsPruned`, `nextRunTime`, `conditions[]` |
| `ZFSReplicationPipeline` | Namespaced | `source` (`cluster`, `nodeName`, `dataset`), `target` (`cluster`, `nodeName`, `dataset`), `schedule`, `transport` (`kubestellar-tunnel`/`ssh`), `rawEncrypted` (`-w`), `resumable` (`-s`), `compressed` (`-c`), `bandwidthLimitMbps`, `rpoTargetSeconds` | `state`, `lastTransferBytes`, `throughputMbps`, `lagSeconds`, `rpoBreached`, `resumeTokenPresent`, `lastSyncTime` |

### 3.2 Ephemeral Action / Job CRD (`ZFSJob`)

Every imperative hardware or pool operation creates a short-lived `ZFSJob` object so RBAC, GitOps separation, CLI command preview, and audit history are uniform:

```yaml
apiVersion: storage.bluefin.io/v1alpha1
kind: ZFSJob
metadata:
  name: replace-disk-nvme0n1-20261128
  namespace: bluefin-storage
spec:
  nodeName: bluefin-node-01
  action: pool.replace # pool.scrub | pool.trim | pool.replace | pool.raidzExpand | pool.checkpoint | pool.upgrade | pool.import | pool.export | disk.locateLed | disk.wipe | disk.burnIn | disk.smartTest | dataset.unlock | dataset.rotateKey | dataset.rollback | dataset.clone | dataset.fioBenchmark
  targetRef:
    kind: ZFSPool
    name: tank
  parameters:
    oldDevice: /dev/disk/by-id/ata-WDC_WD120EFBX-old
    newDevice: /dev/disk/by-id/ata-WDC_WD120EFBX-new
  dryRun: false
status:
  phase: Running # Pending | Validating | Running | Succeeded | Failed | Cancelled
  renderedCli: "zpool replace tank /dev/disk/by-id/ata-WDC_WD120EFBX-old /dev/disk/by-id/ata-WDC_WD120EFBX-new"
  progressPct: 42.6
  etaSeconds: 3120
  auditActor: "user:jorge"
```

---

## 4. KubeStellar Console Backend API & SSE Streams

| Endpoint | Protocol | Purpose |
| :--- | :---: | :--- |
| `GET /api/v1/zfs/stream/telemetry` | **SSE** | Live stream of `zpool iostat -v -l -q`, ARC/L2ARC stats, active `ZFSJob` progress, and drive temperatures (filtered by `cluster`, `node`). |
| `GET /api/v1/zfs/stream/events` | **SSE** | Real-time `zed` (ZFS Event Daemon) alerts, SMART threshold crossings, and `ZFSJob` audit events. |
| `POST /api/v1/zfs/preview` | **REST** | Accepts a proposed CRD spec or `ZFSJob` payload; returns guardrail warnings, dry-run validation results, rendered `zpool`/`zfs` CLI command, and GitOps patch YAML (if Argo CD / Flux managed). |
| `GET /api/v1/zfs/snapshots/{id}/browse` | **REST** | Read-only `.zfs/snapshot/` file listing and single-file download for Time-Machine restore. |
| `GET /api/v1/zfs/snapshots/diff` | **REST** | Returns structured `zfs diff` output between two snapshots or a snapshot and live dataset. |

---

## 5. KubeStellar MCP Tools (AI Missions)

The ZFS MCP server exposes read-only diagnostics and preview-only remediation tools to KubeStellar Console Studio (`Cmd/Ctrl + K`):

- `zfs_diagnose_pool(cluster, node, pool)` — Correlates `zpool status`, `smartctl`, `dmesg`, and `zed` logs to distinguish cable/HBA CRC faults from media failure.
- `zfs_guided_disk_replace(cluster, node, pool, device)` — Generates a step-by-step runbook (blink locate LED → verify serial → offline → replace → monitor resilver) producing previewed `ZFSJob` payloads.
- `zfs_audit_tuning(cluster, node)` — Inspects `recordsize`, compression ratios, ARC hit/ghost ratios, TXG/ZIL latency, and >80% capacity pools, proposing concrete `ZFSDataset`/`ZFSPool` diffs.
- `zfs_check_upgrade_readiness(cluster, node)` — Checks Bluefin `openzfs` `systemd-sysext` parity and active scrubs/resilvers before OS image updates.
