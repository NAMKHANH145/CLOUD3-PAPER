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

Để tiện đối chiếu, mỗi công thức được đánh số liên tục từ (1) đến (23), và ngay bên dưới là chú thích từng ký hiệu xuất hiện trong công thức đó. Mục 4 vì thế chỉ trình bày thuật toán, không viết lại công thức. Các con số dùng trong công thức đều lấy từ bản thảo đã đóng băng, không có giá trị mới được tạo khi viết đề cương này.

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
- Một bản dữ liệu bị bản mới thay thế không được xem là một giá trị được chào riêng, nên cả giá trị lẫn khối lượng công việc của nó đều bị loại khỏi kế toán. Vì vậy cơ chế giữ giá trị mới nhất không thể làm chỉ số (8) tăng giả tạo. Kế toán của riêng lớp truy vấn được viết gọn là:

```
V_Q^off ← V_Q^off + 1     khi truy vấn có thời hạn được tạo       (22a)
V_Q     ← V_Q + 1          chỉ khi câu trả lời về trước hạn       (22b)
```

- `V_Q^off` — giá trị được chào của lớp truy vấn, tăng ngay lúc tạo việc.
- `V_Q` — giá trị hoàn thành của lớp truy vấn; trễ hạn thì không tăng, dù công việc vẫn tiêu bộ xử lý.
- `1` — mỗi truy vấn mang một đơn vị giá trị theo hợp đồng `(6c)`.

Hệ quả là một truy vấn trễ hạn để lại dấu vết kép trong công thức `(18a)`: công việc đã tiêu `W_Q^tot` nhưng `E_Q` không tăng, nên lợi nhuận thực tế của lớp truy vấn giảm và chu kỳ sau nó được cấp ít bộ xử lý hơn.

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

Ngân sách cho phép gửi dữ liệu đã lưu trong một chu kỳ bị chặn bởi phần xử lý đã cấp cho lớp đó:

```
cost(prefix) ≤ f_E · T_epoch                                    (23)
```

- `cost(prefix)` — chi phí ước tính để gửi đoạn đầu đang xét, gồm phần cố định và phần biên theo `(10)`.
- `f_E` — phần xử lý đã cấp cho lớp dữ liệu đã lưu theo `(15)`.
- `T_epoch` — độ dài chu kỳ; hai đại lượng ở vế phải tạo thành ngân sách tính bằng lõi·giây của chu kỳ.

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

Mục 3 đã chứa toàn bộ công thức, từ `(1)` đến `(23)`. Mục này không viết lại công thức mà chỉ mô tả **thuật toán**: trình tự thao tác, dữ liệu vào, dữ liệu ra và cách các bộ đếm được cập nhật. Mọi ký hiệu trong mã giả bên dưới đã được định nghĩa ở mục 3, nên người đọc chỉ cần đối chiếu số công thức khi muốn kiểm tra nguồn gốc của một đại lượng. Nguyên tắc dẫn dắt vẫn là một hàm quyết định, hai nguồn số liệu, cùng một tập kiểm tra.

### 4.1. Bản đồ thuật toán

| Thuật toán | Việc cần làm | Dữ liệu vào | Dữ liệu ra | Nơi chạy |
|---|---|---|---|---|
| 1 | Tính trọng số từ lợi nhuận thực tế | Giá trị được chào, giá trị kiếm được, công việc đã tiêu, mật độ khởi đầu, sàn | Ba trọng số | Cả hai đường |
| 2 | Phân bổ CPU | Nhu cầu, việc khẩn, ngân sách, trọng số, số chu kỳ đói | Ba phần xử lý và cờ báo không khả thi | Cả hai đường |
| 3 | Cập nhật bộ đếm | Sự kiện tiếp nhận, xác nhận, gửi, hoàn tất truy vấn | Bộ đếm tích lũy | Gateway |
| 4 | Một chu kỳ tại gateway | Bộ đếm, sổ cái chờ gửi | Phần xử lý, dòng đã gửi, xác nhận | Gateway |
| 5 | Gộp giá trị mới nhất | Dòng chờ gửi, khóa của ứng dụng | Dòng bị bỏ, giá trị được chào bị xóa | Gateway |
| 6 | Một chu kỳ mô phỏng | Trạng thái công việc | Phần xử lý và kết quả từng việc | Simulator |
| 7 | Suy tập tải từ bản ghi thật | Bản ghi tín hiệu | Tốc độ, byte trên mẫu, thể tích dữ liệu gửi | Simulator |
| 8 | Kiểm bất biến | Dòng kết quả | Dòng hợp lệ hoặc bị loại | Cả hai đường |
| 9 | Viết lại mã định danh lô | Mã do firmware phát, số thứ tự lô | Mã mới không trùng | Gateway |

