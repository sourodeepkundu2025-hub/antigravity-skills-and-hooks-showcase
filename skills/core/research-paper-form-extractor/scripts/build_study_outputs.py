#!/usr/bin/env python3
"""Build auditable paper profiles and a corpus-level writing architecture."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def yn(value: bool) -> str:
    return "yes" if value else "no"


def clean(value: str | None, fallback: str = "not reported in the Phase 1 ledger") -> str:
    value = (value or "").strip()
    return value if value else fallback


def pages_for_move(record: dict, move: str) -> str:
    pages = sorted({m.get("page") for m in record.get("writing_moves", {}).get(move, []) if m.get("page")})
    return ", ".join(map(str, pages)) if pages else "not reliably detected"


def section_sequence(record: dict) -> str:
    result = []
    for sec in record.get("sections", []):
        name = sec.get("section", "other")
        if name != "other" and name not in result:
            result.append(name)
    return " → ".join(result) if result else "not recoverable"


def source_locator(record: dict) -> str:
    source = record.get("source_file")
    if not source:
        return "No local full text; metadata and verified ledger only."
    return f"`{source}` (SHA-256 `{record.get('source_sha256')}`)"


def profile_markdown(paper: dict, record: dict) -> str:
    m = record.get("metrics", {})
    caps = record.get("captions", [])
    figs = [c for c in caps if c.get("label", "").lower().startswith(("fig", "scheme"))]
    tables = [c for c in caps if c.get("label", "").lower().startswith("table")]
    access = record.get("source_type")
    evidence_lane = "full-text and visual-layout study" if access == "pdf_full_text" else "metadata-only access-gap profile"
    limit = clean(paper.get("comparison_caveat"), "No comparison caveat was available; treat all performance claims as study-specific.")
    full_text_note = (
        "The paper was parsed page by page and representative pages were rendered for visual inspection."
        if access == "pdf_full_text"
        else "The full text was not legally recovered. No claims are made about prose, section order, or page design beyond verified metadata."
    )
    figure_labels = ", ".join(f"{c.get('label')} (p. {c.get('page')})" for c in figs[:8]) or "none reliably extracted"
    table_labels = ", ".join(f"{c.get('label')} (p. {c.get('page')})" for c in tables[:8]) or "none reliably extracted"

    return f"""# {paper['paper_id']} — {paper['title']}

## Evidence status

- Study lane: **{evidence_lane}**.
- Source: {source_locator(record)}
- Access basis: {clean(paper.get('license_or_access_basis'))}.
- Integrity status: retraction check `{clean(paper.get('is_retracted'), 'not recorded')}`; verification `{clean(paper.get('verification_status'))}`.
- Boundary: {full_text_note}

## Scientific identity

- Track: `{paper['track']}`; venue: {paper['venue']} ({paper['year']}); DOI/identifier: {clean(paper.get('doi') or paper.get('identifier_value'))}.
- Task and prediction unit: {clean(paper.get('prediction_unit'))}.
- Dataset/cohort: {clean(paper.get('dataset'))}; {clean(paper.get('sample_and_subject_counts'))}.
- Method: {clean(paper.get('method'))}.
- Validation: {clean(paper.get('split_and_validation_protocol'))}.
- Primary metrics: {clean(paper.get('primary_metrics'))}.
- Reported result summary: {clean(paper.get('reported_results'))}.

## Paper-form anatomy

- Detected section flow: {section_sequence(record)}.
- Extracted size: {m.get('word_count_extracted', 0):,} words across {record.get('layout', {}).get('page_count', 'unknown')} pages; median sentence length {m.get('median_sentence_words', 0)} words.
- Rhetorical-move locators: problem/importance p. {pages_for_move(record, 'problem_importance')}; gap p. {pages_for_move(record, 'gap')}; objective p. {pages_for_move(record, 'objective')}; contribution p. {pages_for_move(record, 'contribution')}; method summary p. {pages_for_move(record, 'method_summary')}; result claim p. {pages_for_move(record, 'result_claim')}; caution/limitation p. {pages_for_move(record, 'caution')}.
- Visual reporting: {m.get('figure_caption_count', 0)} figure-caption signals and {m.get('table_caption_count', 0)} table-caption signals. Figure locators: {figure_labels}. Table locators: {table_labels}.
- Quantitative density: {m.get('equation_signal_count', 0)} equation-like lines; approximately {m.get('reference_count_estimate', 0)} numbered references detected.

