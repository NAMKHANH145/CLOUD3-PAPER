# Pre-Registered Protocol — Phase 3 Hardware-in-the-Loop (HIL-1..HIL-7)

- **Branch:** `jsa-major-revision` (all old `main` logs untouched).
- **Target hardware:** NVIDIA Jetson Nano (`4.9.337-tegra`, L4T `R32.7.6`, `aarch64`, `root@100.80.1.14`), Mosquitto `pid=26404` (`:1886` TCP, `:8883` TLS), HomeServer (`100.72.161.110`), 3 live ESP32 boards (`esp32cam-01`, `esp32d-01`, `esp32s3-01`).
- **Status:** **DRAFT** — do NOT run until **GATE 2** is approved and `<PLACEHOLDER>` parameters from `SIM-3` / `SIM-1` are locked.

## Global Fixed Rules (Apply to ALL HIL Runs)
1. **Integer 120 s phase-flip alignment (fixes E1/E2 asymmetry):**
   - Pass **`-phase-align-s 120`** to `gatewayingest-d2`.
   - Use post-warmup measurement duration **`240 s`** (2 full `120 s` cycles: `120 s` E1-degraded + `120 s` E2-degraded) or **`360 s`** (3 full cycles), excluding a fixed `10 s` warmup at start.
2. **Paired randomized block design:** Randomize arm order per block `rep=1..n` with fixed seed recorded in the run log.
3. **Mandatory telemetry / health logging on every run:**
   - Start `tegrastats` concurrently on Jetson Nano:
     ```bash
     tegrastats --interval 1000 --logfile "$RUN_DIR/tegrastats-${ARM}-r${REP}.log" &
     TEGRA_PID=$!
     # ... run gatewayingest ...
     kill $TEGRA_PID 2>/dev/null; wait $TEGRA_PID 2>/dev/null || true
     ```
   - Verify **no thermal throttling** (`cpu_khz == 1479000` across epochs, record min/max `temp_c` and `POM_5V_IN` mW from `tegrastats`).
   - Record new Phase-1 CSV columns: **`e1_crt`, `e2_crt`, `sqlite_rem`**, plus `e1_ttl`, `e2_ttl`, `t_drops`.
   - Enable **`-ewma-bias-correct`** for `yield` (EFF).
4. **Locked Phase-2 tuned parameters (fill in at GATE 2 before running):**
   - `B8-rate` (`aimd_static`): `--aimd-nack-thresh <SIM3_BEST_THRESH>`, `--aimd-min-cap <SIM3_BEST_MIN_CAP>`
   - `B9` (`exp_backoff`): `--exp-backoff-base <SIM1_BEST_BASE>`, `--exp-backoff-max <SIM1_BEST_MAX>`
   - `B10` (`b2_qhat`): EWMA `gamma=0.125`, init `qhat=1.0`, clamp `0.01`

---

## Experiment Matrix (HIL-1..HIL-7)

| ID | Goal | Arms | Workload / Fault | `n` (blocks) | Duration (post-warmup) |
| :--- | :--- | :--- | :--- | ---: | ---: |
| **HIL-1** | Core multi-sink comparison (re-run with 120 s alignment + D1 fix + EWMA bias-correct) | `yield`, `fair`, `offered_rate`, `b2_qhat` (B10), `static_tuned` (B6), `equal_cb_fixed` (B7-WC), `aimd_static` (B8-rate), `exp_backoff` (B9) | `C_cpu=1`, `K=4`, `q=0.40`, `rsa3072`, `lg-x86` | `10` | `240 s` |
| **HIL-2** | Operating-envelope hardware validation (`q` sweep) | `yield`, `equal_cb_fixed`, `aimd_static` (B8-rate), `fair` | `q ∈ {0.20, 0.70, 0.90}`, `C_cpu=1`, `rsa3072` | `6` | `240 s` |
| **HIL-3** | Crypto attestation cost sweep (`--sign-alg`) | `yield`, `fair`, `aimd_static` (B8-rate) | `--sign-alg ∈ {ed25519, ecdsa-p256, rsa3072}`, `q=0.40` | `6` | `240 s` |
| **HIL-4** | Dead-sink-from-start (`D1` bug fix validation) | `yield`, `yield_old` (regression check), `aimd_static` (B8-rate) | Sink `E1` at `q=0.00` from `t=0`, `E2` healthy (`q=1.00`) | `5` | `240 s` |
| **HIL-5** | Real Linux `tc netem` packet loss / delay impairment | `yield`, `equal_cb_fixed`, `aimd_static` (B8-rate), `exp_backoff` (B9) | Real WAN impairment via `tc netem` on egress iface (see commands below) | `6` | `240 s` |
| **HIL-6** | End-to-end 3 real ESP32 boards → 2 sinks (`-backend-topic`) | `yield`, `fair`, `aimd_static` (B8-rate) | Live `esp32cam-01`, `esp32d-01`, `esp32s3-01` (`~14.1 msg/s`, 40 samples/batch); see `scripts/jsa_hil/HIL6_ESP32_NOTES.md` | `6` | `240 s` |
| **HIL-7** | Single-sink / surplus parity equivalence test (**TOST**) | `yield`, `fair` | Single-sink (`-sinks 1`, `K=3`, `q=1.00`, healthy link) | `10` | `240 s` |

## `tc netem` Commands for HIL-5 (Jetson Nano, `root`)
Always use a `trap` to restore the interface cleanly on exit or Ctrl+C:
```bash
IFACE=tailscale0   # verify active route to HomeServer via `ip route get 100.72.161.110`
cleanup_tc() { tc qdisc del dev "$IFACE" root 2>/dev/null || true; }
trap cleanup_tc EXIT INT TERM

# Profile A: moderate WAN loss + jitter
tc qdisc replace dev "$IFACE" root netem delay 40ms 15ms distribution normal loss 5%

# Profile B: severe degraded link + reordering
tc qdisc replace dev "$IFACE" root netem delay 120ms 30ms distribution normal loss 20% reorder 5% 50%

# Verify active qdisc
tc qdisc show dev "$IFACE"
```
> Only apply `tc netem` to the egress interface toward the remote ACK backend — never throttle the local `wlan0` link carrying ESP32 telemetry unless testing ingress loss explicitly.

## Statistical Analysis & TOST Equivalence Bound (HIL-7)
- **Primary paired tests (HIL-1..HIL-6):** Paired bootstrap 95% CI (10,000 resamples) + two-sided Wilcoxon signed-rank test, Holm-Bonferroni corrected across pairwise comparisons within each cell.
- **Equivalence test for HIL-7 (TOST):**
  - Pre-specified equivalence margin: **`Δ = ±1.0%` (`±0.01` relative to `fair`)** on `X̃`.
  - Conclude *statistically equivalent to equal split* iff both one-sided tests reject (`p_lower < 0.05` and `p_upper < 0.05`, equivalently the 90% paired CI lies strictly inside `[-1.0%, +1.0%]`).
- **Safety / integrity gates on every run:** `t_drops == 0` (ingest FIFO), `max_wq_err < 0.05` (work-conserving quota adherence), and `cpu_khz == 1479000` (no thermal throttling).
