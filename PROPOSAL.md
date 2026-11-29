# Backlog-Aware CPU Scheduling with an Operating Envelope for Resource-Constrained IoT Gateways

## Abstract

Gateway IoT có ngân sách xử lý cố định nhưng phải phục vụ cùng lúc bốn việc: nhận dữ liệu cảm biến, gửi dữ liệu đã lưu lên máy chủ, trả lời truy vấn và chuyển lệnh điều khiển. Khi tải tăng hoặc đường truyền lên chậm lại, nút thắt có thể chuyển từ bộ xử lý sang bộ ghi hoặc đường truyền. Các cách xử lý như tăng kích thước lô hay giữ ưu tiên cố định khi đó không cải thiện được chất lượng phục vụ. Đề tài tập trung vào thiết kế một cơ chế lập lịch CPU theo chu kỳ ngắn, có khả năng tự điều chỉnh theo kết quả thực tế của từng lớp công việc. Sau đó, nghiên cứu xác định đường bao vận hành của cơ chế đó, tức là nêu rõ phạm vi mà cơ chế phát huy tác dụng.

Ý tưởng cốt lõi là không ấn định trước phần CPU của mỗi lớp chỉ dựa trên độ dài hàng đợi, mà căn cứ vào hiệu quả mà CPU vừa tạo ra. Một lớp đang chuyển hóa CPU thành dữ liệu được máy chủ xác nhận sẽ giữ hoặc tăng phần CPU; một lớp tiêu CPU nhưng không tạo ra kết quả tương ứng thì bị giảm phần cấp phát.

Quá trình đánh giá sử dụng mô phỏng hiệu chuẩn bằng số đo trên thiết bị thật, nhiễu tham số đăng ký trước, mô hình thử nghiệm gồm nút ESP32, gateway Jetson Nano và máy chủ, tập thử nghiệm độc lập, cùng các bản ghi tín hiệu từ ba thiết bị ESP32 khác loại. Kết quả cho thấy cơ chế lập lịch đề xuất cải thiện chất lượng phục vụ khi CPU là nút thắt và giảm nhẹ khi đường truyền lên là nút thắt. Như vậy, đóng góp của đề tài trước hết là bộ lập lịch CPU tự điều chỉnh theo kết quả thực tế; đường bao vận hành đo bằng số liệu là phần dùng để nêu rõ khi nào nên bật cơ chế và khi nào nên giữ chia đều. Nghiên cứu tiếp theo hướng tới nhận diện tự động nút thắt và thử trên nhiều thiết bị hơn.

## Index terms

IoT edge gateway, CPU scheduling, backlog-aware resource allocation, service-gap feedback, stream semantics, operating envelope, measurement-driven evaluation.

## 1. Introduction

Các mạng cảm biến đang được triển khai ngày càng rộng rãi trong sản xuất, giám sát môi trường và cơ sở hạ tầng. Ở nhiều nơi, hàng trăm đến hàng nghìn nút cảm biến cùng gửi dữ liệu về một điểm tập trung. Điểm này là một gateway IoT đặt giữa các nút cảm biến và máy chủ có nhiệm vụ nhận dữ liệu, lưu trữ tạm thời, chuyển tiếp lên máy chủ, trả lời truy vấn và truyền lệnh điều khiển xuống. Tài nguyên của gateway là cố định, trong khi số nút và tần suất dữ liệu tăng. Trong vận hành thực tế, các công việc kể trên không diễn ra riêng lẻ. Khi nhiều nút cùng gửi dữ liệu, khi có truy vấn cần xử lý gấp, hoặc khi đường truyền lên máy chủ bị gián đoạn rồi phục hồi, dữ liệu tồn đọng tăng nhanh và cả bốn công việc cùng tranh một bộ xử lý. Nơi giới hạn tốc độ xử lý của gateway không cố định, có lúc là bộ xử lý, có lúc là bộ ghi dữ liệu hoặc đường truyền. Một cách phân bổ được thiết kế cho tình huống cụ thể có thể trở nên vô ích khi tình huống thay đổi.

Các cách xử lý thường dùng hiện nay chỉ giải quyết được một phần vấn đề. Tăng kích thước lô dữ liệu gửi đi giúp giảm chi phí cố định trên mỗi lần xử lý nhưng không giảm chi phí tính trên từng mẫu, đồng thời có thể làm chậm thời hạn phản hồi. Giữ ưu tiên cố định cho từng loại công việc thì đơn giản nhưng không phản ánh được loại công việc nào đang thực sự tạo ra kết quả. Dành riêng một phần tài nguyên cho lệnh điều khiển bảo vệ được thời hạn của lệnh, nhưng chưa trả lời vấn đề chia phần xử lý cho các công việc còn lại như thế nào. Khi nút thắt nằm ở bộ ghi hoặc đường truyền, dồn thêm bộ xử lý cho một công việc không làm nó nhanh hơn.

