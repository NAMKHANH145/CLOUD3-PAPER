# Backlog-Aware CPU Scheduling with an Operating Envelope for Resource-Constrained IoT Gateways

## Abstract

Gateway IoT có ngân sách xử lý cố định nhưng phải phục vụ cùng lúc bốn việc: nhận dữ liệu cảm biến, gửi dữ liệu đã lưu lên máy chủ, trả lời truy vấn và chuyển lệnh điều khiển. Khi tải tăng hoặc đường truyền lên chậm lại, nút thắt có thể chuyển từ bộ xử lý sang bộ ghi hoặc đường truyền. Tăng kích thước lô hay giữ ưu tiên cố định khi đó không cải thiện được chất lượng phục vụ. Đề tài vì thế tập trung trước hết vào thiết kế một cơ chế lập lịch CPU theo chu kỳ, có khả năng tự điều chỉnh theo kết quả thực tế của từng lớp công việc. Sau khi có cơ chế, nghiên cứu mới xác định đường bao vận hành của nó, tức là nêu rõ phạm vi mà cơ chế phát huy tác dụng và phạm vi nên giữ lại cách chia đều làm đối chứng.

Để giải quyết vấn đề đó, nghiên cứu thiết kế một bộ lập lịch chạy theo chu kỳ ngắn. Ý tưởng cốt lõi là không ấn định trước phần CPU của mỗi lớp chỉ dựa trên độ dài hàng đợi, mà căn cứ vào hiệu quả mà CPU vừa tạo ra. Một lớp đang chuyển hóa CPU thành dữ liệu được máy chủ xác nhận sẽ giữ hoặc tăng phần CPU; một lớp tiêu CPU nhưng không tạo ra kết quả tương ứng thì bị giảm phần cấp phát. Khi một lớp chưa có kết quả để đánh giá, chẳng hạn ngay sau khi khởi động, bộ lập lịch dùng mức khởi đầu suy từ chi phí xử lý và giá trị lý thuyết của lớp đó, đồng thời luôn giữ một mức tối thiểu để lớp này không bị bỏ đói. Bên cạnh cơ chế chính ấy, nghiên cứu giữ thêm một cơ chế phụ áp dụng cho luồng dữ liệu mà ứng dụng khai báo chỉ cần trạng thái mới nhất. Với luồng này, giá trị cũ chưa gửi có thể được thay bởi giá trị mới và được thống kê riêng, không tính là mất dữ liệu. Việc tách cơ chế phụ ra khỏi cơ chế chính cho phép xác định phần cải thiện đến từ phân bổ CPU và phần đến từ ngữ nghĩa dữ liệu, thay vì gộp cả hai vào một con số duy nhất.

Đánh giá gồm mô phỏng hiệu chuẩn bằng số đo trên thiết bị thật, nhiễu tham số đăng ký trước, tập thử nghiệm độc lập, mười một bản ghi tín hiệu từ ba board ESP32 và bàn thử nghiệm có máy chủ ghi dữ liệu rồi mới gửi xác nhận. Kết quả cho thấy cơ chế lập lịch đề xuất cải thiện chất lượng phục vụ khi CPU là nút thắt và giảm nhẹ khi đường truyền lên là nút thắt. Cơ chế ngữ nghĩa đi kèm chồng lấn với cơ chế chính nên phần cải thiện tổng hợp không được cộng từng phần. Như vậy, đóng góp của đề tài trước hết là bộ lập lịch CPU tự điều chỉnh theo kết quả thực tế; đường bao vận hành đo bằng số liệu chỉ là phần đi sau, dùng để nêu rõ khi nào nên bật cơ chế và khi nào nên giữ chia đều. Các lượt thử không đạt đều được công bố. Nghiên cứu tiếp theo hướng tới nhận diện tự động nút thắt, cho firmware phát giá trị kèm số phiên bản và thử trên nhiều thiết bị hơn.

## Index terms

IoT edge gateway, CPU scheduling, backlog-aware resource allocation, service-gap feedback, stream semantics, operating envelope, measurement-driven evaluation.

## 1. Introduction

Gateway công nghiệp là máy tính có năng lực cố định đặt giữa cảm biến và đám mây. Trong burst, truy vấn đắt hoặc giai đoạn dọn backlog sau mất kết nối, tiếp nhận dữ liệu, truyền dữ liệu và truy vấn cạnh tranh cùng một CPU. Việc tăng kích thước lô giảm chi phí cố định nhưng không xóa được chi phí trên mỗi mẫu; bộ ghi, lưu trữ hoặc uplink có thể thành nút thắt trước. Dành riêng một lõi cho lệnh điều khiển bảo vệ thời hạn nhưng không quyết định cách chia phần CPU còn lại cho ba lớp được tối ưu.

