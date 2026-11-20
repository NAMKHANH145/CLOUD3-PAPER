# Proposal: Điều phối CPU đa lớp trên gateway IoT có năng lực hữu hạn

**Tiêu đề làm việc:** *Cấp phát CPU theo lớp công việc trên gateway IoT: điều phối hai lớp với hoãn tại nguồn và chi phí hoàn trả*

**Loại tài liệu:** Đề cương nghiên cứu (research proposal)  
**Trạng thái:** Đề xuất phương pháp và kế hoạch đánh giá; chưa phải bài báo hoàn chỉnh.  
**Cơ sở:** Bản `ARCHITECTURE-PAPER.md`. Các số liệu và trạng thái chạy thử dưới đây được trích từ bản đó; trong proposal này chúng chưa được xác minh độc lập bằng cách chạy lại mã, thiết bị hay log gốc.

---

## Tóm tắt đề xuất

Gateway IoT công nghiệp thường là một máy tính nhỏ, đặt tại hiện trường và không thể mở rộng ngang như một cụm máy chủ. Trong cùng một gateway, CPU phải phục vụ nhiều loại việc cùng lúc: nhận và kiểm tra telemetry, ghi dữ liệu bền vững, gửi dữ liệu lên cloud, trả lời truy vấn, chuyển lệnh điều khiển và duy trì giao tiếp điều khiển với các node. Những việc đó cạnh tranh một ngân sách CPU cố định, nhưng khác nhau về hạn, giá trị, khả năng trì hoãn và hậu quả nếu bị mất.

Đề tài đề xuất nghiên cứu một scheduler hai lớp cho gateway như vậy. **Lớp 1** ước lượng cầu và phân chia phần CPU khả dụng cho ba lớp công việc có thể tối ưu: telemetry ingest (T), egress dữ liệu (E) và query (Q). Lệnh điều khiển (C) không bị quy đổi thành utility telemetry mà được bảo vệ bằng một phần CPU đặt trước; lưu lượng điều khiển của chính scheduler (X) được tính là overhead. **Lớp 2** quyết định từng job nên xử lý ngay, trì hoãn ở node, giữ trong gateway, trì hoãn gửi, coalesce trạng thái mới nhất, hay tách/từ chối query. Đặc điểm quan trọng là công việc bị trì hoãn không biến mất: nó quay lại ở epoch sau với backlog lớn hơn, hạn gần hơn và có thể tạo một đợt xử lý dồn. Vì thế thuật toán sẽ định giá chi phí hoàn trả của trì hoãn thay vì chỉ coi trì hoãn là CPU tiết kiệm được.

Nghiên cứu không giả định CPU luôn là nút thắt, cũng không xem batching là lời giải phổ quát. Mô hình tách chi phí CPU trên mỗi batch thành phần cố định và phần tỷ lệ với số mẫu; đồng thời mô hình writer, uplink, ledger và SRAM như các ràng buộc riêng. Các phép đo thành phần trong bản nguồn cho thấy batching giảm được chi phí CPU cố định, nhưng writer có thể trở thành nút thắt sớm hơn. Đây là động cơ để nghiên cứu cách chia CPU, không phải bằng chứng rằng scheduler đề xuất đã tốt hơn baseline.

Đánh giá sẽ tiến hành theo các mức tăng dần: kiểm tra invariant và simulator; so sánh với baseline trên cùng workload; xác minh đường dữ liệu tích hợp; thử nghiệm phần cứng với ESP32, Jetson và backend có commit bền vững; sau đó mới đo khả năng mở rộng bằng nguồn phát tải logic. Giả thuyết chính bị bác bỏ nếu các baseline đơn giản đạt ít nhất 95% utility hoàn thành của scheduler đề xuất trên mọi workload đã đăng ký trước. Kết quả bất lợi hiện có sẽ được giữ nguyên, không chọn seed hay workload để làm đẹp kết luận.

## 1. Bối cảnh và động cơ

### 1.1 Bài toán thực tế

Gateway là điểm hội tụ giữa nhiều node cảm biến và cloud. Một thiết bị tham chiếu trong tài liệu nguồn có 4 nhân Cortex-A57, bộ nhớ thống nhất, writer SQLite đơn và lưu trữ SD. Trong cấu hình kiểu này, không có máy chủ thứ hai hoặc autoscaling để hấp thụ một burst. Công việc sau đây dùng chung CPU:

- **Telemetry ingest:** nhận gói từ node, phân tích, xác thực, loại trùng, giải mã và chuẩn bị dữ liệu để ghi.
- **Egress:** đọc dữ liệu đã lưu, đóng gói và gửi lên cloud; một số trạng thái mới nhất có ngữ nghĩa khác với lịch sử cần đầy đủ.
- **Query:** quét ledger và trả lời yêu cầu của cloud hoặc người vận hành. Chi phí một query có thể thay đổi mạnh theo kế hoạch truy vấn và phạm vi thời gian.
- **Command:** nhận lệnh từ cloud và chuyển tới node. Lệnh có hạn riêng và không nên đem ra đánh đổi tùy tiện với số lượng mẫu.
- **Control/backpressure:** cấp lease, credit và thông tin điều khiển cho node. Đây là công việc phụ trợ nhưng vẫn tốn CPU.

Vấn đề nghiên cứu vì thế không đơn giản là “xử lý được bao nhiêu mẫu mỗi giây”. Câu hỏi là **làm thế nào chia CPU hữu hạn giữa các lớp có giá trị, hạn và khả năng trì hoãn khác nhau**, trong khi vẫn tôn trọng giới hạn bộ đệm tại node, ledger, writer và uplink.

### 1.2 Khi nào cần scheduler

Ở tải trung bình thấp hơn năng lực gateway, nhiều chính sách có thể cho kết quả gần giống nhau. Giá trị của scheduler thể hiện rõ hơn trong những khoảng tranh chấp tạm thời, chẳng hạn:

1. nhiều node đồng thời phát burst telemetry;
2. một query tốn CPU đáng kể trong khi ingest vẫn tiếp tục;
3. gateway phải xả backlog sau một đợt mất kết nối uplink;
4. egress, query và ingest cùng tranh chấp trong lúc lệnh vẫn cần được chuyển đúng hạn.

