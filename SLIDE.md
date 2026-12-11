# Lập lịch CPU cho IoT Gateway

## Backlog-Aware CPU Scheduling with an Operating Envelope

- Một thuật toán lõi: **realised-yield CPU scheduler**
- Envelope = phạm vi đo được thuật toán phát huy tác dụng
- B6 blind đã xong: tiên đoán đúng dấu 3/4 cells (primary pass)

---

# Vấn đề

- Gateway IoT có CPU cố định nhưng phải xử lý đồng thời telemetry, gửi dữ liệu lên server, truy vấn và lệnh điều khiển.
- Các tác vụ tranh chấp tài nguyên CPU nhưng điểm nghẽn có thể nằm ngoài CPU, nên phân bổ tài nguyên không phù hợp sẽ làm hiệu năng giảm.

---

# Đề xuất

- **Realised-yield CPU scheduler:** Mỗi chu kỳ 500 ms, hệ thống đo giá trị thực tế mà từng lớp công việc đã tạo ra để tính trọng số, rồi phân bổ CPU theo trọng số đó; lớp nào đủ nhu cầu trước sẽ dừng lại và nhường phần thừa cho lớp còn lại. Nhờ vậy, lớp tiêu thụ tài nguyên hiệu quả sẽ được giữ hoặc tăng phần CPU, còn lớp tiêu CPU nhưng tạo ít kết quả sẽ tự bị giảm.
- **Operating envelope:** Xác định rõ điều kiện thuật toán phát huy tác dụng - chỉ nên bật khi CPU của gateway đang khan hiếm; ngoài phạm vi này, thuật toán có thể chỉ hoà hoặc thua cách chia truyền thống.

---

# Kiểm thử: chỉ trả lời hai câu hỏi

| Câu hỏi | Bằng chứng | Kết quả |
|---|---|---|
| 1. Có cải thiện được không? | Holdout ngoài mẫu, Batsim độc lập, hardware thật | Có điều kiện: holdout `+1,71` điểm phần trăm (yếu, trượt tiêu chí thắng từng trường hợp); hardware khan CPU `+10,27` điểm (54,18% → 64,45%) |
| 2. Khi nào có lợi, hoà, bất lợi? | Các vòng đo thay đổi điểm nghẽn + B6 mù đã đăng ký trước | Xem bảng ba vùng dưới đây |

Ba con số thang 100 điểm đo ở ba điều kiện khác nhau: không thay thế nhau, không cộng lại.

---

# Đường bao: ba vùng

| Vùng | Điều kiện | Bằng chứng |
|---|---|---|
| **Có lợi** | ACK nằm trong vòng điều khiển, CPU khan hiếm | B6: `+5,8%` và `+1,6%` dòng đã xác nhận; hardware `+10,27` điểm |
| **Hoà** | ACK bind trước CPU, hoặc spool không tách được các phương án | B6 spool: mọi phương án bằng nhau trong sai số |
| **Bất lợi** | ACK tắt, điểm nghẽn nằm ngoài CPU | Spool: phương án density thắng ~56%; quá tải kéo dài trên Batsim: yield thấp hơn fair |

B6 đã đăng ký dự đoán trước: đúng dấu 3/4 cells và đúng hạng 4/4 cells — cả hai tiêu chí đều đạt; cell spool dự đoán âm nhưng thực tế hoà (mọi phương án bằng nhau) nên không có thứ tự để tiên đoán ở đó.

---

# Kết quả âm và giới hạn

- Thuật toán không thắng mọi trường hợp: ở quy mô lớn, tiêu chí thắng từng trường hợp bị trượt với 8 thắng, 7 hoà, 1 thua; một số tải còn cho kết quả âm.
- Biến thể tự chuyển chế độ theo `ρ > 3` đã được đo và bị bác bỏ nên không đưa vào thuật toán đề xuất; các ngưỡng đã đăng ký trước cũng không được chỉnh lại sau khi thấy kết quả.
- Phần truy vấn trong thí nghiệm hiện là tải tổng hợp, firmware chưa phát số phiên bản nên nhánh ngữ nghĩa chưa đo được trên phần cứng, và đường xác nhận qua backend thật còn hạn chế.
- Đã đưa DPP, WF²Q, EEVDF và Whittle vào đối chứng trên cùng workload: ở chế độ E-dominant, yield thắng fair/WF²Q/DPP/Whittle/MaxWeight 12/12 lượt và không thua EEVDF lần nào (thắng 6, hoà 18) — nhưng chưa tách hẳn khỏi EEVDF nên không claim thắng baseline này.

---

# Trạng thái (cập nhật 2026-12-12)

- Đã hoàn thành toàn bộ thực nghiệm: mô phỏng (`4fcf644` + `q1-gate` + `q1-het` + `hwlike` + ablation §15.1 + jitter §15.3), bàn thử ESP32 → Jetson → HomeServer (`iot_paper`), B6 mù (160 lượt), và các cell preregistered R1–R4.
- Cơ chế bảo vệ thời hạn/chống đói tài nguyên: binary gateway hiện tại đã nối dây; đo đối chứng on/off (`n=6`) và starvation cell chưa cho thấy lợi ích đo được nên không claim.
- Cả 3 board ESP32 thật đã phát qua gateway vào backend giấy và persist đủ (S3: 176, ESP32D: 96, CAM: 94 batch trong lượt kiểm chứng).
- Backend trên HomeServer đã rút gọn còn một dịch vụ duy nhất `cloud3-paper` (:18081) ghi vào `iot_paper`; đường truyền E2E laptop → Jetson → HomeServer đã xác minh sạch.
- Bản thảo paper `paper/CLOUD-3-CPU.pdf` đã hoàn thiện ở **12 trang** chuẩn IEEE journal (10 hình vẽ lại, 9 bảng, 42 trích dẫn, 0 overfull, 0 undefined, `reproduce.sh` chạy xanh).

---

# Việc còn mở trước khi nộp

- Rà soát văn phong/bố cục bản 12 trang cùng đồng tác giả (giữ nguyên mọi điểm neo số liệu và kết quả âm).
- Hoàn thiện submission pack: Zenodo DOI, ORCID từng tác giả, funding/COI, thứ tự tác giả.

---

# Xin ý kiến thầy

- Em xin chốt hướng nộp bài **một thuật toán + operating envelope đo được (gồm vùng hoà/thua và kết quả âm)** cho tạp chí **IEEE IoT-J**, với phương án dự phòng **IEEE Access** nếu cần.
- Thầy duyệt giúp bản thảo 12 trang hiện tại (`paper/CLOUD-3-CPU.pdf`) và các điểm neo giữ nguyên kết quả preregistered (R1–R4, B6, H1, selector `ρ > 3` bị bác bỏ).
