# Hard Journal-Exclusion Policy (Patent-Only Boundary)

## 1. Non-Negotiable Rule

**`patent-gemini-image-studio` is strictly restricted to patent disclosures, invention disclosures (VIT IDF-B), industrial design applications, and USPTO/IPO patent drawings.**

Generative AI imagery (`gemini-api image` or any diffusion/multimodal image synthesizer) is **strictly PROHIBITED** for:
- Q1 research journals (*IEEE TMI*, *Medical Image Analysis*, *npj Digital Medicine*, *npj Quantum Information*, *Nature*, *Frontiers*, *Elsevier*, *Springer*, *Optica*, *Biomedical Optics Express*)
- Peer-reviewed conference manuscripts and preprints (`arXiv`, `bioRxiv`, `medRxiv`)
- Overleaf submission bundles and LaTeX manuscript figure folders (`latex/`, `tikz_src/`, `manuscript/figures/`)
- Any `q1-research-foundry` workspace (`journal_sota/`, `submission_paper/`, `paper/`)

### Mandatory Alternative for Research Papers & Q1 Journals
All research-paper and Q1 journal figures MUST be routed to **`q1-research-foundry/skills/programmatic-vector-figures`** (100% programmatic 1:1 print-width `17.40 cm` / `8.40 cm` `TikZ` / `quantikz2` / `Matplotlib` PDF vector figures generated directly from frozen JSON/CSV traces, verified with `audit_vector_figures.py --scale 3.0 --min-font-pt 7.0 --forbid-tracker-jargon`).

---

## 2. Why This Policy Is Enforced Fail-Closed

1. **Publisher AI-Artwork Restrictions:** Major Q1 scientific publishers (including Elsevier, Nature Portfolio, Science/AAAS, and IEEE editorial policies) prohibit or strictly restrict generative-AI scientific illustrations, microscopy imagery, and graphical abstracts—and even manual vector redrawing over an AI base image does not cure certain publisher bans.
2. **Scientific Integrity & Non-Hallucination:** In biomedical microscopy and computational pathology, generative raster imagery can invent synthetic cellular morphology, fabricated organelles, or misleading visual texture. Quantitative plots and scientific figures must be bit-reproducible from frozen experimental traces.
3. **Empirical Precedent:** Prior workspace archive inspection revealed generative `_ai_base.png` concept images saved inside an academic `paper/figures/` folder alongside Overleaf release packages. Policy prose alone is insufficient; programmatic blocking is required.

---

## 3. Four-Layer Programmatic Enforcement

| Layer | Enforced By | Exact Blocking Condition | Exit Code / Action |
|---|---|---|---|
| **Layer 1: Explicit Target Class** | `scripts/patent_image_gen.py` | `--target-class` is required and MUST equal `"patent"`. Passing `journal`, `paper`, `manuscript`, `preprint`, `conference`, or omitting it fails closed immediately. | Exit `3` (`JournalExclusionError`); zero files or parent directories created. |
| **Layer 2: Output & Manifest Path Firewall** | `scripts/patent_image_gen.py` & `scripts/audit_patent_figures.py` | Rejects any raw or resolved `--out`, `--manifest`, `--registry`, `--figures-dir`, or `asset_path` containing any forbidden token: `paper`, `manuscript`, `journal`, `overleaf`, `arxiv`, `biorxiv`, `medrxiv`, `q1-research-foundry`, `q1_research_foundry`, `research-foundry`, `latex`, `tikz_src`, `submission_paper`, `journal_sota`, `preprint`. | Exit `3` (generator) / Exit `1` (auditor); blocks before `mkdir` or API call. |
| **Layer 3: Prompt & Metadata Intent Filter** | `scripts/patent_image_gen.py` | Rejects prompts, `--purpose`, or `--caption` strings expressing academic publication intent (e.g., `"for our Q1 journal manuscript"`, `"for Overleaf"`, `"for arXiv"`, `"Nature figure"`, `"IEEE submission"`). | Exit `3` (`JournalExclusionError`); zero API call. |
| **Layer 4: Cross-Directory SHA-256 Leakage Audit** | `scripts/audit_patent_figures.py --scan-journal-dir` | Scans sibling journal/manuscript directories (e.g., `journal_sota/`) and FAILS if ANY image inside them matches the SHA-256 hash of a patent generative image or `patent_image_manifest.json` record, or if a manifest lacks `"target_class": "patent"` and `"journal_use_prohibited": true`. | Exit `1` (`CRITICAL JOURNAL LEAKAGE`); fails QA verification gate. |

---

## 4. Handling Refused Requests Cleanly

When a user requests a figure for a research paper, Q1 journal, or Overleaf manuscript:
1. **Do NOT invoke `patent_image_gen.py`** (and never disguise a paper output path to evade the filter).
2. State clearly that generative Gemini imagery is blocked under the Journal-Exclusion Policy.
3. Hand off immediately to **`programmatic-vector-figures`** (`q1-research-foundry`) to build 1:1 print-width vector PDFs from frozen JSON/CSV artifacts and audit them via `audit_vector_figures.py`.