Đề tài đặt ba câu hỏi. Thứ nhất, phân bổ có trọng số có vượt đối chứng chia đều dưới tranh chấp CPU hay không. Thứ hai, phần gain có tách được khỏi cơ chế gộp giá trị latest hay không, và hai phần có cộng được với nhau hay không. Thứ ba, quy tắc ngừng có hiệu lực ở đâu, và ranh giới đó có quan sát được trên phần cứng hay không. Các cơ chế trực giác hơn như cho mượn nguồn, sàn hạn theo thời hạn và gap weight danh nghĩa đã được thử và bác bỏ; vì vậy đề tài không trình bày lại chúng như đóng góp.

Đóng góp chính là bộ lập lịch backlog-aware. Thay vì dùng khoảng thiếu hụt danh nghĩa, trọng số được tính từ utility đã cam kết trên CPU đã tiêu cho từng lớp, chia cho utility được chào. Một lớp tiêu CPU nhưng không đổi thành utility hoàn tất, vì mẫu rơi tại node, batch hết hạn, egress bị uplink chặn hoặc truy vấn trễ hạn, sẽ có lợi nhuận thấp và bị giảm CPU. Quy tắc không có ngưỡng phải tinh chỉnh, có prior mật độ để tránh đói khởi động và có sàn chống đói. Đề tài không tuyên bố quy tắc thắng mọi nơi mà trình bày một đường bao vận hành gồm vùng CPU-limited, vùng uplink-bound và vùng telemetry vắng hoặc tải rất cao.

Đóng góp phụ là phép ablation ngữ nghĩa. Với luồng được khai báo latest, giá trị cũ chưa gửi có thể bị thay bởi giá trị mới và được đếm là coalesced, không tính là mất. Cơ chế này được giữ để tách phần gain, không phải để tuyên bố một đóng góp ngang hàng. Firmware hiện phát chuỗi history nên nhánh này trên phần cứng chỉ là kiểm tra hợp lệ, không phải bằng chứng cho đóng góp ngữ nghĩa.

Phạm vi không nhận là đóng góp gồm xử lý theo lô, cho mượn ngân sách C, điều tiết đầu vào, lease, sàn hạn và mọi biến thể gap-weight trung gian. Chúng được giữ làm baseline hoặc hồ sơ thất bại. Sản phẩm chốt của đề tài gồm bài journal định dạng IEEE hướng tới Q1/Q2, mã nguồn và prototype Edge/IoT Gateway với ba board ESP32, gateway Go và backend TimescaleDB. Bài conference IEEE được giữ như sản phẩm đi kèm nếu giảng viên yêu cầu.

## 2. Related work

Quản lý tài nguyên biên đã được khảo sát rộng rãi, từ phân bổ tác vụ, CPU, băng thông đến năng lượng trên hệ thống device–gateway–cloud. INVAR tiếp cận provisioning theo inversion, còn công bằng tỷ lệ, EdgeCore và Tango xử lý điều phối đa tenant hoặc dịch vụ hỗn hợp. Các hệ thống này giả định control plane giàu hơn một gateway đơn có ngân sách cố định. Nghiên cứu gần đây về scheduling trong cụm edge thấp tài nguyên, offloading theo dependency và phân bổ tài nguyên bằng học tăng cường cho thấy trọng số CPU hiếm khi độc lập với năng lượng, dependency hay độ trễ. Đề tài cùng họ nhưng hẹp hơn: một gateway, chu kỳ sub-giây và ba lớp cạnh tranh trực tiếp.

Fair queueing có trọng số và max-min là nền tảng phân chia tài nguyên. Nghiên cứu về hàng đợi công bằng trên switch lập trình được, deadline-aware dispatch và kiểm soát quá tải trong microservice bổ sung các tiêu chí thời hạn và admission. Đề tài dùng lại max-min nhưng thay nguồn trọng số: không lấy từ demand hay độ dài hàng đợi mà từ lợi nhuận đã thực hiện. Điểm khác biệt này quan trọng vì một thiếu hụt không thể bù bằng CPU thì không nên hút CPU.

