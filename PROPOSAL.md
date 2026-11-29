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

Phần trước đã chỉ ra khoảng trống mà đề tài cần lấp: trọng số phải lấy từ kết quả thực tế chứ không từ độ dài hàng đợi. Phần này đặt nền tảng cho lựa chọn đó. Động cơ của đề tài không phải là thêm một trọng số tùy ý vào bộ lập lịch, mà là trả lời một câu hỏi rất cụ thể: dồn thêm bộ xử lý cho một công việc có tạo ra kết quả hay không. Câu trả lời chỉ có thể đưa ra sau khi định nghĩa bốn thứ theo đúng thứ tự: chu kỳ điều khiển, mục tiêu cần đạt, chi phí của từng thao tác, và giá trị mà công việc kiếm được. Toàn bộ quy tắc ở các phần sau chỉ là hệ quả của bốn định nghĩa này.

Để tiện đối chiếu, mỗi công thức được đánh số liên tục từ (1) đến (21), và ngay bên dưới là chú thích từng ký hiệu xuất hiện trong công thức đó. Các con số dùng trong công thức đều lấy từ bản thảo đã đóng băng, không có giá trị mới được tạo khi viết đề cương này.

### 3.1. Chu kỳ điều khiển và ngân sách xử lý

Bộ lập lịch không quyết định liên tục mà làm việc theo từng chu kỳ dài `T_epoch`. Trên phần cứng thử nghiệm, bộ đếm thời gian kích hoạt sau mỗi 500 mili-giây. Ở mỗi lần kích hoạt, gateway chụp đồng thời các bộ đếm dưới cùng một khóa, áp dụng quy tắc, rồi mới gửi một phần dữ liệu đã lưu nằm trong phần xử lý được cấp. Việc chụp đồng thời bảo đảm các số liệu về giá trị, công việc và truy vấn cùng thu về một thời điểm.

Ngân sách xử lý dành cho ba lớp được tối ưu trong mỗi chu kỳ là:

```
P_opt = C_cpu − R_C − c_ctl                                   (1)
```

- `P_opt` — ngân sách thực tế dành cho ba lớp dữ liệu cảm biến, dữ liệu đã lưu và truy vấn, tính bằng lõi.
- `C_cpu` — năng lực xử lý toàn bộ của gateway.
- `R_C` — phần bảo lưu cho lệnh điều khiển; luôn được giữ lại và không bao giờ bị cắt.
- `c_ctl` — chi phí điều phối của chính bộ lập lịch trong một chu kỳ.

Cấu hình cuối giữ khoản cho mượn của lệnh bằng không. Biến thể từng thử cho mượn viết là:

```
P = P_opt + b_C                                                (2)
```

- `P` — ngân sách tổng trong biến thể cho mượn.
- `b_C` — phần xử lý nhàn rỗi của lệnh được mượn, rồi thu hồi ở ranh giới chu kỳ sau.

Biến thể (2) bị loại vì bộ xử lý đã tiêu thì không thu hồi lại được, còn độ trễ thu hồi có đuôi dài: khoảng 434 mili-giây trong một lượt tranh chấp, so với 0,037 mili-giây trong lượt nhẹ. Con số này được giữ lại như bằng chứng tiêu cực, không phải thông số cần chỉnh.

Nhu cầu của lớp `k` trong một chu kỳ được đổi sang số lõi tương đương:

```
d_k = W_k / T_epoch                                            (3)
```

- `d_k` — nhu cầu xử lý của lớp `k` trong một chu kỳ, tính bằng lõi.
- `W_k` — khối lượng công việc đã đăng ký của lớp `k`, tính bằng lõi·giây.
- `T_epoch` — độ dài một chu kỳ điều khiển, bằng 500 mili-giây trên phần cứng thử nghiệm.

Tổng nhu cầu của ba lớp là:

```
D = Σ_k d_k                                                    (4)
```

- `D` — tổng nhu cầu xử lý của cả ba lớp trong một chu kỳ.
- `k` — chỉ số lớp, nhận giá trị T cho dữ liệu cảm biến, E cho dữ liệu đã lưu và Q cho truy vấn.
- `d_k` — nhu cầu của từng lớp như đã định nghĩa ở (3).

Nếu `D ≤ P_opt`, mọi lớp đều nhận đủ `d_k` và không cần phân bổ. Tranh chấp chỉ xuất hiện khi `D > P_opt`. Khi đó bộ lập lịch phải chọn phần `f_k` thực sự cấp cho từng lớp sao cho toàn bộ ngân sách được dùng hết:

```
Σ_k f_k = P_opt                                                (5)
```

- `f_k` — phần xử lý thực sự được cấp cho lớp `k`, tính bằng lõi.
- `P_opt` — ngân sách cần phân chia, lấy từ (1).

Đây chính là điểm mà một quy tắc phân bổ trở nên cần thiết, và cũng là điểm mà cách phân bổ cố định ở phần Introduction bắt đầu thất bại.

### 3.2. Mục tiêu: giá trị phục vụ chuẩn hóa

Ba lớp công việc có đơn vị hoàn toàn khác nhau, nên để so sánh chúng đề tài đưa tất cả về cùng một thước đo gọi là giá trị phục vụ. Mỗi đơn vị công việc có mức giá trị đã đăng ký:

```
u_T = 1                                                        (6a)
u_E = 0,02                                                     (6b)
u_Q = 400                                                      (6c)
```

- `u_T` — giá trị cho mỗi mẫu dữ liệu cảm biến.
- `u_E` — giá trị cho mỗi byte dữ liệu đã lưu.
- `u_Q` — giá trị cho mỗi truy vấn được trả lời đúng hạn.

Tương ứng với chi phí xử lý `c_k` của từng lớp, mật độ giá trị trên chi phí là `u_k / c_k`. Tỉ lệ `1 : 0,02 : 400` trong các bảng thông số chính là ba số ở (6a) đến (6c), theo thứ tự dữ liệu cảm biến, dữ liệu đã lưu và truy vấn. Đây là hợp đồng đã khai báo, không phải kết quả đo của một tập tải cụ thể.

Mục tiêu được tính trên tập công việc đến trong cửa sổ `[t_0, t_0 + H)`, với `H = 40` chu kỳ. Với lớp `k`, gọi `V_k^off` là giá trị được chào và `V_k` là giá trị thực sự hoàn thành. Tỉ lệ phục vụ của lớp là:

```
s_k = V_k / V_k^off                                            (7)
```

- `s_k` — tỉ lệ giữa giá trị hoàn thành và giá trị được chào của lớp `k`.
- `V_k` — giá trị thực sự hoàn thành trong cửa sổ đang xét.
- `V_k^off` — giá trị được chào của công việc đến trong cùng cửa sổ.

Chỉ số tổng hợp là trung bình của ba tỉ lệ:

```
X̃ = (s_T + s_E + s_Q) / 3                                      (8)
```

- `X̃` — chỉ số cần tối đa, là giá trị phục vụ chuẩn hóa của toàn gateway.
- `s_T`, `s_E`, `s_Q` — tỉ lệ phục vụ của ba lớp theo (7).
- `3` — số lớp; hệ số bằng nhau phản ánh hợp đồng đã khai báo ở trên.

Khi giá trị được chào được khai báo đúng, mỗi tỉ lệ nằm trong đoạn `0 ≤ s_k ≤ 1`, suy ra:

```
0 ≤ s_k ≤ 1   →   0 ≤ X̃ ≤ 1                                   (9)
```

- `s_k` — tỉ lệ của từng lớp, không vượt quá một vì không thể hoàn thành nhiều hơn giá trị đã chào.
- `X̃` — trung bình của ba tỉ lệ nên cũng nằm trong đoạn từ 0 đến 1.

Đây là lý do `V_k^off` phải được kế toán cẩn thận: nếu giá trị được chào bị tính sai, toàn bộ thước đo (8) mất ý nghĩa. Ba quy ước cần nêu rõ ngay từ đầu vì chúng quyết định `V_k` và `V_k^off`:

- Dữ liệu cảm biến hoặc dữ liệu đã lưu chỉ được coi là hoàn tất khi máy chủ gửi xác nhận sau khi đã ghi bền; truy vấn chỉ được tính khi có câu trả lời trước hạn.
- Công việc đến trong giai đoạn xả dữ liệu tồn đọng có thể hoàn tất nhưng không nằm trong mẫu số của cửa sổ đang xét.
- Một bản dữ liệu bị bản mới thay thế không được xem là một giá trị được chào riêng, nên cả giá trị lẫn khối lượng công việc của nó đều bị loại khỏi kế toán. Vì vậy cơ chế giữ giá trị mới nhất không thể làm chỉ số (8) tăng giả tạo.

