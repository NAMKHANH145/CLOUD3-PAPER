# B1 RESULT

**Status:** B1 **NOT MET**. B1-R2 và B1-R3 (hai detector kế nhiệm, đăng ký trước khi chạy)
đều **FAIL** tiêu chí đã đăng ký. Probe B1 gốc không thể chạy trên T1/T2/T3; ba lỗi cấu trúc
của prereg được xác định bằng số đo. Gate15 FAIL `3/11`, `2/32`, `7/16` được giữ nguyên.

Phase A không bị sửa. Toàn bộ số dưới đây là simulator `internal/schedsim`, không phải
hardware/field evidence, không dùng để nâng claim nào của paper.

## 1. Artifact

- Driver: `epoch-probe/probe.go` (650 dòng), `epoch-probe/run.sh`.
- Chạy trên **bản sao chỉ đọc** của `internal/schedsim` tại HEAD `ac9f97d`; chỉ thêm
  `B1Initial`/`B1Summarize` trong thư mục build `/tmp`; không sửa `CLOUD-3-GATEWAY/`.
- Bằng chứng: `runs/head.txt`, `runs/source-hashes.txt`, `runs/{T1,T2,T3,S1}-{instances,epochs}.csv`,
  `runs/summary.log`.
- Prereg: `PREREG.md`, `PREREG-AMENDMENT-1.md` (định nghĩa tín hiệu), `-2` (họ S1), `-3`
  (nguồn budget; có đính chính sau chạy).

## 2. Kết quả đo

### 2.1 T1/T2/T3 — probe không chạy được (không phải kết quả giả thuyết)

`CCpu = 0.03`, `RCmd = 0.005`, `CCtl = 0.001` ⇒ `P_opt = 0.024` core. `δ = 0.05`
**lớn hơn toàn bộ ngân sách**, nên `probes_run = 0` trên 59/59 instance.

| tập | n | positive | negative | probe chạy | enable | đúng | luôn-enable | luôn-decline |
|---|---|---|---|---|---|---|---|---|
| T1 (11 trace) | 11 | 8 | 3 | 0 | 0 | 3/11 | 8/11 | 3/11 |
| T2 (Gate11-style) | 32 | 32 | 0 | 0 | 0 | 0/32 | 32/32 | 0/32 |
| T3 (Gate10-style) | 16 | 16 | 0 | 0 | 0 | 0/16 | 16/16 | 0/16 |

`mean X̃(gated) − X̃(fair) = 0.000` cả ba tập (không enable thì gated chính là fair);
`mean X̃(gated) − X̃(yield) = −0.105 / −0.128 / −0.067`. Các con số `3/11`, `0/32`, `0/16`
**không phải** hiệu năng detector và không được trích như vậy: detector chưa hề nhận tín hiệu.

### 2.2 S1 — thang 4 core thật (`P_opt = 3.83`), 8 instance

Probe chạy 2/2 epoch trên cả 8 instance (cả `surplus` và `realloc`). Tín hiệu:

- `Δs_E = +0.0114` (E = 2 MiB) và `+0.0353` (E = 64 MiB), đều `≥ τ = 0.01`.
- `Δpending_E = +6.0 MB` và `+13.5 MB` — **dương** ở 8/8, nên điều kiện `Δpending_E < 0`
  chặn tất cả; `Δlate_Q = 0`.
- Kết quả: `enable = 0/8`, `correct = 0/8` theo quy tắc đã đăng ký; nhãn thực tế **8/8 dương**
  (`ΔX̃ = +0.014 … +0.263`), nên luôn-enable đạt 8/8. Pilot FAIL theo tiêu chí Amendment 2.

`Δcommitted_E` tăng (probe có tác dụng lên thông lượng) nhưng `pending` vẫn tăng vì đến
nhiều hơn phần CPU tăng thêm rót ra được: đây là hạn chế của **thống kê**, không phải của probe.

## 3. Ba lỗi cấu trúc của prereg (bằng chứng số)

**D1 — sai thang.** `δ = 0.05` giả định gateway 4 core; ba tập Phase A chạy `P_opt = 0.024`.
Probe không thể tồn tại (0/59). Hệ quả: mọi kết luận 'detector decline' trên T1/T2/T3 là
rỗng. Cần `δ` theo tỉ lệ ngân sách, hoặc chạy trên `gatewayingest` 4 core.

**D2 — cổng `Δpending_E < 0` bất khả thi trong hệ có backlog.** Khi lưu lượng đến liên tục,
tồn đọng là **stock** luôn tăng, kể cả khi phục vụ tốt lên; `Δpending` giữa hai cửa sổ không
bao giờ âm. S1: `Δs_E ≥ τ` nhưng `Δpending > 0` 8/8. Phải dùng **tốc độ** (Δ của growth rate,
hoặc committed/epoch), không dùng dấu của stock.

**D3 — tiêu chí không phân biệt được.** T2 và T3 có base rate dương 100%. Gate15 'đúng 2/32'
và '7/16' là số lần bộ phân loại tĩnh dự đoán *dương* (nó gần như luôn dự đoán âm), nên mốc
cần vượt thấp hơn luôn-enable (32/32, 16/16) rất xa. Một detector chỉ cần 3 lần dự đoán dương
đúng là 'thắng' — tiêu chí không chứng minh được kỹ năng phát hiện. Cần so với luôn-enable và
tập có cả âm/dương thật.

(Ghi chú: `2/32` và `7/16` **không** mâu thuẫn với việc mọi nhãn đều dương; chúng đếm dự đoán
dương đúng. Vì vậy không có 'số sai' trong Gate15, chỉ có mốc quá thấp.)

## 4. Kết luận và việc còn lại

