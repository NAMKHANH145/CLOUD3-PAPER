# Proposal: Điều phối CPU đa lớp trên gateway IoT có năng lực hữu hạn

> **GHI CHÚ PHẠM VI (cập nhật):** Bản chốt gửi giảng viên là `PROPOSAL.md` (tiêu đề: *Backlog-Aware CPU Scheduling for Telemetry, Egress, and Query Workloads on IoT Gateways*). Theo góp ý thu gọn phạm vi, các nội dung dưới đây đã bị cắt khỏi phạm vi chính và chỉ còn là thiết kế dự phòng/hướng mở rộng: chỉ số tổng hợp `X̃` làm chỉ số chính (thay bằng tỷ lệ hoàn tất đúng hạn theo lớp), oracle joint, hàm thế năng SRAM Ψ, chi phí witness, máy trạng thái Normal/Absorb/Throttle, biến thể V0/V1/V2, 10 baseline (chốt 4: FIFO, EDF, static batching, adaptive batching đơn lớp), 4 workload (chốt 2 chính + 1 stress), mức xác minh M0–M5 (chốt M1–M4) và ngưỡng 95%. Cơ chế cho mượn/thu hồi suất C **được giữ** trong phạm vi và sẽ được đo thực nghiệm. Nội dung chi tiết dưới đây giữ nguyên làm tài liệu tham chiếu nội bộ.

**Tiêu đề làm việc:** *Cấp phát CPU theo lớp công việc trên gateway IoT: điều phối hai lớp với hoãn tại nguồn, chi phí hoàn trả và cho mượn suất command có thu hồi*

**Loại tài liệu:** Đề cương nghiên cứu (research proposal) — không phải bài báo hoàn chỉnh.
**Bản kỹ thuật đi kèm:** `ARCHITECTURE-PAPER.md` (mô hình, công thức, pseudo-code, trạng thái kiểm thử chi tiết).
**Phạm vi của tài liệu này:** đọc độc lập được, giải thích đủ để một người không làm trong ngành hiểu vấn đề, và đủ cụ thể để triển khai. Mọi con số ở đây đều có nhãn bằng chứng; không có kết quả nào được thêm mới so với bản kiến trúc.

> **Đối chiếu implementation:** các bản thiết kế ở §7.2 mô tả quy tắc *chia theo cầu* `f_k = W_k·P/ΣW` (không trọng số giữa lớp). Mã đang chạy trong `CLOUD-3-GATEWAY/src/internal/schedsim/alloc.go` dùng **weighted max-min** `f_k = min(W_k/T_epoch, w_k·θ)` với `w_k` từ mật độ utility `u_k/c_k`, kèm sàn hạn/chống đói và nhiều biến thể ablation. `X̃` vẫn không có trọng số giữa lớp; trọng số `w_k` là lựa chọn của implementation và là một nguồn lệch đã được đo ở `ARCHITECTURE-PAPER.md §9.9–§9.26`.

## Quy ước bằng chứng

Toàn bộ tài liệu dùng năm nhãn, và mỗi con số hoặc tuyên bố phải thuộc đúng một nhãn:

| Nhãn | Nghĩa | Ví dụ trong tài liệu |
|---|---|---|
| **[Đ1]** | Số đo có artifact tái lập được (lệnh, log, digest) và đã được xác minh lại | Không có mục nào trong lượt rà soát này |
| **[Đ2]** | Được báo cáo trong bản kiến trúc nhưng **chưa** xác minh độc lập lại | Số đo chi phí trên Jetson; M1 burst; M2 testbed |
| **[Đ3]** | Kết quả logic, mô phỏng hoặc tích hợp phần mềm — không phải bằng chứng chính sách tốt hơn | Build/test/invariant; oracle nhỏ |
| **[Đ4]** | Giả thuyết hoặc thiết kế đề xuất, chưa có bằng chứng thực nghiệm | Cơ chế cho mượn suất command; máy trạng thái quá tải |
| **[Đ5]** | Thí nghiệm đã lên kế hoạch nhưng **chưa chạy** | M3–M5; baseline suite; `N_supported` |

Ba điều cấm được giữ xuyên suốt: không gọi M0–M2 là bằng chứng scheduler thắng baseline; không gọi ACK của stub là commit bền vững trên cloud; không gọi một heuristic là tối ưu hay có bảo đảm nếu chưa phát biểu đủ giả thiết và chứng minh.

---

## 1. Tóm tắt đề xuất

Gateway IoT công nghiệp là một máy tính nhỏ đặt tại hiện trường, không mở rộng ngang được như cụm máy chủ. Trong cùng một gateway, CPU phải phục vụ đồng thời: nhận và kiểm tra telemetry, ghi dữ liệu bền vững, gửi dữ liệu lên cloud, trả lời truy vấn, chuyển lệnh điều khiển, và duy trì kênh điều khiển với các node. Các việc này cạnh tranh một ngân sách CPU cố định nhưng khác nhau về hạn, giá trị, khả năng trì hoãn và hậu quả khi mất.

Đề tài nghiên cứu một scheduler hai lớp cho gateway như vậy:

- **Lớp 1** ước lượng cầu mỗi *epoch* — một chu kỳ điều phối có độ dài cố định — rồi chia phần CPU khả dụng cho ba lớp được tối ưu: telemetry (T), egress (E), query (Q). “Utility” ở đây là giá trị quy ước của một job khi nó hoàn tất đúng hạn; nó là giả định của bài, không phải số đo. Lệnh điều khiển (C) **không** bị quy đổi thành utility telemetry mà được bảo vệ bằng một suất CPU đặt trước; phần suất C đang rảnh được cho T/E/Q **mượn có thu hồi**. Lưu lượng điều khiển của chính scheduler (X) bị trừ như overhead, không phải một lớp utility.
- **Lớp 2** quyết định từng job: xử lý ngay, trì hoãn tại node, giữ trong gateway, trì hoãn gửi, *coalesce* trạng thái mới nhất (bỏ các bản cũ đã bị bản mới thay thế, chỉ khi ngữ nghĩa cho phép), tách/từ chối query, hoặc thu hồi CPU đã cho mượn.

Ba quyết định định hình toàn bộ thiết kế và cách đánh giá:

1. **Không có trọng số utility giữa lớp — trong mục tiêu.** Mỗi lớp được chuẩn hoá bằng giá trị *được chào* của chính nó, nên mục tiêu là **trung bình tỉ lệ giá trị đã giao đúng hạn** `X̃` — không phải tổng có trọng số tuỳ ý. *Thiết kế* suy ra quy tắc chia theo cầu; *implementation* (`alloc.go`) dùng weighted max-min với trọng số mật độ utility, một lệch đã được đo và báo cáo riêng.
2. **C có suất đặt trước, phần rảnh cho mượn có thu hồi.** C không vào utility; phần suất rảnh không bị bỏ không.
3. **Mọi tuyên bố "tốt hơn" có điều kiện bác bỏ đăng ký trước**, đặt trên `X̃` chứ không trên một tổng có trọng số.

Điểm kỹ thuật trung tâm: **công việc bị trì hoãn không biến mất.** Nó quay lại epoch sau với backlog lớn hơn, hạn gần hơn và có thể tạo một đợt xử lý dồn. Vì vậy quyết định trì hoãn phải định giá **chi phí hoàn trả**, thay vì coi trì hoãn là CPU tiết kiệm được.

Nghiên cứu không giả định CPU luôn là nút thắt và không coi batching là lời giải phổ quát. Mô hình tách chi phí CPU mỗi batch thành phần cố định và phần tỷ lệ với số mẫu, đồng thời mô hình writer, uplink, kho dữ liệu và SRAM như các ràng buộc riêng. Các phép đo thành phần được báo cáo **[Đ2]** cho thấy batching giảm chi phí cố định, nhưng writer có thể chặn sớm hơn — đó là động cơ để nghiên cứu cách chia CPU, không phải bằng chứng scheduler đề xuất đã tốt hơn baseline.

Đánh giá tiến theo các mức tăng dần: invariant và simulator; so sánh baseline trên cùng workload; xác minh đường dữ liệu tích hợp; phần cứng thật với node, gateway và backend có commit bền vững; cuối cùng là đo khả năng mở rộng bằng nguồn phát tải logic. Giả thuyết chính bị bác bỏ nếu baseline đơn giản đạt ít nhất 95% `X̃` của scheduler trên **mọi** workload đã đăng ký trước mà không lớp nào kém hơn baseline tốt nhất cho lớp đó quá 2 điểm phần trăm. Kết quả bất lợi hiện có được giữ nguyên; không đổi seed, workload hay trọng số để làm đẹp kết luận.

---

## 2. Bối cảnh và vấn đề thực tế

### 2.1 Thiết bị và ràng buộc

Thiết bị tham chiếu trong bản kiến trúc là một máy 10 W, 4 nhân Cortex-A57 ở 1,48 GHz, bộ nhớ thống nhất, một writer SQLite duy nhất, lưu trữ thẻ SD, hai NIC, không có container runtime. Quy mô mục tiêu: khoảng 40 node × 5 kênh = 200 kênh, 10–20 nghìn mẫu/giây.

Ba ràng buộc định hình toàn bộ bài toán:

1. **CPU hữu hạn và không co giãn.** Không có máy chủ thứ hai, không autoscaling, không thể "thêm core" giữa một burst.
2. **Một writer.** Mọi ghi bền vững đi qua một SQLite; `fsync` trên thẻ SD có đuôi rất dài (p99 được báo cáo 220,8 ms ở batch 50 **[Đ2]**). Writer vì thế là một nhánh chặn độc lập với CPU.
3. **Uplink hữu hạn.** Băng thông lên cloud bị bóp trong outage, trong khi dữ liệu vẫn phải nằm đâu đó trên gateway.

### 2.2 Vì sao câu hỏi "bao nhiêu mẫu mỗi giây" là câu hỏi sai

Câu hỏi đó giả định chỉ có một loại việc và một loại tài nguyên. Nhưng một mẫu telemetry đi qua nhiều chặng, mỗi chặng có tài nguyên riêng:

- mẫu đến node → nằm trong SRAM node (có hạn);
- gateway nhận, parse, xác thực, khử trùng lặp → tốn CPU;
- ghi vào kho dữ liệu tại gateway → tốn writer;
- đọc ra, đóng gói, mã hoá, gửi lên cloud → tốn CPU **và** uplink;
- cloud commit rồi ACK → chỉ lúc đó dữ liệu mới thật sự an toàn.

Tăng số mẫu/giây ở chặng 2 không giúp gì nếu chặng 3 hoặc 5 đã chặn. Vì vậy câu hỏi nghiên cứu là: **chia CPU hữu hạn giữa các lớp có giá trị, hạn và khả năng trì hoãn khác nhau như thế nào**, trong khi vẫn tôn trọng bốn ràng buộc còn lại.

### 2.3 Khi nào cần điều phối

Ở tải thấp, nhiều chính sách cho kết quả gần giống nhau. Giá trị của scheduler thể hiện trong các khoảng tranh chấp:

1. nhiều node đồng thời phát burst telemetry;
2. một query tốn CPU đáng kể trong khi ingest vẫn chạy;
3. gateway phải xả backlog sau một đợt mất kết nối uplink;
4. egress, query và ingest tranh chấp trong lúc command vẫn phải được chuyển đúng hạn.

Đề tài tạo tranh chấp từ **workload**, không giảm số nhân để tạo kết quả thuận lợi. Các lần chạy giảm nhân chỉ là ablation để xem thuật toán suy giảm mềm hay sụp.

### 2.4 Phạm vi

**Trong phạm vi:** một gateway, một pipeline lưu trữ, ba lớp được tối ưu (T/E/Q), một lớp được bảo vệ (C), một overhead (X); node sinh dữ liệu với SRAM hữu hạn; cloud là hộp đen có ACK.

**Ngoài phạm vi:** replica, nhiều gateway, autoscaling, bảo đảm timing cứng, mô hình hàng đợi phía cloud, nhiệt và tần số động (chỉ ghi nhận như nguồn sai lệch).

---

## 3. Nhóm công việc và luồng dữ liệu

### 3.1 Ba khái niệm phải hiểu trước: job, batch, backlog

**Job** là một đơn vị công việc có thể thành công hoặc thất bại: một mẫu telemetry cần được ghi và commit; một byte history cần được gửi và ACK; một query cần được trả lời trong hạn; một command cần được node xác nhận trong hạn.

**Batch** là một nhóm mẫu được xử lý trong **một** lần chịu chi phí cố định — một lần mở transaction, một lần parse header, một lần xác thực kết nối, một lần gửi. Batch lớn hơn nghĩa là ít lần trả chi phí cố định hơn, nhưng mỗi mẫu phải chờ lâu hơn trước khi được xử lý.

**Backlog** là công việc đã đến nhưng chưa hoàn tất. Nó nằm ở bốn chỗ khác nhau, và nhầm chỗ là nguồn gốc của phần lớn kết luận sai: (i) SRAM của node, (ii) kho dữ liệu tại gateway, (iii) hàng đợi uplink, (iv) đang bay trên mạng chờ ACK.

### 3.2 Ba lớp được tối ưu, một lớp được bảo vệ, một overhead

Năm ký hiệu này không cùng một loại “hàng đợi”. T, E, Q là ba **lớp công việc được phân bổ CPU**; C là luồng lệnh có **ngân sách được bảo vệ riêng**; X là **chi phí điều phối**, không phải lớp job để tối ưu.

| Ký hiệu / vai trò | Công việc và nơi bắt đầu | Đường đi chính | Công việc CPU và tài nguyên cạnh tranh | Backlog có thể nằm ở đâu | Điểm hoàn tất và cách scheduler xử lý |
|---|---|---|---|---|---|
| **T — telemetry ingest** (được tối ưu) | Các mẫu cảm biến phát sinh ở node | Node giữ mẫu → truyền lên gateway → parse/xác thực/khử trùng lặp → ghi vào kho dữ liệu gateway → chờ egress/ACK cloud | CPU nhận và xử lý mẫu; writer để ghi bền; SRAM node trước khi nhận; dung lượng kho dữ liệu sau khi nhận | SRAM node (`B_i`); sau khi gateway nhận, dữ liệu nằm trong kho gateway (`Q_i`) | Một mẫu **chưa thành công chỉ vì gateway nhận hoặc ghi vào đĩa**; theo định nghĩa bài này, chỉ commit ACK cloud đúng hạn mới tính. Scheduler có thể xử lý ngay hoặc trì hoãn tại node bằng lease/credit; trì hoãn phải tính chi phí hoàn trả. |
| **E — egress** (được tối ưu) | Dữ liệu đã có trong kho gateway | Đọc kho dữ liệu → đóng gói/mã hóa → hàng đợi uplink → gửi → chờ ACK commit | CPU đọc/đóng gói/mã hóa; uplink; dung lượng kho gateway; thứ tự prefix đối với history | Kho gateway (`Q_i`), hàng đợi uplink (`U_i`), byte đang bay/chờ ACK (`F_i`) | Chỉ commit ACK cloud mới hoàn tất. Scheduler quyết định gửi prefix nào, hoãn gửi phần nào; nội dung history và state tuân ngữ nghĩa riêng ở §3.4. |
| **Q — query** (được tối ưu) | Yêu cầu từ cloud hoặc người vận hành | Nhận query → kiểm tra/admission → đọc/scan kho dữ liệu → tạo và trả lời kết quả | CPU query; I/O và cùng kho dữ liệu với T/E; query rộng có thể chiếm nhiều CPU hơn một batch telemetry | Hàng đợi query đang chờ; dữ liệu truy vấn vẫn ở kho gateway | Hoàn tất khi câu trả lời được trả trong deadline. Có thể chạy, chia nhỏ nếu ngữ nghĩa cho phép, hoặc từ chối kèm lý do; không được coi query “đã nhận” là đã trả lời. **Hiện Q chỉ có trong simulator; checkout gateway-only chưa có bảng telemetry hay đường query runtime.** |
| **C — command** (được bảo vệ) | Lệnh từ cloud | Nhận/xác thực ở gateway → hàng đợi lệnh riêng → publish/chuyển tiếp tới node → chờ receipt/ACK của node | Suất CPU `R_C`; phần đang rảnh cho T/E/Q mượn bằng grant revocable; thời gian mạng và xử lý node cũng nằm trong deadline đầu-cuối | Hàng đợi command tại gateway; có thể có command đang chờ node xác nhận | Chỉ node ACK trong deadline mới hoàn tất. C không vào utility T/E/Q. Khi đến lệnh mới, thu hồi các khe CPU mượn chưa tiêu; công đã tiêu không hoàn lại. Quá envelope: từ chối **command mới nhất** với `C_REJECTED_OVERLOAD` + `retry_after`; quá expiry: `C_EXPIRED`, không thực thi muộn (§7.4). Đây là bảo vệ theo cơ chế, **không** phải hard real-time guarantee. |
| **X — control/backpressure** (overhead) | Sinh từ scheduler/gateway: lease, credit, trạng thái, điều khiển tải | Gateway ↔ node; đi cùng giao thức điều khiển | CPU để quyết định, tạo, mã hóa và gửi thông báo; có thể dùng mạng điều khiển | Không phải backlog nghiệp vụ; có thể có buffer thông điệp control trong transport | Không có điểm “job thành công” trong objective T/E/Q. CPU thực tiêu được tính là `c_X` mỗi epoch (hoặc `c_ctl` theo core), **trừ trước khi chia**; phải đo overhead và latency của chính scheduler. |