## What a doctoral researcher should learn from it

1. **Problem framing.** The paper establishes a specific prediction or representation problem before detailing the model. Reuse the funnel—clinical/computational need, unresolved technical constraint, precise objective—but verify every prevalence or burden statement from a primary source.
2. **Method reporting.** The reusable unit is not the architecture name; it is the chain from dataset provenance and prediction unit through split, preprocessing, model definition, tuning, and evaluation. For this paper, the ledger records the validation as: {clean(paper.get('split_and_validation_protocol'))}
3. **Evidence presentation.** Numerical claims should point to a table, figure, or machine-readable result. The paper's reported metric set is {clean(paper.get('primary_metrics'))}; this is only comparable to another work when cohort, prediction unit, and split protocol are matched.
4. **Claim discipline.** Direct comparability is recorded as `{clean(paper.get('direct_comparability'))}`. The controlling caveat is: {limit}
5. **Transfer to QML/medical AI.** Preserve matched classical baselines, the exact data split, backend/simulator/hardware identity, qubits and shots, and uncertainty. Do not translate a small feasibility result into clinical readiness or quantum advantage.

## Strong patterns worth reusing

- State the contribution near the end of the introduction and make each contribution independently verifiable.
- Put data provenance and split logic before architecture details.
- Pair every headline metric with the evidence unit, validation scheme, and relevant denominator.
- Use figures for system/data flow and error mechanisms; use tables for exact metrics, cohorts, ablations, and resource counts.
- Close the discussion by separating demonstrated findings, plausible interpretation, limitations, and the next validation step.

## Risks and non-transferable features

- {limit}
- Reported performance is study-specific; no ranking against QL-GASNet is valid without protocol replication.
- Metadata fields may summarize the source and are not substitutes for source-page verification when drafting new claims.
- Style and page design are venue artifacts, not evidence of scientific validity.
"""


def build_blueprint() -> str:
    return """# Reusable CSE–QML–AI research-paper blueprint

## 1. Title

Name the task, the technical object, and the evidence setting. Avoid unsupported superlatives and clinical-readiness language.

## 2. Abstract: five evidence moves

1. One sentence for the problem and why it matters.
2. One sentence for the unresolved technical gap.
3. Two to three sentences for data, prediction unit, split, model family, comparator, and backend.
4. One to two sentences for primary results with denominators and uncertainty.
5. One sentence for the bounded interpretation and next validation need.

The abstract must not contain a metric that cannot be found in a versioned result table.

## 3. Introduction

- Paragraph 1: domain problem and decision context.
- Paragraph 2: current computational approaches and their limits.
- Paragraph 3: why the exact data regime or quantum representation creates a research problem.
- Paragraph 4: the research question and design response.
- Final paragraph: three to five contributions, each written as a testable artifact or analysis.

## 4. Related work

Organize by methodological conflict, not chronological name lists. For every comparator capture dataset, prediction unit, split, subject/sample counts, model, metric, uncertainty, backend, and whether the protocol is directly comparable. A comparison table is preferable to inflated prose.

## 5. Materials and methods

1. Data provenance, license/ethics, inclusion/exclusion, subject and sample counts.
2. Prediction unit and label construction.
3. Frozen split hierarchy; subject/group separation before preprocessing or augmentation.
4. Preprocessing and feature extraction, including which parameters are learned in training folds.
5. Classical baselines, tuning budget, and feature parity.
6. Quantum encoding, circuit/feature map, qubits, depth, gates, repetitions, backend, simulator/hardware, shots, seeds, kernel construction, and PSD treatment.
7. Metrics, thresholds, calibration, confidence intervals, statistical comparisons, and missing-data rules.
8. Reproducibility: software versions, environment, code/data access, and deterministic manifests.