Thuật toán 1 và 2 là lõi quyết định và được gọi chung từ cả hai đường. Các thuật toán 3 đến 6 mô tả đường chạy trên phần cứng, các thuật toán 7 và 8 mô tả đường mô phỏng. Vì lõi là dùng chung, một khác biệt về kết quả chỉ có thể đến từ nguồn số liệu hoặc từ tập tải.

### 4.2. Thuật toán 1 — tính trọng số từ lợi nhuận thực tế

Hàm này nhận năm mảng, một cho mỗi lớp, và trả ba trọng số đã chuẩn hóa. Nó là hàm thuần: không đọc đồng hồ, không giữ trạng thái và không dùng biến toàn cục.

```
THUẬT_TOÁN 1  WeightsFromYield(offered, earned, work, prior, floor)
1   cho k trong [T, E, Q]:
2       w[k] ← 0
3       nếu offered[k] ≤ 0: tiếp tục          // lớp không có việc, bỏ qua
4       nếu earned[k] / offered[k] ≥ 1: tiếp tục   // đã đóng khoảng thiếu hụt
5       y ← prior[k]                          // mật độ khởi đầu
6       nếu earned[k] > 0 và work[k] > 0:
7           y ← earned[k] / work[k]           // lợi nhuận thực tế đo được
8       w[k] ← y / offered[k]
9       nếu w[k] < floor: w[k] ← floor        // sàn chống đói
10  S ← w[T] + w[E] + w[Q]
11  nếu S ≤ 0: trả (1/3, 1/3, 1/3)
12  trả (w[T]/S, w[E]/S, w[Q]/S)
```

Giải thích từng quyết định trong thuật toán:

- Dòng 3 bỏ lớp không có giá trị được chào. Đây là trường hợp không có việc để phân bổ, không phải trường hợp bị đói; nếu giữ lại, lớp này sẽ chiếm một phần ngân sách vô ích.
- Dòng 4 bỏ lớp đã đóng khoảng thiếu hụt. Thêm bộ xử lý vào lớp này không làm tăng mục tiêu, nên nó phải nhận trọng số không. Đây là khác biệt giữa "chưa có kết quả" và "đã xong việc": hai trạng thái này được xử lý ở hai dòng khác nhau.
- Dòng 5 đến 7 là nguồn của trọng số. Khi lớp đã kiếm được giá trị, đề tài dùng chính tỉ lệ giữa giá trị kiếm được và bộ xử lý đã tiêu, thay vì một ngưỡng suy diễn. Khi chưa kiếm được gì, dùng mật độ giá trị trên chi phí đã đăng ký để công việc đầu tiên đắt không bị đói.
- Dòng 8 chia cho giá trị được chào. Đây là bước làm quy tắc thích ứng quy mô; nếu bỏ dòng này, lớp có giá trị được chào nhỏ sẽ luôn thắng.
- Dòng 9 chặn dưới bởi sàn cố định 0,02. Sàn không được chỉnh trên tập kiểm tra độc lập.
- Dòng 11 là trường hợp phòng thủ khi mọi lớp đều bị loại; chia đều ba phần là hành vi mặc định, không phải một quy tắc được tối ưu.
- Độ phức tạp là không đổi: vòng lặp chạy đúng ba lần, bất kể số nút trong tập tải.

### 4.3. Thuật toán 2 — phân bổ CPU và rót nước có trọng số

Thuật toán này nhận đầu ra của Thuật toán 1, cộng với nhu cầu và các thông tin thời hạn, rồi trả ba phần xử lý. Nó gồm một thân hàm chính và ba tiến trình phụ.

```
THUẬT_TOÁN 2  AllocateCPU(demand, urgent, budget, epoch, weights, starve, floor, sMax)
1   cho k trong [T, E, Q]: d[k] ← demand[k] / epoch
2   nếu d[T] + d[E] + d[Q] ≤ budget:
3       trả (d[T], d[E], d[Q])                // nhu cầu vừa ngân sách
4   f ← WaterFill(d, weights, budget)          // tiến trình 2a
5   cho k: floor[k] ← urgent[k] / epoch
6   f ← RaiseToFloors(f, floor)                // tiến trình 2b
7   nếu tồn tại k với f[k] < floor[k]: đánh dấu không khả thi
8   nếu floor[T] + floor[E] + floor[Q] > budget:
9       scale ← budget / tổng floor
10      cho k: f[k] ← floor[k] × scale
11      đánh dấu không khả thi và trả f
12  cho k với starve[k] ≥ sMax:                // tiến trình 2c
13      want ← sàn × budget
14      nếu f[k] < want và tồn tại lớp cho vay có phần dư lớn nhất:
15          lấy phần thiếu từ lớp cho vay đó và cộng vào f[k]
16          nếu vẫn thiếu: đánh dấu không khả thi
17  trả f
```

Tiến trình 2a — rót nước có trọng số:

