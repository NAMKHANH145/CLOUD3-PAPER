# BASELINES-RESULT — baseline ngoài + metric robustness (03/12/2026)

## 1. Thiết kế

- `trace2` mode, 3 corpus × `g ∈ {0,5; 1; 1,5}` × `DT=8`; paired theo workload.
- So cùng một trace, cùng cấu hình; delta so với `fair_coalesce`.
- Baseline ngoài: `greedy_density`, `max_weight`, `edf`, `fixed_priority`, `fair_queue`, `fifo`.
- `max_weight` được thêm sau khóa (03/12/2026), chạy đúng lưới 24 cell; xem
  `MAXWEIGHT-RESULT.md`.
- Đây là baseline **kiểu literature**, không phải Whittle index đầy đủ; xem §5.

## 2. Kết quả pooled (n=24 workload-config)

| Policy | Δ so fair_coalesce |
|---|---:|
| `quota_yield_coalesce` | **+0,00178** |
| `quota_cap50_yield_coalesce` | +0,00052 |
| `fair_queue` | −0,05452 |
| `max_weight` | **−0,11964** |
| `edf` | −0,16916 |
| `fifo` | −0,17910 |
| `greedy_density` | −0,18529 |
| `fixed_priority` | −0,18529 |

## 3. Theo corpus

| Corpus | g | greedy_density | edf | fair_queue | yield_coalesce |
|---|---:|---:|---:|---:|---:|
| corpus2 | 0,5 | −0,1076 | −0,1076 | −0,0462 | −0,0058 |
| corpus2 | 1,0 | −0,1503 | −0,1305 | −0,0194 | **+0,0072** |
| corpus2 | 1,5 | −0,1248 | −0,1248 | −0,0739 | −0,0131 |
| corpus3 | 0,5 | −0,2094 | −0,2094 | −0,0167 | +0,0017 |
| corpus3 | 1,0 | −0,2753 | −0,2464 | −0,0622 | **+0,0209** |
| corpus3 | 1,5 | −0,2224 | −0,2224 | −0,1128 | **+0,0161** |
| original | 0,5 | −0,2221 | −0,0879 | 0,0000 | 0,0000 |
| original | 1,0 | −0,1567 | −0,1567 | −0,0933 | −0,0263 |
| original | 1,5 | −0,2101 | −0,2236 | −0,0642 | +0,0073 |

## 4. Metric robustness (pooled)

| Metric | fair | yield | Δ yield−fair |
|---|---:|---:|---:|
| `node_dropped` | 111.736 | 96.280 | **−15.456** |
| `on_time_T` | 0,7754 | 0,8223 | **+0,0469** |
| `completion_T` | 0,9881 | 0,9888 | +0,0007 |
| `latp50_T` | 6,708 | 6,229 | **−0,479** |
| `latp99_T` | 7,208 | 7,208 | 0,000 |

Yield giảm drop và cải thiện on-time/p50; p99 không đổi. Guard không phải artifact
của riêng `X̃`: cùng hướng ở drop/on-time.

## 5. Giới hạn

- `greedy_density`/`edf` yếu vì không có quota/egress-aware; không đại diện Whittle.
- `max_weight` mạnh hơn EDF/FIFO/greedy nhưng vẫn thua fair 11,96 điểm; nó không
  thay thế Whittle, chỉ là baseline queue-aware rẻ hơn.
- Chưa có baseline index đầy đủ; reviewer có thể vẫn hỏi.
- Chênh lệch so fair_coalesce rất nhỏ (+0,0018); không được claim “thắng mọi baseline”.

## 6. Ablation interaction (dữ liệu cũ, không chạy mới)

Gate 11 (32 instance holdout): semantic +7,21 pp, backlog-only +16,94 pp;
phần tách **−4,56 pp** CI [−7,58; −1,53] (8 node) và **−4,90 pp** CI [−6,50; −3,30]
(1000/1600). Kết luận: hai cơ chế **chồng lấn**, không cộng tuyến; paper phải trình bày
ablation như interaction, không phải tổng.

## 7. Kết luận

- External baselines đều thua xa fair_coalesce; yield dẫn pooled nhưng không robust
  theo corpus (corpus2 âm ở g=0,5/1,5; original âm ở g=1).
- Metric robustness ủng hộ cơ chế giảm drop/trễ, không chỉ metric `X̃`.
- Không nâng claim; đây là bằng chứng bổ trợ cho mức B.