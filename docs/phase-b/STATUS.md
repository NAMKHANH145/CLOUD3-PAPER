# Phase B status

Connectivity checked read-only: see `CONNECTIVITY-AND-ROLES.md`. homeserver SSH active but `/readyz` `503 telemetry ingress transport is not connected`; Jetson SSH active but `gatewayingest`/broker inactive; no message sent; roles unchanged.

**Phase B NOT MET.** Registration artifacts created under `phase-b/`. No new evidence, no result, no `Q1 accepted`, no Phase A modification. `measurements/` untouched. 

| ID | PREREG | RESULT | Status | Blocker |
|---|---|---|---|---|
| B1 | `b1-online-detector/PREREG.md` + AMENDMENT 1–5 | `b1-online-detector/RESULT.md` + `epoch-probe/` + `runs*/` | NOT MET; probe gốc bất khả thi (0/59, `δ>P_opt`); B1-R2 `p=2` 7/11, B1-R3 `p=4` 6/11, cả hai enable đúng 3 trace thua ⇒ FAIL tiêu chí; Gate15 FAIL kept | R4 coalesced thăm dò 4/11 bị loại; HIL chặn: không broker/cert, `gwingest` không có probe hook; không sửa ngưỡng sau khi thấy số |
| B2 | `b2-versioned-latest-firmware/PREREG.md` | `b2-versioned-latest-firmware/RESULT.md` | BLOCKED / NOT MET; history kept; no semantic-on-HIL | no ESP32 now; homeserver backend + Jetson Nano gateway active reported; insufficient for Node; need ESP32 + firmware repo + backend contract |
| B3 | `b3-multi-board/PREREG.md` | `b3-multi-board/RESULT.md` | BLOCKED / NOT MET; 3 board kept; no field eval | no additional physical boards now; can simulate; later hardware verify; need boards + power + broker/backend + registration values |
| B4 | `b4-independent-workload/PREREG.md` | `b4-independent-workload/RESULT.md` + `SIM-JITTER-RESULT.md` | PARTIAL SIM / NOT MET; synthetic jitter n=4 +0,184222 vs fair_queue; Gate10 FAIL + rm=8/n kept; no clean rm | need external independent workload + clean rm=8/n registration; no retroactive Gate11 |
| B5 | `b5-ceiling-and-window/PREREG.md` | `b5-ceiling-and-window/RESULT.md` + `SIM-RESULT-schedsim-oracle.md` + `SIM-CEILINGS-RESULT.md` | PARTIAL SIM / NOT MET; quota 413 vs oracle 414 non-causal; ceilings no tighter advantage; Gate14 3,24 + 5/16 kept; H=40 unchanged | need registered stricter-ceiling/window/value-contract + hardware verify; no precise claim |

Done here: separate `phase-b/`, pre-registration B1-B5, explicit results/negatives, B2/B3 blocked note. Next concrete step after this turn: B1/B4/B5 only on separate artifacts; B2/B3 need user hardware/firmware.

Claim level (03/12): đường bao chỉ là mô tả + guard S1 (+0,00192, p=0,041); P1/P2/P3
FAIL và được giữ làm negative result. 3 board là data path, không phải policy evidence.
