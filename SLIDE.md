# Lập lịch CPU trên Gateway IoT: khi nào chọn trọng số có ích?

## Weight-Vector Feasibility and the Scheduling Ceiling on Resource-Constrained IoT Gateways

- Báo cáo định hướng với thầy
- Mô hình thử: Node ESP32 · Gateway Jetson Nano · Server PC (HomeServer)
- Bằng chứng đóng băng tại commit `4fcf644`; bản thảo 16 trang

---

# Abstract

Gateway IoT có ngân sách xử lý cố định nhưng phải phục vụ cùng lúc bốn việc: nhận dữ liệu cảm biến, gửi dữ liệu đã lưu lên máy chủ, trả lời truy vấn và chuyển lệnh điều khiển. Khi tải tăng hoặc đường truyền lên chậm lại, nút thắt có thể chuyển từ bộ xử lý sang bộ ghi hoặc đường truyền. Các cách xử lý tại CPU như tăng kích thước lô hay giữ ưu tiên cố định khi đó không cải thiện được chất lượng phục vụ. Đề tài thiết kế một cơ chế lập lịch CPU theo chu kỳ ngắn, tự điều chỉnh theo kết quả thực tế của từng lớp công việc, rồi xác định đường bao vận hành của cơ chế, tức nêu rõ phạm vi nó phát huy tác dụng.

Ý tưởng cốt lõi là không ấn định trước phần CPU của mỗi lớp chỉ dựa trên độ dài hàng đợi, mà căn cứ vào hiệu quả mà CPU vừa tạo ra. Một lớp đang chuyển hóa CPU thành dữ liệu được máy chủ xác nhận sẽ giữ hoặc tăng phần CPU; một lớp tiêu CPU nhưng không tạo ra kết quả tương ứng thì bị giảm phần cấp phát. Bên cạnh cơ chế chính, đề tài tách riêng cơ chế gộp giá trị mới nhất cho những luồng mà ứng dụng chỉ cần trạng thái hiện tại, đếm riêng là đã gộp chứ không tính là mất dữ liệu.

Quá trình đánh giá dùng mô phỏng hiệu chuẩn bằng số đo trên thiết bị thật, các lượt thử có tham số đăng ký trước, tập kiểm tra độc lập, độc lập simulator Batsim/SimGrid, và ba board ESP32 vật lý. Kết quả cho thấy cơ chế lập lịch cải thiện chất lượng phục vụ khi CPU là nút thắt và giảm nhẹ khi đường truyền lên là nút thắt. Như vậy đóng góp trước hết là bộ lập lịch CPU tự điều chỉnh theo kết quả thực tế; đường bao vận hành đo bằng số liệu là phần dùng để nêu khi nào nên bật cơ chế và khi nào nên giữ chia đều. Cần nói rõ một giới hạn: cơ chế chuyển chế độ mới là một quy tắc thiết kế có nhánh trên chưa được kiểm chứng, chưa phải thuật toán tự động đã validate. Nghiên cứu tiếp theo hướng tới nhận diện tự động nút thắt và thử trên nhiều thiết bị hơn.

**Index terms:** IoT edge gateway, CPU scheduling, backlog-aware resource allocation, weight-vector feasibility, operating envelope, measurement-driven evaluation.

---

# Trạng thái: đã làm và sẽ làm tiếp

**Đã làm**

- Chốt thuật toán và mô hình: trọng số từ lợi nhuận thực tế, max-min, sàn thời hạn, bảo hiểm đói, đóng khoảng thiếu hụt.
- Khoanh vùng đường bao vận hành: có lợi khi CPU là nút thắt; giảm khi uplink kẹp; hòa khi tải rất cao.
- Kiểm thử mô phỏng, holdout, Batsim/SimGrid, và phần cứng Jetson + 3 board ESP32.
- Ghi nhận đầy đủ các kết quả âm và các cổng thất bại.

**Sẽ làm tiếp**

- Phát triển cơ chế tự nhận diện giới hạn vận hành (bật hoặc nhường), có đăng ký trước độ trễ và tỉ lệ cảnh báo sai.
- Cập nhật firmware ESP32 để phát luồng kèm số phiên bản, rồi mới đo được ngữ nghĩa trên phần cứng.
- Mở rộng thử nghiệm trên nhiều board vật lý với vai trò rõ: Node cảm biến và Gateway.

---

# 1. Introduction

Các mạng cảm biến đang được triển khai ngày càng rộng rãi trong sản xuất, giám sát môi trường và cơ sở hạ tầng. Ở nhiều nơi, hàng trăm đến hàng nghìn nút cảm biến cùng gửi dữ liệu về một điểm tập trung. Điểm này là một gateway IoT đặt giữa các nút cảm biến và máy chủ, có nhiệm vụ nhận dữ liệu, lưu trữ tạm thời, chuyển tiếp lên máy chủ, trả lời truy vấn và truyền lệnh điều khiển xuống. Tài nguyên của gateway là cố định, trong khi số nút và tần suất dữ liệu tăng.

Trong vận hành thực tế, các công việc kể trên không diễn ra riêng lẻ. Khi nhiều nút cùng gửi dữ liệu, khi có truy vấn cần xử lý gấp, hoặc khi đường truyền lên bị gián đoạn rồi phục hồi, dữ liệu tồn đọng tăng nhanh và cả bốn công việc cùng tranh một bộ xử lý. Nơi giới hạn tốc độ xử lý không cố định: có lúc là bộ xử lý, có lúc là bộ ghi dữ liệu hoặc đường truyền. Một cách phân bổ thiết kế cho tình huống cụ thể có thể trở nên vô ích khi tình huống thay đổi.

Các cách xử lý thường dùng hiện nay chỉ giải quyết được một phần vấn đề. Tăng kích thước lô giúp giảm chi phí cố định trên mỗi lần xử lý nhưng không giảm chi phí tính trên từng mẫu, đồng thời có thể làm chậm thời hạn phản hồi. Giữ ưu tiên cố định cho từng loại công việc thì đơn giản nhưng không phản ánh loại công việc nào đang thực sự tạo ra kết quả. Dành riêng tài nguyên cho lệnh điều khiển bảo vệ được thời hạn của lệnh, nhưng chưa trả lời chia phần xử lý còn lại như thế nào. Khi nút thắt nằm ở bộ ghi hoặc đường truyền, dồn thêm CPU cho một công việc không làm nó nhanh hơn.

