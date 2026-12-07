# PROMPT — Q1 reviewer (copy-paste cho agent khác)

Bạn là **reviewer Q1 khó tính** của *IEEE Internet of Things Journal* (fallback: IEEE
Access). Hãy đánh giá bản thảo dưới đây như thể bạn là người quyết định accept/reject, và
đừng nương tay: bài Q1 bị từ chối vì (a) đóng góp không mới, (b) claim vượt quá bằng
chứng, (c) thực nghiệm không đủ để người khác tin.

## 1. Bạn đang đánh giá cái gì

**Paper**: `paper/CLOUD-3-CPU.tex` (IEEEtran journal, **16 trang**, 13 hình, 19 bảng, 40
tham khảo). Build: `cd paper && ./reproduce.sh` → `CLOUD-3-CPU.pdf`.
Tiêu đề: *Regime-Aware Weight Selection for Backlog Scheduling on Resource-Constrained IoT
Gateways*.

**Bài toán.** Gateway IoT chạy đồng thời ba lớp công việc trên một CPU nhỏ: telemetry ingest
(T), durable egress (E), query answering (Q). Câu hỏi của bài: *một bộ cấp phát theo epoch
nên chọn vector trọng số nào, và khi nào việc chọn trọng số không thể giúp gì?*

**Đóng góp bài tự nhận** (hãy kiểm chứng từng cái):
1. **Regime-aware weight selection**: estimator (realised yield), allocator, admission và
   deadline floors **giữ nguyên**; chỉ **vector trọng số** được chọn, dựa trên tỉ lệ chi phí
   công đoạn đo được `ρ = c_E/c_T`. `ρ` lớn ⇒ weight theo backlog (E là công đoạn kế tiếp
   của T); `ρ` nhỏ ⇒ realised yield (các lớp độc lập).
2. **Boundary result (Theorem 2, pipeline invariance)**: nếu E là công đoạn kế tiếp của T
   thì đơn vị công việc là một job gộp chi phí `c_T+c_E`, trần là `1/(c_T+c_E)` job/core/s,
   và `X̃` bất biến với trọng số **miễn là không lớp nào bị bỏ đói** (điều kiện
   `w_T c_T = w_E c_E`). Hệ quả: equal weights bỏ đói công đoạn dài khi ρ≫1.
3. **Đo trên hai tháp**: Batsim/SimGrid (SIM) và hardware-in-the-loop (Jetson Nano 1 core
   pinned, ESP32 boards, Mosquitto TLS, Postgres backend).
4. **Kết quả âm được giữ**: qmatch null (+0.0013), Gate 15 fail, blended arm kém hơn, và
   **ba claim cũ đã bị rút** (3 % spread, −38 % fixed priority, adaptive>greedy p≈0.02).

**Số liệu chính** (phải đối chiếu, không tin lời tóm tắt):
- CPU bão hoà (79 % một core, `-epasses 20000`, n=6/arm): max-weight 32 327 > adaptive
  31 220 > greedy 31 187 > strict 30 240 > edf 28 427 > yield 27 433 > equal weights
  25 387 ⇒ spread 27.3 %; adaptive trong 3.5 % của arm tốt nhất (Welch t=1.09, ns);
  equal weights thua 27.3 % (t=13.25).
- Ack-limited (3.5 % một core, n=6/arm): spread 7.7 % (đây là control).
- Năng lượng ở saturation: 3.97 / 4.23 / 4.91 mJ mỗi mẫu (adaptive / max-weight / fair),
  cùng 2.27–2.28 W. 1 giờ pinned (ack-limited): 1.392 mJ/mẫu, throughput ổn định 3.3 %.
- ρ-sweep (khai báo + chi phí thật cùng tăng): 3 ms → equal weights dẫn (3 477 vs 3 019,
  t=−1.10); 12 ms → adaptive +9.8 % (t=2.95); 50 ms → +28 %.
- Thiết bị thứ hai (x86): hướng giữ, spread 4.9 % (n=3).
- Hai gateway instance: throughput/instance không đổi; cgroup share 50/50: không tác dụng
  (19 187 vs 18 993, t=0.32).
- SIM (Batsim, 5 workload × 5 policy): near_budget +0.2797, burst +0.0119, outage +0.2370,
  sustained −0.0256 (âm, giữ), uplink_bound +0.0068; A1 partial, A2 fail, A3 pass.

## 2. Đọc gì để đánh giá đúng (theo thứ tự)

| Tệp | Vì sao |
|---|---|
| `paper/CLOUD-3-CPU.tex` | bản thảo — nguồn chân lý về claim |
| `paper/ALGORITHM-SPEC.md` | đặc tả estimator/allocator, đăng ký tham số, kiểm thử nhất quán |
| `validation/hil/CALIBRATION.md` | **record HIL chuẩn**: banner authority + bảng final numbers + mọi vòng A1–A5, E1/E1b/E2/E3, B3, ρ-sweep + bảng "withdrawn claims" |
| `validation/hil/data/*.jsonl` | dữ liệu thô của từng bảng (a3 `a3-reps.jsonl`, A4 `a4-cpu-bound.jsonl`, ρ `rho-sweep.jsonl`) |
| `validation/batsim/RESULT.md` | **record SIM chuẩn** (bảng 5×5 + verdicts + 5-seed dispersion) |
| `docs/THEORY-BOUND.md` | finite-sample bound (weighted Hoeffding, bảng n) |
| `docs/PIPELINE-BOUNDARY.md` | dẫn xuất + bằng chứng cho Theorem 2 |
| `docs/REVIEW-BACKLOG.md` | **các điểm yếu đã biết và chưa làm** — đừng báo lại như phát hiện mới, nhưng được phép nói chúng nghiêm trọng đến mức nào |
| `docs/PLAN.md`, `docs/PLAN-E.md` | pre-registration của từng vòng (kỳ vọng/falsifier/risk) |
| `paper/COVER-LETTER.md` | bài tự định vị novelty thế nào |

