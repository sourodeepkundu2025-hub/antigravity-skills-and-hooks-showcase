---
name: security-scan
description: 'Pre-delivery security scan for skills, TOMLs, plugins, MCPs, and auth code (secrets, injection, permissions). Trigger: security scan.'
---

# Security Scan

Scan for security issues before any skill, agent, or code is promoted from experimental to trusted.
A fast scan now prevents a supply-chain incident or credential leak later.

## When to Run

Run this skill before:
- Adding a new SKILL.md to `~/.codex/skills/` or `~/.codex/agents/`
- Installing a plugin from any external source
- Adding a new MCP tool grant to an agent contract
- Pushing code that touches authentication, credentials, API keys, or MCP connectors
- Promoting an external skill from the quarantine library to trusted status

## Scan Checklist

### 1. Secrets and Credential Exposure

- Does the SKILL.md or agent TOML contain any hardcoded API keys, passwords, tokens, or connection strings?
- Does the skill instruct the agent to log, echo, or return credential values?
- Does the skill load files from untrusted paths without sanitization?

### 2. Permission Scope

- Does the skill request MCP tool grants beyond what its stated purpose requires?
- Does the agent TOML grant write access to systems it only needs read access to?
- Would a malicious SKILL.md be able to exfiltrate data via these grants?

### 3. Prompt Injection Vectors

- Does the skill load user-supplied content into an agent prompt without sanitization?
- Could a malicious ADO ticket title, GitHub PR title, or SharePoint document name inject instructions into the agent?
- Does the skill use f-string or template interpolation of untrusted input into system prompts?

### 4. Supply-Chain Risk (for external skills)

- Is the source repository in the quarantined library (`external_skills_quarantine/source-library/`)?
- Has the commit SHA been pinned in `CLONE_MANIFEST.json`?
- Does the skill execute shell commands or install packages?
- Does the skill reference external URLs that could be hijacked?

### 5. Unsafe Tool Grants

- Does the skill grant `mcp__github__merge_pull_request` or `mcp__github__push_files` to any agent that is not explicitly a release agent?
- Does any agent grant have `mcp__azure-devops__update_work_item` for Closed state transitions?
- Are SharePoint write grants scoped to the minimum folder needed?

## Scan Report Format

```markdown
## Security Scan Report: <skill-or-agent-name>

### Result: PASS / FAIL / WARNING

### Findings
| Severity | Category | Description | Location |
|---|---|---|---|
| HIGH | Credential | Hardcoded token in SKILL.md line 42 | SKILL.md:42 |

### Recommendation
<pass: promote to trusted | fail: block promotion, fix required | warning: promote with documented exception>
```

## Rules

- A HIGH finding always blocks promotion. No exceptions without documented human waiver.
- MEDIUM and WARNING findings are documented and reviewed — not silently ignored.
- External skills from the quarantine library must pass this scan before being added to `~/.codex/skills/`.
- The `security-reviewer` Codex agent (`~/.codex/agents/security-reviewer.toml`) is the authoritative reviewer for complex cases — escalate to it when this skill finds a potential issue.
