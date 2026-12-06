# CONSISTENCY-AUDIT — bản B (03/12/2026)

## 1. Build

- `./reproduce.sh`: rc=0.
- `pdfinfo`: 16 trang.
- 0 citation undefined; 0 reference undefined; 0 overfull hbox.
- 13 hình, 21 bảng.

## 2. Claim ↔ evidence

| Claim | Nguồn | Trạng thái |
|---|---|---|
| Fluid envelope `X* ≥ X_fair`, strict iff fair misallocates | §III.H, `THEOREM-PROOF.md` | khớp |
| Density `δ=1/(aλ)`, không phải `u/a` | §III.H | đã sửa |
| qmatch là pacing + reallocation | §III.H Prop. 1 | khớp |
| 36-instance `+0.2020` | Table X, `STATS-LOCK.md` | giữ |
| holdout `+0.0171`, CI `[0.0020,0.0322]` | Table X/XI, `STATS-LOCK.md` | giữ |
| hardware `+0.1027`, 3/3 | Table XIV, `STATS-LOCK.md` | giữ |
| baseline ngoài `+0.0018`; `−0.0545…−0.1853` | Table XII, `BASELINES-RESULT.md` | khớp |
| metric phụ drop `−15456`, on-time `+0.0469`, p50 `−0.479`, p99 `0` | Table XIII | khớp |
| guard `+0.00192`, 3/3, 0/108 oan, CI chạm 0 | §VI.D | giữ |
| switching trace FAIL | §VI.D, `P1/P2/P3` | giữ negative |
| cap50/qmatch trace FAIL | §VI.E, `CAP50/MATCH` | giữ negative |

## 3. Câu đã sửa

- Abstract: scheduler vẫn là primary; theorem/envelope là supporting; semantic là ablation.
- Introduction: primary contribution = backlog-aware scheduler; supporting =
  envelope + density order; semantic là ablation tách phần.
- Scope: bỏ “only upper bound computed”; nói rõ Theorem 1 là fluid limit.
- §III.H: bỏ C1 cũ `u/w`; dùng `1/(aλ)`; cap `\bar y_T`.
- Corollary 1: bỏ tham chiếu C2/C3 không định nghĩa.
- Conclusion: thêm theorem, baseline, negative switching.

## 4. Rủi ro còn lại

1. **Trang**: 16 trang, vượt 8 trang IoT-J; phí 8×$175=$1.400 nếu giữ nguyên.
   `SUPPLEMENT-PLAN.md` đưa phương án 12,5–13,5 trang.
2. **Whittle**: đã implement exact index cho một **relaxation finite-state**
   (batch/geometric deadline/egress success), chạy post-lock: −0,130134 so fair,
   0/24 thắng; xem `WHITTLE-RESULT.md`. Đây không phải index cho MDP đầy đủ của
   simulator; exact Whittle cho finite-horizon deadline/egress-coupled MDP vẫn mở.
   Paper giữ remark: trong fluid relaxation, objective-weighted index order trùng
   density order; `greedy_density` thiếu chuẩn hoá `λ` nên chỉ là load-control
   baseline, không phải index policy đó.
3. **Finite-sample**: theorem không có convergence-rate bound; paper đã nói rõ.
   Đã viết `FINITE-SAMPLE-BOUND.md`: certified finite-horizon resource LP bound
   (valid cho mọi policy), không phải finite-sample optimality/convergence theorem.
4. **Pseudo-replication**: 5 seed không độc lập; đã nói rõ.
5. **Hardware**: 3 board, không policy A/B; đã nói rõ.

## 5. Post-lock transport, baseline and guard checks (P5–P9, exploratory)

After the locked claims were frozen, three transport checks compared
`quota_yield_coalesce` with the existing `quota_adapt40_coalesce` variant, one
fresh-grid check tested a telemetry-starvation fallback, and one preregistered
fresh grid tested the runtime version of that fallback:

