# SUPPLEMENT-PLAN — page budget for IoT-J

> **Quyết định (2026-12-07): giữ 16 trang và trả phí trang.** Kế hoạch cắt xuống 12–13 trang
> dưới đây **không được thực hiện**; nó được giữ lại để tham khảo nếu toà soạn yêu cầu rút
> gọn. Bản hiện tại: 16 trang, 13 hình, 19 bảng, 0 overfull.

## 1. Hiện trạng

- `paper/CLOUD-3-CPU.pdf`: **16 trang**, 13 hình, 19 bảng.
- IoT-J: 8 trang đầu không phụ phí; vượt 8 trang thu **$175/trang** theo
  Author Guidelines 2025. 16 trang tương đương 8 trang vượt = **$1.400**.
- Không có giới hạn cứng 16 trang, nhưng bản 16 trang là quá dài cho một
  bài measurement/theory và làm loãng đóng góp chính.

## 2. Mục tiêu

Đưa main paper về **12–13 trang** mà không bỏ bằng chứng; phần còn lại chuyển
supplementary. Ưu tiên giữ:

- Theorem + LP + chứng minh ngắn (§III.H).
- Hình phase diagram (Hình 2).
- Bảng baseline ngoài và metric phụ (Table XII–XIII).
- Guard + negative trace switching.

## 3. Nội dung chuyển supplementary

| Hạng mục | Vị trí | Lý do |
|---|---|---|
| Complete Policy Suite (41 policy) | §Complete Policy Suite + Table allpol | chi tiết enumeration, không cần trong main |
| Raw hardware mechanism results | Table rawmech | 18 dòng, phù hợp supplementary |
| Raw trace results | Table rawtrace | 11 dòng, tóm tắt đã có trong main |
| Detailed gate analysis | §Detailed gate analysis | giữ 1 đoạn tóm tắt, chuyển bảng từng gate |
| Một số hình phụ | f10–f12 | giữ hình nào được trích trực tiếp trong lập luận chính |

Không chuyển: Hình 2 (phase), Table XII/XIII, bảng gate chính, Hình 5 (real
traces), Hình HIL.

## 4. Ước lượng

- Table allpol + rawmech + rawtrace + detailed gate: khoảng **2,5–3 trang**.
- Có thể gộp §Complete Policy Suite vào supplementary, giữ một câu trỏ tới
  “the full 41-policy enumeration is in the supplement”.
- Mục tiêu sau chuyển: **12,5–13,5 trang**; vẫn còn 4–5 trang vượt 8 trang
  ($700–$875), thấp hơn đáng kể so với 16 trang.

## 5. Việc cần làm khi có quyết định

1. Tạo `paper/supplementary/` và chuyển nguyên khối LaTeX, không sửa số.
2. Thêm câu trỏ supplement trong §VI và §VII.
3. Cập nhật `reproduce.sh` để build cả main và supplement.
4. Đo lại `pdfinfo`; ghi số trang vào cover letter.

## 6. Không làm

- Không xóa bảng negative để “đẹp” số.
- Không đổi claim hay CI khi chuyển trang.
- Không thêm figure mới nếu không có dữ liệu mới.