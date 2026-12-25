# Voided Runs & Pre-Analysis Protocol Log (Evidence Package V2)

## 1. Pre-Analysis Protocols (Locked Before Confirmation)
- **Phase 3 Multi-Sink HIL Protocol:** `protocols/jsa_hil_protocol.md` (committed on `jsa-major-revision` prior to executing `HIL-1..HIL-7`, fixing policy arms, exact `[60 s, 300 s]` `2.00`-cycle window, `tc netem` parameters for `HIL-5`, live 3×ESP32 harness `HIL-6`, and TOST `Δ = ±1.0%` for `HIL-7`).
- **Phase 2 Simulation Protocol:** `results_jsa_2026_12/sim/PROTOCOL_SIM.md` (fixing `SIM-1..SIM-6` seeds, 30-cell envelope grid, and Holm family sizes).
- **Legacy Pre-Analysis Protocols (`main @ 1459c3e`):** Archived verbatim in `CLOUD3_Evidence_20261224/A5_preanalysis/` (`CALIBRATION.md`, `SETUP.md`, `CANONICAL-TESTS.md`, `EVIDENCE.md`).

## 2. Complete Voided Run Inventory (Zero Valid Runs Excluded Post-Analysis)
1. **HIL-6 Attempt 1 (2026-12-24 04:23–04:46 +07:00):** 3 completed + 1 aborted runs (`fair-r1`, `aimd_static-r1`, `yield-r1`, `aimd_static-r2`) voided due to missing `gw-test-s1`/`gw-test-s2` entries in HomeServer PostgreSQL `sensors` and `twin_*` tables (`e1_ack = e2_ack = 0`). Fixed and verified by 30 s smoke test prior to relaunch.
2. **HIL-1 Disk-Full Stalled Replicates (2026-12-25 10:02 +07:00):** 2 replicates (`hil1_core/b2_qhat-r7` at `X̃ = 0.5239`, `hil1_core/aimd_rate-r8` at `X̃ = 0.5810`) + interrupted `hil2_envelope/080P_q70` `r5`, caused by HomeServer `/` hitting 100% (28 KB free) from overnight uncompressed synthetic TimescaleDB chunks. Archived on HomeServer (`/root/cloud3-hil/voided_disk_full/hil1_core/`), synthetic chunks dropped (preserving all historical compressed chunks), and both replicates cleanly re-run with 0 warnings.
3. **Legacy Single-Sink Preliminary Runs (`main @ 1459c3e`):** 23 preliminary runs (3 provisioning failures, 5 expired TLS certificates, 15 unbound-deadline runs).
4. **Legacy Multi-Sink Pilot Block (`main @ 1459c3e`):** 1 pilot block affected by host CPU 0 IRQ interference prior to pinning confirmation runs to isolated cores.

*Mirrors `results_jsa_2026_12/hil/VOIDED_RUNS.md`.*
