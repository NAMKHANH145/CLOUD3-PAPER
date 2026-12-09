# Zenodo deposit — what to upload

Needed for the Data Availability statement. Only the account holder can do it (2 minutes).

1. <https://zenodo.org/uploads/new> → *New upload*.
2. Upload `cloud3-evidence-<date>.zip` produced by:
   ```
   cd ".." && git archive --format=zip --prefix=cloud3-evidence/ -o paper/cloud3-evidence-$(date +%F).zip HEAD
   ```
   (The archive is a commit snapshot: no symlinks, no build artifacts, submodule pinned by SHA.)
3. Metadata:
   - Title: *Backlog-Aware CPU Scheduling with an Operating Envelope for Resource-Constrained
     IoT Gateways — evidence bundle*
   - Upload type: Dataset
   - Authors: (same list and ORCIDs as the manuscript; the Zenodo record must match the paper)
   - License: CC-BY-4.0 for data and text, MIT for code
   - Keywords: IoT gateway, scheduling, weight vector, stability region, reproducibility
   - Description: one paragraph pointing at `paper/CLOUD-3-CPU.tex`, `paper/REPRO-MANIFEST.md`
     and the frozen evidence commit `4fcf644`.
4. Publish, then copy the DOI (`10.5281/zenodo.XXXXXXX`) into:
   - `paper/CLOUD-3-CPU.tex` → the Data Availability paragraph and the first footnote;
   - `README.md` badge;
   - `paper/COVER-LETTER.md` last paragraph.

Also still needed from the authors: funding statement, conflict-of-interest statement, ORCIDs,
and the final author order.