```
WaterFill(d, weights, capacity)
1   active[k] ← đúng với mọi k; remaining ← capacity
2   lặp tối đa 4 lần:
3       nếu remaining ≈ 0: assign 0 cho lớp còn active; dừng
4       asum ← tổng weights[k] của lớp còn active
5       cho k còn active: f[k] ← weights[k] × remaining / asum
6       cho k còn active theo thứ tự cố định T, E, Q:
7           nếu d[k] < f[k]: f[k] ← d[k]; remaining ← remaining − f[k]; active[k] ← sai
8       nếu không có lớp nào bị đông lạnh ở lần này: dừng
9   trả f
```

Tiến trình 2b — nâng lên sàn thời hạn:

```
RaiseToFloors(f, floor)
1   cho k theo thứ tự cố định:
2       nếu f[k] < floor[k]:
3           need ← floor[k] − f[k]
4           lấy need từ các lớp đang có f[j] > floor[j], nhiều nhất trước
5           nếu không đủ phần dư: giữ nguyên và báo thiếu
```

Tiến trình 2c — bảo hiểm đói:

```
StarvationInsurance(f, starve, floor, budget, sMax, want)
1   cho k với starve[k] ≥ sMax:
2       nếu f[k] ≥ want: tiếp tục
3       donor ← lớp có phần dư f[j] − floor[j] lớn nhất
4       nếu donor không tồn tại: báo không khả thi
5       chuyển từ donor sang k một lượng bằng phần thiếu, nhưng không vượt phần dư
6       nếu vẫn thiếu: báo không khả thi
```

Các điểm cần hiểu khi đọc thuật toán này:

- Dòng 1 đến 3 của thuật toán chính là đường nhanh: khi tổng nhu cầu không vượt ngân sách, không cần rót nước, mỗi lớp nhận đúng nhu cầu của mình.
- Rót nước đông lạnh một lớp ngay khi nó không dùng hết phần chia của mình, rồi chia lại phần dư cho các lớp còn lại. Thứ tự đông lạnh cố định theo T, E, Q để kết quả không phụ thuộc vào thứ tự duyệt của một cấu trúc dữ liệu.
- Vòng lặp bị giới hạn bốn lần, đủ cho ba lớp. Đây là giới hạn có chủ đích, không phải tham số cần chỉnh.
- Cờ không khả thi được trả về thay vì giả vờ rằng lớp đã nhận được bảo đảm thời hạn. Đây là lựa chọn trung thực: hệ thống báo giới hạn của chính nó.
- Sàn thời hạn và bảo hiểm đói được cấp bằng cách lấy từ lớp đang có phần dư, không phải bằng cách cắt lớp đang bị thiếu. Cách này tránh chuyển thiếu hụt từ lớp này sang lớp khác.

### 4.4. Thuật toán 3 — cập nhật bộ đếm theo từng sự kiện

Bộ đếm là nguồn số liệu của gateway. Mỗi sự kiện chỉ được phép tăng đúng một bộ đếm, tại đúng thời điểm.

```
THUẬT_TOÁN 3  OnEvent(event)
1   nếu event là "lô từ board được chấp nhận":
2       offered[T] ← offered[T] + số mẫu × giá trị trên mỗi mẫu
3       ghi các dòng vào sổ cái bền
4   nếu event là "dòng chuyển sang chờ gửi":
5       offered[E] ← offered[E] + số byte × giá trị trên mỗi byte
6       // tăng lúc ghi bền, không đợi gửi thành công
7   nếu event là "truy vấn có thời hạn được tạo":
8       offered[Q] ← offered[Q] + 1
9   nếu event là "xác nhận từ máy chủ":
10      deleted ← xóa dòng tương ứng trong sổ cái
11      nếu deleted = đúng: earned[T hoặc E] ← earned[T hoặc E] + giá trị dòng đó
12      nếu deleted = sai: bỏ qua       // xác nhận trùng hoặc mã không tồn tại
13  nếu event là "truy vấn trả lời trước hạn":
14      earned[Q] ← earned[Q] + 1
15  nếu event là "bản tin đi về chính mình":
16      bỏ qua nếu mã định danh nằm trong danh sách đã gửi
```

Hai dòng cần nhấn mạnh. Dòng 5 tăng giá trị được chào của dữ liệu đã lưu **lúc ghi bền**, không phải lúc gửi thành công; nếu đợi đến lúc gửi, trong các chu kỳ sớm bộ lập lịch sẽ thấy lớp này không có nhu cầu và không bao giờ cấp cho nó bộ xử lý. Dòng 11 chỉ tăng khi một dòng thực sự bị xóa, nên xác nhận trùng không được tính lần thứ hai. Dòng 16 chặn trường hợp gateway phát lên chính chủ đề nó đăng ký nhận: nếu không có danh sách đã gửi, tiến trình sẽ tự tiếp nhận rồi tự gửi lại kết quả của nó, làm phình cả bộ đếm lẫn công việc.

### 4.5. Thuật toán 4 — một chu kỳ tại gateway

