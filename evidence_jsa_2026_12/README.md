# Minh chứng - Project CLOUD-3 (Bản sửa đổi lớn JSA / IEEE IoT-J)

- **Repository công khai:** `https://github.com/NAMKHANH145/CLOUD3-PAPER`.
- **Nhánh gốc (đóng băng đối chiếu gói cũ):** `main` @ `1459c3e` (`2026-12-23T18:01:43+07:00`) — giữ nguyên tuyệt đối, không chỉnh sửa.
- **Nhánh sửa đổi (gói minh chứng này):** `jsa-major-revision` (mã nguồn Phase 3 tại commit `ead0cb7`, dữ liệu tổng hợp Phase 3 tại `9f91288`, bản vá SQLite `d2.go` tại `86a39a2`, và dữ liệu `HIL-8` / bản thảo cuối tại `96cf499` — chưa `git push`).
- **Mốc thời gian chạy thực nghiệm:** Phase 2 Batsim (`SIM-1..6`): `2026-12-24`; Phase 3 HIL phần cứng (`HIL-1..7`, 264 run): `2026-12-24..25`; `HIL-8` phần cứng (42 run trên binary đã vá SQLite): `2026-12-25..26`.
- **Bảo mật & Tình trạng công bố (E3):** Đã quét 0 mật khẩu / khóa TLS / token; toàn bộ IP phòng thí nghiệm và đường dẫn cục bộ trong tài liệu giao thức đã được ẩn danh (`<HOMESERVER_IP>`, `<JETSON_IP>`). Bài báo và mọi phần nội dung liên quan **chưa từng nộp tại bất kỳ hội nghị/tạp chí nào và chưa từng đăng lên arXiv**.

---

## Nhóm A - A1 đến A6

- **A1–A2 - Mã nguồn và đối chiếu commit:** Toàn bộ mã nguồn Go (`CLOUD-3-GATEWAY/`), engine Python/Batsim (`validation/batsim/`), script HIL Phase 3 (`scripts/jsa_hil/`, gồm cả `run_hil8_b8_sweep.sh`), và bài báo IEEE (`paper/`) nằm trên nhánh `jsa-major-revision`. Bảng ánh xạ chi tiết từng bảng (`Table I–VII`, `Table A-I–A-VIII`), hình (`Fig. 1–5`), thuật toán (`Alg. 1–4`), phụ lục IEEE IoT-J (`APPENDIX.pdf`), và `HIL-8` nằm tại `A2_commit_map.csv`.
- **A3 - Log Phase 3 (`HIL-1..HIL-7`) và Legacy (`Group A/B`, `initial B7`):**
  - `A3_phase3_hil/`: đủ **264/264 CSV Phase 3** (`2026-12-24..25`: `hil1_core:72`, `hil2_envelope:72`, `hil3_crypto:36`, `hil4_dead_sink:18`, `hil5_netem:24`, `hil6_esp32:18`, `hil7_c2_tost:24`) **+ 42/42 CSV `HIL-8`** (`2026-12-25..26`: `hil8_b8_sweep/{080P_q40:24, 080P_q90:18}` = **306 CSV phần cứng**), **288 file `lg-*.log`**, và `MASTER_NUMBERS.json`. **Lịch chuyển pha `E1/E2` tường minh:** chu kỳ `120 s` (`phase_map=gw-test-s1:0,gw-test-s2:60`), `E1` suy giảm trên `[0, 60) mod 120` s và `E2` suy giảm trên `[60, 120) mod 120` s; cửa sổ đo hậu-warmup `[60 s, 300 s]` căn chỉnh đúng **2.00 chu kỳ nguyên 120 s** nên khôi phục hoàn toàn tính đối xứng `E1/E2` (HIL-1 EFF: `s_E1 = 0.597`, `s_E2 = 0.592`; B6: `0.512 / 0.513`).
  - `A3_legacy_groupAB/`: lưu nguyên trạng `A3_groupA/` (`n=12`, 8 arm, `~293–294 s = 2.45` chu kỳ gây lệch `s_E1 = 0.548 < s_E2 = 0.671`), `A3_groupA_initial_B7/` (B7 lỗi `X̃ = 0.6940`, `max_wq_err = 0.9835`), và `A3_groupB/` (*post-hoc*, `n=7`, 3 arm, giữ nguyên 2 file phụ `d2-pha2-3arm-c1.jsonl` và `school-wan-rep8-12.bak.jsonl` để minh bạch).
