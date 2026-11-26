# Đăng ký gate HIL cơ chế: kiểm đóng góp 2 trên CPU thật — 27/11/2026

Viết **trước** khi chạy bất kỳ lượt nào. Không đổi policy/tham số sau khi đo.

## Phạm vi trung thực

- **T/E là phần cứng thật**: 3 ESP32 phát MQTT → gateway → backend → TimescaleDB.
- **Q là tải tổng hợp tại gateway** (mỗi query là một đọc SQLite thật có deadline),
  không phải query từ thiết bị thật. Ghi rõ khi báo cáo.
- **Không kiểm đóng góp semantic**: firmware phát HISTORY; coalesce ở đây là mất dữ liệu.
- Gateway giờ chạy **cùng một hàm thuần** `schedsim.WeightsFromYield` với simulator,
  chỉ khác nguồn số (counter của gateway thay vì `State`). `TestYieldSharedRuleGate`
  khoá tính quyết định/WMin/cold-start/closed-gap.

## Đính chính — lỗi cờ bool, sweep đầu vô hiệu (ghi trước khi chạy lại)

Script lần đầu dùng `-fsync true`. Go `flag` xử lý cờ bool bằng cách **không** tiêu thụ
token `true` đứng sau, nên nó dừng parse tại `true`; mọi cờ sau đó (`-q-rate`,
`-q-deadline`, `-db`, `-epoch-out`, `-duration`) bị bỏ qua. Hệ quả: chạy 30 s thay vì
60 s, không có tải Q, không có file epoch, dùng DB mặc định — gateway vẫn ghi log ra
stdout nên lượt trông có vẻ hợp lệ. Đã đổi thành `-fsync=true` (cùng giá trị, cú pháp
đúng) và chuyển toàn bộ artifact của sweep đầu vào `void-m5mech-fsync-flag/`.
**Không có policy hay tiêu chí nào thay đổi**; chỉ sửa lỗi cờ. Không lượt nào của sweep
đầu được dùng vào kết quả.

## Đính chính 2 — kế toán offered_E (sửa trước khi chạy sweep có kết quả)

Bản đầu gateway chỉ tăng `offered_E` khi **đã egress** thành công. Vì `yield` cần
`offered_E > 0` mới cấp CPU cho E, điều này tạo vòng lặp: không egress → `offered_E=0`
→ `w_E=0` → không egress. Đã đổi: `offered_E` tăng khi batch **vào pending** (đúng với
thời điểm simulator tạo job E), `earned_E` vẫn tăng khi ACK. Kiểm tra ngắn 4 s:
`w_T=0,5157`, `w_E=0,4843`, 6 batch được egress, `committed=44`. Không đổi tiêu chí,
không đổi policy; chỉ sửa nguồn số cho đúng định nghĩa `V_E^off`.

## Đính chính 3 — snapshot Q cùng thời điểm (sửa trước khi chạy sweep có kết quả)

Bản đầu CSV lấy `offered/earned/work` (`yi`) **trước** vòng egress nhưng
`q_answered/q_late` **sau** vòng egress; hai nhóm counter thuộc hai thời điểm nên
`s_Q = earned_Q/offered_Q` không khớp `answered/(answered+late)` (đo thực: 0,8936 so
với 42/51 = 0,8235). Đã chốt cả hai dưới **cùng một `mu.Lock()`** theo đúng thời điểm
tính `xtilde_gw`. Đây là lỗi triển khai metric, không đổi policy hay tiêu chí. Toàn bộ
artifact sweep trước sửa chuyển vào `void-m5mech-snapshot/`.

## Cấu hình khoá

| Tham số | Giá trị |
|---|---|
| Broker in/out | ssl://localhost:8883 / 8884, CA như M5 plumbing |
| `-backend-topic` | có (subscribe `gateways/gw-test/telemetry/+`) |
| `-policy` | `fair`, `backlog` (tỷ lệ cầu), `yield` (realised-yield) |
| `-ccpu` | L = 0,016; H = 0,008 (như M5) |
| `-rcmd 0.005 -cct 0.001 -ce 0.0005 -epoch 500ms -fsync true` | giữ nguyên |
| `-q-rate 2` (queries/s), `-q-deadline 200ms` | cố định cho mọi lượt |
| `-duration 60s`, mỗi lượt DB SQLite mới, nghỉ 3 s | như M5 |

Thiết kế: 3 policy × 2 cấu hình × 3 vòng = **18 lượt**. Thứ tự xoay vòng để khử trôi:
round 1 `fair, backlog, yield`; round 2 `backlog, yield, fair`; round 3 `yield, fair, backlog`.

## Metric (khoá)

- Chính: `X̃_gw` ở **epoch cuối** = `(s_T + s_E + s_Q)/3`, với
  `s_k = earned_k / offered_k` (offered=0 → `s_k=0`). Các counter là luỹ kế từ đầu lượt.
- Kiểm tra độc lập: Δ dòng TimescaleDB trong cửa sổ (chờ 10 s sau khi gateway thoát
  như Đính chính 2 của M5).
- Phụ: `w_T,w_E,w_Q`, `q_answered`, `q_late`, `committed`, `ingested`, `coalesced`,
  `node_dropped` (không có ở gateway — thay bằng `ingested` thấp có nghĩa board rớt).

## Tiêu chí (một phía, đăng ký trước)

1. **M1** — mean `X̃_gw(yield)` ≥ mean `X̃_gw(fair)` **và** ≥ mean `X̃_gw(backlog)`,
   tính riêng ở cả L và H.
2. **M2** — `yield − fair > 0` và `yield − backlog > 0` ở **≥ 2/3 vòng** (mỗi cấu hình).
3. **M3** — `s_Q` không sụp: `q_late / (q_answered+q_late) ≤ 0,10` ở mọi lượt `yield`.
4. **M4** — Δ dòng TimescaleDB của `yield` không thấp hơn `fair` quá 10 % (không đổi
   T/E để lấy Q).

## Báo cáo bắt buộc

- Bảng 18 lượt với mọi metric; mean/median/min/max theo policy và cấu hình.
- Mọi giá trị ghép cặp, mọi tiêu chí trượt — không xoá, không tune.
- Nếu M1/M2 trượt: kết luận **HIL chưa xác nhận được đóng góp 2**, giữ simulator làm
  bằng chứng chính và ghi limitation. Không chỉnh `q-rate`, deadline hay trọng số.
