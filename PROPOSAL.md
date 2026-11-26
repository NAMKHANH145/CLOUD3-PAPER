ĐỀ CƯƠNG NGHIÊN CỨU

Lập lịch CPU dựa trên ngữ nghĩa dữ liệu cho các tác vụ tiếp nhận, truyền dữ liệu và truy vấn trên gateway IoT

Mô tả đề tài: Nghiên cứu phân bổ CPU giữa các tác vụ tiếp nhận dữ liệu cảm biến, truyền dữ liệu lên đám mây và xử lý truy vấn trên gateway IoT. Bộ lập lịch hoạt động theo chu kỳ, kết hợp xử lý luồng dữ liệu theo ngữ nghĩa với điều chỉnh trọng số phân bổ CPU theo mức thiếu hụt phục vụ. Đề tài gồm mô phỏng thuật toán, nguyên mẫu ESP32–Jetson Nano–backend và kế hoạch đánh giá thực nghiệm.

Tóm tắt đề xuất

Gateway IoT công nghiệp có năng lực tính toán và bộ nhớ hữu hạn, nhưng phải đồng thời tiếp nhận dữ liệu cảm biến (T), truyền dữ liệu lên đám mây (E), xử lý truy vấn (Q), chuyển lệnh điều khiển (C) và thực hiện các chức năng điều phối (X). Các nhóm công việc khác nhau về thời hạn, mức độ ưu tiên và khả năng trì hoãn. Khi tải tăng hoặc kết nối mạng gián đoạn, cách phân bổ CPU và quản lý dữ liệu chờ truyền ảnh hưởng đến thời gian hoàn tất, lượng công việc tồn đọng và dữ liệu được xử lý.

Đề tài nghiên cứu bộ lập lịch CPU theo chu kỳ (epoch) cho gateway IoT, tập trung vào hai cơ chế. Thứ nhất, bộ lập lịch sử dụng ngữ nghĩa của luồng truyền dữ liệu: dữ liệu lịch sử (HISTORY) được giữ đầy đủ và truyền đúng thứ tự; với luồng trạng thái mới nhất (LATEST), các cập nhật chưa gửi có thể được thay thế bằng bản mới hơn nếu ứng dụng chỉ cần trạng thái hiện tại. Số bản bị thay thế được thống kê riêng, không tính là dữ liệu mất. Thứ hai, bộ lập lịch điều chỉnh trọng số phân bổ CPU theo mức thiếu hụt phục vụ quan sát được ở từng lớp công việc. Hai cơ chế được đánh giá riêng và khi kết hợp, so sánh với chính sách đối chứng `fair_queue` trong mô phỏng. Việc cho mượn ngân sách C được tách thành một biến thể riêng và chưa thuộc các kết quả sơ bộ.

Trong mô phỏng sơ bộ với bốn tải tổng hợp và cùng cấu hình, cơ chế thay thế cập nhật LATEST cải thiện chỉ số phục vụ chuẩn hóa trung bình `X̃` từ 7,2 đến 8,6 điểm phần trăm so với chính sách đối chứng `fair_queue`; cơ chế điều chỉnh trọng số theo khoảng thiếu hụt cải thiện từ 5,1 đến 11,2 điểm phần trăm. Khi kết hợp, mức cải thiện là 11,2–18,4 điểm phần trăm và số mẫu bị loại khỏi bộ đệm tại nút cảm biến do tràn hoặc quá hạn thấp hơn trong cả bốn tải. Đây là kết quả mô phỏng trên một cấu hình thử nghiệm, chưa phải bằng chứng về hiệu quả của chính sách trên hệ thống nhiều nút vật lý.

Đề tài đã xây dựng nguyên mẫu gồm nút ESP32-S3 truyền dữ liệu qua MQTT, gateway Go chạy trên Jetson Nano với hàng đợi truyền dữ liệu bền vững bằng SQLite và backend TimescaleDB xác nhận sau khi ghi dữ liệu. Một số tham số chi phí của nút cảm biến và gateway đã được đo trên thiết bị thật và sử dụng để cấu hình mô phỏng. Hiện hệ thống mới có một ESP32-S3; vì vậy, việc so sánh các chính sách trên hệ thống nhiều nút vật lý vẫn là nội dung cần thực hiện. Các thí nghiệm tiếp theo sẽ đo tỷ lệ hoàn tất theo từng lớp, độ trễ, lượng công việc tồn đọng, chi phí điều phối và ảnh hưởng của giới hạn CPU, lưu trữ và đường truyền.

1. Bối cảnh

1.1 Bài toán thực tế

Gateway là điểm trung chuyển giữa các nút cảm biến và đám mây. Thiết bị tham chiếu của đề tài là Jetson Nano bốn lõi, sử dụng thẻ SD và có năng lực xử lý cố định.

- **Tiếp nhận dữ liệu cảm biến (T):** nhận thông điệp từ nút cảm biến, kiểm tra, khử trùng lặp, chuyển đổi và ghi vào cơ sở dữ liệu tại gateway. Xử lý theo lô có thể chia sẻ một phần chi phí cố định giữa nhiều bản ghi.
- **Truyền dữ liệu (E):** đọc dữ liệu đã lưu, đóng gói, truyền qua đường truyền lên và xử lý xác nhận. Dữ liệu lịch sử (HISTORY) cần được giữ đầy đủ, đúng thứ tự; dữ liệu trạng thái mới nhất (LATEST) có thể thay thế các bản chưa gửi nếu ứng dụng chỉ yêu cầu trạng thái hiện hành. Xác nhận truyền chỉ được xem là xác nhận lưu bền khi backend thực sự đã ghi nhận dữ liệu.
- **Truy vấn (Q):** đọc, lọc hoặc tổng hợp dữ liệu tại gateway theo yêu cầu. Chi phí phụ thuộc phạm vi truy vấn; đề tài tập trung vào một số dạng truy vấn đại diện.
- **Lệnh điều khiển (C):** lệnh từ đám mây tới nút cảm biến, có thời hạn sử dụng và ngân sách CPU được bảo vệ riêng.
- **Điều phối (X):** CPU và thông điệp cần thiết cho bộ lập lịch, được tính là chi phí của hệ thống.

Dữ liệu cảm biến sau khi được ghi bền tại gateway trở thành dữ liệu chờ truyền; truy vấn cũng sử dụng kho dữ liệu này. Vì vậy, công việc tồn đọng ở một khâu có thể ảnh hưởng đến các khâu khác. Đánh giá cần xem xét đồng thời công việc hoàn tất, độ trễ, dữ liệu tồn đọng và mức sử dụng các tài nguyên liên quan, thay vì chỉ tối đa hóa số mẫu xử lý mỗi giây.

