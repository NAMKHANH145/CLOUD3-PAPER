# Nhận xét bản thảo “Effective-Return CPU Scheduling and Its Predictive Operating Envelope for IoT Gateways”

Dec 23, 2026 · @Vinh Tran-Quang

**Kết luận: cần sửa lớn (major revision), chưa nên nộp ở dạng hiện tại.** Ý tưởng rõ và thực nghiệm phần cứng nghiêm túc. Tuy vậy, tóm tắt nói mạnh hơn dữ liệu ở vài điểm mà phản biện dễ phát hiện, Thuật toán 1 có một lỗi khởi động, và cách xử lý batch hết hạn TTL mâu thuẫn với tuyên bố “không bỏ telemetry”.

**So với mục tiêu Q1/Q2:** theo đánh giá của tôi, bài có thể nhắm Q2 sau khi sửa bốn lỗi ở mục đầu và thêm các baseline còn thiếu. Để cạnh tranh ở Q1, cần thêm thí nghiệm HIL ở nhiều mức q và tải, và chứng minh lợi ích còn tồn tại khi chi phí retry thấp hơn RSA-3072.

## Điểm mạnh nên giữ

* **Ý tưởng gọn và có ích.** Dùng ACK đầu cuối thay cho độ dài hàng đợi để chia CPU là một góc nhìn hợp lý, chi phí chạy rất thấp (1,228 µs mỗi epoch).
* **Có thực nghiệm trên phần cứng thật**, so sánh theo cặp khối, ngẫu nhiên hóa thứ tự, hiệu chỉnh Holm và có báo cáo các lần chạy bị loại.
* **Trung thực về vùng không có lợi.** Bài nêu rõ khi nào phương pháp chỉ ngang chia đều. Đây là điểm phản biện thường đánh giá cao.
* **Số học phần lớn khớp.** Tôi tính lại X̃ ở Bảng VII, X̃\* = 0,8077, mức lợi fluid 5,59%, p Holm, Kendall τ = 0,78 và MAE = 0,60 pp; tất cả đều đúng trong sai số làm tròn.

## Lỗi phải sửa trước khi nộp

### 1. Tuyên bố về AIMD (B8) trái với chính Bảng XI

Tóm tắt nói phương pháp vượt cả tám baseline và mô phỏng “corroborates these gains”. Nhưng ở cùng điểm q = 0,40, Batsim cho B8 **thắng** EFF 30/30 seed (Bảng VI). Trong Bảng XI, B8 thắng ở 6/11 ô:

| Tải | B8 thắng EFF tại q | EFF thắng B8 tại q |
| --- | --- | --- |
| 0,48P | không có | 0,90; 0,50; 0,30 |
| 0,80P | 0,90; 0,50; 0,40; 0,30 | 0,70 |
| 1,05P | 0,70; 0,50 (tới 2,82%) | 0,90 |

Vì vậy câu “at this single 0.80P, q = 0.40 sweet spot” (mục V-C) là sai. Tóm tắt cần nêu rõ B8 thắng ở phần lớn các ô có tải vừa và cao.

Trên phần cứng, EFF hơn B8 2,28% theo X̃ nhưng B8 tốt hơn ở bốn chỉ số khác:

| Chỉ số (Group B) | EFF | B8 |
| --- | --- | --- |
| CPU egress lãng phí, E1/E2 | 0,283 / 0,184 | 0,154 / 0,087 |
| Query bị từ chối | 5,62% | 3,46% |
| p99 query | 13,1 ms | 11,5 ms |
| Goodput ΣE (utility/s) | 22.288,7 | 22.553,5 |

### 2. “Không bỏ telemetry” mâu thuẫn với TTL 15 s

Bài định vị phương pháp là “telemetry-non-shedding” và viết rằng pipeline IIoT “cannot drop telemetry”. Thí nghiệm HIL lại dùng TTL 15 s cho mỗi batch. Hai sink nhận tổng cộng 24 batch/s nhưng chỉ có 14,58 batch/s được ACK, tức khoảng 39% không được xác nhận.