- **A4 - Kiểm toán TTL 15 s, SQLite WAL & LỖI MẤT DÒNG `ledger_d2` Ở BẢN BINARY PHASE 3 — `A4_ttl_ledger_audit.csv` (76 dòng):**
  - **Cấu trúc file 76 dòng:** 22 dòng legacy (Group A + Group B, `sqlite_rem` không ghi trong CSV cũ) + 18 dòng HIL-1 (đủ 9 arm × 2 sink) + 18 dòng HIL-2..7 EFF (9 kịch bản × 2 sink) + 3 dòng tổng hợp 264 CSV Phase 3 + **15 dòng `HIL-8`** (7 arm × 2 sink + 1 dòng tổng hợp 42 CSV `HIL-8`, toàn bộ `ledger_gap = 0.0 (0.00%)`).
  - **Phát hiện kiểm toán quan trọng (đã công bố trung thực trong bài báo Mục III-B, V-D, V-G & Bảng A-IV):** Ở bản binary Go Phase 3 (`ead0cb7`, `d2.go:365,370-374,865`), `PRAGMA busy_timeout=5000` chỉ áp dụng cho **1 kết nối** trong pool `SetMaxOpenConns(4)`, và lệnh `_, _ = stL.Exec(...)` **bỏ qua lỗi `SQLITE_BUSY`** nhưng vẫn tăng `eCreated[s]++`, `committedSamples`, và trả `s_T = 1.000` với `t_drops = 0`. Các dòng đó vẫn vào hàng đợi RAM (`pending[s]`) để gửi lại, **nhưng bị thiếu khỏi bảng bền vững `ledger_d2` trên đĩa**: trung bình `4.51%` (`321.9` dòng, max `528`) ở HIL-1 (`3.37%–6.52%` theo arm), `2.44%–6.52%` trên toàn bộ 264 CSV Phase 3 (`yield-r1.csv`: tổng delta đúng `296` dòng). **Đã vá dứt điểm tại `86a39a2`** (`d2.go:369,376,888,946`: truyền `_pragma=journal_mode(WAL)&_pragma=synchronous(...)&_pragma=busy_timeout(5000)&_pragma=wal_autocheckpoint(1000)` trên DSN cho mọi kết nối, kiểm tra đủ lỗi `stL`/`stR`/`trim`/`Commit`, rollback và đẩy lại `flush` vào đầu `lbuf` khi lỗi). **Xác minh phần cứng sống trên Jetson Nano:** cả lượt smoke test 45 s (`crt=512/512`, `ack=49/510`, `n_WAL=465`) lẫn **toàn bộ 42/42 run 300 s của `HIL-8`** (`crt=3,551–3,575`, `t_drops=0`, `1,479 MHz`, `<= 34.5 °C`) đều ghi nhận **`LEDGER_GAP = 0` tuyệt đối**. Toàn bộ 264 CSV Phase 3 lịch sử được **giữ nguyên bản** để minh bạch; nhãn `HIL2a`/`HIL2b` trong `A4_ttl_ledger_audit.csv` đã được chuẩn hóa khớp 100% với `Table VII` và `Table A-IV`.
  - **Làm rõ `wal_bytes`:** Tệp `-wal` chạm ngưỡng `wal_autocheckpoint=1000` (`4.2–4.7 MB`) ngay trong warm-up rồi đi ngang (`0.0–0.9 KiB/s` hậu-warmup; `yield-r1.csv` giữ phẳng `4,437,272 B` từ `t = 60.0 s` đến `300.1 s`), không phải tăng liên tục `14.5 KB/s`. Payload chưa ACK ở 40% (12 batch/s × 2 sink × 3,848 B) tích tụ ở tốc độ `~36.9 KB/s ≈ 133.0 MB/h` (`126.8 MiB/h`).
  - Trong `HIL-1 EFF`, tổng hết hạn TTL 15 s trên `[0, 300] s` là `1,391.8 / 1,002.5` (`39.0% / 28.1%`, unacked `41.18%`, `sqlite_rem = 2,651.0`, gap `290.9` / `4.07%`). `E1` cao hơn `E2` vì `[0, 60) s` warm-up làm suy giảm `E1` (3 pha xấu vs. 2 pha xấu).
