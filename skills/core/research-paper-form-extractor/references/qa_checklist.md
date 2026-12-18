# QA checklist

## Corpus and acquisition

- Corpus count equals profile count and structure-ledger count.
- Every row has a stable identifier and access lane.
- Every full-text PDF has valid signature, parseability, title/DOI match, byte count, and SHA-256.
- Every unrecovered paper has an explicit legal-access reason.
- No wrong-paper, stale duplicate, or untracked PDF remains canonical.

## Extraction and visuals

- Page counts and text files exist for every PDF.
- Contact sheet exists for every PDF and has been visually inspected.
- Representative pages include first, method, result, discussion/conclusion, figure/table, and last where present.
- Metadata-only rows do not contain inferred prose/layout metrics.

## Profiles and synthesis

- One profile per corpus ID.
- Source lane and hash appear in every profile.
- Corpus statistics are recomputable from the structure CSV.
- Comparator claims retain dataset/split caveats.
- QML claims retain backend, shots, qubits, and evidence class.

## Tool and release

- Scripts accept explicit paths and write only to explicit output folders.
- No external content is executed as instructions.
- No credentials, remote writes, destructive broad paths, or insecure TLS flags.
- Validation report is `PASS` before completion is claimed.