“Zero drops” trong bài chỉ đếm tràn FIFO ở cảm biến. Cần báo cáo số batch hết hạn theo từng sink và nói rõ chúng bị xóa hay còn trong ledger. Nếu bị xóa, phải bỏ tuyên bố “non-shedding” hoặc giới hạn nó ở khâu ingest.

### 3. Lỗi khởi động trong công thức (6) và Thuật toán 1

Khi Ė = 0, thuật toán dùng prior π. Một sink hỏng **ngay từ lúc khởi động** không bao giờ có ACK, nên Ė luôn bằng 0. Nó giữ nguyên trọng số của sink khỏe trong khi vẫn đốt CPU cho retry.

Điều này trái với câu “w̃ decays smoothly to probe floor” ở mục III-E, vốn chỉ đúng nếu sink từng có ACK. Cách sửa: chỉ dùng prior khi Ẇ ≤ ε (chưa có công việc nào được đo), còn lại dùng Ė/Ẇ kể cả khi bằng 0. Nên thêm một thử nghiệm “sink chết từ đầu”.

### 4. “Zero late queries” không phải là ưu điểm

Cột Qlat bằng 0,00 với **mọi** chính sách ở Bảng VII, kể cả chia đều, vì query vượt ngân sách bị từ chối trước khi chạy. Chỉ số phân biệt được là tỷ lệ từ chối. Ở đó EFF (5,46%) kém B3-B6 (3,75-5,03%) và B8.

Tóm tắt chỉ so với B1 và B2, là hai baseline tệ nhất về mặt này. Cần nêu đánh đổi thật: EFF mất 0,5-1,7 điểm % query so với B3-B6 để được thêm 5,4-9,6 điểm % egress.

## Vấn đề lớn về phương pháp và lý thuyết

### Thước đo và mức lợi

* **Mức lợi phụ thuộc vào X̃.** X̃ lấy trung bình đều bốn lớp, trong đó egress chiếm hai lớp, và đúng là hàm mà EFF được thiết kế để tối ưu. Theo ΣE, EFF chỉ ngang B3-B5 (−0,00% đến −0,13%) và thua B8 1,17%.
* **ΣE cũng không phải phép kiểm tra độc lập.** Với u = 1 : 0,02 : 400, query chiếm khoảng 67% ΣE và egress chỉ khoảng 5%. Nên báo cáo riêng từng lớp và thêm phân tích độ nhạy theo trọng số lớp.

### Baseline

* **B3-B6 gần như là một baseline.** Cả bốn chia đều phần còn lại cho E1 và E2, nên kết quả chỉ nằm trong 0,7546-0,7575. “Tám baseline” nghe mạnh hơn thực tế.
* **B8 có vẻ được cấu hình bất lợi.** Một NACK bất kỳ trong epoch làm giảm nửa cap, nên với q = 0,90 cap vẫn liên tục bị giảm. Cần quét tham số B8, ví dụ giảm theo tỷ lệ NACK.
* **Giải thích “AIMD hồi phục chậm” chưa thuyết phục.** Batsim cũng đảo pha nhưng B8 lại thắng. Mô phỏng nhanh của tôi cho thấy riêng việc B8 bị ghim gần cap 1 trong pha xấu đã cho s\_E trung bình khoảng 0,55, sát mức đo 0,56. Nguyên nhân có thể là cap tối thiểu, không phải độ trễ hồi phục.
* **Thiếu baseline quan trọng nhất:** retry có exponential backoff, và B2 có thêm ước lượng q (chi phí trên mỗi lần gửi thành công). Không có chúng thì chưa tách được đóng góp của bộ lập lịch khỏi việc retry quá dày.

### Workload và phạm vi áp dụng