Đọc bảng theo hai ranh giới quan trọng:

1. **T nhận vào gateway ≠ T hoàn tất.** Nhận/ghi bền là bước trung gian; điểm thành công của T trong nghiên cứu này là dữ liệu được cloud commit và ACK đúng hạn. Nếu gateway ghi xong nhưng uplink outage khiến ACK chưa về, dữ liệu vẫn là backlog trong gateway.
2. **E gửi đi ≠ E hoàn tất.** `tx_i` chỉ chuyển byte từ hàng đợi uplink sang in-flight; kho dữ liệu chỉ giảm ở `ack_i`. Application-level ACK của stub không được gọi là cloud commit bền.

T, E, Q được tối ưu bằng mục tiêu chuẩn hoá `X̃` (§9.4): tỉ lệ giá trị **được chào** mà từng lớp giao đúng hạn, trung bình giữa ba lớp. Không có trọng số kiểu “một query bằng bao nhiêu mẫu”. C không được đánh đổi với chúng; X là chi phí bị trừ khỏi CPU.

#### E có hai luồng dữ liệu với ngữ nghĩa khác nhau

| Loại dữ liệu E | Ví dụ / ý nghĩa | Quy tắc lưu và gửi | Có được coalesce? | Cách tính khi bản cũ bị thay thế |
|---|---|---|---|---|
| **History** (lịch sử) | Mẫu đo cần cho đồ thị, tính tổng, phát hiện bất thường, kiểm toán hoặc tái dựng chuỗi sự kiện | Giữ đủ và đúng thứ tự theo `(sensor_id, boot_id, sequence)`; có thể gửi trễ và gửi prefix trước, nhưng không bỏ qua mẫu cũ để gửi mẫu mới | **Không** trong miền cam kết. Nếu buffer/hạn khiến không giữ được thì đó là loss/shed ngoài miền, phải ghi lý do; không đổi tên thành coalesce | Không áp dụng; mất phải ghi `LOST` hoặc `SHED` |
| **Twin/state** (trạng thái mới nhất) | Setpoint hiện hành, nhiệt độ hiện tại, trạng thái online/offline — chỉ giá trị mới nhất của mỗi khoá còn hữu ích | Giữ state theo `(sensor_id, state_key)` và version; `sequence` chỉ so trong cùng `boot_id`; ưu tiên gửi bản mới nhất, không để bản cũ ghi đè bản mới | **Có**, chỉ khi cấu hình luồng là `LATEST`, tính chất last-writer-wins đúng và không có người đọc cần chuỗi đầy đủ. Khi nguồn hoạt động, mỗi key có cập nhật trong mọi cửa sổ `T_state^max = 1 s` | Bản bị thay thế ghi `COALESCED`, không ghi `LOST`; đo Age of Information (AoI) và nhịp cập nhật |

Một luồng hỗn hợp (vừa cần lịch sử, vừa cần state mới nhất) phải tách tại nguồn thành hai luồng logic/vật lý, ví dụ `<id>/hist` và `<id>/state`. Không coalesce toàn bộ telemetry chỉ vì một dashboard chỉ hiển thị giá trị hiện tại: phía sau có thể còn ứng dụng cần chuỗi lịch sử. Ngữ nghĩa `HISTORY`/`LATEST` phải được khai báo trong cấu hình theo luồng, không đoán lúc chạy.

**Trạng thái triển khai:** quy tắc trên là thiết kế [Đ4]. Checkout gateway-only hiện chỉ có outbox/pending và `sequence`; chưa có metadata `semantics`, `state_key`, bộ đếm `COALESCED` hoặc hai lane twin/history runtime. Những thứ đó cần triển khai và kiểm tra trước khi gọi đây là hành vi của hệ thống thật.

### 3.3 Kho dữ liệu tại gateway chứa gì

Kho dữ liệu tại gateway (trong bản kiến trúc gọi là *ledger*) là nơi dữ liệu đã nhận được giữ cho tới khi cloud commit.

Trong checkout gateway-only hiện tại, nó được cài bằng ba bảng SQLite:

- **`outbox`** — payload byte, `message_id`, `first_sequence`, `sample_count`, và `status ∈ {pending, quarantined}`; thứ tự replay theo `id`;
- **`outbox_streams`** — mốc `next_sequence` theo `(gateway_id, sensor_id, boot_id)`, dùng để phát hiện thiếu/lặp;
- **`outbox_meta`** — định danh gateway/sensor của file.

Bản thiết kế đầy đủ còn cần chỗ cho **dữ liệu đã ghi để query**. Checkout này **chưa có bảng telemetry** và chưa có đường query chạy trên đó; mọi phát biểu về Q trong tài liệu là **thiết kế [Đ4]**, không phải đường chạy đã kiểm.

Điểm quan trọng: kho dữ liệu **chỉ giảm khi có ACK commit**. Gửi xong không làm giảm; chuyển sang in-flight không làm giảm. Nếu mô hình giảm kho khi byte rời gateway, nó báo "đã xả" cho dữ liệu chưa bền — đúng loại lỗi cần tránh. Đây cũng là lý do M2 chỉ được gọi là tích hợp với **ACK stub**.

### 3.4 History và trạng thái mới nhất: khi nào được coalesce

E có hai loại dữ liệu không được đánh đồng:

- **History** — chuỗi đầy đủ, cần đúng thứ tự và không được mất mẫu. Có thể trì hoãn gửi, **không** được coalesce.
- **Twin/state** — chỉ trạng thái mới nhất có giá trị. Bản cũ có thể bị bản mới thay thế (coalesce).

Coalesce chỉ hợp lệ khi **ngữ nghĩa ứng dụng cho phép**. Với setpoint, nhiệt độ hiện tại, trạng thái online/offline, bản cũ không còn giá trị. Với dữ liệu dùng để tính tổng, phát hiện bất thường, hoặc kiểm toán, bản cũ vẫn cần — coalesce là mất dữ liệu, không phải tối ưu.

**Quyết định: ngữ nghĩa được khai báo theo luồng, không suy ra lúc chạy.** Mỗi luồng mang `semantics ∈ {HISTORY, LATEST}` trong cấu hình node:

| `semantics` | Cho phép coalesce? | Khoá | Đếm khi bị bỏ |
|---|---|---|---|
| `HISTORY` | **Không**, không ngoại lệ | chuỗi `(sensor_id, boot_id, sequence)` | chỉ `lost`/`shed` ngoài miền, kèm lý do |
| `LATEST` | **Có** | `(sensor_id, state_key)`, giữ `version` lớn nhất; `sequence` chỉ so trong cùng `boot_id` | `COALESCED`, **không** phải `LOST` |

Một luồng chỉ được khai `LATEST` nếu đủ ba điều: (i) trạng thái là **last-writer-wins** theo `version` tăng đơn điệu cho từng `state_key`, kể cả qua lần khởi động lại node; `sequence` chỉ dùng phát hiện trùng/lệch thứ tự trong cùng `boot_id`, không so sánh xuyên lần boot; gateway chỉ nhận cập nhật thuộc `boot_id` hiện hành đã đăng ký; (ii) không người đọc nào cần chuỗi đầy đủ (nếu cần cho tính tổng, bất thường hay kiểm toán thì phải là `HISTORY`); (iii) khi nguồn còn hoạt động, mỗi key có ít nhất một cập nhật trong mỗi cửa sổ `T_state^max = 1 s`. Đây là chu kỳ cập nhật tối đa khai báo để coalesce không biến thành bỏ đói state, **chưa phải kết quả đo**; AoI của twin được báo theo phân vị. Nếu ứng dụng không thể cung cấp version tăng đơn điệu qua restart, không khai `LATEST`.

Luồng hỗn hợp bị **tách tại nguồn** thành hai luồng vật lý `<id>/hist` và `<id>/state`, không trộn trong một hàng đợi: trộn thì scheduler phải đoán ý định, và mọi thống kê mất mát sau đó không còn nghĩa.

### 3.5 Bốn trạng thái tồn đọng và điểm thành công

| Trạng thái | Nghĩa | Đơn vị |
|---|---|---|
| `B_i` | Mẫu node `i` đang giữ trong SRAM | mẫu |
| `Q_i` | Dữ liệu bền trong kho dữ liệu gateway, gồm cả chờ gửi và in-flight | byte |
| `U_i` | Byte đang chờ trong hàng đợi uplink | byte |
| `F_i` | Byte đã gửi nhưng chưa có ACK commit | byte |

Quan hệ: `Q_i` giảm chỉ khi có ACK; `y_i` (đưa vào hàng đợi) và `tx_i` (gửi đi) chỉ **chuyển** byte giữa các trạng thái.

Điểm thành công theo lớp: T = mẫu được commit; E = byte được commit; Q = trả lời trong hạn; C = node xác nhận trong hạn. Các trạng thái deferred, in-flight, rejected, expired, shed, lost là **khác nhau** và không được cộng vào số thành công. Đặc biệt, "đã gửi" không phải "đã xong".

### 3.6 Nguồn phát tải logic và node vật lý

Ở mức M4, tải có thể được tạo bởi nhiều **luồng logic** trên một máy, không phải nhiều node ESP32 thật. Điều này hợp lệ để đo đường cong theo số luồng, nhưng phải gọi đúng tên: một luồng logic không có SRAM hữu hạn, không có mất gói vô tuyến, không có giới hạn năng lượng. Vì vậy `N_supported` đo bằng nguồn logic **không** được gọi là số node vật lý mà gateway chịu được.

---

## 4. Vì sao CPU bị tranh chấp — và khi nào nó không phải nút thắt

### 4.1 Hai loại chi phí

Gọi `β` là số mẫu trong một batch. Chi phí CPU của một batch được mô hình:

```text
c(β) = c_f + β·c_m            [core·s]
```

`c_f` là chi phí cố định mỗi batch (nhận gói, parse header, xác thực, mở transaction); `c_m` là chi phí mỗi mẫu (parse, validate, mã hoá, bind). Đơn vị: `c_f`, `c_m` là core·s; `β` là số mẫu.

Tương tự cho writer:

```text
s_epoch = s_f + n_total·s_m   [s]
```

`s_f` là thời gian cố định mỗi epoch (mở/đóng transaction, checkpoint), `s_m` là thời gian ghi mỗi mẫu. Đây là mô hình **cần hiệu chỉnh theo thiết bị**, không phải hằng số phổ quát.

### 4.2 Bốn nhánh chặn

Throughput thực của một lớp là cực tiểu của bốn nhánh:

```text
X(β) = min( X_cpu(β), X_writer, R_up/b_sample, X_buffer )
X_cpu(β)    = f / (c_f/β + c_m)          [mẫu/s]
X_writer    = (1 − s_f/T_epoch) / s_m    [mẫu/s]
R_up/b_sample                            [mẫu/s]
```

- **CPU-bound:** `X_cpu` thấp hơn các nhánh khác — tăng `β` hoặc tăng `f` đều có ích.
- **Writer-bound:** `X_writer` chặn — tăng `β` không giúp, vì writer đã là giới hạn.
- **Uplink-bound:** `R_up` chặn — CPU rảnh cũng không gửi được nhiều hơn.
- **Storage/buffer-bound:** SRAM node hoặc kho dữ liệu đầy — phải giảm nhận hoặc xả.

Bản đồ này là đóng góp 1: nó cho biết **tài nguyên nào chặn trong vùng tải nào**, và do đó batching có ích đến đâu thì hết.

### 4.3 Số liệu thành phần được báo cáo **[Đ2]**

Trên Jetson Nano 4×A57 @1479 MHz với pipeline Go/SQLite:

- `c_f = 158,25 µs`, `c_m = 10,81 µs`, R² = 0,9997;
- `s_f = 3,491 ms`, `s_m = 13,79 µs`, R² = 0,9335;
- writer đạt khoảng 72 300 mẫu/s trong cấu hình group-commit đó, nên writer chặn từ `β ≈ 5`;
- mô hình tuyến tính dự đoán 169,06 µs ở `β = 1` nhưng đo trực tiếp là 129,55 µs, nên **trần mô hình 15,6× không phải trần thực**; tỷ lệ đo trực tiếp giữa `β = 1` và `β = 100` là 9,97×;
- khuếch đại throughput hiệu dụng được nêu là 2,34×, không phải 15,6×;
- ở `β = 1`, CPU chặn quanh 30 875 mẫu/s.

Các số này là **phép đo chi phí trên một cấu hình**, không phải đánh giá policy và không đại diện mọi gateway. Chúng chưa được xác minh lại trong lượt rà soát này; raw log Jetson không được đối chiếu.

### 4.4 Vì sao "batch lớn hơn" và "ưu tiên command" không đủ

**Batch lớn hơn** chỉ giảm `c_f/β`. Nó không giảm `c_m`, không giảm `s_m`, không tăng `R_up`. Khi writer hoặc uplink đã chặn, batch lớn hơn không tăng throughput mà chỉ tăng độ trễ và kích thước đợt trả về. Vì vậy cần biết nhánh chặn kế tiếp, không tối đa hoá batch vô điều kiện.

**Ưu tiên command** chỉ giải quyết một phần. Sau khi dành suất cho C, vẫn phải chia CPU giữa T, E, Q. Một thứ tự ưu tiên cố định có thể làm lớp thấp bị đói mà không biết giá trị, deadline, backlog hay khả năng trì hoãn. Và nếu suất C bị khoá cứng, phần lớn của nó bị bỏ không khi command thưa — lãng phí có hệ thống.

---

## 5. Mục tiêu, câu hỏi nghiên cứu, giả thuyết có thể bác bỏ

### 5.1 Mục tiêu

Thiết kế và đánh giá một cơ chế điều phối theo epoch cho gateway CPU cố định, sao cho cơ chế:

- phân chia ngân sách CPU tường minh giữa T, E, Q;
- bảo vệ C bằng suất đặt trước, **và** cho T/E/Q dùng phần suất C rảnh với khả năng thu hồi có giới hạn đo được;
- định giá chi phí hoãn công việc ở node hoặc gateway;
- phân biệt history cần đầy đủ với trạng thái mới nhất được coalesce;
- tách bốn nhánh chặn thay vì gộp thành một "nút thắt";
- đánh giá bằng baseline công bằng, workload đăng ký trước và metric theo lớp.