Từ bối cảnh đó, vấn đề của đề tài là: **làm thế nào để một gateway có ngân sách xử lý cố định tự điều chỉnh phân bổ tài nguyên theo kết quả công việc thực sự, đồng thời nhận biết phạm vi mà cách điều chỉnh đó có lợi để quay lại cách chia khác khi không còn phù hợp.**

---

# 1.1. Câu hỏi nghiên cứu và câu trả lời hiện có

Ba câu hỏi được đặt ra từ đầu, và mỗi câu đã có một câu trả lời đo được, kể cả khi câu trả lời là âm:

| Câu hỏi | Câu trả lời hiện có | Mức bằng chứng |
|---|---|---|
| Phân bổ theo lớp có thắng chia đều khi CPU tạm thời bị tranh chấp không? | Có, trung bình: `+0,2020` trên 36 cấu hình hiệu chuẩn; ngoài mẫu `+0,0171` so với đối chứng mạnh nhất | Mô phỏng hiệu chuẩn + holdout; tiêu chí strict từng trường hợp **trượt** |
| Có tách được phần cải thiện của cơ chế ngữ nghĩa không, và hai phần có cộng được không? | Tách được, nhưng **không cộng được**: tương tác âm `−4,56` và `−4,90` điểm phần trăm | 32 instance holdout, 4 nhánh |
| Quy tắc ngừng có lợi ở đâu, và ranh giới đó có quan sát được trên gateway thật không? | Có: khi đường truyền lên kẹp giá trị, hoặc khi CPU không còn là nút thắt; trên hardware mới xác nhận chiều, chưa tự nhận diện được | 3 board, 18 lượt cơ chế; bộ phân loại **thất bại** |

Điểm quan trọng: câu trả lời thứ ba là **ranh giới**, không phải “thắng mọi nơi”.

---

# 1.2. Đóng góp

1. **Cơ chế lập lịch (đóng góp chính):** giữ nguyên estimator, allocator, admission và sàn thời hạn; thay nguồn trọng số bằng lợi nhuận thực tế trên mỗi lõi·giây, chuẩn hóa theo giá trị được chào.
2. **Cơ chế phụ tách riêng:** gộp giá trị mới nhất cho luồng `latest`; được đo như một ablation, không gộp phần cải thiện vào cơ chế chính.
3. **Đường bao vận hành:** phát biểu khi nào không trọng số nào có thể giúp, bằng vùng ổn định `f_E/f_T ≥ ρ` và một điều kiện cần trên vector trọng số.
4. **Kỷ luật bằng chứng:** ba loại số khác nhau được giữ tách biệt, và mọi kết quả âm được giữ trong hồ sơ.

Điều **không** nằm trong đóng góp: cơ chế chuyển chế độ tự động. Nó là quy tắc thiết kế, chưa validate.

---

# 1.3. Phạm vi

- Một gateway, chu kỳ điều chỉnh ngắn (500 ms trên hardware), ba nhóm công việc cạnh tranh trực tiếp T/E/Q, cộng lớp lệnh điều khiển C được bảo lưu.
- Các hướng như xử lý theo lô, cho mượn ngân sách hay điều tiết đầu vào được giữ làm điểm so sánh, không phải đóng góp.
- Kết quả gồm mô phỏng hiệu chuẩn bằng số đo thiết bị thật, các lượt có tham số đăng ký trước, tập kiểm tra độc lập, độc lập simulator Batsim/SimGrid, và bản ghi tín hiệu từ ba board ESP32 khác loại.
- Quy mô `1000–3200` nút là **mô phỏng logic đã hiệu chuẩn**, không phải hardware tương ứng.

---

# 2. Related work

Các nghiên cứu dưới đây được nhóm theo chính những vấn đề thực tế. Các nhóm này giúp thấy rõ mỗi hướng giải quyết được gì và còn bỏ sót gì trước khi xác định đóng góp của đề tài.

**Hướng thứ nhất — gom dữ liệu để giảm chi phí cố định.** BatchIT và cách gom gói của Nagle giảm số lần xử lý bằng cách gửi nhiều mẫu trong cùng một lô. Cách này có ích khi chi phí khởi tạo lô lớn, nhưng chi phí trên từng mẫu vẫn còn và lô càng lớn thì thời hạn phản hồi càng dễ trễ. Hướng này giảm một phần chi phí, không giải quyết việc phân bổ CPU khi nhiều công việc tranh nhau.

**Hướng thứ hai — chia tài nguyên theo nhu cầu hoặc hàng đợi.** Fair queue có trọng số, max-min, các biến thể trên switch lập trình được và kiểm soát quá tải trong microservice là nền tảng để chia công bằng và giữ thời hạn. Chúng thường lấy trọng số từ lượng công việc đang chờ hoặc nhu cầu khai báo, và ngầm coi mọi thiếu hụt đều cứu được bằng thêm CPU. Một thiếu hụt do đường truyền chậm hay do mẫu đã rơi tại nút thì không cứu được bằng CPU. Đề tài giữ nguyên tắc chia max-min nhưng đổi nguồn trọng số.

**Hướng thứ ba — bảo vệ thời hạn và ưu tiên luồng điều khiển.** Điều phối theo thời hạn cứng và dành riêng tài nguyên bảo vệ rất tốt lệnh điều khiển. Nhưng chúng dừng ở việc bảo vệ luồng đó, chưa trả lời chia phần xử lý còn lại khi nút thắt đổi chỗ.

**Hướng thứ tư — độ mới dữ liệu và ngữ nghĩa luồng.** Nghiên cứu độ mới thông tin trả lời trạng thái tại người nhận cũ bao nhiêu và nên gửi lúc nào. MQTT retained giữ giá trị cuối tại máy trung chuyển nhưng vẫn chuyển mọi bản cập nhật, nên số bản và công CPU của lớp dữ liệu đã lưu không giảm. Đề tài đặt câu khác: với luồng chỉ cần trạng thái mới nhất, có c��n gửi bản cũ chưa gửi không? Nếu đã có bản mới hơn cho cùng khóa, xóa bản cũ ngay trước khi truyền, đếm riêng là đã gộp.

**Hướng thứ năm — điều phối biên và phản hồi áp lực.** INVAR, EdgeCore, Tango, chuyển tác vụ theo phụ thuộc, điều khiển theo áp lực hàng đợi và kiến trúc Cloud - Edge - Device gắn trọng số với năng lượng, phụ thuộc tác vụ hoặc độ trễ. Đề tài cùng ý tưởng phản hồi nhưng hẹp hơn: một gateway, ngân sách cố định, chu kỳ ngắn, ba nhóm việc cạnh tranh trực tiếp.

