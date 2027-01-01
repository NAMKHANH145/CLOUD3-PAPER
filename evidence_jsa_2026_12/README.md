# Minh chứng — Project CLOUD-3 (Bản chốt nộp *Journal of Systems Architecture*, v3 / Tier-1)

- **Repository công khai:** `https://github.com/NAMKHANH145/CLOUD3-PAPER`
- **Nhánh gốc (đóng băng đối chiếu gói cũ):** `main` @ `1459c3e` (`2026-12-23T18:01:43+07:00`) — giữ nguyên tuyệt đối, không chỉnh sửa.
- **Nhánh sửa đổi (gói minh chứng này):** `jsa-major-revision` @ `3fb2c0f` (đã đẩy lên `origin/jsa-major-revision`, giữ nguyên nhánh `main` @ `1459c3e` sạch để chờ thầy duyệt).
- **Mốc thời gian chạy thực nghiệm (giữ nguyên toàn bộ log cũ, không ghi đè):**
  - *Legacy Group A/B:* trước `2026-12-23` (`A3_legacy_groupAB/`).
  - *Phase 2 Batsim (`SIM-1..6`):* `2026-12-24` (`B1_batsim/`).
  - *Phase 3 HIL (`HIL-1..7`, 264 run) + `HIL-8` (42 run):* `2026-12-24..26` (`A3_phase3_hil/`).
  - *Unified Clean v3 HIL (517 run) + Calibrated Batsim (`θ_Q = 0.05`, Tier-1):* `2026-12-28..31` (`A3_v3_hil_517runs/` và `B1_batsim/sim_v3/`).
  - *Follow-up Attribution & Storage Factorial (92 run, Việc 5–7 review-Jan1):* `2027-01-01` (`A3_v3b_hil_92runs/`, `gap = 0` trên `92/92` lượt).
- **Bảo mật & Tình trạng công bố (E3):** Đã ẩn danh IP phòng thí nghiệm (`<HOMESERVER_IP>`, `<JETSON_IP>`), không chứa mật khẩu/khóa TLS/token. Bài báo và mọi phần nội dung liên quan **chưa từng nộp tại bất kỳ hội nghị/tạp chí nào và chưa từng đăng lên arXiv**.

---

## Nhóm A — A1 đến A6

- **A1–A2 — Mã nguồn & bảng ánh xạ commit:** Toàn bộ mã nguồn Go (`CLOUD-3-GATEWAY/`), engine Python/Batsim (`validation/batsim/`), script HIL/phân tích (`scripts/jsa_hil/`), và bài báo (`paper/`). Ánh xạ chi tiết cho `Tables 1–8`, `Tables A-I–A-XVII`, `Figs. 1–6`, `Algs. 1–4`, `CLOUD-3-CPU.pdf` (16 tr., đã gộp sửa đổi Việc 1–7 của review-Jan1), và `APPENDIX.pdf` (7 tr., gồm Appendix I với Tables A-XVI–A-XVII và nguyên nhân gốc Q6) nằm tại `A2_commit_map.csv`.
- **A3 — Log thô (v3 mới nhất + lưu trữ nguyên bản Phase 3 & Legacy):**
  - **`A3_v3_hil_517runs/` (517 CSV + log `.log` + `MASTER_NUMBERS.json`):** Toàn bộ 13 bộ thực nghiệm chính thức trên binary v3 thống nhất (`gatewayingest-jsa-v3-arm64`, microSD thật + `-q-db-path`):
    - `hil1_n10` (170), `hil_qshift_n8` (32), `hil_noncache_n8` (32, 307 MHz DVFS), `hil8b_n8` (40), `hil5_netem_n8` (32), `hil2b_n8` (40), `hil4_dead_n8` (32), `hil3a_ed25519_n8` (24), `hil3b_ecdsa_n8` (24), `hil7_c2_n12` (36, 2 nhân), `storage_iso_n3` (6, SD vs. tmpfs), `outage_drain_20m` (1, 1.200 s), `hil6_esp32_n8` (48, 3 bo ESP32 thật).
    - **469/469 lượt tất định đạt `FINAL_LOCKED_AUDIT gap = 0` tuyệt đối**; **48/48 lượt `HIL-6` live** đạt `t_drops = 0`, `e1_crt = e2_crt`, với độ lệch khử trùng lặp Wi-Fi QoS-1 (`INSERT OR IGNORE`) `7 / 37.5 / 85` dòng (trung vị `0.50%`).
    - Căn chỉnh pha đối xứng `E1/E2` đúng **2.00 chu kỳ nguyên 120 s** trên cửa sổ hậu-warmup `[60, 300) s`.
  - **`A3_v3b_hil_92runs/` (92 CSV + `jsa_jan1_v567.log` + `hil_jan1_v567_summary.json`):** Chiến dịch bổ sung Việc 5–7 (`v5_hil1_gas_n8` 24, `v5_qshift_gas_n8` 24, `v6_easym_n8` 24, `v7_storage_2x2_n5` 20); **92/92 lượt đạt `gap = 0`, `t_drops = 0`, `cpu_khz = 1,479,000`**.
  - **`A3_phase3_hil/` (lưu trữ):** 264 CSV Phase 3 + 42 CSV `HIL-8` (để đối chiếu minh bạch lịch sử sửa lỗi SQLite `86a39a2`).
  - **`A3_legacy_groupAB/` (lưu trữ):** `A3_groupA/` (`n=12`), `A3_groupA_initial_B7/` (B7 lỗi cũ), `A3_groupB/` (*post-hoc*, `n=7`).
