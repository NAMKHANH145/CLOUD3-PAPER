# Docs — bản đồ + trạng thái hiện tại

Thuật toán nộp duy nhất: **realised-yield weights + weighted max-min**
(`quota_yield`, terminal-ACK accounting). Mọi biến thể khác đã thử đều bị
bác bỏ và chỉ còn một bản ghi: [`PATH-B/EVIDENCE.md`](PATH-B/EVIDENCE.md).

## Người mới vào dự án — đọc mục này trước (5 phút)

**Bối cảnh một đoạn.** Một gateway IoT CPU yếu phải chia 1 core cho ba loại việc:
T (nhận telemetry từ node), E (nén/ký/gửi batch đi), Q (trả query tổng hợp).
Bài nộp một scheduler **realised-yield**: trọng số của mỗi class tỉ lệ với
utility *thực sự được ACK xác nhận* (`s_k/W_k`), đưa vào weighted max-min
allocator. Kết quả chính: thắng rõ trong mô phỏng khi ACK nằm trong vòng lặp
và tải E độc lập; trên hardware thật thì **hoà** với các baseline mạnh
(EEVDF/WF²Q/fair) — vùng thắng/thua đó là *operating envelope* đã đo, và
paper trình bày cả ba vùng, không claim vô địch. Manuscript hiện tại:
16 trang (`paper/CLOUD-3-CPU.tex`, 6 hình, 12 bảng, 43 tài liệu tham khảo).

**Hệ thống thật gồm 3 tầng.** Node (ESP32 thật hoặc `loadgen` trên laptop)
—MQTT/TLS→ gateway trên **Jetson Nano** (policy `yield`, 1 core thật)
—MQTT/TLS→ **HomeServer**: mosquitto → backend `cloud3-paper` (:18081) →
Postgres/TimescaleDB `iot_paper` (:5433); backend gửi ACK `committed` về
gateway (topic `gateways/<gw>/acks/#`) — vòng ACK kín này là trái tim của
thuật toán. Laptop chỉ là nơi sửa code/viết paper; **database không bao giờ
chạy trên laptop** (xem Luật số 4).

**Đọc theo thứ tự này** (đừng đọc `EVIDENCE.md` tuần tự từ đầu — nó là
nhật ký preregistration 559 dòng):

1. [`../README.md`](../README.md) — bản đồ source + lệnh build/test + đường
   chạy thử trên laptop (backendstub SQLite, không cần hardware). Clone kèm
   submodule: `git clone --recurse-submodules <url-repo>`.
2. Mục *Claim hiện tại* trong file này — bài claim gì, bằng chứng một dòng.
3. [`../paper/ALGORITHM-SPEC.md`](../paper/ALGORITHM-SPEC.md) — mô hình,
   estimator, pseudocode, danh sách baseline.
4. [`../paper/CLOUD-3-CPU.tex`](../paper/CLOUD-3-CPU.tex) trọn vẹn — bản
   hiện tại là đối tượng mình cùng hoàn thiện.
5. Khi cần tra một con số: [`../paper/REPRO-MANIFEST.md`](../paper/REPRO-MANIFEST.md)
   (số → file dữ liệu thô), rồi mới mở [`PATH-B/EVIDENCE.md`](PATH-B/EVIDENCE.md)
   đúng mục § tương ứng.
6. [`CANONICAL-TESTS.md`](CANONICAL-TESTS.md) — test nào được/không được
   chạy lại trước khi ai đó đề xuất chạy một cell mới.

**Thuật ngữ hay gặp.** *Terminal ACK*: utility chỉ tính khi backend xác nhận
committed. *Coalesce/ACK-bound*: batch gộp nhiều mẫu, phía gửi bị chặn bởi
ACK chứ không phải CPU. *hwlike*: preset mô phỏng giống pipeline thật
(E nội sinh, cost cố định, feedback trễ) — trong preset này mọi arm hoà.
*Frozen `4fcf644`*: snapshot bằng chứng không sửa số, không chạy lại dưới
tên cũ. *Preregistration*: đăng ký thiết kế test trước khi chạy (nằm trong
EVIDENCE) — không sửa hậu nghiệm. Mã cell: B6 (blind test hậu duệ Gate),
Q1 (đối đầu baseline trong mô phỏng), H1/E4 (hardware trên board thật),
R1–R4 (cell hardware đăng ký trước, đều FAIL theo dự đoán — vẫn giữ nguyên).