Đề tài sẽ tạo tranh chấp từ **workload**, không giảm số nhân để tạo ra một kết quả thuận lợi. Thí nghiệm giảm số nhân chỉ là ablation nhằm quan sát suy giảm khi cấu hình phần cứng bị hạn chế.

### 1.3 Vì sao “batch lớn hơn” không đủ

Gom nhiều mẫu vào một batch có thể giảm số lần chịu chi phí cố định như nhận gói, parse header, xác thực và mở transaction. Nhưng chi phí xử lý từng mẫu—parse, validate, mã hóa và bind dữ liệu—vẫn còn. Mặt khác, batch quá lớn làm mẫu cũ phải chờ lâu hơn và có thể gây một đợt xử lý lớn lúc dữ liệu quay lại. Do đó batching chỉ giúp trong một số vùng hoạt động; nó không thay thế quyết định phân bổ CPU, cũng không xóa các giới hạn của writer, uplink hay buffer.

### 1.4 Vì sao “ưu tiên command” cũng chưa đủ

Bảo vệ command là cần thiết nhưng chỉ giải quyết một phần bài toán. Sau khi dành ngân sách cho command, gateway vẫn cần phân chia CPU giữa ingest, egress và query. Một thứ tự ưu tiên cố định có thể khiến lớp thấp bị đói mà không nhận biết giá trị công việc, deadline, trạng thái backlog hay khả năng trì hoãn. Proposal này vì vậy tách phần **bảo vệ command** khỏi phần **tối ưu ba lớp còn lại**.

## 2. Mục tiêu, câu hỏi và giả thuyết

### 2.1 Mục tiêu tổng quát

Thiết kế và đánh giá một cơ chế điều phối theo epoch cho gateway IoT có CPU cố định, sao cho cơ chế:

- phân chia ngân sách CPU một cách tường minh giữa telemetry (T), egress (E) và query (Q);
- dành riêng ngân sách và xử lý riêng cho command (C), không âm thầm bỏ lệnh để cứu telemetry;
- xem xét chi phí của việc hoãn công việc ở node hoặc gateway;
- phân biệt dữ liệu lịch sử cần đầy đủ với trạng thái mới nhất có thể được thay thế;
- làm rõ giới hạn do CPU, writer, SRAM, ledger và uplink thay vì gộp chúng thành một “nút thắt” chung;
- đánh giá bằng baseline công bằng, workload đăng ký trước và metric theo từng lớp.

### 2.2 Câu hỏi nghiên cứu

**RQ1 — Nút thắt và lợi ích batching:** Trong những điều kiện nào batching tại nguồn giảm được chi phí CPU hữu ích, và khi nào writer, uplink hoặc giới hạn bộ đệm trở thành nút thắt trước khi lợi ích đó tiếp tục tăng?

**RQ2 — Phân bổ CPU:** Khi nhiều lớp cùng tranh chấp CPU, liệu cấp phát theo lớp với sàn deadline và chống starvation có hoàn thành nhiều utility hữu ích hơn FIFO, fixed-priority, fair queue, EDF và các baseline batching/backpressure đơn giản không?

**RQ3 — Chi phí trì hoãn:** Khi trì hoãn làm backlog lớn hơn, hạn gần hơn và công xử lý dồn vào epoch trả về, việc đưa chi phí hoàn trả vào quyết định có cải thiện kết quả so với cùng chính sách nhưng bỏ qua chi phí đó không?

**RQ4 — Outage và đánh đổi history/state:** Trong outage uplink hữu hạn, khi nào nên tiếp tục nhận dữ liệu để hấp thụ tại gateway và khi nào hệ thống đã ra ngoài miền khả thi? Việc ưu tiên trạng thái mới nhất ảnh hưởng thế nào đến thời gian history bị đứng?

### 2.3 Giả thuyết có thể bác bỏ

- **H1 — Bản đồ nút thắt:** Chi phí CPU có thể được mô hình hóa gần đúng bằng một phần cố định mỗi batch cộng với một phần theo từng mẫu; lợi ích batching sẽ bão hòa khi một nhánh tài nguyên khác chặn. Giả thuyết này cần được kiểm tra trên dải batch và thiết bị cụ thể, không mặc định đúng cho mọi gateway.
- **H2 — Cấp phát nhiều lớp:** Trên workload burst có ít nhất hai lớp cạnh tranh, scheduler hai lớp đề xuất sẽ tăng utility hữu ích hoặc giảm mất mát/fairness xấu nhất so với baseline phù hợp, dưới cùng ngân sách và cùng thông tin đầu vào.
- **H3 — Chi phí hoàn trả:** Trên workload không đồng nhất về tốc độ đến, deadline hoặc giới hạn batch, chính sách tính chi phí hoàn trả sẽ vượt chính sách tương tự đặt chi phí đó bằng 0. Khi node đồng nhất, chênh lệch có thể biến mất; kết quả đó cũng phải được báo cáo.
- **H4 — Máy trạng thái quá tải:** Phân biệt trạng thái hoạt động bình thường, hấp thụ outage và throttling ngoài miền sẽ làm rõ khi nào trì hoãn còn có thể cứu công việc và khi nào mất mát không thể tránh. Đây là giả thuyết thiết kế, chưa phải bảo đảm đã chứng minh.

**Điều kiện bác bỏ chính:** Nếu một baseline đơn giản đạt ít nhất 95% `X*` của scheduler đề xuất trên mọi workload đánh giá, đóng góp về scheduler phải bị hạ xuống thành đóng góp mô hình hóa/đo đạc. Nếu chi phí hoàn trả không tạo khác biệt có ý nghĩa trên workload dị thể, không được nhận rằng thành phần này cần thiết. Không điều chỉnh seed, tải hay tiêu chí sau khi nhìn thấy kết quả để né điều kiện bác bỏ.

## 3. Phạm vi và định nghĩa hệ thống

### 3.1 Ba vai trò lập lịch, một vai trò được bảo vệ và overhead

