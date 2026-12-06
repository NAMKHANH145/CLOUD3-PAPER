# validation/ — two towers only

```
validation/
  batsim/     SIM  : Batsim 4.2.1 on SimGrid 3.35 (owns time and completion)
  hil/        HIL  : gateway on the Jetson + real board traffic + backend
```

The Go simulator (`CLOUD-3-GATEWAY/src/internal/schedsim`) is **not** a validation
tower: it is the component that generates the paper's frozen evidence tables and is
unit-tested. Deleting it would make Tables X-XIII unreproducible, so it stays, but
nothing new is validated with it.

Removed on 2026-12-06: the second SimGrid harness (`validation/simgrid/`), duplicate
result files, and stale scratch logs. Archive of the removed tree:
`/tmp/c3-validation-archive-20261206.tgz`.