**Việc tuần tới** (cùng hoàn thiện paper): trau chuốt tiếp tex, đối chiếu
số mỗi khi sửa câu, và chốt submission pack (Zenodo DOI, funding/COI/ORCID,
thứ tự tác giả, quyết định venue IoT-J vs Access với advisor — xem *Còn mở*
bên dưới). Khi sửa `paper/CLOUD-3-CPU.tex`, giữ nguyên **5 điểm neo**
(không sửa số đóng băng `4fcf644` và R1–R4/B6/H1/Q1; không claim thắng
EEVDF/WF²Q/fair trên hardware; giữ nguyên bác bỏ selector `ρ > 3`; giữ
spool caveat/kết quả âm; giữ Limitations/Threats) và quy tắc văn phong
(giữ nguyên số liệu đã xác minh, American English, đủ 43/43 bib, 16 trang; kiểm tra lại bằng `cd paper && ./reproduce.sh`).
Mật khẩu/thông tin truy cập máy thật hỏi Khánh qua kênh riêng, **không ghi vào git/docs**.

| Cần | Đọc |
|---|---|
| Test nào giữ/chạy lại/không chạy lại | [`CANONICAL-TESTS.md`](CANONICAL-TESTS.md) |
| Bằng chứng Path B (prereg + kết quả đã gộp) | [`PATH-B/EVIDENCE.md`](PATH-B/EVIDENCE.md) |
| Chạy đường truyền laptop → gateway → backend | [`../README.md`](../README.md) mục "Đường truyền chuẩn trên laptop" |
| Manuscript + map bằng chứng đóng băng | [`../paper/CLOUD-3-CPU.tex`](../paper/CLOUD-3-CPU.tex), [`../paper/REPRO-MANIFEST.md`](../paper/REPRO-MANIFEST.md) |

## Claim hiện tại của paper

Một scheduler (realised-yield weights + weighted max-min) và operating
envelope đã đo. Selector `ρ > 3` là **variant bị bác bỏ** (−22% spool,
−15% ACK pilot). Điều kiện envelope là thực nghiệm — acknowledgement in
the loop — và đã qua blind test đăng ký trước (B6: sign 3/4, rank 4/4;
spool cells hoà). Hai chân fluid balance/headroom chỉ còn là diagnostic
hồi cứu (Gate 1 audit). Manuscript: `paper/CLOUD-3-CPU.tex` (16 pp., 6 figs, 12 tables, 43 refs).

Bằng chứng một dòng mỗi câu hỏi:

- **Có cải thiện không?** Holdout (sim) +1,71 điểm, tiêu chí strict
  per-case fail; hardware scarce-CPU +10,27 điểm (54,18% → 64,45%);
  Batsim chỉ directional. Ba số, ba điều kiện — không bao giờ cộng nhau.
- **Khi nào trả công / hoà / thua?** Trả công khi ACK in the loop; hoà khi
  ACK bind trước hoặc spool cells không tách được arm; thua ở góc spool
  ACK-off (density +55,8% so với spool yield arm trước sửa — xem caveat)
  và sustained overload.
  **Deployment HomeServer chốt 2026-12-11:** chỉ còn một backend —
  `paper-stack/bin/cloud3-paper` build từ `backend/src/cmd/cloud3`
  (user service `cloud3-paper`, :18081) ghi vào `iot_paper`. Service cũ
  `cloud3-server` (:8080/:18181) đã tắt/disabled và thư mục deployment
  cũ đã xoá. Telemetry `iot_paper` nén TimescaleDB 33GB → 2,1GB (dữ liệu
  giữ nguyên). E2E laptop → Jetson (`yield`) → HomeServer đạt 359/359
  message vào DB. Compression policy của `telemetry` siết còn nén sau
  6 giờ, chạy mỗi giờ, chunk 6 giờ (trước là 7 ngày) để các đợt test
  nặng không phình DB nữa; Postgres native cũ (DB rỗng) đã dừng.
  **Spool caveat (2026-12-10):** các vòng spool trước sửa không bao giờ
  tăng `earned`, nên spool `yield` arms thực chất chạy prior-density
  weights (B2/E6/B6 spool cells). Lỗi đã sửa trong source; spool yield
  claims cần fixed-binary rerun. Kết quả ACK-mode không bị ảnh hưởng.

Đã xong: thiết bị lớp hai với gzip thật (E4); selector đo trên ngưỡng và
bị bác bỏ (B1/B2/B2-ACK); Gate 1 audit; B6 blind PASS; deadline
floors/starvation wired (A/B inconclusive, n=6); Q1-baseline confrontation
(thắng fair/WF²Q/DPP/Whittle/MaxWeight 12/12 coalesce cells; EEVDF không
tách được, 6W/18T/0L); backend cắt còn `cmd/cloud3` và deploy HomeServer
(`iot_paper`, ACK loop kín đầu-cuối, batch lớn persist được).

