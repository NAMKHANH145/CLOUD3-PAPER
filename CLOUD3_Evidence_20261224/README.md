# Minh chứng - Project CLOUD-3 

- **Repository công khai:** `https://github.com/NAMKHANH145/CLOUD3-PAPER` (HTTP/2 200, quyền đọc ẩn danh hoạt động).
- **Nhánh / commit gốc được kiểm toán:** `main` @ `1459c3e` (`2026-12-23T18:01:43+07:00`). Gói này là ảnh chụp chỉ-đọc, không chỉnh sửa commit hay log gốc.
- **Bảo mật:** Đã quét toàn bộ gói minh chứng và toàn bộ lịch sử nhánh `main`: **0** file `.key/.pem/.crt/.env/.p12/.pfx/sdkconfig`, **0** private key, mật khẩu DB, Wi-Fi PSK hay token.
- **Tình trạng công bố (`E3`):** Bài báo và mọi phần nội dung liên quan **chưa từng nộp** tại bất kỳ hội nghị/tạp chí nào và **chưa từng đăng lên arXiv**.

---

## Nhóm A — Kiểm tra kết quả chính (A1–A6)

- **A1–A2 (Mã nguồn & đối chiếu commit):** Toàn bộ mã nguồn Go (`CLOUD-3-GATEWAY/`), engine Python/Batsim (`validation/batsim/`), script HIL (`validation/hil/`), và bài báo (`paper/`) có sẵn trên GitHub. Bảng ánh xạ từng bảng/hình sang commit gốc, đường dẫn log và **lệnh chạy (`command`)** nằm tại `A2_commit_map.csv`. Toàn bộ các commit dữ liệu được dẫn trong `A2_commit_map.csv` và `A5_preanalysis/` đều thuộc lịch sử nhánh **`main @ 1459c3e`**.
- **A3 (Log thô Bảng VII, lệch `E1`/`E2`, giải trình file phụ Group B, và nhánh B7 lỗi ban đầu):**
  - Log thô nằm ở `A3_groupA/` (`n=12`, 8 arm), `A3_groupB/` (`n=7`, 3 arm follow-up sau khi vá B7) và `A3_groupA_initial_B7/`.
  - Hai thư mục bổ sung trong `A3_groupA/`: **`epochs-c2/`** (thí nghiệm đối chứng 2 nhân `C_cpu=2`, `n=4`) và **`epochs-endure/`** (lượt chạy bền **45 phút**).
  - **Lịch trình & mốc đổi pha `E1`/`E2`:** Chu kỳ **120 s** (`offset 0 s` vs. `60 s`: trong `[0, 60) s mod 120`, `E1` suy giảm `q=0.40` & `E2` khỏe; trong `[60, 120) s mod 120`, `E1` khỏe & `E2` suy giảm `q=0.40`). Script HIL bỏ **120 epoch warm-up đầu phiên** (`60 s`, `D2_WARMUP_EPOCHS=120`), nên số dòng dữ liệu CSV (`571–585` dòng) **bao gồm cả 120 epoch warm-up** và lớn hơn đúng 120 so với trường `epochs` (`451–469`, chỉ tính post-warmup) trong file JSONL (vd: `yield-r1.csv` có `571` dòng dữ liệu vs. `epochs=451` trong JSONL).
  - **Nguyên nhân lệch `s_E1 ≈ 0.548 < s_E2 ≈ 0.671` ở mọi chính sách:** Thời lượng mỗi run trung bình **~293–294 s** (`571–585` epoch × `0.5 s`), tức **`2.45` chu kỳ** đảo pha `120 s` (không phải bội số nguyên). Trên `A3_groupA/epochs-c1/yield-r1.csv`, `E1` bị suy giảm **`335` epoch (~58.8%)**, còn `E2` chỉ bị suy giảm **`235` epoch (~41.2%)**.
  - **Thống kê nhánh B7 ban đầu (`equal_cb` bị lỗi, Group A `n=12`):** `X̃ = 0.6940 ± 0.0573`, `s_T = 0.9985`, `s_E1 = 0.3601`, `s_E2 = 0.4734`, `s_Q = 0.9439`, `ω_E1 = 0.232`, `ω_E2 = 0.137`, `Qrej = 5.61%`, `p99 = 10.6 ms`, **`max_wq_err = 0.9835`** (xác nhận deadlock `HALF_OPEN` / rò rỉ `starveStreak`).
  - **Giải trình minh bạch 2 file phụ trong `A3_groupB/`:**
    1. `d2-pha2-3arm-c1.jsonl` (`3` dòng, chỉ `rep=1`): Phiên sanity-check ban đầu kiểm tra nhánh **`retry_backoff` cũ** (`X̃=0.7423`, `max_wq_err=0.0844`) so với `equal_cb_fixed` (`0.7486`) và `yield` (`0.7919`). Đã **dừng chủ động sau `rep=1`** khi xác nhận `retry_backoff` per-batch cũ là strawman (giữ nguyên file để minh bạch, không gộp vào Bảng VII).
    2. `d2-pha2-3arm-aimd-c1.school-wan-rep8-12.bak.jsonl` (`13` dòng, `rep=8..12` không trọn bộ: `aimd_static` n=4, `equal_cb_fixed` n=4, `yield` n=5): Bản sao lưu các lượt chạy tiếp theo sau khi di chuyển thiết bị sang mạng trường (điều kiện WAN khác và chưa đủ cặp block). Được giữ nguyên để minh bạch; **Bảng VII Group B chỉ báo cáo đúng `n=7` block đầy đủ, đồng nhất từ `d2-pha2-3arm-aimd-c1.jsonl` (`rep=1..7`)**.