1.2 Khi nào cần điều phối CPU?

Khi gateway còn năng lực CPU dư, các công việc thường được xử lý ngay khi đến và khác biệt giữa các chính sách lập lịch có thể nhỏ. Bài toán điều phối trở nên đáng kể khi nhiều lớp công việc đồng thời cần CPU vượt quá năng lực hiện có. Tình trạng tranh chấp có thể xuất hiện trong các tình huống như:

- **Tải tăng đột biến:** nhiều nút cảm biến đồng thời gửi dữ liệu trong khi gateway xử lý truy vấn và còn dữ liệu chờ truyền. Các lớp T, E và Q cùng cần CPU; bộ lập lịch cần phân bổ năng lực giữa các lớp để kiểm soát lượng công việc tồn đọng và độ trễ.
- **Đường truyền lên bị gián đoạn rồi phục hồi:** dữ liệu chờ truyền tích lũy tại gateway trong thời gian mất kết nối. Khi kết nối phục hồi, gateway vừa xử lý lượng dữ liệu tồn đọng, vừa tiếp nhận dữ liệu mới và xử lý truy vấn. Nếu đường truyền là giới hạn chính, cấp thêm CPU cho E không tự làm tăng tốc độ mạng; nếu các lớp cùng tranh CPU, chính sách phân bổ sẽ ảnh hưởng đến tốc độ xử lý dữ liệu tồn đọng.

Những tình huống trên không đồng nghĩa vấn đề chắc chắn nằm ở CPU: cần ghi nhận mức sử dụng CPU cùng lượng công việc tồn đọng, năng lực ghi và trạng thái đường truyền lên để xác định tài nguyên nào đang giới hạn. Đánh giá mô phỏng tạo tranh chấp bằng cách tăng tải trong cấu hình gateway mục tiêu; mức tải và giới hạn CPU trong các lượt chạy cần được mô tả rõ để không diễn giải kết quả như phép đo trực tiếp trên gateway vật lý.

1.3 Vì sao chỉ tăng kích thước lô là chưa đủ?

Gom nhiều mẫu vào một lô có thể giảm một số chi phí cố định gắn với mỗi lần xử lý, tùy theo quy trình thực tế; tuy nhiên, các thao tác cần thực hiện cho từng mẫu vẫn còn. Lô quá lớn cũng làm mẫu cũ phải chờ lâu hơn và có thể tạo ra khối lượng xử lý lớn khi dữ liệu được truyền trở lại. Xử lý theo lô không thay thế việc phân bổ CPU giữa các lớp, cũng không loại bỏ giới hạn của bộ ghi, đường truyền hoặc bộ đệm.

1.4 Bảo vệ lệnh điều khiển

Lệnh điều khiển (C) được dành ngân sách CPU riêng. Trong cấu hình cơ sở, phần ngân sách này không được tính vào ngân sách phân bổ cho T, E và Q. Một biến thể có thể cấp tạm thời phần ngân sách C chưa sử dụng cho các lớp này; khi có lệnh mới, phần cấp tạm thời sẽ được thu hồi tại ranh giới chu kỳ điều phối kế tiếp. Biến thể này chưa được đánh giá đầy đủ trong mô phỏng và sẽ được so sánh riêng với cấu hình không cho mượn ngân sách. Việc thu hồi không thể đảo ngược CPU đã tiêu thụ và không tạo bảo đảm thời gian thực cứng.

2. Mục tiêu

2.1 Mục tiêu tổng quát

Thiết kế, hiện thực và đánh giá bộ lập lịch CPU theo chu kỳ cho gateway IoT có năng lực cố định. Đề tài tập trung vào hai mục tiêu:

- Phân bổ CPU giữa T, E và Q theo lượng công việc đang chờ, sử dụng cơ chế phân bổ max-min có trọng số, với trọng số điều chỉnh theo khoảng thiếu hụt phục vụ; đồng thời xử lý dữ liệu truyền theo ngữ nghĩa, giữ nguyên dữ liệu HISTORY và chỉ gộp các cập nhật LATEST khi hợp đồng ứng dụng cho phép.
- Tích hợp và đánh giá nguyên mẫu ESP32–Jetson Nano–backend, trong đó dữ liệu chỉ được tính là hoàn tất khi backend xác nhận đã ghi nhận. Lệnh C được dành ngân sách riêng. Việc cấp tạm thời phần ngân sách C chưa sử dụng cho T/E/Q là một biến thể cần được đánh giá riêng về thời gian thu hồi và ảnh hưởng đến độ trễ lệnh; cơ chế này không được xem là bảo đảm thời gian thực cứng.

2.2 Tổng quan các nghiên cứu liên quan

**Quản lý tài nguyên trong điện toán biên.** Các khảo sát về quản lý tài nguyên biên tổng hợp phương pháp phân bổ tác vụ, CPU, băng thông và năng lượng giữa thiết bị, gateway và máy chủ [1], [2]. Các nghiên cứu như INVAR, công bằng tỷ lệ, EdgeCore và Tango cung cấp cơ sở tham khảo cho việc thiết kế bộ điều phối tài nguyên [3]–[6]. Đề tài tập trung vào một gateway có năng lực cố định, nơi tiếp nhận dữ liệu cảm biến, truyền dữ liệu và xử lý truy vấn cùng sử dụng CPU.

**Lập lịch và kiểm soát tải.** Các công trình về lập lịch có thời hạn, kiểm soát tiếp nhận truy vấn và chia sẻ hàng đợi công bằng giải quyết những khía cạnh liên quan như thời hạn, khả năng tiếp nhận và chia sẻ tài nguyên [7]–[9]. Các nghiên cứu này định hướng lựa chọn chính sách đối chứng và chỉ số đánh giá. Đề tài so sánh các chính sách trong cùng mô hình tải và với cùng điều kiện tài nguyên.

**Xử lý theo lô và luồng dữ liệu.** BatchIT nghiên cứu xử lý theo lô thích ứng cho tải IoT ở biên; Beaver xem xét bố trí xử lý luồng trên nhiều nút [10], [11]. Trong đề tài, xử lý theo lô là phương pháp nền. Trọng tâm là đánh giá liệu ngữ nghĩa của luồng dữ liệu truyền đi có thể giảm khối lượng truyền mà vẫn đáp ứng yêu cầu ứng dụng hay không. Dữ liệu LATEST có thể được gộp khi hợp đồng ứng dụng cho phép, còn dữ liệu HISTORY được giữ đầy đủ.