### 5.2 Câu hỏi nghiên cứu

**RQ1 — Nút thắt và lợi ích batching.** Trong điều kiện nào batching tại nguồn giảm chi phí CPU hữu ích, và khi nào writer, uplink hoặc buffer chặn trước khi lợi ích đó tiếp tục tăng?

**RQ2 — Phân bổ CPU.** Khi nhiều lớp tranh chấp, cấp phát theo lớp với sàn deadline và chống starvation có hoàn thành nhiều utility hữu ích hơn FIFO, fixed-priority, fair queue, EDF và các baseline batching/backpressure đơn giản không?

**RQ3 — Chi phí trì hoãn.** Khi trì hoãn làm backlog lớn hơn, hạn gần hơn và công dồn vào epoch trả về, việc đưa chi phí hoàn trả vào quyết định có cải thiện kết quả so với cùng chính sách nhưng đặt chi phí đó bằng 0?

**RQ4 — Outage và đánh đổi history/state.** Trong outage hữu hạn, khi nào nên tiếp tục nhận dữ liệu để hấp thụ tại gateway và khi nào đã ra ngoài miền khả thi? Ưu tiên trạng thái mới nhất ảnh hưởng thế nào đến thời gian history bị đứng?

**RQ5 — Cho mượn suất command.** Cho T/E/Q mượn phần suất C rảnh, với thu hồi theo sự kiện và safe point, có tăng năng lực hữu ích đủ để bù phần latency/deadline miss tăng thêm của C không? Độ trễ thu hồi `L_reclaim` — thời gian từ lúc command đến tới khi toàn bộ `R_C` sẵn sàng trở lại — đo được là bao nhiêu, và nó có bị chặn dưới các section không preemptible thực tế không?

### 5.3 Giả thuyết

- **H1 — Bản đồ nút thắt.** Chi phí CPU xấp xỉ `c_f` mỗi batch cộng `c_m` mỗi mẫu; lợi ích batching bão hoà khi nhánh khác chặn. Phải kiểm trên dải batch và thiết bị cụ thể, không mặc định cho mọi gateway.
- **H2 — Cấp phát nhiều lớp.** Trên workload burst có ít nhất hai lớp cạnh tranh, scheduler hai lớp tăng utility hữu ích hoặc giảm mất mát/fairness xấu nhất so với baseline phù hợp, dưới cùng ngân sách và cùng thông tin.
- **H3 — Chi phí hoàn trả.** Trên workload không đồng nhất về tốc độ đến, deadline hoặc giới hạn batch, chính sách tính chi phí hoàn trả vượt chính sách đặt nó bằng 0. Khi node đồng nhất, chênh lệch có thể biến mất; kết quả đó cũng phải báo cáo.
- **H4 — Máy trạng thái quá tải.** Phân biệt Normal / Absorb / Throttle làm rõ khi nào trì hoãn còn cứu được công việc và khi nào mất mát không tránh được. Đây là giả thuyết thiết kế, không phải bảo đảm.
- **H5 — Cho mượn suất C.** Với grant revocable và thu hồi theo sự kiện, `L_reclaim` bị chặn bởi `L_np + L_chk + L_sched` ở mức đo được, và lợi ích cho T/E/Q lớn hơn phần C miss tăng thêm. Nếu `L_reclaim` vượt `D_c` ở đuôi, giả thuyết bị bác bỏ và cơ chế chỉ còn là best-effort có báo cáo.

### 5.4 Điều kiện bác bỏ đăng ký trước

- Nếu một baseline đơn giản đạt ≥ 95% `X̃` của scheduler trên **mọi** workload **và** không lớp nào kém hơn baseline tốt nhất cho lớp đó quá **2 điểm phần trăm**, đóng góp scheduler bị hạ xuống thành đóng góp mô hình hoá/đo đạc.
- Nếu batch/writer model không khớp hoặc writer không bao giờ chặn trong dải cấu hình quan tâm, đóng góp 1 phải thu hẹp hoặc viết lại.
- Nếu chi phí hoàn trả không tạo khác biệt ý nghĩa trên workload dị thể, không nhận thành phần này là cần thiết.
- Nếu admit-rồi-hết-hạn không tệ hơn từ chối sớm trong workload outage, ranh giới Absorb/Throttle phải đơn giản hoá hoặc bỏ.
- Nếu phân rã hai lớp kém oracle joint trên instance nhỏ quá 10%, phải báo là điểm yếu thiết kế, không gọi là chi tiết triển khai.
- Nếu V2 (mượn có thu hồi) không tăng `X̃` của T/E/Q đủ bù phần C miss/latency tăng, hoặc `L_reclaim` không đo được hay không bị chặn, bỏ cơ chế cho mượn và quay về V0.
- Nếu chính sách "từ chối command mới nhất khi quá suất" cho tỉ lệ command thành công thấp hơn "nhận rồi để trễ" trên cùng envelope, phải đổi chính sách mặc định — mặc định không được giữ vì đã viết ra.

Ngưỡng 95% là tiêu chí **đăng ký trước** và được đặt trên `X̃`, không phải `X*`: `X̃` chuẩn hoá mỗi lớp bằng giá trị *được chào* của chính nó, nên nhân utility của một lớp với hằng số bất kỳ không làm đổi kết quả. Vì vậy không thể lách ngưỡng bằng cách chọn trọng số. Điều kiện "không lớp nào kém quá 2 điểm phần trăm" chặn trường hợp `X̃` tăng nhờ hy sinh một lớp. Dung sai 2 điểm được khai trước, không thương lượng sau khi thấy số.

---

## 6. Mô hình hệ thống và giả định

### 6.1 Ngân sách CPU và đơn vị

```text
C_cpu · T_epoch  =  R_C·T_epoch  +  c_ctl·T_epoch  +  P_opt·T_epoch
                   └─ đặt trước ─┘   └─ overhead ─┘   └─ chia cho T/E/Q ─┘

C_cpu   [core]           tổng số nhân
R_C     [core]           suất đặt trước cho command
c_ctl   [core]           overhead control/scheduler, tính theo công suất
c_X     [core·s/epoch]   = c_ctl·T_epoch — công control thực tiêu mỗi epoch
P_opt   [core]           = C_cpu − R_C − c_X/T_epoch
T_epoch [s]              độ dài epoch
f_k     [core]           phần cấp cho lớp k trong epoch
W_k     [core·s]         công ước lượng của lớp k trong epoch
```

Hai quy ước bắt buộc: (i) mọi bất đẳng thức phải cùng đơn vị — dùng `c_X` khi vế kia là `W_k`, dùng `c_ctl` khi vế kia là `f_k`; (ii) `f_k` là **công suất**, `W_k` là **công**, nên luôn có `T_epoch` ở một vế khi so sánh.

Phần suất C rảnh có thể cho mượn:

```text
c_C(t)   [core]   công suất C thực dùng
u_C(t) = R_C − c_C(t) ≥ 0            phần rảnh
b_C(t)   [core]   0 ≤ b_C(t) ≤ u_C(t)   phần cho T/E/Q mượn trong epoch

f_T + f_E + f_Q ≤ P_opt + b_C
```

`b_C` là **thêm** năng lực vào tổng, không phải lấy từ lớp khác. Khi command đến, `b_C` bị đặt lại 0 cho các khe **chưa cấp**; công đã tiêu bằng CPU mượn không được hoàn lại và không tạo nợ CPU. **Thu hồi nghĩa là rút khe CPU trong tương lai, không phải hoàn trả công đã dùng.**

### 6.2 Quota lớp và hệ quả

Trong policy chính, `f_T`, `f_E`, `f_Q` là **quota cứng**: lớp không tiêu quá phần mình kể cả khi lớp khác còn dư. Phần mượn từ C được cấp như khoản có nhãn "revocable" trên từng lớp, nên nó không phá quota của lớp khác.

Một biến thể work-conserving (WC) được đánh giá riêng để đo cái giá của quota cứng: sau khi một lớp xong việc, phần CPU chưa dùng trong ngân sách T/E/Q được cấp lại cho các job T/E/Q còn chờ. WC **không** tham gia vào cơ chế mượn suất C; hai cơ chế là khác nhau và phải được báo cáo riêng.

### 6.3 Giả định tường minh

1. **Thời gian rời rạc theo epoch.** Quyết định ở đầu epoch, thực thi trong epoch. Một số sự kiện (command đến) được xử lý ngoài nhịp epoch — nếu không, phải khai `L_reclaim ≥ T_epoch`.
2. **Chi phí đo được hoặc ước lượng được.** `c_f`, `c_m`, `s_f`, `s_m`, `ĉ_q` là tham số; sai số được log. Không có giả định chúng là hằng số hoàn hảo.
3. **Một writer.** Không mô hình nhiều ổ, RAID hay network storage.
4. **Cloud là nguồn ACK ngoại sinh.** Độ trễ ACK là tham số đo được, không mô hình hàng đợi cloud.
5. **Node có SRAM hữu hạn và có quyền từ chối lease** vi phạm ràng buộc cục bộ.
6. **Không có bảo đảm timing cứng.** Linux + MQTT/TCP không cho hard real-time; jitter của OS và mạng nằm ngoài mô hình.
7. **Giá trị là giả định, nhưng không có trọng số giữa lớp.** Mỗi lớp được chuẩn hoá bằng `V_k^off` của chính nó, nên chỉ cần khai cách quy đổi giá trị **trong** lớp (một mẫu, một byte, một query).

### 6.4 Cái mô hình không bao gồm

Không mô hình hoá: nhiệt và throttling (chỉ ghi nhận), retransmission ở mức CPU, hàng đợi phía cloud, nhiều gateway, replica, bảo mật/DoS, và chi phí khởi động lại sau crash. Các mục này là giới hạn hướng sai lệch, không phải giả định bằng 0.

---

## 7. Cơ chế đề xuất

### 7.1 Tổng quan: hai lớp, một vòng epoch

Hai lớp là hai mức của **một** vòng epoch, không phải hai scheduler độc lập:

- **Lớp 1** là một chương trình con thuần: nhận cầu ước lượng, trả `(f_T, f_E, f_Q, infeasible)`.
- **Lớp 2** là phần còn lại của vòng: chọn job, chọn hành động, kiểm ràng buộc, cập nhật trạng thái.

Vì chỉ có một chỗ đặt `f_k` và một chỗ chọn hành động, không tồn tại hai bộ quyết định song song có thể mâu thuẫn.

### 7.2 Lớp 1 — ước lượng cầu và cấp phát

Mỗi epoch ước lượng:

- `W_T` — công xử lý telemetry đã chọn/admit;
- `W_E` — công đọc, đóng gói, gửi phần egress đã chọn;
- `W_Q` — công ước lượng của query đến.

`W_T` tự tham chiếu: quyết định admit/lease ảnh hưởng chính lượng dữ liệu cần xử lý, nên dùng trạng thái epoch trước làm ước lượng, có chặn theo backlog và tốc độ đến; sai số được log. `W_Q` dựa trên dự đoán plan rồi hiệu chỉnh. `W_E` phụ thuộc kho dữ liệu và trạng thái commit, không chỉ byte mới.

Thuật toán:

```text
P ← P_opt + b_C

1. nếu  Σ_k W_k / T_epoch ≤ P:   f_k ← W_k/T_epoch;  trả (f, 0)
2. d_k ← W_k/T_epoch;  w_k ← (u_k/c_k)/Σ_j(u_j/c_j)   (mật độ utility, sàn WMin)
   f_k ← min(d_k, w_k·θ)                               (weighted max-min, θ để Σ f_k = P)
   # thiết kế: f_k ← W_k·P/ΣW (chia theo cầu); xem đối chiếu implementation ở đầu tài liệu
3. áp sàn deadline cho lớp có job chắc chắn miss nếu không phục vụ
   # trong mã: chỉ chunk cũ nhất của mỗi node được tính là urgent
4. nếu  Σ_k f_k^min > P:  f_k ← f_k^min·P/Σ_j f_j^min   (thu nhỏ theo tỉ lệ)
5. nếu  Starv_k ≥ S_max:  f_k ← max(f_k, ε·P)          (chống đói)
6. chọn tham số theo lớp: batch/lease cho T, prefix cho E, tách/từ chối cho Q
```

Bất biến: `Σ_k f_k ≤ P` sau mọi bước. Bước 4 là chỗ dễ hiểu sai: khi tổng sàn vượt ngân sách, các sàn bị thu nhỏ **theo tỉ lệ**, nên **không còn** bảo đảm `f_k^min` riêng cho từng lớp. Vì vậy không được trích một "service curve của lớp T" từ `f_T` khi epoch đã rơi vào nhánh này.

**Bước 2 — thiết kế không có trọng số giữa lớp; implementation có.** Trong thiết kế, chia CPU tỉ lệ với cầu khiến `ŝ_k = f_k·T_epoch/W_k` **như nhau cho mọi lớp**, nên quy tắc chia trùng với mục tiêu `X̃` và không cần trả lời "một query đáng mấy mẫu telemetry". Trong mã hiện tại, bước 2 là weighted max-min với trọng số mật độ utility; khi `Σ d_k ≫ P` nó cho `f_k ≈ w_k·P`, không còn là chia theo cầu. Đây là một **lệch implementation đã được đo** (§9.9–§9.26 của bản kiến trúc), không được diễn giải là kết quả của thiết kế. Hai cơ chế thiết kế được phép bẻ quy tắc là sàn deadline (bước 3) và chống đói (bước 5); mỗi lần bẻ đều làm `X̃` giảm, nên tỉ giá `X̃` ↔ deadline miss là đại lượng đo được.

Vì sao không dùng trọng số mật độ utility (cách cũ `w_k = EWMA(ū_k/c̄_k)`): nó thiên vị lớp có utility/core·s cao — Q có thể cao hơn T khoảng 5 lần — nên bỏ đói T; và nó khiến quy tắc chia và mục tiêu nói hai ngôn ngữ khác nhau. Với chia theo cầu, quy tắc chia **chính là** mục tiêu: §9.4 đo đúng đại lượng `ŝ_k`.

Nếu dùng một biến thể drift-plus-penalty cho ràng buộc backlog, cần nhớ nó chỉ cho bảo đảm **thời gian trung bình** dưới các giả thiết về moment hữu hạn, tồn tại hành động khả thi kiểu Slater và `λ` hữu hạn; nó **không** cho bất biến từng epoch và không cho xác suất vi phạm giảm theo `O(1/V)` nếu thiếu giả thiết về đuôi phân bố.

### 7.3 Lớp 2 — tập hành động theo lớp

| Lớp | Hành động hợp lệ |
|---|---|
| T | Xử lý ngay; trì hoãn tại node bằng lease/credit; giữ tại gateway nếu còn chỗ; shed **chỉ ngoài miền** và phải ghi loss. |
| E — history | Gửi prefix đúng thứ tự; giữ trong kho dữ liệu hoặc hàng đợi uplink; trì hoãn egress. **Không** coalesce. |
| E — twin/state | Gửi bản mới nhất; coalesce bản đã bị supersede nếu ngữ nghĩa cho phép. |
| Q | Chạy nếu vừa quota; nếu không, tách khi ngữ nghĩa cho phép, hoặc từ chối kèm lý do. |
| C | Dùng suất đặt trước; không trì hoãn hoặc shed âm thầm, không coalesce theo chính sách telemetry. Quá envelope: từ chối command mới nhất với `C_REJECTED_OVERLOAD` + `retry_after`; quá expiry: `C_EXPIRED` (§7.4). |
| — | **Thu hồi CPU đã cho mượn** (A8): chỉ trên grant revocable, dừng ở safe point, đo `L_reclaim`. |