Các kết quả cuối cùng được giữ riêng thay vì gộp vào một bộ đếm: đã ghi nhận, đã trả lời đúng hạn, hết hạn, bị từ chối, bị rơi tại nút, và đã bị thay. Phân biệt chúng là cần thiết vì một lớp tiêu bộ xử lý vào công việc hết hạn hay mất mẫu sẽ có tỉ lệ giá trị trên công việc thấp, trong khi lớp có công việc kết thúc bằng xác nhận thì tỉ lệ này cao. Gộp tất cả vào một bộ đếm "trễ" sẽ xóa sạch sự khác biệt ấy, và quy tắc ở mục 3.5 sẽ không còn gì để bám vào.

### 3.3. Chi phí xử lý và giới hạn vật lý

Lý do đề tài không thể chỉ tăng kích thước lô nằm ở mô hình chi phí. Với kích thước lô `β`, chi phí xử lý một lô gồm một phần cố định và một phần tỉ lệ với số mẫu:

```
c(β) = c_f + β · c_m                                           (10)
```

- `c(β)` — tổng chi phí xử lý cho một lô có `β` mẫu, tính bằng thời gian xử lý.
- `β` — số mẫu trong một lô.
- `c_f` — chi phí cố định cho mỗi lần bắt đầu lô, đo được là 158,25 µs.
- `c_m` — chi phí biên cho mỗi mẫu, đo được là 10,81 µs.

Chia (10) cho `β` ta được chi phí trên mỗi mẫu:

```
c_sample(β) = c_f / β + c_m                                    (11)
```

- `c_sample(β)` — chi phí trung bình tính trên một mẫu khi lô có `β` mẫu.
- `c_f / β` — phần chi phí cố định được chia đều cho `β` mẫu; số hạng này giảm dần khi `β` tăng.
- `c_m` — chi phí biên trên mỗi mẫu, không đổi theo `β`.

Khi lớp dữ liệu cảm biến nhận phần xử lý `f_T`, tốc độ tiếp nhận giới hạn bởi CPU là:

```
X_cpu(β) = f_T / (c_f/β + c_m)                                 (12)
```

- `X_cpu(β)` — số mẫu mỗi giây có thể tiếp nhận khi chỉ xét giới hạn CPU.
- `f_T` — phần xử lý cấp cho lớp dữ liệu cảm biến, tính bằng lõi.
- `c_f/β + c_m` — chi phí trên mỗi mẫu lấy từ (11).

Tăng `β` chỉ làm giảm số hạng `c_f/β`. Giới hạn của (12) là:

```
lim(β→∞) X_cpu(β) = f_T / c_m                                 (13)
```

- `lim(β→∞)` — giá trị tiến tới khi kích thước lô tăng rất lớn.
- `f_T` — phần xử lý cấp cho lớp dữ liệu cảm biến.
- `c_m` — chi phí biên trên mỗi mẫu; đây là phần không thể triệt tiêu bằng tăng lô.

Nói cách khác, tăng lô không bao giờ xóa được chi phí `c_m` trên từng mẫu. Hơn nữa, tốc độ đầu cuối còn bị chặn bởi bộ ghi và đường truyền lên:

```
X_cap = min{ X_cpu , X_writer , R_up / b_sample }             (14)
```

- `X_cap` — tốc độ đầu cuối thực sự đạt được, bằng nhỏ nhất của ba trần.
- `X_cpu` — trần do bộ xử lý, lấy từ (12).
- `X_writer` — năng lực ghi của kho dữ liệu, đo được khoảng 72.300 mẫu/giây.
- `R_up` — băng thông đường truyền lên máy chủ.
- `b_sample` — số byte trên mỗi mẫu, dùng để đổi băng thông sang đơn vị mẫu/giây.

Từ (14) suy ra ba chế độ:

| Chế độ | Điều kiện | Dồn thêm CPU có tăng tốc độ không |
|---|---|---|
| Giới hạn bởi CPU | `X_cpu < X_writer` và `X_cpu < R_up/b_sample` | Có, cho đến khi chạm một trần khác |
| Giới hạn bởi bộ ghi | `X_writer < X_cpu` và `X_writer < R_up/b_sample` | Không |
| Giới hạn bởi đường truyền lên | `R_up/b_sample < min(X_cpu, X_writer)` | Không |

Bảng này là cơ sở toán học cho nhận xét ở phần Introduction: khi nút thắt không nằm ở bộ xử lý, dồn thêm bộ xử lý cho một công việc không làm nó nhanh hơn. Một bộ lập lịch không biết trạng thái của `X_writer` và `R_up` sẽ nhầm một giới hạn lưu trữ thành một thiếu hụt CPU và cấp nhầm tài nguyên. Đây là lý do đề tài không tối đa hóa kích thước lô một cách vô điều kiện.

Các hằng số dùng trong cả mô phỏng và gateway đều được hiệu chuẩn hoặc đăng ký trước:

| Hằng số | Giá trị | Nguồn |
|---|---|---|
| `c_f`, `c_m` | 158,25 µs; 10,81 µs | Đo trên Go/SQLite tại Jetson |
| Năng lực bộ ghi | khoảng 72.300 mẫu/giây | Đo được |
| Gửi dữ liệu đã lưu | 200 µs cố định + 40 ns/byte | Đăng ký |
| Truy vấn | 791,25 µs | Đăng ký |
| Tỉ lệ giá trị | 1 : 0,02 : 400 | Đăng ký |
| Sàn chống đói, cửa sổ | 0,02; 40 chu kỳ | Đăng ký |

### 3.4. Phân bổ theo max-min có trọng số

Khi `D > P_opt`, đề tài dùng phép phân bổ max-min có trọng số. Với trọng số `w_k` của mỗi lớp, phần cấp phát `f_k` được xác định bởi hệ thức:

```
f_k = min(d_k , w_k · θ)                                      (15)
Σ_k f_k = P_opt                                                (16)
```

- `f_k` — phần xử lý thực sự cấp cho lớp `k`, tính bằng lõi.
- `d_k` — nhu cầu của lớp `k` lấy từ (3); lớp dừng nhận thêm khi chạm mức này.
- `w_k` — trọng số của lớp `k`, được tính ở mục 3.5 và đưa vào đây.
- `θ` — mức nước chung được tăng dần; khi `θ` tăng, phần `w_k·θ` tăng theo cho đến khi chạm `d_k`.
- `P_opt` — ngân sách cần chia hết, lấy từ (1).

Một lớp nhận `w_k·θ` cho đến khi chạm đúng nhu cầu `d_k`; lúc đó lớp này bị đông lạnh tại `d_k` và phần còn lại được chia tiếp cho các lớp chưa bão hòa. Hai trường hợp giới hạn của (15) và (16) là:

```
Nếu Σ_k d_k ≫ P_opt  thì  f_k ≈ w_k · P_opt                    (17a)
Nếu Σ_k d_k ≤ P_opt   thì  f_k = d_k                           (17b)
```

- `Σ_k d_k` — tổng nhu cầu của ba lớp, tức `D` trong (4).
- `P_opt` — ngân sách sẵn có.
- `w_k · P_opt` — phần xử lý tỉ lệ với trọng số khi nhu cầu vượt xa ngân sách.
- `d_k` — nhu cầu đầy đủ của từng lớp trong trường hợp ngân sách đủ.

Nghĩa là khi nhu cầu vượt xa ngân sách, phép chia thực chất là chia theo trọng số; khi nhu cầu nhỏ, mỗi lớp nhận đúng nhu cầu của mình. Đây là quy tắc phân bổ, không phải tuyên bố tối ưu toàn cục. Đường lệnh điều khiển nằm ngoài phép chia này: nó nhận phần `R_C` đã bảo lưu ở (1) và không bao giờ bị tự cắt. Cách tách đó giữ cho phép so sánh trên phần cứng tập trung vào tương tác giữa ba lớp được tối ưu, thay vì một bảo đảm thời gian thực mà nền tảng không cung cấp được.

### 3.5. Lợi nhuận thực tế: nguồn của trọng số

Đây là phần cốt lõi của cơ sở toán học. Với lớp `k`, gọi `V_k^off` là giá trị được chào, `E_k` là giá trị đã kiếm được và `W_k^tot` là tổng bộ xử lý đã tiêu, tính bằng lõi·giây. Lợi nhuận thực tế trên mỗi lõi·giây được định nghĩa theo hai nhánh:

```
              ⎧ E_k / W_k^tot   khi E_k > 0 và W_k^tot > 0      (18a)
       y_k =  ⎨
              ⎩ u_k / c_k      trong mọi trường hợp còn lại    (18b)
```