**Điều tiết tải và quản lý hàng đợi.** Các nghiên cứu về MQTT biên–đám mây, kiểm soát quá tải và quản lý hàng đợi đề xuất phương pháp hạn chế tải mới đến hoặc điều tiết hàng đợi ở gateway và mạng [12]–[21]. Trong đánh giá của đề tài, dữ liệu chờ tại nút cảm biến, kho dữ liệu gateway, đường truyền lên và hàng đợi xác nhận được theo dõi riêng để phân biệt giới hạn CPU với giới hạn lưu trữ hoặc mạng.

**Độ mới dữ liệu và ngữ nghĩa trạng thái.** Age of Information (AoI) đo độ tuổi của thông tin mới nhất đã tới đích [26] và được nghiên cứu trong các hệ thống điện toán biên [22]–[25]. AoI phù hợp với ứng dụng cần trạng thái mới kịp thời, nhưng không thay thế yêu cầu bảo toàn dữ liệu lịch sử. Do đó, chỉ luồng được khai báo LATEST mới được phép gộp cập nhật; HISTORY vẫn phải được giữ đầy đủ và đúng thứ tự.

**Định vị đề tài.** Đề tài khảo sát sự kết hợp giữa phân bổ CPU theo lớp công việc và xử lý dữ liệu truyền đi theo ngữ nghĩa HISTORY/LATEST trên một gateway có năng lực hữu hạn. Đánh giá dựa trên xác nhận ghi nhận từ backend, đồng thời đo riêng tác động của điều chỉnh trọng số, thay thế cập nhật LATEST và sự kết hợp của hai cơ chế. Kết luận được giới hạn theo tải, cấu hình và điều kiện thử nghiệm.

Tài liệu tham khảo

[1] Q. Luo, S. Hu, C. Li, G. Li, and W. Shi, "Resource scheduling in edge computing: A survey," IEEE Communications Surveys & Tutorials, vol. 23, no. 4, pp. 2131–2165, 2021. DOI: 10.1109/COMST.2021.3106401.
[2] X. Zhang and S. Debroy, "Resource management in mobile edge computing: A comprehensive survey," ACM Computing Surveys, vol. 55, no. 13s, art. 291, 2023. DOI: 10.1145/3589639.
[3] B. Wang, D. E. Irwin, P. J. Shenoy, and D. Towsley, "INVAR: Inversion aware resource provisioning and workload scheduling for edge computing," in Proc. IEEE INFOCOM 2024, 2024, pp. 1511–1520. DOI: 10.1109/INFOCOM52122.2024.10621417.
[4] T. T. Vu, N. H. Chu, K. T. Phan, D. T. Hoang, D. N. Nguyen, and E. Dutkiewicz, "Energy-based proportional fairness in cooperative edge computing," IEEE Transactions on Mobile Computing, vol. 23, no. 12, pp. 12229–12246, 2024. DOI: 10.1109/TMC.2024.3406721.
[5] A. Haroon, L. Jin, R. Stoleru, M. Maurice, and R. Blalock, "EdgeCore: Resource dependency-aware multi-tenant orchestration for mobile edge clouds," in Proc. IEEE/ACM Symposium on Edge Computing (SEC), 2024. DOI: 10.1109/SEC62691.2024.00009.
[6] S. Shen, Y. Feng, M. Xu, Y. Ren, X. Wang, V. C. M. Leung, and W. Wang, "Tango: Harmonious optimization for mixed services in Kubernetes-based edge clouds," IEEE Transactions on Services Computing, vol. 17, no. 6, pp. 4354–4367, 2024. DOI: 10.1109/TSC.2024.3479926.
[7] Y. Sun, C. Zhang, and T. Huang, "Joint task dispatching and bandwidth allocation with hard deadlines in distributed serverless edge computing systems," Journal of Grid Computing, vol. 22, no. 2, art. 51, 2024. DOI: 10.1007/s10723-024-09770-6.
[8] H. Xu and J. A. Colmenares, "Bouncer: Admission control with response time objectives for low-latency online data systems," in Proc. ACM SIGMOD International Conference on Management of Data Companion, 2024, pp. 400–413. DOI: 10.1145/3626246.3653384.
[9] D. Shan, G. Peng, S. Ren, J. Ma, S. Long, and Y. Tang, "Adaptive approximate fair queueing for shared-memory programmable switches," IEEE Transactions on Network Science and Engineering, vol. 11, no. 4, pp. 3563–3576, 2024. DOI: 10.1109/TNSE.2024.3377814.
[10] G. Wang, R. Hildebrant, A. Chio, S. Mehrotra, and N. Venkatasubramanian, "BatchIT: Intelligent and efficient batching for IoT workloads at the edge," in Proc. IEEE/IFIP Network Operations and Management Symposium (NOMS), 2024, pp. 1–7. DOI: 10.1109/NOMS59830.2024.10575298.
[11] P. Kang, S. U. Khan, X. Zhou, and P. Lama, "High-throughput real-time edge stream processing with topology-aware resource matching," in Proc. IEEE International Symposium on Cluster, Cloud and Internet Computing (CCGrid), 2024, pp. 385–394. DOI: 10.1109/CCGrid59990.2024.00051.
[12] Y.-H. Tseng, C. Wang, Y.-T. Wei, and Y.-T. Chiang, "Cloud-edge MQTT messaging for latency mitigation and broker memory footprint reduction," PeerJ Computer Science, vol. 11, art. e2741, 2025. DOI: 10.7717/peerj-cs.2741.
[13] W. Zhang, S. B. Damsgaard, S. Kosta, and P. E. Mogensen, "Measurements and analysis of MQTT response times in cloud and edge with 5G and Wi-Fi 6," in Proc. 20th International Conference on Wireless and Mobile Computing, Networking and Communications (WiMob), 2024, pp. 632–637. DOI: 10.1109/WiMob61911.2024.10770400.
[14] J. Park, J. Park, Y. Jung, H. Lim, H. Yeo, and D. Han, "TopFull: An adaptive top-down overload control for SLO-oriented microservices," in Proc. ACM SIGCOMM 2024 Conference, 2024, pp. 876–890. DOI: 10.1145/3651890.3672253.
[15] J. Xing, A. Giannoukos, P. Loh, S. Wang, J. Qiu, H. M. Demoulin, K. Kallas, and B. C. Lee, "Rajomon: Decentralized and coordinated overload control for latency-sensitive microservices," in Proc. 22nd USENIX Symposium on Networked Systems Design and Implementation (NSDI), 2025, pp. 21–36. USENIX paper.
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

Hệ thống gồm ba lớp được tối ưu (T, E, Q), một lớp được bảo vệ (C) và chi phí điều phối (X). Ở mỗi chu kỳ, bộ lập lịch ước lượng nhu cầu CPU và lượng công việc đang chờ của T, E, Q, sau đó phân bổ ngân sách theo trọng số. Nếu năng lực không đủ để đáp ứng mọi thời hạn, các trường hợp trễ hạn được ghi nhận; đề tài không giả định mọi thời hạn đều được bảo đảm.