- **A4 (Kiểm toán TTL 15 s & SQLite WAL — `A4_ttl_ledger_audit.csv`):**
  - **Lưu ý dữ liệu thiếu / ước lượng:** Cột `ledger_remaining_at_end` (`sqlite_rem`) **không có trong log gốc `1459c3e` và không thể tính lại** (`NOT_LOGGED_IN_CSV`; sẽ bổ sung ở đợt chạy mới). Cột **`est_batches_created_12bps`** là **giá trị ước lượng** (`12 batch/s × mean_duration_s`) do bản cũ chưa ghi riêng bộ đếm batch tạo mới.
  - Theo `CLOUD-3-GATEWAY/src/cmd/gatewayingest/d2.go:650-651, 853-854, 863-870`, batch quá hạn **15 s** chỉ bị xóa khỏi hàng đợi retry trên **RAM (`pending[s]`)** và tăng `eTTLDrops[s]++`.
  - Lệnh `DELETE FROM ledger_d2 WHERE sink_id=? AND message_id=?` **chỉ chạy khi nhận committed ACK** (`d2.go:678`). Do đó các dòng hết hạn TTL vẫn nằm bền vững trong **SQLite WAL `ledger_d2`** (không mất dữ liệu trên đĩa).
  - Trong `Group A yield` (~3,527 batch/sink): `E1` hết hạn TTL **`1,320.2` (37.4%)**, `E2` **`995.8` (28.2%)**. `Group B aimd_static`: `E1` `1,557.1` (44.2%), `E2` `1,129.1` (32.0%). `Group B equal_cb_fixed`: `E1` `1,450.6` (41.1%), `E2` `1,176.0` (33.3%).
  - `t_drops = 0` chỉ đếm tràn FIFO khâu ingest.
- **A5 (Giao thức khóa trước — `A5_preanalysis/`):** Group A được commit tại `15f3f13` (`2026-12-22T22:25`) và Group B tại `68f92c7` (`2026-12-23T17:58`); Group B là **post-hoc follow-up paired block** sau khi phát hiện và vá 2 bug ở B7 trong Group A.


| File trong `A5_preanalysis/` | Đường dẫn trên `main`           | Commit hash | Thời điểm commit            |
| :---------------------------- | :------------------------------- | :----------- | :--------------------------- |
| `CALIBRATION.md`             | `validation/hil/CALIBRATION.md` | `57b3ee1`   | `2026-12-09 14:27:50 +0700` |
| `CANONICAL-TESTS.md`         | `docs/CANONICAL-TESTS.md`       | `6cda94e`   | `2026-12-12 01:27:30 +0700` |
| `EVIDENCE.md`                | `docs/PATH-B/EVIDENCE.md`       | `ff44e5a`   | `2026-12-11 23:15:54 +0700` |
| `SETUP.md`                   | `validation/hil/SETUP.md`       | `5381f0a`   | `2026-12-10 10:51:04 +0700` |