| Ký hiệu | Công việc | Cách xử lý trong proposal |
|---|---|---|
| **T** | Telemetry từ node vào gateway | Lớp được tối ưu; có deadline, utility và backlog tại node. |
| **E** | Lịch sử và trạng thái từ gateway lên cloud | Lớp được tối ưu; có chi phí CPU, dung lượng ledger và uplink. |
| **Q** | Query chạy trên dữ liệu gateway | Lớp được tối ưu; chi phí ước lượng theo query; có thể tách hoặc từ chối có lý do. |
| **C** | Command từ cloud tới node | Được bảo vệ bằng ngân sách CPU đặt trước và hạn; scheduler không được âm thầm shed. |
| **X** | Control/backpressure của scheduler | Overhead được trừ trước khi chia ngân sách, không phải lớp utility. |

E có hai loại dữ liệu không được đánh đồng:

- **History:** cần giữ đủ và đúng thứ tự; có thể trì hoãn gửi nhưng không được coalesce trong miền cam kết.
- **Twin/state:** chỉ trạng thái mới nhất có thể có giá trị; bản cũ có thể bị thay thế (coalesce) nếu ngữ nghĩa cho phép.

### 3.2 Mô hình hai lớp

**Lớp 1 — phân bổ CPU theo lớp.** Mỗi epoch, scheduler ước lượng lượng công việc cần thiết của T, E và Q, trừ ngân sách command và overhead, rồi phân chia phần CPU còn lại. Khi cầu thấp hơn cung, không tạo tranh chấp giả. Khi cầu vượt cung, weighted max-min cung cấp một quy tắc chia có trọng số; sàn theo deadline bảo vệ các job sắp trễ và sàn starvation ngăn một lớp bị bỏ đói quá lâu.

**Lớp 2 — chọn job và hành động.** Sau khi có quota mỗi lớp, scheduler xét job theo thứ tự bảo vệ đã khai báo, tính điểm của xử lý ngay so với trì hoãn, rồi chỉ chọn hành động hợp lệ với lớp đó. Lớp 2 không được lách quota bằng cách âm thầm vay CPU của lớp khác; nếu các hạn không thể đồng thời đáp ứng, hệ thống ghi nhận bất khả thi/vi phạm thay vì báo thành công giả.

Hai lớp này là hai mức của **một vòng epoch**, không phải hai scheduler độc lập. Lớp 1 trả về quota và cờ bất khả thi; Lớp 2 dùng kết quả để chọn công việc và hành động.

### 3.3 Ngân sách CPU

Ký hiệu:

- `C_cpu`: tổng số core khả dụng;
- `R_cmd`: phần core đặt trước cho command;
- `c_ctl`: overhead CPU của control/scheduler;
- `P_opt = C_cpu − R_cmd − c_ctl`: phần core còn lại để chia cho T/E/Q;
- `T_epoch`: thời gian của một epoch;
- `f_T`, `f_E`, `f_Q`: core được cấp cho từng lớp trong epoch.

Khi đó:

```text
f_T + f_E + f_Q ≤ P_opt
Công tối đa của lớp k trong epoch = f_k · T_epoch  [core·s]
```

Quota lớp là ràng buộc thật trong policy chính. Nếu T còn CPU quota nhưng E hết quota, phần đó không tự động chuyển sang E. Một biến thể work-conserving (WC) được đánh giá riêng để đo cái giá của lựa chọn này; so sánh `quota` với `quota_wc` một mình không đủ chứng minh quan hệ nhân quả nếu chưa có log công CPU thực dùng và trạng thái hàng đợi.

### 3.4 Các trạng thái dữ liệu và điểm thành công

Bốn trạng thái cần theo dõi riêng:

1. `B_i`: mẫu node đang giữ trong SRAM;
2. `Q_i`: dữ liệu bền trong ledger gateway, bao gồm dữ liệu đang chờ gửi và đang in-flight;
3. `U_i`: byte đang đợi trong hàng đợi uplink;
4. `F_i`: byte đã gửi nhưng chưa có ACK commit.

Gửi lên mạng không đồng nghĩa với hoàn tất. Với T/E, chỉ ACK xác nhận commit phía cloud mới là điểm thành công; với Q là query được trả lời trong hạn; với C là node xác nhận command trong hạn. Deferred, in-flight, rejected, expired, shed và lost là các trạng thái khác nhau; chúng không được cộng vào số việc thành công.

Đặc biệt, ledger chỉ giảm khi có ACK commit. Publish hoặc truyền xong chỉ chuyển dữ liệu giữa các trạng thái; chúng không chứng minh dữ liệu đã được lưu bền trên cloud.

## 4. Phương pháp đề xuất

### 4.1 Mô hình chi phí batching và các nút thắt

Gọi `β` là số mẫu mỗi batch. Mô hình CPU ingest được đặt là:

```text
CPU work mỗi batch: c(β) = c_f + β·c_m
CPU throughput:     X_cpu(β) = f / (c_f/β + c_m)
Writer throughput:  X_writer = (1 − s_f/T_epoch) / s_m
Throughput thực:    X(β) = min(X_cpu(β), X_writer, R_up/b_sample)
```

Trong đó `c_f` là chi phí cố định của batch, `c_m` là chi phí mỗi mẫu; `s_f` là thời gian writer cố định mỗi epoch và `s_m` là thời gian ghi mỗi mẫu. Các công thức là mô hình cần hiệu chỉnh theo thiết bị và cấu hình, không phải hằng số phổ quát.

Khi `β` tăng, thành phần `c_f/β` giảm, nhưng `c_m` không biến mất. Nếu writer hoặc uplink đã chặn, batch lớn hơn không làm throughput tăng thêm và có thể chỉ làm tăng độ trễ. Vì vậy thuật toán phải nhận biết nhánh chặn kế tiếp, chứ không tối đa hóa batch một cách vô điều kiện.

### 4.2 Ước lượng cầu và cấp phát CPU (Lớp 1)

Mỗi epoch, hệ thống ước lượng:

- `W_T`: công CPU để xử lý telemetry đến hoặc backlog được chọn;
- `W_E`: công CPU để đọc/đóng gói/gửi phần egress đã chọn;
- `W_Q`: công CPU ước lượng của query đến.