- **T — tiếp nhận dữ liệu cảm biến:** nhận, kiểm tra và ghi dữ liệu vào kho bền vững tại gateway; các bản ghi có thể được gom theo lô trong phần ngân sách của lớp.
- **E — truyền dữ liệu:** gửi dữ liệu đã lưu lên đám mây. Dữ liệu HISTORY được giữ đầy đủ và gửi đúng thứ tự; dữ liệu LATEST chỉ cần duy trì giá trị mới nhất theo khóa trạng thái, nên các bản chưa gửi có thể được thay thế khi ngữ nghĩa ứng dụng cho phép.
- **Q — truy vấn:** đọc, lọc hoặc tổng hợp dữ liệu tại gateway. Chi phí được ước lượng từ dạng truy vấn; truy vấn được thực hiện khi ngân sách cho phép hoặc được hoãn theo chính sách đã định.
- **C — lệnh điều khiển:** nhận ngân sách CPU riêng. Cấu hình cơ sở không cho T/E/Q sử dụng phần ngân sách C chưa dùng; việc cấp phần ngân sách này tạm thời cho các lớp khác là biến thể cần đánh giá riêng, không phải kết quả mô phỏng sơ bộ.
- **X — điều phối:** CPU dùng cho bộ lập lịch và thông điệp điều khiển. Chi phí này được tính riêng, không cộng lặp vào chi phí của T/E/Q.

3.2 Mô hình lập lịch hai bước

Bộ lập lịch hoạt động theo chu kỳ cố định. Mỗi chu kỳ gồm hai bước liên tiếp.

**Bước 1 — phân bổ CPU giữa các lớp:** cập nhật lượng công việc đang chờ và ước lượng công CPU cần cho từng lớp, ký hiệu `W_k` (lõi·giây). Sau khi trừ ngân sách C và chi phí điều phối X, ngân sách cơ sở có thể phân bổ là `P_opt`. Trong cấu hình cơ sở, `b_C = 0`; biến thể cho mượn ngân sách có thể đặt `P = P_opt + b_C`, với `b_C` là phần ngân sách C chưa sử dụng được cấp tạm thời và có thể thu hồi. Biến thể này chưa nằm trong các kết quả mô phỏng sơ bộ. Nhu cầu được đổi thành số lõi cần thiết `d_k = W_k/T_epoch`. Nếu tổng nhu cầu vượt ngân sách, sử dụng phân bổ max-min có trọng số thích ứng; kết quả là phần ngân sách `f_k` cho từng lớp.

**Bước 2 — chọn công việc trong phần ngân sách được cấp:** trong giới hạn `f_k·T_epoch`, chọn lô dữ liệu cảm biến, truy vấn và phần dữ liệu cần truyền. Phần ngân sách giữa các lớp không được chuyển ngầm. Với E, có thể gửi dữ liệu theo thứ tự, hoãn gửi hoặc thay thế các bản LATEST cũ bằng bản mới theo quy tắc ở Mục 4.3. Cuối chu kỳ, ghi nhận công đã xử lý, lượng tồn đọng, kết quả hoàn tất và sai số ước lượng để cập nhật cho chu kỳ tiếp theo.

Thiết kế tách rõ quyết định phân bổ CPU theo lớp và quyết định chọn công việc cụ thể trong phần ngân sách được cấp. Cách tách này cho phép đánh giá tác động của phân bổ tài nguyên độc lập với tác động của lựa chọn lô, truy vấn và xử lý dữ liệu truyền đi.

3.3 Phần ngân sách CPU chưa sử dụng

Phần ngân sách CPU đã phân bổ cho một lớp nhưng chưa dùng không tự động chuyển sang lớp khác. Quyết định này giúp giữ nhất quán ranh giới phân bổ giữa các lớp trong phép so sánh. Việc cho mượn riêng phần ngân sách C chưa sử dụng là một biến thể khác và được đánh giá tách biệt.

3.4 Trạng thái dữ liệu và điểm hoàn tất

Dữ liệu cảm biến đi qua các trạng thái: bộ đệm tại nút cảm biến → kho bền vững tại gateway → hàng đợi truyền lên → chờ xác nhận. Với chỉ số tính theo toàn bộ đường đi, T và E chỉ được tính là hoàn tất khi đám mây xác nhận đã ghi nhận dữ liệu; Q hoàn tất khi trả lời đúng hạn; C hoàn tất khi nút cảm biến xác nhận trong thời hạn. Các trạng thái bị trì hoãn, từ chối, hết hạn và mất được thống kê riêng. Với LATEST, bản chưa gửi bị thay thế được ghi nhận là `COALESCED`, không gộp vào số liệu mất (`LOST`) và không được tính là một cập nhật cần truyền trong khối lượng công việc được chào.

4. Phương pháp và mô hình toán

4.1 Mô hình chi phí xử lý theo lô và giới hạn năng lực

Chi phí CPU xử lý một lô gồm thành phần cố định và thành phần tỷ lệ với số mẫu: `c(β) = c_f + β·c_m`, trong đó `β` là số mẫu trong lô, `c_f` là chi phí cố định mỗi lô và `c_m` là chi phí biên mỗi mẫu. Nếu lớp T được cấp `f_T` lõi, năng lực xử lý theo CPU được ước lượng là `X_cpu(β) = f_T/(c_f/β + c_m)` mẫu/giây. Khi kích thước lô tăng, chi phí cố định trên mỗi mẫu giảm, nhưng năng lực cuối cùng bị giới hạn bởi thành phần chi phí theo mẫu.

Trong phép đo trên Jetson Nano với quy trình xử lý Go/SQLite, `c_f = 158,25 µs/lô`, `c_m = 10,81 µs/mẫu` (R² = 0,9997); tốc độ ghi đo được khoảng 72.300 mẫu/giây và độ trễ p99 của thao tác đồng bộ dữ liệu xuống thiết bị lưu trữ (fsync) là 220,8 ms với lô 50 mẫu. Trên ESP32-S3, chi phí sinh mẫu là 1,2882 µs/mẫu, đóng gói JSON là 32,55 µs/mẫu ở lô 100, và độ trễ gửi dữ liệu MQTT p50 là 2,097 ms. Đây là số đo theo cấu hình cụ thể, được dùng làm tham số đầu vào cho mô phỏng.