- **A6 (Các lần chạy bị loại):** Trong `paper/CLOUD-3-CPU.tex` ghi nhận **23 lượt sơ bộ bị loại** (`3` provisioning, `5` expired TLS, `15` unbound-deadline) và **1 pilot block multi-sink**; log thô của 23 lượt sơ bộ này **không còn lưu trong HEAD `1459c3e`**. Ngoài ra trong `A3_groupB/` có giữ lại 1 lượt sanity-check `retry_backoff` (`d2-pha2-3arm-c1.jsonl`, `rep=1`) và bản sao lưu `d2-pha2-3arm-aimd-c1.school-wan-rep8-12.bak.jsonl` (`rep=8..12` chưa đủ cặp block trên mạng trường) không gộp vào Bảng VII.

---

## Nhóm B — Mô phỏng và mô hình (B1–B3)

- **B1 (Config, seed & log từng seed Bảng VI, XI — `B1_batsim/`):** Chứa log từng seed `d2-confirm-s2-q40-30seed.jsonl`, `d2-confirm-s2-q40-30seed-b8.jsonl`, `d2-confirm-s2-q40-30seed-b8ab.jsonl`, `d2-envelope-sweep-n10.json`. Script tạo seed/cấu hình trên GitHub (`main` @ `1459c3e`): `validation/batsim/{gen.py, run_pair.py, run_envelope_sweep_n10.py, sched.py, d2_engine.py}`.
- **B2 (Giải thích Batsim vượt `X̃* = 0.8077` — `B2_fluid_calib/`):**
  - Với cầu hiệu chuẩn **Day-1 (cũ)** (`d_T = 0.016`, `d_E1 = d_E2 = 0.3336`, `d_Q = 0.3580`): `X̃* = 0.8077`, khiến Batsim EFF (`0.8116`) thành `100.49%` do dùng cầu `d_Q` cao hơn thực tế.
  - Tính lại theo **cầu đo thực trên Group A** (`d_T = 0.015`, `d_E1 = d_E2 = 0.3336`, `d_Q = 0.3320`): **`X̃* = 0.8158`**. Khi đó:
    - HIL EFF (`0.7907`) = **`96.93%`** của `0.8158`,
    - Batsim EFF (`0.8116`) = **`99.49%`** của `0.8158`,
    - Batsim B8 (`0.8149`) = **`99.89%`** của `0.8158` (nằm chặt dưới cận trên lý thuyết).
- **B3 (Bảng V Python & định nghĩa "node" ở quy mô `1.2k–3.2k` — `B3_python_tableV/`):** Log nằm tại `B3_python_tableV/` (`batsim-matrix.jsonl`, `seeds-matrix.jsonl`, `windowed-seeds.jsonl`), sinh từ script trên GitHub (`main` @ `1459c3e`): `validation/batsim/{run_matrix.py, run_seeds.py, run_windowed_seeds.py, run_rho.py}`. Trong sweep `1,200–3,200 nodes` (`Table V`), mỗi **"node"** là một **nguồn sinh tải ảo trong mô phỏng sự kiện rời rạc** (không phải thiết bị vật lý), được tham số hóa từ phân bố thời gian/kích thước gói đo trên ESP32-S3 thật.

---

## Nhóm C — Testbed và dữ liệu thực địa (C1–C5)

- **C1 (Ảnh & sơ đồ kết nối testbed):** `C1_testbed_photo.jpg` (chụp đủ Jetson Nano + Ethernet + 2 anten Wi-Fi, ESP32-CAM, ESP32 DevKit, và ESP32-S3 SuperMini).