---

# 2.1. Khoảng trống chung

Các hướng một và ba giảm chi phí hoặc bảo vệ thời hạn nhưng không tự điều chỉnh theo kết quả thực tế. Hướng hai tự điều chỉnh theo hàng đợi nhưng vẫn coi mọi thiếu hụt đều cứu được bằng CPU. Hướng bốn xử lý ngữ nghĩa mà không quyết định phân bổ CPU. Hướng năm có phản hồi nhưng trong hệ thống lớn hơn một gateway. Đặc biệt, **không hướng nào nêu rõ phạm vi mà cơ chế của mình có lợi và phạm vi nên quay lại cách chia khác.**

Đề tài lấp khoảng trống đó bằng ba điểm:

1. lấy trọng số từ dữ liệu đã được máy chủ xác nhận thay vì từ độ dài hàng đợi;
2. tách riêng cơ chế giá trị mới nhất để không gộp phần cải thiện;
3. đưa ra đường bao vận hành mô tả nơi nên bật cơ chế và nơi nên giữ cách chia cũ.

---

# 3. Mathematical foundation

# 3.1. Chu kỳ điều khiển và ngân sách xử lý

Bộ lập lịch làm việc theo từng chu kỳ dài `T_epoch`; trên phần cứng thử nghiệm, bộ đếm thời gian kích hoạt sau mỗi 500 ms. Mỗi lần kích hoạt, gateway chụp đồng thời các bộ đếm dưới cùng một khóa, áp dụng quy tắc, rồi mới gửi phần dữ liệu đã lưu nằm trong phần xử lý được cấp.

```text
P_opt = C_cpu − R_C − c_ctl                                   (1)
```

- `P_opt` — ngân sách thực tế cho ba lớp T/E/Q, tính bằng lõi.
- `C_cpu` — năng lực xử lý toàn bộ của gateway.
- `R_C` — phần bảo lưu cho lệnh điều khiển; không bao giờ bị cắt.
- `c_ctl` — chi phí điều phối của bộ lập lịch trong một chu kỳ.

Biến thể cho mượn ngân sách lệnh từng thử là `P = P_opt + b_C` (2), và đã bị loại: CPU đã tiêu không thu hồi lại được, độ trễ thu hồi khoảng `434 ms` trong lượt tranh chấp so với `0,037 ms` trong lượt nhẹ. Con số này giữ lại như bằng chứng thuật toán chưa tối ưu, không phải tham số cần chỉnh.

Nhu cầu của lớp `k` đổi sang số lõi tương đương:

```text
d_k = W_k / T_epoch                                            (3)
D   = Σ_k d_k                                                  (4)
Σ_k f_k = P_opt                                                (5)
```

- `W_k` — khối lượng công việc đã đăng ký của lớp `k`, lõi·giây.
- `d_k` — nhu cầu của lớp `k` trong chu kỳ, lõi.
- `D` — tổng nhu cầu ba lớp.
- `f_k` — phần xử lý thực sự được cấp cho lớp `k`.

Nếu `D ≤ P_opt`, mọi lớp nhận đủ nhu cầu. Tranh chấp chỉ xuất hiện khi `D > P_opt`; đó là điểm một quy tắc phân bổ trở nên cần thiết.

---

# 3.2. Mục tiêu: giá trị phục vụ chuẩn hóa

Ba lớp có đơn vị khác nhau, nên đưa về cùng một thước đo bằng mức giá trị đã đăng ký:

```text
u_T = 1          (6a)
u_E = 0,02       (6b)
u_Q = 400        (6c)
```

- `u_T` — giá trị mỗi mẫu dữ liệu cảm biến.
- `u_E` — giá trị mỗi byte dữ liệu đã lưu.
- `u_Q` — giá trị mỗi truy vấn trả lời đúng hạn.

Đây là **hợp đồng đã khai báo**, không phải kết quả đo của một tập tải cụ thể; tỉ lệ `1 : 0,02 : 400` có thể tinh chỉnh theo môi trường khác.

Mục tiêu tính trên tập công việc đến trong cửa sổ `[t_0, t_0 + H)`, `H = 40` chu kỳ:

```text
s_k = V_k / V_k^off                                            (7)
X̃   = (s_T + s_E + s_Q) / 3                                    (8)
0 ≤ s_k ≤ 1   →   0 ≤ X̃ ≤ 1                                   (9)
```

- `V_k` — giá trị thực sự hoàn thành trong cửa sổ.
- `V_k^off` — giá trị được chào của công việc đến trong cùng cửa sổ.
- `s_k` — tỉ lệ phục vụ của lớp `k`.
- `X̃` — chỉ số cần tối đa, trung bình ba tỉ lệ.

Ba quy ước quyết định `V_k` và `V_k^off`:

- Dữ liệu cảm biến hoặc đã lưu chỉ hoàn tất khi máy chủ xác nhận sau khi ghi bền; truy vấn chỉ tính khi trả lời trước hạn.
- Công việc đến trong giai đoạn xả tồn đọng có thể hoàn tất nhưng không nằm trong mẫu số của cửa sổ đang xét.
- Một bản bị bản mới thay thế không phải một giá trị được chào riêng: cả giá trị lẫn khối lượng công việc của nó bị loại. Vì vậy cơ chế gộp không thể làm `X̃` tăng giả.

```text
V_Q^off ← V_Q^off + 1     khi truy vấn có thời hạn được tạo       (22a)
V_Q     ← V_Q + 1          chỉ khi câu trả lời về trước hạn       (22b)
```

Kết quả cuối được giữ riêng: đã ghi nhận, đã trả lời đúng hạn, hết hạn, bị từ chối, rơi tại nút, đã bị thay. Gộp tất cả vào một bộ đếm trễ sẽ xóa khác biệt giữa “tiêu CPU vào việc hết hạn” và “kết thúc bằng xác nhận”.

---

# 3.3. Chi phí xử lý và giới hạn vật lý

Với kích thước lô `β`, chi phí xử lý một lô gồm phần cố định và phần tỉ lệ số mẫu:

```text
c(β)        = c_f + β · c_m                                    (10)
c_sample(β) = c_f / β + c_m                                    (11)
X_cpu(β)    = f_T / (c_f/β + c_m)                              (12)
lim(β→∞) X_cpu(β) = f_T / c_m                                 (13)
X_cap = min{ X_cpu , X_writer , R_up / b_sample }             (14)
```

