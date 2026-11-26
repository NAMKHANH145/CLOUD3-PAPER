ĐỀ CƯƠNG NGHIÊN CỨU (BẢN TIẾN ĐỘ — 27/11/2026)

Lập lịch CPU backlog-aware và đường bao vận hành cho gateway IoT — cơ chế ngữ nghĩa LATEST là đóng góp bổ trợ

Mô tả đề tài: Nghiên cứu phân bổ CPU giữa các tác vụ tiếp nhận dữ liệu cảm biến, truyền dữ liệu lên đám mây và xử lý truy vấn trên gateway IoT. **Đóng góp chính** là bộ lập lịch phân bổ CPU theo lợi nhuận phục vụ thực tế đo được trên từng lớp, kèm đường bao vận hành mô tả khi nào quy tắc đúng và khi nào sai. **Đóng góp bổ trợ** là xử lý luồng dữ liệu theo ngữ nghĩa HISTORY/LATEST, được đo riêng như một phép ablation để tách phần đóng góp. Đề tài gồm mô phỏng thuật toán, nguyên mẫu ba nút ESP32 vật lý – gateway Go – backend TimescaleDB, đánh giá theo các cổng đã đăng ký trước, và xác nhận đường dẫn dữ liệu phần cứng. Bộ baseline 41 chính sách, 11 trace thật và 15 cổng đã chạy ổn định được giữ nguyên làm bằng chứng; không cắt bớt để đáp ứng tiến độ. Bản thảo bài báo đã được hoãn theo kế hoạch riêng, không nằm trong tiến độ báo cáo này.

Tóm tắt đề xuất

Gateway IoT công nghiệp có năng lực tính toán và bộ nhớ hữu hạn, nhưng phải đồng thời tiếp nhận dữ liệu cảm biến (T), truyền dữ liệu lên đám mây (E), xử lý truy vấn (Q), chuyển lệnh điều khiển (C) và thực hiện các chức năng điều phối (X). Các nhóm công việc khác nhau về thời hạn, mức độ ưu tiên và khả năng trì hoãn. Khi tải tăng hoặc kết nối mạng gián đoạn, cách phân bổ CPU và quản lý dữ liệu chờ truyền ảnh hưởng đến thời gian hoàn tất, lượng công việc tồn đọng và dữ liệu được xử lý.

Đề tài nghiên cứu bộ lập lịch CPU theo chu kỳ (epoch) cho gateway IoT, với **hai cơ chế có thứ tự ưu tiên rõ ràng**. Thứ nhất — **đóng góp chính** — bộ lập lịch phân bổ CPU theo lợi nhuận thực tế trên mỗi đơn vị CPU đã tiêu: `w_k = (earned_k / work_k) / V_k^off`, trong đó `earned_k` là utility đã cam kết của lớp k, `work_k` là CPU đã tiêu cho lớp đó, và `V_k^off` là utility được chào ban đầu. Quy tắc này không có ngưỡng phải tinh chỉnh; nó tự co lại khi lớp tương ứng không đổi CPU thành utility cam kết (mẫu rơi tại node, batch hết hạn, egress bị uplink chặn, truy vấn trễ hạn). Trước khi lớp kiếm được utility, mật độ lý thuyết `U_k/c_k` được dùng làm prior để tránh đói khởi động. Thứ hai — **đóng góp bổ trợ** — bộ lập lịch sử dụng ngữ nghĩa của luồng truyền dữ liệu: dữ liệu lịch sử (HISTORY) được giữ đầy đủ và truyền đúng thứ tự; với luồng trạng thái mới nhất (LATEST), các cập nhật chưa gửi có thể được thay thế bằng bản mới hơn nếu ứng dụng chỉ cần trạng thái hiện tại. Số bản bị thay thế được thống kê riêng là COALESCED, không tính là dữ liệu mất. Hai cơ chế được đánh giá riêng và khi kết hợp, so sánh với chính sách đối chứng `fair_queue` trong mô phỏng đã hiệu chuẩn bằng tham số đo từ phần cứng thật. Phép tách phần (Gate 11) cho thấy cơ chế thứ hai đóng vai trò ablation cần thiết để định nghĩa đường bao của cơ chế thứ nhất.

Kết quả đạt được đến thời điểm báo cáo: trên 36 cấu hình nhiễu tham số (8 nút logic), cơ chế phân bổ theo lợi nhuận thực tế đạt +20,20 điểm phần trăm khi kết hợp ngữ nghĩa (CI [+18,00, +22,40], thắng 36/36), trong khi cơ chế ngữ nghĩa đứng riêng cải thiện +9,64 điểm phần trăm (CI 95% [+6,87, +12,41], thắng 36/36); phần đóng góp riêng của phân bổ so với ngữ nghĩa là +10,56 điểm phần trăm (CI [+8,08, +13,05], 33/36). Trên tập holdout độc lập 32 cấu hình, phân tích tách phần cho thấy riêng phân bổ +16,94 pp (8 nút) và +7,58 pp (quy mô 1000/1600), riêng ngữ nghĩa +7,21 pp và +5,25 pp, còn kết hợp +19,59 pp và +7,93 pp. Hai cơ chế chồng lấn, không cộng tuyến: phần tương tác là −4,56 pp và −4,90 pp.

Đề tài không tuyên bố "phân bổ thắng trong mọi tình huống". Kết quả trên 11 trace MQTT thu thập từ ba board thật cho thấy ngữ nghĩa dương ở 11/11 trace, trong khi phân bổ theo lợi nhuận chỉ dương ở 8/11; ba trace thua đều là chế độ uplink chậm và tải nặng. Vì vậy đóng góp được trình bày như một **đường bao vận hành**: quy tắc đúng khi CPU là nút thắt và mẫu rơi tại node vẫn còn cứu được, sai khi uplink là nút thắt. Không được cộng +7,2 + 16,9; không được gọi là dominance strict từng instance; không được suy ra kết quả trên phần cứng nhiều hơn ba board.

Nguyên mẫu hiện gồm ba nút vật lý khác loại (ESP32-S3, ESP32D/CH340, ESP32-CAM/CP2102), gateway Go với sổ cái SQLite bền vững, backend `cloud3-server` trên homeserver và TimescaleDB. Gateway đã được nâng cấp để chạy **cùng một hàm quy tắc phân bổ** với mô phỏng, chỉ khác nguồn số: mô phỏng dùng trạng thái mô phỏng, gateway dùng counter offered/earned/work đo tại chỗ, có thêm tải truy vấn tổng hợp có thời hạn. Luồng dữ liệu T/E là phần cứng thật; Q là tải tổng hợp tại gateway và được khai báo rõ như vậy. Semantic không kiểm được trên đường phần cứng hiện tại vì firmware phát chuỗi HISTORY; coalesce trên HISTORY là mất dữ liệu, không phải thay thế LATEST.

1. Bối cảnh

1.1 Bài toán thực tế

Gateway là điểm trung chuyển giữa các nút cảm biến và đám mây. Thiết bị tham chiếu của đề tài là Jetson Nano bốn lõi, sử dụng thẻ SD và có năng lực xử lý cố định. Phép đo phần cứng được thực hiện trên gateway Go chạy tại máy chủ đo, với cùng quy trình SQLite và backend TimescaleDB; ba nút ESP32 vật lý đóng vai trò nguồn dữ liệu thật.