- `y_k` — lợi nhuận thực tế của lớp `k`, tính bằng giá trị kiếm được trên một lõi·giây.
- `E_k` — giá trị đã kiếm được của lớp `k`; phải có xác nhận từ máy chủ hoặc câu trả lời đúng hạn.
- `W_k^tot` — tổng bộ xử lý đã tiêu cho lớp `k`, tính bằng lõi·giây; là mẫu số của nhánh (18a).
- `u_k` — giá trị trên một đơn vị công việc, lấy từ (6a) đến (6c) theo từng lớp.
- `c_k` — chi phí xử lý của lớp `k`; `u_k / c_k` là mật độ giá trị trên chi phí.

Nhánh (18b) là giá trị khởi đầu suy từ mật độ giá trị trên chi phí của lớp. Nó được dùng khi lớp chưa kiếm được gì, chẳng hạn ngay sau khi khởi động, để một lớp có công việc đầu tiên đắt không bị đói chỉ vì chưa có kết quả.

Trọng số thô của lớp là lợi nhuận thực tế chia cho giá trị được chào:

```
w_k^raw = y_k / V_k^off                                        (19)
```

- `w_k^raw` — trọng số thô của lớp `k`, trước khi chặn dưới và chuẩn hóa.
- `y_k` — lợi nhuận thực tế lấy từ (18a) hoặc (18b).
- `V_k^off` — giá trị được chào lấy từ (7).

Quy trình trong mỗi chu kỳ gồm bốn bước, nối tiếp đúng thứ tự:

1. Loại bỏ các lớp không có giá trị được chào hoặc đã đóng khoảng thiếu hụt theo (21).
2. Tính `y_k` theo (18a) hoặc (18b), rơi về mật độ `u_k/c_k` khi chưa có kết quả.
3. Chia cho `V_k^off` theo (19) và chặn dưới bởi sàn chống đói `ε`.
4. Chuẩn hóa rồi đưa vào phép max-min ở (15) và (16):

```
w_k = max(w_k^raw , ε) / Σ_j max(w_j^raw , ε)                  (20)
```

- `w_k` — trọng số cuối cùng của lớp `k`, có tổng bằng một sau khi chuẩn hóa.
- `w_k^raw` — trọng số thô từ (19).
- `ε` — sàn chống đói, cố định bằng 0,02 trong mọi thử nghiệm và không chỉnh trên tập kiểm tra độc lập.
- `j` — chỉ số chạy qua các lớp còn lại sau bước một; mẫu số là tổng trọng số thô đã chặn dưới.

Một lớp được coi là đã đóng khoảng thiếu hụt khi:

```
E_k / V_k^off ≥ 1   →   w_k = 0                                (21)
```

- `E_k / V_k^off` — tỉ lệ giá trị đã kiếm được trên giá trị được chào, chính là `s_k` trong (7).
- `w_k = 0` — lớp này bị loại khỏi phép phân bổ (15), vì thêm bộ xử lý không làm tăng mục tiêu (8).

Sàn chống đói trong (20) và điều kiện đóng khoảng thiếu hụt trong (21) là hai cơ chế ngược chiều nhưng bổ trợ: cái đầu bảo vệ lớp chưa có kết quả, cái sau ngăn lãng phí vào lớp đã xong việc.

Vì sao lại chia cho `V_k^off` ở (19)? Nếu chỉ dùng `y_k`, một lớp có giá trị được chào nhỏ sẽ luôn thắng một lớp có giá trị được chào lớn, dù đóng góp của chúng vào (8) như nhau. Chia cho `V_k^off` đổi lợi nhuận thô thành phần đóng góp vào trung bình ba tỉ lệ. Hệ quả là quy tắc tự thích ứng với quy mô: cùng một lõi·giây chiếm phần lớn giá trị được chào của dữ liệu cảm biến ở tám nút, nhưng chỉ chiếm phần nhỏ ở 1500 nút, khiến trọng số tự dịch sang lớp khác mà không cần đổi thông số.

Ví dụ minh họa cho (18) đến (20). Giả sử dữ liệu cảm biến được chào 100 đơn vị, đã kiếm 20 đơn vị sau 0,5 lõi·giây; dữ liệu đã lưu được chào 50 đơn vị, đã kiếm 10 đơn vị sau 0,2 lõi·giây; truy vấn đã kiếm đủ giá trị được chào và bị loại theo (21). Các bước tính được đặt cạnh nhau để dễ đối chiếu:

| Lớp | `V_k^off` | `E_k` | `W_k^tot` | `y_k` theo (18a) | `w_k^raw` theo (19) | `w_k` theo (20) |
|---|---:|---:|---:|---:|---:|---:|
| Dữ liệu cảm biến | 100 | 20 | 0,5 | 40 | 0,40 | 0,29 |
| Dữ liệu đã lưu | 50 | 10 | 0,2 | 50 | 1,00 | 0,71 |
| Truy vấn | — | đủ | — | — | — | 0 |

- Cột `V_k^off` là giá trị được chào; cột `E_k` là giá trị đã kiếm; cột `W_k^tot` là bộ xử lý đã tiêu.
- Cột `y_k` là thương số của hai cột trước đó theo (18a); cột `w_k^raw` là `y_k` chia cho `V_k^off`.
- Cột `w_k` là kết quả chuẩn hóa: `0,40/(0,40+1,00) ≈ 0,29` và `1,00/(0,40+1,00) ≈ 0,71`.

Nếu byte dữ liệu đã lưu bị đường truyền lên chặn, `E_E` ngừng tăng trong khi `W_E^tot` vẫn tăng, nên `y_E` theo (18a) giảm và bộ xử lý dịch về dữ liệu cảm biến. Nếu mẫu cảm biến rơi ngay tại nút, `y_T` giảm và bộ xử lý dịch về dữ liệu đã lưu. Trong cả hai trường hợp, quy tắc tự phản ứng mà không cần ngưỡng phải chỉnh tay. Đây là điểm khác biệt then chốt với hướng phân bổ theo hàng đợi đã nêu ở phần Related work.

### 3.6. Từ công thức đến đường bao vận hành

Các phiên bản trước từng dùng một ngưỡng để quyết định lớp nào không còn cứu được: tỉ lệ mẫu rơi, ngưỡng thích ứng, hoặc chuyển chế độ theo mật độ dữ liệu tồn đọng. Mỗi phiên bản đưa thêm một hằng số phải chọn trên dữ liệu hiệu chuẩn rồi kiểm tra lại trên tập kiểm tra độc lập, và hằng số đó không còn đúng khi sang tập mới. Công thức (18) thay ngưỡng bằng một phép đo: một lớp mất bộ xử lý đúng khi giá trị mà nó kiếm được trên mỗi lõi·giây đang thấp. Điều này không bảo đảm phép đo lúc nào cũng đúng, nhưng loại bỏ một nguồn quá khớp.

Đường bao vận hành suy ra trực tiếp từ lợi nhuận cận biên. Một phép chia hiệu quả sẽ làm bằng nhau lợi nhuận cận biên của bộ xử lý giữa các lớp còn khoảng thiếu hụt. Quy tắc ở đây dùng lợi nhuận trung bình (18) làm xấp xỉ của đại lượng đó. Xấp xỉ này tốt khi một lớp đang chuyển bộ xử lý thành giá trị được xác nhận với nhịp ổn định, tức là chế độ giới hạn bởi CPU trong bảng ở mục 3.3. Khi một nút thắt bên ngoài kẹp giá trị kiếm được, thêm bộ xử lý không làm `E_k` đổi, lợi nhuận trung bình giảm và quy tắc tự rút bộ xử lý về. Đây là giải thích toán học cho điều đã nêu ở phần Related work: cơ chế giữ giá trị mới nhất đã loại bớt công việc không cứu được trước khi bộ lập lịch nhìn vào, nên hai phần cải thiện chồng lấn và không được cộng.

Từ các định nghĩa trên có ba tính chất thiết kế. An toàn khởi động: lớp chưa kiếm được gì dùng mật độ `u_k/c_k` từ nhánh (18b) thay vì trọng số không. Bão hòa khi đóng khoảng thiếu hụt: lớp đã xong việc bị loại theo (21). Thích ứng quy mô: cùng một lõi·giây tương ứng với một phần khác nhau của giá trị được chào trong (19) khi số nút thay đổi. Đây là tính chất của quy tắc, không phải chứng minh tối ưu. Khi cửa sổ `H` trong (7) và tỉ lệ giá trị trong (6) được thay đổi trong phạm vi đã đăng ký, dấu của phần cải thiện không đổi nhưng độ lớn thay đổi; vì vậy kết quả được trình bày như một đường bao chứ không phải một tỉ lệ cố định. Phần tiếp theo mô tả cách các công thức này được hiện thực hóa thành một hàm quyết định dùng chung cho cả mô phỏng và gateway.