```text
[3 ESP32 thật: cam-01 / d-01 / s3-01]          (đường live LAN, dùng cho HIL-6)
   └─ Wi-Fi LAN TCP :1886 ──► [Jetson Nano: Mosquitto 1.4.15 (pid=26404)
                                 + gatewayingest (Go, taskset -c 0)
                                 + SQLite WAL ledger_d2]
[lg-x86 load generator]       (đường synthetic Bảng VII Group A/B)
   └─ TLS :8883 ────────────►    ▲
                                 │
              WAN / Tailscale MQTT TLS :8883 (ack/nack per-sink)
                                 ▼
              [HomeServer 100.72.161.110: MQTT :18883 / HTTP :18081
               + PostgreSQL/TimescaleDB]
```

- **C2 (Phiên bản phần cứng / phần mềm):**


| Thành phần                        | Phiên bản / cấu hình thực tế                                                                                                                                                                                                                                                                                                                                                                                                          |
| :--------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Jetson Nano                       | Kernel `4.9.337-tegra`, L4T `R32.7.6` (`t210ref`, `aarch64`), `/usr/bin/tegrastats`                                                                                                                                                                                                                                                                                                                                                   |
| Ghim nhân CPU (`taskset`)         | `taskset -c 0 /usr/local/bin/gatewayingest ...` (và `taskset -c 3` cho `loadgen` trong các script HIL tại `validation/hil/{a3_reps,a4_cpu_bound,a5_e1,b3_cgroup}.sh`)                                                                                                                                                                                                                                                                 |
| Go (`go.mod` / SDK build)         | `go.mod`: **`go 1.27.2`**; SDK build trên máy: **`go1.27.4 linux/amd64`** *(trên Jetson chỉ triển khai binary đã biên dịch, không cài `go` trong `PATH`)*                                                                                                                                                                                                                                                                             |
| Mosquitto trên Jetson             | **`mosquitto 1.4.15`** (`pid=26404`, `/home/long/c3-hil/mosquitto.conf`, TLS `:8883` + TCP `:1886`)                                                                                                                                                                                                                                                                                                                                   |
| Firmware ESP32                    | **ESP-IDF `6.1.1`** (cả 3 dự án `c3-node-esp32cam`, `c3-node-esp32d`, `c3-node-s3`, xác nhận từ header `sdkconfig` cục bộ)                                                                                                                                                                                                                                                                                                            |
| HomeServer PostgreSQL/TimescaleDB | `100.72.161.110` (Fedora Linux 44 Server, kernel `7.2.9-200.fc44.x86_64`, Intel Core i5-9400F 6 cores, 7.7 GiB RAM): container root Podman `c3pg` (`docker.io/timescale/timescaledb:latest-pg16`, tạo ngày 24/11/2026) — **PostgreSQL `16.16`**, **TimescaleDB `2.32.1`** (`default_version` trong `timescaledb.control`); Mosquitto `paper-mosquitto` (`eclipse-mosquitto:2`, `:18883`) **`2.1.4`**; HTTP backend `:18081` đang chạy |
| Mô phỏng                          | Batsim `4.2.1` / SimGrid `3.35`, Python discrete-event sim                                                                                                                                                                                                                                                                                                                                                                            |


- **C3 (Trace ESP32 gốc — `C3_esp32_traces/`):** Đã trích xuất đủ **11/11 trace gốc** (`10,426` dòng) từ 3 corpus trong `main`, kèm 3 file `esp32-trace-summary.csv`:
  - **Corpus 1** (5 trace): `rate_hz ∈ {100, 200, 500, 1000}` Hz, `tx_interval_ms ∈ {50, 100, 250}` ms (`beta ∈ {10, 20, 50, 100}`).
  - **Corpus 2** (3 trace, `corpus2/`): `rate_hz ∈ {1000, 2000}` Hz, `tx_interval_ms ∈ {25, 100, 500}` ms (`beta = 100`).
  - **Corpus 3** (3 trace, `corpus3/`): `rate_hz ∈ {400, 800, 1500}` Hz, `tx_interval_ms ∈ {40, 150, 300}` ms (`beta ∈ {40, 80, 100}`).
  - **Địa điểm & thời gian thu thập:** Nhà riêng tại **Hà Nội, Việt Nam** (26/11/2026).
  - **Lưu ý trung thực:** Toàn bộ `3,575` dòng `C3_PAYLOAD` và `11` dòng boot `sta (9c:13:9e:f2:9b:bc)` cho thấy **cả 11 trace đều thu từ duy nhất 1 bo `esp32s3-01` (MAC `9c:13:9e:f2:9b:bc`)**, dùng `c3_gen_samples()` LCG (giá trị mẫu tổng hợp).