Còn mở (theo thứ tự):

1. **EEVDF separation** — đã thử trên heterogeneous (hoà tuyệt đối 12/12),
   H1 scarce fail (yield −1,4% vs EEVDF), E-dominant fail (−6,6%, mọi CI
   chứa 0). Ba variant (in-flight, marginal, lag) đều không tách được.
2. **Floors benefit cell** — starvation cell đã chạy: dự đoán không được
   hỗ trợ (max zero-`f_E` run 4–5 epochs cả hai arm). Không claim lợi ích.
3. **Hardware semantics** — cả 3 board chạy firmware hiện tại (S3
   latest-stream); còn thiếu factorial allocator × coalescing cell.
4. **Submission pack** — Zenodo DOI, funding/COI/ORCID/thứ tự tác giả;
   quyết định IoT-J vs Access với advisor.

## Bằng chứng (giữ nguyên số)

- Đóng băng `4fcf644`: `validation/hil/CALIBRATION.md`,
  `validation/batsim/RESULT.md`, `validation/**/data/*.jsonl`.
  `CLOUD-3-GATEWAY/measurements/` đã thu gọn còn input vẽ hình cho
  `paper/make_figures.py`, trace corpus cho `eval -trace-dir` và
  `GATE-ARTIFACT-GAPS.md`; archive Phase-A đầy đủ còn trong Git history
  tại `4fcf644` (không chạy lại, không sửa số).
- Path B: [`PATH-B/EVIDENCE.md`](PATH-B/EVIDENCE.md) — bản gộp duy nhất
  của toàn bộ preregistration/amendment/result (B6, H1, E-dominant,
  spool/floors, Q1, B2/B2-ACK, paper-stack/E9, rejected variants,
  laptop-path). Kết quả âm giữ nguyên.
- Phụ lục trong [`CANONICAL-TESTS.md`](CANONICAL-TESTS.md): E8 blind
  feasibility (fail, superseded bởi B6), E9 topology trên backend cũ
  (superseded bởi paper-stack sweep), R1 mechanism grid.

## Kiểm chứng trích dẫn (26/11/2026)

Đã đối chiếu Crossref trực tiếp (26/11/2026 cho các mục chính;
10/12/2026 cho phần còn lại) — khớp tiêu đề/tác giả/năm/trang/venue/DOI:
`luo2021`, `xu2024bouncer`, `wang2024batchit`, `zdebroy2023` (sửa pages
1--37 theo Crossref), `park2024`, `zhou2018` (bổ sung pages 149--161),
`welsh2001`, `nagle1984` (sửa pages 61--65 của bản tái bản CCR 1995),
`yates2021`, `neely2010` (ISBN qua OpenLibrary, DOI nhà xuất bản),
`xing2025` (trang USENIX NSDI'25, khớp bibtex chính thức),
`mqtt5` (trang chuẩn OASIS, 07/03/2019). Hai mục thêm ở vòng review này
(`bennett1996wf2q` DOI 10.1109/INFCOM.1996.497885;
`kernelEEVDF` docs.kernel.org) cũng đã xác minh trực tiếp. Lưu ý: danh
sách §15.3 của bản thảo cũ vẫn không được trích khi chưa xác minh riêng
từng mục.

## Đã gỡ khỏi worktree (vẫn khôi phục được từ Git)

`phase-b/`, `archive/`, `bench/cfcm`, code/dữ liệu probe đã bác bỏ
(MPC/LSBS/chain/ack-clock/bulk, weight variants, selector),
`docs/PATH-B-STATUS.md`, và các file gốc của mục "Phụ lục" ở trên.

## Luật

1. Số liệu lấy từ mục "Bằng chứng", không lấy từ README/SLIDE.
2. Preregistration không sửa hậu nghiệm (bản gốc trong Git history).
3. Không chạy lại B6/E8/frozen `4fcf644` dưới cùng tên.
4. **Database chỉ ở HomeServer, cấm Docker DB trên laptop** (user xoá DB
   local 2026-12-11 vì nặng): mọi DB chạy trên HomeServer
   (`ssh namkhanh@100.72.161.110`, Postgres `iot_paper` `:5433`, backend
   `:18081`), truy cập bằng SSH/tunnel — không bao giờ
   `docker run`/`compose up` postgres trên laptop. Các cell R2–R4
   all-local là bản ghi lịch sử đóng băng; mọi run tương lai dùng
   HomeServer.
