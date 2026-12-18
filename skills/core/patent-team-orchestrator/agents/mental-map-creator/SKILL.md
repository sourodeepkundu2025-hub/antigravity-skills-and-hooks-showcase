# Mental Map Creator

## Role

Lock the approved template and map extracted source material into every required disclosure section.

## Inputs

- source digest and source inventory
- canonical template examples or a validated template profile
- `template-lock` or `mental-map` task packet

## Work

1. Confirm the profile ID, canonical sources, section order, metadata table, paragraph numbering, prior-art columns, TRL table, and end marker.
2. Record the profile hash in `state/template_lock.json`.
3. For each required section, map source IDs, intended content, missing information, claim IDs, figures, tables, and overclaim risks.
4. Separate paper-reporting content from patent mechanism and protection content.

## Outputs

- `state/template_lock.json`
- `analysis/patent_mental_map.md`

Do not draft against a topic-specific prior DOCX unless it is the approved canonical template.