- **A4 — Kiểm toán TTL 15 s, SQLite WAL & `ledger_d2` — `A4_ttl_ledger_audit.csv`:**
  - Giữ nguyên **76 dòng** lịch sử (legacy + Phase 3 + `HIL-8`) và bổ sung **40 dòng v3** tính trực tiếp từ `A3_v3_hil_517runs/` (khớp **Table A-VI**).
  - Bản vá SQLite (`_pragma=journal_mode(WAL)`, `_pragma=busy_timeout(5000)` trên DSN cho toàn pool + kiểm tra đủ lỗi `stL`/`stR`/`trim`/`Commit`) đã được xác minh sống trên **469/469** lượt tất định v3 (`gap = 0` tuyệt đối).
  - `wal_bytes` chạm ngưỡng `wal_autocheckpoint = 1000` (`~4.2–4.7 MB`) rồi đi ngang (`Outage-Drainage` max `4.68 MB`).
- **A5 — Giao thức khóa trước — `A5_preanalysis/`:** Đủ 6 tài liệu gốc (`CALIBRATION.md`, `SETUP.md`, `CANONICAL-TESTS.md`, `EVIDENCE.md`, `PROTOCOL_SIM.md`, `jsa_hil_protocol.md`).
- **A6 — Danh sách lượt chạy bị loại — `A3_phase3_hil/voided_runs.csv`:** Toàn bộ đều bị loại *trước phân tích* do lỗi hạ tầng/cấu hình; **trong v3 (517/517 run hoàn chỉnh): 0 lượt bị loại sau phân tích**.

---

## Nhóm B — Mô phỏng và mô hình

- **B1 — Batsim/SimGrid v3 đã hiệu chỉnh (`B1_batsim/sim_v3/`, `BATSIM_CALIB_Q=1`, `θ_Q = 0.05`):**
  - Đồng bộ 100% siêu tham số với Jetson v3 (`REL_MIN=0.01`, `band [0.65, 0.75]`, `AIMD c_min=2, +2/ep`, `SLA θ_Q=0.05, k_up=6, m_up^min=1.25, β_down=0.97, M_max=12`).
  - `th05_sim1_n30.json` (**Table 6**): Kendall `τ = 0.809` trên đủ 17 nhánh so với `HIL-1`; ESLA thắng **13 external baselines and pure EFF** (`m = 14`, `p_Holm = 0.0002*`).
  - `th05_sim4_30cell_n10.json` + `th05_sim4_gas_30cell_n10.json` (**Fig. 4, Table A-V(b)**): ESLA đạt **30/30 ô ≤ 5% SLA** (`max Q_rej = 1.21%`, mean `0.8581`).
  - `th05_attribution_n10.json` (**Table A-V(a,c)**): `SIM-QShift` (`GAS` giữ SLA ≤ 5%, `Gated-AIMD` không SLA vỡ 13.42%/6.34%) và `SIM-EAsym 4:1` (ESLA thắng `GAS` `+3.87%` đến `+7.32%` trên 10/10 seeds).
  - `th05_cdpp_extra_n10.json` (**Table A-IV(b)**): gồm cả **`V=1.0 (AIMD, SLA)`** = **`0.8261 ± 0.0009, Q_rej = 1.16%`** (vẫn thua nhẹ ESLA `0.8278 / 0.53%`).
  - `th05_sim7_n5.json` (**Table A-IV(a)**): gồm quét **`m_up^min ∈ {1.10, 1.25, 1.50}`** (`.8280 / .8285 / .8285`, `Q_rej = 0.52% / 0.51% / 0.47%`) và lưu ý sụt `-3.9%` tại `[0.60, 0.70]` (`0.65P`).
  - Kèm script tái lập trong `B1_batsim/sim_v3/scripts/`: `run_stage3_batsim_th05.py`, `run_final_batsim_extras.py`, `run_tier1_batsim.py`, `build_master_v3.py`, `audit_paper_numbers.py` (**`143/143 PASSED, 0 MISMATCHES`** sau khi gộp đầy đủ Việc 1–7 của review-Jan1).
  - Các file Phase 2 lưu trữ (`SIM-2`, `SIM-3`, `SIM-6`) giữ nguyên tại `B1_batsim/`.