- **Tiếp nhận dữ liệu cảm biến (T):** nhận thông điệp từ nút cảm biến, kiểm tra, khử trùng lặp, chuyển đổi và ghi vào cơ sở dữ liệu tại gateway. Xử lý theo lô có thể chia sẻ một phần chi phí cố định giữa nhiều bản ghi.
- **Truyền dữ liệu (E):** đọc dữ liệu đã lưu, đóng gói, truyền qua đường truyền lên và xử lý xác nhận. Dữ liệu lịch sử (HISTORY) cần được giữ đầy đủ, đúng thứ tự; dữ liệu trạng thái mới nhất (LATEST) có thể thay thế các bản chưa gửi nếu ứng dụng chỉ yêu cầu trạng thái hiện hành. Xác nhận truyền chỉ được xem là xác nhận lưu bền khi backend thực sự đã ghi nhận dữ liệu.
- **Truy vấn (Q):** đọc, lọc hoặc tổng hợp dữ liệu tại gateway theo yêu cầu. Chi phí phụ thuộc phạm vi truy vấn; đề tài tập trung vào một số dạng truy vấn đại diện. Trên đường phần cứng, Q được tạo tổng hợp tại gateway với thời hạn đã đăng ký.
- **Lệnh điều khiển (C):** lệnh từ đám mây tới nút cảm biến, có thời hạn sử dụng và ngân sách CPU được bảo vệ riêng.
- **Điều phối (X):** CPU và thông điệp cần thiết cho bộ lập lịch, được tính là chi phí của hệ thống.

Dữ liệu cảm biến sau khi được ghi bền tại gateway trở thành dữ liệu chờ truyền; truy vấn cũng sử dụng kho dữ liệu này. Vì vậy, công việc tồn đọng ở một khâu có thể ảnh hưởng đến các khâu khác. Đánh giá cần xem xét đồng thời công việc hoàn tất, độ trễ, dữ liệu tồn đọng và mức sử dụng các tài nguyên liên quan, thay vì chỉ tối đa hóa số mẫu xử lý mỗi giây.

1.2 Khi nào cần điều phối CPU?

Khi gateway còn năng lực CPU dư, các công việc thường được xử lý ngay khi đến và khác biệt giữa các chính sách lập lịch có thể nhỏ. Bài toán điều phối trở nên đáng kể khi nhiều lớp công việc đồng thời cần CPU vượt quá năng lực hiện có. Tình trạng tranh chấp có thể xuất hiện trong các tình huống như:

- **Tải tăng đột biến:** nhiều nút cảm biến đồng thời gửi dữ liệu trong khi gateway xử lý truy vấn và còn dữ liệu chờ truyền. Các lớp T, E và Q cùng cần CPU.
- **Đường truyền lên bị gián đoạn rồi phục hồi:** dữ liệu chờ truyền tích lũy tại gateway trong thời gian mất kết nối. Khi kết nối phục hồi, gateway vừa xử lý tồn đọng, vừa tiếp nhận dữ liệu mới và xử lý truy vấn. Nếu đường truyền là giới hạn chính, cấp thêm CPU cho E không tự làm tăng tốc độ mạng.
- **Tổng tải rất cao với ít mẫu mỗi nút:** lớp T có thể vắng mặt hoặc không đáng kể; khi đó quy tắc phân bổ theo lợi nhuận tiến về chính sách đối chứng, không tạo thêm lợi ích đo được.

Những tình huống trên không đồng nghĩa vấn đề chắc chắn nằm ở CPU: cần ghi nhận mức sử dụng CPU cùng lượng công việc tồn đọng, năng lực ghi và trạng thái đường truyền lên để xác định tài nguyên nào đang giới hạn. Chính vì vậy đề tài dùng khung **đường bao vận hành** thay cho tuyên bố thắng toàn cục.

1.3 Vì sao chỉ tăng kích thước lô là chưa đủ?

Gom nhiều mẫu vào một lô có thể giảm một số chi phí cố định gắn với mỗi lần xử lý, tùy theo quy trình thực tế; tuy nhiên, các thao tác cần thực hiện cho từng mẫu vẫn còn. Lô quá lớn cũng làm mẫu cũ phải chờ lâu hơn và có thể tạo ra khối lượng xử lý lớn khi dữ liệu được truyền trở lại. Xử lý theo lô không thay thế việc phân bổ CPU giữa các lớp, cũng không loại bỏ giới hạn của bộ ghi, đường truyền hoặc bộ đệm.

1.4 Bảo vệ lệnh điều khiển và kết quả đã đạt được

Lệnh điều khiển (C) được dành ngân sách CPU riêng. Trong cấu hình cơ sở, phần ngân sách này không được tính vào ngân sách phân bổ cho T, E và Q. Một biến thể cấp tạm thời phần ngân sách C chưa sử dụng đã được thử nghiệm và **bị bác bỏ** bởi các cổng đăng ký: cơ chế lease và sàn hạn không cải thiện được chỉ số mục tiêu trong miền có tranh chấp CPU. Kết quả tiêu cực này được giữ lại trong phần limitations và không được gỡ bỏ khỏi hồ sơ. Việc thu hồi không thể đảo ngược CPU đã tiêu thụ và không tạo bảo đảm thời gian thực cứng.

2. Mục tiêu

2.1 Mục tiêu tổng quát

Thiết kế, hiện thực và đánh giá bộ lập lịch CPU theo chu kỳ cho gateway IoT có năng lực cố định. Đề tài tập trung vào hai mục tiêu:

- Phân bổ CPU giữa T, E và Q theo **lợi nhuận phục vụ thực tế trên mỗi core·s**, với prior là mật độ utility lý thuyết và sàn chống đói `WMin`; đồng thời xử lý dữ liệu truyền theo ngữ nghĩa, giữ nguyên dữ liệu HISTORY và chỉ gộp các cập nhật LATEST khi hợp đồng ứng dụng cho phép.
- Tích hợp và đánh giá nguyên mẫu ba nút ESP32 vật lý – gateway Go – backend TimescaleDB, trong đó dữ liệu chỉ được tính là hoàn tất khi backend xác nhận đã ghi nhận. Lệnh C được dành ngân sách riêng. Việc cấp tạm thời ngân sách C là một biến thể đã thử và bị bác bỏ, không phải đóng góp.

2.2 Mục tiêu cụ thể đã hoàn thành

1. Xây dựng mô phỏng có hiệu chuẩn từ số đo thật (c_T, c_E, trace MQTT, backend), với 42 chính sách được định nghĩa trong cùng một bộ đối chứng.
2. Đăng ký và chạy 15 cổng thử nghiệm theo nguyên tắc "đăng ký trước – đo sau", không chỉnh tham số sau khi thấy holdout.
3. Chứng minh riêng cơ chế ngữ nghĩa và cơ chế phân bổ trên lưới 36 cấu hình và trên tập holdout mới, kèm CI thật và kiểm tra bền vững bằng bootstrap theo cụm.
4. Tách phần đóng góp của hai cơ chế bằng phép thử ablation có policy riêng `quota_yield` (không coalesce) và sửa lỗi đặt tên làm trộn nhầm vào baseline.
5. Dựng HIL trên ba board thật: xác nhận đường dẫn dữ liệu 24/24 lượt và đo cơ chế phân bổ trên CPU thật với ba lớp (T/E thật, Q tổng hợp có deadline).
6. Mô tả đường bao vận hành của đóng góp phân bổ, đồng thời ghi nhận trung thực các trường hợp thua.

2.3 Tổng quan các nghiên cứu liên quan

**Quản lý tài nguyên trong điện toán biên.** Các khảo sát về quản lý tài nguyên biên tổng hợp phương pháp phân bổ tác vụ, CPU, băng thông và năng lượng giữa thiết bị, gateway và máy chủ [1], [2]. Các nghiên cứu như INVAR, công bằng tỷ lệ, EdgeCore và Tango cung cấp cơ sở tham khảo cho việc thiết kế bộ điều phối tài nguyên [3]–[6]. Đề tài tập trung vào một gateway có năng lực cố định, nơi tiếp nhận dữ liệu cảm biến, truyền dữ liệu và xử lý truy vấn cùng sử dụng CPU.

**Lập lịch và kiểm soát tải.** Các công trình về lập lịch có thời hạn, kiểm soát tiếp nhận truy vấn và chia sẻ hàng đợi công bằng giải quyết những khía cạnh liên quan như thời hạn, khả năng tiếp nhận và chia sẻ tài nguyên [7]–[9]. Các nghiên cứu này định hướng lựa chọn chính sách đối chứng và chỉ số đánh giá. Trong đánh giá của đề tài, các baseline mạnh (`edf`, `backpressure`, BatchIT) thua trung bình 1,12 pp trên lưới 36 cấu hình, nên không được dùng làm đối chứng duy nhất.

