from __future__ import annotations

import json
import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


SCRIPT = Path(__file__).with_name("patent_pipeline.py")
SKILL_ROOT = SCRIPT.parents[1]
SPEC = importlib.util.spec_from_file_location("patent_pipeline_under_test", SCRIPT)
assert SPEC and SPEC.loader
PIPELINE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PIPELINE)


class PatentPipelineTests(unittest.TestCase):
    def run_cli(self, *arguments: str, expected: int = 0) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *arguments],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(expected, result.returncode, msg=result.stdout + result.stderr)
        return result

    def test_init_transition_drift_and_reopen(self) -> None:
        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            initialized = self.run_cli(
                "init", "--topic", "Quantum Medical Scheduler", "--workspace", directory,
                "--domain", "quantum medical artificial intelligence", "--jurisdiction", "IN",
            )
            project = Path(initialized.stdout.strip())
            state = json.loads((project / "state/run_state.json").read_text(encoding="utf-8"))
            ids = {task["id"] for task in state["tasks"]}
            self.assertIn("quantum-method-review", ids)
            self.assertIn("clinical-validation-review", ids)
            self.assertIn("india-cri-technical-effect-review", ids)

            duplicate = self.run_cli(
                "init", "--topic", "Quantum Medical Scheduler", "--workspace", directory,
                "--domain", "quantum medical artificial intelligence", expected=2,
            )
            self.assertIn("already exists", duplicate.stderr)

            self.run_cli("start", "--project", str(project), "--task", "intake")
            self.run_cli("complete", "--project", str(project), "--task", "intake")
            state = json.loads((project / "state/run_state.json").read_text(encoding="utf-8"))
            task_status = {task["id"]: task["status"] for task in state["tasks"]}
            self.assertEqual("ready", task_status["source-extraction"])
            self.assertEqual("ready", task_status["template-lock"])

            manifest = json.loads((project / "state/intake_manifest.json").read_text(encoding="utf-8"))
            manifest["known_limitations"].append("self-test drift")
            (project / "state/intake_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            validation = self.run_cli("validate", "--project", str(project), expected=1)
            self.assertIn("output drift", validation.stdout)

            self.run_cli(
                "reopen", "--project", str(project), "--task", "intake",
                "--reason", "input manifest changed",
            )
            state = json.loads((project / "state/run_state.json").read_text(encoding="utf-8"))
            task_status = {task["id"]: task["status"] for task in state["tasks"]}
            self.assertEqual("ready", task_status["intake"])
            self.assertEqual("pending", task_status["source-extraction"])
            self.assertEqual("invalidated", state["release"]["status"])

    def test_release_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            initialized = self.run_cli(
                "init", "--topic", "Fail Closed", "--workspace", directory,
                "--domain", "software", "--jurisdiction", "IN",
            )
            project = initialized.stdout.strip()
            result = self.run_cli("release", "--project", project, expected=2)
            self.assertIn("Release blocked", result.stderr)

    def test_verified_research_handoff_is_imported(self) -> None:
        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            root = Path(directory)
            research = root / "research-project"
            work = research / "work"
            work.mkdir(parents=True)
            artifact_records = []
            for index, name in enumerate(
                ["sources.json", "literature.json", "gaps.json", "ideas.json", "validation.json"],
                start=1,
            ):
                artifact = work / name
                artifact.write_text(json.dumps({"status": "passed", "name": name}), encoding="utf-8")
                artifact_records.append({
                    "id": f"RSC-{index:03d}",
                    "path": f"work/{name}",
                    "sha256": PIPELINE.sha256(artifact),
                })
            manifest = {
                "schema_version": "research-innovation-handoff/1.0",
                "status": "passed",
                "recallable_skill": "$research-innovation-lab-orchestrator",
                "source_inventory": [artifact_records[0]],
                "literature_evidence": [artifact_records[1]],
                "gap_ledger": [artifact_records[2]],
                "idea_portfolio": [artifact_records[3]],
                "validation": {"status": "passed", "artifacts": [artifact_records[4]]},
                "limitations": ["Laboratory evidence requires patent prior-art review."],
                "human_approval": {
                    "decision_id": "DEC-001",
                    "approver": "user",
                    "approved_at": "2026-07-26T00:00:00+00:00",
                    "scope": "research-to-patent-handoff",
                    "reviewed_artifact_hashes": [artifact_records[3]["sha256"]],
                    "verification_method": "explicit-recorded-approval",
                },
                "patent_search_completed": False,
                "claims_drafted": False,
            }
            handoff = work / "research_innovation_manifest.json"
            handoff.write_text(json.dumps(manifest), encoding="utf-8")
            initialized = self.run_cli(
                "init",
                "--topic",
                "Imported Research Concept",
                "--workspace",
                directory,
                "--research-handoff",
                str(handoff),
            )
            project = Path(initialized.stdout.strip())
            state = json.loads((project / "state/run_state.json").read_text(encoding="utf-8"))
            self.assertEqual("verified-and-imported", state["research_handoff"]["status"])
            self.assertEqual(5, len(state["research_handoff"]["artifacts"]))
            self.assertTrue(
                (project / state["research_handoff"]["manifest_path"]).is_file()
            )

    def test_research_handoff_hash_drift_blocks_import(self) -> None:
        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            root = Path(directory)
            work = root / "research-project" / "work"
            work.mkdir(parents=True)
            artifact = work / "evidence.json"
            artifact.write_text('{"status":"passed"}', encoding="utf-8")
            record = {
                "id": "RSC-001",
                "path": "work/evidence.json",
                "sha256": PIPELINE.sha256(artifact),
            }
            manifest = {
                "schema_version": "research-innovation-handoff/1.0",
                "status": "passed",
                "recallable_skill": "$research-innovation-lab-orchestrator",
                "source_inventory": [record],
                "literature_evidence": [record],
                "gap_ledger": [record],
                "idea_portfolio": [record],
                "validation": {"status": "passed", "artifacts": [record]},
                "limitations": ["Patent prior-art review remains required."],
                "human_approval": {
                    "decision_id": "DEC-002",
                    "approver": "user",
                    "approved_at": "2026-07-26T00:00:00+00:00",
                    "scope": "research-to-patent-handoff",
                    "reviewed_artifact_hashes": [record["sha256"]],
                    "verification_method": "explicit-recorded-approval",
                },
                "patent_search_completed": False,
                "claims_drafted": False,
            }
            handoff = work / "research_innovation_manifest.json"
            handoff.write_text(json.dumps(manifest), encoding="utf-8")
            artifact.write_text('{"status":"changed"}', encoding="utf-8")
            result = self.run_cli(
                "init",
                "--topic",
                "Drifted Research Concept",
                "--workspace",
                directory,
                "--research-handoff",
                str(handoff),
                expected=2,
            )
            self.assertIn("hash drift", result.stderr)

    def test_local_patent_waiver_is_disabled(self) -> None:
        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            initialized = self.run_cli(
                "init", "--topic", "No Local Waivers", "--workspace", directory
            )
            result = self.run_cli(
                "waive",
                "--project",
                initialized.stdout.strip(),
                "--rule",
                "render-pass",
                "--reason",
                "test bypass",
                "--approved-by",
                "owner",
                expected=2,
            )
            self.assertIn("waivers are disabled", result.stderr)

    def test_runtime_specialist_registration(self) -> None:
        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            initialized = self.run_cli("init", "--topic", "Sensor Network", "--workspace", directory)
            project = initialized.stdout.strip()
            added = self.run_cli(
                "add-specialist", "--project", project, "--id", "embedded-safety-review",
                "--owner", "embedded-safety-reviewer", "--after", "invention-architecture",
                "--before", "validation-design",
                "--output", "analysis/embedded_safety_review.md",
                "--gate", "Timing, failure, and interface safety are reviewed.",
            )
            self.assertEqual("embedded-safety-review", added.stdout.strip())
            state = json.loads((Path(project) / "state/run_state.json").read_text(encoding="utf-8"))
            tasks = {task["id"]: task for task in state["tasks"]}
            self.assertIn("embedded-safety-review", tasks)
            self.assertIn("embedded-safety-review", tasks["validation-design"]["depends_on"])

    def test_generic_idf_profile_is_fixed(self) -> None:
        profile = json.loads(
            (SKILL_ROOT / "references/template_profiles/generic_idf.json").read_text(encoding="utf-8")
        )
        self.assertEqual("INVENTION DISCLOSURE FORM", profile["header_line"])
        self.assertEqual([3, 3], [profile["metadata_table"]["rows"], profile["metadata_table"]["columns"]])
        self.assertIn("Workflow of the invention", profile["required_section_order"])
        self.assertEqual("Patent / Publication / Date (link)", profile["prior_art_columns"][0])
        self.assertEqual(4, profile["trl_table"]["default_level"])
        self.assertEqual(
            "--------------------------END OF THE DOCUMENT--------------------------",
            profile["end_marker"],
        )

    def test_docx_package_scanner_detects_hidden_workflow_data(self) -> None:
        from docx import Document

        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            source = Path(directory) / "source.docx"
            modified = Path(directory) / "modified.docx"
            document = Document()
            document.add_paragraph(r"C:\Users\example\work\validation.ipynb")
            document.save(source)
            with zipfile.ZipFile(source) as original, zipfile.ZipFile(modified, "w") as target:
                for info in original.infolist():
                    data = original.read(info.filename)
                    if info.filename == "word/document.xml":
                        data = data.replace(b"<w:body>", b"<w:body><w:ins w:id=\"1\"></w:ins>")
                    target.writestr(info, data)
            package_text, flags = PIPELINE.docx_package_text_and_flags(modified)
            self.assertTrue(any("tracked revisions" in flag for flag in flags))
            self.assertTrue(any(re.search(pattern, package_text, flags=re.IGNORECASE) for pattern in PIPELINE.FINAL_TEXT_BLOCKLIST))

    def test_docx_package_scanner_blocks_active_and_external_content(self) -> None:
        from docx import Document

        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            source = Path(directory) / "source.docx"
            modified = Path(directory) / "modified.docx"
            document = Document()
            document.add_paragraph("Safe text")
            document.save(source)
            with zipfile.ZipFile(source) as original, zipfile.ZipFile(modified, "w") as target:
                for info in original.infolist():
                    data = original.read(info.filename)
                    if info.filename == "word/_rels/document.xml.rels":
                        data = data.replace(
                            b"</Relationships>",
                            b'<Relationship Id="rExternal" Type="http://example/type" '
                            b'Target="https://example.invalid/template" TargetMode="External"/>'
                            b"</Relationships>",
                        )
                    target.writestr(info, data)
                target.writestr("word/vbaProject.bin", b"not-a-real-macro")
            _, flags = PIPELINE.docx_package_text_and_flags(modified)
            self.assertTrue(any("external OOXML relationship" in flag for flag in flags))
            self.assertTrue(any("active or embedded package" in flag for flag in flags))

    def test_docx_package_scanner_allows_hyperlinks_and_inside_border_tags(self) -> None:
        from docx import Document
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            source = Path(directory) / "source.docx"
            document = Document()
            document.add_table(rows=1, cols=1)
            paragraph = document.add_paragraph("Primary source")
            relationship_id = document.part.relate_to(
                "https://doi.org/10.1000/example",
                "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                is_external=True,
            )
            hyperlink = OxmlElement("w:hyperlink")
            hyperlink.set(qn("r:id"), relationship_id)
            paragraph._p.append(hyperlink)
            document.save(source)

            _, flags = PIPELINE.docx_package_text_and_flags(source)
            self.assertFalse(any("tracked revisions" in flag for flag in flags))
            self.assertFalse(any("external OOXML relationship" in flag for flag in flags))

    def test_extract_docx_text_includes_header_and_footer(self) -> None:
        from docx import Document

        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            source = Path(directory) / "source.docx"
            document = Document()
            document.sections[0].header.paragraphs[0].text = "INVENTION DISCLOSURE FORM"
            document.sections[0].footer.paragraphs[0].text = "controlled footer"
            document.add_paragraph("body")
            document.save(source)

            text, _, _, _ = PIPELINE.extract_docx_text(source)
            self.assertIn("INVENTION DISCLOSURE FORM", text)
            self.assertIn("controlled footer", text)

    def test_sensitive_support_artifact_scanner_blocks_credentials(self) -> None:
        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            artifact = Path(directory) / "execution_report.json"
            artifact.write_text(
                json.dumps({"client_secret": "<REDACTED>"}),
                encoding="utf-8",
            )
            flags = PIPELINE.sensitive_artifact_flags(artifact)
            self.assertIn("credential assignment", flags)

    def test_perceptual_duplicate_hash(self) -> None:
        from PIL import Image

        with tempfile.TemporaryDirectory(prefix="patent-pipeline-") as directory:
            first = Path(directory) / "first.png"
            second = Path(directory) / "second.png"
            image = Image.new("RGB", (1200, 800), "white")
            image.save(first)
            image.save(second)
            left = PIPELINE.image_dhash(first)
            right = PIPELINE.image_dhash(second)
            self.assertIsNotNone(left)
            self.assertEqual(0, PIPELINE.hamming_distance(left, right))


if __name__ == "__main__":
    unittest.main()
