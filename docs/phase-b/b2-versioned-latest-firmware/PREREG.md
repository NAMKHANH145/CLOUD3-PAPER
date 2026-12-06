# B2 PREREG — Firmware ESP32 versioned latest sống qua reboot

**Tách artifact `phase-b/b2-versioned-latest-firmware/`; không sửa Phase A.** Node = ESP32 cảm biến. Không coi supersession là mất dữ liệu. Chỉ rồi mới nói `semantic-on-HIL` nếu đo lại trên phần cứng. Không sửa `measurements/`.

## Yêu cầu firmware

- Mỗi stream kèm `key`, `version` đơn điệu tăng cho mỗi `key`, `supersedes_version`. `version` sống qua reboot (persist NVS/flash hoặc boot-safe recovery; không reset về 0 tạo trùng). Không dùng `state_version` kèm payload nếu backend khóa cứng; hợp đồng rõ.
- Hai chế độ stream: `history` (giữ toàn bộ, Phase A) và `latest` (bản mới nhất chưa gửi thay bản cũ chưa gửi cho cùng `key`, đếm `superseded` riêng, không `lost`).
- `latest` không làm chỉ số `X̃` tăng giả; bản bị thay không đếm value riêng; `superseded` không `lost`.
- Không trích §15.3. Không citation mới.

## Tiêu chí thắng (đăng ký trước)

- Sau reboot, `version` tiếp tục không trùng cho mỗi `key`; không batch duplicate do trùng version; `superseded` đếm đúng; không coi `superseded` mất; gateway/backend không từ chối vì `version`/field lạ trong chế độ `latest`; `history` vẫn nguyên.
- Không claim `semantic-on-HIL` nếu không đo lại `X̃` trên hardware cùng hợp đồng và không mất full history khi không cần. Kết quả âm giữ. Phase A không đổi.