**Xử lý theo lô và luồng dữ liệu.** BatchIT nghiên cứu xử lý theo lô thích ứng cho tải IoT ở biên; Beaver xem xét bố trí xử lý luồng trên nhiều nút [10], [11]. Trong đề tài, xử lý theo lô là phương pháp nền. Trọng tâm là đánh giá liệu ngữ nghĩa của luồng dữ liệu truyền đi có thể giảm khối lượng truyền mà vẫn đáp ứng yêu cầu ứng dụng hay không. Khác với MQTT retained message — vẫn truyền mỗi cập nhật đến đích — cơ chế trong đề tài bỏ bản cũ chưa gửi trước khi truyền và đếm riêng là COALESCED; đối chiếu với `fair_queue` được dùng làm chứng cho sự khác biệt này.

**Điều tiết tải và quản lý hàng đợi.** Các nghiên cứu về MQTT biên–đám mây, kiểm soát quá tải và quản lý hàng đợi đề xuất phương pháp hạn chế tải mới đến hoặc điều tiết hàng đợi ở gateway và mạng [12]–[21]. Trong đánh giá của đề tài, dữ liệu chờ tại nút cảm biến, kho dữ liệu gateway, đường truyền lên và hàng đợi xác nhận được theo dõi riêng để phân biệt giới hạn CPU với giới hạn lưu trữ hoặc mạng.

**Độ mới dữ liệu và ngữ nghĩa trạng thái.** Age of Information (AoI) đo độ tuổi của thông tin mới nhất đã tới đích [26] và được nghiên cứu trong các hệ thống điện toán biên [22]–[25]. AoI phù hợp với ứng dụng cần trạng thái mới kịp thời, nhưng không thay thế yêu cầu bảo toàn dữ liệu lịch sử. Do đó, chỉ luồng được khai báo LATEST mới được phép gộp cập nhật; HISTORY vẫn phải được giữ đầy đủ và đúng thứ tự.

**Định vị đề tài.** Đề tài khảo sát sự kết hợp giữa phân bổ CPU theo lợi nhuận thực tế và xử lý dữ liệu truyền đi theo ngữ nghĩa HISTORY/LATEST trên một gateway có năng lực hữu hạn. Điểm khác biệt nằm ở chỗ quy tắc phân bổ không dùng khoảng thiếu hụt danh nghĩa mà dùng tỷ lệ giữa utility đã cam kết và CPU đã tiêu — tức là phần backlog thực sự còn cứu được bằng CPU. Đánh giá dựa trên xác nhận ghi nhận từ backend, đồng thời đo riêng tác động của điều chỉnh trọng số, thay thế cập nhật LATEST và sự kết hợp của hai cơ chế. Kết luận được giới hạn theo đường bao vận hành đo được, không khái quát hóa vô điều kiện.

**Trạng thái kiểm chứng tài liệu.** Trong 26 mục tài liệu tham khảo hiện có, ba mục đã đối chiếu DOI qua Crossref (Luo et al. 2021; Xu et al. 2024; Wang et al. 2024); chín mục còn lại chưa được kiểm chứng và chỉ được giữ ở mức tham khảo sơ bộ, chưa trích dẫn như bằng chứng trong báo cáo này. Mục 15.3 của `ARCHITECTURE-PAPER.md` là danh sách chưa xác thực và không được trích dẫn.

Tài liệu tham khảo

[1] Q. Luo, S. Hu, C. Li, G. Li, and W. Shi, "Resource scheduling in edge computing: A survey," IEEE Communications Surveys & Tutorials, vol. 23, no. 4, pp. 2131–2165, 2021. DOI: 10.1109/COMST.2021.3106401. (DOI đã kiểm chứng)
[2] X. Zhang and S. Debroy, "Resource management in mobile edge computing: A comprehensive survey," ACM Computing Surveys, vol. 55, no. 13s, art. 291, 2023. DOI: 10.1145/3589639.
[3] B. Wang, D. E. Irwin, P. J. Shenoy, and D. Towsley, "INVAR: Inversion aware resource provisioning and workload scheduling for edge computing," in Proc. IEEE INFOCOM 2024, 2024, pp. 1511–1520. DOI: 10.1109/INFOCOM52122.2024.10621417.
[4] T. T. Vu, N. H. Chu, K. T. Phan, D. T. Hoang, D. N. Nguyen, and E. Dutkiewicz, "Energy-based proportional fairness in cooperative edge computing," IEEE Transactions on Mobile Computing, vol. 23, no. 12, pp. 12229–12246, 2024. DOI: 10.1109/TMC.2024.3406721.
[5] A. Haroon, L. Jin, R. Stoleru, M. Maurice, and R. Blalock, "EdgeCore: Resource dependency-aware multi-tenant orchestration for mobile edge clouds," in Proc. IEEE/ACM Symposium on Edge Computing (SEC), 2024. DOI: 10.1109/SEC62691.2024.00009.
[6] S. Shen, Y. Feng, M. Xu, Y. Ren, X. Wang, V. C. M. Leung, and W. Wang, "Tango: Harmonious optimization for mixed services in Kubernetes-based edge clouds," IEEE Transactions on Services Computing, vol. 17, no. 6, pp. 4354–4367, 2024. DOI: 10.1109/TSC.2024.3479926.
[7] Y. Sun, C. Zhang, and T. Huang, "Joint task dispatching and bandwidth allocation with hard deadlines in distributed serverless edge computing systems," Journal of Grid Computing, vol. 22, no. 2, art. 51, 2024. DOI: 10.1007/s10723-024-09770-6.
[8] H. Xu and J. A. Colmenares, "Bouncer: Admission control with response time objectives for low-latency online data systems," in Proc. ACM SIGMOD International Conference on Management of Data Companion, 2024, pp. 400–413. DOI: 10.1145/3626246.3653384. (DOI đã kiểm chứng)
[9] D. Shan, G. Peng, S. Ren, J. Ma, S. Long, and Y. Tang, "Adaptive approximate fair queueing for shared-memory programmable switches," IEEE Transactions on Network Science and Engineering, vol. 11, no. 4, pp. 3563–3576, 2024. DOI: 10.1109/TNSE.2024.3377814.
[10] G. Wang, R. Hildebrant, A. Chio, S. Mehrotra, and N. Venkatasubramanian, "BatchIT: Intelligent and efficient batching for IoT workloads at the edge," in Proc. IEEE/IFIP Network Operations and Management Symposium (NOMS), 2024, pp. 1–7. DOI: 10.1109/NOMS59830.2024.10575298. (DOI đã kiểm chứng)
[11] P. Kang, S. U. Khan, X. Zhou, and P. Lama, "High-throughput real-time edge stream processing with topology-aware resource matching," in Proc. IEEE International Symposium on Cluster, Cloud and Internet Computing (CCGrid), 2024, pp. 385–394. DOI: 10.1109/CCGrid59990.2024.00051.
[12] Y.-H. Tseng, C. Wang, Y.-T. Wei, and Y.-T. Chiang, "Cloud-edge MQTT messaging for latency mitigation and broker memory footprint reduction," PeerJ Computer Science, vol. 11, art. e2741, 2025. DOI: 10.7717/peerj-cs.2741.
[13] W. Zhang, S. B. Damsgaard, S. Kosta, and P. E. Mogensen, "Measurements and analysis of MQTT response times in cloud and edge with 5G and Wi-Fi 6," in Proc. 20th International Conference on Wireless and Mobile Computing, Networking and Communications (WiMob), 2024, pp. 632–637. DOI: 10.1109/WiMob61911.2024.10770400.
[14] J. Park, J. Park, Y. Jung, H. Lim, H. Yeo, and D. Han, "TopFull: An adaptive top-down overload control for SLO-oriented microservices," in Proc. ACM SIGCOMM 2024 Conference, 2024, pp. 876–890. DOI: 10.1145/3651890.3672253.
[15] J. Xing, A. Giannoukos, P. Loh, S. Wang, J. Qiu, H. M. Demoulin, K. Kallas, and B. C. Lee, "Rajomon: Decentralized and coordinated overload control for latency-sensitive microservices," in Proc. 22nd USENIX Symposium on Networked Systems Design and Implementation (NSDI), 2025, pp. 21–36.
[16] D. Cotroneo, R. Natella, and S. Rosiello, "DRACO: Distributed resource-aware admission control for large-scale, multi-tier systems," Journal of Parallel and Distributed Computing, vol. 192, art. 104935, 2024. DOI: 10.1016/j.jpdc.2024.104935.
[17] A. Domański, J. Domańska, T. Czachórski, J. Klamka, J. Szyguła, and D. Marek, "The IoT gateway with active queue management," International Journal of Applied Mathematics and Computer Science, vol. 31, no. 1, pp. 165–178, 2021. DOI: 10.34768/amcs-2021-0012.
[18] H. Kuchuk, O. Mozhaiev, S. Tiulieniev, M. Mozhaiev, N. Kuchuk, L. Tymoshchyk, A. Lubentsov, Y. Gnusov, S. Klivets, and A. Kuleshov, "Devising a method for stabilizing control over a load on a cluster gateway in the Internet of Things edge layer," Eastern-European Journal of Enterprise Technologies, vol. 2, no. 9 (134), pp. 24–32, 2025. DOI: 10.15587/1729-4061.2025.326040.
[19] L. P. Verma, G. Kumar, O. I. Khalaf, W.-K. Wong, A. A. Hamad, and S. S. Rawat, "Adaptive congestion control in IoT networks: Leveraging one-way delay for enhanced performance," Heliyon, vol. 10, no. 22, art. e40266, 2024. DOI: 10.1016/j.heliyon.2024.e40266.
[20] V. Kovtun, "Decentralized queue control with delay shifting in edge-IoT using reinforcement learning," Scientific Reports, vol. 15, art. 30845, 2025. DOI: 10.1038/s41598-025-13983-4.
[21] L. Han, T. Zeng, J. Zhao, X. Bao, G. Liu, and Y. Liu, "Queue stability-constrained deep reinforcement learning algorithms for adaptive transmission control in multi-access edge computing systems," Algorithms, vol. 18, no. 8, art. 498, 2025. DOI: 10.3390/a18080498.
[22] J. Zhu and J. Gong, "Optimizing peak age of information in MEC systems: Computing preemption and non-preemption," IEEE/ACM Transactions on Networking, 2024. DOI: 10.1109/TNET.2024.3384706.
[23] T. E. Fahim, S. I. Rabia, A. H. Abd El-Malek, and W. K. Zahra, "Enhancing information freshness in multi-class mobile edge computing systems using a hybrid discipline," Computing, vol. 106, no. 6, pp. 1873–1911, 2024. DOI: 10.1007/s00607-024-01278-x.
[24] J. Li, S. Guo, W. Liang, J. Wu, Q. Chen, Z. Xu, W. Xu, and J. Wang, "AoI-aware, digital twin-empowered IoT query services in mobile edge computing," IEEE/ACM Transactions on Networking, vol. 32, no. 4, pp. 3636–3650, 2024. DOI: 10.1109/TNET.2024.3395709.
[25] J. Zhu, J. Gong, and X. Chen, "Minimizing age-of-information with joint transmission and computing scheduling in mobile-edge computing," IEEE Internet of Things Journal, vol. 11, no. 6, pp. 9444–9457, 2024. DOI: 10.1109/JIOT.2023.3323291.
[26] R. D. Yates, Y. Sun, D. R. Brown III, S. K. Kaul, E. Modiano, and S. Ulukus, "Age of information: An introduction and survey," IEEE Journal on Selected Areas in Communications, vol. 39, no. 5, pp. 1183–1210, 2021. DOI: 10.1109/JSAC.2021.3065072.