## 4. Implementation — Triển khai

Mục trước định nghĩa quy tắc bằng công thức; mục này mô tả chính xác quy tắc ấy được hiện thực hóa thế nào, số liệu được lấy ở đâu và trình tự một chu kỳ diễn ra ra sao. Nguyên tắc dẫn dắt xuyên suốt là: **một hàm quyết định, hai nguồn số liệu, cùng một tập kiểm tra**. Người đọc vì thế kiểm tra được từng bước mà không phải đoán xem bản mô phỏng và bản chạy trên phần cứng có cùng một luật hay không. Các số công thức `(1)` đến `(23)` được giữ nguyên để đối chiếu với mục 3.

### 4.1. Nguyên tắc: một hàm quyết định, hai nguồn số liệu

Bộ lập lịch được viết thành một hàm thuần: với cùng một đầu vào, hàm luôn trả cùng một đầu ra, không đọc đồng hồ, không giữ trạng thái và không dùng biến toàn cục. Đầu vào gồm các nhóm số liệu đã định nghĩa ở mục 3, đầu ra là ba phần xử lý `f_T`, `f_E`, `f_Q` cộng với một cờ báo trường hợp không khả thi. Việc đưa cả độ dài chu kỳ `T_epoch` vào danh sách đối số là cố ý: nếu hàm tự đọc giá trị này từ nơi khác, nó không còn là hàm thuần và không thể kiểm tra với một chu kỳ khác.

Hai nguồn số liệu đi vào cùng một hàm. Bản mô phỏng lấy giá trị từ trạng thái công việc gồm đơn hàng đã tạo, công việc đã phục vụ và thời gian xử lý đã dùng trong từng chu kỳ. Bản gateway lấy giá trị từ các bộ đếm được tăng tại bốn điểm sự kiện: tiếp nhận dữ liệu từ board, xác nhận từ máy chủ, gửi dữ liệu đã lưu và hoàn tất truy vấn.

Vì quy tắc là một hàm duy nhất, một khác biệt trong kết quả chỉ có thể đến từ nguồn số liệu hoặc từ tập tải, chứ không thể đến từ hai cách hiện thực khác nhau của cùng một luật. Một bài kiểm tra trong mã khóa ba bất biến: cùng đầu ra cho cùng đầu vào, lớp đã đóng khoảng thiếu hụt theo `(21)` nhận trọng số không, và sàn chống đói trong `(20)` luôn được tôn trọng. Đây là biện pháp ngăn lỗi thường gặp là bản mô phỏng và bản triển khai cùng ý tưởng nhưng khác chi tiết nhỏ.

### 4.2. Dữ liệu vào và bốn bước tính trọng số

Hàm quyết định nhận các trường sau cho mỗi lớp `k`:

| Đối số | Ký hiệu ở mục 3 | Ý nghĩa |
|---|---|---|
| Giá trị được chào | `V_k^off` | Tổng giá trị của công việc đã đăng ký; mẫu số của `(7)` và `(19)` |
| Giá trị đã kiếm | `E_k` | Giá trị đã được xác nhận hoặc trả lời đúng hạn |
| Công việc đã tiêu | `W_k^tot` | Tổng bộ xử lý đã dùng, tính bằng lõi·giây; mẫu số của `(18a)` |
| Mật độ khởi đầu | `u_k/c_k` | Giá trị trên chi phí của lớp, dùng ở nhánh `(18b)` |
| Sàn chống đói | `ε` | 0,02, dùng trong `(20)` |
| Nhu cầu hiện tại | `d_k` | Khối lượng công việc trong chu kỳ, lấy từ `(3)` |
| Độ dài chu kỳ | `T_epoch` | 500 mili-giây trên phần cứng, dùng để đổi công việc sang lõi |

Bốn bước tính trọng số đi đúng thứ tự đã trình bày ở mục 3.5:

1. Loại bỏ lớp không có giá trị được chào hoặc đã đóng khoảng thiếu hụt theo `(21)`.
2. Với lớp còn lại, lấy `y_k = E_k/W_k^tot` theo `(18a)`; nếu chưa kiếm được gì, rơi về `u_k/c_k` theo `(18b)`.
3. Chia cho `V_k^off` theo `(19)`, rồi chặn dưới bởi `ε = 0,02` theo `(20)`.
4. Chuẩn hóa cho tổng bằng một, rồi đưa vào phép max-min có trọng số `(15)` và `(16)` để được `f_T`, `f_E`, `f_Q`.

Phép tính này tốn thời gian không đổi cho mỗi chu kỳ, và phép rót nước ba lớp rất nhỏ so với một chu kỳ 500 mili-giây, nên chi phí của chính bộ lập lịch không đáng kể trong khoản `c_ctl` của công thức `(1)`.

### 4.3. Bộ đếm tại gateway: kế toán giá trị được chào và kiếm được

Điểm dễ sai nhất không nằm ở công thức mà nằm ở chỗ tăng bộ đếm. Bảng sau nêu đúng thời điểm tăng cho từng lớp:

| Lớp | Giá trị được chào tăng khi | Giá trị kiếm được tăng khi |
|---|---|---|
| Dữ liệu cảm biến | Một lô từ board được chấp nhận | Xác nhận từ máy chủ xóa đúng một dòng sổ cái |
| Dữ liệu đã lưu | Một lô chuyển sang trạng thái chờ gửi, tức đã ghi bền | Xác nhận từ máy chủ xóa đúng một dòng sổ cái |
| Truy vấn | Một truy vấn có thời hạn được tạo | Câu trả lời về trước hạn |

Hai chi tiết cần nhấn mạnh. Thứ nhất, giá trị được chào của dữ liệu đã lưu tăng lúc dữ liệu trở thành **chờ gửi**, không phải lúc dữ liệu được gửi đi. Lý do là công việc gửi dữ liệu đã tồn tại ngay sau khi ghi bền; nếu đợi đến lúc gửi thành công mới tính, trong các chu kỳ sớm quy tắc sẽ thấy lớp này không có nhu cầu và không bao giờ cấp cho nó phần xử lý. Đây là một lỗi từng mắc phải và đã sửa trước khi chạy lượt đo hợp lệ. Thứ hai, giá trị kiếm được chỉ tăng khi một dòng sổ cái **thực sự bị xóa** bởi xác nhận, nên xác nhận trùng không làm tăng bộ đếm lần thứ hai.

Với riêng lớp truy vấn, kế toán được viết gọn là:

```
V_Q^off ← V_Q^off + 1     khi truy vấn có thời hạn được tạo       (22a)
V_Q     ← V_Q + 1          chỉ khi câu trả lời về trước hạn       (22b)
```

- `V_Q^off` — giá trị được chào của lớp truy vấn, tăng ngay lúc tạo việc.
- `V_Q` — giá trị hoàn thành của lớp truy vấn; trễ hạn thì không tăng, dù công việc vẫn tiêu bộ xử lý.
- `1` — mỗi truy vấn mang một đơn vị giá trị theo hợp đồng `(6c)`.

Hệ quả là một truy vấn trễ hạn để lại dấu vết kép trong công thức `(18a)`: công việc đã tiêu `W_Q^tot` nhưng `E_Q` không tăng, nên lợi nhuận thực tế của lớp truy vấn giảm và chu kỳ sau nó được cấp ít bộ xử lý hơn. Đây chính là cơ chế phản hồi mà mục 3 muốn thiết lập.

### 4.4. Trình tự một chu kỳ tại gateway

Gateway chạy bộ đếm thời gian 500 mili-giây. Mỗi lần kích hoạt gồm bốn bước theo thứ tự cố định:

1. **Chụp bộ đếm.** Tất cả bộ đếm về giá trị, công việc và truy vấn được đọc dưới cùng một khóa, bảo đảm chúng thu về một thời điểm. Nếu đọc rời rạc, giá trị được chào và giá trị kiếm được có thể thuộc hai nhịp khác nhau và phép chia `(19)` sai.
2. **Đánh giá quy tắc.** Dữ liệu từ bước một, cộng với công việc đã tiêu từ phép đo CPU của tiến trình, đi vào hàm thuần ở mục 4.1 để ra ba phần `f_T`, `f_E`, `f_Q`.
3. **Gửi một đoạn đầu của dữ liệu đã lưu.** Gateway duyệt các dòng chờ gửi theo thứ tự và chọn một đoạn đầu có chi phí ước tính nằm trong phần đã cấp:

