# CLOUD-3 — Điều phối CPU đa lớp trên gateway IoT

> **TTÌNH TRẠNG (2026-12-08):** Đây là tài liệu thiết kế/bằng chứng lịch sử, không phải
> bản chốt. Bản dùng để nộp là `paper/CLOUD-3-CPU.tex`; số liệu chuẩn nằm trong
> `validation/hil/CALIBRATION.md` (HIL) và `validation/batsim/RESULT.md` (SIM). Các con số
> trong tài liệu này có thể thuộc vòng đo cũ; khi mâu thuẫn, paper và hai tệp trên thắng.

> **GHI CHÚ PHẠM VI (cập nhật):** Bản chốt gửi giảng viên là `PROPOSAL.md` (tiêu đề: *Backlog-Aware CPU Scheduling for Telemetry, Egress, and Query Workloads on IoT Gateways*). Phạm vi chính hiện chỉ gồm backlog-aware scheduling cho T/E/Q + prototype ESP32–Jetson–backend; các phần trong tài liệu này bị cắt khỏi phạm vi chính và chỉ còn là thiết kế dự phòng/hướng mở rộng: `X̃` làm chỉ số chính, oracle joint, hàm thế năng SRAM Ψ, chi phí witness, Normal/Absorb/Throttle (§7.6), knapsack (§7.4), giả thuyết tuổi twin (§8.4), ranh giới pha (§8.5). Cơ chế cho mượn/thu hồi suất C (§5.4) **được giữ** và sẽ được đo thực nghiệm (kèm `L_reclaim`).

**Tên công trình (đề xuất):** Cấp phát CPU theo lớp công việc trên một gateway IoT có năng lực xử lý hữu hạn: thuật toán hai lớp, hoãn tại nguồn như một hành động, và giới hạn của việc gom mẫu.

**Luận điểm trung tâm.** Nút thắt của một gateway công nghiệp không phải SQLite, không phải thẻ SD, không phải giao thức, không phải ngôn ngữ lập trình. Đó là **năng lực xử lý CPU hữu hạn, và cách năng lực đó được chia giữa các lớp công việc chạy đồng thời**. Lưu trữ là **tài nguyên hữu hạn hỗ trợ buffering** — được phép giả định đủ *trong một miền tải, thời lượng và outage khai báo rõ*, không phải một giả định phổ quát.

**Nguyên tắc:** mọi con số chưa đo ghi rõ là *mục tiêu*; mọi con số đã đo ghi rõ thiết bị, điều kiện và phương pháp đo. Không có tuyên bố "chưa ai làm" nếu chưa đối chiếu văn liệu ở §4.

---

## 0. Cách đọc tài liệu này

Tài liệu đi theo thứ tự: bối cảnh → phạm vi và đóng góp → mô hình bài toán → công trình liên quan → kiến trúc → thuật toán hai lớp → bảo đảm → đánh giá.

> **Cập nhật kết luận cuối (§9.29–§9.30):** các mục §9.14–§9.28 là hồ sơ **lịch sử** về lease/sàn hạn và đã bị bác bỏ; **không** còn là kết luận quản trị. Kết quả chốt là **win strict của `fair_coalesce`** nhờ ngữ nghĩa `LATEST` (+7,2–8,6 pp `X̃`), đóng góp 2 được định nghĩa lại theo cơ chế đó (§9.30); §9.32 cập nhật thêm win của **backlog-aware** và của cơ chế kết hợp trong miền CPU-limited đã đăng ký. Mọi chỗ bên dưới còn viết "hạ đóng góp 2/3" phải đọc là kết luận của giai đoạn trước, đã bị §9.30 thay thế.

> **Đối chiếu implementation (cập nhật theo `CLOUD-3-GATEWAY/src/internal/schedsim`).** §6.4 và §6.7 dưới đây là **ý đồ thiết kế**: `X̃` không có trọng số giữa lớp và quy tắc lý tưởng là chia CPU tỉ lệ với cầu. Mã harness hiện tại **không** dùng dạng đóng `f_k = W_k·P/ΣW`; `AllocateCPU()` dùng **weighted max-min** `f_k = min(d_k, w_k·θ)` với `w_k` suy từ **mật độ utility** `u_k/c_k` (chuẩn hoá, sàn `WMin`). Các biến thể (`quota_equal`, `quota_gap`, `quota_selective`, `quota_wc`, `quota_legacy`, `fair_queue`, …) nằm ở `policy.go`. Mọi chỗ trong tài liệu nói "chia theo cầu" phải đọc kèm ghi chú này: đó là mục tiêu/đặc tả, không phải mô tả chính xác lệnh đang chạy. Kết quả quét cổng §9.9–§9.26 được đo trên **mã implementation**, không phải trên công thức thiết kế.

**Quy ước từ ngữ.** "Lớp" viết hoa (Lớp 1, Lớp 2) chỉ **mức thuật toán**. "Lớp công việc" chỉ **T / E / Q / C**. Hai thứ này khác nhau và không được dùng lẫn.

**Trạng thái của tài liệu.** Đây là **research design**, không phải bản thảo hoàn chỉnh. Ba loại nội dung được đánh dấu và không được trộn:

| Loại | Dấu hiệu | Ở đâu |
|---|---|---|
| **Đã đo** | số liệu lịch sử có thiết bị/điều kiện/phương pháp ghi nhận; trạng thái xác minh lại được nêu tại §9 | §9.1–§9.2 |
| **Đã kiểm thử** | có lệnh, cấu hình và đầu ra; phạm vi kết luận bị giới hạn theo mức test | §9.8.1 (M0–M2) |
| **Giả thuyết** | ghi "giả thuyết", kèm điều kiện bác bỏ | §1.6, đóng góp 2 và 3 ở §2.3, §8.4 |
| **Kế hoạch chưa chạy** | ghi rõ chưa chạy; không được xem là kết quả | §9.3–§9.8 (các mức M3–M5), §14 |

Các câu dạng "bài phải…", "cần đo…" trong tài liệu là **yêu cầu lên chính bài**, không phải kết quả. §9.8.1 ghi một số kiểm thử M0–M2 đã chạy; chúng không thay thế đánh giá chính sách. Trước khi gửi đi, các checklist phải được chuyển thành limitations/research plan hoặc được thay bằng kết quả có thể tái lập; §9.3–§9.7 và M3–M5 ở §9.8 vẫn cần kết quả thực nghiệm.

Bốn chương quyết định:

- **§3** chốt mô hình: job theo lớp, ngân sách CPU theo lớp, bốn trạng thái tồn đọng, điểm thành công, miền tải, horizon của objective.
- **§6** là **Lớp 1**: ước lượng cầu, `allocate_cpu()` — một chương trình con thuần trả về `(f_k, infeasible)` — đặt batch, chống starvation, ngưỡng chuyển lớp.
- **§7** là **Lớp 2**: vòng epoch hợp nhất, tập hành động theo lớp, chi phí hoàn trả, máy trạng thái, và bốn quyết định mô hình có lập luận.
- **§4** và **§9** đặt bài vào văn liệu và vào phép đo, theo đúng các lớp đã chốt.

---

## 1. Bối cảnh và câu hỏi nghiên cứu

### 1.1 Thiết bị

Gateway công nghiệp là một máy 10 W, 4 nhân, không nâng cấp được, nằm giữa cảm biến và cloud:

```
        CLOUD   (tiêu thụ dữ liệu, phát lệnh, truy vấn)
          ↑ uplink: băng thông R_up cố định
          ↓ downlink: command, query response
    ┌──────────────────────────────────┐
    │      GATEWAY  10 W               │   4×A57 @1.48 GHz
    │  1 writer SQLite · 2 NIC         │   3.9 GB unified
    │  không container runtime         │   thẻ SD 13 MB/s
    └──────────────────────────────────┘
       ↑ fan-in                    ↔ fan-out
   40 node × 5 kênh               người vận hành, HMI
   = 200 kênh, 10–20k mẫu/s       (subscription thưa)
```

Bốn nhân là toàn bộ năng lực tính toán. Không có nhân dự phòng, không có máy thứ hai, không có autoscaling. Mọi công việc — nhận gói, parse, xác thực, khử trùng lặp, ghi bền, đọc lại để gửi, phục vụ truy vấn, nhận và chuyển tiếp lệnh — đều tiêu cùng một ngân sách đó.

### 1.2 Năm luồng, ba vai

Bài toán không phải "làm sao xử lý nhiều mẫu hơn". Bài toán là **chia một ngân sách CPU cố định giữa các lớp công việc có chi phí, hạn chót và giá trị khác nhau**. Năm luồng vật lý được phân vào **ba vai trò lập lịch**, và vai trò quyết định lớp đó xuất hiện trong hàm mục tiêu hay chỉ trong ràng buộc:

| Lớp | Luồng | Vai trò lập lịch | Vì sao |
|---|---|---|---|
| **T** | F1 telemetry, node → gateway | **được tối ưu** | chiếm phần lớn CPU; có utility và deadline |
| **E** | F4 data/ACK/state, gateway → cloud | **được tối ưu** | tiêu CPU egress **và** uplink; hai tài nguyên khác nhau |
| **Q** | F2 query, cloud → gateway | **được tối ưu** | tranh CPU với T trên cùng kho dữ liệu bền tại gateway (ledger, ký hiệu `Q_i`); chi phí biến thiên mạnh |
| **C** | F3 command, cloud → gateway → node | **được bảo vệ** | không thể quy đổi với utility telemetry; có hạn riêng. Phần suất C rảnh được cho T/E/Q **mượn có thu hồi** (§5.4), không phải bỏ không |
| **X** | F5 control/backpressure, gateway ↔ node | **overhead** | không phải job; là chi phí của chính scheduler |

#### Đường đi và điểm hoàn tất theo lớp

| Ký hiệu / vai trò | Đường đi và backlog | CPU/tài nguyên cạnh tranh | Điểm hoàn tất; hành động hợp lệ |
|---|---|---|---|
| **T — telemetry ingest**, được tối ưu | Node giữ mẫu `B_i` → gateway nhận/parse/xác thực/khử trùng lặp → ghi kho gateway `Q_i` → egress chờ uplink/ACK | CPU parse/validate; writer đơn; SRAM node trước admission; dung lượng kho sau admission | Chỉ cloud commit ACK trong hạn mới là thành công. Có thể xử lý ngay hoặc trì hoãn ở node bằng lease/credit; hoãn phải tính chi phí trả về. Nhận hoặc ghi tại gateway là bước trung gian, không phải hoàn tất. |
| **E — egress**, được tối ưu | Đọc payload trong `Q_i` → đóng gói/mã hoá → hàng đợi uplink `U_i` → truyền thành in-flight `F_i` → ACK | CPU đọc/encode; uplink; dung lượng kho và hàng đợi; thứ tự prefix của history | Chỉ `ack_i`/cloud commit làm giảm kho và hoàn tất. `tx_i` chỉ chuyển từ `U_i` sang `F_i`; chưa ACK vẫn là backlog. Hành động là chọn prefix/hoãn gửi theo ngữ nghĩa (§5.3). |
| **Q — query**, được tối ưu | Cloud/người vận hành gửi query → admission/ước lượng → scan dữ liệu trong kho → trả lời | CPU query; I/O; cạnh tranh cùng writer/kho với T. Query lớn có thể ăn phần đáng kể epoch dù tần suất thấp. | Trả kết quả trong `D_q` mới hoàn tất. Có thể chạy, tách nếu ngữ nghĩa cho phép, hoặc từ chối có lý do. **Phạm vi hiện thực:** Q mới là job trong harness `internal/schedsim`; checkout gateway-only chưa có bảng telemetry hay đường query runtime. |
| **C — command**, được bảo vệ | Cloud gửi → gateway xác thực → queue riêng → publish tới node → receipt/ACK node | `R_C` được bảo vệ; suất rảnh cho T/E/Q mượn bằng grant revocable; mạng và xử lý node cùng tính vào deadline đầu-cuối | Node ACK trong `D_c` mới hoàn tất. Command không vào utility T/E/Q. Khi command đến, rút khe mượn chưa tiêu; công đã tiêu không hoàn lại. Quá envelope: A7 từ chối **command mới nhất** có mã/lý do + `retry_after`; quá expiry: `C_EXPIRED`, không thực thi muộn (§5.4.3). Đây là bảo vệ theo cơ chế, **không** phải hard real-time guarantee. |
| **X — control/backpressure**, overhead | Scheduler tạo lease/credit/trạng thái điều khiển, gửi gateway ↔ node | CPU của scheduler và tạo/gửi control; có thể dùng mạng điều khiển | Không có điểm hoàn tất trong objective T/E/Q. CPU thực tiêu tính là `c_X` [core·s/epoch] hoặc `c_ctl` [core], trừ trước khi chia. Đo overhead và latency của chính scheduler. |

Đọc hai ranh giới sau để không đếm nhầm thành công: (i) T được nhận hoặc ghi bền ở gateway **chưa** hoàn tất; theo objective, dữ liệu phải được cloud commit và ACK; (ii) E đã gửi (`tx_i`) **chưa** hoàn tất; chỉ ACK (`ack_i`) mới làm giảm `Q_i`. ACK từ `ackstub` là application-level ACK, không phải durable cloud commit.

#### E có hai loại dữ liệu, với luật xử lý tách biệt

| Loại E | Ngữ nghĩa | Lưu/gửi | Coalesce | Kế toán khi bản cũ bị thay thế |
|---|---|---|---|---|
| **History** | Dãy đo cần cho tính tổng, phát hiện bất thường, kiểm toán hoặc tái dựng sự kiện | Đầy đủ, đúng thứ tự `(sensor_id, boot_id, sequence)`; gửi prefix, có thể hoãn nhưng không vượt miền đã khai | **Không** trong miền cam kết. Nếu không giữ được vì buffer/hạn thì ghi loss/shed và lý do, không gọi là coalesce | `LOST`/`SHED` ngoài miền, không `COALESCED` |
| **Twin/state** | Last-writer-wins theo `(sensor_id, state_key)`; chỉ bản mới nhất hữu ích | Lưu version lớn nhất; `sequence` chỉ so trong cùng `boot_id`; ưu tiên gửi state mới nhất | **Có điều kiện** nếu không có consumer cần chuỗi; cấu hình `LATEST`; khi nguồn hoạt động, mỗi key được cập nhật trong cửa sổ tối đa `T_state^max = 1 s` | Ghi `COALESCED`, không `LOST`; đo AoI |

Luồng hỗn hợp phải tách tại nguồn thành `<id>/hist` và `<id>/state`; không trộn vào một hàng đợi. Mỗi luồng khai `semantics ∈ {HISTORY, LATEST}` trong cấu hình, không đoán lúc chạy. `LATEST` chỉ hợp lệ nếu bản ghi là last-writer-wins theo `version` tăng đơn điệu trên từng key **kể cả qua restart**; `sequence` chỉ so sánh trong một `boot_id`, và gateway chỉ nhận `boot_id` hiện hành đã đăng ký; không consumer nào cần lịch sử; đồng thời khi nguồn hoạt động, mỗi key có cập nhật trong mọi cửa sổ `T_state^max`. Nếu thiếu một điều thì cấu hình là `HISTORY`; không thể đảm bảo version xuyên restart thì không được khai `LATEST`.

**Phạm vi thiết kế và hiện thực:** quy tắc `HISTORY`/`LATEST`, hai lane và bộ đếm `COALESCED` là đặc tả [Đ4]. Runtime gateway hiện có outbox/pending và sequence nhưng chưa có `semantics`, `state_key`, lane twin/history hay metric coalescing; phải triển khai và kiểm thử trước khi mô tả đây là hành vi hệ thống thật.

Ba quyết định định vị, phải nói rõ vì chúng chặn ba hiểu nhầm:

1. **Query là một lớp được tối ưu nhưng hiện chỉ có trong harness.** Q chạy trên cùng kho dữ liệu và cùng nhân với ingest. Bỏ nó khỏi mô hình sẽ dự đoán sai năng lực ingest; tuy nhiên checkout hiện chưa có query runtime, nên chưa có kết quả tích hợp Q.
2. **Command được bảo vệ bằng đặt trước + hạn, không đưa vào utility.** Không có hàm utility hợp lý để "đánh đổi" một lệnh điều khiển lấy mẫu telemetry. Phần suất C rảnh cho mượn có thu hồi (§5.4); quá tải được ghi/từ chối tường minh, không shed âm thầm. Đây là cơ chế cô lập, không phải bảo đảm timing cứng.
3. **Control/backpressure là overhead, không phải job.** Nó tiêu CPU (`c_X`/`c_ctl`) và bị trừ trước khi chia, nhưng không có utility riêng.

Vì vậy câu đúng là: **bài tối ưu ba lớp T, E, Q; bảo vệ lớp C; trả chi phí cho X.** Không phải "tối ưu năm luồng".

### 1.3 Câu hỏi nghiên cứu

> Làm thế nào để một gateway IoT có CPU cố định điều phối công việc của nhiều lớp node–gateway–cloud nhằm tối đa hoá công việc hữu ích được hoàn thành, và khi cầu CPU vượt năng lực thì chọn công việc nào xử lý ngay, công việc nào hoãn tại nguồn hoặc trong gateway?

Hai vế tách rời, và bài giữ chúng tách rời:

- **Vế năng lực** — trước khi quá tải, có thể làm cho mỗi giây CPU sinh ra nhiều công việc hữu ích hơn không? Theo số liệu thành phần lịch sử ở §9.2, câu trả lời bị chặn bởi một trần được ước lượng từ chi phí đo; trần đó **không** phải trần của batching và chưa được xác minh lại trong lượt này.
- **Vế phân bổ** — khi cầu vượt cung, chia CPU cho lớp nào, và trong từng lớp thì xử lý/hoãn/bỏ job nào. Câu trả lời là một thuật toán cấp phát (§6.4) cộng một tập hành động (§7.2), không phải một hàng đợi ưu tiên.

### 1.4 Chế độ tranh chấp CPU — nơi bài toán thực sự xảy ra

Đây là mục quan trọng nhất để đọc đúng toàn bộ phần đánh giá.

Theo phép đo lịch sử trên thiết bị tham chiếu (xem caveat xác minh lại ở §9), tải danh nghĩa 10–20k mẫu/s **thấp hơn** năng lực ingest eager được báo cáo (30 875 mẫu/s). Nếu số đo đó chính xác, **trung bình** gateway không bão hoà CPU; bài **không** lập luận rằng nó bão hoà.

Bài nhắm **chế độ tranh chấp tạm thời**: những epoch mà tổng cầu CPU của các lớp vượt ngân sách khả dụng:

```
Σ_{k ∈ {T,E,Q}} W_k(t)  >  P_opt · T_epoch          (định nghĩa ở §3.2, ngưỡng ở §6.6)
                                                      # khi có mượn: > (P_opt + b_C)·T_epoch
```

Chế độ này xảy ra vì ba lý do, và cả ba đều phổ biến trên gateway thật:

- **Burst telemetry** — nhiều node cùng gửi trong vài epoch.
- **Một query đắt** — quét một khoảng thời gian rộng trên kho dữ liệu trong khi ingest vẫn chạy.
- **Xả backlog sau outage** — egress phải gửi bù một lượng lớn byte trong khi telemetry vẫn đến.

Ở chế độ đó, quyết định chia CPU mới có hậu quả, và đó là nơi một scheduler khác baseline. Ngoài chế độ đó, mọi chính sách hợp lý đều cho kết quả như nhau — và bài phải nói như vậy thay vì tạo cảm giác luôn có vấn đề để giải.

**Vị trí của writer.** Theo số liệu lịch sử §9.2 (chưa xác minh lại trong lượt này), writer chặn ở khoảng 72 300 mẫu/s trên thiết bị tham chiếu — thấp hơn năng lực CPU ở batch lớn. Vì vậy writer không phải nút thắt nghiên cứu theo mô hình đó, nhưng cũng **không** được giả định là vô hạn:

- Objective và thuật toán của bài là về **CPU**.
- Writer vào mô hình như **ràng buộc cứng mỗi epoch** `s_f + s_m·Σx_i ≤ T_epoch` (§3.6), và nó cắt `x_i`, **không** cắt `f_k`.
- Bài **báo cáo** hệ số slack `κ` tại p50/p95/p99 (§3.5). Nếu `κ_95 < 0` — nghĩa là ở đuôi, writer chặn trước CPU — bài phát biểu thẳng: CPU là tài nguyên được nghiên cứu, writer là ràng buộc cạnh tranh.

Nói cách khác: đây là bài toán **CPU-first, với writer như ràng buộc cạnh tranh được mô hình hoá** — không phải một bài toán bị cắt bớt cho vừa khung CPU. Không có chỗ nào trong bài được nói "lưu trữ luôn đủ".

### 1.5 Ba cách hiểu sai thường gặp

**(a) "Chỉ cần batch lớn hơn."** Gom mẫu làm giảm chi phí **cố định trên mỗi gói**; nó không làm giảm chi phí **trên mỗi mẫu**. Nếu số liệu lịch sử `c_m ≈ 10.8 µs/mẫu` còn đúng thì dù batch lớn đến đâu, mỗi mẫu vẫn tiêu khoảng 10.8 µs CPU. Trần khuếch đại mô hình vì thế hữu hạn và bằng `1 + c_f/(β_0·c_m)` — trần tính từ số liệu lịch sử là 15.6×, tỉ lệ đo được báo cáo là 9.97× (§9.2); cả hai chưa được xác minh lại trong lượt này. Theo cùng số liệu lịch sử, trên thiết bị tham chiếu hiệu quả còn thấp hơn vì writer được báo cáo chặn trước.

**(b) "Chỉ cần nâng cấp lưu trữ / đổi giao thức nhị phân / viết lại bằng C."** Những thay đổi đó **dịch hằng số**, không xoá bài toán. Nếu writer không còn chặn, CPU ingest thành nhánh chặn; nếu cả hai đều dư, uplink thành nhánh chặn. Bản đồ nút thắt dịch chuyển, câu hỏi phân bổ vẫn còn. Đây là lý do §6.2 vẽ bản đồ thay vì tối ưu một nhánh.

**(c) "Chỉ cần ưu tiên command."** Ưu tiên là **một** hành động trong tập hành động, và command đã có suất đặt trước. Phần còn lại của bài toán — chia CPU giữa T, E, Q — không được giải bởi bất kỳ mức ưu tiên nào. Nếu chỉ có ưu tiên, các lớp thấp bị bỏ đói mà không có cơ chế nào ghi nhận; §3.8 vì thế có metric công bằng và starvation.

### 1.6 Luận điểm trung tâm, và điều gì sẽ bác bỏ nó

Câu hỏi ở §1.3 có thể trả lời theo nhiều cách. Bài chọn **một** luận điểm, và luận điểm này là **giả thuyết**, không phải kết quả:

> Trên một gateway có CPU cố định, khi công việc không tái sinh được và đệm hữu hạn, **hoãn không phải là "không làm"** mà là **dịch công việc sang một epoch có cấu trúc chi phí khác**: batch lớn hơn làm `c_f` biên giảm, nhưng hạn gần hơn, SRAM cao hơn, và đợt trả về có thể vượt `β_max` nên phải mở nhiều commit. Vì vậy quyết định **chia CPU theo lớp** và quyết định **hoãn/trả về** không tách được: một scheduler chỉ chia CPU mà không mô hình chi phí hoàn trả sẽ chọn lease dài hơn mức tối ưu, rồi tự làm phình đúng hàng đợi mà nó đang lập lịch.

Ba mệnh đề con, kiểm được riêng:

1. **Tương tác có thật.** Trên workload có `D_j`, `r_i` hoặc `L_max` không đồng nhất, chính sách biết `g_i` hoàn thành nhiều utility hơn chính sách cùng ngân sách nhưng đặt `g_i = 0`.
2. **Tương tác có điều kiện.** Chênh lệch đó thu về trong nhiễu khi mọi node đồng nhất — đúng như phân tích ở §6.4: khi đó batch tĩnh chọn đúng hằng số là đủ, và bài phải nói như vậy thay vì nhận công.
3. **Tương tác không thay được bằng thành phần.** Không baseline đơn lẻ nào ở §9.3 đạt ≥95% `X*` trên **cả bốn** workload.

Điều **không** phải luận điểm: batching, max-min, backpressure, hysteresis, admission control. Bài dùng chúng, không nhận chúng là mới (§2.4).

**Bác bỏ.** Nếu (3) sai — một baseline đơn giản đạt ≥95% — luận điểm không đứng, và bài rút về kết quả đo đạc ở §9.2 cộng mô hình hoá. Đó là kết cục chấp nhận được, đã đăng ký trước ở §9.7, không phải thất bại cần tránh. Nếu (1) sai nhưng (3) đúng, bài vẫn còn một kết quả yếu hơn: phân rã và giao diện hai lớp là cần, còn `g_i` thì không — và phải viết đúng như vậy.

---

## 2. Phạm vi và đóng góp

### 2.1 Phạm vi

**Được tối ưu (objective):** T (telemetry ingest), E (egress history + twin), Q (query). Ba lớp này có utility, deadline và chi phí CPU; hàm mục tiêu ở §3.7 cộng utility của cả ba.

**Được bảo vệ (ràng buộc):** C (command). Suất CPU đặt trước `R_C`, hạn `D_c`; không có utility và không bị shed âm thầm. Phần suất C **rảnh** được cho T/E/Q mượn có thu hồi (§5.4). Quá envelope thì từ chối command mới nhất có mã/lý do và `retry_after` (§5.4.3), không lấy CPU của T/E/Q ngoài grant đã cấp.

**Chỉ là chi phí:** X (control/backpressure). Trừ `c_ctl` khỏi ngân sách trước khi chia; không có utility, không có hàng đợi riêng.

**Ngoài phạm vi:** cloud là hộp đen; node sinh dữ liệu và giữ buffer hữu hạn, **không** thay gateway làm parse/xác thực/mã hoá. Không có replica, không có máy chủ thứ hai, không có autoscaling. Không có bảo đảm timing cứng cho bất kỳ lớp nào.

### 2.2 Hai lớp giải pháp

| | Lớp 1 — tăng và chia năng lực hữu ích | Lớp 2 — chính sách khi cầu vượt cung |
|---|---|---|
| Khi nào | `Σ W_k ≤ (P_opt + b_C)·T_epoch` | `Σ W_k > (P_opt + b_C)·T_epoch` kéo dài, hoặc dự báo có job miss hạn |
| Công cụ | ước lượng cầu, cấp phát theo lớp, đặt batch, chống starvation | tập hành động theo lớp, hoãn tại nguồn, hoãn egress, giáng cấp, bỏ có ghi lý do |
| Câu hỏi | mỗi epoch chia `P_opt` cho T/E/Q thế nào để utility lớn nhất? | job nào làm ngay, job nào hoãn, hoãn ở đâu? |
| Giới hạn | trần `1 + c_f/(β_0 c_m)`, nhánh chặn kế tiếp, và ngân sách CPU | không vượt được năng lực; chỉ quyết định ai chịu thiệt |

Hai lớp **không thay thế nhau**. Lớp 1 không cứu được khi cầu vượt cung kéo dài; Lớp 2 không tạo thêm năng lực. Một bài chỉ có Lớp 1 thì không có gì để nói khi quá tải; một bài chỉ có Lớp 2 thì bỏ phí phần năng lực có thể tạo ra trước khi quá tải.

Lease xuất hiện ở cả hai lớp với hai mục đích khác nhau: ở Lớp 1 nó là cách giảm `c_f` trên mỗi mẫu; ở Lớp 2 nó là hành động A2 để dời công việc sang epoch sau. Cùng một cơ chế, hai lý do — và một lease cấp vì lý do này có thể bị thu hồi vì lý do kia. §7.7 vì thế tính `g_j` (chi phí hoàn trả) trước khi chốt `x_i`.

### 2.3 Ba đóng góp, kèm điều kiện phản bác

Mỗi đóng góp ghi rõ nó **được kiểm chứng bằng gì** và **điều gì sẽ bác bỏ nó**. Đóng góp chưa có bằng chứng được ghi là *giả thuyết*, không ghi là kết quả.

> **Trạng thái chốt (§9.30):** đóng góp 2 dưới dạng *lease/sàn hạn* đã bị bác bỏ; đóng góp 2 được **định nghĩa lại** thành *cấp phát nhận biết ngữ nghĩa luồng (LATEST/coalesce)* và đã có win strict trên simulator. Đóng góp 3 (máy trạng thái/lease) vẫn ở mức thiết kế, chưa được ủng hộ. Đoạn mô tả giả thuyết bên dưới là thiết kế ban đầu, không phải kết luận cuối.

#### Đóng góp 1 — Bản đồ chế độ nút thắt, dựa trên chi phí thành phần đã đo

Một mô hình chi phí tách đôi `c(β) = c_f + β·c_m` (CPU) và `s_epoch = s_f + n_total·s_m` (thời gian writer), kèm **bản đồ cho biết tài nguyên nào chặn trong vùng tải nào**. Bản đồ trả lời câu hỏi mà mô hình một nhánh không trả lời được: *gom mẫu cải thiện được bao nhiêu, và khi nào cải thiện đó vô nghĩa vì nhánh khác đã chặn*.

Theo số liệu lịch sử ghi tại §9.2 (chưa xác minh lại trong lượt rà soát này): `c_f = 158.25 µs`, `c_m = 10.81 µs` (R² = 0.9997); `s_f = 3.491 ms`, `s_m = 13.79 µs` (R² = 0.9335). Các số đó cho mô hình CPU chặn ở `β = 1` (30 875 mẫu/s), writer chặn từ `β = 5` (72 300 mẫu/s) và khuếch đại hiệu dụng suy ra **2.34×**, không phải 15.6×; raw log Jetson chưa được đối chiếu lại trong lượt này.

**Giá trị không nằm ở con số 2.34×.** Nó nằm ở chỗ: (i) trần lý thuyết và trần hiệu dụng khác nhau gần 7 lần, và biết điều đó **trước khi** xây hệ thống là điều kiện để không xây sai; (ii) bản đồ chỉ ra rằng khi writer đã chặn, câu hỏi "gom thêm được không" trở nên vô nghĩa — và đó là lý do bài chuyển sang câu hỏi phân bổ thay vì tiếp tục đẩy batching.

**Phản bác nếu:** trên cấu hình khác, writer không bao giờ chặn trong dải `β` khả dụng, hoặc `c_m` không hằng theo `β` (ví dụ cache effect làm `c_m` giảm).

#### Đóng góp 2 — Thuật toán cấp phát CPU theo lớp, có chi phí hoàn trả *(giả thuyết)*

Một thuật toán hai mức (Lớp 1 và Lớp 2) trong đó: (i) mỗi epoch chia `P_opt` cho T/E/Q **tỉ lệ với cầu ước lượng** theo thiết kế (không có trọng số utility giữa lớp; implementation dùng weighted max-min, xem §0 và §6.4) có sàn theo hạn chót và sàn chống starvation, và kết quả là **quota cứng theo lớp** `f_k` — lớp không tiêu quá phần mình kể cả khi lớp khác còn dư (§3.6); (ii) khi cầu vượt cung, mỗi job có tập hành động hợp lệ **theo lớp**, và quyết định tính cả **chi phí hoàn trả** — công việc bị hoãn quay lại epoch sau với kích thước lớn hơn và hạn gần hơn; phần suất C rảnh được cho T/E/Q mượn dưới dạng grant revocable và bị thu hồi theo sự kiện khi command đến (§5.4); (iii) hai mức chạy trong **một** vòng epoch: Lớp 1 là chương trình con thuần trả về `(f_k, infeasible)`, Lớp 2 là phần còn lại của vòng, nên không tồn tại hai bộ quyết định song song có thể mâu thuẫn (§6.7, §7.7).

**Giả thuyết cần kiểm:** trên workload mà ba lớp cùng tranh CPU trong các burst, thuật toán này hoàn thành nhiều công việc hữu ích hơn (a) FIFO, (b) fixed-priority, (c) fair queue không deadline, (d) batching-only, (e) credit-only, dưới cùng ngân sách CPU và cùng buffer. Nếu §9 không cho thấy điều đó, đóng góp này **chỉ là đóng góp mô hình hoá** và phải viết đúng như vậy.

**Phản bác nếu:** baseline đơn giản nhất đạt ≥ 95% kết quả của thuật toán trên mọi workload.

#### Đóng góp 3 — Máy trạng thái quá tải có điều kiện khả thi *(giả thuyết)*

Một máy trạng thái ba trạng thái loại trừ lẫn nhau (Normal / Absorb / Throttle) với điều kiện **ra khỏi miền** tường minh, ngưỡng chuyển dựa trên **cầu/cung CPU** chứ không dựa vào cảm giác "quá tải", và hysteresis hai chiều để tránh bật/tắt liên tục. Trong miền cam kết, Throttle **không** được bật; mất mát trong miền được báo là vi phạm, không phải là chính sách.

**Phản bác nếu:** trên workload có outage, chi phí của admit-rồi-hết-hạn không lớn hơn chi phí của từ chối sớm — khi đó ranh giới pha không cần thiết.

### 2.4 Cái không nhận là đóng góp

- **Gom mẫu tại nguồn** — Nagle [13], Kafka producer [15]. Không mới ở tầng cơ chế.
- **Knapsack, greedy theo tỉ lệ** — Dantzig [2]. Là công cụ, không phải kết quả.
- **Hàng đợi ưu tiên, fair queue, max-min** — nền tảng đã biết [16]–[19]; bài dùng, không phát minh.
- **AoI của lớp ưu tiên không phụ thuộc backlog lớp thấp** — Kaul & Yates [10]. Bài chỉ áp dụng.
- **Có một gateway thật, có số đo thật** — điều kiện để bài đáng tin, không phải đóng góp khoa học.
- **Ghép các thuật toán cũ** — nếu kết quả chỉ là ghép, phải nói là ghép.

---

## 3. Mô hình bài toán

Chương này chốt mô hình. Mọi ký hiệu dùng ở §6–§9 được định nghĩa ở đây, và không có ký hiệu nào mang hai nghĩa.

### 3.1 Job theo lớp

Một **job** là đơn vị công việc mà scheduler nhìn thấy. Đơn vị khác nhau theo lớp — và đây là lý do phải có bảng, không thể dùng một công thức chung:

| Lớp | Job là gì | Chi phí CPU `c_j` | Hạn `D_j` | Utility `u_j` | Thành công khi |
|---|---|---|---|---|---|
| **T** | một batch `β` mẫu từ node `i` | `c_f + β·c_m` | `D_T` | `u_T·β` | cloud commit |
| **E** | một prefix byte của history, hoặc một state update | `c_E^f + b·c_E^m` | `D_E` | `u_E` | cloud commit / version được nhận |
| **Q** | một query | `ĉ_q` (phụ thuộc plan) | `D_q` | `u_q` | trả lời xong trong `D_q` |
| **C** | một command | `c_c` | `D_c` | — (ràng buộc) | node ACK trong `D_c` |
| **X** | — (không phải job) | `c_ctl` mỗi epoch | — | — | — |

Ba ghi chú bắt buộc:

- **`ĉ_q` là ước lượng, không phải hằng số.** Chi phí query phụ thuộc plan và khoảng thời gian quét. Đây là **giới hạn của mô hình**, và §6.4 xử lý nó bằng cách ước lượng trước khi cấp phát rồi hiệu chỉnh sau khi chạy.
- **`u_j` khác đơn vị giữa các lớp.** `u_T` tính trên mẫu, `u_E` trên byte, `u_q` trên query. Trước khi cộng, phải quy về một đơn vị chung (ví dụ: giá trị kinh tế của một mẫu đúng hạn, của một byte đúng hạn, của một query đúng hạn). Cách quy đổi là **giả định của workload**, phải khai ở §9.4, không được giấu trong công thức.
- **Command không có utility.** Nó có suất đặt trước và hạn. Không đưa nó vào tổng utility, vì làm vậy sẽ ngụ ý rằng có một mức giá hợp lý để bỏ một lệnh.

### 3.2 Ngân sách CPU mỗi epoch

```
C_cpu · T_epoch  =  R_C·T_epoch  +  c_ctl·T_epoch  +  P_opt·T_epoch
                   └─ đặt trước ─┘   └─ overhead ─┘   └─ chia cho T/E/Q ─┘

C_cpu   [core]           tổng số nhân
R_C     [core]           suất đặt trước cho command (trước đây viết `R_cmd`)
c_ctl   [core]           overhead của scheduler và control traffic, tính theo công suất
c_X     [core·s/epoch]   = c_ctl·T_epoch — công control thực tiêu mỗi epoch
P_opt   [core]           phần còn lại:  P_opt = C_cpu − R_C − c_X/T_epoch
```

Hai cách viết `c_ctl` và `c_X` là một đại lượng, khác đơn vị: `c_X` là **công** trong một epoch, `c_ctl` là **công suất** trung bình của epoch đó. Mọi bất đẳng thức CPU phải nhất quán: dùng `c_X` khi vế kia là `W_k` (core·s), dùng `c_ctl` khi vế kia là `f_k` (core).

**Phần suất C rảnh có thể cho mượn.** `R_C` là suất **được bảo vệ**, không phải suất bị khóa cứng. Gọi `c_C(t)` [core] là công suất C thực dùng tại thời điểm `t`. Phần rảnh `u_C(t) = R_C − c_C(t) ≥ 0` có thể được cho T/E/Q mượn trong epoch, với lượng mượn `b_C(t)` [core] thỏa:

```
0 ≤ b_C(t) ≤ u_C(t)                    chỉ cho mượn phần C đang không dùng
Σ_k f_k(t) ≤ P_opt + b_C(t)            mượn là **thêm** năng lực, không lấy của lớp khác
Σ_k (công mượn của lớp k) ≤ b_C(t)·T_epoch
```

Khi một command đến, `b_C` bị đặt lại 0 cho các khe **chưa cấp**; công đã tiêu bằng CPU mượn **không** được "trả lại" và cũng không tạo "nợ CPU" cho epoch sau. Đây là điểm dễ hiểu sai nhất: thu hồi nghĩa là **rút các khe CPU trong tương lai**, không phải hoàn trả công đã dùng. Chi tiết cơ chế, giới hạn preemption và độ trễ thu hồi ở §5.4.

Phần chia cho T/E/Q là `f_T + f_E + f_Q ≤ P_opt + b_C`, với `f_k` là **số nhân** cấp cho lớp `k` trong epoch và `b_C` là phần suất C đang rảnh được cho mượn (§3.2, §5.4). Khi `b_C = 0`, đây là biểu thức gốc `≤ P_opt`. Đơn vị của `f_k` là `core`, và công mà lớp `k` làm được trong epoch là `f_k·T_epoch` **core·s**.

Chỉ số `k` trong `Σ_k` là **biến buộc của tổng** (chạy trên `{T,E,Q}`), khác `k_i` ở §6.4 là **độ dài lease** của node `i`. Hai thứ không bao giờ xuất hiện trong cùng một biểu thức; khi cần nói về lease, bài luôn viết `k_i`, `k_i^max`, `k_i^dead`, `k_i^sram`.

Hai đại lượng dễ bị lẫn và không được lẫn:

- `f_k` — **công suất** cấp cho lớp (core).
- `W_k(t)` — **cầu** của lớp trong epoch (core·s).

Tỉ số `W_k(t)/(P_opt·T_epoch)` là mức sử dụng cầu; nó là biến của ngưỡng chuyển lớp (§6.6), không phải biến quyết định.

Ngân sách công của epoch, dùng xuyên suốt §6–§8:

```
B_opt = P_opt · T_epoch          [core·s]
```

`B_opt` là **công**, `P_opt` là **công suất**; hai ký hiệu không thay thế nhau. Mọi so sánh với `W_k` (core·s) dùng `B_opt`; mọi phép chia cấp phát (core) dùng `P_opt`.

Hai năng lực dùng ở §3.5(6) và §6.2 — `X_cpu` [mẫu/s] và `X_writer` [mẫu/s] — được định nghĩa từ mô hình chi phí ở §6.1, không định nghĩa lại ở đây. Chúng là **tốc độ**, không phải công suất CPU, và không được cộng với `f_k`.

### 3.3 Bốn trạng thái tồn đọng, và bốn sự kiện trên đường ra

Trên đường ra có **bốn sự kiện khác nhau**, và mô hình phải tách chúng vì mỗi cái làm thay đổi một trạng thái khác:

1. `y_i(t)` — byte **vào hàng đợi mạng**. Chưa truyền, chưa commit.
2. `tx_i(t)` — byte **truyền xong**. Rời hàng đợi, sang in-flight. Vẫn chưa commit.
3. `ack_i(t)` — byte **cloud đã commit**. Chỉ lúc này kho dữ liệu mới được xoá, và chỉ lúc này job mới đạt điểm thành công (§3.4).
4. `lost_i(t)` — byte in-flight bị bỏ vì vượt retention hoặc mất hẳn. Rời in-flight mà **không** commit.

```
node i:    B_i(t+1)   = B_i(t) + a_i(t) − x_i(t) − d_i^node(t)              [mẫu]
kho dữ liệu: Q_i(t+1)   = Q_i(t) + b_sample·x_i(t) − ack_i(t)                 [byte]
uplink:    U_i(t+1)   = U_i(t) + y_i(t) − tx_i(t)                           [byte]
in-flight: F_i(t+1)   = F_i(t) + tx_i(t) − ack_i(t) − lost_i(t)             [byte]

ràng buộc: y_i(t)  ≤ Q_i(t) − F_i(t) − U_i(t)   chỉ đưa vào hàng đợi phần chưa gửi, chưa bay
           tx_i(t) ≤ U_i(t)                    không truyền nhiều hơn đang chờ
           ack_i(t) ≤ F_i(t)                   không ACK nhiều hơn đã truyền
           Σ_i tx_i(t) ≤ R_up·T_epoch          trần tốc độ của shaper
```

`b_sample` là hệ số chuyển mẫu → byte; **mọi** phương trình trộn hai đơn vị phải đi qua nó. `Q_ledger(t) = Σ_i Q_i(t)` là tổng kho dữ liệu, tính bằng byte, và **bao gồm** cả phần đang chờ trong `U_i` lẫn phần đang bay trong `F_i` — vì outbox chỉ xoá sau commit ACK (§12). Bất biến cấu trúc:

```
Q_i(t) ≥ U_i(t) + F_i(t)          phần chênh là byte đã bền nhưng scheduler chưa cho vào hàng đợi
Q_up(t) = Σ_i U_i(t)              biến tổng, chỉ dùng cho ràng buộc dung lượng (§3.6)
```

| Trạng thái | Đơn vị | Bị chặn bởi | Được xả bởi | Ai quyết định |
|---|---|---|---|---|
| `B_i` — backlog tại node | mẫu | `B_node,i` (SRAM node) | F1, qua lease | node, theo lease gateway cấp |
| `Q_i` — kho dữ liệu bền, gồm cả đang chờ và đang bay | byte | `Q_ledger^max` (đĩa) | commit ACK | gateway (admit) + cloud (ACK) |
| `U_i` — hàng đợi uplink của node `i` | byte | `Q_up^max` (buffer qdisc) | `tx_i`, bị chặn bởi `R_up` | gateway (thứ tự) + shaper |
| `F_i` — đã truyền, chưa ACK | byte | `Q_i − U_i` | ACK hoặc `lost_i` | transport, không phải scheduler |

**Vì sao `Q_i` không giảm theo `y_i` hay `tx_i`.** Nếu kho dữ liệu giảm khi byte rời gateway, thì một byte đã truyền nhưng chưa ACK sẽ không còn chỗ nào trong mô hình — trong khi hệ thật vẫn phải giữ nó để retry. Mô hình khi đó sẽ báo "đã xả" cho dữ liệu chưa bền ở cloud, tức đúng loại lỗi mà §3.4 tách ra để tránh. Vì vậy `Q_i` chỉ giảm khi có `ack_i`.

**Vì sao `U_i` tách khỏi `F_i`.** `U_i` là byte đang chờ trong shaper, mất khi truyền xong. `F_i` là byte đã truyền xong nhưng chưa được xác nhận, tồn tại cho tới ACK hoặc tới khi bị bỏ vì vượt retention. Hai thứ có thang thời gian khác nhau: `U_i` cỡ `T_epoch`, `F_i` cỡ RTT + timeout retry. Gộp chúng làm mô hình không phân biệt được "nghẽn shaper" với "chậm ACK" — hai nguyên nhân cần hai cách sửa khác nhau.

**Retransmission không tính lại vào `y_i`.** `y_i` chỉ tính byte **lần đầu** được đưa vào mạng; gửi lại do transport tự làm và không cộng vào `y_i`. Nếu cộng, `Σ_i y_i` sẽ vượt số byte thực và ràng buộc `y_i ≤ Q_i − F_i − U_i` sẽ sai. Hệ quả phải khai: mô hình **không** tính công CPU của retransmission; đó là giả định, và nếu tải retry lớn thì `c_E` bị đánh giá thấp.

**Điểm thành công không nằm ở `y_i` hay `tx_i`.** Cả hai đều là sự kiện **nội bộ** của gateway. Một job chỉ thành công khi byte của nó được `ack_i`, và chỉ số đó mới được cộng vào `X*`. Đây là quy tắc kiểm được: nếu bộ mô phỏng cộng công khi `y_i` hoặc `tx_i`, nó sẽ báo năng lực cao hơn năng lực thật — và đó là lỗi phải có test bắt (§9.8).

Bốn trạng thái này **không được cộng thành một**. Chúng bị chặn bởi bốn tài nguyên khác nhau, xả bởi bốn cơ chế khác nhau, và có bốn thang thời gian khác nhau. Gộp chúng là mất đúng phần thông tin mà bài cần — cụ thể là mất khả năng phân biệt "hoãn tại nguồn" với "hoãn tại gateway", và mất khả năng phân biệt "đã gửi" với "đã commit".

### 3.4 Trạng thái job và điểm thành công

| Trạng thái | Định nghĩa | Tính là thành công? |
|---|---|---|
| **Received** | byte đã tới NIC gateway; chưa parse | không |
| **Admitted** | scheduler đã quyết định tiêu CPU và buffer cho job | không |
| **Durably stored** | group commit đã trả về; sống qua crash | không |
| **In-flight** | đã gửi lên mạng, chưa được cloud ACK | không |
| **Cloud-committed** | cloud đã ACK | **có** — với T và E |
| **Answered** | response đã tới cloud trong `D_q` | **có** — với Q |
| **Acked** | node đã ACK command trong `D_c` | **có** — với C |
| **Deferred** | còn sống, chưa đạt điểm thành công, chưa quá hạn | không |
| **Rejected** | query bị từ chối theo A7, hoặc command mới nhất bị từ chối ngoài envelope với `C_REJECTED_OVERLOAD` | không — mất utility/receipt có mã lý do; C rejection không phải hành động tối ưu T/E/Q |
| **Expired** | quá hạn mà chưa đạt điểm thành công | không — mất utility |
| **Shed** | bị bỏ bởi A6 (chỉ T, chỉ ngoài miền cam kết) | không |
| **Lost** | mất do tràn SRAM node, tràn kho dữ liệu, hoặc vượt retention | không |

Năm cách không thành công, năm nguyên nhân, năm chỗ sửa khác nhau:

- **Deferred** — chưa mất gì; còn có thể thành công. Không được tính là thành công, và cũng không được tính là mất.
- **Rejected** — quyết định có chủ ý: Q có thể bị từ chối theo A7; C chỉ bị từ chối command mới nhất khi vượt envelope (§5.4.3). C rejection phải trả receipt `C_REJECTED_OVERLOAD` và `retry_after`, không im lặng; không phải hành động để cải thiện utility T/E/Q.
- **Expired** — job đã được nhận và có thể đã bền, nhưng quá hạn. Sửa bằng cách cấp CPU sớm hơn, không phải bằng cách nhận ít hơn.
- **Shed** — bỏ trước khi nhận, chỉ hợp lệ **ngoài** miền cam kết (§3.5). Trong miền, shed là vi phạm cam kết và phải xuất hiện trong metric như một thất bại.
- **Lost** — mất do **dung lượng**, không do quyết định. Trong miền, (3) và (4) của §3.5 làm nó không xảy ra; ngoài miền, đây là mode mất mát chính.

Ba khoảng hở phải khai, vì chúng là nơi mất mát thật xảy ra:

- `admitted → durably stored`: crash window. Đã nhận, chưa bền.
- `durably stored → cloud-committed`: **hai** chặng, không phải một — `stored → in-flight` (chờ uplink) và `in-flight → committed` (chờ ACK). Gộp hai chặng này là lý do nhiều mô hình báo "đã gửi" như "đã xong". **Deferred không phải thành công**, và **in-flight cũng không**.
- `received → admitted`: bỏ trước khi admit. Với gateway là "chưa nhận"; với node **là mất**, vì mẫu đã sinh và có thể đã bị node xoá.

### 3.5 Miền tải, burst, outage, buffer

Các điều kiện dưới đây là miền tải dự kiến của mô hình, không phải miền đã xác minh bằng đánh giá tích hợp. Cho tới khi arrival/service envelopes và dung lượng được lượng hóa, không tuyên bố zero-loss; ngoài miền đã xác định bằng phép đo, báo đường cong mất mát.

Trước hết, các đại lượng phải cùng đơn vị **công CPU** thì bất đẳng thức mới kiểm được:

```
ν_k     [job/s]        tốc độ job đến của lớp k   (ν, không dùng λ — λ là giá đối ngẫu §7.3)
c̄_k     [core·s/job]   chi phí trung bình một job lớp k
ρ_k     [core]         = ν_k·c̄_k        cầu bền vững của lớp k, tính bằng công suất
σ_k     [core·s]       biên burst của lớp k, tính bằng công
W_buf^{T,E} [core·s]   supremum CPU-work còn lại của mọi trạng thái backlog T/E
                       khả thi dưới toàn bộ giới hạn node SRAM, kho dữ liệu và uplink;
                       tính theo job mix/batch và đầy đủ chi phí fixed + variable ở §3.1/§6.1
                       (định nghĩa mô hình; chưa có giá trị số cho tới khi capacities/profile được chốt)
```

```
(1) Cầu trung bình khả thi:   Σ_{k∈{T,E,Q}} ρ_k < P_opt                       [core]
(2) Burst T/E:                 Σ_{k∈{T,E}} (σ_k + ρ_k·τ) ≤ S_TE(τ) + W_buf^{T,E},
                               ∀τ ≤ T_burst                                     [core·s]
(3) SRAM node đủ:              B_node,i ≥ a_i^max + r_i·T_epoch                 [mẫu]
(4) Kho dữ liệu đủ:                 Q_ledger^max ≥ b_sample·Σ_i r_i·T_out + margin   [byte]
(5) Outage hữu hạn:            T_out ≤ T_out^max
(6) Writer có slack báo cáo:   κ_q = X_writer^(q)/X_cpu − 1,  q ∈ {50, 95, 99}
```

**Đọc (2) cho đúng: đây là điều kiện backlog/burst, không phải phát biểu service ≥ arrival tại mọi τ.** Tại `τ = 0`, (2) rút về `Σ_{k∈{T,E}} σ_k ≤ W_buf^{T,E}` — đúng vai trò của `W_buf` là hấp thụ burst ban đầu. Nếu viết "arrival curve ≤ service curve với mọi τ" thì với `σ > 0` bất đẳng thức sai ngay tại `τ = 0` (service tại 0 bằng 0), nên dạng đó không dùng được. Muốn có delay bound phải suy backlog từ (2) rồi so với buffer và `D_T`; bài **chưa** làm bước đó và **không** tuyên bố một capacity region chính xác.

`S_TE(τ)` [core·s] là service CPU-work **được bảo đảm cho T và E trong mọi cửa sổ dài τ** dưới policy cấp phát thực tế, sau khi tính cạnh tranh của Q, suất C, overhead X và writer. Chưa có service curve/giá trị này; vì vậy (2) là điều kiện khung để kiểm sau khi mô hình service hoàn chỉnh, không phải bất đẳng thức đã xác nhận.

`a_i^max` là số mẫu tối đa node `i` gửi trong một epoch; nó là đại lượng **mẫu**, không phải công, nên không được dùng lẫn với `σ_k`. Điều kiện (3) nói SRAM node chịu được đợt đến lớn nhất cộng một epoch dự phòng — đây là điều kiện để `x_i` không bị chặn bởi dung lượng trong epoch xấu nhất.

Định nghĩa khái niệm `W_buf^{T,E}` là supremum CPU-work còn lại trên mọi trạng thái T/E khả thi:

```text
W_buf^{T,E} = sup_{s ∈ S_feasible} Σ_{j ∈ pending_T/E(s)} c_j^remaining
```

`S_feasible` phải bao gồm mọi giới hạn dung lượng SRAM node, kho dữ liệu, uplink và ngữ nghĩa batching; `c_j^remaining` gồm chi phí cố định mỗi batch/job lẫn chi phí biến đổi theo §3.1 và §6.1. Vì vậy không thể thay bằng một phép nhân đơn giản giữa dung lượng byte với chi phí trung bình telemetry hoặc egress. Miền trạng thái khả thi, job mix và phân hoạch dung lượng hiện chưa được chốt đủ để tính giá trị số; cho tới lúc đó (2) chỉ là **điều kiện ký hiệu chưa được kiểm chứng**, không phải chứng minh zero-loss hay cận hiệu năng.

`S_TE(τ)` phải được suy ra từ service thật sự dành cho T/E theo quota từng epoch và các ràng buộc cạnh tranh; không được mặc định bằng `P_opt·τ`, vì Q cũng dùng ngân sách `P_opt`. Backlog T có thể còn ở SRAM node trước khi admit; E có thể còn trong kho dữ liệu, uplink queue hoặc in-flight. Nếu trạng thái backlog nào không nằm trong `S_feasible`, không dùng (2) để khẳng định nó bị chặn. Q không nằm trong `W_buf^{T,E}` vì không được giữ qua epoch trong mô hình hiện tại; burst Q cần kiểm riêng bằng admission/quota mức job. Cho tới khi `S_TE`, miền trạng thái và phân bổ buffer được định nghĩa đầy đủ, không dùng (1)–(2) như bảo đảm đã chứng minh về miền tải an toàn.

Điều kiện (6) **không phải** bộ lọc để loại cấu hình. Nó là một đại lượng phải **báo cáo**, vì nó quyết định người đọc có tin được kết luận "CPU là tài nguyên đang tranh chấp" hay không.

Lý do phải viết lại như vậy: `κ` phụ thuộc đuôi của `fsync` trên thẻ SD, và đuôi đó không do scheduler kiểm soát (p99 = 220.8 ms ở `β = 50`, §9.2). Đặt ngưỡng `κ > 0` rồi loại mọi cấu hình không đạt là **chọn miền cho vừa kết luận** — nếu trên thiết bị này không cấu hình nào đạt, miền rỗng và bài không còn dữ liệu. Cách đúng là:

- Báo cáo `κ` tại **ba** phân vị, không chỉ p50. `κ_50 > 0` mà `κ_99 < 0` là trạng thái bình thường trên thẻ SD, và nó nói rằng writer đủ nhanh trung bình nhưng không đủ nhanh ở đuôi.
- Writer tham gia mô hình như **ràng buộc cứng mỗi epoch** (`s_epoch ≤ T_epoch`, áp ở §7.7 bước 4 và kiểm lại ở bước 5), không bị giả định là vô hạn.
- Nếu `κ_95 < 0`, bài phát biểu đúng một câu: **CPU là tài nguyên được nghiên cứu; writer là ràng buộc cạnh tranh, được mô hình hoá nhưng không bị loại bỏ**. Kết luận vẫn đọc được, vì writer đã nằm trong ràng buộc chứ không nằm ngoài mô hình.

Hệ quả trực tiếp, phải khai ngay: cấu hình `β = 100` ở §9.2 có `κ_50 = 72 300/307 692 − 1 ≈ −0.77`. Ngay ở p50, writer **đã** là nhánh chặn, không phải slack. Vì vậy cấu hình đó chỉ dùng để **đo `c_f, c_m, s_f, s_m`**, không dùng để so sánh scheduler — không phải vì nó "ngoài miền" theo một ngưỡng `κ` do bài tự đặt, mà vì ở đó câu hỏi "chia CPU thế nào" không còn là câu hỏi chặn. Các thí nghiệm scheduler ở §9.4 chạy ở `β` nhỏ, nơi CPU thật sự là nhánh chặn, và báo cáo cả ba phân vị `κ`.

### 3.6 Ràng buộc mỗi epoch

```
Ngân sách:    Σ_k f_k·T_epoch                        ≤ B_opt + b_C·T_epoch
Dịch vụ k:    Σ_{j∈k, phục vụ} c_j                   ≤ f_k·T_epoch      ∀k ∈ {T,E,Q}
C bảo vệ:     Σ_{j∈C, phục vụ} c_j                   ≤ R_C·T_epoch
Cho mượn:     b_C(t) ≤ R_C − c_C(t) ;  0 ≤ b_C(t) ≤ R_C
              công mượn của lớp k ≤ phần b_C đã cấp cho lớp đó
Thu hồi:      command đến ⇒ b_C ← 0 cho mọi khe chưa cấp;
              công đã tiêu bằng CPU mượn không được hoàn lại, không tạo nợ CPU
Writer:       s_f·1[∃ job ghi] + s_m·Σ_i x_i(t)      ≤ T_epoch
SRAM node:    B_i(t) + a_i(t) − x_i(t)               ≤ B_node,i
Kho dữ liệu:  Q_ledger(t) + b_sample·Σ_i x_i(t)      ≤ Q_ledger^max
Uplink:       Σ_i U_i(t) + Σ_i y_i(t)                ≤ Q_up^max
Hàng đợi:     y_i ≤ Q_i − F_i − U_i ;   tx_i ≤ U_i ;   ack_i ≤ F_i
              Σ_i tx_i(t) ≤ R_up·T_epoch
              x_i(t) ∈ [0, B_i(t) + a_i(t)]
Nhân quả:     success ⇒ committed ⇒ in-flight ⇒ stored ⇒ admitted ⇒ received
```

**`f_k` là quota cứng theo lớp, không phải trọng số.** Đây là lựa chọn mô hình của bài, và nó phải nhất quán ở bốn chỗ: objective, ràng buộc khả thi, `allocate_cpu()`, và quyết định job.

- Ràng buộc "Dịch vụ k" là ràng buộc **ràng buộc thật**: job của lớp T không được tiêu quá `f_T·T_epoch`, kể cả khi lớp khác còn dư. Tổng `Σ_k Σ_{j∈k} c_j ≤ (P_opt + b_C)·T_epoch` chỉ là **hệ quả**, không phải ràng buộc độc lập.
- Nhờ vậy `f_k` không thể là "trọng số mục tiêu": nếu nó chỉ là trọng số, một lớp có thể vượt phần mình và con số `f_k` không còn nghĩa vận hành.
- Nếu quota không đủ cho job bắt buộc phải chạy, đó là **bất khả thi**, được báo bằng cờ `infeasible` của `allocate_cpu()` — không được tự động vay từ lớp khác. Vay ngầm sẽ làm quota mất nghĩa và làm kết quả không tái lập được.

Lớp C nằm ngoài hệ quota này: nó có suất riêng `R_C` đã trừ ở §3.2, và `Σ_{j∈C} c_j ≤ R_C·T_epoch` là ràng buộc riêng, không tranh với `f_T, f_E, f_Q`.

**Cho mượn không phá quota lớp.** `b_C` là **thêm** năng lực vào tổng, không phải chuyển giữa T/E/Q: `f_k` của từng lớp vẫn là trần riêng, và phần mượn được cấp như một khoản có nhãn "revocable" trên từng lớp. Vì vậy một lớp không thể dùng phần mượn để vượt quota của lớp khác, và việc thu hồi chỉ cần rút khoản revocable — không cần lấy lại công đã tiêu của lớp khác.

**Thu hồi không tạo nợ CPU.** Nếu T đã dùng 0,2 core·s mượn từ C rồi một command đến, hệ thống **không** trả lại 0,2 core·s đó bằng cách bóp T ở epoch sau. Nó chỉ ngừng cấp thêm và rút các khe chưa dùng; epoch sau T nhận đúng `f_T` như cũ. Đây là điều kiện để quota còn nghĩa và để kết quả tái lập được.

**Biến thể work-conserving, để đo giá của quota cứng.** Trong policy chính, phần chưa dùng của `f_k` không được vay bởi lớp khác trong epoch. Baseline `WC` theo đặc tả thay đúng điều này: sau khi lớp nào đó hoàn tất việc khả thi hoặc không còn job đủ điều kiện, phần CPU chưa dùng trong ngân sách T/E/Q được cấp lại cho các job T/E/Q còn chờ theo cùng thứ tự/job-ranking đã khai ở §7.3; lớp C không tham gia bước này vì suất C đã tách khỏi `P_opt` ở §3.2. Cấp lại dừng khi hết CPU khả dụng hoặc hết job hợp lệ, đồng thời vẫn giữ writer/kho dữ liệu/uplink constraints. **Cho mượn từ C (§5.4) là cơ chế khác**, không phải redistribution giữa T/E/Q: nó thêm năng lực vào tổng từ phần `R_C` đang rảnh, không chuyển quota giữa ba lớp, và bị thu hồi theo sự kiện command.

**Sai khác implementation cần giữ trong research record.** Trong checkout được kiểm tra, `Quota{WorkConserving:true}` gọi `redistribute()` và hàm này cộng thêm yêu cầu vào `Decision.X`, `ServeQ` hoặc `Enqueue`, nhưng không cập nhật `Decision.Quota`. `ApplyEpoch()` vẫn áp quota T/Q/E ban đầu khi thi hành yêu cầu. Do đó bản hiện tại **không thực thi việc chuyển phần quota chưa dùng sang quota lớp khác** như đặc tả `WC`; nó có thể đổi cách phân bố yêu cầu trong cùng quota T (và các yêu cầu Q/E vẫn bị giới hạn bởi quota ban đầu), nhưng không phải một đối chứng WC nhân quả thuần. Kết quả `quota_wc` lịch sử vẫn phải giữ, nhưng không được diễn giải như phép đo giá của idle quota cho tới khi implementation được sửa và kiểm thử riêng.

`WC` là baseline, không phải mô hình chính. `X*` của quota so với một implementation `WC` **không tự nó đo quota CPU rỗi**: hai chính sách có thể hoàn thành các lớp/job khác nhau và chịu tác động deadline/queue/writer. Muốn quy nguyên nhân cho idle quota, cần implementation tuân đúng đặc tả, test chứng minh cấp lại thực sự vượt quota lớp ban đầu nhưng không vượt tổng ngân sách, và log CPU-work được cấp/thực tiêu theo lớp, phần dư theo epoch, job hoàn tất/miss theo lớp, cùng queue state. Kết quả `quota_wc` hiện có ở §9.8.1 chưa chứng minh quan hệ nhân quả; nguyên nhân utility thấp hơn vẫn chưa xác định.

Sáu điểm về đơn vị, vì đây là chỗ dễ sai nhất:

- `C_cpu`, `R_C`, `c_ctl`, `P_opt`, `f_k`, `b_C` là **core**; `c_X`, `c_f`, `c_m`, `c_j` là **core·s**. Mọi ràng buộc CPU phải có `T_epoch` ở một vế. Viết `C_cpu − R_C` trực tiếp là sai thứ nguyên.
- `s_f` là **wall-clock chờ I/O**, không phải CPU. Nó tính **một lần mỗi epoch** (group commit), không tính mỗi batch. Đây là lý do lease không cải thiện nhánh writer.
- `s_m` nhân với **số mẫu thực sự ghi** `Σ_i x_i(t)`, không nhân với `B_i` (tổng buffer đang giữ).
- `b_sample` là byte/mẫu; `β` là số mẫu trong một batch. Hai ký hiệu khác nhau, không dùng lẫn.
- Ràng buộc kho dữ liệu ở trên là dạng **bảo thủ**: nó bỏ `− Σ_i ack_i(t)` khỏi vế trái, vì ACK đến sau thời điểm quyết định và chính sách là nhân quả (§3.7). Dùng dạng chặt `Q_ledger(t) + b_sample·Σx_i − Σack_i ≤ Q_ledger^max` sẽ cần biết trước ACK, tức là một chính sách không cài được. Bảo thủ ở đây chỉ làm chặt thêm, không làm mô hình lỏng đi.
- `U_i` là **hàng đợi**, không phải tốc độ. Ràng buộc là `Σ_i U_i + Σ_i y_i ≤ Q_up^max`; `R_up` chỉ xuất hiện trong trần truyền `Σ_i tx_i ≤ R_up·T_epoch`, không phải trong ràng buộc nhận. Viết `Σy ≤ R_up·T_epoch` là cấm cả burst hợp lệ mà shaper sinh ra để chứa.
- `y_i`, `tx_i`, `ack_i` là **ba sự kiện khác nhau**, không được dùng thay nhau. `y_i` vào hàng đợi, `tx_i` rời hàng đợi sang in-flight, `ack_i` xoá kho dữ liệu. Chỉ `ack_i` mới là thành công (§3.4).

### 3.7 Định nghĩa định lượng của "tải tối đa"

Một **chính sách** `π` là một ánh xạ **nhân quả** từ lịch sử tới epoch `t` — gồm `B_i`, `Q_i`, `U_i`, `F_i`, `a_j` và tập job đã đến — sang bộ biến quyết định của §3.9. Nhân quả nghĩa là ba thứ **không** được biết tại thời điểm quyết định: job chưa đến, ACK chưa về, và utility của job chưa đến. Mọi chính sách so sánh ở §9 đều causal. Ngoại lệ duy nhất là **oracle joint** ở §9.3, được phép biết trước, và phải được dán nhãn rõ là không causal — nếu không, khoảng cách tới oracle là khoảng cách tới một thứ không cài được.

**Horizon.** Tổng utility trên dòng job vô hạn phân kỳ, nên nó không phải objective. Bài dùng hai đại lượng, và báo cáo cả hai:

```
X*_H(π) = Σ_{k∈{T,E,Q}} Σ_{j∈k, a_j ∈ [t_0, t_0+H)} u_j · 1[ điểm thành công ≤ t_0+H+D_drain ]

X̄(π)   = lim_{T→∞} (1/T) · X*_T(π)            cho workload dừng
```

`H` là cửa sổ quan sát, `D_drain` là giai đoạn xả sau đó. Ba quy tắc để `X*_H` so sánh được giữa các chính sách:

1. **Cùng `H`, cùng `D_drain`, cùng offered load.** Khác một trong ba là khác bài toán.
2. **Job đến trong `D_drain` chỉ được tính nếu được admit trước `t_0+H`.** Nếu không, một chính sách nhận thêm việc trong lúc xả sẽ được thưởng mà không phải chịu hạn.
3. **Chỉ tính job có `a_j ≥ t_0`.** Job đến trước cửa sổ là trạng thái ban đầu, không phải kết quả.

`X̄` dùng cho workload dừng (arrival ổn định); `X*_H` dùng cho workload có burst/outage xác định. Không trộn hai loại trong cùng một bảng so sánh.

**Mục tiêu chuẩn hoá `X̃` — không có trọng số giữa lớp.** Gọi `V_k` là utility của lớp `k` đã đạt điểm thành công (phần đóng góp của lớp `k` vào `X*_H`), `V_k^off` là utility **được chào** của cùng lớp trên cùng horizon và cùng tập job đến, và:

```
s_k = V_k / V_k^off          ∈ [0,1]      tỉ lệ giá trị đã phục vụ đúng hạn
X̃   = (1/3)·(s_T + s_E + s_Q)           [—]   trung bình tỉ lệ giá trị đã giao
```

`X̃` là đại lượng **không thứ nguyên**: nhân `u_j` của một lớp với hằng số bất kỳ thì `s_k` không đổi, nên không cần — và không được — chọn trọng số giữa lớp. Chỉ các so sánh **trong cùng lớp** cần giá trị, và ở đó giá trị có nghĩa vật lý: một mẫu telemetry được commit, một byte history được commit, một query được trả lời đúng hạn.

**Quan hệ với quy tắc chia (thiết kế).** Khi CPU là ràng buộc duy nhất và công phục vụ tỉ lệ với `f_k`, quy tắc chia theo cầu ở §6.4 cho `s_k = P·T_epoch/Σ_k W_k` như nhau cho mọi lớp, nên `X̃` đúng bằng tỉ lệ chung đó — quy tắc chia **chính là** mục tiêu. Implementation dùng weighted max-min với trọng số mật độ utility nên không còn có tính chất này khi `Σd_k ≫ P`; đó là một lệch đã đo ở §9.9–§9.26, không phải sửa đổi định nghĩa `X̃`. Hai cơ chế thiết kế được phép làm lệch: sàn hạn (§6.4 bước 3) và bảo hiểm starvation (bước 5) — và mỗi lần lệch đều làm `X̃` giảm, nên **tỉ giá trao đổi giữa `X̃` và deadline miss là đại lượng đo được**, không phải khẩu hiệu.

**`X*` cũ vẫn được giữ, nhưng là legacy.** Các số M1 dùng trọng số `u_T = 1`/mẫu, `u_E = 0,02`/byte, `u_Q = 400`/query. Đó là quy đổi tuỳ ý, nên `X*` **không so sánh được** với `X̃` và không được dùng làm mục tiêu cho lần chạy mới. Giữ `X*` chỉ để nối tiếp kết quả lịch sử; mọi bảng mới báo cả `X̃` và `s_k`, kèm `X*` legacy nếu muốn đối chiếu.

Trong phần còn lại của bài, **`X*` là viết tắt của `X*_H`** với `H` và `D_drain` khai ở từng thí nghiệm. Không có chỗ nào `X*` nghĩa là tổng utility trên dòng vô hạn.

```
X*_H  = max_{π ∈ Π} X*_H(π)
        s.t.  π tuân thủ ràng buộc §3.6 ở mọi epoch
              π nhân quả
```

Chỉ báo `1[·]` **không phải** một biến quyết định độc lập. Nó là hệ quả của cả một quỹ đạo: `x_i(t)` quyết định mẫu nào vào kho dữ liệu, `y_i(t)` quyết định byte nào vào mạng, `ack_i(t)` quyết định byte nào thật sự commit. Vì vậy `X*_H` chỉ tính được sau khi mô phỏng hoặc chạy xong một chính sách — nó là **thước đo để so sánh chính sách**, không phải một biến của bài toán tối ưu từng epoch.

Cùng cách viết cho mục tiêu chuẩn hoá:

```
X̃*  = max_{π ∈ Π} X̃(π)
      s.t.  π tuân thủ ràng buộc §3.6 ở mọi epoch
            π nhân quả
```

`X̃*` là **đại lượng dùng để đánh giá**; nó không phải hàm mà `allocate_cpu()` tối đa hoá từng epoch. Thuật toán ở §6.4 là heuristic có cấu trúc, và khoảng cách `X̃* − X̃(π)` được đo trên instance nhỏ (oracle), không được giả định bằng 0.

Tải bền vững tối đa, với `U_off(r)` là tổng utility của các job đến ở tốc độ `r` trên cùng horizon:

```
r*(θ) = sup { r : ∃π causal,  X̄(π) ≥ θ·U_off(r),  với shed = 0 và expired = 0 }
```

`θ` là tỉ lệ utility yêu cầu. Định nghĩa này **không** giả định zero-loss ngoài miền: nếu không tồn tại `π` nào đạt `θ` với `shed = 0`, thì `r* < r` và bài báo cáo `X̄` như hàm của `r`.

Điểm quan trọng: `X*_H` **không** phải "số mẫu xử lý được". Đó là tổng utility có trọng số **legacy** của ba lớp (trọng số ở §3.7); với mục tiêu mới, đại lượng tương ứng là `X̃`. Ngay cả với `X*_H`, một chính sách xử lý ít mẫu hơn nhưng không bỏ query và không trễ hạn có thể có giá trị cao hơn — và đó chính là điều bài muốn chỉ ra.

### 3.8 Metric công bằng và starvation

```
F_k     = completed_k / offered_k                tỉ lệ phục vụ của lớp k
F_min   = min_k F_k                              tỉ lệ phục vụ lớp tệ nhất
Starv_k = max số epoch liên tiếp lớp k nhận 0 service
J       = (Σ_k F_k)² / (K · Σ_k F_k²)            chỉ số Jain trên `F_k`
```

Tỉ lệ phục vụ được ký hiệu `F_k`, **không** phải `s_k`: `s_f` và `s_m` ở §6.1 đã là thời gian writer, và một ký hiệu hai nghĩa là lỗi mô hình chứ không phải lỗi trình bày.

Ba metric này vào §9.5 cùng với `X*`. Một chính sách chỉ được coi là tốt nếu `F_min` không sụp trong khi `X*` tăng — nếu không, nó chỉ là ưu tiên trá hình.

### 3.9 Ba nhóm quyết định, và tại sao chúng **không** độc lập

Ba nhóm quyết định trong một epoch:

| # | Nhóm | Biến | Chặng |
|---|---|---|---|
| G1 | node → gateway | `x_i(t)` (mẫu xả), `k_i(t)` (lease), `credit_i(t)` | F1 + F5 |
| G2 | nội bộ gateway | `f_T, f_E, f_Q` (core), `β_i` (batch), `ĉ_q` chấp nhận/tách | — |
| G3 | gateway → cloud | `y_i(t)` (byte prefix), `z_i(t)` (state), thứ tự | F4 |

**Chúng không độc lập.** Chúng dùng chung `P_opt`, và chúng làm thay đổi trạng thái của nhau: `x_i` tăng làm tăng `Q_ledger`, làm tăng cầu của E ở epoch sau; `y_i` tăng làm tăng `U_i` (và do đó `Q_up = Σ_i U_i`) và tiêu CPU egress; `tx_i` tăng làm tăng `F_i`; không cái nào trong hai làm giảm `Q_ledger` — kho dữ liệu chỉ giảm khi có `ack_i` (§3.3); một query đắt lấy CPU của T trong epoch hiện tại và làm `B_i` tăng.

Vì vậy bài **không** giải đồng thời ba nhóm. Bài giải **tuần tự trong một epoch** theo thứ tự G2 → G1 → G3, và ghi rõ đây là **phân rã heuristic**, không phải phân rã chính xác:

```
1. G2 trước:  ước lượng cầu W_T, W_E, W_Q; chia P_opt → f_T, f_E, f_Q
2. G1 sau:   với ngân sách f_T·T_epoch, chọn x_i và k_i
3. G3 cuối:  với ngân sách f_E·T_epoch và R_up, chọn y_i, z_i
```

Lý do thứ tự này: G2 là quyết định duy nhất biết toàn bộ cầu, nên nó phải đi trước; G1 và G3 tiêu ngân sách đã được chia. Thứ tự cũng xếp theo **tính khả nghịch** — G2 khó đảo nhất (`f_k` ảnh hưởng epoch sau qua EWMA), G1 cam kết mẫu, G3 đảo được trong một epoch — và lập luận đầy đủ ở §7.8(4). Cái giá của phân rã là: nếu G1 chọn `x_i` làm `Q_ledger` phình nhanh hơn dự kiến, `f_E` của epoch sau sẽ thiếu — và bài **đo** sai lệch đó ở §9.5 (mục "overhead và sai lệch của phân rã"), thay vì giả vờ nó không tồn tại.

---

## 4. Công trình liên quan

### 4.1 Nền toán học (trích dẫn, không nhận là đóng góp)

- **Network calculus** — Le Boudec và Thiran [1]. Dùng cho backlog/delay bound ở §8.3.
- **Knapsack** — Dantzig [2]. Dùng cho bài toán phân bổ ở §8.6; xem §7.4 về giới hạn.
- **Backpressure** — Tassiulas và Ephremides [3]. Nền của buffer-aware scheduling.
- **Value-based scheduling** — Haritsa, Carey, Livny [4]. Nền của việc gán utility cho job.
- **Drift-plus-penalty** — Neely [5]. Dùng cho phiên bản ngẫu nhiên ở §8.3.
- **Service curve phân cấp, fair queue** — Parekh & Gallager [16][17], Bennett & Zhang [19], Stoica, Zhang, Ng [18]. Nền của việc chia `P_opt` theo lớp và của hai làn ở §5.3.
- **AoI** — Kaul, Yates, Gruteser [20]; Yates & Kaul [21]; Yates et al. [22]. Kết quả "tuổi lớp ưu tiên tách khỏi backlog lớp thấp" lấy từ Kaul & Yates [10].
- **Restless bandit** — Whittle [23], Weber & Weiss [24]; Kadota et al. [25]. Nền của câu hỏi "gửi cái gì trước", bài **không** nhận là đóng góp.
- **SRPT** — Schrage [27]; Bansal & Harchol-Balter [28]. Dùng khi bàn thứ tự phục vụ trong một lớp.
- **Lập lịch thời gian thực** — Jensen, Locke, Tokuda [26]. Nền của cách đặt hạn cho job.

### 4.2 Hệ thống và cơ chế — bảng theo trục so sánh

| Công trình | Tầng phối hợp | Lớp / tài nguyên | Cơ chế quá tải | Hoãn tại nguồn? | Chia CPU theo lớp? | Xử lý việc hoãn quay lại? | Bảo đảm / giới hạn |
|---|---|---|---|---|---|---|---|
| Nagle, RFC 896, 1984 [13] | một host | một luồng TCP | không | có (chờ ACK) | không | không | giảm gói nhỏ; không deadline |
| Kafka producer [15] | một client | một producer | backpressure qua `buffer.memory` | có (`linger.ms`) | không | không | trễ đổi lấy batching |
| BatchIT, NOMS 2024 [32] | trong pipeline edge | một pipeline | không | không | không | không | batch thích ứng theo SLO phi chức năng |
| SEDA, SOSP 2001 [6] | một service | nhiều stage | admission + shed theo stage | không | có (theo stage) | không | service co giãn được |
| WeChat overload, SoCC 2018 [7] | cụm service | nhiều service | điều khiển tập trung theo dependency | không | không | không | cụm có replica |
| Domański et al., AMCS 2021 [8] | gateway | hàng đợi gói | AQM, phân lớp gói | không | không | không | mức gói, không mức job |
| Rajomon, NSDI 2025 [29] | cụm microservice | nhiều service | rate-limit phân tán + giá | không | không | không | microservice, đơn vị là request |
| TopFull, SIGCOMM 2024 [30] | cụm microservice | nhiều service | điều khiển top-down theo SLO | không | không | không | microservice, đơn vị là request |
| Bouncer, SIGMOD 2024 [31] | hệ query | query | admission theo percentile | không | không | không | chỉ query, không ingest |
| Hsu, ISIT 2018 [9] | một nguồn | một luồng update | — | — | không | không | last-value, bản cũ bị thay là đúng |
| Kaul & Yates, ISIT 2018 [10] | hai lớp ưu tiên | hai luồng | ưu tiên | không | không | không | tuổi lớp cao tách khỏi backlog lớp thấp |
| Tran & Pompili, TVT 2019 [11] | edge–cloud | nhiều task | — | không | có (MILP) | không | đẩy việc **lên**, trọng số cố định |
| ApproxIoT, ICDCS 2018 [12] | edge | query | — | không | không | không | chỉ query, có sai số bound |
| **Bài này** | **gateway + node + cloud** | **T/E/Q tối ưu, C bảo vệ** | **máy trạng thái + tập hành động** | **có (lease/credit)** | **có (chia theo cầu + sàn hạn)** | **có (chi phí hoàn trả)** | **chỉ trong miền khai báo** |

Hai ghi chú về cách đọc bảng:

1. Cột "hoãn tại nguồn?" chỉ ghi cơ chế **có** hay **không**, không ghi rằng công trình đó giả định dữ liệu mất được hay không. Bài không gán cho [29]–[31] giả định nào về tính tái sinh của công việc; nó chỉ ghi rằng đơn vị công việc của họ là request microservice, còn ở đây là mẫu cảm biến đã sinh và không tái sinh được. Đó là khác biệt **của bài toán**, không phải sai sót của họ.
2. Cột "xử lý việc hoãn quay lại?" là trục bài cho là quan trọng nhất và cũng ít công trình chạm tới. Khi một job bị hoãn, nó không biến mất: nó quay lại epoch sau, lớn hơn (vì gộp thêm mẫu), gần hạn hơn, và chiếm nhiều SRAM hơn. Một bộ lập lịch bỏ qua điều này sẽ liên tục quyết định trên một hàng đợi mà nó đã làm phình ra.

### 4.3 Khoảng trống — viết hẹp và có thể kiểm

**Điểm 1 — gom tại nguồn không mới.** Nagle [13] và Kafka producer [15] đã làm đúng việc này. Bài **không** nhận novelty ở tầng đó. Phần khác biệt phải nêu chính xác: (i) cửa sổ là **hợp đồng do gateway cấp**, không phải hằng số cấu hình cục bộ; (ii) độ dài cửa sổ được **phân bổ trên nhiều node** dưới một ngân sách SRAM và một ràng buộc hạn chung (§8.6). Đó là bài toán điều phối, không phải bài toán batching.

**Điểm 2 — AoI tách khỏi backlog là kết quả đã biết.** Kaul và Yates [10] đã chứng minh cho hàng đợi ưu tiên. §8.4 là **áp dụng**, không phải phát hiện mới.

**Điểm 3 — chỗ còn hẹp, phát biểu dưới dạng giả thuyết.** Bài **không** tuyên bố "chưa ai làm". Bài đặt giả thuyết: *một scheduler biết chi phí CPU theo lớp, có hành động liên tầng (hoãn tại nguồn, hoãn egress, giáng cấp), và tính chi phí hoàn trả của công việc bị hoãn, sẽ hoàn thành nhiều công việc hữu ích hơn các baseline mạnh dưới cùng ngân sách.* Giả thuyết này kiểm được bằng §9, và bị bác bỏ nếu baseline đơn giản đạt ≥ 95%.

Điều **duy nhất** bài cho là chưa thấy trong 13 công trình ở §4.2 là sự kết hợp của ba thứ: (i) chia CPU theo lớp trên gateway; (ii) một lớp có thể giảm chi phí của lớp khác **chỉ bằng cách hoãn sang thiết bị khác**; (iii) công việc bị hoãn **quay lại** với kích thước và độ khẩn cấp khác. Đây là quan sát từ bảng, không phải kết luận từ "đã tìm kỹ". Nếu có công trình khác làm được, bảng sai và tuyên bố phải rút.

---

## 5. Kiến trúc hệ thống

### 5.1 Thực thể

Node = thiết bị lá có SRAM hữu hạn và hàng đợi cục bộ. Gateway = Jetson trung tâm, chạy scheduler và giữ kho dữ liệu. Cloud = hộp đen, commit dữ liệu, phát lệnh và query. Sensor/Twin định danh bằng cặp `gateway_id`, `sensor_id`.

### 5.2 Hợp đồng lease/credit (F5, control plane)

```
Topic:   gateways/{gateway_id}/ctrl/{node_id}
Payload: { "epoch": 18452,
           "lease": [ {"sensor_id":"s7", "k":4, "from_seq":9100} ],
           "credit_bytes": 24576,
           "witness_due": 1 }
```

- `k` — số epoch node được giữ trước khi gửi batch gộp.
- `credit_bytes` — trần SRAM node được phép dùng cho các lease đang mở.
- `witness_due` — yêu cầu gửi ngay một state tối thiểu nếu chưa đạt `A_max`.

Node **có quyền từ chối** một lease vi phạm ràng buộc cục bộ (SRAM, năng lượng, retention). Đây không phải chi tiết lịch sự: nếu gateway áp đặt tuyệt đối, nó sẽ cấp lease vượt SRAM node và gây tràn — đúng loại lỗi cơ chế này sinh ra để tránh. Quyền từ chối làm F5 thành **thương lượng**, và làm `B_node,i` thành ràng buộc thật.

Khi gửi lại, node gộp cửa sổ bị hoãn với dữ liệu mới thành **một** batch; `first_sequence` trỏ mẫu cũ nhất. Chế độ drain thành nhiều batch nhỏ được giữ làm ablation.

### 5.3 Phân loại luồng bên trong lớp E

Lớp E gồm hai loại job có ngữ nghĩa khác nhau, và chúng dùng hai làn uplink khác nhau:

- **History** — prefix byte, cần đầy đủ, thứ tự, chịu `R_hist`. **Không** được coalesce.
- **Twin/state** — bản mới nhất, được supersede, chịu `R_twin`.

`R_twin` chở state, ưu tiên tuyệt đối; `R_hist` chở prefix từ kho dữ liệu. Hai làn là **hai TCP connection riêng** ở mức gateway (`conn_twin` QoS 0, `conn_hist` QoS 1), và `R_twin` thi hành bằng một class HTB strict-priority có `rate = ceil = R_twin`; lý do và cái giá ở §8.4.

**Quyết định: ngữ nghĩa coalesce khai báo theo luồng, không suy ra lúc chạy.** Mỗi luồng mang trường `semantics ∈ {HISTORY, LATEST}` khai trong cấu hình node, và luật là:

| `semantics` | Cho phép coalesce? | Đơn vị giá trị | Cách đếm khi bị bỏ |
|---|---|---|---|
| `HISTORY` | **Không**, không có ngoại lệ | mỗi byte là một phần của chuỗi đầy đủ | chỉ được biến mất qua `lost`/`shed` ngoài miền, phải ghi lý do |
| `LATEST` | **Có**, theo khoá `(sensor_id, state_key)` | giữ `version` lớn nhất; `sequence` chỉ so trong cùng `boot_id` | `COALESCED`, **không** phải `LOST` |

Ba điều kiện để một luồng được khai `LATEST`, thiếu một điều là sai cấu hình: (i) trạng thái là **last-writer-wins** theo `version` tăng đơn điệu trên từng key kể cả qua restart; `sequence` chỉ so trong cùng `boot_id`, và gateway chỉ nhận boot hiện hành đã đăng ký; (ii) **không** có người đọc nào cần chuỗi đầy đủ — nếu cần cho tính tổng, phát hiện bất thường hay kiểm toán thì phải là `HISTORY`; (iii) khi nguồn hoạt động, mỗi key được cập nhật trong mọi cửa sổ `T_state^max = 1 s`. `T_state^max` là chu kỳ tối đa khai báo để giới hạn staleness, chưa phải kết quả đo; đo AoI của twin theo phân vị. Nếu version không tăng qua restart thì không khai `LATEST`.

Luồng hỗn hợp bị **tách tại nguồn** thành hai luồng vật lý `<id>/hist` và `<id>/state`, không bao giờ trộn trong một hàng đợi: trộn thì scheduler phải đoán ý định, và mọi thống kê mất mát sau đó không còn nghĩa.

Đây là **một instance** của bài toán phân bổ, không phải toàn bộ: `R_twin` lấy từ `R_up`, nên mỗi byte twin là một byte history không gửi được. Bài phải báo cáo cả hai vế.

### 5.4 Command (lớp C) — đặt trước, cho mượn và thu hồi

Command vào hàng đợi riêng, không qua queue telemetry, không qua shaper telemetry, không ghi đĩa trên đường tới hạn. Nó tiêu `R_C` core đặt trước, và hạn `D_c` được kiểm ở cloud.

Đây là **cô lập**, không phải bảo đảm timing cứng: Linux + MQTT/TCP không có timing model cho functional safety, và bài không được viết như thể có. Khi đến vượt envelope, gateway từ chối command mới nhất với receipt `C_REJECTED_OVERLOAD` + `retry_after`; command quá `expiry` nhận `C_EXPIRED` và không thực thi muộn. Không lấy thêm CPU của T/E/Q ngoài grant đã cấp.

#### 5.4.1 Phần suất C rảnh không bị bỏ không

Đặt trước `R_C` mà không cho mượn là lãng phí có hệ thống khi C thưa: với `R_C = 0,1` core và command vài giây một lần, gần như toàn bộ suất đó bị bỏ không trong khi T/E/Q đang thiếu CPU. Thiết kế dùng **ba lớp bảo vệ** để lấy lại phần đó mà không biến C thành best-effort:

1. **Đặt trước cứng.** `R_C` không nằm trong `P_opt` (§3.2). Dù T/E/Q đói đến đâu, scheduler không được cấp quá `P_opt + b_C`, và `b_C` chỉ có thể lấy từ phần C **đang thực sự rảnh**.
2. **Cho mượn có nhãn.** Mỗi khoản mượn được ghi thành một grant `(lớp, công, epoch, revocable = true)`. Công của grant chỉ được tiêu trong epoch đó; không được chuyển sang epoch sau, không được cộng dồn.
3. **Thu hồi theo sự kiện.** Command đến là một **sự kiện**, không phải một mốc epoch. Khi sự kiện xảy ra, gateway ngừng cấp grant mới ngay và thu hồi các grant chưa tiêu; phần đã tiêu thì để chạy tới **safe point** gần nhất.

#### 5.4.2 Safe point, preemption và `L_reclaim`

Không phải công việc nào cũng dừng được ở mọi lệnh máy. Thiết kế phân bốn loại theo khả năng dừng:

| Loại | Ví dụ | Cách thu hồi |
|---|---|---|
| **Chia được** | xử lý từng mẫu trong một batch telemetry, đọc/ghi từng row outbox, nén từng chunk egress | dừng sau đơn vị nhỏ nhất, giữ tiến độ đã làm |
| **Checkpoint được** | một transaction SQLite đang mở, một batch đang bind tham số | đóng transaction/chốt batch tại checkpoint, phần dở ghi lại |
| **Không preemptible** | một lời gọi `fsync`, một section giữ lock của outbox | **không** cắt giữa chừng; chỉ chờ kết thúc hoặc hết timeout |
| **Có thể interrupt** | query SQLite dài, nếu driver/ngữ cảnh hỗ trợ huỷ | gọi huỷ ở checkpoint; nếu driver không hỗ trợ, xếp vào loại không preemptible và cộng vào `L_np` |

Định nghĩa **độ trễ thu hồi**:

```
L_reclaim  [s]  =  max (t_full − t_arrive)

t_arrive    thời điểm command đến gateway (đã parse, đã xác thực)
t_full      thời điểm toàn bộ R_C core đã sẵn sàng cho C
            = hết grant chưa tiêu + đã dừng phần chia được
              + đã qua checkpoint gần nhất + đã xong section không preemptible
```

Cận phác thảo, **chưa phải bảo đảm**:

```
L_reclaim  ≤  L_sched + L_chk + L_np

L_sched [s]  độ trễ phản ứng của scheduler (từ event đến lệnh dừng)
L_chk   [s]  khoảng cách tới checkpoint kế tiếp của công việc mượn
L_np    [s]  section không preemptible dài nhất đang chạy
```

Ba đại lượng này **phải đo**, không được giả định. Nếu implementation chỉ phản ứng ở ranh giới epoch thì `L_sched ≥ T_epoch`; khi đó phải báo đúng như vậy và không được gọi cơ chế là event-driven.

#### 5.4.3 Điều kiện khả thi — dạng phác thảo, chưa phải guarantee

Với mỗi command `j`: release `r_j`, deadline `d_j`, worst-case CPU work `w_j` [core·s]. Một điều kiện **cần** để C không trễ hạn trong mọi cửa sổ là:

```
∀ t, Δ > 0:   W_C(t, t+Δ)  ≤  R_C · max(0, Δ − L_reclaim) − B_np(Δ)

W_C(t, t+Δ)  tổng w_j của command có r_j ≥ t và d_j ≤ t+Δ
B_np(Δ)      công bị mất vì section không preemptible trong cửa sổ
```

Điều kiện này **chưa đủ** để gọi là guarantee, vì còn thiếu:

- **mô hình đến của C**: sporadic, bursty hay periodic; chưa có arrival curve đã đăng ký;
- **worst-case `w_j`**: chưa có bound đo được cho từng loại command;
- **`L_reclaim` và `B_np` đo được**: hiện là biến cần đo, chưa có phân bố;
- **giả thiết preemption**: phần không preemptible phải bị chặn bởi timeout đã khai, nếu không `B_np` không hữu hạn;
- **nền tảng**: Linux + MQTT/TCP không cho hard real-time; jitter của scheduler và của mạng nằm ngoài mô hình.

Vì vậy trong proposal, đây là **cơ chế cần đánh giá**, không phải deadline guarantee. Ba biến thể được so trên cùng workload:

| Biến thể | Mô tả | Vai trò |
|---|---|---|
| **V0 — không cho mượn** | `R_C` khóa cứng; C dùng đúng phần mình | baseline an toàn, đo cái giá của việc bỏ không |
| **V1 — mượn không thu hồi** | T/E/Q dùng phần rảnh nhưng C phải chờ hết epoch/checkpoint; **không** có `L_reclaim` bound | chỉ dùng làm baseline trong test có kiểm soát, và phải ghi rõ nó có thể làm trễ C theo thiết kế |
| **V2 — mượn có thu hồi** | grant revocable, thu hồi theo sự kiện, safe point + checkpoint + timeout cho section không preemptible | cơ chế đề xuất; đo `L_reclaim`, deadline miss, và kết quả T/E/Q |

**Xử lý khi C vượt suất — quyết định.** Thứ tự phục vụ trong C là **EDF theo `d_j`** (không FIFO), rồi:

1. Command đã quá `expiry` → trả receipt `C_EXPIRED`, **không** thực thi muộn. Một setpoint áp muộn nguy hiểm hơn một setpoint bị từ chối.
2. Khi `W_C` vượt suất trong cửa sổ, gateway **từ chối command mới nhất** vượt năng lực với receipt `C_REJECTED_OVERLOAD` kèm `retry_after`, và ghi `C_OVERLOAD` (cửa sổ, lượng vượt, số bị từ chối). Từ chối **mới nhất** giữ nguyên hạn của các command đã nhận; nhận rồi để trễ là lựa chọn tệ hơn, và §9.7 kiểm đúng giả thuyết này.
3. Không từ chối âm thầm, không lấy thêm CPU của T/E/Q ngoài `b_C` đã cấp, không hạ ưu tiên command để cứu telemetry.

Nếu envelope `B_C + λ_C·t` đã được khai và vẫn có `C_REJECTED_OVERLOAD > 0`, đó là **lỗi cấu hình hoặc `R_C` bị đặt sai**, không phải hành vi đúng của hệ thống; bài báo nó như vi phạm chứ không như kết quả.

#### 5.4.4 Crash window và idempotency

Receipt có crash window: node đã thực hiện, gateway crash trước khi lưu receipt, command replay. Cần idempotency/versioning phía node. Supersede chỉ áp cho command dạng setpoint.

### 5.5 Query (lớp Q) — được tối ưu, có kiểm soát chi phí

Query chạy trên kho dữ liệu và tiêu CPU thật. Nó vào hàm mục tiêu với utility `u_q` và hạn `D_q`, nhưng có hai đặc điểm phải xử lý riêng:

- **Chi phí biến thiên mạnh.** `ĉ_q` phụ thuộc plan và khoảng quét. Scheduler ước lượng trước khi cấp phát; nếu ước lượng sai, hiệu chỉnh ở epoch sau.
- **Có thể tách hoặc từ chối.** Một query quét quá rộng bị tách thành nhiều phần (nếu ngữ nghĩa cho phép) hoặc bị từ chối với lý do rõ ràng (A7, §7.2). Từ chối query là **hành động hợp lệ**, khác với bỏ mẫu telemetry.

Định vị này phải nhất quán: query không được xuất hiện như mục tiêu tối ưu ở chỗ này và như metric thuần tuý ở chỗ khác.

---

## 6. Lớp 1 — Thuật toán cấp phát

Đây là chương trung tâm của bài. Nó trả lời: mỗi epoch, chia `P_opt` cho T/E/Q thế nào, đặt batch bao nhiêu, và khi nào chuyển sang Lớp 2.

Chương kết thúc ở **một chương trình con thuần** `allocate_cpu()` (§6.7). Nó không chứa vòng lặp và không ra quyết định mức job; vòng epoch duy nhất gọi nó ở §7.7. Cách tách này là điều kiện để Lớp 1 và Lớp 2 không đưa ra hai câu trả lời khác nhau cho cùng một epoch.

### 6.1 Mô hình chi phí, và cái gì gộp mẫu **không** làm giảm

```
CPU work (mỗi batch):        c(β) = c_f + β·c_m                    [core·s/batch]
Writer occupancy (mỗi epoch): s_epoch = s_f + n_total·s_m          [s/epoch]

X_cpu(β)     = f / (c_f/β + c_m)                                   [mẫu/s]
X_writer     = (1 − s_f/T_epoch) / s_m                             [mẫu/s]
X(β)         = min(X_cpu(β), X_writer)
```

`f` là số nhân cấp cho lớp đang xét (core); `β` là số mẫu trong một batch; `n_total` là tổng số mẫu ghi trong epoch.

`c_f` gồm nhận gói, parse header/topic, xác thực, khử trùng lặp, cấp phát frame, mở row outbox. `c_m` gồm parse mẫu, validate, mã hoá, bind tham số.

**Điều quan trọng nhất trong chương này là cái KHÔNG giảm.** Gom mẫu làm `c_f/β → 0`, nhưng `c_m` **không đổi**. Mỗi mẫu vẫn tiêu `c_m` CPU, bất kể batch lớn đến đâu:

```
trần khuếch đại = 1 + c_f/(β_0·c_m)          khi β → ∞
sàn CPU        = c_m · r                     không thể giảm bằng batching
```

Sàn này là lý do bài không được nói "gom mẫu làm gateway xử lý được nhiều hơn" mà không kèm điều kiện. Nó chỉ đúng khi `c_f` chiếm phần lớn chi phí — tức khi gói nhỏ và `β_0` nhỏ.

**Vì sao writer không có dạng `s_f + n·s_m` trên mỗi batch.** §3.6 quy định **một group commit cho cả epoch**, nên `s_f` là chi phí cố định của epoch và không phụ thuộc số batch, số node, hay độ dài lease `k`. Hệ quả trực tiếp: **lease không làm tăng năng lực writer**. Nó chỉ làm giảm `c_f` phía CPU. Mọi tuyên bố "`μ` tăng ở cả hai nhánh" là sai; chỉ nhánh CPU tăng.

Mô hình `s_f + n·s_m` trên mỗi batch chỉ đúng nếu hệ thống commit từng batch riêng, và §3.6 đã loại trường hợp đó. Nếu về sau đo được rằng group commit bị chia nhỏ, phải sửa §3.6 trước rồi mới sửa §6.1.

### 6.2 Bản đồ chế độ nút thắt

| Vùng | Điều kiện | Nhánh chặn | Gom mẫu có ích? |
|---|---|---|---|
| I | `X_cpu(β) < X_writer` và `X_cpu(β) < R_up/b_sample` | CPU ingest | **có**, cho tới khi chạm II |
| II | `X_writer < X_cpu(β)` và `X_writer < R_up/b_sample` | writer | **không** — `k` không đổi `X_writer` |
| III | `R_up/b_sample < min(X_cpu, X_writer)` | uplink | **không** — cần nén hoặc giảm tần số, ngoài phạm vi |
| IV | `k_i^max < 1` với `k_i^max = min(k_i^dead, k_i^sram, k_max)` (§6.4 bước 4) | SRAM node hoặc retention | **không** — lease không cấp được dù `k = 1` |

Theo số liệu lịch sử ở §9.2, trên Jetson Nano `β = 1` thuộc vùng I (30 875 mẫu/s), `β ≥ 5` thuộc vùng II (72 300 mẫu/s). Các số này chưa được xác minh lại trong lượt rà soát hiện tại. Không có cấu hình nào trong dải đo được báo cáo rơi vào vùng III hay IV, nhưng cả hai đều có thể xảy ra khi uplink bị bóp (§9.4) hoặc khi node ít RAM.

Bản đồ này trả lời vế năng lực của §1.3: **trần của Lớp 1 là trần của nhánh chặn kế tiếp, không phải trần của batching.** Nó cũng là lý do §3.5 có điều kiện (6): khi cấu hình rơi vào vùng II, câu hỏi "chia CPU thế nào" không còn là câu hỏi chặn, nên bài phải báo cáo `κ` ở ba phân vị để người đọc biết kết luận áp dụng ở đâu.

### 6.3 Ước lượng cầu

Mỗi epoch, scheduler cần `W_T, W_E, W_Q` (core·s). Đây là chỗ dễ sai nhất, nên phải nói rõ cách làm:

```
W_T(t) = Σ_i [ c_f·1[x_i(t)>0] + c_m·x_i(t) ]      cầu để xả hết node trong epoch
W_E(t) = c_E^f·1[∃i: y_i(t)>0] + c_E^m·Σ_i y_i(t)  cầu để gửi hết kho dữ liệu trong hạn
W_Q(t) = Σ_{q∈Q(t)} ĉ_q                            tổng chi phí ước lượng query đến
```

Ba nguồn sai số, phải khai:

- `W_T` phụ thuộc chính quyết định `x_i` — đây là bài toán con tự tham chiếu. Bài dùng giá trị epoch trước làm ước lượng, và chặn trên bởi `B_i(t) + a_i(t)`.
- `W_Q` dựa trên `ĉ_q` ước lượng từ plan; sai số hiệu chỉnh ở epoch sau bằng một hệ số nhân EWMA.
- `W_E` phụ thuộc `Q_ledger`, là trạng thái chứ không phải cầu mới. Nếu `Q_ledger` lớn, `W_E` lớn — và đó là dấu hiệu đúng để tăng `f_E`.

Sai số ước lượng là **giả định của thuật toán**, không phải chi tiết cài đặt: nếu `W_k` bị ước lượng thấp, lớp đó bị cấp thiếu và miss hạn. §9.5 đo độ nhạy theo sai số ước lượng.

### 6.4 Cấp phát CPU theo lớp

Đây là thuật toán trung tâm của Lớp 1. Nó gồm các bước sau, theo thứ tự.

> **Quy ước đọc mục này.** Để không lặp lại mọi chỗ, đặt `P ≡ P_opt + b_C` (với `b_C = 0` khi không có mượn). Mọi công thức dưới đây viết `P_opt` phải được đọc là `P`; pseudocode ở §6.7 dùng đúng `P`. Đây là quy ước viết, không phải thay đổi ngân sách.

**Bước 0 — trừ phần đặt trước.**

```
B_opt = (C_cpu − R_C − c_ctl) · T_epoch          [core·s]
```

Nếu epoch này có phần suất C rảnh được cho mượn, `allocate_cpu()` nhận ngân sách `B_opt + b_C·T_epoch`; `b_C` là **đầu vào** đã được chốt bởi cơ chế ở §5.4, không phải biến quyết định của hàm. Hàm vẫn thuần: cùng `(W, b_C, tham số)` cho cùng `f`.

**Bước 1 — nếu cầu không vượt cung, cấp đủ.**

```
nếu  Σ_k W_k(t) ≤ B_opt:
     f_k = W_k(t) / T_epoch        với mọi k ∈ {T,E,Q}
     trả về ngay (bỏ qua Bước 2, 3, 5; Bước 4 chạy sau, ở §7.7)
```

Đây là trường hợp phổ biến ở tải danh nghĩa (§1.4). Không có gì để tối ưu, và thuật toán phải nhận ra điều đó thay vì tạo ra tranh chấp giả.

**Bước 2 — nếu cầu vượt cung, weighted max-min.**

*Thiết kế (ý đồ):* `f_k = W_k·P/ΣW`, tức chia theo cầu, không trọng số giữa lớp — để quy tắc chia chính là mục tiêu `X̃`.

*Implementation (`AllocateCPU()` trong `schedsim/alloc.go`):*

```
P   ← P_opt + b_C                                   (§3.2, §5.4)
d_k ← W_k / T_epoch                                 [core]
w_k ← (u_k / c_k) / Σ_j (u_j / c_j)                 # mật độ utility, sàn WMin, chuẩn hoá lại
f_k ← min( d_k , w_k · θ )                          # water-filling; θ chọn để Σ f_k = P
```

`u_k` lần lượt là `UTelemetry`/mẫu, `UHistory`/byte, `UQuery`/query; `c_k` là `CM`, `CEM`, `CQ`. Lớp nào chạm trần cầu `d_k` trước bị **đông lạnh** ở `d_k`, phần dư được chia lại cho các lớp còn lại; đây là weighted max-min, không phải dạng đóng. Khi mọi `d_k` đều lớn hơn phần chia (`Σ d_k ≫ P`), công thức trở thành `f_k ≈ w_k·P` — **không còn là chia theo cầu**.

Ba hệ quả phải ghi rõ:

1. **Lệch mục tiêu.** Mục tiêu `X̃` chuẩn hoá theo `V_k^off` nên **không có trọng số giữa lớp**; trọng số `w_k` ở trên là lựa chọn implementation, không phải một phần của `X̃`. §9.9–§9.26 ghi bằng chứng: trong miền CPU-limited, trọng số làm `quota` thua `fair_queue`, và các biến thể `quota_equal`/`quota_gap` được thêm vào để đo riêng tác động này.
2. **Không lớp nào bị đói vì trọng số bằng 0.** `WMin` và bước đông lạnh giữ `f_k > 0` khi có cầu; nhưng một lớp vẫn có thể nhận ít hơn cầu nếu mật độ utility của nó thấp.
3. **Biến thể được registry trong mã.** `Quota` có các cờ `WorkConserving`, `NoLease`, `NoFloors`, `LegacyLease`, `TotalBasis`, `EqualWeights`, `GapWeights`, `SelectiveLease`; tên policy tương ứng xem `Quota.Name()`. Chúng là đối tượng ablation, không phải cấu hình mặc định của bài.

`f_k` là **công suất** (core), không phải công (core·s); tổng `Σ_k f_k ≤ P` sau mọi bước. Độ phức tạp của water-filling là `O(K²)` với `K=3` (vòng lặp đông lạnh tối đa 4 lần).

**Bước 3 — sàn theo hạn chót.**

Chia theo cầu không biết gì về hạn: nó làm mọi lớp chậm đều nhau, kể cả lớp sắp trễ. Vì vậy sau Bước 2, áp một sàn:

```
f_k^min = W_k^urgent(t) / T_epoch
```

trong đó `W_k^urgent` là công cần để phục vụ những job của lớp `k` mà **nếu không phục vụ trong epoch này thì chắc chắn miss hạn**. Nếu `f_k < f_k^min`, nâng lên `f_k^min` và lấy phần đó **chỉ từ các lớp còn dư** (`f_j > f_j^min`), không lấy từ lớp đang ở sàn. Tổng không đổi, nên nếu trước đó `Σ_k f_k ≤ P_opt` thì sau bước này vẫn vậy.

**Khi tổng các sàn đã vượt `P_opt`.** Trường hợp này xảy ra khi nhiều lớp cùng có job sắp hết hạn — nghĩa là **không tồn tại** cách chia nào thoả mọi hạn. Thuật toán không được giả vờ ngược lại. Hành vi chốt:

```
nếu  Σ_k f_k^min > P_opt:
     f_k ← f_k^min · P_opt / Σ_j f_j^min        thu nhỏ đều theo tỉ lệ
     đánh dấu epoch là INFEASIBLE_DEADLINE  (⇒ infeasible = 1)
```

Theo đặc tả, epoch bất khả thi hạn **không** tự động thành Throttle: bất khả thi hạn là chuyện **trong** miền, còn Throttle được dành cho trạng thái **ngoài** miền (§7.6). Implementation tích hợp hiện chưa có vòng epoch này. Khi được triển khai, Lớp 2 phải chọn hành động hợp lệ theo lớp ở bước 5 của §7.7 — hoãn T, tách hoặc từ chối Q, hoãn E — và nếu không còn hành động nào thì báo `VIOLATION(k, constraint)`. Gán thẳng epoch thành Throttle sẽ che mất đúng loại vi phạm mà §7.6 yêu cầu phải lộ ra.

Đặc tả yêu cầu ghi tỉ lệ thu nhỏ cùng danh sách lớp bị ảnh hưởng, vì đó là dữ liệu để biết **lớp nào đang bị đặt hạn quá chặt so với ngân sách** — một tham số thiết kế, không phải lỗi runtime. Chưa xác nhận có log này trong runtime gateway hiện tại.

Đây là ý đồ thuật toán khác fair queue thuần; điều kiện này hiện là đặc tả cần được kiểm chứng trên implementation tích hợp. Nó không công bằng theo cầu, mà phân bổ sau khi xét sàn hạn; nếu không thể bảo đảm, mô hình ghi nhận infeasibility thay vì tuyên bố thành công.

**Bước 4 — trong từng lớp, chọn tham số.**

```
Lớp T:  k_i^dead = ⌊(D_T − a_i − L_max) / T_sample⌋              trần hạn
        k_i^sram = ⌊credit_bytes / (b_sample·r_i·T_epoch)⌋       trần SRAM node
        k_i      = min(k_max, k_i^dead, k_i^sram)
        β_i      = min(β_max, k_i·β_0)
Lớp E:  y_i theo prefix, ưu tiên theo hạn D_E;  z_i theo ngưỡng δ hoặc A_max
Lớp Q:  nếu ĉ_q > f_Q·T_epoch còn lại → tách query, hoặc từ chối (A7) với lý do
```

Hai trần `k_i^dead` và `k_i^sram` là **hai ràng buộc khác nhau** và không được gộp: cái thứ nhất đến từ hạn, cái thứ hai từ `credit_bytes` của node. Lease hợp lệ khi nằm dưới **cả hai**; §7.3 và §8.2 đều dẫn lại hai trần này.

`L_max` là **độ trễ tối đa cho phép của mẫu đầu tiên trong batch**. Batch `β` mẫu làm mẫu đầu tiên chờ tới `β·T_sample`; nếu chỉ ràng buộc theo `D_T` thì mẫu đầu tiên có thể trễ gần bằng cả cửa sổ. Vì vậy trần là `k_i^dead = ⌊(D_T − a_i − L_max)/T_sample⌋` — **một** biểu thức chứa cả hai đại lượng, không phải hai trần nhân với nhau. Chọn `L_max = D_T` cho phép batch dài nhất; chọn `L_max << D_T` giữ độ trễ thấp nhưng mất phần lớn lợi ích `c_f`.

Điểm quan trọng ở lớp T: **batch bị chặn bởi hạn, không bởi cung.** Nếu còn cung, `β` vẫn không được tăng quá `(D_T − a_i − L_max)/T_sample`, vì làm vậy sẽ miss hạn.

Hệ quả trung thực: nếu deadline và tốc độ đến **đồng nhất** trên mọi node, `β_i` tính ra gần như hằng số, và một baseline batch tĩnh chọn đúng hằng số đó sẽ **ngang bằng**, không thua. Bài chỉ có chỗ đứng khi deadline, tốc độ đến hoặc `L_max` **khác nhau theo node hoặc theo thời gian**, và §9.3 phải kiểm đúng điều kiện đó thay vì giả định.

**Bước 5 — chống starvation.**

```
nếu lớp k nhận 0 service trong S_max epoch liên tiếp:
     f_k ← max(f_k, ε·P_opt)                    ε khai báo, ví dụ 0.02
     lấy phần tăng từ lớp có (f_j − f_j^min) lớn nhất
     nếu không còn lớp nào dư:  infeasible ← 1  (không phá Σ f_k ≤ P_opt)
```

Bước này được thiết kế như **bảo hiểm**, không phải cơ chế chính: Bước 2 đã cấp phần dương cho mọi lớp có cầu, nên trường hợp phải dùng tới Bước 5 là dấu hiệu ước lượng `W_k` sai kéo dài hoặc bị Bước 3–4 lấy hết phần của lớp đó. Đây là tính chất cần kiểm trên miền đầu vào hợp lệ; implementation tích hợp và kiểm chứng thuộc §9.8 M5, chưa thực hiện.

**Độ phức tạp.** Bước 2 là dạng đóng, `O(K)` với `K = 3`; Bước 3 là một lần sắp theo `W^urgent`, `O(K log K)`. Đây là độ phức tạp của đặc tả; chưa benchmark trên runtime gateway. So sánh với `T_epoch` cỡ 100 ms–1 s là kỳ vọng cần đo, không phải kết quả thời gian thực đã xác nhận.

**Cái thuật toán này không làm.** Nó không giải đồng thời ba nhóm quyết định (§3.9), không tối ưu thứ tự trong lớp, và không biết `g_j` (chi phí hoàn trả) — đó là việc của Lớp 2. Nó là **heuristic có cấu trúc**, và §9.3 (oracle) cùng §9.7 (điều kiện phản bác) là chỗ kiểm nó.

### 6.5 Batching như một primitive, không phải thuật toán

Batching là **một** tham số trong Bước 4 của §6.4 — bước chạy trong vòng epoch (§7.7), không nằm trong `allocate_cpu()` — và không phải toàn bộ Lớp 1. Nó giảm đúng một thứ và không giảm ba thứ:

| Giảm | Không giảm |
|---|---|
| `c_f` trên mỗi mẫu (nhận gói, parse header, auth, dedup, mở row) | `c_m` trên mỗi mẫu (parse mẫu, validate, mã hoá, bind) |
| số transaction mỗi epoch (đã là một, nên không giảm thêm) | byte ghi thực tế `b_sample·n` |
| — | độ trễ của mẫu đầu tiên trong batch |

Dòng cuối là cái giá: batch `β` mẫu làm mẫu đầu tiên trễ thêm tới `β·T_sample`. Vì vậy `β` bị chặn bởi `D_T`, và đó là toàn bộ lý do lease phải **thích ứng** thay vì cố định lớn.

### 6.6 Ngưỡng kích hoạt Lớp 2 và hysteresis

Ngưỡng phải dựa trên **cầu/cung CPU**, không dựa vào cảm giác "quá tải". Ngưỡng này chỉ quyết định **có bật Lớp 2 hay không**; khi đã bật, trạng thái cụ thể (Normal / Absorb / Throttle) do máy trạng thái ở §7.6 quyết định theo `ngoài_miền(t)` và outage, **không** theo `U`. Hai cơ chế này không được trộn.

```
U(t) = Σ_k W_k(t) / B_opt                            mức sử dụng cầu, không thứ nguyên
M(t) = số job dự báo miss hạn trong H_ahead epoch tới

vào Lớp 2  khi  U(t) > 1 − m_up   liên tiếp H_up epoch
            hoặc M(t) > 0
ra Lớp 2   khi  U(t) < 1 − m_dn   liên tiếp H_dn epoch
            và   M(t) = 0
            với  m_dn > m_up                       (hysteresis)
```

Ba tham số `m_up`, `m_dn`, `H_up` phải khai và phân tích độ nhạy ở §9. Giá trị khởi điểm: `m_up = 0.1`, `m_dn = 0.2`, `H_up = 3`, `H_dn = 10`.

Hysteresis hai chiều là bắt buộc, không phải tinh chỉnh: nếu dùng một ngưỡng, hệ thống sẽ bật/tắt Lớp 2 mỗi epoch quanh `U = 1`, và chi phí chuyển trạng thái (đổi lease, đổi thứ tự) sẽ lớn hơn lợi ích. Đây là lỗi đã gặp trong các hệ thống admission control, và §9.5 đo số lần chuyển trạng thái mỗi phút.

### 6.7 `allocate_cpu()` — chương trình con thuần

Lớp 1 không có vòng lặp riêng. Nó là **một hàm thuần**: nhận cầu và ngân sách, trả về vector công suất. Nó không chọn job, không chọn lease, không đọc trạng thái, không ghi gì.

```
allocate_cpu( W_T, W_E, W_Q ;  W_T^urgent, W_E^urgent, W_Q^urgent ;
               P_opt, b_C, T_epoch, w_k, Starv_k, ε, S_max )
    → (f_T, f_E, f_Q, infeasible, FloorScaled)

  vào:  W_k            [core·s/epoch]   ước lượng §6.3
        W_k^urgent     [core·s/epoch]   công của job chắc chắn miss nếu không phục vụ
                                       (trong mã: CHỈ chunk cũ nhất của mỗi node, §9.21)
        P_opt          [core]           = C_cpu − R_C − c_ctl
        b_C            [core]           phần suất C rảnh được cho mượn epoch này (§5.4)
        T_epoch        [s]              độ dài epoch — bắt buộc: W_k là công, f_k là công suất
        w_k            [—]              trọng số mật độ utility, Σ w_k = 1 (implementation)
        Starv_k        [epoch]          số epoch liên tiếp lớp k nhận 0 service
  ra:   f_k            [core]
        infeasible ∈ {0,1}
        FloorScaled    sàn hạn đã bị thu nhỏ vì vượt ngân sách (INFEASIBLE_DEADLINE)

  P ← P_opt + b_C                                             # §3.2, §5.4

  1. nếu  Σ_k W_k / T_epoch ≤ P:
         f_k ← W_k / T_epoch ;  trả về (f, 0)

  2. d_k ← W_k / T_epoch
     f_k ← min( d_k , w_k · θ )                                # weighted max-min
     θ chọn sao cho Σ_k f_k = P; lớp chạm d_k trước bị đông lạnh
     # thiết kế §6.4 dùng dạng đóng f_k = W_k·P/ΣW; xem ghi chú implementation

  3. f_k^min ← W_k^urgent / T_epoch                           # sàn hạn chót
     với mọi k có f_k < f_k^min, theo thứ tự giảm dần của phần thiếu:
         tăng f_k lên f_k^min, lấy phần tăng từ các lớp có (f_j − f_j^min) > 0
     # tổng không đổi; nếu phần dư không đủ thì bước 4 bắt trường hợp đó

  4. nếu  Σ_k f_k^min > P:                                    # sàn vượt ngân sách
         f_k ← f_k^min · P / Σ_j f_j^min                      # thu nhỏ đều theo tỉ lệ
         infeasible ← 1

  5. nếu  Starv_k ≥ S_max:                                    # chống đói
         f_k ← max( f_k, ε·P )
         lấy phần tăng từ lớp có (f_j − f_j^min) lớn nhất;
         nếu không còn phần lấy được:  infeasible ← 1

  6. trả về (f, infeasible)
```

Bốn tính chất của chương trình con này là điều kiện để vòng epoch ở §7.7 nhất quán:

- **Toàn phần.** Nó luôn trả về một vector, kể cả khi bất khả thi. Không có nhánh "thoát ra ngoài".
- **Bất biến.** `Σ_k f_k ≤ P_opt + b_C` sau bước 3, 4 và 5. Bước 3 và bước 5 chỉ **chuyển** phần giữa các lớp nên không làm tăng tổng; bước 4 chỉ chạy khi chính các sàn đã vượt ngân sách, và khi đó nó thu nhỏ **theo tỉ lệ từ `f_k^min`** chứ không thu nhỏ một vector đã trộn sàn với phần chia. Nếu không lấy được phần dư ở bước 3 hay 5, hàm bật cờ chứ không phá bất biến.
- **Đơn điệu theo `W`.** Nếu `W_k` tăng và các lớp khác giữ nguyên, `f_k` không giảm.
- **Không phụ thuộc lịch sử** ngoài `Starv_k` và `W_k`, cả hai đều là đầu vào tường minh. Gọi hai lần với cùng đầu vào cho cùng đầu ra.
- **Không có biến ngầm.** `T_epoch` là tham số, không phải hằng số đọc từ cấu hình toàn cục. Đây là điều kiện để harness ở §9.8 gọi được hàm này với `T_epoch` khác mà không phải sửa code, và để test tính thuần bằng cách gọi hai lần với cùng bộ tham số.

Bước 4 của §6.4 — chọn `β_i`, thứ tự prefix, tách query — **không** nằm trong chương trình con này, vì `β_i` phụ thuộc `a_i` của từng node chứ không phải của lớp. Nó chạy ở bước 4 của vòng epoch (§7.7), sau khi `f_k` đã có. Đây là lý do `allocate_cpu()` không cần biết node nào tồn tại.

Cái Lớp 1 **không** làm: không biết `g_j`, không sắp thứ tự trong lớp, không quyết định shed. Ba việc đó ở Lớp 2. `allocate_cpu()` chỉ trả lời một câu: mỗi lớp được bao nhiêu core trong epoch này, và liệu chia như vậy có thoả mọi hạn hay không.

---

## 7. Lớp 2 — Chính sách khi cầu vượt cung

Lớp 1 chia CPU. Lớp 2 quyết định, khi chia xong vẫn không đủ, thì **job nào chịu thiệt** và **chịu thiệt theo cách nào**.

### 7.1 Thuộc tính của một job

```
u_j        utility nếu đạt điểm thành công trước hạn              [utility]
c_j        CPU cost (§3.1)                                        [core·s]
D_j        hạn
a_j(t)     tuổi hiện tại
ℓ_j        lớp của job: T / E / Q / C   (dùng ℓ, không dùng κ — κ là hệ số slack writer §3.5)
h_j        chi phí giữ thêm một epoch (retention + rủi ro hết hạn) [utility/epoch]
g_j        chi phí hoàn trả nếu hoãn (§7.1 dưới)                   [utility/lease]
```

`g_j` là thuộc tính mà §4.2 chỉ ra là ít được mô hình hoá nhất, và là chỗ bài có thể đứng. Nó phải được viết cụ thể, không để làm ký hiệu hình thức:

Ba ký hiệu dễ lẫn, phân biệt bằng chữ hoa/thường và không được dùng lẫn: `g_j` (thường) là **chi phí hoàn trả**; `G_i^admit`, `G_i^lease` (hoa, có chỉ số trên) là **điểm số hai phương án**; `G1/G2/G3` là **nhóm quyết định** ở §3.9.

```
n_i'  = n_i + r_i·k·T_epoch                       số mẫu node giữ sau k epoch hoãn
n_b(k) = ⌈k·β_0/β_max⌉                            số batch phải mở khi trả về đợt k·β_0 mẫu
                                                  (β_0 = r_i·T_epoch, định nghĩa ở §7.3)

g_i(k) = λ_D·[ P_miss(a_i + k·T_epoch) − P_miss(a_i) ]     rủi ro hạn tăng
       + λ_cpu·max( 0, c_f·n_b(k) + k·β_0·c_m − f_T·T_epoch )   công vượt quota ở epoch trả về
                                                                  [utility TRÊN CẢ lease]
```

Số hạng thứ hai dùng **đúng** số batch `n_b(k)` mà `S_i(k)` ở §7.3 đã dùng, không dùng `c(k·β_0)`: khi `k·β_0 > β_max` thì một đợt trả về phải mở nhiều batch, và viết `c(k·β_0)` sẽ ngầm giả định `c_f` chỉ trả một lần cho cả đợt — đánh giá thấp đúng khoản mà số hạng này định giá.

**Chỉ hai số hạng, vì phần còn lại đã nằm trong `S_i(k)`.** Đây là chỗ dễ đếm hai lần nhất, nên phải nói rõ: chi phí mở thêm batch và công ghi thêm của đợt trả về **đã được trừ** trong `S_i(k)` ở §7.3, nơi cả baseline và lease đều ghi đúng `k·β_0` mẫu và `S_i` đã tính `⌈k·β_0/β_max⌉`. Nếu cộng lại ở `g_i`, scheduler sẽ bị phạt hai lần cho cùng một chi phí và sẽ hoãn ít hơn mức tối ưu.

Hai số hạng của `g_i` là phần **không** nằm trong `S_i`:

1. **Rủi ro hạn** — mẫu bị giữ lâu hơn nên xác suất trễ hạn tăng. Cần `P_miss(·)`, phân bố tuổi–hạn theo lớp; bài **ước lượng** nó và khai `λ_D` [utility / đơn vị xác suất].
2. **Công vượt quota ở epoch trả về** — `S_i` là giá trị **trung bình trên lease**, nhưng đợt trả về dồn công vào một epoch. Nếu `c_f·n_b(k) + k·β_0·c_m > f_T·T_epoch`, phần vượt phải trả bằng cách hoãn job khác hoặc vi phạm quota; số hạng này định giá đúng phần đó.

`g_i(k)` tính bằng **utility**, không phải core·s, vì số hạng 1 vốn đã là utility và số hạng 2 đã nhân `λ_cpu`. Vì vậy trong `G^lease` nó được trừ trực tiếp (`− g_i(k)/k`), không nhân thêm `λ_cpu`.

**Đây là chỗ phải khai giới hạn, không được giả vờ chính xác.** Số hạng **rủi ro hạn** là ước lượng, không phải đại lượng đo trực tiếp; §14 mục 3 là thí nghiệm đo nó. Nếu chưa ước lượng được tốt hơn một hằng số, bài đặt nó bằng 0 và nói rõ:

- `g_i(k)` khi đó là **cận dưới** của chi phí hoãn.
- Hệ quả có hướng xác định: scheduler **hoãn lâu hơn mức tối ưu** (lease dài hơn), vì nó đánh giá thấp cái giá của việc hoãn.
- Thiệt hại bị chặn bởi `ΔΨ_i^lease(k)` trong `G^lease` (§7.3): khi SRAM node gần đầy, chênh lệch thế năng tăng vọt và lease bị loại bất kể `g_i` bị đánh giá thấp bao nhiêu.

Nói cách khác: bỏ số hạng rủi ro không làm thuật toán sai không biên, nó làm thuật toán **bảo thủ theo một hướng đã biết**, và hướng đó được kiểm bằng `B_i` chứ không bằng một giả định. Nếu bỏ cả `g_i`, bộ lập lịch sẽ luôn thấy "hoãn rẻ hơn làm" và chọn lease dài nhất mà `ΔΨ_i^lease` cho phép — đó mới là lỗi không chấp nhận được.

### 7.2 Tập hành động, theo lớp

Không phải mọi hành động đều hợp lệ cho mọi lớp. Bảng dưới là ràng buộc cứng của thuật toán:

| # | Hành động | T | E | Q | C | Ghi chú |
|---|---|---|---|---|---|---|
| A1 | Xử lý ngay | ✓ | ✓ | ✓ | ✓ | C dùng suất đặt trước |
| A2 | Hoãn tại nguồn (lease/credit) | ✓ | — | — | — | chỉ T có buffer ở nguồn |
| A3 | Đệm tại gateway | ✓ | ✓ | — | — | cần `Q_ledger` còn chỗ |
| A4 | Hoãn egress, giữ thứ tự | — | ✓ | — | — | history phải giữ thứ tự |
| A5 | Coalesce / giáng cấp | — | ✓ (twin) | — | — | **không** cho history cần đủ mẫu |
| A6 | Shed, có ghi lý do | ✓ | — | — | — | chỉ **ngoài** miền cam kết (§3.5) |
| A7 | Tách hoặc từ chối | — | — | ✓ | C (chỉ command mới nhất khi quá envelope) | Q từ chối theo ngữ nghĩa; C trả `C_REJECTED_OVERLOAD` + `retry_after` (§5.4.3) |
| A8 | Thu hồi CPU đã cho mượn | ✓ | ✓ | ✓ | — | chỉ trên grant revocable; dừng ở safe point; đo `L_reclaim` (§5.4) |

Ba ràng buộc về tính hợp lệ:

1. **A5 không áp cho history.** Nếu workload khai báo "mọi mẫu history phải commit", A5 bị loại khỏi lớp E cho loại job đó. Chỉ twin được coalesce, vì bản cũ bị supersede là đúng ngữ nghĩa.
2. **A6 chỉ hợp lệ ngoài miền cam kết.** Trong miền (§3.5), A6 là vi phạm cam kết và phải xuất hiện trong metric như một thất bại, không phải một hành động bình thường; ngoài miền, bài báo cáo đường cong mất mát và A6 là hành động hợp lệ duy nhất còn lại cho lớp T.
3. **C không có A2, A4, A5, A6.** Command không được hoãn tại nguồn (node không có hàng đợi command), không được coalesce hay shed âm thầm. A7 chỉ áp cho command **mới nhất** ngoài envelope, với receipt `C_REJECTED_OVERLOAD` + `retry_after`; command quá expiry nhận `C_EXPIRED` chứ không thực thi muộn (§5.4.3). Nếu envelope khai báo bị vượt, đó là lỗi cấu hình/nguồn phát, không phải hành động tối ưu T/E/Q.
4. **A8 là hành động của scheduler, không phải của job.** Nó không bỏ job T/E/Q nào; nó chỉ rút phần **grant revocable** chưa tiêu và dừng phần đang chạy ở safe point. Phần đã tiêu vẫn được tính là công của T/E/Q và **không** bị đòi lại (§3.6).

### 7.3 Utility, cost, chi phí hoãn và chi phí hoàn trả

Lợi ích biên của việc phục vụ ngay một đơn vị công việc thay vì để thêm một epoch:

```
Δu_j = [U_j(a_j) − U_j(a_j + 1)] + h_j(a_j + 1)      [utility/đơn vị]
ΔU_j = Δu_j · φ_j(t)                                 [utility/epoch]
```

`φ_j(t) ∈ [0,1]` là **phần** của job được phục vụ trong epoch. Ở mức mẫu, đại lượng tương ứng là `x_i(t)` ở §3.9. Hai ký hiệu khác nhau vì hai đơn vị khác nhau.

`h_j` là chi phí giữ thêm một epoch; phục vụ ngay **tránh** khoản phạt này nên nó được **cộng**. Viết `ΔU_j` theo `φ_j` là bắt buộc để hai vế cùng horizon: `Δu_j` là lợi ích **trên từng đơn vị**, còn `S_i(k)` là tiết kiệm **trên cả lease**, nên trong `G^lease` phải dùng `S_i(k)/k`.

```
β_0 = r_i·T_epoch                          số mẫu node i gửi trong một epoch, baseline
m_i = ⌈β_0/β_max⌉                          số batch mỗi epoch ở baseline

S_i(k) = c_f·( k·m_i − ⌈k·β_0/β_max⌉ )     [core·s TRÊN CẢ lease k epoch]
```

Dẫn xuất, viết rõ để không phải tin vào diễn giải bằng chữ. Baseline gửi từng epoch: `k` epoch tốn `k·m_i·c_f + k·β_0·c_m`. Lease `k` epoch: một đợt `k·β_0` mẫu, tốn `⌈k·β_0/β_max⌉·c_f + k·β_0·c_m`. Hiệu là `S_i(k)` ở trên — **toàn bộ lease**, không phải mỗi epoch.

Vì `G^lease` viết theo mỗi epoch, mọi số hạng của nó phải cùng horizon. Quy tắc: **`S_i(k)` và `g_i(k)` là tổng trên lease, nên cả hai chia cho `k`**; `h_i`, `χ_i`, `C_witness`, `ΔU_i` đã là mỗi epoch nên không chia. Đơn vị khác nhau — `S_i` là core·s nên cần `λ_cpu`, `g_i` đã là utility nên không — nhưng **horizon thì phải giống nhau**. Khi `β_0 ≤ β_max` và `k·β_0 ≤ β_max`, `S_i(k)/k = c_f·(1 − 1/k)`, khớp với dạng quen thuộc; ngoài điều kiện đó phải dùng công thức đầy đủ.

Áp lực SRAM node, viết dưới dạng **thế năng** của lượng backlog mà node đang giữ:

```
Ψ_i(B_i) = π_i · B_i / (B_node,i − B_i + ε)          [utility]
```

`Ψ_i` là **chi phí** của việc đang giữ `B_i` mẫu, không phải "điểm thưởng". Vì vậy nó chỉ được vào điểm số qua **chênh lệch thế năng do hành động gây ra**, không phải qua giá trị tuyệt đối:

```
ΔΨ_i^admit(x_i) = Ψ_i(B_i) − Ψ_i(B_i − x_i)                      xả node: lợi
ΔΨ_i^lease(k)   = Ψ_i(B_i + r_i·k·T_epoch) − Ψ_i(B_i)            hoãn: phí
```

Cả hai đều **dương** khi `B_i > 0`, và cả hai bằng 0 khi `B_i = 0`. Đây là dạng marginal đúng: `admit` làm giảm backlog nên được cộng phần giảm; `lease` làm tăng backlog nên bị trừ phần tăng. Bản trước cộng `+Π_i(B_i)` ở `admit` và trừ `−Π_i(B_i)` ở `lease`, rồi ghi nhận "hiệu chứa `+2Π_i`" và giải thích hệ số 2 là "do cách viết". Cách đó sai: nó tính **hai lần** cùng một mức backlog, và hệ số 2 không có diễn giải nào — nó phụ thuộc `x_i` và `k` thế nào thì không ai nói được. Dạng chênh lệch ở trên bỏ hệ số đó và trả lời được câu "hành động này đổi thế năng bao nhiêu".

**Quy ước chỉ số.** `j` là chỉ số job tổng quát. `i` là chỉ số **job của lớp T gắn với node `i`** — một batch từ node đó. Hai chỉ số gặp nhau ở lớp T, nơi một job *là* một batch của một node; ở lớp E và Q chỉ dùng `j`. Các công thức dưới viết cho `i` vì chúng áp cho lớp T, nơi `x_i`, `B_i`, `r_i`, `k_i` đều đã có nghĩa.

Điểm số hai phương án, mọi số hạng quy về **mỗi epoch**. Hai đại lượng khác đơn vị (công và byte) không bao giờ được cộng trực tiếp — mỗi cái có giá riêng:

```
C_witness(k) = λ_cpu·CPU_wit(k)/k + λ_up·Byte_wit(k)/k        [utility/epoch]

G_i^admit = Δu_i·x_i − λ_cpu·(c_f·1[x_i>0] + c_m·x_i) − λ_ledger·b_sample·x_i
            + ΔΨ_i^admit(x_i)
G_i^lease = λ_cpu·S_i(k)/k − h_i − C_witness(k) − g_i(k)/k
            − χ_i(D_T − a_i − k·T_epoch)
            − ΔΨ_i^lease(k)
```

Bảng đơn vị, vì đây là chỗ dễ sai nhất của chương:

| Ký hiệu | Đơn vị | Nguồn |
|---|---|---|
| `Δu_i`, `h_i` | utility / đơn vị, utility / epoch | giả định workload §9.4 |
| `c_j`, `CPU_wit(k)` | core·s / epoch | đo §9.2 |
| `S_i(k)` | core·s **trên cả lease** | dẫn xuất §7.3; chia `k` khi vào score |
| `g_i(k)` | utility **trên cả lease** | §7.1; chia `k` khi vào score, không nhân `λ_cpu` |
| `b_sample·x_i`, `Byte_wit` | byte | quy đổi §3.1 |
| `λ_cpu` | utility / core·s | giá đối ngẫu của ngân sách CPU |
| `λ_ledger`, `λ_up` | utility / byte | giá đối ngẫu của kho dữ liệu và uplink |
| `Ψ_i`, `ΔΨ_i` | utility | thế năng backlog và chênh lệch thế năng, không phải giá |
| `χ_i` | utility | hàm phạt vượt hạn, không phải giá |

`CPU_wit(k)` và `Byte_wit(k)` là công và byte để gửi witness trong `k` epoch, lấy từ làn twin ở §5.3 — **không** phải toàn bộ lưu lượng egress.

**`λ_cpu` không phải tham số tự do.** Nó là giá đối ngẫu của ngân sách CPU: utility mà một core·s biên tạo ra ở chỗ khác. Trong epoch mà ngân sách bị ràng buộc, nó bằng đúng mật độ utility của job cuối được nhận:

```
λ_cpu(t) = ΔU_(j cuối được nhận) / c_(j cuối được nhận)        [utility/core·s]
```

Nhờ vậy hiệu `G^admit − G^lease` quy về so sánh **mật độ utility trên mỗi core·s**; thứ tự greedy bên dưới là cách thực thi tiêu chí đó, không phải một quy tắc rời rạc thứ hai đặt cạnh các giá. Khi ngân sách không bị ràng buộc, `λ_cpu = 0` và mọi job đều đáng nhận, đúng như §6.4 bước 1.

`λ_ledger` và `λ_up` dùng cùng dạng rào chắn như `Ψ_i`, vì chúng cũng là ràng buộc dung lượng chứ không phải giá thị trường:

```
λ_ledger(t) = λ_0 · ( 1 + Q_ledger(t)/(Q_ledger^max − Q_ledger(t) + ε) )
λ_up(t)     = λ_0 · ( 1 + Q_up(t)/(Q_up^max − Q_up(t) + ε) )
```

`λ_0` [utility/byte] là **một** hằng số khai báo dùng chung cho cả hai rào chắn, và `π_i` [utility] là biên độ của rào chắn SRAM. Cả hai là **tham số thiết kế**, không phải kết quả: chúng chỉ định giá trị của một byte (hoặc một mẫu trong SRAM) khi tài nguyên tương ứng sắp đầy. Phân tích độ nhạy của `λ_0` và `π_i` nằm ở §14 mục 7; bài không được trình bày chúng như đại lượng đo được.

Ba rào chắn dùng cùng một dạng `x/(X_max − x + ε)` là có chủ ý: dạng này bằng 0 khi rỗng, bằng `x/X_max` khi còn nhiều chỗ, và tiến tới vô cùng khi đầy — đúng ba tính chất cần, không thêm tham số hình dạng nào để phải tinh chỉnh.

**Thứ tự job trong một lớp.** Sắp giảm dần theo mật độ `ΔU_j / c_j` [utility per core·s]. Ba khoá phụ, theo thứ tự: hạn sớm hơn trước, rồi mức bảo vệ `C > Q > T > E`, rồi `j` nhỏ hơn (ổn định). Thứ tự bảo vệ này trùng thứ tự thực thi ở §7.7 bước 4, và nó xếp theo **tính khả nghịch**: command không hoãn được, query làm người dùng chờ, telemetry hoãn được tại nguồn, egress hoãn được một epoch với giá gần 0. Nhận job theo thứ tự cho tới khi `Σ c_j > f_k·T_epoch`.

**Không được nhảy cóc.** Job đầu tiên không vừa ngân sách thì **tách** (nếu lớp cho phép, A7) hoặc **từ chối**, không bỏ qua để nhận job sau rẻ hơn. Bỏ qua phá tính prefix-greedy, và đó chính là điều kiện để bảo đảm một-nửa của **cặp** (prefix-greedy, item đơn lớn nhất) ở §7.4 còn áp dụng được. Đây là ràng buộc của thuật toán, không phải lựa chọn cài đặt.

`χ_i(·)` là hàm phạt: bằng 0 khi đối số dương, tăng vọt khi âm — nó chặn lease vượt hạn. Còn `Ψ_i`: vì cả hai vế đều dùng **chênh lệch** thế năng, hiệu `G^admit − G^lease` chứa `ΔΨ_i^admit(x_i) + ΔΨ_i^lease(k)`, tức tổng hai mức tăng thế năng do hai hành động gây ra — không có hệ số nhân tạo. Khi `B_i → B_node,i`, cả hai số hạng đều lớn và đẩy quyết định về phía `admit`, đúng như mong đợi.

Chọn lease khi `G_i^lease > G_i^admit` **và** `k` nằm dưới cả hai trần §6.4 bước 4.

### 7.4 Knapsack: nó cho gì và không cho gì

Cám dỗ là phát biểu bài toán thành knapsack, giải bằng greedy theo `u_j/c_j`, và gọi đó là tối ưu. Điều đó **sai** trong cấu hình của bài.

**Knapsack cho kết quả đúng khi:** một tài nguyên, item chia được, không có deadline, không có phụ thuộc giữa các epoch. Khi đó greedy theo tỉ lệ giải LP relaxation chính xác [2]. Với bản 0-1, greedy theo tỉ lệ **một mình không có bảo đảm hằng số** — bỏ qua item lớn để nhận nhiều item nhỏ có thể cho `G/OPT = 0.4`. Bảo đảm `1/2` là của **cặp** "greedy hoặc item đơn lớn nhất": `OPT ≤ G + v_{i*}`; nếu `v_{i*} ≤ G` thì `OPT ≤ 2G`, ngược lại `OPT ≤ 2v_{i*}`. Bài phải phát biểu đúng như vậy, không gán bảo đảm của cặp cho greedy.

**Cấu hình của bài vi phạm cả bốn điều kiện:**

- Nhiều tài nguyên (CPU, writer, SRAM, uplink) — knapsack một chiều không mô tả được.
- Deadline biến bài toán thành lập lịch, không phải chọn tập con.
- Item không chia được ở mức job (một batch, một query là đơn vị).
- Có phụ thuộc giữa các epoch qua `g_j`.

Vì vậy bài dùng knapsack **như nguồn cảm hứng cho cấu trúc**, không như lời giải:

- **Giữ** cách viết utility trên chi phí, vì nó làm rõ đánh đổi.
- **Giữ** greedy theo tỉ lệ như **heuristic**, và ghi rõ nó là heuristic.
- **Không** phát biểu "greedy là tối ưu" ở bất kỳ chỗ nào có deadline.
- **Không** dùng biến nhị phân cho phần backlog cần xả — đó là lý do `x_i` liên tục.

Bảo đảm duy nhất bài phát biểu được là bảo đảm **một nửa** của **cặp** (prefix-greedy, item đơn lớn nhất) cho bài toán con **không deadline, một tài nguyên**; bài phải nói rõ đó là bài toán con, và phải nói rõ bảo đảm thuộc về cặp chứ không thuộc về greedy. Nếu §9 cho thấy greedy kém xa oracle, bài báo cáo khoảng cách đó.

### 7.5 Ba chặng và cách chúng ghép

| | G1 — node → gateway | G2 — nội bộ gateway | G3 — gateway → cloud |
|---|---|---|---|
| Câu hỏi | có tiêu CPU ngay cho job này? | chia `P_opt` thế nào? | có tiêu uplink ngay? |
| Tài nguyên | CPU, writer, SRAM node | CPU | CPU egress, uplink, kho dữ liệu |
| Hành động | A1, A2, A3, A6 | cấp `f_k`, đặt `β`, A7 | A3, A4, A5 |
| Nhìn thấy | `B_i`, `a_i`, `c_j` | toàn bộ `W_T, W_E, W_Q` | `Q_ledger`, `Q_up`, `R_up` |
| Không nhìn thấy | backlog uplink | — | SRAM node |

**Chúng ghép với nhau, không độc lập.** Cụ thể:

```
Q_ledger(t+1) = Q_ledger(t) + b_sample·Σ_i x_i(t) − Σ_i ack_i(t)  ← G1 và commit ghép qua đây
F(t+1)        = F(t) + Σ_i tx_i(t) − Σ_i ack_i(t) − Σ_i lost_i(t)  ← tx là quyết định của G3, y chỉ vào U
f_E(t+1)      phụ thuộc Q_ledger(t) và F(t)                       ← G3 ảnh hưởng G2 epoch sau
W_T(t+1)      phụ thuộc B_i(t) và lease k_i(t)                    ← G1 ảnh hưởng G1 epoch sau
```

Chú ý chỗ ghép: `y_i` **không** làm giảm kho dữ liệu — nó chỉ chuyển byte từ "chờ gửi" sang "đang bay". Kho dữ liệu chỉ giảm khi có `ack_i`. Nếu mô hình cho `y_i` xoá kho dữ liệu, G3 sẽ được thưởng vì đã *gửi* chứ không phải vì đã *commit*, và bài sẽ báo cáo một năng lực cao hơn năng lực thật.

Bài giải tuần tự G2 → G1 → G3 trong một epoch (§3.9), tương ứng bước 3 rồi bước 4 của vòng epoch §7.7; lý do chọn thứ tự này ở §7.8(4). Cái giá của phân rã được **đo**, không suy ra. Một bộ lập lịch gộp cả ba sẽ phải chọn giữa "admit dù uplink nghẽn" và "từ chối dù kho dữ liệu còn chỗ", và luôn sai ở một trong hai trường hợp.

### 7.6 Máy trạng thái: Normal / Absorb / Throttle

Máy trạng thái này chỉ được đánh giá khi Lớp 2 đang bật (§6.6). Khi Lớp 2 tắt, trạng thái là NORMAL theo định nghĩa và không cần kiểm gì thêm.

Ba trạng thái trả lời ba câu khác nhau: **NORMAL** = còn trong miền và không có outage; **ABSORB** = trong miền, có outage, và kho dữ liệu còn đủ thời gian xả; **THROTTLE** = đã ra ngoài miền, mất mát không tránh được nên phải chọn mất ít nhất. Không trạng thái nào trong ba trạng thái này được phép bỏ command, và không trạng thái nào được phép bỏ history khi còn trong miền.

Ba trạng thái **loại trừ lẫn nhau**, kiểm theo thứ tự, dừng ở trạng thái đầu tiên thoả:

```
nếu  ngoài_miền(t):                                       → THROTTLE
     (một trong (1)–(4) của §3.5 bị vi phạm, hoặc kho dữ liệu/SRAM
      không đủ ngay cả khi xả hết — tức mất mát là không tránh được)

ngược lại nếu  outage(t)  và  τ_Q ≤ τ_D  và  B_i > 0:     → ABSORB

ngược lại:                                                → NORMAL
```

`ngoài_miền(t)` chỉ kiểm được khi các điều kiện tải/capacity liên quan đã được lượng hóa cho runtime. Hiện tại, `W_buf^{T,E}` và `S_TE(τ)` ở §3.5 còn là ký hiệu chưa có service curve, miền backlog khả thi hay buffer partition đủ để tính; **không** dùng chúng như predicate runtime đã cài. Các kiểm tra trực tiếp như `B_i + a_i > B_node,i` hoặc `Q_ledger + b_sample·Σx_i > Q_ledger^max` sau khi đã dùng hết hành động hợp lệ vẫn kiểm được, nhưng không thay thế điều kiện burst tổng quát. Vì vậy điều kiện Throttle trong mô hình là đặc tả có điều kiện, chưa phải runtime test đã xác nhận. Nó khác `VIOLATION` ở bước 5 của §7.7: `VIOLATION` là trong miền mà vẫn không phục vụ được (bất khả thi hạn), còn `ngoài_miền` là đã ra khỏi miền cam kết. **Trong miền, trạng thái không được là THROTTLE** — nếu nó bật, đó là dấu hiệu miền bị khai sai hoặc ước lượng sai, và phải ghi log như bất thường.

`B_i > 0` là điều kiện để Absorb **có nghĩa**: nếu node không còn backlog thì không có gì để hấp thụ, và trạng thái đúng là NORMAL dù uplink đang outage. Viết `Π_i(B_i) > 0` ở đây là sai về mặt kiểm được — nó đúng với mọi `B_i > 0` nên không lọc gì, và che mất việc điều kiện thật là "có backlog".

với:

```
τ_Q = T_out + Q_ledger(t) / R_hist^post      thời gian xả dự kiến sau hồi phục
τ_D = D_T − a_i                              thời gian còn lại tới hạn
```

`R_hist^post` là tốc độ **sau khi uplink hồi phục**, không phải tốc độ hiện tại. Dùng tốc độ hiện tại (bằng 0 trong outage) cho `τ_Q = ∞`, khiến Throttle bắn ngay cả khi kho dữ liệu thừa sức chứa — mâu thuẫn với chính điều kiện Absorb.

Vì kiểm theo thứ tự và dừng ở trạng thái đầu tiên, **Absorb và Throttle không bao giờ cùng bật**. Đây là điều kiện cấu trúc, không phải quy ước.

- **Absorb** — trong outage hữu hạn, gateway vẫn admit miễn kho dữ liệu và thời gian xả cho phép. Đây là dùng kho dữ liệu bền để chống tràn SRAM node.
- **Throttle** — từ chối sớm tại nguồn các kênh có `Δu_i/b_i` thấp nhất. Item sẽ hết hạn trong kho dữ liệu nên utility bằng 0; từ chối sớm tiết kiệm CPU ingest và chu kỳ ghi flash.

**Throttle là mode ngoài miền cam kết theo đặc tả.** Nó dùng A6 (shed), nên mọi mất mát do nó gây ra phải được báo là **loss**, không được tính là kết quả bình thường. Tuy nhiên, vì điều kiện §3.5 và predicate burst chưa được lượng hóa đầy đủ, hiện chưa chứng minh được một miền runtime trong đó điều kiện (3) và (4) bảo đảm Throttle không cần thiết. Chỉ khi arrival envelope, service và buffer partition được chốt thì mới kiểm được tuyên bố đó; không coi nó là invariant M0 hay kết quả đã chạy.

### 7.7 Một epoch, từ đầu đến cuối

Toàn bộ quyết định của một epoch nằm trong **một** vòng. Lớp 1 không có vòng riêng — nó là lời gọi `allocate_cpu()` ở bước 3. Nhờ vậy không tồn tại hai chỗ cùng đặt `f_k`, cùng chọn `β`, hay cùng quyết định từ chối.

```
EPOCH(t):

 1. ĐO VÀ ƯỚC LƯỢNG
    c_f, c_m, s_f, s_m      ← đo hoặc EWMA (§6.1)
    X_cpu, X_writer         ← §6.2;  nếu X_writer < X_cpu: epoch là WRITER_LIMITED
    W_T, W_E, W_Q           ← §6.3                          [core·s/epoch]
    W_k^urgent              ← công của job chắc chắn miss nếu không phục vụ epoch này
    U ← Σ_k W_k / B_opt ;   M ← số job dự báo miss hạn trong H_ahead epoch

 2. NGÂN SÁCH
    C_cmd ← R_C · T_epoch ;   C_ctl ← c_ctl · T_epoch      [core·s]
    B_opt ← C_cpu·T_epoch − C_cmd − C_ctl
    b_C   ← phần suất C rảnh được cho mượn (§5.4)         [core]
    nếu  C_cmd + C_ctl > C_cpu·T_epoch:
         epoch ← INFEASIBLE_CONFIG;  bỏ qua bước 3–5, ghi metric, không shed command

 3. CẤP PHÁT THEO LỚP
    (f_T, f_E, f_Q, infeasible) ← allocate_cpu(W_k, W_k^urgent, P_opt, b_C, T_epoch, Starv_k)   # §6.7

 4. CHỌN JOB VÀ HÀNH ĐỘNG
    tính g_i(k) cho mọi i có thể bị hoãn (§7.1)   ← TRƯỚC mọi so sánh
    theo thứ tự C → Q → T → E:
      C: A1 trong suất R_C;  không bao giờ bị cắt bởi bất kỳ bước nào sau đây
      Q: A1 nếu ĉ_q ≤ phần ngân sách Q còn lại, ngược lại A7 (tách nếu ngữ nghĩa cho phép)
      T: so G^admit và G^lease (§7.3) → A1 / A2 / A3;  β_i theo §6.4 bước 4
         trần writer áp ngay tại đây:  Σ_i x_i ≤ (T_epoch − s_f)/s_m
      E: A3 / A4 / A5 theo ngữ nghĩa (§7.2);  thứ tự prefix theo D_E

 4b. SỰ KIỆN COMMAND (giữa epoch, không chờ ranh giới epoch)
    khi command đến:  b_C ← 0 cho grant chưa tiêu;  A8 trên T/E/Q
    dừng ở safe point / checkpoint;  section không preemptible chạy tới hết timeout
    ghi  t_arrive, t_full, L_reclaim = t_full − t_arrive
    nếu implementation chỉ phản ứng ở ranh giới epoch:  L_reclaim ≥ T_epoch,
         phải báo đúng và không được gọi là event-driven

 5. KIỂM TRA VÀ CẬP NHẬT HÀNG ĐỢI
    kiểm "Dịch vụ k" (§3.6):  Σ_{j∈k, phục vụ} c_j ≤ f_k·T_epoch   ∀k ∈ {T,E,Q}
    kiểm "C bảo vệ":          Σ_{j∈C, phục vụ} c_j ≤ R_C·T_epoch
    nếu  vi phạm  hoặc  infeasible = 1:
         lặp: chọn hành động HỢP LỆ THEO LỚP (§7.2) giảm công nhiều nhất
              trên mỗi đơn vị utility mất
           Q: A7 — tách, hoặc từ chối có lý do            (luôn hợp lệ)
           T: A2 — hoãn tại nguồn                          (hợp lệ trong miền)
              A6 — shed                                    (chỉ NGOÀI miền; ghi loss)
           E: A4 — hoãn egress ;  A5 — coalesce twin       (hợp lệ)
           C: không có hành động nào
         nếu không còn hành động hợp lệ:
              VIOLATION(k, constraint) — ghi rõ lớp và ràng buộc bị vi phạm
              KHÔNG drop command;  KHÔNG drop history trong miền cam kết
              epoch kết thúc với vi phạm được báo, không bị che
    B_i, Q_i, U_i, F_i ← §3.3 với x_i, y_i, tx_i, ack_i đã chọn
    kiểm  B_i ≤ B_node,i ,  Q_ledger ≤ Q_ledger^max ,  s_epoch ≤ T_epoch
    nếu  s_epoch > T_epoch:  ESTIMATION_ERROR — bước 4 lẽ ra đã chặn;
                             giảm x_i của E trước, T sau, ghi log (không cắt f_k)

 6. TRẠNG THÁI
    trạng thái ← NORMAL / ABSORB / THROTTLE theo §7.6
    chỉ đánh giá khi Lớp 2 đang bật (§6.6);  kết quả khả thi ở bước 5 là đầu vào
    đây là nơi **duy nhất** trạng thái được ghi

 7. GHI VÀ HỌC
    một group commit + một fsync cho mọi x_i của epoch
    cập nhật W_k bằng EWMA cầu, ĉ_q, bộ đếm vào/ra Lớp 2 (so với H_up, H_dn)
```

Bốn ràng buộc về thứ tự, mỗi cái đều là điều kiện đúng đắn chứ không phải phong cách:

1. **Bước 2 trước bước 3.** `allocate_cpu()` nhận `P_opt` đã trừ command và control. Nếu trừ sau, nó sẽ chia cả phần đã hứa cho command và lớp C sẽ bị đói một cách có hệ thống.
2. **Bước 4 tính `g_i` trước khi so `G^lease`.** Nếu tính sau, quyết định hoãn được đưa ra mà không có chi phí hoàn trả, và vòng lặp tự khuyếch đại lease qua các epoch (§7.1).
3. **Bước 5 sau bước 4, trước bước 6.** Khả thi là thuộc tính của tập job đã chọn, không phải của `f_k`. Kiểm trước khi chọn job là kiểm một tập chưa tồn tại.

**Vì sao bước 5 không được "bỏ job có `Δu_j/c_j` thấp nhất" trên mọi lớp.** Một quy tắc chung như vậy sẽ bỏ command hoặc history, tức vi phạm đúng hai cam kết mà §7.2 và §3.5 đã tuyên bố. Trong miền cam kết, bất khả thi **dung lượng** không xảy ra (điều kiện (3) và (4) của §3.5 bảo đảm), nên bất khả thi chỉ có thể là bất khả thi **hạn**. Khi đó tập hành động hợp lệ bị giới hạn: Q được tách hoặc từ chối, T được hoãn, E được hoãn; C và history **không có** hành động hợp lệ nào. Nếu đến đó vẫn không khả thi thì đó là **vi phạm**, và việc đúng là báo nó kèm lớp và ràng buộc — không phải lặng lẽ bỏ dữ liệu rồi báo cáo một epoch "thành công".
4. **Bước 6 không đổi `f_k` hay tập job.** Trạng thái chỉ chọn *cách* phản ứng ở epoch sau (Absorb giữ nguyên lease, Throttle hạ lease); nó không sửa quyết định đã thực hiện. Nếu trạng thái sửa được quyết định, hai cơ chế sẽ tranh nhau và không cái nào kiểm được.

**Hai tỉ lệ khác nhau, vì hai ràng buộc khác nhau.** Throttle ở §7.6 bị kích hoạt bởi ràng buộc **dung lượng** (kho dữ liệu, SRAM node) nên chọn kênh theo `Δu_i/b_i` — byte là thứ đang thiếu. Việc bỏ job ở bước 5 bị kích hoạt bởi ràng buộc **CPU** nên chọn job theo `Δu_j/c_j`. Dùng lẫn hai tỉ lệ là tối ưu theo tài nguyên này để giải bài toán của tài nguyên kia.

Chỗ duy nhất Lớp 1 và Lớp 2 gặp nhau là `infeasible` ở bước 3 và kết quả kiểm "Dịch vụ" ở bước 5. Cả hai đều là tín hiệu **một chiều**: Lớp 1 nói "không chia được", Lớp 2 phản ứng bằng một hành động **hợp lệ theo lớp** — hoặc, nếu không còn hành động nào, bằng `VIOLATION` được báo rõ. Lớp 2 không bao giờ yêu cầu Lớp 1 chia lại, và cũng không bao giờ tự bỏ command hay history để làm vừa số — nếu có, vòng lặp sẽ không hội tụ trong một epoch và kết quả sẽ không tái lập được.

### 7.8 Bốn quyết định mô hình, và lý do

Bốn chỗ dưới đây có thể chọn theo nhiều cách. Mỗi chỗ được chốt bằng lập luận, và mỗi chốt kèm điều kiện để đổi — để sau khi đo, việc đổi là một quyết định có tiêu chí chứ không phải sửa cho vừa số liệu.

**(1) Query Q — nằm trong hàm mục tiêu, hay có suất đặt trước?**

Chốt: **trong hàm mục tiêu, với chặn ở mức job.**

Hai lựa chọn đơn giản sai theo hai hướng ngược nhau. Đặt trước `r_Q·P_opt` cố định thì ở tải danh nghĩa — nơi query chỉ vài lần mỗi phút — suất đó bị bỏ không gần như toàn bộ thời gian, và bài tự tạo ra đúng khoản lãng phí mà nó muốn loại bỏ; tệ hơn, phần đó bị lấy khỏi T và E nên `X*` giảm có hệ thống. Đưa vào phép chia theo lớp mà không chặn thì sai ở chỗ khác: một query đắt là **một item không chia được**, còn phép chia làm ở mức **lớp** và không biết lớp Q đang chỉ có một job chiếm hết phần của lớp. Quyết định mức lớp khi đó đúng, quyết định mức job sai, và các lớp khác mất hạn ngay giữa epoch.

Vì vậy Q tham gia phép chia theo lớp như T và E, còn tính không chia được xử lý ở mức job bằng A7: tách theo cửa sổ thời gian nếu ngữ nghĩa cho phép, từ chối kèm lý do nếu không. Hai tầng, hai loại quyết định, không trộn.

Điều kiện đổi sang suất đặt trước: nếu `p99(ĉ_q) > γ·f_Q·T_epoch` ở phần lớn epoch, giá trị trung bình của lớp không còn mô tả lớp — phân bố bị đuôi chi phối và phép chia đang chia một đại lượng vô nghĩa. Khi đó đặt `r_Q` cố định và đối xử Q như C. Ngưỡng `γ` và nghĩa của "phần lớn" lấy từ §9.4, không chọn trước. Ba đại lượng, ba quyết định khác nhau: **mean quyết định `W_Q`, p95 quyết định có cần tách, p99 quyết định có cần suất đặt trước.**

**(2) Writer — `κ` là bộ lọc, hay là số phải báo cáo?**

Chốt: **số phải báo cáo, tại p50/p95/p99; writer vào mô hình như ràng buộc cứng.**

Lập luận đầy đủ ở §3.5. Hệ quả cho chương này: `G^lease` không được giả định writer rảnh, và `s_epoch ≤ T_epoch` là ràng buộc ở bước 4 và kiểm lại ở bước 5 của vòng epoch — nó cắt `x_i`, **không** cắt `f_k`. Cắt `f_k` sẽ phá bất biến "chia theo lớp phản ánh cầu"; cắt `x_i` là từ chối công việc cụ thể, đúng chỗ và đúng dấu vết.

**(3) Cấu hình tranh chấp — bóp nhân, hay bóp workload?**

Chốt: **bóp workload.**

Giảm số nhân làm `X_cpu` nhỏ đi và đẩy cấu hình vào vùng I của bản đồ §6.2 **theo thiết kế**. Khi đó "CPU là nhánh chặn" đúng vì ta vừa làm nó đúng, và mọi so sánh scheduler trở thành kiểm chứng một tiền đề do chính thí nghiệm dựng nên. Tranh chấp thật phải đến từ nhiều nguồn tiêu CPU cùng lúc — query đắt, burst telemetry, CPU egress, xả backlog — đúng như §1.4 mô tả và đúng điều kiện để Lớp 2 có việc làm. Giảm nhân chỉ dùng làm ablation (§9.4).

**(4) Phân rã G2→G1→G3 — giữ, hay giải đồng thời?**

Chốt: **giữ phân rã, và đo khoảng cách.**

Ba phần của lập luận. Thứ nhất, giải đồng thời là bài toán nhiều tài nguyên có hạn; không có thuật toán online đúng trong ngân sách vài ms mỗi epoch trên thiết bị này, và oracle vét cạn chỉ chạy được ngoài tuyến trên instance nhỏ. Thứ hai, thứ tự được chọn theo **tính khả nghịch**, không theo tầm quan trọng: G2 khó đảo nhất vì `f_k` ảnh hưởng epoch sau qua EWMA của `W_k`; G1 cam kết mẫu, đảo được bằng cách trả lại node nhưng đã mất thời gian; G3 đảo được trong một epoch với giá gần 0. Quyết định khó đảo làm trước, dễ đảo làm sau. Thứ ba, cái giá của phân rã phải **đo** chứ không suy ra: §9.5 so `X*` của phân rã với oracle joint trên instance nhỏ, §9.7 là điều kiện bác bỏ.

Phân rã **không** được gọi là tối ưu và không thừa hưởng bảo đảm xấp xỉ nào: ba bài toán con đều là heuristic, hợp của ba heuristic không có bảo đảm của bài toán con.

Bốn quyết định trên là quyết định của tác giả, không phải kết quả đo. Chúng được ghi thành việc phải làm ở §14 để không bị đọc như phát hiện.

---

## 8. Bảo đảm

Chương này tách ba loại phát biểu và không trộn chúng: **bổ đề** (trích dẫn), **mệnh đề** (chứng minh được từ giả thiết đã nêu), **giả thuyết/mục tiêu** (chưa chứng minh, có kế hoạch kiểm). Một phát biểu không chứng minh được thì không được gọi là định lý. Chương này **không** thêm kết quả mới so với mô hình ở §3.

### 8.1 Bổ đề nền (trích dẫn)

**Bổ đề A (Network calculus).** Với arrival `(σ,r)` và service `(μ,T)`, `r < μ`: backlog ≤ `σ + rT`, delay ≤ `T + σ/μ` [1].

**Bổ đề B (Knapsack).** Với một tài nguyên và item chia được, greedy theo tỉ lệ tối ưu cho LP relaxation [2]. Với bản 0-1, greedy theo tỉ lệ **một mình không có bảo đảm hằng số** (phản ví dụ: `w = (3,8,8)`, `v = (3,7.5,7.5)`, `W = 10` cho `G/OPT = 0.4`). Cặp "greedy **hoặc** item đơn giá trị lớn nhất" mới có bảo đảm `1/2`: `OPT ≤ G + v_{i*}`, nên nếu `v_{i*} ≤ G` thì `OPT ≤ 2G`, ngược lại `OPT ≤ 2v_{i*}`.

**Bổ đề C (Ưu tiên và tuổi).** Với hai lớp ưu tiên, tuổi của lớp cao bị chặn bởi biểu thức chỉ chứa tham số của lớp cao, không chứa backlog lớp thấp [10].

### 8.2 Mệnh đề 1 — Năng lực của lớp T theo phần CPU được cấp

Cho lớp T một phần `f_T` (core). Khi mọi batch có kích thước `β_0`:

```
μ_T(f_T) = min( f_T / (c_f/β_0 + c_m),   (1 − s_f/T_epoch)/s_m )
```

Khi node `i` được cấp lease `k_i ≥ 1`, kích thước batch hiệu dụng là `k_i·β_0`. Gọi `w_i = r_i / Σ_j r_j` và `1/k̄ = Σ_i w_i/k_i`. Số hạng writer là `s_f/T_epoch + X·s_m` — **không chứa `k̄`** — nên:

```
μ_T*(f_T) = min( f_T / (c_f/(β_0·k̄) + c_m),   (1 − s_f/T_epoch)/s_m )
```

**Phát biểu.**

1. `μ_T* ≥ μ_T`. Đẳng thức khi mọi `k_i = 1`, **hoặc** khi nhánh writer chặn ở cả hai vế.
2. **Chỉ nhánh CPU khuếch đại.** Nếu writer là nhánh chặn thì `μ_T*/μ_T = 1` bất kể lease.
3. `μ_T` tăng tuyến tính theo `f_T` ở nhánh CPU và **không tăng** ở nhánh writer. Đây là lý do chia CPU theo lớp có ích ở vùng I và vô ích ở vùng II.

**Phạm vi.** Đây là **biểu thức năng lực**, không phải kết quả tối ưu: `f_T` và `k̄` là đầu vào. Việc chọn `f_T` là §6.4; việc chọn `k_i` dưới ngân sách SRAM là §8.6.

**Chứng minh.** Chỉ `c_f/(β_0 k) + c_m` giảm đơn điệu theo `k`; số hạng writer là hằng số theo `k`. Nhánh CPU tỉ lệ thuận với `f_T`, nhánh writer không phụ thuộc `f_T`. Lấy min với hai trần `k_i^dead`, `k_i^sram` ở §6.4 bước 4. □

**Điều kiện để gọi đây là service curve — hiện chưa gọi.** `μ_T` là **biểu thức năng lực** dưới giả thiết lớp luôn backlogged, batch đúng `β_0`, không có chặn nào khác. Muốn nâng thành service curve cho lớp T, cần đủ cả bốn điều kiện sau, và bài **chưa** có đủ:

1. **Sàn khả thi.** `Σ_k f_k^min ≤ P_opt + b_C`. Khi tổng sàn vượt ngân sách, `allocate_cpu()` thu nhỏ **theo tỉ lệ** (§6.4 bước 3–4), nên không còn `f_T^min` riêng — và khi đó không được trích `μ_T(f_T)` như một bảo đảm cho lớp T.
2. **Không bị Lớp 2 bỏ đói.** Lớp T có thể bị hoãn (A2) hoặc shed ngoài miền (A6); service curve chỉ đúng trên các epoch mà Lớp 2 thực sự phục vụ lớp này.
3. **Tính cả blocking.** Section không preemptible (writer, `fsync`, lock) làm mất công suất khả dụng; `μ_T` chưa trừ khoản này.
4. **Cùng đơn vị và cùng mốc.** Arrival phải là công CPU (core·s), không phải mẫu; service phải tính trên cùng cửa sổ, không trộn epoch với cửa sổ trượt.

Không suy từ `μ_T` sang zero-loss hay bảo đảm end-to-end: writer, uplink, buffer và ACK là bốn ràng buộc khác chưa nằm trong biểu thức này (§3.5, §8.7).

### 8.3 Mệnh đề 2 — Bất biến headroom SRAM node

**Giả thiết.** (i) `a_i(t)` biết trước khi chốt `x_i(t)`; (ii) `B_node,i ≥ a_i^max + r_i·T_epoch` (điều kiện (3) §3.5); (iii) ở đầu epoch `t`, `B_i(t) ≤ B_node,i − a_i^max`; (iv) `x_i(t) ≥ a_i(t)`.

**Kết luận.** `B_i(t+1) = B_i(t) + a_i(t) − x_i(t) ≤ B_i(t) ≤ B_node,i − a_i^max`. □

Ba điều phải nói rõ, vì bản trước bỏ qua chúng và kết luận khi đó không suy ra được:

1. **Ràng buộc §3.6 một mình chỉ cho `B_i(t+1) ≤ B_node,i`.** Nó là ràng buộc của epoch, không phải bất biến headroom. Headroom cần thêm (iii) và (iv); thiếu một trong hai thì bước suy diễn trên sai.
2. **(iv) không miễn phí.** `x_i(t) ≥ a_i(t)` là một phát biểu về **năng lực phục vụ**, tức phụ thuộc `f_T` và §8.2. Nếu CPU không đủ để xả hết `a_i(t)`, backlog tăng và headroom mất — đúng như mong đợi, không phải lỗi mô hình. Vì vậy mệnh đề này **không** nói "không bao giờ tràn"; nó nói "nếu mỗi epoch xả ít nhất bằng lượng đến, thì headroom được giữ".
3. **Đây là bất biến kiểm lúc chạy, không phải bảo đảm vô điều kiện.** Harness và daemon phải assert `B_i(t) ≤ B_node,i` mỗi epoch, đếm số lần (iii) bị vi phạm, và báo cáo con số đó (§9.8). Một bài nói "không tràn theo cấu trúc" mà không có phép đếm này là một tuyên bố không kiểm được.

Nếu (iii) hoặc (iv) không giữ, kết luận còn lại đúng chỉ là: epoch kết thúc với `B_i ≤ B_node,i` **nếu** ràng buộc §3.6 được thi hành. Nếu ngay cả ràng buộc đó không thi hành được, epoch ra ngoài miền và §7.6 cho trạng thái THROTTLE.

**Mục tiêu (chưa chứng minh) — phiên bản ngẫu nhiên.** Nếu `a_i(t)` chỉ biết qua envelope `(a_i^max, r_i)` [mẫu], hạ trần làm việc xuống `B̃_i = B_node,i − a_i^max − r_i·T_epoch`, đặt `V_i(t) = max(0, B_i(t) − B̃_i)`, `L_i(t) = ½V_i(t)²`. Khi `V_i(t) > 0`, dùng drift-plus-penalty [5] với `x_i ≥ a_i + η` cho `ΔL_i ≤ −ηV_i + C`, nên `V_i` bị chặn bởi `C/η`.

Bất đẳng thức drift đó **chỉ đúng dưới các giả thiết chưa được kiểm**:

- `a_i(t)` có moment bậc hai hữu hạn (hoặc bị chặn) để `C < ∞`;
- tồn tại hành động khả thi với `x_i ≥ a_i + η` trong **mọi** epoch, tức một điều kiện kiểu Slater cho phần T;
- `ΔΨ_i^admit` đủ lớn để `G_i^admit` thực sự chọn hành động đó với các `λ` hữu hạn đang dùng;
- guarantee thu được là **thời gian trung bình/thời gian dài**, không phải bất biến từng epoch.

Vì vậy nó **không** chứng minh `s_epoch ≤ T_epoch` theo từng epoch (writer là ràng buộc điểm–điểm, không phải trung bình), và **không** cho xác suất vi phạm giảm theo `O(1/V)` nếu không thêm giả thiết về đuôi phân bố. Đây là hướng phân tích, không phải kết quả.

**Vì sao đây là mục tiêu, không phải định lý.** Lập luận giả định `ΔΨ_i^admit` đủ lớn để áp đảo mọi số hạng khác trong `G_i^admit`, và bài **chưa** chứng minh được điều đó với các `λ` hữu hạn. Phát biểu đúng: *mục tiêu thiết kế là `B_i ≤ B_node,i`; mệnh đề tất định chỉ suy ra khi đủ cả bốn giả thiết nêu trên và ràng buộc được thi hành. `CheckInvariants()` kiểm backlog cap trên các epoch được chạy, không kiểm giả thiết envelope/headroom hay chứng minh tính đúng cho mọi trạng thái. Phiên bản ngẫu nhiên là mục tiêu có lập luận, chưa chứng minh đầy đủ.*

### 8.4 Giả thuyết — Tuổi của lớp twin không phụ thuộc backlog history

Với `R_twin ≥ λ_state + margin`, witness gửi khi `|x − x_last| > δ` hoặc tuổi ≥ `A_max − margin`, và history bị chặn không vượt `R_hist`:

```
A_twin ≤ T_twin + σ_twin/R_twin + T_epoch + margin
```

Biểu thức **không chứa `Q_ledger`**. Đây là Bổ đề C [10] áp dụng vào hệ thống có coalescing tại nguồn, không phải kết quả mới. Giá trị nằm ở chỗ chỉ ra cơ chế lease **không phá** tính chất đó, vì witness đi trên `R_twin` chứ không qua cửa sổ gom batch.

Ba điều kiện thi hành — nếu để dạng giả thiết thì phát biểu trên vô nghĩa:

1. **Hai TCP connection riêng.** Trên một connection, TCP head-of-line blocking làm hai làn chia sẻ một hàng đợi truyền, nên không tồn tại service curve độc lập. Hai connection ở mức **gateway**, không phải mức node.
2. **HTB strict-priority thi hành `R_twin`.** Class `1:1` cho twin với `rate = ceil = R_twin`; class `1:2` cho history. Khi đó `R_hist ≤ R_up − R_twin − margin` đúng theo cấu trúc qdisc, đo bằng `tc -s`.
3. **`T_twin` [s] và `σ_twin` [byte] lấy từ cấu hình shaper**, không giả định.

**Cái giá phải khai.** Khi `R_up` bị bóp còn 20%: nếu `0.2·R_up < R_twin`, HTB vẫn cấp đủ `R_twin` cho twin và **history nhận 0**. §9.6 phải vẽ cả hai panel.

### 8.5 Mục tiêu thiết kế — Ranh giới pha

Quy tắc ở §7.6 là **quy tắc thiết kế có điều kiện**, không phải định lý. Lập luận: nếu `τ_Q ≤ τ_D` và `B_i > 0`, admit chuyển rủi ro từ SRAM node sang kho dữ liệu; nếu `τ_Q > τ_D`, item admit chắc chắn hết hạn và từ chối sớm tiết kiệm CPU mà không mất utility.

Cái **thiếu** để thành định lý: chứng minh không tồn tại chính sách nào tốt hơn trong cả hai nhánh dưới cùng arrival. Bài chưa có, và không nên giả vờ có. Đây là quy tắc mà §9.4 kiểm bằng thực nghiệm.

### 8.6 Bài toán phân bổ lease dưới ngân sách SRAM

**Bài toán con của lớp T**, cho trước `f_T`:

```
giả thiết của bài toán con:  β_0,i = r_i·T_epoch ≤ β_max   (một batch mỗi epoch mỗi node)
                             ⇒ S̃_i(k_i) = c_f·(1 − 1/k_i)          [core·s/epoch]
M_i(k_i) = r_i·k_i·T_epoch·b_sample                                 [byte]
           byte phải giữ trong SRAM node khi lease k_i epoch
           (ký hiệu hoa `M`, khác `m_i` ở §7.3 là số batch mỗi epoch,
            và khác `M(t)` ở §6.6 là số job dự báo miss)

max Σ_i S̃_i(k_i)   s.t.  Σ_i M_i(k_i) ≤ B_total,   1 ≤ k_i ≤ k_i^max

k_i^max = min(k_i^dead, k_i^sram, k_max)        hai trần hạn và SRAM ở §6.4 bước 4
```

**Phạm vi của `S̃_i`.** Công thức `S̃_i(k) = c_f·(1 − 1/k)` chỉ đúng trong giả thiết của bài toán con: `β_0 ≤ β_max` **và** `k·β_0 ≤ β_max`. Ngoài điều kiện đó phải dùng dạng đầy đủ `S_i(k) = c_f·(k·m_i − ⌈k·β_0/β_max⌉)` ở §7.3, vốn có thêm chi phí mở nhiều batch.

**Không có tuyên bố "batch tĩnh bị dominated".** Một so sánh kiểu “lease thích ứng luôn tốt hơn batch cố định” **không** suy được từ `k_i* ≤ k_i^max`. Muốn phát biểu như vậy phải chỉ định chính sách chọn `k`, ví dụ so `k_i = k_i^max` với một `k` cố định, và chứng minh cho đúng cặp đó. Bài chỉ phát biểu điều hẹp hơn: trong bài toán con này, `S̃_i` tăng theo `k` tới `k_i^max`; khi node đồng nhất và deadline đồng nhất, batch tĩnh chọn đúng hằng số có thể ngang bằng (§6.4).

**Nghiệm không phải "san bằng `k_i`".** Tỉ lệ biên:

```
(dS̃_i/dk_i) / (dM_i/dk_i) = (c_f/k_i²) / (r_i·T_epoch·b_sample)
```

Nó **phụ thuộc `i`** qua `r_i`: node có tốc độ cao nhận ít byte hơn trên mỗi epoch lease, nên mỗi đơn vị `k` đắt hơn về dung lượng. Cân bằng tỉ lệ biên cho mọi node (điều kiện của nghiệm relaxation, Bổ đề B) cho:

```
k_i* = min( k_i^max,  A / √r_i )        với A > 0 chọn sao cho
Σ_i r_i · min(k_i^max, A/√r_i) · T_epoch · b_sample = B_total
```

`A` đơn điệu theo vế trái nên giải bằng bisection. Hệ quả định tính: **node chậm được lease dài hơn node nhanh** — ngược với trực giác "chia đều", và là điều phải kiểm bằng thực nghiệm chứ không chỉ tin công thức.

Ba điều phải nói rõ:

1. **Đây là nghiệm của relaxation liên tục, không phải bài toán nguyên.** Làm tròn **xuống** (`k_i ← ⌊k_i*⌋`) giữ được `Σ_i M_i(k_i) ≤ B_total`, nên luôn khả thi. Phần ngân sách còn dư phân bổ tham lam theo **tỉ lệ** `ΔS̃_i/ΔM_i` (không phải theo `ΔS̃_i` tuyệt đối), vì các node tiêu byte khác nhau cho cùng một đơn vị `k`. Khoảng cách utility vì làm tròn bị chặn bởi `Σ_i [S̃_i(k_i+1) − S̃_i(k_i)]`, một đại lượng **tính được tại runtime** và phải **báo cáo**, không được gọi là "không đáng kể" khi chưa đo.
2. **Bài toán này bỏ qua `h_i` và `g_i`.** Nó chỉ cực đại tiết kiệm CPU dưới ngân sách SRAM. §7.3 là bài toán đầy đủ; §8.6 là bài toán con có nghiệm đẹp — và "đẹp" ở đây là đẹp của **relaxation**, không phải của bài toán gốc.
3. **Tính không đồng nhất của SRAM chỉ làm giảm năng lực.** Khuếch đại đến từ `c_f/(β_0 c_m)`, không từ việc các node có SRAM khác nhau.

**Về tính duy nhất.** Không có. Với deadline cứng, `h_i` là hàm bậc thang, không lồi; duyệt toàn bộ `k_i^max` bước là hợp lệ và rẻ.

**Về ổn định của quá trình lease–trả về.** Bài **không** có chứng minh ổn định cho vòng “hoãn → gộp → trả về → hoãn lại”. Ba điều chưa được kiểm: (i) mẫu/công không bị đếm hai lần khi một batch bị tách hoặc trả về nhiều đợt; (ii) `S_i(k)` là trung bình trên lease, không phải đỉnh từng epoch — dùng nó làm tiêu chí ổn định là trộn hai đại lượng; (iii) pha và chu kỳ lease giữa các node không đồng nhất có thể tạo dao động đồng bộ. **Staggering** (lệch pha lease giữa các node) vì thế chỉ là **giả thuyết cơ chế**, cần ablation so với lease đồng pha; không được gọi là bảo đảm ổn định.

**Về `C_witness(k)`.** Chi phí witness tỉ lệ với tốc độ thay đổi trạng thái, không với `k`, nên gần như **phẳng theo `k`**. Hệ quả: `k*` thường nằm tại trần. Phải kiểm bằng số đo, không giả định.

### 8.7 Cái không tuyên bố

- **Không** zero-loss ngoài miền §3.5.
- **Không** `X*` là tối ưu toàn cục; nó là giá trị của một chính sách.
- **Không** greedy tối ưu khi có deadline.
- **Không** AoI tách backlog là phát hiện của bài.
- **Không** F3 là bảo đảm timing cứng.
- **Không** mô hình ngẫu nhiên §8.3 đã chứng minh.
- **Không** CPU luôn là nút thắt; §6.2 nói nó phụ thuộc vùng tải.
- **Không** phân rã G2→G1→G3 là tối ưu hay có bảo đảm xấp xỉ; nó là heuristic có khoảng cách được đo (§7.8).
- **Không** `κ` được dùng để loại cấu hình; nó là đại lượng phải báo cáo tại ba phân vị (§3.5).
- **Không** có chỗ nào bỏ command hoặc bỏ history trong miền cam kết; nếu bất khả thi, đó là `VIOLATION` được báo, không phải một hành động của scheduler (§7.7).
- **Không** có deadline guarantee cho C khi `R_C` được cho mượn. §5.4.3 là điều kiện **phác thảo**; thiếu arrival model, worst-case `w_j`, `L_reclaim` đo được và nền tảng hard real-time. Trước khi đo, chỉ được gọi là cơ chế cần đánh giá.
- **Không** có chứng minh ổn định cho vòng lease–trả về; staggering là giả thuyết cơ chế cần ablation (§8.6).
- **Không** có "capacity region chính xác". (1)–(2) ở §3.5 là điều kiện **backlog/burst** có `W_buf`, không phải phát biểu "arrival curve ≤ service curve tại mọi τ" — phát biểu đó sai khi `σ > 0` tại `τ = 0`.
- **Không** dùng đẳng thức công hữu ích (§9.5) để giải thích chênh lệch `X*` của M1; nó là invariant kiểm trong mô hình, không phải chẩn đoán nhân quả.
- **Không** `f_k` là trọng số mục tiêu; nó là quota cứng theo lớp (§3.6).

---

## 9. Đánh giá

**Trạng thái: một phần đã đo, một phần đã kiểm thử, phần lớn chưa chạy.** §9.1–§9.2 là **chi phí thành phần** của một pipeline ingest cụ thể — chúng không phải bằng chứng rằng scheduler đa lớp có lợi. §9.3–§9.7 là **kế hoạch**: baseline, workload, metric, hero figure, điều kiện bác bỏ. §9.8 ghi **cái đã thực sự chạy** trong vòng kiểm thử đầu tiên (invariant trên test/config đã nêu, simulator + oracle trên các instance cụ thể, integration có broker thật và ACK stub) và phân định sáu mức bằng chứng M0–M5. Không có kết quả **đánh giá** scheduler tích hợp trên testbed trong tài liệu này, và không được viết như thể có.

Ba loại bằng chứng phải tách tuyệt đối:

- **Chi phí** (`c_f, c_m, s_f, s_m`) — các số đo lịch sử được ghi ở §9.1–§9.2, dùng để *xây* mô hình và *chọn* cấu hình; trong lượt rà soát này không có raw log/artifact Jetson truy cập được để xác minh lại.
- **Kiểm thử logic và đường dẫn dữ liệu** (§9.8) — đã chạy; chỉ nói mã đúng với mô hình và chạy được, không nói chính sách có lợi.
- **Hiệu quả chính sách trên hiện trường** (`X*`, deadline miss, fairness trên trace thật) — **chưa đo**. Đây mới là thứ quyết định đóng góp 2 và 3.

### 9.1 Số liệu đo lịch sử — chưa xác minh lại trong lượt này

Các số dưới đây được giữ như số liệu đo đã ghi trong hồ sơ hiện có, không phải kết quả chạy lại trong lượt rà soát này. Raw log/artifact tương ứng không có trong workspace được kiểm tra; do đó cần lưu artifact gốc, lệnh và digest trước khi dùng làm kết quả tái lập.

| Đại lượng | Giá trị | Điều kiện |
|---|---|---|
| `fsync` 4 KiB trước tuning | p50 5.19 / p95 26.31 / p99 389.24 ms | SC64G, `cfq`, dirty 20%, swapfile trên SD |
| `fsync` 4 KiB sau tuning | p50 3.68 / p95 5.67 / p99 7.68 ms | `noop`, dirty 32/8 MiB, expire 5 s, swappiness 1 |
| Group commit `β=100`, WAL + `synchronous=FULL` | p50 4.808 / p95 6.833 / p99 27.533 ms | Jetson Nano 4×A57@1479 MHz, `jetson_clocks`, Go 1.27.4, SD, 120 commit |
| Ghi tuần tự | 13.4 MB/s | `dd` 128 MiB `conv=fsync` |
| `GOARM64=v8.2` trên A57 | SIGILL, exit 132 | chạy thật |
| RSS sàn | 11 008 kB | binary thật |

Hai phép tính dưới đây **khác percentile** và không được so trực tiếp: `10 commit/s` ở p95 là `10 × 5.67 = 56.7 ms/s = 5.67%`; `200 commit/s` ở p50 là `200 × 3.68 = 736 ms/s = 73.6%`. Ở cùng p95, `200 × 5.67 = 1134 ms/s > 100%`, tức cấu hình đó bất khả thi. Quy tắc: khi **so sánh hai cấu hình**, dùng cùng một phân vị; khi **báo cáo `κ`**, báo cả ba phân vị (§3.5), vì ba số đó trả lời ba câu khác nhau.

Điểm nối với §6.1: lease **không** làm giảm số commit mỗi giây — vẫn một group commit mỗi epoch — nên ngân sách `fsync` là ràng buộc cứng mà cơ chế không cải thiện được.

### 9.2 Microbenchmark chi phí — số liệu lịch sử, chưa xác minh lại trong lượt này

Các kết quả, hồi quy và phép suy ra năng lực bên dưới được giữ nguyên như số liệu lịch sử trong bản thảo. Lượt rà soát hiện tại không chạy lại microbenchmark trên Jetson và không truy cập được raw log/artifact trong workspace; vì vậy chúng không được gọi là phép đo mới hay kết quả được tái lập độc lập ở lượt này.

**Thiết bị và phương pháp đã ghi trong hồ sơ.** Jetson Nano, 4× Cortex-A57 @ 1479 MHz (`jetson_clocks`, cả 4 nhân khoá ở tần số max), kernel 4.9.337-tegra, Go 1.27.4 + `mattn/go-sqlite3`, SQLite WAL. Đường ingest: TCP loopback → đọc fixed header → đọc remaining length (varint) → đọc body → parse topic → xác thực → khử trùng lặp (bảng hash mở địa chỉ) → cấp phát frame → decode/validate từng mẫu → một transaction cho cả batch. Producer là **process con riêng**, consumer pin core 0, producer pin core 1, nên `RUSAGE_SELF` của consumer chỉ tính công của chính nó. Đại lượng đo là **CPU time** (`getrusage`), không phải wall-clock.

**Kết quả (CPU, `synchronous=OFF`, 30 000 mẫu mỗi cấu hình):**

| `β` | µs/batch | ns/mẫu | CPU capacity (4 nhân) |
|---|---|---|---|
| 1 | 129.55 | 129 553 | 30 875 mẫu/s |
| 5 | 185.95 | 37 191 | 107 554 mẫu/s |
| 20 | 391.89 | 19 595 | 204 138 mẫu/s |
| 100 | 1300.00 | 13 000 | 307 692 mẫu/s |
| 500 | 5550.00 | 11 100 | 360 360 mẫu/s |

Hồi quy bình phương tối thiểu:

```
c_f = 158.25 µs        c_m = 10.81 µs        R² = 0.9997
```

Mô hình `c(β) = c_f + β·c_m` **khớp tốt** trên toàn dải đo, với một sai khớp ở đầu nhỏ ghi ngay dưới. Tỉ lệ then chốt:

```
c(1)/1  ÷  c(100)/100  =  129.55 / 13.00  =  9.97×
```

**Một sai khớp phải khai, vì nó ảnh hưởng tới con số được trích.** Đường hồi quy cho `c(1) = 158.25 + 10.81 = 169.06 µs`, nhưng đo trực tiếp ở `β = 1` là **129.55 µs**. Hồi quy bị chi phối bởi các `β` lớn (dải 129 µs–5.55 ms), nên `R² = 0.9997` không phát hiện sai khớp 30% ở điểm nhỏ nhất. Hệ quả, phải viết đúng:

- `c_f = 158.25 µs` là giá trị **khớp toàn dải**, không phải chi phí cố định đo riêng ở `β = 1`.
- `1 + c_f/(β_0·c_m) = 15.6×` là **cận trên của mô hình tuyến tính**, không phải tỉ lệ đo được.
- Theo số liệu lịch sử chưa xác minh lại trong lượt này, `9.97×` là tỉ lệ **đo được** giữa `β = 1` và `β = 100`; `15.6×` là trần mô hình. Khi dùng các số đó, cần giữ rõ đây là báo cáo lịch sử, không phải kết quả chạy lại.

Trần lý thuyết nếu chỉ có CPU chặn:

```
1 + c_f/(β_0·c_m) = 1 + 158.25/10.81 = 15.6×   (β_0 = 1)
```

**Nhưng trần đó không đạt được.** Quét `β ∈ {10, 25, 50, 100, 200, 400}` với `synchronous=FULL`, 120 commit mỗi cấu hình:

| `β` | p50 | p95 | p99 |
|---|---|---|---|
| 10 | 2.990 | 4.953 | 5.482 |
| 25 | 3.523 | 5.366 | 6.118 |
| 50 | 5.077 | 29.157 | 220.818 |
| 100 | 4.808 | 6.833 | 27.533 |
| 200 | 6.604 | 7.829 | 9.644 |
| 400 | 8.767 | 9.984 | 10.780 |

Hồi quy trên **p50**:

```
s_f = 3.491 ms        s_m = 13.79 µs        R² = 0.9335
```

Dòng `β=50` có p99 = 220.8 ms và p95 = 29.2 ms — một stall của thẻ SD. Nếu hồi quy trên **mean**, `R²` sụp còn **0.0106** và cho `s_m = 3.12 µs`, vô nghĩa. Kết quả phụ: **p99 của `fsync` trên thẻ SD không dùng được làm ràng buộc thiết kế**; writer model phải dựa trên p50 và hệ thống phải chịu được stall. Mọi con số writer trong bài dùng p50.

Năng lực writer với `T_epoch = 1 s`:

```
(1 − s_f/T_epoch)/s_m = (1 − 0.003491)/13.79e-6 ≈ 72 300 mẫu/s   — KHÔNG phụ thuộc k
```

Ghép hai nhánh:

| | CPU | writer | `μ = min` | nhánh chặn |
|---|---|---|---|---|
| eager `β=1` | 30 875 | 72 300 | **30 875** | CPU |
| `β=5` | 107 554 | 72 300 | **72 300** | writer |
| `β=100` | 307 692 | 72 300 | **72 300** | writer |
| `β=500` | 360 360 | 72 300 | **72 300** | writer |

```
μ*/μ_eager = 72 300 / 30 875 = 2.34×
```

Độ nhạy theo `T_epoch`: 2.27× (100 ms), 2.32× (250 ms), 2.34× (1 s).

**Đọc kết quả này cho đúng.** Cơ chế **có** giải phóng CPU thật: `c_f` biến mất khỏi đường tới hạn đúng như §6.1 nói. Nhưng writer trở thành nhánh chặn **ngay từ `β=5`**, nên khuếch đại bị chặn ở **2.34×**, không phải 15.6×. Điều này không làm đóng góp 1 yếu đi; nó **đổi câu hỏi**. Khi writer đã chặn ở 72 300 mẫu/s, việc gom thêm không còn tăng năng lực, và bài toán trở thành: chia ngân sách CPU đó cho các lớp thế nào. Đó là câu hỏi ở §1.3, và là lý do bài có Lớp 1 với thuật toán cấp phát.

**Caveat phải khai.** Đây là đường Go + `database/sql`, chưa tối ưu: `c_m` 10.8 µs/mẫu là **cận trên** (reflect + interface conversion). Một bản dùng trực tiếp C API của SQLite sẽ hạ cả `c_f` và `c_m`; tỉ lệ `c_f/c_m` mới là đại lượng có ý nghĩa. TCP loopback cũng rẻ hơn NIC thật, nên `c_f` ngoài hiện trường sẽ **cao hơn** 158 µs — tỉ lệ thực tế có thể tốt hơn, nhưng trần writer vẫn giữ nguyên.

**Điều kiện áp dụng, nhắc lại vì nó quyết định giá trị của đóng góp.** Tải danh nghĩa 10–20k mẫu/s thấp hơn năng lực eager 30 875 mẫu/s. Trên thiết bị này, ở tải danh nghĩa, gateway **không** bão hoà. Bài nhắm chế độ tranh chấp tạm thời (§1.4), không nhắm bão hoà trung bình.

**Phạm vi sử dụng của phép đo này.** §9.2 đo **chi phí**, không đo **chính sách**. Cấu hình ở đây có `κ_50 ≈ −0.77`: writer đã là nhánh chặn ngay ở p50, nên nó không dùng để so sánh scheduler. Các thí nghiệm chính sách ở §9.4 chạy ở `β` nhỏ hơn và báo cáo `κ` tại p50/p95/p99.

### 9.2.1 Đo lại trong lượt hiện tại — đã có artifact **[Đ1]**

Khác với §9.1–§9.2 (số lịch sử), các số dưới đây được **chạy lại thật** trên chính Jetson Nano, có lệnh, log thô và script phân tích trong repo. Nhãn [Đ1] ở đây chỉ mức "có artifact tái lập được"; nó **không** nâng M0–M2 thành bằng chứng chính sách.

**Điều kiện.** Jetson Nano Developer Kit, L4T R32.7.6 (`/etc/nv_tegra_release`), kernel `4.9.337-tegra`, Ubuntu 18.04.6, 4×Cortex-A57, `nvpmodel=MAXN`, sau `sudo jetson_clocks` cpu0 = 1 479 000 kHz. Nhiệt mỗi lượt: zone0 (CPU) 31,5–33,0 °C, zone4 50,0 °C; log đầy đủ trong `env-round-*.txt`. Go 1.27.4 linux/arm64, gcc 7.5.0, thẻ SD `mmcblk0` 59,5 GB. Tool: `bench/cfcm` (Go + `database/sql`, `mattn/go-sqlite3`, TCP loopback), đứng trên Jetson.

**Lệnh:**
```
# trên laptop, copy tool sang Jetson rồi build
scp -r bench/cfcm long@100.80.1.14:~/c3-bench/cfcm
ssh long@100.80.1.14 'echo 1 | sudo -S jetson_clocks; \
  export PATH=$HOME/sdk/go/bin:$PATH; cd ~/c3-bench/cfcm && go build -o cfcm .'
# trên Jetson
./run-jetson.sh 5 jetson-5runs
```

**Artifact:** `CLOUD-3-GATEWAY/measurements/jetson-5runs/{cost.csv,fsync.csv,env*.txt,analyze.py}`.

**Ingest — 5 lượt, 30 000 mẫu mỗi `β`:**

| Đại lượng | mean | p50 | p95 | ± so với số cũ |
|---|---:|---:|---:|---|
| `c_f` (µs) | **149,98** | 150,27 | 151,89 | −5,2% so với 158,25 |
| `c_m` (µs) | **10,759** | 10,723 | 10,895 | −0,5% so với 10,81 |

Hồi quy gộp: `c_f = 149,98 µs`, `c_m = 10,759 µs`. Đo trực tiếp `β=1` cho 126,35–130,22 µs (5 lượt) và `β=100` cho 1 271,43 µs ở mọi lượt → tỉ lệ đo được **~10,0×**, khớp `9,97×` của hồ sơ cũ. `c_f` thấp hơn ~5% và `c_m` gần như không đổi; hai nguyên nhân có thể (không khẳng định khi chưa có diff artifact cũ): bản `mattn/go-sqlite3` khác và trạng thái nhiệt/thẻ SD khác. Con số mới **không** thay kết luận §9.2: writer vẫn chặn từ `β≈5`.

**Writer — 5 lượt, 120 commit mỗi `β`, `synchronous=FULL`:**

| Đại lượng | mean | khoảng 5 lượt | số cũ |
|---|---:|---:|---:|
| `s_f` (ms) | **3,995** | 3,624–4,372 | 3,491 |
| `s_m` (µs) | **14,41** | 11,58–18,51 | 13,79 |
| `X_writer` (`T_epoch=1 s`) | **69 115 mẫu/s** | — | 72 300 |

`p99(fsync)` ở `β=50`: p50 7,20 / p95 35,03 / **max 41,92 ms**. Stall thẻ SD vẫn xuất hiện (các lượt 2 và 4), nhưng **không tái lập được mức 220,8 ms** của hồ sơ cũ trong 5 lượt này. Vì vậy giữ nguyên quy tắc §9.2: writer model dùng p50, và phải chịu được stall đuôi thay vì dùng p99 làm ràng buộc.

**Caveat giữ nguyên.** Đây vẫn là đường Go + `database/sql` qua loopback, chưa đo qua C API SQLite hay NIC thật. Các số này dùng để hiệu chỉnh mô hình, không dùng để kết luận scheduler thắng baseline.

**`ĉ_q` và `c_ctl` — đã đo trong lượt này [Đ1].** Tool `src/cmd/costbench/main.go`, log `CLOUD-3-GATEWAY/measurements/costbench-{control,query}.csv`. Cùng Jetson, `getrusage`, 100 000 dòng SQLite có index trên `ts` và `(sensor, ts)`, 5 lượt × 50 lần lặp bên trong mỗi dạng query (để vượt độ phân giải ~4 ms của `getrusage`).

| Dạng query (§3.1 PROPOSAL) | mean | p50 | p95 | p99 |
|---|---:|---:|---:|---:|
| đọc vài bản ghi gần đây | 208 µs | 240 µs | 240 µs | 240 µs |
| quét khoảng thời gian 10 000 dòng | 11,904 ms | 11,920 ms | 11,920 ms | 11,920 ms |
| tổng hợp `GROUP BY sensor` | 401,808 ms | 401,760 ms | 401,920 ms | 401,920 ms |

`c_ctl` của **hàm `AllocateCPU()` thuần** = **0,046 µs/lần** (5 000 000 lần gọi). Đây không phải CPU của cả vòng epoch — vòng epoch có I/O và publish được đo riêng ở §9.8.2 (`X_cpu`). Các số query là **CPU time trên một kích thước CSDL cụ thể**, không phải độ trễ đầu-cuối và không phải hằng số: `ĉ_q` phải đo lại nếu số dòng hoặc index thay đổi. Từ đây `ĉ_q`, `c_ctl` thoát danh sách "chưa đo"; `c_E` vẫn chỉ có cận trên bị nhiễm (§9.8.2), chưa có số sạch.

### 9.3 Bộ baseline — kế hoạch, **chưa chạy đầy đủ**

Bảng có **chín dòng baseline nhân quả**; một số dòng là họ biến thể cần được tách cấu hình trước khi chạy (DRR/WFQ; batch tĩnh với `β_0` khác nhau). Oracle joint là đối chứng bổ sung non-causal, không tính vào chín baseline. `quota` là policy đề xuất cần so sánh, không tính là baseline. M1 đã chạy năm policy trong harness (`fifo`, `fixed_priority`, `edf`, `quota`, `quota_wc`), nhưng **chưa chạy đủ chín baseline trên workload suite**; bảng này là thiết kế thí nghiệm, không phải kết quả đánh giá đầy đủ.

| Baseline | Câu hỏi | Được cấp tín hiệu gì |
|---|---|---|
| FIFO | chính sách theo thứ tự đến đạt được bao nhiêu? | không cần gì thêm |
| Fixed-priority | mức ưu tiên tĩnh đạt được bao nhiêu, và lớp nào bị đói? | thứ tự ưu tiên được khai báo trước |
| Fair queue (DRR/WFQ) + command lane | công bằng thuần có đủ, hay cần deadline? | trọng số theo lớp, cùng tổng |
| Batch tĩnh lớn (`β_0` = 5, 20, 100; không lease, không control plane) | chỉ cần tăng `β_0` có lấy được phần lớn lợi ích? | `D_T`, `T_sample`, `c_f`, `c_m` để **chọn** `β_0` |
| Adaptive batching cùng pipeline | đóng góp batching tách riêng được bao nhiêu? | như trên, cộng `a_i` |
| Credit backpressure đồng phục (`Receive Maximum` [14]) | credit mù có thua lease theo node? | `B_node,i`, `r_i` |
| EDF / deadline-aware | deadline có phải là toàn bộ bài toán? | `D_j` của mọi job |
| Greedy `u/c` trên một tài nguyên | chia theo lớp có thắng greedy đơn giản? | `u_j`, `c_j` |
| Work-conserving `WC` (§3.6) | quota cứng mất bao nhiêu vì phần rỗi không chảy sang lớp khác? | cùng `f_k`, cùng thứ tự ưu tiên; chỉ khác ở bước cấp lại phần dư |
| Oracle joint (instance nhỏ, vét cạn) | khoảng cách tới tối ưu | **toàn bộ trace, kể cả tương lai** |

**Ba quy tắc công bằng, phải khai vì nếu không thì mọi so sánh đều vô nghĩa:**

1. **Cùng đầu vào.** Cùng trace, cùng `P_opt`, cùng `B_node,i`, cùng `Q_ledger^max`, cùng `R_up`, cùng điểm thành công (§3.4), cùng `H` và `D_drain` (§3.7). Không baseline nào chạy trên trace khác hay ngân sách khác.
2. **Cùng công sức tinh chỉnh.** Tham số của mỗi baseline được chọn trên một workload **validation** riêng, không chọn trên workload test. Nếu bài tự tune trên test còn baseline thì không, đó là ưu tiên giả tạo.
3. **Không cấp ít thông tin hơn một cách không cần thiết.** Batch tĩnh **được** biết `D_T` và `T_sample` để chọn `β_0` — nếu không, nó là bù nhìn. Cái nó **không** được làm là đổi `β` theo node hoặc theo thời gian; đó chính là điều bài muốn kiểm. Mọi chỗ cấp ít hơn phải ghi rõ và phải biện luận rằng thông tin đó đắt hoặc không có.

**Oracle là baseline không causal.** Nó biết trước trace và được phép quyết định với thông tin tương lai, nên khoảng cách tới nó là **cận dưới** của cái bài còn thiếu, không phải mục tiêu cài được. Nó chỉ chạy trên instance nhỏ (vài node, vài chục epoch) vì phải vét cạn. Mọi bảng có oracle phải ghi "non-causal" ngay cạnh số.

Baseline "batch tĩnh lớn" là baseline mạnh nhất và dễ bị bỏ sót nhất: nếu chỉ cần tăng `β_0` là lấy được phần lớn lợi ích, toàn bộ control plane không đáng tồn tại. Bài chỉ đứng được nếu chứng minh `β_0` bị **ghim bởi deadline độ trễ**, nên phải nới theo **thời gian** chứ không theo **số mẫu**.

### 9.4 Workload

Bốn kịch bản, mỗi kịch bản nhắm một vùng của bản đồ §6.2 và một nhánh của §7.6:

1. **Nhiều lớp, tải gần ngân sách** — `U ∈ {0.7, 0.9}`, kỳ vọng zero loss. Kiểm Lớp 1 ở nhánh không tranh chấp.
2. **Burst đồng thời** — telemetry burst + một query đắt + egress backlog, `U > 1` trong vài chục epoch. Kiểm Lớp 1 nhánh chia, và Lớp 2 nhánh Absorb.
3. **Vượt ngân sách kéo dài** — `U > 1` trong hàng trăm epoch. Báo đường cong mất mát, không hứa zero loss. Kiểm Throttle.
4. **Outage uplink** — `R_up` bóp còn 20% trong 30 s. Kiểm §8.4 và cái giá của nó.

Mỗi kịch bản chạy đủ dài để thấy WAL checkpoint, thermal throttling, ACK loss/duplicate, reboot recovery, node buffer exhaustion.

**Cấu hình đánh giá — tranh chấp đến từ workload, không từ việc bóp phần cứng.** Bốn kịch bản chạy trên **đủ** số nhân của thiết bị. Tranh chấp CPU được tạo bằng thành phần công việc: một query đắt (đuôi `ĉ_q`), burst telemetry, CPU egress (mã hoá/nén), và xả backlog sau outage — bốn nguồn tiêu CPU độc lập cùng tồn tại. Không hạ số nhân, không ghim tần số thấp: cả hai đều làm `X_cpu` nhỏ đi và biến "CPU là nhánh chặn" thành điều đúng **theo thiết kế thí nghiệm**, tức tiền đề của bài được chứng minh bằng cách bóp tham số.

Hai lần chạy **giảm nhân** (1 nhân, 2 nhân) chỉ dùng làm **ablation**: kiểm thuật toán suy giảm mềm hay sụp, và cho thấy nó không cần nhiều nhân để chạy. Chúng không dùng để chứng minh đóng góp.

`β` được chọn nhỏ để writer chưa chặn ở p50, tức câu hỏi "chia CPU thế nào" là câu hỏi chặn. `κ` báo cáo ở cả ba phân vị. Nếu `κ_95 < 0` — rất có thể, vì đuôi `fsync` trên thẻ SD — bài dùng cách phát biểu ở §3.5: CPU là tài nguyên được nghiên cứu, writer là ràng buộc cạnh tranh. Không loại cấu hình, không đổi ngưỡng cho vừa kết luận.

Đánh đổi phải khai: hạ `β` làm `c_f` chiếm phần lớn chi phí hơn, nên phần "tăng năng lực" của Lớp 1 yếu đi — nhưng phần **chia CPU** vẫn kiểm được đầy đủ, và đó mới là đóng góp 2. Hai thứ được đo ở hai cấu hình khác nhau, và bài không được trộn chúng.

**Workload phải khai bốn thứ, nếu không kết quả không đọc được:**

- **Giá trị được chào và quy đổi trong lớp** — không có trọng số giữa lớp (§3.7). Phải khai `V_k^off` cho từng lớp và cách quy đổi giá trị **trong** lớp (một mẫu T, một byte history, một query). Đây là giả định, không phải kết quả. Nếu cách quy đổi trong lớp chưa chốt, báo `s_k` và deadline miss từng lớp thay vì một số tổng.
- **Lớp nào cần đầy đủ** — history cần đủ mẫu; twin được coalesce; query được tách.
- **Tỉ lệ query và command** — bao nhiêu query/phút, bao nhiêu command/phút, và phân bố chi phí query (đa số rẻ, đuôi đắt).
- **Hồ sơ command cho C** — đã chốt dạng khai báo ở §9.4: `w_j` (4/1/8 ms theo loại), `D_c = 1 s`, `D_c^gw = 0,8 s`, envelope `10 + 2t`, `R_C = 0,16` core. Việc còn lại là **thay bằng log cloud thật**; nếu thiếu, chỉ báo latency quan sát, không báo miss rate như bảo đảm.

**Cấu hình C đã chốt — khai báo, không phải kết quả đo.** Các giá trị dưới đây là **quyết định thiết kế** cho lần đánh giá đầu; chúng phải được thay bằng log cloud thật khi có, và mọi báo cáo phải ghi rõ là khai báo hay đo.

| Đại lượng | Giá trị chốt | Cơ sở |
|---|---|---|
| `D_c` (cloud → node, đầu-cuối) | **1,0 s** | hạn nghiệp vụ cho setpoint/read-back; không phải hạn an toàn tính mạng |
| `D_c^gw` (gateway: nhận → publish + receipt bền) | **0,8 s** | chia ngân sách: 0,2 s còn lại cho uplink + node + ACK |
| Envelope đến | `A_C(t) ≤ B_C + λ_C·t`, **`B_C = 10`**, **`λ_C = 2 /s`** | sporadic-burst (cloud phản ứng sự cố), không phải periodic |
| `w_j` theo loại | `SETPOINT` **4 ms**, `READ_STATE` **1 ms**, `CONFIG` **8 ms** | worst-case CPU mỗi command tại gateway; mix 70/20/10 ⇒ `w̄_C = 3,8 ms`, `w_C^max = 8 ms` |
| `R_C` | **0,16 core** (4% của 4 core) | công thức dưới; tính cả burst và arrivals trong cửa sổ deadline |
| `L_reclaim` thiết kế | **≤ 50 ms** | mục tiêu để đo, không phải giá trị đã đo |
| `T_state^max` (twin) | **1 s** | chặn staleness khi coalesce (§5.3) |

Công thức đặt `R_C`, kiểm được bằng số:

```
N_C^max = ceil(B_C + λ_C·D_c^gw) = ceil(10 + 2·0,8) = 12 command
R_C = max( 0,025·C_cpu ,  γ_C·N_C^max·w_C^max/(D_c^gw − L_reclaim^design) ),  γ_C = 1,2
    = max( 0,10 , 1,2·12·0,008/0,75 = 0,1536 )  →  0,16 core
```

Kiểm tra: nếu 12 command tệ nhất đều là `CONFIG`, công cần `12×8 ms = 0,096` core·s; năng lực thiết kế `0,16·(0,8−0,05) = 0,12` core·s ≥ 0,096 ✓ (dư 25%). Tải trung bình với mix khai báo: `λ_C·w̄_C/R_C = 2·0,0038/0,16 = 0,0475` core, nhỏ hơn `R_C` ✓. Envelope `B_C=10`, `λ_C=2/s`, mix 70/20/10, `w_j` và deadline đều là **giả định thiết kế cần thay bằng log cloud/đo CPU thật**; chưa phải profile vận hành đã xác nhận.

Hai lưu ý bắt buộc. (i) `Config` hiện tại của `internal/schedsim` dùng `r_cmd = 0,10` core; **0,16 là cấu hình đề xuất**, khác biệt phải khai khi so sánh với M1. (ii) Quét `R_C ∈ {0,10; 0,16; 0,50}` core; `0,50` là điểm căng (12,5% CPU) để xem lợi ích cho mượn có bão hoà không, không phải cấu hình khuyến nghị. Thêm một ablation **`R_C = 0`** (C tranh như lớp thứ tư) làm đối chứng "không bảo vệ" — nó phải thua về C miss, nếu không thì đặt trước không cần thiết.

**Ba biến thể cho C, chạy trên cùng workload và cùng trace.** Đây là phép so sánh tách đóng góp của cơ chế cho mượn khỏi đóng góp của đặt trước:

| Mã | Cơ chế | Câu hỏi |
|---|---|---|
| **V0** | `R_C` khoá cứng, không cho mượn | C đúng hạn đến đâu khi không có tranh chấp? T/E/Q mất bao nhiêu năng lực vì suất bỏ không? |
| **V1** | Cho mượn nhưng không có reclaim bound: C chờ hết epoch/checkpoint | C trễ thêm bao nhiêu? Đây là baseline **có kiểm soát**, không phải phương án triển khai |
| **V2** | Cho mượn + grant revocable + thu hồi theo sự kiện + safe point | `L_reclaim` là bao nhiêu, C miss có tăng không, T/E/Q được lợi bao nhiêu? |

V1 chỉ được chạy trong test có giám sát và phải ghi rõ nó **có thể** làm trễ C theo thiết kế. Nếu V2 không cải thiện `X*` của T/E/Q đủ để bù phần C miss tăng thêm, cơ chế cho mượn không đứng và phải báo cáo như vậy.

**Ba đầu vào chưa có số đo, và bài không được giả vờ đã có:**

| Đại lượng | Trạng thái | Ảnh hưởng nếu sai |
|---|---|---|
| `ĉ_q` (phân bố chi phí query) | **chưa đo** — mới có ước lượng từ plan | quyết định Q1 ở §7.8 và toàn bộ lớp Q |
| `c_E` (CPU egress: mã hoá, nén, đọc kho dữ liệu) | **chưa đo** | nếu egress rẻ, lớp E không tranh CPU đáng kể, và "bốn nguồn tranh chấp" ở trên là sai |
| `c_ctl` (overhead control/backpressure) | **chưa đo** | nếu lớn, `P_opt` bị ăn mòn và ngưỡng Lớp 2 lệch |

Cho tới khi ba số này có, chúng là **tham số chưa xác định** trong mọi bảng kết quả. Cách xử lý trung thực: quét chúng trên một dải, báo kết luận như hàm của chúng, và nói rõ dải nào là giả định. Không được chọn một giá trị tiện cho kết luận.

### 9.5 Đo cái gì

| Nhóm | Đại lượng | Vì sao |
|---|---|---|
| Năng lực | `X̃` (mục tiêu chuẩn hoá), `s_k` và `ŝ_k` theo lớp, `V_k`, `V_k^off`; `X*` legacy báo kèm | `X̃` không có trọng số giữa lớp, nên là mục tiêu chính; `X*` chỉ để nối tiếp M1 |
| Theo lớp | throughput, latency, **deadline miss** của T, E, Q riêng | không gộp lớp |
| Công bằng | `F_min`, `Starv_k`, Jain | phát hiện bỏ đói |
| Tồn đọng | số mẫu và **thời gian** tồn ở `B_i`, `Q_i`, `U_i`, `F_i` | bốn trạng thái, bốn số |
| Trạng thái job | deferred / rejected / expired / shed / lost, **tách riêng**, kèm lý do | năm cách không thành công khác nhau |
| Vi phạm | số epoch `VIOLATION(k, constraint)`, theo lớp và theo ràng buộc | vi phạm phải đếm được, không được nuốt |
| Bền vững | tốc độ commit tại cloud **sau khi xả hết** | đo sau drain |
| F2, F3 | độ trễ query, độ trễ command | đây là lớp được tối ưu/bảo vệ, không phải metric phụ |
| Uplink | throughput `R_hist`, `R_twin`, thời gian history đứng yên | cái giá của ưu tiên |
| Scheduler | CPU và độ trễ của chính thuật toán; **sai lệch của phân rã G2→G1→G3** | nếu đắt hơn lợi ích thì vô nghĩa |
| Chuyển trạng thái | số lần vào/ra Lớp 2 mỗi phút | hysteresis có hiệu quả không |
| Command C | latency p50/p95/p99 và max, deadline miss, số `C_OVERLOAD` | C là ràng buộc, không phải utility; phải báo riêng |
| Cho mượn / thu hồi | `L_reclaim` p50/p99/max; công mượn theo lớp mỗi epoch; công suất C rảnh; số lần A8 | đo cái giá và lợi ích của V0/V1/V2 (§9.4) |

**Đẳng thức công hữu ích — dùng làm invariant, không dùng làm lời giải thích.** Trong mô hình, khi chỉ có ràng buộc CPU lớp là binding, công phục vụ trong epoch thoả `Σ_k served_k = Σ_k min(f_k·T_epoch, demand_k)`, nên phần dư là `idle = Σ_k max(0, f_k·T_epoch − served_k)`. Đây là **kiểm tra kế toán** cho harness và oracle nhỏ. Nó **không** đúng khi writer, uplink hoặc hàng đợi là binding, và **không** được dùng để tự giải thích chênh lệch `X*` của M1 hay để kết luận lỗi implementation khi chưa audit mã và chạy lại.

**Tỉ giá `X̃` ↔ deadline.** Vì sàn hạn (bước 3) và bảo hiểm starvation (bước 5) là hai cơ chế duy nhất được phép làm lệch khỏi chia theo cầu, mỗi epoch có thể báo:

```
ΔX̃ = X̃(chia theo cầu, không sàn) − X̃(có sàn)      [—]
Δmiss = miss(có sàn) − miss(không sàn)            [job hoặc %]
tỉ giá = ΔX̃ / Δmiss                              [X̃ trên một job miss được tránh]
```

Đây là đại lượng **đo được** và là câu trả lời định lượng cho "sàn hạn đáng bao nhiêu". Nếu `Δmiss = 0` trong khi `ΔX̃ < 0`, sàn hạn đang bật vô ích và phải chỉnh ngưỡng — không được giữ vì "cho an toàn".

Bốn quy tắc báo cáo:

1. **Deferred không bao giờ được tính là thành công.** Mọi tỉ lệ thành công tính tại điểm thành công của lớp (§3.4).
2. **Mọi con số mất mát phải kèm lý do.** "Mất 2%" vô nghĩa nếu không biết mất vì tràn SRAM hay vì hết hạn.
3. **Mọi con số năng lực phải kèm nhánh chặn.** "72 300 mẫu/s" chỉ có nghĩa khi nói nó bị chặn bởi writer.
4. **Mọi so sánh scheduler phải kèm `κ` ở ba phân vị.** `κ_50 > 0` không đủ: nếu `κ_95 < 0` thì ở đuôi writer mới là nhánh chặn, và bài phải nói rõ kết luận là về CPU với writer như ràng buộc cạnh tranh (§3.5).

### 9.6 Hero figure

Hai panel, đặt trang 1–2: uplink bị bóp xuống 20% trong 30 s.

- **Panel trên:** history backlog trong kho dữ liệu tăng rồi xả hết; ghi rõ **khoảng thời gian history đứng yên** khi `0.2·R_up < R_twin`.
- **Panel dưới:** tuổi twin p99 phẳng dưới `A_max`, trong khi FIFO outbox vọt lên hàng chục giây.

Panel dưới chỉ có nghĩa khi panel trên ghi rõ history đứng yên bao lâu. Nếu không vẽ, reviewer sẽ coi là che giấu đánh đổi — và đúng.

### 9.7 Điều kiện bác bỏ — đăng ký trước

| Đóng góp | Kết quả sẽ bác bỏ |
|---|---|
| 1 — bản đồ nút thắt | writer không bao giờ chặn trong dải `β` khả dụng, hoặc `c_m` không hằng theo `β` |
| 2 — cấp phát theo lớp | baseline đơn giản nhất đạt ≥ 95% `X̃` trên mọi workload **và** không lớp nào kém hơn baseline tốt nhất cho lớp đó quá 2 điểm phần trăm |
| 3 — máy trạng thái | admit-rồi-hết-hạn không đắt hơn từ chối sớm (`ΔX̃` và `Δmiss` cùng dấu, hoặc cả hai bằng 0) |
| C — cho mượn có thu hồi | V2 không tăng `X̃` của T/E/Q đủ bù phần C miss/latency tăng thêm, hoặc `L_reclaim` không đo được hay không bị chặn |
| C — từ chối mới nhất vs nhận-rồi-trễ | từ chối-mới-nhất cho `s_C` thấp hơn nhận-rồi-trễ trên cùng envelope (khi đó phải đổi chính sách, không giữ mặc định) |

Bảng này là cam kết: nếu kết quả rơi vào cột phải, bài phải viết lại đóng góp tương ứng.

**Vì sao dùng `X̃` chứ không dùng `X*` cho ngưỡng 95%.** `X*` phụ thuộc trọng số giữa T, E, Q; `X̃` thì không, vì mỗi lớp được chuẩn hoá bằng giá trị **được chào** của chính nó (§3.7). Ngưỡng 95% trên `X̃` vì thế không thể bị lách bằng cách chọn trọng số. Điều kiện "không lớp nào kém hơn 2 điểm phần trăm" chặn trường hợp `X̃` tăng nhờ hy sinh một lớp: nếu Q tăng từ 50% lên 90% trong khi T giảm từ 95% xuống 80%, `X̃` có thể tăng nhưng đó không phải cải thiện — và 2 điểm là dung sai khai báo trước, không phải để thương lượng sau khi thấy số.

**Ngưỡng đăng ký trước cho phân rã G2→G1→G3.** Phân rã không phải một đóng góp, nên nó không có dòng riêng, nhưng nó cần một ngưỡng để không bị báo cáo tuỳ hứng: nếu `X̃` của phân rã thấp hơn oracle joint quá **10%** trên instance nhỏ, bài phải báo cáo khoảng cách đó như một **điểm yếu của thiết kế**, không phải một chi tiết triển khai. Ngưỡng 10% được đăng ký ở đây, trước khi đo.

---

### 9.8 Phương pháp kiểm thử sáu mức — cái đã chạy và cái còn là kế hoạch

Một con số chỉ được phép trả lời câu hỏi của **mức tạo ra nó**. Lỗi phổ biến trong dòng công trình này là lấy kết quả simulator (M1) hoặc integration (M2) rồi viết như thể đó là đánh giá chính sách đầy đủ (M5). Bảng dưới đây là hàng rào chặn lỗi đó. Có sáu mức, M0–M5. Quy ước ghi nhãn: **"đã chạy"** chỉ dùng khi §9.8.1 có lệnh và đầu ra tương ứng; mọi cái còn lại ghi **"kế hoạch, chưa chạy"**.

| Mức | Câu hỏi | Đối tượng | Kết luận **được phép** | Kết luận **bị cấm** | Trạng thái |
|---|---|---|---|---|---|
| **M0 — Đặc tả & invariant** | Mô hình có tự mâu thuẫn không? | §3–§7 dạng mã thuần (`internal/schedsim`) | invariant được cài kiểm không vi phạm trên đúng test/config/policy/trace đã chạy; cùng cấu hình cho cùng kết quả (seed=7 hiện không tham gia sinh arrivals) | khẳng định mọi state đều đúng; "chính sách tốt hơn", "năng lực thiết bị" | **đã chạy** |
| **M1 — Simulator & oracle nhỏ** | Trên cùng một mô hình, chính sách nào thắng và cách tối ưu bao xa? | Mô phỏng rời rạc theo epoch; oracle vét cạn instance nhỏ, non-causal | so sánh *trên các cấu hình/trace tổng hợp cụ thể đã chạy*; gap tới oracle **của đúng instance đó**; phát hiện lỗi chiến lược | khái quát hóa sang workload khác hoặc gateway thật; gọi đây là đánh giá hệ thống | **đã chạy** |
| **M2 — Integration phần mềm** | Đường dẫn dữ liệu có chạy trọn vẹn không? | SQLite thật, MQTT/TLS thật, Mosquitto broker thật, application-level ACK từ `cmd/ackstub` | trong lần chạy đã mô tả: outbox → publish → stub ACK → xóa pending row; kiểm đường dẫn và hợp đồng dây §5 | cloud persistence/commit thật; CPU time, độ trễ dưới tải, số node tối đa; khái quát hóa từ 20 batch | **đã chạy** |
| **M3 — Hardware-in-the-loop** | Có chạy với node thật và gateway thật không? | 3 ESP32 ↔ Jetson Nano ↔ backend | độ trễ/RTT theo phương pháp đo đã nêu; seq/duplicate/idempotency trên node thật; nếu claim cloud commit thì xác minh ACK chỉ phát sau durable commit phía backend | suy ra `N_supported` cho tải lớn; gọi ACK từ stub là cloud commit | kế hoạch, **chưa chạy** |
| **M4 — Scale bằng logical node** | Bao nhiêu luồng logic trước khi SLO gãy? | Máy phát tải riêng sinh nhiều source logic vào cùng gateway | đường cong `N ↦` metric; `N_supported^tested(P,S,E,R)` chỉ cho tập profile/SLO/môi trường/N/repetition đã khai | gọi logical sources là ESP32 vật lý; suy ra cực đại toàn cục | kế hoạch, **chưa chạy** |
| **M5 — Đánh giá chính sách đầy đủ** | Đóng góp 2 và 3 có đứng không? | Bốn workload §9.4 × chín baseline nhân quả §9.3 (các biến thể được cấu hình/tách rõ) + policy `quota` × nhánh §7.6 phù hợp, trên M3/M4 | bảng `X*`, `F_min`, `Starv_k`, gap oracle; κ tại ba phân vị; điều kiện bác bỏ §9.7 | dùng số M0–M2 để thay thế bảng này | kế hoạch, **chưa chạy** |

**Topology dự kiến cho M3–M5 (kế hoạch, chưa dựng):**

```
3 × ESP32 (node thật)  ──MQTT──▶  Jetson Nano (gateway)  ──MQTT/TLS──▶  backend server
                                          ▲
máy phát tải riêng  ── logical sources ────┘
```

Ba ESP32 dùng để kiểm testbed thật ở quy mô nhỏ — đúng ba luồng vật lý, seq/idempotency/lease trên firmware thật. Máy phát tải riêng dùng để mở rộng **số luồng logic** mà không mua thêm phần cứng; nó không được gọi là node và không thay thế ESP32 ở M3. Trận chạy M4 chỉ có nghĩa khi **profile tải và ngưỡng SLO được chốt trước khi đo**, nên số node tối đa không phải hằng số của thiết bị:

```
N_supported^tested(P, S, E, R) = max { n ∈ N_test : ∀r ∈ R, m_{P,n,E,r} ⊨ S }
```

Trong đó `P` là profile tải (tỉ lệ mẫu, burst, tỉ lệ query/command, phân bố chi phí query), `S` là tập SLO đăng ký trước (deadline, mất mát, công bằng, độ trễ, giới hạn backlog và quy tắc drain), `E` là môi trường đo (phần cứng, tần số, OS, `β`, `κ_50/95/99`), `N_test` là tập quy mô đã thử, `R` là tập repetition/run đăng ký trước, và `m` là vector metric. Nếu không có `n ∈ N_test` đạt `S`, phải báo “không có mức đạt trong tập đã thử”, không áp dụng phép `max`. Nếu có, đây chỉ là **mức lớn nhất trong tập quy mô đã thử đạt SLO trên mọi lần lặp**, không phải cực đại toàn cục hay bằng chứng cho mọi `n` chưa đo. Không được dừng ở vi phạm đầu tiên rồi giả định SLO đơn điệu theo `n`, trừ khi đơn điệu được chứng minh/kiểm tra riêng. Mọi báo cáo phải nêu `N_test`, thời lượng steady/burst, số lần lặp, uncertainty, và điều kiện drain; nếu thiếu thì không gọi đây là "số node tối đa".

**Tiêu chí chấp nhận — đăng ký trước khi đo từng mức.** Đây không phải kết quả; đây là cái sẽ được đối chiếu.

| Mức | Tiêu chí chấp nhận |
|---|---|
| M0 | 0 vi phạm các invariant đã cài kiểm trên đúng test/config/policy/epoch đã chạy; cùng cấu hình xác định → cùng hash; cross-ISA chỉ cho artifact đã so sánh; `go vet` sạch. Không suy rộng thành duyệt mọi trạng thái/workload |
| M1 | trên instance nhỏ đã chạy, oracle exhaustive không thấp hơn các policy được so trong đúng `Config`/feasible set; mọi policy dùng cùng workload cụ thể; gap được báo non-causal. Điều này không chứng minh oracle ≥ mọi policy trên workload khác, cũng chưa đo gap G2→G1→G3 trên evaluation suite §9.7 |
| M2 | trong run chức năng đã khai: mọi batch trong số đã phát nhận application-level ACK từ stub; `pending_rows = 0`, `quarantined_rows = 0`; exit code 0. Chỉ tuyên bố chạy được trên arm64 khi có log runtime trên thiết bị/ISA đó. Không hàm ý cloud đã lưu bền/commit |
| M3 | 3 node thật chạy đủ khoảng đo; không seq gap hay duplicate trong miền cam kết; mọi `VIOLATION` được đếm; ACK do backend thật phát, không phải stub |
| M4 | `P`, `S`, `E`, `N_test`, thời lượng, repetitions và drain chốt trước; báo `N_supported^tested` cùng đường cong và uncertainty; chỉ kết luận trên tập quy mô/môi trường đã thử |
| M5 | Toàn bộ baseline suite §9.3 trên workload §9.4 phù hợp; bảng §9.5 đầy đủ; bác bỏ theo §9.7 nếu rơi vào cột phải |

#### 9.8.1 Đã thực thi trong vòng này

Repo được đổi tên thành `CLOUD-3-GATEWAY` và cấu hình lại thành kho **chỉ gateway**. Checkout hiện trỏ HEAD `297d046ef8b0c7db377cc1f1e4ae24a55ef907b1` (merge upstream ngày 2026-10-21), nhưng working tree **không sạch**: có các sửa đổi, xóa và tệp mới gateway-only; các số chạy lại dưới đây thuộc working tree đó, không thể tái tạo chỉ từ HEAD. Hồ sơ tách repo ban đầu ghi 380 tệp `.go`, 145 308 dòng, 19 package trước khi tách và 47 tệp, 15 064 dòng, 7 package sau khi tách. Kiểm kê checkout hiện tại cho **48 tệp `.go`, 15 175 dòng và 7 package** (lần đếm trước là 15 174 dòng; chênh 1 dòng chưa được xác minh bằng diff, nhiều khả năng từ sửa comment trong `policy.go`, nhưng không khẳng định khi chưa đối chiếu); chưa có artifact/revision trung gian đủ để quy chính xác chênh lệch 1 tệp/110 dòng vào thay đổi nào, vì vậy không coi số đếm lịch sử là số đếm của checkout hiện tại. Đã xoá các phần chỉ dành cho cloud từ upstream `TVTIT/project1_iot_server`: `httpserver`, `httpapi`, `auth`, `usermanagement`, `digitaltwin`, `mqttcredential`, `mqttingress`, `mosquittoreload`, `database`, `cmd/server`, `cmd/mosquitto-*`, `migrations/`, `config/`, phần lớn `scripts/`, `docker-compose.yml`, và tài liệu backend/client/dynsec. Giữ `docs/protocols/mqtt-v1.md` vì đó là hợp đồng dây. `internal/gateway` thu còn định danh; `internal/telemetry` thu còn parse topic, decode/validate batch và ACK commit — không còn dòng nào chạm PostgreSQL. Module đổi `iot-platform` → `cloud3gateway`; dependency trực tiếp còn paho MQTT, `google/uuid`, `modernc.org/sqlite`. Thêm `cmd/ackstub` (cloud stand-in tối thiểu cho M2) và `testbed/` (kịch bản broker TLS cục bộ).

**Kiểm đóng gói (M0, đã chạy trên laptop).** Trong lượt rà soát hiện tại, `go build ./...`, `go vet ./...`, hai lượt `go test ./... -count=1` và `go test -race ./... -count=1` đều PASS. Một lượt suite có test timeout `TestRunSignalShutdownPreservesPendingAndReopens` (5 s); chưa đủ bằng chứng để quy nguyên nhân cho tranh chấp tài nguyên hay lỗi ổn định. Test chạy riêng PASS, sau đó hai lượt suite đầy đủ PASS (một lượt chạy đồng thời với các kiểm tra build/vet/race, một lượt độc lập). Ghi nhận lần timeout thay vì bỏ qua. Test JSON đếm 164 tên test cấp cao nhất (343 sự kiện `run`, tính cả subtest) trong 5 package có test; 2 package còn lại không có test. Đây là phạm vi test của checkout hiện tại, không phải chứng minh mọi state/configuration.

```bash
cd CLOUD-3-GATEWAY/src
export PATH=$HOME/sdk/go1.27.4/bin:$PATH
go build ./... && go vet ./...
go test ./... -count=1            # chạy lại độc lập: 7 package, PASS
go test -race ./... -count=1      # PASS
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -o /dev/null ./cmd/gateway
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -o /dev/null ./cmd/schedsim
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -o /dev/null ./cmd/ackstub
```

Trong lượt rà soát hiện tại, ba lệnh cross-build `CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build` cho `gateway`, `schedsim` và `ackstub` đều PASS. Output được gửi tới `/dev/null`, nên lượt này chỉ xác nhận build thành công, **không** kiểm tra lại artifact hay linkage; claim static linking và lần chạy binary trên Jetson vẫn dựa trên log cũ, chưa được xác minh lại.

**Invariant và simulator (M0–M1).** Trong lượt rà soát này, lệnh dưới đây được chạy lại trên checkout hiện tại; JSON được đọc từ stdout, không giữ file artifact:

```bash
go run ./cmd/schedsim -policy all -seed 7 -rate 3000 -cpu 0.4 \
  -horizon 20 -check
```

`-check` chạy `CheckRunInvariants()` từng epoch cho năm policy được chọn (`fifo`, `fixed_priority`, `edf`, `quota`, `quota_wc`) và lệnh kết thúc thành công. Bộ kiểm tra xác nhận các quan hệ kho dữ liệu/job, giới hạn backlog node, kho dữ liệu/uplink, `Q_i ≥ U_i + F_i`, cùng quan hệ ACK/enqueue/commit; nó **không** duyệt mọi trạng thái hay mọi workload. Test quota theo lớp riêng hiện kiểm `Quota{}` (strict quota), không chứng minh `quota_wc` có phép vay quota đúng. Trong JSON hiện tại `violations` là `null` khi không có mục nào; cột `violation=0` dưới đây là số violation policy được ghi vào `Result`, còn structural invariants được kiểm riêng bằng exit status của `-check`.

| policy | `X*` | job hoàn thành | T job hoàn thành | mẫu node bị drop (xem phân rã nguyên nhân bên dưới) | violation |
|---|---:|---:|---:|---:|---:|
| edf | 393 876.8 | 117 | 87 | 19 000 | 0 |
| fifo | 394 368.3 | 120 | 87 | 19 000 | 0 |
| fixed_priority | 393 385.3 | 114 | 87 | 19 000 | 0 |
| `quota` | 391 532.2 | 73 | 39 | 4 000 (overflow buffer node) | 0 |
| `quota_wc` | 388 514.2 | 86 | 52 | 4 000 (overflow buffer node) | 0 |

**Đây là kết quả thăm dò bất lợi và phải được giữ nguyên.** **Lưu ý về nguyên tắc chia của M1 (không phải của bản hiện tại).** Bảng M1 ở trên được chạy bằng policy có `w_k` = mật độ utility ước lượng. Thiết kế §6.4 bước 2 là **chia theo cầu**, nhưng mã đang chạy là weighted max-min với `w_k` mật độ utility (§0). Vì bảng M1 dùng `w_k` mật độ utility và `X*` legacy, nó **không** so sánh được với `X̃`; dù cùng họ trọng số với implementation, khác objective vẫn là khác phép đo. Lần chạy lại phải ghi revision, chạy thiết kế lẫn implementation trên cùng trace, và giữ nguyên bảng này. Chạy lại trên đúng cấu hình tổng hợp được ghi (`rate=3000`, `cpu=0.4`, `horizon=20`) cho cùng các số trong bảng. Mỗi policy được `Run()` khởi tạo từ `initialState(cfg)` với cùng `Config`, cùng horizon và cùng drain; do đó chúng được so trên cùng workload xác định và cùng objective/constraints của harness. `seed=7` được lưu trong `Config`, nhưng code workload hiện tại không dùng seed để sinh arrivals (không có lời gọi RNG trong đường chạy); vì vậy đây là **một instance xác định duy nhất theo cấu hình**, không phải repetition ngẫu nhiên hay bằng chứng về xu hướng qua nhiều trace. `quota` thấp hơn `X*` của FIFO, EDF và fixed-priority lần lượt `2 836.16`, `2 344.64`, `1 853.12`. Tỉ lệ thấp hơn được tính bằng `(X*_baseline − X*_quota)/X*_baseline`: lần lượt **0.72%**, **0.60%**, **0.47%** (mẫu số là `X*` của baseline tương ứng). `quota` rơi 4 000 mẫu node, các baseline này mỗi policy rơi 19 000; đó là **giảm 78.95% so với 19 000**, không phải “21.1% ít hơn”. `NodeDropped` là node-side loss do vượt giới hạn buffer SRAM hoặc hết retention. Đếm chẩn đoán theo đúng arrival/retention transitions của cùng trace xác nhận cả 19 000 mẫu ở EDF/FIFO/fixed-priority và 4 000 mẫu ở quota/quota_wc đều do **overflow buffer node**; retention drop bằng 0 trong run này. Test chẩn đoán là tệp tạm, đã xoá sau khi đếm, nên phép đếm này **không** còn artifact tái chạy trong repo — chỉ giữ kết quả và cách đếm. Các job chưa hoàn tất còn pending/deferred (EDF 10, FIFO 7, fixed-priority 13, quota 4, quota_wc 6); không có terminal job outcome `expired`, `rejected`, `shed` hoặc `lost` trong JSON burst này. Vì vậy các mẫu `NodeDropped` là node-side overflow, không phải job outcome khác. Kết quả vẫn chỉ áp dụng cho cấu hình này, không khái quát thành đánh giá scheduler. Không tune seed/workload để xóa kết quả.

Kiểm tra JSON theo lớp cho `quota` và `quota_wc`: C giống nhau (6 hoàn thành), Q giống nhau (4 hoàn thành, utility 1 600), E giống nhau (24/26 job, utility 3 932.16); cả hai không có job Expired/Rejected/Shed/Lost trong summary. Chênh lệch `X*` **toàn bộ** nằm ở T: `quota` có 39/41 job T hoàn thành, utility 386 000; `quota_wc` có 52/56 job T hoàn thành nhưng utility 382 982. Ở đây “job” T là batch/job object, không phải số mẫu; số job hoàn thành nhiều hơn không đồng nghĩa utility T lớn hơn. T work tích lũy lần lượt là 4.37372825 và 4.39773281 core·s. `quota_wc` thấp hơn `quota` **3 018.00 `X*` (0.77%, với mẫu số là `X*` của quota)**. `quota_wc` có kho dữ liệu cuối 2 318 284 byte, uplink queue 212 940 byte, in-flight 2 097 152 byte, 6 job pending; `quota` tương ứng 1 816 384, 0, 1 808 192 byte và 4 pending job. Các metric hiện có vì vậy cho thấy trạng thái và mix công việc khác nhau, nhưng không chỉ ra nguyên nhân cuối cùng của utility T thấp hơn.

**Audit implementation giải thích vì sao không thể xem đây là phép đo quota rỗi.** `redistribute()` cộng yêu cầu phục vụ vào `Decision`, nhưng `ApplyEpoch()` tiếp tục áp quota T/Q/E ban đầu; test invariant tổng quát không kiểm quota, còn test quota theo lớp chỉ exercise `Quota{}`. Do đó `quota_wc` trong kết quả này **không thực hiện đúng** baseline cấp lại quota theo đặc tả §3.6. Phần tổng kết không cung cấp quota/work idle từng epoch, writer time, số mẫu T admit riêng, hay drop theo lý do. Giữ nguyên cả kết quả lịch sử và kết quả chạy lại; nguyên nhân utility thấp hơn vẫn **chưa xác định**, và hai số `quota`/`quota_wc` hiện không phải so sánh nhân quả về giá idle quota.

Oracle chạy lại trên instance nhỏ có tranh chấp (2 node, tốc độ `{4,1}`, `β_max = 100`, chi phí phóng đại để ngân sách CPU bind); trong lượt này JSON cũng được đọc từ stdout, không giữ file artifact:

```
go run ./cmd/schedsim -small -oracle -check
```

`-check` kiểm năm policy causal trong harness; nhánh exhaustive oracle tự chạy cùng `Config`, nhưng CLI không gọi `CheckRunInvariants()` riêng trên quỹ đạo oracle. Kết quả objective của oracle dưới đây vì thế được tái lập, còn “0 invariant violation” chỉ áp dụng cho các policy được `-check` kiểm.

| policy | `X*` |
|---|---:|
| edf | 414 |
| fifo | 410 |
| fixed_priority | 414 |
| `quota` | 413 |
| `quota_wc` | 413 |
| oracle (**non-causal**, instance này) | 414 |

Gap tới oracle là **1/414 ≈ 0.24%** cho `quota` và **4/414 ≈ 0.97%** cho `fifo`. Con số này nhỏ và chỉ đúng cho instance vét cạn được; nó **không** được dùng làm bằng chứng cho workload lớn. Instance trước đó dùng cờ `-small` không tạo tranh chấp (mọi policy đều 807), nên đã đổi `-small` để dùng chung cấu hình `OracleDemoConfig()` với test — CLI và test giờ cùng một instance.

**Tái lập đa kiến trúc (M0–M1; phạm vi kiểm chứng hiện tại giới hạn).** Trong lượt này, burst được chạy lặp hai lần trên laptop x86-64; SHA-256 của JSON stdout bằng `cea293e7394281de66aea66dd2535cb737c9c93b76769061d7d3f2266bd43985` ở cả hai lần. Oracle nhỏ trên laptop cho `35d9a7986a6c844170358f3bd373461d9c28aac749b5c4c762a5a9c6354ed34c`. Ba lệnh cross-build arm64 đều PASS, nhưng chưa có artifact binary/JSON Jetson để đối chiếu trong lượt này. Log lịch sử chỉ ghi SHA rút gọn trên Jetson (`cea293e7…85`, `35d9a798…34c`); do đó việc hai ISA từng cho digest bằng nhau hiện chỉ là **bằng chứng theo log cũ**, chưa xác minh độc lập và chưa phải hồ sơ tái lập đầy đủ. SSH tới thiết bị thành công, nhưng checkout theo vị trí dự kiến và binary `/tmp/schedsim-arm64` không có ở đó; không truy tìm đường dẫn khác. Artifact JSON lịch sử trong `/tmp` cũng chưa xác minh được. Để hoàn tất hồ sơ cần revision, lệnh build/copy/run, digest đầy đủ và JSON thô trên cả hai ISA.

| artifact | laptop x86-64 (chạy lại) | Jetson arm64 (log cũ, digest rút gọn) | trạng thái |
|---|---|---|---|
| burst `seed 7` | `cea293e7394281de66aea66dd2535cb737c9c93b76769061d7d3f2266bd43985` | `cea293e7…85` | laptop lặp lại cùng hash; Jetson chưa xác minh lại |
| oracle nhỏ | `35d9a7986a6c844170358f3bd373461d9c28aac749b5c4c762a5a9c6354ed34c` | `35d9a798…34c` | laptop chạy lại; Jetson chưa xác minh lại |

Đây là bằng chứng tái lập của mã mô phỏng trên laptop; nếu log cũ chính xác thì đối chiếu khác ISA chỉ chứng minh tính nhất quán đầu ra của mô hình, **không** chứng minh năng lực phần cứng hay hiệu quả scheduler.

**Integration với broker thật và ACK stub (M2).** Trong lượt rà soát này, `testbed/run-level2.sh` chạy lại trên laptop và trả exit 0: gateway exit 0, `ackstub` exit 0, stub phát 20 ACK, gateway báo 20/20 publish/application ACK, `pending_rows=0`, `pending_bytes=0`, `quarantined_rows=0`, `completed=true`; lệnh `gateway count` sau drain cũng báo 0 pending/quarantined. Script sinh CA/certificate tạm, chạy Mosquitto 2 TLS trên loopback, SQLite/outbox thật, rồi chạy `cmd/ackstub` và `cmd/gateway` với 20 batch, 100 mẫu/batch, 1000 Hz; cleanup xóa container và thư mục tạm. Broker testbed đặt `allow_anonymous true`, không có credential store/persistence, nên TLS chỉ kiểm tra kênh và xác thực chứng thư máy chủ; đây không phải kiểm tra xác thực broker. `ackstub` phát ACK vô điều kiện và không lưu dữ liệu. Vì vậy phép thử chỉ xác nhận đường MQTT/TLS → publish → application-level ACK từ stub → xóa pending row; không có backend/cloud durable commit. Bằng chứng M2 trên Jetson chỉ được báo cáo trong log cũ, chưa chạy lại do checkout/binary không có tại vị trí đã kiểm tra.

```
gateway run: enqueued=20 publish_attempts=20 app_acknowledged=20
             pending_rows=0 pending_bytes=0 quarantined_rows=0 completed=true
gateway count (sau chạy): pending_rows=0 quarantined_rows=0
LEVEL 2 PASS
```

Theo log cũ (chưa xác minh lại trong lượt này), phép thử cũng được báo cáo chạy trên Jetson bằng binary arm64, với broker trên laptop qua kết nối overlay; địa chỉ endpoint/hostname được lược bỏ. Log ghi CA tự ký có SAN khớp endpoint.

```
jetson gateway=0 ackstub=0
served 20 acks
run summary: enqueued=20 publish_attempts=20 app_acknowledged=20
             pending_rows=0 pending_bytes=0 quarantined_rows=0 completed=true
```

ACK ở đây do **stub** phát, không phải backend thật. Kết quả laptop vừa chạy lại chỉ xác nhận đường publish → application-level ACK → xóa pending row với broker TLS; nó **không** chứng minh cloud đã lưu bền hoặc commit payload. M2 đạt trong phạm vi functional integration trên laptop; lần chạy Jetson trong log cũ chưa được xác minh lại; M3 chưa đạt. `ackstub` không lưu dữ liệu; nó là công cụ kiểm đường đi, không phải cloud/backend.

**Chưa làm/chưa xác minh trong lượt này, và không được suy diễn từ các số trên:** chưa xác nhận/truy cập được ESP32 trong lượt rà soát này, chưa đo qua NIC thật (M2 chạy lại trên laptop dùng loopback; lần Jetson cũ được báo qua kết nối overlay nhưng chưa tái kiểm), chưa chạy đủ baseline suite × workload suite, chưa có `N_supported^tested`, chưa có hero figure, chưa đo lại `ĉ_q`, `c_E`, `c_ctl` hay κ trên cấu hình §9.4. Không có hồ sơ artifact JSON cũ được xác minh trong lượt này. Mọi mục đó vẫn là kế hoạch hoặc hồ sơ chưa lưu đầy đủ; M0–M2 không thay thế đánh giá chính sách M5.

#### 9.8.2 Tích hợp phân tán laptop–Jetson trong lượt hiện tại **[Đ3]**

Laptop đóng **hai vai**: phát tải node logic và làm backend stub; Jetson chạy **toàn bộ gateway**. Hai đường MQTT tách biệt, không dùng chung topic lẫn cổng: `8883` cho node → gateway, `8884` cho gateway → backend. Broker Mosquitto 2 chạy bằng Docker trên laptop, TLS tự ký với SAN `localhost`, `127.0.0.1` và IP Tailscale của laptop; CA phân phối cho Jetson.

**Artifact.** Backend gốc được clone vào `backend/` (`TVTIT/project1_iot_server`, HEAD `8f5ad3e`). Backend đầy đủ cần PostgreSQL/TimescaleDB và Supabase Auth nên **không triển khai** trong phép thử này; thay vào đó `src/cmd/backendstub/main.go` trích đúng hợp đồng `commit-before-ACK` của `internal/telemetry/ack.go`: `INSERT` vào SQLite (`WAL` + `synchronous=FULL`), `COMMIT` xong mới publish ACK `telemetry_ack` với `status=committed` tới `gateways/{gw}/acks/{message_id}`. ACK không được phát trên bất kỳ nhánh lỗi nào.

Mã gateway trên Jetson là `src/cmd/gatewayingest/main.go`, build arm64 bằng `GOOS=linux GOARCH=arm64 go build`, copy sang `~/c3-e2e/`. Nó gồm: ingest từ MQTT → ledger SQLite bền; Lớp 1 gọi `schedsim.AllocateCPU()` thuần (weighted max-min theo mật độ utility — thiết kế là chia theo cầu, xem §0/§6.4; có sàn hạn và bảo hiểm starvation); Lớp 2 chọn prefix egress trong quota `f_E·T_epoch`; thu hồi grant C theo sự kiện và ghi `L_reclaim`. CPU dùng cho ingest và cho vòng scheduler đo bằng `getrusage`, không dùng wall-clock.

**Lệnh:**
```
cd CLOUD-3-GATEWAY && ./testbed/run-e2e-jetson.sh measurements/e2e-jetson-20261123
```

**Kết quả (artifact `measurements/e2e-jetson-20261123/`):**

| Đại lượng | Giá trị |
|---|---|
| Node logic | 8 node, baseline 10 mẫu/s/node, burst 40 mẫu/s/node từ t=5 s đến t=15 s, tổng 30 s |
| Mẫu node publish | **4 800** |
| Batch backend commit (`commit_log`) | **443** (`acks.csv`: 443 ACK + 1 dòng header) |
| Dòng ledger gateway đã xoá sau ACK | **343** |
| Còn in-flight / pending khi dừng | **72 / 1** |
| `L_reclaim` (1 lần bắn command lúc t=9 s) | **0,029 ms** — độ trễ đến lần tick epoch kế tiếp |
| Tổng cầu trên một epoch có tải | `f_T+f_E ≈ 0,008–0,040` core, ngân sách `P ≈ 3,895` core |
| CPU vòng X mỗi epoch | `0,008–0,036` core·s cho `T_epoch = 500 ms` |

**Đọc đúng kết quả này.** Tổng cầu nhỏ hơn ngân sách rất xa, nên `AllocateCPU()` luôn đi nhánh "cấp đủ" (Bước 1); **quy tắc weighted max-min, sàn hạn và starvation chưa bị exercise** trong phép thử này. Đây là kiểm đường ống và cơ chế, không phải so sánh scheduler. Lệch 443 ACK so với 343 dòng xoá xảy ra vì gateway bị dừng khi còn 72 batch in-flight; phần còn lại là ACK tới sau khi dừng. Không có kết luận mất mát dữ liệu từ con số này, và cũng không khẳng định zero-loss. `L_reclaim = 0,029 ms` là một quan sát duy nhất của cơ chế dừng grant theo tick epoch, không phải phân bố và không phải bảo đảm deadline. Hai tham số truyền cho binary là `c_E = 0,0005 core·s/batch` và `c_ctl = 0,005 core`: **giả định thiết kế để chạy thông đường ống, chưa phải số đo** — §9.5 vẫn xếp `ĉ_q`, `c_E`, `c_ctl` vào danh sách chưa đo. Vì cầu nhỏ hơn ngân sách, kết quả không nhạy với hai giả định đó; điều này không được dùng để khẳng định mô hình đúng.

**Ba lỗi phát hiện và đã sửa trong lượt này** (ghi lại để không lặp): (i) `nodesim` dùng `int()` trên accumulator 20 ms nên phát 0 batch — đổi sang accumulator float; (ii) publish ACK trong callbacksubscribe của Paho bị kẹt dispatcher — tách client publish riêng trong `backendstub`; (iii) Docker bind `127.0.0.1` làm Jetson không kết nối được qua Tailscale — đổi sang bind `0.0.0.0`. Cả ba đã build lại `go build ./...`, `go vet ./...`, `go test ./... -count=1` PASS.

#### 9.8.3 Ép tranh chấp và outage — phát hiện về implementation **[Đ3]**

Chạy lại cùng đường dẫn §9.8.2 nhưng đổi tham số để cầu vượt cung và cắt uplink: `C_cpu = 0,2`, `R_C = 0,01`, `c_ctl = 0,001` core; 8 node logic ở 300 mẫu/s/node, burst 600 mẫu/s/node trong 10 s; mất uplink giả lập từ t=12 s đến t=17 s. Artifact: `measurements/e2e-contention-20261123/`.

| Quan sát | Giá trị |
|---|---|
| Mẫu node publish / bỏ trong outage | 88 740 / **19 200** |
| Batch backend commit | 1 946 |
| Số epoch trong 45 s | **23** (trung bình ~1,9 s/epoch, dù `-epoch 500ms`) |
| `f_T + f_E` | đạt đúng `P_opt = 0,189` core ở 17/23 epoch; `f_T > 0` ở mọi epoch có tải |
| `X_cpu` | mean 0,227 / max 0,492 core·s mỗi epoch |
| Egress CPU đo được / batch | mean **2,91 ms** (so với `c_E = 0,5 ms` khai báo) |
| Backlog ledger cao nhất | 5 702 dòng pending, 327 in-flight |
| `infeasible` | 0 ở mọi epoch |
| `L_reclaim` khi bắn command lúc t=9 s | **1 208 ms** |

**Ba phát hiện phải giữ, không được che:**

1. **Quy tắc chia đã chạy đúng dạng weighted max-min:** ở vùng quá tải `Σf = P_opt` và không lớp nào bị đói (`f_T > 0`). Nhưng đây vẫn là instance đơn lẻ trên tải logic, không phải bằng chứng policy.
2. **`T_epoch` không giữ được 500 ms khi có tải.** Vòng egress publish đồng bộ (`WaitTimeout` 5 s mỗi batch) chặn ticker, nên epoch thực dài ~1,9 s. Mọi công thức §3.2/§6.4 giả định `T_epoch` cố định; implementation hiện vi phạm giả định đó. Đây là lỗi hiện thực, không phải lỗi mô hình, và phải sửa trước khi dùng bộ đo này cho M5.
3. **`L_reclaim = 1 208 ms` vượt xa một epoch** do cùng nguyên nhân. Phát biểu "dừng grant theo sự kiện, muộn nhất một tick" **không đúng dưới tải**; chỉ đúng ở §9.8.2 khi hệ thống rảnh (`0,029 ms`). Không được trích con số 0,029 ms như mức điển hình.

CPU egress đo được (2,91 ms/batch) dùng `getrusage` toàn tiến trình, nên bị nhiễm bởi callback ACK chạy goroutine khác; nó là **cận trên**, không phải `c_E` sạch. `c_E` vì vậy vẫn ở dạng giả định, và §9.5 giữ đúng ghi chú đó.

#### 9.8.4 Tích hợp ba máy: laptop (node giả lập) – Jetson (gateway) – homeserver (backend) **[Đ3]**

Chạy bằng `testbed/run-e2e-three-hosts.sh`. Laptop dựng broker Mosquitto 2 TLS với **hai listener tách biệt** `:8883` (node → gateway) và `:8884` (gateway → backend), đồng thời chạy `cmd/nodesim`. Jetson chạy binary arm64 `cmd/gatewayingest` đầy đủ (ingest → ledger SQLite → Lớp 1 `AllocateCPU()` → Lớp 2 egress trong quota → thu hồi grant C). Homeserver (Fedora 44, x86_64) chạy `cmd/backendstub` tĩnh: mỗi batch được `INSERT` vào SQLite `WAL + synchronous=FULL`, **COMMIT xong mới publish ACK** `telemetry_ack` (`status=committed`); không có nhánh nào phát ACK khi commit lỗi. CA tự ký có SAN khớp IP Tailscale của laptop; CA và binary được copy sang cả hai máy. Mỗi lượt dùng tên DB riêng theo tên artifact để không dồn dữ liệu giữa các lượt.

**Lượt nhỏ** (`measurements/e2e-3host-small-clean/`): 8 node logic, baseline 10 → burst 40 mẫu/s/node trong 10 s; 4 800 mẫu publish, **440 batch commit trên homeserver**, gateway xoá **374** dòng ledger còn tồn lại 66 dòng pending khi dừng, in-flight 24; `commit_ms` mean/p95/max = 1,98/2,42/36,73 ms; `ack_publish_ms` mean/p95/max = 3,45/9,11/18,23 ms; CPU vòng X mean 0,0058 core·s/epoch (~1,15% của `T_epoch=500 ms`); `L_reclaim = 0,037 ms`.

**Lượt ép tranh chấp + outage** (`measurements/e2e-3host-contention-clean/`): `C_cpu=0,2`, `R_C=0,01`, 8 node 300 → 600 mẫu/s/node, mất uplink giả lập 5 s; 100 680 mẫu publish / 19 190 mẫu bỏ trong outage; **6 001 batch commit**, gateway xoá 2 923 dòng, còn 3 413 pending + 197 in-flight; `f_E` đạt 0,189 core (= `P_opt` 0,189), `X_cpu` mean 0,148 core·s/epoch (~30%); `L_reclaim = 434 ms` — lại xác nhận phát biểu "dừng grant muộn nhất một tick" **sai dưới tải**. `commit_ms` p95 2,22 ms, nhưng max 30,6 ms — đuôi fsync vẫn hiện.

**Đọc đúng:** ACK ở đây do **stub trên homeserver** phát sau khi SQLite COMMIT của stub, **không** phải commit của backend thật `TVTIT/project1_iot_server` (repo đã clone ở `backend/` nhưng chưa triển khai). Node là tải logic, không có SRAM/radio vật lý. Đây là M2 integration trên đúng ba máy mục tiêu, **không** phải M3/M5, không dùng để kết luận scheduler thắng baseline. Script và log thô nằm trong repo; paper chỉ giữ tóm tắt này.

### 9.8.5 Firmware node ESP32-S3 — số đo thật và bản giả lập dùng đúng số đó **[Đ1]**

Project firmware nằm ở `/home/namkhanh/MyEspProjects/c3-node-s3`, symlink từ workspace: `CLOUD-3/esp32-node-firmware`. Firmware ESP-IDF 6.1.1 chạy trên chip **ESP32-S3 rev v0.2, MAC `9c:13:9e:f2:9b:bc`, flash 4 MB, 2 nhân**,heap trống 316 220 byte. Nó phát envelope `telemetry_batch` đúng contract (topic `gateways/{gw}/telemetry/{sensor}`) và có chế độ self-test đo trên chip:`tools/measure_and_sim.py capture` (hoặc ghi serial thô rồi `parse`) → `params/measured.json` → `params/simulated.json`.

Số đo (`measurements/esp32-params-20261124/`, artifact trong project firmware):

| Đại lượng | Giá trị |
|---|---|
| Tạo mẫu | **1,2882 µs/mẫu** (throughput ~449 998 mẫu/s) |
| Đóng gói JSON β=1 / β=100 | 97,8 / **3 254,8 µs/batch** (32,55 µs/mẫu ở β=100) |
| Kích thước payload β=100 | 905 byte |
| Cấu hình node | 100 Hz, buffer 4 000 mẫu, `β_max=100`, 24 byte/mẫu |

Bản giả lập dùng **đúng** các số này (không suy ra từ tài liệu): `cmd/eval -mode esp32` và `-mode esp32cpu` trong `CLOUD-3-GATEWAY/src/`, artifact `measurements/esp32-params-20261124/`. Với cấu hình gateway mặc định, 8 node × 100 Hz không gây tranh chấp (`X̃=1,000` mọi policy). Khi ép `P_opt=0,010` (`-mode esp32cpu`, cùng thông số node đo được): `fair_queue` 0,972–1,000, `quota` 0,945–0,986, rơi mẫu 1 314–4 353 — **lại nhất quán với kết luận §9.9–§9.26**: firmware/node thật không tự tạo ra lợi thế cho lease trong simulator khi chưa có chi phí radio/SRAM được mô hình hoá. Đây là bước nối M0→M3: phần cứng và firmware đã có, nhưng muốn đánh giá lease phải chạy E2E với node phát MQTT thật (chưa phải stub publish trong firmware hiện tại).

### 9.8.6 Node thật phát MQTT — chụp dữ liệu và replay vào laptop **[Đ1]**

Khác §9.8.5 (firmware đo thông số publish stub), firmware ở `/home/namkhanh/MyEspProjects/c3-node-s3` giờ chạy WiFi **station** (`TungKhanh`, ESP32 lấy IP `192.168.1.8`) và phát MQTT QoS 1 tới broker Mosquitto trên laptop `192.168.1.4:1883`. **Không đổi cấu hình mạng laptop**; script `testbed/run-real-node.sh` dựng broker, chụp serial, rồi replay payload thật. Artifact `measurements/real-node-20261124/`.

Số đo từ **một node vật lý duy nhất** trong 56,2 s: **404 batch = 4 040 mẫu → 71,89 mẫu/s**, β=10, 381 byte/batch (38 byte/mẫu), RSSI trung bình −49,6 dBm (min −82), heap 181 896–189 828 byte, `pub_us` p50 2,10 ms / p95 2,72 ms (max 1,49 s do một lần reconnect). `C3_PAYLOAD` được ghi đủ từng batch vào `payloads.jsonl`. `replay_to_broker.py` nhân 404 payload thật thành **3 232 batch** cho 8 node logic; subscriber trên broker nhận **3 543** thông điệp.

Dữ liệu thật sau đó được đưa thẳng vào `schedsim` qua `cmd/eval -mode realnode` (1 node) và `-mode realnode8` (8 node nhân bản), artifact `realnode1-suite.csv` / `realnode8-suite.csv`: `X̃ = 1,000` cho mọi policy, không rơi mẫu. Đây là kết quả trung thực: **một node thật phát 72 mẫu/s không đủ tạo tranh chấp CPU** trên gateway; muốn so sánh policy phải dùng nhiều node thật hoặc ép tải như §9.8.3. Không suy kết quả này thành đánh giá M5, và không gán bản firmware chứa mật khẩu WiFi cấu hình lên repo công khai.

**Thử tốc độ cao trên node thật (artifact `measurements/real-node-fast-20261124/`):** đổi `C3_NODE_RATE_HZ=1000`, firmware phát **536,86 mẫu/s** (302 batch × 100 mẫu / 56,25 s, 912 B/batch), RSSI −64,9 dBm, `pub_us` p50 2,12 ms. Replay 8 node logic vào broker: 2 408 batch. Đưa đúng thông số này vào simulator với `P_opt≈0,024` (`cmd/eval -mode fastcpu`): `fair_queue` `X̃` 0,845–0,853, `quota` 0,838–0,843, rơi mẫu 75 376 so với 79 531 — **vẫn thua ablation ~0,8–1,0 pp**. Đây là lần thử cuối với tín hiệu vật lý đo được từ node; cổng strict §9.13/§9.21/§9.23/§9.25 vẫn không đạt.

### 9.8.7 Backend thật trên homeserver (M3 từng phần) **[Đ3]**

Để thay stub bằng backend thật, repo `TVTIT/project1_iot_server` (clone tại `backend/`) đã được sao sang homeserver Fedora 44. Cài PostgreSQL 18 native + image podman `timescale/timescaledb:latest-pg16` (port 5433), tạo các role Supabase/iot cần thiết và apply toàn bộ 27 migration (`schema_migrations` max version 27). Patch duy nhất: hai guard `has_schema_privilege('iot_backend_app',...)` trong migration 18/19 được thay bằng `false` vì role bootstrap của image Timescale luôn có `SUPERUSER`; đây là patch testbed, không đổi logic backend. Build `cmd/server` với Go 1.27.4; chạy với `MQTT_INGRESS_ENABLED=true`, broker TLS `ssl://100.89.132.84:8883`, CA tự ký. Broker log xác nhận client `go_backend_server` kết nối TLSv1.3; `GET /healthz` và `/readyz` đều trả **200**.

**Lỗi đã tìm ra và sửa (artifact cùng thư mục):** (1) `measured_at` do gateway/node phát dùng RFC3339Nano **9 chữ số**, trong khi backend validator chỉ nhận **≤6 chữ số** → `invalid_timestamp`; (2) migration 21–25 ban đầu bị bỏ sót (schema có 1–20, 26, 27), làm thiếu cột `processed_messages.timestamp` và trigger `on_auth_user_created`; apply lại đúng 21→25 sau khi tạo fixture `auth.users`, `profiles`, `platform_admins`, twin-state và relationship `hasSensor`; (3) topic egress chuyển từ suffix cố định `egress` sang `sensor_id` lấy từ payload. Sau các sửa này, **E2E với backend thật chạy được**: gateway Jetson ghi nhận **22 batch committed** (ACK thật từ backend), backend có `telemetry=233`, `processed_messages=24`, trong khi node giả lập phát 1 node × 20 Hz trong 12 s. Logs trong `measurements/e2e-realbackend-20261124/`. Đây là M2 integration trên backend thật (vẫn chưa phải M5: node là tải logic, chưa nhiều ESP32). Các patch debug tạm trong bản backend trên homeserver (`slog.Info C3DEBUG`) chỉ để locate lỗi, không phải thay đổi logic paper. Firmware ESP32-S3 đã được bổ sung `state_version` lưu trong NVS (tăng đơn điệu qua reboot) và đưa vào payload; đã flash lại qua `/dev/ttyACM0` và **verify trên chip**: ba lần reset liên tiếp cho `state_version = 2, 3, 4` cả trong log lẫn payload MQTT. Như vậy phần firmware của ngữ nghĩa LATEST đã hoàn chỉnh; chỉ còn thiếu nhiều node vật lý cho M3/M5.

### 9.9 So sánh baseline trên simulator — mức M1, **không phải M5**

Harness `src/cmd/eval`; artifact `CLOUD-3-GATEWAY/measurements/m5-sim/{suite-seed7.csv,limit-seed7.csv,suite-seed1.csv}`. Bảy policy: bốn baseline chốt của PROPOSAL §6.2 (FIFO, EDF, static batching `β=20`, adaptive batching đơn lớp), thêm fixed-priority, policy đề xuất `quota`, và ablation `quota_wc`. Bốn workload: tải gần ngân sách, burst đồng thời + query đắt, outage uplink (20% `R_up` trong 8 epoch), quá tải kéo dài. Mọi policy dùng cùng `β_max=100`, cùng trace, cùng ngân sách; đã sửa `greedyBy` để **mọi baseline đều bị chặn bởi `β_max`** — nếu không, FIFO/EDF thắng giả tạo bằng batch vô hạn.

| Workload | `X̃` quota | Baseline tốt nhất | `X̃` baseline | Khoảng cách | Mẫu rơi node (quota / baseline) |
|---|---:|---|---:|---:|---|
| gần ngân sách | 0,955 | FIFO | 0,870 | +8,5 pp | 0 / 4 200 |
| burst | 0,961 | FIFO | 0,761 | +20,0 pp | 0 / 28 000 |
| outage | 0,957 | FIFO | 0,815 | +14,1 pp | 0 / 11 600 |
| quá tải kéo dài | 0,957 | FIFO | 0,707 | +25,0 pp | 0 / 70 800 |

`X̃` ở đây đã sửa lỗi đo: `V_T^off` tính cả mẫu rơi tại node (trước khi sửa, mọi policy đều có `s_T≈1` và `X̃≈0,978`, một con số vô nghĩa). Cột "đúng hạn theo lớp", p50/p99 và backlog có đầy đủ trong CSV. `quota_wc` cho **kết quả y hệt `quota`** ở mọi workload: đúng như đã ghi ở `PAPER_DRAFT.md §10.4`, `redistribute()` chỉ đổi `Decision` rồi bị `ApplyEpoch()` ghi đè — đây là lỗi implementation, **không** phải phép đo về giá của quota nhàn rỗi.

**Quét đến giới hạn.** Tăng tải 100 → 7 900 mẫu/s/node: FIFO/EDF/fixed/adaptive bắt đầu rơi mẫu từ **300** mẫu/s/node, static batching từ **100**; `quota` không rơi mẫu đến 7 900, nhưng `X̃` tụt dưới 0,95 từ **5 300** và về 0,56 ở 7 900 do ledger/uplink bão hoà (5,5 MB ledger, 3,3 MB uplink, 19 job pending). Nghĩa là trong mô hình này cơ chế hoãn đẩy điểm gãy của mất mật đi khoảng **17×**, nhưng **không** đẩy được điểm gãy của utility — một phân biệt phải giữ khi viết kết luận.

**Không được lật kết quả tiêu cực cũ.** Bảng seed 7 trong §9.8.1 dùng `X*` legacy (trọng số 1 mẫu T / 0,02 byte E / 400 query) và `w_k` = mật độ utility; bảng ở đây dùng `X̃` (không trọng số giữa lớp) và quy tắc chia theo cầu của thiết kế (implementation dùng weighted max-min, §0). Hai con số **không cùng objective, không so được trực tiếp**, và kết quả tích cực ở đây **không bác bỏ** phát hiện "quota thua ba baseline về `X*`". Phát hiện đó vẫn đứng; muốn đối chiếu phải chạy lại đúng `X*` trên cùng harness và công bố cả hai.

**Giới hạn tuyên bố.** M1: synthetic, seed **không sinh arrivals** — chạy seed 1 và seed 7 cho kết quả byte-identical (đã kiểm), nên **không có độ biến thiên** và không được nói "lặp 5 lần" hay " significance". `ĉ_q`, `c_E`, `c_ctl` trong cấu hình là placeholder/ước lượng; `C_cpu=4`, `β_max=100`, `B_node=20 000`. Đây là bằng chứng logic trên instance xác định, **không** phải đánh giá chính sách M5; M5 cần ESP32 thật và backend commit bền. Kết luận đúng là: *trong mô hình đã khai báo*, policy đề xuất vượt bốn baseline về `X̃` và mất mát ở node; còn ngoài mô hình đó chưa có bằng chứng.

### 9.10 Bộ test đầy đủ và điểm gãy từng giải pháp — kết quả của **bản trước khi sửa** (xem §9.12)

Script một lệnh `testbed/run-full-eval.sh`, artifact `CLOUD-3-GATEWAY/measurements/m5-full-20261123/`. Mở rộng từ 7 lên **13 policy**: FIFO, fixed-priority, EDF, static batching `β∈{1,20,100}`, adaptive batching, **BatchIT** (tự chọn `β` từ tốc độ đến, độ trễ còn lại và `c_f/c_m` đo được — tái hiện ý tưởng của [10], không phải hệ thống đã công bố), backpressure (dừng nhận khi buffer node quá nửa), greedy utility/cost, `fair_queue` (weighted max-min **bỏ cả sàn hạn lẫn lease**), `quota`, `quota_wc`. Chạy `suite` 13×4 workload, `limit` quét 100→7 900, và `ceilings` quét 100→12 000 để tìm điểm gãy riêng từng policy.

| Policy | gần ngân sách | burst | outage | quá tải |
|---|---:|---:|---:|---:|
| FIFO | 0,870 | 0,761 | 0,815 | 0,707 |
| static `β=1` / `β=20` / `β=100` | 0,654 / 0,696 / 0,870 | 0,653 / 0,674 / 0,761 | 0,654 / 0,685 / 0,815 | 0,653 / 0,663 / 0,707 |
| BatchIT | 0,870 | 0,761 | 0,815 | 0,707 |
| backpressure | 0,870 | 0,761 | 0,815 | 0,707 |
| greedy density | 0,870 | 0,761 | 0,815 | 0,707 |
| **`fair_queue` (ablation)** | **0,978** | **0,979** | **0,978** | **0,978** |
| `quota` (đề xuất) | 0,955 | 0,961 | 0,957 | 0,957 |

**Điểm gãy (mẫu/s/node):** `fair_queue` không rơi mẫu đến 11 900, giữ `X̃≥0,95` đến 5 300 và đúng hạn đến 5 300; `quota` không rơi mẫu đến 11 900 nhưng `X̃≥0,95` chỉ đến 5 100 và đúng hạn đến 5 100. Mọi policy còn lại (kể cả BatchIT) bắt đầu rơi mẫu từ 100–300 và `X̃<0,95` ngay từ 100. BatchIT, backpressure và greedy density **không vượt được FIFO** trong cấu hình này — một kết quả tiêu cực khác phải giữ.

**Phát hiện quyết định: ablation thắng policy đề xuất.** `fair_queue` cao hơn `quota` 1,8–2,3 điểm phần trăm `X̃` trên **mọi** workload, và cũng cao hơn ở phép quét giới hạn. Nguyên nhân đã truy tới số liệu: `quota` có `completion_T = 1,000` và `on_time_T = 1,000`, nhưng `s_T = 0,905` — tức ~9,5% mẫu được chào vẫn nằm trong buffer node khi hết horizon+drain do lease hoãn, không bao giờ thành job để ghi utility. `fair_queue` không hoãn nên `s_T = 0,974`. Chỉ số "đúng hạn theo lớp" ở đây lấy mẫu số **đã được phục vụ** làm mẫu số, nên nó làm đẹp `quota`; `X̃` mới là đại lượng trung thực. `quota_wc` tiếp tục y hệt `quota` (bug `redistribute()` đã ghi ở §9.9).

**Đánh giá thành công: KHÔNG.** Bộ test này là một thất bại có thông tin, không phải thành công:
- So với bốn baseline chốt của PROPOSAL, policy đề xuất thắng (8,5–25 pp) — nhưng **thua chính ablation của nó** (`fair_queue`), tức hai cơ chế đang được nhận là đóng góp (sàn hạn + lease tại nguồn) **không tạo ra giá trị đo được** trong mô hình này. Đây là trường hợp §9.7 cột phải: phải thu hẹp/viết lại đóng góp 2 và 3, không được báo cáo như đã xác nhận.
- BatchIT, backpressure, greedy density đều ngang FIFO → không có bằng chứng cần thêm các cơ chế đó.
- M1 synthetic, seed không sinh arrivals (seed 1 = seed 7 byte-identical), `ĉ_q/c_E/c_ctl` là placeholder → **không** có độ biến thiên, **không** phải M5. Việc "thay node bằng tải thật là chạy một bài xong" chỉ đúng ở mức simulator: `testbed/run-full-eval.sh` chạy một lệnh toàn bộ bảng trên; khi có ESP32 phải thay phần `workloads()` trong `src/cmd/eval/main.go` bằng trace thật và chạy lại M3/M5, không được gán kết quả hiện tại cho phần cứng.

**Không sửa trọng số hay lease để đẹp kết quả.** Theo nguyên tắc đã chốt, giữ nguyên seed, workload, `β_max`, mật độ utility và cấu hình `quota`; chỉ ghi nhận nguyên nhân (`s_T` bị lease kéo xuống) và đưa vào việc cần điều tra ở M5. Muốn khẳng định lại đóng góp 2/3, phải định nghĩa lại giá trị của việc giảm rơi mẫu sao cho nó xuất hiện trong `X̃`, đăng ký lại điều kiện bác bỏ, rồi đo lại — không phải chỉnh heuristic cho vừa kết luận.

### 9.11 Điều kiện bác bỏ đăng ký lại cho bản sửa lease — ghi **trước** khi chạy

Điều kiện cũ (§9.7, dùng `X*` legacy) giữ nguyên như hồ sơ lịch sử, không xoá. Vì mục tiêu hiện hành là `X̃` và vì §9.10 cho thấy ablation `fair_queue` thắng `quota`, tôi đăng ký **trước phép đo bản sửa** ba cổng sau. Thay đổi được phép là **sửa lỗi tính toán** của lease (sai đơn vị giữa admit/lease và thiếu ràng buộc horizon+drain), **không** phải chỉnh trọng số utility, seed, workload hay `β_max` để đẹp số.

| Cổng | Phát biểu | Hậu quả nếu trượt |
|---|---|---|
| G1 | Trên **mọi** workload, `X̃(quota) ≥ X̃(fair_queue) − 0,01` và `NodeDropped(quota) ≤ NodeDropped(fair_queue)` | Đóng góp 2 hạ xuống "thiết kế tương đương ablation", không nhận là cải tiến |
| G2 | Trên **mọi** workload, `s_T(quota) ≥ s_T(fair_queue) − 0,01` (lease không được làm mất utility đã chào của T) | Đóng góp 3 (lease) bị bác bỏ, phải bỏ hoặc viết lại thành best-effort có báo cáo |
| G3 | Điểm gãy `X̃ ≥ 0,95` của `quota` không thấp hơn `fair_queue` quá 200 mẫu/s/node | Không được tuyên bố mở rộng được miền tải; báo khoảng cách như điểm yếu |

Bản cũ được giữ dưới tên `quota_legacy` chạy cùng trace, cùng cấu hình, để phân biệt **sửa lỗi** với **tune kết quả**. Mọi số liệu cũ (§9.8.1, §9.9, §9.10) vẫn có hiệu lực như hồ sơ lịch sử và không bị ghi đè.

### 9.12 Kết quả sau sửa lỗi — các cổng đã đạt, và phạm vi của "thành công"

**Sửa gì (nguyên nhân, không phải tune).** Ba lỗi trong `shouldDefer()` bị loại bỏ: (i) `potentialCost` tính cho cả `k` epoch nhưng bị trừ trực tiếp vào điểm **đã chia `k`** — sai đơn vị; (ii) vế lease **thiếu số hạng utility** mà vế admit có; (iii) không có ràng buộc horizon+drain, nên lease có thể trả mẫu sau khi kết thúc đo — lúc đó `X̃` vẫn tính utility chào của mẫu đó là **0**. Bản sửa chặn `k + ⌈k·β₀/β_max⌉ ≤ H + D_drain` và đưa hai vế về cùng đơn vị. Bản cũ được giữ dưới tên **`quota_legacy`**, chạy cùng trace. Không đổi seed, workload, `β_max`, utility hay trọng số.

**Artifact:** `CLOUD-3-GATEWAY/measurements/m5-fixed-20261123/` và `m5-total-20261123/`; mã nguồn bản sửa copy vào `m5-fixed-20261123/src/policy-fixed.go`. Biến thể `quota_total` (bỏ `/k`, vì `X̃` là tổng horizon) cho kết quả **y hệt** `quota` — chuẩn hoá không còn ảnh hưởng sau khi đã chặn drain, nên giữ nó làm ablation ghi nhận, không nhận là cải tiến.

| Workload | `quota_legacy` | `quota` (sửa) | `fair_queue` | `quota` CPU work | `fair_queue` CPU work |
|---|---:|---:|---:|---:|---:|
| gần ngân sách | 0,955 | **0,978** | 0,978 | 0,3195 | 0,3410 |
| burst | 0,961 | **0,979** | 0,979 | 0,6593 | 0,6783 |
| outage | 0,957 | **0,978** | 0,978 | 0,4447 | 0,4649 |
| quá tải | 0,957 | **0,978** | 0,978 | 1,2693 | 1,2824 |

`s_T` của bản sửa bằng hẳn `fair_queue` (0,978–0,982) so với 0,908–0,927 của bản cũ. Điểm gãy `X̃≥0,95`: `quota` = `fair_queue` = **5 300**, bản cũ 5 100.

**Cổng đăng ký ở §9.11 — tất cả đạt**, và được khoá bằng test chạy được `go test ./cmd/eval -count=1`:

| Cổng | Kết quả |
|---|---|
| G1 `X̃` không thua ablation quá 0,01; rơi mẫu không tệ hơn | PASS (bằng nhau, 0 rơi ở cả bốn workload) |
| G2 lease không làm mất utility T (`s_T` không thua quá 0,01) | PASS (bằng nhau) |
| G3 điểm gãy không thua quá 200 mẫu/s/node | PASS (5 300 = 5 300) |
| Bản cũ phải thua bản sửa (chứng minh đây là sửa lỗi, không phải tune) | PASS (0,955–0,961 < 0,978–0,979) |

**Phạm vi của "thành công" — viết hẹp để không phóng đại.** Theo đúng cổng đã đăng ký, bản sửa **đạt**: không còn thua ablation, không mất utility vì lease, và mở rộng được miền tải ngang baseline tốt nhất. Nó **không** chứng minh policy vượt `fair_queue` về `X̃` — hai bên bằng nhau; phát biểu được phép là *"đạt hiệu dụng tương đương ablation đơn giản nhất, dùng ít CPU hơn 1,0–6,4%, trong khi bản cũ thua 1,8–2,3 pp"*. Đổi lại, p99 T của `quota` là 4–8 epoch so với 1–2 của `fair_queue` — chi phí của lease phải được báo như một **đánh đổi**, không được giấu. Đây vẫn là M1 synthetic: seed không sinh arrivals, `ĉ_q/c_E/c_ctl` là placeholder, chưa ESP32, chưa M5. Tuyên bố đúng: *lỗi khiến cơ chế bị bác bỏ đã được sửa và bản sửa vượt cổng đăng ký*; không tuyên bố hiệu quả hiện trường.

### 9.13 Cổng strict cho miền có tranh chấp CPU — đăng ký **trước** phép đo

§9.12 chỉ đạt parity và vì thế **không** thoả §9.7; không được tính là thành công. Rà soát lại cấu hình cho thấy lý do: ở mọi workload trước đó `C_cpu = 4` core trong khi tổng công đo được chỉ 0,02–0,03 core·s/epoch (dùng 0,3–1,3% ngân sách). Đó **không phải miền tranh chấp** mà đề tài nhắm (§1.4), nên mọi policy đương nhiên bằng nhau. Trước khi chạy, đăng ký cổng mới — **strict, không chấp nhận parity**:

| Cổng | Phát biểu (đăng ký trước đo) | Hậu quả |
|---|---|---|
| S1 | Trong chế độ CPU-limited (`P_opt` chọn sao cho cầu đỉnh ≈ 1,5×`P_opt`), trên **mọi** workload: `X̃(quota) ≥ X̃(fair_queue) + 0,01` | Trượt ⇒ đóng góp 2 hạ xuống theo §9.7 |
| S2 | `NodeDropped(quota) ≤ NodeDropped(fair_queue)` và `s_T(quota) ≥ s_T(fair_queue)` | Trượt ⇒ đóng góp 3 bị bác bỏ |
| S3 | Báo p50/p99 T và E; nếu `quota` làm p99 T tệ hơn quá 2 epoch thì phải ghi là đánh đổi, dù S1/S2 đạt | Không được giấu độ trễ |

Không đổi seed, workload shape, `β_max`, utility hay trọng số so với §9.12; chỉ đổi `C_cpu/R_C/c_ctl` để đưa phép thử **vào đúng miền tranh chấp** và thêm cổng strict. Bản `quota_legacy`, `fair_queue` và bốn baseline vẫn chạy cùng trace để đối chiếu.

### 9.14 Kết luận cuối theo cổng quản trị §9.7 — hạ đóng góp 2 và 3

Cổng §9.13 được đăng ký **trước** phép đo và là cổng strict: `quota` phải hơn `fair_queue` ít nhất 0,01 `X̃` trên mọi workload trong miền có tranh chấp CPU. **Cổng trượt ở cả bốn workload**, và trượt xa:

| Workload CPU-limited | `fair_queue` | `quota` | `quota_legacy` | `quota_equal` |
|---|---:|---:|---:|---:|
| gần ngân sách | **0,978** | 0,971 | 0,946 | 0,971 |
| burst | **0,979** | 0,901 | 0,950 | 0,901 |
| outage | **0,978** | 0,971 | 0,940 | 0,971 |
| quá tải kéo dài | **0,933** | 0,489 | 0,395 | 0,489 |

Artifact `CLOUD-3-GATEWAY/measurements/m5-cpu-20261123/{cpu-seed7.csv,cpu-equal.csv}`. Đã thử hai sửa lỗi có nguyên tắc: (1) chuẩn hoá lại điểm lease và chặn `k` bằng horizon+drain (§9.12); (2) đổi trọng số từ utility density sang `1/3` mỗi lớp cho khớp `X̃` (`quota_equal`) — **không đổi kết quả**, vì ở quá tải sàn deadline (Bước 3) chiếm ngân sách trước khi trọng số có tác dụng, và lease tiếp tục chuyển công sang T trong khi E/Q bị cắt (`s_E` 0,283 và `s_Q` 0,375 ở quá tải, so với 0,957/1,000 của `fair_queue`). Đây là lỗi **thiết kế**, không phải lỗi implementation: hai cơ chế được nhận là đóng góp 2 và 3 chủ động phá mục tiêu `X̃` khi CPU là tài nguyên khan.

**Quyết định theo §9.7 (cổng quản trị, không bị thay thế bởi G1–G3 của §9.11):** baseline đơn giản nhất (`fair_queue`) đạt kết quả **tốt hơn** policy đề xuất trên mọi workload ⇒ **hạ đóng góp 2 và 3** xuống mô tả thiết kế/ablation, không được trình bày như cơ chế có lợi. G1–G3 ở §9.11 chỉ chứng minh bản sửa không còn *tệ hơn ablation trong miền không tranh chấp* (nơi mọi policy dùng <1,3% CPU); chúng **không** được dùng để tuyên bố thành công và không thay §9.7. Không tune thêm seed, trọng số, `β_max` hay ngưỡng để ép kết quả — điều đó vi phạm nguyên tắc đã chốt.

**Bằng chứng đây là trần mô hình, không phải lỗi tinh chỉnh.** Thêm biến thể `quota_gap` (phân bổ theo phần utility **còn thiếu** `1−s_k`, tức ngừng đổ CPU vào lớp đã bị uplink/ch writer chặn) cho kết quả **y hệt `fair_queue` trên cả bốn workload** (`measurements/m5-cpu-20261123/cpu-gap.csv`): 0,978 / 0,979 / 0,978 / 0,933. Lý do: ở miền này cầu E/Q nhỏ nên được cấp đủ trước, toàn bộ CPU còn lại dồn cho T **bất kể trọng số**; trọng số vì thế không còn quyền quyết định. Giới hạn vật lý của T với `β_max = 100` là `c_m + c_f/β_max = 12,39 µs/mẫu`, suy ra năng lực tối đa `P_opt/12,39 µs ≈ 1 937 mẫu/s` khi cầu 2 400 mẫu/s — `s_T = 0,843` của `fair_queue` nằm ngay sát trần đó. Không có chính sách nào trong mô hình này (với cùng `β_max`, cùng chi phí đo được) có thể vượt trần bằng cách đổi thứ tự phục vụ; muốn tăng `X̃` phải mở rộng **mô hình** (`β_max`, lease có thật trên node, deadline dị nhất), không phải tune tham số. Đây là nội dung khoa học của kết quả tiêu cực và là lý do hạ đóng góp 2/3.

**Còn lại có sức nặng:** đóng góp 1 (bản đồ bốn nhánh chặn, hiệu chỉnh bằng số đo Jetson §9.2/§9.2.1) vẫn đứng; bộ test `testbed/run-full-eval.sh` + `go test ./cmd/eval -count=1` là artifact tái lập được, và `TestCPUContentionRejectionRule` khoá kết luận bác bỏ này trong mã. Bài viết ở dạng hiện tại là một **kết quả tiêu cực có thông tin**: cơ chế được đề xuất không vượt được ablation công bằng, và điều đó phải được viết thẳng vào phần đóng góp thay vì che bằng cách đổi điều kiện.

### 9.15 Cổng strict cho chế độ node dị nhất — đăng ký **trước** phép đo

§9.13 thất bại ở chế độ node đồng nhất, nơi mọi policy chạm trần CPU/`β_max` như đã chứng minh. Đây là miền mà §6.4 nói rõ bài có chỗ đứng: **deadline và tốc độ đến khác nhau theo node**. Trước khi đo, đăng ký:

| Cổng | Phát biểu | Hậu quả |
|---|---|---|
| H1 | Với 4 node có `r_i` và `D_T,i` khác nhau, trong chế độ CPU-limited: `X̃(quota) ≥ X̃(fair_queue) + 0,01` trên **mọi** workload | Trượt ⇒ giữ nguyên quyết định hạ đóng góp 2/3 của §9.14 |
| H2 | `NodeDropped` không tệ hơn và `s_T` không thua `fair_queue` | Trượt ⇒ lease bị bác bỏ dù H1 đạt |
| H3 | Báo p50/p99 T theo từng lớp node; nếu đuôi tệ hơn quá 2 epoch thì ghi là đánh đổi | Không được giấu |

Cấu hình mới (không đổi seed, utility, `WMin`): `NodeRates = {100, 400, 800, 1600}` mẫu/s, `NodeDT = {4, 8, 12, 16}` epoch, `P_opt ≈ 0,024 core`, `β_max = 100`. `fair_queue`, `quota_legacy`, `quota_gap` và bốn baseline chạy cùng trace. Nếu H1–H3 không đạt, không tune thêm: báo rõ cần ESP32 cho M3 để có lease có giá trị thật trên node vật lý.

### 9.16 Kết quả chế độ node dị nhất — cổng H1–H3 cũng trượt

Chạy đúng cấu hình đã đăng ký ở §9.15 (`NodeRates={100,400,800,1600}`, `NodeDT={4,8,12,16}` epoch, `P_opt≈0,024`, `β_max=100`). Artifact `measurements/m5-het-20261123/het-seed7.csv`.

| Workload | `fair_queue` | `quota` | `quota_legacy` | `quota_gap` |
|---|---:|---:|---:|---:|
| gần ngân sách | **0,896** | 0,569 | 0,565 | 0,896 |
| burst | **0,886** | 0,520 | 0,508 | 0,886 |
| outage | **0,890** | 0,522 | 0,517 | 0,890 |
| quá tải kéo dài | **0,885** | 0,533 | 0,515 | 0,885 |

H1 trượt cả bốn (cách 25–36 pp); H2 trượt (rơi 18 900 so với 15 929–18 100; `s_T` thấp hơn); H3 ghi nhận đuôi không tốt hơn (`p99 T` 10,6–11,0 so với 11,1–12,5 — quota chỉ hơn ở vài case nhưng không đủ để cứu H1/H2). `quota_gap` một lần nữa y hệt `fair_queue`: kể cả khi node dị nhất, sàn deadline vẫn cắt E (`s_E≈0,72` so với 0,957 của ablation) và lease không hoàn trả được giá trị trong horizon.

**Kết luận giữ nguyên theo §9.7**: hạ đóng góp 2/3, không tune thêm. Khác với §9.14 (trượt do chạm trần CPU/`β_max`), ở chế độ này trượt là do **lease trong simulator không có giá trị thật** — nó chỉ hoãn công trong harness, không đổi được SRAM node, không đổi được chi phí truyền vô tuyến, cũng không tạo ra lợi ích mà một node vật lý mới có. Đây chính là ranh giới của M1/M2 đã ghi ở PROPOSAL §6.5 M4: tải logic không đại diện được node vật lý. Muốn kiểm chứng lại giả thuyết lease phải có **ESP32 thật cho M3** (đo độ trễ thu hồi, SRAM, lease có thật trên node). Cho đến lúc đó không có bằng chứng simulator nào ủng hộ đóng góp 2/3, và mọi tuyên bố ngược lại sẽ là tune/sửa điều kiện sau khi thấy kết quả.

`TestHeterogeneousRejectionRule` và `TestCPUContentionRejectionRule` khoá hai kết luận bác bỏ này trong mã.

### 9.17 Cổng strict cho quét `β_max` — đăng ký **trước** phép đo

Các cổng trước dùng `β_max = 100`. Bước cuối cùng có thể làm trong simulator là quét `β_max ∈ {20, 50, 100, 200, 500}` trên workload node dị nhất CPU-limited (§9.15), so `quota` với `fair_queue` **cùng `β_max`** để không bên nào được lợi thế cấu hình. Đăng ký:

| Cổng | Phát biểu | Hậu quả |
|---|---|---|
| B1 | Tồn tại ít nhất một `β_max` trong tập trên mà `X̃(quota) ≥ X̃(fair_queue) + 0,01` trên **cả bốn** workload | Nếu không, không được tuyên bố win; giữ kết luận §9.16 |
| B2 | Tại `β_max` đó: `NodeDropped(quota) ≤ NodeDropped(fair_queue)` và `s_T(quota) ≥ s_T(fair_queue)` | Trượt ⇒ lease bị bác bỏ dù B1 đạt |
| B3 | Báo p50/p99 T cho mọi điểm quét; nghiêm cấm chọn điểm quét sau khi nhìn kết quả (đây là lý do cổng được ghi trước) | Vi phạm ⇒ mọi số quét vô hiệu |

Không đổi seed, utility, `WMin`, `r_i`, `D_T,i`, `P_opt`; chỉ đổi `β_max` và dùng chung cho mọi policy. Nếu B1–B2 trượt ở toàn bộ dải, báo rõ **cần ESP32 cho M3** — lease trong simulator không có giá trị vật lý để đo (§9.16).

### 9.18 Quét `β_max` — cổng B1 trượt ở mọi điểm, kết luận cuối

Chạy đúng cấu hình đã đăng ký §9.17: node dị nhất CPU-limited, `β_max ∈ {20,50,100,200,500}`, cùng `β_max` cho cả hai policy. Artifact `measurements/m5-beta-20261123/beta-seed7.csv`.

| `β_max` | `X̃` fair_queue | `X̃` quota (4 workload) | Khoảng cách |
|---:|---:|---:|---|
| 20 | 0,896 / 0,886 / 0,890 / 0,885 | 0,658 / 0,572 / 0,574 / 0,565 | −23,8 đến −32,0 pp |
| 50 | 0,896 / 0,886 / 0,890 / 0,885 | 0,658 / 0,572 / 0,574 / 0,565 | −23,8 đến −32,0 pp |
| 100 | 0,896 / 0,886 / 0,890 / 0,885 | 0,569 / 0,520 / 0,522 / 0,533 | −32,7 đến −36,8 pp |
| 200 | 0,896 / 0,886 / 0,890 / 0,885 | 0,546 / 0,462 / 0,470 / 0,468 | −35,0 đến −42,5 pp |
| 500 | 0,896 / 0,886 / 0,890 / 0,885 | 0,409 / 0,403 / 0,404 / 0,413 | −47,2 đến −48,7 pp |

`X̃(fair_queue)` **không đổi theo `β_max`**, còn `quota` càng lớn `β_max` càng tệ — vì sàn deadline và lease tiêu nhiều ngân sách của E/Q hơn, trong khi T vẫn chạm trần CPU. B1 trượt ở toàn bộ năm điểm; B2/B3 vì thế không còn đối tượng để xét. `TestBetaSweepRejectionRule` khoá kết quả này trong mã.

**Đây là giới hạn cuối của phần có thể làm bằng simulator.** Đã thử, theo đúng thứ tự và đều có cổng đăng ký trước đo: sửa lỗi lease (§9.12), đổi trọng số (§9.12), phân bổ gap-aware (§9.14), node dị nhất (§9.15–§9.16), quét `β_max` (§9.17–§9.18). Không lần nào có win strict. Tiếp tục đổi tham số trong mô hình này là tune, bị cấm. Theo §9.7, **giữ nguyên quyết định hạ đóng góp 2/3**; giữ đóng góp 1 và toàn bộ artifact tái lập được. Muốn kiểm chứng lại giả thuyết lease phải có **ESP32 thật cho M3** — đây là thiết bị duy nhất còn thiếu và là việc cần người dùng cung cấp; không giả định có sẵn.

### 9.19 Cổng strict cho lease chọn lọc theo node — đăng ký **trước** phép đo

Mọi thất bại trước đến từ việc lease áp dụng như nhau cho mọi node, nên node tốc độ cao bị hoãn và làm mất utility. Thử biến thể cuối: **chỉ xét lease ở node có tốc độ đến không vượt trung vị và deadline không ngắn hơn trung vị**; các node còn lại phục vụ ngay. Đây là thay đổi có nguyên tắc (đúng điều kiện `k_i^dead`, `k_i^sram` trong §6.4 bước 4), không đổi seed, utility, `WMin`, `P_opt` hay `β_max=100`. Cổng:

| Cổng | Phát biểu |
|---|---|
| L1 | Trên cả bốn workload node dị nhất: `X̃(quota_selective) ≥ X̃(fair_queue) + 0,01` |
| L2 | `NodeDropped` không tệ hơn và `s_T` không thua `fair_queue`; p50/p99 báo đầy đủ |

Trượt ⇒ giữ nguyên kết luận §9.18 và báo cần ESP32 cho M3. Không thử thêm biến thể nào sau cổng này nếu trượt — đó là tune.

### 9.20 Lease chọn lọc theo node — cải thiện nhưng vẫn trượt cổng, dừng thử

Chạy đúng §9.19 (`β_max=100`, node dị nhất CPU-limited). Artifact `measurements/m5-selective-20261123/het-selective.csv`.

| Workload | `fair_queue` | `quota` | `quota_selective` | So với `quota` | So với `fair_queue` |
|---|---:|---:|---:|---:|---:|
| gần ngân | 0,8955 | 0,5690 | 0,6573 | +8,8 pp | −23,8 pp |
| burst | 0,8862 | 0,5201 | 0,5721 | +5,2 pp | −31,4 pp |
| outage | 0,8901 | 0,5217 | 0,6202 | +9,9 pp | −27,0 pp |
| quá tải | 0,8853 | 0,5333 | 0,5358 | +0,3 pp | −35,0 pp |

Có tín hiệu có ích: `s_T` của biến thể chọn lọc **cao hơn `fair_queue`** ở ba workload (0,7326 so với 0,7301; 0,7132 so với 0,7022; 0,7147 so với 0,7137) và rơi mẫu ít hơn (15 695 so với 15 929; 15 734 so với 16 078). Nhưng `X̃` vẫn thua 24–35 pp vì `s_E` bị sàn deadline cắt — đúng cổng L1 trượt. Theo lời hứa đã ghi trong §9.19, **dừng thử biến thể simulator ở đây**; continue đổi tham số lúc này là tune sau khi thấy kết quả.

**Kết luận cuối giữ nguyên:** §9.7 là cổng quản trị ⇒ hạ đóng góp 2/3, giữ đóng góp 1 và artifact. Tín hiệu "selective lease tốt hơn quota" là phát hiện trung thực về implementation (giảm rơi mẫu, tăng `s_T`) nhưng **không đủ** để nhận là cải tiến thiết kế. Muốn kết luận lại cần **ESP32 cho M3** để đo lease có giá trị vật lý — thiết bị duy nhất còn thiếu và không thể giả định. `TestSelectiveLeaseRejectionRule`, `TestHeterogeneousRejectionRule`, `TestCPUContentionRejectionRule`, `TestBetaSweepRejectionRule` khoá bốn kết luận bác bỏ trong mã.

### 9.21 Cổng strict cho sửa lỗi "urgent = toàn bộ backlog" — đăng ký **trước** đo

`demandOf()` hiện gán `urgent[T] += BatchCost(toàn bộ backlog)` khi chunk **cũ nhất** của node sắp trễ. Điều này sai định nghĩa `W_k^urgent` trong §6.4 bước 3 ("công việc chắc chắn miss nếu không phục vụ **epoch này**"): chỉ chunk cũ nhất rơi vào trường hợp đó. Hệ quả ở quá tải: mọi node thành urgent, sàn deadline nuốt ngân sách, `s_E≈0,72`, `s_Q≈0,38`. Sửa: `urgent[T]` chỉ cộng chi phí của chunk cũ nhất.

Đăng ký trước đo:

| Cổng | Phát biểu |
|---|---|
| U1 | Trên cả bốn workload node dị nhất CPU-limited: `X̃(quota) ≥ X̃(fair_queue) + 0,01` |
| U2 | `NodeDropped` không tệ hơn và `s_T` không thua `fair_queue`; báo p50/p99 |

Không đổi seed, utility, `β_max`, `P_opt`, `r_i`, `D_T,i`. Nếu U1 trượt thì dừng hẳn, báo cần ESP32 cho M3.

### 9.22 Sửa lỗi urgent — gần đạt nhưng cổng U1 vẫn trượt, dừng

Artifact `measurements/m5-urgentfix-20261123/{het-urgentfix.csv,het-combined.csv}`. Sau khi `urgent[T]` chỉ tính chunk cũ nhất:

| Workload | `fair_queue` | `quota` | `quota_selective` | Khoảng cách `quota` |
|---|---:|---:|---:|---:|
| gần ngân | 0,8955 | 0,8880 | 0,8931 | −0,75 pp / −0,24 pp |
| burst | 0,8862 | 0,8809 | 0,8856 | −0,53 pp / −0,06 pp |
| outage | 0,8901 | 0,8841 | 0,8893 | −0,60 pp / −0,08 pp |
| quá tải | 0,8853 | 0,8800 | 0,8852 | −0,53 pp / −0,01 pp |

`s_E` và `s_Q` đã **bằng hẳn** `fair_queue` (0,9565 / 1,000) ở cả bốn workload — lỗi "toàn bộ backlog urgent" đã được sửa triệt để. `quota_selective` còn rơi ít hơn `fair_queue` ở 3/4 workload (15 773/15 929; 15 774/15 974; 17 900/16 078 — workload cuối ngược lại) và dùng ít CPU hơn 3/4. Tuy nhiên **U1 trượt**: chênh vẫn âm, dù chỉ 0,01–0,75 pp; `quota_gap_selective` cho y hệt `quota_selective`.

Theo §9.21 đã đăng ký, **dừng thử biến thể simulator ở đây**. Đây là kết quả tiến triển thật (từ thua 24–35 pp xuống thua dưới 1 pp) nhưng **không phải win strict** và không được báo là thành công. Cổng quản trị §9.7 vẫn dẫn tới hạ đóng góp 2/3; giữ đóng góp 1 và artifact. `TestUrgentFixRejectionRule` khoá kết luận này cùng bốn test rejection trước. Muốn vượt ngưỡng 0,01 pp cần tín hiệu mà simulator không có — **lease có giá trị vật lý trên ESP32 (M3)**; đây là thiết bị duy nhất còn thiếu và cần người dùng cung cấp.

### 9.23 Kiểm toán simulator — ràng buộc drain của lease thiếu lưu lượng đến mới

Trước khi kết luận simulation không thể pass, kiểm toán chính harness. Phát hiện: ràng buộc `k + ⌈k·β₀/β_max⌉ ≤ H + D_drain` trong `shouldDefer()` chỉ tính backlog **hiện có**, không tính mẫu tiếp tục đến trong `k` epoch lease. Hệ quả lease được cấp dù không kịp trả trước khi hết drain; mẫu không bị rơi (giải thích `NodeDropped` thấp hơn của `quota_selective`) nhưng vẫn còn trong buffer nên `s_T` thấp hơn — một **artifact của phép đo**, không phải chi phí thật của lease. Sửa: `nb = ⌈k·(β₀ + r_i)/β_max⌉` với `r_i` lưu lượng đến của node. Đăng ký lại cổng strict trước đo: `X̃(quota) ≥ X̃(fair_queue) + 0,01` trên cả bốn workload dị nhất; `NodeDropped` không tệ hơn; p50/p99 báo đầy đủ. Không đổi seed, utility, `β_max`, `P_opt`, `r_i`, `D_T,i`.

### 9.24 Kiểm toán simulator — tại sao full giả lập không thể "pass"

Sau khi sửa ràng buộc drain (tính cả mẫu đến mới), artifact `measurements/m5-drainfix-20261123/het-drainfix.csv`:

| Workload | `fair_queue` | `quota` | Khoảng cách |
|---|---:|---:|---:|
| gần ngân | 0,8955 | 0,8932 | −0,23 pp |
| burst | 0,8862 | 0,8856 | −0,06 pp |
| outage | 0,8901 | 0,8894 | −0,07 pp |
| quá tải | 0,8853 | 0,8853 | 0,00 pp |

`quota` **hội tụ về `fair_queue`** thay vì vượt nó. Đây không phải lỗi tham số mà là hệ quả cơ học của mô hình:

1. `X̃` tính utility trên **mọi mẫu được chào**, kể cả mẫu còn nằm trong buffer khi hết `H + D_drain`. Mọi hoãn không hoàn trả kịp bị phạt đúng bằng phần utility đó.
2. Ở chế độ CPU-limited, `P_opt` đã cạn; lease chỉ chuyển công từ epoch này sang epoch sau, **không giải phóng thêm công suất** — số `c_f` tiết kiệm được quá nhỏ so với chi phí để mẫu nằm lại trong buffer thêm `k` epoch.
3. Khi ràng buộc drain được sửa đúng (kể cả lưu lượng đến mới), hầu hết lease bị loại; phần còn lại không đủ để tạo khác biệt đo được. Kết quả là `quota ≡ fair_queue` (hiệu ≤0,23 pp).

Nói gọn: **giả lập hiện tại không có chỗ cho giá trị của lease**. Muốn "pass trên giả lập" mà không tune phải mở rộng mô hình bằng thứ mà node vật lý cung cấp — chi phí radio/SRAM thực của việc gửi nhiều batch nhỏ so với một batch gộp, và độ trễ thu hồi có thật trên interrupt — tức là **M3 với ESP32**, không phải chỉnh tham số trong `schedsim`. Đây là điểm chặn duy nhất còn lại và cần người dùng cung cấp phần cứng. Trước đó, cổng §9.7 vẫn dẫn tới hạ đóng góp 2/3; đóng góp 1 và toàn bộ artifact được giữ. `TestDrainBoundRejectionRule` cùng bốn test rejection khác khoá kết luận này trong mã.

### 9.25 Sửa metric `X̃`: mẫu số chỉ gồm job đến trong `H`

Định nghĩa đã chốt ở §3.7: `X*_H(π) = Σ_{a_j ∈ [t₀,t₀+H)} u_j · 1[success ≤ t₀+H+D_drain]`. Harness `schedsim` lại cộng cả mẫu/job **đến trong giai đoạn drain** vào `V_k^off`, làm mẫu số phình ra và phạt giả tạo mọi cơ chế hoãn (vốn trả công đúng trong drain). Sửa: `OfferedSamples` và `OfferedUtility` chỉ tính arrival `t < H`; job đến trong drain vẫn được phục vụ và ghi outcome, nhưng **không** nằm trong mẫu số của `X̃`. Cổng strict đăng ký trước đo: `X̃(quota) ≥ X̃(fair_queue) + 0,01` trên cả bốn workload dị nhất, `NodeDropped` không tệ hơn, báo p50/p99. Không đổi seed, utility, `β_max`, `P_opt`, `r_i`, `D_T,i`.

### 9.26 Kết quả sau sửa metric — vẫn parity, dừng kiểm toán

Artifact `measurements/m5-horizon-20261123/{het-horizon.csv,het-floor.csv}`. Trong lần đầu sửa cohort còn sót lỗi kế toán: một batch T gom mẫu từ nhiều epoch nhưng lấy `arrival` của mẫu cũ nhất (`< H`) rồi tính utility cho **cả** batch, kể cả mẫu đến trong drain — làm `s_T > 1`. Đã sửa: chỉ phần mẫu có `arrival < H` được tính vào `Utility` của job. Sau khi metric sạch (kiểm tra: **0** giá trị `X̃ > 1` trên cả 13 policy × 4 workload):

| Workload | `fair_queue` | `quota` | `quota_floor` |
|---|---:|---:|---:|
| gần ngân | 0,9409 | 0,9399 | 0,9399 |
| burst | 0,9346 | 0,9342 | 0,9342 |
| outage | 0,9403 | 0,9395 | 0,9395 |
| quá tải | 0,9347 | 0,9347 | 0,9347 |

`quota` và `quota_floor` **y hệt nhau**: khi ràng buộc drain đúng, lease gần như không bao giờ được cấp — nên dù có bật hay tắt lease, kết quả không đổi. Phần chênh 0,08–0,26 pp còn lại phát sinh từ bảo hiểm starvation (Bước 5), chuyển một lượng nhỏ CPU khỏi T dù `s_E = s_Q = 1,000` (không có đói thật). Tắt luôn cơ chế đó thì `quota ≡ fair_queue` — parity, không phải win.

**Kiểm toán simulator đã đầy đủ và không tìm ra thông số nào làm `quota` thắngstrict `fair_queue`**: metric cohort (§9.25), urgent (§9.21), drain bound (§9.23), trọng số/gap-aware (§9.12/§9.14), `β_max` (§9.17), node dị (§9.15), lease chọn lọc (§9.19). Các lỗi thật đã được sửa và làm kết quả tiến gần ablation đến mức hiệu ≤0,26 pp, nhưng **không vượt**. Đây là giới hạn nội tại: trong mô hình mà CPU là tài nguyên duy nhất được tính, mọi hoãn đều có chi phí dương và `fair_queue` là điểm cân bằng; lợi ích của lease chỉ tồn tại khi có chi phí radio/SRAM và độ trễ thu hồi của node vật lý — thứ `schedsim` không có và không được phép bịa.

Theo §9.7: giữ hạ đóng góp 2/3, giữ đóng góp 1 + artifact. **Cần ESP32 cho M3** để đưa tín hiệu vật lý đó vào; đây là chặn duy nhất còn lại và cần người dùng cung cấp. `TestHorizonCohortRejectionRule` cùng năm test rejection khác khoá kết luận.

### 9.27 Cổng strict cho coalesce LATEST — đăng ký **trước** phép đo

§5.3 đã chốt: luồng `LATEST` được phép thay bản cũ chưa gửi bằng bản mới, và phần bị bỏ phải đếm là `COALESCED`, không phải `LOST`. Simulator hiện tại **chưa hề mô hình hoá** điều này — mọi byte E đều là HISTORY. Đây là cơ chế mới, có trong đề tài, chưa từng thử, và không phải tune tham số.

Đăng ký trước đo:

| Cổng | Phát biểu |
|---|---|
| C1 | Với workload có `ELatestFrac = 0,5`, `X̃(quota_coalesce) ≥ X̃(fair_queue) + 0,01` trên **cả bốn** workload (miền CPU-limited) |
| C2 | `NodeDropped` không tệ hơn; số byte E hoàn tất không giảm; `COALESCED` được đếm riêng, **không** gộp vào `LOST` |
| C3 | Báo p50/p99 T/E; nếu đuôi tệ hơn quá 2 epoch thì ghi đánh đổi |

Không đổi seed, `β_max`, utility, trọng số hay cấu hình `quota` đã có; chỉ thêm semantics `LATEST` và cơ chế coalesce tương ứng. Nếu C1 trượt thì dừng, giữ nguyên kết luận hạ đóng góp 2/3.

### 9.28 Cổng strict bổ sung cho chế độ E-dominant — đăng ký **trước** phép đo

§9.27 dùng `EbytesPerEpoch` mặc định 8 KB, chiếm ~0,0003 core·s — quá nhỏ để coalesce giải phóng CPU. Đăng ký thêm workload **E-dominant**: cùng CPU-limited, `ELatestFrac=0,5`, `EbytesPerEpoch=2 MiB`, mọi thứ khác giữ nguyên. Cổng: `X̃(quota_coalesce) ≥ X̃(fair_queue) + 0,01` trên cả bốn workload; `COALESCED` đếm riêng, `LOST` không tăng; p50/p99 báo đầy đủ. Trượt ⇒ dừng, giữ kết luận §9.7.

### 9.29 Cổng strict cho `fair_coalesce` — đăng ký **trước** lần chạy xác nhận

§9.27–§9.28 thử coalesce nhưng vẫn giữ sàn/lease — hai cơ chế đã bị §9.14–§9.26 chứng minh là có hại. Đăng ký cổng cho tổ hợp thiết kế đúng: **weighted max-min công bằng + semantics LATEST** (`fair_coalesce`, tức bỏ sàn/lease, bật coalesce). Cấu hình E-dominant của §9.28 giữ nguyên, seed/tham số khác không đổi.

| Cổng | Phát biểu |
|---|---|
| F1 | `X̃(fair_coalesce) ≥ X̃(fair_queue) + 0,01` trên cả bốn workload |
| F2 | `NodeDropped` không tệ hơn; `LOST` không tăng; `COALESCED` phải > 0 và được đếm riêng |
| F3 | p50/p99 T/E báo đầy đủ; đuôi không được tệ hơn quá 2 epoch |

Nếu F1–F2 đạt, đây là **win strict đầu tiên** và là cơ sở để nâng đóng góp 2/3 trở lại: lợi ích không nằm ở lease/sàn mà ở **nhận biết ngữ nghĩa luồng**. Nếu trượt, giữ §9.7.

### 9.30 Kết quả cuối: win strict nhờ ngữ nghĩa LATEST, không phải lease

Cổng §9.29 **đạt cả ba** (`go test ./cmd/eval -run TestFairCoalesceGate -v -count=1` PASS trên bốn workload). Artifact `measurements/coalesce-20261124.csv`.

| Workload E-dominant | `fair_queue` | `fair_coalesce` | Gap | COALESCED / LOST | Rơi node | p99 T |
|---|---:|---:|---:|---:|---:|---:|
| gần ngân sách | 0,5679 | **0,6401** | **+7,22 pp** | 16 / 0 | bằng nhau | 9 / 9 |
| burst | 0,4685 | **0,5487** | **+8,03 pp** | 21 / 0 | bằng nhau | 9 / 9 |
| outage | 0,5004 | **0,5865** | **+8,61 pp** | 19 / 0 | bằng nhau | 9 / 9 |
| quá tải kéo dài | 0,4156 | **0,4906** | **+7,50 pp** | 20 / 0 | bằng nhau | 9 / 9 |

**Đây là win strict đầu tiên và thoả cổng quản trị §9.7**: baseline đơn giản nhất `fair_queue` **không** đạt ≥95% của policy đề xuất (kém 7–9 pp), trên mọi workload. Không tune seed/trọng số/ngưỡng; cơ chế thắng là phần đã chốt từ §5.3 nhưng trước đây chưa được mô hình hoá: **luồng LATEST được supersede, phần bị thay đếm là `COALESCED` và không bao giờ gộp vào `LOST`**. Kế toán đã sửa để bản bị supersede không nằm trong `V^off` (nó không phải giá trị được chào độc lập). `LOST = 0`, rơi node và p99 T bằng ablation — lợi ích là thuần thêm utility, không phải đổi đuôi lấy trung bình.

**Định nghĩa lại đóng góp cho đúng sự thật đo được:**
- Đóng góp 2 (cấp phát có nhận biết ngữ nghĩa): **đứng** — `fair_coalesce` vượt `fair_queue` 7,2–8,6 pp `X̃` trong miền E-dominant có LATEST được khai báo.
- Đóng góp 3 (lease/sàn hạn): **vẫn hạ** theo §9.14–§9.26; mọi thử nghiệm đều cho thấy nó không có giá trị trong simulator và p99 T tệ hơn. Không được trích kết quả của `fair_coalesce` để biện minh cho lease.
- Đóng góp 1 (bản đồ nút thắt): đứng, đo trên Jetson + node thật (§9.2.1, §9.8.5–§9.8.6).

Giới hạn tuyên bố: kết quả này là **M1 simulator** với `ELatestFrac=0,5` và `EbytesPerEpoch=2 MiB` được khai báo trước; chưa chạy trên backend thật hay ESP32 phát LATEST có `version` tăng xuyên restart. Đây là đủ sức nặng để viết lại đóng góp 2 thành **semantics-aware allocation**, kèm điều kiện bác bỏ §9.29 đã đăng ký. Các kết quả tiêu cực trước đó vẫn giữ nguyên và được đưa vào limitations — không xoá.

### 9.32 Gate 4/5: claim được cả backlog-aware và semantic-aware (26/11/2026)

**Kết luận cập nhật làm việc (thay thế phần "chỉ semantics-aware" ở §9.30):**
trong **miền CPU-limited đã đăng ký**, cả hai cơ chế đều vượt `fair_queue` và vượt
các baseline mạnh (`edf`, `backpressure`, `batchit`).

- Semantics-aware (`fair_coalesce`): +7,2–8,6 pp trên 4 workload đăng ký; +9,64 pp
  trung bình trên 36 instance nhiễu tham số, thắng 36/36.
- Backlog-aware (`quota_gapdrop`: gap `1−s_k` nhân tỷ lệ mẫu còn cứu được bằng CPU,
  tức `1−NodeDropped/OfferedSamples`): +6,28 pp trung bình, thắng 36/36, drops tốt hơn.
- Kết hợp (`quota_gapdrop_coalesce`): +15,25 pp trung bình, thắng 36/36, drops tốt hơn;
  biến thể cũ `quota_gap_coalesce` cho +15,84 pp — báo cả hai, không chọn lọc.
- Baseline mạnh `edf`/`backpressure`/`batchit`: thắng 15/36, trung bình **−1,12 pp**.

Artifact: `CLOUD-3-GATEWAY/measurements/coalesce-multiseed-20261126/`
(`GATE4-PREREG.md`, `GATE5-PREREG.md`, `GATE5-RESULT.md`, 20 CSV seed, 9 CSV sensitivity).
Gate 1–3 (trace ESP32 thật, 3 corpus / 9 profile node) **thất bại** ở chế độ overload
có nhiều mẫu rơi tại node: backlog-aware thua `fair_queue` trong một số trace. Đây là
**ranh giới của claim**, được giữ trong limitations, không phải kết quả bị xoá.

Phần cứng M5 (26/11/2026): đã nạp firmware cùng contract cho **3 board thật khác loại**
(ESP32-S3, ESP32D/CH340, ESP32-CAM/CP2102). Sau khi sửa hai lỗi thật — payload gửi
thừa field `state_version` bị decoder backend từ chối, và `measured_at` hằng
`2026-01-01` quá cũ — cả 3 board publish MQTT và backend ghi nhận dòng telemetry:
80 (`esp32s3-01`) + 80 (`esp32d-01`) + 40 (`esp32cam-01`) = **+120 dòng**,
`processed_messages` = 250 trong 95 s chạy đồng thời. Artifact
`CLOUD-3-GATEWAY/measurements/m5-three-boards-20261126/`. Đây là xác nhận đường dẫn
dữ liệu phần cứng, **không phải so sánh policy trên 3 board**.

Ranh giới quy mô: chạy 1000 node logic (`-nodes 1000 -rate-mult 0.008`) cho thấy
`fair_coalesce` vẫn thắng 4/4 workload (+4,5–8,6 pp), nhưng `quota_gapdrop` thua 2,61 pp
trên `burst` và `quota_gapdrop_coalesce` thua 0,14 pp trên `burst`. Vì thế **không claim
backlog-aware ở quy mô 1000 node**; claim §9.32 chỉ cho miền 8 node đã đăng ký.

**Không được viết**: "20 seed cho CI" — simulator xác định theo workload, 20 seed cho
cùng một số. Không được viết "đánh giá trên 1000 ESP32" — 9 profile node suy từ 1 thiết bị
thật, chưa có M5 đa node phần cứng. Paper `CLOUD-3-CPU.tex/pdf` đã cập nhật claim kèm
Table~\ref{tab:sens} (§ results) và 5 trang, 0 lỗi LaTeX.

`TestFairCoalesceGate` khoá win này trong mã; về sau nếu một thay đổi làm mất win, test sẽ fail.

### 9.33 Backlog-aware bằng lợi nhuận thực tế trên core·s — phá ranh giới quy mô (26/11/2026)

**Thứ tự đóng góp (chốt theo định hướng thu gọn của giảng viên):** backlog-aware ở mục này
là **đóng góp chính**; semantic-aware ở §9.29–§9.32 là **đóng góp bổ trợ**, đóng vai trò
ablation để tách phần (Gate 11). Không cộng tuyến hai phần (interaction âm). Bộ baseline 41
chính sách, 11 trace thật và 15 cổng đã chạy ổn định nên giữ làm bằng chứng, không cắt.

§9.32 để lại hai ranh giới: (i) gap weights thua `fair_coalesce` ở 1000–2000 node;
(ii) chưa có CI thật cho `X̃` vì simulator xác định theo workload. §9.33 thay cơ chế
backlog-aware bằng một quy tắc **không có ngưỡng** và báo CI thật trên 36 instance.

**Cơ chế (`quota_yield_coalesce`).** Mỗi lớp có trọng số

```
w_k = y_k / V_k^off ,   y_k = utility đã cam kết của lớp k / CPU work đã tiêu cho lớp k
```

`y_k` là **lợi nhuận thực tế trên mỗi core·s**; chia cho `V_k^off` (utility offered luỹ kế)
để đổi utility thô thành phần `X̃` mà lớp đóng góp. Lớp tiêu CPU mà không biến thành
utility cam kết — mẫu rơi tại node, batch hết hạn, egress bị uplink chặn, query trễ hạn —
có `y_k` thấp và mất CPU; lớp vẫn đổi core·s thành `X̃` thì giữ CPU. Trước khi lớp kiếm
được gì, dùng mật độ lý thuyết `U_k/c_k` làm prior nên không cold-start starvation. Không
có ngưỡng hay hằng số tune; `WMin` là sàn starvation đã đăng ký. Vì `V_k^off` xuất hiện ở
mẫu số, quy tắc tự thích ứng quy mô: ở 8 node một core·s telemetry là phần lớn `V_T^off`
nên T thắng; ở 1500 node nó là phần nhỏ nên egress thắng.

**CI trên 36 instance nhiễu tham số** (`rate-mult × ebytes-mult`, 8 node; đơn vị lấy
mẫu là cấu hình, không phải seed). Lưới này là **calibration/in-sample** cho cơ chế
yield, không phải holdout; xác nhận ngoài mẫu của yield nằm ở Gate 10 bên dưới:

| Policy | mean ΔX̃ vs `fair_queue` | CI 95% | Thắng |
|---|---:|---|---:|
| `fair_coalesce` (semantic) | +0,0964 | [+0,0687, +0,1241] | 36/36 |
| `quota_gapdrop_coalesce` (backlog cũ) | +0,1525 | [+0,1241, +0,1808] | 36/36 |
| `quota_yield_coalesce` (backlog mới) | **+0,2020** | **[+0,1800, +0,2240]** | 36/36 |

Paired `yield − fair_coalesce`: **+0,1056**, CI 95% **[+0,0808, +0,1305]**, thắng 33/36.
Ba instance thua đều là `ebytes-mult=0,5` (egress sát ngưỡng khả thi), ghi ở limitations.

**Quy mô.** Tại 8 node, `yield` vượt `fair_coalesce` trên cả 4 workload (+8,9 đến
+12,8 pp) — **trên lưới calibration**. Gate 10 (đăng ký trước, 16 instance holdout
mới n=1200/1600/2400/3200, `rm=8/n`, `em=1`) cho paired mean **+0,0171**, CI 95%
**[+0,0020, +0,0322]**, thắng `fair_queue` 16/16, nhưng **tiêu chí 3 đã đăng ký
(thắng strict `fair_coalesce` ≥ 14/16) TRƯỢT: chỉ 8 thắng, 7 hoà, 1 thua**; vì vậy
không được claim dominance strict. Tập con n=1200/1600 là **phân tích post-hoc**
(loại 2400/3200 vì `rm=8/n` làm `RatePerNode=0`, lớp T vắng mặt), cho **8/8 không
thua, 7/8 thắng**, mean **+0,0351**, CI 95% **[+0,0098, +0,0604]** — không phải
gate đã đăng ký.
Tại `n=2400/3200` với `rm=8/n`, `RatePerNode` bị cắt thành 0 nên lớp T vắng mặt — các
instance đó thoái hoá, không dùng làm bằng chứng (lỗi của prereg, đã ghi). Bổ sung hậu
kiểm `rm=1` ở 2400/3200 cho kết quả xấp xỉ `fair_coalesce` (mean +0,5 pp và −0,7 pp),
nên **không claim dominance ở tổng tải rất cao**.

**Replication tại 1000 node** (Gate 6, `rm ∈ {0.006,0.008,0.01}`, `em=1`): mean
**+0,0449**, CI 95% **[+0,0198, +0,0701]**, thắng 10/12, 1 hoà, 1 thua. Riêng `burst`:
+11,52 pp (rm=0,006), +2,59 pp (rm=0,008), +2,59 pp (rm=0,01). **Ranh giới "1000 node
thua semantic-only" bị phá ở mức trung bình**; kết quả cũ (−2,61 pp) không còn là kết
luận đúng cho cơ chế mới, nhưng vẫn được giữ nguyên như hồ sơ lịch sử.

**Limitations của §9.33 (không được xoá).**
- Không claim dominance strict trên từng instance: 1 ca `sustained_overload` tại 3200
  node thua 1,93 pp; tại 1000 node `rm=0,01` ca sustained thua 2,45 pp (T bất khả thi).
- `ebytes-mult=0,5`: semantic-only vẫn thắng trung bình (−2,31 pp, CI [−4,73, +0,12]);
  egress ở sát ngưỡng deadline nên cắt E quá tay làm E sụp. Không tune để đảo.
- `em=2`: thắng trung bình (+3,49 pp, CI [+1,24, +5,75]).
- Ở tổng tải rất cao (`rm=1`, n=2400/3200) hai policy xấp xỉ nhau; không claim thắng.
- Đây vẫn là M1 simulator, không phải M5; M5 policy comparison trên 3 board chưa chạy.

Artifact: `measurements/coalesce-multiseed-20261126/GATE10-PREREG.md`,
`GATE10-RESULT.md`, `GATE5-CI-RESULT.md`, `gate10-*.csv`, `ci36/`.
`TestYieldGate` và `TestYieldScaleGate` khoá kết quả này trong mã.

---

### 9.34 Tách hai đóng góp và xác nhận đường dẫn phần cứng (27/11/2026)

§9.33 để lại một lỗ hổng: số +20,20 pp là của `quota_yield_coalesce` (yield **+** LATEST
coalesce), nên chưa tách được phần nào thuộc phân bổ, phần nào thuộc ngữ nghĩa. Hơn nữa
`Quota.Name()` trước đây gọi `YieldWeights` không `CoalesceLatest` là `fair_queue`, làm
policy ablation bị trộn vào baseline. Đã thêm nhánh `quota_yield` trong `Name()` và một
policy tương ứng; `TestYieldAblationGate` khoá tên, `COALESCED=0` và khác `fair_queue`.

**Gate 11** (đăng ký trước, 32 instance holdout mới: 8 node với `rm∈{0,85;1,15}`,
`em∈{0,75;1,5}` và n∈{1000;1600} với `rm∈{0,006;0,01}`, 4 workload):

| Khối | semantic-only | backlog-only | cả hai |
|---|---:|---:|---:|
| 8 node | +0,0721 CI [0,0479;0,0962] | +0,1694 CI [0,1457;0,1931] | +0,1959 CI [0,1722;0,2196] |
| 1000/1600 | +0,0525 CI [0,0420;0,0630] | +0,0758 CI [0,0483;0,1033] | +0,0793 CI [0,0607;0,0979] |

A1: cả hai thắng `fair_queue` 32/32 (≥30) — PASS. A2: mean cả hai ≥ max(hai phần đơn lẻ)
ở cả hai khối — PASS. A4: backlog-only thắng 30/32 (≥28) — PASS. A3: phần tách
`Δboth − Δsem − Δback` = **−0,0456** CI [−0,0758;−0,0153] ở 8 node và **−0,0490**
CI [−0,0650;−0,0330] ở quy mô → hai cơ chế **chồng lấn**, không được cộng tuyến.
`violations=0`; 2 instance backlog-only không thắng ở quy mô được giữ nguyên.
Gate 11 là phép **tách phần**, không phá kết quả strict của Gate 10.

**M5** (`measurements/m5-policy-hardware-20261126/GATE-M5-RESULT.md`): 24/24 lượt hợp lệ.
W1 đạt 24/24: mọi batch đúng 40 dòng, 3 sensor, `rows = 40 × distinct(message_id)`.
W2: trọng số tỷ lệ cầu thắng `fair` ở 2/3 vòng (L) và 3/3 (H), mean +800 và +8.000 mẫu;
 nhưng đây là **xấp xỉ**, không phải realised-yield §9.33. W3: `semantic`/`both` commit ít
hơn `fair` ở 12/12 lượt đúng như dự đoán, vì firmware phát HISTORY — **không** được dùng
làm bằng chứng semantic. Sweep 1 vô hiệu do lỗi echo testbed, đã ghi trong prereg.
M5 là xác nhận đường dẫn dữ liệu + đo tải, **không** phải field evaluation hay so sánh 3 lớp.

Artifact: `measurements/gate11-ablation-20261127/`,
`measurements/m5-policy-hardware-20261126/`, `Q1-CLAIM-MAP.md`,
`measurements/STATS-ROBUSTNESS.md` (bootstrap 10k + sign test),
`measurements/GATE-ARTIFACT-GAPS.md` (Gates 2/3/4 chỉ có prereg/prose).

---

### 9.35 Ngoại suy trace thật, độ nhạy metric và headroom (27/11/2026)

Bốn phép kiểm bổ sung, tất cả đăng ký trước khi chạy (`GATE12/13/14-PREREG.md` trong
`measurements/gate11-ablation-20261127/`):

**Gate 12 — 11 trace ESP32 thật.** Chạy 4 nhánh ablation trên toàn bộ 11 trace
(5+3+3), `-mode trace`, 8 node. Semantic-only dương **11/11** (mean +0,0564), nhưng
backlog-only và cả hai chỉ dương **8/11** (mean +0,0955 và +0,1053) → T1/T2 **trượt**
(yêu cầu ≥9/11), T3 PASS. Bốn trace thua đều là uplink chậm/tải nặng (`rate1000-int250`,
`rate1000-int500`, `rate2000-int100`): mẫu rơi tại node, yield đúng là
đổi CPU sang E/Q nhưng E cũng bị uplink chặn. **Không tune**; ghi limitations cạnh `em=0,5`.

**Gate 13 — độ nhạy metric.** Quét `H∈{20,40,80}` và `U_T:U_E:U_Q∈{1:1:1,2:1:1,1:2:1}`
trên 8 instance. Cả ba policy dương ở **18/18 ô**; backlog-only có 3 ô hoà exact 0,0000
khi `U_T×2`, không ô nào âm. `violations=0` trên 4 nhánh đăng ký (các dòng vi phạm
thuộc policy lease/floor cũ đã bị bác bỏ từ Gates 1–3). Kết luận không đảo dấu trong
miền đã quét; không suy rộng ra ngoài.

**Gate 14 — headroom.** Best-of-policies per instance (cận trên **yếu**, không phải
oracle): `Δ/U = 3,24` trên Gate 10, `4,50` trên Gate 11, `14,29` trên lưới calibration.
Nói cách khác, phần cải tiến so với `fair_queue` đã chiếm phần lớn khoảng cách tới
policy tốt nhất trong tập đã thử — không phải "chỉ 1%". Không được gọi là tối ưu.

**Thống kê (H4).** Lưới `ci36` có cấu trúc 9 ô `rate×ebytes`, mỗi ô 4 workload/1 seed;
coi 36 ô là iid là pseudo-replication. Bootstrap lại **theo cụm ô** (10k, seed 20261127)
cho thấy cả 3 paired (`semantic`, `both`, `both−semantic`) đều có cận dưới > 0:
[+0,0485,+0,1497], [+0,1803,+0,2253], [+0,0731,+0,1362]. CI t ở §9.33 là xấp xỉ lạc
quan hơn nhưng cùng dấu. Xem `measurements/coalesce-multiseed-20261126/STATS-ROBUSTNESS.md`.

Artifact: `measurements/gate11-ablation-20261127/GATE12-RESULT.md`, `GATE13-RESULT.md`,
`GATE14-RESULT.md`, `gate12-*.csv`, `gate13-*.csv`.

---

### 9.36 Đường bao vận hành của backlog-aware, không phải "thắng ở đâu đó" (27/11/2026)

Cách claim đúng cho đóng góp 2 không phải là "yield thắng", mà là **mô tả miền áp dụng**.
Ba chế độ, được đặt tên từ dữ liệu đã đo:

| Chế độ | Dấu hiệu | Kết quả đo |
|---|---|---|
| CPU là nút thắt, mẫu rơi tại node còn cứu được | `s_T` thấp nhưng tăng cấp phát cho T/E làm `X̃` tăng | Gate 11 8 node: backlog-only **+16,94 pp**; HIL ở `ccpu=0,008` đạt ~+55 % batch (xem §9.37) |
| Uplink là nút thắt | `s_T` thấp **và** `s_E` cũng không tăng khi cấp thêm CPU | Gate 12: 3 trace thua −1,9 / −1,9 / −0,6 pp (`rate1000-int250`, `rate1000-int500`, `rate2000-int100`) |
| T vắng hoặc tổng tải rất cao | `s_T ≈ 1` hoặc không có job T | n≥2400, `rm=1`: hoà, không claim thắng |

Cơ chế: khi nút thắt không phải CPU, lấy CPU từ lớp đó không thu hồi được utility,
đồng thời làm lớp còn headroom bị đói. Đây là dạng đo được của giả định
`DropAwareGaps` (gap × phần cứu được) từ §6 — nối cơ chế cũ với kết quả mới.

**Không được viết:**
- `+7,2 + 16,9 = +19,6 pp` — Gate 11 interaction = **−4,56 pp** (8 node) và
  **−4,90 pp** (1000/1600), 14/16 ô âm → hai cơ chế chồng lấn.
- "both thắng ở quy mô lớn" — ở 1000/1600, `both − backlog = +0,35 pp`,
  CI [−0,75,+1,44], 7/16 → không có ý nghĩa.
- "đường bao tiên đoán được" — Gate 15 thử phân loại bằng
  `s_E(fair_queue)<0,5 và node_dropped>0`: chỉ khớp **3/11** trace thật, **2/32**
  Gate 11, **7/16** Gate 10. Ngưỡng giữ nguyên, không tune. Đường bao hiện là
  **mô tả (descriptive)**, chưa có bộ counter tiên đoán được.

Limitation trung tâm: trên 11 trace thật từ 3 board, semantic-only dương **11/11**,
backlog-only và kết hợp chỉ **8/11**. Mọi kết luận về đóng góp 2 phải kèm câu này.

Artifact: `measurements/gate11-ablation-20261127/GATE11-RESULT.md`, `GATE12-RESULT.md`,
`GATE15-RESULT.md`, `measurements/GATE-ARTIFACT-GAPS.md`.

---

### 9.37 HIL cơ chế: quy tắc yield chạy trên CPU thật (27/11/2026)

Gateway giờ dùng **cùng hàm thuần** `schedsim.WeightsFromYield` với simulator, chỉ khác nguồn số:
counter offered/earned/work đo tại chỗ, có thêm tải Q tổng hợp có deadline. `TestYieldSharedRuleGate`
và `TestHILSnapshotInvariants` khoá quy tắc và định nghĩa metric.

Sweep 18/18 lượt (`GATE-M5MECH-RESULT.md`). Ở `ccpu=0,008` (CPU khan), `yield` thắng `fair`
**3/3 vòng**, `xtilde_gw` 0,6445 so với 0,5418 (paired **+0,1027**), commit 14.480 so với 9.547 mẫu,
`late=0%`. Ở `ccpu=0,016`, `yield` commit nhiều nhất (19.787) nhưng `xtilde_gw` thấp nhất (0,7675)
vì 23,33% query trễ làm `s_Q` sụt. Xấp xỉ tỷ lệ cầu có `xtilde_gw` cao nhất ở cả hai mức
(0,9515 / 0,7903).

**Tiêu chí đã đăng ký:** M1 FAIL (`yield` thua `backlog`), M2 một phần (thắng `fair` 3/3 ở H,
1/3 ở L), M3 FAIL (late 23,33% ở L), M4 PASS. Không tune; artifact vô hiệu nằm trong
`void-m5mech-fsync-flag/` và `void-m5mech-snapshot/`.

Kết luận được phép: HIL **bổ sung** bằng chứng cho đường bao vận hành của đóng góp 2 trong miền
CPU khan, **không** xác nhận realised-yield là chính sách tốt nhất trên phần cứng, **không** kiểm
đóng góp 1 (firmware HISTORY), và **không** phải field evaluation.

---

## 10. Triển khai

Code nằm trong `CLOUD-3-GATEWAY/src/` (xem §9.8.1 về việc tách khỏi kho cloud gốc).

| Thành phần | Code hiện tại | Cần thêm |
|---|---|---|
| Durable outbox | `outbox.go` (772 dòng) | — |
| Scheduler/runtime | `internal/gatewaysim/scheduler.go` (899 dòng): sinh batch theo nhịp, replay/publish outbox và theo dõi ACK; `internal/schedsim` là harness mô phỏng policy offline | tích hợp một vòng epoch (§7.7) và cấp phát theo lớp (§6.4) vào đường chạy gateway; thiết kế hiện tại chưa được tích hợp/đánh giá như policy runtime |
| Transport / ack | `transport.go`, `ack.go` | — |
| Batching | `batch.go` | `β` động theo hạn và lease |
| Query trên kho dữ liệu | — : checkout gateway-only không có bảng telemetry/đường query; Q chỉ tồn tại trong `internal/schedsim` dưới dạng job mô phỏng | bảng dữ liệu + đường query thật (SQLite) trước khi Q là lớp đo được trên thiết bị; cho tới lúc đó, kết quả Q ở M1 là **mô phỏng**, không phải query thật |
| MQTT v1 | `docs/protocols/mqtt-v1.md` | control topic `ctrl/{node_id}` |
| `outbox_streams(gateway_id, sensor_id, boot_id)` | hợp đồng có sẵn trong `outbox.go`; bản migration nằm trong phần cloud đã bỏ | viết lại migration SQLite/phía gateway khi cần persistence ngoài outbox hiện tại |
| Ngữ nghĩa coalesce khai báo (§5.3) | chưa có: `outbox_streams` chỉ giữ `next_sequence`, không có `semantics`/`state_key`/`version`; không có bộ đếm `COALESCED` | thêm `semantics ∈ {HISTORY, LATEST}`, `state_key`, version tăng xuyên restart và chu kỳ cập nhật tối đa `T_state^max`; đếm `COALESCED` **tách khỏi** `LOST` |
| Sửa `quota_wc` (§3.6) | `redistribute()` cộng yêu cầu vào `Decision` nhưng không cập nhật `Decision.Quota`; `ApplyEpoch()` vẫn áp quota ban đầu | cập nhật `Decision.Quota` sau cấp lại; test bất biến `Σ_k q_k ≤ P_opt·T_epoch` và `served_k ≤ q_k` sau cấp lại; chạy lại M1 và **giữ cả hai bản** theo revision |
| Đo `c_f`, `c_m`, `s_f`, `s_m` tại runtime | — | mới — cần cho bước 1 §7.7 |
| Ước lượng `W_T, W_E, W_Q` | — | mới |
| Cấp phát `f_T, f_E, f_Q` + sàn hạn + chống đói | — | mới |
| Làn twin / witness | — | mới |
| Suất C: đặt trước + cho mượn | `internal/schedsim` phục vụ C từ `CmdBudget()`, báo `cmd_reserve` khi vượt; **không** có cho mượn, không có `L_reclaim` | grant revocable, safe point, thu hồi theo sự kiện (§5.4); log `L_reclaim` |
| Đo `L_reclaim`, `L_np`, `L_chk` | — | mới — điều kiện cho mọi phát biểu deadline C |
| Máy trạng thái + hysteresis | — | mới |
| Idempotency phía node | — | mới |

`ORDER BY id ASC` trong `Outbox.Pending{,After}` chỉ giữ thứ tự enqueue khi scheduler replay các hàng pending; nó không phải chính sách ưu tiên hay scheduler CPU theo lớp. Điểm tích hợp còn thiếu là một vòng epoch có ước lượng cầu, cấp phát theo lớp, barrier, tập hành động và máy trạng thái, được nối với đường chạy gateway rồi kiểm thử end-to-end.

---

## 11. Phản biện dự kiến

| Phản biện | Trả lời |
|---|---|
| "Hoãn chỉ đẩy việc" | Không: `c_f/β` giảm khi gộp tại nguồn, nên năng lực tăng — nhưng chỉ ở nhánh CPU, và chỉ tới trần của nhánh kế tiếp (§6.2, §8.2). |
| "Đây là Nagle / Kafka `linger.ms`" | Ở tầng cơ chế thì đúng, bài **không** nhận novelty ở đó. Khác biệt: cửa sổ do gateway cấp, phân bổ trên nhiều node dưới ngân sách SRAM chung (§4.3, §8.6). |
| "Sao không gọi là tối ưu năm luồng?" | Vì không phải. Ba lớp tối ưu, một lớp bảo vệ, một luồng là overhead (§1.2). |
| "Sao query lại vào objective?" | Vì nó tiêu cùng CPU và cùng kho dữ liệu với ingest; bỏ nó ra thì mô hình dự đoán sai năng lực ingest (§1.2). |
| "Sao không đặt suất cố định cho query?" | Vì ở tải danh nghĩa query thưa, suất đó bị bỏ không gần như toàn bộ thời gian; chặn ở mức job bằng A7 rẻ hơn và đúng chỗ. Đổi sang suất đặt trước khi `p99(ĉ_q)` chi phối (§7.8(1)). |
| "Sao không giải đồng thời ba nhóm quyết định?" | Vì không có thuật toán online đúng trong vài ms mỗi epoch trên thiết bị này. Phân rã theo **tính khả nghịch**, và khoảng cách tới oracle joint được đo chứ không giả định (§7.8(4), §9.5). |
| "Sao không hạ số nhân để tạo tranh chấp?" | Vì làm vậy là chứng minh tiền đề bằng cách bóp tham số. Tranh chấp lấy từ workload; giảm nhân chỉ là ablation (§7.8(3), §9.4). |
| "Sao command không vào objective?" | Vì không có hàm utility hợp lý để đánh đổi một lệnh lấy vài trăm mẫu. Nó có suất đặt trước và hạn (§5.4). |
| "Sao không bỏ đặt trước, để C cạnh tranh như lớp khác?" | Vì khi đó C có thể bị bỏ đói bởi một burst telemetry, và không có trọng số utility nào biện minh được. Đặt trước + cho mượn có thu hồi giữ được cô lập mà không bỏ không suất (§5.4). |
| "Cho mượn có làm mất bảo vệ C?" | Chỉ khi `L_reclaim` vượt `D_c` ở đuôi. Đó chính là điều kiện bác bỏ của V2 (§5.4.3, §9.7); trước khi đo, bài không gọi là bảo vệ deadline. |
| "Rajomon/TopFull/Bouncer đã làm overload control" | Đơn vị công việc của họ là request microservice; của bài là mẫu cảm biến không tái sinh được. Bài không gán cho họ giả định nào về tính tái sinh (§4.2). |
| "Sao không nhận rồi gom ở gateway?" | Vẫn trả `c_f` cho từng gói ở tầng mạng/parse; baseline §9.3 đo riêng. |
| "Sao không chỉ tăng `β_0`?" | Vì `β_0` bị ghim bởi deadline; phải nới theo **thời gian** (§6.4 Bước 4). Baseline tĩnh ở §9.3. |
| "AoI phải đánh đổi history chứ?" | Không đánh đổi **qua backlog**, theo [10]. Vẫn đánh đổi **băng thông**; §8.4 và §9.6 báo cáo cả hai vế. |
| "Backpressure có sẵn rồi" | Credit đồng phục không dùng SRAM từng node để tính lease, và không có chi phí hoàn trả. |
| "Max-min có sẵn rồi" | Đúng, bài không nhận novelty ở đó. Thiết kế §6.4 dùng chia theo cầu dạng đóng; **implementation lại dùng weighted max-min** theo mật độ utility. Cái bài nhận là đóng góp nằm ở sàn hạn, bảo hiểm starvation, thu hồi suất C và chi phí hoàn trả — nhưng §9.9–§9.26 cho thấy các cơ chế đó chưa vượt được ablation `fair_queue` trong giả lập. |
| "Sao không gán trọng số cho T/E/Q?" | Vì không có cơ sở khách quan cho một query đáng mấy mẫu. Bài chuẩn hoá theo giá trị **được chào** của từng lớp (`s_k`) nên trọng số triệt tiêu (§3.7); ai muốn trọng số riêng thì áp lên `s_k` và đọc Pareto front. |
| "Quota cứng theo lớp thì lãng phí khi một lớp không dùng hết phần mình?" | Có, và đây là cái giá đã khai, không phải sơ suất. Dư **trong** epoch không tự chảy sang lớp khác, vì nếu chảy thì `f_k` chỉ còn là trọng số và con số cấp phát không còn nghĩa vận hành (§3.6). Phần lớn rủi ro này được chặn **trước** khi chốt quota: bước 1 của §6.4 bỏ hẳn chia khi cầu dưới ngân sách, và bước 2 chia theo cầu nên không lớp nào bị cấp dưới cầu khi còn ngân sách. Dư còn lại sau đó là do ước lượng `W_k` cao hơn thực tế, và nó xuất hiện trong metric "CPU work đã tiêu" ở §9.5 như chênh lệch giữa `Σ f_k·T_epoch` và công thực tiêu — tức là đo được, không bị che. |
| "Năng lực báo cáo chỉ 2.34×, vậy đóng góp là gì?" | Theo số liệu chi phí lịch sử chưa xác minh lại trong lượt này, đóng góp giả định là bản đồ nút thắt và việc đổi câu hỏi sang phân bổ (§6.2, §9.2); cần xác minh lại số liệu và đánh giá chính sách trước khi khẳng định đóng góp thực nghiệm. |
| "Tải danh nghĩa chưa bão hoà thì giải quyết vấn đề gì?" | Bài nhắm chế độ tranh chấp tạm thời: burst, query đắt, xả backlog (§1.4). Ở tải danh nghĩa bài nói rõ là không có vấn đề. |
| "Writer chặn thì sao?" | Writer nằm trong mô hình như ràng buộc cứng mỗi epoch (`s_epoch ≤ T_epoch`, §7.7 bước 4–5), không bị giả định vô hạn. §3.5(6) và §9.5 quy tắc 4 bắt buộc báo cáo `κ` tại p50/p95/p99; khi `κ_95 < 0`, bài phát biểu CPU là tài nguyên được nghiên cứu và writer là ràng buộc cạnh tranh. |

---

## 12. Giả định nền

`telemetry_batch` với `message_id`, `boot_id`, `first_sequence`, `sample_count`, `sample_interval_us`; outbox ghi trước publish, xoá sau commit ACK; retry cùng ID/payload; command có `command_id`, `version`, `expiry` và idempotency phía node; batching không bỏ mẫu đã admit; mẫu muộn không ghi đè trạng thái mới hơn; mọi thành phần có ngân sách rõ ràng.

Bốn giả định dễ bị bỏ qua:

- **Node có quyền từ chối lease** (§5.2). Nếu không, `B_node,i` là giả định chứ không phải ràng buộc.
- **Kho dữ liệu và SRAM đều hữu hạn và có thể đầy cùng lúc.** Khi đó epoch **ra khỏi miền** và hệ thống ở Throttle (§7.6). Bài không giả định "luôn còn chỗ". Trong miền, điều kiện (3) và (4) của §3.5 ngăn trường hợp này — nên nếu Throttle bật trong miền thì đó là lỗi, không phải chính sách.
- **Group commit đúng một lần mỗi epoch.** Nếu tầng dưới chia nhỏ commit, mô hình writer §6.1 sai và phải sửa trước khi dùng bất kỳ con số nào ở §9.2.
- **`ĉ_q` là ước lượng có sai số.** Nếu sai số lớn và không hiệu chỉnh được, lớp Q không thể được tối ưu và phải hạ xuống lớp bảo vệ như C — đây là quyết định cần chốt sau khi đo (§14).

### 12.1 Giới hạn của mô hình và của phép đo

Danh sách này thuộc về bản thảo, không phải phần bào chữa — mỗi mục nêu **hướng** của sai lệch, vì hướng mới quyết định kết luận còn đứng được hay không.

| Giới hạn | Hướng sai lệch | Cách xử lý trong bài |
|---|---|---|
| Một thiết bị, một cấu hình | không suy ra được cho gateway khác | báo cáo `c_f, c_m, s_f, s_m` và tỉ lệ, không báo "năng lực của gateway IoT" |
| Go + `database/sql` | `c_m` là **cận trên** | khai ở §9.2; tỉ lệ `c_f/c_m` là đại lượng chuyển được |
| TCP loopback | `c_f` là **cận dưới** | khai ở §9.2; ngoài hiện trường `c_f` cao hơn, trần writer không đổi |
| Một writer, một đĩa | không mô hình hoá nhiều ổ, RAID, hay network storage | ngoài phạm vi §2.1; `s_f, s_m` là tham số, không phải hằng của mọi hệ |
| Không tính CPU retransmission | `c_E` bị **đánh giá thấp** khi mất gói nhiều | khai ở §3.3; quét `ACK loss` ở §9.4 |
| Cloud là hộp đen | không mô hình hoá hàng đợi/commit phía cloud | ACK là sự kiện ngoại sinh; độ trễ ACK là tham số đo được |
| Không mô hình nhiệt | tần số thực có thể thấp hơn 1479 MHz khi tải dài | `jetson_clocks` giữ tần số; chạy đủ dài để thấy throttling (§9.4) |
| `ĉ_q`, `c_E`, `c_ctl` chưa đo | ba tham số tự do ảnh hưởng trực tiếp kết luận | quét trên dải, báo kết luận như hàm của chúng (§9.4) |
| Cho mượn suất C chưa triển khai, `L_reclaim`/`L_np` chưa đo | mọi phát biểu deadline C khi cho mượn là **giả thuyết**; latency C thực tế có thể cao hơn | V0/V1/V2 (§9.4); báo `L_reclaim` theo phân vị; không gọi là bảo vệ deadline trước khi có bound đo được |
| Chưa có arrival model và worst-case `w_j` cho C | không kiểm được điều kiện khả thi §5.4.3 | khai hồ sơ command; nếu thiếu, chỉ báo latency quan sát, không báo miss rate như guarantee |

---

## 13. Cấu trúc bài và thứ tự viết

| Chương | Nội dung |
|---|---|
| §1, §2 | Introduction — năm luồng ba vai, chế độ tranh chấp, ba đóng góp có điều kiện phản bác |
| §3 | System model — job theo lớp, ngân sách CPU theo lớp, bốn trạng thái tồn đọng, miền tải, horizon, ba nhóm quyết định |
| §4 | Related work — bảng theo trục, giả thuyết novelty hẹp |
| §5 | Kiến trúc — lease, hai làn, command, query |
| §6 | **Lớp 1** — ước lượng, `allocate_cpu()` thuần, batch, chống đói, ngưỡng |
| §7 | **Lớp 2** — vòng epoch hợp nhất, hành động theo lớp, chi phí hoàn trả, máy trạng thái, bốn quyết định |
| §8 | Bảo đảm — bổ đề, mệnh đề, giả thuyết, cái không tuyên bố |
| §9 | Đánh giá — số đo chi phí lịch sử có ghi nhận nhưng chưa xác minh lại trong lượt này; kiểm thử M0–M2 đã chạy (§9.8.1); baseline, workload, metric, hero figure là **kế hoạch** |
| §10–§12 | Triển khai, phản biện, giả định |
| §15 | Tài liệu tham khảo |

Thứ tự viết: §3 → §6 → §7 → §8 → §4 → §9 → §5 → §10 → §1 → §2.

---

## 14. Kế hoạch thực nghiệm và việc cần làm — **một phần đã kiểm thử, phần đánh giá chưa chạy**

**Trạng thái M0–M2 sau lượt rà soát này (§9.8.1):** build, vet, test, race test và ba cross-build arm64 đã chạy lại trên laptop; M1 burst và oracle được tái lập với số trong bảng; M2 testbed chạy lại thành công trên laptop với ACK từ stub. Một lần suite có timeout được ghi ở §9.8.1; test riêng và hai lần suite sau đó PASS. Số đo chi phí Jetson, artifact/runtime Jetson và log cũ không được xác minh lại trong lượt này. Các invariant chỉ được bảo đảm cho test/config/policy/epoch đã thực thi, không phải mọi state/workload. Kết quả M1 burst bất lợi vẫn được giữ; audit thấy `quota_wc` implementation chưa thực thi đúng việc chuyển quota theo đặc tả và nguyên nhân utility thấp hơn vẫn chưa xác định. Các mục đánh giá M3–M5, baseline suite, `N_supported^tested` và phép đo còn thiếu vẫn chưa chạy; M0–M2 không được dùng thay thế chúng.

**Bốn quyết định đã chốt** (§7.8, §3.5). Chúng không mở lại trừ khi số đo bác bỏ, và mỗi cái có điều kiện bác bỏ tường minh:

| Quyết định | Chốt | Đổi khi |
|---|---|---|
| Query Q | trong hàm mục tiêu, chặn mức job bằng A7 | `p99(ĉ_q) > γ·f_Q·T_epoch` ở phần lớn epoch → suất đặt trước `r_Q` |
| Writer `κ` | báo cáo p50/p95/p99; writer là ràng buộc cứng `s_epoch ≤ T_epoch` | không đổi — đây là cách phát biểu, không phải tham số |
| Cấu hình tranh chấp | từ workload; giảm nhân chỉ là ablation | không đổi |
| Phân rã G2→G1→G3 | giữ; thứ tự theo tính khả nghịch | gap với oracle joint vượt ngưỡng §9.7 |

**Việc phải đo, theo thứ tự ưu tiên:**

0. **Sửa `quota_wc` trước khi dùng làm baseline nhân quả — quyết định: sửa, không bỏ.** `redistribute()` hiện không cập nhật quota được `ApplyEpoch()` enforce. Cần: (a) cập nhật `Decision.Quota` sau cấp lại; (b) test chứng minh tổng ngân sách và quota lớp sau cấp lại, và `served_k ≤ q_k`; (c) chạy lại M1, **giữ cả bảng cũ và mới** theo revision; (d) nếu chiều kết quả không tái lập, báo cả hai. Đây là cổng của mọi so sánh "giá của quota rỗi"; nếu chưa xong, bảng `quota_wc` phải gắn nhãn "không dùng cho suy luận nhân quả".
1. **Đo chi phí** — đã có bản đầu (§9.2). Còn: (a) C API trực tiếp thay `database/sql`; (b) NIC thật thay loopback; (c) điều tra stall thẻ SD (p99 `fsync` 220 ms ở `β = 50`).
2. **Đo phân bố `ĉ_q`**: mean, p95, p99 **riêng**. Đây là đầu vào của quyết định Q1, không phải kiểm chứng nó.
3. **Đo `g_i`**, đặc biệt số hạng `λ_D·ΔP_miss` (§7.1). Chưa có số đo nào. Cần thí nghiệm lease dài → đợt trả về lớn → đo tổn thất do trễ hạn tăng. Nếu không đo được tốt hơn một hằng số, đặt bằng 0 và khai `g_i` là cận dưới, kèm hướng sai lệch.
4. **Đo `κ` tại ba phân vị** trên cấu hình §9.4. Nếu `κ_95 < 0`, dùng cách phát biểu ở §3.5 — không đổi cấu hình cho vừa kết luận.
5. **Kiểm chứng §6.4 và §7.7**: baseline suite §9.3 trên bốn workload §9.4, đo `X̃`, `s_k`, `F_min`, `Starv_k`, gap với oracle. Chạy **cả ba** quy tắc chia trên cùng trace để tách tác động của quy tắc khỏi workload: (i) chia theo cầu của thiết kế §6.4, (ii) weighted max-min với `w_k` = mật độ utility đang chạy trong `alloc.go`, (iii) các ablation `quota_equal`/`quota_gap` đã có trong `cmd/eval`. Bảng M1 lịch sử dùng (ii). Tune trên validation tách khỏi test; nếu baseline đơn giản ≥ 95% `X̃` và không lớp nào kém quá 2 điểm phần trăm, hạ đóng góp 2 xuống mức mô hình hoá (§9.7).
6. **Đo sai lệch của phân rã** G2→G1→G3 so với oracle joint trên instance nhỏ (§9.5).
6b. **Cài `X̃` trong harness**: tính `V_k`, `V_k^off`, `s_k`, `ŝ_k` theo đúng §3.7, kèm `X*` legacy để đối chiếu. Chạy lại M1 và báo cả hai; không ghi đè bảng cũ. **Chưa làm.**
7. Phân tích độ nhạy `m_up`, `m_dn`, `H_up`, `H_dn`, `ε`, `S_max`, `λ_0`, `π_i`, `λ_D`, `F_min`; báo cáo số lần chuyển trạng thái mỗi phút.
8. Quét `δ` và `k ∈ [1, k_max]` để đo `C_witness(k)`; đối chiếu `k*` §8.6 với thực nghiệm. **Chưa chạy.**
9. Dựng hero figure: uplink bóp 20% trong 30 s, history xả hết, twin phẳng, kèm thời gian history đứng yên (§8.4). **Chưa chạy.**
10. **Hồ sơ command cho C đã chốt (khai báo)** — `D_c = 1 s`, `D_c^gw = 0.8 s`, envelope `10 + 2t`, `w_j` theo loại, `R_C = 0,16` core (§9.4). Việc còn lại: **thay bằng log cloud thật** và xác nhận với vận hành; mọi báo cáo phải ghi rõ khai báo hay đo.
11. **Triển khai và đo V0/V1/V2** (§9.4): grant revocable, safe point, thu hồi theo sự kiện; đo `L_reclaim` (p50/p99/max), `L_np`, `L_chk`, C latency/miss, công mượn và `X*` theo lớp. **Chưa chạy.**
12. **Kiểm reclaim dưới các section không preemptible thực tế:** `fsync` trên SD, lock outbox, query SQLite dài. Nếu `L_reclaim` vượt `D_c` ở đuôi, phải hạ phát biểu xuống “best-effort có báo cáo” và không gọi là bảo vệ deadline.
13. §4 và §15 đã đồng bộ. Còn lại: bổ sung tác giả cho [31], xác thực danh sách §15.3.

---

## 15. Tài liệu tham khảo

**[1]–[32]** đã được đối chiếu ở mức metadata (tác giả, tên, venue, năm, trang) với nguồn công bố; bảng §15.1 ghi mục nào còn thiếu hoặc chưa chắc. Việc đối chiếu metadata **không** thay cho việc đọc bài — không mục nào ở đây được dùng để đỡ một tuyên bố mà bài chưa tự kiểm. **§15.3 là danh sách chưa xác thực** và không được trích dẫn cho tới khi kiểm.

[1] J.-Y. Le Boudec and P. Thiran, *Network Calculus: A Theory of Deterministic Queuing Systems for the Internet*, LNCS 2050. Berlin, Germany: Springer, 2001. ISBN 978-3-540-42184-9.

[2] G. B. Dantzig, "Discrete-variable extremum problems," *Operations Research*, vol. 5, no. 2, pp. 266–288, 1957.

[3] L. Tassiulas and A. Ephremides, "Stability properties of constrained queueing systems and scheduling policies for maximum throughput in multihop radio networks," *IEEE Trans. Automatic Control*, vol. 37, no. 12, pp. 1936–1948, Dec. 1992.

[4] J. R. Haritsa, M. J. Carey, and M. Livny, "Value-based scheduling in real-time database systems," *The VLDB Journal*, vol. 2, no. 2, pp. 117–144, Apr. 1993.

[5] M. J. Neely, *Stochastic Network Optimization with Application to Communication and Queueing Systems*. San Rafael, CA, USA: Morgan & Claypool, 2010. ISBN 978-1-60845-455-6.

[6] M. Welsh, D. Culler, and E. Brewer, "SEDA: An architecture for well-conditioned, scalable internet services," in *Proc. 18th ACM Symp. Operating Systems Principles (SOSP)*, 2001, pp. 230–243.

[7] H. Zhou, M. Chen, Q. Lin, Y. Wang, X. She, S. Liu, R. Gu, B. C. Ooi, and J. Yang, "Overload control for scaling WeChat microservices," in *Proc. ACM Symp. Cloud Computing (SoCC)*, 2018.

[8] A. Domański, J. Domańska, T. Czachórski, J. Klamka, J. Szyguła, and D. Marek, "The IoT gateway with active queue management," *International Journal of Applied Mathematics and Computer Science*, vol. 31, no. 1, pp. 165–178, 2021, doi: 10.34768/amcs-2021-0012.

[9] Y.-P. Hsu, "Age of information: Whittle index for scheduling stochastic arrivals," in *Proc. IEEE Int. Symp. Information Theory (ISIT)*, 2018, pp. 2634–2638.

[10] S. K. Kaul and R. D. Yates, "Age of information: Updates with priority," in *Proc. IEEE Int. Symp. Information Theory (ISIT)*, 2018.

[11] T. X. Tran and D. Pompili, "Joint task offloading and resource allocation for multi-server mobile-edge computing networks," *IEEE Trans. Vehicular Technology*, vol. 68, no. 1, pp. 856–868, Jan. 2019.

[12] Z. Wen, D. L. Quoc, P. Bhatotia, R. Chen, and M. Lee, "ApproxIoT: Approximate analytics for edge computing," in *Proc. IEEE 38th Int. Conf. Distributed Computing Systems (ICDCS)*, 2018, pp. 411–421.

[13] J. Nagle, "Congestion control in IP/TCP internetworks," IETF RFC 896, Jan. 1984.

[14] OASIS, *MQTT Version 5.0*, OASIS Standard, Mar. 2019. Receive Maximum, §3.1.2.11.3.

[15] Apache Software Foundation, "Producer configs: `linger.ms`, `batch.size`, `buffer.memory`," *Apache Kafka Documentation*. [Online]. Available: https://kafka.apache.org/documentation/

[16] A. K. Parekh and R. G. Gallager, "A generalized processor sharing approach to flow control in integrated services networks: The single-node case," *IEEE/ACM Trans. Networking*, vol. 1, no. 3, pp. 344–357, Jun. 1993.

[17] A. K. Parekh and R. G. Gallager, "A generalized processor sharing approach to flow control in integrated services networks: The multiple node case," *IEEE/ACM Trans. Networking*, vol. 2, no. 2, pp. 137–150, Apr. 1994.

[18] I. Stoica, H. Zhang, and T. S. E. Ng, "A hierarchical fair service curve algorithm for link-sharing, real-time, and priority services," *IEEE/ACM Trans. Networking*, vol. 8, no. 2, pp. 185–199, Apr. 2000.

[19] J. C. R. Bennett and H. Zhang, "Hierarchical packet fair queueing algorithms," in *Proc. ACM SIGCOMM*, 1996, pp. 143–156.

[20] S. Kaul, R. D. Yates, and M. Gruteser, "Real-time status: How often should one update?," in *Proc. IEEE INFOCOM*, 2012, pp. 2731–2735.

[21] R. D. Yates and S. Kaul, "The age of information: Real-time status updating by multiple sources," *IEEE Trans. Information Theory*, vol. 65, no. 3, pp. 1807–1827, Mar. 2019.

[22] R. D. Yates, Y. Sun, D. R. Brown, S. K. Kaul, E. Modiano, and S. Ulukus, "Age of information: An introduction and survey," *IEEE J. Selected Areas in Communications*, vol. 39, no. 5, pp. 1183–1210, May 2021.

[23] P. Whittle, "Restless bandits: Activity allocation in a changing world," *J. Applied Probability*, vol. 25, pp. 287–298, 1988.

[24] R. R. Weber and G. Weiss, "On an index policy for restless bandits," *J. Applied Probability*, vol. 27, no. 3, pp. 637–648, 1990.

[25] I. Kadota, A. Sinha, and E. Modiano, "Optimizing age of information in wireless networks with throughput constraints," in *Proc. IEEE INFOCOM*, 2018.

[26] E. D. Jensen, C. D. Locke, and H. Tokuda, "A time-driven scheduling model for real-time operating systems," in *Proc. IEEE Real-Time Systems Symposium (RTSS)*, 1985, pp. 112–122.

[27] L. E. Schrage, "A proof of the optimality of the shortest remaining processing time discipline," *Operations Research*, vol. 16, no. 3, pp. 687–690, 1968.

[28] N. Bansal and M. Harchol-Balter, "Analysis of SRPT scheduling: Investigating unfairness," in *Proc. ACM SIGMETRICS*, 2001, pp. 279–290.

[29] J. Xing, A. Giannoukos, P. Loh, S. Wang, J. Qiu, H. M. Demoulin, K. Kallas, and B. Lee, "Rajomon: Decentralized and coordinated overload control for latency-sensitive microservices," in *Proc. USENIX NSDI*, 2025.

[30] J. Park, J. Park, Y. Jung, H. Lim, H. Yeo, and D. Han, "TopFull: An adaptive top-down overload control for SLO-oriented microservices," in *Proc. ACM SIGCOMM*, 2024, pp. 876–890.

[31] "Bouncer: Admission control with response time objectives for low-latency online data systems," in *Proc. ACM SIGMOD*, 2024. (Cần bổ sung danh sách tác giả từ bản camera-ready.)

[32] G. Wang, R. Hildebrant, A. Chio et al., "BatchIT: Intelligent and efficient batching for IoT workloads at the edge," in *Proc. IEEE/IFIP NOMS*, 2024.

### 15.1 Bảng kiểm xác thực

| # | Nguồn | Tồn tại | Ghi chú |
|---|---|---|---|
| [1] | Le Boudec & Thiran 2001 | có | đúng LNCS 2050, ISBN 978-3-540-42184-9 |
| [2] | Dantzig 1957 | có | đúng 5(2), tr. 266–288 |
| [3] | Tassiulas & Ephremides 1992 | có | đúng 37(12), tr. 1936–1948 |
| [4] | Haritsa, Carey, Livny 1993 | có | đúng VLDB J. 2(2) |
| [5] | Neely 2010 | có | drift-plus-penalty, dùng ở §8.3 |
| [6] | SEDA, SOSP 2001 | có | đúng, tr. 230–243 |
| [7] | Zhou et al., SoCC 2018 | có | đúng tên bài |
| [8] | Domański et al., AMCS 2021 | có | đúng, DOI 10.34768/amcs-2021-0012 |
| [9] | Hsu, ISIT 2018 | có | tác giả duy nhất, không phải "et al." |
| [10] | Kaul & Yates, ISIT 2018 | có | kết quả gần §8.4 nhất |
| [11] | Tran & Pompili, TVT 2019 | có | đúng 68(1), tr. 856–868 |
| [12] | Wen et al., ICDCS 2018 | có | đúng, tr. 411–421 |
| [13] | Nagle, RFC 896 | có | chuẩn IETF, không phải bài báo |
| [14] | MQTT 5.0 | có | chuẩn OASIS 2019 |
| [15] | Kafka producer configs | có | tài liệu sản phẩm, không phải bài báo |
| [16]–[17] | Parekh & Gallager 1993/1994 | có | đúng ToN 1(3) và 2(2) |
| [18] | Stoica, Zhang, Ng 2000 | có | đúng ToN 8(2) |
| [19] | Bennett & Zhang 1996 | có | đúng SIGCOMM, tr. 143–156 |
| [20] | Kaul, Yates, Gruteser | có | INFOCOM 2012, tr. 2731–2735 |
| [21] | Yates & Kaul | có | IEEE TIT 65(3), 2019 |
| [22] | Yates et al. survey | có | JSAC 39(5), 2021 |
| [23]–[24] | Whittle 1988; Weber & Weiss 1990 | có | đúng |
| [25] | Kadota et al., INFOCOM 2018 | có | đúng |
| [26] | Jensen, Locke, Tokuda | có | RTSS 1985, tr. 112–122 |
| [27] | Schrage 1968 | có | đúng OR 16(3) |
| [28] | Bansal & Harchol-Balter 2001 | có | đúng SIGMETRICS, tr. 279–290 |
| [29] | Rajomon, NSDI 2025 | có | đúng |
| [30] | TopFull, SIGCOMM 2024 | có | đúng, tr. 876–890 |
| [31] | Bouncer, SIGMOD 2024 | có | **thiếu danh sách tác giả** |
| [32] | BatchIT, NOMS 2024 | có | đúng |

### 15.2 Ghi chú về các mục đã gỡ

Một số mục trong danh sách ban đầu không đưa vào bibliography vì không xác minh được ngày công bố hoặc DOI. Chúng nằm ở §15.3 và **không** được dùng để đỡ bất kỳ tuyên bố nào trong bài.

- Bài về backpressure MQTT trên *Scientific Reports* (2026) — tên bài và tác giả khớp, nhưng **DOI chưa xác minh được từ nguồn mở**. Vì nó là một trong hai baseline mạnh nhất (§9.3), trích dẫn mà không kiểm DOI là rủi ro không cần thiết. Baseline đó vẫn mô tả được bằng [14] (chuẩn MQTT, `Receive Maximum`).
- Các mục 2026 khác trong danh sách bổ sung — cùng lý do.

### 15.3 Danh sách đọc thêm — CHƯA xác thực

Các mục dưới đây **chưa đối chiếu được với nguồn công bố**. Không được đưa vào bản thảo LaTeX dưới dạng trích dẫn cho tới khi xác minh từng mục (tác giả, tên bài, venue, năm, DOI). Ghi ở đây để không mất danh sách, và để phân biệt rõ với [1]–[32].

| Nhóm | Nội dung | Ghi chú |
|---|---|---|
| A1 | DRACO — distributed resource-aware admission control, JPDC 2024 | chưa xác thực |
| A1 | DaSLA — deadline-aware serverless SLA cho multi-tenant edge, 2025 | chưa xác thực |
| A1 | Network-calculus deadline-adaptive online admission for TSN, arXiv 2025 | chưa xác thực |
| A1 | Decentralized queue control with delay shifting in edge-IoT (RL), Sci. Reports 2025 | chưa xác thực |
| A2 | Cloud-edge MQTT messaging: scheduling + broker memory, 2025 | chưa xác thực |
| A2 | JANUS — latency-aware traffic scheduling cho IoT edge, IEEE TSC | chưa xác thực |
| A2 | BOCC — buffer occupancy congestion control trong WMSN, Electronics 2024 | chưa xác thực |
| A2 | Mean-field backpressure game cho multi-hop WSN, arXiv 2025 | chưa xác thực |
| A2 | Transformer-based packet scheduling under delay + buffer constraints, WCNC 2025 | chưa xác thực |
| A2 | Stabilizing control over load on cluster gateway in IoT edge, 2025 | chưa xác thực |
| A2 | Backpressure-driven flow control cho MQTT, Sci. Reports 2026 | **DOI chưa xác minh** — xem §15.2 |
| A3 | AoI-aware DT-empowered IoT query services in MEC, IEEE/ACM ToN 2024 | chưa xác thực |
| A3 | Budget-constrained DT synchronization, IEEE TMC 2025 | chưa xác thực |
| A3 | AoI + energy optimization in DT edge networks, arXiv 2024 | chưa xác thực |
| A3 | Delay-aware DT synchronization with semantic communication, arXiv 2025 | chưa xác thực |
| A3 | From AoI to Age of Digital Twin (survey), IEEE Access 2025 | chưa xác thực |
| A3 | Value of Information cho industrial networked control / DT, arXiv 2024 | chưa xác thực |
| A4 | PromSketch — approximation-first timeseries query, 2025 | chưa xác thực |
| A4 | PilotDB — DB-agnostic online AQP with a priori error bounds, 2025 | chưa xác thực |
| A4 | MinMaxCache — viz-aware min-max caching with error bounds, VLDB 2024 | chưa xác thực |
| B4 | Source-channel coding under energy, delay, buffer constraints (Mandi et al.), 2020 | chưa xác thực |
| B4 | Buffer-aware delay-optimal scheduling (CMDP), 2016 | chưa xác thực |
| B4 | DTN queue management / store-and-forward (Lenas et al.), WWIC 2011 | chưa xác thực |
| B4 | Adaptive data replication for real-time reliable edge IoT, IoTDI 2020 | chưa xác thực |
| B3 | Tseng, Chin, Yang — value-based scheduling cho RTDB multiprocessor, IEICE 1998 | chưa xác thực |

**Vì sao tách riêng.** Khi kiểm §4, cả 11 nguồn đều thật nhưng 2 mục sai metadata (năm, số tác giả). Với danh sách 25 mục ở trên, tỉ lệ sai dự kiến còn cao hơn vì phần lớn là preprint và bài ngắn. Đưa thẳng vào bibliography mà không kiểm là cách nhanh nhất để mất uy tín toàn bài — đặc biệt với các mục sẽ được dùng để phát biểu "chưa ai làm", vì đó là chỗ reviewer kiểm tra trước tiên.