3. Phạm vi và định nghĩa hệ thống

3.1 Các lớp công việc và chi phí điều phối

Hệ thống gồm ba lớp được tối ưu (T, E, Q), một lớp được bảo vệ (C) và chi phí điều phối (X). Ở mỗi chu kỳ, bộ lập lịch ước lượng nhu cầu CPU, lượng công việc đang chờ và utility đã cam kết của từng lớp, sau đó phân bổ ngân sách theo trọng số lợi nhuận thực tế. Nếu năng lực không đủ để đáp ứng mọi thời hạn, các trường hợp trễ hạn được ghi nhận; đề tài không giả định mọi thời hạn đều được bảo đảm.

- **T — tiếp nhận dữ liệu cảm biến:** nhận, kiểm tra và ghi dữ liệu vào kho bền vững tại gateway; các bản ghi có thể được gom theo lô trong phần ngân sách của lớp.
- **E — truyền dữ liệu:** gửi dữ liệu đã lưu lên đám mây. Dữ liệu HISTORY được giữ đầy đủ và gửi đúng thứ tự; dữ liệu LATEST chỉ cần duy trì giá trị mới nhất theo khóa trạng thái, nên các bản chưa gửi có thể được thay thế khi ngữ nghĩa ứng dụng cho phép.
- **Q — truy vấn:** đọc, lọc hoặc tổng hợp dữ liệu tại gateway. Chi phí được ước lượng từ dạng truy vấn; truy vấn được thực hiện khi ngân sách cho phép hoặc được hoãn theo chính sách đã định.
- **C — lệnh điều khiển:** nhận ngân sách CPU riêng. Cấu hình cơ sở không cho T/E/Q sử dụng phần ngân sách C chưa dùng; biến thể cho mượn đã được thử và bác bỏ.
- **X — điều phối:** CPU dùng cho bộ lập lịch và thông điệp điều khiển. Chi phí này được tính riêng, không cộng lặp vào chi phí của T/E/Q.

3.2 Mô hình lập lịch hai bước

Bộ lập lịch hoạt động theo chu kỳ cố định `T_epoch`. Mỗi chu kỳ gồm hai bước liên tiếp.

**Bước 1 — phân bổ CPU giữa các lớp:** cập nhật lượng công việc đang chờ và ước lượng công CPU cần cho từng lớp, ký hiệu `W_k` (lõi·giây). Sau khi trừ ngân sách C và chi phí điều phối X, ngân sách cơ sở là `P_opt = C_cpu − R_cmd − c_ctl`. Nhu cầu được đổi thành số lõi cần thiết `d_k = W_k/T_epoch`. Nếu tổng nhu cầu vượt ngân sách, dùng phân bổ max-min có trọng số `f_k = min(d_k, w_k·θ)` với `θ` chọn sao cho `Σf_k = P`. Trọng số `w_k` là quy tắc lợi nhuận thực tế ở Mục 4.2. Nghiệm được tìm bằng thuật toán rót nước: lớp nào đạt mức cần `d_k` thì giữ nguyên phần đó, phần còn lại chia cho các lớp khác. Đây là quy tắc phân bổ, không phải tối ưu một hàm mục tiêu toàn cục.

**Bước 2 — chọn công việc trong phần ngân sách được cấp:** trong giới hạn `f_k·T_epoch`, chọn lô dữ liệu cảm biến, truy vấn và phần dữ liệu cần truyền. Phần ngân sách giữa các lớp không được chuyển ngầm. Với E, có thể gửi theo thứ tự, hoãn gửi hoặc thay thế các bản LATEST cũ bằng bản mới. Cuối chu kỳ, ghi nhận công đã xử lý, lượng tồn đọng, kết quả hoàn tất, `COALESCED` và sai số ước lượng để cập nhật chu kỳ tiếp theo.

Việc tách quyết định phân bổ CPU khỏi quyết định chọn công việc cho phép đánh giá độc lập hai nguồn cải thiện: phân bổ tài nguyên và ngữ nghĩa dữ liệu.

3.3 Phần ngân sách CPU chưa sử dụng