Chi phí hoàn trả của một quyết định trì hoãn gồm: số batch phải mở khi dữ liệu quay lại, công CPU dồn vào epoch trả về, khả năng trễ hạn, sức chứa node, và chi phí gửi witness trạng thái tối thiểu. Thành phần deadline hiện là đại lượng **cần đo/ước lượng**; nếu chưa ước lượng được, phải đặt bằng 0 một cách tường minh và khai đây là **cận dưới**, không được giả vờ có số đo.

A8 khác mọi hành động còn lại: nó không bỏ job T/E/Q nào, chỉ rút phần grant chưa tiêu và dừng phần đang chạy ở safe point. Công đã tiêu vẫn tính là công của T/E/Q và không bị đòi lại.

### 7.4 Lớp C — đặt trước, cho mượn, thu hồi

Đây là phần mới về mặt cơ chế và là nơi dễ phát biểu quá mức nhất. Cơ chế gồm ba lớp bảo vệ.

**(a) Đặt trước cứng.** `R_C` không nằm trong `P_opt`. Dù T/E/Q đói đến đâu, scheduler không cấp quá `P_opt + b_C`, và `b_C` chỉ lấy từ phần C **đang thực sự rảnh**.

**(b) Cho mượn có nhãn.** Mỗi khoản mượn là một grant `(lớp, công, epoch, revocable = true)`. Công của grant chỉ tiêu trong epoch đó, không chuyển epoch, không cộng dồn. Nhờ vậy không có "nợ CPU" và kết quả tái lập được.

**(c) Thu hồi theo sự kiện.** Command đến là một **sự kiện**, không phải một mốc epoch. Khi sự kiện xảy ra: ngừng cấp grant mới ngay, thu hồi grant chưa tiêu, và để phần đang chạy dừng ở safe point gần nhất.

Bốn loại công việc theo khả năng thu hồi:

| Loại | Ví dụ | Cách thu hồi |
|---|---|---|
| Chia được | xử lý từng mẫu trong batch, đọc/ghi từng row outbox, nén từng chunk | dừng sau đơn vị nhỏ nhất, giữ tiến độ |
| Checkpoint được | transaction SQLite đang mở, batch đang bind tham số | đóng transaction/chốt batch tại checkpoint |
| Không preemptible | `fsync`, section giữ lock outbox | không cắt giữa chừng; chờ kết thúc hoặc hết timeout |
| Có thể interrupt | query SQLite dài, nếu driver/ngữ cảnh hỗ trợ huỷ | gọi huỷ ở checkpoint; nếu driver không hỗ trợ, xếp vào loại không preemptible và cộng vào `L_np` |

**Độ trễ thu hồi:**

```text
L_reclaim [s] = t_full − t_arrive

t_arrive   thời điểm command đến gateway (đã parse, đã xác thực)
t_full     thời điểm toàn bộ R_C đã sẵn sàng cho C
           = hết grant chưa tiêu + đã dừng phần chia được
             + đã qua checkpoint gần nhất + đã xong section không preemptible
```

Cận phác thảo, **chưa phải bảo đảm**:

```text
L_reclaim ≤ L_sched + L_chk + L_np

L_sched [s]  độ trễ phản ứng của scheduler (từ event đến lệnh dừng)
L_chk   [s]  khoảng cách tới checkpoint kế tiếp
L_np    [s]  section không preemptible dài nhất đang chạy
```

Ba đại lượng này **phải đo**, không được giả định. Nếu implementation chỉ phản ứng ở ranh giới epoch thì `L_sched ≥ T_epoch`; khi đó phải báo đúng và không được gọi cơ chế là event-driven.

**Điều kiện khả thi — dạng phác thảo.** Với command `j`: release `r_j`, deadline `d_j`, worst-case work `w_j` [core·s]:

```text
∀ t, Δ > 0:  W_C(t, t+Δ) ≤ R_C·max(0, Δ − L_reclaim) − B_np(Δ)

W_C(t, t+Δ)  tổng w_j của command có r_j ≥ t và d_j ≤ t+Δ
B_np(Δ)      công mất vì section không preemptible trong cửa sổ
```

Điều kiện này **chưa đủ** để gọi là guarantee, vì còn thiếu: mô hình đến của C (sporadic/bursty/periodic), worst-case `w_j` đo được, phân bố `L_reclaim` và `B_np`, giả thiết preemption có timeout, và một nền tảng có timing model. Linux + MQTT/TCP không cung cấp điều cuối. Trong proposal, đây là **cơ chế cần đánh giá**, không phải deadline guarantee.

**Ba biến thể so trên cùng workload:**

| Mã | Cơ chế | Vai trò |
|---|---|---|
| V0 | `R_C` khoá cứng, không cho mượn | baseline an toàn; đo cái giá của suất bỏ không |
| V1 | Cho mượn nhưng C chờ hết epoch/checkpoint, không có bound | baseline có kiểm soát; **có thể** làm trễ C theo thiết kế |
| V2 | Grant revocable + thu hồi theo sự kiện + safe point + timeout | cơ chế đề xuất |

**Khi C vượt suất — quyết định.** Thứ tự phục vụ trong C là **EDF theo `d_j`**, rồi:

1. Command quá `expiry` → receipt `C_EXPIRED`, **không** thực thi muộn. Setpoint áp muộn nguy hiểm hơn setpoint bị từ chối.
2. Khi `W_C` vượt suất, gateway **từ chối command mới nhất** vượt năng lực với receipt `C_REJECTED_OVERLOAD` kèm `retry_after`, và ghi `C_OVERLOAD` (cửa sổ, lượng vượt, số bị từ chối). Từ chối **mới nhất** giữ nguyên hạn của các command đã nhận; nhận rồi để trễ là lựa chọn tệ hơn, và đây là giả thuyết bị kiểm bởi điều kiện bác bỏ ở §5.4.
3. Không từ chối âm thầm, không lấy thêm CPU của T/E/Q ngoài `b_C` đã cấp, không hạ ưu tiên command để cứu telemetry.

Nếu envelope `B_C + λ_C·t` đã khai mà vẫn có `C_REJECTED_OVERLOAD > 0`, đó là **lỗi cấu hình hoặc `R_C` đặt sai**, và được báo như vi phạm chứ không như kết quả.

### 7.5 Máy trạng thái quá tải

- **Normal** — trong miền tải, không có outage cần hấp thụ.
- **Absorb** — outage hữu hạn, backlog còn xả được trong giới hạn buffer/deadline; tiếp tục nhận nếu dung lượng cho phép.
- **Throttle** — đã ra ngoài miền cam kết; giảm nhận sớm theo giá trị trên mỗi byte và ghi loss.

Throttle không phải cách che vi phạm. Trong miền cam kết, nếu throttle bật hoặc mất dữ liệu, đó là dấu hiệu giả định/ước lượng sai và phải báo riêng. Điều kiện miền dùng dạng **backlog/burst**:

```text
Σ_{k∈{T,E}} σ_k ≤ W_buf^{T,E} ,   và với mọi τ > 0:
Σ_{k∈{T,E}} ( σ_k + ρ_k·τ ) ≤ W_buf^{T,E} + S_TE(τ)
```

Đây **không** phải phát biểu "arrival curve ≤ service curve tại mọi τ". Tại `τ = 0` nó rút về `Σσ ≤ W_buf`, đúng vai trò của `W_buf` là hấp thụ burst; nếu viết dạng kia thì với `σ > 0` bất đẳng thức sai ngay tại 0. Cả `W_buf` và `S_TE(τ)` hiện là **ký hiệu chưa lượng hoá**, không phải predicate runtime đã cài. Muốn có delay bound phải suy backlog từ đây rồi so với buffer và `D_T`; proposal chưa làm bước đó và không tuyên bố một capacity region chính xác.

### 7.6 Một epoch từ đầu đến cuối

1. Đo/cập nhật chi phí, trạng thái backlog; ước lượng `W_T, W_E, W_Q`.
2. Tính `B_opt`, `b_C`; nếu cấu hình bất khả thi (`R_C + c_ctl > C_cpu`) thì ghi `INFEASIBLE_CONFIG`, không shed command.
3. Gọi `allocate_cpu()` một lần.
4. Chọn job/hành động theo thứ tự bảo vệ C → Q → T → E; tính chi phí hoàn trả trước mọi so sánh.
5. **Sự kiện command giữa epoch:** `b_C ← 0` cho grant chưa tiêu, A8 trên T/E/Q, ghi `t_arrive`, `t_full`, `L_reclaim`.
6. Kiểm ràng buộc CPU từng lớp, suất C, writer, SRAM, kho dữ liệu, uplink; ghi `VIOLATION` theo lớp/ràng buộc thay vì drop command/history trong miền cam kết.
7. Cập nhật Normal/Absorb/Throttle, commit epoch, cập nhật EWMA và thống kê sai số.

---

## 8. Batching: mô hình chi phí và ảnh hưởng độ trễ, buffer

### 8.1 Cái gì giảm, cái gì không

| Thành phần | Batch lớn hơn có giảm? | Vì sao |
|---|---|---|
| `c_f` tính trên mỗi mẫu | **Có** | chia đều cho `β` mẫu |
| `c_m` mỗi mẫu | **Không** | vẫn phải parse/validate/mã hoá/bind từng mẫu |
| Số transaction mỗi epoch | **Không** | mô hình đã là một transaction mỗi epoch |
| Số byte phải truyền | **Không** | `b_sample·n` không đổi |
| Độ trễ mẫu đầu | **Tăng** | phải chờ tới `β·T_sample` |

Vì vậy "batch lớn hơn" là đánh đổi, không phải cải thiện đơn điệu. Trần batch do hai thứ: `D_T` (mẫu cũ nhất không được trễ hơn hạn) và SRAM node (phải giữ `β` mẫu).

### 8.2 Trần batch và điều kiện hợp lệ

Với node `i`, `r_i` mẫu/s, `T_epoch`:

```text
β_0,i = r_i·T_epoch                    số mẫu một epoch
k_i                                    số epoch gộp (lease)
k_i^max = min( k_i^dead, k_i^sram, k_max )

m_i = ⌈β_0/β_max⌉                    số batch mỗi epoch ở baseline
S_i(k) = c_f·(k·m_i − ⌈k·β_0/β_max⌉)   [core·s TRÊN CẢ lease k epoch]
```

Trong bài toán con có một batch mỗi epoch (`k·β_0 ≤ β_max`), biểu thức rút gọn:

```text
S̃_i(k) = c_f·(1 − 1/k)          [core·s/epoch]
```

Công thức rút gọn này **chỉ đúng** khi `β_0 ≤ β_max` **và** `k·β_0 ≤ β_max`. Ngoài điều kiện đó phải dùng dạng đầy đủ có chi phí mở nhiều batch.

**Không có tuyên bố "batch tĩnh bị dominated".** Một câu như "lease thích ứng luôn tốt hơn batch cố định" **không** suy được từ `k_i* ≤ k_i^max`. Muốn phát biểu vậy phải chỉ định chính sách chọn `k` (ví dụ so `k_i = k_i^max` với một `k` cố định) và chứng minh cho đúng cặp đó. Điều proposal phát biểu hẹp hơn: trong bài toán con, `S̃_i` tăng theo `k` tới `k_i^max`; khi node và deadline đồng nhất, batch tĩnh chọn đúng hằng số có thể ngang bằng.

### 8.3 Ổn định của vòng lease–trả về

Proposal **không** có chứng minh ổn định cho vòng "hoãn → gộp → trả về → hoãn lại". Ba điều chưa được kiểm:

1. mẫu/công có bị đếm hai lần khi một batch bị tách hoặc trả về nhiều đợt;
2. `S_i(k)` là trung bình trên lease, không phải đỉnh từng epoch — dùng nó làm tiêu chí ổn định là trộn hai đại lượng;
3. pha và chu kỳ lease không đồng nhất giữa các node có thể tạo dao động đồng bộ.

Vì vậy **staggering** (lệch pha lease giữa các node) chỉ là **giả thuyết cơ chế**, cần ablation so với lease đồng pha. Nó không phải bảo đảm ổn định.

### 8.4 Không suy từ CPU sang end-to-end

Một biểu thức năng lực CPU cho lớp T **không** suy ra zero-loss hay bảo đảm end-to-end. Để gọi nó là service curve cần đủ: sàn khả thi không vượt ngân sách; lớp luôn backlogged; đã trừ blocking của section không preemptible; Lớp 2 không bỏ đói lớp đó; arrival và service cùng đơn vị và cùng mốc. Khi tổng sàn vượt `P`, các sàn bị thu nhỏ theo tỉ lệ và **không còn** bảo đảm riêng cho từng lớp — nên trong trường hợp đó không được trích dẫn bất kỳ service curve nào. Writer, uplink, buffer và ACK là bốn ràng buộc khác chưa nằm trong biểu thức CPU.

---

## 9. Thiết kế đánh giá

### 9.1 Nguyên tắc công bằng

Mọi baseline dùng cùng trace, ngân sách CPU, dung lượng node/kho dữ liệu/uplink, horizon, quy tắc drain, định nghĩa điểm thành công và utility. Mỗi baseline được tinh chỉnh trên workload validation tách khỏi test. Batch tĩnh được phép biết deadline và chu kỳ lấy mẫu để chọn batch hợp lý; điều nó không được phép làm là thay đổi batch theo từng node/thời điểm nếu đó chính là năng lực đang được kiểm tra.

Oracle joint trên instance nhỏ được phép biết trước toàn bộ trace; đây là baseline **non-causal**, không triển khai được. Khoảng cách với oracle chỉ có ý nghĩa cho instance/cấu hình cụ thể đã chạy.

### 9.2 Baseline

1. FIFO;
2. fixed-priority (tách riêng khỏi FIFO);
3. EDF/deadline-aware;
4. fair queue (DRR/WFQ) cộng command lane;
5. batch tĩnh với vài kích thước chọn trên validation;
6. adaptive batching nhưng không điều phối đa lớp;
7. credit/backpressure đồng phục;
8. greedy utility/cost trên một tài nguyên;
9. quota cứng đề xuất và biến thể work-conserving;
10. oracle joint exhaustive trên instance nhỏ.

Với cơ chế C, thêm ba biến thể V0/V1/V2 ở §7.4. V1 chỉ chạy trong test có giám sát và phải ghi rõ nó có thể làm trễ C theo thiết kế.

### 9.3 Workload

Bốn workload chính:

- **Tải gần ngân sách** — tổng cầu còn trong khả năng; kiểm nhánh không tranh chấp.
- **Burst đồng thời** — telemetry burst + query đắt + egress backlog, `U > 1` trong vài chục epoch.
- **Quá tải kéo dài** — `U > 1` hàng trăm epoch; báo đường cong mất mát, không hứa zero-loss.
- **Outage uplink** — `R_up` còn 20% trong 30 s; đo twin/state, thời gian history đứng và thời gian xả backlog.

Workload phải khai:

- tốc độ/độ dài burst, deadline từng lớp;
- **không có trọng số giữa lớp**; khai `V_k^off` (giá trị được chào) và cách quy đổi giá trị **trong** từng lớp (một mẫu, một byte, một query);
- tần suất query và command, phân bố chi phí query (đa số rẻ, đuôi đắt);
- hành vi ACK/loss;
- **hồ sơ command cho C**: đã chốt khai báo — `w_j` = 4/1/8 ms theo loại, `D_c = 1,0 s`, `D_c^gw = 0,8 s`, envelope `A_C(t) ≤ 10 + 2t`; danh sách này phải được thay bằng log cloud thật khi có.

**Cấu hình C đã chốt — khai báo, không phải đo.** Các giá trị này là quyết định thiết kế cho lần đánh giá đầu, phải được thay bằng log cloud thật khi có.

