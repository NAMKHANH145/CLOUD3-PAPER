# Báo cáo tổng hợp trả lời Review JSA (Round 2 — `review-Jan1`)

- **Ngày hoàn tất:** `2027-01-01`
- **Cơ sở đối chiếu:** `paper/review-Jan1/Danh sách thay đổi bản sửa JSA, việc 1 đến 4.docx`, `Ban-sua.pdf`, `Phu-luc-ban-sua.pdf`, `ban-sua-latex/`, `script-va-so-lieu/`, kho mã nguồn nhánh `jsa-major-revision` (nền `762905b`), chiến dịch `517` lượt chính thức và chiến dịch bổ sung `92` lượt trên Jetson Nano.
- **Tình trạng kiểm toán:** `scripts/jsa_hil/audit_paper_numbers.py` đạt **`143/143 PASSED, 0 MISMATCHES`**; `CLOUD-3-CPU.pdf` (**16 trang**, `675K`, 0 lỗi, 0 `??`, 0 lệnh font cấm); `APPENDIX.pdf` (**7 trang**, `312K`, 0 lỗi, 0 `??`).

---

## Phần 1 — Tổng quan trạng thái & đối chiếu Việc 1–7

| Hạng mục | Nội dung | Trạng thái | Bằng chứng / Vị trí trong bản thảo |
| :--- | :--- | :---: | :--- |
| **6 câu hỏi xác nhận** | `θ_Q`, lý do thêm SLA guard, protocol `v3`, số lượt `v2`, `/tmp` trên Jetson, nguyên nhân `EFF` ở `HIL-6` | **XONG 6/6** | Phần 2 bên dưới; `APPENDIX.tex` (Appendix G–H) |
| **Việc 1–4** | Tính `q_late_exec`, `p99` kép + bounds, phân tích sàn từ chối, bảng `v2` & hiệu chỉnh | **ĐÃ GỘP** | `CLOUD-3-CPU.tex` (Tables 7–8, Mục 5.1/5.4/5.7), `APPENDIX.tex` (Tables A-XIII–A-XV) |
| **Việc 5** | Chạy `GAS` (`gated_aimd_sla`) trên Jetson Nano ở `HIL-1` (`n=8`) & `HIL-QShift` (`n=8`) | **XONG (48/48 `gap=0`)** | Phần 3 bên dưới; `APPENDIX.tex` (Appendix I, Table A-XVI); tóm tắt Mục 5.7 |
| **Việc 6** | Bất đối xứng chi phí 10× (`E1: Ed25519` vs `E2: RSA-3072`, `n=8`) | **XONG (24/24 `gap=0`)** | Phần 3 bên dưới; `APPENDIX.tex` (Appendix I, Table A-XVI); tóm tắt Mục 5.7 |
| **Việc 7** | Ma trận `2×2` (`microSD/tmpfs × single/-q-db-path`, `n=5`/ô) | **XONG (20/20 `gap=0`)** | Phần 3 bên dưới; `APPENDIX.tex` (Appendix I, Table A-XVII); tóm tắt Mục 5.7 |
| **Kiểm toán & Minh chứng** | `audit_paper_numbers.py` + đồng bộ `evidence_jsa_2026_12/` | **XONG (`143/143 PASS`)** | `evidence_jsa_2026_12/E1_latex/`, `A3_v3b_hil_92runs/`, `README.md` |

---

## Phần 2 — Trả lời 6 câu hỏi xác nhận của thầy

### Câu 1. Lý do đổi `θ_Q` từ `0.02` sang `0.05`
- **Kết luận:** **ĐÚNG** với trình tự thực tế trong log và script.
- **Bằng chứng:** Trong `scripts/jsa_hil/run_stage2_pilot_v3.sh` và `v2_and_pilot.csv`:
  - `p1_esla_q40_th02_sd` (300 s, microSD, `θ_Q = 0.02`): `Q_rej = 4.70%`, `m_Q median = 11.64`, `m_Q max = 12.0` (chạm trần).
  - `p5_esla_q90_th02` (120 s, tmpfs, `θ_Q = 0.02`): `Q_rej = 4.08%`, `m_Q median = 12.0`, `m_Q max = 12.0` (ghim cứng trần).
  - Khi nâng lên `θ_Q = 0.05` (`p4_esla_q40_th05`: `Q_rej = 2.77%`, `m_Q = 1.0–1.46`; `p6_esla_q90_th05`: `Q_rej = 4.84%`, `m_Q = 1.39–4.53`), `m_Q(t)` thoát khỏi trạng thái ghim trần `12.0` và điều tiết mượt. Do đó toàn bộ chiến dịch chính thức cố định `θ_Q = 0.05`.
