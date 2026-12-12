# Generating Release Notes from a CI Pipeline

One HTTP call produces the note for a release: the application's own commits,
every pinned package the span moved, and one optional AI summary. This is the
call a pipeline makes after the tag exists.

```
POST /api/v1/release/aggregate-note/build
```

| Endpoint | What it answers | Packages | AI |
|---|---|---|---|
| `POST /api/v1/release/aggregate-note/build` | The whole note for one application version span | Yes | Optional |
| `POST /api/v1/release/aggregate-note/plan` | The versions the span moves, before any comparison | Versions only | No |
| `POST /api/v1/release-notes/preview` | One repository's note | No | Optional |
| `POST /api/v1/release-notes/export` | Stored releases as one document | No | No |

Use `build` when the release carries packages; `plan` is the cheap preview
(two dependency lookups, no commit comparison) if you only want to show what a
version moved.

---

## Authentication

`Authorization: Bearer <token>` - a personal access token (`pat_...`) or a JWT.
The route requires no role beyond that: it checks the caller's repository
grants, so the service account's PAT must hold a grant for the
`(project_key, repository_slug)` pair. Without one the call is refused with
`403` and nothing is compared.

Create the PAT under **Personal Access Tokens**, for a service account that is
granted the application's repository. The token inherits that account's grants
and permissions; it carries no scopes of its own.

---

## Request

```bash
curl -sS -X POST "https://prledger.example.com/api/v1/release/aggregate-note/build" \
  -H "Authorization: Bearer $PRLEDGER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_key": "PROJ",
    "repository_slug": "my-app",
    "app_name": "MyApp",
    "source_ref": "v1.4.0",
    "target_ref": "v1.5.0",
    "summarize": true,
    "language": "en",
    "include_commits": true
  }'
```

| Field | Required | Meaning |
|---|---|---|
| `project_key` | Yes | The repository's business key (Bitbucket project / GitHub org) |
| `repository_slug` | Yes | Repository slug or name |
| `app_name` | No | The application the dependency database keys on; resolved from the project registry when left out |
| `source_ref` | Yes | The version the release starts from (tag, branch or commit) |
| `target_ref` | Yes | The version being released |
| `summarize` | No | Run the AI pass over the application's own commits (default `false`) |
| `language` | No | Language of the rendered bodies: `en`, `zh-CN`, `zh-TW` (default English) |
| `include_commits` | No | Render the commit lists (default `true`); verdicts stand either way |
| `refresh` | No | Bypass the comparison and dependency caches (use after a force-pushed tag) |
| `git_provider` | No | A belief only; the project registry decides where the repository lives |

`app_name` matters: the dependency database is keyed by it, and a repository
that is not registered as an application is refused with `400` - a combined
note is about what an application release carries.

---

## Response

The note is returned as rendered sections, not as one document:

| Field | Meaning |
|---|---|
| `application_body` | The application's release note: AI summary, categorized sections, ticket links, authors |
| `summary_source` | `llm` when the AI pass answered, `deterministic` when it ran and degraded, `null` when not asked |
| `summary_notice` | Why there is no AI summary: `not_configured`, `provider_error`, `unreadable_answer`, `failed` |
| `packages[]` | One entry per moved package: `name`, `change` (`upgraded`/`added`/`removed`), `from_version`, `to_version`, `status`, `reason`, `body` |
| `packages[].status` | `compared` (with `body`), `skipped` (with `reason`), `failed` (with the provider error) |
| `dependency_source` | `database` when the dependency database answered, `none` when the application is monolithic - no packages, none guessed |
| `unchanged_packages` | `name@version` of packages both versions hold at the same version |
| `contributors` | Everyone behind the span, one entry per person |
| `summary` | Counts: packages changed/compared/skipped/failed, unchanged, app commits, package commits |

`build` answers `200` even when a package could not be compared or the AI pass
degraded - those are reported in the entry, never raised. Decide in the
pipeline whether that is acceptable:

```bash
jq -e '
  .dependency_source == "database"
  and (.packages | all(.status == "compared"))
  and .summary_source == "llm"
' note.json
```

---

## Assembling one markdown document

The Release Notes page assembles the sections with
`frontend/src/utils/export/aggregateReleaseNote.ts`; a pipeline can do the same
with `jq`. The rule: the application's body, then one `## name (from → to)`
section per moved package, and a legible line where a package has no body.
Unchanged packages stay out - a note says what moved.

```bash
curl -sS -X POST "$BASE/api/v1/release/aggregate-note/build" \
  -H "Authorization: Bearer $PRLEDGER_TOKEN" \
  -H "Content-Type: application/json" \
  -d @release.json > note.json

jq -r '
  [ .application_body // empty ]
  + [ .packages[]
      | "## \(.name) (\(if .from_version == "" then "—" else .from_version end) → \(if .to_version == "" then "—" else .to_version end))\n\n"
        + (if .body then .body
           else "_\(.change), \(.status)\(if .reason then " - " + .reason else "" end)_"
           end) ]
  | join("\n\n")
' note.json > release-note.md
```

That yields, for example:

```markdown
### ✨ Added

- PR #1 the thing

## pkgA (1.2.0 → 1.4.0)

### Fixed

- PR #2

## pkgX (— → 0.1.0)

_added, skipped - no repository is registered as 'pkgX'_
```

---

## What has to be configured

| Piece | Where | Effect when missing |
|---|---|---|
| Repository registered as an application | Project registry | `400` - the combined note has no scope |
| Dependency database | `DEPENDENCY_API_BASE_URL` / `DEPENDENCY_API_TOKEN` (see `DEPENDENCY_API_CONTRACT.md`) | `dependency_source="none"`, no packages, no guessing |
| Package repositories registered | Project registry | The package is `skipped` with the reason; the rest of the note is unaffected |
| LLM | `llm_enabled` + `llm_model` + `llm_base_url` + `llm_api_key` in `system_settings`, else `LLM_PROXY_ENABLED` / `LLM_DEFAULT_*` | `summary_source="deterministic"`, `summary_notice="not_configured"`; the note is still complete |
| Repository grant for the token's account | Repository access | `403` |

The AI pass covers the application's own commits. Package sections are always
the deterministic rendering - the model is not asked about package scopes, so a
release with fifty packages does not cost fifty calls.

---

## Troubleshooting

| Symptom | Cause |
|---|---|
| `403 No access to this repository` | The token's account has no grant for the pair, or the PAT expired |
| `400 ... not registered as an application` | `app_name` / the repository is not an application in the project registry |
| `dependency_source: "none"` | No dependency record for both refs - the app is treated as monolithic |
| `summary_notice: "not_configured"` | `summarize=true` but no LLM is configured (or `llm_enabled` is false) |
| `summary_notice: "provider_error"` | The model answered with an error; the deterministic notes stand |
| A package is `skipped` | Its repository is unregistered, it is unpinned, or it was added/removed in this span - `reason` says which |
| Empty `application_body` | The span has no commits to render; the counts still report the comparison |