Bộ đếm thời gian kích hoạt sau mỗi 500 mili-giây. Mỗi lần kích hoạt chạy theo trình tự cố định sau.

```
THUẬT_TOÁN 4  GatewayEpoch()
1   khóa bộ đếm; chụp offered, earned, work, truy vấn; mở khóa
2   weights ← WeightsFromYield(...)         // Thuật toán 1
3   parts ← AllocateCPU(...)                // Thuật toán 2
4   remaining ← ngân sách đã cấp cho lớp dữ liệu đã lưu
5   rows ← các dòng chờ gửi, theo thứ tự trong sổ cái
6   cho mỗi row trong rows:
7       nếu row thuộc luồng chỉ giữ giá trị mới nhất:
8           chuyển sang Thuật toán 5; nếu bị gộp thì tiếp tục
9       nếu chi phí ước tính của row vượt remaining: dừng vòng
10      gửi row; remaining ← remaining − chi phí đã ước tính
11  chờ các xác nhận còn sót lại trước khi chốt cửa sổ đo
12  với mỗi xác nhận: chạy Thuật toán 3
13  chạy Thuật toán 8 trên dòng kết quả của chu kỳ này
```

Giải thích trình tự:

- Dòng 1 chụp mọi bộ đếm dưới cùng một khóa. Nếu đọc rời rạc, giá trị được chào và giá trị kiếm được có thể thuộc hai nhịp khác nhau, làm sai phép chia trong Thuật toán 1.
- Dòng 2 và 3 gọi đúng hai hàm lõi dùng chung với mô phỏng; gateway không có quy tắc riêng.
- Dòng 4 đến 10 giới hạn việc gửi bằng phần xử lý đã cấp. Hệ quả của việc giới hạn này là một dòng có thể phải đợi chu kỳ sau, và sổ cái bền giữ nó lại trong lúc chờ.
- Dòng 11 là hiệu chỉnh thời gian: xác nhận của một dòng đã ghi có thể đến sau khi vòng gửi kết thúc, nên cửa sổ đo phải chờ các xác nhận sót lại trước khi chốt số liệu.
- Dòng 13 kiểm ba bất biến ngay trong lúc ghi kết quả, để một dòng sai không bao giờ lọt vào tập dữ liệu dùng để báo cáo.

### 4.6. Thuật toán 5 — gộp giá trị mới nhất

Thuật toán này chạy ngay trước khi gửi, trong cùng phần xử lý đã được cấp.

```
THUẬT_TOÁN 5  CoalesceLatest(row, pendingRows)
1   nếu row không thuộc luồng chỉ giữ giá trị mới nhất: giữ nguyên row
2   key ← khóa ứng dụng của row
3   newer ← bản cập nhật có cùng key, mới hơn và vẫn chưa gửi
4   nếu không tồn tại newer: giữ nguyên row
5   xóa các byte chưa gửi của row khỏi sổ cái bền
6   tăng bộ đếm "đã gộp" lên một
7   offered[E] ← offered[E] − giá trị được chào của các byte đã xóa
8   work[E] ← work[E] − chi phí đã tính cho các byte đó
9   trả "đã gộp" cho Thuật toán 4
```

Các điểm cần hiểu:

- Dòng 1 phân biệt hai loại luồng. Với luồng giữ toàn bộ, mọi byte được bảo toàn theo thứ tự; không có dòng nào trong thuật toán này được áp dụng cho luồng đó.
- Dòng 5 xóa khỏi **sổ cái bền**, không chỉ khỏi hàng đợi trong bộ nhớ. Vì vậy bản cũ không thể được gửi lại ở chu kỳ sau.
- Dòng 6 đếm riêng là đã gộp, không tính là mất dữ liệu. Đây là khác biệt then chốt với trường hợp dữ liệu gộp thật sự bị mất.
- Dòng 7 và 8 sửa cả giá trị được chào lẫn công việc đã tiêu trước khi Thuật toán 1 chạy ở chu kỳ sau. Đây là lý do cơ chế ngữ nghĩa và cơ chế phân bổ chồng lấn: phần cải thiện sau đó một phần đã được tạo ra bởi quyết định gộp này.
- Bộ mô phỏng hiện chưa duy trì khóa ứng dụng riêng, nên dòng 3 là một đơn giản hóa đã công bố. Firmware trên phần cứng vẫn phát chuỗi đầy đủ, nên toàn bộ thuật toán này trên phần cứng chỉ là phép kiểm tra hợp lệ.

### 4.7. Thuật toán 6 — một chu kỳ trong mô phỏng

```
THUẬT_TOÁN 6  SimEpoch(state, workload)
1   tạo công việc đến theo workload của chu kỳ này
2   cập nhật offered, earned, work từ trạng thái công việc
3   weights ← WeightsFromYield(...)          // cùng Thuật toán 1
4   parts ← AllocateCPU(...)                 // cùng Thuật toán 2
5   cho mỗi lớp: phục vụ công việc trong phần đã cấp, ghi kết quả
6   ghi lại hoàn tất, hết hạn, rơi tại nút, đã gộp, trễ truy vấn
7   trả trạng thái mới
```