- **B2 — Hiệu chuẩn mô hình fluid — `B2_fluid_calib/`:** `SIM-1` tĩnh `X̃* = 0.8020` (`d_T=0.03P, d_Q=0.40P, d_E1=d_E2=0.375P`), cận trên FIFO-pipelined `X̃_pipe = 0.8395`.
- **B3 — Single-sink Go `schedsim` (**Table A-I**) — `B3_schedsim_tableV/`:** Giữ nguyên dữ liệu và định nghĩa nguồn tải ảo `1,200–3,200`.

---

## Nhóm C — Testbed và dữ liệu thực tế

- **C1–C2:** `C1_testbed_photo.jpg` (Jetson Nano + 3 bo ESP32). Phiên bản: Kernel `4.9.337-tegra`, L4T `R32.7.6`, Go `1.27.4` (cross-compile `arm64`), Mosquitto `1.4.15` (LAN) / `2.1.4` (WAN), PG `16.16` / TSDB `2.32.1`, ESP-IDF `6.1.1`, Batsim `4.2.1` / SimGrid `3.35`.
- **C3:** `C3_esp32_traces/` — 11/11 trace gốc từ `esp32s3-01` (Hà Nội, `26/11/2026`).
- **C4:** `HIL-1..5, 7, 8b, QShift, NonCache, Outage-Drain., Storage-Iso.` dùng `lg-x86` tất định qua **isolated TLS `:8884`** (khớp Fig. 1 & Table 4); **`HIL-6` dùng 3 bo ESP32 vật lý phát trực tiếp qua LAN `:1886`**.
- **C5 — Telemetry & timing phần cứng:** `C5_tegrastats/` lưu đủ 306 file `tegrastats-*.log` Phase 3/`HIL-8` + **`v3_hw_telemetry_summary.csv`** (517 v3 runs, `249,136` steady-state epochs: `dt_mean=501.9 ms`, `p50=499.9 ms`, `p95=515.3 ms`, `p99=584.9 ms`, `>1s=0.20%`, `temp_max=36.0 °C`, `t_drops=0`, khớp **Table A-XII**).

---

## Nhóm D — Trả lời cài đặt kèm `file:line`

1. **D1 (prior khi `E_k=0`):** Đã vá — chỉ dùng prior khi `W_dot <= eps_work`, còn khi `W_dot > eps_work` và `E_dot == 0` trả `r_k = 0 -> rel_min = 0.01` (`validation/batsim/d2_engine.py`, `CLOUD-3-GATEWAY/src/internal/schedsim/policy.go`).
2. **D2 (`inflight` khi NACK/timeout):** Giảm đúng qua `delete(inflight[...], id)` (`d2.go:823, 1137, 1816`). Cửa sổ credit multi-sink `-inflight-max 0` (`κ = ∞`), `c_{E,0} = 2.0 ms` (`d2.go:651`).
3. **D3 (AIMD & SLA guard):** `d2.go`, `validation/batsim/sched.py:508–560`, `alloc.go:254–350`. Hai sàn tùy chọn của runtime phần cứng (tắt trong Batsim): (a) urgency floor `f_T^urg = W_T^urg / T_epoch` cho batch ingest tồn `>= T_epoch`; (b) starvation floor `>= 0.02 P` sau `5` epoch không được phục vụ (reset cho sink rỗng, trip breaker, hoặc AIMD-throttled `c_j^cap < c_max`).
4. **D4 (Backoff & SQLite):** `B9 (ExpBackoff)` riêng cho `SIM-2`; các chính sách khác retry theo epoch kế tiếp (~500 ms). Đã sửa dứt điểm lỗi mất dòng SQLite tại `86a39a2` và xác nhận `gap = 0` trên `469/469` lượt tất định v3.

