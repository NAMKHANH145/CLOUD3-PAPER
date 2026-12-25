# Pre-Registered Protocol — Phase 3 Hardware-in-the-Loop (HIL-1..HIL-7)

- **Branch:** `jsa-major-revision` (all historical `main @ 1459c3e` logs untouched).
- **Target hardware:** NVIDIA Jetson Nano (`4.9.337-tegra`, L4T `R32.7.6`, `aarch64`, `root@<JETSON_IP>`), Mosquitto `pid=26404` (`:1886` TCP, `:8883` TLS), HomeServer (`<HOMESERVER_IP>`, Fedora Linux 44, kernel `7.2.9-200.fc44.x86_64`, `c3pg` PostgreSQL `16.16` / TimescaleDB `2.32.1`, Mosquitto `2.1.4`), 3 live ESP32 boards (`esp32cam-01`, `esp32d-01`, `esp32s3-01` — only needed for `HIL-6`).
- **Status:** **LOCKED** — verified on commit `dee6892` (plus final protocol & `B10`/`SIM-5` fix commit); ready to run.

## Global Fixed Rules (Apply to ALL HIL Runs)
1. **Warmup & Integer 120 s phase-flip alignment (fixes E1/E2 asymmetry):**
   - Fixed **`60 s` warmup (120 epochs)** excluded from metrics (covers slow EWMA `40 epochs = 20 s` and separates phase boundary cleanly).
   - Post-warmup measurement window **`240 s`** (2 full `120 s` cycles: `[60 s, 300 s]`, 120 s E1-degraded + 120 s E2-degraded) with **`-phase-align-s 120`**.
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
   - Record Phase-1 CSV columns: **`e1_crt`, `e2_crt`, `sqlite_rem`**, plus `e1_ttl`, `e2_ttl`, `t_drops`.
   - Enable **`-ewma-bias-correct`** for `yield` (EFF).
4. **Locked Phase-2 parameters (from `SIM-3` / `SIM-1`):**
   - `B8` orig (`aimd_static`): `--aimd-nack-thresh any-1 --aimd-min-cap 1 --aimd-inc-step 1`
   - `B8-rate` (`aimd_static` tuned): `--aimd-nack-thresh any-1 --aimd-min-cap 1 --aimd-inc-step 2` (`any1_c1_i2`, highest 11-cell mean `X̃ = 0.7956`); optional rate-threshold check uses `th15_c1_i1` (`--aimd-nack-thresh 0.15 --aimd-min-cap 1 --aimd-inc-step 1`, `mean X̃ = 0.7938`).
   - `B9` (`exp_backoff`): per-batch backoff `--exp-backoff-base 500ms --exp-backoff-max 8s` (matches Batsim `SIM-1`: `min(8s, 0.5s * 2^(attempts-1)) * U[0.5, 1.5]`).
   - `B10` (`b2_qhat`): EWMA `gamma=0.125`, init `qhat=1.0`, clamp `0.01`, **fixed to use per-epoch deltas** (not cumulative totals) in both `sched.py` and `d2.go`.

---

## Experiment Matrix (HIL-1..HIL-7) — 2-Batch Execution Plan

### Batch 1 — Fast Critical Validation (no ESP32 needed, ~5–6 h)
| ID | Goal | Arms | Workload / Fault | `n` (blocks) | Runs | Duration |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: |
| **HIL-4** | Dead-sink-from-start (`D1` fix validation) | `yield`, `yield_old`, `aimd_static` (B8 orig) | Sink `E1` at `q=0.00` from `t=0`, `E2` healthy (`q=1.00`) | `6` | `18` | ~1.5 h |
| **HIL-3** | Crypto attestation cost sweep (`--sign-alg`); logs measured `c_hat_E` (ms/attempt) | `yield`, `fair`, `aimd_static` (B8 orig) | `--sign-alg ∈ {ed25519, ecdsa-p256}` (reuse `rsa3072` from HIL-1 or add `rsa3072` if run standalone), `q=0.40` | `6` | `36` | ~3.0 h |
| **HIL-7** | **Multi-sink 2-core (`C_cpu=2`, pinned `taskset -c 2,3` avoiding CPU 0) TOST equivalence** (replaces old `n=4`) | `yield`, `fair` | `C_cpu=2`, `-sinks 2`, `q=0.40`, `rsa3072`, `lg-x86` | `12` | `24` | ~2.0 h |
| *HIL-7b (opt.)* | Single-sink (`K=3`) parity TOST | `yield`, `fair` | `C_cpu=1`, `-sinks 1`, `K=3`, `q=1.00` | `10` | `20` | ~1.7 h |

