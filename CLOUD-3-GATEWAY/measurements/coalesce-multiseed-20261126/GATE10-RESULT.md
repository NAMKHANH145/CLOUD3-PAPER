# Gate 10 — kết quả (sau GATE10-PREREG, 26/11/2026)

Policy khoá: `quota_yield_coalesce` (`YieldWeights + CoalesceLatest + NoLease + NoFloors`).
Artifact: `gate10-n{1200,1600,2400,3200}-e{1,0.5,2}.csv`,
`gate10-repl-n1000-r{0.006,0.008,0.01}-e1.csv`,
`gate10-supp-n{2400,3200}-rm1-e1.csv`.

## 1. Holdout chính — `em=1`, 16 instance

| n | workload | `fair_queue` | `fair_coalesce` | `yield` | Δ vs fc |
|---:|---|---:|---:|---:|---:|
| 1200 | near_budget | 0,3945 | 0,4806 | 0,5115 | **+0,0309** |
| 1200 | burst | 0,3938 | 0,4188 | 0,5106 | **+0,0918** |
| 1200 | outage | 0,3874 | 0,4533 | 0,5074 | **+0,0541** |
| 1200 | sustained | 0,3762 | 0,4213 | 0,4459 | **+0,0246** |
| 1600 | near_budget | 0,3667 | 0,4167 | 0,4167 | 0,0000 |
| 1600 | burst | 0,3850 | 0,4100 | 0,4654 | **+0,0555** |
| 1600 | outage | 0,3801 | 0,4460 | 0,4558 | **+0,0098** |
| 1600 | sustained | 0,3742 | 0,4018 | 0,4164 | **+0,0146** |
| 2400 | near_budget | 0,3667 | 0,4167 | 0,4167 | 0,0000 |
| 2400 | burst | 0,3667 | 0,4912 | 0,4912 | 0,0000 |
| 2400 | outage | 0,3583 | 0,4912 | 0,4912 | 0,0000 |
| 2400 | sustained | 0,3716 | 0,3901 | 0,4019 | **+0,0118** |
| 3200 | near_budget | 0,3667 | 0,4167 | 0,4167 | 0,0000 |
| 3200 | burst | 0,3667 | 0,4912 | 0,4912 | 0,0000 |
| 3200 | outage | 0,3583 | 0,4912 | 0,4912 | 0,0000 |
| 3200 | sustained | 0,3718 | 0,4529 | 0,4336 | **−0,0193** |

- Paired `yield − fair_coalesce`: n=16, mean **+0,0171**, CI 95% **[+0,0020, +0,0322]**.
- Paired `yield − fair_queue`: n=16, mean **+0,0862**, CI 95% **[+0,0666, +0,1058]**, thắng 16/16.
- Strict so với `fair_coalesce`: **8/16 thắng, 7/16 hoà, 1/16 thua**. 15/16 không thua.
- `node_dropped` trung bình thấp hơn `fair_queue` ở cả 4 mốc; `violations=0`; `COALESCED>0`.

### Tiêu chí đã đăng ký

| # | Tiêu chí | Kết quả |
|---|---|---|
| 1 | thắng `fair_queue` 16/16 | **PASS** |
| 2 | mean Δ vs fc > 0, CI dưới > 0 | **PASS** |
| 3 | thắng fc ≥ 14/16 (strict) | **FAIL** — 8 thắng, 7 hoà, 1 thua |
| 4 | drops ≤ fq, violations=0, coalesced>0 | **PASS** |

**Không claim "dominance strict trên mọi instance".** Claim đúng là: *trung bình* vượt
`fair_coalesce` có ý nghĩa thống kê, 15/16 không thua, một ca sustained-overload tại
3200 node thua 1,93 pp.

## 2. Lỗi thiết kế của prereg: `rm=8/n` làm T biến mất ở n≥2400

