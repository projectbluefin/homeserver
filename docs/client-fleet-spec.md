# Bluefin Workstation Client Fleet Management Specification

This document defines the architecture, upstream **Flight Control (`flightctl`)** integration (`flightctl.io/v1beta1`), CNCF tool composition, KubeStellar boundary, workstation enrollment and Day-2 lifecycle, thin KubeStellar Console proxy/SSE/WebSocket contract, and MCP AI Mission tools backing the **Bluefin Client Fleet Suite** (`bluefin-client-*`).

The goal is **full workstation fleet management out of the box** using upstream `flightctl` primitives — without inventing custom Kubernetes CRDs or duplicating `flightctl`'s device reconciliation engine.

---

## 1. Architectural Boundary & CNCF Stack

Bluefin Workstations are immutable, image-based Linux desktops powered by **`bootc` (CNCF Sandbox)**. Rather than inventing a custom laptop management daemon or custom Kubernetes CRDs, Bluefin Server composes established CNCF infrastructure with **`flightctl` (Flight Control)** as the `bootc`-native fleet control plane.

### KubeStellar Core vs. KubeStellar Console Boundary

- **KubeStellar Core (`BindingPolicy`, WDS/ITS, OCM):** Manages multiple **Bluefin Server** Kubernetes clusters. Individual laptops are **not** enrolled as Kubernetes nodes (`kubelet`/K3s/KubeEdge) because laptops sleep, roam across NAT and captive portals, and should not spend battery or RAM hosting cluster agents.
- **KubeStellar Console (UI + Thin Proxy + AI Missions):** Serves as the unified operator pane of glass on Bluefin Server. It renders stock CNCF cards alongside thin `flightctl` and OpenTelemetry cards without duplicating `flightctl`'s device engine.

### Stack Composition

| Concern | Tool | Status | Role in Bluefin Server → Workstation Fleet |
| :--- | :--- | :---: | :--- |
| **Immutable OS Delivery & Rollback** | **bootc** (+ `greenboot`) | CNCF Sandbox | Atomic OCI image updates and automatic boot health rollback on laptops. |
| **Device Enrollment, Fleet State & Console** | **Flight Control (`flightctl`)** | Apache-2.0 (Non-CNCF) | Pull-based mTLS/TPM2 enrollment (`EnrollmentRequest` + `CSR`), `Fleet`/`TemplateVersion` reconciliation, `BatchSequence` + `disruptionBudget` rollouts, 4 config providers, Flatpak/`Brewfile` sync, systemd monitoring, lifecycle hooks, `Event` audit log, and reverse-tunneled remote console. Deployed on Bluefin Server via plain Kubernetes manifests / Kustomize (no Helm). |
| **GitOps Fleet Definitions** | **Argo CD** + `flightctl` **`ResourceSync`** | CNCF Graduated / Upstream | **Argo CD** deploys the `flightctl` Kustomize/raw Kubernetes manifests, K8s Secrets (`KubernetesSecretProviderSpec`), Envoy routes, and `cert-manager` issuers. **`flightctl` `Repository` + `ResourceSync`** natively syncs `Fleet` YAML definitions from Git into `flightctl-api` (or Argo CD manages Fleet manifests via GitOps). |
| **Custom Image Builds & OCI Mirror** | **Argo Workflows** + **Harbor** | CNCF Graduated | Optional local "Bluefin Factory": builds/signs custom org or family `bootc` images and caches OCI layers on LAN. |
| **Ingress & mTLS Edge** | **Envoy Gateway** + **cert-manager** | CNCF Graduated / Incubating | Kubernetes Gateway API ingress terminating TLS/mTLS for enrollment requests, CSRs, device check-ins, and telemetry; automates CA and certificate lifecycle. |
| **Identity & Hardware Attestation** | **Keycloak** *(+ optional **SPIFFE/SPIRE**)* | CNCF Incubating / Graduated | OIDC SSO and RBAC for Console approvals, `flightctl` `AuthProvider` + `Organization` claim mapping, and audited remote shells; optional SPIRE for hardware/workload attestation. |
| **Workstation Telemetry** | **OpenTelemetry Collector** | CNCF Incubating | Lightweight `otelcol` on laptops streams `journald`, battery/thermal/disk health, and `bootc` status outbound to Bluefin Server, complementing `flightctl`'s built-in `DeviceSpec.resources` monitors. |
| **Vulnerability & Signature Verification** | **Trivy** + **Kyverno** (+ **Cosign**) | CNCF Incubating / Ecosystem | Scans and verifies signatures on `bootc` OCI images once on Bluefin Server before promotion, avoiding heavy endpoint agents. |