- **A5 - Giao thức khóa trước — `A5_preanalysis/`:** Gồm 4 file legacy (`CALIBRATION.md`, `CANONICAL-TESTS.md`, `EVIDENCE.md`, `SETUP.md`), `PROTOCOL_SIM.md` (Phase 2), và `jsa_hil_protocol.md` (đã ẩn danh IP/đường dẫn lab). Group A commit `15f3f13`, Group B commit `68f92c7` (post-hoc sau khi vá B7). Dấu thời gian commit khóa giao thức gốc trong git (đồng bộ vào `A5_preanalysis/` tại `86a39a2`, `2026-12-25 22:14:25 +0700`):

  | Tệp trong `A5_preanalysis/` | Đường dẫn nguồn gốc | Commit khóa đầu tiên | Commit cập nhật cuối |
  | :--- | :--- | :--- | :--- |
  | `CALIBRATION.md` | `validation/hil/CALIBRATION.md` | `b36f58a` (`2026-12-07 01:26:25 +0700`) | `57b3ee1` (`2026-12-09 14:27:50 +0700`) |
  | `SETUP.md` | `validation/hil/SETUP.md` | `321b3fb` (`2026-12-09 17:42:01 +0700`) | `5381f0a` (`2026-12-10 10:51:04 +0700`) |
  | `CANONICAL-TESTS.md` | `docs/CANONICAL-TESTS.md` | `bba649e` (`2026-12-10 02:47:49 +0700`) | `6cda94e` (`2026-12-12 01:27:30 +0700`) |
  | `EVIDENCE.md` | `docs/PATH-B/EVIDENCE.md` | `1144e78` (`2026-12-10 10:49:11 +0700`) | `ff44e5a` (`2026-12-11 23:15:54 +0700`) |
  | `PROTOCOL_SIM.md` | `results_jsa_2026_12/sim/PROTOCOL_SIM.md` | `0eefe09` (`2026-12-24 03:03:36 +0700`) | `0eefe09` (`2026-12-24 03:03:36 +0700`) |
  | `jsa_hil_protocol.md` | `protocols/jsa_hil_protocol.md` | `0eefe09` (`2026-12-24 03:03:36 +0700`) | `ead0cb7` (`2026-12-24 04:11:50 +0700`) |

- **A6 - Danh sách lượt chạy bị loại — `A3_phase3_hil/voided_runs.csv`:** Toàn bộ đều bị loại **trước phân tích** do lỗi hạ tầng/cấu hình: `23` run sơ bộ + `1` pilot block legacy (**lưu ý:** log thô của `23` run sơ bộ legacy không được lưu giữ); `3` run + `1` aborted ở HIL-6 lần 1 (thiếu đăng ký sensor/twin dưới `gw-test-s1`/`s2`, `e1_ack=e2_ack=0`); `2` replicate HIL-1 (`b2_qhat-r7`, `aimd_rate-r8`) + `1` aborted HIL-2 (`080P_q70-r5`) do đầy đĩa `/` trên HomeServer từ các chunk TimescaleDB chưa nén (đã dọn 79 GB và chạy lại sạch). **0 run hợp lệ bị loại sau phân tích.**

---

## Nhóm B - Mô phỏng và mô hình

