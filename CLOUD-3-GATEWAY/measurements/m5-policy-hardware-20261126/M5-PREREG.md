# M5 — Đăng ký trước: đo trên 3 board ESP32 thật (26/11/2026)

Trạng thái: **đã khoá trước khi chạy bất kỳ lượt policy nào.** Mọi sửa đổi sau khi
bắt đầu đo phải ghi thành "vi phạm prereg" trong `GATE-M5-RESULT.md`, không được sửa
file này.

## Đính chính 3 — lệnh trong §8 bị lỗi thời (ghi khi sweep 2 đang dở)

§8 bản đầu còn `else CC=0.004` trong khối lệnh mẫu, mâu thuẫn với Đính chính ở §2.
`run-m5.sh` **đã dùng `0.008` ngay từ lượt đầu tiên**, nên không lượt đo nào chạy ở
`0.004`; lỗi chỉ nằm ở văn bản mẫu. Đã sửa §8 thành `0.008` để khớp với script và
với cấu hình H đã khoá. Không đổi metric, tiêu chí hay policy nào.

## Đính chính 1 — sweep đầu bị vô hiệu vì lỗi testbed (26/11/2026)

Sweep đầu (cấu hình L, 10 lượt) **bị vô hiệu hoàn toàn, không dùng cho bất kỳ tiêu chí
nào**. Lỗi testbed phát hiện khi đối chiếu:

- Gateway egress lên chính topic mà nó subscribe để ingest
  (`gateways/gw-test/telemetry/+`). Broker giao lại bản echo cho client subscribe khác,
  nên gateway **nuốt lại chính output của mình**, egress lại, và lặp.
- Backend trả `status:"committed"` cho **cả duplicate** (`CommitOutcomeDuplicateCommitted`),
  nên mỗi vòng lặp sinh thêm một ACK cho cùng `message_id`. Đo trực tiếp: 110 id phân
  biệt nhưng **178 ACK** trong ~20 s.
- Hệ quả: `committed`/`ingested` bị thổi phồng; CPU bị đốt vào bản trùng. Δ dòng
  TimescaleDB vẫn là dữ liệu thật (backend idempotent; 3898/3898 batch đúng 40 dòng,
  0 batch rỗng), nhưng bài đo không còn là bài đo mà prereg mô tả.

Đã sửa (sửa testbed, **không** sửa policy): (a) gateway ghi nhớ id đã egress và bỏ qua
echo của chính nó; (b) `committed` chỉ tăng khi `DELETE` thực sự xoá ≥1 dòng. Kiểm tra
sau sửa: `ingested` về đúng nhịp board (~12,5 batch/s thay vì ~25/s gấp đôi).

Vì phép sửa được thực hiện **sau khi đã thấy** dữ liệu sweep đầu, phần dưới giữ nguyên
policy/cấu hình/tiêu chí đã khoá; chỉ hai chi tiết **đo** được đính chính (mục Đính
chính 2), và mọi kết luận phải nêu rõ điều này.

## Đính chính 2 — cửa sổ đo (khoá lại trước khi chạy sweep 2)

- Sau khi gateway thoát, ACK còn trong đường ống vẫn commit tiếp (đo được: 195
  `committed` nhưng 237 batch vào DB trong cùng cửa sổ). Vì vậy mỗi lượt **chờ 10 s**
  sau khi process thoát rồi mới chốt `max(sample_id)`. Cửa sổ này chỉ drain phần đuôi
  của chính lượt đó; board vẫn phát nhưng gateway đã chết nên không sinh dòng mới.
- W1.2 đổi từ `rows == 40 × committed` thành: **mọi batch trong cửa sổ có đúng 40
  dòng**, `rows == 40 × distinct(message_id)`, và `rows/40 ≥ committed` (chênh lệch là
  đuôi ACK đến muộn, không phải mất dữ liệu).

## 0. Phạm vi trung thực (đọc trước)

M5 là **xác nhận đường dẫn dữ liệu phần cứng + đo tải thật**, không phải field
evaluation và không phải bằng chứng cho đóng góp semantic-aware. Lý do:

- Firmware hiện phát **chuỗi HISTORY** (mỗi `samples[i]` là một quan sát khác nhau,
  `sample_interval_us=2500`), không phát luồng LATEST có version. Vì vậy
  `-policy semantic|both` (coalesce batch chưa gửi của cùng sensor) là **bỏ dữ liệu
  thật**, không phải "supersede một giá trị LATEST".
- Gateway chỉ có **một lớp tắc nghẽn thật là E** (egress telemetry); lớp Q không có
  workload trên đường phần cứng này. Vì vậy M5 không thể tái hiện tranh chấp 3 lớp
  như M1.