> **Enterprise MDM Scope Boundary:** Strict corporate MDM features — LUKS recovery key escrow, remote device lock/wipe (beyond `flightctl` `decommission` `FactoryReset`), and cross-OS (macOS/Windows) osquery compliance — are **out of scope for v1**. Organizations requiring those capabilities can optionally pair this stack with **FleetDM** (open-source, non-CNCF).

---

## 2. Out-of-the-Box Server & Client Deployment Topology

### 2.1 Bluefin Server (`flightctl` Kubernetes Manifests / Kustomize)

`flightctl` is deployed on Bluefin Server via plain Kubernetes manifests / Kustomize reconciled by Argo CD (adhering to the no-Helm policy):

- **`flightctl-api`**: REST/gRPC API server handling CLI, UI/Console proxy, `EnrollmentRequest`, `CertificateSigningRequest`, `Fleet`, `Device`, `Repository`, `ResourceSync`, `TemplateVersion`, `Event`, and `Organization` resources.
- **`flightctl-worker`**: Asynchronous controller executing `Fleet` → `TemplateVersion` rendering, `BatchSequence` rollouts, `disruptionBudget` enforcement, `ResourceSync` Git polling, and `deltaGeneration`.
- **Backing Stores**: **PostgreSQL** (persistent fleet/device state, specs, status, events) and **Redis/KV** (ephemeral cache, distributed locking, pub/sub).
- **Gateway & TLS**: Exposed via Kubernetes **Gateway API** (**Envoy Gateway**) with **cert-manager** issuing server TLS and agent mTLS CA certificates.
- **Keycloak OIDC (`AuthProvider` & `Organization`)**: Configured via `global.auth.type: OIDC` (or dynamic `AuthProvider` resources) mapping Keycloak `preferred_username` and `groups` claims into `flightctl` `Organization`s and RBAC roles.

### 2.2 Bluefin Workstation (`flightctl-agent`)

- **`flightctl-agent` systemd service**: Polls `flightctl-api` outbound over mTLS, reports `flightctl-agent system-info` (CPU, memory, disk, network, TPM2, `bootc` state), and reconciles `os`, `config`, `applications`, `systemd`, and `resources`.
- **Identity & TPM2**: Generates a TPM2-backed private key when TPM2 is present (falling back to local ECDSA key) and submits an `EnrollmentRequest` on first boot, then rotates client certs via `CertificateSigningRequest`.
- **Boot Safety & Hooks**: Integrates `bootc` + `greenboot` with `/etc/flightctl/hooks.d/` (`BeforeEnrolling`, `AfterEnrolling`, `beforeupdating`, `afterupdating`, `beforerebooting`, `afterrebooting`) for laptop-safe guardrails (e.g., AC power / battery threshold checks, user session notifications).

---

## 3. Upstream `flightctl.io/v1beta1` Resource Coverage

KubeStellar Console maps directly to upstream `flightctl` resources without custom CRDs:

| Resource | Role in Bluefin Fleet Management |
| :--- | :--- |
| **`EnrollmentRequest`** | Initial device onboarding gate. Captures hardware fingerprint, CSR, and requesting identity. Operator **Approves** (binding `labels` such as `fleet`, `variant`, `gpu`, `ring`, `site`) or **Denies**; approval provisions the `Device` object. |
| **`CertificateSigningRequest`** | Ongoing X.509 mTLS certificate issuance and rotation for already-enrolled devices. Surfaced in enrollment/cert status views. |
| **`Fleet`** | Logical device grouping via `spec.selector.matchLabels`, declarative `spec.template`, `spec.rolloutPolicy` (`BatchSequence`, `disruptionBudget`, `deltaGeneration`), and `status.devicesSummary`. |
| **`TemplateVersion`** | Immutable versioned snapshot of a `Fleet`'s rendered template. Devices report `status.updated.status` (`UpToDate`, `OutOfDate`, `Updating`) against a target `TemplateVersion`, enabling deterministic audit and rollback. |
| **`Device`** | Individual workstation state: `spec` (`os`, `config`, `applications`, `systemd`, `resources`, `updatePolicy`, `consoles`) and `status` (`os`, `systemdUnits`, `applications`, `resources`, `conditions`, `updated`). Supports `decommission` (`Terminal` or `FactoryReset`), `resume`, and `rendered` inspection. |
| **`Repository`** | Git or HTTP source definition (URL + SSH/token/basic/mTLS credentials) referenced by `ResourceSync`, `GitConfigProviderSpec`, and `HttpConfigProviderSpec`. |
| **`ResourceSync`** | `flightctl`'s native GitOps controller that polls a `Repository` and reconciles `Fleet` definitions into `flightctl-api`, reporting sync/parse conditions. |
| **`Event`** | Control-plane and device lifecycle audit stream (enrollments, rollouts, rollbacks, `ResourceSync` errors, decommissions, cert rotations). |
| **`Organization` & `AuthProvider`** | Multi-tenant workspace isolation and dynamic Keycloak OIDC provider configuration. |

---

## 4. Declarative Device Spec Capabilities

### 4.1 Staged OS Rollouts (`rolloutPolicy` & `updatePolicy`)

- **`Fleet.spec.rolloutPolicy.deviceSelection` (`BatchSequence`)**: Ordered rollout `sequence[]` targeting label selectors (e.g., `ring: canary` with `limit: 10%`, then `ring: stable` with `limit: 100%`), gated by `successThreshold` (e.g., `95%`) and `greenboot` health checks.
- **`Fleet.spec.rolloutPolicy.disruptionBudget`**: Prevents simultaneous reboots across a site or team using `groupBy` (e.g., `["site", "fleet"]`), `minAvailable`, and `maxUnavailable`.
- **`Fleet.spec.rolloutPolicy.deltaGeneration`**: Enables bandwidth-efficient delta updates (`generateDelta`, `maxWaitForDelta`, `deltaGenerationTimeout`) for roaming laptops.
- **`DeviceSpec.updatePolicy`**: Configures `downloadSchedule` and `updateSchedule` (cron + timezone) so laptops download updates when online and apply/reboot during maintenance windows or user-triggered restarts.

### 4.2 All 4 Upstream Config Providers (`spec.config[]`)

1. **`InlineConfigProviderSpec`**: Direct `/etc` file drops, `Flatpak` manifests, and `Brewfile` manifests with explicit file permissions and ownership.
2. **`GitConfigProviderSpec`**: Syncs configuration trees from a `Repository` (`gitRef` + `path`).
3. **`HttpConfigProviderSpec`**: Fetches static or per-device dynamic configs from an HTTP `Repository` (`suffix` + `filePath`).
4. **`KubernetesSecretProviderSpec`**: Projects Bluefin Server Kubernetes Secrets (e.g., Wi-Fi certs, registry pull secrets, VPN configs) onto devices with template label interpolation.

### 4.3 Applications, Systemd & Resource Monitors

- **Workstation Apps (`Flatpak` & `Brewfile`)**: Declarative Flatpak and `Brewfile` manifests delivered via `flightctl` config providers and synced by a local systemd timer (services/workloads run on Bluefin Server Kubernetes, not via Podman Quadlets or Compose).
- **Systemd Monitoring (`spec.systemd.matchPatterns[]`)**: Tracks unit states (`activeState`, `subState`, `loadState`) for core workstation units (`bootc-fetch-apply-updates.service`, `greenboot-healthcheck.service`, `otelcol.service`, `flatpak-system-update.service`).
- **Resource Monitors (`spec.resources`)**: Native `cpu`, `memory`, and `disk` thresholds (`alertRules` with `severity`, `percentage`, `duration`) reported in `DeviceStatus.resources` (`Healthy`, `Warning`, `Critical`).

---

## 5. Dashboard Suite & Card Reuse Matrix

