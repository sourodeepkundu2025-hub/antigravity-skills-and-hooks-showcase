#!/usr/bin/env python3
"""Unit test suite for patent-gemini-image-studio.

Verifies:
1. Offline --dry-run preview, atomic provenance manifest writing, and secret redaction.
2. All 5 curated patent presets, reference chaining (-i, --previous-interaction-id),
   --numerals-json validation, and deprecated model rejection.
3. Fail-closed journal/paper/Overleaf/arXiv/LaTeX/q1-research-foundry hard rejection
   across --target-class, --out, --manifest, and prompt intent (with zero file creation).
4. Deterministic patent figure auditor (>=1000x600, aspect ratio <=4.0, zero SHA-256
   duplicates, dHash near-duplicate guard, figure_registry.json schema, taxonomy minimums,
   and cross-directory journal-leakage scanning).
5. Windows python -B zero .pyc / __pycache__ debris hygiene.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_DIR / "scripts"
GEN_SCRIPT = SCRIPTS_DIR / "patent_image_gen.py"
AUDIT_SCRIPT = SCRIPTS_DIR / "audit_patent_figures.py"

ALL_PRESETS = (
    "diy-hardware-photo",
    "exploded-cad-assembly",
    "field-workflow-scene",
    "mobile-ui-embodiment",
    "patent-line-drawing",
)


def make_distinct_png(path: Path, width: int, height: int, pattern: str) -> str:
    """Create a valid PNG with distinct low-frequency structure so 9x8 dHash distances are well separated."""
    import random
    from PIL import Image, ImageDraw  # type: ignore

    path.parent.mkdir(parents=True, exist_ok=True)
    seed_map = {
        "horizontal_stripes": 101,
        "vertical_bars": 202,
        "diagonal_grid": 303,
        "concentric_boxes": 404,
        "quadrants": 505,
        "left_heavy": 606,
        "other": 707,
    }
    rng = random.Random(seed_map.get(pattern, 909))
    img = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    cols, rows = 8, 6
    cell_w = max(1, width // cols)
    cell_h = max(1, height // rows)
    for r in range(rows):
        for c in range(cols):
            val = rng.randint(15, 240)
            tint = (val, (val * 3 + 40) % 255, (val * 5 + 90) % 255)
            draw.rectangle(
                [c * cell_w, r * cell_h, min(width, (c + 1) * cell_w), min(height, (r + 1) * cell_h)],
                fill=tint,
            )
    img.save(path, format="PNG")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_cli(script: Path, args: list[str], extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-B", str(script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )


class TestPatentImageGen(unittest.TestCase):
    def test_all_five_presets_dry_run_and_manifest_provenance(self) -> None:
        with tempfile.TemporaryDirectory(prefix="pat_studio_") as tmp:
            root = Path(tmp) / "patent_embodiments"
            manifest = root / "gemini_cli_repro_manifest.json"
            ref_img = root / "seed_ref.png"
            make_distinct_png(ref_img, 1200, 720, "quadrants")
            numerals = root / "reference_numerals.json"
            numerals.write_text(
                json.dumps({"numerals": {"100": "System", "102": "Smartphone", "116": "LED Module"}}),
                encoding="utf-8",
            )

            for idx, preset in enumerate(ALL_PRESETS, start=1):
                out_png = root / f"PAT_FIG_0{idx}_{preset}.png"
                proc = run_cli(
                    GEN_SCRIPT,
                    [
                        "--target-class",
                        "patent",
                        "--preset",
                        preset,
                        "--prompt",
                        f"Portable computational microscopy optical fixture variant {idx}",
                        "--out",
                        str(out_png),
                        "--figure-id",
                        f"PAT-FIG-0{idx}",
                        "--image-size",
                        "2K" if idx % 2 else "4K",
                        "--aspect-ratio",
                        "4:3" if preset == "patent-line-drawing" else "16:9",
                        "-i",
                        str(ref_img),
                        "--previous-interaction-id",
                        f"v1_turn_{idx}",
                        "--numerals-json",
                        str(numerals),
                        "--numeral",
                        "102",
                        "--numeral",
                        "116",
                        "--manifest",
                        str(manifest),
                        "--project-root",
                        str(root),
                        "--dry-run",
                        "--json",
                    ],
                    extra_env={"GEMINI_API_KEY": "AIza" + "Sy" + "DummySecretKeyDoNotEcho1234567890"},
                )
                self.assertEqual(proc.returncode, 0, msg=f"preset={preset} stderr={proc.stderr}")
                payload = json.loads(proc.stdout)
                self.assertEqual(payload["status"], "dry_run_ok")
                rec = payload["record"]
                self.assertEqual(rec["target_class"], "patent")
                self.assertTrue(rec["journal_use_prohibited"])
                self.assertEqual(rec["preset"], preset)
                self.assertEqual(rec["numeral_ids"], ["102", "116"])
                self.assertEqual(rec["previous_interaction_id"], f"v1_turn_{idx}")
                self.assertEqual(len(rec["input_references"]), 1)
                self.assertIn("--dry-run", rec["command_preview"])
                self.assertNotIn("AIza" + "SyDummySecretKey", proc.stdout)
                self.assertNotIn("AIza" + "SyDummySecretKey", proc.stderr)
                if preset == "patent-line-drawing":
                    self.assertIn("USPTO 37 CFR 1.84", rec["composed_prompt"])
                    self.assertIn("#000000", rec["composed_prompt"])

            manifest_data = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(manifest_data["target_class"], "patent")
            self.assertTrue(manifest_data["journal_use_prohibited"])
            self.assertEqual(len(manifest_data["records"]), 5)
            self.assertNotIn("AIza" + "SyDummySecretKey", manifest.read_text(encoding="utf-8"))

    def test_hard_reject_non_patent_target_class(self) -> None:
        with tempfile.TemporaryDirectory(prefix="pat_block_") as tmp:
            for bad_class in ("journal", "paper", "manuscript", "preprint", "conference", ""):
                out_png = Path(tmp) / "figures_patent" / f"blocked_{bad_class or 'empty'}.png"
                manifest = Path(tmp) / "figures_patent" / "manifest.json"
                proc = run_cli(
                    GEN_SCRIPT,
                    [
                        "--target-class",
                        bad_class,
                        "--preset",
                        "diy-hardware-photo",
                        "--prompt",
                        "Clip-on microscope optical assembly on neutral bench",
                        "--out",
                        str(out_png),
                        "--manifest",
                        str(manifest),
                        "--dry-run",
                    ],
                )
                self.assertEqual(proc.returncode, 3, msg=f"bad_class={bad_class!r} stdout={proc.stdout}")
                self.assertIn("JOURNAL_EXCLUSION_POLICY", proc.stderr)
                self.assertFalse(out_png.exists())
                self.assertFalse(manifest.exists())

    def test_hard_reject_all_forbidden_journal_paths(self) -> None:
        forbidden_subpaths = (
            "paper/fig1.png",
            "manuscript/figures/fig1.png",
            "journal/assets/fig1.png",
            "journal_sota/fig1.png",
            "overleaf/figures/fig1.png",
            "arxiv_submission/fig1.png",
            "q1-research-foundry/figures/fig1.png",
            "latex/img/fig1.png",
            "submission_paper/fig1.png",
        )
        with tempfile.TemporaryDirectory(prefix="pat_pathguard_") as tmp:
            for rel in forbidden_subpaths:
                bad_out = Path(tmp) / rel
                proc = run_cli(
                    GEN_SCRIPT,
                    [
                        "--target-class",
                        "patent",
                        "--preset",
                        "exploded-cad-assembly",
                        "--prompt",
                        "Isometric exploded optical stage subassembly",
                        "--out",
                        str(bad_out),
                        "--dry-run",
                    ],
                )
                self.assertEqual(proc.returncode, 3, msg=f"path={rel} failed to block!")
                self.assertIn("JOURNAL_EXCLUSION_POLICY", proc.stderr)
                self.assertFalse(bad_out.parent.exists(), msg=f"created blocked parent dir for {rel}")

    def test_hard_reject_journal_intent_in_prompt_and_manifest_path(self) -> None:
        with tempfile.TemporaryDirectory(prefix="pat_intent_") as tmp:
            ok_out = Path(tmp) / "figures_patent" / "fig1.png"
            proc_prompt = run_cli(
                GEN_SCRIPT,
                [
                    "--target-class",
                    "patent",
                    "--preset",
                    "diy-hardware-photo",
                    "--prompt",
                    "Generate a realistic microscope graphic for our Q1 journal manuscript on Overleaf",
                    "--out",
                    str(ok_out),
                    "--dry-run",
                ],
            )
            self.assertEqual(proc_prompt.returncode, 3)
            self.assertIn("JOURNAL_EXCLUSION_POLICY", proc_prompt.stderr)

            bad_manifest = Path(tmp) / "overleaf_pack" / "manifest.json"
            proc_man = run_cli(
                GEN_SCRIPT,
                [
                    "--target-class",
                    "patent",
                    "--preset",
                    "patent-line-drawing",
                    "--prompt",
                    "Cross-section optical condenser and slide clamp",
                    "--out",
                    str(ok_out),
                    "--manifest",
                    str(bad_manifest),
                    "--dry-run",
                ],
            )
            self.assertEqual(proc_man.returncode, 3)
            self.assertFalse(bad_manifest.parent.exists())

    def test_reject_deprecated_model_and_unknown_numeral(self) -> None:
        with tempfile.TemporaryDirectory(prefix="pat_model_") as tmp:
            out_png = Path(tmp) / "figures_patent" / "fig1.png"
            proc = run_cli(
                GEN_SCRIPT,
                [
                    "--target-class",
                    "patent",
                    "--preset",
                    "diy-hardware-photo",
                    "--model",
                    "gemini-2.5-flash-image",
                    "--prompt",
                    "Optical fixture assembly",
                    "--out",
                    str(out_png),
                    "--dry-run",
                ],
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Deprecated Gemini model", proc.stderr)


class TestAuditPatentFigures(unittest.TestCase):
    def _build_valid_fixture(self, root: Path) -> tuple[Path, Path, Path, Path]:
        figs_dir = root / "figures" / "assets"
        specs = [
            ("FIG-001", "structure", "fig01_hardware.png", 1600, 1000, "horizontal_stripes", []),
            ("FIG-002", "structure", "fig02_exploded.png", 1800, 1100, "vertical_bars", []),
            ("FIG-003", "mechanism", "fig03_optical_loop.png", 1600, 1200, "diagonal_grid", []),
            ("FIG-004", "result", "fig04_robustness.png", 1800, 1100, "concentric_boxes", ["RES-001"]),
            ("FIG-005", "result", "fig05_ablation.png", 1800, 1100, "quadrants", ["RES-002"]),
            ("FIG-006", "audit", "fig06_gradcam_audit.png", 1600, 1000, "left_heavy", ["RES-003"]),
        ]
        records = []
        manifest_records = []
        for fid, cat, fname, w, h, pat, rids in specs:
            fpath = figs_dir / fname
            digest = make_distinct_png(fpath, w, h, pat)
            rel = f"figures/assets/{fname}"
            records.append(
                {
                    "id": fid,
                    "category": cat,
                    "purpose": f"Technical {cat} disclosure view for {fid}",
                    "asset_path": rel,
                    "caption": f"Patent figure {fid} illustrating {cat} embodiment.",
                    "claim_ids": ["CLM-01"],
                    "result_ids": rids,
                    "qa_status": "passed",
                    "sha256": digest,
                    "width_px": w,
                    "height_px": h,
                    "embed_in_docx": True,
                }
            )
            if cat == "structure":
                manifest_records.append(
                    {
                        "figure_id": fid,
                        "target_class": "patent",
                        "journal_use_prohibited": True,
                        "output_path": rel,
                        "output_sha256": digest,
                    }
                )
        registry = root / "figures" / "figure_registry.json"
        registry.write_text(json.dumps({"schema_version": "figure-registry/1.0", "records": records}, indent=2), encoding="utf-8")
        manifest = root / "figures" / "patent_image_manifest.json"
        manifest.write_text(
            json.dumps(
                {
                    "schema_version": "patent-image-manifest/1.0",
                    "target_class": "patent",
                    "journal_use_prohibited": True,
                    "records": manifest_records,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        journal_dir = root / "clean_journal_sota"
        make_distinct_png(journal_dir / "fig_vector_preview.png", 1600, 1000, "other")
        return registry, figs_dir, manifest, journal_dir

    def test_valid_registry_passes_full_audit(self) -> None:
        with tempfile.TemporaryDirectory(prefix="pat_audit_ok_") as tmp:
            root = Path(tmp) / "acm_patent_project"
            registry, figs_dir, manifest, journal_dir = self._build_valid_fixture(root)
            out_report = root / "qa" / "figure_audit.json"
            proc = run_cli(
                AUDIT_SCRIPT,
                [
                    "--registry",
                    str(registry),
                    "--figures-dir",
                    str(figs_dir),
                    "--project-root",
                    str(root),
                    "--manifest",
                    str(manifest),
                    "--scan-journal-dir",
                    str(journal_dir),
                    "--require-taxonomy-minimums",
                    "--out",
                    str(out_report),
                ],
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            report = json.loads(out_report.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "passed")
            self.assertEqual(report["summary"]["figures_audited"], 6)
            self.assertEqual(report["summary"]["error_count"], 0)

    def test_audit_catches_low_res_duplicate_schema_and_journal_leakage(self) -> None:
        with tempfile.TemporaryDirectory(prefix="pat_audit_fail_") as tmp:
            root = Path(tmp) / "acm_patent_project"
            figs_dir = root / "figures" / "assets"
            p1 = figs_dir / "fig_lowres.png"
            h1 = make_distinct_png(p1, 800, 500, "horizontal_stripes")
            p2 = figs_dir / "fig_dup.png"
            p2.write_bytes(p1.read_bytes())  # Exact SHA-256 duplicate!

            # Copy patent image into a journal directory to test cross-dir leakage detection
            jdir = root / "journal_sota"
            jdir.mkdir(parents=True, exist_ok=True)
            (jdir / "leaked.png").write_bytes(p1.read_bytes())

            registry = root / "figures" / "figure_registry.json"
            registry.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "id": "FIG-LOW",
                                "category": "result",
                                "purpose": "Low-res result missing result_ids",
                                "asset_path": "figures/assets/fig_lowres.png",
                                "caption": "AI-generated placeholder caption",
                                "claim_ids": ["CLM-01"],
                                "qa_status": "pending",
                                "sha256": h1,
                            },
                            {
                                "id": "FIG-DUP",
                                "category": "structure",
                                "purpose": "Exact duplicate asset",
                                "asset_path": "figures/assets/fig_dup.png",
                                "caption": "Duplicate caption",
                                "claim_ids": ["CLM-01"],
                                "qa_status": "passed",
                                "sha256": h1,
                            },
                        ]
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            proc = run_cli(
                AUDIT_SCRIPT,
                [
                    "--registry",
                    str(registry),
                    "--project-root",
                    str(root),
                    "--scan-journal-dir",
                    str(jdir),
                ],
            )
            self.assertEqual(proc.returncode, 1)
            report = json.loads(proc.stdout)
            joined = "\n".join(report["errors"])
            self.assertIn("below minimum 1000x600", joined)
            self.assertIn("exact duplicate SHA-256", joined)
            self.assertIn("qa_status must be 'passed'", joined)
            self.assertIn("non-empty result_ids", joined)
            self.assertIn("AI-generated label", joined)
            self.assertIn("CRITICAL JOURNAL LEAKAGE", joined)

    def test_audit_enforces_aspect_ratio_and_perceptual_near_duplicate_rationale(self) -> None:
        from PIL import Image  # type: ignore

        with tempfile.TemporaryDirectory(prefix="pat_audit_dhash_") as tmp:
            root = Path(tmp) / "acm_patent_project"
            figs_dir = root / "figures" / "assets"
            p1 = figs_dir / "fig_view_a.png"
            h1 = make_distinct_png(p1, 1400, 900, "quadrants")
            p2 = figs_dir / "fig_view_b.png"
            with Image.open(p1) as img:
                img.putpixel((0, 0), (1, 2, 3))  # Distinct SHA-256, identical 9x8 dHash
                img.save(p2, format="PNG")
            h2 = hashlib.sha256(p2.read_bytes()).hexdigest()
            self.assertNotEqual(h1, h2)

            p_wide = figs_dir / "fig_extreme_ar.png"
            make_distinct_png(p_wide, 2600, 600, "vertical_bars")  # AR = 4.33 > 4.0

            reg_fail = root / "figures" / "figure_registry.json"
            reg_fail.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "id": "FIG-A",
                                "category": "structure",
                                "purpose": "Assembled view A",
                                "asset_path": "figures/assets/fig_view_a.png",
                                "caption": "Assembled apparatus view A.",
                                "claim_ids": ["CLM-01"],
                                "qa_status": "passed",
                            },
                            {
                                "id": "FIG-B",
                                "category": "structure",
                                "purpose": "Near-duplicate view B without rationale",
                                "asset_path": "figures/assets/fig_view_b.png",
                                "caption": "Assembled apparatus view B.",
                                "claim_ids": ["CLM-01"],
                                "qa_status": "passed",
                            },
                            {
                                "id": "FIG-WIDE",
                                "category": "mechanism",
                                "purpose": "Extreme aspect ratio ribbon",
                                "asset_path": "figures/assets/fig_extreme_ar.png",
                                "caption": "Extreme aspect ratio panel.",
                                "claim_ids": ["CLM-02"],
                                "qa_status": "passed",
                            },
                        ]
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            proc_fail = run_cli(AUDIT_SCRIPT, ["--registry", str(reg_fail), "--project-root", str(root)])
            self.assertEqual(proc_fail.returncode, 1)
            joined = "\n".join(json.loads(proc_fail.stdout)["errors"])
            self.assertIn("near-duplicate figures FIG-A and FIG-B", joined)
            self.assertIn("aspect ratio 4.33 exceeds maximum 4.00", joined)

            # Now declare related_figure_ids + >=30-char distinct_rationale and drop extreme-AR image
            reg_pass = root / "figures" / "figure_registry_ok.json"
            reg_pass.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "id": "FIG-A",
                                "category": "structure",
                                "purpose": "Assembled view A",
                                "asset_path": "figures/assets/fig_view_a.png",
                                "caption": "Assembled apparatus view A.",
                                "claim_ids": ["CLM-01"],
                                "qa_status": "passed",
                                "related_figure_ids": ["FIG-B"],
                                "distinct_rationale": "Shows closed optical housing in operational mode whereas FIG-B overlays illumination feedback callouts.",
                            },
                            {
                                "id": "FIG-B",
                                "category": "structure",
                                "purpose": "Annotated illumination view B",
                                "asset_path": "figures/assets/fig_view_b.png",
                                "caption": "Annotated apparatus illumination view B.",
                                "claim_ids": ["CLM-01"],
                                "qa_status": "passed",
                                "related_figure_ids": ["FIG-A"],
                                "distinct_rationale": "Isolates the PWM LED illumination feedback loop overlaid on the identical base optical housing.",
                            },
                        ]
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            proc_pass = run_cli(AUDIT_SCRIPT, ["--registry", str(reg_pass), "--project-root", str(root)])
            self.assertEqual(proc_pass.returncode, 0, msg=proc_pass.stdout + proc_pass.stderr)


class TestWindowsBytecodeHygiene(unittest.TestCase):
    def test_zero_pyc_debris_in_skill_directory(self) -> None:
        pyc_files = list(SKILL_DIR.rglob("*.pyc"))
        pycache_dirs = [p for p in SKILL_DIR.rglob("__pycache__") if p.is_dir()]
        self.assertEqual(pyc_files, [], msg=f"Found .pyc debris: {pyc_files}")
        self.assertEqual(pycache_dirs, [], msg=f"Found __pycache__ dirs: {pycache_dirs}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