`W_T` có tính tự tham chiếu vì quyết định admit/lease ảnh hưởng chính lượng dữ liệu cần xử lý. Vì vậy thiết kế ban đầu dùng trạng thái epoch trước làm ước lượng, có chặn theo backlog và tốc độ đến; sai số sẽ được log và đo. `W_Q` dựa trên dự đoán plan, sau đó hiệu chỉnh theo sai số thực tế. `W_E` phụ thuộc ledger và trạng thái commit, không chỉ lượng byte mới đến.

Thuật toán cấp phát đề xuất gồm các bước:

1. Trừ ngân sách command và control khỏi tổng CPU.
2. Nếu tổng cầu T/E/Q không vượt cung, cấp phần công cần thiết và không tạo tranh chấp giả.
3. Nếu cầu vượt cung, phân chia weighted max-min theo trọng số utility/cost đã ước lượng.
4. Áp sàn cho lớp có job chắc chắn miss hạn nếu không được phục vụ; nếu tổng sàn vượt ngân sách, đánh dấu epoch là infeasible và ghi rõ lớp/hạn bị ảnh hưởng.
5. Áp sàn starvation nếu một lớp đã nhận 0 service trong quá nhiều epoch liên tiếp, nhưng không vượt tổng ngân sách.
6. Chọn tham số theo lớp: batch/lease cho T, prefix/ưu tiên cho E, và tách hoặc từ chối query cho Q khi một query không vừa quota.

Weighted max-min là quy tắc chia có cấu trúc, không được gọi là tối ưu utility toàn cục. Nó dễ cài và dễ kiểm, nhưng chất lượng của nó cần được so với baseline và oracle trên instance nhỏ.

### 4.3 Chọn hành động khi thiếu CPU (Lớp 2)

Mỗi job có utility nếu hoàn tất đúng hạn, chi phí CPU, deadline và chi phí giữ/hoãn. Hành động được giới hạn theo lớp:

| Lớp | Hành động phù hợp |
|---|---|
| T | Xử lý ngay; trì hoãn tại node bằng lease/credit; giữ tại gateway nếu còn chỗ; shed chỉ ngoài miền cam kết và phải ghi loss. |
| E—history | Gửi prefix theo thứ tự; giữ trong ledger/uplink; trì hoãn egress. Không coalesce khi cần đầy đủ. |
| E—twin/state | Gửi bản mới nhất; coalesce bản đã supersede nếu ngữ nghĩa cho phép. |
| Q | Chạy nếu vừa quota; nếu không thì tách query khi hợp lệ hoặc từ chối với lý do rõ ràng. |
| C | Dùng phần ngân sách đặt trước; không hoãn/shed/coalesce theo chính sách telemetry. Nếu suất không đủ, đó là vấn đề cấu hình/giới hạn tần suất phía nguồn, không phải quyền bỏ lệnh ở gateway. |

Một quyết định trì hoãn phải tính **chi phí hoàn trả**: số batch phải mở khi dữ liệu quay lại, công CPU dồn vào epoch trả về, khả năng deadline bị trễ, sức chứa node và chi phí witness nếu cần gửi trạng thái tối thiểu. Chi phí deadline hiện là đại lượng cần đo/ước lượng; nếu chưa ước lượng được, phải đặt thành phần đó bằng 0 một cách tường minh và khai đây là cận dưới của chi phí hoãn, không được giả vờ có số đo.

### 4.4 Máy trạng thái quá tải

Ba trạng thái thiết kế là:

- **Normal:** hoạt động trong miền tải và không có outage cần hấp thụ;
- **Absorb:** uplink outage hữu hạn nhưng backlog còn có khả năng được xả trong giới hạn buffer/deadline; gateway tiếp tục hấp thụ nếu điều kiện dung lượng cho phép;
- **Throttle:** tải đã ra ngoài miền cam kết và không thể tránh mất mát; giảm nhận sớm ở nguồn theo giá trị trên mỗi byte, ghi rõ loss.

Throttle không phải cách bình thường để che vi phạm. Trong miền cam kết, nếu xảy ra throttle hoặc mất dữ liệu, phải xem là dấu hiệu giả định/ước lượng sai hoặc vi phạm và báo cáo riêng. Các điều kiện miền như arrival envelope, dung lượng buffer và service curve cần được lượng hóa trước khi tuyên bố bảo đảm zero-loss. Hiện tại, một số biểu thức buffer/service trong tài liệu nguồn còn là điều kiện ký hiệu, chưa được xác nhận bằng số đo.

### 4.5 Quy trình một epoch

Một chu kỳ điều phối có thứ tự:

1. Đo/cập nhật chi phí và trạng thái backlog; ước lượng `W_T`, `W_E`, `W_Q`.
2. Tính ngân sách khả dụng sau command và overhead.
3. Gọi `allocate_cpu()` một lần để nhận `(f_T, f_E, f_Q, infeasible)`.
4. Chọn job/hành động theo thứ tự bảo vệ C → Q → T → E; trước khi so sánh xử lý/lease, tính chi phí hoàn trả.
5. Kiểm ràng buộc CPU từng lớp, writer, SRAM, ledger và uplink. Nếu không thể đáp ứng, ghi `VIOLATION` theo lớp/ràng buộc; không drop command hay history trong miền cam kết.
6. Cập nhật Normal/Absorb/Throttle và trạng thái queue.
7. Commit dữ liệu của epoch theo cơ chế writer đã định, cập nhật EWMA và thống kê sai số.

Trật tự này nhằm bảo đảm ngân sách command/control được trừ trước khi chia, chi phí hoàn trả có mặt trước khi quyết định hoãn, và trạng thái khả thi được kiểm trên các job thực sự đã chọn.

## 5. Tính mới và liên quan đến nghiên cứu trước

Các thành phần cơ bản như batching, backpressure, fair queueing, max-min, priority scheduling, admission control và AoI đã có trong các hướng nghiên cứu trước. Proposal **không** nhận các thành phần đó là mới.

