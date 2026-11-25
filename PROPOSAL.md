Proposal: Backlog-Aware CPU Scheduling for Telemetry, Egress, and Query Workloads on IoT Gateways

Mô tả đề tài: Nghiên cứu cách gateway IoT phân chia năng lực CPU giữa ba nhóm công việc — nhận dữ liệu cảm biến (T), gửi dữ liệu lên cloud (E) và xử lý truy vấn (Q) — dựa trên lượng công việc đang chờ (backlog) và deadline của từng lớp, kèm việc hiện thực và đánh giá trên testbed ESP32–Jetson–backend.

Loại tài liệu: Đề cương nghiên cứu
Trạng thái: Đề xuất phương pháp và kế hoạch đánh giá; đã cập nhật theo kết quả kiểm thử M1/M2 và một phần M3 (xem Phụ lục B)

Tóm tắt đề xuất

Gateway IoT công nghiệp là máy tính nhỏ có số lõi CPU và bộ nhớ hạn chế, không thể mở rộng năng lực khi tải tăng. Trên cùng một gateway, CPU phải phục vụ đồng thời: nhận dữ liệu từ node (T), gửi dữ liệu lên cloud (E), xử lý truy vấn (Q), chuyển lệnh điều khiển (C) và vận hành chính scheduler (X). Các công việc này có deadline và khả năng trì hoãn khác nhau.

Trì hoãn không làm công việc biến mất: dữ liệu dồn tại node hoặc gateway sẽ quay lại thành đợt xử lý lớn hơn, deadline gần hơn, có thể cần nhiều batch. Vì vậy quyết định "xử lý ngay hay trì hoãn" phải tính cả chi phí hoàn trả, không xem trì hoãn là CPU tiết kiệm được. Ngoài ra, tăng batch hay cấp thêm CPU không giúp gì khi nút thắt nằm ở bộ ghi, bộ đệm hay uplink; nên các giới hạn này được theo dõi riêng.

> **Cập nhật kết quả cuối (xem `ARCHITECTURE-PAPER.md §9.29–§9.30`):** hai dòng dưới là thiết kế ban đầu. Sau đánh giá, cơ chế **lease/sàn hạn bị bác bỏ**; đóng góp 2 được định nghĩa lại thành **cấp phát nhận biết ngữ nghĩa luồng (LATEST/coalesce)**, đạt win strict +7,2–8,6 pp `X̃` so với fair queue. Đóng góp 3 (lease) vẫn ở mức thiết kế, chưa được ủng hộ. Các số đo Jetson và node thật vẫn giữ nguyên.

Đề tài có hai đóng góp chính (đã cập nhật theo kết quả):

- **Semantics-aware CPU scheduler:** mỗi epoch ước lượng cầu T/E/Q và chia ngân sách bằng weighted max-min. Trên các luồng E khai báo `LATEST`, bản cũ chưa gửi có thể bị thay bởi bản mới; phần bị thay đếm riêng là `COALESCED`, không phải `LOST`, và không nằm trong giá trị được chào. Cơ chế này vượt fair-queue 7,2–8,6 pp `X̃` trên bốn workload đã đăng ký. Lease nguồn và sàn hạn đã thử nhưng bị bác bỏ vì làm giảm `X̃`.
- **Prototype và đo lường thực nghiệm:** firmware ESP32-S3 phát MQTT thật (có `state_version` lưu NVS, tăng xuyên reboot), gateway Go chạy trên Jetson Nano với outbox SQLite bền, và backend thật `TVTIT/project1_iot_server` + TimescaleDB ACK sau commit; stub chỉ là bước trung gian trước khi nối backend thật. Chi phí c_f/c_m/s_f/s_m và tham số node được đo trên thiết bị thật và đưa ngược vào simulator. Mới chỉ có 1 ESP32 thật, nên M5 chưa được đánh giá trên phần cứng; quy mô lớn hơn là replay node logic, không phải node vật lý.

Đánh giá gồm hai phần: kiểm tra thuật toán bằng test nhỏ, sau đó chạy thử nghiệm chính trên testbed với workload đại diện (burst đồng thời, uplink gián đoạn rồi phục hồi; quá tải kéo dài làm stress test phụ). Kết quả được báo cáo theo từng lớp: tỷ lệ hoàn tất đúng hạn, độ trễ, backlog và overhead CPU của scheduler.

1. Bối cảnh

1.1 Bài toán thực tế

Gateway là điểm trung chuyển giữa nhiều node cảm biến và cloud; thiết bị tham chiếu Jetson Nano 4 nhân, lưu trữ SD, không có autoscaling để hấp thụ burst.

- Telemetry ingest (T): nhận thông điệp từ node, kiểm tra định dạng và nguồn gửi, khử trùng lặp, chuyển đổi và ghi vào CSDL gateway. Một số chi phí cố định, ví dụ mở transaction ghi, có thể được chia sẻ cho nhiều bản ghi nếu xử lý theo batch.
- Egress (E): đọc dữ liệu đã lưu, đóng gói, gửi qua uplink và xử lý ACK. Gồm hai loại theo ngữ nghĩa khai báo: history (giữ đầy đủ, đúng thứ tự; được trì hoãn nhưng không bị bỏ) và trạng thái mới nhất (bản cũ chưa gửi có thể được thay khi ứng dụng chỉ cần trạng thái hiện tại). Dữ liệu đã gửi chưa chắc được cloud lưu bền; điều đó phụ thuộc ý nghĩa của ACK.
- Query (Q): truy vấn đọc, lọc hoặc tổng hợp dữ liệu gateway theo yêu cầu từ cloud. Chi phí biến thiên theo phạm vi; đề tài giới hạn ở các dạng query đại diện.
- Command (C): lệnh điều khiển từ cloud tới node, có thời hạn sử dụng. C được xử lý bằng ngân sách CPU riêng, không âm thầm bị bỏ để cứu telemetry.
- Control/backpressure (X): CPU của scheduler và các thông điệp điều phối (lease, credit, backpressure), được tính là overhead của hệ thống.

Telemetry đã ghi bền tại gateway trở thành dữ liệu chờ egress; query đọc cùng kho dữ liệu đó — backlog tích lũy ở một tầng ảnh hưởng trực tiếp các tầng còn lại. Bài toán không chỉ là tối đa số mẫu mỗi giây: cần đánh giá cả công việc hoàn tất, thời gian chờ, dữ liệu tồn đọng và mức sử dụng các tài nguyên liên quan.

1.2. Khi nào cần cơ chế điều phối CPU?

Khi gateway còn CPU rảnh, các công việc được xử lý ngay khi đến; FIFO hay các chính sách đơn giản cho kết quả tương đương. Nhu cầu điều phối xuất hiện khi nhiều công việc cần CPU cùng lúc nhưng gateway không thể xử lý tất cả ngay. Tình trạng tranh chấp xuất hiện trong hai tình huống chính:

- Burst đồng thời: nhiều node gửi telemetry trong khi query cần đọc hoặc tổng hợp dữ liệu và gateway còn dữ liệu egress đang chờ. Các lớp T, E và Q cùng cần CPU; scheduler cần phân bổ sao cho backlog và độ trễ không tăng quá mức ở một lớp.
- Uplink bị gián đoạn rồi phục hồi: trong thời gian mất kết nối, dữ liệu egress tích lũy tại gateway. Khi kết nối phục hồi, gateway vừa xả backlog vừa tiếp nhận telemetry mới và xử lý query. Nếu uplink là nút thắt thì cấp thêm CPU cho E không tự làm mạng truyền nhanh hơn; nhưng nếu các công việc cùng tranh CPU, cách lập lịch ảnh hưởng đến tốc độ giải phóng backlog.

Những tình huống trên không đồng nghĩa vấn đề chắc chắn nằm ở CPU: cần ghi nhận mức sử dụng CPU cùng backlog, năng lực ghi và trạng thái uplink để xác định tài nguyên nào đang giới hạn. Đánh giá chính tạo tranh chấp bằng cách tăng tải trên cấu hình gateway mục tiêu; thí nghiệm giảm số lõi CPU chỉ là phân tích độ nhạy phụ, không thay cho đánh giá chính.

1.3 Vì sao chỉ tăng kích thước batch là chưa đủ?

Gom nhiều mẫu vào một batch có thể giảm một số chi phí cố định gắn với mỗi batch, chẳng hạn chi phí mở transaction hoặc xử lý header, tùy pipeline thực tế. Tuy nhiên, các thao tác thực hiện cho từng mẫu như kiểm tra, mã hóa và bind dữ liệu vẫn còn. Batch quá lớn cũng làm mẫu cũ phải chờ lâu hơn và có thể tạo một đợt xử lý lớn khi dữ liệu được xử lý trở lại. Vì vậy, batching không thay thế việc phân bổ CPU giữa các lớp, cũng không loại bỏ giới hạn của writer, uplink hay buffer.

1.4 Vì sao ưu tiên command cũng chưa đủ?

Bảo vệ command là cần thiết nhưng chỉ giải quyết một phần bài toán. Sau khi dành ngân sách CPU cho command, gateway vẫn cần phân chia phần CPU còn lại giữa ingest, egress và query. Một thứ tự ưu tiên cố định có thể khiến một nhóm phải chờ lâu nếu các nhóm khác liên tục có việc; việc phân bổ cũng cần xét lượng công việc đang chờ và deadline.