- **B1 - Batsim/SimGrid Phase 2 & Legacy — `B1_batsim/`:** Lưu toàn bộ log legacy và kết quả Phase 2 (`sim1_30seed.json`, `sim1_30seed_perseed.json`, `sim2_dead_from_start.json`, `sim3_b8_sweep.json`, `sim4_envelope_30cell.json`, `sim5_weight_sensitivity.json`, `sim6_prop1_verify.json`, `qrateslow_invariance_check.json`, `run_phase2_sim.py`, `plot_envelope_heatmap.py`).
  - **SIM-1 (30 seed, `0.80P, q=0.40`):** `B8-rate 0.8218`, `B8 orig. 0.8147`, `EFF 0.8118`, `B10 0.8111` (EFF thắng `26/30`, `+0.08%`, `p_Holm = 0.0012`), thắng `30/30` với 9 baseline còn lại. Bản vá `qRateSlow` chỉ làm lệch tối đa `0.000145 <= 0.0005`.
  - **SIM-2 (sink chết từ `t=0`):** Bản vá D1 nâng EFF từ `0.2628` (`Qrej = 99.45%`) lên `0.7499` (bằng B10 `0.7499`, ngang B8 `0.7500`).
  - **SIM-3 (8 cấu hình AIMD × 11 ô, 880 run, chỉ Batsim):** `B8-rate (+2/ep)` đạt `0.7956` vs. `0.7936` gốc; `c_min=4` tụt xuống `0.7607` do pinning.
  - **SIM-4 (30 ô, 10 seed/ô):** Fluid MAE vs. B2 = `1.12 pp` (`1.75 pp` trên 19 ô khác 0), **dự đoán cao hơn** Batsim trên `15/15` ô bão hòa `q<1` (`1.92×–2.17×` ở `1.05P`) và **thấp hơn** ở `0.65P` (`0.02–0.06% vs. 1.20–2.35%`). Ở `(0.80P, q=0.40)` vs. B1: fluid `+6.39%` vs. Batsim `+47.20%` (sụp `s_Q→0.003`). AIMD (B8 gốc) thắng EFF ở **`13/15` ô mất gói (`13/18` tổng) vùng `0.80P–1.05P`** (`-0.16%` đến `-4.05%`).
  - **SIM-6 (LP knapsack thực):** `min(X_EFF / X*) = 0.9499`, `min(X_wf / X*) = 0.9341 >= 2/(1+√4) = 0.6667`, Prop. 1(c) đúng trên `8/30` ô bão hòa (`wf/X* = 1.0000`).
- **B2 - Hiệu chuẩn mô hình fluid — `B2_fluid_calib/`:** Lưu log legacy + `recompute_sim6.py` + `fluid_bounds_summary.json`: `SIM-1` fluid tĩnh `0.8020`, cận trên FIFO-pipelined `0.8395` (giải thích EFF/B8/B8r vượt `0.8020` do *backlog carry-over*), `HIL-1` prior `0.8077`, đo thực Group A `0.8158`, `HIL-1` yield-measured `0.8214`, all-72-run `0.8226`.
- **B3 - Python / Go `schedsim` Table V & định nghĩa node — `B3_schedsim_tableV/`:** Lưu log `batsim-matrix.jsonl`, `seeds-matrix.jsonl`, `windowed-seeds.jsonl` cùng `measurements/`. Trong dải `1,200–3,200 nodes`, mỗi "node" là **nguồn sinh tải ảo** tham số hóa từ phân bố inter-arrival/kích thước gói đo trên `esp32s3-01` dồn vào 1 gateway.

---

## Nhóm C - Testbed và dữ liệu thực tế

- **C1 - Ảnh & sơ đồ kết nối (đã ẩn danh):** `C1_testbed_photo.jpg` chụp đủ Jetson Nano + 3 bo ESP32 (ESP32-CAM, ESP32 DevKit, ESP32-S3 SuperMini).

```text
[3 ESP32 thật: cam-01 / d-01 / s3-01]          (HIL-6 live)
   └─ Wi-Fi LAN TCP :1886 ──► [Jetson Nano: Mosquitto 1.4.15
                                 + gatewayingest (Go, taskset -c 0 / -c 2,3 cho C=2)
                                 + SQLite WAL ledger_d2]
[lg-x86 load generator]                        (HIL-1..5, 7 & legacy Group A/B)
   └─ TLS :8883 ────────────►    ▲
                                 │  WAN / Tailscale MQTT TLS :18883 (ack/nack / tc netem)
                                 ▼
              [HomeServer <HOMESERVER_IP>: MQTT :18883 / HTTP :18081
               + PostgreSQL 16.16 / TimescaleDB 2.32.1]
```