Xử lý theo lô và ngữ nghĩa luồng dữ liệu là nhóm liên quan chặt. BatchIT và Nagle giảm chi phí cố định bằng gom dữ liệu. AoI và các nghiên cứu freshness-aware đo độ mới của trạng thái. MQTT retained giữ giá trị cuối tại broker nhưng vẫn chuyển mọi cập nhật tới subscriber. Cơ chế latest trong đề tài loại bỏ giá trị cũ trước khi truyền, đếm là coalesced và loại luôn offered utility tương ứng. Hai hướng này bổ trợ nhưng không đồng nhất: tối thiểu AoI và bỏ cập nhật dư thừa có thể dẫn đến quyết định truyền khác nhau.

Các nghiên cứu 2024–2025 về backpressure, congestion control IoT, digital twin và cloud–edge–end offloading mở rộng không gian thiết kế. Đề tài mượn ý tưởng phản hồi áp lực hàng đợi nhưng dùng counter utility phân biệt công việc đang chờ với công việc đã không cứu được. Tài liệu tham khảo hiện có 40 mục, tất cả đều được trích dẫn trong bản thảo; 37 mục có DOI đã kiểm chứng qua Crossref, ba mục còn lại dùng URL hoặc ISBN của tổ chức phát hành. Mục chưa xác thực trong tài liệu kiến trúc không được trích dẫn.

## 3. Mathematical foundation

Mỗi chu kỳ dài `T_epoch` có ngân sách `P_opt = C_cpu − R_C − c_ctl`, trong đó `R_C` là phần dành riêng cho lệnh và `c_ctl` là chi phí điều phối. Cấu hình cuối giữ khoản cho mượn của lệnh bằng không; biến thể cho mượn đã bị bác bỏ vì CPU đã tiêu không thu hồi được và độ trễ thu hồi có đuôi dài. Nhu cầu `W_k` đổi thành `d_k = W_k / T_epoch`. Khi tổng nhu cầu vượt ngân sách, bộ lập lịch giải `f_k = min(d_k, w_k·θ)` với `Σf_k = P` bằng rót nước theo lớp.

Chỉ số mục tiêu tính trên cohort job đến trong `[t_0, t_0+H)`: `X̃ = (s_T + s_E + s_Q)/3`, với `s_k = V_k / V_k^off`. Job đến trong drain có thể hoàn tất nhưng không nằm trong mẫu số. Một bản latest bị thay không phải giá trị offered riêng nên cả utility được chào và công việc tương ứng đều bị loại khỏi kế toán. Node-side drop được đếm riêng vì mẫu rơi trước khi tới gateway không thể cứu bằng CPU.

Chi phí ingest theo lô là `c(β) = c_f + β·c_m`. Năng lực giới hạn bởi CPU, bộ ghi và uplink: `X_cap = min(X_cpu, X_writer, R_up/b_sample)`, với `X_cpu(β) = f_T/(c_f/β + c_m)`. Các hằng số hiệu chuẩn từ thiết bị thật gồm `c_f = 158,25 µs`, `c_m = 10,81 µs`, writer khoảng 72.300 mẫu/giây, egress `200 µs` cố định và `40 ns/byte`, query `791,25 µs`, tỉ lệ utility `1:0.02:400`, sàn `0,02` và horizon 40 epoch.

Quy tắc lợi nhuận thực tế định nghĩa `y_k = E_k/W_k^tot` khi lớp đã kiếm được utility, ngược lại dùng prior `U_k/c_k`. Trọng số là `w_k = y_k/V_k^off`, chuẩn hóa và chặn dưới bằng sàn chống đói. Lớp có `E_k/V_k^off ≥ 1` được coi là đã đóng gap và không nhận thêm CPU. Chia cho offered utility đổi utility thô thành phần đóng góp vào `X̃`, làm quy tắc tự thích ứng quy mô: cùng một core·s chiếm phần lớn offered utility ở tám nút nhưng phần nhỏ ở 1500 nút. Quy tắc có ba tính chất thiết kế: an toàn khởi động, bão hòa khi gap đóng và thích ứng quy mô. Đây là tính chất của quy tắc, không phải chứng minh tối ưu.

## 4. Implementation — Triển khai

Bộ lập lịch là hàm thuần nhận offered utility, earned utility, work luỹ kế, prior, sàn và demand, trả về ba phần ngân sách. Simulator dựng input từ trạng thái job; gateway dựng input từ counter tăng tại ingress, ACK, egress và hoàn tất query. Hai đường cùng gọi một hàm quyết định nên phép so sánh đo nguồn số và workload, không phải hai hiện thực khác nhau của cùng quy tắc. Một test trong mã khóa ba bất biến: cùng input cho cùng output, gap đóng nhận trọng số không và sàn được tôn trọng.

