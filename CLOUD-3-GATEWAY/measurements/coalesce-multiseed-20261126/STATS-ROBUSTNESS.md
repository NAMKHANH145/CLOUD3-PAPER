# Kiểm tra bền vững của CI (27/11/2026)

Không chạy simulator; chỉ lấy lại các CSV đã có. Mục đích: trả lời "CI t có bị dăm
instance `em=0,5` chi phối không" và "có phải thắng strict không".

## Phương pháp

- Bootstrap percentile 10.000 lần, `random.seed(20261127)`, lấy mẫu có hoàn lại trên
  **paired delta** `X̃(yield) − X̃(fair_coalesce)` trong cùng instance.
- Sign test hai phía, `H0: P(Δ>0)=0,5`, dùng `math.comb`, không xấp xỉ normal.

| Tập | n | mean Δ | bootstrap 95% | so với CI t | sign test |
|---|---:|---:|---|---|---|
| `ci36/` (calibration, 8 node) | 36 | **+0,1056** | **[+0,0815, +0,1288]** | t: [+0,0808, +0,1305] — khớp | 33/36, p < 0,00001 |
| `gate10-n*-e1` (holdout 16 instance) | 16 | **+0,0171** | **[+0,0049, +0,0319]** | t: [+0,0020, +0,0322] — khớp | 8/16, p = 1,00 |

## Đọc kết quả

1. **CI bền**: bootstrap và CI t trùng nhau ở cả hai tập → kết luận "vượt trung bình"
   không phụ thuộc vào giả định phân phối chuẩn, cũng không bị 3 instance `em=0,5` kéo.
2. **Không phải thắng strict**: sign test trên holdout cho p = 1,00 (8/16 dương, 7 hoà,
   1 âm). Điều này **củng cố** chứ không mâu thuẫn với việc Gate 10 trượt tiêu chí 3.
   Trên lưới calibration thì 33/36 dương (p < 0,00001), nhưng đây là in-sample.
3. Khi viết paper: dùng "vượt có ý nghĩa thống kê ở mức **trung bình**", kèm cận dưới
   dương của bootstrap; **không** viết "thắng trên từng instance".

Artifact nguồn: `ci36/n8-rm*-em*.csv`, `gate10-n{1200,1600,2400,3200}-e1.csv`.
Không tạo số mới ngoài bootstrap/sign test của dữ liệu đã đo.
