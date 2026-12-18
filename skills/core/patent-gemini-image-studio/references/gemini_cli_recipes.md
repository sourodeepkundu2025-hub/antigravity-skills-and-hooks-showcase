# Gemini API CLI Recipes for Patent Embodiment Generation

All recipes route through `scripts/patent_image_gen.py` with `$env:PYTHONDONTWRITEBYTECODE="1"` and `python -B` so fail-closed journal-exclusion guards, secret redaction, and atomic SHA-256 provenance manifests are enforced automatically.

---

## 1. Prerequisites & Credential Hygiene

Check `gemini-api` binary and active credential source before live generation:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
gemini-api --version
gemini-api whoami -o json
```

- **Auth trap (from `gemini-api-cli`):** An exported `GEMINI_API_KEY` overrides credentials saved in the OS keychain or `~/.config/gemini-api/config.yaml`. Run `gemini-api whoami` to verify which project is billed.
- **Zero secret echoing:** Never pass raw keys on shared logs; `patent_image_gen.py` automatically scrubs `AIza...`, `GEMINI_API_KEY`, and `Bearer` tokens from stdout, stderr, and provenance manifests.
- **Offline dry-run mode:** `--dry-run` works offline even when `gemini-api` is not installed or no API key is configured, emitting the exact redacted CLI invocation and provenance record.

---

## 2. Preset Recipes (PowerShell, Windows `python -B`)

Set convenience variables for the scripts:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
$GEN = "${PLUGIN_ROOT}\skills\patent-gemini-image-studio\scripts\patent_image_gen.py"
$AUDIT = "${PLUGIN_ROOT}\skills\patent-gemini-image-studio\scripts\audit_patent_figures.py"
```

### Recipe A — DIY Hardware Studio Embodiment (`diy-hardware-photo`)

```powershell
python -B $GEN `
  --target-class patent `
  --preset diy-hardware-photo `
  --model gemini-nano-banana-2.1 `
  --aspect-ratio 16:9 `
  --image-size 2K `
  --numerals-json .\figures_patent\reference_numerals.json `
  --numeral 102 --numeral 106 --numeral 108 --numeral 110 --numeral 112 --numeral 114 --numeral 116 --numeral 118 `
  --figure-id PAT_FIG_01 `
  --prompt "Assembled matte-black 3D-printed smartphone computational microscopy stand clipped to a modern smartphone, finite-conjugate optical lens adapter with knurled Z-focus collar, spring-loaded glass blood-smear slide on X-Y rail stage, frosted acrylic condenser diffuser, and compact underside USB-C LED trans-illumination pod" `
  --out .\figures_patent\realistic\PAT_FIG_01_diy_holder_assembled_raw.png `
  --manifest .\figures_patent\gemini_cli_repro_manifest.json
```

*(Append `--dry-run --json` first to verify guardrails and preview the redacted `gemini-api image` command offline.)*

### Recipe B — Isometric Exploded Mechanical CAD Assembly (`exploded-cad-assembly`)

```powershell
python -B $GEN `
  --target-class patent `
  --preset exploded-cad-assembly `
  --model gemini-nano-banana-2.1 `
  --aspect-ratio 16:9 `
  --image-size 4K `
  --figure-id PAT_FIG_02 `
  --prompt "Vertical isometric exploded mechanical assembly separating from top to bottom: smartphone rear camera unit, spring-clamp matte polymer chassis, threaded objective lens housing, micrometer focus ring, 75x25 mm biological glass slide, magnetic X-Y stage, frosted diffuser plate, programmable LED array board, and compact USB-C microcontroller driver PCB" `
  --out .\figures_patent\realistic\PAT_FIG_02_exploded_hardware_assembly_raw.png `
  --manifest .\figures_patent\gemini_cli_repro_manifest.json
```

### Recipe C — Multi-Turn Reference Chaining (`-i` + `--previous-interaction-id`)

Maintain exact physical hardware appearance when rendering the rural field scene (`field-workflow-scene`) from the approved assembled prototype (`PAT_FIG_01`):

```powershell
python -B $GEN `
  --target-class patent `
  --preset field-workflow-scene `
  --model gemini-nano-banana-2.1 `
  --aspect-ratio 16:9 `
  --image-size 2K `
  -i .\figures_patent\realistic\PAT_FIG_01_diy_holder_assembled_raw.png `
  --previous-interaction-id "<response_id_from_PAT_FIG_01>" `
  --figure-id PAT_FIG_03 `
  --prompt "Trained healthcare technician in an Indian rural Primary Health Centre operating the exact same portable matte-black smartphone microscopy stand on a tidy bright clinic desk with a glass blood smear slide inserted, illustrating offline point-of-care acquisition workflow" `
  --out .\figures_patent\realistic\PAT_FIG_03_rural_phc_field_workflow.png `
  --manifest .\figures_patent\gemini_cli_repro_manifest.json
```

### Recipe D — Mobile UI Embodiment Base (`mobile-ui-embodiment`)

```powershell
python -B $GEN `
  --target-class patent `
  --preset mobile-ui-embodiment `
  --model gemini-3-pro-image `
  --aspect-ratio 16:9 `
  --image-size 2K `
  --figure-id PAT_FIG_04 `
  --prompt "Three aligned minimalist white-background smartphone device frames laid out side by side showing empty high-contrast clinical software layout zones for acquisition telemetry, split-screen microscopy enhancement view, and structured uncertainty decision-support card" `
  --out .\figures_patent\realistic\PAT_FIG_04_mobile_ui_shell_raw.png `
  --manifest .\figures_patent\gemini_cli_repro_manifest.json
```

*(Always render exact UI strings, numeric metrics, and clinical disclaimers programmatically in Pass 2 so zero typos occur.)*

### Recipe E — Formal USPTO/IPO B&W Line Drawing (`patent-line-drawing`)

```powershell
python -B $GEN `
  --target-class patent `
  --preset patent-line-drawing `
  --model gemini-3-pro-image `
  --aspect-ratio 4:3 `
  --image-size 2K `
  --figure-id PAT_FIG_05 `
  --prompt "Cross-sectional orthographic apparatus view showing vertical optical ray path from lower PWM LED emitter upward through frosted condenser diffuser, 75x25 mm glass specimen slide on X-Y stage, objective lens doublet in threaded Z-focus collar, into upper smartphone CMOS camera sensor with side electrical feedback bus to microcontroller" `
  --out .\figures_patent\realistic\PAT_FIG_05_patent_line_drawing_raw.png `
  --manifest .\figures_patent\gemini_cli_repro_manifest.json
```

---

## 3. Post-Generation Deterministic Audit

After overlaying crisp vector reference numerals (`100`–`700`) and updating `figure_registry.json`, run the deterministic auditor (including cross-checking any sibling `journal_sota/` folder for zero leaked hashes):

```powershell
python -B $AUDIT `
  --registry .\patent_project\figures\figure_registry.json `
  --figures-dir .\figures_patent `
  --project-root .\patent_project `
  --manifest .\figures_patent\gemini_cli_repro_manifest.json `
  --scan-journal-dir .\journal_sota `
  --require-taxonomy-minimums `
  --out .\qa\patent_figure_audit.json
```
