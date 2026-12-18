# Patent Visual Style Guide (Empirically Grounded in `@primary` Portfolio Audit)

This style guide translates empirical findings from auditing all 10 retained IP records (`DEQUINT`, `HQFL-QNet`, `Edge-RUL / Q-VOLT`, `QC-GENScan`, `RetinaQ-SAGE`, `NeuroQ-Wound`, `QML-AURA`, `QL-GASNet`, `QRS-Capsule`, and Indian Industrial Design `AI-SCOPE 435501-001`) into deterministic visual standards for USPTO (37 C.F.R. § 1.84), Indian Patent Office (Patents Rules, 2003, Rule 15), and VIT IDF-B (`02-IPR-R003`) disclosures.

---

## 1. Two-Pass Hybrid Composition Standard (Zero Garbled AI Text)

Direct inspection of historical filed drawing sheets (`R-IPR0002128P` Form 2 Sheets 1, 4, and 5) exposed severe AI-generated text hallucinations (`"Procpressing"`, `"Contrust Enharcment"`, `"Throsinokhing"`, `"Ampliude Encoding"`, `"Notumory"`, `"Pityuary"`, `"Quantum R-CCN"`, `"Teasture"`, `"Cross Entorpy"`, `"Rigetti,, Rigetti"`). Conversely, the strongest portfolio visuals (`Qvolt_patent.pdf` Figs 1, 7, and 9) pair clean studio hardware imagery with crisp deterministic vector annotations.

**Mandatory Two-Pass Rule:**
1. **Pass 1 (Gemini Base Plate — Text-Free):** Generate photorealistic hardware, exploded CAD assemblies, field workflow scenes, or clean monochrome line foundations via `scripts/patent_image_gen.py` with **ZERO embedded text, letters, numbers, equations, or watermarks**.
2. **Pass 2 (Programmatic Vector Overlay):** Overlay crisp non-crossing straight leader lines and canonical patent reference numerals (`100`–`700`) deterministically via Python (`Matplotlib` / `Pillow` / `SVG`), then visually inspect 100% of outputs via `read_file`.

---

## 2. Curated Patent Presets (`--preset`)

| Preset | Taxonomy Category | Recommended Model & Size | Visual Grammar & Best Use |
|---|---|---|---|
| `diy-hardware-photo` | `structure` | `gemini-nano-banana-2.1`, `16:9`, `2K`/`4K` | Studio engineering photograph of assembled DIY/prototype physical hardware on matte light laboratory surface; clean perimeter whitespace for `100`–`120` callouts. |
| `exploded-cad-assembly` | `structure` | `gemini-nano-banana-2.1`, `16:9`, `2K`/`4K` | Isometric exploded mechanical CAD assembly on pure `#FFFFFF` studio background vertically separating aligned subassemblies (housing, optics, rails, slides, diffusers, PCB/LED). |
| `field-workflow-scene` | `structure` | `gemini-nano-banana-2.1`, `16:9`, `2K` | Realistic documentary scene of rural clinic, point-of-care, or industrial embodiment operation; strictly zero unreadable screen gibberish or real patient identifiers. |
| `mobile-ui-embodiment` | `structure` | `gemini-3-pro-image`, `16:9`, `2K` | Clean flat mobile/edge UI shell zones; keep label slots clean for deterministic programmatic typography (ensures 0% typos and exact India Section 3(i) decision-support disclaimers). |
| `patent-line-drawing` | `mechanism` | `gemini-3-pro-image`, `4:3`, `2K`/`4K` | Formal USPTO §1.84 / IPO Rule 15 pure black (`#000000`) on pure white (`#FFFFFF`) monochrome line drawing with `45°` mechanical cross-hatching, optical/signal paths, and zero color/shading. |

> **Never use Gemini image generation for quantitative data plots (`result` / `audit` charts)!** All accuracy, ablation, reliability, calibration, ROC/PR, latency, and Grad-CAM audit plots MUST be rendered 100% programmatically from frozen JSON/CSV outputs.

---

## 3. Canonical Reference-Numeral Standards (`100`–`700`)

Across the audited portfolio, 10/10 initial IDF-B drafts omitted 3-digit parenthesized numerals, forcing examiners/attorneys to inject them retroactively during office queries (e.g., `R-IPR0004857P` Step 05 `(110)` and `(116)`). Prevent this permanently:

- **Freeze `reference_numerals.json` first**, before generating any figure or drafting specification prose.
- **Allocate even numerals in subsystem hundred-blocks:** `100`s (physical apparatus/optics/sensors), `200`s (acquisition/quality/control loop), `300`s (reconstruction/signal processing), `400`s (analysis/inference/optional quantum module), `500`s (uncertainty/XAI/audit), `600`s (edge runtime/UI/reporting), `700`s (sync/federated/cloud). Even spacing (`102, 104, 106...`) lets patent counsel insert intermediate parts (`103, 105`) without global renumbering.
- **Strict 1:1 Parity:** Every numeral drawn on a figure MUST appear in `Figures Description` and `Description of the invention in detail` with the identical noun phrase; never assign two meanings to one numeral.
- **Exterior Placement & Non-Crossing Leaders:** Place numerals outside contours with straight `0.8–1.0 pt` leader lines (`>= 12 pt` print-equivalent upright sans-serif). Route closed-loop feedback arrows along outer figure margins so no arrow crosses text.

---

## 4. Resolution, Aspect Ratio & Submission Hygiene Gates

Enforced deterministically by `scripts/audit_patent_figures.py` and `patent_pipeline.py`:
- **Minimum Resolution:** `width_px >= 1000` and `height_px >= 600` (target `>= 1600 x 1000` / `2K`–`4K` so Word/PDF conversion never crushes plates to unreadable thumbnails as happened in `R-IPR0002128P` Form 2).
- **Aspect Ratio Bound:** `max(w/h, h/w) <= 4.0` (standard `16:9`, `4:3`, or `3:2`).
- **Zero Exact Duplicates:** Every asset has a unique SHA-256 hash in `figure_registry.json` and DOCX `word/media/`.
- **Perceptual Near-Duplicate Gate:** Pairs with 64-bit dHash distance `<= 6` MUST declare `related_figure_ids` and a `>= 30`-character `distinct_rationale`.
- **Zero Draft/Tool Leakage:** Never embed raw Jupyter stdout (`OrderedDict`, console tables), dark-mode browser widgets, internal tracker IDs (`FIG-001`, `GAP-01`, `CLM-01`) inside visible captions, or banned IDF-B terms (`AI-generated`, `Codex`, `local path`, `.ipynb`, `.csv`).
