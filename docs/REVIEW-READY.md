# Review-ready checklist

Checked on this tree by running the build and the analysis scripts, not by reading prose.

## Fresh-clone check

    git clone <repo> /tmp/c3clone && cd /tmp/c3clone/paper && ./reproduce.sh

Result: 17 pages, 0 undefined references, 0 overfull boxes. In the same clone,
`cd CLOUD-3-GATEWAY/src && go build ./... && go test ./...` passes (all packages ok), and
`python3 validation/hil/m7_stats.py` and `python3 validation/hil/e8_analyze.py` run against the
committed records without any local path.

## The manuscript

| check | result |
|---|---|
| build | `paper/reproduce.sh` → 17 pages, 0 errors |
| references | 40 cited of 40 in `ccloud3.bib`; 0 undefined |
| layout | 0 overfull boxes |
| figures | 10 included, all present in `paper/figures/` |
| tables | 20 (19 numbered + the new CPU-bound table) |
| placeholders | no TODO/XXX/FIXME |
| framing | one framing only: characterisation first, the scheduler as an instance of a feasible rule (Introduction questions, contribution sentence, Conclusion); see `docs/DIRECTION-DELTA.md` |
| headline numbers | each appears in the body and traces to a data file: 20.20 (grid), 1.71 (holdout), 27 % (T), 7.7 % (H), 56 %/59 % (Table `tab:cpu_bound`), 0.1027 (hardware) |
| synthetic labels | the abstract labels the 27 % headline as a synthetic stress transform; E4 is described as stand-in acknowledgement + ranking transfer |
| uncertainty | bootstrap CI in `validation/hil/m7_stats.py` for E4/E6; rep-1 sensitivity reported |

## Numbers re-derived from the frozen records

`validation/hil/data/e6-spool-cpubound.jsonl` (ten runs per arm; eight for backlog and coalescing)
reproduces Table `tab:cpu_bound` exactly: greedy 1 952 (+55.8 %, t 3.4), backlog 1 792 (+42.9 %, t 3.5, from
`e6b-mechanisms.jsonl`), max-weight 1 662 (+32.6 %), equal 1 253, yield 1 235 (−1.5 %), selector
1 185 (−5.4 %), EDF 1 031 (−17.7 %), fixed priority 511 (−59.2 %), coalescing 232 (−81.5 %).

## Artifact

| item | state |
|---|---|
| Overleaf bundle | `paper/remote-upload/overleaf.zip` — tex, bbl, bib, 15 figure PDFs |
| repro manifest | every table/round mapped to a data file and producer, including E6/E7/E8/E9, the mechanism grid and the scaling run |
| data present | `validation/hil/data/` holds the JSONL for E4/E5/E6/E6b/E7/E8/E9 and the scaling run |
| scripts executable | `e6_spool_cpu_bound.sh`, `e6b_mechanisms.sh`, `e7_jetson_cpu_bound.sh`, `e8_blind_feasibility.sh`, `e8_analyze.py`, `m7_stats.py` |
| README | status section lists E4/E5/E6/E7/E8/E9, the grid and the scaling run |

## Known gaps that a reviewer will still find, stated here first

1. The selector is not validated: real $\rho$ is 0.62–1.20, the registered classifier matched
   3/11, 2/32, 7/16, and the blind session failed (`docs/E8-RESULT.md`).
2. The CPU-bound comparison is on the x86 class; the board-level run is a negative control.
3. The end-to-end deployment (`docs/E9-TOPOLOGY.md`) persists 100 % to 64 batch/s and saturates
   at 64–128; the backend rejects batches over 1000 samples and exposes no acknowledgements to the
   device.
4. HLC-style external baselines are absent: the published ratios cannot be reproduced without the
   authors' contract (C, G) and simulator, and no approximation is presented as a comparison.
5. Funding, conflict-of-interest and ORCID statements are placeholders pending the authors; the
   Zenodo DOI is not yet minted (`paper/ZENODO.md`).
