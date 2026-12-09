# Review-ready checklist (final)

Everything below was produced by running the build and the analysis scripts on a **fresh clone**,
not by reading prose.

## Manuscript

| check | result |
|---|---|
| title / focus | *An Operating Envelope for Backlog-Aware CPU Scheduling on Resource-Constrained IoT Gateways*; one claim: the rule pays inside the envelope and not outside it |
| build | `paper/reproduce.sh` → **18 pages**, 0 errors |
| references | 40 cited of 40 in `ccloud3.bib`; 0 undefined |
| layout | 0 overfull boxes |
| figures / tables | 10 included, all present; **21 tables** (incl. `tab:cpu_bound` and `tab:envelope`) |
| placeholders | no TODO/XXX/FIXME |
| envelope table | both sides measured: `+20 to +22 %` (real gzip, t 2.4–3.1), `+27 %` (synthetic), `+0.1027` (board) inside; `7.7 %` spread, `23.3 %` Q-late, `−5.4 %` / density `+55.8 %` outside |
| synthetic labels | the 27 % headline is labelled a synthetic stress transform in the same sentence |
| uncertainty | bootstrap CIs (E4/E6) in `validation/hil/m7_stats.py`; rep-1 sensitivity reported |

## Numbers re-derived from the frozen records

| claim in the paper | data | value |
|---|---|---|
| rule +20 to +22 % vs equal, real gzip | `e4-real-egress.jsonl` | yield +21.7, adaptive +20.2 |
| greedy +56 %, priority-drop −59 % | `e6-spool-cpubound.jsonl` | +55.8, −59.2 |
| coalescing −81.5 % | `e6b-mechanisms.jsonl` | −81.5 |
| 26 JSONL records, 0 malformed lines | `validation/hil/data/` | all parse |

## Source

| check | result |
|---|---|
| `go build ./...` / `go test ./...` (fresh clone) | build ok; 7 packages `ok`, 0 failures |
| shell scripts | `bash -n` clean; every HIL script has a binary preflight pointing at `build_x86.sh` |
| python | `py_compile` clean; `m7_stats.py` and `e8_analyze.py` run on the committed records |
| HIL setup | `validation/hil/SETUP.md` (TLS, broker, ack service, disk) + `build_x86.sh` |
| secrets | none in tracked files |
| docs links | broken references fixed; `validation/README.md` lists every round |

## Stated gaps (in the paper and here)

1. Upper branch of the switch unvalidated: measured $\rho$ 0.6–1.2; both crossings failed.
2. Envelope is descriptive: the registered classifier and the blind session both failed.
3. CPU-bound comparison is on the second (x86) device class; the board run is a negative control.
4. End-to-end deployment persists 100 % to 64 batch/s, saturates at 64–128; backend rejects
   batches over 1000 samples and exposes no acknowledgements to the device.
5. No external approximation-ratio baseline is quoted or approximated; the comparison set is the
   measured mechanism grid.
6. Funding, COI, ORCID and the Zenodo DOI are the authors' to supply (`paper/ZENODO.md`).