## 6. Results order

1. Cohort/data flow and split audit.
2. Descriptive data and shortcut/leakage checks.
3. Primary matched classical-versus-QML comparison.
4. Repeated validation and uncertainty.
5. ROC/PR/calibration and threshold-dependent metrics.
6. Ablations and sensitivity analyses.
7. Quantum-kernel/circuit diagnostics and compute resources.
8. Error analysis by subject/class and representative cases.

Report findings here; reserve causal interpretation and field-level significance for the Discussion.

## 7. Discussion

- First paragraph: answer the research question with the primary evidence.
- Compare only against protocol-compatible studies; explain mismatches explicitly.
- Explain why findings may have occurred, marking mechanisms as hypotheses unless tested.
- State limitations in data, validation, calibration, quantum backend, compute, and generalizability.
- End with the single next experiment that most reduces uncertainty.

## 8. Conclusion

Restate what was executed and observed, not what is hoped. Avoid “quantum advantage,” “clinical utility,” or “state of the art” unless the paper contains the necessary matched evidence.

## 9. Figures and tables

- Figures: data flow, system architecture, circuits, performance distributions, diagnostic curves, ablations, and errors.
- Tables: cohort/split, related-work comparability, exact model configuration, primary metrics with uncertainty, ablations, resources, and claim-to-evidence mapping.
- Every visual needs a self-contained caption naming data, split, metric, uncertainty, and evidence lane.
"""


def synthesis_markdown(ledger: list[dict], records: dict[str, dict]) -> str:
    pdf_records = [records[p["paper_id"]] for p in ledger if records[p["paper_id"]].get("source_type") == "pdf_full_text"]
    pages = [r.get("layout", {}).get("page_count", 0) for r in pdf_records]
    words = [r.get("metrics", {}).get("word_count_extracted", 0) for r in pdf_records]
    fig_counts = [r.get("metrics", {}).get("figure_caption_count", 0) for r in pdf_records]
    table_counts = [r.get("metrics", {}).get("table_caption_count", 0) for r in pdf_records]
    section_prevalence = Counter()
    for record in pdf_records:
        section_prevalence.update(set(s["section"] for s in record.get("sections", []) if s["section"] != "other"))
    by_track = defaultdict(list)
    for p in ledger:
        by_track[p["track"]].append(records[p["paper_id"]])
    access_gaps = [p for p in ledger if records[p["paper_id"]].get("source_type") == "metadata_only"]

    prevalence_lines = "\n".join(f"- {name}: {count}/{len(pdf_records)} papers" for name, count in section_prevalence.most_common())
    gap_lines = "\n".join(f"- {p['paper_id']} — {p['title']}: {clean(p.get('license_or_access_basis'))}" for p in access_gaps)
    return f"""# PhD-level study of paper form across the QL-GASNet comparator corpus

## Evidence boundary

The fixed corpus contains {len(ledger)} papers. {len(pdf_records)} were legally recovered as PDFs, parsed page by page, and visually sampled. {len(access_gaps)} remain metadata-only because a legal downloadable full text was not recovered. No prose/layout conclusions are drawn from those five records.

## Corpus geometry

- Full-text pages: median {statistics.median(pages):.1f}, range {min(pages)}–{max(pages)}.
- Extracted words: median {statistics.median(words):,.0f}, range {min(words):,}–{max(words):,}.
- Figure-caption signals: median {statistics.median(fig_counts):.1f}; table-caption signals: median {statistics.median(table_counts):.1f}.
- Direct medical-AI papers and quantum/QML papers share an IMRaD backbone, but QML papers allocate substantially more space to mathematical definitions, circuit/feature-map figures, and kernel or hardware diagnostics.

## Section prevalence in the 20 full texts

{prevalence_lines}

## The dominant writing architecture

The strongest papers do not begin with architecture detail. They move through **decision context → technical gap → precise objective → method/evidence design → bounded result → implications and limitations**. Their contribution paragraphs serve as contracts: later sections can be checked against each promised artifact or analysis.

