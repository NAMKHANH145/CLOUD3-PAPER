# Gate 2 — hồ sơ kết quả (ghi nhận 27/11/2026)

**Không có file kết quả định lượng cho gate này.** Thư mục chỉ có
`GATE2-PREREG.md`, 3 file trace `.txt` và `esp32-trace-summary.csv` (tham số firmware),
**không có CSV policy nào**.

Kết quả âm của Gate 2 chỉ tồn tại dưới dạng prose trong
`ARCHITECTURE-PAPER.md` §9.32: *"Gate 1–3 (trace ESP32 thật, 3 corpus / 9 profile node)
thất bại ở chế độ overload có nhiều mẫu rơi tại node: backlog-aware thua `fair_queue`
trong một số trace"*.

Vì không có artifact, **không được trích Gate 2 như bằng chứng định lượng**, không được
bịa số hay dựng lại bảng từ prose. Tiêu chí H1/H2/H3 trong prereg được ghi là **không có
kết quả lưu lại**; kết luận được phép giữ nguyên là thất bại/ ranh giới, như đã ghi.

Muốn có artifact định lượng phải chạy lại `-mode trace`/`trace2` trên corpus này với
source hiện tại và ghi nhãn **tái dựng**, không gọi là kết quả gốc.