```
cost(prefix) ≤ f_E · T_epoch                                    (23)
```

- `cost(prefix)` — chi phí ước tính để gửi đoạn đầu đang xét, gồm phần cố định và phần biên theo `(10)`.
- `f_E` — phần xử lý đã cấp cho lớp dữ liệu đã lưu theo `(15)`.
- `T_epoch` — độ dài chu kỳ, nên `f_E · T_epoch` là ngân sách tính bằng lõi·giây trong chu kỳ này.

4. **Xử lý xác nhận.** Khi xác nhận tới, dòng tương ứng bị xóa và giá trị kiếm được tăng; xác nhận trùng hoặc xác nhận trễ sau cửa sổ đo không được tính.

Ba chi tiết thời gian đã được hiệu chỉnh trong quá trình triển khai. Xác nhận của một dòng đã ghi có thể đến sau khi tiến trình kết thúc một nhịp, nên cửa sổ đo luôn chờ các xác nhận còn sót lại trước khi chốt số liệu. Gateway phát dữ liệu cảm biến lên chính họ chủ đề mà nó đăng ký nhận, vì vậy nó lưu lại mã định danh đã gửi và bỏ các bản phản hồi của chính mình; nếu không, tiến trình sẽ tự tiếp nhận rồi tự gửi lại chính kết quả của nó, làm phình cả bộ đếm lẫn công việc CPU. Bản mô phỏng đi theo cùng trình tự chu kỳ nhưng bỏ qua độ trễ của MQTT và cơ sở dữ liệu: nó tạo công việc đến, đánh giá hàm phân bổ, phục vụ công việc trong hạn ngạch và ghi kết quả.

Ba bất biến được kiểm tra trên **mọi dòng** dữ liệu ghi lại: chỉ số của gateway bằng trung bình ba tỉ lệ phục vụ trong `(8)`; số truy vấn được chào bằng số truy vấn trả lời đúng hạn cộng với số trễ hạn; và kiểm tra đường dẫn dữ liệu không có lô sai định dạng, đồng thời đủ ba mã định danh của ba board.

### 4.5. Cơ chế gộp giá trị mới nhất trước khi gửi

Mỗi luồng dữ liệu đã lưu được khai báo là một trong hai loại. Với luồng **giữ toàn bộ**, mọi byte được bảo toàn theo đúng thứ tự. Với luồng **chỉ giữ giá trị mới nhất**, tại một thời điểm chỉ cần tồn tại giá trị cuối cho mỗi khóa của ứng dụng. Trong bộ thử nghiệm, một nửa số luồng được khai báo theo loại thứ hai.

Trình tự xử lý nằm ngay trước bước gửi dữ liệu đã lưu ở mục 4.4. Gateway duyệt các dòng chờ gửi theo thứ tự; với một dòng thuộc luồng giữ toàn bộ, mọi byte đã lưu đều đủ điều kiện gửi. Với một dòng thuộc luồng chỉ giữ giá trị mới nhất, nếu tồn tại một bản cập nhật mới hơn cho cùng khóa mà vẫn chưa gửi, các byte chưa gửi của bản cũ bị xóa khỏi sổ cái bền, được đếm riêng là đã gộp, và giá trị được chào tương ứng bị loại khỏi bộ đếm tích lũy. Phần còn lại mới được truyền trong hạn ngạch `(23)`. Việc gộp được quyết định trước khi gửi, trong cùng phần xử lý đã được cấp, không phải sau khi gửi.

Điều này giải thích trực tiếp nhận xét cuối mục 3.6. Gộp giá trị làm thay đổi cả giá trị được chào lẫn giá trị kiếm được của lớp dữ liệu đã lưu **trước khi** bộ lập lịch nhìn thấy chúng ở chu kỳ sau. Bộ lập lịch vì thế thấy một nhu cầu nhỏ hơn nhưng trung thực hơn. Khi sau đó quy tắc phân bổ lại bộ xử lý và đạt thêm phần cải thiện, một phần của phần đó đã được tạo ra bởi quyết định gộp ở trên; hai cơ chế chồng lấn nên phần cải thiện tổng hợp không được cộng từng phần.

Cần nêu rõ hai giới hạn. Bản mô phỏng hiện chưa duy trì khóa trạng thái riêng cho từng ứng dụng, nên nhánh này trên đường mô phỏng là một đơn giản hóa đã được công bố. Firmware trên phần cứng thử nghiệm vẫn phát chuỗi đầy đủ, nên nhánh gộp trên phần cứng chỉ là phép kiểm tra hợp lệ, không phải bằng chứng cho đóng góp ngữ nghĩa. Vì vậy cơ chế này được xếp như một phép thử tách phần, không phải đóng góp ngang hàng với bộ lập lịch.

### 4.6. Mô phỏng và phát lại bản ghi tín hiệu

Bộ mô phỏng nhận hai loại tập tải. Tập tải tổng hợp được tạo từ tốc độ, thể tích dữ liệu đã lưu và lịch đợt tăng tải hoặc mất kết nối đã đăng ký. Tập tải phát lại được suy từ mười một bản ghi tín hiệu MQTT thu được: tốc độ trên mỗi nút lấy từ kích thước lô đã khai báo và thời gian giữa hai lô đo được, còn số byte trên mỗi mẫu lấy từ kích thước payload thật. Ở chế độ phát lại thứ hai, thể tích dữ liệu đã lưu được suy từ lưu lượng của nút thay vì một con số cố định.

Hai chế độ dùng chung một hàm phân bổ và cùng một tập kiểm tra. Do đó nếu kết quả khác nhau, nguyên nhân nằm ở tập tải hoặc nguồn số liệu, không nằm ở quy tắc quyết định. Cấu hình của tập tải mang tính xác định: hai mươi lần chạy với giá trị khởi tạo ngẫu nhiên khác nhau trên cùng một tập tải cho cùng một kết quả, nên sự biến thiên trong thử nghiệm được tạo có chủ đích bằng nhiễu tham số và các phiên bản tập tải có nhiễu thời gian, chứ không phải bằng việc đổi giá trị khởi tạo cho đến khi ra kết quả đẹp.

### 4.7. Prototype và đường dẫn dữ liệu trên phần cứng

Bàn thử nghiệm gồm ba board vật lý, một máy trung chuyển nhận dữ liệu qua kết nối bảo mật đi qua một forwarder, một gateway viết bằng Go với sổ cái SQLite và chu kỳ 500 mili-giây, cùng một dịch vụ đám mây ghi vào cơ sở dữ liệu chuỗi thời gian và chỉ gửi xác nhận sau khi ghi bền. Ba board dùng ba mã định danh cảm biến khác nhau. Tải truy vấn tổng hợp gồm hai truy vấn có thời hạn mỗi giây; hai mức tải được đo là tải danh nghĩa và tải khan CPU.

| Thành phần | Cấu hình |
|---|---|
| Ba board | ESP32-S3; ESP32D kèm CH340; ESP32-CAM kèm CP2102 |
| Mã định danh cảm biến | Ba mã khác nhau, một cho mỗi board |
| Máy trung chuyển | Kết nối bảo mật trên máy đo, chuyển tiếp qua forwarder |
| Gateway | Go, sổ cái SQLite bền, chu kỳ 500 mili-giây |
| Máy chủ | Cơ sở dữ liệu chuỗi thời gian, xác nhận sau khi ghi bền |
| Mức tải | Danh nghĩa và khan CPU |
| Truy vấn tổng hợp | Hai truy vấn có thời hạn mỗi giây |

### 4.8. Lỗi tích hợp và lượt đo bị hủy

Bốn lỗi tích hợp được phát hiện và sửa trước khi đo. Máy chủ từ chối timestamp có quá sáu chữ số thập phân. Lược đồ cơ sở dữ liệu phải bao gồm đủ bước chuyển đổi. Hậu tố chủ đề phải lấy mã định danh cảm biến từ nội dung gói tin thay vì một chuỗi cố định. Cuối cùng, firmware tạo mã định danh lô từ một giá trị ngẫu nhiên mỗi lần khởi động, nên mọi lô trong cùng một lần khởi động ban đầu trùng mã; gateway viết lại mã này từ số thứ tự của lô trước khi lưu và chuyển tiếp, mà không cần đổi firmware. Nếu không sửa, cơ sở dữ liệu sẽ coi mọi lô sau lô đầu là bản trùng.

