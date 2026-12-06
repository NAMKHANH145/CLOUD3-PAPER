# B1 PREREG — AMENDMENT 1 (operationalisation, written before any probe run)

**Ngày:** 2026-12-03. **Trạng thái:** viết trước khi chạy `epoch-probe` lần đầu.
**Không đổi** `τ = 0,01`, `τ_late = 0,10`, `δ = +0,05 core`, `p = 2`, `k = 2`,
các tập T1/T2/T3, hay tiêu chí thắng của `PREREG.md`. Amendment này chỉ chốt
những chỗ `PREREG.md` để mở: (a) công thức đo từng tín hiệu, (b) cách chọn
lớp lấy budget, (c) mốc `t0` và định nghĩa độ trễ.

## A1.1 Định nghĩa tín hiệu (đo từ trạng thái simulator, không từ CSV cũ)

Với mỗi epoch `t`, sau `ApplyEpoch`, chỉ xét job lớp E:

- `stored_E(t)   = Σ_j (BytesStored_j − CoalescedBytes_j)` — byte đã lưu và **còn là giá trị**
  (byte bị LATEST supersede không phải offered value, §5.3).
- `committed_E(t) = Σ_j BytesAcked_j` — byte đã được ACK; chỉ ACK mới hoàn tất (§3.4).
- `pending_E(t)  = Σ_j (BytesStored_j − BytesAcked_j − BytesLost_j − CoalescedBytes_j)`.
- `s_E(t)        = committed_E(t) / stored_E(t)` nếu `stored_E(t) > 0`, ngược lại `1`.

Với lớp Q trong epoch `t`: `done_Q(t)` = số job Q có `OutcomeAt == t` và outcome
`answered` hoặc `expired`; `late_Q(t) = #{done_Q and OutcomeAt > Deadline} / done_Q(t)`
nếu `done_Q(t) > 0`, ngược lại `0`. Cửa sổ dùng tổng tử/tổng mẫu, không lấy trung bình
các tỉ lệ rỗng.

Cửa sổ: `before = [t0−k, t0−1]`, `after = [t0+p, t0+p+k−1]`.
`Δx = mean_after(x) − mean_before(x)` cho `x ∈ {s_E, pending_E, committed_E, late_Q}`.

## A1.2 Probe

- Chạy trên **policy đang là incumbent** `fair_queue`, không chạy trên `quota_yield_coalesce`.
  Lý do: quyết định thực tế là *có bật cơ chế yield hay tiếp tục chia đều*, nên nhiễu
  cần đo là phản ứng của hệ khi cấp thêm CPU cho E **từ trạng thái chia đều**.
- `t0 = 10` (sau burst mặc định `BurstEpochs = 6`), `p = 2`, `k = 2`.
- Nguồn budget: xét `k ∈ {Q, T}`, `surplus_k = F_k − work_k(epoch trước)/T_epoch`,
  trong đó `F_k = dec.Quota[k]` (core) và `work_k` là `ServedWork[k]` của epoch vừa chạy.
  Chọn `k` có `surplus_k` lớn nhất, hoà thì Q trước T.
- Chỉ probe nếu `surplus_k ≥ δ` và `F_k ≥ δ`; nếu không, epoch đó **không probe**.
- Khi probe: `dec.Quota[E] += δ`, `dec.Quota[k] −= δ`. Không sửa `TotalCap`, không sửa
  `X`, `Enqueue`, `ServeQ`, không cắt sàn/thời hạn của policy.

## A1.3 Quyết định

`enable` khi và chỉ khi `Δs_E ≥ τ` **và** `Δpending_E < 0` **và** `Δlate_Q ≤ τ_late`.
Mọi trường hợp còn lại — kể cả `0 < Δs_E < τ`, không probe được, hay thiếu cửa sổ —
là `decline` (nhường/chia đều). Đây là nhánh bảo thủ đã ghi trong `PREREG.md`
(`Δs_E ≤ 0` hoặc `Δlate_Q > τ_late` → nhường), không phải tham số mới.

Ground truth: `Δ = X̃(quota_yield_coalesce) − X̃(fair_queue)`, cùng `cfg`, cùng seed,
chạy bằng `Run` không probe. `Δ > 1e-9` → positive; `Δ < −1e-9` → negative; còn lại zero.
Dự đoán positive ⇔ `enable`. Zero tính là **sai** (như Gate 15).

## A1.4 Độ trễ

Quyết định đọc được ở cuối epoch `t0+p+k−1 = 13`, tức **2 epoch sau khi kết thúc probe**
(`k = 2`), thoả ràng buộc `≤ 2–3` chu kỳ. Không có thêm độ trễ ẩn.

## A1.5 Đánh giá

- T1: đúng 11 trace thật, `seed = 7`, `nodes = 8`, `wmin = 0.02`, cấu hình y như
  `run-gate12.sh`; không tune.
- T2: 32 instance Gate 11 (`n8` × `rm ∈ {0.85,1.15}` × `em ∈ {0.75,1.5}` = 16;
  `n ∈ {1000,1600}` × `rm ∈ {0.006,0.01}`, `em = 1` = 16), `seed = 7`.
- T3: 16 instance Gate 10 (`n ∈ {1200,1600,2400,3200}`, `em = 1`), `seed = 7`.
- Báo thêm hai baseline không cần tham số: *luôn enable* và *luôn decline*;
  và bảng nhầm lẫn. Không chọn ngưỡng/cửa sổ sau khi thấy số.
- Kiểm tra giá trị sử dụng: chạy `gated` = `fair_queue` đến hết epoch 13 (có probe),
  sau đó `quota_yield_coalesce` nếu `enable`, ngược lại tiếp tục `fair_queue`;
  so `X̃(gated)` với `X̃(fair)`, `X̃(yield)`. Probe vẫn tiêu CPU trong chế độ gated,
  nên đây là chi phí thật, không phải upper bound.

## A1.6 Bất biến

- Không sửa `CLOUD-3-GATEWAY/src` hay `measurements/`. Driver là bản sao read-only
  của `internal/schedsim` tại `HEAD`, cộng một wrapper export nhỏ; hash từng file
  được ghi trong log chạy.
- `X̃` lấy từ `summarize` của chính simulator, cùng `cfg.Horizon`.
- Mọi instance, kể cả instance sai và instance `decline` sai, đều nằm trong CSV.

## A1.7 Nếu trượt

Giữ nguyên `3/11`, `2/32`, `7/16`. Không đổi `τ`, `δ`, `p`, `k`, `t0`, không thêm
tín hiệu, không chọn lại cửa sổ. Kết luận khi đó: probe nhân quả **không** biến
đường bao thành tiên đoán được trên ba tập này; Phase A vẫn đứng.