| Dashboard ID | Scope | Purpose | Cards |
| :--- | :---: | :--- | :---: |
| `bluefin-client-fleet` | Fleet | Primary command center: KPI fleet stats + `Event` summary, `EnrollmentRequest` + `CSR` queue + token/QR/Ignition generator, `BatchSequence` + `disruptionBudget` + `TemplateVersion` `bootc` rollout controller, searchable device inventory with `ResourceSync`/drift indicators, plus stock CNCF cards (`argocd_applications`, `trivy_scan`, `cert_manager`, `active_alerts`). | 8 |
| `bluefin-client-device` | Device | Single-workstation deep-dive: identity/TPM2/`bootc` deployment history + `resume` + `decommission` (`Terminal`/`FactoryReset`) + `Event` timeline, all 4 config providers + Flatpak/`Brewfile` + `rendered` config diff + `systemd.matchPatterns`, audited reverse-mTLS remote console, workstation OTel + `spec.resources` health, plus stock `otel_status`. | 5 |

- **5 Reused Built-In Console Cards:** `argocd_applications`, `trivy_scan`, `cert_manager`, `active_alerts`, `otel_status`.
- **8 Thin Client-Fleet Cards (`card-presets/client-*.json`):** `client_fleet_stats`, `client_enrollment_queue`, `client_bootc_rollout`, `client_device_inventory`, `client_device_detail`, `client_config_profiles`, `client_remote_console`, `client_telemetry_health`.

---

## 6. Workstation Enrollment & Day-2 Lifecycle

1. **Enrollment Token & Bootstrap Generation:** Operator opens `bluefin-client-fleet`, selects a target `Organization` and `Fleet` (e.g., `bluefin-stable`), and generates a short-lived enrollment token displayed as a copyable CLI (`ujust enroll https://<server> --token <token>`), a QR code, or a zero-touch Ignition/pre-baked `/etc/flightctl/config.yaml` snippet.
2. **Outbound `EnrollmentRequest` Submission:** On the laptop, `flightctl-agent` creates a TPM2-backed (when present) or local private key and sends an `EnrollmentRequest` (CSR + `system-info` hardware inventory) outbound over HTTPS through **Envoy Gateway**.
3. **Human Approval Gate (or Policy):** The laptop appears in **Pending Enrollments** with its hardware fingerprint, TPM2 status, and requesting identity. Operator clicks **Approve** (gated by **Keycloak** RBAC), creating the `Device`, issuing an mTLS client certificate, and binding labels (`fleet`, `variant`, `gpu`, `ring`, `site`).
4. **GitOps Sync & Staged `bootc` Rollouts:** **`ResourceSync`** (or **Argo CD**) reconciles `Fleet` definitions from Git into `flightctl-api`, generating a new `TemplateVersion`. `flightctl-worker` executes the `BatchSequence` (`canary` → `stable`) within `disruptionBudget` bounds, pausing automatically if `greenboot` health checks or `successThreshold` fail.
5. **Declarative Config, Apps & Hooks:** `flightctl-agent` reconciles `Inline`, `Git`, `Http`, and `KubernetesSecret` config drops, Flatpak/`Brewfile` manifests, `systemd.matchPatterns`, and `/etc/flightctl/hooks.d/` lifecycle hooks.
6. **Observability, Cert Rotation & Reverse-mTLS Console:** Laptops stream **OpenTelemetry** metrics/logs and `DeviceStatus.resources` alerts, and automatically rotate mTLS certs via `CertificateSigningRequest`. When hands-on debugging is needed, operators open an audited `flightctl console` terminal inside `bluefin-client-device` over the device's existing outbound mTLS connection.
7. **Suspension, Resume & Decommissioning:** Operators can **Resume** devices paused by `disruptionBudget` or conflicts (`POST /devicesactions/resume`), or **Decommission** a lost/retired laptop (`Terminal` or `FactoryReset`), immediately revoking its mTLS certificate and removing it from active fleet management.

---

## 7. Thin KubeStellar Console Backend Proxy, SSE & WebSocket Endpoints

No custom Kubernetes operator or custom CRDs are introduced; the KubeStellar Console backend acts as a thin Keycloak-RBAC-enforcing proxy to upstream `flightctl-api` (`flightctl.io/v1beta1`) and Bluefin Server's OpenTelemetry/Prometheus backend:

| Endpoint | Protocol | Upstream Source & Purpose |
| :--- | :---: | :--- |
| `GET /api/v1/clients/stream/status` | **SSE** | Streams pending `EnrollmentRequest`s, active `CertificateSigningRequest`s, online/sleeping/stale `Device` states, `Fleet`/`TemplateVersion` rollout progress, `ResourceSync` status, and `Event`s. |
| `POST /api/v1/clients/enrollment-tokens` | **REST** | Issues a short-lived `flightctl` enrollment token and returns rendered `ujust enroll` CLI, QR, and Ignition/config payloads. |
| `POST /api/v1/clients/enrollments/{id}/approve` | **REST** | Keycloak-RBAC-gated proxy to `EnrollmentRequest` approval with target `fleet` and label assignment (`variant`, `gpu`, `ring`, `site`). |
| `POST /api/v1/clients/enrollments/{id}/reject` | **REST** | Denies and purges a pending `EnrollmentRequest` in `flightctl`. |
| `GET /api/v1/clients/fleets/{fleet}/templates` | **REST** | Lists `TemplateVersion` history and `ResourceSync` / `Repository` sync status for a `Fleet`. |
| `POST /api/v1/clients/fleets/{fleet}/rollout` | **REST** | GitOps-aware: returns a `ResourceSync` / Argo CD Git patch YAML when GitOps-managed, or updates the `flightctl` `Fleet` spec (`os.image`, `rolloutPolicy`, `BatchSequence`, `disruptionBudget`, `deltaGeneration`) directly when unmanaged; supports pause and `TemplateVersion` rollback. |
| `GET /api/v1/clients/devices/{id}/rendered` | **REST** | Proxies `flightctl` `/api/v1/devices/{id}/rendered` to inspect exact rendered OS, config, and application specs for drift debugging. |
| `POST /api/v1/clients/devices/{id}/resume` | **REST** | Resumes a suspended/budget-paused device via `flightctl` `resume` action. |
| `POST /api/v1/clients/devices/{id}/decommission` | **REST** | Typed-confirmation action invoking `flightctl` `decommission` (`Terminal` or `FactoryReset`), revoking the device's mTLS certificate. |
| `GET /api/v1/clients/events` | **REST** | Queries `flightctl` `Event` audit log filtered by `device`, `fleet`, `reason`, or `timeRange`. |
| `WS /api/v1/clients/devices/{id}/console` | **WebSocket** | Proxies `flightctl console` reverse-mTLS PTY sessions, tagging audit logs with the operator's Keycloak identity and required session reason. |

---

## 8. KubeStellar MCP Tools (AI Missions)

The thin client-fleet MCP integration exposes read-only diagnostics and preview-only planning tools to KubeStellar Console Studio (`Cmd/Ctrl + K`):

- `client_diagnose_upgrade_failure(deviceId)` — Correlates `flightctl` `Device` conditions, `TemplateVersion` status, `Event` log, `bootc status`, `greenboot` / lifecycle hook logs, and OpenTelemetry `journald` errors to pinpoint why a laptop rolled back.
- `client_audit_fleet_drift(fleet)` — Compares `Fleet` `TemplateVersion` and `ResourceSync` state against device `rendered` specs and reported status (`UpToDate` / `OutOfDate` / `Updating`), highlighting stale-checkin (>72h), sleeping, or `disruptionBudget`-paused laptops.
- `client_generate_enrollment_bundle(fleet, ttlMinutes)` — Generates a scoped enrollment token, `ujust enroll` command, and Ignition / `/etc/flightctl/config.yaml` snippet for onboarding new workstations.
- `client_plan_bootc_rollout(fleet, targetImageRef)` — Verifies Trivy scan status and Cosign signature on `targetImageRef` and outputs a staged `BatchSequence` (`canary` → `stable`) + `disruptionBudget` rollout diff (or `ResourceSync` / Argo CD Git patch).
- `client_inspect_device_compliance(deviceId)` — Audits a device's `CertificateSigningRequest` cert expiry, TPM2 attestation, `systemd.matchPatterns` unit health, and `spec.resources` (`cpu`/`memory`/`disk`) alert state.