- Trọng số `backlog` trong `gatewayingest` là **tỷ lệ cầu đo được** (`wT/(wT+wE)`),
  không phải quy tắc realised-yield §9.33 (`y_k/V_k^off`). Đây là **xấp xỉ**, phải
  ghi rõ khi báo cáo.

Ba giả thuyết dưới đây được đăng ký theo đúng phạm vi đó.

## 1. Testbed (khoá)

| Thành phần | Giá trị |
|---|---|
| Board | 3 × ESP32, `/dev/ttyACM0` (USB-JTAG), `/dev/ttyUSB0` (CP2102), `/dev/ttyUSB1` (CH340) |
| Sensor ID | `esp32cam-01`, `esp32d-01`, `esp32s3-01` |
| Nhịp phát | 40 mẫu/batch, `sample_interval_us=2500`, ~4.9 batch/s/board |
| Đường vào | board → MQTT 1883 (Jetson forwarder `192.168.1.2:1886`) → broker `c3-realbackend-broker` |
| Gateway | `cmd/gatewayingest -backend-topic` subscribe `gateways/gw-test/telemetry/+` |
| Đường ra | gateway → TLS 8884 → backend `cloud3-server` (homeserver) → TimescaleDB `telemetry` |
| Backend | `readyz=200`; đếm dòng bằng `podman exec c3pg psql -U iot_backend_app -d iot_platform` |

Firmware **không đổi** trong suốt M5. Không flash lại.

## 2. Cấu hình cố định (khoá)

```
-ccpu <theo bảng dưới> -rcmd 0.005 -cct 0.001 -ce 0.0005
-epoch 500ms -fsync true -gateway gw-test -backend-topic
-duration 60s
```

Hai mức tải, chọn **trước khi đo**, cùng lý do đã định trước:

- **L (nominal)**: `-ccpu 0.016`. Đây là mức đã dùng trong smoke test, giữ nguyên để
  không chọn lại theo kết quả.
- **H (stress)**: `-ccpu 0.008`. Mức này được chọn để **cả T và E đều vượt share
  bằng nhau** (P/2 ≈ 0.003 core với P = 0.008−0.005−0.001+0.004), tức là vector
  trọng số thực sự ràng buộc. Điều kiện này được **kiểm chứng từ chính lượt `fair`
  của cấu hình H**: nếu median `wT/0.5` và `wE/0.5` không cùng > 0.003 thì ghi rõ
  "không thiết lập được tranh chấp 2 lớp" và W2 ở cấu hình H là **không kiểm được**,
  không được suy diễn.

> **Đính chính 26/11/2026, trước khi chạy lượt gate nào.** Bản đầu của mục này ghi
> `-ccpu 0.004` cho H. Giá trị đó **nhỏ hơn** `-rcmd 0.005 + -cct 0.001 = 0.006`,
> nên `P_opt = -0.002 + borrow 0.004 = 0.002` — một cấu hình vô nghĩa vật lý (đặt
> trước nhiều core hơn số core có). Đã sửa thành `0.008` để `P_opt = 0.006 > 0` và
> vẫn giữ được điều kiện tranh chấp. Lúc sửa **chưa có lượt đo policy nào**; chỉ có
> một lượt dry-run 10 s ở L/`fair` dùng để kiểm tra định dạng log, bị loại khỏi gate
> và không dùng cho bất kỳ tiêu chí nào.

Không đổi `-ce`, `-epoch`, `-fsync` giữa các lượt.

## 3. Thiết kế lượt chạy (khoá)

- 4 policy: `fair`, `backlog`, `semantic`, `both`.
- 2 cấu hình: L, H.
- 3 vòng lặp (round) cho mỗi (policy × cấu hình) → **24 lượt**, mỗi lượt 60 s.
- Thứ tự trong mỗi vòng **xoay vòng** để khử trôi nhiệt/mạng:
  - round 1: fair, backlog, semantic, both
  - round 2: backlog, semantic, both, fair
  - round 3: semantic, both, fair, backlog
- Mỗi lượt dùng DB SQLite mới (`/tmp/m5-<cfg>-<pol>-<round>.db`) và file epoch riêng.
- Trước/sau mỗi lượt: đếm `select count(*) from telemetry where gateway_id='gw-test'`.
  Δ là `committed_samples_backend`.
- Nghỉ 3 s giữa các lượt để hàng đợi broker lắng.

## 4. Metric (khoá)

Chính:
- `committed_samples_backend` = Δ dòng telemetry (nguồn độc lập với counter của gateway).
- `committed_batches`, `ingested`, `coalesced`, `pending_end`, `egress_batches`,
  `sum(egress_cpuMeasured)` từ CSV + stderr.