Hai lượt đo cũ bị hủy và được giữ lại cùng đính chính. Lượt thứ nhất dùng một cờ boolean sai cú pháp khiến các tham số đứng sau bị bỏ qua, nên thời gian chạy ngắn hơn mức đã đăng ký, không có tải truy vấn và không có tệp kết quả theo từng chu kỳ. Lượt thứ hai đọc bộ đếm truy vấn sau vòng gửi dữ liệu trong khi bộ đếm các lớp khác được chụp trước vòng đó, khiến tỉ lệ phục vụ của lớp truy vấn không khớp với số truy vấn đúng hạn và trễ hạn của chính nó. Cả hai lỗi đều đổi cách đo, không đổi quy tắc; không lượt nào đóng góp số liệu được báo cáo, và mỗi bản sửa được ghi thành phụ lục của đăng ký tương ứng trước khi lượt đo hợp lệ bắt đầu. Các lượt hợp lệ thỏa ba bất biến đã nêu ở mục 4.4 trên từng dòng dữ liệu.

### 4.9. Các cơ chế đã thử nhưng bị loại

Trước khi chốt lợi nhuận thực tế, đề tài thử ba họ cách tiếp cận tự nhiên trong bối cảnh này. Cho mượn nguồn tại nút cảm biến dời một lô sang chu kỳ sau để phân bổ dần chi phí cố định; dưới tranh chấp, bộ xử lý tiết kiệm được quá ít và việc hoàn tất bị đẩy về phía giai đoạn xả, làm giảm mục tiêu `(8)`. Sàn hạn theo thời hạn dành một phần xử lý tối thiểu cho lớp gần đến hạn nhất; phần đó bị lấy từ các lớp vốn đã bị đường truyền hoặc bộ ghi giới hạn, nên tổng giá trị lại giảm. Trọng số khoảng thiếu hụt coi mọi thiếu hụt đều có thể cứu bằng bộ xử lý; khi mẫu đã rơi tại nút, bộ xử lý thêm vào bị lãng phí. Biến thể nhạy rơi và biến thể thích ứng cải thiện một số trường hợp nhưng vẫn thua nhánh chỉ dùng ngữ nghĩa ở quy mô 1000 đến 2000 nút. Bộ chọn chế độ thắng đối chứng ở cùng dải quy mô nhưng giá trị trung bình theo cặp lại âm so với nhánh chỉ dùng ngữ nghĩa.

Những thất bại này dẫn trực tiếp đến lợi nhuận thực tế: thay vì ước tính khả năng cứu được bằng một công thức, quy tắc `(18)` quan sát xem bộ xử lý có thực sự được chuyển hóa thành giá trị đã xác nhận hay không. Các cơ chế trên được giữ làm đối chứng hoặc hồ sơ tiêu cực, không được trình bày như đóng góp. Phần tiếp theo báo cáo kết quả đo được từ đúng đường triển khai vừa mô tả.

## 5. Result and discussion — Kết quả và thảo luận

Mục trước mô tả đề tài đã triển khai cái gì; mục này trả lời bốn câu hỏi tiếp theo: kiểm tra những gì, kiểm tra ở đâu, môi trường kiểm tra gồm những thành phần nào, và mỗi môi trường đó kiểm tra yếu tố nào, vì sao kiểm yếu tố đó, kết quả mong đợi là gì, kết quả thực tế là gì và kết luận được rút ra là gì. Mọi con số dưới đây được đối chiếu trực tiếp từ các tệp kết quả đã đóng băng; không có số mới được tạo khi viết đề cương này.

### 5.1. Nguyên tắc kiểm thử, nhánh so sánh và thước đo

Mỗi cổng kiểm thử đều có một bản đăng ký được viết **trước khi đo**. Sau khi nhìn kết quả của tập kiểm tra độc lập, đề tài không đổi chính sách, không đổi giá trị khởi tạo ngẫu nhiên, không đổi ngưỡng và không đổi thông số tập tải. Các lượt thất bại vẫn được giữ lại và dùng để xác định ranh giới của claim, chứ không bị xóa khỏi hồ sơ. Nguyên tắc này là lý do các con số trong mục này có thể được đọc cùng nhau mà không sợ bị chỉnh sau.

Đối chứng là cách chia đều theo trọng số mật độ giá trị cố định. Bốn nhánh chính của phép so sánh là: chia đều, chỉ dùng ngữ nghĩa, chỉ dùng lợi nhuận thực tế, và kết hợp cả hai. Ngoài ra còn một bộ mở rộng 41 chính sách. Các đối chứng mạnh như xử lý theo thời hạn sớm nhất, điều khiển theo áp lực vàbatch động thắng 15 trong 36 trường hợp trên lưới thông số, nhưng thua trung bình 1,12 điểm phần trăm.

Thước đo chính là giá trị phục vụ chuẩn hóa `X̃` trong công thức `(8)`. Các thước đo phụ gồm tỉ lệ hoàn thành từng lớp, độ trễ theo phân vị, số mẫu rơi tại nút, số bản bị gộp và số vi phạm. Trên phần cứng, thước đo đối chứng độc lập là số dòng đã được ghi vào cơ sở dữ liệu sau khi máy chủ xác nhận — một con số đếm được, không phải một giá trị suy từ bộ lập lịch.

Về thống kê, phép so sánh theo cặp báo giá trị trung bình và khoảng tin cậy 95% theo phân bố t. Vì lưới 36 cấu hình thực chất chỉ có chín ô độc lập về tốc độ và thể tích dữ liệu, đề tài lấy mẫu lại theo cụm 10.000 lần và dùng khoảng phần trăm; cách này tránh giả định 36 ô độc lập. Riêng các claim thắng từng trường hợp dùng kiểm tra dấu, trong đó trường hợp hòa không được tính là thắng. Hai mươi lần chạy với giá trị khởi tạo ngẫu nhiên khác nhau trên cùng một tập tải cho kết quả giống hệt, nên chúng không được gọi là khoảng tin cậy; sự biến thiên được tạo có chủ đích bằng nhiễu tham số và tập tải có nhiễu thời gian.

### 5.2. Môi trường một: lưới 36 cấu hình trong mô phỏng hiệu chuẩn

**Kiểm tra cái gì và ở đâu.** Kiểm tra xem cơ chế kết hợp có thắng đối chứng trong điều kiện tranh chấp CPU hay không, và phần cải thiện có phải là hiện tượng riêng của một tập tải hay không. Môi trường là bộ mô phỏng đã hiệu chuẩn bằng các hằng số đo được ở mục 3.3 và bằng kích thước payload thật. Lưới gồm ba mức tốc độ nhân ba mức thể tích dữ liệu đã lưu, tức 36 cấu hình, chạy trên bốn loại tải: gần ngân sách, đợt tăng tải đồng thời, mất đường truyền lên trong tám chu kỳ và quá tải kéo dài.

| Yếu tố kiểm tra | Lý do cần kiểm | Kết quả mong đợi | Kết quả thực tế | Kết luận |
|---|---|---|---|---|
| Kết hợp so với chia đều | Cơ chế phải có lợi khi CPU là nút thắt | Dương ở cả 36 cấu hình | `+0,2020`, tức 20,20 điểm phần trăm; khoảng `[0,1800, 0,2240]`; thắng 36/36 | Xác nhận có lợi trong miền đã đăng ký, nhưng đây là dữ liệu hiệu chuẩn, chứ không phải ngoài mẫu |
| Riêng ngữ nghĩa | Có tách được phần của cơ chế phụ không | Dương và nhỏ hơn kết hợp | `+0,0964`, khoảng `[0,0687, 0,1241]` | Ngữ nghĩa tự nó có phần cải thiện đo được |
| Kết hợp trừ ngữ nghĩa | Phần của lợi nhuận thực tế có hiện diện không | Dương | `+0,1056`, khoảng `[0,0808, 0,1305]` | Cơ chế chính đóng góp phần riêng biệt |
| Chín ô độc lập | Tránh kết luận sai do coi 36 ô là độc lập | Cận dưới bootstrap vẫn dương | Kết hợp `[18,03, 22,53]`; ngữ nghĩa `[4,85, 14,97]`; phần riêng `[7,31, 13,62]` điểm phần trăm | Kết luận không phụ thuộc vào giả định độc lập |
| Đối chứng mạnh | Phần cải thiện không được là hiệu ứng của đối chứng yếu | Vẫn thắng trung bình | EDF, áp lực và batch động thắng 15/36 nhưng thua trung bình 1,12 điểm | Cơ chế vẫn đứng vững trước đối chứng mạnh |
| Tập tải có nhiễu thời gian | Phần cải thiện không được gắn với một tập tải cố định | Các khoảng dương | 12 khoảng dương trong tập 20 phiên bản có nhiễu | Mở rộng được sang biến thiên ngẫu nhiên có đăng ký |