Counter của gateway được phân lớp rõ. Offered telemetry tăng khi batch từ board được chấp nhận; earned telemetry chỉ tăng khi ACK xóa đúng một dòng ledger. Offered egress tăng khi batch vào trạng thái pending, không phải lúc egress, vì job egress tồn tại ngay sau khi ghi bền. Earned egress tăng tại ACK. Offered query tăng khi truy vấn có deadline được tạo; earned query chỉ tăng nếu trả lời trước hạn. Một lỗi từng mắc phải là tăng offered egress chỉ sau egress thành công, khiến quy tắc thấy không có cầu egress và không bao giờ cấp CPU cho egress; lỗi này đã sửa trước khi chạy sweep hợp lệ.

Mỗi epoch ở gateway bắt đầu bằng snapshot counter dưới cùng một khóa, sau đó đánh giá quy tắc và gửi prefix ledger nằm trong quota egress. ACK đến sau khi process thoát vẫn được chờ trong cửa sổ đo; ACK trùng không tăng earned. Gateway phát telemetry vào chính họ topic nó subscribe nên phải ghi nhớ id đã gửi và bỏ echo. Với luồng history, mọi byte được giữ; với luồng latest, bản cũ chưa gửi bị thay và offered utility bị xóa. Coalescing làm thay đổi cái allocator nhìn thấy ở epoch sau, giải thích tại sao hai cơ chế chồng lấn.

Prototype gồm ba board vật lý ESP32-S3, ESP32D/CH340 và ESP32-CAM/CP2102, broker TLS qua forwarder Jetson, gateway Go với ledger SQLite và cloud service ghi TimescaleDB rồi ACK sau commit. Ba lỗi tích hợp được sửa trước đo: backend chỉ nhận timestamp tối đa sáu chữ số thập phân, schema phải đủ migration, và topic suffix phải lấy sensor id từ payload. Firmware dùng một message id cho cả boot nên gateway viết lại id theo first_sequence. Hai sweep vô hiệu được giữ kèm đính chính: một sweep dùng cờ boolean sai cú pháp khiến các flag sau bị bỏ qua, sweep kia đọc counter query ở thời điểm khác counter lớp. Cả hai không đóng góp số liệu.

Simulator nhận workload tổng hợp và trace-driven. Trace derive rate từ batch size và p95 inter-arrival đo được, byte-per-sample từ payload thật. Chế độ trace thứ hai suy egress từ traffic node thay vì volume cố định. Cả hai chạy cùng allocator và cùng gate test, nên khác kết quả đến từ workload hoặc nguồn số, không đến từ quy tắc quyết định.

Các cơ chế bị bác bỏ được trình bày như phần giải thích thiết kế. Lease dời công việc về phía drain nhưng tiết kiệm quá ít fixed cost. Sàn thời hạn lấy CPU từ egress hoặc query vốn đã bị giới hạn bởi tài nguyên khác. Gap weight coi mọi thiếu hụt đều có thể bù bằng CPU; drop-aware và adaptive cải thiện một số ca nhưng thua semantic-only ở quy mô lớn. Regime selector thắng baseline ở 1500–2000 nút nhưng paired mean âm so với semantic-only. Những thất bại này dẫn đến quy tắc lợi nhuận thực tế.

## 5. Result and discussion

Bảng dưới đây tóm tắt các kết quả chính. Các số được đối chiếu trực tiếp từ CSV đóng băng; không số mới được tạo khi viết đề cương này.

| Tập đo | Semantic-only | Backlog-only | Kết hợp |
|---|---:|---:|---:|
| 36 cấu hình nhiễu tham số | +0,0964 | — | +0,2020 |
| Holdout 32 cấu hình, 8 nút | +0,0721 | +0,1694 | +0,1959 |
| Holdout 32 cấu hình, 1000/1600 nút | +0,0525 | +0,0758 | +0,0793 |
| 11 trace board thật | +0,0564 | +0,0955 | +0,1053 |

Trên lưới 36 cấu hình, bootstrap theo cụm chín ô cho các cận dưới dương, nên kết luận không phụ thuộc vào giả định 36 ô độc lập. Tuy lưới này là calibration cho quy tắc yield, nó cho thấy gain không phải artefact của một workload và vẫn đứng vững trước EDF, backpressure và BatchIT. Trên holdout mới, bốn nhánh ablation cho thấy riêng semantic +7,21 và +5,25 điểm phần trăm, riêng backlog +16,94 và +7,58, còn kết hợp +19,59 và +7,93. Hai phần chồng lấn: interaction là −4,56 và −4,90 điểm phần trăm, âm ở 14/16 ô, nên các gain không được cộng.