- **C4 (Nguồn tải Bảng VII):** Multi-sink Bảng VII dùng **bộ sinh tải tất định `lg-x86` trên laptop** (`validation/hil/pilot_d2_day2_run.sh:3`, `run_d2_confirmation_overnight.sh:27`), chưa phải 3 bo ESP32 thật nối 2 sink.
- **C5 (Nhiệt độ & xung nhịp CPU):** **Không có file `tegrastats` rời cho đợt chạy cũ**; thay vào đó nhiệt độ (`temp_c`) và xung nhịp (`cpu_khz`) đã được ghi trực tiếp theo từng epoch trong các file CSV ở `A3_groupA/` và `A3_groupB/`. Toàn bộ epoch giữ cứng ở **`1,479,000 kHz` (1.479 GHz)** và **`30.0–34.5 °C`** — **không xảy ra giảm xung nhiệt**.
- **Kiểm tra live 3 bo ESP32 trên Jetson Nano (24/12/2026):** Cả **3/3 bo** đang gửi `telemetry_batch` (`sample_count=40`, `sample_interval_us=2500`) liên tục tới `192.168.1.5:1886` (đồng bộ sang TLS `:8883`), tổng **212 msg / 15.01 s (~14.13 msg/s)**:
  - `esp32cam-01` (`192.168.1.2` / `80:f3:da:aa:dc:78`): **4.60 msg/s**, 618.6 B (612–622 B), `history`
  - `esp32d-01` (`192.168.1.10` / `30:c9:22:e2:62:c4`): **4.73 msg/s**, 617.7 B (612–621 B), `history`
  - `esp32s3-01` (`192.168.1.6` / `9c:13:9e:f2:9b:bc`): **4.80 msg/s**, 615.8 B (611–619 B), `latest`

---

## Nhóm D — Trả lời 4 câu hỏi cài đặt (`file:line` trên `main` @ `1459c3e`)

1. **D1 (Sink chết từ đầu có kẹt ở prior `π`?):** **CÓ — bug thật.** `CLOUD-3-GATEWAY/src/internal/schedsim/policy.go:1257-1260` kiểm tra `if in.Earned[k] > 0 && in.Work[k] > 1e-12`, nên khi `Earned == 0` mãi thì giữ nguyên `in.Prior[k]`. *(Chưa sửa ở bản gốc `1459c3e`; sẽ bổ sung bản vá trong đợt chạy/sửa bài mới.)*
2. **D2 (`inflight` có giảm khi NACK/timeout?):** **CÓ giảm trong code Go.** `d2.go:640` (`delete(inflight[sinkIdx], id)` khi NACK) và `d2.go:848` (`delete(inflight[s], id)` khi timeout); chỉ thiếu dòng này trong pseudocode Algorithm 4.
3. **D3 (B8 AIMD giảm cap thế nào?):** Giảm một nửa (`aimdCap[s] / 2`, tối thiểu `1`) nếu `aimdEpNacks[s] > 0` (bất kỳ 1 NACK nào trong epoch), và tăng `+1` sau mỗi epoch ACK sạch (`d2.go:915-925`). **Chưa có ở bản gốc `1459c3e`, sẽ bổ sung quét ngưỡng tỷ lệ NACK và `min-cap` ở đợt chạy/sửa bài mới.**
4. **D4 (Exponential backoff & khoảng cách retry):** `d2.go:480-488` có hàm `retryBackoffDur(attempts) = min(8 s, 0.5 s × 2^(attempts-1)) × U[0.5, 1.5]` nhưng **chỉ kích hoạt cho nhánh `retry_backoff` cũ** (`d2.go:654-655, 857-858, 900`). Các policy chính đưa batch NACK/timeout chưa quá TTL thẳng lại `pending[s]` và retry **ở lượt dispatch kế tiếp (~1 epoch = `500 ms` hoặc ngay khi còn quota trong vòng lặp `d2.go`)**.