Phần ngân sách đã phân bổ cho một lớp nhưng chưa dùng không tự động chuyển sang lớp khác. Quyết định này giữ nhất quán ranh giới phân bổ trong phép so sánh. Việc cho mượn riêng phần ngân sách C chưa sử dụng là biến thể đã bị bác bỏ bởi các cổng đăng ký; không được dùng để giải thích kết quả chính.

3.4 Trạng thái dữ liệu và điểm hoàn tất

Dữ liệu cảm biến đi qua các trạng thái: bộ đệm tại nút cảm biến → kho bền vững tại gateway → hàng đợi truyền lên → chờ xác nhận. Với chỉ số tính theo toàn bộ đường đi, T và E chỉ hoàn tất khi đám mây xác nhận đã ghi nhận dữ liệu; Q hoàn tất khi trả lời đúng hạn; C hoàn tất khi nút cảm biến xác nhận trong thời hạn. Các trạng thái bị trì hoãn, từ chối, hết hạn và mất được thống kê riêng. Với LATEST, bản chưa gửi bị thay thế được ghi nhận là `COALESCED`, không gộp vào `LOST`.

Chỉ số tổng hợp `X̃` được tính trên **cohort** là các job đến trong khoảng `[0, H)`; job đến trong giai đoạn drain có thể hoàn tất nhưng không nằm trong mẫu số. Đây là sửa đổi quan trọng đã được kiểm toán (§9.25 của `ARCHITECTURE-PAPER.md`) để tránh đếm sai công việc ngoài chân trời đánh giá.

4. Phương pháp và mô hình toán

4.1 Mô hình chi phí xử lý theo lô và giới hạn năng lực

Chi phí CPU xử lý một lô gồm thành phần cố định và thành phần tỷ lệ với số mẫu: `c(β) = c_f + β·c_m`, trong đó `β` là số mẫu trong lô, `c_f` là chi phí cố định mỗi lô và `c_m` là chi phí biên mỗi mẫu. Nếu lớp T được cấp `f_T` lõi, năng lực theo CPU là `X_cpu(β) = f_T/(c_f/β + c_m)` mẫu/giây. Khi lô tăng, chi phí cố định trên mỗi mẫu giảm, nhưng năng lực cuối bị giới hạn bởi `c_m`.

Số đo trên quy trình Go/SQLite tại gateway: `c_f = 158,25 µs/lô`, `c_m = 10,81 µs/mẫu` (R² = 0,9997). Trên ESP32-S3: sinh mẫu `1,2882 µs/mẫu`, đóng gói JSON `32,55 µs/mẫu` ở lô 100, độ trễ MQTT p50 `2,097 ms`, p95 `2,720 ms`. Các số này là tham số hiệu chuẩn, không phải kết quả đánh giá chính sách.

Năng lực bộ ghi: `X_writer = (T_epoch − s_f)/(T_epoch·s_m)`. Thông lượng đầu-cuối `X_cap(β) = min(X_cpu(β), X_writer, R_up/b_sample)`. Khi bộ ghi hoặc đường truyền là nút thắt, giảm chi phí CPU không nhất thiết tăng thông lượng; đề tài vì thế đo riêng trạng thái từng tài nguyên.

Tham số chi phí mở rộng dùng trong mô phỏng và gateway HIL:

| Tham số | Giá trị | Nguồn |
|---|---|---|
| `c_f` (T, mỗi lô) | 158,25 µs | đo Go/SQLite thật |
| `c_m` (T, mỗi mẫu) | 10,81 µs | đo Go/SQLite thật |
| `c_EF` (E, cố định) | 200 µs | calibration đăng ký |
| `c_EM` (E, mỗi byte) | 40 ns | calibration đăng ký |
| `c_Q` (mỗi truy vấn) | 791,25 µs | calibration đăng ký |
| `U_T` / `U_E` / `U_Q` | 1,0 / 0,02 / 400 | trọng số utility mặc định |
| `WMin` | 0,02 | sàn chống đói đã khoá |
| `H` (horizon) | 40 epoch | cohort tính `X̃` |
| `B_node` | 4.000 mẫu | sức chứa bộ đệm nút |
| `T_epoch` | 1 s (mô phỏng), 500 ms (HIL) | cấu hình đã đăng ký |

4.2 Phân bổ CPU theo lợi nhuận thực tế

Quy tắc được dùng trong kết quả chính là realised-yield, định nghĩa cho mỗi lớp `k ∈ {T, E, Q}`:

`earned_k = Σ utility của các job đã cam kết trong lớp k`,
`work_k = Σ core·s đã tiêu cho lớp k`,
`V_k^off = utility offered luỹ kế của lớp k`,
`y_k = earned_k / work_k` (nếu `work_k > 0` và đã kiếm được utility),
`w_k = y_k / V_k^off`, chuẩn hóa sao cho `Σw_k = 1`.

Trước khi lớp kiếm được utility, dùng prior `U_k/c_k`; lớp có `earned_k/V_k^off ≥ 1` được coi là đã đóng gap và không nhận thêm CPU; `WMin` là sàn chống đói. Công thức được tách thành hàm thuần `WeightsFromYield(YieldInput)` dùng chung cho mô phỏng và gateway, để bảo đảm một quy tắc – hai nguồn số.

Ý nghĩa: một lớp tiêu CPU mà không đổi được thành utility cam kết (mẫu rơi tại node, batch hết hạn, egress bị uplink chặn, query trễ hạn) có `y_k` thấp và bị giảm phần CPU; lớp vẫn đổi core·s thành utility thì giữ CPU. Chia cho `V_k^off` đổi utility thô thành phần đóng góp vào `X̃`, làm quy tắc tự thích ứng quy mô: ở 8 nút một core·s telemetry là phần lớn `V_T^off`, ở 1500 nút nó là phần nhỏ và egress được ưu tiên hơn.

Các biến thể trung gian được thử và giữ như hồ sơ thất bại: gap weight `1 − s_k` thuần; `DropAwareGaps` nhân thêm tỷ lệ mẫu còn cứu được `1 − NodeDropped/OfferedSamples`; `HybridWeights`, `EGapWeights`, `RegimeSelect`, `AdaptiveGap` và `GapFloor`. Tất cả thua quy tắc realised-yield hoặc thua semantic-only ở một số miền; kết quả tiêu cực được giữ nguyên. Cơ chế lease và sàn hạn bị bác bỏ sớm hơn.

4.3 Xử lý dữ liệu truyền đi theo ngữ nghĩa

Mỗi luồng dữ liệu truyền đi được khai báo HISTORY hoặc LATEST. Với HISTORY, bản ghi được giữ đầy đủ và gửi đúng thứ tự; khi thiếu ngân sách hoặc đường truyền, dữ liệu được giữ lại. Với LATEST, chỉ trạng thái mới nhất theo khóa ứng dụng cần duy trì; các bản cập nhật cũ chưa gửi có thể được thay bằng bản mới nhất. Số bản bị thay được thống kê là `COALESCED`, không phải `LOST` và không được tính là bản cần truyền trong offered utility.

Trên mô phỏng, tỷ lệ luồng LATEST được khai báo trong tải (`ELatestFrac = 0,5` ở bộ chính), và việc thay thế được mô hình hóa ở mức luồng E. Mô hình chưa duy trì định danh khóa trạng thái riêng cho từng luồng ứng dụng; đây là giản lược đã được ghi nhận. Trên phần cứng hiện tại firmware phát HISTORY, nên nhánh coalesce của gateway chỉ đo được sự mất dữ liệu; đề tài không dùng nó làm bằng chứng cho đóng góp ngữ nghĩa. Muốn đo ngữ nghĩa trên HIL cần firmware phát thêm luồng LATEST có version; việc này nằm ngoài phạm vi đã hoàn thành.

4.4 Quy trình xử lý mỗi chu kỳ

