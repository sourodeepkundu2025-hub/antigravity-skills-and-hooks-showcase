---
name: repo-loc-navigator
description: 'Traverse repositories for exact symbol definitions, string matches, file counts, and line-number citations. Trigger: trace symbol, count LOC.'
---

# Repo LOC Navigator

## Mission

Traverse repositories with exact evidence. Prefer deterministic commands and scripts over ad hoc reading when the task asks "where", "which files", "which packages", "what lines", "count", "compare this list", or "is this present in both repos".

## Core Workflow

1. Confirm the analyzed sources: local path, branch, commit SHA, and any attachment/list path.
2. Use `rg --files`, `rg -n`, and targeted file reads before making claims.
3. For package or string-list comparisons, run `scripts/match_list_in_repos.py`.
4. Distinguish exact policy evidence from incidental string hits. A package name in a test, manifest, or AIDL file is not automatically a blacklist entry.
5. Cite exact file paths and line numbers for every important claim.
6. When evidence is absent, say: `Not enough evidence found - requires human confirmation.`

## Package/List Matching

Use the helper when a user provides package names, app IDs, config keys, log tags, domains, feature flags, class names, or other line-oriented tokens.

Example:

```powershell
python ${USER_HOME}\.codex\skills\repo-loc-navigator\scripts\match_list_in_repos.py `
  --list C:\path\packages.txt `
  --repo Monitor=C:\repo\monitor `
  --repo Config=C:\repo\config `
  --format markdown
```

Interpret results carefully:

- `present_in_all_repos=true` means the token has at least one exact text hit in every supplied repo.
- `hit_count` is not the same as "blacklisted"; inspect nearby code to confirm whether the hit is a declaration, policy list, comment, test, or unrelated string.
- For Android blacklist work, prefer profile declarations such as `getBlacklistedApps()`, `COMMON_BLACKLISTED_APPS`, `mBlacklistedApps`, `disableBlacklistedPackages()`, `disablePackage()`, and MDM/Knox application policy calls.

## Line-Number Reads

When reading files manually, use line-numbered output:

```powershell
$i = 0
Get-Content -LiteralPath C:\repo\path\File.java | ForEach-Object {
  $i++; "{0,5}: {1}" -f $i, $_
}
```

For targeted context around a line:

```powershell
$start = 100; $end = 160; $i = 0
Get-Content -LiteralPath C:\repo\path\File.java | ForEach-Object {
  $i++; if ($i -ge $start -and $i -le $end) { "{0,5}: {1}" -f $i, $_ }
}
```

## Output Standard

For comparison tasks, include:

- sources analyzed
- extraction count from the user list
- exact matching method
- result table
- evidence paths/lines
- exclusions and unresolved items

Do not claim "both repos" unless there is exact evidence in both repos. If one repo only calls into the other repo's policy, state that clearly.