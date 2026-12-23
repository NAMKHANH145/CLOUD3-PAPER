# Advisor Response Matrix — Prof. Vinh Tran-Quang (Dec 24, 2026)

- **Branch:** `jsa-major-revision` (keeping `main @ 1459c3e` completely untouched)
- **Target journal:** Elsevier *Journal of Systems Architecture* (Q1) (secondary: *Internet of Things*, Elsevier Q1)
- **Template status:** Retained `IEEEtran` in `paper/CLOUD-3-CPU.tex` for clean `git diff main..jsa-major-revision` audit; `elsarticle` skeleton ready in `paper_jsa/`.

## 1. Four Mandatory Fixes

| # | Advisor Finding | Action Taken | Location | Status |
| :--- | :--- | :--- | :--- | :--- |
| M1 | AIMD (B8) claim contradicted tables & Batsim results | Removed "outperforms all eight baselines"; explicitly reported B8/B8-rate leading `-0.2%` to `-4.0%` under sustained high-load loss (`q<=0.70`), while EFF avoids false-throttling (`+6.0%..+27.3%`) and beats B8's static base weights B6 at `q=1.00` (`+10.9%..+36.8%`). | Abstract, Sec. V-C (Table VI), Sec. V-E (Fig. heatmap), Sec. VI | `DONE_IN_TEX` + `DONE_IN_SIM` |
| M2 | "Non-shedding telemetry" contradicted 15 s TTL | Scoped strictly to *ingest-non-shedding (zero durable telemetry loss)*: SQLite WAL rows persist until committed terminal ACK (`DELETE` only on ACK); 15 s TTL only stops in-memory RAM retries. | Abstract, Sec. I, Table I, Sec. III-B, Alg. 4, Sec. VI | `DONE_IN_TEX` |
| M3 | 11 ESP32 traces came from 1 board (`esp32s3-01`), not 3 | Corrected Sec. V-A and Table III: 11 archived traces collected in Hanoi from `esp32s3-01`; `HIL-6` runs end-to-end across all 3 live boards (`esp32s3-01`, `esp32d-01`, `esp32cam-01`). | Sec. V-A, Table III, `HIL-6` | `DONE_IN_TEX` + `HIL-6 RUNNING` |
| M4 | `[54] nist80057` wrong scope for RSA-PSS | Replaced with `rfc8017` (PKCS #1 v2.2) and `fips186_5` (NIST FIPS 186-5); verified 46/46 DOIs HTTP 200. | `paper/ccloud3.bib`, Sec. V-D | `DONE_IN_TEX` |

## 2. Six Major Technical Issues

| # | Advisor Finding | Action Taken | Location | Status |
| :--- | :--- | :--- | :--- | :--- |
| J1 | Title "Predictive" vs. "Measured"; Abstract too dense & missing negative/2-core limit | Changed title to *Measured Operating Envelope*; trimmed Abstract to key metrics + B8 trade-off + `C_cpu=2` boundary; removed "zero late queries" boast and "starvation-free" claim (changed to "query-floor-protected"). | Title, Abstract, Sec. VI | `DONE_IN_TEX` |
| J2 | Missing foundational refs & "no prior study" too strong | Added Steere et al. (OSDI 1999), Huang et al. (OSDI 2022 metastable failures), Kelly 1998 / Jalali 2000 (Proportional Fair); softened to *"to our knowledge"*. | Sec. II-B, II-D, `paper/ccloud3.bib` | `DONE_IN_TEX` |
| J3 | Eq. (6) D1 bug, EWMA startup bias, Prop. 1(a)-(c) gaps | Fixed D1 in Go/Python/Eq. (6)/Alg. 1; added Adam-style bias correction; proved tight `2/(1+sqrt(K))` bound in Prop. 1(a), separated necessary/sufficient in 1(b), replaced circular 1(c) with explicit density-cap inequality. | Sec. III-D, III-E, Alg. 1, 3, `SIM-2`, `SIM-6` | `DONE_IN_TEX` + `DONE_IN_SIM` |
| J4 | Alg. 4 missing NACK/timeout `inflight` decrement; 60 vectors | Added NACK/timeout branch decrementing `inflight_j` & handling 15 s TTL (retaining WAL row); updated parity to 84 vectors (`1 ULP`). | Sec. IV-A, IV-C, Alg. 4 | `DONE_IN_TEX` |
| J5 | Missing baselines B9 (ExpBackoff), B10 (B2-qhat), B8-rate; Batsim > `X̃*`; missing weight sensitivity & heatmap | Implemented B8-rate (`any1_c1_i2`), B9, B10 (fixed cumulative->delta bug so B10 tracks EFF within `0.08%`); explained inter-phase backlog carry-over (`0.8118 > 0.8020`); ran `SIM-1..SIM-6`; added 30-cell 2D heatmap with overall MAE `1.12 pp`, non-zero `1.75 pp`, vs. B1 `27.65 pp`. | Sec. V-A (Table IV), V-C (Table VI), V-E (`f_envelope_heatmap.pdf`) | `DONE_IN_TEX` + `DONE_IN_SIM` |
| J6 | Hardware gaps: 120 s phase alignment, `C_cpu=2` (`n=4` underpowered), crypto cost sweep, dead-sink, `tc netem`, live 3 ESP32s | Pre-registered locked protocol `protocols/jsa_hil_protocol.md` (`ead0cb7`) with 60 s warmup + 240 s post-warmup, `n=6` for HIL-4/2/5, `n=12` TOST (`±1.0%`) for HIL-7, HomeServer `tc prio+u32+netem` (since Jetson 4.9 lacks `sch_netem`). `HIL-6` currently running live! | Sec. V-D (`[PENDING_HIL-1..7]`), `protocols/jsa_hil_protocol.md` | `PENDING_HIL-1..7` (`HIL-6` running) |

## 3. Presentation & Structure Fixes

| # | Item | Action Taken | Status |
| :--- | :--- | :--- | :--- |
| P1 | LAN `:1886` vs. WAN TLS `:8883` separation + exact versions | Documented clearly in Sec. V-A and Table III (Jetson L4T R32.7.6, Mosquitto 1.4.15 & 2.1.4, PostgreSQL 16.16 / TimescaleDB 2.32.1, ESP-IDF 6.1.1). | `DONE_IN_TEX` |
| P2 | Warm-up "three epochs" vs. real 60 s | Fixed to `60 s (120-epoch) warm-up`. | `DONE_IN_TEX` |
| P3 | Fig. 5 overstated ("react sharply") | Rewritten honestly to distinguish idle stall (frozen `r_E`, mild dip ~0.20->0.14) from active-retry degradation. | `DONE_IN_TEX` |
| P4 | "fault injector" vs. "backend rejection" | Renamed to `backend rejection (Bernoulli NACK)` distinct from `tc netem` (`HIL-5`). | `DONE_IN_TEX` |
| P5 | Dense Section V / Tables VIII-X | Moved Tables VIII, IX, X to Appendix A (`\appendices`); explained Table VIII zero-width CI (`±0.0`). | `DONE_IN_TEX` |
| P6 | Define "node" at 1.2k–3.2k & history-only `+0.0000` | Added explicit definitions in Sec. V-B. | `DONE_IN_TEX` |
| P7 | Standalone dashes `" - "` | Replaced key prose dashes with `---`. | `DONE_IN_TEX` |
| P8 | Consistent statistical tests | Unified around Holm-corrected paired sign-flip + 10k bootstrap 95% CI, Wilcoxon for legacy single-sink, TOST `±1.0%` for HIL-7. | `DONE_IN_TEX` |
| P9 | Full `.bib` DOI/URL audit | Synced `paper_jsa/refs_jsa.bib` -> `paper/ccloud3.bib` (59 entries, 49 DOIs, 0 missing both DOI & URL). | `DONE_IN_TEX` |
| P10 | Separate Fig. 1 two-sink diagram & Fig. 2(a) panel title polish | Text/captions synced; visual redraw of `f1-architecture.pdf` queued for final `elsarticle` polish. | `QUEUED_FOR_JSA_FIG` |
| P11 | Replace `[PENDING_HIL-1..7]` placeholders with Phase 3 data | Will fill sequentially starting with `HIL-6` (~1.5 h) then Batch 1 & Batch 2. | `PENDING_HIL-1..7` |