Đầu chu kỳ: cập nhật nhu cầu, tồn đọng, utility offered/earned/work; trừ ngân sách C và X; tính trọng số `WeightsFromYield`; phân bổ max-min có trọng số. Giữa chu kỳ: mỗi lớp chọn công việc trong phần ngân sách được cấp; dữ liệu E xử lý theo HISTORY/LATEST. Cuối chu kỳ: ghi nhận hoàn tất, tồn đọng, `COALESCED`, vi phạm ràng buộc và sai số dự báo. Trên HIL, `xtilde_gw = (s_T + s_E + s_Q)/3` với `s_k = earned_k/offered_k` được chốt từ **một snapshot duy nhất** của các counter và bộ đếm truy vấn, bảo đảm cùng một thời điểm đo.

5. Đóng góp nghiên cứu

5.1 Đóng góp 1 (chính) — phân bổ CPU theo lợi nhuận thực tế và đường bao vận hành

Thay trọng số khoảng thiếu hụt danh nghĩa bằng lợi nhuận đã cam kết trên mỗi core·s. Bằng chứng: riêng phân bổ +16,94 pp (8 nút) và +7,58 pp (1000/1600) trên holdout 32 cấu hình; thắng `fair_queue` 16/16 trên Gate 10; kết hợp với ngữ nghĩa đạt +20,20 pp trên lưới 36. Trên HIL, ở mức CPU khan (`ccpu = 0,008`) nhánh phân bổ commit nhiều hơn đối chứng chia đều khoảng 55%, đúng với dự đoán rằng trọng số chỉ ràng buộc khi CPU là nút thắt. Phần này là nội dung trọng tâm của đề tài; các kết quả âm được giữ nguyên cùng với nó.

5.2 Đóng góp 2 (bổ trợ) — xử lý dữ liệu truyền đi theo ngữ nghĩa

Phân biệt luồng HISTORY giữ đầy đủ với luồng LATEST chỉ cần trạng thái mới nhất; bản bị thay được thống kê riêng. Bằng chứng: +7,22/+8,02/+8,61/+7,50 pp trên bốn tải đăng ký; +9,64 pp trung bình trên 36 cấu hình (CI [+6,87, +12,41], 36/36); bốn CI 95% dương trên 20 workload instance jitter; dương 11/11 trên trace thật; không đảo dấu khi quét `H ∈ {20,40,80}` và ba tỉ lệ `U`. `TestFairCoalesceGate` khoá win này trong mã. Cơ chế này được giữ như phép ablation bắt buộc để tách phần đóng góp của cơ chế chính (Gate 11), không được cộng tuyến với cơ chế chính.

Đường bao vận hành (khung claim được chốt):

| Chế độ | Dấu hiệu đo tại chỗ | Kết quả đo |
|---|---|---|
| CPU-bound, mẫu rơi còn cứu được | tăng cấp phát làm `X̃` tăng | +16,94 pp (8 nút); HIL `ccpu=0,008` ~+55% batch |
| Uplink-bound | `s_T` thấp và `s_E` không tăng dù được cấp CPU | −1,9 / −1,9 / −0,6 pp trên ba trace thật |
| T vắng / tổng tải rất cao | không có job T hoặc `s_T ≈ 1` | n≥2400 với `rm=1`: hoà, không claim thắng |

Đề tài **không** tuyên bố đường bao này tiên đoán được từ bộ counter đơn giản: phép phân loại thử nghiệm với `s_E(fair_queue)<0,5 và node_dropped>0` chỉ khớp 3/11 trace thật, 2/32 và 7/16 trên các tập khác. Ngưỡng giữ nguyên, không tinh chỉnh sau khi thấy kết quả. Đường bao hiện là mô tả dựa trên dữ liệu, chưa có bộ counter tiên đoán được.

5.3 Cái không nhận là đóng góp

Xử lý theo lô, cho mượn ngân sách C, điều tiết đầu vào, lease và sàn hạn, mọi biến thể gap-weight trung gian đều là đối chứng hoặc hồ sơ thất bại. Không được gộp chúng vào hai đóng góp nêu trên. Không được cộng +7,2 + 16,9 thành +19,6: phần tương tác đo được là −4,56 pp (8 nút) và −4,90 pp (1000/1600), 14/16 ô âm.

6. Thiết kế đánh giá

6.1 Nguyên tắc so sánh

Các chính sách được so sánh trên cùng tải đầu vào, cấu hình CPU, dung lượng bộ đệm, quy tắc xác nhận và định nghĩa hoàn tất. Tham số được chọn trên dữ liệu hiệu chỉnh riêng và giữ cố định khi đánh giá holdout. Thời gian xử lý phần tồn đọng sau khi kết thúc tải và cách tính công việc chưa hoàn tất giống nhau giữa các chính sách. Dữ liệu T/E chỉ hoàn tất khi backend xác nhận đã ghi nhận. Mọi cổng đều có prereg ghi trước khi đo; không đổi seed, ngưỡng hay trọng số sau khi xem holdout.

6.2 Các chính sách đối chứng

Đối chứng chính là `fair_queue`: max-min có trọng số cố định theo mật độ giá trị công việc. Đối chứng bổ sung gồm FIFO, ưu tiên cố định, EDF, lô cố định ở ba mức, lô thích ứng, BatchIT, backpressure, greedy density và 30 biến thể Quota. Trên lưới 36 cấu hình, nhóm `edf/backpressure/batchit` thua trung bình 1,12 pp. Bốn nhánh ablation chính: `fair_queue`, `fair_coalesce` (semantic-only), `quota_yield` (backlog-only, không coalesce), `quota_yield_coalesce` (kết hợp). Trước khi sửa lỗi đặt tên, `quota_yield` bị gọi nhầm là `fair_queue`; lỗi đã được sửa và khoá bằng `TestYieldAblationGate`.

6.3 Tải đánh giá và các cổng đã chạy

Bốn tải tổng hợp: gần ngân sách (`near_budget`), tăng đột biến (`burst`), gián đoạn đường truyền (`outage`), quá tải kéo dài (`sustained_overload`). Ngoài ra có 11 trace thật từ ba board, lưới nhiễu tham số 9 cấu hình (`rate-mult ∈ {0,75;1;1,25}` × `ebytes-mult ∈ {0,5;1;2}`), ensemble jitter ±20% (20 instance), và các mốc quy mô logic 8–3200 nút.

Các cổng đã đăng ký và kết quả:

| Cổng | Nội dung | Kết quả |
|---|---|---|
| 1 | holdout trace corpus 1 | H1 PASS, H2/H3 FAIL |
| 2, 3 | corpus 2, corpus 3 | thất bại; prereg có, không có CSV kết quả |
| 4 | dự định CI 20 seed | bị thay bởi Gate 5; 20 seed xác định cho `X̃` giống hệt, không có CI |
| 5 | 36 cấu hình nhiễu tham số | H1/H2/H3 PASS, 36/36; `TestPerturbationGate` PASS |
| 6 | `GapFloor=0,5`, 1000 nút | thua semantic-only; ranh giới ghi limitations |
| 7 | `AdaptiveGap=0,4`, 1000 nút | FAIL (7/12 thắng semantic-only) |
| 8 | `RegimeSelect`, 1500–2000 nút | FAIL; CI paired [−0,0276,+0,0029] |
| 9 | ensemble ±20%, 20 instance | 12 CI dương; thay thế tuyên bố "20 seed giống hệt" |
| 10 | `quota_yield_coalesce`, 16 instance holdout | tiêu chí 1/2/4 PASS, tiêu chí 3 FAIL |
| 11 | ablation 32 instance | A1/A2/A3/A4 PASS, 32/32 và 30/32 |
| 12 | 11 trace thật | semantic 11/11; backlog/both 8/11 → T1/T2 FAIL |
| 13 | độ nhạy `H` và `U` | 18/18 ô dương; 3 ô hoà, không ô âm |
| 14 | cận trên best-of-policy | Δ/U = 3,24 trên holdout; cận trên yếu |
| 15 | tiên đoán đường bao bằng counter | FAIL (3/11, 2/32, 7/16) |

M5 plumbing: 24/24 lượt hợp lệ, W1 sạch. M5 cơ chế (HIL): 18/18 lượt hoàn tất; kết quả trình bày tại Mục 7.5.

6.4 Chỉ số đánh giá