Từ bối cảnh đó, vấn đề cần giải quyết của đề tài là: Làm thế nào để một gateway có ngân sách xử lý cố định tự điều chỉnh việc phân bổ tài nguyên xử lý theo kết quả công việc thực sự, đồng thời nhận thức phạm vi mà cách điều chỉnh đó có lợi để quay lại các phương pháp chia khác khi không còn phù hợp. Đề tài tập trung phát triển cơ chế phân bổ và xác định đường bao vận hành của cơ chế ấy.

Nghiên cứu giải quyết vấn đề bằng một bộ lập lịch chạy theo chu kỳ ngắn. Thay vì căn cứ vào độ dài hàng đợi, bộ lập lịch căn cứ vào việc công việc nào dùng bộ xử lý tạo ra dữ liệu được máy chủ xác nhận thì giữ hoặc tăng phần xử lý; công việc nào tiêu bộ xử lý mà không tạo ra kết quả tương ứng thì bị giảm phần cấp phát. Bên cạnh cơ chế chính, nghiên cứu xét thêm một trường hợp riêng: có những luồng dữ liệu mà ứng dụng chỉ cần giá trị mới nhất. Chẳng hạn, với một cảm biến nhiệt độ, người dùng quan tâm đến nhiệt độ hiện tại hơn là các giá trị đo từ vài giây trước vẫn còn chưa kịp gửi đi. Với luồng này, khi giá trị mới xuất hiện trước khi giá trị cũ được chuyển đi, hệ thống bỏ giá trị cũ và chỉ giữ giá trị mới; trường hợp này được ghi nhận riêng là dữ liệu đã được gộp, không tính là mất dữ liệu.

Phạm vi đề tài giới hạn ở một gateway, chu kỳ điều chỉnh ngắn và ba nhóm công việc cạnh tranh trực tiếp. Các hướng như xử lý theo lô, cho mượn ngân sách hay điều tiết đầu vào được giữ làm điểm so sánh. Kết quả gồm mô phỏng hiệu chuẩn bằng số đo trên thiết bị thật, các lượt thử nghiệm với tham số đăng ký trước, tập kiểm tra độc lập và các bản ghi tín hiệu thu từ ba thiết bị vật lý.

## 2. Related work

Phần Introduction đã nêu bốn thực tế mà một gateway IoT phải đối mặt: tải tăng đột ngột, nơi giới hạn tốc độ có thể đổi chỗ, bốn công việc cùng tranh một bộ xử lý, và có luồng chỉ cần giữ giá trị mới nhất. Các nghiên cứu dưới đây được nhóm theo chính những thực tế đó. Cách nhóm này giúp thấy rõ mỗi hướng giải quyết được gì và còn bỏ sót gì trước khi xác định đóng góp của đề tài.

Hướng thứ nhất là gom dữ liệu để giảm chi phí cố định. BatchIT và cách gom gói của Nagle giảm số lần xử lý bằng cách gửi nhiều mẫu trong cùng một lô. Cách này có ích khi chi phí khởi tạo một lô lớn, nhưng chi phí tính trên từng mẫu vẫn còn và lô càng lớn thì thời hạn phản hồi càng dễ bị trễ. Như vậy, hướng này giảm một phần chi phí chứ không giải quyết được việc phân bổ bộ xử lý khi nhiều công việc tranh nhau.

Hướng thứ hai là chia tài nguyên theo nhu cầu hoặc theo độ dài hàng đợi. Fair queueing có trọng số, max-min, các biến thể trên switch lập trình được và các cơ chế kiểm soát quá tải trong microservice là nền tảng để chia công bằng và giữ thời hạn. Các cách này thường lấy trọng số từ lượng công việc đang chờ hoặc từ nhu cầu khai báo. Điểm chung là chúng coi mọi thiếu hụt đều có thể cứu bằng thêm bộ xử lý. Trong khi đó, một thiếu hụt do đường truyền chậm hay do mẫu đã rơi ngay tại nút cảm biến thì không thể cứu bằng CPU. Đề tài giữ lại nguyên tắc chia của max-min nhưng đổi nguồn trọng số.

Hướng thứ ba là bảo vệ thời hạn và ưu tiên luồng điều khiển. Các nghiên cứu về điều phối theo thời hạn cứng và dành riêng tài nguyên cho luồng quan trọng bảo vệ rất tốt thời hạn của lệnh điều khiển. Điều này khớp với nhận xét ở phần Introduction: dành một phần tài nguyên cho lệnh là cần thiết. Tuy nhiên, các nghiên cứu này dừng lại ở việc bảo vệ luồng đó, chưa trả lời câu hỏi còn lại là chia phần xử lý còn lại cho ba công việc kia như thế nào khi nút thắt thay đổi.