| Đại lượng | Giá trị | Cơ sở |
|---|---|---|
| `D_c` (cloud → node, đầu-cuối) | **1,0 s** | hạn nghiệp vụ cho setpoint/read-back; không phải hạn an toàn tính mạng |
| `D_c^gw` (gateway: nhận → publish + receipt bền) | **0,8 s** | 0,2 s còn lại cho uplink + node + ACK |
| Envelope đến | `A_C(t) ≤ B_C + λ_C·t`, `B_C = 10`, `λ_C = 2 /s` | sporadic-burst, không phải periodic |
| `w_j` theo loại | `SETPOINT` 4 ms, `READ_STATE` 1 ms, `CONFIG` 8 ms | worst-case CPU/command; mix 70/20/10 ⇒ `w̄_C = 3,8 ms`, `w_C^max = 8 ms` |
| `R_C` | **0,16 core** | công thức dưới; tính cả burst và arrivals trong cửa sổ deadline |
| `L_reclaim` thiết kế | **≤ 50 ms** | mục tiêu để đo, chưa đo |
| `T_state^max` (twin) | **1 s** | chặn staleness khi coalesce (§3.4) |

```
N_C^max = ceil(B_C + λ_C·D_c^gw) = ceil(10 + 2·0,8) = 12 command
R_C = max( 0,025·C_cpu ,  γ_C·N_C^max·w_C^max/(D_c^gw − L_reclaim^design) ),  γ_C = 1,2
    = max( 0,10 , 1,2·12·0,008/0,75 = 0,1536 )  →  0,16 core
```

Kiểm tra: nếu 12 command tệ nhất đều là `CONFIG`, công cần `12×8 ms = 0,096` core·s; năng lực theo thiết kế là `0,16·(0,8−0,05) = 0,12` core·s ≥ 0,096 ✓ (dư 25%). Tải trung bình với mix khai báo là `2·0,0038/0,16 = 0,0475` core, nhỏ hơn `R_C` ✓. Envelope `B_C=10`, `λ_C=2/s`, mix 70/20/10, `w_j` và các deadline trên đều là **giả định thiết kế cần thay bằng log cloud/đo CPU thật**; đây không phải profile vận hành đã xác nhận.

Hai lưu ý: (i) `internal/schedsim` hiện dùng `r_cmd = 0,10`; **0,16 là cấu hình đề xuất**, khác biệt phải khai khi so với M1; (ii) quét `R_C ∈ {0,10; 0,16; 0,50}` core, trong đó 0,50 là điểm căng (12,5% CPU) để xem lợi ích cho mượn có bão hoà; thêm ablation **`R_C = 0`** (C tranh như lớp thứ tư) làm đối chứng "không bảo vệ".

Ba tham số `ĉ_q`, `c_E`, `c_ctl` hiện **chưa đo**. Chúng phải được quét trên một dải minh bạch và kết luận báo như hàm của chúng; không chọn một giá trị tiện cho kết luận.

### 9.4 Chỉ số

- **Mục tiêu** — `X̃`, `s_k`, `ŝ_k` theo lớp, cùng `V_k`, `V_k^off`; `X*` legacy báo kèm khi cần đối chiếu M1.
- **Theo lớp** — throughput, độ trễ p50/p95/p99, deadline miss của T, E, Q tách riêng.
- **Command C** — latency p50/p95/p99 và max, deadline miss, số `C_OVERLOAD`.
- **Cho mượn / thu hồi** — `L_reclaim` p50/p99/max, công mượn theo lớp mỗi epoch, công suất C rảnh, số lần A8.
- **Công bằng** — `F_min`, Jain fairness, số epoch starvation.
- **Tồn đọng** — số lượng và thời gian tồn tại của `B_i`, `Q_i`, `U_i`, `F_i`.
- **Nguyên nhân không thành công** — deferred, rejected, expired, shed, lost tách biệt kèm lý do.
- **Ràng buộc** — số `VIOLATION` theo lớp/ràng buộc; số lần buffer vượt ngưỡng; số epoch bất khả thi.
- **Uplink** — tốc độ commit sau drain, `R_hist`, `R_twin`, thời gian history đứng.
- **Chi phí scheduler** — CPU/độ trễ của chính thuật toán, sai số ước lượng cầu, phần quota cấp nhưng không dùng, sai lệch của phân rã so với oracle nhỏ.
- **Ổn định** — số lần vào/ra Lớp 2 mỗi phút, độ nhạy với hysteresis.

**Mục tiêu `X̃` — định nghĩa và vì sao không có trọng số.** Gọi `V_k` là utility của lớp `k` đã đạt điểm thành công và `V_k^off` là utility **được chào** của cùng lớp trên cùng horizon, cùng tập job đến:

```text
s_k = V_k / V_k^off        ∈ [0,1]     tỉ lệ giá trị đã phục vụ đúng hạn
X̃   = (1/3)·(s_T + s_E + s_Q)          [—]
```

Nhân `u_j` của một lớp với hằng số bất kỳ thì `s_k` **không đổi**, nên không cần — và không được — chọn trọng số giữa lớp. Chỉ so sánh **trong cùng lớp** mới cần giá trị, và ở đó giá trị có nghĩa vật lý: một mẫu được commit, một byte history được commit, một query được trả lời đúng hạn. `X̃` là mục tiêu chính; `X*` legacy (trọng số 1 / 0,02 / 400) chỉ để nối tiếp M1 và **không** so sánh được với `X̃`.

Khi CPU là ràng buộc duy nhất và công phục vụ tỉ lệ với `f_k`, bước 2 ở §7.2 cho `s_k` bằng nhau cho mọi lớp và `X̃` đúng bằng tỉ lệ chung đó — nên quy tắc chia **chính là** mục tiêu, không phải heuristic phụ. Hai cơ chế duy nhất được phép làm lệch là sàn deadline và chống đói, và cả hai đều làm `X̃` giảm; vì vậy tỉ giá `ΔX̃ / Δmiss` là đại lượng **đo được**, trả lời định lượng cho "sàn hạn đáng bao nhiêu".

**Đẳng thức công hữu ích — invariant, không phải lời giải thích.** Trong mô hình, khi chỉ ràng buộc CPU lớp là binding, `Σ_k served_k = Σ_k min(f_k·T_epoch, demand_k)` và `idle = Σ_k max(0, f_k·T_epoch − served_k)`. Đây là kiểm tra kế toán cho harness và oracle nhỏ. Nó **không** đúng khi writer/uplink/hàng đợi binding, và **không** được dùng để tự giải thích chênh lệch `X*` hay kết luận lỗi implementation khi chưa audit mã và chạy lại.

Mọi báo cáo năng lực phải nêu nhánh chặn; mọi so sánh scheduler phải dùng cùng điều kiện writer và báo slack writer theo phân vị. Fairness không được dùng để che `X̃` giảm; `X̃` cao không được dùng để che một lớp bị đói — vì vậy luôn báo `s_k` cạnh `X̃`.

### 9.5 Sáu mức xác minh

| Mức | Nội dung | Điều có thể kết luận |
|---|---|---|
| **M0** | Đặc tả, invariant, build/test, tính lặp lại | Mã/mô hình đáp ứng invariant đã kiểm trong phạm vi test cụ thể. **Không** kết luận policy tốt hơn. |
| **M1** | Simulator rời rạc và oracle nhỏ | So sánh policy trên trace/cấu hình tổng hợp cụ thể; gap oracle chỉ cho instance đó. |
| **M2** | Tích hợp SQLite, MQTT/TLS, broker, ACK stub | Đường publish → application-level ACK → xóa pending row chạy trong test đã mô tả. **Không** chứng minh cloud commit. |
| **M3** | Hardware-in-the-loop: node, gateway, backend thật | Kiểm đường thật, sequence/idempotency, ACK chỉ sau commit nếu có claim commit. |
| **M4** | Scale bằng nguồn phát tải logic | Đường cong metric theo số luồng và `N_supported^tested` trong profile/môi trường/repetition đã thử. Không gọi luồng logic là node vật lý. |
| **M5** | Baseline suite × workload suite trên testbed | Bằng chứng cần thiết để đánh giá giả thuyết scheduler; M0–M2 không thay thế. |

`N_supported^tested(P,S,E,R)` là mức lớn nhất trong tập quy mô `N_test`, profile `P`, môi trường `E` và repetition `R` đã thử mà **mọi** SLO đăng ký trước `S` đều đạt:

```text
N_supported^tested(P,S,E,R) = max { n ∈ N_test : ∀r ∈ R, m_{P,n,E,r} ⊨ S }
```

Đây không phải công suất cực đại toàn cục và không được ngoại suy sang quy mô chưa đo.

**Giao thức chạy tối thiểu:** mỗi điểm dữ liệu gắn revision, config, trace, seed, số repetition, horizon và drain; mọi baseline chạy đúng cùng bộ đó; kết quả cũ không bị ghi đè khi chạy lại; chênh lệch được truy nguyên theo revision/config thay vì chọn lần chạy đẹp.

---

## 10. Bằng chứng hiện có, giới hạn, rủi ro và kế hoạch

### 10.1 Trạng thái bằng chứng

| Nội dung | Nhãn | Ghi chú |
|---|---|---|
| Chi phí thành phần trên Jetson | **[Đ2]** | Báo cáo trong bản kiến trúc; chưa đối chiếu raw log |
| Build/vet/test/race/cross-build | **[Đ3]** | Đã chạy lại trên laptop ở lượt rà soát trước |
| M1 burst, oracle nhỏ | **[Đ2]/[Đ3]** | Một instance xác định theo cấu hình; không phải repetition ngẫu nhiên |
| M2 testbed với ACK stub | **[Đ2]** | Application-level ACK, không phải commit cloud |
| Cho mượn suất C, `L_reclaim` | **[Đ4]/[Đ5]** | Cơ chế đề xuất; chưa triển khai, chưa đo |
| M3–M5, baseline suite, `N_supported` | **[Đ5]** | Chưa chạy |

### 10.2 Chi phí thành phần **[Đ2]**

Các số ở §4.3. Nhấn mạnh ba điều: (i) `15,6×` là trần mô hình tuyến tính, không phải trần thực; (ii) tỷ lệ đo trực tiếp `β=1 → β=100` là `9,97×`; (iii) khuếch đại hiệu dụng `2,34×` vì writer chặn sớm. Đuôi `fsync` trên SD (p99 220,8 ms ở `β = 50`) nghĩa là không được dùng p50 để che rủi ro đuôi.

Các lần đo tiếp theo cần: NIC thật thay loopback, C API SQLite thay `database/sql`, tải kéo dài/nhiệt, và biến thiên thiết bị.

**Cập nhật trong lượt hiện tại:** các số chi phí ở §4.3 đã được **chạy lại trên Jetson** với artifact tái lập được, nhãn **[Đ1]**; xem `ARCHITECTURE-PAPER.md §9.2.1`. `c_f = 149,98 µs`, `c_m = 10,759 µs`, `s_f = 3,995 ms`, `s_m = 14,41 µs`, `X_writer ≈ 69 115 mẫu/s`. Stall p99 ở `β=50` đo được 7–42 ms, **không tái lập mức 220,8 ms** của hồ sơ cũ. Phép thử tích hợp phân tán laptop–Jetson (hai đường MQTT tách biệt) ghi ở `ARCHITECTURE-PAPER.md §9.8.2`, nhãn **[Đ3]** — vẫn không phải đánh giá chính sách. `ĉ_q` (ba dạng query) và `c_ctl` cũng đã đo **[Đ1]** ở §9.2.1; `c_E` chỉ có cận trên bị nhiễm, vẫn chưa có số sạch. Lượt ép tranh chấp + outage ở §9.8.3 phát hiện `T_epoch` thực ~1,9 s thay vì 500 ms và `L_reclaim` 1 208 ms dưới tải — đây là lỗi implementation phải sửa trước M5, không được dùng làm bằng chứng cho cơ chế.

**So sánh simulator (M1, không phải M5):** `ARCHITECTURE-PAPER.md §9.9` và artifact `CLOUD-3-GATEWAY/measurements/m5-sim/`. Bốn baseline chốt × bốn workload, `X̃` đã sửa để tính cả mẫu rơi node. `quota` dẫn baseline tốt nhất 8,5–25,0 pp và không rơi mẫu; quét tải tới 7 900 mẫu/s/node, baseline rơi từ 300, `quota` không rơi nhưng `X̃` tụt dưới 0,95 từ 5 300. Kết quả này **không lật** bảng `X*` tiêu cực ở §10.4 (khác objective), và seed 1/seed 7 byte-identical nên **không có độ biến thiên** để thống kê.

**Cập nhật cuối — kết quả KHÔNG ủng hộ cơ chế:** `ARCHITECTURE-PAPER.md §9.10` mở rộng lên 13 policy (thêm BatchIT, backpressure, greedy density, static `β=1/20/100`, và ablation `fair_queue`) + điểm gãy từng policy, artifact `measurements/m5-full-20261123/`, chạy bằng `testbed/run-full-eval.sh`. `fair_queue` (bỏ sàn hạn + bỏ lease) **thắng `quota` 1,8–2,3 pp `X̃` trên mọi workload** và có điểm gãy utility cao hơn (5 300 so với 5 100). Nguyên nhân: lease hoãn làm ~9,5% mẫu chào vẫn nằm trong buffer lúc kết thúc, `s_T=0,905` dù `completion_T=1,000`. BatchIT/backpressure/greedy ngang FIFO. Phát hiện đó áp cho **`quota_legacy`**. Bản sửa (`ARCHITECTURE-PAPER.md §9.12`) đã sửa ba lỗi của `shouldDefer()` (sai đơn vị potential cost, thiếu utility vế lease, thiếu ràng buộc horizon+drain) mà **không đổi seed/workload/trọng số**: `X̃` tăng từ 0,955–0,961 lên 0,978–0,979, bằng `fair_queue`, `s_T` từ ~0,91 lên ~0,98, điểm gãy 5 100 → 5 300. Ba cổng đăng ký §9.11 đều PASS và được khoá bằng `go test ./cmd/eval -count=1`. Phạm vi thành công viết hẹp: **bản sửa không còn thua ablation và dùng ít CPU hơn 1–6%**, nhưng không vượt `fair_queue` về `X̃` và p99 T cao hơn (4–8 so với 1–2 epoch) — vẫn là M1, chưa M5.

**Kết luận cuối (§9.14):** cổng strict §9.13 — đăng ký trước đo, yêu cầu `quota` hơn `fair_queue` ≥0,01 `X̃` trong miền **có tranh chấp CPU** (các workload cũ dùng 4 core cho cầu ~0,03 core·s nên không tranh chấp, parity ở đó là giả tạo) — **trượt cả bốn workload**: `fair_queue` 0,978/0,979/0,978/0,933 so với `quota` 0,971/0,901/0,971/0,489. Đổi trọng số theo `X̃` (`quota_equal`) không cứu được vì sàn deadline chiếm ngân sách trước. Theo cổng quản trị §9.7, **hạ đóng góp 2 và 3** thành thiết kế/ablation; G1–G3 chỉ nói bản sửa không còn tệ hơn ablation ở miền không tranh chấp, không được dùng để tuyên bố thành công. Giữ đóng góp 1 và toàn bộ artifact tái lập. Không tune thêm để ép win.

**Chế độ node dị nhất (§9.15–§9.16):** thêm `NodeRates={100,400,800,1600}` và `NodeDT={4,8,12,16}` epoch — đúng điều kiện §6.4 nói per-node batching/lease mới có thể có ích — nhưng cổng strict vẫn trượt cả bốn workload: `fair_queue` 0,896/0,886/0,890/0,885 so với `quota` 0,569/0,520/0,522/0,533 (artifact `measurements/m5-het-20261123/`). `quota_gap` lại bằng hệt `fair_queue`. Khác với miền đồng nhất (trượt do chạm trần CPU/`β_max`), đây là do **lease trong simulator không có giá trị vật lý** (không đổi SRAM, không đổi radio, không đổi chi phí thu hồi trên node). Muốn kiểm lại giả thuyết lease bắt buộc phải có **ESP32 thật cho M3**; chưa có thì giữ nguyên quyết định hạ đóng góp 2/3.