Khoảng trống được đặt hẹp dưới dạng giả thuyết: liệu việc kết hợp (i) cấp CPU theo lớp tại gateway, (ii) hành động xuyên tầng như trì hoãn tại nguồn hoặc egress, và (iii) chi phí của công việc bị trì hoãn quay lại với backlog lớn hơn/hạn gần hơn có cải thiện utility hữu ích so với baseline mạnh hay không. Đây chưa phải kết luận rằng “chưa ai làm”; bảng related work trong bản nguồn là nền để kiểm tra thêm và cần được cập nhật nếu tìm thấy công trình gần hơn.

Proposal cũng không nhận:

- batching tự thân là đóng góp mới;
- thuật toán weighted max-min là tối ưu toàn cục;
- greedy theo utility/cost giải được bài toán nhiều tài nguyên có deadline;
- đặc tính Age of Information đã biết là phát hiện mới;
- một lần chạy simulator hoặc ACK stub là bằng chứng cloud commit thật;
- kết quả trên một gateway là năng lực phổ quát của gateway IoT.

## 6. Thiết kế đánh giá

### 6.1 Nguyên tắc công bằng

Mọi baseline dùng cùng trace, ngân sách CPU, dung lượng node/ledger/uplink, horizon, quy tắc drain, định nghĩa điểm thành công và utility. Mỗi baseline được tinh chỉnh trên workload validation tách khỏi workload test. Batch tĩnh được phép biết deadline và chu kỳ lấy mẫu để chọn batch hợp lý; điều nó không được phép làm là thay đổi batch theo từng node/thời điểm nếu đó chính là năng lực đang được kiểm tra.

Oracle joint trên instance nhỏ được phép biết trước toàn bộ trace; đây là baseline **non-causal**, không phải policy có thể triển khai. Khoảng cách với oracle chỉ có ý nghĩa cho instance/configuration cụ thể đã chạy.

### 6.2 Baseline

Bộ so sánh dự kiến gồm:

1. FIFO;
2. fixed-priority (riêng biệt với FIFO);
3. EDF/deadline-aware;
4. fair queue, như DRR/WFQ, cộng command lane;
5. batch tĩnh với một số kích thước đã chọn trên validation;
6. adaptive batching nhưng không có điều phối đa lớp;
7. credit/backpressure đồng phục;
8. greedy utility/cost trên một tài nguyên;
9. quota cứng đề xuất và biến thể work-conserving;
10. oracle joint exhaustive trên instance nhỏ.

### 6.3 Workload

Bốn workload chính được dự kiến:

- **Tải gần ngân sách:** kiểm tra hành vi khi tổng cầu còn trong khả năng phục vụ.
- **Burst đồng thời:** telemetry burst, query đắt và backlog egress cùng xuất hiện trong một khoảng thời gian.
- **Quá tải kéo dài:** cầu vượt cung lâu; đo đường cong mất mát và không tuyên bố zero-loss.
- **Outage uplink:** bóp uplink còn 20% trong 30 giây; đo twin/state cùng với thời gian history bị đứng và thời gian xả backlog.

Workload phải khai rõ tốc độ/độ dài burst, deadline, utility tương đối giữa lớp, tần suất command/query, phân bố chi phí query và hành vi ACK/loss. Các tham số `ĉ_q`, chi phí CPU egress `c_E` và overhead `c_ctl` hiện chưa có đủ phép đo; cần quét trên dải minh bạch thay vì chọn một giá trị tiện cho giả thuyết.

### 6.4 Chỉ số đánh giá

- **Năng lực hữu ích:** `X*`, tổng utility của job đạt đúng điểm thành công trong horizon và drain đã định; deferred không tính là thành công.
- **Chất lượng từng lớp:** throughput, độ trễ, deadline miss của T/E/Q tách riêng; latency command riêng.
- **Công bằng:** `F_min` (tỷ lệ phục vụ thấp nhất giữa lớp), Jain fairness và số epoch starvation.
- **Trạng thái backlog:** số lượng và thời gian tồn tại của `B_i`, `Q_i`, `U_i`, `F_i`.
- **Nguyên nhân không thành công:** deferred, rejected, expired, shed và lost tách biệt, kèm lý do.
- **Tính đúng ràng buộc:** số `VIOLATION` theo lớp/ràng buộc; số lần buffer vượt ngưỡng; số epoch bất khả thi deadline.
- **Bền vững và uplink:** tốc độ commit sau drain, `R_hist`, `R_twin`, thời gian history đứng yên.
- **Chi phí scheduler:** CPU/độ trễ của scheduler, sai số ước lượng cầu, phần CPU quota cấp nhưng không dùng, sai lệch của phân rã hai lớp so với oracle nhỏ.
- **Ổn định:** số lần vào/ra Lớp 2 mỗi phút và độ nhạy với hysteresis.

Mọi báo cáo năng lực phải nêu nhánh chặn; mọi so sánh scheduler phải dùng cùng điều kiện writer và báo slack writer ở các phân vị đã đo. Fairness không được dùng để che việc `X*` giảm; ngược lại, `X*` cao không được dùng để che một lớp bị đói.

### 6.5 Các mức xác minh

| Mức | Nội dung | Điều có thể kết luận |
|---|---|---|
| **M0** | Đặc tả, invariant, build/test và tính lặp lại trên cấu hình đã chạy | Mã/mô hình đáp ứng các invariant đã kiểm trong phạm vi test cụ thể. Không kết luận policy tốt hơn. |
| **M1** | Simulator rời rạc và oracle nhỏ | So sánh policy trên trace/cấu hình tổng hợp cụ thể; gap oracle chỉ cho instance đó. |
| **M2** | Tích hợp phần mềm với SQLite, MQTT/TLS, broker và ACK stub | Đường publish → application-level ACK → xóa pending row chạy trong test đã mô tả. Không chứng minh backend cloud lưu bền. |
| **M3** | Hardware-in-the-loop: node ESP32, Jetson và backend thật | Kiểm tra đường thật, sequence/idempotency và ACK chỉ sau commit nếu có claim cloud commit. |
| **M4** | Scale bằng logical source riêng | Đường cong metric theo số luồng logic và `N_supported^tested` trong profile/môi trường/repetition đã thử; không gọi nguồn logic là node vật lý. |
| **M5** | Baseline suite × workload suite đầy đủ trên testbed | Bằng chứng cần thiết để đánh giá giả thuyết về scheduler; không thay bằng M0–M2. |

