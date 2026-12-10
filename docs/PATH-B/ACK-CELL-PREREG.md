# ACK significance cell (yield vs fair, real backend) — pre-registration

Written before runs. Closes the B6 gap: B6's ACK cells used the acksvc
stand-in at n=10 with CIs including zero; H1 used the real backend at n=4.

- Stack: loadgen (4 sensors × 35 batch/s × 256 samples) → Jetson broker →
  Jetson gateway (1 core, gzip9+HMAC egress, measured-`wE` binary
  md5 `319d58e6…`) → HomeServer paper backend (`iot_paper`).
- Config: `-inflight-max 64`, `-q-rate 40`, `-ccpu 1`, gateway 24 s/run,
  loadgen 20 s starting 3 s after gateway start.
- Arms: `yield` vs `fair` only. 25 paired blocks; order alternates by rep
  parity (odd: yield first; even: fair first).
- Primary metric: DB delta (`processed_messages` for `gwtest`, bracketed
  per run with 2 s settle). Secondary: gateway CSV acked/egress sums.
- Pass criterion: paired 95% t-interval for yield−fair DB delta has
  lower bound > 0. Any other outcome is reported as-is; no re-runs under
  this name, no metric changes after launch.