Đề tài xử lý command (C) riêng với bài toán lập lịch chính: dành ngân sách CPU cho C, tính overhead điều phối (X), rồi phân bổ phần còn lại cho telemetry (T), egress (E) và query (Q). Khi C chưa dùng hết ngân sách, phần CPU rảnh có thể được T/E/Q mượn qua các grant có thể thu hồi. Khi command đến, scheduler ngừng cấp grant mới và thu hồi phần đã cấp nhưng chưa sử dụng; công CPU đã tiêu không thể thu hồi. Công việc đang chạy dừng tại safe point gần nhất. Độ trễ thu hồi và ảnh hưởng đến deadline của command sẽ được đo trong các workload thử nghiệm. Việc dành ngân sách riêng và cho mượn phần rảnh không tự bảo đảm command hoàn tất đúng hạn.

2. Mục tiêu

2.1 Mục tiêu tổng quát

Thiết kế và đánh giá một cơ chế lập lịch CPU theo epoch cho gateway IoT có năng lực cố định, tập trung vào hai mục tiêu:

- Lập lịch nhận biết backlog: ước lượng công việc đang chờ và nhu cầu CPU của T, E, Q để phân bổ ngân sách; khi trì hoãn công việc, xét deadline, dung lượng buffer và lượng backlog có thể phát sinh khi xử lý trở lại. Việc xử lý E tuân theo ngữ nghĩa dữ liệu: history được giữ đầy đủ, đúng thứ tự; trạng thái mới nhất chỉ được thay thế khi ứng dụng cho phép.
- Hiện thực và đánh giá trên prototype: tích hợp scheduler vào hệ thống ESP32–Jetson Nano–backend. C được bảo vệ bằng ngân sách CPU riêng; phần rảnh có thể được T/E/Q mượn qua grant có thể thu hồi. Đo độ trễ thu hồi và ảnh hưởng đến command, không xem cơ chế này là bảo đảm deadline cứng.

Đánh giá tập trung vào một số baseline và workload đại diện đã xác định trước. Kết quả được báo cáo theo từng lớp, gồm công việc hoàn tất, độ trễ, backlog và CPU overhead của scheduler; writer, SRAM, ledger và uplink được theo dõi như các ràng buộc của hệ thống.

2.2 Tổng quan nghiên cứu liên quan

Điện toán biên và quản lý tài nguyên

Các nghiên cứu về quản lý tài nguyên điện toán biên thường xét việc phân bổ tác vụ, CPU, băng thông hoặc năng lượng giữa nhiều thiết bị và máy chủ edge. Các khảo sát của Luo và cộng sự, Zhang và Debroy hệ thống hóa các hướng nghiên cứu này [1], [2]. Những công trình liên quan gồm INVAR về cấp phát tài nguyên và lập lịch workload tại edge [3], nghiên cứu của Vu và cộng sự về công bằng tỷ lệ trong hệ thống edge hợp tác [4], EdgeCore về điều phối đa tenant có xét phụ thuộc tài nguyên [5], và Tango về triển khai đồng thời các dịch vụ latency-critical và best-effort trên edge cloud [6].

Các công trình này là nền tảng tham khảo về quản lý tài nguyên edge, nhưng khác với phạm vi đề tài ở kiến trúc và đơn vị lập lịch. Đề tài tập trung vào một gateway có CPU hữu hạn: telemetry T phát sinh tại node rồi được gửi đến gateway; gateway quyết định xử lý ngay hay trì hoãn trong giới hạn cho phép. T, egress E và query Q cùng sử dụng tài nguyên gateway, nên backlog và nhu cầu xử lý của chúng cần được xét khi phân bổ CPU. Command C có ngân sách được bảo vệ; phần rảnh có thể được T/E/Q mượn qua grant có thể thu hồi khi command đến. Cơ chế này sẽ được đánh giá thực nghiệm và không mặc nhiên bảo đảm command hoàn tất đúng deadline.

Lập lịch deadline, admission và công bằng

Một nghiên cứu về hệ thống serverless trên nhiều edge node kết hợp lựa chọn nơi thực thi với cấp phát băng thông để xử lý công việc có deadline [7]. Bouncer tập trung vào query, dùng ước lượng thời gian phản hồi để quyết định nhận hoặc từ chối truy vấn theo SLO [8]. Các công trình này là tài liệu tham khảo cho việc xử lý deadline và admission, nhưng không trực tiếp giải quyết phân bổ CPU giữa T, E và Q trên một gateway đơn. Chúng cũng không mặc nhiên được dùng làm baseline; các baseline thực nghiệm sẽ được chọn và mô tả riêng trong phần đánh giá. A²FQ nghiên cứu chia sẻ công bằng băng thông trên switch có bộ nhớ dùng chung [9].

Công bằng phụ thuộc vào loại tài nguyên được chia: chia băng thông công bằng không đồng nghĩa với chia CPU công bằng. Trong đề tài, T, E và Q có chi phí xử lý khác nhau, còn hiệu năng đầu-cuối có thể bị giới hạn bởi writer, buffer hoặc uplink. Command C được bảo vệ bằng ngân sách CPU riêng, không quy đổi thành utility của T/E/Q. Khi phần ngân sách C đang rảnh, T/E/Q có thể mượn qua các grant có thể thu hồi. Khi command đến, scheduler ngừng cấp grant mới và thu hồi phần đã cấp nhưng chưa sử dụng; công việc đang chạy dừng tại safe point gần nhất. Độ trễ thu hồi và ảnh hưởng đến command sẽ được đo thực nghiệm. Cơ chế này không được xem là bảo đảm deadline cứng. Overhead CPU của scheduler và thông điệp điều khiển X cũng được tính vào chi phí hệ thống.

Batching và xử lý luồng dữ liệu tại edge

BatchIT nghiên cứu batching thích ứng cho workload IoT tại edge, có xét năng lực xử lý, tốc độ đến và yêu cầu độ trễ [10]. Beaver nghiên cứu lập lịch và bố trí topology xử lý luồng trên nhiều edge node [11].

Các công trình này cho thấy batching và lập lịch theo deadline đã được nghiên cứu. Khác với các hướng trên, đề tài tập trung vào một gateway có CPU hữu hạn, nơi telemetry T, egress E và query Q cùng tạo backlog và tranh chấp CPU. Câu hỏi chính là liệu việc phân bổ CPU dựa trên nhu cầu và backlog, đồng thời xét giới hạn trì hoãn, có cải thiện kết quả so với các baseline phù hợp hay không. C được giữ như một lớp có ngân sách được bảo vệ; phần rảnh có thể được T/E/Q mượn rồi thu hồi khi command đến. Cơ chế này là một phần của thiết kế hệ thống và sẽ được đánh giá về overhead, độ trễ thu hồi và ảnh hưởng đến command; không được xem là bảo đảm deadline cứng. Phần so sánh thực nghiệm dùng các baseline có thể hiện thực trên cùng testbed, ví dụ batching tĩnh và batching thích ứng; không cam kết triển khai lại toàn bộ BatchIT trừ khi chọn nó làm baseline.

MQTT, overload control và điều tiết hàng đợi

Các nghiên cứu về MQTT cloud-edge xem xét lịch thông điệp, phân bổ bộ nhớ broker và độ trễ truyền trong các cấu hình triển khai khác nhau [12], [13]. Các nghiên cứu về overload control như TopFull, Rajomon và DRACO tập trung vào admission, rate limiting hoặc loại bỏ request trong hệ thống microservices nhiều tầng [14]–[16]. Ở cấp gateway và mạng, các nghiên cứu khác điều tiết hàng đợi gói, ổn định tải hoặc kiểm soát thời điểm phục vụ [17]–[20].

Các hướng này là tài liệu tham khảo cho điều tiết tải và quản lý hàng đợi, nhưng không trực tiếp giải quyết việc phân bổ CPU giữa T, E và Q trên một gateway đơn. Backpressure có thể hạn chế lượng công việc mới đến, nhưng không làm biến mất công việc đã tồn đọng: telemetry bị trì hoãn vẫn chiếm buffer tại node; history egress vẫn cần được giữ ở gateway cho tới khi gửi và được xác nhận theo yêu cầu. Vì vậy, đề tài xem xét backlog tại các vị trí khác nhau và đo ảnh hưởng của việc trì hoãn đến độ trễ, dung lượng buffer và lượng công việc hoàn tất. Chi phí CPU của hoạt động điều phối cũng được tính vào overhead của scheduler.

Hàng đợi, ổn định và các giới hạn tài nguyên

INVAR và Han cùng cộng sự sử dụng mô hình hàng đợi để nghiên cứu lập lịch hoặc điều khiển tải trong hệ thống edge/MEC [3], [21]. Các nghiên cứu này cung cấp cách nhìn về lượng công việc đến, năng lực phục vụ và thời gian chờ; tuy nhiên, hiệu năng của gateway cụ thể vẫn cần được kiểm tra thực nghiệm.

Trong hệ thống này, dữ liệu có thể chờ tại node, trong kho gateway hoặc writer, trong hàng đợi uplink, hay trong trạng thái đã gửi nhưng chưa nhận ACK. Việc xác định backlog đang nằm ở đâu giúp phân biệt nghẽn CPU với nghẽn writer, bộ nhớ hoặc uplink. Vì vậy, các tài nguyên này sẽ được đo riêng; cấp thêm CPU không được giả định là sẽ cải thiện tốc độ hoàn tất nếu tài nguyên khác đang giới hạn hệ thống.