- `c_f`, `c_m` — chi phí cố định mỗi lô và chi phí biên mỗi mẫu; đo trên Go/SQLite tại Jetson: `158,25 µs`; `10,81 µs`.
- `X_cpu` — tốc độ tiếp nhận giới hạn bởi CPU.
- `X_writer` — năng lực ghi của kho dữ liệu.
- `R_up / b_sample` — tốc độ giới hạn bởi đường truyền lên.
- `X_cap` — tốc độ đầu cuối thực tế.

Từ (14) suy ra ba chế độ:

| Chế độ | Điều kiện | Dồn thêm CPU có tăng tốc độ không |
|---|---|---|
| Giới hạn bởi CPU | `X_cpu < X_writer` và `X_cpu < R_up/b_sample` | Có, cho đến khi chạm trần khác |
| Giới hạn bởi bộ ghi | `X_writer < X_cpu` và `X_writer < R_up/b_sample` | Không |
| Giới hạn bởi đường truyền lên | `R_up/b_sample < min(X_cpu, X_writer)` | Không |

Một bộ lập lịch không biết trạng thái của `X_writer` và `R_up` sẽ nhầm giới hạn lưu trữ thành thiếu hụt CPU và cấp nhầm tài nguyên. Đây là lý do không tối đa hóa kích thước lô vô điều kiện.

Bảng hằng số hiệu chuẩn giữ nguyên trong paper; các giá trị chính: `c_f, c_m = 158,25 µs; 10,81 µs` (đo), writer cap `≈72.300 mẫu/giây` (**legacy log, chưa re-verify**), gửi dữ liệu đã lưu `200 µs + 40 ns/byte` (đăng ký), truy vấn `791,25 µs` (đăng ký), tỉ lệ giá trị `1:0,02:400` (thiết kế), `ε, H = 0,02; 40 chu kỳ` (thiết kế).

---

# 3.4. Phân bổ max-min có trọng số

Khi `D > P_opt`, đề tài dùng max-min có trọng số:

```text
f_k = min(d_k , w_k · θ)                                      (15)
Σ_k f_k = P_opt                                              (16)
Nếu Σ_k d_k ≫ P_opt  thì  f_k ≈ w_k · P_opt                  (17a)
Nếu Σ_k d_k ≤ P_opt  thì  f_k = d_k                          (17b)
```

- `θ` — mức nước chung tăng dần.
- `w_k` — trọng số lớp `k`, tính ở mục 3.5.

Một lớp nhận `w_k·θ` đến khi chạm `d_k`, bị cố định tại đó, phần còn lại chia tiếp. Đây là quy tắc phân bổ, **không phải tuyên bố tối ưu toàn cục**. Lệnh điều khiển nằm ngoài phép chia: nhận `R_C` ở (1) và không bao giờ bị tự cắt.

---

# 3.5. Nguồn của trọng số

Với lớp `k`: `V_k^off` giá trị được chào, `E_k` giá trị đã kiếm, `W_k^tot` tổng CPU đã tiêu (lõi·giây).

```text
              ⎧ E_k / W_k^tot   khi E_k > 0 và W_k^tot > 0      (18a)
       y_k =  ⎨
              ⎩ u_k / c_k      trong mọi trường hợp còn lại    (18b)
```

- `y_k` — lợi nhuận thực tế, giá trị kiếm được trên một lõi·giây.
- `E_k` — chỉ tăng khi có xác nhận máy chủ hoặc trả lời đúng hạn.
- `W_k^tot` — CPU đã tiêu cho lớp.
- `u_k / c_k` — mật độ giá trị trên chi phí, dùng làm prior khởi động.

Nhánh (18b) dùng khi lớp chưa kiếm được gì, để công việc đầu tiên đắt không bị đói. Trọng số thô:

```text
w_k^raw = y_k / V_k^off                                        (19)
```

Bốn bước mỗi chu kỳ: loại lớp không có giá trị được chào/đã đóng khoảng thiếu hụt; tính `y_k`; chia `V_k^off` và chặn dưới `ε`; chuẩn hóa rồi max-min:

```text
w_k = max(w_k^raw , ε) / Σ_j max(w_j^raw , ε)                  (20)
E_k / V_k^off ≥ 1   →   w_k = 0                                (21)
```

- `ε` — sàn chống thiếu tài nguyên, cố định `0,02`, không chỉnh trên tập độc lập.
- (21) loại lớp đã xong việc khỏi phân bổ.

`ε` trong (20) và điều kiện (21) là hai cơ chế ngược chiều nhưng bổ trợ: cái đầu bảo vệ lớp chưa có kết quả, cái sau ngăn lãng phí vào lớp đã xong.

Vì sao chia cho `V_k^off`? Nếu chỉ dùng `y_k`, lớp có giá trị được chào nhỏ luôn thắng, dù đóng góp vào (8) như nhau. Chia cho `V_k^off` đổi lợi nhuận thô thành phần đóng góp vào trung bình ba tỉ lệ, nên quy tắc tự thích ứng quy mô.

---

# 3.6. Từ công thức đến đường bao vận hành

Đường bao suy ra từ lợi nhuận cận biên: một phép chia hiệu quả làm bằng nhau lợi nhuận cận biên giữa các lớp còn khoảng thiếu hụt, và quy tắc dùng lợi nhuận trung bình (18) làm xấp xỉ. Xấp xỉ tốt khi lớp chuyển CPU thành giá trị được xác nhận với nhịp ổn định, tức chế độ giới hạn bởi CPU. Khi nút thắt ngoài kẹp `E_k`, thêm CPU không làm `E_k` đổi, lợi nhuận trung bình giảm, quy tắc tự rút CPU về.

Ba tính chất thiết kế:

- **An toàn khởi động:** lớp chưa kiếm được gì dùng mật độ `u_k/c_k` thay vì trọng số không.
- **Bão hòa khi đóng khoảng thiếu hụt:** lớp đã xong bị loại theo (21).
- **Thích ứng quy mô:** cùng một lõi·giây là phần khác nhau của `V_k^off` khi số nút đổi.

Đây là tính chất của quy tắc, **không phải chứng minh tối ưu**. Khi `H` trong (7) và tỉ lệ giá trị trong (6) thay đổi trong phạm vi đăng ký, dấu của phần cải thiện không đổi nhưng độ lớn thay đổi; vì vậy kết quả được trình bày như đường bao, không phải tỉ lệ cố định.

---