### Batch 2 — Core Multi-Sink, Envelope & Real Loss (no ESP32 needed, ~13–14 h)
| ID | Goal | Arms | Workload / Fault | `n` (blocks) | Runs | Duration |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: |
| **HIL-1** | Core multi-sink comparison (120 s aligned + D1 fix + bias-correct + fixed B10) | `yield`, `fair`, `offered_rate`, `b2_qhat` (B10 fixed), `static_tuned` (B6), `equal_cb_fixed` (B7-WC), `aimd_static` (B8 orig), `aimd_rate` (B8-rate `any1_c1_i2`), `exp_backoff` (B9) | `C_cpu=1`, `K=4`, `q=0.40`, `rsa3072`, `lg-x86` | `8` (`10` if overnight) | `72` | ~6.0 h |
| **HIL-2** | Operating-envelope HIL sweep (both **`q ≠ 0.40`** and **2nd load level**) | `yield`, `equal_cb_fixed`, `aimd_static` (B8 orig), `fair` | **(2a)** `0.80P, q=0.70` · **(2b)** light load `0.50P, q=0.50` (EFF vs B8 false-throttle) · **(2c)** `0.80P, q=0.20` (or `1.05P, q=0.90`) | `6` | `72` | ~6.0 h |
| **HIL-5** | Real Linux `tc netem` packet loss / delay impairment | `yield`, `equal_cb_fixed`, `aimd_static` (B8 orig), `exp_backoff` (B9) | Applied on **HomeServer** (`7.2.9`) filtering `dst <JETSON_IP>/32` (Jetson IP) — see safety section below | `6` | `24` | ~2.0 h |

### Final Hardware Run (plug 3 ESP32 boards back in, ~1.5 h)
| ID | Goal | Arms | Workload / Fault | `n` (blocks) | Runs | Duration |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: |
| **HIL-6** | End-to-end 3 real ESP32 boards → 2 sinks (`-backend-topic`) | `yield`, `fair`, `aimd_static` (B8 orig) | Live `esp32cam-01`, `esp32d-01`, `esp32s3-01` (`~14.1 msg/s`, 40 samples/batch); see `scripts/jsa_hil/HIL6_ESP32_NOTES.md` | `6` | `18` | ~1.5 h |

---

## `tc netem` Commands for HIL-5 (SAFE — Run on **HomeServer**, NOT Jetson!)
> **Critical kernel finding (verified 2026-12-24):** Jetson Nano kernel `4.9.337-tegra` has `CONFIG_NET_SCH_HTB=y` and `CONFIG_NET_CLS_U32=y`, but **`CONFIG_NET_SCH_NETEM` and `CONFIG_NET_SCH_PRIO` are NOT compiled in**. HomeServer (`Fedora 44`, `7.2.9-200.fc44.x86_64`) supports `sch_netem`, `sch_prio`, and `cls_u32` (install `iproute-tc` before running if `tc` is missing).
> **SSH safety rule:** NEVER attach `netem` directly to `root` of `tailscale0` on Jetson (would impair your active SSH session). Apply `prio` + `u32` filter on **HomeServer** targeting ONLY traffic to/from Jetson's IP `<JETSON_IP>/32` (or specific MQTT port `:18883`), with a mandatory `trap` cleanup:

```bash
# On HomeServer (root@<HOMESERVER_IP>), after ensuring `iproute-tc` is installed:
IFACE=tailscale0
JETSON_IP=<JETSON_IP>
cleanup_tc() { tc qdisc del dev "$IFACE" root 2>/dev/null || true; }
trap cleanup_tc EXIT INT TERM

tc qdisc add dev "$IFACE" root handle 1: prio bands 3 priomap 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
# Profile A: moderate WAN loss + jitter (band 1:3 ONLY)
tc qdisc add dev "$IFACE" parent 1:3 handle 30: netem delay 40ms 15ms distribution normal loss 5%
# Or Profile B: severe degraded link + reordering
# tc qdisc add dev "$IFACE" parent 1:3 handle 30: netem delay 120ms 30ms distribution normal loss 20% reorder 5% 50%

# Match ONLY TCP MQTT ACK traffic to Jetson :18883 (leaves SSH on :22 untouched)
tc filter add dev "$IFACE" parent 1: protocol ip prio 1 u32 \
  match ip protocol 6 0xff \
  match ip dst "${JETSON_IP}/32" \
  match ip sport 18883 0xffff \
  flowid 1:3

tc qdisc show dev "$IFACE"
tc filter show dev "$IFACE"
```
> Before running all 6 blocks of `HIL-5`, run **1 short smoke test** to verify whether TCP retransmits hide `netem` loss or actually trigger application-layer ACK timeouts/retries on 1 vs. 2 sinks.

## Statistical Analysis & TOST Equivalence Bound (HIL-7)
- **Primary paired tests (HIL-1..HIL-6):** **Holm-corrected paired sign-flip permutation test** (two-sided; `n=6` yields min exact `p = 2/2^6 = 0.03125 < 0.05` on unanimous wins) + **paired bootstrap 95% CI** (10,000 resamples).
- **Equivalence test for HIL-7 (`C_cpu=2, -sinks 2, n=12`):**
  - Pre-specified equivalence margin: **`Δ = ±1.0%` (`±0.01` relative to `fair`)** on `X̃`.
  - Conclude *statistically equivalent to equal split* iff both one-sided tests reject (`p_lower < 0.05` and `p_upper < 0.05`, equivalently the 90% paired CI lies strictly inside `[-1.0%, +1.0%]`).
- **Safety / integrity gates on every run:** `t_drops == 0` (ingest FIFO), `max_wq_err < 0.05` (work-conserving quota adherence), and `cpu_khz == 1479000` (no thermal throttling).
