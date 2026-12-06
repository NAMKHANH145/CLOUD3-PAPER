# FEASIBILITY — CPU scheduling backlog-aware (03/12/2026)

## 0. Focus

Bài toán chính: **khi nào cấp CPU cho lớp T (backlog-aware) thay vì chia đều**, trong
điều kiện CPU + egress + deadline. Theorem và synthetic chỉ để giải thích và xác nhận cơ chế,
không thay đổi focus.

## 1. Tài sản hiện có

| Thành phần | Trạng thái |
|---|---|
| Trace 3 corpus, ~30 cluster độc lập | có |
| Fluid model + Proposition 1 + Theorem + C1–C3 | **proof đầy đủ** (`THEOREM-PROOF.md`) |
| Synthetic phase diagram, burst, quota | có, tái lập được |
| Ứng viên quota 50% + cổng egress | synthetic +0,0236…+0,0254; **trace FAIL** (`CAP50-RESULT.md`) |
| Guard corner trên trace | +0,00192, 3/3, 0/108 oan |
| Quy tắc switching trên trace | **thất bại** (P1–P5, cap50, qmatch) |
| Khóa thống kê | `STATS-LOCK.md` |
| Baseline ngoài | `BASELINES-RESULT.md`: yield +0,0018 pooled; baseline −0,055…−0,185 |
| Paper bản B | `paper/CLOUD-3-CPU.tex` 16 trang; theorem + baseline + phase; compile sạch |

## 2. Tính khả thi theo mức claim

### A. Envelope mô tả + guard (an toàn)
- Evidence: trace + guard + phase diagram.
- Claim: “yield giúp ở vùng egress headroom; guard bảo vệ corner”.
- Khả thi: **cao**, có thể viết ngay.

### B. Theorem + synthetic phase diagram (trung bình)
- Evidence: fluid LP + mô phỏng tối giản.
- Claim: “điều kiện đủ cho switching có lợi, theo density `1/(wλ)`”.
- Khả thi: **cao**; proof đã đầy đủ, phải nói rõ fluid-limit và sửa C1 cũ.

### C. Thuật toán quota 50% + cổng egress, xác nhận trên trace
- Evidence: synthetic +0,0254 (không burst), +0,0236 (burst); trace cap50 −0,0001,
  qmatch +0,0013, CI chứa 0.
- Kết luận: **FAIL**; không còn là go/no-go, chỉ là negative result.

## 3. Khoảng trống kỹ thuật

1. `quota_yield_coalesce` hiện dùng `yieldWeights` + `AllocateCPU`, không phải quota cứng 50%.
   Cần thêm biến thể **cap T ở 50%** hoặc quota floor, không sửa policy cũ.
2. Cổng egress `U ≥ 1` cần tính từ trace (`B`, `λ_T`, `b`) — hiện có `escale`/`egress` flag.
3. Chưa có proof hình thức; chỉ là LP + fluid limit.
4. Chưa có hardware; 3 board chỉ data-path.

## 4. Tính khả thi venue

| Venue | Điều kiện | Xác suất |
|---|---|---|
| IEEE Access | bản hiện tại | 85–90% |
| IEEE IoT-J | theorem + synthetic + trace envelope | **65–75%** |
| IEEE TNSM / ToN | cần quota50 xác nhận trace (đã FAIL) | **30–40%** |
| IEEE TII | cần hardware + real deployment | <20% |

Lý do: TNSM/ToN cần một trong hai — bằng chứng thực nghiệm mạnh hoặc lý thuyết đủ sâu.
Ta có lý thuyết mô hình + synthetic, nhưng trace confirmation của thuật toán mới là thiếu.

## 5. Rủi ro

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| Synthetic → trace gap | cao | implement đúng quota50, prereg, cluster bootstrap |
| Quota quá cao gây starvation (q70 sụp) | cao | giữ 50%, test 40/50/60 |
| Pseudo-replication (5 seed ≡ 1) | cao | cluster theo trace, không theo dòng |
| Fluid theorem không đúng finite-sample | trung bình | nói rõ fluid-limit, burst shift |
| Không có hardware | trung bình | scope data-path, không claim deployment |

## 6. Kế hoạch 4 tuần (không dàn trải)

**Tuần 1 (đã xong):** proof đầy đủ + khóa thống kê + hình phase diagram.

**Tuần 2:** baseline ngoài (Whittle/utility accrual) trên trace cũ; metric robustness;
ablation interaction.

**Tuần 3:** viết §3–§5, reproducibility, cover letter; submit IoT-J.

**Không còn tuần quota50:** nhánh C đã FAIL, không tuning thêm.

## 7. Go/no-go

**PASS** nếu:
- `quota50+gate − fair ≥ +0,01` trên ≥2 corpus;
- cluster CI không chứa 0;
- không ô nào giảm >1 pp.

**FAIL** nếu:
- dương chỉ ở một corpus, hoặc CI chứa 0;
- quota50 làm E/Q starvation ở trace.

Khi FAIL: không tuning thêm; chốt paper ở mức B + guard.