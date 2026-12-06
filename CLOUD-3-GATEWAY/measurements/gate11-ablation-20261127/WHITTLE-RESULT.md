# WHITTLE-RESULT — exact index cho relaxation batch/geometric deadline (05/12/2026)

## 1. Mô hình arm

Đây là **relaxation stochastic** của bài toán epoch, không phải MDP của simulator:

- state `q = 0..8` job trong hàng đợi;
- mỗi epoch có arrival Bernoulli với xác suất `lambda`;
- mỗi job còn sống qua epoch với xác suất `1-theta`, tức deadline hình học
  trung bình `1/theta` (dùng `theta = 1/D`);
- action active phục vụ một batch `b = min(q, batch)` job; mỗi job hoàn tất với
  xác suất `mu`, reward `u` mỗi job; action passive không phục vụ;
- T dùng `batch = 4`; E và Q dùng `batch = 1`;
- `mu` là xác suất một job được CPU **và** egress chuyển xong trong một slot;
  với T/E lấy theo egress capacity, Q lấy 1.

Whittle index được giải bằng **relative value iteration** cho average-reward MDP,
rồi binary search subsidy tại đó active/passive indifferent. Đây là index **đúng
cho arm MDP đã định nghĩa** (sai số số học < 1e-10), không phải index cho
simulator deterministic finite-horizon. Indexability được kiểm tra bằng tính đơn
điệu của bảng index trên các tham số đã chạy.

Code: `src/internal/schedsim/whittle.go`; test: `src/internal/schedsim/whittle_test.go`.

## 2. Kết quả trên lưới baseline 24 cell

Cùng lưới `trace2`, 3 corpus × `g in {0.5, 1, 1.5}` × `DT=8`, so với
`fair_coalesce`:

| Policy | Δ so fair | Wins/24 | Min | Max |
|---|---:|---:|---:|---:|
| `quota_yield_coalesce` | +0.000034 | 1 | 0.000000 | +0.000808 |
| `max_weight` | −0.119602 | 0 | −0.256014 | −0.004766 |
| `greedy_density` | −0.145551 | 0 | −0.330965 | −0.010737 |
| `whittle_queue` | **−0.130134** | **0** | −0.267054 | −0.004766 |

Theo corpus/g:

| Corpus | g | Δ whittle−fair |
|---|---:|---:|
| corpus2 | 0.5 | −0.083405 |
| corpus2 | 1.0 | −0.068741 |
| corpus2 | 1.5 | −0.151090 |
| corpus3 | 0.5 | −0.167686 |
| corpus3 | 1.0 | −0.160180 |
| corpus3 | 1.5 | −0.152635 |
| orig | 0.5 | −0.146489 |
| orig | 1.0 | −0.128794 |
| orig | 1.5 | −0.110716 |

Whittle thua `max_weight` trung bình thêm −0.010532 (0/24 thắng). Nó không phải
baseline mạnh hơn; đây là **negative result có kiểm soát**.

## 3. Diễn giải

- Với `batch=1`, index của arm gần như chỉ còn thứ tự reward/priority; deadline
  hình học không tạo được state-dependence vì passive không bao giờ tốt hơn
  active khi job còn sống.
- Với `batch=4`, index có state-dependence thật (q nhỏ bị trễ, q lớn được ưu
  tiên), nhưng vẫn thua fair: nó không có cơ chế yield theo **realised
  conversion** của policy đề xuất, và không nhìn thấy egress backlog thực.
- Vì vậy **không được viết** “Whittle sẽ thắng nếu làm đúng”, và **không được**
  thay thế `max_weight` bằng row này trong bảng paper. Nếu đưa vào paper, phải
  ghi rõ là exact index cho một relaxation hẹp, chạy post-lock, và thua fair.

## 4. Command

```bash
cd CLOUD-3-GATEWAY
export PATH=/home/namkhanh/sdk/go1.27.4/bin:$PATH
cd src && go build -o /tmp/c3eval9 ./cmd/eval
cd ..
for corpus in corpus2 corpus3 orig; do
  ...
  /tmp/c3eval9 -mode trace2 -split holdout -trace-dir "$dir" \
    -nodes 8 -escale "$g" -dt 8 -out "/tmp/w3_${corpus}_${g}.csv"
done
```

## 5. Status

Post-lock exploratory; không đổi claim khoá, không đổi bảng baseline trong paper.
Full finite-horizon deadline/egress MDP vẫn chưa có exact index; kết quả này chỉ
đóng nhánh “natural finite-state Whittle relaxation”.