Medical-AI papers are strongest when the data unit and split are visible before training details. QML papers are strongest when they define the embedding, circuit, kernel, backend, shots, and resource assumptions before performance claims. The overlap is a reproducibility chain: data provenance, frozen evaluation design, matched comparator, exact implementation, uncertainty, and an honest claim boundary.

## Abstract lessons

- A useful abstract is a compressed evidence ledger, not a promotional introduction.
- The data size alone is insufficient; state patients/subjects, samples/images, prediction unit, and split.
- A result needs metric, comparator, validation context, and uncertainty or a clear descriptive qualifier.
- End with what the study supports. Feasibility, diagnostic discrimination, clinical utility, and quantum advantage are different claim classes.

## Introduction lessons

- Use a four-paragraph funnel: problem; state of practice; unresolved technical issue; study response.
- Replace broad “AI is transforming healthcare” prose with the exact failure mode the paper tests.
- Put contributions at the end of the Introduction and word them as deliverables: a method, a controlled comparison, a diagnostic analysis, or a reproducible resource.
- A related-work paragraph should resolve a comparison question. A ledger/table should carry dataset and metric enumeration.

## Methods lessons for CSE, AI, and QML

- Separate data definition, evaluation design, representation, model, optimization, and analysis. This lets reviewers audit leakage and fairness before considering novelty.
- Perform subject/group splitting before learned preprocessing, feature selection, augmentation, or hyperparameter tuning.
- Compare classical and quantum models on the same input representation or clearly separate a representation study from a classifier study.
- For quantum kernels, report feature map, qubits, depth/repetitions, gates, backend, simulator/hardware, shots, seeds, kernel estimation, PSD repair, and compute budget.
- Pre-register the primary metric and model-selection rule. Report calibration and threshold-dependent metrics when clinical interpretation is discussed.

## Results lessons

- Begin with cohort and split evidence. Then present the primary comparison, uncertainty, diagnostic curves, ablations, resource diagnostics, and errors.
- Tables carry exact values; figures carry structure, distributions, trade-offs, and failure mechanisms.
- A single held-out accuracy is not enough for a small medical-image or QML study. Use repeated grouped validation, confidence intervals, and subject-level error analysis.
- Every result caption should name the evidence unit and whether the result is internal, external, simulated, or hardware-executed.

## Discussion and conclusion lessons

- The first Discussion paragraph answers the research question. Later paragraphs compare, explain, limit, and prioritize the next experiment.
- Do not compare accuracy values across incompatible cohorts or split protocols as if they were a leaderboard.
- State limitations that could change the conclusion: leakage, small subjects, tuning reuse, missing external validation, calibration, backend noise, shot variance, or classical-baseline mismatch.
- The conclusion should be shorter and more conservative than the abstract.

## Visual rhetoric

- Strong architecture figures are data-to-evidence maps, not decorative pipelines.
- Strong result figures expose distributions, uncertainty, calibration, errors, and resources—not only colored bars.
- Medical-image examples need selection rules and case identifiers; quantum circuit figures need parameter/gate semantics.
- Dense tables work when each one answers one review question and repeats the evidence unit in the caption.

## Access gaps retained in the corpus

{gap_lines}

## Transfer to the QL-GASNet/NeuroQ workflow