**Tích hợp ba máy (§9.8.4) [Đ3]:** laptop phát tải node giả lập qua broker TLS hai cổng `:8883`/`:8884`, Jetson chạy gateway đầy đủ, homeserver chạy backend stub **commit SQLite xong mới ACK**. Lượt nhỏ: 4 800 mẫu → 440 batch commit, 374 dòng ledger xoá, `commit_ms` p95 2,42 ms, `L_reclaim` 0,037 ms. Lượt ép tranh chấp/outage: 100 680 mẫu, 19 190 bỏ do outage, 6 001 batch commit, `L_reclaim` 434 ms dưới tải, CPU X ~30% epoch. Artifact `measurements/e2e-3host-{small,contention}-clean/`, script `testbed/run-e2e-three-hosts.sh`. ACK là của stub, chứng minh đường dẫn commit→ACK chứ không phải commit của backend thật; vẫn M2, chưa M3.

**Quét `β_max` (§9.17–§9.18):** cổng strict đăng ký trước đo, `β_max∈{20,50,100,200,500}` trên node dị nhất CPU-limited, artifact `measurements/m5-beta-20261123/`. B1 trượt ở cả năm điểm; `X̃(fair_queue)` hằng 0,885–0,896 còn `quota` tụt từ 0,565–0,658 xuống 0,403–0,413 khi `β_max` tăng. Đây là giới hạn cuối của simulator: mọi sửa lỗi/tham số đã thử đều không có win strict, nên giữ nguyên hạ đóng góp 2/3; cần ESP32 cho M3 mới kiểm lại được giả thuyết lease.

**Biến thể cuối (§9.19–§9.20):** lease chọn lọc theo node (chỉ hoãn node có tốc độ ≤ trung vị và deadline ≥ trung vị) cải thiện so với `quota` (+0,3 đến +9,9 pp `X̃`, `s_T` cao hơn `fair_queue` ở ba workload, rơi mẫu ít hơn) nhưng vẫn thua `fair_queue` 24–35 pp `X̃`; cổng L1 trượt. Theo điều kiện đã đăng ký, dừng thử simulator, giữ nguyên hạ đóng góp 2/3; cần ESP32 cho M3.

**Sửa lỗi urgent (§9.21–§9.22):** `demandOf` trước đó đánh dấu **toàn bộ backlog** là urgent chỉ vì chunk cũ nhất sắp trễ; đã sửa thành chỉ chunk cũ nhất. `s_E`/`s_Q` của `quota` phục hồi về đúng mức `fair_queue` (0,9565/1,000), khoảng cách `X̃` thu hẹp từ 24–35 pp xuống 0,5–0,8 pp (`quota_selective` còn 0,01–0,24 pp). Đây là tiến triển implementation thật nhưng cổng strict U1 vẫn trượt, nên không tính win; giữ kết luận hạ đóng góp 2/3, cần ESP32 cho M3. Artifact `measurements/m5-urgentfix-20261123/`.

**Kết quả cuối (§9.27–§9.30) — win strict:** thêm semantics `LATEST` và coalesce (`ARCHITECTURE-PAPER.md §9.29`, artifact `measurements/coalesce-20261124.csv`, test `TestFairCoalesceGate`). Trong chế độ E-dominant có 50% luồng LATEST, `fair_coalesce` vượt `fair_queue` **+7,22 / +8,03 / +8,61 / +7,50 pp `X̃`** trên bốn workload; `COALESCED` 16–21, `LOST=0`, rơi node và p99 T bằng nhau. Cổng F1–F3 đã đăng ký trước khi chạy xác nhận đều PASS. Đây là win strict đầu tiên, thoả §9.7: đóng góp 2 được **định nghĩa lại** thành cấp phát nhận biết ngữ nghĩa (không phải lease); đóng góp 3 (lease/sàn) vẫn hạ. Kết quả là M1 simulator, chưa có backend thật/LATEST có version thật.

**Kiểm toán simulator (§9.23–§9.24):** sửa ràng buộc drain của lease để tính cả mẫu đến mới trong `k` epoch — artifact `measurements/m5-drainfix-20261123/`. `quota` hội tụ về `fair_queue` (0,8853 = 0,8853 ở quá tải; hiệu ≤0,23 pp ở các workload khác), không phải do tham số mà do cơ chế: `X̃` tính mọi mẫu chào, CPU-limited không có công dư để lease giải phóng, ràng buộc drain đúng loại bỏ hầu hết lease. Muốn giả lập pass phải mô hình hoá chi phí radio/SRAM thật và độ trễ thu hồi có thật — tức M3 với ESP32. Chưa có thì giữ §9.7.

### 10.3 M0–M2 **[Đ3]/[Đ2]**

Theo bản kiến trúc, trên checkout được kiểm tra:

- `go build`, `go vet`, `go test ./...`, `go test -race ./...` đều PASS;
- **164** test cấp cao nhất trong **5** package có test (xác nhận bằng `go test -json`: **343** sự kiện `run`, 164 top-level);
- **48** tệp Go, **15 175** dòng trong `src` (đếm tại thời điểm rà soát);
- cross-build arm64 PASS, nhưng **chỉ** xác nhận build — không xác nhận artifact, linkage hay runtime trên Jetson;
- M1 burst tái lặp đúng số trong bảng; SHA-256 của JSON stdout giống nhau ở hai lần chạy **trên laptop**: `cea293e7394281de66aea66dd2535cb737c9c93b76769061d7d3f2266bd43985`; oracle nhỏ: `35d9a7986a6c844170358f3bd373461d9c28aac749b5c4c762a5a9c6354ed34c`. Log Jetson chỉ có digest rút gọn và chưa xác minh lại, nên **không** dùng cặp này để khẳng định hai ISA cho kết quả giống nhau;
- M2 testbed chạy lại thành công trên laptop: **20/20** batch ACK từ stub, `pending`/`quarantined` rows = **0**.

Một lần suite có timeout 5 s ở `TestRunSignalShutdownPreservesPendingAndReopens`; test chạy riêng PASS và hai lượt suite sau đó PASS. Không quy nguyên nhân.

Các invariant chỉ được bảo đảm cho test/config/policy/epoch đã thực thi, không phải mọi trạng thái hay workload.

### 10.4 M1 burst và kết quả bất lợi

Burst seed 7 **[Đ2]**, một instance xác định duy nhất theo cấu hình (seed không sinh arrivals):

| Policy | `X*` | Job hoàn tất | T hoàn tất | Mẫu rơi ở node | Violation |
|---|---:|---:|---:|---:|---:|
| EDF | 393 876,8 | 117 | 87 | 19 000 | 0 |
| FIFO | 394 368,3 | 120 | 87 | 19 000 | 0 |
| Fixed-priority | 393 385,3 | 114 | 87 | 19 000 | 0 |
| Quota | 391 532,2 | 73 | 39 | 4 000 | 0 |
| Quota-WC | 388 514,2 | 86 | 52 | 4 000 | 0 |

Các số `X*` trong bảng là **legacy**: chúng dùng trọng số 1 mỗi mẫu T, 0,02 mỗi byte E, 400 mỗi query Q, và được chạy bằng policy có `w_k` = mật độ utility. Quy tắc chia hiện hành là **chia theo cầu** (§7.2) và mục tiêu hiện hành là `X̃` (§9.4), nên bảng này **không** phải kiểm chứng cho quy tắc hiện tại và không so sánh được với `X̃`; nó được giữ nguyên vì là kết quả lịch sử, không phải vì nó ủng hộ hay phản đối thiết kế nào.

Đọc bảng này cho đúng:

- **Quota thua cả ba baseline về `X*`**: thấp hơn FIFO 0,72%, EDF 0,60%, fixed-priority 0,47%. Đây là kết quả **bất lợi** cho đóng góp 2 và phải giữ nguyên.
- Quota giảm mẫu rơi ở node từ 19 000 xuống 4 000 (**−78,95%**) nhưng vẫn thua `X*`. Nghĩa là "giảm mất mát ở node" không tự động là "tăng utility hữu ích" — đúng lý do phải đo theo lớp chứ không chỉ đếm drop.
- Nguyên nhân drop đã được kiểm bằng **đếm chẩn đoán theo đúng arrival/retention transitions** của cùng trace **[Đ3]** (test tạm, đã xoá sau khi đếm; không còn artifact): **toàn bộ** 19 000 và 4 000 mẫu là overflow buffer node; retention drop = **0**. Vì vậy bảng ghi "(overflow buffer node)", không phải "(overflow/retention gộp)".
- Quota-WC hoàn tất nhiều job hơn quota (86 so với 73) nhưng `X*` **thấp hơn 3 018,0** (0,77%). Nguyên nhân **chưa xác định**. Không được quy kết đơn giản cho "CPU quota rỗi".
- Lý do kỹ thuật khiến không thể quy kết: trong checkout được kiểm tra, `redistribute()` chỉ đổi `Decision` (thêm yêu cầu phục vụ) nhưng `ApplyEpoch()` vẫn enforce quota T/E/Q ban đầu. Nên `quota_wc` **không thực thi đúng** đặc tả work-conserving. Số liệu lịch sử được giữ, nhưng nó **không** phải phép đo nhân quả của "giá idle quota". Đây là phát hiện về implementation, không phải kết luận về chính sách.

Oracle nhỏ **[Đ3]**: `X*` = 414; quota 413; FIFO 410. Đây là instance hai node được vét cạn, non-causal, không phải kết quả tổng quát.

M2 **[Đ2]**: Mosquitto/TLS + `cmd/ackstub`; mọi ACK là application-level ACK của stub. Không có bằng chứng cloud lưu bền.

### 10.5 Chưa có

- Đánh giá tích hợp M3–M5; ESP32 thật trong testbed; backend có commit bền.
- Suite baseline × workload đầy đủ; `N_supported`; hero figure.
- Đo đủ `ĉ_q`, `c_E`, `c_ctl`, `g_i`, writer slack ở cấu hình đánh giá.
- Triển khai và đo cơ chế C: V0/V1/V2, `L_reclaim`, `L_np`, `L_chk`; đối chiếu `w_j`/`D_c` đã khai với log cloud thật.
- Hồ sơ cross-ISA đầy đủ (revision, digest SHA-256, JSON thô) và runtime trên thiết bị đích.

Vì vậy proposal **không** trình bày scheduler như đã chứng minh hiệu quả.

### 10.6 Rủi ro

| Rủi ro | Vì sao quan trọng | Cách xử lý |
|---|---|---|
| Baseline đơn giản ngang bằng | Giả thuyết novelty có thể không đứng | Ngưỡng 95% đăng ký trước; giữ kết quả bất lợi; hạ claim nếu cần |
| CPU không phải nút thắt | Writer/uplink/query estimate có thể chi phối | Báo nhánh chặn và writer slack; không loại cấu hình sau khi thấy kết quả |
| `ĉ_q`, `c_E`, `c_ctl` chưa đo | Ước lượng sai làm quota sai | Đo riêng, báo phân bố, quét dải nhạy cảm |
| Chi phí hoàn trả khó định lượng | Thuật toán thành nhiều tham số tuỳ tiện | Đo tác động deadline và burst trả về; nếu không, dùng cận dưới minh bạch |
| Điều kiện an toàn chỉ ở dạng ký hiệu | `W_buf`, `S_TE` chưa cho bảo đảm kiểm được | Không gọi là bảo đảm; lượng hoá trước khi phát biểu zero-loss |
| Giá trị **trong** lớp khác nhau (một mẫu vs một byte) | Ảnh hưởng `V_k`, nên ảnh hưởng `s_k` của lớp đó | Khai quy đổi trong lớp trước test; quét độ nhạy trong lớp; không đổi giữa chừng |
| ACK không đồng nghĩa commit | Dễ phóng đại mức tích hợp | M2 chỉ là ACK stub; chỉ M3 mới xác nhận commit |
| Một seed gây hiểu lầm | Variance/lựa chọn workload đổi thứ hạng | Workload suite, repetition đăng ký trước, tách validation/test, giữ run cũ |
| Phân rã hai lớp mất chất lượng | Là heuristic | So oracle nhỏ, ngưỡng 10% |
| Cho mượn C làm trễ command | Đây là rủi ro an toàn, không chỉ hiệu năng | V0/V1/V2; đo `L_reclaim`; nếu vượt `D_c` ở đuôi thì hạ xuống best-effort có báo cáo |

### 10.7 Kế hoạch

**A — Chốt đặc tả và tái lập hồ sơ.** Xác nhận revision; lưu lệnh/config/log/digest; kiểm invariant và oracle; kiểm `quota_wc`. *Cổng:* mỗi kết quả M0–M1 gắn revision/config/artifact; chênh lệch quota-WC mô tả đúng mức bằng chứng.

**B — Hiệu chuẩn.** Đo `ĉ_q`, `c_E`, `c_ctl`, `g_i`, writer/CPU trên cấu hình đánh giá (p50/p95/p99, tải dài). Chốt workload, utility, buffer, arrival envelope. *Cổng:* mọi đầu vào chính có phép đo hoặc dải giả định khai báo.

**C — Simulator và so sánh M1.** Cố định bốn workload và baseline suite; tách validation/test; chạy cùng trace/config; lưu queue state, CPU cấp/thực dùng, miss, ACK, loss reason; chạy oracle nhỏ và tính gap. *Cổng:* quyết định theo điều kiện bác bỏ; giữ kết quả bất lợi.

**D — C: V0/V1/V2.** Dùng cấu hình đã chốt ở §9.3 (`R_C = 0,16`, `D_c = 1 s`, envelope `10 + 2t`, `w_j` theo loại) và đối chiếu với log cloud thật khi có; triển khai grant revocable, safe point, thu hồi theo sự kiện; đo `L_reclaim`, `L_np`, `L_chk`, C latency/miss, công mượn, `X̃` và `s_k` theo lớp; kiểm reclaim dưới `fsync` SD, lock outbox, query SQLite dài. *Cổng:* nếu `L_reclaim` vượt ngân sách gateway `D_c^gw = 0,8 s` ở đuôi, hạ phát biểu xuống best-effort.

**E — M3 hardware-in-the-loop.** Tối thiểu ba node thật, gateway, backend thật; kiểm lease/credit, sequence, duplicate/idempotency, reboot/recovery, giới hạn SRAM; ACK chỉ sau durable commit nếu có claim commit; tách đo loopback khỏi NIC thật.

**F — M4/M5.** Chốt trước profile, SLO, `N_test`, repetition, drain, môi trường; load generator riêng cho logical source; chạy baseline × workload trên cấu hình phù hợp; báo `N_supported^tested` đúng giới hạn; tạo figure outage gồm twin/state và history. *Cổng hoàn tất:* kết luận về đóng góp 2/3 dựa trên M5; nếu baseline ≥ 95%, rút claim tương ứng.

### 10.8 Kết quả kỳ vọng

Proposal không cam kết trước rằng thuật toán sẽ thắng. Kết quả hữu ích có thể là:

1. bản đồ thực nghiệm cho biết batching chuyển nút thắt CPU sang writer/uplink ở ngưỡng nào trên thiết bị đã đo;
2. bằng chứng định lượng cho **hoặc chống lại** việc cấp CPU theo lớp so với baseline mạnh;
3. đo được chi phí trì hoãn/lease và biết khi nào batch tĩnh là đủ;
4. đặc tả rõ cách ACK, backlog, commit và điểm thành công ảnh hưởng kết quả;
5. profile tải/SLO có `N_supported^tested` tái lập, không tuyên bố công suất ngoài tập đo;
6. đo được cái giá và lợi ích của việc cho mượn suất command, kèm `L_reclaim` — kể cả khi kết luận là "không nên cho mượn";
7. nếu giả thuyết bị bác bỏ, một kết luận âm có ích: trong miền workload/thiết bị đã thử, baseline đơn giản đạt gần bằng cơ chế phức tạp hơn.