Hướng thứ tư là độ mới của dữ liệu và ngữ nghĩa luồng. Các nghiên cứu về độ mới thông tin đo mức độ cập nhật của trạng thái; MQTT retained giữ giá trị cuối tại máy trung chuyển nhưng vẫn chuyển mọi cập nhật tới người nhận. Đây là điểm khác với cơ chế được nêu trong Introduction: đề tài bỏ giá trị cũ chưa gửi ngay trước khi truyền, thay bằng giá trị mới và ghi nhận riêng. Giữ độ trễ cập nhật nhỏ và bỏ bớt cập nhật dư thừa không phải lúc nào cũng dẫn đến cùng một quyết định truyền, nên hai hướng này bổ trợ chứ không trùng nhau.

Hướng thứ năm là điều phối biên và phản hồi áp lực. INVAR, EdgeCore, Tango, các nghiên cứu chuyển tác vụ theo phụ thuộc, điều khiển theo áp lực hàng đợi và kiến trúc đám mây – biên – thiết bị cho thấy trọng số tài nguyên thường gắn chặt với năng lượng, phụ thuộc tác vụ hoặc độ trễ. Đề tài cùng họ về ý tưởng phản hồi nhưng hẹp hơn: một gateway đơn, ngân sách cố định, chu kỳ điều chỉnh ngắn và ba nhóm công việc cạnh tranh trực tiếp, không giả định một lớp điều phối giàu tài nguyên.

Từ năm hướng trên có thể thấy một khoảng trống chung. Các hướng một và ba giảm chi phí hoặc bảo vệ thời hạn nhưng không tự điều chỉnh theo kết quả thực tế. Hướng hai tự điều chỉnh theo hàng đợi, nhưng vẫn coi mọi thiếu hụt đều cứu được bằng CPU. Hướng bốn xử lý ngữ nghĩa dữ liệu mà không quyết định phân bổ bộ xử lý. Hướng năm có phản hồi nhưng đặt trong hệ thống lớn hơn một gateway. Đặc biệt, không hướng nào nêu rõ phạm vi mà cơ chế của mình có lợi và phạm vi nên quay lại cách chia đơn giản. Đề tài lấp khoảng trống đó bằng ba điểm: lấy trọng số từ dữ liệu đã được máy chủ xác nhận thay vì từ độ dài hàng đợi, tách riêng cơ chế giá trị mới nhất để không gộp phần cải thiện, và đưa ra đường bao vận hành mô tả nơi nên bật cơ chế và nơi nên giữ chia đều. Đây là phần mở rộng của max-min và phản hồi áp lực, không phải sự thay thế các hướng trên.

Bảng dưới đây đối chiếu trực tiếp các hướng đó với phương pháp đề xuất theo đúng các tiêu chí đã nêu ở phần Introduction.

| Hướng hoặc cách tiếp cận | Ý tưởng chính | Giải quyết được gì | Giới hạn so với vấn đề của đề tài |
|---|---|---|---|
| Gom dữ liệu (BatchIT, Nagle) | Gửi nhiều mẫu trong cùng một lô | Giảm chi phí cố định trên mỗi lần xử lý | Không giảm chi phí trên từng mẫu; có thể làm trễ thời hạn phản hồi |
| Chia theo nhu cầu hoặc hàng đợi (fair queueing, max-min, áp lực hàng đợi) | Trọng số lấy từ lượng công việc đang chờ | Chia công bằng, kiểm soát quá tải | Coi mọi thiếu hụt đều cứu được bằng CPU; không phân biệt mẫu đã rơi hay đường truyền chậm |
| Bảo vệ thời hạn, dành riêng tài nguyên | Ưu tiên cứng cho luồng có thời hạn | Bảo vệ lệnh điều khiển | Chưa trả lời cách chia phần xử lý còn lại khi nút thắt đổi chỗ |
| Độ mới và ngữ nghĩa luồng (độ mới thông tin, MQTT retained) | Đo độ mới, giữ giá trị cuối tại máy trung chuyển | Phản ánh trạng thái mới nhất | Vẫn chuyển mọi cập nhật; không quyết định phân bổ bộ xử lý |
| Điều phối biên (INVAR, EdgeCore, Tango, chuyển tác vụ) | Chia theo inversion, phụ thuộc và năng lượng | Xử lý hệ thống nhiều người dùng, nhiều lớp | Giả định lớp điều phối giàu tài nguyên, khác gateway đơn ngân sách cố định |
| Phương pháp đề xuất | Trọng số từ dữ liệu được máy chủ xác nhận; tách riêng cơ chế giá trị mới nhất; kèm đường bao vận hành | Tự điều chỉnh theo kết quả thực tế và nêu rõ nơi nên bật cơ chế, nơi nên giữ chia đều | Giới hạn ở một gateway, chu kỳ ngắn, ba nhóm công việc; đường bao hiện mới chỉ là mô tả |

Bảng trên cho thấy phương pháp đề xuất không thay thế các hướng kia mà đứng trên nền max-min và phản hồi áp lực, chỉ đổi nguồn trọng số và bổ sung phần xác định phạm vi áp dụng. Phần tiếp theo trình bày ký hiệu và quy tắc toán học của cơ chế đó.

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
