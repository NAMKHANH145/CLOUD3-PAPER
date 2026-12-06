# 3 board vs policy evidence — khoảng trống cần nói rõ (03/12/2026)

## Dữ liệu 3 board thực sự là gì

`README.md` của chính thư mục ghi: 95 s đồng thời, 3 board; đo ACK, `pub_us`, bytes,
dòng DB. Và: *"không phải đánh giá chính sách M5: gateway chạy replay trên Jetson,
không phải ba policy khác nhau được biên dịch vào ba board."*

| Board | ACK | pub_us mean | bytes/batch | DB rows |
|---|---:|---:|---:|---:|
| ESP32-S3 | 254 | 2209 µs | 557 | 80 |
| ESP32D | 249 | 4590 µs | 556 | 80 |
| ESP32-CAM | 248 | 4207 µs | 558 | 40 |

## Hệ quả cho envelope/switch

- Đây là bằng chứng **đường dẫn dữ liệu** và **tham số node**, không phải `X̃` theo policy.
- Không có per-policy outcome trên hardware → không thể xác nhận D1/S1 bằng bộ này.
- Service time lệch **2,1×** giữa S3 và D/CAM. Trace corpus 2/3 có `pub_us` median
  ~2110–2126 µs, tức chỉ phản ánh board nhanh nhất. Đây là **external-validity gap**:
  kết luận policy trên trace có thể không giữ khi 3 board chậm hơn cùng chạy.

## Muốn 'giả lập tiếp' đúng thì phải làm gì

Không map `pub_us` sang `NodeRates` (sai ngữ nghĩa: rate là arrival, không phải service).
Phải thêm **per-node service time** (`NodeService` hoặc `NodeMu`) vào `schedsim`,
calibrate theo 2209/4590/4207 µs, rồi chạy lại P1/P2 với 3 node không đồng nhất.
Đó là P3; kết quả vẫn là simulation, phải gọi đúng tên.

## Trạng thái journal

- 3 board: đủ cho claim **data path trên 3 board**, không đủ cho claim **policy/switch
  trên 3 board**.
- Claim +0,2020 / +0,0171 / +0,1027 giữ nguyên nguồn cũ (Gate 5/6, trace-driven),
  không được nâng nhờ tài liệu này.