- **C2 - Phiên bản phần cứng / phần mềm:**

| Thành phần | Phiên bản / cấu hình thực tế |
| :--- | :--- |
| Jetson Nano | Kernel `4.9.337-tegra`, L4T `R32.7.6` (`t210ref`, `aarch64`), `tegrastats`, xung khóa cứng `1,479 MHz` |
| Ghim nhân CPU | `taskset -c 0` cho `C_cpu=1` (`P=0.90`); `taskset -c 2,3` cho HIL-7 `C_cpu=2` (`P=1.90`) |
| Go | `CLOUD-3-GATEWAY/src/go.mod`: `go 1.27.2`; `backend/src/go.mod`: `go 1.27.3`; SDK build: `go1.27.4 linux/amd64` (cross-compile `arm64` cho Jetson) |
| Mosquitto Jetson / HomeServer | `1.4.15` (Jetson LAN `:1886` / TLS `:8883`); `2.1.4` (HomeServer container `:18883`) |
| Firmware ESP32 | ESP-IDF `6.1.1` (`esp32cam-01`, `esp32d-01`, `esp32s3-01`) |
| HomeServer DB | Fedora 44 (`7.2.9-200.fc44.x86_64`, i5-9400F, 7.7 GiB RAM); PostgreSQL `16.16`, TimescaleDB `2.32.1` |
| Mô phỏng | Batsim `4.2.1` / SimGrid `3.35`, Go `schedsim`, Python discrete-event |

- **C3 - Trace ESP32 gốc — `C3_esp32_traces/`:** Giữ nguyên bản 11/11 trace gốc (`10,426` dòng) từ duy nhất 1 bo `esp32s3-01` (MAC `9c:13:9e:f2:9b:bc`) và 3 file CSV tóm tắt:
  - **Cảm biến:** Dữ liệu tổng hợp bằng bộ sinh LCG `c3_gen_samples()`, **không gắn cảm biến vật lý**.
  - **Tần số lấy mẫu & chu kỳ gửi:** `rate_hz ∈ [100, 2000]` Hz (`100–2000 Hz`), `tx_interval_ms ∈ [25, 500]` ms (`25–500 ms`), kích thước lô `beta ∈ [10, 100]` mẫu/batch (`10–100`) qua 3 corpus.
  - **Địa điểm & thời gian thu thập:** Nhà riêng (*private residence*, Hà Nội), ngày `26/11/2026`.
- **C4 - Nguồn tải:** `HIL-1..5, 7` và legacy Group A/B dùng `lg-x86` tất định qua TLS `:8883`; **`HIL-6` dùng 3 bo ESP32 vật lý phát đồng thời (`~14.13 msg/s`, 40 mẫu/batch) qua LAN `:1886`**.
- **C5 - `tegrastats` & toàn vẹn phần cứng — `C5_tegrastats/`:** Đủ **306/306 file `tegrastats-*.log` gốc** (264 Phase 3 + 42 `HIL-8`) kèm bảng tổng hợp `tegrastats_summary.csv`. Toàn bộ 306 run: `t_drops = 0`, `cpu_khz = 1,479,000` (0 lần giảm xung), `temp_c ∈ [30.0, 35.5] °C` (`<= 34.5 °C` trên toàn bộ `HIL-8`), công suất `POM_5V_IN` trung bình Phase 3 `2,515.9 mW` (`2.516 W`).

---

## Nhóm D - Trả lời 4 câu hỏi cài đặt (kèm `file:line` xác minh tại `96cf499`)

