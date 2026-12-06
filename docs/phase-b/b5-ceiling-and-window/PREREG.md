# B5 PREREG — Cận trên chặt + cận biên + tách nhịp + cửa sổ + hợp đồng giá trị

**Tách artifact `phase-b/b5-ceiling-and-window/`; không sửa Phase A.** Không gọi tối ưu; không sửa lợi nhuận trung bình hiện tại; không suy diễn số cũ; không đổi số đã đo. Không sửa `measurements/`.

## Cận trên chặt

Phase A hiện cận trên best-of-policies yếu: `Gate14` `3,24`, `5/16` vẫn `fixed_priority`. B5 đăng ký một cận trên chặt hơn chỉ để diễn giải headroom, **không** gọi oracle/tối ưu biết trước. Không đụng số Gate14 cũ. Kết quả âm giữ.

## Ước lượng cận biên `dy/df`

Thử ước lượng cận biên `dy_k/df_k` vài chu kỳ gần đây với cửa sổ đăng ký trước, so với lợi nhuận trung bình hiện tại `y_k`. Không chỉnh sau khi thấy kết quả; không sửa `y_k` cũ. Nếu đạt, mở rộng giai đoạn chuyển tiếp; nếu không, giữ quy tắc không tham số.

## Tách nhịp + cửa sổ đăng ký

- Tách nhịp điều khiển nhanh vs báo cáo dài. 
- Cửa sổ `H=40` Phase A không đổi. B5 đăng ký trước một trong: `EMA/half-life`, cửa sổ theo số xác nhận thay vì số chu kỳ, hoặc marginal window. Không chọn cửa sổ sau khi đã thấy kết quả. `ack-complete` chốt cửa sổ sau khi chờ ack sót lại vẫn giữ. Hiện sàn/cửa sổ thứ ba chưa đo.
- Chỉ đăng ký `EMA/half-life`, `N-xác-nhận`, `marginal` làm biến thể mới; không thay `H=40` Phase A.

## Hợp đồng giá trị/thời hạn khác

Nếu thử hợp đồng giá trị/thời hạn khác, đặc biệt những người coi trọng độ trễ truy vấn, đăng ký trước bộ tỉ lệ giá trị mới, ngưỡng trễ truy vấn, tiêu chí chấp nhận, rồi đo lại cả tải danh nghĩa và khan CPU. Hệ số `1:0,02:400` Phase A là hợp đồng khai báo; không suy diễn số cũ. Kết quả âm giữ.