---

## Nhóm E — Bản thảo & tài liệu tham khảo (E1–E3)

- **E1 (LaTeX, PDF & hình):** `E1_latex/` chứa `CLOUD-3-CPU.tex`, `CLOUD-3-CPU.pdf`, `ccloud3.bib`, `figures/*.pdf`, và 3 script sinh hình gốc (`make_figures.py`, `plot_d2_mechanism.py`, `plot_d2_figures.py`).
- **E2 (Kiểm toán 54 mục `.bib` qua Crossref API — `E2_bib_doi_audit.csv`):** Đã sửa parser dấu ngoặc lồng để không bị cắt cụt `title`.
  - **46/46 mục có DOI đều trả `HTTP 200` (tồn tại thật)**, 0 lỗi, 0 rate-limit.
  - **`[11] wang2026drl`** (`10.1109/JIOT.2026.3704359`): **`HTTP 200`** (*Deep Reinforcement Learning-Based Task Scheduling With Queue Dynamics for Edge Computing Load Balance*).
  - **`[38] mei2026lyap`** (`10.1109/JIOT.2026.3702628`): **`HTTP 200`** (*Energy-Efficient Dynamic Offloading Strategy With Stable Dual-Priority Queues via Lyapunov Optimization*, Mei–Tang–Tong–Li — khớp `.bib`).
  - **`[54] nist80057`**: `HTTP 200` nhưng sai phạm vi (quản lý khóa chung thay vì RSA-PSS) → sẽ thay bằng **RFC 8017** / **FIPS 186-5** ở đợt sửa bài mới.
  - **2 mục chỉ có URL:** `xing2025`, `cloud3repo`.
  - **6 mục thiếu cả DOI lẫn URL trong bản gốc `1459c3e`:** `mqtt5`, `kernelEEVDF`, `ghodsi2011drf`, `waldspurger1995stride`, `ousterhout2019shenango`, `fried2020caladan` (sẽ bổ sung đầy đủ ở đợt sửa bài mới).
- **E3 (Tình trạng công bố):** Chưa từng nộp hội nghị/tạp chí nào, chưa từng đăng arXiv.

---

## Nhóm F — Khả năng sẵn sàng testbed & ước lượng thời gian (F1–F5)

Toàn bộ testbed (Jetson Nano `root`, `tegrastats`, `tc netem`, Mosquitto `1886/8883`, HomeServer `18883/18081`, và **3/3 bo ESP32 live**) đã **READY**.


| Mục    | Nội dung                                                                                               | Ước lượng                              |
| :------ | :------------------------------------------------------------------------------------------------------ | :-------------------------------------- |
| **F1** | Baseline `B9` (ExpBackoff), `B10` (`B2-qhat`), vá bug D1, EWMA bias-correct, test 1-ULP + Batsim sweep | \~2–3 giờ code/test + \~1.5 giờ Batsim |
| **F2** | HIL mở rộng ở thêm `q ≠ 0.40` và mức tải khác trên Jetson Nano                                         | \~2–3 giờ                              |
| **F3** | Quét chữ ký `Ed25519` / `ECDSA P-256` / `RSA-3072` trên HIL (`n=6`)                                    | \~1.5–2 giờ                            |
| **F4** | End-to-end 3 bo ESP32 thật + 2 sink (HIL-6 — phần cứng đã sẵn sàng live)                               | \~1.5 giờ                              |
| **F5** | Tiêm lỗi đường truyền bằng `tc netem` trên Jetson Nano                                                 | \~2 giờ                                |


---

## Phụ lục — Hướng dẫn thư mục, cột và đơn vị trong gói


