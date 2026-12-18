---
name: patent-gemini-image-studio
description: "Generate patent-only visuals and USPTO/IPO drawings via gemini-api image; blocks journal/paper targets. Trigger: patent image, patent drawing, IDF-B figure."
---

# Patent Gemini Image Studio

Generate realistic patent embodiment visuals and formal USPTO/IPO black-and-white line drawings via `gemini-api image` **exclusively for patent disclosures** (VIT IDF-B, Form 2 complete specifications, USPTO/PCT/IPO filings, and industrial design applications), with deterministic resolution, deduplication, provenance, and fail-closed journal-exclusion guardrails.

> [!CAUTION]
> **HARD JOURNAL-EXCLUSION GUARDRAIL (NON-NEGOTIABLE):**
> This skill is **STRICTLY PROHIBITED** for research papers, Q1 journals, conference articles, arXiv/bioRxiv preprints, Overleaf manuscripts, LaTeX figure trees, or `q1-research-foundry` workspaces.
> - `scripts/patent_image_gen.py` **fails closed (exit `3`, zero files written)** unless `--target-class patent` is explicitly passed AND every output/manifest path and prompt is free of publication tokens (`paper`, `manuscript`, `journal`, `overleaf`, `arxiv`, `q1-research-foundry`, `latex`, `submission_paper`, `journal_sota`, `preprint`).
> - For ALL research paper and Q1 journal figures, stop immediately and hand off to **`q1-research-foundry/skills/programmatic-vector-figures`** (100% programmatic 1:1 print-width TikZ/Matplotlib vector PDFs from frozen JSON traces). See [references/journal_exclusion_policy.md](./references/journal_exclusion_policy.md).

## When to Use vs. Never Use

| Use This Skill For (Patent Disclosures Only) | NEVER Use This Skill For (Hand Off Instead) |
|---|---|
| Studio hardware prototype photos (`diy-hardware-photo`) | Q1 journal, Overleaf, arXiv, or LaTeX paper figures → **`programmatic-vector-figures`** |
| Isometric exploded mechanical CAD assemblies (`exploded-cad-assembly`) | Quantitative benchmark charts, ROC/PR curves, ablations, confusion matrices → **programmatic Matplotlib from frozen JSON** |
| Rural clinic / point-of-care / industrial operational embodiment scenes (`field-workflow-scene`) | Peer-reviewed graphical abstracts (`Elsevier`, `Nature`, `IEEE`) → **`research-architecture-figures`** / **`programmatic-vector-figures`** |
| Mobile/edge software UI embodiment shells (`mobile-ui-embodiment`, text overlaid programmatically) | Patent prose drafting or DOCX auditing → **`patent-team-orchestrator`** |
| Formal USPTO 37 C.F.R. §1.84 / IPO Rule 15 pure B&W line drawings (`patent-line-drawing`) | Unrelated media (TTS, video, audio transcription) → **`gemini-api-cli`** |

## Core Production Workflow (Two-Pass Zero-Typo Standard)

Grounded in empirical auditing of 10 retained patent/design records (where baked-in AI text caused severe spelling corruptions on filed drawing sheets and Word copy-paste crushed resolutions below `1000x600`):

1. **Freeze Canonical Reference Numerals First (`reference_numerals.json`):**
   - Lock one shared even-numbered subsystem legend (`100`–`700`, e.g., `100` System, `102` Smartphone, `106` Clip-On Objective, `116` LED Module, `200`–`700` software/control stages) before generating any figure.
2. **Pass 1 — Generate Text-Free Patent Base Plates (`scripts/patent_image_gen.py`):**
   - Always preview offline first with `--dry-run --json` (validates guardrails, preset expansion, and redacted CLI arguments without network calls or echoing secrets).
   - Every curated preset injects **strict zero-baked-text constraints** and reserves clean perimeter margins for deterministic vector callouts.
   - Use `gemini-nano-banana-2.1` (default photorealistic/CAD/scene) or `gemini-3-pro-image` (high-precision UI shell & B&W line art) at `--image-size 2K` or `4K`. Deprecated `gemini-2.5-*`/`2.0-*`/`1.5-*` models are hard-rejected.
   - Chain related views with `-i <approved_base.png>` and `--previous-interaction-id <id>` to keep mechanical form factor consistent across patent sheets.