Ở quy mô 1200–3200 nút, kết hợp thắng fair_queue 16/16 nhưng tiêu chí strict so với semantic-only trượt: tám thắng, bảy hòa, một thua, paired mean +0,0171 với CI [0,0020, 0,0322] và sign test 8/16. Đăng ký có lỗi khi `rm=8/n` làm rate mỗi node bằng không ở 2400/3200, khiến 12/16 instance thoái hóa. Tập con 1200/1600 cho mean +0,0351 và CI [0,0098, 0,0604] nhưng chỉ mang tính mô tả. Ở `em=0,5` quy tắc thua −2,31 điểm; ở tải rất cao `rm=1` hai chính sách xấp xỉ nhau.

Trace thật là ranh giới quan trọng nhất. Semantic dương 11/11 trace, backlog và kết hợp chỉ dương 8/11. Ba trace thua gồm `rate1000-int250`, `rate1000-int500` và `rate2000-int100`, đều là uplink chậm và rơi mẫu nặng. Đây không phải lỗi đo mà là điểm dữ liệu xác nhận biên của đường bao. Độ nhạy metric qua `H ∈ {20,40,80}` và ba tỉ lệ utility giữ nguyên dấu ở 18/18 ô. Cận trên best-of-policy cho thấy gain thực lớn hơn khoảng headroom còn lại 3,24 lần trên holdout, nhưng không phải oracle. Bộ phân loại đường bao bằng counter đơn giản chỉ khớp 3/11, 2/32 và 7/16, nên đường bao hiện là mô tả, chưa tiên đoán được.

M5 plumbing chạy 24/24 lượt hợp lệ: mỗi batch đúng 40 dòng, không batch lỗi, đủ ba sensor. Ở tải khan, nhánh xấp xỉ tỉ lệ cầu commit 22.587 mẫu so với 14.587 của chia đều, tăng 55%; ở tải danh nghĩa gần bằng nhau. Nhánh semantic và both commit ít hơn 17–70% vì gộp history là mất dữ liệu, đúng dự đoán kiểm tra hợp lệ. M5 cơ chế chạy 18/18 lượt. Ở tải khan, yield thắng fair 3/3 vòng với paired +0,1027 và commit 14.480 so với 9.547 dòng. Ở tải danh nghĩa, yield commit nhiều nhất 19.787 dòng nhưng `X̃_gw` thấp nhất 0,7675 do 23,33% query trễ hạn. Tiêu chí M1 và M3 trượt; M2 đạt một phần; M4 đạt. Xấp xỉ tỉ lệ cầu dẫn `X̃_gw` ở cả hai tải. HIL vì thế xác nhận yield thắng chia đều khi CPU khan, không xác nhận yield là chính sách tốt nhất trên phần cứng.

Thảo luận nên đọc các con số như ba câu trả lời khác nhau. Gain in-sample 20,20 điểm là calibration. Gain holdout 0,0171 điểm là ước lượng ngoài mẫu so với baseline mạnh nhất. Gain HIL 0,1027 là thước đo trên CPU thật so với chia đều trong chế độ khan. Đường bao nối ba con số này lại và là đóng góp được phép viết. Không được viết cộng +7,2 + 16,9, dominance strict, thắng ở `em ≤ 0,5`, field evaluation, hay bằng chứng semantic trên HIL.

## 6. Future work

Ba hướng tiếp theo được xác định từ chính ranh giới đã đo. Thứ nhất, cần detector trực tuyến quyết định khi nào bật quy tắc. Gate 15 cho thấy bộ phân loại một bước bằng counter tĩnh thất bại; detector mới nên quan sát sự đổi của `s_E` khi tăng cấp phát có kiểm soát, và độ trễ cùng tỉ lệ cảnh báo sai phải được đăng ký trước khi đánh giá. Thứ hai, firmware cần phát luồng latest có version để đóng góp ngữ nghĩa được đo trên cùng đường phần cứng; điều này đòi counter phiên bản sống qua reboot và hợp đồng backend không coi supersession là mất dữ liệu. Thứ ba, cần lặp workload độc lập và triển khai vật lý lớn hơn ba board trước khi tuyên bố ngoài phạm vi đã đo. Cận trên chặt hơn best-of-policy cũng sẽ giúp diễn giải headroom.

Bản thảo journal hiện đạt 15 trang, 12 hình, 19 bảng và 40 tài liệu tham khảo, đã đưa vào repo và đồng bộ GitHub. Các kết quả âm được giữ nguyên trong limitations; bằng chứng đóng băng và có thể tái tạo từ mã nguồn công bố cùng bài.