- **Xử lý trong bài:** **Giữ nguyên** đoạn *Choice of `θ_Q`* thầy đã viết trong `Ban-sua.pdf` (đã đổi `\emph` sang `\textbf` theo chuẩn font).

### Câu 2. Lý do thêm bộ bảo vệ SLA sau chiến dịch `v2`
- **Kết luận:** **ĐÚNG** — có **hai** động cơ đồng thời từ `v2` và mô phỏng Batsim.
- **Bằng chứng:**
  - Trên phần cứng `v2` (`v2_and_pilot.csv`): nhánh lai cũ (`eff_aimd`, chưa có SLA guard) từ chối `9.64%` truy vấn ở `HIL-8b`, `12.83%` ở `HIL-5`, và thua `B8` `0.76%` (`p_Holm = 0.0312`) ở `HIL-6`.
  - Song song đó, trên Batsim `SIM-4` / `SIM-QShift`, công thức trọng số gốc `w_k ∝ 1/d_k` nén `w_Q` xuống khi tải truy vấn cao hoặc khi không mất gói (`q = 0.90–1.00`), đẩy `Q_rej` tăng cao trước khi bổ sung `m_Q(t)`.
- **Xử lý trong bài:** **Giữ nguyên** phần thầy đã viết.

### Câu 3. Giao thức cho chiến dịch `v3`
- **Kết luận:** **KHÔNG có** tài liệu giao thức riêng viết trước khi chạy `v3`.
- **Bằng chứng:** `git log -- protocols/ evidence_jsa_2026_12/A5_preanalysis/` chỉ có `protocols/jsa_hil_protocol.md` (khóa ngày `2026-12-24` ở commit `dee6892` / `ead0cb7`, trước chiến dịch đầu tiên; cùng `PROTOCOL_SIM.md` cho mô phỏng). Không có tệp protocol riêng nào trong kho được tạo trước khi chạy `v3` (`2026-12-28..31`).
- **Xử lý trong bài:** **Giữ nguyên** đoạn *Status of the hardware evidence* trung thực của thầy (đã đổi `\emph` sang `\textbf` theo chuẩn font).

### Câu 4. Số lần chạy của `v2`
- **Kết luận:** **ĐÚNG 300 lượt** (`227` đợt đầu + `73` bổ sung), cộng **`9` pilot `v2`** (và riêng chiến dịch `v3` có **`10` pilot `v3`**).
- **Bằng chứng:** Đếm trực tiếp CSV trong `results_jsa_2026_12/hil_v2_head/`:
  - **Đợt đầu (`227` lượt):** `hil1_head_n10` (`110`) + `hil5_netem_head_n8` (`32`) + `hil6_esp32_head_n8` (`32`) + `hil8b_q90_head_n8` (`32`) + `hil7_c2_head_n10` (`20`) + `outage_recovery` (`1`) = **`227`**.
  - **Đợt bổ sung (`73` lượt):** `hil2b_050P_head_n8` (`24`) + `hil4_dead_head_n8` (`24`) + `hil1_fair_head_n10` (`20`) + `hil1_async_wal_n5` (`5`) = **`73`**.
  - **Pilot:** `9` CSV pilot `v2` + `10` CSV pilot `v3` (`p1..p10`).
- **Xử lý trong bài:** **Giữ nguyên** con số `300` lượt ở Appendix G.

### Câu 5. Tệp SQLite thứ hai `/tmp` trên Jetson nằm trên microSD hay RAM?
- **Kết luận:** **`/tmp` nằm trên microSD (`ext4`), KHÔNG phải RAM.** Chỉ `/dev/shm` là `tmpfs` (RAM).
- **Bằng chứng kiểm tra trực tiếp trên Jetson Nano (`2027-01-01`):**
  ```text
  Filesystem     Type   Size  Used Avail Use% Mounted on
  /dev/mmcblk0p1 ext4    59G   27G   30G  47% /          # cả /tmp và /home/long/c3-hil
  tmpfs          tmpfs  2.0G   56K  2.0G   1% /dev/shm   # chỉ nhánh tmpfs
  ```
- **Bổ sung từ Việc 7 (`2×2` factorial, Phần 3):** Khi tách riêng yếu tố môi trường lưu trữ khỏi `-q-db-path`, cả 2 ô `tmpfs` đều xóa sạch đỉnh `>1 s` (`0.00%`), còn cả 2 ô `microSD` vẫn giữ `0.34%`. Đáng chú ý, bật `-q-db-path` trên microSD thực tế làm tăng `Δt_p99` thêm **`+65.7 ms`** (`567.8 → 633.5 ms`) và `Q_viol` thêm `+0.53 pp` (đã cập nhật trung thực vào Mục 5.7 và Table A-XVII).