Đóng góp chính chỉ được nhận nếu M5 chứng minh lợi ích dưới điều kiện công bằng — không phải vì thuật toán có nhiều thành phần, hay vì M0–M2 pass.

---

## 11. Tổng quan nghiên cứu liên quan

### 11.1. Điện toán biên và quản lý tài nguyên

Các tổng quan về lập lịch biên thường đặt bài toán trong một hệ nhiều thiết bị và nhiều máy chủ biên: quyết định công việc nào chạy cục bộ, offload tới edge/cloud nào, đặt dịch vụ ở đâu, rồi phân bổ CPU, băng thông và năng lượng. Luo và cộng sự hệ thống hóa các hướng offloading, resource allocation và resource provisioning; Zhang và Debroy phân loại thêm các cách tối ưu truyền thống và học máy trong quản lý tài nguyên điện toán biên di động (mobile edge computing, MEC) [1], [2]. Đây là nền quan trọng để xác định tài nguyên và mục tiêu đa chiều, nhưng đối tượng chính thường là lựa chọn hoặc chia sẻ tài nguyên giữa các thiết bị/nút edge, không phải phân xử CPU còn lại giữa các pipeline đang đồng trú trên một gateway cố định.

Mutichiro và cộng sự so sánh các chính sách service-time scheduling để đặt container/pod lên các node trong một IoT-edge cloud cluster, với mục tiêu QoS và utilization [3]. Đây là đối chiếu hữu ích về lập lịch tài nguyên edge, nhưng vẫn là placement trên cụm node/container, không phân xử CPU giữa pipeline T/E/Q trên một gateway đơn. Trong đề tài này, T đã được sinh tại node và gateway cần quyết định xử lý/hoãn nó; E, Q và một phần C cùng tranh CPU trên chính gateway. Không có lựa chọn thêm máy chủ MEC hay autoscaling để hấp thụ burst; vì vậy offloading là tham khảo về phân bổ tài nguyên/liên kết, không phải câu trả lời trực tiếp cho điều phối CPU nội bộ gateway.

### 11.2. Lập lịch deadline, mức ưu tiên và tính công bằng

Các nghiên cứu lập lịch edge gần đây xét deadline trong những kiến trúc cụ thể thay vì chỉ dựa vào thứ tự ưu tiên. Röbert và cộng sự khảo sát lập lịch cho ứng dụng thời gian-thực ở edge qua offloading và đánh giá thực nghiệm, qua đó cho thấy độ trễ phụ thuộc cả nơi thực thi lẫn đường chuyển tác vụ [4]. Trong đề tài này EDF (earliest-deadline-first, phục vụ job có hạn gần nhất trước), FIFO và fixed-priority là các baseline. C có suất CPU được bảo vệ riêng; phần suất C rảnh có thể được T/E/Q mượn bằng grant có thể thu hồi khi command đến. Cơ chế này không phải bảo đảm deadline cứng: cần đo `L_reclaim` và xét blocking không-preemptible. DaSLA, một poster SEC 2025 về serverless đa tenant ở edge, kết hợp EDF, phân tích demand-bound online và Sliding Window Server để hướng tới deadline cùng reservation theo tenant [5]. Đây là đối chiếu mới cho deadline-aware scheduling tại edge, nhưng phạm vi serverless/tenant và bằng chứng dạng poster ngắn không chứng minh deadline của C trên gateway này; proposal chỉ nên dùng như đối chiếu, không mượn bảo đảm của hệ khác.

Fair queueing cần được phân biệt rõ với chia CPU. HLS hiện thực chia công bằng max-min theo phân cấp (hierarchical max-min fairness) cho băng thông liên kết như một bộ lập lịch gói (packet scheduler) trong Linux, hỗ trợ tốc độ tối thiểu và cô lập giữa các lớp, đồng thời đánh giá overhead của scheduler [6]. Đây là nền tốt cho baseline fair-share và cho ngôn ngữ về fairness; nhưng một luồng gói được cấp băng thông không phải một lớp job được cấp CPU. Với T/E/Q, công việc mỗi job khác đơn vị và có thể đồng thời bị giới hạn bởi writer, bộ đệm hay uplink. Vì vậy kết quả fair queueing mạng không tự tạo ra service guarantee cho CPU scheduler.

JANUS là đối chiếu mới và gần hơn ở cấp luồng IoT: hệ thống dùng hàng đợi nhiều mức theo độ nhạy trễ và phân bổ băng thông đầu ra của edge node theo nhu cầu ứng dụng [7]. Nó xử lý các luồng dữ liệu edge với ràng buộc latency, nhưng tài nguyên phân bổ chính là băng thông truyền, không phải CPU giữa ingest, egress và query trên một gateway; do đó đây là đối chiếu ở tầng mạng, không phải bằng chứng cho hiệu quả của scheduler CPU đề xuất.

Một hướng gần hơn với lớp query là Bouncer của Xu và Colmenares: đây là kiểm soát tiếp nhận (admission control) cho các hệ thống dữ liệu trực tuyến, ước lượng phân vị thời gian phản hồi của query để nhận/từ chối sớm theo mục tiêu mức dịch vụ (service-level objective, SLO) từng nhóm, và bổ sung cơ chế tránh starvation (không để một nhóm query bị bỏ đói) [8]. Bouncer liên quan trực tiếp tới Q và là baseline/ý tưởng tham khảo cho quyết định nhận hoặc từ chối query theo ước lượng thời gian phản hồi; không gán cho nó cơ chế tách query. Phạm vi của nó tập trung vào admission và mục tiêu response-time của query, không đồng phân bổ CPU cho telemetry ingest, egress lịch sử và query trên gateway IoT.

### 11.3. Batching và xử lý dữ liệu tại edge

Batching gom nhiều item vào một lần xử lý để cân bằng chi phí thực thi với thời gian chờ đủ batch. BatchIT của Wang và cộng sự là nghiên cứu gần trực tiếp: middleware stream-processing tại edge định cỡ batch theo năng lực worker, hồ sơ xử lý và ràng buộc độ trễ đầu-cuối của các workflow IoT; hệ thống còn lập lịch worker theo deadline gần nhất và điều chỉnh khi workload thay đổi [9]. Bài báo mô tả triển khai trên một hệ thống campus và so sánh với các cách không batch, micro-batching và EdgeWise. Đây là bằng chứng rằng batching thích ứng và lịch worker ở edge đã được nghiên cứu; do đó proposal không nhận batching hoặc “batch size động” tự thân là mới.

Tuy vậy, BatchIT tối ưu batch/operator trong workflow xử lý stream, tập trung vào throughput, latency/SLA và giới hạn bộ nhớ của pipeline. Đề tài đặt câu hỏi khác: sau khi tính overhead X, nên chia CPU giữa T/E/Q thế nào khi C có phần bảo vệ; lợi ích batching dừng ở đâu khi SQLite writer hoặc uplink đã chặn; và việc hoãn tại node tạo chi phí hoàn trả ra sao. Batching có thể giảm phần chi phí cố định mỗi lần xử lý nhưng không chứng minh rằng một scheduler đa lớp tốt hơn. Nó cũng có thể tăng thời gian chờ và backlog, như chính đánh đổi batching-delay/SLA trong BatchIT cho thấy. Tài liệu cấu hình producer Kafka mô tả gom dữ liệu và buffering ở tầng sản phẩm [10]; đây không phải nghiên cứu về chính sách phân chia CPU gateway và không được dùng để khẳng định một mức giảm CPU cụ thể cho đề tài.

### 11.4. Backpressure, admission control và overload control

Các công trình overload control xử lý tình huống yêu cầu vượt năng lực bằng điều tiết tiếp nhận, tốc độ hoặc loại tải, nhưng phạm vi triển khai rất quan trọng. Chuẩn MQTT 5.0 có trường Receive Maximum để giới hạn số thông điệp publish ở mức QoS (quality of service, chất lượng dịch vụ) 1/2 đang được xử lý đồng thời trên một kết nối; đây là flow control ở giao thức, không phải quota CPU hay xác nhận cloud đã commit [11]. Một nghiên cứu cloud–edge MQTT gần đây thiết kế lịch thông điệp cho subscriber tại edge và cơ chế cấp phát bộ nhớ cho broker cloud, nhằm giảm trễ do nghẽn cục bộ và dấu chân bộ nhớ broker [12]. Đây là đối chiếu trực tiếp về lịch thông điệp MQTT, nhưng không phải cơ chế credit/backpressure để phân bổ CPU trên một gateway. Trong phạm vi nguồn đã kiểm tra metadata và abstract/toàn văn ở lượt khảo sát này, chưa xác minh được nghiên cứu peer-reviewed 2018–2025 trực tiếp về credit/backpressure MQTT điều phối telemetry tại một gateway đơn. Vì vậy cần phân biệt lịch truyền MQTT, flow control giao thức và điều phối CPU.

Các nghiên cứu overload control gần đây tập trung vào microservices và hệ thống nhiều tầng. TopFull điều chỉnh admission rate theo đường thực thi API trong đồ thị microservices để tăng goodput theo SLO, đồng thời có thể phối hợp với autoscaler [13]. Rajomon dùng token/price để phối hợp rate limiting và load shedding dọc đồ thị lời gọi dịch vụ [14]. DRACO dùng phụ thuộc giữa application và datastore để chỉ loại request chạm vào datastore node quá tải [15]. Các công trình này cung cấp đối chiếu về admission và xử lý quá tải; tuy vậy, đơn vị request và kiến trúc nhiều dịch vụ/datastore khác telemetry đã sinh, còn gateway ở đây không có replica/autoscaling. DRACO cũng nhấn mạnh admission cần xét tài nguyên nghẽn cụ thể, không chỉ tổng tải.

Domański và cộng sự khảo sát AQM cho gateway IoT, phân lớp gói ưu tiên/không ưu tiên và điều tiết loại bỏ gói theo tình trạng hàng đợi [16]. Một nghiên cứu gateway IoT năm 2025 đề xuất điều khiển ổn định buffer với ngưỡng cố định, polling thiết bị và mở rộng ngang để giảm mất gói khi tải tăng [17]. Đây là đối chiếu gần về quá tải gateway, nhưng tập trung buffer/gói và điều tiết tải, không chia CPU T/E/Q hay mô hình hóa kho history bền và ACK commit. Bouncer tập trung admission query [8], không phân bổ CPU giữa ingest, egress và query.

Backpressure hoặc credit có thể làm chậm nguồn phát, còn admission control có thể từ chối việc mới; không phương thức nào làm biến mất backlog đã được nhận. Một nghiên cứu edge-IoT năm 2025 điều chỉnh thời điểm phục vụ tại node biên bằng mô hình hàng đợi G/G/1 và tác tử học tăng cường, qua đó xem xét trade-off giữa delay, biến thiên, mất mát và năng lượng [18]. Đây là đối chiếu có liên quan tới trì hoãn xử lý ở nguồn/edge, nhưng không giải bài toán chia CPU đa lớp tại gateway hay chi phí trả lại batch telemetry đã tích lũy. Nếu trì hoãn T ở node, mẫu vẫn chiếm SRAM và có thể quay lại theo batch lớn hơn, gần deadline hơn; nếu trì hoãn E, byte lịch sử vẫn chiếm storage/outbox và vẫn phải chờ uplink/ACK commit. Đây là lý do đề tài đưa chi phí hoàn trả vào giả thuyết, nhưng không tuyên bố khái niệm backpressure hay overload control là đóng góp mới. X cần được đo như chi phí điều tiết; chặn tải ở một hàng đợi cũng không tương đương với tăng CPU khả dụng.

### 11.5. Mô hình hàng đợi và giới hạn tài nguyên

Network calculus (phép tính mạng) là nền tảng kinh điển để biểu diễn lượng đến và lượng phục vụ rồi suy ra cận backlog/độ trễ khi các giả thiết tương ứng được thỏa mãn [19]. Trong đề tài, đây chỉ là khung định nghĩa câu hỏi về burst và service; nó không tự tạo ra cận cho hệ thống nếu chưa đo arrival envelope, service, blocking không-preemptible, độ trễ ACK và các ràng buộc hữu hạn.

Trong proposal, phải phân biệt ít nhất bốn tồn đọng: SRAM node, ledger/storage tại gateway, hàng chờ uplink và dữ liệu đã gửi nhưng chưa ACK commit. CPU backlog cũng là một lượng công riêng, không thể thay bằng số byte trong storage. Do đó một service curve CPU chỉ mô tả nhánh CPU dưới các điều kiện tương ứng; nó không chứng minh mẫu đã được SQLite ghi bền, uplink đã chuyển byte, hoặc cloud đã commit. Nếu writer, storage, SRAM hoặc uplink là nhánh chặn, tăng quota CPU không đảm bảo throughput đầu-cuối tăng. Mọi điều kiện backlog/delay trong nghiên cứu vì thế là giả thuyết cần lượng hóa và kiểm chứng, không phải guarantee được suy ra chỉ từ mô hình ký hiệu.

### 11.6. History, trạng thái mới nhất và độ mới dữ liệu

AoI (Age of Information, độ tuổi thông tin) đo thời gian từ lúc tạo bản cập nhật mới nhất đã tới đích; nó phù hợp với dữ liệu trạng thái cần tươi, nhưng không thay cho phép đo đầy đủ history. Khảo sát AoI của Yates và cộng sự tổng hợp các chỉ số, mô hình và phương pháp phân tích, giúp phân biệt freshness với các mục tiêu throughput và độ trễ [20].

Các công trình này cho thấy việc tối ưu freshness có thể khác với tối ưu throughput hoặc giữ toàn bộ dữ liệu. Nghiên cứu của Zhu, Gong và Chen ghép lịch truyền với tính toán tại MEC để tối thiểu hóa AoI trong mô hình status-update offline; kết quả phụ thuộc giả thiết thời gian truyền/tính toán và chính sách chờ [21]. Li và cộng sự xét dịch vụ query cho digital twin tại MEC, tối ưu đồng thời freshness theo AoI và độ trễ query được nhận; đây là đối chiếu mới cho tương tác freshness–query nhưng không thay thế yêu cầu giữ lịch sử telemetry [22]. Liên hệ với đề tài là E phải chia semantics: history cần giữ đủ thứ tự và không được coalesce chỉ vì cũ; latest-state/twin có thể thay thế bản cũ chỉ khi ứng dụng khai báo semantics đó. AoI có thể đánh giá độ tươi của nhánh trạng thái, nhưng không thể dùng để che mất history hoặc khẳng định dữ liệu đã commit. Các bài AoI/MEC về lịch truyền–tính toán cũng khác việc điều phối đồng thời T/E/Q/C/X trên một gateway.

### 11.7. Vị trí của đề tài và khoảng trống cần kiểm chứng

Các đối chiếu hệ thống chính ở đây tập trung vào công trình 2021–2025: resource scheduling ở edge/MEC [1]–[3], lập lịch deadline-aware [4], [5], fair-share băng thông và lịch luồng IoT [6], [7], admission query [8], batching edge/sản phẩm [9], [10], flow control giao thức và lịch MQTT cloud–edge [11], [12], overload control và điều tiết gateway/node edge [13]–[15], [16]–[18], cùng công trình AoI–MEC gần đây [21], [22]. Một số nguồn queueing/AoI cũ được giữ làm nền tảng khái niệm, không phải bằng chứng về tính mới. Vì vậy proposal không nhận các cơ chế riêng lẻ này là mới. Câu hỏi hẹp hơn là liệu một gateway đơn, CPU hữu hạn có thể đạt utility hữu ích tốt hơn baseline phù hợp khi cùng lúc (i) chia CPU chính giữa T/E/Q, (ii) bảo vệ C mà không tuyên bố deadline guarantee, (iii) tính overhead X, (iv) chọn trì hoãn/admission ở các tầng khác nhau và tính chi phí công việc quay lại, đồng thời (v) tách CPU khỏi writer, buffer/storage và uplink.