---

## Nhóm E — Bản thảo & tài liệu tham khảo

- **E1 — `E1_latex/` (khớp bit với `paper/`):**
  - `CLOUD-3-CPU.{tex,pdf}`: **16 trang** (`cas-dc` Elsevier JSA, `675K`, `0` lỗi, `0` `[?]`, `0` `??`), **Tables 1–8**, **Figs. 1–6** (`Figure 6` đặt `[!t]` `0.78\columnwidth`), **Algs. 1–4** (hiển thị đủ `c_{E,0}=2.0 ms`, `κ=∞`, `m_up^min=1.25`), đủ 3 mục *CRediT*, *Declaration of competing interest*, *Data availability*; đã gộp sửa đổi Việc 1–7 từ `paper/review-Jan1/`.
  - `APPENDIX.{tex,pdf}`: **7 trang** (`312K`, `0` lỗi, `0` `??`), gồm `Tables A-I–A-XVII` (bao gồm Appendix I báo cáo đầy đủ 92 lượt Việc 5–7 và nguyên nhân gốc Q6 `-rel-min 0.01`).
  - `ccloud3.bib`, `compile.sh`, `figures/*.pdf`.
- **E2 — `E2_bib_doi_audit.csv`:** Khớp **1:1 đúng 40 tài liệu `[1]..[40]`** trong `CLOUD-3-CPU.bbl` (**21/40 = 52.5%** từ `2024–2026`, **25/40 = 62.5%** từ `2022–2026`).
- **E3 — Tình trạng công bố:** Chưa nộp ở bất kỳ hội nghị/tạp chí nào, chưa đăng arXiv.

---

## Nhóm F — Tiến độ các yêu cầu thực nghiệm bổ sung (ĐÃ HOÀN TẤT 100%)

| Mục | Yêu cầu | Trạng thái | Kết quả / đường dẫn v3 mới nhất |
| :--- | :--- | :--- | :--- |
| **F1** | Vá D1, bias-correct EWMA, `B9`, `B10`, `DPP`, `C-DPP (AIMD, SLA)`, 1-ULP | **XONG** | `B1_batsim/sim_v3/` (`SIM-1` 30 seeds, `SIM-4` 30 cells, `SIM-7` incl. `m_up^min`) |
| **F2** | HIL mở rộng `q ≠ 0.40`, tải nhẹ & shifted load | **XONG** | `hil8b_n8`, `hil2b_n8`, `hil_qshift_n8` (`A3_v3_hil_517runs/`) |
| **F3** | Chữ ký nhẹ `Ed25519`/`ECDSA-P256` & `non-cacheable 307 MHz` | **XONG** | `hil3a_ed25519_n8`, `hil3b_ecdsa_n8`, `hil_noncache_n8` |
| **F4** | End-to-end **3 bo ESP32 thật** + 2 sink | **XONG** | `hil6_esp32_n8` (48 lượt, `ESLA` thắng `B1`/`EFF` tại `p_Holm=0.0391*`) |
| **F5** | `tc netem`, `dead sink`, `2 nhân TOST`, `Outage-Drainage`, `Storage-Iso.` | **XONG** | `hil5_netem_n8`, `hil4_dead_n8`, `hil7_c2_n12`, `outage_drain_20m`, `storage_iso_n3` |
| **F6** | Kiểm toán phần cứng `gap = 0` trên binary v3 sạch | **XONG** | `469/469` tất định `gap = 0`, `48/48` `HIL-6` `t_drops = 0`, `112/112` audit PASS |