### Câu 6. Nguyên nhân `EFF` (`yield`) ở `HIL-6` tăng từ `3.95%` (`v2`) lên `19.02%` (`v3`)
- **Kết luận:** **ĐÃ TÌM RA NGUYÊN NHÂN GỐC 100%** — do **sàn trọng số tương đối `-rel-min 0.01`** mới thêm ở `v3` (`CLOUD-3-GATEWAY/src/internal/schedsim/policy.go:1368–1377`).

| Chỉ số (`HIL-6`, trung bình 8 lượt) | `v2 yield` (không `-rel-min`) | `v3 yield` (`-rel-min 0.01`) | `v3 b1_fair` (chia đều) |
| :--- | ---: | ---: | ---: |
| `w_T` | `0.9723` | `0.9689` | `0.2500` |
| `w_Q` | `0.0120` | `0.0107` | `0.2500` |
| `w_E1` / `w_E2` | `0.0084` / `0.0073` | **`0.0102` / `0.0102`** | `0.2500` / `0.2500` |
| `f_Q` (cores) | **`0.3580`** | **`0.2994`** | **`0.2984`** |
| `f_E1 / f_E2` (cores) | `0.2821 / 0.2418` | `0.2901 / 0.2925` | `0.2853 / 0.2983` |
| **`Q_rej (%)`** | **`3.95%`** | **`19.02%`** | **`19.78%`** |
| Thời lượng / `e1_ack` vs `e2_ack` | `360 s` (`2,575 / 1,985`) | `300 s` (`1,700 / 1,680`) | `300 s` (`1,676 / 1,682`) |

- **Cơ chế:** Ở `HIL-6`, `w_T ≈ 0.97`; `-rel-min 0.01` kéo `w_E1/w_E2` từ `0.0084/0.0073` lên `0.0102`, gần bằng `w_Q = 0.0107`, khiến water-filling chia gần đều cho `Q, E1, E2` (`f_Q = 0.2994` vs `b1_fair = 0.2984`), đẩy `Q_rej` lên `19.02%` (sát `B1 = 19.78%`).
- **Xử lý trong bài:** **Đã cập nhật** thẳng vào `APPENDIX.tex` (Appendix G).

---

## Phần 3 — Kết quả 92 lượt thực nghiệm bổ sung (Việc 5, 6, 7)

Tất cả **92/92 lượt** chạy trên Jetson Nano (xung khóa `1,479,000 kHz`, `t_drops = 0`, **`FINAL_LOCKED_AUDIT gap = 0`** tuyệt đối, `cohort bad = 0`) được phân tích theo chuẩn `recompute_queries.py` (gộp cả `q_late_exec`, báo cáo `p99` kép `[lo–hi]`) và lưu tại `results_jsa_2026_12/hil_jan1_v567/` (bản sao minh chứng: `evidence_jsa_2026_12/A3_v3b_hil_92runs/`).

### 3.1. Việc 5a — `v5_hil1_gas_n8` (`24/24`, tải chuẩn `40 qps`)

| Arm | `n` | `X_paper` | `X_late` | `sE1/sE2` | `sQ_late` | `Qrej%` | `Qviol%` | `SLA5_late` | `p99 med [lo–hi] / max (ms)` | `Δt p99/max (>1s%)` | `mQ med/max` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `esla` | 8 | 0.7943 | 0.7943 | 0.600/0.626 | 0.951 | 4.87 | 4.87 | 4/8 | 9.0 [9.6–37.5] / 74.0 | 643.5/2505.3 (0.29%) | 7.65/12.00 |
| `gated_aimd` | 8 | 0.7918 | 0.7918 | 0.595/0.622 | 0.950 | 5.01 | 5.01 | 4/8 | 9.0 [9.5–35.7] / 70.6 | 602.5/2257.3 (0.39%) | 1.00/1.00 |
| `gated_aimd_sla` | 8 | 0.7944 | 0.7943 | 0.599/0.627 | 0.952 | 4.81 | 4.82 | 7/8 | 9.0 [9.5–38.2] / 71.2 | 595.4/1428.2 (0.37%) | 7.73/12.00 |

- So sánh cặp với `esla` (`paper`): vs `gated_aimd` **`+0.31%`** (`[-0.04, +0.68]`, `5/8`, `p_Holm = 0.3750`, **TOST PASS**); vs `gated_aimd_sla` **`-0.01%`** (`[-0.47, +0.41]`, `4/8`, `p_Holm = 0.9609`, **TOST PASS**).

