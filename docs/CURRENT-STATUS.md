# Current status — single page (supersedes PLAN.md and REVIEW-BACKLOG.md)

Last updated after Gate 3 (B6), the paper-stack deployment, and the
laptop-path re-measurement (`PATH-B/LAPTOP-PATH-RESULT.md`). Historical
plans/reviews were removed from the worktree in the best-only cleanup and
remain in Git history. Evidence records are not archived away: see
`00-INDEX.md` and `CANONICAL-TESTS.md`.

## What the paper claims now

One scheduler (realised-yield weights + weighted max-min) and its measured
operating envelope. The `ρ > 3` switch is a **rejected variant** (−22% spool,
−15% ACK pilot). The envelope condition is empirical — acknowledgement in
the loop — and passed its pre-registered blind test (B6: sign 3/4, rank
4/4; spool cells tied). Fluid balance/headroom legs remain a retrospective
diagnostic only (Gate 1 audit). Manuscript: `paper/CLOUD-3-CPU.tex`, 19 pp.

## Evidence in one line per question

- **Does it improve?** Holdout (sim) +1.71 points, strict per-case criterion
  failed; hardware scarce-CPU +10.27 points (54.18% → 64.45%); Batsim
  directional only. Three numbers, three conditions — never summed.
- **When does it pay / tie / lose?** Pays with ACK in the loop; ties when
  ACK binds first or spool cells do not separate arms; loses in the
  ACK-off spool corner (density +55.8% vs the pre-fix spool yield arm —
  see caveat below) and sustained overload.
  **Spool caveat (2026-12-10):** pre-fix spool-mode rounds never incremented
  `earned`, so spool `yield` arms ran prior-density weights (B2/E6/B6 spool
  cells). The bug is fixed in source; spool yield claims require the
  fixed-binary rerun. ACK-mode results are unaffected.

## Done since the round-2 review

Second device class with real gzip (E4); selector measured above threshold
and rejected (B1/B2/B2-ACK); Gate 1 envelope audit; B6 blind PASS;
deadline floors/starvation wired in the gateway (A/B inconclusive, n=6);
Q1-baseline confrontation on gate workloads (beats fair/WF²Q/DPP/Whittle/
MaxWeight 12/12 coalesce cells; EEVDF not separated, 6W/18T/0L);
backend trimmed to the `cmd/cloud3` data path and deployed on HomeServer
(`iot_paper` DB, ACK loop closed end-to-end, large batches persist).

## Still open (in priority order)

1. **E9-style topology sweep on the paper stack** — done: at 40/120/240
   batch/s/sensor every egressed batch persisted (DB delta = gateway egress
   exactly); saturation is gateway CPU/window-side, not backend rejects.
   See `PATH-B/PAPER-STACK-RESULT.md`.
2. **EEVDF separation** — attempted on heterogeneous workloads
   (Amendment 3): exact tie in 12/12 cells. Hardware H1 scarce cell also
   fails (yield −1.4% vs EEVDF best baseline), and the registered
   E-dominant hardware cell fails too (yield −6.6% vs EEVDF, all CIs
   include 0; pilots had shown +13–15% single-run). Three variants tried
   (in-flight credit, marginal window, lag amplification) — none separates
   (`PATH-B/H1-HARDWARE-RESULT.md`, `PATH-B/REJECTED-VARIANTS.md`, `PATH-B/EDOMINANT-RESULT.md`).
3. **Floors benefit cell** — starvation cell ran: prediction not supported
   (max zero-`f_E` run 4–5 epochs both arms; insurance never fires at this
   load). No floors benefit is claimed (`PATH-B/FLOORS-SPOOL-CELLS-RESULT.md`).
4. **Spool envelope cell at B2 load** — fixed-binary rerun complete
   (n=10/arm, Jetson gateway): all arms within noise (backlog 1654,
   yield 1598, fair 1498, greedy 1456; earned manipulation check passes).
   See `PATH-B/FLOORS-SPOOL-CELLS-RESULT.md`.
5. **Hardware semantics** — all 3 boards run current firmware (S3 emits
   latest-stream with persisted `state_version`); board→gateway→backend
   flow verified with all 3 sensors persisting. A factorial allocator ×
   coalescing cell with the S3 latest stream is the remaining hardware
   semantics evidence; until then semantic-on-HIL stays unclaimed in paper.
6. **Submission pack** — Zenodo DOI, funding/COI/ORCID/author order (only
   the account holders can supply these); then decide IoT-J vs Access with
   the advisor (B6 pass strengthens IoT-J but does not settle it).