History, trạng thái mới nhất và độ mới dữ liệu

Age of Information (AoI) đo độ tuổi của bản cập nhật mới nhất đã tới đích; đây là mục tiêu khác với throughput và việc bảo toàn toàn bộ lịch sử [26]. Các nghiên cứu áp dụng AoI cho lập lịch và xử lý tại edge, bao gồm các trường hợp có query hoặc cập nhật trạng thái [22]–[25].

AoI phù hợp khi ứng dụng cần trạng thái mới nhất kịp thời, nhưng không thay thế yêu cầu lưu history. Nếu ứng dụng cần mọi lần đo để phân tích hoặc tái dựng diễn biến, không được bỏ bản cũ chỉ vì đã có bản mới hơn. Chỉ được gộp các bản cập nhật chưa gửi khi luồng được khai báo là trạng thái mới nhất và ngữ nghĩa ứng dụng cho phép. AoI cũng không đo tính đầy đủ của history hay xác nhận cloud đã lưu dữ liệu; các yêu cầu đó cần được đánh giá riêng.

Research gap

Các nghiên cứu trước đã xem xét riêng nhiều vấn đề liên quan, như phân bổ tài nguyên edge [1]–[6], lập lịch theo deadline và admission query [7], [8], batching [10], [11], overload control và quản lý hàng đợi [14]–[21], cũng như AoI và độ mới dữ liệu [22]–[26]. Tuy nhiên, các công trình này khác nhau về kiến trúc và mục tiêu; từ đó chưa thể kết luận chính sách nào phù hợp cho một gateway đơn có các pipeline cùng dùng CPU.

Đề tài tập trung kiểm tra liệu một scheduler nhận biết lượng công việc đang chờ có thể phân bổ CPU giữa telemetry T, egress E và query Q hiệu quả hơn các baseline phù hợp trên gateway CPU hữu hạn hay không. Command C được bảo vệ bằng ngân sách riêng, phần rảnh có thể được các lớp khác mượn rồi thu hồi; overhead điều phối X cũng được tính đến. Writer, buffer và uplink được theo dõi để xác định khi nào chúng giới hạn hiệu năng thay vì CPU. Đây là câu hỏi cần kiểm chứng thực nghiệm, không phải khẳng định rằng chưa có nghiên cứu nào kết hợp các yếu tố này; nếu baseline đạt kết quả tương đương hoặc workload bị giới hạn chủ yếu bởi tài nguyên khác, kết luận sẽ được giới hạn tương ứng.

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

3.1. Ba lớp được lập lịch, một lớp được bảo vệ và overhead

Hệ thống gồm ba lớp công việc được scheduler tối ưu: T, E và Q; một lớp được bảo vệ là C; và overhead X của scheduler. Overhead được trừ khỏi ngân sách tài nguyên trước khi phân bổ cho các lớp công việc. Mỗi epoch, scheduler ước lượng nhu cầu CPU của T, E và Q rồi chia ngân sách khả dụng giữa ba lớp theo mức cầu và backlog. Nếu thiếu CPU, scheduler điều chỉnh phần chia để ưu tiên các công việc có deadline mà nếu không xử lý trong epoch đó sẽ chắc chắn bị trễ; nếu không thể đáp ứng tất cả deadline thì ghi nhận epoch bất khả thi, không đảm bảo mọi hạn đều được thực thi.

T – Telemetry từ node vào gateway: Trong phần CPU dành cho T, scheduler cân nhắc từng node: xử lý telemetry ngay hay hoãn bằng lease để gom thành batch lớn hơn. Quyết định này xét lợi ích khi hoàn tất đúng hạn, chi phí CPU, thời gian còn lại đến deadline, lượng dữ liệu đang chờ và dung lượng SRAM còn trống tại node. Hoãn chỉ có lợi nếu tiết kiệm được chi phí xử lý mà không làm tăng quá mức rủi ro trễ hạn, backlog hoặc chi phí xử lý dồn ở epoch sau. Lease bị giới hạn bởi cả deadline lẫn dung lượng node. Khi chọn giữa các công việc đủ điều kiện, scheduler ưu tiên lợi ích biên trên mỗi đơn vị CPU; nếu bằng nhau thì chọn công việc có deadline sớm hơn. Job không vừa ngân sách thì được tách nếu phù hợp, hoặc hoãn; scheduler không bỏ qua nó chỉ để chọn một job dễ dàng hơn phía sau.

E – History và trạng thái từ gateway lên cloud: Scheduler xử lý hai loại dữ liệu theo ngữ nghĩa riêng. Mỗi luồng cần được khai báo là history hoặc trạng thái mới nhất; nếu ứng dụng cần lưu các thay đổi trung gian thì phải xem là history.

History: Gửi theo thứ tự, từ các bản ghi cũ nhất trước. Khi uplink bận, có thể trì hoãn gửi nhưng phải giữ dữ liệu trong kho; không gộp hoặc bỏ bản ghi trong phạm vi cam kết.

Twin/state: Giữ bản mới nhất theo từng khóa trạng thái. Khi có bản cập nhật mới, bản cũ chưa gửi có thể được thay thế nếu ứng dụng chỉ cần trạng thái hiện tại. Việc ưu tiên độ mới của state khi phân bổ uplink phải được thiết kế sao cho history vẫn tiếp tục được gửi, không bị chờ vô hạn. Hai loại dữ liệu nên đi qua các làn riêng để không làm sai thứ tự history.

Q – Query trên dữ liệu gateway: Khi query đến, scheduler ước lượng chi phí CPU dựa trên kế hoạch truy vấn và lượng dữ liệu cần quét. Sau đó, query được xét trong ngân sách dành cho Q; khi có nhiều query, scheduler ưu tiên theo deadline sớm hơn. Nếu query vừa ngân sách còn lại, scheduler cho chạy. Nếu không vừa, scheduler để query chờ đến deadline, chia nhỏ theo khoảng thời gian nếu việc đó giữ nguyên ý nghĩa kết quả, hoặc từ chối kèm lý do. Prototype chỉ hỗ trợ một số dạng query đại diện. Chi phí thực tế được dùng để hiệu chỉnh ước lượng cho các query tiếp theo.

C – Command từ cloud tới node: Sau khi trừ overhead của scheduler, một phần CPU được dành riêng cho command trước khi phần còn lại được chia cho T, E và Q. Khi C chưa dùng hết suất này, phần rảnh có thể được T/E/Q mượn theo các grant có thể thu hồi. Khi command đến, scheduler ngừng cấp grant mới và thu hồi phần CPU đã cho mượn nhưng chưa sử dụng; phần CPU đã tiêu thì không thể thu hồi lại. Công việc đang chạy dừng tại safe point gần nhất, nên độ trễ thu hồi cần được đo và cơ chế này không đồng nghĩa với bảo đảm thời gian thực. Scheduler không âm thầm bỏ command: command quá hạn không được thực thi muộn, còn command vượt envelope được từ chối tường minh kèm lý do và thời điểm có thể thử lại.

X – Control/backpressure của scheduler: Chi phí X gồm CPU dùng để theo dõi tải, phân bổ ngân sách và tạo hoặc xử lý thông điệp điều khiển như lease, credit và backpressure. Khi bắt đầu epoch, scheduler dùng ước lượng overhead từ các epoch trước để tính ngân sách khả dụng; cuối epoch đo CPU thực tế của X để cập nhật ước lượng cho epoch tiếp theo. CPU xử lý telemetry, egress và query được tính vào T, E và Q tương ứng, không tính lặp vào X. Lưu lượng mạng do thông điệp điều khiển tạo ra được theo dõi riêng.

3.2. Mô hình hai lớp

Scheduler hoạt động theo từng epoch - một khoảng thời gian cố định. Mỗi epoch gồm hai bước liên tiếp: Lớp 1 chia ngân sách CPU cho T/E/Q, sau đó Lớp 2 quyết định cụ thể công việc nào được chạy, trì hoãn hoặc từ chối. Đây là hai bước của cùng một vòng điều phối, không phải hai scheduler độc lập.

Lớp 1 - Ước lượng nhu cầu và phân bổ CPU theo lớp

Mục tiêu của Lớp 1 là tạo quota CPU cho telemetry T, egress E và query Q. Quota được tính theo đơn vị core; lượng công việc cần xử lý được tính theo core·s trong một epoch.

Bước 1 - Thu thập trạng thái đầu epoch. Scheduler cập nhật lượng công việc đang chờ của từng lớp:

W_T, W_E, W_Q: lượng công ước tính cần xử lý trong epoch, đơn vị core·s.
W_k^urgent: phần công việc của lớp k sẽ chắc chắn lỡ hạn nếu không được phục vụ trong epoch này.
Trong đó, k là ký hiệu đại diện cho một trong ba lớp công việc T, E hoặc Q.
Starv_k: số epoch liên tiếp lớp k không nhận được dịch vụ.

Các ước lượng được lấy từ backlog, công việc mới đến và chi phí xử lý đã đo hoặc ước lượng. Vì chúng có thể sai, scheduler cần ghi lại sai số giữa cầu dự đoán và công việc thực tế.