* **Lợi ích dựa vào retry rất đắt.** Mỗi lần gửi lại phải nén gzip-6 và ký RSA-3072, tốn khoảng 28 ms CPU (0,3336 core ở 12 batch/s). Bài thừa nhận ký trước một lần thì ω tiến về 0 và lợi ích mất. Cần thêm Ed25519 hoặc ECDSA để cho thấy lợi ích còn lại bao nhiêu.
* **Jetson Nano có 4 nhân nhưng chỉ dùng 1.** Với 2 nhân, lợi ích biến mất. Nên đưa giới hạn này vào tóm tắt.
* **Lỗi được tiêm ở backend, không phải ở đường truyền.** Bernoulli NACK độc lập không mô phỏng mất gói, trễ tăng hay lỗi theo cụm. Nên gọi là “backend rejection”, hoặc thêm thí nghiệm với tc netem.

### Operating envelope

* **MAE 0,60 pp trông tốt hơn thực chất.** Ba trong 11 ô có dự đoán bằng 0. Trên tám ô còn lại MAE là 0,81 pp, và fluid luôn dự đoán cao hơn. Ở 1,05P nó cao gấp đôi: 1,50 so với 0,72 và 4,85 so với 2,38.
* **Chỉ kiểm chứng với B2.** Với B1, fluid dự đoán +5,59% còn Batsim cho +47,26%. Bài giải thích do query quá hạn bị loại, nhưng như vậy envelope không dự đoán được trường hợp này. Con số +47% cũng không nên dùng làm kết quả chính.
* **Batsim vượt “fluid optimum”.** EFF đạt 0,8116 và B8 đạt 0,8149, cao hơn X̃\* = 0,8077. Nếu tải mô phỏng khớp đầu vào của X̃\*, thì X̃\* không phải cận trên. Một lý do có thể là mô hình theo từng epoch bỏ qua backlog được gửi bù sau khi sink hồi phục.
* **97,9% dùng nhu cầu từ lần hiệu chuẩn trước.** Nếu dùng d\_T = 0,015 và d\_Q = 0,332 đo ở Group A, giữ nguyên d\_E, thì X̃\* ≈ 0,816 và tỷ lệ còn khoảng 96,9%. Nên báo cáo cả hai.

### Mệnh đề 1

* **Phần (c) gần như giả định luôn kết luận.** Nó giả thiết water-filling đã bão hòa mọi lớp khỏe rồi suy ra tối ưu. Cần điều kiện kiểm tra được theo δ, d và P.
* **Phần (a) nói “bounded gap” nhưng không đưa ra cận.** Có thể bổ sung: X̃\_wf ≥ 2/(1+√K) · X̃\*, tức ít nhất 66,7% khi K = 4. Tôi suy ra từ việc cực tiểu hóa Σδ²/(δ\_max Σδ); tác giả cần tự kiểm tra lại.
* **Phần (b) phát biểu điều kiện cần.** Đoạn “Conversely” chỉ cho điều kiện đủ khi thêm giả thiết CPU thực sự chuyển sang lớp có mật độ cao hơn. Nên tách hai ý.

### Thuật toán và động học

* **Sàn query bị thổi phồng lúc đầu.** Hai EWMA khởi tạo bằng 0 với tốc độ khác nhau, nên sàn cao gấp khoảng 5 lần ở epoch 1 và 1,6 lần ở epoch 40. Các mô phỏng dài H = 40 epoch và warm-up 3 epoch vì vậy đo giai đoạn quá độ. Cần hiệu chỉnh bias kiểu Adam hoặc warm-up dài hơn.
* **Hình 5 không ủng hộ câu chữ.** Khi ACK dừng, w\_E chỉ giảm từ khoảng 0,20 xuống 0,14, ngang dao động trước đó, rồi tăng lại ngay trong lúc stall. “React sharply” và “cuts stalled E” cần sửa. Điều này khớp với giới hạn r\_k bị đóng băng mà mục V-G đã thừa nhận.
* **Thuật toán 4 không cho thấy inflight giảm khi NACK hoặc timeout.** Nếu cài đúng như viết, cửa sổ κ sẽ cạn dần. Cần bổ sung nhánh này.

