# PAPER-B-CHANGES — các sửa bắt buộc cho bản B (03/12/2026)

Đây là checklist sửa `paper/CLOUD-3-CPU.tex` theo mức B. Không thêm claim mới.

## 1. Abstract

- Thêm một câu: “We prove a fluid-limit envelope: a density-ordered allocation
  dominates fair sharing; the gap is strict exactly when fair misallocates CPU.”
- Đổi “primary contribution is a backlog-aware rule” thành “primary contribution is
  an operating envelope and a density-ordered rule; qmatch is its egress-paced instance”.
- Giữ nguyên “negative gates retained”; thêm “the trace confirmation of the switching
  rule is negative and is reported as such.”

## 2. §3 Mathematical Foundation

- Thêm LP (P), Bổ đề greedy, Theorem 1, Proposition 1; trích `THEOREM-PROOF.md`.
- Sửa mọi chỗ dùng `ρ = u/w` làm density: với `X̃`, density là `1/(wλ)`.
- C1 cũ chỉ dùng cho T-priority hoặc mục tiêu tổng utility; không dùng cho `X̃`.
- Thêm đoạn qmatch: pacing theo `B/b` + reallocation; hai cơ chế, không phải priority.

## 3. §6 Rationale

- Thêm hình phase diagram synthetic: trục `U`, `D`; đường fair/q50/qmatch.
- Nói rõ qmatch thắng ở `U<1` nhờ pacing; ở `U≥1` nhờ reallocation.
- Không claim “qmatch thắng trên trace”; chỉ synthetic + trace envelope.

## 4. §7 Evaluation

- Thêm bảng baseline ngoài: `greedy_density −0,185`, `EDF −0,169`, `fair_queue −0,055`,
  `yield +0,0018` so fair_coalesce.
- Thêm metric robustness: drop −15.456, on-time T +4,69 pp, p50 −0,479 epoch; p99 0.
- Guard: ghi CI chạm 0, chỉ “directional”; 3/3; 0/108 oan.
- Thêm câu: “The switching rule failed P1–P5, cap50, and qmatch; these are reported
  as negative results, not hidden.”

## 5. §8 Limitations

- 8 trace-cluster; 5 seed là pseudo-replication.
- Không hardware policy A/B; M5 chỉ data-path.
- Theorem fluid-limit; không finite-sample bound.
- Baseline chưa có Whittle index đầy đủ.

## 6. Bảng/hình cần thêm

1. `fig:phase` — synthetic phase diagram (U × D).
2. `tab:baselines` — baseline ngoài pooled.
3. `tab:metrics` — drop/on-time/p50/p99.
4. `tab:claims` — claim–evidence–CI (từ `STATS-LOCK.md`).

## 7. Câu không được viết

- “Our algorithm outperforms all baselines.”
- “The switching rule is validated on traces.”
- “C1 is `u_T/w_T` highest.”
- “Guard is statistically significant.”
- “qmatch is optimal finite-sample.”

## 8. Kết luận

Bản B đứng nếu abstract và §3–§7 phản ánh đúng ba claim: envelope mô tả, guard
directional, theorem fluid-limit. Mọi chỗ khác là negative/exploratory.

## 10. Ghi chú đảo framing (05/12/2026)

Mục 1–2 ở trên là **lịch sử**, không còn là chỉ dẫn hiện hành. Bản hiện tại giữ
**bộ lập lịch là đóng góp chính**; đường bao + theorem là **hỗ trợ**; semantic chỉ
là ablation tách phần. Lý do: đóng góp thực nghiệm của đề tài là cơ chế lập lịch,
không phải một định lý fluid-limit độc lập.
## 9. Trạng thái thi hành (03/12/2026)

Đã sửa trực tiếp `paper/CLOUD-3-CPU.tex`:

- Abstract: thêm fluid-limit envelope, density order, qmatch pacing, negative switching.
- §III.H `Fluid-limit foundation`: LP, Lemma 1–2, Theorem 1, Corollary 1, Proposition 1;
  sửa density thành `1/(a_k λ_k)`.
- §V.E `Operating envelope and phase diagram`: thêm `figures/f13-phase.pdf`, Hình 2.
- §VI.E `External baselines and secondary metrics`: thêm Table XII (baseline) và
  Table XIII (metric phụ).
- §VII.D `Fluid limit and baseline scope`: nêu rõ fluid limit, không Whittle.
- Conclusion: thêm theorem, baseline, negative switching.
- `pdflatex`+`bibtex`+`pdflatex`×2: 16 trang, 0 citation undefined, 0 error.

Còn lại: đọc lại toàn bộ prose, kiểm tra số trang theo template venue, và quyết định
có giữ Hình 2 (phase) trong bản gửi IoT-J hay chuyển supplementary.
