# Running the HIL rounds — prerequisites

The scripts here drive the real gateway binary against a local TLS broker. Each one writes its
raw records into `validation/hil/data/`; the paper's tables are regenerated from those records, so
the scripts are the producers and the JSONL/CSV files are the evidence.

## 1. Binaries

    cd validation/hil
    ./build_x86.sh /tmp          # needs Go >= 1.27

This builds the host-side binaries the scripts call by absolute path:

| binary | source | used by |
|---|---|---|
| `/tmp/gw-x86` | `cmd/gatewayingest` | E4, E5, E6, E6b, E8 |
| `/tmp/lg-x86` | `cmd/loadgen` | E4, E5, E6, E6b, E8 |
| `/tmp/acksvc` | `cmd/acksvc` | E4, E6, E6b, E8 |
| `/tmp/nodesim-x86` | `cmd/nodesim` | the node-scaling round |

On the board the same three binaries are built natively (`cmd/gatewayingest`, `cmd/loadgen`,
`cmd/acksvc`); `e7_jetson_cpu_bound.sh` expects them at `~/c3/{gw,lg,ack}`.

## 2. TLS material and broker

The scripts use `/tmp/x3ca/{ca.crt,srv.crt,srv.key}` and a mosquitto TLS listener on port 8883:

    openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj "/CN=cloud3-hil-ca" \
      -keyout /tmp/x3ca/ca.key -out /tmp/x3ca/ca.crt
    # then a server cert signed by that CA, and a mosquitto.conf with:
    #   listener 8883
    #   cafile /tmp/x3ca/ca.crt
    #   certfile /tmp/x3ca/srv.crt
    #   keyfile /tmp/x3ca/srv.key
    #   allow_anonymous true
    #   max_packet_size 20971520

`/tmp/acksvc` acknowledges every batch so the rounds need no uplink; it is started as

    /tmp/acksvc -broker ssl://127.0.0.1:8883 -ca /tmp/x3ca/ca.crt -gateway gw-test -workers 4

## 3. Disk

Every run writes a SQLite ledger under `/tmp` that grows to about 1 GB when egress lags, plus a
spool directory. The scripts delete both at the end of every run; if you interrupt one, remove
`/tmp/e*-*.db*` and `/tmp/spool*` yourself.

## 4. Scripts, in the order the paper refers to them

| script | round | record |
|---|---|---|
| `e4_x86_real_egress.sh` | real gzip transform, seven arms | `data/e4-real-egress.jsonl` |
| `e5_rho_real.sh` | real-cost ratio sweep | `data/e5-rho-real.jsonl` |
| `e6_spool_cpu_bound.sh` | CPU-bound spool, seven arms | `data/e6-spool-cpubound.jsonl` |
| `e6b_mechanisms.sh` | mechanism grid on the same configuration | `data/e6b-mechanisms.jsonl` |
| `e7_jetson_cpu_bound.sh` | on-device negative control | `data/e7-jetson-cpu-bound.jsonl` |
| `e8_blind_feasibility.sh` + `e8_analyze.py` | pre-registered blind session | `data/e8-blind.jsonl` |
| node scaling (see `data/scale-nodes.jsonl`) | 100 → 10 000 logical nodes | `data/scale-nodes.jsonl` |
| `m7_stats.py` | bootstrap CIs for E4/E6 | reads the JSONL records |

The end-to-end topology run (laptop → board → real backend) is described in
`docs/CANONICAL-TESTS.md appendix`; it needs the backend and its PostgreSQL, not the ack service.