`X̃ = (s_T + s_E + s_Q)/3`, `s_k = V_k/V_k^off` trên cohort `[0,H)`. Chỉ số bổ sung: tỷ lệ hoàn tất đúng hạn theo lớp, độ trễ p50/p99, tồn đọng tại nút/gateway/uplink, `NodeDropped`, `COALESCED`, `violations`, chi phí CPU điều phối. Với HIL, `committed_samples_backend` (Δ dòng TimescaleDB) được dùng làm nguồn kiểm tra độc lập với counter của gateway. Không được diễn giải `COALESCED` thành mất dữ liệu; không được diễn giải throughput tăng được trong M5 thành bằng chứng cho ngữ nghĩa.

6.5 Thống kê và kiểm chứng bền vững

CI t được tính trên đơn vị là **cấu hình**, không phải seed. Vì lưới 36 ô có cấu trúc `3×3`, `STATS-ROBUSTNESS.md` bổ sung bootstrap 10.000 lần **theo cụm ô** (seed 20261127): semantic − fair_queue [+0,0485,+0,1497]; kết hợp − fair_queue [+0,1803,+0,2253]; kết hợp − semantic [+0,0731,+0,1362]. Cả ba có cận dưới dương. Sign test cho 33/36 ở lưới calibration (p<0,00001) nhưng 8/16 ở holdout Gate 10 (p=1,00) — xác nhận không được claim thắng strict từng instance.

7. Kết quả và giới hạn

7.1 Đo tham số trên thiết bị thật

Trên gateway Go/SQLite: `c_f = 158,25 µs`, `c_m = 10,81 µs` (R²=0,9997), bộ ghi khoảng 72.300 mẫu/giây, fsync p99 220,8 ms với lô 50. Trên ESP32-S3: sinh mẫu 1,2882 µs/mẫu, JSON 32,55 µs/mẫu ở lô 100, MQTT p50 2,097 ms, p95 2,720 ms. Trên ba board thật thu được 11 trace MQTT (5+3+3) dùng cho Gate 1 và Gate 12. Các số này dùng để hiệu chuẩn mô phỏng, không thay thế đánh giá chính sách.

7.2 Kết quả mô phỏng

Bảng tóm tắt (Δ so với `fair_queue` cùng cấu hình):

| Tập | semantic-only | backlog-only | kết hợp |
|---|---:|---:|---:|
| 36 cấu hình (8 nút), in-sample | +0,0964 | — | +0,2020 |
| Gate 11 holdout, 8 nút | +0,0721 | +0,1694 | +0,1959 |
| Gate 11 holdout, 1000/1600 | +0,0525 | +0,0758 | +0,0793 |
| Gate 12, 11 trace thật | +0,0564 | +0,0955 | +0,1053 |

Gate 12 là limitation trung tâm: ngữ nghĩa dương 11/11 trace, phân bổ chỉ 8/11. Ba trace thua là `rate1000-int250` (−0,0250/−0,0194), `rate1000-int500` (−0,0333/−0,0194), `rate2000-int100` (−0,0250/−0,0056) cho backlog-only/kết hợp. Không chỉnh policy để đảo kết quả này.

7.3 Kết quả HIL — M5 plumbing

Ba board ESP32 (S3/CP2102/CH340) phát MQTT qua broker và gateway đến backend TimescaleDB. Sweep 24 lượt (4 policy × 2 mức tải × 3 vòng) đạt W1 24/24: mỗi batch đúng 40 dòng, `bad_batches=0`, đủ ba sensor ID. Cấu hình H (`ccpu=0,008`): nhánh backlog commit trung bình 22.587 mẫu so với 14.587 của `fair` (+55%), thắng 3/3 vòng; cấu hình L gần bằng fair (+2,8%). Nhánh `semantic`/`both` commit ít hơn 17–70% vì coalesce trên HISTORY là mất dữ liệu — đúng dự đoán W3, dùng làm kiểm tra hợp lệ, không phải thắng. Sweep đầu bị vô hiệu do lỗi echo testbed; bằng chứng nằm trong `void-sweep1-echo-defect/`.

7.4 Lỗi triển khai đã sửa trong HIL cơ chế

Ba lỗi được phát hiện và sửa **trước khi có lượt hợp lệ nào**: (1) `-fsync true` làm Go `flag` dừng parse, khiến các cờ sau bị bỏ qua — đổi `-fsync=true`; (2) `offered_E` chỉ tăng khi đã egress, tạo vòng lặp không bao giờ cấp CPU cho E — đổi sang tăng khi batch vào pending; (3) counter `q_answered/q_late` đọc sau vòng egress trong khi `offered/earned` chốt trước — chốt cả hai trong cùng một `mu.Lock()`. Mỗi lần sửa kèm thư mục `void-m5mech-*` và đính chính trong prereg. `TestHILSnapshotInvariants` khoá định nghĩa metric.

7.5 Kết quả HIL — M5 cơ chế

Sweep 18/18 lượt hợp lệ. Ở mức CPU khan (`ccpu = 0,008`), nhánh `yield` thắng `fair_queue`
ở **3/3 vòng** theo `xtilde_gw`: 0,5418 so với 0,6445 (mean paired **+0,1027**), đồng thời commit
14.480 mẫu so với 9.547 của `fair`, không có truy vấn trễ hạn. Đây là bằng chứng phần cứng ủng hộ
đóng góp 2 trong đúng miền đã tiên đoán: trọng số chỉ ràng buộc khi CPU là nút thắt.

Ở mức danh nghĩa (`ccpu = 0,016`), `yield` commit nhiều mẫu nhất (19.787 so với 13.867 của `fair`)
nhưng `xtilde_gw` lại thấp nhất (0,7675 so với 0,8341) do 23,33% truy vấn trễ hạn làm `s_Q` sụt.
Xấp xỉ tỷ lệ cầu (`backlog`) có `xtilde_gw` cao nhất ở cả hai cấu hình (0,9515 / 0,7903). Vì vậy
các tiêu chí M1 và M3 **trượt**, M2 đạt một phần, M4 đạt; HIL **không** xác nhận realised-yield là
chính sách tốt nhất trên phần cứng, mà xác nhận nó vượt chia đều khi CPU khan. Kết quả âm này được
giữ nguyên và đưa vào limitations. Chi tiết tại `GATE-M5MECH-RESULT.md`.

7.6 Giới hạn bằng chứng

- Chỉ ba board vật lý; mọi mốc 1000–3200 nút là mô phỏng logic đã hiệu chuẩn, không phải thí nghiệm phần cứng.
- Semantic không kiểm được trên HIL hiện tại do firmware phát HISTORY.
- `em=0,5`: yield thua trung bình −2,31 pp, CI [−4,73,+0,12] — không đạt cả non-inferiority.
- Tổng tải rất cao (`rm=1`, n=2400/3200): hai chính sách xấp xỉ nhau.
- Gate 10 có lỗi prereg (`rm=8/n` làm `RatePerNode=0`) khiến 12/16 instance thoái hoá; đã khai báo nhưng vẫn là điểm trừ độ tin cậy.
- Gates 2/3/4 chỉ có prereg/prose, không có CSV kết quả; không được trích như số liệu định lượng.
- 20 seed xác định cho `X̃` giống hệt; mọi CI đến từ cấu hình, jitter hoặc cụm ô.
- Đường bao là mô tả, chưa tiên đoán được bằng counter đơn giản (Gate 15 FAIL).

8. Kế hoạch thực hiện

Đã hoàn thành:
- Chốt đặc tả bộ lập lịch, tải, đối chứng, chỉ số; đo tham số chi phí trên phần cứng thật.
- Chạy 15 cổng đăng ký + M5 plumbing 24/24 + M5 cơ chế 18/18 lượt.
- Hoàn tất tách đóng góp, bootstrap theo cụm, độ nhạy metric, cận trên và đường bao mô tả.
- Đồng bộ hồ sơ: `ARCHITECTURE-PAPER.md` (§9.33–§9.37), `Q1-CLAIM-MAP.md`, `ENVELOPE.md`, các `GATE*-RESULT.md`, `HANDOFF.md`.