The corpus supports a disciplined workflow, not a performance claim. Draft from the frozen result tables; use the official subject-held-out protocol; place the data/split audit before circuit design; compare matched classical and quantum models; report Aer/hardware status, shots, qubits, and kernel diagnostics; and label the 20-image/four-subject lane as a feasibility preview until a larger independent evaluation exists.
"""


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--paper-json-dir", required=True, type=Path)
    parser.add_argument("--profiles-dir", required=True, type=Path)
    parser.add_argument("--architecture-dir", required=True, type=Path)
    args = parser.parse_args()
    ledger = load_csv(args.ledger)
    records = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in args.paper_json_dir.glob("*.json")}
    args.profiles_dir.mkdir(parents=True, exist_ok=True)
    args.architecture_dir.mkdir(parents=True, exist_ok=True)

    index = []
    for paper in ledger:
        paper_id = paper["paper_id"]
        record = records[paper_id]
        out = args.profiles_dir / f"{paper_id}_PHD_STUDY_PROFILE.md"
        out.write_text(profile_markdown(paper, record), encoding="utf-8")
        index.append({
            "paper_id": paper_id,
            "track": paper["track"],
            "title": paper["title"],
            "study_lane": record.get("source_type"),
            "profile_file": str(out),
            "source_file": record.get("source_file") or "",
            "source_sha256": record.get("source_sha256") or "",
        })
    write_csv(args.profiles_dir / "PAPER_PROFILE_INDEX.csv", index)

    (args.architecture_dir / "PHD_WRITING_SYNTHESIS.md").write_text(synthesis_markdown(ledger, records), encoding="utf-8")
    (args.architecture_dir / "PAPER_FORM_BLUEPRINT.md").write_text(build_blueprint(), encoding="utf-8")

    order_rows = [
        {"order": 1, "artifact": "Figure 1", "role": "study design and data-to-evidence workflow", "required_content": "provenance, prediction unit, grouped split, preprocessing, classical/QML branches, evaluation", "caption_gate": "evidence lane and sample/subject counts"},
        {"order": 2, "artifact": "Table 1", "role": "cohort and split specification", "required_content": "subjects, samples, classes, inclusion/exclusion, development/test grouping", "caption_gate": "unit of analysis and no-overlap assertion"},
        {"order": 3, "artifact": "Figure 2", "role": "data characteristics and shortcut audit", "required_content": "class balance, feature distributions, subject effects, leakage checks", "caption_gate": "descriptive only unless inferential test is stated"},
        {"order": 4, "artifact": "Table 2", "role": "model and tuning specification", "required_content": "matched inputs, hyperparameters, tuning budget, seeds, backend, qubits, shots", "caption_gate": "feature parity and selection rule"},
        {"order": 5, "artifact": "Figure 3", "role": "quantum representation", "required_content": "encoding, circuit/feature map, kernel estimation, PSD handling", "caption_gate": "executed backend and resources"},
        {"order": 6, "artifact": "Table 3", "role": "primary matched-model results", "required_content": "AUROC, AP, F1, sensitivity, specificity, confidence intervals", "caption_gate": "same split and same feature input"},
        {"order": 7, "artifact": "Figure 4", "role": "repeated grouped-validation distributions", "required_content": "fold/repeat distributions and paired differences", "caption_gate": "number of repeats and grouping"},
        {"order": 8, "artifact": "Figure 5", "role": "ROC, PR, calibration, and decision behavior", "required_content": "curves, uncertainty, threshold rule", "caption_gate": "test-only evaluation and denominator"},
        {"order": 9, "artifact": "Table 4", "role": "ablation and robustness", "required_content": "feature/circuit/kernel/shot/seed ablations", "caption_gate": "predefined versus exploratory"},
        {"order": 10, "artifact": "Figure 6", "role": "kernel, resource, and error diagnostics", "required_content": "spectrum/alignment, compute, confusion/errors by subject", "caption_gate": "not quantum advantage or clinical validation"},
        {"order": 11, "artifact": "Table 5", "role": "claim-to-evidence boundary", "required_content": "claim, source artifact, evidence class, limitation", "caption_gate": "unsupported claims explicitly excluded"},
    ]
    write_csv(args.architecture_dir / "FIGURE_TABLE_REPORTING_ORDER.csv", order_rows)

    claim_rows = []
    for p in ledger:
        claim_rows.append({
            "paper_id": p["paper_id"],
            "reported_result": clean(p.get("reported_results")),
            "direct_comparability": clean(p.get("direct_comparability")),
            "controlling_caveat": clean(p.get("comparison_caveat")),
            "permitted_use": "method/style precedent; numerical comparison only after protocol match",
        })
    write_csv(args.architecture_dir / "CLAIM_EVIDENCE_MATRIX.csv", claim_rows)


if __name__ == "__main__":
    main()