`RatePerNode = int(base · 8/n)`. Với base 150–600, tại n=2400/3200 giá trị này làm tròn
thành **0** cho cả 4 workload → lớp T không có tải, 12 instance n=2400/3200 chỉ còn E/Q.
Các "hoà 0,0000" ở đó **không phải bằng chứng** cho sự tương đương; chúng là instance
thoái hoá. Ghi nhận đây là lỗi của prereg, không sửa sau khi chạy.

### Holdout tươi không thoái hoá (n=1200,1600 — 8 instance)

- `yield ≥ fair_coalesce` **8/8**, strict **7/8**, mean **+0,0351**, CI 95% **[+0,0098, +0,0604]**.

### Bổ sung hậu kiểm (nhãn rõ, không phải holdout): n=2400/3200, `rate-mult=1`

Giữ tốc độ mỗi node như đăng ký (tổng tải tăng theo n). Kết quả **không** ủng hộ dominance:

| n | mean Δ vs fc | chi tiết |
|---:|---:|---|
| 2400 | **+0,0052** | −0,0109 / +0,0196 / +0,0013 / +0,0110 |
| 3200 | **−0,0068** | −0,0108 / −0,0184 / −0,0092 / +0,0111 |

Ở tổng tải rất cao, `yield` xấp xỉ hoặc thua nhẹ `fair_coalesce`. Đây là ranh giới thật.

## 3. Robustness `em ∈ {0.5, 2}` (32 instance)

| em | mean Δ vs fc | CI 95% | thắng fc |
|---:|---:|---|---:|
| 0,5 | **−0,0231** | [−0,0473, +0,0012] | 2/16 |
| 2,0 | **+0,0349** | [+0,0124, +0,0575] | 9/16 |

- `em=0.5`: **thua** — egress nằm sát ngưỡng khả thi (deadline DE); semantic-only giữ
  E đúng mức tới hạn, còn `yield` cắt E hơi quá và E rơi khỏi "vách" (s_E sụp). Ghi vào
  limitations; **không** tune để đảo.
- `em=2`: thắng trung bình, 9/16 strict, còn lại hoà.

## 4. Replication tại 1000 node (Gate 6, nhãn replication)

`nodes=1000`, `rm ∈ {0.006,0.008,0.01}`, `em=1` → 12 instance.

| rm | near | burst | outage | sustained |
|---:|---:|---:|---:|---:|
| 0,006 | 0,0000 | **+0,1152** | **+0,0816** | **+0,0445** |
| 0,008 | **+0,0528** | **+0,0259** | **+0,0816** | **+0,0109** |
| 0,010 | **+0,0528** | **+0,0259** | **+0,0721** | **−0,0245** |

- Mean **+0,0449**, CI 95% **[+0,0198, +0,0701]**, thắng 10/12, 1 hoà, 1 thua.
- **Ranh giới Gate 6 bị phá ở mức trung bình**: tại 1000 node, backlog-aware
  (`yield`) vượt semantic-only trung bình 4,49 pp, riêng burst +2,59 pp (rm=0,008)
  đến +11,52 pp (rm=0,006). Không còn là "−2,61 pp" hay "thua semantic-only".
- Ca thua duy nhất: sustained `rm=0,01` (−2,45 pp), nơi T bất khả thi và semantic-only
  là tối ưu; ghi vào limitations.

## 5. Kết luận được phép viết

- Backlog-aware (`quota_yield_coalesce`) **vượt semantic-only ở mức trung bình** tại
  1000 node (+4,49 pp, CI [+1,98, +7,01]) và tại 1200–1600 node (+3,51 pp,
  CI [+0,98, +6,04], 8/8 không thua); vượt `fair_queue` 16/16 ở Gate 10.
- **Không** claim dominance strict trên từng instance: 1 ca sustained 3200 node thua,
  và ở `em=0,5` semantic-only vẫn thắng.
- Ở tổng tải rất cao (`rm=1`, n=2400/3200) hai policy xấp xỉ nhau; không claim thắng.
- Không sửa cơ chế/seed/mốc node sau khi đã chạy; mọi kết quả âm ở trên được giữ.