1. **D1 - Lỗi khởi động `E_k == 0` giữ prior `π_k`:** **Đã vá** ở `CLOUD-3-GATEWAY/src/internal/schedsim/policy.go:1272-1274,1322-1328` (gồm nhánh prior `1322-1324` và kiểm tra `in.Work[k] > 1e-12` ở `1272-1274,1326-1328`) và `validation/batsim/d2_engine.py:29-30` (nhánh `jsa-major-revision`): chỉ rơi về prior khi `W_dot <= eps_work`, còn khi `work > eps_work` và `earned == 0` thì `y = 0 -> w_min` (Algorithm 1). **Lưu ý `HIL-4`:** trong `d2.go:628,665,797`, `offered[k]` được nhân với `prior[k]`, khiến nhánh cũ `yield_old` vô tình kẹp về `w_min` trên phần cứng thật; do đó **`SIM-2` (`0.2628 → 0.7499`) là bằng chứng hồi quy chính cho D1**.
2. **D2 - `inflight` khi NACK/timeout:** Giảm đúng (`delete(inflight[...], id)`) trong `CLOUD-3-GATEWAY/src/cmd/gatewayingest/d2.go:717,961,1373` (khi nhận ACK/NACK ở dòng `717`, khi timeout reap ở dòng `961`, và khi lỗi publish ở dòng `1373`) và đã bổ sung vào pseudocode `Algorithm 4`.
3. **D3 - B8 AIMD & tham số hóa:** Cài đặt tại `CLOUD-3-GATEWAY/src/cmd/gatewayingest/d2.go:1028-1052` và `validation/batsim/sched.py:534-560` (cụ thể vòng cập nhật AIMD ở `545-560`): `aimdCap[s]` giảm một nửa (min `c_min`, mặc định `1`) khi đạt ngưỡng NACK (`any-1` hoặc `θ_NACK`) và tăng `+1` (`B8 orig.`) hoặc `+2` (`B8-rate`) mỗi epoch ACK sạch; đã quét đầy đủ cả trên Batsim (`SIM-3`, 880 run) lẫn phần cứng Jetson Nano (**`HIL-8`, 42/42 run hoàn tất**, `Table A-V(c)`): nâng `c_min` từ `1` lên `4` ở `q=0.40` thu hồi nửa khoảng cách $\tilde X$ của AIMD (`0.7945` vs. `0.7862–0.7877`, EFF hơn `+1.23%` vs. `+2.10%–2.30%`) đồng thời tăng lãng phí gấp đôi (`~0.24` vs. `0.11–0.12`), còn ngưỡng tỷ lệ `θ_NACK = 0.15` ở `q=0.90` triệt tiêu false-throttling (`+1.43%`, `4/4` block sạch) và vượt EFF (`0.8676` vs. `0.8570` trên 4 block sạch; `0.8384` vs. `0.7770` trên cả 6 block có đột biến timeout WAN ở block 3–4).
4. **D4 - Backoff & lỗi SQLite `ledger_d2`:** `retryBackoffDur` (`CLOUD-3-GATEWAY/src/cmd/gatewayingest/d2.go:543-555`) được gắn cho baseline `B9 (ExpBackoff)` tại nhánh NACK (`d2.go:731-733`), nhánh timeout (`d2.go:970-972`), và bộ lọc lịch gửi (`d2.go:1013-1017`) trên cả SIM-1 và HIL-1. **Đối với mọi chính sách không phải `B9`:** gói NACK/timeout được đưa lại ngay vào `pending[s]` không kèm exponential backoff, nên chu kỳ thử lại thực tế là **~500 ms (tức ngay epoch lập lịch kế tiếp)**. **Bổ sung mới:** Đã vá lỗi bỏ qua lỗi `stL.Exec` và `busy_timeout` chỉ áp 1 connection ở `d2.go:369,376,888,946` (`86a39a2`).

---

## Nhóm E - Bản thảo & tài liệu tham khảo