Đây là vị trí nghiên cứu và khoảng trống **cần kiểm chứng**, không phải khẳng định rằng chưa có công trình nào từng kết hợp các yếu tố đó. Các khảo sát MEC rộng không đồng nghĩa đã bao phủ cấu hình một gateway với node SRAM hữu hạn và một writer đơn; các bài overload microservices chủ yếu điều tiết request và tận dụng topology/autoscaling; BatchIT xét batching/operator trong stream workflow; AQM và fair queueing điều khiển gói/băng thông; AoI ưu tiên freshness của status. Bảng đối chứng và suite baseline của đề tài cần kiểm tra xem phân bổ CPU có đem lại lợi ích thêm sau khi đã cho batching, admission, backpressure và các giới hạn phi-CPU cơ hội công bằng.

Đặc biệt, C được xử lý như lớp bảo vệ/constraint, không đem đổi với utility T/E/Q và không được gọi là deadline-safe trước khi đo `L_reclaim`, blocking và hồ sơ arrival/work; X được tính vào ngân sách; mọi tuyên bố về throughput phải phân loại nhánh chặn CPU, writer, SRAM/storage hay uplink. Nếu baseline đơn giản đạt gần bằng hoặc phần lớn workload bị giới hạn bởi tài nguyên khác CPU, kết luận phù hợp có thể là mô hình hóa, đo đạc và ranh giới hiệu quả của scheduler — không phải tuyên bố thuật toán thắng.

### 11.8. Tài liệu tham khảo


[1] Q. Luo, S. Hu, C. Li, G. Li, and W. Shi, “Resource scheduling in edge computing: A survey,” *IEEE Communications Surveys & Tutorials*, vol. 23, no. 4, pp. 2131–2165, 2021. DOI: [10.1109/COMST.2021.3106401](https://doi.org/10.1109/COMST.2021.3106401).

[2] X. Zhang and S. Debroy, “Resource management in mobile edge computing: A comprehensive survey,” *ACM Computing Surveys*, vol. 55, no. 13s, art. 291, pp. 1–37, 2023. DOI: [10.1145/3589639](https://doi.org/10.1145/3589639).

[3] B. Mutichiro, M.-N. Tran, and Y.-H. Kim, “QoS-based service-time scheduling in the IoT-edge cloud,” *Sensors*, vol. 21, no. 17, art. 5797, 2021. DOI: [10.3390/s21175797](https://doi.org/10.3390/s21175797).

[4] K. Röbert, H. Bornholdt, M. Fischer, and J. Edinger, “Latency-aware scheduling for real-time application support in edge computing,” in *Proc. 6th International Workshop on Edge Systems, Analytics and Networking (EdgeSys ’23)*, 2023. DOI: [10.1145/3578354.3592866](https://doi.org/10.1145/3578354.3592866).

[5] E. Abbasov and G. Parmer, “Poster: Deadline-aware serverless SLAs for the multi-tenant edge,” in *Proc. 10th ACM/IEEE Symposium on Edge Computing (SEC ’25)*, 2025, art. 37, pp. 1–3. DOI: [10.1145/3769102.3774379](https://doi.org/10.1145/3769102.3774379). Poster ngắn; trích dẫn cho phạm vi/cơ chế, không xem là đánh giá đầy đủ.

[6] N. Luangsomboon and J. Liebeherr, “HLS: A packet scheduler for hierarchical fairness,” in *Proc. 29th IEEE International Conference on Network Protocols (ICNP)*, 2021, pp. 1–11. DOI: [10.1109/ICNP52444.2021.9651972](https://doi.org/10.1109/ICNP52444.2021.9651972).

[7] Z. Wen, R. Yang, B. Qian, Y. Xuan, L. Lu, Z. Wang, H. Peng, J. Xu, A. Y. Zomaya, and R. Ranjan, “Janus: Latency-aware traffic scheduling for IoT data streaming in edge environments,” *IEEE Transactions on Services Computing*, vol. 16, no. 6, pp. 4302–4316, Nov.–Dec. 2023. DOI: [10.1109/TSC.2023.3312131](https://doi.org/10.1109/TSC.2023.3312131).

[8] H. Xu and J. A. Colmenares, “Bouncer: Admission control with response time objectives for low-latency online data systems,” in *Proc. Companion of the 2024 ACM International Conference on Management of Data (SIGMOD ’24 Companion)*, 2024, pp. 400–413. DOI: [10.1145/3626246.3653384](https://doi.org/10.1145/3626246.3653384).

[9] G. Wang, R. Hildebrant, A. Chio, S. Mehrotra, and N. Venkatasubramanian, “BatchIT: Intelligent and efficient batching for IoT workloads at the edge,” in *Proc. IEEE/IFIP Network Operations and Management Symposium (NOMS)*, 2024, pp. 1–7. DOI: [10.1109/NOMS59830.2024.10575298](https://doi.org/10.1109/NOMS59830.2024.10575298).

[10] Apache Software Foundation, “Producer configuration: `batch.size`, `linger.ms`, and `buffer.memory`,” *Apache Kafka Documentation*, [online]. Tài liệu sản phẩm (không phải bài nghiên cứu); [documentation](https://kafka.apache.org/documentation/#producerconfigs).

[11] OASIS, *MQTT Version 5.0*, OASIS Standard, 7 Mar. 2019, §3.1.2.11.3 (“Receive Maximum”). Tiêu chuẩn giao thức (không phải bài nghiên cứu); [specification](https://docs.oasis-open.org/mqtt/mqtt/v5.0/os/mqtt-v5.0-os.html).

[12] Y.-H. Tseng, C. Wang, Y.-T. Wei, and Y.-T. Chiang, “Cloud-edge MQTT messaging for latency mitigation and broker memory footprint reduction,” *PeerJ Computer Science*, vol. 11, art. e2741, 2025. DOI: [10.7717/peerj-cs.2741](https://doi.org/10.7717/peerj-cs.2741).

[13] J. Park, J. Park, Y. Jung, H. Lim, H. Yeo, and D. Han, “TopFull: An adaptive top-down overload control for SLO-oriented microservices,” in *Proc. ACM SIGCOMM 2024 Conference*, 2024, pp. 876–890. DOI: [10.1145/3651890.3672253](https://doi.org/10.1145/3651890.3672253).

[14] J. Xing, A. Giannoukos, P. Loh, S. Wang, J. Qiu, H. M. Demoulin, K. Kallas, and B. C. Lee, “Rajomon: Decentralized and coordinated overload control for latency-sensitive microservices,” in *Proc. 22nd USENIX Symposium on Networked Systems Design and Implementation (NSDI)*, 2025, pp. 21–36. [USENIX proceedings](https://www.usenix.org/conference/nsdi25/presentation/xing).

[15] D. Cotroneo, R. Natella, and S. Rosiello, “DRACO: Distributed resource-aware admission control for large-scale, multi-tier systems,” *Journal of Parallel and Distributed Computing*, vol. 192, art. 104935, 2024. DOI: [10.1016/j.jpdc.2024.104935](https://doi.org/10.1016/j.jpdc.2024.104935).

[16] A. Domański, J. Domańska, T. Czachórski, J. Klamka, J. Szyguła, and D. Marek, “The IoT gateway with active queue management,” *International Journal of Applied Mathematics and Computer Science*, vol. 31, no. 1, pp. 165–178, 2021. DOI: [10.34768/amcs-2021-0012](https://doi.org/10.34768/amcs-2021-0012).

[17] H. Kuchuk, O. Mozhaiev, S. Tiulieniev, et al., “Devising a method for stabilizing control over a load on a cluster gateway in the internet of things edge layer,” *Eastern-European Journal of Enterprise Technologies*, vol. 2, no. 9 (134), pp. 24–32, 2025. DOI: [10.15587/1729-4061.2025.326040](https://doi.org/10.15587/1729-4061.2025.326040).

[18] V. Kovtun, “Decentralized queue control with delay shifting in edge-IoT using reinforcement learning,” *Scientific Reports*, vol. 15, art. 30845, 2025. DOI: [10.1038/s41598-025-13983-4](https://doi.org/10.1038/s41598-025-13983-4).

[19] J.-Y. Le Boudec and P. Thiran, *Network Calculus: A Theory of Deterministic Queuing Systems for the Internet*, Lecture Notes in Computer Science, vol. 2050. Springer, 2001. DOI: [10.1007/3-540-45318-0](https://doi.org/10.1007/3-540-45318-0).

[20] R. D. Yates, Y. Sun, D. R. Brown, S. K. Kaul, E. Modiano, and S. Ulukus, “Age of information: An introduction and survey,” *IEEE Journal on Selected Areas in Communications*, vol. 39, no. 5, pp. 1183–1210, May 2021. DOI: [10.1109/JSAC.2021.3065072](https://doi.org/10.1109/JSAC.2021.3065072).

[21] J. Zhu, J. Gong, and X. Chen, “Minimizing age-of-information with joint transmission and computing scheduling in mobile-edge computing,” *IEEE Internet of Things Journal*, vol. 11, no. 6, pp. 9444–9457, Mar. 2024. DOI: [10.1109/JIOT.2023.3323291](https://doi.org/10.1109/JIOT.2023.3323291).

[22] J. Li, S. Guo, W. Liang, J. Wu, Q. Chen, Z. Xu, W. Xu, and J. Wang, “AoI-aware, digital twin-empowered IoT query services in mobile edge computing,” *IEEE/ACM Transactions on Networking*, vol. 32, no. 4, pp. 3636–3650, Aug. 2024. DOI: [10.1109/TNET.2024.3395709](https://doi.org/10.1109/TNET.2024.3395709).
---

## Phụ lục A — Ký hiệu và đơn vị

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| `T/E/Q/C/X` | Telemetry / egress / query / command / overhead | — |
| `T_epoch` | Độ dài một epoch điều phối | s |
| `C_cpu` | Tổng core khả dụng | core |
| `R_C` | Suất đặt trước cho command | core |
| `c_ctl` | Overhead control/scheduler | core |
| `c_X` | Công control mỗi epoch, `= c_ctl·T_epoch` | core·s |
| `P_opt` | Phần chia cho T/E/Q, `= C_cpu − R_C − c_ctl` | core |
| `c_C(t)` | Công suất C thực dùng | core |
| `u_C(t)` | Suất C rảnh, `= R_C − c_C(t)` | core |
| `b_C` | Phần suất C cho T/E/Q mượn | core |
| `L_reclaim` | Độ trễ thu hồi CPU mượn | s |
| `L_sched`, `L_chk`, `L_np` | Thành phần độ trễ thu hồi | s |
| `f_k` | Core cấp cho lớp `k` | core |
| `W_k` | Công ước lượng của lớp `k` trong epoch | core·s |
| `c_f`, `c_m` | CPU cost cố định mỗi batch / mỗi mẫu | core·s |
| `s_f`, `s_m` | Writer cost cố định mỗi epoch / mỗi mẫu | s |
| `β` | Số mẫu trong một batch | mẫu |
| `k_i` | Số epoch gộp trong một lease | epoch |
| `B_i` | Backlog mẫu tại node `i` | mẫu |
| `Q_i` | Dữ liệu bền tại gateway của `i` | byte |
| `U_i` | Byte chờ trong hàng đợi uplink | byte |
| `F_i` | Byte đã gửi, chưa ACK | byte |
| `b_sample` | Hệ số mẫu → byte | byte/mẫu |
| `w_j`, `r_j`, `d_j` | Work, release, deadline của command `j` | core·s, s, s |
| `B_C`, `λ_C` | Envelope command: burst và tốc độ | command, command/s |
| `w_C^max` | Worst-case CPU work một command | core·s |
| `D_c`, `D_c^gw` | Hạn đầu-cuối và phần dành cho gateway | s |
| `T_state^max` | Chu kỳ cập nhật tối đa cho `LATEST` khi nguồn hoạt động | s |
| `V_k`, `V_k^off` | Utility đã đạt điểm thành công / được chào của lớp `k` | utility |
| `s_k` | Tỉ lệ giá trị đã phục vụ đúng hạn, `= V_k/V_k^off` | — |
| `ŝ_k` | Tỉ lệ công đã cấp, `= f_k·T_epoch/W_k` | — |
| `X̃` | Mục tiêu chuẩn hoá, `= (1/3)Σ_k s_k` | — |
| `X*` | Legacy: tổng utility có trọng số (1 / 0,02 / 400) | utility |
| `F_min` | Tỷ lệ phục vụ thấp nhất giữa các lớp | — |
| `N_supported^tested` | Quy mô lớn nhất trong tập đã thử đạt toàn bộ SLO | luồng |

---

## Phụ lục B — Quyết định đã chốt và một mục còn treo

Sáu quyết định dưới đây đã được chốt và **áp dụng thống nhất trong cả hai tài liệu**. Chúng là **khai báo thiết kế**, không phải kết quả đo; khi có log cloud hoặc phép đo thật, giá trị được thay và ghi rõ nguồn.

| # | Vấn đề | Quyết định | Lý do ngắn |
|---|---|---|---|
| 1 | Trọng số utility T/E/Q | **Không có trọng số.** Mục tiêu `X̃ = (1/3)Σ_k s_k`, mỗi lớp chuẩn hoá bằng `V_k^off` của chính nó. Chia CPU tỉ lệ với cầu. | Nhân utility một lớp với hằng số thì `s_k` không đổi ⇒ trọng số triệt tiêu; mọi cách khác đòi một quy đổi không có cơ sở. |
| 2 | `R_C`, `D_c` | `D_c = 1,0 s`, `D_c^gw = 0,8 s`, `R_C = 0,16` core (công thức + kiểm tra ở §9.3); quét thêm 0,10 / 0,50 và ablation `R_C = 0`. | `R_C` suy từ envelope, worst-case `w_j` và độ trễ thu hồi; các đầu vào hiện là giả định thiết kế, cần thay bằng trace thật. |
| 3 | Mô hình đến + worst-case `w_j` | Sporadic-burst `A_C(t) ≤ 10 + 2t`; trong cửa sổ `D_c^gw = 0,8 s` cho tối đa 12 command; `w_j` = 4 / 1 / 8 ms cho SETPOINT / READ_STATE / CONFIG. | Command do sự cố sinh ra: bursty, không periodic; cấu hình và WCET là giả định cần xác nhận từ trace/đo thật. |
| 4 | C vượt suất | EDF trong C; **từ chối command mới nhất** với `C_REJECTED_OVERLOAD` + `retry_after`; quá `expiry` → `C_EXPIRED`; không từ chối âm thầm, không lấy CPU của T/E/Q. | Setpoint áp muộn nguy hiểm hơn setpoint bị từ chối; từ chối mới nhất giữ hạn cho các lệnh đã nhận. |
| 5 | Coalesce | Khai báo `semantics ∈ {HISTORY, LATEST}` theo luồng; `LATEST` cần `version` tăng đơn điệu theo key xuyên restart, `sequence` chỉ trong cùng `boot_id`, chu kỳ cập nhật tối đa `T_state^max = 1 s`; bỏ thì đếm `COALESCED`, không phải `LOST`; luồng hỗn hợp tách vật lý. | Coalesce là mất dữ liệu nếu ngữ nghĩa không cho phép; suy ra lúc chạy là đoán ý định. |
| 7 | `quota_wc` | **Sửa** `redistribute()` để cập nhật `Decision.Quota`, thêm test bất biến, chạy lại M1 và **giữ cả hai bản** theo revision; nếu chiều kết quả không tái lập thì báo cả hai. | Đây là đối chứng duy nhất cho "giá của quota rỗi"; bỏ đi thì mất phép so sánh, giữ nguyên bản lỗi thì kết luận sai. |

**Còn treo:** có node/thiết bị thật cho M3 hay không. Chưa xác nhận phần cứng, và M3 không thể chạy nếu thiếu; mọi tuyên bố về đường chạy thật phải chờ mục này.
