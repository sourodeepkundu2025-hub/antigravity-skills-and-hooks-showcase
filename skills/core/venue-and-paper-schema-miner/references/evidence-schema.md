# Evidence schema

## Paper ledger fields

Every retained record must include stable ID/track; title, authors, year, venue, identifier type/value, publisher and legal-full-text links; access status and legal basis; exact-title Google Scholar query; dated citation proxy; dataset, prediction unit, subjects/samples, split/validation, preprocessing and leakage controls; method, backend status, device/simulator, qubits/shots where applicable, comparators, tuning, metrics and uncertainty; figures/tables schema; evidence level and locator; comparability class, caveat, verification status; and retraction-check source/date.

Use `NOT VERIFIED` when an accessible primary record does not support a field. A blank is allowed only when the concept is not applicable.

## Relevance tracks

- **Direct**: same disease/task and same or closely matched dataset/protocol.
- **Near**: same disease or modality, but a different dataset, unit, or validation design.
- **Method-transfer**: quantum-kernel, medical-QML, validation, or reporting method relevant to the study but not a performance comparator.

## Comparability classes

- **Directly comparable**: same data source, prediction unit, independent split, input boundary, and metric definition.
- **Context only**: useful related result with at least one material mismatch.
- **Non-comparable**: different task/unit/dataset or missing split evidence.

Do not rank the local study numerically against context-only or non-comparable rows.

Primary performance comparators require a DOI unless the frozen protocol explicitly permits a documented exception. Method-transfer/context rows may use arXiv, PMID, PMCID, or an official proceedings identifier when no DOI exists.

## Evidence scoring

When prioritization is needed, score 0-100: 25 direct-method relevance, 20 data/task relevance, 20 experimental rigor, 15 accessible methods/results, 10 recency, and 10 structural value. Exclude unverifiable identities, retractions, nonrecoverable experiments, and work that conflates quantum-inspired methods with quantum computation.