Còn lại theo thứ tự (bằng chứng đã hoàn tất và đóng băng, không chỉnh policy hay ngưỡng):
- Hoàn thiện bản thảo theo định dạng IEEE journal: mở rộng 5 → 8–10 trang, 6–8 hình (đường bao, ablation, `s_k` theo lớp, động học trọng số, HIL, scatter trace), related work lên 30–40 mục với chín DOI còn lại cần verify, threats to validity theo claim matrix, và một lệnh tái lập toàn bộ cổng.
- Chốt sản phẩm nộp theo Mục 9; bản thảo chi tiết được hoãn theo kế hoạch riêng của người dùng, không nằm trong báo cáo tiến độ này.

Bộ baseline 41 chính sách, 11 trace và 15 cổng đã được chạy ổn định nên **giữ nguyên làm bằng chứng**, không cắt bớt để rút ngắn tiến độ. Trọng tâm của 3–6 tháng tới là viết và nộp, không phải sinh thêm thí nghiệm lớn.

9. Sản phẩm chốt (để nộp tiến độ)

Sản phẩm được chốt theo đúng định dạng journal IEEE và theo lời nhắc của giảng viên hướng dẫn:

1. **Bài journal định dạng IEEE (mục tiêu chính):** `IEEEtran`, 8–10 trang, hướng tới tạp chí Q1/Q2 (cần verify quartile hiện tại trước khi ghi cụ thể). Nội dung tập trung vào đóng góp 1 — backlog-aware CPU scheduling và đường bao vận hành; đóng góp 2 (ngữ nghĩa LATEST) giữ vai trò ablation/bổ trợ. Mọi kết quả âm (Gates 2/3/6/7/8/15, M5MECH M1/M3) được giữ trong limitations.
2. **Bài IEEE conference (sản phẩm đi kèm theo yêu cầu):** triển khai từ cùng bộ bằng chứng, tập trung hẹp hơn vào cơ chế phân bổ và HIL.
3. **Mã nguồn:** bộ lập lịch, môi trường mô phỏng, công cụ chạy thí nghiệm và hướng dẫn tái lập; lưu tại `https://github.com/NAMKHANH145/CLOUD3-PAPER`.
4. **Prototype Edge/IoT Gateway:** ba nút ESP32 vật lý (S3, ESP32D/CH340, ESP32-CAM/CP2102) → broker → gateway Go → backend TimescaleDB với xác nhận sau ghi dữ liệu; gateway chạy cùng quy tắc phân bổ với mô phỏng. *Ghi chú trung thực:* giảng viên gọi là "Edge AI Gateway", nhưng đề tài không nhắc đến AI và prototype hiện chưa có workload suy luận; vì vậy văn bản dùng tên "Edge/IoT Gateway" và không tuyên bố thành phần AI.

Báo cáo thực nghiệm mô tả cấu hình, tải, 41 chính sách đối chứng, 15 cổng, M5 plumbing (24/24) và M5 cơ chế (18/18). Kết luận về chính sách trên phần cứng chỉ giới hạn ở phạm vi ba board đã đo. Bản thảo chi tiết được hoãn theo kế hoạch riêng.

10. Giới hạn nghiên cứu

Nghiên cứu tập trung vào một gateway, một quy trình lưu trữ và một tập tải có kiểm soát; kết quả không tự động khái quát cho thiết bị, cơ sở dữ liệu, giao diện mạng hoặc tải khác. Chi phí đo trên Go/SQLite, Jetson Nano, TCP và thẻ SD có thể khác với triển khai khác. Phần cứng gồm ba board, không phải nhiều nút quy mô lớn. Hệ điều hành và giao thức mạng không bảo đảm thời gian thực cứng cho lệnh điều khiển. Đề tài không khẳng định hệ thống không mất dữ liệu trong mọi điều kiện; mọi tuyên bố về mất dữ liệu phải gắn với tải đến, năng lực phục vụ và dung lượng bộ đệm đã kiểm chứng. Các kết quả âm được giữ nguyên và không được gỡ bỏ khỏi hồ sơ để làm đẹp kết luận.

Phụ lục A — Ký hiệu

**Các lớp công việc:** T tiếp nhận dữ liệu cảm biến; E truyền dữ liệu; Q xử lý truy vấn; C lệnh điều khiển; X chi phí điều phối.

**Ngân sách CPU:** `C_cpu` tổng năng lực (lõi); `R_cmd` ngân sách riêng cho C; `c_ctl` chi phí điều phối; `P_opt = C_cpu − R_cmd − c_ctl`; `T_epoch` thời lượng chu kỳ; `W_k` công CPU ước tính (lõi·giây); `d_k = W_k/T_epoch`; `f_k` phần ngân sách cấp cho lớp; `θ` hệ số chia chung; max-min có trọng số `f_k = min(d_k, w_k·θ)`, `Σf_k = P`.

**Chi phí và năng lực:** `β` số mẫu mỗi lô; `c_f`, `c_m` chi phí cố định và biên của T; `c_EF`, `c_EM` của E; `c_Q` của Q; `c(β)=c_f+β·c_m`; `X_cpu(β)=f_T/(c_f/β+c_m)`; `X_writer=(T_epoch−s_f)/(T_epoch·s_m)`; `R_up` tốc độ uplink; `b_sample` kích thước mẫu; `X_cap=min(X_cpu,X_writer,R_up/b_sample)`.

**Phân bổ theo lợi nhuận:** `V_k^off` utility offered; `earned_k` utility cam kết; `work_k` CPU đã tiêu; `y_k=earned_k/work_k`; `w_k=y_k/V_k^off`; prior `U_k/c_k`; `WMin` sàn chống đói; `WeightsFromYield(YieldInput)` hàm thuần dùng chung.

**Chỉ số và trạng thái:** `V_k` utility hoàn tất đúng hạn; `s_k=V_k/V_k^off` trên cohort `[0,H)`; `X̃=(s_T+s_E+s_Q)/3`; `COALESCED` bản LATEST bị thay (không phải mất); `LOST` trạng thái không hoàn tất được ghi riêng; `NodeDropped` mẫu rơi tại bộ đệm nút do tràn hoặc quá hạn — không đồng nhất với `COALESCED`. Với HIL: `xtilde_gw=(s_T+s_E+s_Q)/3` chốt từ một snapshot duy nhất; `q_answered`, `q_late` là bộ đếm truy vấn tổng hợp.

Phụ lục B — Số đo bổ sung

B.1 Đo trên nút cảm biến và gateway

Trên ESP32-S3: 71,89 mẫu/giây ở 100 Hz/lô 10; 536,86 mẫu/giây ở lô 100; sinh mẫu 1,2882 µs/mẫu; JSON 32,55 µs/mẫu ở lô 100; MQTT p50 2,097 ms, p95 2,720 ms. Trên ba board thu được 11 trace với nhịp phát và kích thước gói riêng, dùng để suy tải trong `-mode trace`. Trên gateway: `c_f=158,25 µs`, `c_m=10,81 µs`, bộ ghi ~72.300 mẫu/giây, fsync p99 220,8 ms ở lô 50. Các số này là tham số hiệu chuẩn.

B.2 Tích hợp đường dữ liệu và HIL

Đường dẫn: ba board → MQTT (broker qua Jetson forwarder) → gateway Go → TLS → backend `cloud3-server` → TimescaleDB → ACK. M5 plumbing: 24 lượt, W1 24/24. Các lỗi thật đã sửa trong quá trình đo: payload thừa field khiến backend từ chối; `measured_at` hằng quá cũ; firmware dùng một `message_id` cho cả boot nên gateway phải viết lại id theo `first_sequence`; echo vòng lặp do gateway phát vào chính topic nó subscribe; cờ bool `-fsync true` chặn parse; `offered_E` tăng sai thời điểm; snapshot Q không cùng thời điểm. Mỗi lỗi có artifact đính chính và thư mục `void-*` tương ứng; không lượt nào trong đó được dùng vào kết quả cuối.