### 5.3. Môi trường hai: tập kiểm tra độc lập 32 cấu hình và tách đóng góp

**Kiểm tra cái gì và ở đâu.** Đây là nơi quyết định xem phần cải thiện có đứng ngoài dữ liệu hiệu chuẩn hay không, và có tách được phần của từng cơ chế hay không. Môi trường vẫn là mô phỏng, nhưng dùng 32 cấu hình mới chưa từng dùng để chọn thông số, chia thành hai khối: tám nút và 1000 đến 1600 nút. Bốn nhánh được đo riêng trong cùng một cấu hình.

| Yếu tố kiểm tra | Lý do cần kiểm | Kết quả mong đợi | Kết quả thực tế | Kết luận |
|---|---|---|---|---|
| Bốn nhánh ở tám nút | Tách phần ngữ nghĩa và phần lợi nhuận thực tế | Cả bốn dương | Ngữ nghĩa `+0,0721`, riêng lợi nhuận `+0,1694`, kết hợp `+0,1959` | Cả hai cơ chế đều có phần riêng, nhưng phần lớn thuộc về cơ chế chính |
| Bốn nhánh ở 1000/1600 nút | Kiểm tra tách phần ở quy mô lớn hơn | Cả bốn dương | `+0,0525`, `+0,0758`, `+0,0793` theo thứ tự trên | Vẫn dương nhưng độ lớn co lại rõ rệt |
| Tính cộng của hai phần | Quyết định có được phép cộng các phần cải thiện hay không | Cộng được nếu không chồng lấn | Tương tác `−4,56` và `−4,90` điểm phần trăm, âm ở 14/16 ô | Không được cộng; hai phần chồng lấn |
| Số trường hợp thắng | Tránh claim quá mức | Riêng lợi nhuận thắng ít nhất 30/32 | 30/32; hai trường hợp còn lại được giữ nguyên | Chấp nhận được, nhưng không viết "thắng mọi nơi" |

Đây là điểm quan trọng để đọc toàn bộ kết quả: phần đóng góp của ngữ nghĩa trên nền lợi nhuận thực tế gần như bằng không ở quy mô lớn, nên đóng góp ngữ nghĩa chỉ được xếp ở vai trò phụ.

### 5.4. Môi trường ba: quy mô 1200 đến 3200 nút

**Kiểm tra cái gì và ở đâu.** Kiểm tra khả năng thích ứng quy mô đã nêu ở công thức `(19)`: cùng một lõi·giây chiếm phần nhỏ hơn của giá trị được chào khi số nút tăng, nên trọng số phải tự dịch. Môi trường là mô phỏng quy mô lớn, đối chứng là nhánh chỉ dùng ngữ nghĩa — đối chứng mạnh nhất trong môi trường này.

| Yếu tố kiểm tra | Lý do cần kiểm | Kết quả mong đợi | Kết quả thực tế | Kết luận |
|---|---|---|---|---|
| Thắng chia đều | Cơ chế vẫn phải có ích ở quy mô lớn | 16/16 | 16/16 | Vẫn tốt hơn đối chứng chia đều |
| Tiêu chí nghiêm ngặt so với ngữ nghĩa | Không được claim thắng từng trường hợp khi bằng chứng không đủ | Thắng ít nhất 14/16 | 8 thắng, 7 hòa, 1 thua; giá trị trung bình theo cặp `+0,0171`, khoảng `[0,0020, 0,0322]`; kiểm tra dấu 8/16 | Tiêu chí trượt; chỉ được claim hiệu ứng trung bình dương |
| Quá trình theo quy mô | Xác nhận cơ chế suy yếu dần khi dữ liệu cảm biến không còn là nút thắt | Giảm dần theo số nút | 1200: `+0,0504`; 1600: `+0,0201`; 2400: xấp xỉ không; 3200: `−0,0193` | Khớp giải thích cận biên ở mục 3.6 |
| Thể tích dữ liệu nhỏ | Kiểm biên dưới của đường bao | Không thua | `em=0,5` thua `−2,31` điểm phần trăm | Đây là một cạnh của đường bao, không được viết "thắng ở mọi mức" |
| Tải rất cao và telemetry vắng | Kiểm biên trên | Hai chính sách xấp xỉ nhau | `rm=1` với 2400 và 3200 nút cho kết quả gần như nhau | Không có lý do bật cơ chế trong vùng này |

Một lỗi trong bản đăng ký quy mô lớn phải được nói rõ: công thức `rm=8/n` làm tốc độ trên mỗi nút bằng không ở 2400 và 3200 nút, khiến 12 trong 16 trường hợp bị thoái hóa. Đề tài không sửa cổng sau khi đã thấy kết quả. Tập con 1200 và 1600 nút cho giá trị trung bình `+0,0351` với khoảng `[0,0098, 0,0604]`, nhưng đây là phân tích sau sự kiện và chỉ mang tính mô tả, không được dùng làm bằng chứng chính.

### 5.5. Môi trường bốn: mười một bản ghi thu từ board thật

**Kiểm tra cái gì và ở đâu.** Kiểm tra tính ngoại suy sang dữ liệu có nhiễu vật lý, không do bộ tạo tập tải tổng hợp. Môi trường là mô phỏng chạy trên mười một bản ghi tín hiệu MQTT thu từ ba board, gồm năm bản ghi đợt đầu và ba bản ghi ở mỗi đợt sau. Tốc độ mỗi nút lấy từ kích thước lô và thời gian giữa hai lô đo được; số byte trên mỗi mẫu lấy từ payload thật.

| Yếu tố kiểm tra | Lý do cần kiểm | Kết quả mong đợi | Kết quả thực tế | Kết luận |
|---|---|---|---|---|
| Ngữ nghĩa trên bản ghi thật | Đây là phần bền nhất, cần kiểm trước | Dương ở tất cả | 11/11, trung bình `+0,0564` | Đóng góp phụ vững hơn trên dữ liệu thật |
| Lợi nhuận thực tế trên bản ghi thật | Kiểm ranh giới của đóng góp chính | Ít nhất 9/11 theo đăng ký | 8/11, trung bình `+0,0955`; kết hợp `+0,1053` cũng 8/11 | Tiêu chí trượt; đây là limitation trung tâm của đóng góp chính |
| Ba bản ghi thua | Xác định nguyên nhân thua | Không được bỏ qua | `rate1000-int250`, `rate1000-int500`, `rate2000-int100`; đều là đường truyền lên chậm và rơi mẫu nặng | Không phải lỗi đo, mà là điểm xác nhận cạnh bị đường truyền lên kẹp của đường bao |

Ba bản ghi thua được giữ nguyên, không đổi thông số để làm chúng thắng. Chúng là lý do đề tài kết luận đường bao vận hành thay vì kết luận cơ chế thắng mọi nơi.

### 5.6. Môi trường năm: độ nhạy của thước đo và phần headroom

**Kiểm tra cái gì và ở đâu.** Kiểm tra xem kết luận có phụ thuộc vào các lựa chọn đo lường hay không, và phần cải thiện đã lớn đến mức nào so với phần còn có thể cải thiện. Môi trường là mô phỏng với cửa sổ `H` nhận ba giá trị 20, 40 và 80 chu kỳ, cùng ba bộ tỉ lệ giá trị, tức 18 ô; thêm phép so sánh với chính sách tốt nhất từng trường hợp.

| Yếu tố kiểm tra | Lý do cần kiểm | Kết quả mong đợi | Kết quả thực tế | Kết luận |
|---|---|---|---|---|
| Cửa sổ và tỉ lệ giá trị | Tránh claim phụ thuộc vào một thiết lập đo | Dấu của phần cải thiện không đổi | 18/18 ô giữ nguyên dấu; riêng lợi nhuận thực tế có 3 ô hòa khi nhân đôi giá trị telemetry | Kết quả được viết như đường bao, không phải tỉ lệ cố định |
| Cận trên theo từng trường hợp | Ước lượng khoảng còn lại để cải thiện | Chỉ là cận trên, không phải chuẩn tối ưu biết trước | Phần cải thiện thực lớn hơn khoảng headroom 3,24 lần trên tập quy mô | Không được gọi là tối ưu hay chuẩn biết trước; 5/16 trường hợp vẫn do chính sách ưu tiên cố định dẫn đầu |

### 5.7. Môi trường sáu: bàn thử nghiệm vật lý, kiểm đường dẫn dữ liệu