- **E1 - LaTeX, PDF & hình cuối — `E1_latex/`:** Gồm `CLOUD-3-CPU.tex/.pdf` (**11 trang**, 0 lỗi, 0 warning, 0 Overfull, Abstract 154 từ / 4 biểu thức số, Mục V cô đọng còn `187` token số / `10.8/100w`, `Table I–VII`, `Fig. 1–5`, `Alg. 1–4`), `APPENDIX.tex/.pdf` (**4 trang** chuẩn IEEE IoT-J 2 cột `\appendices`, `Appendices A–F`, `Tables A-I–A-VIII` gồm đủ 9 hàng HIL-1 riêng biệt tại `A-V(b)` và CI 2 chữ số thập phân tại `A-VI`, 0 lỗi, 0 warning, 0 Overfull, 0 Underfull 10000), `ccloud3.bib`, 5 hình PDF vector cuối, và script sinh hình (`make_figures.py`, `plot_envelope_heatmap.py`, `plot_d2_mechanism.py`, `plot_d2_figures.py`).
- **E2 - Kiểm toán 59/59 mục `.bib` — `E2_bib_doi_audit.csv`:** Đã sắp xếp lại cả `paper/ccloud3.bib` lẫn `E2_bib_doi_audit.csv` khớp **1:1 đúng thứ tự xuất hiện `[1]..[59]`** trong `CLOUD-3-CPU.bbl` / PDF. Gồm 49 mục có DOI (45 `HTTP_200_FOUND` + 4 `VERIFIED_DOI_WEB`), 1 mục `VERIFIED_WEB_USENIX` (`[10] xing2025`, đã sửa tên tác giả `Qiu, H.` → `Qiu, J.`), 8 mục `HTTP_200_URL_VERIFIED`, và 1 mục `HTTP_302_HANDLE_VERIFIED` (`[25] waldspurger1995stride` -> `https://hdl.handle.net/1721.1/149244`, chuyển hướng HTTP 302 tới MIT DSpace; `0` mục `URL_PRESENT_NOT_POLLED`, `0` mục thiếu cả DOI lẫn URL). Đã xác minh trực tuyến cả **`[11] wang2026drl`** (`10.1109/JIOT.2026.3704359`), **`[20] dongare2026`** (`10.1109/JIOT.2026.3703076`), **`[38] mei2026lyap`** (`10.1109/JIOT.2026.3702628`, IEEE IoT-J/dblp/ORCID) và sửa dấu hai chấm tiêu đề **`[44] jalali2000pf`**. Đã thay `nist80057` bằng `rfc8017` và `fips186_5`, thêm `steere1999symbiotic`, `huang2022metastable`, `kelly1998pf`, `jalali2000pf`.
- **E3 - Tình trạng công bố:** Chưa từng nộp hội nghị/tạp chí nào, chưa từng đăng arXiv.

---

## Nhóm F - Tiến độ yêu cầu thực nghiệm bổ sung (F1–F5 — ĐÃ HOÀN TẤT)

| Mục | Nội dung yêu cầu của thầy Vinh | Trạng thái | Minh chứng & kết quả chính |
| :--- | :--- | :--- | :--- |
| **F1** | Vá D1, bias-correct EWMA, `B9`, `B10`, 84 vector 1-ULP, Batsim `SIM-1..6` | **ĐÃ XONG** | `B1_batsim/` (`SIM-1..6`, `qRateSlow` invariance `<=0.00015`, 84/84 parity `<= 1 ULP (1.11e-16)`) |
| **F2** | HIL mở rộng các điểm `q ≠ 0.40` & tải nhẹ (`HIL-2`) | **ĐÃ XONG** | `A3_phase3_hil/hil2_envelope/` (72 CSV): `0.80P q=0.70/0.20` EFF thắng `+1.10%–7.31%`; `0.50P` tránh `+15.83%` false-throttle |
| **F3** | Quét chữ ký nhẹ Ed25519 / ECDSA-P256 (`HIL-3`) | **ĐÃ XONG** | `A3_phase3_hil/hil3_crypto/` (36 CSV): `1.73 / 1.83 ms/att` (vs. RSA-3072 `25.4 ms`), hòa B1, tránh `+20.8%–21.0%` AIMD |
| **F4** | End-to-end 3 bo ESP32 thật + 2 sink (`HIL-6`) | **ĐÃ XONG** | `A3_phase3_hil/hil6_esp32/` (18 CSV): `s_E1=s_E2=0.548`, thắng B1 `+8.10%`, thua B8 `-0.83%` |
| **F5** | Tiêm lỗi mạng thực `tc netem` (`HIL-5`) + `HIL-4` dead sink + `HIL-7` `C_cpu=2` | **ĐÃ XONG** | `hil5_netem/` (24 CSV, hòa trong `0.9%`), `hil4_dead_sink/` (18 CSV, thua B8 `-1.34%`), `hil7_c2_tost/` (24 CSV, TOST `[-1.47%, +1.08%]`) |
| **F6** | Quét tham số AIMD phần cứng (`HIL-8`, 42 run trên binary `HEAD` đã vá SQLite) | **HOÀN TẤT** | 42/42 CSV (`A3_phase3_hil/hil8_b8_sweep/`, `Table A-V(c)`), **`LEDGER_GAP=0` tuyệt đối trên cả 42/42 run**, `t_drops=0`, `1,479 MHz`, `<= 34.5 °C` |

