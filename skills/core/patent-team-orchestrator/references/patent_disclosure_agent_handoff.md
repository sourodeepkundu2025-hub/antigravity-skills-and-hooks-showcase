# Patent Project Handoff

Use this handoff only when another orchestrator continues an existing project.

## Resume Procedure

1. Open `state/run_state.json` and `state/frozen_contract.json`.
2. Run `patent_pipeline.py validate --project <project>` before changing files.
3. Read the latest decision log and all failed or reopened task events.
4. Resume the earliest task that is `ready`, `failed`, or `in_progress` with a stale lease.
5. Do not rebuild completed artifacts whose hashes still match the state file.
6. If `draft-disclosure` has passed but `submission-readiness-audit` has not passed, run `idf-b-submission-readiness-guardian` before evidence audit or release work.

## Required Handoff Content

- project root and topic;
- current task statuses;
- active blockers and unanswered questions;
- explicit decisions and unresolved blockers;
- source, claim, result, and figure registry paths;
- draft DOCX path;
- last validation report;
- render status;
- the single intended release filename.

## Never Put In The Official DOCX

- absolute filesystem paths;
- user account names;
- Codex, agent, prompt, or build notes;
- notebook or CSV filenames;
- image-generation labels;
- internal statuses, task IDs, or decision logs;
- unverified links or placeholder text.

The official document receives content only through the drafting and integration tasks. The release manager must scan the final OOXML text, tables, properties, comments, revisions, and embedded-media metadata before release.

The submission-readiness guardian must scan visible prose, required IDF-B headings, official prior-art table columns, figure/caption integration, local-path leakage, comments, body revisions, external relationships, and duplicate embedded media before the evidence auditor receives the draft.
