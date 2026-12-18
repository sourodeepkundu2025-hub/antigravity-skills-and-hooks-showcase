from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SKILL_ROOT = Path(__file__).resolve().parents[1]
REFERENCES = SKILL_ROOT / "references"
CONTRACT_PATH = REFERENCES / "pipeline_contract.json"
STATE_REL = Path("state/run_state.json")

FINAL_TEXT_BLOCKLIST = [
    r"\bAI[- ]generated\b",
    r"\bcode[- ]generated\b",
    r"\bCodex\b",
    r"\bnotebook assets?\b",
    r"\bsource[- ]reported\b",
    r"\bpaper[- ]reported\b",
    r"\blocal path\b",
    r"file://",
    r"[A-Za-z]:\\Users\\",
    r"\.ipynb\b",
    r"\.csv\b",
]

OVERCLAIM_BLOCKLIST = [
    r"\bfirst ever\b",
    r"\bno prior art exists\b",
    r"\bclinically proven\b",
    r"\bfully validated\b",
    r"\bdeployment[- ]ready\b",
    r"\bguaranteed\b",
]


class PipelineError(RuntimeError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "patent-project"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PipelineError(f"Cannot read valid JSON: {path}: {exc}") from exc


def write_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    temp.replace(path)


def append_event(project: Path, event: dict[str, Any]) -> None:
    event_path = project / "state/events.jsonl"
    event_path.parent.mkdir(parents=True, exist_ok=True)
    event = {"timestamp": now(), **event}
    with event_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=True) + "\n")


def project_path(value: str) -> Path:
    project = Path(value).expanduser().resolve()
    if not (project / STATE_REL).is_file():
        raise PipelineError(f"Not a patent pipeline project: {project}")
    return project


def state_for(project: Path) -> dict[str, Any]:
    return read_json(project / STATE_REL)


def save_state(project: Path, state: dict[str, Any]) -> None:
    state["updated_at"] = now()
    write_json_atomic(project / STATE_REL, state)


def frozen_contract(project: Path) -> dict[str, Any]:
    return read_json(project / "state/frozen_contract.json")


def ensure_relative(project: Path, rel: str) -> Path:
    candidate = (project / rel).resolve()
    try:
        candidate.relative_to(project.resolve())
    except ValueError as exc:
        raise PipelineError(f"Path escapes project root: {rel}") from exc
    return candidate


def ensure_under_root(root: Path, rel: str) -> Path:
    relative = Path(rel)
    if relative.is_absolute():
        raise PipelineError(f"Research handoff path must be relative: {rel}")
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise PipelineError(f"Research handoff path escapes its project: {rel}") from exc
    return candidate


def validate_research_handoff(path: Path) -> tuple[dict[str, Any], Path, list[dict[str, str]]]:
    manifest_path = path.expanduser().resolve()
    if not manifest_path.is_file():
        raise PipelineError(f"Research handoff manifest does not exist: {manifest_path}")
    payload = read_json(manifest_path)
    required = {
        "schema_version",
        "status",
        "recallable_skill",
        "source_inventory",
        "literature_evidence",
        "gap_ledger",
        "idea_portfolio",
        "validation",
        "limitations",
        "human_approval",
        "patent_search_completed",
        "claims_drafted",
    }
    unknown = set(payload) - required
    missing = required - set(payload)
    if missing:
        raise PipelineError("Research handoff missing fields: " + ", ".join(sorted(missing)))
    if unknown:
        raise PipelineError("Research handoff contains unknown fields: " + ", ".join(sorted(unknown)))
    expected = {
        "schema_version": "research-innovation-handoff/1.0",
        "status": "passed",
        "recallable_skill": "$research-innovation-lab-orchestrator",
        "patent_search_completed": False,
        "claims_drafted": False,
    }
    for field, value in expected.items():
        if payload.get(field) != value:
            raise PipelineError(f"Research handoff expected {field}={value!r}")
    approval = payload.get("human_approval")
    if not isinstance(approval, dict):
        raise PipelineError("Research handoff human_approval must be an object")
    approval_required = {
        "decision_id",
        "approver",
        "approved_at",
        "scope",
        "reviewed_artifact_hashes",
        "verification_method",
    }
    if set(approval) != approval_required:
        raise PipelineError("Research handoff human_approval fields do not match the contract")
    if approval.get("scope") != "research-to-patent-handoff":
        raise PipelineError("Research handoff approval has the wrong scope")
    if approval.get("verification_method") != "explicit-recorded-approval":
        raise PipelineError("Research handoff approval method is not accepted")
    research_root = manifest_path.parent.parent
    artifact_groups = [
        payload.get("source_inventory"),
        payload.get("literature_evidence"),
        payload.get("gap_ledger"),
        payload.get("idea_portfolio"),
    ]
    validation = payload.get("validation")
    if not isinstance(validation, dict) or set(validation) != {"status", "artifacts"}:
        raise PipelineError("Research handoff validation record is malformed")
    if validation.get("status") not in {"passed", "not_applicable"}:
        raise PipelineError("Research handoff validation status is not accepted")
    artifact_groups.append(validation.get("artifacts"))
    artifacts: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    seen_hashes: set[str] = set()
    for group in artifact_groups:
        if not isinstance(group, list) or not group:
            raise PipelineError("Research handoff artifact groups must be non-empty lists")
        for item in group:
            if not isinstance(item, dict) or set(item) != {"id", "path", "sha256"}:
                raise PipelineError("Research handoff artifact record is malformed")
            artifact_id = str(item["id"])
            if artifact_id in seen_ids:
                raise PipelineError(f"Duplicate research handoff artifact id: {artifact_id}")
            source = ensure_under_root(research_root, str(item["path"]))
            if not source.is_file():
                raise PipelineError(f"Research handoff artifact is missing: {item['path']}")
            current_hash = sha256(source)
            if current_hash != item["sha256"]:
                raise PipelineError(f"Research handoff artifact hash drift: {item['path']}")
            artifacts.append({"id": artifact_id, "path": str(source), "sha256": current_hash})
            seen_ids.add(artifact_id)
            seen_hashes.add(current_hash)
    reviewed = approval.get("reviewed_artifact_hashes")
    if not isinstance(reviewed, list) or not reviewed or not set(reviewed).issubset(seen_hashes):
        raise PipelineError("Research handoff approval does not reference imported artifact hashes")
    limitations = payload.get("limitations")
    if not isinstance(limitations, list) or not limitations or not all(
        isinstance(item, str) and item.strip() for item in limitations
    ):
        raise PipelineError("Research handoff limitations must be a non-empty string list")
    return payload, research_root, artifacts