Bước 2 - Tính ngân sách dành cho T/E/Q. Trước khi chia CPU, scheduler trừ phần dành riêng cho command C và chi phí điều phối X khỏi tổng CPU. Chi phí X được dùng để lập ngân sách là ước lượng từ các epoch trước, không phải số đo thực tế của epoch đang xét. Phần CPU còn lại là P_opt. Nếu một phần suất C đang rảnh được cho mượn trong epoch này, ngân sách khả dụng cho T/E/Q là:

P = P_opt + b_C

Trong đó b_C chỉ là phần suất C rảnh được cấp mượn; nó không lấy CPU từ quota của lớp T, E hoặc Q. Quota của mỗi lớp có thể gồm hai phần: phần cơ bản và phần mượn từ C, được đánh dấu riêng; khi command đến, chỉ phần mượn chưa sử dụng bị thu hồi, còn công đã tiêu không lấy lại được. Việc đặt trước và cho mượn CPU cho C không bảo đảm deadline cho C.

Bước 3 - Đổi lượng công việc thành mức cần CPU. Với mỗi lớp, mức cầu quy đổi sang công suất CPU là:

d_k = W_k / T_epoch

W_k: công việc cần xử lý, đo bằng core·giây.
T_epoch: thời lượng epoch, đo bằng giây.
d_k: mức CPU cần, đo bằng core.

Nếu tổng mức cầu không vượt ngân sách:

Σ d_k ≤ P

scheduler cấp cho mỗi lớp đúng bằng nhu cầu ước tính d_k. Không cần cắt quota hoặc tạo tranh chấp giả; phần CPU chưa cần dùng được giữ lại thay vì buộc các lớp phải tranh nhau.

Bước 4 - Nếu cầu vượt cung, chia theo weighted max-min. Khi:

Σ d_k > P

Scheduler chia ngân sách giữa các lớp theo weighted max-min:

f_k = min(d_k, w_k · θ)

d_k: CPU lớp đó cần để xử lý hết việc đang có.
w_k: trọng số ưu tiên của lớp (chữ thường, khác với lượng công việc W_k).
θ: mức chia chung, được chọn sao cho tổng quota bằng ngân sách P.
f_k: CPU lớp đó thực sự được cấp.

Mỗi lớp nhận CPU theo trọng số của mình, nhưng không được cấp nhiều hơn nhu cầu ước tính. Lớp nào đã đủ quota để xử lý hết phần việc của mình thì không nhận thêm; phần ngân sách dư được chia lại cho các lớp còn thiếu. Trọng số phải được định nghĩa rõ và giữ nhất quán giữa các lần chạy; nếu thay đổi trọng số theo workload thì kết quả so sánh cũng có thể thay đổi.

Ví dụ: T, E, Q lần lượt cần 0,8, 0,6, 0,2 core. Tổng ngân sách là 1,2 core. Chọn trọng số T:E:Q là 2:1:1. Q chỉ cần 0,2 core, nên cấp đủ 0,2; phần còn lại chia cho T và E theo tỷ lệ 2:1:

T nhận khoảng 0,67 core; E nhận khoảng 0,33 core; Q nhận 0,20 core.

Tổng 1,2 core. T và E chưa được cấp đủ theo nhu cầu vì ngân sách có hạn; Q được cấp đủ vì nhu cầu của Q thấp hơn phần chia theo trọng số.

Bước 5 - Điều chỉnh quota cho công việc sắp hết hạn. Chia theo trọng số chưa xét deadline. Vì vậy scheduler xác định mức quota sàn cho công việc khẩn cấp của từng lớp:

f_k^min = W_k^urgent / T_epoch

Nếu f_k thấp hơn sàn này, scheduler tăng quota của lớp đó bằng cách lấy phần dư từ các lớp đang được cấp cao hơn sàn của chúng. Sàn này không đảm bảo rằng deadline sẽ được đáp ứng; nó chỉ là quy tắc phân bổ. Nếu tổng các sàn lớn hơn ngân sách:

Σ f_k^min > P

thì các nhu cầu khẩn cấp không thể cùng được đáp ứng với ngân sách hiện có. Scheduler thu nhỏ các sàn theo tỷ lệ, đánh dấu epoch là bất khả thi về deadline và ghi rõ lớp nào bị ảnh hưởng, thay vì báo rằng tất cả deadline bảo đảm.

Bước 6 - Kiểm tra starvation. Sau khi xét deadline, scheduler kiểm tra Starv_k. Nếu một lớp còn việc chờ và đã không nhận dịch vụ trong ít nhất S_max epoch, scheduler cố gắng cấp cho lớp đó một phần sàn tối thiểu:

f_k ≥ min(d_k, ε · P_opt)

f_k: quota CPU tối thiểu của lớp k, đơn vị core.
ε: tỷ lệ nhỏ, không có đơn vị, dùng để đặt mức sàn.
P_opt: ngân sách CPU đang đem chia cho T/E/Q, đơn vị core.

Sàn chỉ áp dụng cho lớp còn việc chờ và không cấp vượt nhu cầu của lớp. Phần tăng thêm chỉ được lấy từ quota dư của lớp khác - tức phần vượt quá sàn deadline của lớp đó. Nếu không còn đủ phần dư, scheduler giữ nguyên giới hạn ngân sách và ghi nhận không đạt được sàn chống starvation; không tự ý vượt tổng CPU được phép.

Bước 7 - Trả quota và cờ trạng thái. Lớp 1 trả về: (f_T, f_E, f_Q, infeasible). f_T, f_E, f_Q là quota của từng lớp trong epoch, gồm phần cơ bản và phần mượn từ C được đánh dấu riêng. infeasible báo rằng ngân sách không đủ để thỏa các sàn hoặc ràng buộc đã khai báo. Lớp 1 chỉ chia CPU; nó chưa quyết định job cụ thể nào sẽ chạy.

Lớp 2 - Chọn job và hành động cho từng lớp

Mục tiêu của Lớp 2 là dùng quota đã nhận để quyết định việc gì sẽ được làm trong epoch hiện tại. Một lớp không được dùng quota của lớp khác, kể cả khi lớp kia chưa dùng hết phần của mình.

Bước 1 - Lập danh sách công việc đủ điều kiện. Scheduler lấy backlog hiện tại và công việc mới đến, kiểm tra deadline, trạng thái dữ liệu, dung lượng buffer/storage và các giới hạn liên quan. Công việc không còn hợp lệ - chẳng hạn command đã hết hạn - không được xem như công việc có thể phục vụ bình thường.

Bước 2 - Xét command C. C sử dụng suất được bảo vệ riêng, không lấy từ quota T/E/Q. Nếu T/E/Q đang dùng grant mượn từ phần C rảnh và command mới đến, scheduler dừng cấp grant mới và thu hồi phần mượn chưa sử dụng. Thời gian để CPU sẵn sàng lại cho C được ghi nhận; cơ chế này không bảo đảm deadline nếu chưa có số đo và điều kiện phù hợp.

Bước 3 - Chọn thứ tự xét công việc. Trong các lớp được tối ưu, scheduler dùng thứ tự ưu tiên đã khai báo để xét công việc. Với thiết kế hiện tại, có thể xét Q trước, rồi T, rồi E: query có người dùng đang chờ kết quả; telemetry có thể trì hoãn ở node trong giới hạn cho phép; history egress có thể giữ lại để gửi sau nhưng vẫn phải giữ dữ liệu và thứ tự. Thứ tự này chỉ quyết định công việc nào được xét trước trong quota của chính nó, không cho phép lớp nào vượt quota.

Bước 4 - Tạo các lựa chọn hành động hợp lệ.

T: Mỗi node dành một buffer có dung lượng cố định cho telemetry. Khi khởi động hoặc đăng ký với gateway, node báo dung lượng buffer telemetry M_i^T; định kỳ và sau khi buffer thay đổi đáng kể, node báo lượng đang dùng q_i(t), lượng trống, tốc độ sinh mẫu lớn nhất đã khai báo và mẫu mới nhất đã giữ. Báo cáo có số thứ tự và thời điểm để gateway nhận biết dữ liệu cũ.

Gateway dùng báo cáo đó để tính dung lượng an toàn còn lại. Gọi S_i là phần dung lượng dự phòng không được cấp cho lease, và A_i^max(Δ) là lượng byte tối đa node có thể sinh trong khoảng Δ. Lease dài k epoch chỉ hợp lệ nếu:

q_i(t) + A_i^max(T_ctrl + k·T_epoch) + S_i ≤ M_i^T

Trong đó T_ctrl là khoảng thời gian xấu nhất từ lúc gateway nhận báo cáo đến lúc lệnh điều khiển mới có hiệu lực. Nếu kích thước mẫu tối đa là b_i^max và tốc độ sinh tối đa là r_i^max mẫu/giây, có thể ước lượng:

A_i^max(Δ) = ceil(r_i^max · Δ) · b_i^max

Gateway chỉ cấp lease khi cả điều kiện dung lượng và thời gian còn lại trước deadline đều cho phép. Lease nêu rõ node được giữ đến epoch nào và giới hạn credit; node tự kiểm tra buffer trước khi giữ từng mẫu và được từ chối lease nếu dung lượng thực tế không đủ. Không có lease hợp lệ thì node không được tự ý kéo dài thời gian gom mẫu. Nếu node hết buffer mà nguồn vẫn tiếp tục tạo mẫu thì đó là tình trạng ngoài miền khả thi: phải giảm/tạm dừng lấy mẫu nếu ứng dụng cho phép, hoặc ghi nhận mất mẫu rõ ràng.