Mô phỏng đi theo cùng trình tự chu kỳ nhưng bỏ qua độ trễ của máy trung chuyển và cơ sở dữ liệu. Khác biệt giữa hai đường vì thế nằm ở nguồn số liệu và ở tập tải, không nằm ở Thuật toán 1 và 2. Cấu hình của tập tải mang tính xác định: hai mươi lần chạy với giá trị khởi tạo ngẫu nhiên khác nhau trên cùng một tập tải cho kết quả giống hệt. Sự biến thiên trong thử nghiệm được tạo có chủ đích bằng nhiễu tham số và các phiên bản tập tải có nhiễu thời gian, không phải bằng việc đổi giá trị khởi tạo cho đến khi ra kết quả đẹp.

### 4.8. Thuật toán 7 — suy tập tải từ bản ghi thật

```
THUẬT_TOÁN 7  DeriveWorkload(trace, mode)
1   cho mỗi nút trong trace:
2       rate ← kích thước lô đã khai báo / thời gian giữa hai lô đo được
3       bytePerSample ← kích thước payload thật / số mẫu trong lô
4   nếu mode = lượng gửi cố định:
5       volume ← giá trị đã đăng ký
6   nếu mode = suy từ lưu lượng nút:
7       volume ← tổng lưu lượng các nút chuyển sang byte cần gửi
8   trả (rate, bytePerSample, volume)
```

Thuật toán này tạo ra mười một tập tải từ mười một bản ghi tín hiệu thu được, gồm năm bản ghi đợt đầu và ba bản ghi ở mỗi đợt sau. Cả hai chế độ đều đưa vào cùng Thuật toán 6 và cùng Thuật toán 8, nên nếu kết quả khác nhau thì nguyên nhân nằm ở tập tải, không nằm ở quy tắc quyết định.

### 4.9. Thuật toán 8 — kiểm bất biến trên từng dòng kết quả

```
THUẬT_TOÁN 8  CheckInvariants(row)
1   nếu chỉ số gateway của row ≠ trung bình ba tỉ lệ phục vụ: loại
2   nếu số truy vấn được chào ≠ số đúng hạn + số trễ hạn: loại
3   nếu tồn tại lô sai định dạng: loại
4   nếu không đủ ba mã định danh cảm biến: loại
5   nếu cùng một đầu vào cho hai phần xử lý khác nhau: loại
6   nếu lớp đã đóng khoảng thiếu hụt nhận trọng số khác không: loại
7   nếu sàn chống đói bị vi phạm: loại
8   trả "hợp lệ"
```

Dòng 1 đến 4 kiểm dữ liệu đo; dòng 5 đến 7 kiểm chính hàm quyết định. Việc đặt cả hai nhóm trong cùng một thuật toán giúp một lỗi ở bản mô phỏng hoặc bản gateway bị phát hiện ngay cả khi con số báo cáo nhìn có vẻ hợp lý.

### 4.10. Thuật toán 9 — viết lại mã định danh lô

```
THUẬT_TOÁN 9  RewriteBatchID(batch, sequence)
1   id ← mã do firmware phát
2   nếu id trùng mã của một lô đã lưu trong cùng lần khởi động:
3       id ← mã ghép từ mã board và số thứ tự sequence
4   ghi id mới vào sổ cái và dùng id mới khi chuyển tiếp
5   giữ nguyên nội dung dữ liệu
```

Firmware tạo mã lô từ một giá trị ngẫu nhiên mỗi lần khởi động, nên mọi lô trong cùng một lần khởi động ban đầu trùng mã. Nếu không sửa, cơ sở dữ liệu sẽ coi mọi lô sau lô đầu là bản trùng. Thuật toán này sửa ở phía gateway, không đổi firmware, và được chạy trước khi ghi vào sổ cái.

### 4.11. Các bước sửa lỗi và các biến thể thuật toán bị loại

Bốn lỗi tích hợp được sửa trước khi đo: máy chủ từ chối timestamp có quá sáu chữ số thập phân; lược đồ cơ sở dữ liệu phải gồm đủ bước chuyển đổi; hậu tố chủ đề phải lấy mã cảm biến từ nội dung gói tin thay vì chuỗi cố định; và mã lô trùng nhau được sửa bằng Thuật toán 9.