Năng lực của bộ ghi: `X_writer = (T_epoch − s_f)/(T_epoch·s_m)`, trong đó `s_f` là thời gian cố định cho mỗi lô và `s_m` là thời gian ghi biên cho mỗi mẫu. Thông lượng đầu-cuối bị giới hạn bởi chặng có năng lực thấp nhất: `X_cap(β) = min(X_cpu(β), X_writer, R_up/b_sample)`. Bộ nhớ SRAM tại nút cảm biến và dung lượng lưu trữ gateway là các giới hạn dung lượng, được theo dõi riêng. Khi bộ ghi hoặc đường truyền lên là nút thắt, giảm chi phí CPU không nhất thiết làm tăng thông lượng đầu-cuối; do đó, các thí nghiệm cần ghi nhận trạng thái của từng tài nguyên.

4.2 Phân bổ CPU: max-min có trọng số và điều chỉnh theo khoảng thiếu hụt

Đầu mỗi chu kỳ, nhu cầu được đổi thành mức cần `d_k = W_k/T_epoch` (lõi), với ngân sách khả dụng `P = P_opt + b_C` (lõi). Trong cấu hình cơ sở, ngân sách khả dụng là `P_opt` và `b_C = 0`; biến thể cho mượn ngân sách C có thể bổ sung phần chưa sử dụng `b_C`, nhưng chưa được đánh giá trong kết quả sơ bộ. Nếu tổng nhu cầu không vượt ngân sách, mỗi lớp nhận đủ mức cần (`f_k = d_k`). Nếu tổng nhu cầu vượt ngân sách, sử dụng phân bổ max-min có trọng số:

`f_k = min(d_k, w_k·θ)`, trong đó `θ` được chọn sao cho `Σf_k = P`.

Có thể tính nghiệm bằng thuật toán rót nước: khi một lớp đạt mức cần `d_k`, phần ngân sách cấp cho lớp đó được giữ ở mức này và phần ngân sách còn lại được phân bổ cho các lớp khác. Đây là quy tắc phân bổ tài nguyên; đề tài không khẳng định nó tối ưu một hàm mục tiêu toàn cục.

**Điều chỉnh trọng số theo khoảng thiếu hụt:** trọng số lớp `k` tỷ lệ với phần giá trị phục vụ còn thiếu, `w_k ∝ (1 − s_k)`, trong đó `s_k = V_k/V_k^off` là tỷ lệ phục vụ tích lũy tại thời điểm cập nhật. Trọng số được chuẩn hóa và có một ngưỡng sàn dương để tránh loại bỏ hoàn toàn phần ngân sách của một lớp. Cơ chế này giảm phần phân bổ tương đối cho lớp đã gần đạt mức phục vụ của mình, đồng thời tăng phần chia cho lớp còn thiếu nhiều. Trong mô phỏng sơ bộ, biến thể này cải thiện `X̃` từ 5,1 đến 11,2 điểm phần trăm so với chính sách đối chứng; phạm vi và độ ổn định của kết quả cần được xác nhận qua nhiều lần lặp.

4.3 Xử lý dữ liệu truyền đi theo ngữ nghĩa

Mỗi luồng dữ liệu truyền đi được khai báo là HISTORY hoặc LATEST. Với HISTORY, các bản ghi được giữ đầy đủ và gửi đúng thứ tự; khi thiếu phần ngân sách được cấp hoặc đường truyền lên, dữ liệu được giữ lại để gửi sau. Với LATEST, chỉ trạng thái mới nhất theo khóa ứng dụng cần được duy trì. Khi chuẩn bị gửi, các bản cập nhật cũ hơn chưa gửi của cùng khóa có thể được thay bằng bản mới nhất. Số bản bị thay được thống kê riêng là `COALESCED`; không xem đây là mất dữ liệu nếu hợp đồng ứng dụng chỉ yêu cầu trạng thái mới nhất.

Việc thay thế chỉ được phép với luồng đã khai báo LATEST và trong giới hạn ngữ nghĩa đó. Không gộp các bản ghi thuộc luồng HISTORY. Trong mô phỏng hiện tại, tỷ lệ LATEST được khai báo ở mức tải và việc thay thế được mô hình hóa ở mức luồng công việc E; mô hình chưa duy trì định danh khóa trạng thái riêng cho từng luồng ứng dụng. Đây là giản lược cần được xử lý khi đánh giá trên nguyên mẫu. Trong mô phỏng sơ bộ, bổ sung thay thế cập nhật LATEST vào chính sách đối chứng `fair_queue` cải thiện `X̃` từ 7,2 đến 8,6 điểm phần trăm. Kết quả này cần được xác nhận qua nhiều lần lặp và trên nguyên mẫu vật lý.

4.4 Quy trình xử lý mỗi chu kỳ

Ở đầu chu kỳ, bộ lập lịch cập nhật nhu cầu và lượng công việc tồn đọng, tính ngân sách sau khi dành phần cho C và X, rồi phân bổ phần ngân sách cho T/E/Q. Tiếp đó, mỗi lớp chọn công việc trong giới hạn được cấp. Dữ liệu truyền đi được xử lý theo ngữ nghĩa HISTORY hoặc LATEST. Trong biến thể cho mượn ngân sách, nếu lệnh C đến khi phần ngân sách được cấp tạm thời còn chưa sử dụng, phần đó được thu hồi tại điểm điều phối kế tiếp. Cuối chu kỳ, hệ thống ghi nhận lượng công đã xử lý, lượng công việc tồn đọng, kết quả hoàn tất, các bản LATEST bị thay thế và sai số dự báo.

5. Đóng góp nghiên cứu

Đề tài nghiên cứu bộ lập lịch theo chu kỳ cho gateway đơn, với hai thành phần được đánh giá riêng và khi kết hợp:

1. **Xử lý dữ liệu truyền đi theo ngữ nghĩa:** phân biệt luồng HISTORY cần được giữ đầy đủ với luồng LATEST chỉ cần trạng thái mới nhất. Các bản cập nhật chưa gửi bị thay thế được thống kê riêng, giúp lượng hóa khối lượng truyền mà không nhầm với dữ liệu mất.
2. **Điều chỉnh phân bổ CPU theo mức thiếu hụt phục vụ:** thay đổi trọng số của các lớp T, E và Q dựa trên tỷ lệ phục vụ đã đạt được, nhằm phân bổ CPU phù hợp hơn với mức thiếu hụt của từng lớp.

Hai thành phần cùng sử dụng một bộ lập lịch, một phương pháp ước lượng nhu cầu, phần ngân sách theo lớp và định nghĩa hoàn tất dựa trên xác nhận của backend. Mô phỏng sơ bộ trên bốn tải tổng hợp cho thấy từng thành phần và tổ hợp của chúng đạt `X̃` cao hơn chính sách đối chứng `fair_queue`. Đây là kết quả ban đầu từ một cấu hình mô phỏng; cần kiểm tra qua nhiều lần lặp và trên nguyên mẫu nhiều nút vật lý trước khi kết luận về tính ổn định hoặc khả năng khái quát. Xử lý theo lô, chia sẻ ngân sách và điều tiết đầu vào được dùng làm phương pháp nền hoặc đối chứng, không được xem là đóng góp riêng của đề tài.