E - history: gửi phần dữ liệu tiếp theo theo đúng thứ tự; hoặc trì hoãn gửi. Không được bỏ mẫu cũ để gửi mẫu mới hơn nếu ứng dụng yêu cầu giữ lịch sử đầy đủ.
E - latest-state: có thể gửi bản mới nhất và thay bản cũ bằng bản mới chỉ khi ngữ nghĩa ứng dụng cho phép.
Q: chạy query nếu đủ quota; tách query chỉ khi cách tách giữ nguyên ý nghĩa kết quả; nếu không thể phục vụ thì từ chối kèm lý do.
C: phục vụ trong ngân sách riêng; không âm thầm trì hoãn hay bỏ lệnh theo chính sách của T/E/Q.

Bước 5 - So sánh xử lý ngay với trì hoãn. Nếu một công việc có thể chạy ngay hoặc bị trì hoãn, scheduler so sánh các lựa chọn theo mục tiêu và chi phí đã khai báo. Khi xét trì hoãn, cần tính cả phần việc quay lại ở epoch sau, không coi đó là công việc đã biến mất. Các yếu tố so sánh gồm: giá trị nếu công việc hoàn tất đúng hạn; CPU cần dùng ngay và CPU cần dùng khi công việc quay lại; nguy cơ lỡ deadline do chờ thêm; lượng RAM hoặc storage bị chiếm trong thời gian chờ; chi phí điều khiển X phát sinh do trì hoãn. Các chi phí chưa có số đo phải được ghi rõ là giả định hoặc chưa đưa vào; không được trình bày ước lượng như kết quả thực nghiệm.

Bước 6 - Chọn công việc trong quota. Scheduler chọn các job theo quy tắc xếp hạng đã khai cho từng lớp, cho đến khi tổng CPU-work được chọn chạm quota của lớp đó:

Σ CPU-work của job được chọn trong lớp k ≤ f_k · T_epoch

Nếu job không vừa quota, scheduler thử một lựa chọn hợp lệ khác - ví dụ xử lý batch nhỏ hơn, trì hoãn, tách query nếu được phép, hoặc từ chối query có lý do. Không mượn ngầm CPU của lớp khác để làm cho job vừa quota.

Cụ thể: trong từng lớp, scheduler xét công việc theo thứ tự đã định: Q theo deadline gần nhất; E history theo thứ tự dữ liệu; T theo từng node. Với T, scheduler so điểm xử lý ngay G_admit với điểm trì hoãn G_lease(k) (hai điểm này gồm các thành phần chi phí so sánh được mô tả ở Mục 4.3). Chỉ chọn lease khi còn thỏa giới hạn SRAM và deadline, đồng thời G_lease(k) > G_admit. Mẫu T chưa được gateway nhận tiếp tục được giữ tại node; sau khi được nhận, dữ liệu được ghi vào kho bền vững của gateway. Phần việc được chọn không vượt quota của lớp. Việc chưa được phục vụ trong epoch được phân biệt với từ chối hoặc mất dữ liệu. Khi command C đến, grant CPU mượn chưa dùng bị thu hồi; thời gian đến khi suất C sẵn sàng được ghi là L_reclaim, không mặc nhiên xem là bảo đảm deadline. Cuối epoch, scheduler ghi CPU thực dùng, backlog và kết quả job; cập nhật Starv_k cùng ước lượng nhu cầu cho epoch kế tiếp. Dữ liệu chỉ được tính hoàn tất tại điểm hoàn tất đã định nghĩa, chẳng hạn khi nhận ACK commit.

Bước 7 - Ghi nhận kết quả. Sau khi chọn hành động, scheduler cập nhật trạng thái backlog, quota đã dùng, công việc bị trì hoãn, công việc bị từ chối và các vi phạm giới hạn. Nếu không có lựa chọn nào thỏa mãn quota, deadline, buffer hoặc ngữ nghĩa dữ liệu, hệ thống ghi nhận bất khả thi/vi phạm cho ràng buộc tương ứng. Không được tính một job là hoàn thành chỉ vì nó đã được nhận, đưa vào queue hoặc gửi đi.

3.3 Ngân sách CPU chưa sử dụng

Trong policy chính, quota của mỗi lớp là giới hạn riêng trong từng epoch. CPU quota chưa dùng của một lớp không tự chuyển sang lớp khác; vì vậy có thể còn CPU nhàn rỗi dù lớp khác vẫn có công việc chờ. Biến thể work-conserving cho phép lớp còn việc dùng phần quota chưa sử dụng của lớp khác; so sánh hai policy cho biết tác động của việc chia sẻ phần CPU dư. Việc mượn phần suất C đang rảnh là cơ chế riêng, không phải chia lại quota dư giữa T, E và Q.

3.4. Trạng thái dữ liệu và điểm hoàn tất

Telemetry T đi qua các trạng thái trước khi được tính là hoàn tất:

Ở node (B_i): mẫu đã được tạo nhưng vẫn nằm trong buffer SRAM của node, chưa được gateway nhận.
Trong ledger gateway (Q_i): gateway đã nhận và ghi bền dữ liệu. Ledger gồm dữ liệu đang chờ gửi và dữ liệu đã gửi nhưng còn chờ ACK.
Trong hàng đợi uplink (U_i): dữ liệu đang chờ được truyền lên cloud.
Đang chờ xác nhận (F_i): dữ liệu đã gửi nhưng cloud chưa xác nhận commit.

Gửi dữ liệu chỉ chuyển nó qua các trạng thái; không tự làm dữ liệu hoàn tất. Với T và E, chỉ tính thành công khi cloud trả ACK xác nhận commit. Với Q, thành công là query được trả lời trong hạn; với C, là node xác nhận đã nhận/thực hiện command trong hạn. Các kết quả như deferred, in-flight, rejected, expired, shed và lost cần được phân biệt với nhau và với completed.

4. Phương pháp đề xuất trên mô hình toán

4.1 Mô hình chi phí batching và nút thắt

Xét một batch gồm β mẫu. Công CPU để xử lý batch được mô hình hóa bằng phần chi phí cố định cho mỗi batch và phần chi phí theo từng mẫu:

c(β) = c_f + β·c_m [core·s/batch]

Với f_T core được cấp cho lớp T (quota của lớp trong epoch), năng lực CPU là X_cpu(β) = f_T/(c_f/β + c_m) mẫu/giây. Batching chỉ làm giảm chi phí cố định tính trên mỗi mẫu, c_f/β; chi phí biến đổi c_m vẫn phải trả cho từng mẫu. Khi β tăng rất lớn, giới hạn CPU tiến tới f_T/c_m; vì vậy batching không thể làm năng lực CPU tăng vô hạn.

Với n mẫu và kích thước batch tối đa β, tổng công CPU theo mô hình là:

C_cpu(n, β) = ceil(n/β)·c_f + n·c_m

Lượng CPU tiết kiệm được khi đổi từ batch β₁ sang batch lớn hơn β₂ (β₂ > β₁) là:

ΔC = [ceil(n/β₁) − ceil(n/β₂)]·c_f

Đây là lợi ích trực tiếp của batching; nó chưa tự chứng minh hệ thống hoàn tất nhiều mẫu hơn trong một giây.

Writer được mô hình hóa riêng. Nếu mỗi epoch có một phần thời gian cố định s_f cho group commit và mỗi mẫu cần s_m giây writer, năng lực writer tối đa là:

X_writer = (T_epoch − s_f)/(T_epoch·s_m) [mẫu/s]

Uplink giới hạn tốc độ truyền ở R_up/b_sample. Throughput đầu-cuối bị giới hạn bởi chặng chậm nhất:

X_cap(β) = min(X_cpu(β), X_writer, R_up/b_sample)

SRAM node và kho gateway là giới hạn dung lượng, không phải throughput cố định; chúng quyết định dữ liệu có thể được giữ trong bao lâu trước khi phải xử lý hoặc giảm nhận.

Phần công CPU tiết kiệm được khi trì hoãn telemetry tại node k epoch: gọi β_0 là số mẫu một node tạo trong một epoch, m_i = ceil(β_0/β_max) là số batch cần mỗi epoch nếu gửi theo nhịp cơ sở. Gom lượng dữ liệu k epoch để gửi sau cần ceil(k·β_0/β_max) batch. Phần tiết kiệm CPU là:

S_i^cpu(k) = c_f · [k·m_i − ceil(k·β_0/β_max)] [core·s cho cả lease]

Thành phần c_m không xuất hiện trong hiệu vì cả hai cách đều xử lý cùng k·β_0 mẫu. Khi mỗi epoch chỉ cần một batch, công thức rút gọn thành c_f·(k−1). Nếu lượng gom vượt β_max, phải dùng công thức đầy đủ.

Các công thức này là mô hình để so sánh chính sách, không phải hằng số chung cho mọi gateway. c_f, c_m, s_f và s_m cần được ước lượng trên thiết bị và đường xử lý đang đánh giá. Khi writer hoặc uplink đã là chặng chậm nhất, giảm thêm chi phí CPU không đồng nghĩa throughput đầu-cuối tăng.

4.2 Ước lượng cầu và cấp phát CPU

Ở đầu epoch, bộ lập lịch ước lượng W_T, W_E và W_Q theo đơn vị core·s. Ước lượng này phản ánh công CPU của backlog được xét trong epoch, không chỉ số công việc mới đến: cầu T gồm chi phí cố định cho mỗi batch được chọn và chi phí từng mẫu; cầu E gồm công đọc, đóng gói và gửi phần dữ liệu được chọn; cầu Q dựa trên chi phí ước lượng của kế hoạch truy vấn. Đổi cầu thành tốc độ CPU cần thiết:

d_k = W_k / T_epoch [core]
P = P_opt + b_C [core]

b_C chỉ gồm phần suất command đang rảnh đã được cho mượn trong epoch. Nếu tổng cầu không vượt P, cấp cho mỗi lớp đúng lượng cần thiết. Nếu cầu vượt cung, chính sách weighted max-min giới hạn quota theo nhu cầu:

f_k = min(d_k, w_k·θ)

θ được chọn sao cho tổng quota bằng ngân sách P; có thể tính bằng water-filling: chia ngân sách theo trọng số, lớp chạm trần nhu cầu trước được cố định ở d_k, phần dư chia lại cho các lớp khác cho đến khi hết ngân sách hoặc mọi lớp đều đủ cầu.

Tính chất của bước chia có thể kiểm tra trực tiếp: hàm sum(min(d_k, w_k·θ)) tăng liên tục khi θ tăng, nên tồn tại θ sao cho tổng quota bằng P. Các lớp chưa chạm trần có cùng tỷ lệ f_k/w_k. Đây là quy tắc phân bổ có tính chất weighted max-min, nhưng không tự chứng minh tối ưu utility toàn cục hay bảo đảm deadline.

Sau bước chia, quota được điều chỉnh theo sàn deadline và sàn starvation như mô tả ở mục 3.2. Nếu các sàn deadline vượt tổng ngân sách, chúng được thu nhỏ theo tỷ lệ và epoch được đánh dấu bất khả thi; kết quả không được diễn giải thành bảo đảm deadline. Trọng số là tham số của chính sách: trong các lần so sánh, chính sách phải dùng cùng một cách đặt trọng số; thay đổi trọng số đồng thời với workload sẽ không tách được tác động của hai yếu tố.

4.3 Chọn hành động trong quota và định giá trì hoãn

Sau khi có quota, lớp 2 chọn các công việc có thể thực hiện trong phần công CPU của lớp đó, tối đa f_k·T_epoch. Quota được kiểm bằng công CPU thực dùng; writer, SRAM, kho gateway và uplink được kiểm bằng giới hạn riêng của chúng.

Với query, chi phí được ước lượng trước khi chạy; query được xét theo deadline trong quota Q; nếu không vừa, có thể xét một query khác, tách truy vấn khi việc đó giữ nguyên ý nghĩa kết quả, hoặc để query chờ hay từ chối theo chính sách admission. Ước lượng plan được đối chiếu với công CPU thực tế để cập nhật dự báo các epoch sau.

Với E-history, chỉ phần prefix tiếp theo được gửi, giữ nguyên thứ tự; phần chưa gửi vẫn nằm trong kho gateway. Với dữ liệu latest-state, chỉ được thay bản cũ bằng bản mới khi ngữ nghĩa luồng cho phép coalesce.

Với T, bộ lập lịch so sánh xử lý một batch ngay với việc cấp lease cho node giữ mẫu thêm k epoch. Lease chỉ được xét khi còn hợp lệ về deadline và dung lượng node. Gọi M_i^T là dung lượng buffer telemetry, q_i(t) là dung lượng đang dùng, S_i là phần dự phòng, và A_i^max(Δ) là lượng dữ liệu tối đa có thể phát sinh trong khoảng Δ. Điều kiện dung lượng là:

q_i(t) + A_i^max(T_ctrl + k·T_epoch) + S_i ≤ M_i^T

Gateway cần một báo cáo dung lượng còn mới để ước lượng các đại lượng này; node tự kiểm tra buffer và vẫn có quyền từ chối lease nếu điều kiện tại node không còn đúng.

Điểm xử lý ngay và điểm lease được đưa về cùng đơn vị để so sánh. Các thành phần so sánh gồm: giá trị nếu hoàn tất đúng hạn; CPU cần dùng ngay và khi công việc quay lại; nguy cơ lỡ deadline do chờ thêm; dung lượng bị chiếm trong thời gian chờ; chi phí điều khiển phát sinh. Chi phí tiết kiệm CPU và chi phí hoàn trả được tính trên toàn lease; khi so điểm theo từng epoch, cả hai được chia cho k, nhờ vậy tiết kiệm trong nhiều epoch không bị so trực tiếp với chi phí chỉ phát sinh ở một epoch.

Các chi phí rủi ro deadline chưa được đo được ghi rõ là giả định của mô hình, không được trình bày như kết quả thực nghiệm. Riêng khi chưa có phân bố deadline để ước lượng rủi ro, đặt chi phí rủi ro bằng 0 làm mô hình đánh giá thấp cái giá của trì hoãn.

4.4 Trình tự thực thi một epoch

Đầu epoch, hệ thống cập nhật backlog và ước lượng công CPU cần cho T/E/Q. Nó trừ suất command và ước lượng overhead điều phối để tính ngân sách; phần suất C rảnh chỉ được cộng nếu cơ chế cho mượn đã cấp grant. Bộ cấp phát sau đó trả quota mỗi lớp và cờ bất khả thi. Quota core được đổi thành ngân sách công f_k·T_epoch để lớp 2 chọn batch, query và prefix egress.

Trước khi nhận telemetry, hệ thống kiểm tra buffer tại node, deadline và dung lượng kho gateway. Trước khi gửi E, hệ thống kiểm tra thứ tự prefix, quota CPU, hàng đợi uplink và tốc độ uplink. C dùng suất riêng. Nếu command đến trong khi có grant C đã cho mượn, các grant chưa sử dụng bị thu hồi; thời gian đến khi suất C sẵn sàng được ghi nhận là L_reclaim, không mặc định là bảo đảm deadline.

Cuối epoch, hệ thống ghi công CPU thực tế, quota đã dùng, backlog còn lại, công việc trì hoãn hoặc từ chối, vi phạm giới hạn và điểm hoàn tất theo từng lớp. Starv_k được cập nhật theo dịch vụ thực nhận. Sai số giữa công dự báo và thực tế được dùng để hiệu chỉnh ước lượng cho epoch sau. Với T/E, dữ liệu chỉ hoàn tất khi cloud xác nhận commit; việc được chọn, nhận vào gateway hoặc gửi lên mạng chưa phải hoàn tất.

5. Tính mới

Proposal tập trung vào điều phối CPU giữa telemetry, egress và query trên một gateway có năng lực cố định, đồng thời đưa việc giữ telemetry tại node và trì hoãn egress vào tập hành động của scheduler. Khác với chỉ chọn kích thước batch hay kiểm soát lượng nhận, mô hình tính cả việc công việc bị hoãn quay lại ở epoch sau với backlog lớn hơn, hạn gần hơn và có thể cần nhiều batch để xử lý. Điểm này được đánh giá như một giả thuyết: liệu kết hợp phân bổ CPU theo lớp với chi phí hoàn trả của trì hoãn có cải thiện công việc hoàn tất đúng hạn so với các baseline phù hợp hay không. Mức khác biệt cần được xác định qua đối chiếu thực nghiệm, không suy ra chỉ từ việc kết hợp các cơ chế đã biết.

6. Thiết kế đánh giá

6.1 Nguyên tắc so sánh công bằng

Mọi policy được chạy trên cùng trace đầu vào, ngân sách CPU, dung lượng buffer node, ledger và uplink, thời hạn công việc, horizon, quy tắc ACK và định nghĩa hoàn tất. Việc so sánh cũng giữ nguyên cấu hình command C và chi phí điều phối X. Mỗi policy chỉ được tinh chỉnh trên tập workload validation; sau khi chốt tham số, không điều chỉnh policy theo kết quả của workload test. Mỗi cấu hình được chạy trên cùng các trace của từng lần lặp; báo cáo nêu số lần lặp và độ biến thiên. Thời gian drain và cách xử lý công việc còn tồn tại khi hết drain phải giống nhau giữa mọi policy; công việc còn pending hoặc deferred tại thời điểm kết thúc không được tính là thành công.

6.2 Baseline đối chứng

Bộ đối chứng gồm bốn baseline và policy đề xuất, từ đơn giản đến có thông tin deadline:

FIFO: phục vụ theo thứ tự đến.
EDF: phục vụ công việc có deadline gần nhất trước; baseline đại diện cho các chính sách thông tin deadline.
Static batching: dùng một kích thước batch đã chọn trên validation, không thay đổi theo node hay epoch.
Adaptive batching đơn lớp: điều chỉnh batch theo trạng thái telemetry nhưng không phân bổ CPU chung cho T/E/Q.
Policy đề xuất: quota theo lớp, backlog-aware, gồm cơ chế grant C thu hồi được.

Các baseline dùng cùng quyền truy cập thông tin và cùng giới hạn tài nguyên. Các cơ chế như thu hồi suất C và lease cần được giữ giống nhau giữa các policy khi không phải là biến đang được ablation. Biến thể work-conserving (chia sẻ quota dư giữa các lớp) được đánh giá riêng nếu còn thời gian.

6.3 Workload đánh giá

Hai workload chính và một stress test:

Burst đồng thời: tạo burst telemetry, query có chi phí cao và backlog egress trong cùng một khoảng thời gian. Tốc độ và thời lượng burst được thay đổi để khảo sát kết quả khi nhu cầu vượt ngân sách trong thời gian ngắn rồi trở lại mức bình thường.
Uplink gián đoạn rồi phục hồi: giảm uplink trong khoảng thời gian đã định; đo thời gian history không tiến triển, lượng dữ liệu còn trong ledger, độ mới của state và thời gian xả backlog sau khi uplink phục hồi.
Quá tải kéo dài (stress test phụ): duy trì nhu cầu cao hơn năng lực phục vụ để đo quan hệ giữa tải, hoàn tất, trễ hạn và backlog; không phải workload để tuyên bố zero-loss.

Mỗi workload được định nghĩa tốc độ đến, độ dài và vị trí burst, deadline từng lớp, kích thước và chi phí query, tần suất command, hành vi ACK/loss cùng các dung lượng buffer. Các chi phí chưa đo đủ (query, egress, control) được quét trên dải đã định trước và kết quả trình bày theo từng mức. Trace, cấu hình và seed được lưu để chạy lại được.

6.4 Chỉ số đánh giá

Chỉ số chính, báo cáo theo từng lớp T/E/Q:

Tỷ lệ hoàn tất đúng hạn: T và E chỉ tính thành công khi cloud xác nhận commit; Q khi câu trả lời được trả đúng hạn. Deferred không tính là thành công; nếu hoàn tất trong khoảng drain và vẫn thỏa deadline thì mới được tính.
Độ trễ p50/p99 theo lớp.
Backlog theo vị trí: lượng mẫu tại SRAM node, dữ liệu trong ledger, byte chờ uplink và byte chờ ACK, cùng diễn biến theo thời gian.
Overhead CPU của scheduler X: CPU và thời gian ra quyết định, sai số dự báo cầu.

Command C được báo cáo riêng: độ trễ, tỷ lệ hoàn tất, số lần từ chối do quá tải và L_reclaim. Mọi kết quả năng lực nêu rõ nhánh giới hạn tương ứng: CPU, writer hay uplink. Deferred, rejected, expired, lost được đếm riêng kèm nguyên nhân, không gộp thành một loại "không hoàn tất".

6.5 Các mức xác minh

M1 - Kiểm tra thuật toán **[đã chạy]**: chạy scheduler trên test nhỏ và simulator; kiểm tra quota, sàn deadline, starvation và cơ chế grant C. Kết quả chỉ hỗ trợ kết luận về những instance đó.
M2 - Tích hợp phần mềm **[đã chạy cả backend thật]**: kiểm tra đường SQLite, MQTT/TLS, broker và ACK, gồm publish, nhận application-level ACK và cập nhật trạng thái. ACK stub không chứng minh backend đã lưu bền; riêng bản backend thật đã xác nhận commit bền trong TimescaleDB.
M3 - Testbed chính **[một phần: 1/3 board]**: chạy với node ESP32, gateway Jetson và backend thật; chạy baseline × workload trên cùng trace và giới hạn. Đây là mức cần thiết để đánh giá giả thuyết về chất lượng của scheduler; hiện mới đo tham số và cơ chế trên một node, chưa chạy bộ baseline dị nhất.
M4 - Mở rộng **[đã chạy ở mức logic]**: dùng nguồn phát tải logic để khảo sát khả năng mở rộng; luồng logic không có đầy đủ giới hạn SRAM và đặc tính mạng vô tuyến của node vật lý, nên không được diễn giải thành số node vật lý được hỗ trợ.
M5 - Đánh giá chính sách **[chưa chạy]**: bộ baseline × workload trên testbed với ít nhất ba node thật; đây là mức duy nhất được phép kết luận về chất lượng scheduler trên phần cứng.

6.6 Điều kiện bác bỏ đăng ký trước

Các ngưỡng đánh giá được chốt trước khi xem kết quả của workload test. Nếu mô hình batching/writer không khớp với phép đo trong dải cấu hình quan tâm, phần kết luận về bản đồ nút thắt phải được thu hẹp tương ứng.

Giả thuyết scheduler bị hạ xuống thành đóng góp mô hình hóa nếu một baseline đơn giản đạt kết quả tương đương policy đề xuất trên các workload đã đăng ký trước (chênh lệch chỉ số chính không vượt ngưỡng đã định, không lớp T/E/Q nào thấp hơn quá ngưỡng đã định) và kết quả được báo theo workload và lớp, không chỉ trung bình gộp. **Kết quả cuối:** cổng strict F1–F3 (§9.29 của bản kiến trúc) đã đạt cho `fair_coalesce`: vượt fair queue 7,2–8,6 pp `X̃`, `COALESCED>0`, `LOST=0`, rơi node và p99 không tệ hơn. Vì vậy đóng góp 2 (định nghĩa lại) đứng; riêng chi phí hoàn trả/lease vẫn bị bác bỏ và không được nhận là thành phần cần thiết.

7. Bằng chứng hiện có và giới hạn

7.1 Số đo chi phí

Trên Jetson Nano 4 nhân A57 với pipeline Go/SQLite cụ thể, bản nguồn báo cáo c_f = 158,25 µs, c_m = 10,81 µs và R² = 0,9997. Writer được báo cáo đạt khoảng 72.300 mẫu/s và trở thành nhánh giới hạn từ batch nhỏ; throughput hiệu dụng được nêu là 2,34×, và p99 fsync là 220,8 ms ở batch 50. Đây là số liệu của một thiết bị và cấu hình, dùng để hiệu chỉnh mô hình, chưa phải bằng chứng về hiệu quả của scheduler.

7.2 Giới hạn bằng chứng

M1 (simulator) và M2 (tích hợp, gồm backend thật) đã chạy xong; M3 mới có một node vật lý; M5 — phép đánh giá chính sách — chưa chạy. Vì vậy đã có bằng chứng về cơ chế và về win strict trong simulator, nhưng **chưa** có so sánh baseline × workload trên đủ node thật để kết luận scheduler cải thiện kết quả ngoài mô phỏng. Các chi phí query, egress, control và writer slack tại cấu hình đánh giá vẫn chưa được đo đầy đủ; chi tiết trạng thái từng mức và artifact tương ứng xem Phụ lục B.

8. Kế hoạch thực hiện (4–6 tháng)

Tháng 1–2 - Chốt thiết kế và đo chi phí **[đo c_f/c_m xong]**: hiện thực scheduler theo mô hình hai lớp; c_f/c_m đã đo trên Jetson Nano, riêng chi phí query/egress/control và writer slack tại cấu hình đánh giá vẫn thiếu; workload, baseline và ngưỡng đã chốt trước khi xem kết quả.
Tháng 2–3 - Kiểm tra thuật toán **[xong]**: simulator/test nhỏ đã chạy; cổng strict chống baseline đơn giản đã đạt và được mã hóa thành `TestFairCoalesceGate`.
Tháng 3–5 - Đánh giá trên testbed **[một phần]**: đường ESP32–Jetson–backend thật đã chạy đầu cuối; mới có 1 node vật lý, nên chưa chạy bộ baseline × workload dị nhất (cần 3 board).
Tháng 5–6 - Viết bài và hoàn thiện sản phẩm **[bản journal đã dựng xong]**: `paper/CLOUD-3-CPU.pdf` (IEEEtran journal, 4 trang, build sạch) đã có; mã nguồn, firmware và artifact đã công bố. Bản nộp cuối chờ bổ sung số đo từ 3 node thật.

9. Kết quả kỳ vọng (sản phẩm chốt)

Mã nguồn scheduler và hệ thống testbed, kèm script tái lập thí nghiệm.
Prototype Edge AI Gateway chạy trên Jetson Nano với cơ chế lập lịch đa lớp và bảo vệ command.
Kết quả thực nghiệm so sánh backlog-aware scheduler với baseline trên testbed ESP32–Jetson–backend.
Bài báo: bản IEEE journal đã dựng tại `paper/CLOUD-3-CPU.{tex,pdf}` (4 trang, build sạch 0 lỗi); repo công khai `https://github.com/NAMKHANH145/CLOUD3-PAPER`. Việc chấp nhận phụ thuộc kết quả thực nghiệm và lịch hội thảo; không cam kết chắc chắn.

10. Giới hạn dự kiến

Nghiên cứu tập trung vào một gateway, một pipeline lưu trữ và một bộ workload; kết quả không tự động khái quát cho thiết bị, database, NIC hay workload khác. Chi phí Go/database/sql, TCP loopback và thẻ SD có thể làm các thành phần chi phí khác với triển khai tối ưu. Query cost và egress cost có phân bố dài/biến thiên; nếu không đo đủ, scheduler có thể phân bổ sai. Cloud được mô hình hóa như một dịch vụ ngoài với ACK; chỉ thử nghiệm backend thật mới xác nhận commit. Linux/MQTT/TCP không tạo thành bảo đảm timing cứng cho command. Cuối cùng, proposal không tuyên bố zero-loss cho tới khi điều kiện arrival, service và buffer được kiểm chứng.

Phụ lục A - Ký hiệu

Các lớp công việc và ngân sách CPU