`N_supported^tested` chỉ là mức lớn nhất trong tập quy mô, profile, môi trường và repetition đã thử mà tất cả SLO đăng ký trước đều đạt. Đây không phải công suất cực đại toàn cục và không được ngoại suy sang quy mô chưa đo.

### 6.6 Đăng ký trước điều kiện bác bỏ

- Nếu batch/writer model không khớp hoặc nhánh writer không bao giờ chặn trong dải cấu hình quan tâm, phải thu hẹp hoặc viết lại đóng góp về bản đồ nút thắt.
- Nếu baseline đơn giản nhất đạt ít nhất 95% `X*` trên mọi workload, không nhận scheduler đề xuất là cải thiện đáng kể.
- Nếu admit-rồi-hết-hạn không tệ hơn từ chối sớm trong workload outage phù hợp, ranh giới Absorb/Throttle cần đơn giản hóa hoặc bỏ.
- Nếu phân rã G2→G1→G3 thấp hơn oracle joint trên instance nhỏ quá 10%, phải báo đây là điểm yếu thiết kế; không gọi đó là chi tiết triển khai.

## 7. Bằng chứng hiện có và giới hạn

Phần này nêu trạng thái được ghi trong `ARCHITECTURE-PAPER.md`, không xác nhận độc lập các phép chạy.

### 7.1 Đã đo: chi phí thành phần

Bản nguồn báo cáo phép đo trên Jetson Nano, 4 nhân A57 ở 1479 MHz, với pipeline Go/SQLite cụ thể. Hồi quy CPU cho `c_f = 158.25 µs`, `c_m = 10.81 µs`, `R² = 0.9997`; tuy nhiên hồi quy dự đoán 169.06 µs ở batch một trong khi số đo trực tiếp là 129.55 µs. Vì vậy `15.6×` là trần mô hình tuyến tính, còn tỷ lệ giữa batch một và batch 100 đo trực tiếp là `9.97×`.

Bản nguồn cũng báo cáo writer khoảng `72,300` mẫu/s trong cấu hình group-commit đó, khiến writer trở thành nhánh chặn từ batch khoảng 5 trở lên. Khuếch đại throughput hiệu dụng được nêu là `2.34×`, không phải `15.6×`. Đây là phép đo chi phí trên một cấu hình, không phải đánh giá policy scheduler và không đại diện mọi gateway.

Đuôi `fsync` trên SD có stall đáng kể; ví dụ p99 được nêu là 220.8 ms tại batch 50. Do đó cần báo cáo cả phân vị và không dùng một giá trị trung bình/p50 để che rủi ro đuôi. Các lần đo tiếp theo cần kiểm tra NIC thật, C API SQLite, tải kéo dài/nhiệt và biến thiên thiết bị.

### 7.2 Đã kiểm thử theo báo cáo: M0–M2

Theo bản nguồn, repo gateway đã chạy build/vet/test, test race và build arm64; test được báo cáo có 164 test. Simulator burst seed 7 và oracle nhỏ cũng được chạy. Các thông tin này chưa được kiểm tra lại trong proposal.

Burst seed 7 được báo cáo như sau:

| Policy | `X*` | Job hoàn tất | T hoàn tất | Mẫu rơi ở node | Violation |
|---|---:|---:|---:|---:|---:|
| EDF | 393 876.8 | 117 | 87 | 19 000 | 0 |
| FIFO | 394 368.3 | 120 | 87 | 19 000 | 0 |
| Fixed-priority | 393 385.3 | 114 | 87 | 19 000 | 0 |
| Quota | 391 532.2 | 73 | 39 | 4 000 | 0 |
| Quota-WC | 388 514.2 | 86 | 52 | 4 000 | 0 |

Trong run cụ thể này, quota thấp hơn FIFO khoảng 0.72%, EDF khoảng 0.60%, fixed-priority khoảng 0.47% về `X*`, mặc dù số mẫu rơi ở node ít hơn. Đây là kết quả bất lợi cho quota và phải giữ nguyên. Quota-WC hoàn tất nhiều job hơn quota nhưng có `X*` thấp hơn; nguyên nhân chênh lệch hiện chưa xác định và không được quy kết đơn giản cho CPU quota rỗi.

Oracle nhỏ được báo cáo ở mức 414 `X*`; quota đạt 413, FIFO 410. Đây là instance hai node được vét cạn, non-causal, không phải kết quả tổng quát. M2 được báo cáo dùng Mosquitto/TLS và `cmd/ackstub`; mọi ACK trong test là application-level ACK của stub, không phải bằng chứng cloud lưu bền/commit.

### 7.3 Chưa có: đánh giá scheduler đầy đủ

Theo bản nguồn, chưa có đánh giá tích hợp M3–M5, chưa có ESP32 thật trong testbed, chưa có suite baseline × workload đầy đủ, chưa có `N_supported`, chưa có hero figure, và chưa đo đủ `ĉ_q`, `c_E`, `c_ctl`, `g_i` hoặc writer slack ở cấu hình đánh giá. Hồ sơ cross-ISA cũng được mô tả là thiếu revision, digest SHA-256 đầy đủ và JSON thô. Do đó proposal không trình bày scheduler như đã chứng minh hiệu quả.

## 8. Rủi ro khoa học và cách giảm thiểu