# 3.7. Vùng ổn định của pipeline

Khi `E` là stage sau của `T`, hai lớp không còn độc lập: một bản ghi egress chỉ tồn tại vì một lô telemetry đã được nhận. Đơn vị công việc là **fused job** có chi phí `a = a_T + a_E` và giá trị `u = u_T + u_E`.

```text
X̃ = u · min(f_T/c_T , f_E/c_E)
vùng ổn định:  f_E/f_T ≥ ρ = c_E/c_T
```

- `f_T`, `f_E` — phần lõi mà vector trọng số cấp cho hai stage.
- `ρ` — tỉ lệ chi phí stage, đo bằng EWMA của `c_E` và `c_T`.
- Ngoài vùng, stage đắt là nút thắt và thông lượng giảm.

Cần phát biểu chặt hơn: “bất biến theo `w`” chỉ đúng khi thêm điều kiện cân bằng stage và demand caps đã bão hòa; bản thân bất đẳng thức tỉ lệ chưa đủ. Đây là một điểm đang cần chỉnh trong paper.

Điều kiện cần trên vector trọng số:

```text
w_E / w_T ≥ ρ · d_T / d_E ,     d_k = λ_k c_k
```

- `d_k` — công việc được chào của lớp `k`.

Vector vi phạm sẽ bỏ đói egress; vector ngược lại lãng phí vì stage rẻ giữ CPU không dùng được. Đây là **điều kiện cần**, không phải bộ dự đoán thứ tự.

---

# 3.8. Selector chuyển chế độ

```text
ρ = ĉ_E / ĉ_T                       (EWMA của chi phí mỗi lô đo được)
w = backlog vector (w_k ∝ λ_k c_k)   nếu ρ > ρ0
w = realised-yield vector           nếu ρ ≤ ρ0
ρ0 = 3  (hằng số tuyên bố trước, không fit)
```

- `ρ0 = 3` tách pipeline ghép (egress đắt hơn ingest khoảng một bậc) khỏi các lớp độc lập cùng bậc chi phí.
- **Nhưng `ρ0` chưa bao giờ được vượt trong một workload đo được.** Real work cho `ρ` khoảng `0,62–1,20` (E5); trên Jetson với synthetic stress `ρ ≈ 4×10²`, tức chỉ nằm một phía; Batsim crossing family thoái hóa; S1 crossing âm.
- Vì vậy selector là **quy tắc thiết kế có nhánh trên chưa kiểm chứng**, không phải thuật toán đã validate.

---

# 4. Implementation

Mô tả thuật toán: trình tự thao tác, dữ liệu vào, dữ liệu ra và cách bộ đếm được cập nhật. Mọi ký hiệu trong mã giả đã định nghĩa ở mục 3.

## 4.1. Bản đồ chín thuật toán

| # | Việc cần làm | Vào | Ra | Nơi chạy |
|---|---|---|---|---|
| 1 | Tính trọng số từ lợi nhuận thực tế | offered, earned, work, prior, sàn | Ba trọng số | Cả hai |
| 2 | Phân bổ CPU | demand, urgent, budget, epoch, weights, starve, sMax | Ba phần xử lý + cờ không khả thi | Cả hai |
| 3 | Cập nhật bộ đếm theo sự kiện | Sự kiện nhận/xác nhận/gửi/query | Bộ đếm tích lũy | Gateway |
| 4 | Một chu kỳ gateway | Bộ đếm, sổ chờ gửi | Quota, dòng đã gửi, xác nhận | Gateway |
| 5 | Gộp giá trị mới nhất | Row chờ gửi, khóa ứng dụng | Row bị bỏ, offered bị xóa | Gateway |
| 6 | Một chu kỳ mô phỏng | Trạng thái công việc | Quota và kết quả từng việc | Simulator |
| 7 | Suy tập tải từ trace thật | Trace tín hiệu | rate, byte/sample, volume | Simulator |
| 8 | Kiểm bất biến | Dòng kết quả | Hợp lệ hoặc bị loại | Cả hai |
| 9 | Viết lại mã định danh lô | Mã firmware, sequence | Mã mới không trùng | Gateway |

Thuật toán 1 và 2 là lõi quyết định dùng chung cho cả hai đường. Nếu lõi dùng chung, khác biệt kết quả chỉ đến từ nguồn số liệu hoặc tập tải.

## 4.2. Thuật toán 1 và 2

Thuật toán 1 là hàm thuần: không đọc đồng hồ, không trạng thái, không biến toàn cục. Vòng lặp đúng ba lớp, độ phức tạp không đổi theo số nút.

Thuật toán 2 gồm thân chính và ba tiến trình phụ:

- **WaterFill** — đóng băng lớp đã chạm `d_k`, chia phần dư cho lớp còn lại; thứ tự cố định T, E, Q.
- **RaiseToFloors** — nâng lớp dưới sàn thời hạn bằng phần dư của lớp khác, không cắt lớp đang thiếu.
- **StarvationInsurance** — lớp bị đói `starve[k] ≥ sMax` nhận tối thiểu `want = ε·budget` từ lớp có phần dư lớn nhất.

Cờ không khả thi được trả về thay vì giả vờ đã giao đủ bảo đảm thời hạn.

## 4.3. Thuật toán 3–5: đường gateway

- **Alg 3** cập nhật đúng một bộ đếm mỗi sự kiện: `offered[E]` tăng lúc ghi bền, không đợi gửi; `earned` chỉ tăng khi xóa thật một dòng, nên ACK trùng không đếm hai lần; echo của chính gateway bị bỏ qua bằng danh sách đã gửi.
- **Alg 4** chạy mỗi 500 ms: khóa chụp bộ đếm, gọi Alg 1 và 2, gửi prefix trong quota E, chờ ACK sót lại trước khi chốt cửa sổ, rồi kiểm bất biến.
- **Alg 5** gộp latest: nếu có bản mới hơn cùng khóa và chưa gửi, xóa byte cũ khỏi sổ bền, tăng “đã gộp”, trừ `offered[E]` và `work[E]`. Không phải mất dữ liệu.

Giới hạn: firmware hiện phát `history`, nên trên hardware nhánh latest chỉ là kiểm tra hợp lệ; simulator chưa giữ khóa ứng dụng riêng.

## 4.4. Thuật toán 6–9: đường mô phỏng và dữ liệu

