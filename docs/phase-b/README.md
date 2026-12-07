# Phase B — tách artifact, đăng ký trước khi đo

**Không sửa Phase A.** Không đổi số cũ `4fcf644`, không đụng `measurements/`, không sửa `PROPOSAL.md`, `paper/`, và các ghi chú cũ (nay đã gộp vào `PLAN.md`/`REVIEW-BACKLOG.md`), test/CI. Phase B không nâng claim hiện tại. Nếu kết quả âm, giữ. Nếu chưa chạy, ghi `NOT_RUN`, không bịa.

Mỗi `b*-*/PREREG.md` là bản đăng ký **trước** khi đo. Mỗi `b*-*/RESULT.md` là kết quả sau; không được chọn ngưỡng/cửa sổ sau khi đã thấy kết quả. `STATUS.md` tóm tắt.

- B1 `b1-online-detector/`
- B2 `b2-versioned-latest-firmware/`
- B3 `b3-multi-board/`
- B4 `b4-independent-workload/`
- B5 `b5-ceiling-and-window/`

Hiện chỉ tạo bản đăng ký. B1/B4/B5 cần artifact độc lập; B2/B3 cần hardware/firmware thật.

Connectivity: `CONNECTIVITY-AND-ROLES.md`. Simulation without ESP32: `SIMULATION-WITHOUT-ESP32.md`.
