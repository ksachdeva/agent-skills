---
name: herdr-mod-search
description: Search GitHub repositories that host herdr mods (plugins/extensions to herdr-app) by description, download matching RECIPE.md files without cloning, and evaluate suitability against user criteria.
---

# herdr mods GitHub Repository Search & Recipe Triage

`herdr mod` is a plugin or extension designed to enhance the functionality of the `herdr-app`.

Every mod must have a `RECIPE.md` file, and its GitHub repository should have the `herdr-mod` topic.

Note that a repository can host multiple herdr mods, each potentially with its own RECIPE.md file.

## Workflow

### 1. Search by Description & Metadata

Scope the search to repository descriptions (`--match description`) so results reflect the repo's stated purpose rather than incidental file matches.

Exclude archived repos by default.

```bash
gh search repos "<query>" \
  --match description \
  --archived=false \
  --limit 15 \
  --topic herdr-mod \
  --json fullName,description,stargazersCount,updatedAt,language,url
```

The default search order favors relevance. Keep star counts as useful popularity context, but don't sort or filter by stars unless popularity is part of the user's criteria. Avoid star thresholds by default; in a new or niche ecosystem, low counts are expected and are not evidence of poor fit or quality.

*Tip: Combine `--match description,name` if exact project names are relevant. Use `--updated` only when recency is a user requirement; recent activity is a signal, not proof of maturity.*

### 2. Shortlist Candidates
Select up to **5** repositories whose descriptions align closest with the user's requirements. Rank by feature fit, not popularity. Treat stars as a secondary signal only; don't downgrade a relevant repo just for having few stars, particularly in a new ecosystem. If more than five are plausible, mention the other candidates as unreviewed rather than implying the shortlist is exhaustive.

### 3. Download Only the Relevant RECIPE.md Without Cloning
For each shortlisted repository, use the matching mod name or identifying terms from the user's request. The helper treats terms as case-insensitive tokens that must all occur in the recipe path or contents. A root `RECIPE.md` may mention a nested mod, so matching terms can remain ambiguous even when they seem specific.

```bash
python3 skills/herdr-mod-search/scripts/download_recipe.py owner/repo \
  --mod-terms "weather alerts"
```

If the helper reports multiple matching paths, don't keep guessing terms. Choose the intended path from the reported candidates and rerun with `--recipe-path`:

```bash
python3 skills/herdr-mod-search/scripts/download_recipe.py owner/repo \
  --recipe-path "mods/weather/RECIPE.md"
```

Exact-path mode fetches only the selected recipe blob. Term-search mode reads candidate recipe blobs in memory to select a unique match; it saves only the selected recipe under `gh-herdr-mod-triage/owner/repo/` in Python's platform-specific temporary directory. The helper prints the full destination path; use that path rather than assuming a fixed location such as `/tmp`.

For recipes that should remain in a predictable, persistent location, pass `--output-dir` with a directory appropriate for the current machine:

```bash
python3 skills/herdr-mod-search/scripts/download_recipe.py owner/repo \
  --recipe-path "mods/weather/RECIPE.md" \
  --output-dir "path/to/herdr-mod-triage"
```

If multiple matching recipes have identical contents, the helper reports that fact but still requires an explicit path. If no terms match, use the listed paths to choose an exact recipe or refine the terms once.

### 4. Evaluate Suitability Against User Criteria
Use the selected recipe at the full destination path printed by the helper and the GitHub search metadata to score each candidate against the user's specific needs. Mark criteria that neither source confirms as unverified.
- **Core Match:** Does the recipe describe current implemented behavior, rather than only a build request, roadmap item, or tangential wrapper? Don't infer that a mod is shipped from imperative recipe wording alone; mark implementation status unverified unless the recipe or metadata confirms it.
- **Maturity & Maintenance:** Are installation steps, examples, and maintenance evidence clear and intact? Use stars to describe popularity, not as a proxy for implementation quality or maturity; prioritize concrete evidence such as working examples, checks, releases, and recent maintenance where available.
- **Dependencies & Compatibility:** Does it match the user's language, runtime, license, or self-hosting constraints?
- **Disqualifiers:** Flag repos that are deprecated, purely conceptual, missing docs, or require paid APIs/services the user didn't ask for.

Keep downloaded recipes available after evaluation; do not delete the output directory automatically. Clean it up only if the user asks or explicitly agrees to cleanup. The default temporary directory may still be cleared by the operating system, so use `--output-dir` when the user needs the recipes to persist beyond that.

### 5. Present Findings
Output a structured comparison of the **verified suitable** repositories (and briefly note why top-starred candidates were rejected if applicable):

| Repository | Stars | Last Updated | Verdict | Key Findings from Recipe |
| :--- | :--- | :--- | :--- | :--- |
| `owner/repo` | 1.2k | 2026-09 | **Strong Fit** | Supports X and Y natively; zero external deps. |
| `owner/other` | 850 | 2026-04 | **Partial Fit** | Covers X, but requires Z; lacks CLI support. |