def task_map(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {task["id"]: task for task in state["tasks"]}


def task_definition(contract: dict[str, Any], task_id: str) -> dict[str, Any]:
    for task in contract["tasks"]:
        if task["id"] == task_id:
            return task
    raise PipelineError(f"Unknown task: {task_id}")


def passed(status: str) -> bool:
    return status == "passed"


def refresh_readiness(state: dict[str, Any]) -> None:
    tasks = task_map(state)
    for task in state["tasks"]:
        if task["status"] not in {"pending", "ready", "blocked"}:
            continue
        dependencies = task.get("depends_on", [])
        task["status"] = "ready" if all(passed(tasks[d]["status"]) for d in dependencies) else "pending"


def output_hashes(project: Path, outputs: list[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for rel in outputs:
        path = ensure_relative(project, rel)
        if path.is_file():
            hashes[rel] = sha256(path)
    return hashes


def validate_required_outputs(project: Path, definition: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for rel in definition.get("required_outputs", []):
        path = ensure_relative(project, rel)
        if not path.is_file():
            errors.append(f"missing required output: {rel}")
            continue
        if path.stat().st_size == 0:
            errors.append(f"empty required output: {rel}")
            continue
        if path.suffix.lower() == ".json":
            try:
                read_json(path)
            except PipelineError as exc:
                errors.append(str(exc))
        elif path.suffix.lower() == ".ipynb":
            try:
                notebook = read_json(path)
                if notebook.get("nbformat", 0) < 4 or not isinstance(notebook.get("cells"), list):
                    errors.append(f"invalid notebook structure: {rel}")
            except PipelineError as exc:
                errors.append(str(exc))
        elif path.suffix.lower() == ".docx":
            try:
                with zipfile.ZipFile(path) as archive:
                    if archive.testzip() is not None or "word/document.xml" not in archive.namelist():
                        errors.append(f"invalid DOCX package: {rel}")
            except zipfile.BadZipFile:
                errors.append(f"invalid DOCX package: {rel}")
    return errors


def write_task_packet(project: Path, task: dict[str, Any], state: dict[str, Any]) -> None:
    tasks = task_map(state)
    packet = {
        "contract_version": state["contract_version"],
        "project_id": state["project_id"],
        "task_id": task["id"],
        "owner": task["owner"],
        "attempt": task["attempts"],
        "topic": state["topic"],
        "template": state["template"],
        "dependencies": [
            {
                "task_id": dependency,
                "status": tasks[dependency]["status"],
                "output_hashes": tasks[dependency].get("output_hashes", {}),
            }
            for dependency in task.get("depends_on", [])
        ],
        "required_outputs": task.get("required_outputs", []),
        "gate": task.get("gate", ""),
        "constraints": [
            "Use project-relative paths in artifacts.",
            "Preserve source, claim, result, and figure IDs.",
            "Report failed or needs-input rather than weakening the gate.",
            "Do not write into release/.",
        ],
    }
    write_json_atomic(project / f"state/tasks/{task['id']}.json", packet)


def compile_topic_specialists(contract: dict[str, Any], domain: str, jurisdiction: str) -> None:
    signals = domain.lower()
    additions: list[tuple[dict[str, Any], list[str]]] = []
    if any(token in signals for token in ["quantum", "qaoa", "qubo", "vqc", "qsvm", "anneal"]):
        additions.append(({
            "id": "quantum-method-review",
            "owner": "quantum-circuit-specialist",
            "depends_on": ["invention-architecture"],
            "required_outputs": ["analysis/quantum_method_review.md"],
            "gate": "Quantum advantage, circuit, backend, noise, resource, simulator, and surrogate assumptions are technically bounded.",
            "optional_specialist": False,
        }, ["validation-design", "figure-plan"]))
    if any(token in signals for token in ["medical", "clinical", "patient", "diagnosis", "health", "wound", "disease"]):
        additions.append(({
            "id": "clinical-validation-review",
            "owner": "clinical-validation-reviewer",
            "depends_on": ["literature-research"],
            "required_outputs": ["analysis/clinical_validation_review.md"],
            "gate": "Dataset, split, bias, calibration, external-validation, explainability, safety, and intended-use limits are reviewed.",
            "optional_specialist": False,
        }, ["validation-design", "draft-disclosure"]))
    if jurisdiction.upper() == "IN" and any(token in signals for token in ["software", "artificial intelligence", "machine learning", "quantum", "algorithm"]):
        additions.append(({
            "id": "india-cri-technical-effect-review",
            "owner": "india-cri-reviewer",
            "depends_on": ["patent-search"],
            "required_outputs": ["research/india_cri_review.md"],
            "gate": "The disclosure states a concrete technical problem, technical means, and technical effect without relying on an algorithm-only claim.",
            "optional_specialist": False,
        }, ["draft-disclosure"]))

    for specialist, consumers in additions:
        insertion_points = [index for index, task in enumerate(contract["tasks"]) if task["id"] in consumers]
        insert_at = min(insertion_points) if insertion_points else len(contract["tasks"])
        contract["tasks"].insert(insert_at, specialist)
        for task in contract["tasks"]:
            if task["id"] in consumers and specialist["id"] not in task["depends_on"]:
                task["depends_on"].append(specialist["id"])


def command_init(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).expanduser().resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    slug = args.slug or slugify(args.topic)
    project = (workspace / "patent-projects" / slug).resolve()
    state_path = project / STATE_REL
    if state_path.exists():
        if args.resume:
            print(project)
            return 0
        raise PipelineError(f"Project already exists; use --resume or a new --slug: {project}")

    contract = read_json(CONTRACT_PATH)
    domain = args.domain or "unspecified"
    jurisdiction = args.jurisdiction or "unspecified"
    compile_topic_specialists(contract, domain, jurisdiction)
    profile_rel = contract["template_profiles"].get(args.template)
    if not profile_rel:
        raise PipelineError(f"Unknown template profile: {args.template}")
    profile_path = REFERENCES / profile_rel
    profile = read_json(profile_path)

    directories = [
        "inputs", "analysis", "research", "evidence", "validation/assets",
        "figures/assets", "drafts", "qa", "logs", "state/tasks",
        "release/official", "release/support",
    ]
    for rel in directories:
        (project / rel).mkdir(parents=True, exist_ok=True)

    write_json_atomic(project / "state/frozen_contract.json", contract)
    write_json_atomic(project / "state/template_profile.json", profile)

    inputs: list[dict[str, Any]] = []
    for number, raw in enumerate(args.input or [], start=1):
        source = Path(raw).expanduser().resolve()
        if not source.is_file():
            raise PipelineError(f"Input file does not exist: {source}")
        target = project / "inputs" / source.name
        if target.exists() and sha256(target) != sha256(source):
            target = project / "inputs" / f"{number:02d}_{source.name}"
        shutil.copy2(source, target)
        inputs.append({
            "source_id": f"SRC-IN-{number:03d}",
            "original_name": source.name,
            "project_path": target.relative_to(project).as_posix(),
            "sha256": sha256(target),
            "media_type": source.suffix.lower().lstrip("."),
            "authority": "user-supplied",
        })

    research_handoff_record: dict[str, Any] | None = None
    if args.research_handoff:
        handoff_path = Path(args.research_handoff)
        handoff, _, artifacts = validate_research_handoff(handoff_path)
        handoff_dir = project / "inputs/research-handoff"
        handoff_dir.mkdir(parents=True, exist_ok=True)
        copied_artifacts: list[dict[str, str]] = []
        for item in artifacts:
            source = Path(item["path"])
            safe_id = re.sub(r"[^A-Za-z0-9._-]+", "-", item["id"])
            target = handoff_dir / f"{safe_id}-{source.name}"
            shutil.copy2(source, target)
            copied_artifacts.append({
                "id": item["id"],
                "project_path": target.relative_to(project).as_posix(),
                "sha256": sha256(target),
            })
        manifest_target = handoff_dir / "research_innovation_manifest.json"
        shutil.copy2(handoff_path.expanduser().resolve(), manifest_target)
        research_handoff_record = {
            "status": "verified-and-imported",
            "manifest_path": manifest_target.relative_to(project).as_posix(),
            "manifest_sha256": sha256(manifest_target),
            "approval": handoff["human_approval"],
            "artifacts": copied_artifacts,
            "imported_at": now(),
        }
        next_source_number = len(inputs) + 1
        inputs.append({
            "source_id": f"SRC-IN-{next_source_number:03d}",
            "original_name": manifest_target.name,
            "project_path": manifest_target.relative_to(project).as_posix(),
            "sha256": sha256(manifest_target),
            "media_type": "json",
            "authority": "verified-research-innovation-handoff",
        })

    tasks = []
    for definition in contract["tasks"]:
        tasks.append({
            **definition,
            "status": "ready" if not definition.get("depends_on") else "pending",
            "attempts": 0,
            "actor": None,
            "started_at": None,
            "completed_at": None,
            "output_hashes": {},
            "last_error": None,
        })

    state = {
        "schema_version": "patent-project-state/2.0",
        "contract_version": contract["contract_version"],
        "project_id": str(uuid.uuid4()),
        "topic": args.topic,
        "slug": slug,
        "template": args.template,
        "template_profile_sha256": sha256(project / "state/template_profile.json"),
        "project_root": str(project),
        "created_at": now(),
        "updated_at": now(),
        "domain": domain,
        "jurisdiction": jurisdiction,
        "tasks": tasks,
        "waivers": [],
        "release": {"status": "not-released", "official_docx": None, "manifest": None},
        "research_handoff": research_handoff_record,
    }
    write_json_atomic(state_path, state)
    write_json_atomic(project / "state/intake_manifest.json", {
        "topic": args.topic,
        "domain": state["domain"],
        "jurisdiction": state["jurisdiction"],
        "template": args.template,
        "input_files": inputs,
        "requested_output": "one authoritative patent disclosure DOCX with evidence support",
        "known_limitations": [],
        "created_at": now(),
    })
    (project / "state/decision_log.md").write_text(
        "# Decision Log\n\nRecord technical, evidence, template, waiver, and release decisions here.\n",
        encoding="utf-8",
    )
    for task in tasks:
        write_task_packet(project, task, state)
    append_event(project, {"event": "project_initialized", "project_id": state["project_id"]})
    print(project)
    return 0


def command_status(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    state = state_for(project)
    refresh_readiness(state)
    save_state(project, state)
    print(f"Project: {state['topic']}\nRoot: {project}\nTemplate: {state['template']}\n")
    width = max(len(task["id"]) for task in state["tasks"])
    for task in state["tasks"]:
        print(f"{task['id']:<{width}}  {task['status']:<11}  {task['owner']}")
    print(f"\nRelease: {state['release']['status']}")
    return 0


def command_start(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    state = state_for(project)
    refresh_readiness(state)
    tasks = task_map(state)
    if args.task not in tasks:
        raise PipelineError(f"Unknown task: {args.task}")
    task = tasks[args.task]
    if task["status"] != "ready":
        raise PipelineError(f"Task {args.task} is {task['status']}, not ready")
    task["status"] = "in_progress"
    task["attempts"] += 1
    task["actor"] = args.actor or task["owner"]
    task["started_at"] = now()
    task["last_error"] = None
    write_task_packet(project, task, state)
    append_event(project, {"event": "task_started", "task_id": args.task, "actor": task["actor"], "attempt": task["attempts"]})
    save_state(project, state)
    print(project / f"state/tasks/{args.task}.json")
    return 0


def semantic_gate_errors(
    project: Path,
    task_id: str,
    contract: dict[str, Any],
    state: dict[str, Any],
) -> list[str]:
    errors: list[str] = []
    defaults = contract["quality_defaults"]
    if task_id == "template-lock":
        lock = read_json(project / "state/template_lock.json")
        if lock.get("profile_id") != state["template"]:
            errors.append("template lock profile_id does not match the project template")
        if lock.get("profile_sha256") != state["template_profile_sha256"]:
            errors.append("template lock fingerprint does not match the frozen profile")
    elif task_id == "mental-map":
        content = (project / "analysis/patent_mental_map.md").read_text(encoding="utf-8").lower()
        profile = read_json(project / "state/template_profile.json")
        for heading in profile["required_section_order"]:
            if heading.lower() not in content:
                errors.append(f"mental map missing required section: {heading}")
    elif task_id == "invention-architecture":
        claims = list_records(read_json(project / "evidence/claim_ledger.json"), ["claims", "records"])
        if not claims:
            errors.append("claim ledger must contain at least one candidate claim unit")
        for claim in claims:
            if not claim.get("id") or not claim.get("text") or not claim.get("status"):
                errors.append("each claim record requires id, text, and status")
    elif task_id == "literature-research":
        records = list_records(read_json(project / "research/literature_matrix.json"), ["records", "sources", "literature"])
        verified = [record for record in records if record.get("verified") is True and str(record.get("url", "")).startswith(("http://", "https://"))]
        minimum = defaults["minimum_verified_literature"]
        if len(verified) < minimum and not find_waiver(state, "minimum-verified-literature"):
            errors.append(f"verified literature records {len(verified)} below minimum {minimum}")
    elif task_id == "patent-search":
        records = list_records(read_json(project / "research/prior_art_matrix.json"), ["records", "patents", "prior_art"])
        verified = [record for record in records if record.get("verified") is True and str(record.get("url", "")).startswith(("http://", "https://"))]
        minimum = defaults["minimum_verified_patents"]
        if len(verified) < minimum and not find_waiver(state, "minimum-verified-patents"):
            errors.append(f"verified patent records {len(verified)} below minimum {minimum}")
    elif task_id == "validation-design":
        registry = read_json(project / "evidence/result_registry.json")
        planned = list_records(registry, ["planned_results", "results", "records"])
        if not planned and not find_waiver(state, "validation-plan-without-results"):
            errors.append("validation design must preregister at least one result")
    elif task_id == "simulation-execution":
        execution = read_json(project / "validation/execution_report.json")
        if execution.get("status") != "passed":
            errors.append("execution report status must be passed")
        if defaults["require_full_notebook_execution"] and execution.get("all_cells_executed") is not True:
            errors.append("all notebook cells must execute from a clean state")
        results = list_records(read_json(project / "evidence/result_registry.json"), ["results", "records"])
        if not results:
            errors.append("executed result registry has no results")
    elif task_id == "figure-production":
        figures = list_records(read_json(project / "figures/figure_registry.json"), ["figures", "records"])
        if not figures:
            errors.append("figure registry has no figures")
        seen: dict[str, str] = {}
        for figure in figures:
            figure_id = figure.get("id", "unknown")
            asset_rel = figure.get("asset_path")
            if figure.get("qa_status") != "passed":
                errors.append(f"figure {figure_id} has not passed visual QA")
            if not asset_rel:
                errors.append(f"figure {figure_id} has no asset path")
                continue
            asset = project_file(project, asset_rel)
            if not asset.is_file():
                errors.append(f"figure {figure_id} asset is missing")
                continue
            digest = sha256(asset)
            if digest in seen:
                errors.append(f"exact duplicate figures: {seen[digest]} and {figure_id}")
            seen[digest] = figure_id
    elif task_id == "draft-disclosure":
        profile = read_json(project / "state/template_profile.json")
        text, _, _, _ = extract_docx_text(project / "drafts/disclosure.docx")
        lower = text.lower()
        positions = [lower.find(heading.lower()) for heading in profile["required_section_order"]]
        if any(position < 0 for position in positions):
            errors.append("draft disclosure is missing one or more required template sections")
        elif positions != sorted(positions):
            errors.append("draft disclosure sections are out of order")
        for pattern in FINAL_TEXT_BLOCKLIST + OVERCLAIM_BLOCKLIST:
            if re.search(pattern, text, flags=re.IGNORECASE):
                errors.append(f"draft disclosure contains blocked text pattern: {pattern}")
    elif task_id == "evidence-audit":
        audit = read_json(project / "qa/evidence_audit.json")
        if audit.get("status") != "passed" or audit.get("unresolved_material_claims", 1) != 0:
            errors.append("evidence audit cannot pass with unresolved material claims")
    elif task_id == "document-qa":
        document_qa = read_json(project / "qa/document_qa.json")
        render = read_json(project / "qa/render_status.json")
        if document_qa.get("status") != "passed":
            errors.append("document QA status must be passed")
        if defaults["require_render_pass"] and render.get("status") != "passed" and not find_waiver(state, "render-pass"):
            errors.append("render QA must pass")
    elif task_id == "release-review":
        review = read_json(project / "qa/release_review.json")
        if review.get("approved") is not True or review.get("open_blockers", 1) != 0:
            errors.append("release review must be approved with zero open blockers")
    return errors


def command_complete(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    state = state_for(project)
    contract = frozen_contract(project)
    tasks = task_map(state)
    task = tasks.get(args.task)
    if not task:
        raise PipelineError(f"Unknown task: {args.task}")
    if task["status"] != "in_progress":
        raise PipelineError(f"Task {args.task} is {task['status']}, not in progress")
    definition = task_definition(contract, args.task)
    errors = validate_required_outputs(project, definition)
    if not errors:
        errors.extend(semantic_gate_errors(project, args.task, contract, state))
    if errors:
        task["status"] = "failed"
        task["last_error"] = "; ".join(errors)
        append_event(project, {"event": "task_failed", "task_id": args.task, "errors": errors})
        save_state(project, state)
        raise PipelineError("; ".join(errors))
    task["status"] = "passed"
    task["completed_at"] = now()
    task["output_hashes"] = output_hashes(project, definition.get("required_outputs", []))
    task["last_error"] = None
    refresh_readiness(state)
    append_event(project, {"event": "task_passed", "task_id": args.task, "hashes": task["output_hashes"]})
    save_state(project, state)
    print(f"passed: {args.task}")
    return 0


def command_fail(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    state = state_for(project)
    task = task_map(state).get(args.task)
    if not task:
        raise PipelineError(f"Unknown task: {args.task}")
    task["status"] = "failed"
    task["last_error"] = args.reason
    append_event(project, {"event": "task_failed", "task_id": args.task, "reason": args.reason})
    save_state(project, state)
    print(f"failed: {args.task}")
    return 0


def descendants(state: dict[str, Any], root: str) -> set[str]:
    affected = {root}
    changed = True
    while changed:
        changed = False
        for task in state["tasks"]:
            if task["id"] not in affected and any(dep in affected for dep in task.get("depends_on", [])):
                affected.add(task["id"])
                changed = True
    return affected


def command_reopen(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    state = state_for(project)
    tasks = task_map(state)
    if args.task not in tasks:
        raise PipelineError(f"Unknown task: {args.task}")
    affected = descendants(state, args.task)
    for task_id in affected:
        task = tasks[task_id]
        task["status"] = "pending"
        task["actor"] = None
        task["started_at"] = None
        task["completed_at"] = None
        task["output_hashes"] = {}
        task["last_error"] = f"invalidated: {args.reason}"
    refresh_readiness(state)
    state["release"] = {"status": "invalidated", "official_docx": None, "manifest": None}
    append_event(project, {"event": "task_reopened", "task_id": args.task, "reason": args.reason, "invalidated": sorted(affected)})
    save_state(project, state)
    print("invalidated: " + ", ".join(sorted(affected)))
    return 0


def command_add_specialist(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    state = state_for(project)
    tasks = task_map(state)
    task_id = slugify(args.id)
    if task_id in tasks:
        raise PipelineError(f"Task already exists: {task_id}")
    dependencies = args.after or []
    missing = [task for task in dependencies if task not in tasks]
    if missing:
        raise PipelineError(f"Unknown dependencies: {', '.join(missing)}")
    consumers = args.before or []
    missing_consumers = [task for task in consumers if task not in tasks]
    if missing_consumers:
        raise PipelineError(f"Unknown consumer tasks: {', '.join(missing_consumers)}")
    outputs = args.output or [f"analysis/{task_id}.md"]
    for output in outputs:
        ensure_relative(project, output)
    task = {
        "id": task_id,
        "owner": args.owner,
        "depends_on": dependencies,
        "required_outputs": outputs,
        "gate": args.gate,
        "optional_specialist": True,
        "status": "ready" if all(passed(tasks[d]["status"]) for d in dependencies) else "pending",
        "attempts": 0,
        "actor": None,
        "started_at": None,
        "completed_at": None,
        "output_hashes": {},
        "last_error": None,
    }
    state["tasks"].append(task)
    contract = frozen_contract(project)
    contract["tasks"].append({key: task[key] for key in ["id", "owner", "depends_on", "required_outputs", "gate", "optional_specialist"]})
    invalidated: set[str] = set()
    for consumer_id in consumers:
        consumer = tasks[consumer_id]
        if consumer["status"] in {"in_progress", "passed", "failed", "waived"}:
            invalidated.update(descendants(state, consumer_id))
        if task_id not in consumer["depends_on"]:
            consumer["depends_on"].append(task_id)
        for definition in contract["tasks"]:
            if definition["id"] == consumer_id and task_id not in definition["depends_on"]:
                definition["depends_on"].append(task_id)
    for invalidated_id in invalidated:
        invalidated_task = task_map(state)[invalidated_id]
        invalidated_task["status"] = "pending"
        invalidated_task["actor"] = None
        invalidated_task["started_at"] = None
        invalidated_task["completed_at"] = None
        invalidated_task["output_hashes"] = {}
        invalidated_task["last_error"] = f"invalidated by specialist task {task_id}"
    if invalidated:
        state["release"] = {"status": "invalidated", "official_docx": None, "manifest": None}
    write_json_atomic(project / "state/frozen_contract.json", contract)
    refresh_readiness(state)
    write_task_packet(project, task, state)
    append_event(project, {"event": "specialist_added", "task_id": task_id, "owner": args.owner, "invalidated": sorted(invalidated)})
    save_state(project, state)
    print(task_id)
    return 0


def command_waive(args: argparse.Namespace) -> int:
    raise PipelineError(
        "Local CLI waivers are disabled because approver identity cannot be authenticated; "
        "the gate must pass or an authenticated approval integration must be added."
    )


def find_waiver(state: dict[str, Any], rule: str) -> bool:
    # Historical waiver records remain readable for audit purposes but never
    # bypass a gate without an authenticated approval integration.
    return False


def extract_docx_text(path: Path) -> tuple[str, int, int, list[str]]:
    try:
        from docx import Document  # type: ignore
    except ImportError as exc:
        raise PipelineError("python-docx is required for release validation") from exc
    document = Document(path)
    blocks = [paragraph.text for paragraph in document.paragraphs]
    for section in document.sections:
        blocks.extend(paragraph.text for paragraph in section.header.paragraphs)
        blocks.extend(paragraph.text for paragraph in section.footer.paragraphs)
        for table in section.header.tables:
            for row in table.rows:
                blocks.extend(cell.text for cell in row.cells)
        for table in section.footer.tables:
            for row in table.rows:
                blocks.extend(cell.text for cell in row.cells)
    for table in document.tables:
        for row in table.rows:
            blocks.extend(cell.text for cell in row.cells)
    relationships = [rel for rel in document.part.rels.values() if "image" in rel.reltype]
    return "\n".join(blocks), len(document.tables), len(relationships), blocks


def docx_package_text_and_flags(path: Path) -> tuple[str, list[str]]:
    flags: list[str] = []
    texts: list[str] = []
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        active_parts = sorted(
            name
            for name in names
            if name.lower().endswith("vbaproject.bin")
            or name.lower().startswith("word/activex/")
            or name.lower().startswith("word/embeddings/")
            or name.lower().endswith(".bin")
        )
        for name in active_parts:
            flags.append(f"active or embedded package part present: {name}")
        for name in names:
            if not (name.endswith(".xml") or name.endswith(".rels")):
                continue
            decoded = archive.read(name).decode("utf-8", errors="ignore")
            texts.append(re.sub(r"<[^>]+>", " ", decoded))
            if re.search(r"<w:(?:ins|del|moveFrom|moveTo)(?:\s|>)", decoded):
                flags.append(f"tracked revisions present in {name}")
            if "<w:vanish" in decoded:
                flags.append(f"hidden text formatting present in {name}")
            if name.endswith(".rels"):
                external_relationships = re.findall(
                    r"<Relationship\b[^>]*\bTargetMode\s*=\s*[\"']External[\"'][^>]*/?>",
                    decoded,
                    flags=re.IGNORECASE,
                )
                unsafe_external = [
                    relationship
                    for relationship in external_relationships
                    if not re.search(
                        r"\bType\s*=\s*[\"'][^\"']*/hyperlink[\"']",
                        relationship,
                        flags=re.IGNORECASE,
                    )
                ]
                if unsafe_external:
                    flags.append(f"external OOXML relationship present in {name}")
            if "attachedTemplate" in decoded and re.search(
                r"https?://|file://",
                decoded,
                flags=re.IGNORECASE,
            ):
                flags.append(f"remote template reference present in {name}")
        if "word/comments.xml" in names:
            comments = archive.read("word/comments.xml").decode("utf-8", errors="ignore")
            if "<w:comment" in comments:
                flags.append("Word comments are present")
    return "\n".join(texts), flags


def sensitive_artifact_flags(path: Path) -> list[str]:
    if path.suffix.lower() not in {".json", ".jsonl", ".md", ".txt", ".csv", ".ipynb", ".yaml", ".yml"}:
        return []
    text = path.read_text(encoding="utf-8", errors="ignore")
    patterns = {
        "private key": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        "cloud access key": r"\bAKIA[0-9A-Z]{16}\b",
        "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{20,}\b",
        "API token": r"\bsk-[A-Za-z0-9_-]{20,}\b",
        "bearer token": r"\bBearer\s+[A-Za-z0-9._~+/=-]{20,}",
        "credential assignment": r"(?i)[\"']?\b(?:password|passwd|client_secret|api_key|access_token)\b[\"']?\s*[:=]\s*[\"'][^\"']+[\"']",
        "local user path": r"[A-Za-z]:\\Users\\",
        "file URI": r"file://",
    }
    return [
        label
        for label, pattern in patterns.items()
        if re.search(pattern, text, flags=re.IGNORECASE)
    ]


def image_dhash(path: Path) -> int | None:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return None
    with Image.open(path) as image:
        pixels = list(image.convert("L").resize((9, 8)).tobytes())
    value = 0
    for row in range(8):
        offset = row * 9
        for column in range(8):
            value = (value << 1) | int(pixels[offset + column] > pixels[offset + column + 1])
    return value


def hamming_distance(left: int, right: int) -> int:
    value = left ^ right
    if hasattr(value, "bit_count"):
        return value.bit_count()
    return bin(value).count("1")


def list_records(payload: Any, keys: list[str]) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in keys:
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    return []


def is_missing(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def project_file(project: Path, value: str) -> Path:
    return ensure_relative(project, value.replace("\\", "/"))


def run_validation(project: Path, require_release_ready: bool = False) -> dict[str, Any]:
    state = state_for(project)
    contract = frozen_contract(project)
    profile = read_json(project / "state/template_profile.json")
    defaults = contract["quality_defaults"]
    errors: list[str] = []
    warnings: list[str] = []

    tasks = task_map(state)
    for definition in contract["tasks"]:
        task = tasks.get(definition["id"])
        if not task:
            errors.append(f"state missing task: {definition['id']}")
            continue
        if task["status"] == "passed":
            task_errors = validate_required_outputs(project, definition)
            errors.extend(f"{definition['id']}: {item}" for item in task_errors)
            current = output_hashes(project, definition.get("required_outputs", []))
            if current != task.get("output_hashes", {}):
                errors.append(f"{definition['id']}: completed output drift detected; reopen the task")
        if require_release_ready and not passed(task["status"]):
            errors.append(f"mandatory task not passed: {definition['id']} ({task['status']})")

    literature_path = project / "research/literature_matrix.json"
    if literature_path.is_file():
        records = list_records(read_json(literature_path), ["records", "sources", "literature"])
        minimum = defaults["minimum_verified_literature"]
        verified = [record for record in records if record.get("verified") is True and str(record.get("url", "")).startswith(("http://", "https://"))]
        if len(verified) < minimum and not find_waiver(state, "minimum-verified-literature"):
            errors.append(f"verified literature records {len(verified)} below minimum {minimum}")
        for index, record in enumerate(records, start=1):
            for field in ["id", "title", "url", "verified", "verified_on", "relevance", "limitations"]:
                if is_missing(record.get(field)):
                    errors.append(f"literature record {index} missing {field}")

    patent_path = project / "research/prior_art_matrix.json"
    if patent_path.is_file():
        records = list_records(read_json(patent_path), ["records", "patents", "prior_art"])
        minimum = defaults["minimum_verified_patents"]
        verified = [record for record in records if record.get("verified") is True and str(record.get("url", "")).startswith(("http://", "https://"))]
        if len(verified) < minimum and not find_waiver(state, "minimum-verified-patents"):
            errors.append(f"verified patent records {len(verified)} below minimum {minimum}")
        for index, record in enumerate(records, start=1):
            for field in ["id", "record_type", "publication_number", "title", "publication_date", "url", "verified", "verified_on", "specific_gap", "relevance"]:
                if is_missing(record.get(field)):
                    errors.append(f"prior-art record {index} missing {field}")

    claim_path = project / "evidence/claim_ledger.json"
    if claim_path.is_file():
        claims = list_records(read_json(claim_path), ["claims", "records"])
        if not claims:
            errors.append("claim ledger has no claims")
        for index, claim in enumerate(claims, start=1):
            if not claim.get("id") or not claim.get("text"):
                errors.append(f"claim record {index} missing id or text")
            status = claim.get("status")
            if status not in {"supported", "limited", "proposal", "rejected"}:
                errors.append(f"claim {claim.get('id', index)} has invalid status {status}")
            if claim.get("material", True) and status == "supported" and not (claim.get("source_ids") or claim.get("result_ids")):
                errors.append(f"supported material claim {claim.get('id', index)} has no evidence IDs")

    result_ids: set[str] = set()
    result_path = project / "evidence/result_registry.json"
    if result_path.is_file():
        results = list_records(read_json(result_path), ["results", "records"])
        for index, result in enumerate(results, start=1):
            result_id = result.get("id")
            if not result_id:
                errors.append(f"result record {index} missing id")
                continue
            result_ids.add(result_id)
            for field in ["evidence_class", "method", "data_path", "claim_ids", "status"]:
                if is_missing(result.get(field)):
                    errors.append(f"result {result_id} missing {field}")
            data_rel = result.get("data_path")
            if data_rel and not project_file(project, data_rel).is_file():
                errors.append(f"result {result_id} missing data file {data_rel}")

    figure_path = project / "figures/figure_registry.json"
    figure_count = 0
    embed_count = 0
    if figure_path.is_file():
        figures = list_records(read_json(figure_path), ["figures", "records"])
        figure_count = len(figures)
        category_counts: dict[str, int] = {}
        seen_hashes: dict[str, str] = {}
        seen_ids: set[str] = set()
        seen_captions: set[str] = set()
        perceptual: list[tuple[str, int, set[str], str]] = []
        for index, figure in enumerate(figures, start=1):
            figure_id = figure.get("id") or f"record-{index}"
            if figure_id in seen_ids:
                errors.append(f"duplicate figure ID: {figure_id}")
            seen_ids.add(figure_id)
            caption = str(figure.get("caption", "")).strip()
            if caption and caption in seen_captions:
                errors.append(f"duplicate figure caption: {caption}")
            seen_captions.add(caption)
            category = figure.get("category")
            category_counts[category] = category_counts.get(category, 0) + 1
            for field in ["id", "category", "purpose", "asset_path", "caption", "claim_ids", "qa_status"]:
                if is_missing(figure.get(field)):
                    errors.append(f"figure {figure_id} missing {field}")
            if figure.get("qa_status") != "passed":
                errors.append(f"figure {figure_id} has not passed visual QA")
            asset_rel = figure.get("asset_path")
            if not asset_rel:
                continue
            asset = project_file(project, asset_rel)
            if not asset.is_file():
                errors.append(f"figure {figure_id} missing asset {asset_rel}")
                continue
            digest = sha256(asset)
            if digest in seen_hashes:
                errors.append(f"exact duplicate figures: {seen_hashes[digest]} and {figure_id}")
            seen_hashes[digest] = figure_id
            try:
                dhash = image_dhash(asset)
            except Exception as exc:
                errors.append(f"figure {figure_id} cannot be opened for perceptual QA: {exc}")
                dhash = None
            if dhash is not None:
                perceptual.append((
                    figure_id,
                    dhash,
                    set(figure.get("related_figure_ids") or []),
                    str(figure.get("distinct_rationale", "")),
                ))
            if figure.get("related_figure_ids") and len(str(figure.get("distinct_rationale", ""))) < 30:
                errors.append(f"related figure {figure_id} lacks a sufficient distinct-view rationale")
            if category in {"result", "audit"}:
                linked = set(figure.get("result_ids") or [])
                if category == "result" and not linked:
                    errors.append(f"result figure {figure_id} has no result IDs")
                if linked - result_ids:
                    errors.append(f"figure {figure_id} references unknown result IDs: {sorted(linked - result_ids)}")
            if figure.get("embed_in_docx", True):
                embed_count += 1
            try:
                from PIL import Image  # type: ignore
                with Image.open(asset) as image:
                    width, height = image.size
                if width < defaults["minimum_image_width_px"] or height < defaults["minimum_image_height_px"]:
                    errors.append(f"figure {figure_id} resolution {width}x{height} below minimum")
                ratio = max(width / max(height, 1), height / max(width, 1))
                if ratio > 4.0:
                    errors.append(f"figure {figure_id} has extreme aspect ratio {ratio:.2f}")
            except ImportError:
                warnings.append("Pillow unavailable; image dimension checks skipped")
        for left_index, (left_id, left_hash, left_related, left_rationale) in enumerate(perceptual):
            for right_id, right_hash, right_related, right_rationale in perceptual[left_index + 1:]:
                distance = hamming_distance(left_hash, right_hash)
                if distance > 6:
                    continue
                declared_related = right_id in left_related or left_id in right_related
                rationale_ok = max(len(left_rationale), len(right_rationale)) >= 30
                if not (declared_related and rationale_ok):
                    errors.append(f"near-duplicate figures {left_id} and {right_id} (dHash distance {distance}) lack an approved distinct-view rationale")
        required_categories = {
            "structure": defaults["minimum_structure_figures"],
            "mechanism": defaults["minimum_mechanism_figures"],
            "result": defaults["minimum_result_figures"],
            "audit": defaults["minimum_audit_figures"],
        }
        for category, minimum in required_categories.items():
            if category_counts.get(category, 0) < minimum and not find_waiver(state, f"minimum-{category}-figures"):
                errors.append(f"{category} figures {category_counts.get(category, 0)} below minimum {minimum}")

    notebook_path = project / "validation/research_validation_notebook.ipynb"
    if notebook_path.is_file():
        notebook = read_json(notebook_path)
        if notebook.get("nbformat", 0) < 4 or not notebook.get("cells"):
            errors.append("validation notebook is invalid or empty")
        notebook_text = json.dumps(notebook)
        for pattern in [r"file://", r"[A-Za-z]:\\Users\\", r"\bCodex\b"]:
            if re.search(pattern, notebook_text, flags=re.IGNORECASE):
                errors.append(f"validation notebook contains private or rough-work pattern: {pattern}")
        try:
            import nbformat  # type: ignore
            nbformat.validate(nbformat.from_dict(notebook))
        except ImportError:
            warnings.append("nbformat unavailable; notebook schema validation used structural fallback")
        except Exception as exc:
            errors.append(f"notebook schema validation failed: {exc}")
        for link in re.findall(r"(?:figures|validation|evidence)/[A-Za-z0-9_./-]+", notebook_text):
            clean = link.rstrip("'\"),]")
            if not project_file(project, clean).exists():
                warnings.append(f"notebook may reference missing project asset: {clean}")

    execution_path = project / "validation/execution_report.json"
    if execution_path.is_file():
        execution = read_json(execution_path)
        if execution.get("status") != "passed":
            errors.append("notebook execution report status is not passed")
        if defaults["require_full_notebook_execution"] and execution.get("all_cells_executed") is not True:
            errors.append("notebook was not fully executed from a clean state")

    docx_path = project / "drafts/disclosure.docx"
    if docx_path.is_file():
        try:
            text, table_count, media_count, blocks = extract_docx_text(docx_path)
            package_text, package_flags = docx_package_text_and_flags(docx_path)
            errors.extend(f"DOCX package: {flag}" for flag in package_flags)
            positions = []
            lower = text.lower()
            for heading in profile["required_section_order"]:
                position = lower.find(heading.lower())
                positions.append(position)
                if position < 0:
                    errors.append(f"DOCX missing required section: {heading}")
            found_positions = [value for value in positions if value >= 0]
            if found_positions != sorted(found_positions):
                errors.append("DOCX required sections are out of order")
            if profile["header_line"] not in text:
                errors.append("DOCX missing official header line")
            if profile["end_marker"] not in text:
                errors.append("DOCX missing exact end marker")
            if table_count < 3:
                errors.append(f"DOCX has only {table_count} tables; metadata, prior art, and TRL tables are required")
            if media_count < embed_count:
                errors.append(f"DOCX embeds {media_count} images but registry expects at least {embed_count}")
            for pattern in FINAL_TEXT_BLOCKLIST + OVERCLAIM_BLOCKLIST:
                if re.search(pattern, text, flags=re.IGNORECASE) or re.search(pattern, package_text, flags=re.IGNORECASE):
                    errors.append(f"DOCX contains blocked text pattern: {pattern}")
            if any("TODO" in block or "TBD" in block for block in blocks):
                errors.append("DOCX contains TODO/TBD placeholders")
        except PipelineError as exc:
            errors.append(str(exc))
        except Exception as exc:
            errors.append(f"DOCX validation failed: {exc}")

    evidence_audit = project / "qa/evidence_audit.json"
    if evidence_audit.is_file():
        audit = read_json(evidence_audit)
        if audit.get("status") != "passed" or audit.get("unresolved_material_claims", 1) != 0:
            errors.append("evidence audit has unresolved material claims")

    document_qa = project / "qa/document_qa.json"
    if document_qa.is_file() and read_json(document_qa).get("status") != "passed":
        errors.append("document QA status is not passed")

    render_status = project / "qa/render_status.json"
    if render_status.is_file():
        render = read_json(render_status)
        if defaults["require_render_pass"] and render.get("status") != "passed" and not find_waiver(state, "render-pass"):
            errors.append("render QA did not pass and no approved render waiver exists")
    elif require_release_ready:
        errors.append("render status is missing")

    release_review = project / "qa/release_review.json"
    if release_review.is_file() and read_json(release_review).get("approved") is not True:
        errors.append("release review is not approved")

    official_dir = project / "release/official"
    official_docx = list(official_dir.glob("*.docx")) if official_dir.is_dir() else []
    if len(official_docx) > 1:
        errors.append("release/official contains more than one DOCX")

    report = {
        "status": "passed" if not errors else "failed",
        "checked_at": now(),
        "project_id": state["project_id"],
        "errors": sorted(set(errors)),
        "warnings": sorted(set(warnings)),
        "summary": {
            "tasks": len(state["tasks"]),
            "figures": figure_count,
            "registered_docx_figures": embed_count,
            "waivers": len(state.get("waivers", [])),
        },
    }
    write_json_atomic(project / "qa/pipeline_validation.json", report)
    return report


def command_validate(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    report = run_validation(project, require_release_ready=args.release_ready)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "passed" else 1


def command_release(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    report = run_validation(project, require_release_ready=True)
    if report["status"] != "passed":
        raise PipelineError(f"Release blocked; see {project / 'qa/pipeline_validation.json'}")
    state = state_for(project)
    draft = project / "drafts/disclosure.docx"
    if not draft.is_file():
        raise PipelineError("Draft disclosure is missing")
    _, package_flags = docx_package_text_and_flags(draft)
    if package_flags:
        raise PipelineError("Official DOCX preflight failed: " + "; ".join(package_flags))
    support_files = [
        "validation/research_validation_notebook.ipynb",
        "validation/execution_report.json",
        "evidence/claim_ledger.json",
        "evidence/result_registry.json",
        "figures/figure_registry.json",
        "research/literature_matrix.json",
        "research/prior_art_matrix.json",
        "qa/evidence_audit.json",
        "qa/document_qa.json",
        "qa/render_status.json",
        "qa/pipeline_validation.json",
    ]
    support_sources: list[tuple[str, Path]] = []
    for rel in support_files:
        source = project / rel
        if not source.is_file():
            continue
        sensitive = sensitive_artifact_flags(source)
        if sensitive:
            raise PipelineError(
                f"Support artifact blocked by sensitive-content scan ({rel}): "
                + ", ".join(sensitive)
            )
        support_sources.append((rel, source))

    official_dir = project / "release/official"
    official_dir.mkdir(parents=True, exist_ok=True)
    official_name = f"{state['slug']}_IDF_Patent_Disclosure.docx"
    existing = list(official_dir.glob("*.docx"))
    unexpected = [path for path in existing if path.name != official_name]
    if unexpected:
        raise PipelineError("Release directory contains another DOCX; remove it before release: " + ", ".join(path.name for path in unexpected))
    official = official_dir / official_name
    shutil.copy2(draft, official)

    support = project / "release/support"
    support.mkdir(parents=True, exist_ok=True)
    copied = []
    for _, source in support_sources:
        destination = support / source.name
        shutil.copy2(source, destination)
        copied.append(destination)

    manifest = {
        "release_id": str(uuid.uuid4()),
        "project_id": state["project_id"],
        "topic": state["topic"],
        "released_at": now(),
        "official_docx": {
            "path": official.relative_to(project).as_posix(),
            "sha256": sha256(official),
        },
        "support_files": [
            {"path": path.relative_to(project).as_posix(), "sha256": sha256(path)} for path in copied
        ],
        "waivers": state.get("waivers", []),
    }
    manifest_path = support / "release_manifest.json"
    write_json_atomic(manifest_path, manifest)
    state["release"] = {
        "status": "released",
        "official_docx": official.relative_to(project).as_posix(),
        "manifest": manifest_path.relative_to(project).as_posix(),
        "released_at": now(),
    }
    append_event(project, {"event": "released", "official_docx": state["release"]["official_docx"], "sha256": sha256(official)})
    save_state(project, state)
    print(official)
    return 0


def command_doctor(args: argparse.Namespace) -> int:
    checks: dict[str, Any] = {
        "python": sys.version.split()[0],
        "contract_exists": CONTRACT_PATH.is_file(),
        "python_docx": False,
        "pillow": False,
    }
    try:
        import docx  # noqa: F401
        checks["python_docx"] = True
    except ImportError:
        pass
    try:
        import PIL  # noqa: F401
        checks["pillow"] = True
    except ImportError:
        pass
    print(json.dumps(checks, indent=2))
    return 0 if checks["contract_exists"] else 1


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Gated multi-agent patent disclosure pipeline")
    commands = root.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init")
    init.add_argument("--topic", required=True)
    init.add_argument("--workspace", required=True)
    init.add_argument("--slug")
    init.add_argument("--template", default="generic-idf")
    init.add_argument("--domain")
    init.add_argument("--jurisdiction", default="IN")
    init.add_argument("--input", action="append")
    init.add_argument("--research-handoff")
    init.add_argument("--resume", action="store_true")
    init.set_defaults(func=command_init)

    status = commands.add_parser("status")
    status.add_argument("--project", required=True)
    status.set_defaults(func=command_status)

    start = commands.add_parser("start")
    start.add_argument("--project", required=True)
    start.add_argument("--task", required=True)
    start.add_argument("--actor")
    start.set_defaults(func=command_start)

    complete = commands.add_parser("complete")
    complete.add_argument("--project", required=True)
    complete.add_argument("--task", required=True)
    complete.set_defaults(func=command_complete)

    fail = commands.add_parser("fail")
    fail.add_argument("--project", required=True)
    fail.add_argument("--task", required=True)
    fail.add_argument("--reason", required=True)
    fail.set_defaults(func=command_fail)

    reopen = commands.add_parser("reopen")
    reopen.add_argument("--project", required=True)
    reopen.add_argument("--task", required=True)
    reopen.add_argument("--reason", required=True)
    reopen.set_defaults(func=command_reopen)

    specialist = commands.add_parser("add-specialist")
    specialist.add_argument("--project", required=True)
    specialist.add_argument("--id", required=True)
    specialist.add_argument("--owner", required=True)
    specialist.add_argument("--after", action="append")
    specialist.add_argument("--before", action="append")
    specialist.add_argument("--output", action="append")
    specialist.add_argument("--gate", required=True)
    specialist.set_defaults(func=command_add_specialist)

    waive = commands.add_parser("waive")
    waive.add_argument("--project", required=True)
    waive.add_argument("--rule", required=True)
    waive.add_argument("--reason", required=True)
    waive.add_argument("--approved-by", required=True)
    waive.add_argument("--approval-record")
    waive.set_defaults(func=command_waive)

    validate = commands.add_parser("validate")
    validate.add_argument("--project", required=True)
    validate.add_argument("--release-ready", action="store_true")
    validate.set_defaults(func=command_validate)

    release = commands.add_parser("release")
    release.add_argument("--project", required=True)
    release.set_defaults(func=command_release)

    doctor = commands.add_parser("doctor")
    doctor.set_defaults(func=command_doctor)
    return root


def main() -> int:
    args = parser().parse_args()
    try:
        return args.func(args)
    except PipelineError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