**Kiểm tra cái gì và ở đâu.** Kiểm tra đường dẫn từ ba board qua máy trung chuyển, gateway và máy chủ có hoạt động đúng và có tạo ra dữ liệu đếm được hay không. Môi trường gồm ba board ESP32, forwarder, gateway Go với sổ cái SQLite và dịch vụ ghi cơ sở dữ liệu chuỗi thời gian. Đây là kiểm tra đường dẫn, không phải kiểm tra chất lượng lập lịch.

| Yếu tố kiểm tra | Lý do cần kiểm | Kết quả mong đợi | Kết quả thực tế | Kết luận |
|---|---|---|---|---|
| Tính hợp lệ của lô | Nếu lô sai thì mọi số sau đó vô nghĩa | 24/24 lượt hợp lệ | 24/24; mỗi lô đúng 40 dòng, không lô sai định dạng, đủ ba mã cảm biến | Đường dẫn dữ liệu sạch, đủ để làm bằng chứng |
| Số dòng được ghi ở tải khan | Cần một thước đo độc lập với `X̃` | Cơ chế commit nhiều hơn chia đều | Nhánh xấp xỉ tỉ lệ cầu commit 22.587 mẫu so với 14.587, tăng 55% | Có thêm bộ xử lý thì có thêm dữ liệu được ghi — đúng cơ chế |
| So sánh ở tải danh nghĩa | Tránh hiểu nhầm rằng lúc nào cũng tăng | Gần bằng nhau | Gần bằng nhau | Lợi ích chỉ rõ khi CPU là nút thắt |
| Nhánh ngữ nghĩa và kết hợp | Kiểm tra hợp lệ, không phải kiểm đóng góp | Commit ít hơn vì gộp lịch sử là mất dữ liệu | Ít hơn 17 đến 70% | Đúng dự đoán kiểm tra hợp lệ; không được coi là bằng chứng cho đóng góp ngữ nghĩa trên phần cứng |

### 5.8. Môi trường bảy: phần cứng, kiểm cơ chế lập lịch

**Kiểm tra cái gì và ở đâu.** Kiểm tra quy tắc lợi nhuận thực tế chạy trên CPU thật có thắng chia đều khi bộ xử lý khan hay không. Môi trường là cùng bàn thử nghiệm ở mục 5.7, nhưng gateway dùng chung hàm quyết định đã mô tả ở mục 4.1; dữ liệu cảm biến và dữ liệu đã lưu là thật, truy vấn là tải tổng hợp có thời hạn. Có 18 lượt hợp lệ, mỗi điều kiện chạy ba vòng.

| Tải và chính sách | Chỉ số gateway | Dòng đã ghi | Tỷ lệ truy vấn trễ | So với chia đều theo cặp |
|---|---:|---:|---:|---:|
| Danh nghĩa, chia đều | 0,8341 | 13.867 | 3,83% | — |
| Danh nghĩa, xấp xỉ tỉ lệ cầu | 0,9515 | 13.027 | 4,62% | `+0,1173` |
| Danh nghĩa, lợi nhuận thực tế | 0,7675 | 19.787 | 23,33% | `−0,0666` |
| Khan CPU, chia đều | 0,5418 | 9.547 | 0% | — |
| Khan CPU, xấp xỉ tỉ lệ cầu | 0,7903 | 22.613 | 0% | `+0,2485` |
| Khan CPU, lợi nhuận thực tế | 0,6445 | 14.480 | 0% | `+0,1027` |

| Yếu tố kiểm tra | Lý do cần kiểm | Kết quả mong đợi | Kết quả thực tế | Kết luận |
|---|---|---|---|---|
| M1: không thua cả chia đều lẫn xấp xỉ | Không được claim cơ chế tốt nhất khi có đối chứng mạnh hơn | Đạt | Trượt: xấp xỉ tỉ lệ cầu dẫn chỉ số ở cả hai tải | Không claim cơ chế là chính sách tốt nhất trên phần cứng |
| M2: thắng chia đều ít nhất 2/3 vòng | Xác nhận chiều của hiệu ứng | Đạt | Một phần; ở tải khan thắng 3/3 | Hiệu ứng đúng chiều khi CPU khan |
| M3: tỷ lệ truy vấn trễ không quá 10% | Bảo vệ thời hạn, tránh đánh đổi ngầm | Đạt | Trượt ở tải danh nghĩa: 23,33% | Ở tải danh nghĩa, commit nhiều nhất nhưng chỉ số thấp nhất |
| M4: số dòng ít nhất 0,9 lần chia đều | Đảm bảo không mất dữ liệu | Đạt | Đạt | Cơ chế không làm mất dữ liệu |
| Đo độc lập bằng dòng đã ghi | Đối chiếu với chỉ số gateway | Khớp chiều | Tải khan: 14.480 so với 9.547 dòng | Xác nhận cơ chế thắng chia đều khi CPU khan |

Kết luận của môi trường này phải được viết đúng mức: phần cứng xác nhận lợi nhuận thực tế thắng chia đều trong chế độ khan CPU, nhưng **không** xác nhận nó là chính sách tốt nhất, và **không** kiểm tra được đóng góp ngữ nghĩa vì firmware phát chuỗi đầy đủ.

### 5.9. Môi trường tám: thử dự đoán đường bao

**Kiểm tra cái gì và ở đâu.** Kiểm tra xem có thể nhận diện trực tuyến thời điểm nên bật cơ chế hay nên quay lại chia đều bằng một bộ phân loại đơn giản dựa trên bộ đếm hay không. Môi trường gồm ba tập: mười một bản ghi thật, 32 cấu hình kiểm tra độc lập và 16 trường hợp quy mô lớn.

| Yếu tố kiểm tra | Lý do cần kiểm | Kết quả mong đợi | Kết quả thực tế | Kết luận |
|---|---|---|---|---|
| Độ khớp của bộ phân loại | Nếu đạt thì đường bao thành công cụ tự động | Khớp cao | 3/11 bản ghi thật, 2/32 cấu hình, 7/16 trường hợp quy mô | Thất bại; không được claim đường bao tiên đoán được |

Vì cổng này trượt, quyết định bật hay nhường vẫn do người vận hành cấu hình, và đưa detector trực tuyến vào hướng nghiên cứu tiếp theo. Đường bao hiện là mô tả rút từ số liệu, không phải bộ dự báo đã kiểm chứng.

### 5.10. Cách đọc ba con số và ranh giới của claim

Ba con số ở trên trả lời ba câu hỏi khác nhau và không được thay thế cho nhau. `+0,2020` trên lưới 36 cấu hình là hiệu chuẩn trong mẫu. `+0,0171` trên tập kiểm tra độc lập là ước lượng ngoài mẫu so với đối chứng mạnh nhất. `+0,1027` trên phần cứng là thước đo trong chế độ khan CPU so với chia đều. Đường bao vận hành nối ba con số này lại và là đóng góp được phép viết: cơ chế lập lịch là chính, đường bao là phần đi sau nêu rõ nơi bật và nơi giữ chia đều.

Các cách viết sau không được phép: cộng `+7,2` và `+16,9` điểm phần trăm; claim thắng từng trường hợp ở quy mô lớn; claim thắng ở `em ≤ 0,5`; gọi đây là thực nghiệm hiện trường; dùng M5 làm bằng chứng cho đóng góp ngữ nghĩa; hay gọi đường bao là tiên đoán được. Mọi lượt thất bại và mọi giới hạn nêu trong các bảng trên đều được giữ nguyên trong phần limitations.

## 6. Future work

Ba hướng tiếp theo được xác định từ chính ranh giới đã đo. Thứ nhất, cần detector trực tuyến quyết định khi nào bật quy tắc. Gate 15 cho thấy bộ phân loại một bước bằng counter tĩnh thất bại; detector mới nên quan sát sự đổi của `s_E` khi tăng cấp phát có kiểm soát, và độ trễ cùng tỉ lệ cảnh báo sai phải được đăng ký trước khi đánh giá. Thứ hai, firmware cần phát luồng latest có version để đóng góp ngữ nghĩa được đo trên cùng đường phần cứng; điều này đòi counter phiên bản sống qua reboot và hợp đồng backend không coi supersession là mất dữ liệu. Thứ ba, cần lặp workload độc lập và triển khai vật lý lớn hơn ba board trước khi tuyên bố ngoài phạm vi đã đo. Cận trên chặt hơn best-of-policy cũng sẽ giúp diễn giải headroom.

Bản thảo journal hiện đạt 15 trang, 12 hình, 19 bảng và 40 tài liệu tham khảo, đã đưa vào repo và đồng bộ GitHub. Các kết quả âm được giữ nguyên trong limitations; bằng chứng đóng băng và có thể tái tạo từ mã nguồn công bố cùng bài.