- **Alg 6** mô phỏng cùng chuỗi chu kỳ nhưng không có độ trễ MQTT/SQLite.
- **Alg 7** suy tập tải từ trace thật: rate từ batch size và inter-arrival; byte/mẫu từ payload thật.
- **Alg 8** kiểm bất biến cả dữ liệu đo lẫn hàm quyết định.
- **Alg 9** viết lại mã lô ở gateway: firmware tạo một mã ngẫu nhiên mỗi boot, nên nếu không sửa, DB coi mọi lô sau lô đầu là trùng.

## 4.5. Các biến thể bị loại

Ba họ biến thể từng thử trước khi chốt Alg 1/2: cho mượn nguồn tại nút cảm biến; sàn hạn theo deadline; trọng số khoảng thiếu hụt coi mọi thiếu hụt cứu được bằng CPU. Cả ba bị loại; bộ chọn chế độ thắng baseline ở `1500–2000` nút nhưng trung bình theo cặp lại âm. Chúng được giữ làm đối chứng, không phải đóng góp.

---

# 5. Result and discussion

## 5.1. Nguyên tắc kiểm thử

Mỗi cổng có bản đăng ký trước khi đo. Sau khi thấy kết quả holdout, không đổi policy, seed, ngưỡng hay thông số tập tải. Lượt thất bại được giữ để xác định ranh giới claim, không xóa.

- Đối chứng chính: chia đều theo trọng số mật độ giá trị cố định.
- Bốn nhánh: chia đều, semantic-only, backlog-only, kết hợp.
- Bộ mở rộng 41 policy.
- Thước đo chính: `X̃` (8); phụ: tỉ lệ hoàn thành lớp, phân vị trễ, rơi tại nút, số đã gộp, số vi phạm; hardware có thêm số dòng đã ghi sau xác nhận.

---

# 5.2. Tám môi trường kiểm thử

| Môi trường | Kiểm cái gì | Kết quả chính |
|---|---|---|
| 1. Lưới 36 cấu hình | Cơ chế có lợi khi CPU là nút thắt | `+0,2020` `[0,1800, 0,2240]`, 36/36; đây là hiệu chuẩn, **không** ngoài mẫu |
| 2. Holdout 32 cấu hình | Tách phần hai cơ chế | 8 nút: sem `+0,0721`, backlog `+0,1694`, both `+0,1959`; tương tác âm; không cộng |
| 3. Quy mô 1200–3200 nút | Thích ứng quy mô | so với semantic: `8W/7T/1L`, mean `+0,0171` `[0,0020, 0,0322]`; strict **trượt** |
| 4. 11 trace board thật | Ngoại suy dữ liệu vật lý | semantic `11/11`; backlog-only và both `8/11`; 3 trace uplink thua |
| 5. Độ nhạy + headroom | Kết quả không phụ thuộc lựa chọn đo | 18/18 ô giữ dấu, 3 ô hòa; cận trên `3,24` yếu |
| 6. Bàn thử vật lý | Đường dẫn dữ liệu | 24/24 lượt hợp lệ; mỗi lô 40 dòng, 3 sensor |
| 7. Phần cứng cơ chế | Quy tắc trên CPU thật | 18/18 lượt; khan CPU yield `+0,1027`, 3/3, `14.480` vs `9.547` dòng; M1/M3 trượt |
| 8. Thử dự đoán đường bao | Counter có đủ để tự bật không | **Thất bại**: `3/11`, `2/32`, `7/16` |

---

# 5.3. Ba con số không thay thế nhau

| Con số | Nghĩa | Điều kiện |
|---|---|---|
| `+0,2020` | Hiệu chuẩn **trong mẫu** trên lưới 36 | Rule được phát triển trên chính lưới này |
| `+0,0171` | Ước lượng **ngoài mẫu** so với đối chứng mạnh nhất | Holdout quy mô; trung bình dương, không thắng từng trường hợp |
| `+0,1027` | Đo **trên phần cứng**, khan CPU, so với chia đều | 3/3 vòng; chỉ 3 board; truy vấn tổng hợp |

**Không được cộng `+7,2` và `+16,9` điểm phần trăm.** Hai phần chồng lấn: tương tác `−4,56` và `−4,90` điểm phần trăm, âm ở `14/16` ô.

---

# 5.4. Kết quả âm phải giữ

| Trường hợp | Kết quả |
|---|---|
| Gate 10 strict | 8 thắng, 7 hòa, 1 thua; tiêu chí `14/16` **trượt** |
| Gate 10, `em=0,5` | `−2,31` điểm phần trăm |
| Gate 10/11, `rm=8/n` | 12/16 instance thoái hóa; **không sửa gate sau khi thấy kết quả** |
| Gate 12, 3 trace uplink | backlog-only/both âm; không tune |
| Gate 15 | Bộ phân loại counter **thất bại** |
| M5MECH | M1 **trượt**, M3 **trượt** ở tải danh nghĩa (Q trễ `23,33%`), M2 một phần, M4 đạt |
| Batsim | A1 một phần (4/5), A2 **fail** vì không có uplink cost model, A3 pass |
| B1 detector | Probe gốc bất khả thi `0/59` (`δ=0,05 > P_opt=0,024`); B1-R2 `7/11`; B1-R3 `6/11`; cả hai bật yield trên đúng 3 trace thua → **FAIL** |
| Selector crossing | S1 âm; Batsim crossing degenerate; `ρ0=3` chưa từng bị vượt |

---

# 5.5. Phần cứng: Jetson, CPU bão hòa (synthetic stress)

`-epasses 20000`, ghim một lõi, `79%` một core, `n=6` mỗi arm, 60 s:

| Arm | Samples | X̃ |
|---|---:|---:|
| Max-weight | `32.327 ± 1.141` | 0,430 |
| Adaptive (regime) | `31.220 ± 2.346` | 0,435 |
| Greedy | `31.187 ± 1.181` | 0,451 |
| Fixed priority | `30.240 ± 3.065` | 0,403 |
| EDF | `28.427 ± 2.061` | 0,400 |
| Realised yield | `27.433 ± 964` | 0,397 |
| Equal weights | `25.387 ± 714` | 0,392 |

- Spread `27,3%`; equal weights thua backlog-weighting `27%` (`t=13,25`).
- Realised yield chỉ lấy lại `8` trong `27` điểm (`+8,1%` so với equal).
- Adaptive cách arm tốt nhất `3,5%` (`t=1,09`, không significant).
- Cấu hình CPU-bão hòa được chọn **sau** vòng ack-limited, nên là **exploratory**, không pre-registered.
- Năng lượng: `3,97 / 4,23 / 4,91 mJ` mỗi mẫu giao (adaptive/max-weight/fair), power gần như nhau `2,27–2,28 W`.
- Đây là **synthetic stress model**: real gzip không làm bão hòa device này ở tốc độ khả dụng.

