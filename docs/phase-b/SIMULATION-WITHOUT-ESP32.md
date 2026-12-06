# Simulation without ESP32

User reports: **no ESP32 now**, but homeserver backend + **gateway Jetson Nano** are active; can simulate with previous data. This does **not** create hardware evidence and does not verify B2/B3. No Phase A modification.

- **Available now for simulation:** frozen `CLOUD-3-GATEWAY/measurements/` (read-only), `CLOUD-3-GATEWAY/src` scheduler, separate `phase-b/`. No ESP32 Node.
- **Not verified here:** homeserver `/readyz`, Jetson Nano service state, backend commit path in this session; user says active, not re-checked. No field evaluation.
- **B1 online detector:** can analyze previous data / run registered scheduler simulation; cannot prove hardware `semantic-on-HIL`. Gate15 predictive counter already FAIL.
- **B2 versioned latest:** blocked for hardware/firmware verify; no ESP32 now. Can prepare contract but not flash/test. No `superseded=lost`.
- **B3 multi-board:** no extra physical boards now; can simulate `1000-3200`, not claim hardware; later verify with hardware.
- **B4 independent workload:** can generate/simulate independent workloads in `phase-b`, read-only on Phase A artifacts; clean `rm` only in new registration; no retroactive Gate11.
- **B5 ceiling/window:** simulation allowed; see `b5-ceiling-and-window/SIM-RESULT-schedsim-oracle.md`. Not oracle/tối ưu.

**Later hardware verify:** no claim is final until separate hardware verification after connecting ESP32/extra boards; Phase A remains frozen.