6. Thiết kế đánh giá

6.1 Nguyên tắc so sánh

Các chính sách được so sánh trên cùng tải đầu vào, cấu hình CPU, dung lượng bộ đệm, quy tắc xác nhận và định nghĩa hoàn tất. Trong các lượt đánh giá xác nhận, tham số sẽ được chọn trên dữ liệu hiệu chỉnh riêng và giữ cố định khi đánh giá. Thời gian xử lý phần công việc tồn đọng sau khi kết thúc tải và cách tính công việc chưa hoàn tất phải giống nhau giữa các chính sách. Dữ liệu T/E chỉ được tính là hoàn tất khi backend xác nhận đã ghi nhận; công việc còn tồn đọng khi kết thúc thời gian xử lý bổ sung không được tính là thành công.

6.2 Các chính sách đối chứng

Đối chứng chính là chính sách `fair_queue`: phân bổ ngân sách theo max-min có trọng số, với trọng số lớp cố định dựa trên mật độ giá trị công việc (giá trị trên một đơn vị chi phí CPU). Chính sách này không điều chỉnh trọng số theo khoảng thiếu hụt, không trì hoãn tiếp nhận dữ liệu tại nút cảm biến và không áp dụng mức ngân sách tối thiểu theo thời hạn. Các đối chứng bổ sung gồm xử lý theo thứ tự đến trước, ưu tiên cố định, thời hạn sớm nhất trước, kích thước lô cố định, kích thước lô thích ứng, điều tiết lượng dữ liệu đầu vào và lựa chọn công việc theo mật độ giá trị. Một biến thể lấy cảm hứng từ BatchIT đại diện cho xử lý theo lô thích ứng; đây là hiện thực phục vụ so sánh trong đề tài, không phải bản triển khai chính thức của công trình đó.

Chính sách nghiên cứu được đánh giá theo ba cấu hình: chỉ điều chỉnh trọng số CPU, chỉ cho phép thay thế cập nhật LATEST, và kết hợp hai thành phần. Các biến thể có trì hoãn tiếp nhận dữ liệu tại nút cảm biến hoặc mức ngân sách tối thiểu theo thời hạn được phân tích riêng để xác định ảnh hưởng của từng quyết định thiết kế.

6.3 Tải đánh giá

Đánh giá mô phỏng sử dụng bốn tải tổng hợp đại diện cho các điều kiện vận hành khác nhau:

- **Tải gần mức ngân sách:** tổng nhu cầu xấp xỉ năng lực xử lý, dùng để đánh giá khả năng phục vụ khi tranh chấp chưa kéo dài.
- **Tải tăng đột biến:** lượng dữ liệu cảm biến, truy vấn và dữ liệu chờ truyền đồng thời tăng trong một khoảng thời gian, sau đó trở về mức thông thường.
- **Gián đoạn đường truyền lên:** năng lực đường truyền giảm còn 20% trong tám chu kỳ mô phỏng rồi phục hồi; theo dõi dữ liệu HISTORY tồn đọng, độ mới của trạng thái và thời gian xử lý lượng công việc tồn đọng.
- **Quá tải kéo dài:** tổng nhu cầu vượt năng lực trong một khoảng thời gian; đánh giá tỷ lệ hoàn tất, trễ hạn và lượng công việc tồn đọng, không giả định hệ thống có thể tránh mọi mất mát.

Các kết quả sơ bộ được lấy từ cùng một cấu hình có tải truyền dữ liệu đáng kể: một nửa công việc E được khai báo LATEST trong mô hình, lượng dữ liệu đưa vào hàng đợi truyền là 2 MiB mỗi chu kỳ, và ngân sách CPU thấp hơn nhu cầu đỉnh. Mỗi chính sách được chạy một lần với cùng chuỗi tải và cùng seed (giá trị khởi tạo ngẫu nhiên). Đánh giá xác nhận cần bổ sung nhiều chuỗi tải và nhiều lần lặp.

6.4 Chỉ số đánh giá

Chỉ số tổng hợp chính là `X̃`, được tính bằng trung bình tỷ lệ phục vụ đã chuẩn hóa của ba lớp T, E và Q: `s_k = V_k/V_k^off`, `X̃ = (s_T + s_E + s_Q)/3`. Các chỉ số bổ sung gồm tỷ lệ hoàn tất đúng hạn theo lớp, độ trễ p50/p99, lượng công việc tồn đọng tại nút cảm biến, gateway và đường truyền lên, chi phí CPU điều phối và sai số ước lượng nhu cầu. Với luồng LATEST, số cập nhật bị thay (`COALESCED`) được báo cáo tách biệt với số dữ liệu mất (`LOST`). Lớp C được đánh giá riêng theo độ trễ và tỷ lệ xác nhận lệnh; thời gian thu hồi ngân sách CPU được báo cáo như một phép đo của cơ chế, không phải bằng chứng bảo đảm thời gian thực. Khi trình bày thông lượng, cần nêu rõ giới hạn đến từ CPU, bộ ghi hay đường truyền lên.

6.5 Phạm vi đánh giá hiện tại

Mô phỏng được thực hiện trên bốn tải tổng hợp, với một lượt chạy cho mỗi cấu hình so sánh. Đường truyền dữ liệu từ ESP32-S3 qua gateway Jetson Nano tới backend TimescaleDB đã được tích hợp và kiểm tra; một số tham số chi phí của nút cảm biến và gateway cũng đã được đo trên thiết bị thật. Các kết quả này xác nhận tính khả thi của đường truyền dữ liệu và cung cấp tham số cho mô hình, nhưng chưa đánh giá hiệu quả của chính sách lập lịch trên phần cứng.

Nguyên mẫu hiện có một nút ESP32-S3. Việc so sánh chính sách trên nhiều nút vật lý, chạy lặp lại với nhiều giá trị khởi tạo ngẫu nhiên và đo đầy đủ tải truy vấn, truyền dữ liệu cùng lệnh điều khiển là các nội dung tiếp theo. Mô phỏng nhiều nút cảm biến logic là phép thử trong mô hình, không thay thế thí nghiệm trên các thiết bị vật lý.

6.6 Tiêu chí đánh giá

Chính sách được đánh giá dựa trên mức `X̃`, số dữ liệu `LOST`, số mẫu bị loại tại bộ đệm cảm biến, độ trễ và các vi phạm ràng buộc. Với LATEST, các bản cập nhật `COALESCED` phải được thống kê riêng, không tính là `LOST`; với HISTORY, cần kiểm tra tính đầy đủ và đúng thứ tự. Tải, cấu hình, giá trị khởi tạo ngẫu nhiên, số lần lặp và cách xử lý công việc tồn đọng sẽ được xác định trước các thí nghiệm xác nhận và áp dụng nhất quán cho mọi chính sách.

