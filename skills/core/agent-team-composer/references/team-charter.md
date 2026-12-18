# Team charter schema

```yaml
objective: concrete user outcome
source_of_truth: repo, branch, documents, state, live endpoint
constraints: [safety, scope, quality, user rules]
roles:
  - name: role id
    purpose: bounded responsibility
    inputs: [artifact paths]
    write_scope: paths or none
    outputs: [artifact paths]
    checks: [commands or inspections]
    escalation: when user decision is required
dependencies: [ordered or parallel-safe task edges]
delivery: primary artifact, supporting evidence, honest limitations
```

Never combine implementation and independent approval for a consequential result.