T, E, Q lần lượt là telemetry, egress và query; C là command được bảo vệ bằng suất CPU riêng; X là chi phí CPU của scheduler/control.
C_cpu là tổng CPU khả dụng, tính bằng core. R_cmd là suất core dành riêng cho C; c_ctl là overhead CPU trung bình, tính bằng core.
P_opt = C_cpu − R_cmd − c_ctl là ngân sách cơ bản cho T/E/Q. b_C là phần suất C đang rảnh được cho mượn có thể thu hồi; ngân sách trong epoch có mượn là P = P_opt + b_C.
T_epoch là thời lượng một epoch, tính bằng giây. W_k là công CPU ước lượng của lớp k trong epoch, tính bằng core·s; d_k = W_k/T_epoch là mức CPU cần, tính bằng core.
f_T, f_E, f_Q là quota CPU của từng lớp, tính bằng core. Công CPU tối đa tương ứng trong một epoch là f_k·T_epoch.
w_k là trọng số không thứ nguyên của lớp k trong weighted max-min; θ là mức chia chung. Khi tổng cầu vượt ngân sách, quota được xác định theo f_k = min(d_k, w_k·θ), với θ sao cho tổng quota bằng ngân sách.
W_k^urgent là công CPU của các job sẽ chắc chắn lỡ hạn nếu không được phục vụ trong epoch hiện tại. f_k^min = W_k^urgent/T_epoch là quota sàn deadline.
Starv_k là số epoch liên tiếp lớp k không nhận dịch vụ; S_max là ngưỡng epoch để xét sàn starvation; ε là tỷ lệ dùng để tính sàn tối thiểu. infeasible báo ràng buộc không thể thỏa với ngân sách hiện có.

Chi phí và năng lực xử lý

β là số mẫu trong một batch; β_0 là số mẫu một node tạo trong một epoch; β_max là kích thước batch tối đa.
c_f là công CPU cố định cho mỗi batch; c_m là công CPU cho mỗi mẫu. Công xử lý batch là c(β) = c_f + β·c_m.
s_f là thời gian writer cố định mỗi epoch; s_m là thời gian writer trên mỗi mẫu.
X_cpu(β) là năng lực CPU theo mô hình, tính bằng mẫu/giây. X_writer là năng lực writer; R_up là tốc độ uplink tính bằng byte/giây; b_sample là kích thước một mẫu tính bằng byte.
X_cap(β) = min(X_cpu(β), X_writer, R_up/b_sample) là năng lực đầu-cuối ước lượng theo các nhánh CPU, writer và uplink.
k là thời gian lease, tính bằng số epoch. m_i = ceil(β_0/β_max) là số batch cơ sở mỗi epoch của node i. Phần CPU tiết kiệm do gom batch trong lease là S_i^cpu(k) = c_f·[k·m_i − ceil(k·β_0/β_max)], tính trên toàn lease.

Buffer, backlog và hoàn tất

B_i là số mẫu node i đang giữ trong SRAM. M_i^T là dung lượng buffer telemetry của node; q_i(t) là dung lượng đang dùng tại thời điểm t; S_i là phần dung lượng dự phòng không được cấp cho lease; A_i^max(Δ) là lượng dữ liệu tối đa có thể phát sinh trong khoảng Δ, ước lượng bằng ceil(r_i^max·Δ)·b_i^max với r_i^max là tốc độ sinh mẫu tối đa (mẫu/giây) và b_i^max là kích thước mẫu tối đa (byte). T_ctrl là khoảng thời gian xấu nhất từ lúc gateway nhận báo cáo trạng thái node đến lúc lệnh điều khiển mới có hiệu lực.
Q_i là dữ liệu của stream i đã được ghi bền trong ledger gateway; U_i là byte đang chờ trong hàng đợi uplink; F_i là byte đã gửi nhưng chưa có ACK commit.
Với T và E, chỉ ACK xác nhận cloud commit mới tính là hoàn tất. Query hoàn tất khi được trả lời đúng hạn; command hoàn tất khi node xác nhận trong hạn.
L_reclaim là thời gian từ khi command đến đến khi phần CPU cần thiết đã sẵn sàng trở lại.

Phụ lục B - Nhật ký kiểm thử đã hoàn thành

B.1 Trạng thái các mức xác minh

| Mức | Trạng thái | Artifact | Kết luận được phép |
|---|---|---|---|
| M1 thuật toán | XONG | `CLOUD-3-GATEWAY/measurements/coalesce-20261124.csv`, `TestFairCoalesceGate` | Chỉ trên bốn workload đã đăng ký trước, không phải field evidence |
| M2 tích hợp | XONG | `measurements/e2e-3host-small-clean`, `measurements/e2e-realbackend-20261124` | Đường publish → outbox → ACK → commit bền hoạt động |
| M3 testbed | MỘT PHẦN (1/3 board) | `measurements/real-node-20261124`, `measurements/real-node-fast-20261124` | Cơ chế đúng trên một board; chưa phải đánh giá scheduler |
| M4 mở rộng | XONG ở mức logic | `real-node-20261124/realnode8-suite.csv`, `replay-summary.json` | Hành vi thuật toán theo N; không phải số node vật lý |
| M5 đánh giá chính | CHƯA | — | Không được tuyên bố gì về chất lượng scheduler trên phần cứng |

B.2 Win strict từ LATEST/coalesce

Bốn workload, cùng seed 7, 22 policy trên cùng trace; ngưỡng chốt trước khi đo.

| Workload | `fair_queue` X̃ | `fair_coalesce` X̃ | Chênh |
|---|---|---|---|
| near budget | 0,5679 | 0,6401 | +7,22 pp |
| burst | 0,4685 | 0,5487 | +8,02 pp |
| outage | 0,5004 | 0,5865 | +8,61 pp |
| sustained overload | 0,4156 | 0,4906 | +7,50 pp |

Điều kiện cổng: `COALESCED>0`, `LOST=0`, rơi node và p99 không tệ hơn baseline. `TestFairCoalesceGate` PASS. Win đến từ ngữ nghĩa LATEST/coalesce: bản bị thay được đếm riêng, không gộp vào `LOST` và không nằm trong giá trị được chào. Các biến thể `quota`, `quota_floor`, `quota_total`, `quota_equal` đều thấp hơn `fair_queue`, nên lease/sàn hạn bị bác bỏ trong cấu trúc chi phí đã mô hình; không được nhận là thành phần cần thiết của đóng góp 2.

B.3 Số đo node vật lý

| Đại lượng | Giá trị |
|---|---|
| Board | ESP32-S3, MAC `9c:13:9e:f2:9b:bc`, WiFi station `TungKhanh` |
| 100 Hz, β=10 | 71,89 mẫu/s; 381,0 B/batch; 404 batch / 56,2 s |
| Tốc độ cao, β=100 | 536,86 mẫu/s; 912,3 B/batch; 302 batch / 56,25 s |
| Sinh mẫu / đóng gói JSON | 1,2882 µs/mẫu · 32,55 µs/mẫu (β=100) |
| Heap trống | trung bình 188.625 B, thấp nhất 181.896 B |
| RSSI | −82 … −28 dBm, trung bình −49,6 dBm |
| MQTT publish | p50 2,097 ms, p95 2,720 ms |
| `state_version` qua reboot | 2 → 3 → 4 → 5 (log NVS và payload MQTT cùng khớp) |

Các số này được đưa ngược vào simulator qua `-mode realnode` và `-mode esp32cpu`, không ước lượng trong paper. Firmware đã flash lại qua `/dev/ttyACM0` và verify trên chip.

B.4 Tích hợp backend thật

Đường Jetson → TLS MQTT → `TVTIT/project1_iot_server` → TimescaleDB: gateway committed 22 batch, backend lưu `telemetry=233`, `processed_messages=24`, 27/27 migration, `healthz`/`readyz` = 200, MQTT TLSv1.3. Ba lỗi đã tìm và sửa trong quá trình debug: `measured_at` phải ≤6 chữ số thập phân (backend từng nhận 9 chữ số từ RFC3339Nano), thiếu migration 21–25 làm mất cột `processed_messages.timestamp`, và suffix topic egress phải là `sensor_id` thay vì chuỗi cố định. Artifact: `measurements/e2e-realbackend-20261124/`. Patch debug tạm trên bản homeserver (`slog.Info C3DEBUG`, guard migration) chỉ để locate lỗi, không đổi logic của paper.

B.5 Artifact và tái lập

Repo `https://github.com/NAMKHANH145/CLOUD3-PAPER`: `paper/CLOUD-3-CPU.{tex,pdf}`, `ARCHITECTURE-PAPER.md`, `PAPER_DRAFT.md`, `PLAN.md`, `CLOUD-3-GATEWAY/src/`, `testbed/`, `measurements/`, symlink firmware. Lệnh tái lập tối thiểu:

```
cd CLOUD-3-GATEWAY/src
go build ./... && go vet ./... && go test ./... -count=1
go test ./cmd/eval -run TestFairCoalesceGate -count=1
```

Kết quả hiện tại: 7 package, tất cả OK; gate test OK. Paper build sạch: 0 error, 0 undefined, 0 overfull, 4 trang.

B.6 Điều không được suy ra

- Không nói "scheduler tốt hơn trên testbed": M3 mới một board, M5 chưa chạy.
- Không nói "hỗ trợ N node vật lý": N=8 là replay payload của một board.
- Không nói "lease vô dụng" tuyệt đối: chỉ bị bác bỏ trong mô hình chi phí hiện tại.
- Không nói "zero-loss": chưa kiểm chứng đủ điều kiện arrival, service và buffer.
- Không trích 25 mục trong §15.3 của bản kiến trúc: đó là danh sách CHƯA xác thực, cần DOI thật trước khi dùng.