Hai lượt đo cũ bị hủy. Lượt thứ nhất dùng cờ boolean sai cú pháp khiến các tham số đứng sau bị bỏ qua, nên thời gian chạy ngắn hơn mức đã đăng ký, không có tải truy vấn và không có tệp kết quả theo từng chu kỳ. Lượt thứ hai đọc bộ đếm truy vấn sau vòng gửi dữ liệu trong khi bộ đếm các lớp khác được chụp trước vòng đó, khiến kiểm tra ở dòng 2 của Thuật toán 8 không khớp. Cả hai lỗi đổi cách đo, không đổi quy tắc; không lượt nào đóng góp số liệu được báo cáo, và mỗi bản sửa được ghi thành phụ lục của đăng ký tương ứng trước khi lượt đo hợp lệ bắt đầu.

Trước khi chốt Thuật toán 1 và 2, đề tài hiện thực và thử ba họ biến thể. Biến thể cho mượn nguồn tại nút cảm biến dời một lô sang chu kỳ sau để phân bổ dần chi phí cố định; dưới tranh chấp, bộ xử lý tiết kiệm được quá ít và việc hoàn tất bị đẩy về giai đoạn xả. Biến thể sàn hạn theo thời hạn dành phần xử lý tối thiểu cho lớp gần đến hạn nhất bằng cách lấy từ các lớp đã bị đường truyền hoặc bộ ghi giới hạn. Biến thể trọng số khoảng thiếu hụt coi mọi thiếu hụt đều cứu được bằng bộ xử lý; các phiên bản nhạy rơi và thích ứng cải thiện một số trường hợp nhưng vẫn thua nhánh chỉ dùng ngữ nghĩa ở quy mô lớn. Bộ chọn chế độ thắng đối chứng ở dải 1500 đến 2000 nút nhưng giá trị trung bình theo cặp lại âm. Các biến thể này được giữ làm đối chứng hoặc hồ sơ tiêu cực, không được trình bày như đóng góp; phần tiếp theo báo cáo kết quả đo từ đúng chín thuật toán vừa mô tả.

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

## 6. Future work — Hướng nghiên cứu tiếp theo

Mục 5 kết thúc bằng ba con số ở ba nghĩa khác nhau và một danh sách các ranh giới. Mục này biến từng ranh giới đó thành một việc cụ thể cần làm tiếp. Nguyên tắc vẫn giữ nguyên: mỗi hướng phải xuất phát từ một giới hạn đã đo được, phải có bản đăng ký trước khi đo, và không được làm thay đổi con số nào đã báo cáo ở mục 5. Không kết quả nào trong các hướng dưới đây được ước lượng trước.

### 6.1. Từ giới hạn đã đo sang việc cần làm

| Giới hạn đã đo ở mục 5 | Hướng tiếp theo | Điều thay đổi nếu hướng đó đạt |
|---|---|---|
| Bộ phân loại bằng bộ đếm tĩnh chỉ khớp 3/11 bản ghi thật, 2/32 cấu hình và 7/16 trường hợp quy mô | Nhận diện trạng thái trực tuyến | Đường bao từ mô tả sang tiên đoán, gateway tự quyết định bật hay nhường |
| Firmware phát chuỗi đầy đủ, nên nhánh gộp trên phần cứng chỉ là kiểm tra hợp lệ | Firmware phát luồng kèm số phiên bản | Đóng góp ngữ nghĩa được đo trên cùng đường phần cứng với đóng góp chính |
| Chỉ có ba board vật lý; mọi kết quả 1000 đến 3200 nút là mô phỏng đã hiệu chuẩn | Lặp tập tải độc lập và triển khai vật lý lớn hơn | Được phép nói về phạm vi rộng hơn ba board |
| Lưới 36 cấu hình là hiệu chuẩn; bản đăng ký quy mô có 12/16 trường hợp thoái hóa | Đăng ký mới sạch hơn với tập kiểm tra độc lập riêng | Ước lượng ngoài mẫu không còn phụ thuộc vào tập con sau sự kiện |
| Cận trên theo chính sách tốt nhất từng trường hợp còn yếu, tỉ lệ 3,24 | Cận trên chặt hơn | Diễn giải được khoảng còn có thể cải thiện mà không gọi là tối ưu |
| Lợi nhuận thực tế là giá trị trung bình, phản ứng chậm ngay sau khi đường truyền phục hồi | Ước lượng cận biên với cửa sổ đăng ký | Phản ứng nhanh hơn khi nút thắt đổi chỗ |
| Ở tải danh nghĩa, 23,33% truy vấn trễ hạn dù số dòng ghi là lớn nhất | Thử hợp đồng giá trị và thời hạn khác | Có khuyến nghị rõ về đánh đổi, không còn đánh đổi ngầm |

### 6.2. Hướng một: nhận diện trạng thái để bật hoặc nhường cơ chế

**Cần làm gì.** Xây dựng một bộ nhận diện chạy trực tuyến, quyết định thời điểm bật phân bổ theo lợi nhuận thực tế và thời điểm quay lại chia đều. Bộ này không được dùng bộ đếm tĩnh như cổng trước, mà phải quan sát sự đổi của tỉ lệ hoàn thành của lớp dữ liệu đã lưu khi tăng cấp phát có kiểm soát trong một vài chu kỳ.

