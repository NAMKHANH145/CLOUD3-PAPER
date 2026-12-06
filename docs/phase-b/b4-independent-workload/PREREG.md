# B4 PREREG — Tập tải độc lập + sửa rm=8/n trong đăng ký MỚI

**Tách artifact `phase-b/b4-independent-workload/`; không sửa Phase A.** Không sửa `rm=8/n` retroactive Gate11. Không dùng subset `1200/1600` làm bằng chứng chính. `Gate10 strict vẫn FAIL`. Không đổi seed/workload/ngưỡng sau khi đã thấy kết quả. Không sửa `measurements/`.

## Tập tải độc lập

Tập tải mới không phải nhiễu tham số của tập hiệu chuẩn; có tên, seed, số nút, `rm`, `em`, `n`, `rate`, `e_bytes`, thời lượng, nguồn. Đăng ký trước khi chạy. Giữ tập Phase A nguyên để so sánh. Không chọn tập tải sau khi thấy kết quả.

## Sửa rm=8/n trong bản đăng ký mới

Hiện `rm=8/n` làm tốc độ mỗi nút bằng 0 ở `2400/3200`, `12/16` thoái hóa Gate11. Trong **B4 đăng ký mới**, sửa `rm` trước khi đo (ví dụ không chọn `rm=8/n` tạo rate=0) và ghi khoảng hợp lệ. Không sửa Gate11 cũ. `rm=1` không thêm lý do bật cơ chế. `em=0,5` không claim. 

## Tiêu chí thắng

Cùng đối chứng, cùng seed; hiệu ứng trung bình dương ngoài mẫu vs `fair_queue` trên tập độc lập; không claim thắng từng trường hợp; không dùng `rm=8/n` cũ; `Gate10 strict` không bị sửa; kết quả âm giữ. Phase A không đổi.