### Thống kê

* **n = 4 ở thí nghiệm 2 nhân không thể có ý nghĩa thống kê.** p nhỏ nhất của sign-flip hai phía là 0,125. Không thể dùng p = 0,75 để “confirm” Mệnh đề 1(b).
* **“Không khác biệt có ý nghĩa” chưa phải là “ngang nhau”.** Bài có nói điều này nhưng vẫn viết “parity” và “matches”. Nên dùng kiểm định tương đương TOST với biên định trước.
* **Group B là thí nghiệm bổ sung** sau khi sửa lỗi B7, với n = 7. Cần nói rõ giao thức được khóa trước hay sau khi xem Group A. Bảng VII cũng ghi “8-arm” nhưng chỉ có 7 dòng; cần báo cáo kết quả B7 ban đầu.
* **E1 luôn thấp hơn E2** (0,548 so với 0,671) với mọi chính sách, dù hai sink đối xứng. Có thể thời gian đo không chứa số chu kỳ nguyên. Bài chưa nêu độ dài mỗi lần chạy.

## Tính mới và tài liệu tham khảo

Tính mới ở mức vừa phải: cấp CPU theo tiến độ đo được đã có từ lâu. Điểm riêng của bài là dùng ACK đầu cuối, chuẩn hóa theo tải và áp dụng cho gateway nhiều sink. Phần liên quan cần thêm:

* [Steere và cộng sự, OSDI 1999](https://www.usenix.org/legacy/publications/library/proceedings/osdi99/full_papers/steere/steere_html/steere.html): bộ điều khiển phản hồi cấp tỷ lệ CPU theo tiến độ của từng luồng. Đây là công trình gần nhất tôi tìm thấy, và bài chưa trích dẫn.
* “Metastable Failures in the Wild”, OSDI 2022: liên quan đến việc retry làm lãng phí tài nguyên khi quá tải.
* Lập lịch proportional fair trong mạng không dây: tỷ số r/V̇ có dạng tương tự “tốc độ tức thời trên tốc độ trung bình”. Nên so sánh trực tiếp.

Câu “no prior study…” ở mục II-D nên viết mềm hơn, ví dụ “to our knowledge”.

Tài liệu [54] (NIST SP 800-57) nói về quản lý khóa, không phải nguồn chuẩn cho RSA-PSS. Nên dùng FIPS 186-5 hoặc RFC 8017.

Tôi tìm thử bốn tài liệu và thấy [15] và [20]. Tìm kiếm không ra [11] và [38], đều ghi năm 2026. Điều này chưa có nghĩa là chúng sai, nhưng tác giả cần đối chiếu DOI của toàn bộ danh mục.

## Lỗi nhỏ và trình bày

* **Mật độ quá cao.** Mục V có quá nhiều chiến dịch và con số trong mỗi đoạn. Nên giữ Bảng VI, VII và XI làm trục chính, chuyển phần còn lại sang phụ lục.
* **Tóm tắt dài và nhiều số.** Nên còn 3-4 con số, trong đó có một con số bất lợi.
* **Thiếu hình của envelope.** Đây là đóng góp thứ hai nhưng chỉ có bảng. Cần bản đồ nhiệt theo ω\_E và nhu cầu chưa đáp ứng.
* **Bảng V dùng baseline yếu** (static-weight fair không chuẩn hóa theo tải). Trên lưới history-only, EFF có ΔX̃ = +0,0000 so với chính baseline này; cần giải thích vì sao lợi ích biến mất.
* **Quy mô 1.200-3.200 node** không ăn khớp với bài toán một gateway. Cần nói “node” ở đây là gì.
* **Bảng VIII có CI bằng ±0,0** cho tỷ lệ trễ 1,3% và 79,1% qua 10 lần chạy thật. Cần thêm chữ số hoặc giải thích.
* **Kiểm định không nhất quán.** Mục V-A nói dùng Wilcoxon cho single-sink, nhưng mục V-D và V-F báo cáo t.
* **“Starvation-free”** ở kết luận chưa được chứng minh. Mục V-G còn thừa nhận w\_min chưa được chuẩn hóa theo thang.
* **Hình 1 vẽ một luồng egress**, trong khi kết quả chính dùng hai sink. Hình cũng nên ghi rõ thí nghiệm multi-sink dùng bộ sinh tải hay ESP32.
* **Dấu câu:** thay “ - ” bằng em dash hoặc dấu phẩy. Cỡ chữ danh mục tham khảo và các thuật toán quá nhỏ, cần kiểm tra theo template của nơi nộp.
* **Tên file ghi “Measured”, tiêu đề ghi “Predictive”.** Với bằng chứng hiện có, “Measured” phù hợp hơn.

## Việc cần làm, theo thứ tự ưu tiên

**Chỉ cần sửa bài hoặc phân tích lại log**

* ☐ Viết lại tóm tắt, mục V-C và kết luận về B8, query trễ và query bị từ chối
* ☐ Báo cáo số batch hết hạn TTL và sửa tuyên bố “non-shedding”
* ☐ Sửa Mệnh đề 1, mô tả Hình 5 và Thuật toán 4
* ☐ Báo cáo MAE theo từng vùng, thêm so sánh fluid với B1, giải thích việc vượt X̃\*
* ☐ Bổ sung tài liệu liên quan và đối chiếu DOI

**Cần chạy thêm thí nghiệm**

* ☐ Sửa công thức (6) và bias của EWMA, rồi chạy lại các cấu hình chính
* ☐ Thêm baseline exponential backoff và B2 có ước lượng q
* ☐ Quét tham số B8 trên cả Batsim và HIL
* ☐ Quét chi phí mỗi lần gửi (Ed25519, ECDSA, RSA) trên HIL
* ☐ Chạy HIL ở ít nhất một giá trị q khác và một mức tải khác, vì hiện chỉ có q = 0,40
* ☐ Tăng n cho thí nghiệm 2 nhân và dùng TOST

## Minh chứng cần Khánh cung cấp

| Minh chứng | Dùng để kiểm tra |
| --- | --- |
| Mã nguồn gateway Go, decision engine, mô phỏng, kèm commit đã dùng cho từng bảng | Công thức (6), xử lý NACK/timeout, cấu hình B1-B8 |
| Log thô theo epoch của Group A, Group B và lần chạy B7 ban đầu | Tính lại Bảng VII, độ lệch E1/E2, độ dài mỗi lần chạy |
| Số batch hết hạn TTL và số dòng còn trong ledger theo từng sink | Tuyên bố “non-shedding” |
| Giao thức khóa trước, có thời điểm commit, và danh sách lần chạy bị loại | Group B được định trước hay bổ sung sau |
| Cấu hình và seed của Batsim, đầu vào tính X̃\* | Vì sao mô phỏng vượt X̃\* |
| Ảnh testbed, sơ đồ kết nối, phiên bản firmware ESP32 và L4T | Thí nghiệm chạy trên thiết bị thật |
| 11 trace ESP32 gốc và mô tả nơi, thời gian thu | Nguồn gốc dữ liệu thực địa |
| Log nhiệt độ, tần số CPU và tegrastats trong lúc chạy | CPU bị giảm xung hoặc nhiễu |

Thí nghiệm multi-sink chính dường như dùng bộ sinh tải thay cho ESP32. Nên có ít nhất một lần chạy đầu cuối với ESP32 thật và hai sink.