**Vì sao cần làm.** Cổng thử nghiệm cuối cùng thất bại rõ rệt: ba trên mười một bản ghi thật, hai trên ba mươi hai cấu hình và bảy trên mười sáu trường hợp quy mô. Vì vậy hiện tại quyết định bật hay nhường vẫn do người vận hành cấu hình thủ công, và đường bao chỉ là mô tả sau khi đo. Đây là lý do trực tiếp khiến đóng góp chính chưa thể tự vận hành.

**Đăng ký trước khi đo.** Độ trễ ra quyết định, tỉ lệ cảnh báo sai và số chu kỳ quan sát phải được ghi trước khi chạy tập kiểm tra độc lập. Không được chọn cửa sổ quan sát sau khi đã thấy kết quả.

**Kết quả mong đợi và điều sẽ thay đổi.** Bộ nhận diện mới phải khớp tốt hơn bộ phân loại cũ trên cả ba tập đã dùng, đồng thời không làm giảm phần cải thiện hiện có. Nếu đạt, đường bao trở thành một công cụ tiên đoán đã kiểm chứng và gateway tự quyết định được; nếu không đạt, kết quả âm tiếp tục được giữ và khuyến nghị thủ công ở mục 6.7 vẫn là kết luận chính.

### 6.3. Hướng hai: firmware phát luồng dữ liệu kèm số phiên bản

**Cần làm gì.** Sửa firmware để mỗi bản cập nhật của luồng chỉ cần giá trị mới nhất mang một số phiên bản sống qua cả lần khởi động lại. Phía gateway phải lưu số phiên bản cùng dòng dữ liệu, và máy chủ phải có hợp đồng rõ rằng việc bản mới thay bản cũ không được tính là mất dữ liệu.

**Vì sao cần làm.** Trên phần cứng hiện tại, firmware phát chuỗi đầy đủ, nên nhánh gộp giá trị chỉ được kiểm tra hợp lệ chứ không tạo ra bằng chứng cho đóng góp ngữ nghĩa. Trong khi đó, trên mô phỏng phần này dương ở mười một trên mười một bản ghi thật — bền hơn cả đóng góp chính. Đây là khoảng trống lớn nhất giữa hai nguồn bằng chứng.

**Đăng ký trước khi đo.** Hợp đồng giữa gateway và máy chủ, cách đếm bản bị thay, và cách đối chiếu số dòng cam kết phải được ghi trước khi chạy. Phải chứng minh được rằng cùng một chu kỳ được đo bằng cùng một luật gộp ở cả hai đường.

**Kết quả mong đợi và điều sẽ thay đổi.** Kỳ vọng là phần cải thiện của ngữ nghĩa trên phần cứng cùng dấu với mô phỏng. Nếu đạt, đóng góp phụ có bằng chứng vật lý ngang đường với đóng góp chính; nếu không đạt, đề tài tiếp tục xếp nó ở vai trò phép thử tách phần và không nâng cấp claim.

### 6.4. Hướng ba: lặp tập tải độc lập và triển khai lớn hơn ba board

**Cần làm gì.** Tạo thêm các phiên bản tập tải độc lập ngoài cơ chế nhiễu tham số đã dùng, rồi lặp lại phép đo trên số board lớn hơn ba. Bản đăng ký mới phải sửa lỗi `rm=8/n` làm tốc độ trên mỗi nút bằng không trước khi chạy, chứ không sửa sau khi đã có kết quả.

**Vì sao cần làm.** Tập quy mô lớn hiện có mười hai trong mười sáu trường hợp thoái hóa do lỗi đăng ký, nên tập con 1200 và 1600 nút chỉ mang tính mô tả. Thêm vào đó, toàn bộ kết quả quy mô là mô phỏng đã hiệu chuẩn bằng chi phí đo được từ ba board; đề tài chưa có bằng chứng vật lý nào ngoài ba board đó.

**Đăng ký trước khi đo.** Số board, số nút logic, mức tải, tiêu chí thắng và cách xử lý trường hợp thoái hóa phải được ghi trước khi chạy. Các tiêu chí cũ được giữ nguyên để so sánh, không đổi ngưỡng cho đẹp.

**Kết quả mong đợi và điều sẽ thay đổi.** Kỳ vọng là hiệu ứng trung bình dương vẫn đứng vững trên tập sạch và trên phần cứng lớn hơn. Nếu đạt, đề tài được phép nói về phạm vi rộng hơn; nếu một trong hai không đạt, ranh giới hiện tại được giữ nguyên và ghi rõ trong limitations.

### 6.5. Hướng bốn: cận trên chặt hơn và ước lượng cận biên

**Cần làm gì.** Thay cận trên lấy từ chính sách tốt nhất từng trường hợp bằng một cận trên chặt hơn, đồng thời thử một bộ ước lượng cận biên dựa trên vài chu kỳ gần đây với độ dài cửa sổ được đăng ký trước.