Phụ (bắt buộc báo để không thổi phồng nhánh bỏ dữ liệu):
- `cpu_per_committed_batch = sum(egress_cpuMeasured) / committed_batches`.
- `samples_per_second = committed_samples_backend / 60`.

## 5. Tiêu chí thắng (khoá, một phía)

**W1 — đường dẫn dữ liệu (phải đạt ở mọi lượt hợp lệ):**
1. Cả 3 `sensor_id` xuất hiện trong Δ dòng của lượt.
2. `committed_samples_backend == 40 × distinct(message_id)` trong cửa sổ, và không
   batch nào có số dòng ≠ 40 (xem Đính chính 2; `rows/40 ≥ committed` là hợp lệ vì đuôi
   ACK đến muộn vẫn commit sau khi process thoát).
3. Không lượt nào có `ingested == committed` khi `pending_end > 0` (tức ACK không
   làm rơi ledger) — kiểm bằng `committed + pending_end + inflight ≈ ingested`.

**W2 — backlog-aware vs fair (theo từng cấu hình):**
- `mean(committed_samples_backend | backlog) ≥ mean(... | fair)`, **và**
- hiệu ghép cặp `backlog − fair > 0` ở **≥ 2/3 vòng**.
- Đây là xấp xỉ demand-proportional; thắng ở đây **không** được báo là bằng chứng cho
  §9.33 realised-yield.

**W3 — kiểm tra tính hợp lệ của semantic (dự đoán trước):**
- Dự đoán: `semantic` và `both` commit **ít mẫu hơn** `fair` ở ≥ 2/3 vòng, vì coalesce
  HISTORY là mất dữ liệu.
- Nếu đúng → báo là **kết quả âm/tính hợp lệ**, chứng minh rằng không được dùng nhánh
  này làm bằng chứng semantic.
- Nếu sai (semantic commit nhiều hơn) → vẫn **không** được báo là semantic-aware
  thắng; chỉ được báo là "bỏ batch làm giảm chi phí CPU", kèm `cpu_per_committed_batch`
  và số mẫu bị mất.

## 6. Xử lý nhiễu và lượt không hợp lệ

- Nhiễu mạng/board reboot: một lượt bị **loại** nếu (a) một board không gửi batch nào
  trong 20 s đầu, (b) backend không tăng dòng nào, hoặc (c) gateway exit code ≠ 0.
  Lượt bị loại được **chạy lại cùng chỉ số** và ghi vào log là "invalid + rerun".
- Không xoá outlier. Báo mean, median, min, max và cả 3 giá trị ghép cặp.
- Không đổi tham số sau khi thấy kết quả. Nếu phải đổi, đó là một gate mới với prereg mới.

## 7. Kết quả được phép kết luận

- M5 **được** kết luận: đường dẫn 3 board → backend → TimescaleDB hoạt động, mỗi batch
  có `message_id` riêng, không mất dòng do trùng khoá.
- M5 **được** kết luận: dưới tải thật, trọng số demand-proportional có làm tăng/không
  tăng thông lượng commit so với chia đều (theo W2).
- M5 **không được** kết luận: semantic-aware có lợi (W3 chỉ là kiểm tra hợp lệ);
  backlog-aware §9.33 được xác nhận (chỉ là xấp xỉ cầu); hay bất kỳ so sánh 3 lớp nào.

## 8. Lệnh chạy (nguyên văn)

```bash
cd "/home/namkhanh/VirtualBox VMs/CLOUD-3/CLOUD-3-GATEWAY/src"
export PATH=$HOME/sdk/go1.27.4/bin:$PATH
go build -o /tmp/gatewayingest ./cmd/gatewayingest

for cfg in L H; do
  if [ "$cfg" = L ]; then CC=0.016; else CC=0.008; fi
  for pol in fair backlog semantic both; do
    /tmp/gatewayingest -broker-in ssl://localhost:8883 -broker-out ssl://localhost:8884 \
      -ca /tmp/opencode/c3broker/certs/ca.crt -gateway gw-test -backend-topic \
      -policy "$pol" -ccpu "$CC" -rcmd 0.005 -cct 0.001 -ce 0.0005 -epoch 500ms \
      -db "/tmp/m5-${cfg}-${pol}-${r}.db" \
      -epoch-out "measurements/m5-policy-hardware-20261126/epoch-${cfg}-${pol}-${r}.csv" \
      -duration 60s
  done
done
```

(Đếm DB trước/sau mỗi lượt bằng lệnh ở §1; vòng lặp đầy đủ nằm trong `run-m5.sh`.)