Nguyên tắc: **kiểm tra số trong `.tex` đối chiếu với `CALIBRATION.md`/`RESULT.md`**. Nếu
một con số trong bài không tìm được nguồn, đó là finding hạng nặng.

## 3. Bối cảnh kỹ thuật bạn cần biết để không review sai

- Thiết bị: Jetson Nano (4 core, JetPack 4.x), gateway Go, một core pinned (`taskset`),
  `-ccpu 1`. Egress có chi phí **tổng hợp** (`-epasses`, vòng số học) để đẩy CPU — đây là
  hạn chế đã biết, không phải claim về thuật toán egress.
- "CPU bão hoà" được xác lập bằng **CPU của process đo ngoài** (`ps %cpu` ~79 %), không
  bằng counter nội bộ (counter là cộng dồn; hiệu số khớp 77 % vs 79 %).
- Ack-limited = throughput bị chặn bởi đường ack/backend (35 batch/s), không phải CPU.
- Simulator: Batsim 4.2.1/SimGrid 3.35 là trọng tài độc lập (nó sở hữu thời gian và
  completion); `schedsim` (Go) chỉ sinh bảng đóng băng, không phải tháp kiểm chứng.
- Quy tắc bất di bất dịch của nghiên cứu: **chỉ vector trọng số được thay đổi giữa các arm**;
  estimator/allocator/admission/deadline giống hệt. Không tune sau khi thấy số. Mọi kết quả
  âm phải giữ.
- Số liệu đóng băng: tag `evidence-v2`; bản nộp: tag `q1-submission`.

## 4. Bạn phải trả về gì

Viết bằng tiếng Việt, có thể dùng thuật ngữ tiếng Anh. Cấu trúc:

**(1) Verdict**: reject / major revision / minor revision, kèm 3 câu lý do.

**(2) Đánh giá đóng góp cốt lõi.** Trả lời thẳng:
- Regime-aware weight selection có thực sự là *đóng góp* hay chỉ là *switch* giữa hai
  baseline đã biết (max-weight và realised-yield)? Nếu là switch, cần điều kiện gì để nó
  đáng công bố?
- Theorem 2 có phải là kết quả mới, hay là hệ quả tầm thường của "throughput bị chặn bởi
  công đoạn chậm nhất"? Nếu tầm thường, phải diễn đạt lại thế nào cho đúng tầm (ví dụ:
  định lý về *lớp rule* đạt trần, kèm điều kiện non-starving)?
- Định vị so với: cgroup CPU shares, EDF/priority cho gateway, MaxWeight/backpressure,
  và các scheduler gateway đã công bố 2023–2025. Bài có thiếu baseline nào **bắt buộc**
  không?
- Nếu bạn cho rằng **ý tưởng cốt lõi nên được sửa** (khung lý thuyết, phát biểu định lý,
  cách kể chuyện, hoặc đổi trọng tâm sang "boundary + negative results" thay vì "scheduler
  mới"), hãy viết **đề xuất cụ thể**: phát biểu lại đóng góp (≤120 từ), cấu trúc lại mục
  nào, bỏ mục nào.

**(3) Claim–evidence audit.** Lập bảng: mỗi claim trong Abstract/Intro/Conclusion → bằng
chứng (file + bảng/n) → đạt/không đạt/overclaim. Chỉ rõ câu nào cần sửa và sửa thành gì.

**(4) Kiểm thử và thống kê.** Đánh giá:
- Cỡ mẫu (n=6/arm), CI95, Welch, Holm; chỗ nào còn thiếu hiệu chỉnh hoặc thiếu power.
- Việc chọn cấu hình CPU-bound **sau** vòng ack-limited (đã khai báo exploratory) có chấp
  nhận được không, và cần gì để chứng minh không phải p-hacking.
- Tính đúng của phép so sánh giữa các thiết bị (Jetson vs x86), giữa các chế độ.
- Đề xuất **tối đa 5 thí nghiệm** bổ sung, mỗi cái: câu hỏi, cấu hình, số run, tiêu chí
  thành công, thời gian ước tính. Ưu tiên cái làm thay đổi quyết định accept/reject.

**(5) Điểm yếu theo mức** (🔴/🟠/🟡), mỗi điểm 1–3 câu, kèm cách xử lý.

**(6) Đánh giá khả năng tái lập**: đọc `paper/reproduce.sh`,
`validation/hil/env_check.sh`, `validation/README.md` và nói rõ: một người lạ có dựng lại
được 27.3 % và 3.97 mJ không? Thiếu gì?

**(7) Nếu bạn là editor**: 5 câu hỏi bạn sẽ gửi tác giả, và 1 câu bạn sẽ hỏi associate
editor.

## 5. Ràng buộc

- **Không sửa file**. Chỉ đọc và báo cáo (trừ khi được yêu cầu rõ ràng là hãy sửa).
- Không đề xuất thay đổi **số đã đo** hoặc tune tham số để có kết quả đẹp hơn; nếu một
  con số yếu, hãy nói nó yếu và đề xuất thí nghiệm mới.
- Đừng khen cho có. Nếu bài chỉ đáng Q2, nói thẳng và chỉ rõ khoảng cách.
- Nếu cần, hãy chạy `cd paper && ./reproduce.sh` để kiểm tra build (kỳ vọng 16 trang,
  0 overfull, 0 undefined) và `python3 -c` đọc các `.jsonl` để kiểm lại mean/CI.
- Cuối cùng: **một đoạn 5 câu** tóm tắt bạn sẽ viết gì trong review form gửi tác giả.