**Vì sao cần làm.** Cận trên hiện cho thấy phần cải thiện thực lớn hơn khoảng còn có thể cải thiện khoảng 3,24 lần, nhưng đây là cận yếu và năm trong mười sáu trường hợp vẫn do chính sách ưu tiên cố định dẫn đầu, nên không được gọi là chuẩn tối ưu biết trước. Song song đó, lợi nhuận thực tế là giá trị trung bình: ngay sau khi đường truyền phục hồi, giá trị kiếm được của lớp dữ liệu đã lưu bắt đầu tăng chỉ sau các xác nhận đầu tiên, nên quy tắc còn thấy lợi nhuận thấp và tiếp tục giữ bộ xử lý lại. Đây là lý do đường bao chỉ nên đọc như vùng vận hành ổn định.

**Đăng ký trước khi đo.** Độ dài cửa sổ và tiêu chí so sánh với quy tắc trung bình phải được ghi trước. Không được thêm tham số mới sau khi đã quan sát tập kiểm tra độc lập.

**Kết quả mong đợi và điều sẽ thay đổi.** Kỳ vọng là cận trên giúp diễn giải khoảng còn có thể cải thiện trung thực hơn và bộ cận biên phản ứng nhanh hơn ngay sau khi đổi chế độ. Nếu đạt, phần thảo luận về đường bao được mở rộng sang cả giai đoạn chuyển tiếp; nếu không đạt, quy tắc không có tham số tinh chỉnh được giữ nguyên như hiện tại.

### 6.6. Hướng năm: hợp đồng giá trị và thời hạn của truy vấn

**Cần làm gì.** Thử các hợp đồng giá trị khác với hợp đồng ba lớp bằng nhau hiện tại, đặc biệt với trường hợp coi trọng độ trễ truy vấn hơn, rồi đo lại ở cả tải danh nghĩa và tải khan CPU.

**Vì sao cần làm.** Ba hệ số bằng nhau là lựa chọn thiết kế, không phải tính chất đo được của tập tải. Độ nhạy cho thấy dấu của phần cải thiện giữ nguyên trong phạm vi đã quét, nhưng không chứng minh được kết quả độc lập với mọi lựa chọn đo. Mặt khác, trên phần cứng ở tải danh nghĩa, quy tắc ghi được nhiều dòng nhất nhưng có 23,33% truy vấn trễ hạn và chỉ số gateway thấp nhất. Đây là một đánh đổi có thật, chưa được đưa vào khuyến nghị vận hành.

**Đăng ký trước khi đo.** Bộ tỉ lệ giá trị mới, ngưỡng trễ truy vấn và tiêu chí chấp nhận phải được ghi trước khi chạy.

**Kết quả mong đợi và điều sẽ thay đổi.** Kỳ vọng là có một hợp đồng làm rõ đánh đổi thay vì để nó ẩn trong một con số trung bình. Nếu đạt, đề tài có thêm khuyến nghị theo mục đích triển khai; nếu không đạt, hợp đồng bằng nhau hiện tại tiếp tục được nêu rõ là lựa chọn, không phải kết luận tối ưu.

### 6.7. Khuyến nghị vận hành hiện tại

Trước khi các hướng trên hoàn thành, chỉ một quy tắc hẹp được phép đưa ra. Bật phân bổ theo lợi nhuận thực tế khi bộ xử lý tiếp nhận đang bão hòa, dữ liệu cảm biến tồn đọng kéo dài và số byte dữ liệu đã lưu tăng lên khi được cấp thêm bộ xử lý. Trong chế độ khan CPU trên bàn ba board, quy tắc thắng chia đều ở ba trên ba vòng. Khi đường truyền lên bão hòa và số byte đã lưu không tăng dù được cấp bộ xử lý, nên tắt quy tắc hoặc dùng giới hạn theo đường truyền lên. Nhánh ngữ nghĩa không được bật trên luồng giữ toàn bộ. Vì cổng nhận diện trạng thái thất bại, quyết định bật hay nhường hiện vẫn do người vận hành cấu hình, chưa tự động.

### 6.8. Trạng thái sản phẩm và bằng chứng

Bản thảo journal hiện đạt 15 trang, 12 hình, 19 bảng và 40 tài liệu tham khảo, đã đưa vào kho mã nguồn và đồng bộ với GitHub. Bằng chứng được đóng băng trước khi viết; các thay đổi sau đó chỉ ảnh hưởng đến lời văn, không ảnh hưởng đến số đo hay quy tắc quyết định. Mọi kết quả âm, cổng thất bại và lượt đo bị hủy được giữ nguyên trong phần limitations, và toàn bộ dữ liệu có thể tái tạo từ mã nguồn công bố cùng bài. Các hướng nêu trên chưa được ước lượng trong bất kỳ con số nào của đề tài này.