7. Kết quả sơ bộ và giới hạn

7.1 Đo tham số trên thiết bị thật

Trên gateway Jetson Nano với quy trình xử lý Go/SQLite, chi phí CPU cố định cho một lô được đo là `c_f = 158,25 µs`, chi phí biên mỗi mẫu là `c_m = 10,81 µs` (R² = 0,9997). Bộ ghi đạt khoảng 72.300 mẫu/giây trong cấu hình đo; độ trễ p99 của thao tác đồng bộ dữ liệu xuống thiết bị lưu trữ (fsync) là 220,8 ms với lô 50 mẫu. Trên một nút ESP32-S3, chi phí sinh mẫu đo được là 1,2882 µs/mẫu, đóng gói JSON là 32,55 µs/mẫu ở lô 100; độ trễ gửi thông điệp MQTT p50 là 2,097 ms và p95 là 2,720 ms. Các con số này phụ thuộc cấu hình thử nghiệm và chỉ được dùng để hiệu chỉnh mô phỏng, không phải kết quả đánh giá chính sách lập lịch trên thiết bị thật.

7.2 Kết quả mô phỏng sơ bộ

Bốn tải tổng hợp được đánh giá với cùng chuỗi tải và cùng cấu hình truyền dữ liệu; mỗi chính sách có một lượt chạy với giá trị khởi tạo ngẫu nhiên 7. Chỉ số `X̃` của chính sách đối chứng `fair_queue` (max-min có trọng số cố định theo mật độ giá trị công việc) lần lượt là 0,5679; 0,4685; 0,5004; và 0,4156 trên các tải gần mức ngân sách, tăng đột biến, gián đoạn đường truyền và quá tải kéo dài.

Khi chỉ bổ sung cơ chế thay thế cập nhật LATEST, `X̃` lần lượt là 0,6401; 0,5487; 0,5865; và 0,4906 — cao hơn đối chứng từ 7,2 đến 8,6 điểm phần trăm. Khi chỉ điều chỉnh trọng số theo khoảng thiếu hụt, các giá trị là 0,6482; 0,5191; 0,6125; và 0,4906 — cao hơn từ 5,1 đến 11,2 điểm phần trăm. Khi kết hợp cả hai thành phần, `X̃` lần lượt là 0,7519; 0,5846; 0,6703; và 0,5273 — cao hơn đối chứng từ 11,2 đến 18,4 điểm phần trăm. Số mẫu bị loại khỏi bộ đệm tại nút cảm biến do tràn hoặc quá hạn trong cấu hình kết hợp thấp hơn đối chứng ở cả bốn tải. Đây là kết quả mô phỏng sơ bộ; chưa có phân tích biến thiên qua nhiều lần lặp hoặc kiểm chứng chính sách trên hệ thống nhiều nút vật lý.

7.3 Giới hạn bằng chứng

Đường dữ liệu từ nút cảm biến thật qua gateway đến backend đã được tích hợp; tuy nhiên, phần cứng hiện chỉ gồm một nút và chưa có so sánh chính sách lập lịch trên nhiều nút vật lý. Các kết quả chính sách nêu trên đến từ mô phỏng, không thể diễn giải thành mức cải thiện đã được xác nhận trên phần cứng. Số đo chi phí truy vấn, truyền dữ liệu và điều phối còn hạn chế; kết quả cũng chỉ áp dụng cho các tải và cấu hình đã mô phỏng. Vì vậy, cần bổ sung các lần lặp với nhiều giá trị khởi tạo ngẫu nhiên, đánh giá đầy đủ trên nguyên mẫu và báo cáo độ biến thiên trước khi đưa ra kết luận rộng hơn.

8. Kế hoạch thực hiện

- **Hoàn thiện thiết kế và mô hình:** chốt đặc tả bộ lập lịch, tải đánh giá, đối chứng và cách tính chỉ số; đo bổ sung chi phí CPU, bộ ghi, truyền dữ liệu và xử lý truy vấn.
- **Đánh giá mô phỏng:** chạy nhiều giá trị khởi tạo ngẫu nhiên và nhiều lần lặp trên các tải tổng hợp; phân tích riêng tác động của xử lý LATEST, điều chỉnh trọng số và tổ hợp hai cơ chế. So sánh biến thể cho mượn và không cho mượn ngân sách C, đo thời gian từ lúc lệnh đến đến khi phần ngân sách đã cấp tạm thời được thu hồi hoàn toàn (`L_reclaim`), và báo cáo ảnh hưởng đến độ trễ lệnh. Giữ cố định tham số trước các lượt đánh giá xác nhận.
- **Đánh giá nguyên mẫu:** mở rộng từ một nút ESP32-S3 lên ít nhất ba nút vật lý; chạy cùng bộ tải và chính sách qua đường MQTT, gateway Jetson Nano và backend TimescaleDB. Đo tỷ lệ hoàn tất, độ trễ, lượng công việc tồn đọng, chi phí điều phối và `L_reclaim`; không diễn giải độ trễ quan sát được thành bảo đảm thời gian thực.
- **Phân tích và công bố:** đối chiếu kết quả mô phỏng với nguyên mẫu, nêu rõ giới hạn thiết bị và tải; hoàn thiện bài báo theo yêu cầu của hội nghị hoặc tạp chí phù hợp. Việc nộp và chấp nhận phụ thuộc kết quả đánh giá và lịch của nơi công bố.

9. Sản phẩm dự kiến

- Bộ mã nguồn gồm bộ lập lịch, môi trường mô phỏng, công cụ chạy thí nghiệm và hướng dẫn tái lập kết quả; mã nguồn dự kiến được lưu trữ tại `https://github.com/NAMKHANH145/CLOUD3-PAPER`.
- Nguyên mẫu gateway IoT chạy trên Jetson Nano, kết nối nút ESP32-S3 với backend TimescaleDB qua MQTT, có hàng đợi truyền dữ liệu bền vững và xác nhận sau khi backend ghi dữ liệu.
- Báo cáo thực nghiệm mô tả đầy đủ cấu hình, tải, chính sách đối chứng, số liệu mô phỏng và kết quả trên phần cứng. Kết luận về hiệu quả chính sách trên phần cứng chỉ được đưa ra sau khi hoàn thành đánh giá trên nhiều nút vật lý.
- Bản thảo bài báo khoa học về thiết kế, hiện thực và đánh giá bộ lập lịch. Việc lựa chọn nơi công bố sẽ căn cứ vào kết quả cuối cùng và phạm vi phù hợp.