| Rủi ro | Vì sao quan trọng | Cách xử lý |
|---|---|---|
| Baseline đơn giản ngang bằng | Có thể làm giả thuyết novelty không đứng | Đăng ký trước ngưỡng 95%; giữ toàn bộ kết quả bất lợi và hạ claim nếu cần. |
| CPU không phải nút thắt | Writer, uplink hoặc query estimate có thể chi phối | Báo nhánh chặn và writer slack; không loại cấu hình sau khi thấy kết quả; quét tải và tham số. |
| Chi phí query/egress/control chưa đo | Ước lượng sai làm quota sai | Đo riêng, báo phân bố, quét dải nhạy cảm; chưa đủ dữ liệu thì không đưa ra kết luận định lượng mạnh. |
| Chi phí hoàn trả khó định lượng | Có thể biến thuật toán thành nhiều tham số tùy tiện | Đo tác động deadline và burst trả về; nếu không đo được, dùng cận dưới minh bạch và kiểm sensitivity. |
| Điều kiện an toàn chỉ ở dạng ký hiệu | `W_buf` và `S_TE` chưa cho bảo đảm có thể kiểm | Không gọi là bảo đảm; lượng hóa arrival/service/buffer trước khi phát biểu miền zero-loss. |
| Utility khác đơn vị giữa lớp | Trọng số có thể quyết định kết quả | Khai quy đổi utility trước test; sensitivity analysis và báo metric theo lớp bên cạnh tổng `X*`. |
| ACK không đồng nghĩa commit | Dễ phóng đại mức tích hợp | M2 chỉ gọi là ACK từ stub; chỉ M3/backend thật mới xác nhận commit nếu backend lưu bền trước ACK. |
| Kết quả một seed gây hiểu lầm | Variance hoặc lựa chọn workload có thể đổi thứ hạng | Dùng workload suite, nhiều repetition đã đăng ký, tách validation/test; không bỏ run cũ. |
| Phân rã hai lớp mất chất lượng | G2→G1→G3 là heuristic | So với oracle joint trên instance nhỏ và áp dụng ngưỡng chênh 10% đã nêu. |

## 9. Kế hoạch thực hiện và tiêu chí hoàn thành

Công việc được chia theo phụ thuộc khoa học; không ấn định thời lượng giả khi chưa có lịch thiết bị/nhân lực.

### Giai đoạn A — Chốt đặc tả và tái lập hồ sơ

- Xác nhận checkout/revision của gateway và simulator.
- Lưu lệnh chạy, config, log đầy đủ, digest đầy đủ và artifact JSON.
- Kiểm tra invariant, oracle nhỏ và kết quả burst đã nêu, không thay kết quả cũ nếu lần chạy mới khác; truy nguyên khác biệt theo revision/config.
- Kiểm tra implementation `quota_wc`, log CPU cấp/thực tiêu theo lớp, queue state, job completion/deadline.

**Cổng qua giai đoạn:** mỗi kết quả M0–M1 gắn với revision/config/artifact tái lập; chênh lệch quota-WC được mô tả đúng mức bằng chứng.

### Giai đoạn B — Hoàn thiện mô hình và hiệu chuẩn

- Đo `ĉ_q` theo phân vị và loại query; đo `c_E`, `c_ctl`, `g_i`.
- Đo writer và CPU trên cấu hình tương ứng workload đánh giá, gồm p50/p95/p99 và tải kéo dài.
- Định nghĩa workload/profile, quy đổi utility, buffer, arrival envelope và service assumptions.
- Làm rõ/định lượng `W_buf^{T,E}` và `S_TE(τ)` trước khi dùng chúng trong bất kỳ claim bảo đảm nào.

**Cổng qua giai đoạn:** mọi đầu vào chính có phép đo hoặc dải giả định khai báo; không còn dùng ký hiệu chưa đo như số liệu.

### Giai đoạn C — Hoàn thiện simulator và so sánh M1

- Cố định bốn workload và baseline suite; tách validation khỏi test.
- Chạy cùng trace/config cho mọi policy và lưu cả trạng thái queue, CPU quota, công thực dùng, deadline miss, ACK/commit event, loss reason.
- Chạy oracle joint trên instance nhỏ và tính gap của phân rã.
- Báo cáo theo lớp, fairness, `X*`, uncertainty và từng seed/repetition.

**Cổng qua giai đoạn:** quyết định tiếp tục/thu hẹp thuật toán dựa trên điều kiện bác bỏ; mọi kết quả bất lợi vẫn được giữ.

### Giai đoạn D — M3 hardware-in-the-loop

- Dựng tối thiểu ba ESP32, Jetson Nano và backend thật.
- Kiểm tra lease/credit, sequence, duplicate/idempotency, reboot/recovery và giới hạn SRAM.
- Nếu claim ACK là cloud commit, backend chỉ ACK sau durable commit và có kiểm tra dữ liệu sau phục hồi.
- Tách phép đo qua loopback/overlay khỏi phép đo NIC thật.

**Cổng qua giai đoạn:** testbed thật chạy đủ khoảng đo, mọi violation/loss được thống kê và ngữ nghĩa ACK được chứng minh.

### Giai đoạn E — M4 scale và M5 đánh giá policy

- Chốt trước profile tải, SLO, tập quy mô `N_test`, thời lượng, repetition, drain và môi trường.
- Dùng load generator riêng cho logical sources; không gọi chúng là node vật lý.
- Chạy baseline suite × workload suite trên cấu hình phù hợp; đo đường cong quy mô chứ không dừng ở điểm đầu tiên gãy trừ khi tính đơn điệu đã được chứng minh.
- Báo `N_supported^tested` đúng giới hạn đã thử, uncertainty, thời gian steady/burst và trạng thái sau drain.
- Tạo figure outage gồm cả twin/state và history, nêu rõ thời gian history bị đứng.

**Cổng hoàn tất nghiên cứu:** kết luận về đóng góp 2/3 dựa trên M5; claim chỉ mạnh tới mức dữ liệu cho phép. Nếu baseline đạt ≥95%, rút claim scheduler tương ứng.

## 10. Kết quả kỳ vọng và ý nghĩa

Proposal không cam kết trước rằng thuật toán sẽ thắng. Kết quả khoa học hữu ích có thể gồm một hoặc nhiều dạng:

1. một bản đồ thực nghiệm cho thấy batching chuyển nút thắt CPU sang writer/uplink ở ngưỡng nào trên thiết bị đã đo;
2. bằng chứng định lượng cho hoặc chống lại việc cấp CPU theo lớp so với baseline mạnh;
3. đo được chi phí của trì hoãn/lease và biết khi nào batching tĩnh là đủ;
4. đặc tả rõ cách ACK, backlog, commit và điểm thành công ảnh hưởng kết quả;
5. một profile tải/SLO có số `N_supported^tested` tái lập, không tuyên bố công suất cực đại ngoài tập đo;
6. nếu giả thuyết bị bác bỏ, một kết luận âm có ích: trong miền workload/thiết bị đã thử, baseline đơn giản đạt gần bằng cơ chế phức tạp hơn.