### 3.2. Việc 5b — `v5_qshift_gas_n8` (`24/24`, tải truy vấn cao `72 qps`)

| Arm | `n` | `X_paper` | `X_late` | `sE1/sE2` | `sQ_late` | `Qrej%` | `Qviol%` | `SLA5_late` | `p99 med [lo–hi] / max (ms)` | `Δt p99/max (>1s%)` | `mQ med/max` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `esla` | 8 | 0.8833 | 0.8833 | 0.778/0.783 | 0.973 | 2.72 | 2.72 | 8/8 | 9.3 [9.6–51.0] / 82.5 | 619.1/1130.7 (0.05%) | 10.33/12.00 |
| `gated_aimd` | 8 | 0.9515 | 0.9515 | 0.992/0.997 | 0.817 | 18.30 | 18.30 | 0/8 | 9.2 [9.7–57.4] / 95.3 | 575.6/2525.3 (0.10%) | 1.00/1.00 |
| `gated_aimd_sla` | 8 | 0.8818 | 0.8818 | 0.771/0.776 | 0.980 | 2.05 | 2.05 | 8/8 | 9.2 [9.5–49.4] / 86.2 | 616.8/1402.9 (0.18%) | 5.23/12.00 |

- So sánh cặp với `esla` (`paper`): vs `gated_aimd` **`-7.17%`** (`[-7.46, -6.89]`, `0/8`, `p_Holm = 0.0156*`, **TOST FAIL** — nhưng `gated_aimd` vỡ SLA tới `18.30%`, `0/8`); vs `gated_aimd_sla` **`+0.16%`** (`[-0.20, +0.52]`, `5/8`, `p_Holm = 0.4453`, **TOST PASS** — cả hai đạt `8/8` SLA).

### 3.3. Việc 6 — `v6_easym_n8` (`24/24`, bất đối xứng chi phí `E1: Ed25519` vs `E2: RSA-3072`)

| Arm | `n` | `X_paper` | `sE1/sE2` | `Qviol%` | `SLA5` | `p99 med [lo–hi] / max (ms)` | `Δt p99/max (>1s%)` | `work_E1 / work_E2` (tỷ số) | `w_E1 / w_E2` | `cE1 / cE2 (ms/att)` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `b1_fair` | 8 | 0.9438 | 0.997/0.846 | 6.85 | 0/8 | 8.9 [9.5–36.5] / 220.0 | 713.0/2055.3 (0.37%) | `0.02126 / 0.20417` (9.60×) | `0.2500 / 0.2500` | `2.52 / 27.97` |
| `esla` | 8 | 0.9188 | 0.931/0.818 | 7.32 | 0/8 | 8.9 [9.5–35.5] / 154.8 | 771.3/1528.1 (0.60%) | `0.02014 / 0.20178` (10.02×) | `0.1439 / 0.0132` | `2.44 / 27.84` |
| `gated_aimd_sla` | 8 | 0.9205 | 0.942/0.814 | 7.48 | 0/8 | 8.9 [9.5–34.8] / 159.0 | 801.7/2235.7 (0.60%) | `0.02022 / 0.19958` (9.87×) | `0.0559 / 0.0559` | `2.42 / 27.81` |

- So sánh cặp với `esla` (`paper`): vs `b1_fair` **`-2.64%`** (`[-4.91, -0.73]`, `0/8`, `p_Holm = 0.0156*`, **TOST FAIL**); vs `gated_aimd_sla` **`-0.19%`** (`[-1.57, +1.27]`, `3/8`, `p_Holm = 0.8047`, **TOST FAIL**).
- **Diễn giải trung thực:** `ESLA` nhận diện đúng bất đối xứng chi phí `10.0×` và tự điều chỉnh trọng số **`10.9:1`** (`0.1439` vs `0.0132`), nhưng do `E1` quá nhẹ nên tổng tải chưa vào vùng bão hòa nặng, trong khi SLA guard ghim `m_Q ≈ 10.2` chống sàn microSD (`Q_viol ≈ 7.3%`). Do đó `ESLA` hòa `GAS` và thua nhẹ `B1`.

### 3.4. Việc 7 — `v7_storage_2x2_n5` (`20/20`, ma trận `2×2` lưu trữ × `-q-db-path`)