- B1 vẫn **NOT MET**; đường bao vẫn chỉ là mô tả (Gate15 FAIL giữ nguyên).
- Không có bằng chứng detector hoạt động, cũng không có bằng chứng nó thất bại: prereg chưa
  cho phép đo đúng.
- Trước khi chạy lại phải đăng ký mới (không sửa ngược): (i) `δ` theo tỉ lệ `P_opt`; (ii) tín hiệu
  tốc độ (`Δcommitted_E/epoch`, `Δ` của growth rate); (iii) tập cân bằng có âm thật; (iv) so với
  luôn-enable và luôn-decline, báo precision/recall; (v) HIL `gatewayingest` 4 core.
- Negative giữ nguyên: Gate10 strict FAIL, Gate11 `rm=8/n` 12/16, Gate12 3 trace mất,
  Gate13/14, Gate15 `3/11`, `2/32`, `7/16`, B4 jitter một loss.

## 5. Partial sim cũ (không đổi)

`SIM-CONTROLLED-CPU-RESULT.md`: `-cpu 0.20/0.25`, `X* = 62353.6`, completed `131→128`,
`X̃ = 1→1`; đã ghi trước đó, không chạy lại, không dùng làm bằng chứng mới.
## 6. B1-R2 / B1-R3 — thử nghiệm nhân quả có biên (Amendment 4, 5)

Thay vì bơm `δ` core, chạy thử **chính sách yield** trong `p` epoch rồi so với 2 epoch trước:
`enable ⟺ Δs_E ≥ 0 && Δcommitted_E ≥ 0 && Δlate_Q ≤ 0,10`. Đây là B1-R2 (`p=2`, đọc ở 11,
áp dụng 12) và B1-R3 (`p=4`, đọc ở 13, áp dụng 14), cả hai đăng ký trước khi chạy.

| | T1 đúng | T1 enable | T1 FP/FN | T2 | T3 | mean gated−fair (T1/T2/T3) | mean gated−yield (T1/T2/T3) |
|---|---|---|---|---|---|---|---|
| B1-R2 | 7/11 | 10 | 3/1 | 32/32 | 16/16 | +0,0990 / +0,1249 / +0,0531 | −0,0063 / −0,0035 / −0,0135 |
| B1-R3 | 6/11 | 9 | 3/2 | 32/32 | 16/16 | +0,0914 / +0,1249 / +0,0531 | −0,0140 / −0,0035 / −0,0135 |

Cả hai **enable yield trên đúng 3 trace thua** và decline 1–2 trace thắng: vi phạm tiêu chí
'3/3 âm bị decline' ⇒ **FAIL**, dù T2/T3 đạt 32/32 và 16/16.

Lý do cơ học: trên 3 trace thua, `Δs_E` trong trial vẫn **dương** (+0,041…+0,055 ở `p=4`),
tới tận epoch 13; cú sụt `s_E` cuối run (0,1 → 0,0417) là hiệu ứng coalescing **trễ**, nằm
ngoài cửa sổ quan sát. Vì vậy không trial ngắn nào trong ngân sách 2–3 epoch (prereg gốc)
phân biệt được 3 trace này; kéo dài probe tới lúc thấy thì mất tính online.

**Về câu chữ tiêu chí gốc:** R3 có 6/11 > 3/11, 32/32 > 2/32, 16/16 > 7/16 — đúng nghĩa đen
là 'vượt Gate15'. Nhưng luôn-enable đạt 8/11, và R3 bật yield trên cả 3 trace đã biết là thua;
nên **không ghi B1 MET**. Đây là minh chứng cụ thể cho D3: mốc cũ không đo kỹ năng phát hiện.

## 7. Kết luận cập nhật

- B1: NOT MET (probe gốc bất khả thi); B1-R2, B1-R3: FAIL theo tiêu chí tiền đăng ký.
- Không có detector nào trong ba phiên bản vừa thử vừa bắt được 3 trace thua trong latency
  cho phép; muốn làm được phải đổi **thời điểm quan sát** (coalesced bytes / ledger) hoặc
  chạy HIL 4 core nơi `δ=0,05` và chu kỳ settle khác simulator.
- Không sửa `τ`, `δ`, `p`, seed, workload sau khi thấy số; các negative được giữ.
- Artifact: `runs-b1r2/`, `runs-b1r3/` (CSV từng epoch + instance), `epoch-probe/probe.go`.
## 8. Thử HIL trên Jetson (2026-12-03) — chặn ở hạ tầng

SSH `root@100.80.1.14` OK: `sanslabthayvinh`, `aarch64`, 4 core. Có sẵn
`/home/long/c3-e2e/gwingest-arm64`; `-h` xác nhận `-epoch-out`, `-db`, `-ccpu`, `-rcmd`,
`-broker-in`, `-broker-out`, `-duration`, nhưng **không có flag probe** (`+0,05 core`).

Chặn: không có MQTT broker trên Jetson, homeserver hay laptop (`mosquitto` không tồn tại,
`ssl://100.89.132.84:8883` refused, không có server cert/key). `validateTLSBrokerURL`
từ chối `tcp://`, nên không thể dựng broker plain TCP. Vì vậy không có ACK/committed thật,
và không có cách tiêm probe vào `gwingest` mà không sửa Phase A (đang frozen).
**B1 HIL: NOT RUN**, không phải FAIL.

## 9. R4 thăm dò (không đăng ký, đã bị loại)

Thêm `coalesced_E` vào trial và thử điều kiện `ΔcoalFrac ≤ 0`: T1 **4/11**, chỉ 1 enable,
0 FP, 7 FN — coalescing tăng ở cả trace thắng lẫn thua nên không tách được. Không đăng ký,
không dùng làm kết quả; ghi lại để lần sau không thử lại hướng này.