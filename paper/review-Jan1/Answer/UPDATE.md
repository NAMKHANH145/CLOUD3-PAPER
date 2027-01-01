# Báo cáo trả lời Review JSA

## 1. Trạng thái chung
- **Bản thảo:** 

`CLOUD-3-CPU.pdf` (**16 trang**, đã gộp  1–4 + tóm tắt  5–7 ở Mục 5.7); `APPENDIX.pdf` (**6 trang**, gộp Table A-XIV–A-XVII  ở trang 6, thêm Appendix I).

- **Test bổ sung:** Đã chạy  **92/92 lượt** trên Jetson Nano (xung khóa `1,479 MHz`, `t_drops=0`, `gap=0` trên `92/92`).

## 2. Xác nhận 6 câu hỏi

| Câu | Kết luận | Bằng chứng chính & vị trí sửa |
| :--- | :--- | :--- |
| **Q1** | Đổi `θ_Q` `0.02 → 0.05` (**ĐÚNG**) | Ở `0.02`, `m_Q` ghim trần `12.0` (`Q_rej 4.08–4.70%`); ở `0.05`, `m_Q` điều tiết mượt (`1.0–4.53`). |
| **Q2** | Lý do thêm SLA guard (**ĐÚNG**) | `v2 eff_aimd` có `Q_rej 9.64%` (`HIL-8b`), `12.83%` (`HIL-5`), thua `B8 0.76%` (`HIL-6`); đồng thời Batsim `SIM-4/QShift` nén `w_Q`. Giữ nguyên. |
| **Q3** | Protocol riêng cho `v3` (**KHÔNG**) | Kho chỉ có `protocols/jsa_hil_protocol.md` (trước `v1`) và `PROTOCOL_SIM.md`. Giữ nguyên đoạn của thầy. |
| **Q4** | Số lượt `v2` (**ĐÚNG**) | `227` đợt đầu + `73` bổ sung (`9` pilot `v2`, `10` pilot `v3`). Giữ nguyên ở Appendix G. |
| **Q5** | `/tmp` trên Jetson (**microSD `ext4`**) | `/tmp` nằm trên `/dev/mmcblk0p1` (`ext4`), chỉ `/dev/shm` là `tmpfs` (RAM). Đã kiểm chứng thêm bằng ma trận `2×2` (Việc 7). |
| **Q6** | `EFF` ở `HIL-6` `3.95% → 19.02%` | Do `-rel-min 0.01` nâng `w_E1/w_E2` (`0.0084/0.0073`) lên `0.0102` (sát `w_Q=0.0107`), kéo `f_Q` về `0.2994` (gần `B1=0.2984`). Đã ghi vào Appendix G. |

## 3. Kết quả 92 lượt bổ sung (Việc 5–7, chi tiết ở Appendix I)
- **Việc 5 — On-device `GAS` (`n=8`/nhánh, 48 lượt, Table A-XVI):**
  - `HIL-1` (`40 qps`): `ESLA` (`0.7943`, `Q_viol 4.87%`, `4/8` SLA) ≈ `GAS` (`0.7944`, `4.82%`, `7/8`; **`-0.01%`**, `p_Holm=0.9609`, TOST PASS); vs `Gated-AIMD` (`+0.31%`, TOST PASS).
  - `HIL-QShift` (`72 qps`): `ESLA` (`0.8833`, `2.72%`, `8/8`) ≈ `GAS` (`0.8818`, `2.05%`, `8/8`; **`+0.16%`**, `p_Holm=0.4453`, TOST PASS); `Gated-AIMD` vỡ SLA **`18.30%`** (`0/8`).
- **Việc 6 — Bất đối xứng 10× (`HIL-EAsym`, `E1: Ed25519` vs `E2: RSA-3072`, 24 lượt, Table A-XVI):**
  - `ESLA` tự chỉnh trọng số **`10.9:1`** (`0.1439` vs `0.0132`, tỷ số work `10.02×`), nhưng do `E1` nhẹ nên tổng tải chưa bão hòa nặng và `m_Q ≈ 10.2` chống sàn microSD (`Q_viol 7.32%`): hòa `GAS` (`0.9188` vs `0.9205`, **`-0.19%`**, `p_Holm=0.8047`) và thua `B1` (`0.9438`, **`-2.64%`**, `p_Holm=0.0156*`).
- **Việc 7 — Ma trận `2×2` lưu trữ × `-q-db-path` (`n=5`/ô, 20 lượt, Table A-XVII):**
  - `tmpfs` xóa sạch đỉnh `>1 s` (`0.00%`, `Δt_p99 509.7–509.8 ms`, `Q_viol 2.30–2.65%`) ở cả 2 chế độ DB.
  - `microSD` giữ `0.34%` `>1 s` (`Q_viol 4.47–5.00%`), và bật `-q-db-path` trên microSD **tăng** `Δt_p99` thêm **`+65.7 ms`** (`567.8 → 633.5 ms`, `Q_viol +0.53 pp`).