---

# 5.6. Thiết bị thứ hai: x86 với gzip thật (E4)

Local broker + `acksvc` (backend giả xác nhận mọi lô), batch `65.536` mẫu (~900 kB), gzip-9, ghim một lõi, `n=6`:

| Arm | Batches | ± SD | Δ vs equal | t |
|---|---:|---:|---:|---:|
| Greedy | 3.445 | 27 | `+23,2%` | 29,0 |
| Realised yield | 3.404 | 484 | `+21,7%` | 3,1 |
| Regime-aware | 3.362 | 573 | `+20,2%` | 2,4 |
| Max-weight backlog | 3.286 | 301 | `+17,5%` | 3,9 |
| EDF | 3.006 | 127 | `+7,5%` | 3,8 |
| Equal weights | 2.797 | 48 | — | — |
| Fixed priority | 934 | 64 | `−66,6%` | −57,0 |

- Real gzip làm egress thành stage đắt: equal weights **cuối bảng** trong các arm còn chạy, family backlog dẫn đầu.
- Nhưng: host chỉ giữ `60–64%` core, ACK path vẫn bind trước; đây là **ranking transfer**, không phải điểm bão hòa thứ hai; backend là stand-in, không phải Postgres durable commit; batch `900 kB` không phải traffic ESP32 `40` mẫu.
- E5: `ρ` đo được `0,62–1,20` trên mọi cấu hình thật, nên nhánh trên `ρ0=3` **không thể chạm tới bằng real work**.

---

# 5.7. Batsim/SimGrid là độc lập, nhưng chưa validate định lượng

| Workload | Fair | Yield | Adaptive | Greedy |
|---|---:|---:|---:|---:|
| near budget | 0,3897 | **0,6693** | **0,6693** | 0,3583 |
| burst | 0,3491 | 0,3579 | 0,3573 | 0,3583 |
| outage | 0,3647 | 0,6019 | 0,6020 | 0,3583 |
| sustained overload | 0,3467 | 0,3372 | 0,3402 | 0,3583 |
| uplink bound | 0,3470 | 0,3402 | 0,3375 | 0,3401 |

- Batsim sở hữu submission/completion, nên scheduler không tự xác nhận mình.
- Nhưng A2 fail (không có uplink cost model), `E` được phục vụ bằng byte budget, `s_E` gần 0, selector không fire trong 5 workload đã hiệu chuẩn, rho-crossing family thoái hóa và có một cell lỗi.
- Vì vậy đây là **independent re-implementation / directional check**, không phải calibration chứng minh envelope định lượng.

---

# 5.8. Điều đã chứng minh được, và điều chưa

| Đã có bằng chứng | Chưa có bằng chứng |
|---|---|
| Conditional gain khi CPU là nút thắt (mô phỏng + hardware khan CPU) | Thắng từng trường hợp ở quy mô lớn |
| Hai cơ chế tách được phần nhưng chồng lấn | Thắng ở `em ≤ 0,5` |
| Đường bao mô tả: có lợi khi CPU bind, giảm khi uplink bind | Đường bao tiên đoán được |
| Hardware data path `24/24`, cơ chế `18/18` | Semantic latest trên hardware |
| Batsim là implementation độc lập | Batsim validate envelope định lượng |
| Real gzip trên x86 đảo ranking như vùng ổn định dự đoán | Điểm bão hòa hardware thứ hai với real egress |
| 11 trace thật: semantic bền `11/11` | Backlog thắng trên trace thật `8/11` |
| Selector chưa bị vượt `ρ0` ở bất kỳ workload nào | Selector là thuật toán tự động đã validate |

---

# 5.9. Đánh giá theo chuẩn IoT-J

**Điểm mạnh.** Trung thực hiếm (giữ negative, withdraw claim cũ), testbed thật, nhiều baseline thật, independent simulator, artifact có raw JSONL cho phần lớn HIL, cover letter trả lời câu hỏi editor.

**Điểm yếu chặn Q1.**

- Selector chưa validate; `ρ0` không thể vượt bằng real work; ba implementation từng khác nhau và còn khác ở gateway (`wT*tCost`, `lamE` từ throughput trước).
- Headline Jetson `27,3%` dựa trên synthetic egress stress.
- Proposition về invariance phát biểu quá mạnh nếu không có assumptions demand-cap/balanced-stage.
- Feasibility test là necessary condition, không phải predictor; session spread `10%` > band `7%`.
- External validity: một Jetson class cho headline, 3 board chỉ data path, query tổng hợp, mô phỏng quy mô lớn.
- Reproducibility: `REPRO-MANIFEST` còn trỏ `validation/simgrid` đã xoá; firmware là symlink tuyệt đối; Zenodo mới là recipe; `env_check.sh` đọc `DATABASE_URL` inline.

**Kết luận trung thực:** hiện là **characterisation/negative-result paper có giá trị**, được đóng khung như một scheduling algorithm. Đó là lý do review gần nhất khuyến nghị **Reject cho IoT-J**, resubmit sau reframing hoặc thêm thí nghiệm.

---

# 5.10. Cách đọc số và ranh giới claim

- Ba con số `+0,2020` / `+0,0171` / `+0,1027` trả lời ba câu khác nhau; **không thay thế nhau**.
- Đường bao nối chúng lại: cơ chế lập lịch là chính, đường bao nêu nơi bật và nơi giữ chia đều.
- Các cách viết **không được phép**: cộng `+7,2 + 16,9`; claim thắng từng trường hợp ở quy mô lớn; claim thắng ở `em ≤ 0,5`; gọi đây là thực nghiệm hiện trường; dùng M5 làm bằng chứng cho đóng góp ngữ nghĩa; gọi đường bao là tiên đoán được; tuyên bố `Q1 accepted`.

---

# 6. Future work

Các hướng dưới đây đều bắt nguồn từ giới hạn đã đo ở mục 5; chưa con số nào trong đó được ước lượng trước. Đây là các hướng **tách artifact mới**, không sửa bằng chứng Phase A.

