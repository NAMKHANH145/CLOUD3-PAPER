# Provenance note — edominant.jsonl partial file (2026-12-10)

`validation/hil/data/edominant.jsonl` currently holds 14 rows from the
ABORTED first confirmatory attempt (rate 60/sensor, window 512), not the
75-row result recorded in `EDOMINANT-RESULT.md` (the script truncates the
file at launch, so the aborted pass overwrote part of the record).
The complete 75-run dataset remains in `/tmp/q1gate-b-seed*.csv`-style
archives? No — the authoritative numbers are the ones analysed and
printed in `EDOMINANT-RESULT.md` at run time; the truncated JSONL is
kept only as evidence of the abort. Do not use this file as the
confirmatory record; do not overwrite it further. The rerun under
`EDOMINANT2-PREREG.md` writes to the same path only after this note.