Đóng góp chính chỉ được nhận nếu M5 chứng minh được lợi ích dưới điều kiện công bằng, không phải vì thuật toán có nhiều thành phần hoặc vì M0–M2 pass.

## 11. Giới hạn dự kiến

Nghiên cứu ban đầu tập trung vào một gateway và một pipeline lưu trữ, nên kết quả không tự động khái quát cho thiết bị, database, NIC hay workload khác. Chi phí Go/`database/sql`, TCP loopback và thẻ SD có thể làm các thành phần chi phí khác với triển khai tối ưu hoặc NIC thật. Query cost và egress cost có phân bố dài/biến thiên; nếu không đo đủ, scheduler có thể phân bổ sai. Cloud được mô hình hóa như một dịch vụ ngoài với ACK; chỉ thử nghiệm backend thật mới xác nhận commit. Linux/MQTT/TCP không tạo thành bảo đảm timing cứng cho command. Cuối cùng, mô hình miền zero-loss hiện chưa đủ định lượng; vì vậy proposal không tuyên bố zero-loss cho tới khi điều kiện arrival, service và buffer được kiểm chứng.

## 12. Tài liệu nền chọn lọc

Danh sách dưới đây chọn các nguồn đã được dẫn trong bản kiến trúc. Việc đưa vào proposal không thay thế bước xác minh nội dung và phạm vi áp dụng của từng bài trước khi gửi manuscript; metadata/tham chiếu cuối cùng cần được rà soát lần nữa.

1. J.-Y. Le Boudec and P. Thiran, *Network Calculus: A Theory of Deterministic Queuing Systems for the Internet*, Springer, 2001. (Network calculus.)
2. G. B. Dantzig, “Discrete-variable extremum problems,” *Operations Research*, vol. 5, no. 2, pp. 266–288, 1957. (Cấu trúc tối ưu hóa/knapsack; không hàm ý greedy giải bài toán đầy đủ ở đây.)
3. M. J. Neely, *Stochastic Network Optimization with Application to Communication and Queueing Systems*, Morgan & Claypool, 2010. (Drift-plus-penalty.)
4. S. K. Kaul and R. D. Yates, “Age of information: Updates with priority,” Proc. IEEE ISIT, 2018. (AoI ưu tiên; proposal không nhận kết quả nền này là mới.)
5. J. Nagle, “Congestion control in IP/TCP internetworks,” IETF RFC 896, 1984. (Gom/kiểm soát gói ở tầng TCP.)
6. OASIS, *MQTT Version 5.0*, OASIS Standard, 2019. (Receive Maximum.)
7. Apache Software Foundation, “Producer configs: `linger.ms`, `batch.size`, `buffer.memory`,” Apache Kafka Documentation. (Batching/backpressure trong producer.)
8. A. K. Parekh and R. G. Gallager, “A generalized processor sharing approach to flow control in integrated services networks: The single-node case,” *IEEE/ACM Transactions on Networking*, vol. 1, no. 3, pp. 344–357, 1993.
9. A. K. Parekh and R. G. Gallager, “A generalized processor sharing approach to flow control in integrated services networks: The multiple node case,” *IEEE/ACM Transactions on Networking*, vol. 2, no. 2, pp. 137–150, 1994.
10. J. C. R. Bennett and H. Zhang, “Hierarchical packet fair queueing algorithms,” Proc. ACM SIGCOMM, 1996, pp. 143–156.
11. I. Stoica, H. Zhang, and T. S. E. Ng, “A hierarchical fair service curve algorithm for link-sharing, real-time, and priority services,” *IEEE/ACM Transactions on Networking*, vol. 8, no. 2, pp. 185–199, 2000.
12. J. Xing et al., “Rajomon: Decentralized and coordinated overload control for latency-sensitive microservices,” Proc. USENIX NSDI, 2025. (Overload control ở microservices; cần đối chiếu kỹ khác biệt đơn vị công việc.)
13. J. Park et al., “TopFull: An adaptive top-down overload control for SLO-oriented microservices,” Proc. ACM SIGCOMM, 2024, pp. 876–890.
14. G. Wang, R. Hildebrant, A. Chio et al., “BatchIT: Intelligent and efficient batching for IoT workloads at the edge,” Proc. IEEE/IFIP NOMS, 2024.

---

## Phụ lục A — Bảng ký hiệu đọc nhanh

| Ký hiệu | Ý nghĩa |
|---|---|
| `T/E/Q/C/X` | Telemetry / egress / query / command / overhead control |
| `T_epoch` | Độ dài một epoch điều phối |
| `C_cpu` | Tổng core khả dụng |
| `R_cmd` | Core đặt trước cho command |
| `c_ctl` | Overhead CPU control/scheduler |
| `P_opt` | Core còn lại để chia cho T/E/Q |
| `f_k` | Core quota cấp cho lớp `k` |
| `W_k` | Công CPU ước lượng của lớp `k` trong epoch (core·s) |
| `c_f`, `c_m` | CPU cost cố định mỗi batch và mỗi mẫu |
| `s_f`, `s_m` | Thời gian writer cố định mỗi epoch và mỗi mẫu |
| `β` | Số mẫu trong một batch |
| `B_i` | Backlog mẫu tại node `i` |
| `Q_i` | Ledger bền của node/stream `i` |
| `U_i` | Byte đang chờ ở uplink |
| `F_i` | Byte đã gửi nhưng chưa ACK commit |
| `X*` | Utility của các job đã đạt điểm thành công trong horizon/drain quy định |
| `F_min` | Tỷ lệ phục vụ thấp nhất trong các lớp |
| `N_supported^tested` | Quy mô lớn nhất trong tập đã thử đạt toàn bộ SLO/repetition đã khai báo |