| Đường dẫn                                           | Nội dung chính                                                                                                                                               | Cột / trường tiêu biểu & đơn vị                                                                                                                                                                                                                                                                                                                                          |
| :--------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------ | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `A2_commit_map.csv`                                 | Ánh xạ Bảng I–XI, Hình 1–5 → commit, log gốc & lệnh chạy                                                                                                     | `item`, `commit_hash`, `raw_log_path`, `command`, `status`                                                                                                                                                                                                                                                                                                               |
| `A3_groupA/`, `A3_groupB/`, `A3_groupA_initial_B7/` | Log JSONL tổng hợp mỗi run + CSV theo từng epoch (`0.5 s`)                                                                                                   | `xtilde` (utility \[0,1\]); `s_T,s_E1,s_E2,s_Q` (service ratio \[0,1\]); `f_*` (cores); `w_*` (trọng số chuẩn hóa \[0,1\]); `work_*`/`quota_*` (`core·s`/epoch); `e{1,2}_{att,ack,nack,to,ttl}` (số batch); `omega_e{1,2}` (tỷ lệ CPU lãng phí \[0,1\]); `q_p50_ms,q_p99_ms` (`ms`); `t_drops` (drop ingest FIFO); `wal_bytes` (`B`); `temp_c` (`°C`); `cpu_khz` (`kHz`) |
| `A4_ttl_ledger_audit.csv`                           | Thống kê hết hạn TTL 15 s & ledger theo policy/sink                                                                                                          | `mean_duration_s` (`s`), `est_batches_created_12bps` (`12 × duration_s`), `mean_{attempts,acked,nacked,timeouts,ttl_15s_expired}` (batch), `ttl_expired_pct_of_est_created` (`%`), `t_drops_total` (drop ingest)                                                                                                                                                         |
| `A5_preanalysis/`                                   | Tài liệu giao thức/hiệu chuẩn lịch sử gốc (`.md`)                                                                                                            | `CALIBRATION.md`, `CANONICAL-TESTS.md`, `EVIDENCE.md`, `SETUP.md`                                                                                                                                                                                                                                                                                                        |
| `B1_batsim/`                                        | Kết quả Batsim từng seed (Bảng VI 30-seed & Bảng XI `n=10`)                                                                                                  | `workload`, `policy`, `X` (`X̃` \[0,1\]), `s{T,E1,E2,Q}`, `omega_e`, `work_vs_quota`, `e_acks`, `e_nacks`, `q_rejected`                                                                                                                                                                                                                                                  |
| `B2_fluid_calib/`                                   | Log hiệu chuẩn Day-1 & script tính `X̃*`                                                                                                                     | `d2-day1-calib.json`, `d2-pilot-prediction.json`, `pilot_d2_predict.py`                                                                                                                                                                                                                                                                                                  |
| `B3_python_tableV/`                                 | Log mô phỏng Python / Batsim cho Bảng V                                                                                                                      | `batsim-matrix.jsonl`, `seeds-matrix.jsonl`, `windowed-seeds.jsonl`                                                                                                                                                                                                                                                                                                      |
| `C1_testbed_photo.jpg`                              | Ảnh chụp thực tế testbed (Jetson Nano + 3 bo ESP32)                                                                                                          | JPEG                                                                                                                                                                                                                                                                                                                                                                     |
| `C3_esp32_traces/`                                  | Đủ 11 trace gốc từ `esp32s3-01` + 3 bảng tóm tắt CSV                                                                                                         | `connected_tx` (TX có ACK), `beta` (mẫu/batch), `bytes_mean` (`B`), `pub_us_*` (`µs`), `rssi_mean` (`dBm`), `heap_min` (`B`), `dt_ms_*` (`ms`)                                                                                                                                                                                                                           |
| `E1_latex/`                                         | `CLOUD-3-CPU.tex`, `CLOUD-3-CPU.pdf`, `ccloud3.bib`, `figures/*.pdf`, 3 script vẽ hình gốc (`make_figures.py`, `plot_d2_mechanism.py`, `plot_d2_figures.py`) | LaTeX / BibTeX / PDF / Python                                                                                                                                                                                                                                                                                                                                            |
| `E2_bib_doi_audit.csv`                              | Kết quả kiểm toán 54 mục `.bib` qua Crossref API                                                                                                             | `idx`, `key`, `type`, `year`, `doi`, `url`, `flag`, `title`, `crossref_status`, `crossref_title`                                                                                                                                                                                                                                                                         |
