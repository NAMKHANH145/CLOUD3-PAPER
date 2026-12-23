# Yêu cầu minh chứng cho bài Effective-Return CPU Scheduling

Dec 23, 2026 · @Vinh Tran-Quang

Chào Khánh,

Nhóm dự định nộp bài tới Journal of Systems Architecture (Q1), phương án hai là Internet of Things của Elsevier. Trước khi sửa bài, cần kiểm tra lại số liệu từ mã nguồn và log gốc. Khánh gửi giúp các mục dưới đây, ưu tiên nhóm A trước.

Mục nào không còn hoặc chưa từng lưu thì ghi rõ là không có. Không tạo lại log cũ; nếu phải chạy lại thì ghi là lần chạy mới, kèm ngày chạy.

## A. Cần trước để kiểm tra kết quả chính

* ☐ **A1. Mã nguồn.** Quyền đọc kho CLOUD3-PAPER (tài liệu [53]), gồm gateway Go, decision engine, mô phỏng Python và Batsim, script vẽ hình và tính thống kê.
* ☐ **A2. Bảng đối chiếu commit.** Mỗi bảng và hình trong bài ứng với commit nào, lệnh chạy nào và thư mục log nào.
* ☐ **A3. Log thô của Bảng VII.** Log theo từng epoch của Group A (12 block), Group B (7 block) và nhánh B7 ban đầu bị lỗi. Ghi rõ độ dài mỗi lần chạy và thời điểm đổi pha của E1, E2.
* ☐ **A4. Số batch hết hạn TTL.** Với từng sink và từng chính sách: số batch tạo ra, được ACK, bị NACK, hết hạn 15 s, và còn trong ledger khi kết thúc. Batch hết hạn bị xóa hay được giữ lại?
* ☐ **A5. Giao thức khóa trước.** File giao thức và các phụ lục, kèm thời điểm commit. Group B được định trước hay thêm sau khi xem kết quả Group A?
* ☐ **A6. Các lần chạy bị loại.** Danh sách 23 lần chạy sơ bộ và một block pilot, kèm lý do và log nếu còn.

## B. Mô phỏng và mô hình

* ☐ **B1. Bảng VI và XI.** File cấu hình, seed và kết quả từng seed của Batsim/SimGrid.
* ☐ **B2. Đầu vào của X̃\* = 0,8077.** Log lần hiệu chuẩn và script tính. Cần giải thích vì sao Batsim đạt 0,8116 và 0,8149, cao hơn giá trị này.
* ☐ **B3. Bảng V.** Cấu hình các bộ thử và nghĩa của “node” ở quy mô 1.200-3.200 node.

## C. Testbed và thiết bị IoT thật

* ☐ **C1. Ảnh và sơ đồ.** Ảnh testbed, sơ đồ kết nối giữa ESP32, Jetson Nano, broker và máy chủ backend.
* ☐ **C2. Phiên bản.** Firmware ESP32, L4T, Go, Mosquitto, PostgreSQL/TimescaleDB, và cấu hình ghim nhân CPU.
* ☐ **C3. 11 trace ESP32.** File gốc, cảm biến đã dùng, nơi thu, thời gian thu và tần suất lấy mẫu.
* ☐ **C4. Nguồn tải của Bảng VII.** Thí nghiệm hai sink dùng ESP32 thật hay bộ sinh tải?
* ☐ **C5. Log hệ thống.** Nhiệt độ, tần số CPU và tegrastats trong lúc chạy, nếu có.

## D. Câu hỏi về cài đặt

Trả lời ngắn và chỉ tới file, dòng mã tương ứng.

1. Nếu một sink hỏng ngay từ lúc khởi động và chưa có ACK nào, mã có tiếp tục dùng prior π như Thuật toán 1 không?
2. Khi nhận NACK hoặc quá thời gian chờ, biến inflight có giảm không? Thuật toán 4 chưa thể hiện điều này.
3. AIMD (B8) giảm cap khi có một NACK bất kỳ trong epoch, hay theo tỷ lệ NACK? Đã thử tham số khác chưa?
4. Retry có exponential backoff không? Nếu không, khoảng cách giữa hai lần gửi lại là bao nhiêu?

## E. Bài viết

* ☐ **E1. Mã nguồn LaTeX,** file .bib và file gốc của các hình.
* ☐ **E2. DOI hoặc đường dẫn của toàn bộ tài liệu tham khảo.** Xem trước [11] và [38], vì tìm thử chưa thấy hai tài liệu này.
* ☐ **E3. Tình trạng công bố.** Bài hoặc một phần bài đã nộp, đăng ở hội nghị hay đưa lên arXiv chưa?

## F. Khả năng chạy thêm thí nghiệm

Chưa cần chạy ngay. Khánh cho biết testbed còn hoạt động không, và mỗi việc dưới đây mất khoảng bao lâu:

* ☐ **F1.** Thêm hai baseline: retry có exponential backoff, và B2 có ước lượng xác suất gửi thành công q.
* ☐ **F2.** Chạy trên Jetson ở ít nhất một giá trị q khác 0,40 và một mức tải khác.
* ☐ **F3.** Thay chữ ký RSA-3072 bằng Ed25519 và ECDSA để đo lợi ích khi retry rẻ hơn.
* ☐ **F4.** Chạy đầu cuối với ESP32 thật và hai sink.
* ☐ **F5.** Thử lỗi đường truyền bằng tc netem, ngoài NACK do backend tạo ra.

## Cách gửi

* Mã nguồn: cấp quyền đọc kho GitHub, hoặc gửi file nén kèm mã commit.
* Log: giữ nguyên file gốc (CSV, JSON hoặc SQLite), đặt thư mục theo mã mục, ví dụ A3\_groupA/. Thêm một file README giải thích tên cột và đơn vị.
* Trước khi gửi, bỏ mật khẩu, khóa riêng TLS và khóa ký ra khỏi mã nguồn và log.