3. **Pass 2 — Overlay Deterministic Vector Numerals & Programmatic Typography:**
   - Apply crisp non-crossing straight leader lines (`0.8–1.0 pt`) and upright exterior reference numerals (`100`–`700`) via Python (`Matplotlib` / `Pillow` / `SVG`).
   - For `mobile-ui-embodiment`, render all screen text, metrics, and non-autonomous decision-support disclaimers programmatically (zero AI text typos).
4. **Visually Inspect 100% of Outputs via `read_file`:**
   - Verify zero garbled letters, zero clipped hardware contours, pure `#000000/#FFFFFF` monochrome on formal B&W line art, and exact numeral match against `reference_numerals.json`.
5. **Run Deterministic Patent Figure Audit (`scripts/audit_patent_figures.py`):**
   - Enforces `>= 1000x600` resolution, aspect ratio `<= 4.0`, zero exact SHA-256 duplicates, perceptual dHash near-duplicate governance (`distance <= 6` requires `related_figure_ids` + `>= 30`-char `distinct_rationale`), `figure_registry.json` schema compliance, optional taxonomy minimums (`structure>=2, mechanism>=1, result>=2, audit>=1`), and **cross-directory `--scan-journal-dir` leakage checks**.

## Curated Presets

| Preset | Category | Default Model / Size / AR | Purpose |
|---|---|---|---|
| `diy-hardware-photo` | `structure` | `gemini-nano-banana-2.1` · `2K` · `16:9` | Assembled physical/DIY hardware studio render (zero text) |
| `exploded-cad-assembly` | `structure` | `gemini-nano-banana-2.1` · `2K` · `16:9` | Pure `#FFFFFF` vertical isometric exploded CAD assembly |
| `field-workflow-scene` | `structure` | `gemini-nano-banana-2.1` · `2K` · `16:9` | Documentary rural clinic / POC / industrial embodiment scene |
| `mobile-ui-embodiment` | `structure` | `gemini-3-pro-image` · `2K` · `16:9` | Clean flat UI chrome zones for programmatic typography overlay |
| `patent-line-drawing` | `mechanism` | `gemini-3-pro-image` · `2K` · `4:3` | Formal USPTO §1.84 / IPO Rule 15 pure B&W hatched line art |

## Executable Commands (Windows `python -B`, Zero `.pyc`)

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
$SKILL = "${PLUGIN_ROOT}\skills\patent-gemini-image-studio"

# 1. Offline dry-run guardrail & command preview (zero network, writes provenance manifest)
python -B "$SKILL\scripts\patent_image_gen.py" `
  --target-class patent `
  --preset diy-hardware-photo `
  --aspect-ratio 16:9 --image-size 2K `
  --numerals-json .\figures_patent\reference_numerals.json `
  --numeral 102 --numeral 106 --numeral 112 --numeral 116 `
  --prompt "Assembled matte-black 3D-printed smartphone microscopy stand with clip-on objective, glass slide stage, diffuser, and underside USB-C LED pod" `
  --out .\figures_patent\realistic\PAT_FIG_01_diy_holder_raw.png `
  --manifest .\figures_patent\gemini_cli_repro_manifest.json `
  --dry-run --json

# 2. Live generation (omit --dry-run after checking `gemini-api whoami`)
# 3. Deterministic patent figure & journal-leakage audit
python -B "$SKILL\scripts\audit_patent_figures.py" `
  --registry .\patent_project\figures\figure_registry.json `
  --figures-dir .\figures_patent `
  --project-root .\patent_project `
  --manifest .\figures_patent\gemini_cli_repro_manifest.json `
  --scan-journal-dir .\journal_sota `
  --require-taxonomy-minimums `
  --out .\qa\patent_figure_audit.json

# 4. Self-test suite
python -B "$SKILL\scripts\test_patent_image_studio.py"
```

## Supporting References & Evals
- [references/patent_visual_style_guide.md](./references/patent_visual_style_guide.md) — Empirical `@primary` visual standards, USPTO/IPO B&W rules, `100`–`700` numeral discipline, and failure-mode controls
- [references/gemini_cli_recipes.md](./references/gemini_cli_recipes.md) — Copy-paste `gemini-api image` preset, reference-chaining (`-i`, `--previous-interaction-id`), auth, and audit recipes
- [references/journal_exclusion_policy.md](./references/journal_exclusion_policy.md) — Hard journal/paper exclusion rationale, 4-layer programmatic enforcement contract, and Foundry handoff rules
- [evals/cases.json](./evals/cases.json) — Core & held-out deterministic/adversarial skill eval cases
- [evals/trigger_evals.json](./evals/trigger_evals.json) — Stratified train/test trigger dataset with Q1 journal & Overleaf negative confusers