10. Giới hạn nghiên cứu

Nghiên cứu tập trung vào một gateway, một quy trình lưu trữ và một tập tải có kiểm soát; kết quả không tự động khái quát cho thiết bị, cơ sở dữ liệu, giao diện mạng hoặc tải khác. Chi phí đo trên Go/SQLite, Jetson Nano, TCP và thẻ SD có thể khác với các triển khai khác. Chi phí truy vấn và truyền dữ liệu cần được đo đầy đủ hơn để đánh giá chính xác việc phân bổ tài nguyên. Phần cứng hiện có một nút ESP32-S3, nên các kết quả mô phỏng chưa chứng minh hiệu quả trên hệ thống nhiều nút vật lý. Hệ điều hành và các giao thức mạng được sử dụng không cung cấp bảo đảm thời gian thực cứng cho lệnh điều khiển. Đề tài không khẳng định hệ thống không mất dữ liệu trong mọi điều kiện; mọi tuyên bố về mất dữ liệu phải gắn với điều kiện tải đến, năng lực phục vụ và dung lượng bộ đệm đã kiểm chứng.

Phụ lục A — Ký hiệu

**Các lớp công việc:** T là tiếp nhận dữ liệu cảm biến; E là truyền dữ liệu; Q là xử lý truy vấn; C là lệnh điều khiển; X là chi phí điều phối.

**Ngân sách CPU:** `C_cpu` là tổng năng lực CPU, tính bằng lõi; `R_cmd` là ngân sách dành riêng cho C; `c_ctl` là chi phí điều phối trung bình; `P_opt = C_cpu − R_cmd − c_ctl` là ngân sách cơ sở dành cho T/E/Q. `b_C` là phần ngân sách C chưa sử dụng được cấp tạm thời và có thể thu hồi. Trong cấu hình cơ sở `b_C = 0`; trong biến thể cho mượn, `P = P_opt + b_C` là ngân sách khả dụng cho T/E/Q trong chu kỳ. Biến thể này chưa được đánh giá trong kết quả mô phỏng sơ bộ.

`T_epoch` là thời lượng một chu kỳ; `W_k` là công CPU ước tính của lớp `k`, tính bằng lõi·giây; `d_k = W_k/T_epoch` là nhu cầu CPU; `f_k` là phần ngân sách được cấp cho lớp; `w_k` là trọng số lớp; `θ` là hệ số chia chung. Nếu tổng nhu cầu vượt ngân sách, phân bổ theo max-min có trọng số: `f_k = min(d_k, w_k·θ)` với `Σf_k = P`; nếu không vượt, `f_k = d_k`. Với điều chỉnh theo khoảng thiếu hụt, `w_k ∝ (1 − s_k)`.

**Chi phí và năng lực:** `β` là số mẫu trong một lô; `c_f` là thời gian CPU cố định mỗi lô; `c_m` là thời gian CPU biên mỗi mẫu; `c(β) = c_f + β·c_m`. Số đo trên Jetson Nano: `c_f = 158,25 µs`, `c_m = 10,81 µs`. `s_f` và `s_m` lần lượt là thời gian cố định mỗi lô và thời gian biên mỗi mẫu của bộ ghi; `X_writer = (T_epoch − s_f)/(T_epoch·s_m)`. `R_up` là tốc độ đường truyền lên; `b_sample` là kích thước mẫu; `X_cpu(β) = f_T/(c_f/β + c_m)`; `X_cap(β) = min(X_cpu(β), X_writer, R_up/b_sample)`.

**Chỉ số và trạng thái:** `V_k` là giá trị hoàn tất đúng hạn của lớp `k`; `V_k^off` là giá trị được đưa vào tải; `s_k = V_k/V_k^off`; `X̃ = (s_T + s_E + s_Q)/3`. `COALESCED` là số bản LATEST chưa gửi bị thay thế theo ngữ nghĩa ứng dụng; đây không phải dữ liệu mất. `LOST` là trạng thái dữ liệu không thể hoàn tất được ghi nhận riêng trong mô phỏng. Số mẫu bị loại khỏi bộ đệm nút cảm biến do tràn hoặc quá hạn (`NodeDropped`) là một phép đếm riêng, không đồng nhất với `COALESCED` hay số công việc `LOST` đầu-cuối.

Phụ lục B — Số đo bổ sung

B.1 Đo trên nút cảm biến và gateway

Trên một nút ESP32-S3, tốc độ phát đo được là 71,89 mẫu/giây với tần số lấy mẫu 100 Hz và lô 10 mẫu; ở cấu hình lô 100 mẫu, tốc độ đạt 536,86 mẫu/giây. Chi phí sinh mẫu là 1,2882 µs/mẫu; đóng gói JSON ở cấu hình lô 100 mẫu là 32,55 µs/mẫu. Độ trễ gửi thông điệp MQTT p50 là 2,097 ms và p95 là 2,720 ms. Các kết quả này mô tả một thiết bị và cấu hình thử nghiệm.

Trên gateway Jetson Nano, chi phí xử lý theo lô và năng lực bộ ghi được đo như trình bày tại Mục 4.1. Các số đo được dùng làm tham số mô phỏng; chưa có phép đo so sánh chính sách lập lịch trên nhiều nút vật lý.

B.2 Tích hợp đường dữ liệu

Đường truyền từ gateway Jetson Nano qua MQTT có TLS tới backend TimescaleDB đã được kiểm tra. Trong một lượt kiểm tra tích hợp, gateway nhận xác nhận cho 22 lô; backend ghi nhận 233 bản dữ liệu cảm biến và 24 thông điệp đã xử lý. Đây là kiểm tra chức năng của đường dữ liệu, không phải phép đo hiệu quả của chính sách lập lịch. Trong một số lượt chạy nguyên mẫu, độ trễ liên quan đến xử lý lệnh C được ghi nhận từ dưới 1 ms ở tải thấp đến khoảng 1,2 giây khi có tranh chấp. Đây là các quan sát sơ bộ, chưa phải phép đo đầy đủ của `L_reclaim`; cần xác định rõ mốc bắt đầu và kết thúc, đồng thời đo phân bố và ảnh hưởng đến độ trễ lệnh.

B.3 Tái lập kết quả

Mã nguồn mô phỏng, nguyên mẫu và các hướng dẫn chạy thí nghiệm được lưu tại `https://github.com/NAMKHANH145/CLOUD3-PAPER`. Kết quả mô phỏng trong đề cương được tạo với seed 7 (giá trị khởi tạo ngẫu nhiên) và bốn tải tổng hợp; trước khi rút ra kết luận rộng hơn cần công bố đầy đủ cấu hình, bổ sung nhiều lần lặp và báo cáo độ biến thiên.
