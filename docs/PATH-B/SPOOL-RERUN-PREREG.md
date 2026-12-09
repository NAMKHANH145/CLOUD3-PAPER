# Spool rerun with fixed binary — pre-registration (written before runs)

Repairs the spool leg after the earned-accounting fix (pre-fix spool
`yield` arms ran prior-density weights). This is a new registration; the
earlier full-load cell (`FLOORS-SPOOL-CELLS-PREREG.md` Cell F) stays as a
refuted prediction under its own harness.

- Gateway: Jetson (1 core), binary `gatewayingest.fix` md5 `9573c72a…`
  (includes spool earned increment), spool mode, real gzip+HMAC egress.
- Load: 32 laptop loadgen sensors (unique ids), batch 4096, rate 30/s,
  via the Jetson broker (single instance, TLS 8883). Gateway CPU is
  isolated from loadgen CPU — the Cell-F shared-laptop contention
  (CV ≈ 35%) is designed out.
- Arms: `yield`, `fair`, `greedy`, `backlog`; n=10 per arm, rotating
  order, gateway 26 s / loadgen 18 s per run (40 runs).
- Primary metric: spool completions per run (gateway CSV egress sum);
  secondary: delivery ratio (egress/admitted).
- Prediction (envelope negative side): greedy exceeds yield in mean
  commits with paired 95% CI lower bound > 0. Any other outcome (tie or
  yield ahead) is reported as-is; no parameter changes afterwards.
- Manipulation check: the yield arm must show earned_T/E > 0 in its CSV
  (guards against the pre-fix bug); runs failing this are harness failures.