| Grid | n | yield − fair | candidate − yield |
|---|---:|---:|---:|
| P5 trace, nodes 4/8/16, escale 0.5/1.5/6 | 54 | −0.00364 | **+0.01166** [+0.00568,+0.01860] |
| P6 trace, nodes 6/12, escale 1/3, DT 6/10 | 48 | −0.00006 | **+0.00839** [+0.00428,+0.01306] |
| P7 synthetic coalesce (ci36 shape) | 36 | **+0.10563** | **−0.05058** [−0.07376,−0.02734] |
| P8 guard, fresh trace grid | 24 | −0.00060 | **+0.00423** [−0.00113,+0.01119], H1 FAIL |

Candidate is `adapt40` for P5–P7 and the `s_T<0.30` guard for P8.
The P8 row is a cell-level counterfactual, not the runtime policy.

The ranking inverts between the trace envelope and the synthetic coalesce
grid. No single fixed rule wins both. P5/P6 confirm the adaptive-gap advantage
on trace; P7 shows the current yield rule is much stronger on the synthetic
grid that carries the locked +0.0171/+0.0964/+0.2020 claims.

The max-weight baseline is the one post-lock item now visible in Table XII;
the text labels it as added after the grid was locked. It changes no existing
number and no locked claim.

Consequences:

- The locked claims remain valid for the yield/coalesce family; do not replace
  the algorithm on P5/P6 alone.
- “Fair coalescing remains the strongest competitor” must be read as
  **strongest external competitor**. The internal adaptive-gap variant is
  stronger on the trace grid but weaker on the synthetic grid.
- P5–P7 are exploratory under `STATS-LOCK.md`; they add no locked claim and
  were not used to change a threshold or the paper's headline numbers.
- The queue-aware max-weight baseline loses by 0.1196 on the frozen 24-cell
  grid (24/24 negative); it is a stronger external check than EDF/FIFO/greedy
  but still does not close the gap.
- P8 tested a `s_T < 0.30` fair fallback on a fresh trace grid. The direction
  is positive (+0.00423) but the CI includes zero, so the preregistered H1
  fails and the offline guard branch is closed.
- A runtime version of the same rule was then implemented as a policy. It was
  positive versus yield on P5/P6/P8 (+0.00422/+0.00174/+0.00380) and exactly
  neutral on the P7 synthetic grid (0.00000), but the preregistered P9 fresh
  grid reversed it: guard − yield −0.00043 [−0.00348,+0.00282], H1 FAIL. The
  runtime branch is closed; this is not a deployment or a paper claim.
- Paper wording should state the ranking inversion as a scope limitation, not
  hide it.

### Non-node checks (05/12, exploratory)

Two bounded checks were run after the P9 result to see whether the remaining
oracle/index gap could be closed without hardware. Neither adds a paper number
or changes a locked claim.

1. **T/Q-only fluid grid.** 75 instances (five rates, three query periods, five
egress ratios), six policies, E disabled. `quota_yield_coalesce` and
`fair_coalesce` were equal in all 75 cells (mean 0.479680); max-weight, EDF and
greedy density were equal in 6 cells and lower elsewhere. The grid therefore
has no yield-versus-fair separation and is not used as evidence.
2. **Exact oracle search.** 288 tiny T/Q instances (horizon 3, two nodes) were
solved exhaustively. There was no cell in which yield beat fair; the oracle
did not supply a useful policy ranking. The oracle remains a non-causal toy
bound, not a finite-sample claim.

These checks close the “run a node-free oracle grid” branch. The follow-up
finite-state Whittle relaxation is in `WHITTLE-RESULT.md`: its exact index loses
−0.130134 versus fair (0/24), so it does not become a stronger baseline and is
not added to the paper table. The full deadline/egress-coupled MDP index and a
finite-sample convergence rate remain open; `FINITE-SAMPLE-BOUND.md` adds only a
certified finite-horizon resource bound, not a convergence theorem.

## 6. Kết luận

Không còn mâu thuẫn claim–số trong các mục đã sửa. Bản B sẵn sàng review nội bộ;
trước khi gửi cần quyết định giữ 16 trang hay chuyển bảng chi tiết sang supplement.