| Hướng | Lý do từ kết quả | Việc cần làm | Điều thay đổi nếu đạt |
|---|---|---|---|
| Nhận diện trạng thái trực tuyến | Bộ phân loại counter chỉ khớp `3/11`, `2/32`, `7/16`; B1-R2/R3 đều fail | Quan sát **sự đổi** của `s_E` khi tăng cấp phát có kiểm soát vài chu kỳ; đăng ký trước độ trễ `≤2–3` chu kỳ, false-alarm, tiêu chí thắng trên T1/T2/T3; rule 1–2 tham số hoặc leave-one-trace-out | Đường bao từ mô tả sang tiên đoán; gateway tự quyết định bật/nhường |
| Firmware phát luồng kèm số phiên bản | Firmware hiện phát `history`, nên ngữ nghĩa chưa được đo trên hardware | `version` đơn điệu sống qua reboot; `superseded` không phải `lost`; backend không từ chối; chỉ sau đó mới nói semantic-on-HIL | Đóng góp phụ có bằng chứng vật lý cùng đường với đóng góp chính |
| Tập tải độc lập + phần cứng lớn hơn | `12/16` trường hợp quy mô thoái hóa; mới 3 board | Sửa `rm=8/n` trong **đăng ký mới** (không retroactive Gate11); lặp tập tải độc lập; thêm board Node/Gateway; đăng ký trước | Được phép nói về phạm vi rộng hơn ba board |
| Cận trên chặt hơn + cận biên + tách nhịp | Cận trên `3,24` yếu, `5/16` vẫn fixed priority; lợi nhuận trung bình phản ứng chậm | Cận trên chặt hơn (không gọi oracle); `dy/df` với cửa sổ đăng ký trước; tách nhịp điều khiển/báo cáo; thử `EMA/N-ack/marginal`; hợp đồng giá trị/thời hạn khác đăng ký trước, đo lại | Diễn giải headroom trung thực hơn; đường bao mở sang giai đoạn chuyển tiếp |

---

# 6.1. Thứ tự kế hoạch và điều kiện dừng

1. **Trước tiên:** dọn mâu thuẫn nội bộ (title/abstract/Introduction/Conclusion cùng một framing; selector một định nghĩa; Proposition phát biểu đúng assumptions; manifest trỏ đúng file).
2. **Sau đó:** chọn một trong hai đường.
   - **Path A (IEEE Access, khả thi hơn):** reframe thành measurement/characterisation + negative results; không cần hardware mới; khoảng `1,5–2` tuần desk work.
   - **Path B (IoT-J):** thêm workload thật làm egress CPU-bound đồng thời ACK không bind; crossing thật qua `ρ0`; feasibility pre-registered đánh giá blind; interleaved randomized runs; Q quota-enforce; backend durable commit cho device class thứ hai.
3. **Điều kiện dừng:** nếu một hướng không vượt được tiêu chí đã đăng ký, giữ kết quả âm và kết luận hiện tại; không đổi ngưỡng sau khi thấy kết quả. Không dùng subset `1200/1600` làm bằng chứng chính.

---

# 7. Câu hỏi xin ý kiến thầy

1. Hướng đóng khung nên là **stability region/characterisation** (Path A) hay **scheduling algorithm cho IoT-J** (Path B)?
2. Với bằng chứng hiện có, có nên nộp IoT-J sau khi reframe, hay chuyển mục tiêu sang IEEE Access và dành IoT-J cho bản sau khi có hardware mới?
3. Thứ tự ưu tiên trong Path B: workload thật egress-CPU-bound, crossing `ρ0`, hay pre-registered feasibility blind?
4. Ba board hiện tại chỉ đủ cho data path. Có cần ưu tiên thêm board Node hay một Gateway class khác trước?
5. Có nên công bố artifact hiện tại (Zenodo) ngay, hay đợi sau khi reframe để tránh đóng băng một framing chưa chốt?

---

# Tài liệu tham khảo chính

[1] Q. Luo, S. Hu, C. Li, G. Li, and W. Shi, “Resource scheduling in edge computing: A survey,” *IEEE Communications Surveys & Tutorials*, vol. 23, no. 4, pp. 2131–2165, 2021. DOI: 10.1109/COMST.2021.3106401.

[2] X. Zhang and S. Debroy, “Resource management in mobile edge computing: A comprehensive survey,” *ACM Computing Surveys*, vol. 55, no. 13s, pp. 1–39, 2023. DOI: 10.1145/3589639.

[3] B. Wang, D. E. Irwin, P. J. Shenoy, and D. Towsley, “INVAR: Inversion aware resource provisioning and workload scheduling for edge computing,” in *Proc. IEEE INFOCOM*, 2024, pp. 1511–1520. DOI: 10.1109/INFOCOM52122.2024.10621417.

[4] A. Haroon, L. Jin, R. Stoleru, M. Maurice, and R. Blalock, “EdgeCore: Resource dependency-aware multi-tenant orchestration for mobile edge clouds,” in *Proc. IEEE/ACM Symposium on Edge Computing (SEC)*, 2024. DOI: 10.1109/SEC62691.2024.00009.

[5] G. Wang, R. Hildebrant, A. Chio, S. Mehrotra, and N. Venkatasubramanian, “BatchIT: Intelligent and efficient batching for IoT workloads at the edge,” in *Proc. IEEE/IFIP NOMS*, 2024, pp. 1–7. DOI: 10.1109/NOMS59830.2024.10575298.

[6] H. Xu and J. A. Colmenares, “Bouncer: Admission control with response time objectives for low-latency online data systems,” in *Proc. ACM SIGMOD Companion*, 2024, pp. 400–413. DOI: 10.1145/3626246.3653384.

[7] J. Park, J. Park, Y. Jung, H. Lim, H. Yeo, and D. Han, “TopFull: An adaptive top-down overload control for SLO-oriented microservices,” in *Proc. ACM SIGCOMM*, 2024, pp. 876–890. DOI: 10.1145/3651890.3672253.

[8] R. D. Yates, Y. Sun, D. R. Brown III, S. K. Kaul, E. Modiano, and S. Ulukus, “Age of information: An introduction and survey,” *IEEE Journal on Selected Areas in Communications*, vol. 39, no. 5, pp. 1183–1210, 2021. DOI: 10.1109/JSAC.2021.3065072.

[9] M. J. Neely, *Stochastic Network Optimization with Application to Communication and Queueing Systems*, Morgan & Claypool, 2010.

[10] M. Welsh, D. Culler, and E. Brewer, “SEDA: An architecture for well-conditioned, scalable internet services,” in *Proc. ACM SOSP*, 2001, pp. 230–243. DOI: 10.1145/502034.502057.