---

## Phụ lục - Hướng dẫn thư mục, cột và đơn vị trong gói

| Đường dẫn | Nội dung chính | Cột / trường tiêu biểu & đơn vị |
| :--- | :--- | :--- |
| `A2_commit_map.csv` | Ánh xạ Bảng I–VII, A-I–A-VIII, Hình 1–5, Alg. 1–4, HIL-8 | `item`, `code_commit`, `data_commit`, `raw_log_path`, `command`, `status` |
| `A3_phase3_hil/` | 306 CSV (264 Phase 3 + 42 `HIL-8`) + 288 `lg-*.log` + `MASTER_NUMBERS.json` + `voided_runs.csv` | `xtilde`, `s_T..s_Q`, `f_*`, `w_*`, `e1_crt`, `e2_crt`, `e{1,2}_{att,ack,nack,to,ttl}`, `sqlite_rem`, `t_drops`, `wal_bytes` (`B`), `temp_c` (`°C`), `cpu_khz` (`kHz`) |
| `A3_legacy_groupAB/` | Log gốc Group A (`n=12`), Group B (`n=7`), initial B7 | Như `CLOUD3_Evidence_20261224/` |
| `A4_ttl_ledger_audit.csv` | Kiểm toán 76 dòng (22 legacy + 39 Phase 3 + 15 `HIL-8`) | `batches_created`, `created_source` (`EXACT_CSV`/`EST_12BPS`), `unacked_pct` (`%`), `sqlite_rem_mean`, `ledger_gap_rows`, `ledger_gap_pct` (`%`) |
| `A5_preanalysis/` | 4 file `.md` legacy + `PROTOCOL_SIM.md` + `jsa_hil_protocol.md` (đã ẩn danh) | Giao thức khóa trước |
| `B1_batsim/` | Log Batsim legacy & Phase 2 (`SIM-1..6`) + script | `X`, `s{T,E1,E2,Q}`, `omega_e`, `gain_vs_*_pct`, `fluid_vs_*_pct`, `wf_over_xstar` |
| `B2_fluid_calib/` | Hiệu chuẩn Day-1, `recompute_sim6.py`, `fluid_bounds_summary.json` | Cận `X̃*` & tỷ lệ fluid vs. Batsim |
| `B3_schedsim_tableV/` | Log Python/Go `schedsim` Bảng V + `measurements/` | JSONL / CSV gốc |
| `C1_testbed_photo.jpg` | Ảnh thật Jetson Nano + 3 bo ESP32 | JPEG |
| `C3_esp32_traces/` | 11 trace gốc `esp32s3-01` + 3 CSV tóm tắt | Nguyên bản không chỉnh sửa |
| `C5_tegrastats/` | 306 file `tegrastats-*.log` (264 Phase 3 + 42 `HIL-8`) + `tegrastats_summary.csv` | `pom_5v_in_mean_mW` (`mW`), `temp_c_{min,max}` (`°C`), `cpu_khz_{min,max}` (`kHz`) |
| `E1_latex/` | Bản cuối `CLOUD-3-CPU.{tex,pdf}` (11 tr.), `APPENDIX.{tex,pdf}` (4 tr.), `ccloud3.bib`, hình & script | LaTeX / BibTeX / PDF / Python |
| `E2_bib_doi_audit.csv` | Kiểm toán 59/59 mục `.bib` | `idx`, `key`, `type`, `year`, `doi`, `url`, `flag`, `title`, `crossref_status`, `crossref_title` |