| Arm | `n` | `X_paper` | `sE1/sE2` | `Qviol%` | `SLA5` | `p99 med [lo–hi] / max (ms)` | `Δt p99/max (>1s%)` | `mQ med/max` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `esla-sd_qdb_sd` | 5 | 0.7914 | 0.591/0.625 | 5.00 | 3/5 | 9.0 [9.6–40.1] / 333.4 | 633.5/3160.7 (0.34%) | 7.83/12.00 |
| `esla-sd_single` | 5 | 0.7952 | 0.596/0.630 | 4.47 | 5/5 | 9.1 [10.4–55.3] / 180.4 | 567.8/2141.6 (0.34%) | 7.79/12.00 |
| `esla-tmpfs_qdb_tmpfs` | 5 | 0.8055 | 0.606/0.639 | 2.30 | 5/5 | 8.9 [9.3–13.6] / 54.7 | 509.7/510.6 (0.00%) | 1.00/1.60 |
| `esla-tmpfs_single` | 5 | 0.8078 | 0.613/0.645 | 2.65 | 5/5 | 9.0 [9.4–10.0] / 49.5 | 509.8/535.1 (0.00%) | 1.00/3.42 |

- **Phân rã tác động chính (`2×2`):**
  - `microSD - tmpfs` (single DB): **`+58.0 ms`** `Δt_p99`, `+1606.5 ms` max, **`+0.335%`** `>1 s`, **`+1.82 pp`** `Q_viol`, `-0.0130` `X_late`.
  - `microSD - tmpfs` (`-q-db-path`): **`+123.8 ms`** `Δt_p99`, `+2650.1 ms` max, **`+0.335%`** `>1 s`, **`+2.70 pp`** `Q_viol`, `-0.0140` `X_late`.
  - `single DB - (-q-db-path)` (microSD): **`-65.7 ms`** `Δt_p99`, `-1019.1 ms` max, `0.000%` `>1 s`, `-0.53 pp` `Q_viol` (tức bật `-q-db-path` trên microSD **tăng** `Δt_p99` `+65.7 ms`).
  - `single DB - (-q-db-path)` (tmpfs): `+0.1 ms` `Δt_p99`, `+24.5 ms` max, `0.000%` `>1 s`, `+0.35 pp` `Q_viol`.

---

## Phần 4 — Tóm tắt thay đổi bản thảo & gói minh chứng

- **`paper/CLOUD-3-CPU.tex` → `CLOUD-3-CPU.pdf` (16 trang, `675K`):**
  - Đã gộp toàn bộ chỉnh sửa Việc 1–4 của thầy, sửa vị trí `Figure 6` (`[!t]`, `0.78\columnwidth`), đổi 2 `\emph{...}` sang `\textbf{...}` (0 lệnh font cấm trên cả 2 file).
  - Bổ sung tóm tắt ngắn gọn kết quả Việc 5, 6, 7 vào Mục 5.7 (gỡ Việc 5–6 khỏi danh sách future work), giữ nguyên độ dài **16 trang**.
- **`paper/APPENDIX.tex` → `APPENDIX.pdf` (7 trang, `312K`):**
  - Cập nhật nguyên nhân gốc Q6 (`-rel-min 0.01`) ở Appendix G và thêm chú thích biên `≤ 0.01 pp` ở `Table A-XV`.
  - Thêm mới **Appendix I** (`\label{app:supplemental}`) với đầy đủ **Table A-XVI** (`HIL-1`, `HIL-QShift`, `HIL-EAsym`) và **Table A-XVII** (`2×2` storage factorial).
- **`scripts/jsa_hil/audit_paper_numbers.py`:** Cập nhật `hil_noncache_n8.esla.x_late` (`0.7859`), `noncache.qps_actual` (`15.6`), và thêm kiểm tra tự động cho toàn bộ `hil_jan1_v567_summary.json` → **`143/143 PASSED, 0 MISMATCHES`**.
- **`evidence_jsa_2026_12/`:** Đã đồng bộ `E1_latex/` (khớp `sha256sum` 100%), thêm toàn bộ 92 CSV + log + JSON vào `A3_v3b_hil_92runs/`, và cập nhật `README.md`.

---

## Phần 5 — Danh sách file tải lên Overleaf

Trên project Overleaf hiện tại (`https://www.overleaf.com/project/6b2a55e1ffb53977f72f2910`), chỉ cần tải đè **2 file bắt buộc** (và 1 file tùy chọn nếu tên tác giả vẫn màu xám):

1. `paper/CLOUD-3-CPU.tex` *(bắt buộc — ghi đè bản cũ)*
2. `paper/APPENDIX.tex` *(bắt buộc — ghi đè bản cũ)*
3. `paper/cas-common.sty` *(tùy chọn — giữ màu chữ đen cho tên tác giả)*

Các file không đổi (`ccloud3.bib`, `cas-dc.cls`, `figures/*.pdf`, `thumbnails/*`) **không cần tải lại**.
