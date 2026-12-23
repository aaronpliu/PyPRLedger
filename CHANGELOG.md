# Changelog

All notable changes to the PRLedger project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.48.0] - 2026-12-23

**Backend Version**: 1.48.0
**Frontend Version**: 1.45.0

### Added
- System initialization now has a standard administrator bootstrap: the first registered user automatically receives the `system_admin` role, and deployments can instead seed an administrator at startup with `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_PASSWORD` and `INITIAL_ADMIN_EMAIL` (created with `must_change_password` enabled, subject to the shared password policy). This replaces the manual database role update previously needed after forking the project
- Backend reachability detection now distinguishes a confirmed gateway outage (repeated 502/503/504) from a browser-blocked connection (repeated network-level failures), which is what an untrusted or self-signed certificate looks like on an intranet. A blocked connection shows a non-modal banner with certificate guidance and a page reload action rather than claiming the service is unavailable, and the banner clears automatically once the browser accepts the connection
- Authentication is now resilient to browser-blocked TLS connections: token refresh and profile loading keep the stored session when no HTTP answer arrives instead of raising a false session expiry or clearing credentials, and a failed login caused by a blocked connection shows certificate guidance with a Reload page button instead of a misleading `Network Error` or login failure. Auth requests also use a shorter timeout so a stalled handshake no longer leaves the reader waiting 30 seconds

### Changed
- The Task Assignment → Applications submenu uses the viewport's available height (`calc(100vh - header height - 20px)`) as its popup limit, so the internal scrollbar appears only when the menu items genuinely do not fit instead of showing up while plenty of space remains

### Fixed
- After a period of inactivity on an intranet deployment with a self-signed certificate, returning to log in no longer logs the user out with a session-expired message, displays a confusing login failure, or waits on a long timeout; trusting the site certificate and reloading the page recovers the session

---

## [1.47.2] - 2026-12-19

**Backend Version**: 1.47.2
**Frontend Version**: 1.44.2

### Added
- Registration and every password add/update path now enforce a shared password policy: at least 8 characters including at least one uppercase letter, one lowercase letter, one number, and one special symbol. The backend validates it on registration, password change, admin password reset, and user creation schemas, while the frontend mirrors the same checks for instant feedback
- Password forms (registration, forced password change, profile password change, admin create-user and reset-password dialogs) now show a live rule checklist that starts neutral grey and lights each rule green as it matches; submit buttons stay disabled until the password satisfies every rule, so an invalid password can no longer fail silently

### Changed
- Password forms no longer display the previous inline policy error message; the live rule checklist is the single validation feedback
- The Task Assignment → Applications submenu now scrolls inside its own bounded popup with a thin scrollbar and contained overscroll instead of stretching past the viewport, so long application lists no longer trigger the browser scrollbar or page jitter and bottom entries remain easy to select

---

## [1.47.1] - 2026-12-16

**Backend Version**: 1.47.1
**Frontend Version**: 1.44.1

### Added
- App Diff HTML reports (browser export and CI renderer) now identify the compared releases in the report title (`App Diff - ref1 -> ref2`) and show the registered application name in the version matrix, metadata, and per-pair commit section
- Both App Diff and release HTML reports now follow the browser or system light/dark preference via `prefers-color-scheme`, with complete dark palettes for surfaces, tables, links, status badges, stat cards, and diff highlights

### Changed
- App Diff status verdict badges (`Contained`, `Missing commits`, etc.) now align with the commit counts on the same centered line
- The App Diff row drawer opens at a responsive width (`min(100vw, clamp(640px, 56vw, 900px))`) while continuing to overlay the page without shrinking the version matrix
- App Diff reports no longer hyperlink commit hashes; hashes stay readable as plain text so reports shared with stakeholders do not expose repository commit URLs
- The App Diff application matrix row is now highlighted as the application row in the server-rendered report, and the report includes the registered application name in the response so aliases are used only for dependency-database queries

---

## [1.47.0] - 2026-12-15

**Backend Version**: 1.47.0
**Frontend Version**: 1.44.0

### Added
- LLM configuration is now per feature. `page_agent` and `release_note_summary` each carry their own enabled switch, model, base URL and API key, and either can inherit the shared base LLM or override it. Resolution runs feature override, then base LLM, then the `LLM_*` environment defaults, so deployments that only configure `.env` keep working unchanged. A feature can be disabled while the base stays on, and a keyless local provider is accepted because the authorization header is only sent when a key exists. The admin LLM settings page shows the base configuration plus one card per feature, and saving either card dispatches the existing configuration-change events so open pages refresh
- `GET /api/v1/llm/config` accepts a `feature` parameter and returns the effective configuration for that feature (defaulting to `page_agent`); `GET` and `PUT /api/v1/rbac/settings/llm` return and save the base configuration, the environment defaults and each feature's override, with API keys redacted in audit logs

### Changed
- System settings were split from one large view into section components (`GeneralSection`, `LlmSection`, `NotificationSection`, `EmailDeliveryEditor`, `AppearanceSection`, `ConfluenceSection`) behind a shared composable. The section navigation is now card-based with no truncated labels and scrolls horizontally on narrow screens, and the overall layout and styles were refined
- The release notes AI summary reads the `release_note_summary` feature configuration and keys its cache by provider base URL and model, so switching providers does not serve a summary generated by the previous one. A disabled feature returns its unusable reason before the cache is read

---

## [1.46.2] - 2026-12-12

**Backend Version**: 1.46.2
**Frontend Version**: 1.43.1

### Added
- The aggregate release note answers one question in one call: what does this release carry? `POST /api/v1/release/aggregate-note/build` compares the application between two refs and, from the dependency database's own records, adds every pinned package the span moved - each compared between its two versions and rendered like a release note, with the same categorized sections, ticket links and authors. The optional `summarize` flag runs one AI pass over the application's commits; package sections stay deterministic, so a release with fifty packages does not cost fifty model calls. A package that cannot be compared is `skipped` with its reason or `failed` with the provider error, never silently missing, and an application the database holds no record for degrades to its own comparison (`dependency_source = "none"`) rather than guessing at packages. `POST /api/v1/release/aggregate-note/plan` returns the versions alone for a preview that needs no comparison
- `docs/RELEASE_NOTE_API.md` documents the call for a CI pipeline: authentication with a personal access token, every field of the request, what each response field means, the preconditions (the repository must be registered as an application, the dependency database and the LLM must be configured), the `jq` snippet that assembles the returned sections into one markdown document, and a gate a pipeline can use when a degraded note should fail the build

### Fixed
- The aggregate release note endpoints declared the caller's repository access and never used it, so any authenticated user could build a note for any repository. Both `build` and `plan` now refuse an ungranted `(project_key, repository_slug)` with 403 before any comparison runs, which is what makes the endpoints safe to call from CI with a service account's token
- Notification emails now carry the facts of their own scenario: a review assignment names the pull request, project, repository and reviewer; a delegation names the role, the counterparty and the expiry; a token reminder names the token, its expiry and the days left; a system alert names the pull request and the failed record. The facts are listed under the message in both the HTML and the plain-text part. The admin "Send Test Email" action waits for the answer instead of scheduling it and reports `sent`, `skipped` (with the reason) or `failed` (with the provider's response), so a refused delivery no longer shows as a success

---

## [1.46.1] - 2026-12-10

**Backend Version**: 1.46.1
**Frontend Version**: 1.43.0

### Fixed
- Settings: a saved value whose key names a credential (`api_key`, `secret`, `password`, `token`, `credential`) is written to the audit log masked as `*****`. A cleared setting stays visibly empty, so it reads as cleared rather than as set to a hidden value. The log is copied and shipped far more widely than the database the value belongs to
- App Diff compares the releases in the order they were picked, not in the order their dates put them. One version is often built several times (`1.2.3-1001`, `1.2.3-1002`) and a later build can carry the earlier date, so the date decided the direction: the pair was read the wrong way round and the commits between the two builds went missing. Each pair now runs from the release picked first to the one picked next, and the dates ride along for display only. The cached answer is keyed by that order as well, so the same two refs the other way round is a new comparison rather than a hit on the reverse one
- App Diff and the dependency graph: Refresh now asks the dependency database again instead of answering from the cached graph. A tag can be moved to a later commit and built again, which changes the record held under that same ref - until now the cached graph (an hour by default) kept the previous build, so the page reported dependency versions that were no longer at that tag, and App Diff's own Refresh never reached that cache at all. `/release/dependency-graph/read` takes the same `refresh` flag. A rebuild can only appear once the database answers with the newest build for the ref; the contract now states that requirement explicitly

---

## [1.46.0] - 2026-12-09

**Backend Version**: 1.46.0
**Frontend Version**: 1.43.0

### Added
- The HTTP email provider's call document is now edited at runtime instead of in code. URL, method, headers, payload and timeout live in the `email_delivery` system setting under `/myadmin/settings`, every field optional and falling back to its environment value, so a deployment can retarget the gateway without a rebuild. `{{token}}` resolves `EMAIL_API_TOKEN` at send time and is never stored or returned, and the payload placeholders are a closed set validated on save
- The Email Delivery editor reports JSON validity in its status bar with line and column, offers Format JSON, and marks unsaved changes. It shows whether the document is the environment default or a saved configuration, and Reset asks for confirmation and deletes the stored row rather than pinning today's defaults

### Fixed
- Notifications claimed `channel="email"` even when no email left the system. The stored channel now reflects what actually reached the reader: with the type's email switch off, no recipient address, or no configured provider the row is created as `in_app`, and only a deliverable email is recorded as `email`
- Review assignment, review completion, delegation expiry, PAT expiry and system alerts each send their own subject and body through the configured gateway, rather than sharing one generic message

### Changed
- Notification preference defaults and the admin API now expose only the per-type email switch. The retired `in_app_enabled`, `slack_enabled` and `channel_enabled` keys are gone from the backend schema, the frontend types and the settings page; legacy payloads that still carry them keep loading, and email gating reads `email_enabled` alone

### Documentation
- The notification configuration guide documents the runtime-editable call document, the placeholder set and the `in_app` fallback, and marks Slack as planned rather than implemented. The OpenSpec `email-delivery` spec records the new requirements

---

## [1.45.0] - 2026-12-08

**Backend Version**: 1.45.0
**Frontend Version**: 1.42.0

### Added
- Email delivery now has a provider abstraction with SMTP and a generic HTTP email API. SMTP wins when both are configured; otherwise the HTTP API is used, and with neither configured email is skipped instead of failing the notification. Delivery failures stay isolated from the request, with counters and latency metrics, and the configuration guide documents both paths
- Delegation expiry and personal access token expiry now emit email notices. PAT reminders fire seven days before expiry and are deduplicated per token, so the periodic cleanup cannot warn twice
- The sign-in landing page gained a subtle animation and a copyright line

### Fixed
- The App Diff HTML report printed its generated timestamp and commit dates in UTC while the on-screen export used the viewer's local timezone. Reports now render in the configured application timezone, and callers can pass `?timezone=Asia/Shanghai` (any IANA name) to match a specific UI locale; invalid names are rejected with 400. The download filename uses the same timezone

### Changed
- Notification preferences moved from user self-service to a system-wide admin setting. `/myadmin/settings` now hosts one email switch per notification type plus a Send Test Email button, stored in `system_settings` under `notification_preferences`; reads and writes require `manage settings`, so only system administrators can change them and users can no longer silence important notices by leaving an option off
- The user-level preference API, SQLAlchemy model, menu entry, page and translated labels were removed; the old bookmark path now redirects to admin settings. Email gating reads the administrator's switches and fails open if the setting cannot be read, so a settings-store outage does not suppress notifications
- The notification menu is a single Inbox entry again; preferences are no longer a user-facing submenu

### Documentation
- OpenSpec now records the email-delivery design and the synced `email-delivery` spec; the notification configuration guide and PRD were updated to describe admin-managed preferences and the admin-only test endpoint

---

## [1.44.1] - 2026-12-03

**Backend Version**: 1.44.1
**Frontend Version**: 1.41.1

### Fixed
- Notification preferences: the page failed with 422 on every visit, because the single-notification routes accepted any path segment and read "preferences" as an id. They now live behind an explicit `/notifications/items/{id}` segment, so every sub-path of the router starts with a literal and no endpoint can be handed another one's URL - declaration order no longer decides which handler runs. **Breaking**: `/notifications/{id}` and `/notifications/{id}/read` became `/notifications/items/{id}` and `/notifications/items/{id}/read`; the frontend call sites moved in the same release
- Notification board: "Load more" failed with 422 as soon as the window grew past the first load. The window grew by asking for a bigger `page_size` (200, 300 ...) while the list endpoint caps it at 100; it now grows one server page at a time, so the board can hold the whole queue
- Release changelog script: the previous tag is found reliably again. A version carrying a pre-release or build suffix (`1.45.0-rc1`, `1.45.0+build.3`) used to abort the lookup and fall back to the last 20 commits, and a tag written with fewer segments (`v1.44`) could be picked as older than it is. Both sides are now reduced to their numeric release segments before comparing, so a generated section covers exactly the commits since the last release

---

## [v1.44.0-frontend] - 2026-12-03

**Backend Version**: 1.44.0 (unchanged)
**Frontend Version**: 1.41.0

### Changed

- Notification board: the cross-column pager is gone. The board loads a growing window (100 messages, then "Load more"), so a priority column can no longer look empty while its unread cards sit on another page; the acknowledged fold now sticks to the bottom of its column instead of scrolling out of reach, and the chips that repeated the column counts were removed so there is one place to read "how many". The silent 30-second poll went with them - the board refreshes on action or on the refresh button rather than letting numbers change under the reader
- Notification cards are operable from the keyboard: the related-item action is a real link, the fold announces whether it is open, and the icon-only buttons carry accessible names. Metadata moved from 11px secondary text (about 2.8:1) to 12px regular (about 5.4:1), and read cards recede through their surface instead of through opacity
- Notification board colour: four accent hues reduced to two that mean something (red "act now", amber "act soon") and the per-card colour bar removed, since a column already declares its priority; the board's depth now comes from tokens, so the hover reads in dark mode too
- Sign-in: visible field labels with proper `name`/`autocomplete` attributes, Enter submits, and the fields disable while the request runs; the split layout, its copy and the theme/language switchers were brought onto one spacing and dark-mode footing
- Admin console: navigation and the remaining admin screens moved into i18n, so the console no longer mixes hardcoded English with translated labels

### Fixed

- Light-theme secondary text measured 3.08:1 on white - below AA for the commit ids, timestamps and hints it carries. The token now reads 5.2:1 while staying quieter than body text
- Hardcoded colours in the commit table, avatar upload, review detail, releases view and filter builder replaced with Element Plus tokens, so dark mode no longer shows light-only surfaces
- Score analytics and the app shell: spacing that repeated as inline styles now comes from a small 4px-grid utility set, so it can be adjusted in one place instead of per screen

---

## [1.44.0] - 2026-12-02

**Backend Version**: 1.44.0
**Frontend Version**: 1.40.0

### Added
- Task Assignment now shows the issue severity the AI review reported for each row: one circular badge per level (C/H/M/L) carrying how many issues wear it, laid out two per line so the column stays narrow. Hovering a badge spells the level out and lists the first three issues with their file and description, summarising the rest. The badges live in a shared `IssueSeverityChips` component that the review list renders too, so the two pages cannot drift apart
- The notification board separates what still needs attention from what has been handled: every priority column lists its unread cards first and folds acknowledged ones beneath a "Read (N)" divider that opens on a click and closes on the next. Marking a card read - by its own action or by opening it - moves it into that fold straight away instead of leaving it dimmed in the queue, and filtering the page to read notifications opens the folds so the filter does not land on an apparently empty board

### Fixed
- Review scores: the PR ID link no longer draws two underlines on hover; Element Plus paints its own underline under a link that already carried one
- Review scores: a long branch pair is no longer printed twice. The cell shows one line, each side shrinking and ellipsizing inside the column, and the full name stays in the tooltip
- Backend: `cryptography` and `psutil` are declared dependencies now, so a fresh environment installs what the application imports instead of failing at runtime

---

## [1.43.3] - 2026-11-30

**Backend Version**: 1.43.3
**Frontend Version**: 1.39.3

### Fixed
- Combined release notes now carry contributors: the aggregate answer includes a `contributors` field built the same way the single-repository credits are (application commits and every compared package's commits alike, one entry per person), and the combined pass fills the credits panel instead of leaving it empty
- Combined release notes no longer fail their AI pass every time: the comparison returns pydantic commit models while the summarizer expected plain dicts, so the pass crashed on the first commit and degraded; commits are now flattened once and shared by the summarizer, the renderer and the credits
- Combined package panel no longer freezes: changing the tag or the previous tag left the sections of an old generate pass on screen (hiding the typed-versions preview) and would save a stale package snapshot under the new tag; any tag/version change now clears the combined results and refreshes the preview
- System Settings dialogs (banner, festival, Confluence target) were clipped inside their card and flickered on scroll; all three now render with `append-to-body`

### Changed
- Login page: calmer aurora (opacity 0.25, blur 110px), a three-layer star-dust field (twinkle + slow sink, static under `prefers-reduced-motion`) and a refreshed language-switcher mark with layered glyphs

---

## [1.43.2] - 2026-11-23

**Backend Version**: 1.43.2
**Frontend Version**: 1.39.2

### Fixed
- My Dashboard "Recent Reviews": reviewer column was blank because the list endpoint returns one row per PR with reviewers in `all_reviewers` (the `reviewer`/`reviewer_info` fields stay null); the column now renders the same three-way display as the reviews list - primary reviewer (own assignment first) with a `+N` badge and a hover tooltip listing every reviewer, plus an "Unassigned" tag for empty slots
- Admin panel alignment: sidebar header was ~65px tall against a fixed 60px top header, so the two top borders and the first menu item sat a few pixels off; both are now exactly 60px high

### Changed
- Login page background: deeper canvas gradient with a calmer aurora layer (opacity 0.25, blur 110px) so the glow no longer dazzles against the lighter canvas
- Login page ambient animation: three-layer star-dust field (warm white / sky / teal specks with halos, staggered 9-17s twinkle, slow sinking drift) with a static fallback under `prefers-reduced-motion`
- Language switcher mark: the A/文 glyphs now stack into one compact layered mark in bold theme text colour, with depth from overlapping layers and automatic white inversion on the dark auth glass tile

---

## [1.43.1] - 2026-11-22

**Backend Version**: 1.43.1
**Frontend Version**: 1.39.1

### Added
- Notification triggers: delegation expiry warnings (7 days ahead, high priority) and expiry notices to delegatee and delegator, wired into the delegation cleanup task with idempotent dedupe
- Notification triggers: system alerts to review/system admins when AI review ingestion fails (one alert per PR, best-effort delivery)
- System brand logo: white-tile mark on auth cards and app header, full lockup on the auth brand panel, favicon and apple-touch-icon (quantised assets, ~96KB total)
- Reviews page: severity column for issues

### Changed
- Notification page re-designed as a priority board: always-visible Urgent/High/Normal/Low columns, full-height layout with in-column scrolling, compact stat chips and filters
- Notification bell popup widened (420px) with wrapping text - no more horizontal scrollbar
- Login landing page: unified navy canvas (aurora and grid span the whole page, no seam between form and brand), floating theme-aware form card, glass tile for theme/language switchers, logo and title aligned on one line
- Clicking a delegation notification now navigates to Delegation Management

### Removed
- Legacy `public/auth-bg` photo carousel assets (3.9MB) and unused `favicon.svg`

---

## [1.43.0] - 2026-11-21

**Backend Version**: 1.43.0
**Frontend Version**: 1.39.0

### Added
- Combined release notes folded into Release Notes: for repositories registered as applications in the project registry, the generate panel offers an "Include packages" switch — one generate pass covers the application's own rendered release note plus one rendered section per package the span moved (categorized sections, JIRA ticket links, authors, three languages), with the one optional AI summary over the application's scope
- Dependency version preview before generating: once the switch is on and both tags of the span are filled in, a lightweight `POST /api/v1/release/aggregate-note/plan` answers (debounced) what each package version declares, so the versions are on screen before anything is generated
- Combined releases save as a version release of their own: a new `note_kind` (single/combined) plus a `packages_snapshot` on `ReleaseNote` (migration 041), a combined save taking the tag slot over any existing release, and a "Combined" badge on the release list
- "Full Changelog" hyperlinks between versions: the application section links to the application's comparison, and each package section to the comparison between the two versions it moved between, on the package's repository

### Changed
- Release notes editor layout: Tag/Version, Previous Version and Release Title share one line, leaving the vertical room to the notes themselves
- Unchanged packages no longer appear in the note markdown — the page still shows them, the release note only says what moved
- The standalone Combined Release Notes page is retired; `/releases/combined-notes` redirects to Release Notes, where the capability lives now

---

## [1.42.0] - 2026-11-18

**Backend Version**: 1.42.0
**Frontend Version**: 1.38.0

### Added
- Distributed tracing via OpenTelemetry, opt-in with `OTEL_ENABLED=true` (requires the `monitoring` extra and a collector — a Jaeger all-in-one joins the monitoring stack for local use): FastAPI requests, SQLAlchemy queries, Redis calls and Git provider HTTPX calls become spans automatically, `/api/health*` and `/api/metrics` probes are excluded, spans carry the service name and environment, and every log line carries the trace and span ids (`-` when tracing is off) so a slow request in the logs jumps straight to its span view
- `/api/health/ready` joins `/api/health` as the readiness probe: it really probes MySQL (`SELECT 1`) and Redis (`PING`) with a short timeout and answers 503 with the failing component named when either is down, while `/api/health` stays the dependency-free liveness answer — a running process with a dead database is no longer reported as healthy

### Changed
- The repository access picker on the admin System User and Git User pages reads as a two-level tree instead of one long checkbox column: a project is the parent row (bold, with a picked count) and its repositories are the indented children beneath it, checking a project takes all of its repositories at once, a half-picked project shows the mixed state on its checkbox, and a filter box narrows the tree to the rows a name matches
- The `monitoring` extra no longer declares `opentelemetry-api` and `sentry-sdk[fastapi]`, which were never wired into the code — dead dependencies that pretended observability existed (they return when tracing and error tracking are actually installed)

### Dependencies
- Grafana moves to host port 3030 so the monitoring UI and the frontend dev server (port 3000) can run side by side; the container port and provisioning are untouched

---

## [1.41.1] - 2026-11-17

**Backend Version**: 1.41.1
**Frontend Version**: 1.37.1

### Added
- JIRA ticket keys in an App Diff commit subject link to the configured JIRA instance, the way the release notes read them — in the drawer's commit cards and in the exported HTML report, and staying plain text when no JIRA base URL is configured

### Changed
- The App Diff drawer reads every pair a row carries at once: a comparison spanning three or more releases shows all of its pairwise commit comparisons one after another (timeline on top as the map, a section per pair below), and a timeline edge brings its pair's section into view instead of trading the pair on screen for another — a row no longer makes the reader walk its pairs one click at a time

### Dependencies
- Update menu navigation for dashboard

---

## [1.41.0] - 2026-11-17

**Backend Version**: 1.41.0
**Frontend Version**: 1.37.0

### Added
- A repository insights page (`/insights/repository`) answers the question the personal dashboard cannot: how is *this* repository doing? Pick a project and optionally one of its repositories, and one backend reading (`GET /api/v1/insights/repository`, cached for a minute) returns six KPIs (reviews, open PRs, average score, high-score rate, unassigned work, active reviewers), a review/assignment trend, an average-score trend, PR status and reviewer workload distributions, and the last ten reviews. Counting and grouping happen in SQL rather than by pulling rows into the browser, and every query is limited to the caller's repository grants — a scope they hold nothing for answers with an empty reading. The page polls every 30 seconds, pauses while the tab is hidden, and keeps the last good reading when a poll fails
- The insights page also reads the existing SSE stream: `review_created` and `review_updated` carry `project_key` and `repository_slug`, so a review landing in the scope on screen refreshes the reading within a moment (a burst of events collapses into one refresh). Pages no longer have to take over the stream's single callback to watch it — `SSEService.addReviewListener`/`removeReviewListener` fan the parsed event out to any number of watchers, alongside the callback the stream's owner still gets
- A score or an assignment changing rides the same stream under its own name (`score_updated`, `assignment_updated`), carrying the same payload the review events do, so a page watching a repository stays current even when no review was written: submitting a score announces itself, the assignment it completes announces itself, and a status moved from the task-assignment page does too. The broker needed no changes — it already passes the event name through and filters frames by repository grant — and a publish failure never fails the write it accompanies

### Fixed
- The refresh the events trigger actually shows the change now: a write to a repository drops the insights cache entries for it (single-repository and project-wide readings alike) before the page refetches — previously the refetch was served the very entry the write had made stale, and the page re-displayed the old numbers for up to a minute. The insights page also opens the stream itself when no other page has, so landing on it directly no longer means watching a stream nobody opened

### Changed
- The dashboard's View Analytics / View All pair, the shared filter popover (tag alignment with Clear All, dark-theme borders on the search box and popover), and the App Diff matrix's column widths were restyled

---

## [1.40.0] - 2026-11-16

**Backend Version**: 1.40.0
**Frontend Version**: 1.36.0

### Added
- Notification events now ride the SSE stream. Creating a notification (for example when a task is assigned to a reviewer) publishes a `notification` event on a second Redis channel that the broker delivers only to the addressed user's connections; the bell refreshes its badge and popup within a moment instead of waiting up to 30 seconds for the poll, which stays as the fallback. Review events (`review_created`, `review_updated`) and their per-repository filtering are untouched
- App Diff reads a package's commit comparison in a drawer instead of inside the matrix row. Clicking a row opens a side panel with the package's version timeline on top — one node per release, each edge the pair whose commits can be read — and the selected pair's comparison below: the verdict and counts, then the commits side by side (gained on the left, not held on the right) as cards with subject, author, date and link. The old three-level nesting (row → per-pair block → "show commits") is gone: the drawer shows everything at once, and rows without a comparison are not clickable. A "Not contained" column that holds commits announces itself with a red heading and a bordered, tinted box

### Fixed
- The notification bell keeps its popup in step with its badge. The poller compared the unread count with the length of the popup list and skipped the fetch whenever that list was still empty, so the first task assigned to a reviewer raised the badge and left the popup blank until a page reload. The list is now refetched whenever the count moves in either direction, and again when the popup is opened
- App Diff now reads its colours from theme-aware diff tokens (`frontend/src/styles/diff-status.css`): the matrix's RAG row tints, move glyphs and a new version chip derive from the Element Plus status palette, so a custom accent still flows through. The dark theme mixes a far stronger fill and switches the ink to the ramp's brighter shades — the light-theme mixture all but disappeared on the dark surface. A legend under the verdict names what each colour says, and the commit comparison's missing-commit highlight uses the same tokens
- SSE connection limits were advisory: pruning the oldest connection of a user who opened one tab too many only removed it from the ledger and left it streaming. The pruned stream is now actually ended, so the ledger and the real connection count stop drifting apart
- A consumer that cannot keep up (paused tab, stalled proxy) used to have events silently dropped while staying connected and stale forever; its stream is now closed so the browser reconnects, refetches and resyncs
- The browser client no longer gives up on SSE after 15 failed reconnection attempts (roughly 8 minutes of outage); it retries forever with the exponential backoff capped at 30 seconds, and the tab-visibility handler keeps resetting the attempt counter

### Changed
- [Refactor] Enhance app diff styles
- [Refactor] Enhance sse connection and recovery

### Dependencies
- Update script of version publish and skill

---

## [1.39.0] - 2026-11-16

**Backend Version**: 1.39.0
**Frontend Version**: 1.35.0

### Security
- Outbound calls to Bitbucket Cloud/Server, GitHub Enterprise and the dependency API now verify TLS certificates. All six call sites used `httpx.AsyncClient(verify=False)`, so a man in the middle could read the personal access tokens those requests carry. `OUTBOUND_TLS_VERIFY` (default `True`) keeps an escape hatch for on-premise hosts with self-signed certificates
- Review write endpoints (`POST /reviews`, `PUT /reviews/{project}/{repo}/{pr}`, `PATCH .../status`) now require either a valid user token or a request signed with `WEBHOOK_SHARED_SECRET` (`X-Webhook-Timestamp` plus `X-Webhook-Signature: sha256=HMAC(secret, "<timestamp>.<raw body>")`, 5 minute clock skew). They previously accepted anonymous writes so git providers could post PR data without a token. With no secret configured they require a token, so an unconfigured deployment fails closed
- Logging in locks the username for `LOGIN_LOCKOUT_MINUTES` (default 15) after `LOGIN_MAX_FAILED_ATTEMPTS` (default 5) consecutive failures. The counter lives in Redis so it is shared by all workers; unknown usernames are counted too, so the response does not reveal whether an account exists, and a successful login clears it
- The SSE stream is authenticated with a one-shot ticket from `POST /api/v1/sse/ticket` (60 second lifetime, spent on first use) instead of the JWT in the query string, which landed in browser history, proxy access logs and `Referer` headers. `EventSource` cannot send an `Authorization` header, so the frontend fetches a fresh ticket for every (re)connection; `?token=` is only accepted when `SSE_ALLOW_TOKEN_QUERY` is turned on
- Replaced `python-jose` with `PyJWT`. `python-jose` is unmaintained and carries unfixed advisories in the versions this project pinned; the token format and signing algorithm (`HS256`) are unchanged

### Changed
- Dropped `passlib[bcrypt]`: passlib 1.7.4 has been unmaintained since 2020 and is incompatible with the bcrypt releases it wraps. The code always imported bcrypt directly, so `bcrypt>=5.0.0` is now a direct dependency
- Refreshed the whole dependency set in `uv.lock` (90 packages) against the current releases
- The review list, the review detail and live updates are scoped by repository grant alone. A reader now sees every review in the repositories they are granted, whether or not they author or review that PR; a non-admin used to see only their own assignments and self-raised PRs, which hid the rest of the queue from a reviewer admin holding wider grants. `my-tasks` is untouched and remains the personal view
- `require_permission` is the only authorization entry point again: the per-resource `Depends()` constants it replaced were never attached to a route, so they guarded nothing while reading like a guard. The rule is written down in `AGENTS.md`
- CI now audits both dependency trees (`pip-audit`, `npm audit --omit=dev`) and fails a pull request whose coverage drops below 60%
- Reformatted the codebase with ruff 0.17, whose Markdown code-block formatting also touched the samples in `AGENTS.md`

### Fixed
- `GET /api/v1/reviews/statistics` returns `INTERNAL_SERVER_ERROR` again instead of numbers. The per-status breakdown read columns off a `select()` through `.c`, which SQLAlchemy 2.0 does not provide, so every call that reached the query failed with `'Select' object has no attribute 'c'`; the counts are now a single grouped query
- Live updates now fire for a re-posted review. An upsert that only changed an existing review published no SSE event and left the cached review lists in place, so a page with real-time updates on kept showing the old rows; updates publish `review_updated`, the broker forwards the publisher's event name instead of always labelling the frame `review_created`, and the frontend refreshes on either event. A brand new review still arrives as `review_created`
- The offline API documentation renders again: `/api/docs` and `/api/redoc` are generated pages that start their bundle from an inline `<script>`, and the `script-src 'self'` policy registered in 1.38.0 blocked it, so the page loaded and stayed blank. Those two pages now carry a CSP that allows inline scripts; every other response keeps the stricter policy
- In the frontend image, nginx's static-asset regex claimed `/api/…` paths ending in `.js` or `.css`, so the offline Swagger bundle under `/api/static-offline-docs` was looked for on the web server's disk and answered 404 — another way to reach a blank docs page. `/api/` is now a `^~` prefix location, which takes precedence over the regex

### Upgrade Notes
- Set `WEBHOOK_SHARED_SECRET` if a git provider (or any machine client) posts review data over HTTP without a user token; otherwise those calls now return 401. Sign each request as described above, or give the caller a Personal Access Token and send it as `Authorization: Bearer pat_...`; `scripts/webhook_curl.sh` signs a request for you
- Leave `OUTBOUND_TLS_VERIFY=True` unless an on-premise server serves a self-signed certificate
- Tune `LOGIN_MAX_FAILED_ATTEMPTS` / `LOGIN_LOCKOUT_MINUTES` when the defaults do not fit; users see a 429 with the retry window when locked
- Leave `SSE_ALLOW_TOKEN_QUERY=False`. Unset it only for a client that still puts the JWT in the stream URL; the bundled frontend asks for a ticket instead and needs no configuration
- Nothing to do about `python-jose` unless an out-of-tree integration imported it directly; the project only used it for access-token encoding


---

## [1.38.0] - 2026-11-15

**Backend Version**: 1.38.0
**Frontend Version**: 1.34.0

### Security
- `POST /api/v1/llm/proxy/{path}` now requires authentication. It previously forwarded every request to the configured LLM provider with the server-side API key without verifying the caller, so anyone able to reach the API could spend the provider quota and use it as an open proxy. The PageAgent client sends the caller's JWT instead of a placeholder; the backend verifies it and still substitutes the provider key, so the user token is never forwarded upstream
- Escaped global search result titles before adding highlight markup. Titles come from the backend (PR, review and project names — text users control) and were injected through `v-html`, so a title containing markup executed in every reader's browser. The query is now escaped before being used as a regular expression (also fixing an exception on invalid patterns) and the output is passed through DOMPurify, which allows only `<mark>`
- Production startup is validated at boot: a `model_validator` refuses to start when `ENV=production` and `SECRET_KEY` is the development default or shorter than 32 characters, or when `BACKEND_CORS_ORIGINS` contains `*`, `DEBUG=True`, or `ID_OBFUSCATOR_SALT` is still the default. A known secret key allowed forging a JWT for any user
- Registered `SecurityHeadersMiddleware`, which was defined but never added to the application, so API responses carried no CSP, HSTS or clickjacking protection. Responses now include a Content-Security-Policy (same-origin scripts, inline styles allowed for the App Diff HTML report, `frame-ancestors 'none'`), HSTS, `Referrer-Policy: no-referrer` and a modern `X-XSS-Protection: 0`

### Upgrade Notes
- A production instance now refuses to start when `ENV=production` and `SECRET_KEY` is still the development default or shorter than 32 characters, `BACKEND_CORS_ORIGINS` contains `*`, `DEBUG=True`, or `ID_OBFUSCATOR_SALT` keeps its default. Set all four before deploying; the startup error names every offending value
- API responses now carry a Content-Security-Policy. Inline styles stay allowed (the App Diff HTML report needs them) but inline scripts and external script origins are blocked
- `POST /api/v1/llm/proxy/{path}` requires a valid access token. The built-in PageAgent sends the signed-in user's JWT, so no configuration change is needed unless a client calls the proxy directly

---

## [1.37.2] - 2026-11-14

**Backend Version**: 1.37.2
**Frontend Version**: 1.33.0

### Changed
- User Profile page redesigned as a left navigation panel (fixed 220px width, immune to language switching) with the content on the right, mirroring the admin section layout; the card header now shows the current panel label
- Removed all nested horizontal tabs: the My Delegations Received/Sent switch is now an in-place radio label, and panels toggle without Element Plus tabs
- User Info tab uses a two-column layout (avatar on the left, compact profile info on the right)
- Unified header button styles across all profile tabs (Create Delegation / Refresh / Generate New Token / New Template: primary, default size, icon)
- Element Plus locale now follows the UI language globally (pagination, date pickers, empty states, confirmation buttons in en / zh-CN / zh-TW)
- [Style] Enhance user info page and navigation bar
- [Style] Adjust profile page layout and UI styles
- [Refactor] Continue to enhance i18n and styles for other tabs of user profile
- [Refactor] Enhance i18n in all reviews related page

### Fixed
- App Diff page: repaired a broken CSS fragment that made the frontend build fail
- Profile page: full i18n coverage for every tab including PAT management, My Comment Templates, My Sessions, Role Delegations, Appearance (new `profile` namespace, ~190 keys per language) and the password form validation messages
- Profile navigation no longer shifts or flickers when switching languages

---

## [1.37.1] - 2026-11-14

**Backend Version**: 1.37.1
**Frontend Version**: 1.32.1

### Added
- App Diff page can export the current comparison as a standalone HTML report (`Export` button next to `Refresh`), sharing the release comparison report's style and i18n (en / zh-CN / zh-TW)
- New backend endpoint `POST /api/v1/release/apps/diff/report` for CI pipelines: renders the same comparison as a self-contained HTML document (or `?format=json`), with `?download=true` adding an attachment filename; authenticated with a Personal Access Token and the caller's repository grants, same as the diff endpoint

### Fixed
- PAT management page: `Created`, `Expires` and `Last Used` no longer display shifted by the local timezone offset (the stored local wall-clock time was wrongly re-interpreted as UTC)

### Changed
- [Refactor] Update to restrict admin role revoke

---

## [1.37.0] - 2026-11-12

**Backend Version**: 1.37.0
**Frontend Version**: 1.32.0

### Added
- Repository access management: new `user_repository_access` table (migration `040`) binding users to `(project_key, repository_slug)` pairs, with backfill for existing PR authors
- Project/review lists, score history, dependency graph, app diff, release notes and statistics are now filtered by the viewer's granted repository pairs
- Task assignment auto-grants the repository to the reviewer (and linked system users) when a review admin assigns a task
- PR authors are automatically granted their repository on `POST /reviews` (`ensure_author_grants`)
- `replace_access` synchronizes grants across the git user and its linked system users, so manual edits no longer leave stale automatic grants
- Release diff, release notes and dependency-graph endpoints validate the requested repository pair against the caller's grants (`ensure_pair_granted`)

### Fixed
- Reviews and Task Assignment pages translate the "Updated" table header (zh-CN / zh-TW)
- Row actions on Git User / System User pages no longer overflow; Projects action moved into the More dropdown
- More-button dropdown works when wrapped in a tooltip (native `title` used instead)

### Changed
- App Diff expanded rows: commit id links to the provider, author and date shown per commit, full message on hover; "Not contained" commits highlighted in red with a warning heading
- Reviewer activity trend chart enhancements; filters on Git User / System User pages improved

### Breaking Changes
- Project visibility is now driven by explicit repository grants instead of role scope; admins are not exempted. After running `alembic upgrade head`, grant admin accounts and legacy reviewers/score submitters their repositories manually.

---

## [1.36.2] - 2026-11-08

**Backend Version**: 1.36.2
**Frontend Version**: 1.31.2

### Changed
- Admin Dashboard rebuilt with a modern layout: page header (title, subtitle, refresh), semantic-colour stat cards with loading skeletons and hover lift, neutral quick-action card grid, and responsive panels for recent audit logs and active sessions
- Admin Dashboard data loading: sessions are fetched once for both the count and the recent list, all panels reload together from the header refresh button, and the four headline numbers degrade gracefully when an API fails
- A shared card style now applies across all admin pages (16px radius, semantic borders/background, subtle shadow, hover lift, dark-theme overrides, responsive padding). Scoped to `.admin-page`, so non-admin pages and the Dashboard's own stat/panel cards are untouched; nested cards and `shadow="hover"` cards are handled separately
- Role Management: "Add Role" shortened to "Add"; Edit/Delete changed to icon-only buttons with tooltips, matching other admin pages

### Added
- `common.add` translations (en / zh-CN / zh-TW) and `admin.dashboard` labels for the page header and session table columns
- `AdminDashboardView.test.ts`: 7 tests covering headline numbers, shortcuts, recent activity, empty state, API failure, request de-duplication and refresh

---

## [1.36.1] - 2026-11-07

**Backend Version**: 1.36.1
**Frontend Version**: 1.31.1

### Changed
- Release notes kudos: chips show a pure reaction icon + count again; hovering a chip lists the readers who gave kudos (up to 8 names, then a "+N more" line)
- System settings layout: "System Setting" and "AI Assistant" now sit side by side, stacking on narrow screens
- System settings buttons: Edit/Delete in the Reviews Banner list are icon-only with tooltips; all three "Add" buttons share one style (primary + Plus icon + short "Add" label)
- AI Assistant toggle description moved to its own line below the switch, with wording that no longer repeats "Enable"/"Enabled"

### Tests
- Updated release notes reaction tests (chip count display, hover tooltip listing readers)
- Updated system settings tests for the new dialog order and button labels

---

## [1.36.0] - 2026-11-07

**Backend Version**: 1.36.0
**Frontend Version**: 1.31.0

### Added
- Festival animation system: admin-configurable fullscreen effects (Christmas snowfall, Spring Festival lanterns, Mid-Autumn moon & petals, New Year confetti) with per-festival greeting banners, playing for all visitors within a configured date window
- Multiple festival/special-day entries: config upgraded to a list (up to 10) so several festivals coexist with independent date windows, effects and playback parameters; legacy single-entry configs are migrated automatically
- Custom festival support with greeting text, particle emoji and up to 6 custom colors
- Animation control parameters: duration (5-120s) and falling speed (0.2x-3.0x) sliders, plus admin Preview to play the effect on demand
- Per-entry enable/disable switches, edit dialog and deletion with confirmation in the festival list
- Critical issue badge on the Reviews list with a tooltip summarizing critical issues per record
- Card container for the App Diff page, consistent with other Releases pages

### Changed
- Festival admin card redesigned as a list manager (add/edit in a shared dialog, icon-only row actions with tooltips, "playing today" status tag)
- App Diff refresh button aligned with Dashboard/Reviews style (primary + icon)
- UI layout and color palette adjustments; contributor card display enhanced

### Fixed
- Spring Festival lanterns rendering "#ffffff" as text
- Custom festival save leaving null color entries; form now syncs with the server-normalized config after save

---

## [1.35.1-frontend.1] - 2026-11-02

**Backend Version**: 1.35.1 (unchanged)
**Frontend Version**: 1.30.2

### Changed
- The initial of a person whose account has no picture now sits on a pale tone of one hue and is drawn in the deeper tone of that same hue, instead of a dark block with a white letter. Beside the panels of a light page the old tones were heavy, and on the dark theme the same blocks sank into the background. Each of the twelve tones is named twice - once per theme - so the initial follows whichever theme is in force, and a name still keeps the tone its first character earns it.
- The card describing a contributor in the folded ``+N`` panel is drawn above the list instead of below it. The panel is anchored at its bottom, so the card opening underneath pushed the names down under the pointer and the hover restarted on a neighbour; above the list the names stay where the reader left them.

### Tests
- A unit test covers the avatar of an account without a picture: the initial it draws, the tone it gives a name (the same one every time, one of the twelve), and the fallback when a picture fails to load.

---

## [1.35.1] - 2026-10-31

**Backend Version**: 1.35.1
**Frontend Version**: 1.30.1

### Changed
- [Style] Align refresh button color with theme accent color
- [Style] Enhance action icon for rule's edit and deletion
- [Style] Enhance background color of un-assinged task
- [Style] Enhance table title of score management
- [Refactor] Enhance user avatar display

---

## [1.35.0] - 2026-10-31

**Backend Version**: 1.35.0
**Frontend Version**: 1.30.0

### Added
- A published release can be given kudos, one reader at a time. The notes offer a fixed set of reactions - 👍 🎉 ❤️ 🚀 👀 😄 - and a reader gives each one at most once: clicking the same emoji again takes the kudos back rather than adding a second. The count sits beside each emoji and tells the reader whether it is theirs. A release is credited by whoever reads it, which is kept apart from the git authors of its commits.

### Changed
- The credits of a release fold when there are more than six people in them. Up to six are drawn as a face over a handle each; past that, the first six faces overlap in a single line and the rest are counted in a ``+N`` chip that opens a card listing every name, so a release written by a whole team takes no more room than one written by a few.
- A contributor's face is one size everywhere - 32px, folded or not. Folding the crowd changes the layout, not the picture, so the avatars and the ``+N`` chip line up in the folded row.
- The picture over a name is a link to the platform profile when one exists, and hovering it opens a card with the person's handle, name and commit count instead of leaving the release.
- The fallback for a contributor without a picture is the account's initial, drawn without the underscore that once read as a stray mark.
- The reaction emoji are stored with a binary collation on MySQL. Its legacy ``utf8mb4`` collations carry no weights for characters beyond the Basic Multilingual Plane, so the five emojis all compared equal - the unique key refused the second one and the aggregate merged them into one chip. The new ``utf8mb4_bin`` column compares them code point by code point, which is what "one row per emoji" and "counted once per emoji" mean.

### Tests
- [Test] Add unit test to cover reaction of release note
- [Test] Update position of 'show more'

---

## [1.34.1] - 2026-10-28

**Backend Version**: 1.34.1
**Frontend Version**: 1.29.1

### Added
- A published release is credited under its notes: **Contributors** lists every person whose commits are in the release scope, once each - as `@login` linked to the profile the provider reports, by name where the commits name only an author - with the picture of the instance account that login (or, failing that, the commit's email) is bound to, and with the initial of the name in a circle where no account is bound. Merge commits are left out, as they are from the notes: the integration of work is credited through the commits it merged. A draft carries no credits - it is still being written
- The credits are read once, while the notes are generated. The commits of the scope are already in hand there, so they are deduplicated by person and matched to their accounts before the notes are saved, and travel with them into the release (`release_note.contributors`, migration `038`). Showing a release no longer reads its commits from the git provider again, and a page of ten releases costs one reading of the scope, not ten

### Changed
- The credits sit beside the notes rather than inside them: the body ends with **Full Changelog** again, and the GitHub Enterprise release and the Confluence page carry what was written and nothing else. The `GET /release/notes/{id}/contributors` endpoint is gone with the paragraph it used to feed
- A release generated before this version, written by hand or imported from a git provider carries no credits until its notes are generated again

---

## [1.34.0] - 2026-10-28

**Backend Version**: 1.34.0
**Frontend Version**: 1.29.0

### Added
- The assignment rules table says when a rule last changed. An **Updated** column sits beside **Created**, so an edited rule and a rule switched off read as recently touched rather than as newly added; the day is shown, and the hour and minute are a hover away

### Changed
- The rule dialog fits a screen. Its six sections ran down one column past the viewport, so Save sat below the fold: what the rule is and who reviews now sit on the left, what it matches on the right, and the JSON the form builds moved into a fold that is closed until opened. The dialog widens with the window up to 1024px, folds to one column on a narrow screen, and its body scrolls inside the dialog rather than taking the buttons with it. A picker that can hold a long list - applications, reviewers, the PR's author - scrolls inside itself after three rows of tags, so choosing a dozen applications no longer pushes the rest of its column out of view or leaves the two columns uneven
- A rule's **Assign To** list is now exactly who reviews. **Max Assignments** is gone from the rule form and the rules table: it truncated the list to its first N names, so a rule naming three reviewers with a limit of one assigned whoever stood first and dropped the rest without a word. The truncation also ran before the usernames were checked, so a stale name in the first slots could leave a review with fewer reviewers than the rule named, or none at all. Existing rules keep their lists and now assign every name in them; migration `037` drops the column

### Fixed
- A commit whose author the provider does not link - GitHub Enterprise leaves the account empty when the commit's email belongs to none of the repository's accounts - was credited by display name, which cannot be mentioned or linked. The note now reads the login the instance holds for that email, so the line reads `by @jdoe in …` with a link to the profile, and the contributors line credits the same account; an email no account holds keeps the display name
- Reopening a rule for editing keeps the applications it was built from. The rule stores only `project_key` and `repository_slug` lists, and the dialog read them back by asking every application whether it contained *all* of the rule's project keys - which no single application does once two were chosen, so a rule written across several applications opened with **App Name** empty. The conditions are now read back the other way (the applications whose repositories the rule covers, offered only when together they reproduce the rule exactly), and opening a rule no longer rebuilds its conditions from that answer, so editing a rule cannot quietly widen or narrow what it matches
- A package's commit comparison on the App Diff page is titled by the package's own versions rather than by the application's releases. The commits are read between those two versions in the package's own repository, so the release pair named a comparison the commits were never between - a reader looking for `1.0.0 → 1.0.1` was shown `v1.1.0 → v2.0.0` and could not tell which move the commits belonged to. The title is now also carried by a comparison that could not be read, so the versions it was between are named beside the reason it could not be read rather than left out

---

## [1.33.2] - 2026-10-23

**Backend Version**: 1.33.2
**Frontend Version**: 1.28.2

### Added
- A release note carries a badge with the tag it was cut from, linking to that tag in the repository: Bitbucket Server opens the browse page at `refs/tags/{tag}`, Bitbucket Cloud the source at the tag, and GitHub Enterprise the tree at the tag. It is what lets a release be traced back to the code it describes; a platform without a web UI, or one whose host is not configured, keeps the badge as plain text rather than a dead link

### Changed
- Each release on the notes page reads as its own sheet - a hairline border, a 12px corner and a gap between entries - in place of the rule that divided one release from the next. The release the navigator points at is ringed rather than marked by a rail drawn in the margin, and the sheet takes the colour of the card it sits on, so the edges hold in dark mode too; the fade over a collapsed release had been ending on the page colour rather than the card's, which showed as a band

### Fixed
- When a repository's tags carry no order to read - debug, test and temporary tags named by hand beside the releases - the predecessor is now taken as the tag closest to the chosen one, by commit date, or by name where the provider reports no dates. The answer is reported as inferred rather than proven, and it keeps a release's commits a difference instead of a scan of the whole history; a tag with nothing older around it is still reported as a first release, and a ref that is not a tag is still left unknown

---

## [1.33.1] - 2026-10-23

**Backend Version**: 1.33.1
**Frontend Version**: 1.28.1

### Changed
- The task assignment list and detail page no longer put an "Open" tag on a task nobody has been assigned: the amber row and the assign action already say it, and `open` stays the status the API reports for a task with no reviewer

### Fixed
- Choosing a build tag infers the build released before it. A repository publishing `3.14.0-Build23000` … `3.14.0-Build23005` had `3.14.0-Build23005` resolve to a later release line's tag (`3.18.0-Build21000`) that merely happened to be an ancestor of the released commit, so its commits were measured against a release that came after it. The builds of a version are releases in their own right, so the previous build answers first and the version below only when no build precedes the tag; a tag naming a later build or a higher version is never accepted as a predecessor, and the scope cache key moves on so an answer from the old rules is not served
- A tab left open across a deployment recovers instead of going dead. Route components are lazy imports named after their content, so after a new build the tab's next click asked for a chunk the server no longer had, rejected with "Failed to fetch dynamically imported module", and - with nothing listening - looked like a click that did nothing. A failure of that kind now tells the reader a new version has been deployed and offers to reload, which fetches the `index.html` the server serves now and the chunks it names. The question is asked rather than reloading on its own, so a half-written score or comment is not thrown away; it is asked once, cannot be dismissed by clicking outside or pressing Esc, and choosing Later leaves the page as it is instead of asking again on every click. Vite's own `vite:preloadError` is handled the same way
- A missing file under `/assets/` is answered as a 404 instead of with the SPA shell. The shell was handed to the browser for a JavaScript URL, which it then could not execute, and the image's nginx config also cached it under the chunk's own name; the config now keeps the fallback to real routes and leaves hashed assets to be missing when they are missing

---

## [1.33.0] - 2026-10-22

**Backend Version**: 1.33.0
**Frontend Version**: 1.28.0

### Added
- An assignment says who put the reviewer there. A reviewer placed by an assignment rule is recorded as `auto` and the task detail page names it "Auto-assigned", where the assigner column used to read as nobody; a reviewer a person added stays `manual`. The answer is stored on the assignment itself (`assignment_source`) rather than inferred from its status, so the status is left free to describe progress alone
- The task pages name the state of a task nobody is on: **Open**. It sits beside the reviewers heading in the detail page and in the reviewers column of the list, and it is what the API reports for a review with no assignment (`assignment_status: "open"`), in place of the `auto_created` sentinel
- The AI summary of a release note is asked again when the provider is momentarily out of capacity. A 429 or 5xx is retried a couple of times with backoff - honouring a `Retry-After` only up to the point where waiting would outlast the request - while a timeout, an unreachable host or a 4xx is reported at once, because repeating it only repeats the wait; the fallback notice carries a "Try again" action

### Changed
- Assignment status now describes progress only: `assigned` → `in_progress` → `completed`. `pending` is retired, because it meant two things at once - "nobody has been put on this task" and "a rule put someone here who has not started" - so a review with a reviewer on it read as unassigned. Migration `036` moves the historical `pending` rows to `assigned`, records `auto` as their source, and makes `assigned` the column default; the task detail status dropdown no longer offers Pending
- The task list puts a review nobody has been put on ahead of the rest, and within each group the newest first. A reviewer a rule placed counts as assigned from the moment the rule writes it, rather than waiting for them to start, so the amber "needs attention" row, the hide-archived filter and the sort all follow the same rule
- The status descriptions in all three interface languages say what each state means in the new vocabulary, with an `open` description for the unassigned task, and the detail page's status tag follows the interface language rather than hard-coded English
- Upgrading this release needs `alembic upgrade head` before the new code runs: migration `036` adds `assignment_source`, backfills it from the retired `pending` status, and changes `assignment_status`'s default to `assigned`

### Fixed
- Opening a review marks it in progress for a reviewer an assignment rule placed. The check only recognised the `assigned` status, which a rule's reviewer never carried, so the task stayed at its first state until the reviewer submitted a score

---

## [1.32.0] - 2026-10-20

**Backend Version**: 1.32.0
**Frontend Version**: 1.27.0

### Added
- Auto-assignment rules can match the severities an AI review reports. A rule's conditions accept `issue_severity` with any of critical, high, medium and low, and the rule matches when the review carries a finding at one of those levels - so "anything critical goes to this reviewer" is a rule of its own rather than something to approximate with a project or a branch. The levels are checked on write, trimmed, lower-cased and de-duplicated: an unknown one would otherwise be a rule that never fires, without saying so

### Changed
- The messages the backend writes follow the language chosen in the interface rather than the browser's own. Every request carries `Accept-Language` from the UI locale, so a rejected login says "Invalid credentials" to a reader who switched to English instead of "凭证无效", and the same holds for every other message the backend translates
- The messages the interface raises by itself are translated too: forbidden, not found, validation, server error, offline, session expiry, and the keyboard-shortcut help and hint. Where the backend sent a message it is preferred - in whichever field it wrapped it - instead of a validation detail rendering as ``[object Object]``, and a fallback is only used when there is nothing to show
- The search dialog is one dialog with one open state: the toolbar button, Ctrl+K and "/" all ask the same thing to open, and "/" opens it instead of looking for an input that only exists while it is already open. What the dialog says follows the interface language - placeholder, tips, recent searches, result count, type tags, key hints - and so do the relative dates ("3 days ago") it shows
- An unreachable service is drawn over the page rather than in place of it. A confirmed outage is a modal notice whose Retry reports a retry that failed, and a single unanswered request is a banner with a spinner that clears itself - one failed probe is a slow connection, not a verdict. The page underneath is never unmounted, so whatever was being written on it survives a restart
- Dashboard charts open fullscreen as a card and come back at the right size. Sizing follows the container through a `ResizeObserver` instead of a fixed delay, so a chart that grew to fill the screen is no longer left clipped at the old size after Esc; the container also stopped animating its height, which is what made the canvas lag behind it
- The tags tab of Release Notes no longer selects the newest tag on arrival. The commits of a tag are a whole release worth of history, which was a wait on every visit to a tab that is often only being browsed; the list now reads as a list, and says as much, until a tag is picked

### Fixed
- The provider tag on a registry row stops raising a prop-validation warning: the default provider keeps the tag's own styling as "no type" rather than an empty string, which Element Plus rejects

---

## [1.31.1] - 2026-10-20

**Backend Version**: 1.31.1
**Frontend Version**: 1.26.1

### Added
- The application says when the backend it talks to is gone, instead of letting every panel fail on its own. A request that gets no answer asks ``/api/health`` - the one endpoint above the versioned API, unauthenticated, so it answers for a logged-out reader as well, on a timeout of its own - and only a service that still cannot be reached raises the outage page. A browser that reports itself offline is the reader's own connection and is left alone, and so is a single dropped request: concurrent failures share one probe, so a wifi hiccup does not put the page up over a service that is fine. The page asks again by itself and takes itself away as soon as the service answers, which makes a restart something to wait out rather than something to reload for

### Changed
- "Generate notes" is the action of the Release Notes toolbar rather than one of its trimmings: full size, filled, and carrying the icon that says what it makes. While it runs it says so - "Generating…" beside the spinner - so progress is read from the button instead of inferred from a spinner, and the button holds its width in either state so it does not move out from under the pointer that has just pressed it
- The commits of the release being written are drawn as a panel of their own once they are open - a bordered block inside the form rather than another row of it - and they carry the fold that closes them in their own head. The label that opened them stays above the panel, which is a scroll away once the list is open, and a panel whose way out cannot be found is one that stays open
- Publishing waits for the notes. The button that publishes a release is disabled while the editor is empty, since a version published with nothing written says nothing to whoever reads it, and it says why for as long as it waits; whitespace counts as empty. Saving a draft is not that case - a draft is where the notes are still being written - so it is not held back
- The analytics summary leads with reviews rather than pull requests. Its first card counts the reviews in the range and its second the ones still waiting, and both were labelled and hinted in the words of the pull requests they are counted from; the labels now say what the numbers are, and "Active PRs", which described neither, is gone

### Fixed
- Publishing with "Sync to Confluence" ticked now writes the page. The write is a background task reading the release through a session of its own, and background tasks run before the dependency that commits the request: a release that had just been created was not there at all for that session, and one being published still carried the draft status it was published from - so the write was skipped in silence, no page and no recorded failure, and the release went on offering "Sync to Confluence" by hand. The request now commits before the write is queued, and a sync that is skipped is logged rather than lost
- "Sync to Confluence" on a release row no longer takes the page with it. Answering it meant reading the whole list again to pick up the page address, which empties the panel, loses the scroll and folds away the notes that were open - one write, and a page that flashed. That release alone is read back now and put where it stands: its button becomes the page, or carries the failure and the way to try again, and everything around it stays where the reader left it. The poll that follows a publish does the same, reading the list only for a release that is not on the page on screen

---

## [1.31.0] - 2026-10-18

**Backend Version**: 1.31.0
**Frontend Version**: 1.26.0

### Added
- The Release Diff can be read the other way round from the page itself. Its two refs are one comparison in two directions, and turning it around meant typing both of them again in the other fields; a button now sits between Source Release and Target Release and exchanges them, and a comparison already on the page is asked for again rather than left standing for the direction that has just been exchanged. It is the round icon button the page's other controls look like, disabled until both refs name one, and it carries no words
- The release being written carries the commits it is meant to account for. A release note is usually generated, and the one thing a writer has to check afterwards is whether what the release brought is in the text: the commits of its scope are now one click away - an info label under Tag/Version, carrying their count - and they open between the tag and the previous version, where that scope is decided, to stay there while the notes below are written. They are the commits the notes were generated from rather than a second reading of the repository, because the answer that writes the body already carries them: a draft opened from a tag takes the list the tags panel has just read instead of asking again, and the range, the inferred-scope warning, the trimming notice and the way to read the scope again all read as they do there. A page of ten rows keeps the panel about the height of the editor beneath it, the rest of the scope behind the pager the table already had

### Changed
- The Release Dependency Graph is read from a toolbar of its own - zoom in and out, fit to view, maximize and restore, and a reset of the layout - each with its words instead of an unlabelled icon. The drawing the reset returns to can be laid out in layers: the projects on the top row, every package on the row of the shallowest one that pulls it in, each row ordered by where its parents stand so that a drawing does not cross itself where the names alone would shuffle it, and a package nothing reaches kept on a row of its own below the rest, where an orphan no longer lands on top of the roots. A force layout of several hundred packages settles into a hairball, and takes seconds to do it; the layers are read at once
- The drawing is kept per repository. Another project or repository is another graph, so it opens at the zoom and the layout of its own rather than inheriting the previous drawing's, and a maximized graph does not come back maximized over a graph the reader has just asked for

### Fixed
- The Release Notes keep the range they are scoped to when the previous version is picked in the form. Choosing a predecessor answers the panel with a scope the server was given rather than one it had resolved, and the line that names the range only counted the resolved kind - so a release narrowed to ``v1.0.0`` was labelled ``full history of v1.1.0`` while the commits listed beneath it were the correct few. A scope with a predecessor now reads as a range however that predecessor was arrived at - supplied in the form, proven an ancestor, or inferred from the tag order - and only a scope without one falls back to the full history

---

## [1.30.1] - 2026-10-15

**Backend Version**: 1.30.1
**Frontend Version**: 1.25.1

### Changed
- The Release Notes list keeps the way back to its own head, and says how far down the page the reader has come. A page of releases stacks up past the screen, and scrolling back through it was the only way to reach the top: an up arrow now appears once the list has been scrolled past, carrying a ring that fills as the page is read and empties on the way back up, and returning to the top of the list rather than to the top of the document, since the filters above it are not what the reader came back for. It is the round button the application's other controls look like, a real button so a keyboard reaches it as well, and it carries no words - an arrow is what it says

### Fixed
- The release scope of an irregular tag is the version below it, not another build of itself, and a release is measured against the releases of its repository rather than against whatever tag merely sits beside it. The predecessor was walked newest first by date and the first tag that turned out to be an ancestor won: ``1.2.3-build1002`` was measured against ``1.2.3-build1000`` - the build before it of the same version - so the notes carried only what that last build happened to add, and a ``DEBUG-`` or ``Test-`` tag cut after the last release answered for that release, because those tags are cut from the same history and are ancestors of it too. A tag that names a version now follows the highest tag of the version below it, and within that version its highest build; the walk asks about the releases of the repository before the tags that name no version, which is what a tag naming no version at all - the first tag of a branch among them - now follows as well: the last release beneath it. A repository whose releases are named irregularly keeps resolving by ancestry exactly as it did
- The Release Diff export no longer carries a URL column. It printed each commit's complete address beside a SHA that already links to the same commit - long enough to wrap the table around it and stretch its row - so the column is gone, and the SHA remains the link to the commit. Both commit tables of the report - the compare and the check - are a column narrower for it

## [1.30.0] - 2026-10-15

**Backend Version**: 1.30.0
**Frontend Version**: 1.25.0

### Changed
- A **pre-release is no longer written to Confluence by itself**. It is a version being tried out, so what a reader of the space should see is the release: publishing one still schedules nothing, and the publish form says so by disabling "Write to Confluence as well" while "Set as a pre-release" is ticked. The manual action is unaffected - a pre-release can still be written by hand from its row, which is now the only way it reaches the space
- The App Diff is read as one matrix instead of a stack of pair-by-pair sections. Every package the application declares stands as a row - the application itself first - against a column for each release chosen, so the whole comparison is on the page at once and a cell says in one place what a package did between two releases: upgraded, downgraded, added, removed, or left not comparable where a release has no dependency record, with the row carrying the red, green or amber of its comparisons. Opening a row spreads that package's own comparison and commits beneath it. The pair tabs and per-pair sections that used to sit above the comparison are gone: with more than two releases chosen they pushed the matrix off the screen, and everything they said is said by the matrix and the rows. A release with no dependency record is reported as a warning above the comparison instead of being read as unchanged, and a source that could not be read is reported rather than shown as an empty matrix
- The Release Notes' tag search is a full-sized field. It was the one input in the application left at the small size - 24px with 12px text, under every field around it - because it was never moved off the smallest the component offers, while the rest of the page stood at the default. A box a reader types a tag into now has the height the application's other search field uses - 40px, with 14px text - and that height is stated on the field itself as well as in the page's stylesheet, so it holds whatever the component's size variable resolves to
- The Release Notes' commit table of a tag is read in the panel, not in a box of a fixed size. The table was capped at 420px, so the rows of a page scrolled inside it while the card around it stood half empty. It is now as tall as the rows the page holds - every row of the page is read at once, and nothing scrolls inside the table - and the panel it sits in is filled at least, with the page controls resting at its foot and the card growing past that height when a page needs more than the panel has. Every other commit table is unchanged: a list shown beside something else still reads better bounded

## [1.29.2] - 2026-10-13

**Backend Version**: 1.29.2
**Frontend Version**: 1.24.2

### Changed
- The releases pages no longer ask which git provider a repository is on. It was a field the reader had to fill before anything could be read, while the answer is a fact of the repository rather than a choice: it follows from the project the repository belongs to, and above all from the project registry, which holds the provider each repository is registered under. Choosing another value only ever produced a resource error, because nothing else was ever right. The field is gone from the Release Dependency Graph, the App Diff, the Release Notes and the Release Diff; the request still carries the provider the page derives, so a repository the registry says nothing about is addressed by it as before. What decides, though, is the registration - the registry now outranks a provider named in a request, where it used to be taken at its word - which is what lets the browser stop guessing without breaking a repository whose project sits on another provider. The workspace a Cloud repository lives in keeps being resolved from the repository's own URL, and the Cloud field is still offered where the project is the one on Cloud

### Fixed
- A registration is registered under the provider its repository is actually on. The registry is what a release page resolves a repository's provider from, and its provider column cannot be left empty - so a registration nobody named a provider for fell back to that column's default, Bitbucket Server, whichever provider the repository was on: a Cloud or GitHub repository that registered itself by being reviewed, and one an administrator registered from the dialog without picking a provider, both claimed to live on a Server instance. A registration now takes the provider of the project its repository belongs to when none is named, and a provider that *is* named is applied exactly as it stands - the default included, which is what lets a registration that guessed wrong be put right from the registry page. Migration `035` aligns the registrations already written that way - only where the project says something else, and only where the registration still sits on that default, so a provider chosen for a repository is left alone
- The Release Notes lists its tags the way the repository does. The tags tab - and the two tag pickers beside it - re-sorted the listing into version order, newest version first, which reads a release line top-down but contradicts what a tag itself is on the provider: Bitbucket lists tags most recently created first, and a tag that does not read as a version (a dated or named release tag) sank below every `vX.Y.Z` of the page, so the tag cut minutes ago was nowhere on the first page of the list. The page offers the listing in the order the provider answered in, which is the order every other ref picker of the application already uses: the newest tag is the first row, the search keeps that order for everything it matches, and the predecessor a release scope is inferred from is read off the same order

## [1.29.1] - 2026-10-13

**Backend Version**: 1.29.1
**Frontend Version**: 1.24.1

### Changed
- Where a release is published to Confluence is now decided by **two switches rather than one**, because a single value was answering two questions. `CONFLUENCE_SERVER_SYNC_ENABLED` says only whether the **automatic** path runs: it is the instance default of that decision and a ceiling over it, so a project or a repository can be left out of the automatic path but none can be let into it while the switch is off. Whether a repository is written to Confluence **at all** - by hand or automatically - is its own **Publish** switch, on unless a project or a repository switches it off, with **Auto sync** beside it deciding whether publishing writes it by itself. The case this fixes is the one that was wrong before: with the switch off, the manual sync used to be blocked by the same value, so an instance that synced nothing by itself could not write anything at all; now releasing one by hand works while it is off. Both switches are inherited, decided, or left alone at each of the three levels, the settings page shows them as two columns with the level that decided each, and a stored configuration that says nothing about the automatic path keeps behaving exactly as it did

## [1.29.0] - 2026-10-12

**Backend Version**: 1.29.0
**Frontend Version**: 1.24.0

### Added
- Publishing a release can also write it to Confluence. The integration is an addition to publishing rather than part of it: with nothing configured no code path reaches Confluence and publishing behaves exactly as it did, and a release is published whether or not Confluence answers - a failure is recorded on the release (`confluence_sync_error`, which the card shows as a badge with the reason and a way to try again) instead of being raised. **One page per release**: the first sync creates it and every sync after that updates the same one, looked up by its title `{app_name} — {tag_name}` (the application the project registry knows, or the repository slug where none is registered), which is what makes a repeat sync an update rather than a second page. The body is the release note itself - the Markdown the page shows, converted to Confluence storage format: headings, lists, tables, links, and fenced code blocks as a `code` macro. The client speaks the Server/Data Center v1 content API, takes a personal access token or a username and password for an instance without tokens, and `CONFLUENCE_SERVER_VERIFY_SSL` turns verification off for an instance behind an internal CA
- Where a release is published is resolved **field by field**: the space key, the parent page and whether to sync each come from the most specific level that names one - a repository's own target, then its project's, then the instance default. Resolving it field by field is what makes the usual arrangement expressible: a space per project and a page per repository, without repeating the space on every repository. The two narrower levels are set on a new **System settings → Confluence Publishing** page, which requires `manage`; the instance level is read from the environment (`CONFLUENCE_SERVER_*`), and `CONFLUENCE_SERVER_SYNC_ENABLED` is the switch for the automatic path - a published release can still be written to Confluence by hand while it is off. Migration `034` adds the four columns to the release row, kept apart from the provider's own `external_*` fields because one release can be published on both at once

### Changed
- The release card keeps only what is reached for constantly beside it: the page the release is on - or the way to put it there, now that a release can be written to Confluence - and copying its notes. Everything else took a button each, so the row grew with every action a release can be given; they are one menu now, a single row of icons wide however many releases the page holds

### Fixed
- The AI summary of a release notes preview waits for the LLM it is waiting for. The preview holds the provider call inside the request the reader is waiting on, and the client gave up on every request after 30 seconds - so a model that took longer was cut off mid-answer: the page reported a network error, fell back to the commit subjects, and the summary the server was still writing was thrown away, which is why it failed often on a model served on site while PageAgent (which streams, and does not go through that client) was unaffected. The preview is now given the 300s the gateway in front of the server allows, and `LLM_REQUEST_TIMEOUT_SECONDS` (120s, previously a hardcoded 60) is how long one provider call may take - a setting rather than a number, because a model served on site answers in its own time. A provider that is not there at all is not waited out for that allowance: connecting has its own 15-second one, so an unreachable host is reported in seconds instead of minutes. The LLM proxy behind PageAgent makes its calls under the same allowance

## [1.28.0] - 2026-10-10

**Backend Version**: 1.28.0
**Frontend Version**: 1.23.0

### Added
- The App Diff compares each moved dependency's own commits. The page said which version a package moved to and compared the application's refs, but a package is a repository of its own: what came with `packageA 1.0.0 → 1.1.0` was nowhere to be seen. A moved package is now compared between its two versions - which are the tags it was released under - in the repository the **project registry** resolves its name to, that name being the one this side sends the dependency database, looked up from the other side; the result reads exactly like the application's own code axis, with a containment verdict, the counts and the commits behind a toggle. The application's own pair is compared at the `tagOrBranch` its record names rather than at the ref the reader picked. A package no repository is registered as (an external library), a name several repositories are registered under, or one whose versions the provider cannot compare is reported as inconclusive **with the reason**, never as a package that contained everything - a production check that silently skipped a package would read as a pass it never earned. The comparisons run a few at a time, a pair's first ones before the page is drawn and the rest behind it
- The App Diff says what moved, not only how many. A pair of releases carried the counts ("three changed, one added") and the commits between them, but not which package went from which version to which - the thing one app release is read for - so a reader had to compare the matrix columns by eye and take a direction off a glyph. Every pair now lists its changes: the package, the two versions it went between, and what the move was (an upgrade, a downgrade, an addition, a removal, or a change whose direction the two versions do not settle). The application's own version is one entry among them, marked as the application so it does not read as one of its dependencies, and a pair whose releases have no record still lists nothing - that pair is unknown, not unchanged
- A registration can name its application the way the dependency database knows it. The database keys applications by a vocabulary of its own, which does not follow from the name an administrator registers a repository under: a repository registered as `trmyapp` may have to be asked for as `myapptr`, and until now that request came back `422` - a failure the Releases pages could only report as one, with nothing said about the name that was refused. The Project Registry page now carries an **App alias** for every registration, edited on its own ("Edit Alias", or the field of the register dialog): left empty it follows the application name, and set it is what the dependency database is asked for, **sent exactly as entered**. Only the Releases pages ask the dependency database, so only they read the alias; every other page goes on reading the application name, and the alias is kept per repository because the database is asked per repository. Migration `033` adds the column
- The App Diff draws a release pair from its first package comparisons and reads the rest behind it. Comparing two app releases means comparing every dependency that moved between them, and a release that moved thirty-odd packages meant thirty-odd provider calls before anything could be drawn. A pair now answers with its first `APP_DIFF_MAX_PACKAGE_COMPARISONS` (6) comparisons - **downgrades first**, because a package that moved backwards is the one a reader is looking for, and each pair spends its own share rather than the first pair spending everyone's - and reports the rest as **not compared yet**: each carrying the repository it was resolved to, which is what makes the entry something the page can ask for rather than a dead end, and claiming no verdict, which is not the same as an inconclusive one. The page then reads them through `POST /release/apps/diff/packages`, a batch at a time, filling each row in as it arrives and saying how many are still unread; the batches stop at the `APP_DIFF_MAX_TOTAL_PACKAGE_COMPARISONS` (90) a page may read on its own, and whatever is left waits for the reader to ask for it with one button. Both the automatic reads and the ones a reader asks for run the same comparison the page uses, which is cached - so leaving and returning to a page costs almost nothing
- The App Diff's reading depth is the reader's to choose, and to keep. The two ceilings above are the server's, but they were only reachable by editing `.env` and restarting: a reader comparing releases that move thirty-odd packages had to ask for the rest with a button on every visit, and a page slow to answer had no way to ask for less. The page now carries a **reading depth** - the server's default, a deeper reading (25 per pair, 200 per page) or the whole of it (50 per pair, 300 per page) - sent with the comparison and answered with the *effective* numbers, so a choice is a preference rather than a promise: the request may only move the two numbers under the server's `APP_DIFF_PACKAGE_COMPARISONS_CEILING` (50) and `APP_DIFF_PAGE_COMPARISONS_CEILING` (300), and it is answered with the ceiling rather than refused, because it is a performance dial and not a correctness one. What the answer was read under rides back as `package_comparisons` (`per_pair`, `page_total`, `batch`, `remaining`), which is also where the page takes its batch size from now, instead of the number it used to compile in. The depth applies to the comparison on screen as soon as it is chosen, and can be kept against the browser (`APP_DIFF_PACKAGE_COMPARISON_BATCH_SIZE` paces the batches)
- A registration can say whether it is an application or a package, and the two pages that read an application's releases leave out the ones marked as packages. The project registry serves two purposes: resolving a repository to the application the dependency database knows it by, and resolving a *package* name back to the repository it lives in (which is how the App Diff compares a moved dependency in its own repository). Nothing distinguished the second from the first, so the Release Dependency Graph and the App Diff offered every repository of a project - and a package repository is a dead end there, because the dependency database holds release records for applications only. A registration now carries a kind, `application` or `package`, **left empty for every registration that exists**: an empty kind is not a claim, and a registration nobody has classified keeps being offered exactly as it was, which is what makes this safe to apply to a registry that fills itself in. The kind is set or cleared from the registry page's table (and at registration), and `GET /projects/key/{project}/repositories?prefer_applications=true` is what the two pages ask for: naming an application is what decides their picker, so a project where an administrator has done that offers the applications alone, while a project nobody has classified offers everything it has except what is marked as a package - nothing disappears before somebody has said what things are. Migration `033` carries the column beside the alias, both belonging to this release and to the same question - what a registration is for; every other Releases page keeps the listing it had

### Changed
- The App Diff reads the application's own commits under its name. A pair showed what each moved package brought, its commits beside it, but the commits between the two releases - the comparison the page is mostly about - sat below them all, where they read as an appendix to the packages the release happened to carry. They are now the pair's own section, first: the application's name, the tag saying that is what it is, the versions it moved between when it moved, and its commits behind the same toggle a package's has. A release whose own version stayed put while its commits moved keeps that section too - it is then all the pair has to say about itself
- The Release Dependency Graph's panel reads its two lists side by side. Dependencies and dependents were stacked, each capped at a fixed height, so a package with many dependencies scrolled its list while the space beneath it stood empty - and a package worth reading is one of many. The two now share the panel's height, which is the height the chart beside them already sets, and a long name wraps rather than spilling out of its half
- A ref picker searches the repository's whole listing. The Release Dependency Graph, the App Diff, the Release Notes and the Release Diff each asked for the first 200 tags and branches and offered exactly those - and 200 was the wrong 200: both providers answer in alphabetical order (or, on Cloud, in the SCM's own order) by default, which sorts `v1.10.0` before `v1.2.0` and buries the releases a reader is after, so the tag cut minutes ago was missing from a list that looked complete. The listing is now read to the provider's own last page, up to a `RELEASE_REFS_MAX_LIMIT` ceiling of 2000 per kind, ordered most recently modified first - `orderBy=MODIFICATION` on Bitbucket Server (with a fallback that reads the refs unordered rather than failing on an instance that refuses the parameter) and the date of the commit each ref points at on Cloud, whose refs endpoints offer no date order. A listing the ceiling cuts short now says so: the response carries the repository's own counts and the pages report how many of them they hold
- The pickers offer the most recent 100 refs and search the rest. A dropdown holding every tag of a repository is slow to open and impossible to read, so what is offered is a page of it - and only a page: typing searches the whole listing, with exact and prefix matches ranked before refs that merely contain the query, so a common substring such as `v1.0.5` inside `v1.0.599` cannot bury the ref being spelled out. The Release Notes keeps its own version order for its two pickers; every other picker keeps the order the provider answers in
- The App Diff reads the matrix first, and one release pair at a time. A comparison of three or more releases is a pair per adjacent step, and every pair's details stood above the matrix - so a comparison with several of them pushed the table off the screen, which is the one part of the page that shows all the releases at once. The matrix now comes first, directly under the verdict, and the pairs are chosen from a selector: one pair's detail is on screen, labelled with its two refs and carrying a badge when the pair is incomplete or still has package comparisons being read. A comparison of two releases - the common case - reads exactly as it did, with no selector to explain
- Choosing a project and a repository is followed by a provider call for every tag and branch, and the Release Dependency Graph and the App Diff said nothing while it was in flight: the ref picker stayed empty until the answer came back, which read as a page that had ignored the choice - the first sign of life was the line that appears once the refs are in. Both now say they are reading the repository's refs, with a spinner beside it, and the App Diff's depth picker sits in the same row as the choices it is about, naming its depths in a word with the numbers behind each one riding in the option beside the name
- The Project Registry page sets a registration's alias and kind where they are shown. Both were edited from the column of actions - the alias through one button and the kind through another - beside the two actions that really are about the row as a whole (moving it to another application, unregistering it). The alias now carries its own edit action beside what it says, the kind is a control of its own column, and what is left in the actions column is what is about the row

### Fixed
- A shared App Diff link is read once. The link's releases were picked when the coordinates were read, which starts the comparison, and picked again when the repository's listing of tags and branches arrived - so a link read the same two releases twice, and each of the two started its own round of the package comparisons that follow one. The second picking is skipped when it names what is already selected
- A ref has to be one the repository reports. The App Diff's release picker, the Release Notes' tag and previous-tag pickers and the Release Diff's ref fields accepted a name that was typed rather than picked, which made a comparison or a note about a release that does not exist something the UI would happily set up. They now offer only refs the repository names, say so when nothing matches, and the Release Diff refuses an unknown ref when the comparison is submitted - a commit sha stays accepted there, being a revision the listing has no name for

---

## [1.27.0] - 2026-10-08

**Backend Version**: 1.27.0
**Frontend Version**: 1.22.0

### Changed
- Ask the dependency database with a lower-case application name: the project registry holds the name an administrator typed, while the database keys its applications by a lower-case enum, so the name is lower-cased where the Release Dependency Graph and the App Diff resolve it - a repository registered as `MyApp` reaches the record held for `myapp`, and both pages name it that way
- Pick the ref instead of being handed one: the Release Dependency Graph and the App Diff selected the newest tag (or the first branch) the moment a repository was chosen, so the first thing on screen was a ref nobody had chosen - and, on the graph, a read of the dependency database nobody had asked for. The refs stay suggestions of the provider: the picker is filled, and nothing is read or compared until a tag or branch is picked, with the graph saying so in its own "pick a tag or branch to read" state. A link that names its refs still opens on them
- Stop tracking the TypeScript build info file: it is build output that `vue-tsc` rewrites on every run, so it is no longer committed

### Fixed
- Name and size the roles of the dependency graph the way the dependency file numbers them: the chart read category 1 as a workspace package and 2 as a dependency while the file - and the dependency database - numbers 1 a dependency and 2 a package the application ships, so the legend, every node's tooltip, the role tag of the detail panel, the colours and the node sizes were each one role out: an external dependency was labelled "Workspace package" and drawn larger than the packages the application actually ships. The names, the colours and the sizes follow the file's numbering now, with tests pinning the order

### Documentation
- `docs/DEPENDENCY_API_CONTRACT.md` writes down the interface the third-party dependency database must satisfy for the Release Dependency Graph and the App Diff: the request the two pages make (the repository resolved to an application through the project registry, then one call per ref), the response shape field by field with what each field is read as, how a two-level source - the module maps keyed by module name at the top level of the same object - folds into that shape at the endpoint rather than on this side, the status code that means "no record" rather than "broken", and a checklist for verifying an implementation against the canned data before the real database is reachable

---

## [1.26.3] - 2026-10-07

**Backend Version**: 1.26.3
**Frontend Version**: 1.21.3

### Changed
- The task assignment summary counts pull requests rather than review rows. Two of its cards could not disagree: reviews are created when a pull request is opened and nothing in the pipeline ever moves that status on, so "Active Reviews" - a count of rows marked open - reproduced the total exactly, under a badge claiming to be live. A review is also stored one row per source file, so a pull request reviewed file by file was counted more than once. Both cards now count distinct pull requests, "Active" meaning one that still has work outstanding - a reviewer assignment not completed, or nobody assigned yet, since nothing about such a request is done - and the badge has given way to the sentence defining it. Average assignments is per pull request with a reviewer counted once however many files they appear on, and the scoring rate is the share of pull requests that carry any score. What carries this is the reviewer assignment status, being the field that does move; pull request status is not consulted at all
- The trend charts show a window rather than all of history: the last 180 days, 26 weeks or 6 months, whichever period is selected. A window puts a period without reviews on the axis as a zero instead of leaving it out, so a quiet stretch reads as one rather than as a straight line drawn across it, and the axis has a length that still says something about time. The size lives in `frontend/src/config/analytics.ts` and can be overridden per call, so widening one is a number rather than a rewrite
- Two faults in the weekly axis went with it. The keys paired the calendar year with the ISO week number, which put 2025-12-29 and 2025-01-01 in the same bucket - a week that straddles new year belongs to its week-year, not to the year its days fall in; and being unpadded, `2026-W9` sorted after `2026-W10` as a string, so each January drew its weeks out of order. They are now the ISO week-year and a padded week number, and the buckets are built from the calendar in order rather than sorted as text, which is what keeps the two charts sharing the period selector on one axis
- The Link action in the Code Reviews table is an icon. It was a bordered button spelling "Link", which took a word's worth of width to say what a chain glyph says, and the column narrowed to suit. It is still a button element, so it still takes focus and answers the keyboard, and it carries an accessible name and a tooltip to replace the word it no longer shows
- The copyright notice widens by itself. It read "© 2026 Mobile, All rights reserved", held in a module constant and so fixed at build time - a deployment that outlived its year would go on claiming the old one - and it now reads `© 2026-2027` from the first of January, computed where it is rendered. The first year it covers is a single constant, and the range cannot run backwards whatever the clock says

### Fixed
- Creating a release tag prints its verification in the order it is meant to be read. The tag summary was written straight to stdout by a child process while the script still held buffered output, so it appeared above the lines introducing it; it is captured and indented along with the rest, and a failure to read the tag back is now reported instead of passing as silence

---

## [1.26.2] - 2026-10-06

**Backend Version**: 1.26.2
**Frontend Version**: 1.21.2

### Changed
- Banners take turns instead of stacking. Any number can be within their window at once, and the bar grew a row per banner, pushing whatever is below it down by 28px each time; it now keeps one row and moves through them every six seconds, with a dot per banner so the rest can be read without waiting. It holds while the pointer is over the bar or focus is inside it, so nothing changes under a reader part way through, pauses in a background tab, and gives a full turn to a banner picked by hand. One banner means no dots and no rotation. Each keeps its own level colour, and the one dismissed is the one on show
- Adding banners no longer grows the settings page. Every banner was an open form of six fields, so the page grew with each one and adding another meant opening another form in place; it is now a list of what matters about each banner, with the editing in a dialog and a switch on each row to take a banner in or out of service. Actions save as they are taken rather than collecting behind a single Save, and a write that fails leaves the switch showing what is stored instead of a state that was never saved, because the row follows the value the server accepted
- Banner settings now hold a list, and the single banner they used to hold is folded into that list on the first read, keeping its identity, so a banner scheduled before this is neither lost nor shown twice. Values that could not be rendered are refused at the boundary rather than stored
- The language switcher shows the writing system - `A` and `文` - rather than a flag. A flag names a country rather than a language, which is how Simplified and Traditional Chinese both ended up under the same one; the control now shows every script on offer at once in a fixed order, with the language in effect in full colour, and it is one component shared by the header and the three signed-out pages rather than a copy of the markup in each
- The release notes list shows a whole page. It was clamped to roughly seven entries with the rest scrolling inside it, which contradicted the page size the pagination beside it offers and left two ways to move through one list

### Fixed
- Creating a release tag prints the tags it was asked to verify. The check ran `git tag -l | tail -5` through a shell with the command given as a list, so only the first element was the command and the rest became arguments to the shell, and the listing never ran - the verification reported git's usage text instead of the tag list, and the tag summary after it was mangled the same way

---

## [1.26.1] - 2026-10-04

**Backend Version**: 1.26.1
**Frontend Version**: 1.21.1

### Added
- A login session now describes its device instead of guessing at it from the user agent, which no longer answers the question it appears to. Chromium freezes the browser build (`Chrome/140.0.0.0`), replaces the Android device model with the letter `K`, and reports Windows 11 as Windows 10, while Safari pins macOS at 10.15.7 and reports an iPad as a Macintosh. Each browser now reports what it can about itself - User-Agent Client Hints where they exist, the user agent string where they do not - alongside its requests, and the server stores that record on the session. The session list reads the record first and falls back to the user agent field by field, and marks a row as approximate when client hints were unavailable, so a value read from a user agent is not mistaken for a measured one. Client hints recover the real platform version, the full browser build and the device model, and an iPad - indistinguishable from a Macintosh in the user agent - is recognised by its touch points. Sessions created before this are upgraded on their next request. The record is supplied by the client and is therefore display metadata only: it is bounded in length, ignored when malformed, never allowed to cost anyone a login, and never used to authorise anything
- The accent colour of the interface is now the user's to choose, from the switcher in the header or the Appearance tab added to the profile page. Element Plus compiles its palette - the primary colour *and* the shades derived from it - into the stylesheet, so overriding that one variable would have recoloured buttons while leaving every hover, disabled, striped and selected state on the default blue; the whole ramp is therefore regenerated at runtime, using the same arithmetic Element Plus compiles from SCSS, which blends towards white on light surfaces and towards the dark surface on dark ones, with `dark-2` moving lighter in dark mode. Because the surface differs by mode, the ramp is rebuilt whenever the mode changes, and the stored choice is in place before the first paint. Eight presets and a colour picker are offered, the picker warns when a colour is too light for the white text drawn on it, and choosing the default again removes the override rather than rewriting it. The accent is stored per browser

### Changed
- Colours that were hardcoded across the interface now follow the accent: the palette's blue wherever it was a piece of the interface, the chart defaults, the reviewer avatars, the dashboard bars, the application node of the dependency graph, and the PDF and HTML exports, which bake the accent in as they are generated because a static document cannot follow a change made afterwards. Deliberately *not* migrated are the colours that encode meaning rather than brand - issue severity (`low`/`medium`/`high`/`critical`), score bands (`excellent`/`good`/`acceptable`) and the per-type colours of search results. Following the accent would let a red accent render a low-severity issue identically to a critical one, or collapse two entity types onto a single colour. Chart colours are read reactively, so a chart follows a change to the accent instead of freezing the value it was built with

### Fixed
- Leaving the Release Comparison page within the debounce window of a repository change left a timer running, which then fired a provider call for a component that no longer existed and wrote to state nothing was rendering any more. The pending ref-suggestion debounce is now cleared on unmount, beside the handoff timer that already was
- The test covering the Refresh action's cache bypass was passing for the wrong reason: it asserted that the automatic ref load had already happened, which could only be true if a timer left pending by an earlier test happened to fire in time, and it failed deterministically when run on its own. It now waits for the request it asserts on; the debounce behind that request is a real timer, so the wait is explicit rather than assumed

---

## [1.26.0] - 2026-10-04

**Backend Version**: 1.26.0
**Frontend Version**: 1.21.0

### Added
- The **App Diff** page (`/releases/apps`): pick an application and two or more of its releases, and read a version matrix - one column per release in the order their datetimes put them, one row per compared entry. The application's own version is the first row, beside the dependencies it declares, so a release that moved its own version while every dependency stayed put reads as the change it is instead of as a comparison in which nothing happened. Every pair of adjacent releases is compared with the vocabulary the repository comparison already uses - unchanged, changed with a direction, added, removed - with pre-release precedence honoured (`1.2.0-rc.0 < 1.2.0`), a trailing build suffix read as build metadata (`1.0.0_10000` to `1.1.0_10000` is an upgrade; a build bump within one version is a change with no direction), and a version that cannot be ordered left as changed without a direction - never as an upgrade. The pair's summary also carries whether any *dependency* moved, so the rebuild reading below stays about the dependencies even when the application moved its own version
- The **code axis** beside the dependency axis: for every pair, the commits between the two release refs, read through the existing repository comparison rather than a new one. What the later release adds and what it does not contain of the earlier one are reported separately, with the counts exact and the rendered lists capped. This is what keeps a rebuilt release visible: a tag moved to a new commit while the versions it pins stayed identical yields no dependency change at all, and the page states that commits moved while the dependencies did not rather than leaving the empty axis to speak for itself
- `POST /api/v1/release/apps/diff`, which consolidates those reads: the repository is resolved to an application through the project registry - the dependency source holds what an *application* shipped - every release is read from the same dependency source the Release Dependency Graph draws from, and the whole answer is cached against the refs it was computed for. A `refresh` flag reads past that cache, because a tag can be moved and a cached reading is keyed by ref name
- Degradation that is per part rather than per page: a release the dependency source holds no record for is marked as such and makes the pairs that touch it **incomplete** - never "no changes" - while the pairs that can be compared are still reported; and a pair whose commits cannot be read (an unreachable provider, or a release ref the git provider does not know, which the dependency source's key for a release need not be) carries the reason instead of an empty commit list. A comparison with no records at all shows its empty state rather than an empty matrix. Reading is open to any authenticated user and nothing on the page writes anywhere
- The App Diff entry in the Releases menu, with the repository comparison, release notes and dependency graph entries left as they were, and the selection carried in the URL so a comparison can be linked and reopened

### Removed
- The `add-app-release-diff` proposal, replaced by `add-app-release-version-diff`. Its premise was that the dependency manifest lives in the application's repository and has to be read from the git provider through a new file-content primitive, a snapshot table per release, and a package-to-repository mapping maintained beside it. The dependency source answers for a release instead, so none of that machinery was needed for this comparison

---

## [1.25.0] - 2026-10-04

**Backend Version**: 1.25.0
**Frontend Version**: 1.20.0

### Added
- The Release Dependency Graph page (`/releases/dependency-graph`): it reads what one repository ref shipped and draws it, so the shape of a release line - and the cycles inside it - can be seen at a glance instead of reconstructed by hand. The repository is picked with the same coordinates as the Release Comparison and the Release Notes pages (project key, repository slug, git provider, and the Cloud workspace when the provider needs one), the ref picker groups the repository's tags and branches and takes any ref that can be typed, and both come from the endpoints those pages already call. A node is drawn by its category - the application, the packages of the workspace, and the packages a dependency file names but does not describe - the depth control and the transitive toggle narrow the canvas when a closure is too wide to read, and picking a node dims everything unrelated to it. The ref the graph was read at, and whether it is a tag or a branch, stay in the header while it is on screen
- Consolidate the dependency database into that graph: `POST /api/v1/release/dependency-graph/read` resolves the repository to an application through the project registry - the database holds what an *application* shipped, and the registry is what maps a repository to one - then asks it once and returns the merged answer as a dependency file. `DependencyApiClient` asks one question of one endpoint, and the answer already holds both what the application declared for its modules (an exact version each) and what every package the database knows declared for its own dependencies, so nothing on this side walks a graph: building the closure is the database's business, and a client that walked it would pay a call per level and stall on the first repository big enough to matter. An answer is cached in Redis under `CACHE_TTL_DEPENDENCY_GRAPH` (an hour by default, since a ref's graph only moves when the database is rebuilt for that ref), and a payload beyond 500 nodes is truncated rather than turned into an unreadable canvas. A ref the database holds no record for is a 404 naming the application and the ref, a database that cannot be reached is a 502, and while `DEPENDENCY_API_MOCK` is true (the default) the answer comes from canned data so the page works before the database is reachable - `scripts/mock_dependency_api.py` serves the same data over HTTP for an end-to-end run
- Resolve the git provider of a repository from the registry: a request no longer has to carry the provider itself for a repository to be read correctly, and a Cloud repository is not reached as Server because a payload happened to leave the field out. The registry entry for `(project_key, repository_slug)` decides, the payload stays the fallback for repositories that are not registered, and Server stays the last resort - the precedence the configuration already documented, now applied by the code on all five endpoints that talk to a provider (three of the Release Comparison, two of the Release Notes). The provider lists of those two pages come from one `GIT_PROVIDER_OPTIONS` constant instead of three hand-written options each, so the pages cannot drift apart, and Bitbucket Cloud carries a tag of its own rather than reading like a failure

### Changed
- One Bitbucket prefix per platform: `BITBUCKET_USER`, `BITBUCKET_PASSWORD` and `BITBUCKET_TOKEN` are now `BITBUCKET_SERVER_USER`, `BITBUCKET_SERVER_PASSWORD` and `BITBUCKET_SERVER_TOKEN`. The old names named neither platform while the Cloud fields fell back to them, so a Cloud-only deployment read "Bitbucket Server" in its own configuration and a token meant for Server could be sent to Cloud. The Cloud fields keep their fallback and now say which field they fall back to. `BITBUCKET_CLOUD` and `BITBUCKET_DEFAULT_WORKSPACE` are removed rather than renamed, because neither had a reader: the provider is decided per repository, which left a global switch saying only what the request already said, and it did not route traffic even when set - worse than not existing - while the default workspace was declared and never read. **Every environment updates its `.env` before it takes this release**: the old names are not read, so a deployment that keeps them finds no credentials and the provider answers 401

### Fixed
- Visiting the Release Dependency Graph took the whole application down: the handler that keeps the edge labels in step with the force layout read `chart.getModel()`, an ECharts internal the library documents as not meant for callers and that is absent on the first frames of a render. The handler runs on every frame of the layout animation, so the exception was thrown out of the render pipeline again and again, the canvas never finished drawing, and no other page could be opened afterwards - the menu answered and the routes did not. The model is now read only when it is there: labels are positioned exactly as before, and a frame that arrives before the graph is built does nothing instead of throwing

---

## [1.24.1] - 2026-10-01

**Backend Version**: 1.24.1
**Frontend Version**: 1.19.1

### Added
- Loading progress, global and per area: every request in flight raises a thin top progress bar - the axios client opens and closes one slot per request, and background traffic such as heartbeats and notification polling stays off it - the bar's fill eases open and closed rather than jumping - and a shared `ContentLoader` (a skeleton for list areas, a small spinner for inline waits, and a label naming what is asked) marks the areas that wait on the git provider: the tags and branches of the Release Diff page, and the tags, the releases and the tag commits of the Release Notes page. Both are suppressed for readers who asked for reduced motion
- Fold the repository coordinates of the Releases and the Release Notes pages away: the header of each page carries a toggle (open on arrival, with `aria-expanded` kept in step) and the coordinates are hidden rather than unmounted, so the repository that was picked stays picked
- Search the tag list of the Release Notes page by name: the search narrows the list before it is paged, says so when nothing matches (instead of looking like an empty repository), and a jump from a release to its tag clears a search that would have hidden it

### Changed
- Switching repository clears the comparison: the source, target and baseline fields are reset, and the verdict of the previous repository is dropped rather than left on screen, instead of carrying a stale ref into the repository that was just picked. A link that reopens a check still restores the selection it carries
- The handoff to the commit check is a strip, not a button: it leads with the number of missing SHAs and names where they land ("Deliver to card 2 - Check Commits"), and an arrow follows the direction of the cards - beside on the wide layout, down once they stack. Confirming it flies a token carrying the count into the check card's input and rings the card on arrival, so the delivery is confirmed where it lands instead of only in a toast. The flight is skipped when the destination is off screen, under `prefers-reduced-motion`, or without the animation API: the handover of the SHAs itself never depends on it
- The shared "Export Both (HTML)" and "Screenshot Both" actions moved into the header of the Releases card, vertically centred beside the fold toggle, instead of a toolbar of their own between the card and the two tools: they act on the results below, so they stay reachable with the coordinates folded away
- The baseline field of a comparison takes the full width of its row with a one-line help text, instead of half a row whose hint wrapped into a two-line block

### Removed
- The per-repository baseline store: the `release_check_baseline` table, its `GET` / `PUT` / `DELETE /release/diff/baseline` endpoints, the `release_diff` RBAC resource that guarded writes to it, the `use_stored_baseline` request flag and the `baseline_stored` response field. A baseline belongs to a release *line*, and one repository holds several - `feature/2026Oct` releases 2.2610.x while `feature/2026Dec` releases 2.2612.x - each with a fork point of its own, so a single stored baseline was wrong for every line but one. Applying it to a comparison that never asked for it was worse: the Baseline field read as "no baseline" while the comparison was silently narrowed. The baseline is now what the field says it is, an optional part of one comparison, carried in the request (and in the page URL) instead of in a table. The migrations are withdrawn rather than superseded: `033` was applied in the test environment only, which is rolled back to `032`, so no environment keeps the table and no migration is needed for the withdrawal. An environment that did apply `033` is rolled back to `032` **before** it takes this release, since `downgrade` needs the file it undoes; the sequence is in `docs/DEPLOYMENT_GUIDE.md`

### Fixed
- A first load of the tags tab looked like an empty repository: "No tags" was shown while the provider was still being asked. It now shows the loader instead, and so does the app's first paint, which sat on a blank page until the auth handshake finished - a boot indicator in `index.html` stands in until the app mounts
- Define the translation keys the source asks for but the locale files never carried, which rendered as the key itself - `releaseDiff.truncated_warning` and `releaseDiff.commit_set_bounded_title` in the exported release comparison report, `common.updating` on the forced password change button, `common.close` on the reviews banner, `common.enable_all` / `common.disable_all` on the notification preferences, and the whole `confirm` section (`confirm.delete_avatar`) on the avatar dialog. A test now checks that every `t('...')` literal of the source is defined and that the three locales hold the same keys, so a missing key fails the build instead of reaching a report nobody can correct afterwards; it also found `admin.delegations`, a key only the Chinese locales carried and nothing asked for

---

## [1.24.0] - 2026-09-29

**Backend Version**: 1.24.0
**Frontend Version**: 1.19.0

### Added
- Export release notes as one markdown document: `POST /release/notes/export` builds it from the stored releases and answers with the document, a suggested filename, how many releases it holds and an explicit report of anything it had to skip or cut. A selection is either explicit ids (what the page has ticked) or the whole filtered set, so exporting every published version of a repository no longer means paging the list in the browser first; the document has one shape and one author - the server writes the title, a summary line and one section per release (its heading, plus a draft / pre-release marker when one applies) with the stored body verbatim - so the page, an API consumer and CI produce byte-identical files. Bodies are copied as written: JIRA keys and author mentions are not rewritten, because linking them is a display concern the screen already handles. One export holds at most 200 releases, and reaching that bound is reported instead of quietly producing a partial document. The page gains a checkbox per release, "select all (filtered)" and "Export selected (N)" in the header, and "Export markdown" for the release that is open.
- Read a page of releases as a list instead of one release at a time: the reading column renders every release of the current page in full - title and tag, the latest / pre-release / draft badges, author and date, the released range and the notes - and each entry carries its own actions (edit, publish, push and delete for the managing roles; export and copy for any reader; the provider link when the release has one), so a release can be acted on without being selected first. The pagination now drives both columns and is reachable from the bottom of the list as well as from the navigator, and clicking a navigator entry scrolls the reading column to that release and marks it instead of replacing the column and hiding the other releases of the page: reviewing a quarter of a release train is one page instead of ten clicks.

### Changed
- Link the version title of a release to the tag it was cut from: the title of an entry is an anchor that opens the tags tab on that tag and loads the commits it released - the mirror of the note icon that walks from a tag to its release. The tag navigator is paginated in the browser, so the page holding the tag is opened before the item is scrolled to, and the tag name travels on the element itself rather than in a selector built out of it. The title keeps the weight of the entry it names and reads as a link only on hover and on focus.

### Documentation
- Two OpenSpec changes describe the work above: `add-release-note-export` (the export contract, the document shape and its bounds) and `list-release-notes-per-page` (reading a page of releases as a list, with the navigator as a jump index).

---

## [1.23.2] - 2026-09-29

**Backend Version**: 1.23.2
**Frontend Version**: 1.18.2

### Added
- Report why an AI summary did not happen instead of falling back silently: a preview that was asked for one answers with `summary_notice`, and the notes form says under the switch that the sections came from the commit subjects

### Fixed
- Call the configured LLM when it has no API key: a model served on localhost takes no credential, and demanding one kept the request from being made at all - the summary was skipped as "not configured" while the provider logged nothing; the `Authorization` header is now sent only when a key is set (an empty `Bearer ` is something providers refuse), and a pass that cannot be made names the piece of configuration that is missing
- Report why an AI summary failed instead of answering with a bare "did not come back": the completion client no longer throws the provider's response away (the status and body are what name the problem - an unknown model, a bad key, a prompt the model will not take - and the API key is taken out of them before they are logged or returned), the reason travels as `summary_notice` (`not_configured` | `provider_error` | `unreadable_answer` | `failed`) with the provider's own message in `summary_error`, and the notes form shows both; the request also carries only the messages, the model and `stream`, since a parameter a given model refuses (`temperature`, `max_tokens`) turns a question it can answer into a 400
- Keep the AI summary from failing on a release of any size: the model is asked only about the commits whose subject does not say what the change is - the rest of the scope stays in the prompt as the context of the summary - so it answers a handful of entries instead of one per commit, and the completion no longer puts a token limit of its own on the answer (800 was room for about 35 entries, so anything larger came back cut off mid-JSON and was reported as a failed call); an answer that does come back cut off is read pair by pair rather than dropped for a syntax error
- Leave merge commits out of the generated release notes: an integration is not a change of its own - what the release added is listed through the commits the merge brought in, in the same scope - so "Merge branch" and "Merge pull request" subjects no longer fill the "Other Changes" section; they are left out of the AI prompt for the same reason, and a scope that holds nothing else renders as the empty scope it is

---

## [1.23.1] - 2026-09-29

**Backend Version**: 1.23.1
**Frontend Version**: 1.18.1

### Added
- Preview the release notes while writing them: the editor toolbar toggles the rendered note (`preview`), the note alone (`preview-only`) and a table of contents, rendered with the same theme as a published note
- Group release notes into Keep a Changelog sections from the wording of a commit subject: a ticket key, a pull request number or a bracketed tag in front of it no longer hides the wording, and subjects that are not conventional commits (or not in English) are grouped instead of landing in "Other Changes" as one flat list
- Summarize a release with the configured LLM: an opt-in "AI summary" on the notes form adds a summary paragraph and a section per commit, answered through the existing LLM proxy configuration (System Settings -> LLM) and falling back to the deterministic notes when no LLM is enabled or the call fails
- Write the generated notes in the language of the caller (section titles and the summary; English, 简体中文, 繁體中文)

### Fixed
- Reverse the Bitbucket Server comparison direction: `/compare/commits` streams the commits reachable from `from` but not from `to` (`git log to..from`), so the provider now exchanges the two refs in the query to honour the documented `to_ref \ from_ref` contract; a newer release was previously reported as missing the commits it added, and a release note was built from the empty `previous \ version` difference ("No commits found")

---

## [1.23.0] - 2026-09-28

**Backend Version**: 1.23.0
**Frontend Version**: 1.18.0

### Added
- Resolve the release scope of a tag on the server: the predecessor is taken from the repository's tags (verified as an ancestor when one is found, otherwise the previous tag in version order), so the commits of a tag are a provider *difference* instead of everything reachable from it
- Add `list_tags_with_commits()` to every git provider (Bitbucket Server, Bitbucket Cloud, GitHub Enterprise), returning each tag with the commit it points to and, when the provider reports one, the commit date; an annotated tag is dereferenced by the provider so the tag object is never mistaken for a commit
- Report the scope behind a release preview (`previous_source`, `previous_verified`, `scope_reason`, `previous_sha`, `version_sha`) and show the short revision next to each ref of the tags panel
- Store the comparison baseline per repository (`release_check_baseline`, migration 033) and narrow a comparison against it, so a merge check only inspects the work of the release being checked
- Answer "does this commit belong to that release?" one commit at a time through the provider (`contains_commit`), so a release holding more commits than any listing cap is still judged exactly

### Fixed
- Report the merge check with a three-state verdict (`contained` / `missing` / `inconclusive`) derived from the provider-side difference: a comparison that was cut short is no longer presented as a pass
- Compute the missing direction as `source \ target`, so shared history cancels out and a repository with years of history no longer needs a commit listing to answer "was this merged?"
- Label a tag that has no predecessor as a first release (and an undeterminable scope as such) instead of reporting "the commit list reached Max Commits" - the old message described a listing limit, not the scope question that had actually gone unanswered
- Warn in the tags panel when the predecessor could only be inferred from the tag order, while still using that scope
- Ask the notes comparison with the resolved revisions, so a tag moved between resolving the scope and comparing cannot change what a release note was built from

### Improved
- Report the trimmed commit list of a release as a display limit ("showing the first N of M"): the count is the scope, and a scan that hit its cap is reported separately
- Prefill a drafted release with the predecessor the server resolved, and re-resolve the scope of the selected tag when the tag list is refreshed
- Restyle the reminder message shown in the release notes panel

### Documentation
- Add the OpenSpec changes `simplify-release-missing-check`, `enhance-release-note-scope` and `add-app-release-diff`

---

## [1.22.2] - 2026-09-27

**Backend Version**: 1.22.2
**Frontend Version**: 1.17.2

### Added
- Group the generated release notes by *Keep a Changelog* sections (Added, Changed, Deprecated, Removed, Fixed, Security), with one emoji per section
- Add `JIRA_BASE_URL` / `JIRA_PROJECT_KEYS` and publish them through `GET /api/v1/rbac/settings/jira`, so the generated notes and the UI link the same tickets
- Return the profile picture of a release author (`author_avatar_url`) with every release
- Return the provider account and profile page of a commit author (`author_username`, `author_url`) from every git provider

### Fixed
- Show the badges of the active tab only: the tag view no longer decorates a tag with the `vX` / `Latest` badges of the release selected on the releases tab
- Preselect the tag a release is drafted for (the tag clicked in the navigator, else the one selected there, else the newest) instead of a fixed version
- List the tags newest first in the version and ref pickers and drop repeated ref names (UI de-duplication plus a cleanup of the cached ref payload)

### Improved
- Link the JIRA ticket keys of commit messages in the commit tables, the commit check and the exported HTML report
- Mention commit authors as `@login` linked to their provider profile in the generated notes, the commit tables and the report
- Link the JIRA tickets of hand written release notes when they are displayed (code blocks and existing links are left untouched)
- Show the author profile picture next to the release notes and in the navigator

### Changed
- Rename the note sections to the Keep a Changelog vocabulary: Features → Added, Bug Fixes → Fixed, Performance / Refactoring / Maintenance → Changed, Reverts → Removed; Documentation and Tests keep a section of their own

---

## [1.22.1] - 2026-09-27

**Backend Version**: 1.22.1
**Frontend Version**: 1.17.1

### Added
- Link the `Full Changelog` range of a release to the revision comparison of the git provider (Bitbucket Cloud `{new}%0D{old}`, Bitbucket Server/Data Center `compare/commits?sourceBranch&targetBranch`, GitHub `base...head`)
- Split the release navigator into `Releases` and `Tags` tabs, each with its own pagination (server-side for releases, browser-side for tags)
- Map a tag to the commits it released, scoped against the next older tag of the repository
- Show a note icon on tags that already have a release, jumping to that note from any page of the list

### Fixed
- Reuse an already stored project / repository / user when the same remote entity is addressed through another business key, instead of failing with a duplicate key error on `POST /api/v1/reviews`
- Keep the original cause when a flush fails during an upsert: the failed payload is recorded in a fresh transaction instead of masking the error with a `PendingRollbackError`
- Look releases up by the payload business keys, so a retry through an aliased Cloud workspace updates its own review
- Keep the release tag index within the `GET /release/notes` limit of 200 rows per call

### Improved
- Follow the application theme in the rendered release note and the markdown editor (md-editor dark palette blended with the app surfaces)
- Open note links in a new tab so the release page is not replaced

### Changed
- Render the draft / edit release panel on demand instead of always showing the right column
- Move the read-only notice above the navigator so non-admins keep the full width

---

## [1.22.0] - 2026-09-26

**Backend Version**: 1.22.0
**Frontend Version**: 1.17.0

### Added
- Support Bitbucket Cloud (bitbucket.org) as a git provider next to Bitbucket Server/Data Center, resolved per project or per request
- Add dedicated Bitbucket Cloud credentials (`BITBUCKET_CLOUD_USER` / `BITBUCKET_CLOUD_APP_PASSWORD` / `BITBUCKET_CLOUD_TOKEN`) so both platforms can run side by side
- Add `workspace_slug` to PR reviews and release diff requests so the Cloud workspace can differ from the business project key
- Offer Bitbucket Cloud workspaces for selection, merged from `BITBUCKET_CLOUD_WORKSPACES`, the Cloud API and the workspaces already synced locally
- Add the Releases workspace: release comparison, commit membership check, commit lists and HTML/PNG export
- Add release notes management (new tables, API, permissions and view)
- Add a per-repository endpoint returning branches and tags for the release ref pickers

### Fixed
- Keep Server and Cloud credentials apart and log the resolved auth mode on provider startup
- Return actionable messages when Bitbucket Cloud authentication fails, including on a workspace the account cannot see
- Keep the payload project key as the business key while addressing the Cloud workspace remotely
- Strip the account name from Cloud clone URLs before persisting repository URLs
- Prevent stale analytics responses from overwriting newer data

### Improved
- Highlight missing release commits in red in the UI and in the exported HTML report
- Improve the commit tables: short SHAs with copy, per-commit links and clearer bounded-set hints
- Compare releases through the provider compare API and remove redundant provider requests

### Changed
- Rework the Releases page into a two-column layout (compare | check) and surface it in the main navigation
- Sync TypeScript compiler settings with the current toolchain
- Categorize scoped conventional commits correctly in the release tooling

---

## [1.21.1] - 2026-09-07

**Backend Version**: 1.21.1
**Frontend Version**: 1.16.1

### Added
- Add session idle heartbeat and enhance backend idle-session expiration handling
- Show PR author user info on Task Assignment detail view

### Fixed
- Fix PDF/Excel export: support Chinese fonts (i18n) and include missing PR metadata in exported files

### Changed
- Enhance score comments template used by quick score buttons and score range guide
- Improve user session management to keep idle timeout consistent

---

## [1.21.0] - 2026-09-02

**Backend Version**: 1.21.0
**Frontend Version**: 1.16.0

### Added
- Add user comment template
- Add comments template for score review
- Purge expired tokens older than 30 days automatically

### Changed
- Enhance analytics data retrieval and reduce the number of API requests
- Extend `.gitignore` to support more agent tooling
- Update `tsconfig.json` to fix CI issues
- Update GitHub CI workflow and fix git user info

---

## [1.20.6] - 2026-08-14

**Backend Version**: 1.20.6
**Frontend Version**: 1.15.6

### Added
- Support Bitbucket token access for git operations (configurable via env)
- Add unit-test-backend and unit-test-frontend skills for automated test generation
- Enhance git user query with flexible matching (username/display name/email)

### Fixed
- Update ScoreListView: simplify score display and remove redundant logic
- Fix frontend unit tests for language switcher, language composable, permission composable, and notification store

---

## [1.20.5] - 2026-07-23

**Backend Version**: 1.20.5
**Frontend Version**: 1.15.5

### Added
- Add `search_query` backend filter to Task Assignment page (search across PR ID, project, repo, reviewer)
- Display PR title and description from metadata in Review Information table
- Add `.github` project governance files (issue templates, PR template, CODEOWNERS, SECURITY.md, CONTRIBUTING.md, CI workflow)

### Fixed
- Fix session expiration: preserve remaining Redis TTL on token refresh to enforce 2-hour idle timeout
- Fix CSS cascade ordering for consistent N/A italic styling in review details

### Changed
- Enhance N/A display with italic font style when PR metadata fields are missing
- Update CI pipeline: add frontend vitest job, remove redundant type-check step, fix pytest command

### Documentation
- Enhance PRD.md with comprehensive endpoint audit and Git user auto-binding specification
- Add update-prd skill for automated PRD maintenance

---

## [1.20.4] - 2026-07-23

**Backend Version**: 1.20.4
**Frontend Version**: 1.15.4

### Added
- Pagination for task assignment details page

### Fixed
- SSE connection stability improvements
- Filter persistence: keep filter when navigating back, clear on explicit clear

### Changed
- [Refactor] SSE connection handling
- [Refactor] Git user retrieval logic
- Update banner behavior

---

## [1.20.3] - 2026-07-16

**Backend Version**: 1.20.3
**Frontend Version**: 1.15.3

### Added
- Unified interaction behavior for language and theme switcher
- Language switcher on auth page
- Updated background of login page
- Pagination handling for project registry

### Fixed
- update lang flag

### Dependencies
- update prompt in account registry
- upgrade page-agent

---

## [1.20.2] - 2026-07-15

**Backend Version**: 1.20.2
**Frontend Version**: 1.15.2

### Fixed
- update PR link of scores management page

### Changed
- [Refactor] enhance bitbucket service management
- [Refactor] validate git provider
- [Refactor] define enum to manage multiple git providers

### Documentation
- add docs to describe on how to increase git provider in future

---

## [1.20.1] - 2026-07-13

**Backend Version**: 1.20.1
**Frontend Version**: 1.15.1

### Changed
- [Refactor] enhance sse connections

### Documentation
- sync features change into AGENTS and README

### Other Changes
- 6bffad9 styles: enhanced task assignment details page layout

---

## [1.20.0] - 2026-07-10

**Backend Version**: 1.20.0
**Frontend Version**: 1.15.0

### Added
- support multiple git provider

---

## [1.19.3] - 2026-07-10

**Backend Version**: 1.19.3
**Frontend Version**: 1.14.3

### Fixed
- enhance the date range filter

### Changed
- [Refactor] enhance scoring rate

### Documentation
- update github
- handle github PR

---

## [1.19.2] - 2026-07-07

**Backend Version**: 1.19.2
**Frontend Version**: 1.14.2

### Added
- enhance redis connections
- record reviews deletion in audit log

### Fixed
- enhance review deletion

### Other Changes
- f8810ac styles: fix audit log details dialog layout issues
- 34ce5b1 Merge pull request #30 from aaronpliu/main
- c50d01d Merge pull request #29 from aaronpliu/feature/PRLedger_NewUI
- 47033e5 Merge pull request #28 from aaronpliu/feature/PRLedger_NewUI
- e27f9b0 Merge pull request #27 from aaronpliu/feature/PRLedger_NewUI
- fd72e17 Merge pull request #26 from aaronpliu/feature/PRLedger_NewUI
- 4ef7c77 Merge pull request #25 from aaronpliu/feature/PRLedger_NewUI

---

## [1.19.1] - 2026-06-30

**Backend Version**: 1.19.1
**Frontend Version**: 1.14.1

### Added
- add a banner in reviews page
- update page agent icon

### Fixed
- fix permission in 028 db migration script

---

## [1.19.0] - 2026-06-28

**Backend Version**: 1.19.0
**Frontend Version**: 1.14.0

### Added
- enhance the behavior of page agent
- enhance page agent style
- allow page agent to show
- setup llm proxy in backend
- integrate page agent into prledger system

### Fixed
- enhance the diff2html style

---

## [1.18.2] - 2026-06-25

**Backend Version**: 1.18.2
**Frontend Version**: 1.13.2

### Added
- add i18n for git user management
- manage git user in admin

### Fixed
- enhanced user add by admin
- remove review ID since it's hashed for now
- enhance git user creation and remove duplicate endpoint

### Dependencies
- rename UserManagementView

---

## [1.18.1] - 2026-06-21

**Backend Version**: 1.18.1
**Frontend Version**: 1.13.1

### Added
- take public id in url of review details
- enhance review ID for security requirement
- delete failed reviews in admin UI
- enhance permission for system admin
- add new columns in rules table

### Fixed
- upgrade element-plus to 2.14.2

### Documentation
- archied id-obfuscator
- handle ID with security approach
- remove app-name of openspec

---

## [1.18.0] - 2026-06-20

**Backend Version**: 1.18.0
**Frontend Version**: 1.13.0

### Added
- add "app name" as filter in scores page
- navigate to project as per app name from menu

### Documentation
- implement multiple app view and query

---

## [1.17.3] - 2026-06-18

**Backend Version**: 1.17.3
**Frontend Version**: 1.12.1

### Added
- handle metrics

### Fixed
- update env var

### Documentation
- archive wire-all-remaining-metrics
- implement the remaining tasks of wire-all-remaining-metrics
- archived fix-missing-metrics-at-startup
- archived observability

---

## [1.17.2] - 2026-06-15

**Backend Version**: 1.17.2
**Frontend Version**: 1.12.1

### Fixed
- Wired all MetricsCollector gauges to service/endpoint code (user stats, project stats, PR counts, backlog)
- Added system metrics collection background task (CPU, memory, disk via psutil every 60s)
- Added error tracking in middleware (errors_total on exceptions, rate limit errors)
- Fixed PR count queries: now counts distinct PRs correctly across all status types
- Initialized user/project/PR metrics with real database values at startup
- Fixed SQL incompatibility in `func.distinct()` for multi-column distinct counts

---

## [1.17.1] - 2026-06-14

**Backend Version**: 1.17.1
**Frontend Version**: 1.12.1

### Added
- Consolidated Prometheus, Grafana, and AlertManager into standalone `monitoring/` directory
- Standalone `monitoring/docker-compose.yml` for independent monitoring stack deployment
- AlertManager configuration with severity-based routing and optional Slack integration
- Prometheus alert rules for application health (API down, error rate, latency, backlog)
- Prometheus alert rules for infrastructure health (CPU, memory, disk, DB connections)
- Auto-provisioned Grafana dashboards: PRLedger Overview + Review Analytics

### Fixed
- Grafana container restart loop — fixed healthcheck timing and removed deprecated plugin
- AlertManager startup crash — fixed `--test.config` flag removed in AlertManager 0.25+
- AlertManager Slack integration — entrypoint script conditionally generates config
- Metrics exposure — merged MetricsCollector business metrics onto shared registry with Instrumentator
- Prometheus scrape target — entrypoint now handles env var substitution reliably
- Podman port binding — explicit `0.0.0.0:` for external network access
- Docker network consistency — all monitoring services use `code-review-network`

### Changed
- Refactored Prometheus config to use template + entrypoint for config generation
- Simplified Grafana healthcheck to avoid false restarts

### Documentation
- Updated README with monitoring stack deployment instructions
- Updated `monitoring/.env.example` with all configurable variables

### Dependencies
- add environment varaible for monitoring

### Other Changes
- c9ffd90 Merge pull request #24 from aaronpliu/main
- f598cf9 Merge pull request #23 from aaronpliu/feature/PRLedger_NewUI
- 25dafd0 Merge pull request #22 from aaronpliu/feature/PRLedger_NewUI

---

## [1.17.0] - 2026-06-13

**Backend Version**: 1.17.0
**Frontend Version**: 1.12.0

### Added
- optimize "create rule" dialog
- add auto assignment rule UI with openspec
- add auto assignmen rule
- add codegraph and openspec support

### Fixed
- enhance auto_assign

---

## [1.16.2] - 2026-06-10

**Backend Version**: 1.16.2
**Frontend Version**: 1.11.2

### Added
- openspec archive
- enhance review association
- add openspec

### Fixed
- add i18n for prompt of add score button

### Changed
- [Refactor] update git user and auth user endpoints
- [Refactor] enhance system function on user cascaded deletion

### Documentation
- archived /users endpoint refactor

---

## [1.16.1] - 2026-06-07

**Backend Version**: 1.16.1
**Frontend Version**: 1.11.1

### Added
- enhanced associated reviews dialog to quickly look up from candidate reviews

### Changed
- [Refactor] enhance database connection and update default value
- [Refactor] optimize sse connection and enhance exception handling

### Other Changes
- 6ec1cb8 Merge pull request #21 from aaronpliu/main
- 596d5de Merge pull request #20 from aaronpliu/feature/PRLedger_NewUI
- 70fbda2 Merge pull request #19 from aaronpliu/feature/PRLedger_NewUI

---

## [1.16.0] - 2026-06-06

**Backend Version**: 1.16.0
**Frontend Version**: 1.11.0

### Added
- Show review ID in reviews page
- Support to deassociate reviews
- Support to associate any 2 of reviews for comparison

### Fixed
- Align card size for scores and associated reviews consistently

---

## [1.15.2] - 2026-06-03

**Backend Version**: 1.15.2
**Frontend Version**: 1.10.1

### Added
- add a pin to mark the reviews
- enhance the archive for task assignment
- add archived filter for task assignment

### Fixed
- sorting issue as per severity
- fix sse connection

---

## [1.15.1] - 2026-05-31

**Backend Version**: 1.15.1
**Frontend Version**: 1.10.0

### Added
- support date range filter in reviews and task assignement page
- enhance sse event handling

### Fixed
- enhance the lable of time period in task assignment analytics
- enhance the chart lable display in dashboard
- enhance redis connection
- enhance the filter
- applied fix for CVE-2026-48710
- update html  issue
- enhance the chart display in full screen

### Changed
- [Refactor] enhance score table to display
- [Refactor] enhance review information table to show PR meta info

---

## [1.15.0] - 2026-05-28

**Backend Version**: 1.15.0
**Frontend Version**: 1.9.5

### Added
- fine-tune chart in full screen
- add chart to show issues as per severity and enhance charts with full screen
- enhance to take screenshot for AI review result
- enhanced global search

### Fixed
- fix style issue of PR meta info in screenshot
- optimize error handling for sse connection
- fix filter of severity issue in task assignment page
- enhance API request
- fix filter of severity issue in reviews
- enhance notification polling
- enhanced sse connection and exception handling
- update field name
- enhance database connection and logging

---

## [1.14.1] - 2026-05-22

**Backend Version**: 1.14.1
**Frontend Version**: 1.9.1

### Fixed
- **SSE connection tracking**: Fixed admin user connection cleanup — `_sse_event_generator` now receives the correct `tracking_username` from `stream_reviews`, preventing stale connection accumulation and 429 errors for admin users
- **SSE filter for non-admin users**: Removed 403 block; any authenticated user can now connect. Non-admin users without a linked Bitbucket account receive no events silently instead of being rejected
- **ECharts initialization**: Fixed `LineChart.vue` to wait for `onMounted` before rendering, eliminating DOM width/height warnings on the Task Assignment Analytics page
- **ECharts grid API**: Replaced deprecated `grid.containLabel: true` with modern `grid.outerBounds` in `BarChart.vue` and `LineChart.vue` (ECharts v6 compatibility)

### Other Changes
- 487e657 Import SSEReviewCreatedEvent type in TaskAssignmentView

---

## [1.14.0] - 2026-05-21

**Backend Version**: 1.14.0
**Frontend Version**: 1.9.0

### Added
- add SSE for reviews and task assignment page
- add agent team for the system

### Other Changes
- c7536fc Merge pull request #18 from aaronpliu/main
- c7f089c Merge pull request #17 from aaronpliu/feature/PRLedger_NewUI
- 5481125 Merge pull request #16 from aaronpliu/feature/PRLedger_NewUI
- cbc0645 Merge pull request #15 from aaronpliu/feature/PRLedger_NewUI
- bbb5c6f Merge pull request #14 from aaronpliu/feature/PRLedger_NewUI
- 7b85f93 Merge pull request #13 from aaronpliu/feature/PRLedger_NewUI

---

## [1.13.5] - 2026-05-20

**Backend Version**: 1.13.5
**Frontend Version**: 1.8.5

### Added
- hide swagger in prod
- update table index for /reviews to identify duplicate rows
- update PR URL
- add statement and tips for task assignment analytics charts

### Fixed
- update source_branch length
- update GET /users query parameters

---

## [1.13.2] - 2026-05-12

**Backend Version**: 1.13.2
**Frontend Version**: 1.8.2

### Fixed
- enhance performance issue to handle timezone
- fix line color for line chart when theme change
- enhance exceptions
- fix frontend build issue
- enhance auth user and git user status

---

## [1.13.1] - 2026-05-10

**Backend Version**: 1.13.1
**Frontend Version**: 1.8.1

### Added
- activate or deactive user
- add a refresh button in PAT page

### Fixed
- enhance git user
- continue to enhance permission for users
- enhance permission for /users endpoint
- enhance timezone for PAT

### Dependencies
- enhance profile window size

---

## [1.13.0] - 2026-05-10

**Backend Version**: 1.13.0
**Frontend Version**: 1.8.0

### Added
- add personal access token
- add avatar in admin page

### Fixed
- optimize the statistics card in task assignment analytics page
- add i18n for system settings button
- add i18n for review validation

---

## [1.12.0] - 2026-05-08

**Backend Version**: 1.12.0
**Frontend Version**: 1.7.0

### Added
- support avatar in profile

---

## [1.11.1] - 2026-05-07

**Backend Version**: 1.11.1
**Frontend Version**: 1.6.1

### Fixed
- enhance background pic display with high quality
- update import error
- expand git_code_diff to medium text
- enhance the error message popup when multiple error occurred

---

## [1.11.0] - 2026-05-06

**Backend Version**: 1.11.0
**Frontend Version**: 1.6.0

### Added
- [may] add background pic for login
- [may] enhance the statistics chart of task assignment
- [may] add task assignment analytics

### Fixed
- fix i18n nesting mismatch issue
- [may] Better cross-browser compatibility

---

## [1.10.1] - 2026-05-05

**Backend Version**: 1.10.1
**Frontend Version**: 1.5.1

### Bug Fixes
- **Multiple Reviewers Display** - Enhanced multiple reviewers display in task assignment page
- **i18n for Score List & Analytics** - Enhanced internationalization for score list and analytics page
- **Null/Undefined Handling** - Fixed null and undefined issue for notifications
- **Reviewer Comments** - Fixed reviewer comments issue
- **Notification Indicator** - Enhanced indicator display for notifications
- **AI Review Results i18n** - Enhanced internationalization for AI review results

### Improvements
- **Unassigned Filter** - Enhanced "unassigned" filter
- **Scores Page Avatars** - Enhanced avatars for PR user and reviewer in Scores management page

---


## [1.10.0] - 2026-05-05

**Backend Version**: 1.10.0
**Frontend Version**: 1.5.0

### Features
- **Review Scores** - Added scores for each review
- **Notifications** - Implemented notifications system

### Bug Fixes
- **i18n for Score List & Analytics** - Enhanced internationalization
- **No AI Review Result UI** - Enhanced display when no AI review result
- **Import Error** - Resolved import error (amy)
- **Review Navigation** - Fixed navigation in review details
- **Pagination Optimization** - Optimized pagination in backend
- **Unassigned Task** - Enhanced "Unassigned" task by review admin
- **Single/Multiple Reviewer Scoring** - Enhanced scoring for single or multiple reviewers

### Improvements
- **Unscored Reviews Priority** - Refactored to show unscored reviews in priority
- **Implementation Docs** - Consolidated phase4 implementation documentation

---


## [1.9.1] - 2026-05-03

**Backend Version**: 1.9.1
**Frontend Version**: 1.4.1

### Features
- **Toggle for Scored Reviews** - Added toggle button to hide/show scored reviews
- **Bulk Task Assignment** - Added bulk operation for task assignment

### Bug Fixes
- **Remove Change PR Status** - Removed the "Change PR Status" feature
- **Bulk Operation Enhancements** - Enhanced bulk operation for reviews
- **Multiple Reviewers Display** - Enhanced display for multiple reviewers on same PR
- **i18n Enhancements** - Enhanced internationalization for all pages
- **Chart Labels & Axes** - Enhanced labels and x/y axis display
- **Dark Theme Dashboard** - Enhanced dashboard in dark theme
- **Score Calculation Fix** - Fixed score issue on first-time scoring
- **Create Tag Script** - Fixed create_tag script issues

---


## [1.9.0] - 2026-05-02

**Backend Version**: 1.9.0
**Frontend Version**: 1.4.0

### Features
- **PR Review Validation** - Added validation for pull request reviews
- **Release Manager Skill** - Automated release workflow integration
  - New `release-manager` skill for consistent version management
  - Automated changelog generation and dependency synchronization
  - Git tag creation with proper annotations

### Bug Fixes
- **Audit Logs** - Enhanced audit logging functionality
- **Admin Theme & Filtering** - Fixed theme issues and improved admin page filtering
- **PR Review Validation** - Enhanced validation of PR review insertions
- **Code Diff Display** - Improved code diff display styling
- **Theme & Code Diff** - Enhanced theme and code diff styling (multiple improvements)
- **Web Directory Cleanup** - Removed obsolete `web/` directory
- **Console Element Issues** - Fixed console issues with Element Plus component sliding

---

### Added
- **Release Manager Skill** - Automated release workflow integration
  - New `release-manager` skill for consistent version management
  - Automated changelog generation and dependency synchronization
  - Git tag creation with proper annotations

- **Admin Password Reset** - Enhanced admin user management
  - Admins can now reset passwords for other users
  - New endpoint `POST /api/v1/admin/users/{user_id}/reset-password`
  - Force password change on next login option

- **Enhanced Score Management** - Improved score display and analytics
  - Enhanced score table with better filtering and sorting
  - Improved score analytics dashboard with advanced charts
  - Better score visualization in review details

- **Timezone Support** - Comprehensive timezone handling
  - Added `timezone.py` utility module for timezone conversions
  - Proper UTC timestamp handling across all models
  - Enhanced datetime display with timezone awareness

- **UI Navigation Enhancements** - Improved user experience
  - Added floating navigation in review details page
  - Better AI review result styling
  - Improved data lazy loading performance

### Fixed
- **Reviewer Visibility** - Fixed visible reviews filtering for reviewer role
- **Database Connection** - Enhanced connection handling and error recovery
- **AI Review Integration** - Fixed AI review ID handling and theme compatibility
- **Platform Compatibility** - Added tzdata dependency for cross-platform stability

### Technical Details
- **Backend Version**: 1.8.0 (FastAPI service)
- **Frontend Version**: 1.3.0 (Vue 3 application)
- **Database Migrations**: New migration for admin password reset functionality
- **Dependencies**: Added tzdata for timezone support

---

## [1.7.1] - 2026-04-26

### Changed
- **Version Bump**: Backend updated to v1.7.1, Frontend updated to v1.2.1
- **Configuration**: Removed unused `PROJECT_VERSION` field from `Settings` and `.env.example` to prevent future drift

---

## [1.7.0] - 2026-04-22

### Added
- **System Settings Management** - Centralized system configuration
  - New `system_setting` table for storing system-wide settings
  - Admin UI for managing system settings
  - Backend CRUD endpoints for system settings

- **Enhanced Admin Dashboard** - Comprehensive admin overview
  - New admin dashboard view with key metrics
  - Project registry management in admin page
  - Enhanced delegation query and management

- **Session Management** - User login session tracking
  - Manage user login sessions by user and admin
  - Enhanced session info display
  - Enhanced logged token and refresh mechanism

- **PR ID Hyperlinks** - Quick navigation to pull requests
  - Hyperlink for PR ID in task assignment page
  - Enhanced PR URL handling with `usePrUrl` composable

- **Code Diff Enhancements** - Improved diff visualization
  - Show code diff with diff2html in task assignment details page
  - Enhanced code diff styles referencing theme color
  - Optimized UI display for user-agent

- **Score Analytics Dashboard** - Enhanced analytics visualization
  - Improved score distribution charts
  - Better performance metrics display

- **i18n Enhancements** - Expanded internationalization support
  - Updated translations for en, zh-CN, zh-TW
  - Enhanced search for audit logs and sessions

- **Multi-Git Provider Support** - Broader Git provider compatibility
  - Replaced specific prefix of git provider to support more providers

### Changed
- **Task Assignment Workflow** - Improved task assignment experience
  - Enhanced sequence for task assignment
  - Highlight unassigned tasks with obvious tags
  - Allow PR user to view self-raised PR
  - Show more recent reviews
  - Add "next" button in reviews detail page for quick navigation
  - Enable switching reviews in details page

- **Filter Enhancements** - Better filtering capabilities
  - Optimize user filter
  - Add app_name as filter
  - Enhance filter styles and fix app name display

- **UI/UX Improvements** - Visual refinements across the application
  - Update styles of login and registry page
  - Optimize dashboard display
  - Optimize banner in code reviews page
  - Optimize records display as per resolution
  - Update menu style in admin layout

- **Permission Updates** - Refined access control
  - Enhance admin page access
  - Update permission for TAM page
  - Fix permission and score for reviewer
  - Update permission to view task assignment

### Fixed
- **Deprecated API Parameters** - Updated deprecated `Query()` parameter usage
- **Docker Configuration** - Fixed Dockerfile and nginx.conf issues
- **User Role Management** - Resolved user role management issues
- **Admin Route** - Fixed admin route issue after rename
- **Pagination** - Resolved pagination issues
- **Build Issues** - Fixed frontend build problems
- **Dependency Vulnerabilities** - Replaced xlsx with exceljs to avoid vulnerabilities
- **Delegation Status** - Handle delegation status transition with lifespan
- **Comments Component** - Fixed comments component display issue
- **PR User/Reviewer Filter** - Updated filter logic
- **Copyright/Version Display** - Fixed copyright and version info show in pages

### Technical Details
- **Backend Version**: 1.7.0 (FastAPI service)
- **Frontend Version**: 1.2.0 (Vue 3 application)
- **Database Migrations**: Added system settings table (migration 015), project registry permissions (migration 013), AI review ID column (migration 014)
- **Dependencies**: Replaced xlsx with exceljs for security

---

## [1.6.0] - 2026-04-13

### Added
- **Multi-Reviewer Review Architecture** - Split review persistence into base review and reviewer assignment tables
  - Added `pull_request_review_base` for shared PR review data
  - Added `pull_request_review_assignment` for reviewer-specific assignment state
  - Added migration coverage for the new review model and permission updates

- **Review Assignment and Delegation Flows** - Expanded review administration workflow across backend and UI
  - Added reviewer assignment tracking with assignment status and reviewer comments
  - Added frontend task assignment and role delegation management support
  - Added backend support for delegated review administration flows

### Changed
- **Backend Review Mapping** - Refactored ORM and service layers to use the new base-plus-assignment schema
  - Updated review, project, repository, and user relationships to target the new tables
  - Flattened base and assignment data at the service boundary to preserve the existing API response shape
  - Updated project statistics and assignment endpoints for the new schema

- **Release Metadata** - Aligned backend and frontend version surfaces for the new release
  - Backend version bumped to 1.6.0
  - Frontend version bumped to 1.1.0
  - Documentation updated to reflect the new release

### Fixed
- **Legacy Review Compatibility** - Removed stale single-table review assumptions after the schema refactor
  - Fixed assignment flows that previously depended on `pull_request_review.reviewer IS NULL`
  - Fixed mixed review model imports after consolidating canonical models
  - Fixed review statistics queries against the refactored tables

### Technical Details
- **Backend Version**: 1.6.0 (FastAPI service)
- **Frontend Version**: 1.1.0 (Vue 3 application)
- **Database Migrations**: Added multi-reviewer and permission updates through migrations 011 and 012

---

## [1.5.0] - 2026-04-08

### Added
- **Vue.js Frontend Application** - Complete rewrite using modern Vue 3 framework
  - Full TypeScript support with Vue 3 Composition API
  - Element Plus UI component library integration
  - Vue Router for SPA navigation
  - Pinia state management
  - Internationalization (i18n) support
  - Responsive design for all screen sizes
  
- **Enhanced Code Diff Viewer** - Professional diff visualization with Diff2Html
  - Side-by-side and unified view modes
  - Syntax highlighting for multiple languages
  - Line number synchronization
  - Sticky line numbers during horizontal scroll
  - Dark theme support
  
- **Advanced Review Management**
  - Multi-reviewer score tracking
  - Real-time review status updates
  - Comprehensive filtering and search
  - Export capabilities (PDF, Excel)
  
- **Analytics Dashboard**
  - Interactive charts with ECharts
  - Score distribution analysis
  - Review trends over time
  - Performance metrics

### Changed
- **Frontend Architecture** - Migrated from vanilla JS to Vue 3
  - Modern build system with Vite 7.x
  - Component-based architecture
  - Type-safe development with TypeScript
  - Improved code organization and maintainability
  
- **API Integration** - Enhanced backend communication
  - Axios for HTTP requests with interceptors
  - Automatic token refresh
  - Better error handling and user feedback
  - WebSocket support for real-time updates

### Fixed
- **Diff Rendering Issues** - Resolved line number scrolling problems
  - Fixed `position: absolute` causing line numbers to detach
  - Implemented `position: relative` for proper document flow
  - Synchronized scrolling in side-by-side mode
  
- **Router Deprecation Warnings** - Updated to Vue Router 5 best practices
  - Replaced deprecated `next()` calls with return values
  - Cleaner navigation guard implementation

### Removed
- **PWA Support** - Removed vite-plugin-pwa and related configurations
  - Simplified build configuration
  - Reduced bundle size
  - Focused on core functionality

### Technical Details
- **Backend Version**: 1.5.0 (FastAPI service)
- **Frontend Version**: 1.0.0 (Vue 3 application)
- **Build Tools**: Vite 7.3.2, TypeScript 6.0.2
- **UI Framework**: Element Plus 2.13.6
- **State Management**: Pinia 3.0.4
- **Routing**: Vue Router 5.0.4

---

## [1.4.0] - 2026-04-06

### Added
- **Diff2HTML Integration** - Enhanced code diff visualization in the review UI
  - Integrated diff2html library for syntax-highlighted, interactive diff display
  - Added `web/lib/diff2html-ui.min.js` and `web/lib/diff2html.min.css`
  - New `scripts/update_diff2html.sh` script for library updates
  - Improved readability of code changes during code review

- **Score Deletion Functionality** - Ability to delete review scores
  - New endpoint for removing scores from reviews
  - Database migration: `alembic/versions/005_add_active_and_deletion_tracking_to_score.py`
  - Added `is_active` flag for soft deletion support

### Changed
- **UI Material Design Upgrade** - Complete visual overhaul with Material Design principles
  - Refactored UI with material design styles (`web/css/material-design.css`)
  - Enhanced component styles: buttons, cards, chips, forms, typography
  - Added Ripple effect component (`web/js/components/Ripple.js`)
  - Improved theme support for light/dark modes
  - Enhanced visual hierarchy and spacing across all components

- **Cache Enhancement** - Improved cache handling for different themes
  - Cache now accounts for theme selection
  - Better cache invalidation strategy for UI-related data

### Fixed
- **Score Logic Enhancement** - Corrected score behavior for first-time reviewer updates
  - Fixed edge case when reviewer updates score for the first time
  - Improved score calculation accuracy in multi-reviewer scenarios

- **Cache Cleanup Script** - Enhanced `clear_cache.py` reliability
  - Improved error handling and logging
  - Better support for selective cache clearing patterns

---

## [1.3.2] - 2026-04-05

### Added
- **Review UI Testing Page** - Interactive web interface for API testing and review visualization
  - New `web/index.html` page for manual testing of review endpoints
  - Support for multiple themes (light/dark mode)
  - Enhanced parameter controls for GET /reviews endpoint with additional filtering options
  - Real-time score display and editing capabilities
  - Visual representation of reviewer comments and suggestions
  
- **Cache Management Script** - Utility for clearing Redis cache
  - New `scripts/housekeeping/clear_cache.py` for cache cleanup operations
  - Supports selective cache clearing by key patterns
  - Logging integration for audit trail
  - Helps maintain cache consistency during development and production

### Changed
- **Score Architecture Refactoring [BREAKING]** - Separated score data from review results into dedicated table
  - Created new `review_score` table with proper normalization for better data organization
  - Database migration: `alembic/versions/004_refactor_score_to_separate_table.py`
  - Scores can now be managed independently at PR level or file level
  - Removed score fields from `create_review` endpoint to simplify API contract
  - New `ReviewScoreService` for dedicated score management operations
  - Updated score summary logic for better aggregation and reporting
  - **Migration Note**: Existing review data automatically migrated to new schema
  
- **Enhanced Review Query Logic** - Improved data retrieval and filtering
  - Fixed reviewer_comments field population in GET /reviews responses
  - Optimized review score queries with proper JOIN strategies
  - Enhanced statistics calculation accuracy for dashboard metrics
  - Better handling of multi-reviewer scenarios with independent scoring
  
- **Schema Unification** - Standardized Pydantic schemas across services
  - Unified schema configurations in all service layers (project, user, review)
  - Consistent response models with proper type annotations
  - Improved type safety and validation across API boundaries
  - Reduced code duplication through shared schema definitions
  
- **Folder Structure Optimization** - Reorganized scripts for better maintainability
  - Moved utility scripts to `scripts/housekeeping/` directory for better organization
  - Renamed `scripts/deployment/clear_cache.py` → `scripts/housekeeping/clear_cache.py`
  - Renamed `scripts/cleanup_database.py` → `scripts/housekeeping/clear_database.py`
  - Moved `scripts/review_ui.html` → `web/index.html` for clear separation of concerns
  
- **Deprecated Method Replacement** - Updated SQLAlchemy model definitions
  - Replaced deprecated column definition patterns in Project, Repository, and User models
  - Ensured compatibility with latest SQLAlchemy 2.0 standards
  - Improved model initialization and relationship definitions

### Fixed
- **Cache Error on Score Updates** - Resolved cache invalidation issues
  - Fixed cache key mismatch when updating scores in multi-reviewer scenarios
  - Proper cache refresh after score modifications to prevent stale reads
  - Eliminated stale data problems in review queries
  
- **User Cache Issues** - Corrected user data caching behavior
  - Fixed cache serialization/deserialization for user objects
  - Improved cache hit rates for frequently accessed user data
  - Prevented cache corruption from improper object storage
  
- **Type Errors** - Multiple type annotation fixes across codebase
  - Fixed type mismatches in review service methods
  - Corrected return type annotations in API endpoints (reviews, users)
  - Improved type safety in user and review operations
  - Enhanced IDE support and static analysis accuracy
  
- **Exception Handling** - Enhanced error output and logging
  - Better error messages for debugging with contextual information
  - Improved exception propagation in middleware layer
  - More informative stack traces for faster issue resolution

### Technical Details
- **Database Schema**: New `review_score` table separates scoring from review content, enabling independent score management
- **Caching Strategy**: Fixed composite key usage `(project_key, repository_slug, pull_request_id)` for consistent cache behavior
- **API Design**: Simplified create_review by removing score parameters; use dedicated score endpoints instead
- **UI Enhancement**: Modern responsive design with theme support, accessible via `/web/index.html`
- **Code Quality**: Unified schema patterns reduce duplication by ~30% and improve maintainability
- **Backward Compatibility**: Migration script ensures existing data works seamlessly with new schema

---

## [1.3.1] - 2026-03-31

### Added
- **Multi-Reviewer Score Support** - Complete independent scoring workflow for multiple reviewers
  - UPSERT pattern for review scores: creates new record if reviewer hasn't scored, updates if exists
  - Each reviewer maintains independent score history with separate iteration tracking
  - Per-reviewer `is_latest_review` flag ensures correct latest score identification
  - Supports unlimited reviewers per PR/file combination without conflicts
  
- **Enhanced Score Update Logic** - Intelligent create-or-update behavior
  - New `upsert_review_score()` method replaces update-only approach
  - Automatic base data reuse: New reviewers inherit AI review data (diff, suggestions, metadata)
  - Proper error handling: Distinguishes between "no AI review yet" vs "new reviewer needs record"
  - Clear guidance messages direct users to submit AI review first if missing
  
- **Score Iteration Management** - Per-reviewer version tracking
  - Each reviewer's iterations tracked independently (reviewer A iteration 1, 2, 3...; reviewer B iteration 1, 2...)
  - Iteration calculation scoped to specific reviewer, not global across all reviewers
  - Maintains complete audit trail of score changes per reviewer
  
- **Comprehensive API Documentation** - Multi-reviewer workflow clearly explained
  - Endpoint docstrings detail UPSERT behavior and prerequisites
  - Example workflows show how multiple reviewers interact with same PR/file
  - Error scenarios documented with resolution steps

### Changed
- **Service Method Signature** - Renamed and refactored score update method
  - `update_review_score()` → `upsert_review_score()` to reflect create-or-update behavior
  - Enhanced logging shows which reviewer is updating/creating score
  - Improved error messages specify when reviewer hasn't submitted review yet
  
- **Database Query Strategy** - Optimized for multi-reviewer lookups
  - Queries filter by complete composite key including `reviewer` field
  - Separate query paths for UPDATE (find existing reviewer record) vs CREATE (find any base review)
  - Eager loading of relationships (`project`, `repository`, `user` rels) for enrichment
  
- **API Response Enrichment** - Consistent entity information across all score operations
  - `app_name` resolution integrated into upsert flow
  - Full nested objects returned: `project`, `repository`, `pull_request_user_info`, `reviewer_info`
  - Updated timestamp set on both create and update operations

### Improved
- **Multi-Reviewer Architecture** - Production-ready team review support
  - No breaking changes to existing single-reviewer workflows
  - Backward compatible: Existing callers continue to work unchanged
  - Forward looking: Enables future features like score averaging, consensus analysis
  
- **Error Handling & Validation** - Precise failure messages and recovery guidance
  - `ReviewNotFoundException` includes context about missing AI review vs missing reviewer record
  - `ValueError` for missing required parameters with clear field list
  - Warning logs when operations fail due to missing prerequisite data
  
- **Data Model Clarity** - Clear separation of concerns in review records
  - Base review data (AI suggestions, diff) separated from reviewer-specific data (score, comments)
  - Multiple reviewers can share same base data while maintaining independent scores
  - Composite unique constraint enforces one score per reviewer per file

### Technical Details
- **UPSERT Implementation**: Two-path logic - UPDATE existing reviewer record or CREATE new one
- **Base Data Reuse**: New reviewers copy `pull_request_commit_id`, `git_code_diff`, `ai_suggestions` from existing reviews
- **Iteration Calculation**: `SELECT MAX(review_iteration) WHERE reviewer = :reviewer` per reviewer
- **Cache Invalidation**: Uses composite key `(project_key, repository_slug, pull_request_id)` shared across all reviewers
- **Enrichment Flow**: Calls `_enrich_review_with_entities()` which resolves `app_name` from project registry

---

## [1.3.0] - 2026-03-29

### Added
- **Project Registry System** - Revolutionary virtual app_name architecture for multi-project management
  - New `project_registry` table mapping `(project_key, repository_slug)` pairs to application names
  - Virtual column pattern: `app_name` computed at query time, not stored in review table
  - Default app assignment: "Unknown" for unregistered projects
  - Auto-registration mechanism creates entries on first access
  - Support for logical grouping of multiple projects under single applications
  - Database migration: `alembic/versions/002_create_project_registry.py`
  
- **Multi-App Query Support** - Enhanced filtering capabilities
  - New query parameter `app_names` accepts comma-separated values (e.g., `?app_names=member,tv,football`)
  - Batch resolution of app_names for optimal performance
  - Single query loads reviews from multiple applications simultaneously
  - Automatic injection of `app_name` field into all review responses
  
- **Project Registry Service** - Comprehensive CRUD operations
  - New service: `ProjectRegistryService` with full lifecycle management
  - Methods:
    - `get_app_name()` - Resolve app for single project pair
    - `get_app_names_batch()` - Batch resolution for multiple projects (performance optimized)
    - `list_projects_by_app()` - Retrieve all projects in an application
    - `register_project()` - Register project-repo pair to app
    - `unregister_project()` - Remove from registry
    - `update_project_app()` - Move project to different app
    - `list_all_apps()` - List all apps with project counts
    - `auto_register_project()` - Automatic registration with default app
  
- **Admin API Endpoints** - Registry management interfaces (authentication TODO)
  - `GET /api/v1/apps` - List all registered applications with project counts
  - `GET /api/v1/apps/{app_name}/projects` - List projects in specific app
  - `GET /api/v1/projects/{project_key}/{repository_slug}/app-name` - Get app for project
  - `POST /api/v1/admin/registry/register` - Register project to app (admin only)
  - `PUT /api/v1/admin/registry/update` - Move project to different app (admin only)
  - `DELETE /api/v1/admin/registry/unregister` - Remove project from registry (admin only)
  
- **Enhanced Review Response Schema** - Complete entity information
  - New `app_name` field in `ReviewResponse` schema (virtual, resolved at runtime)
  - Positioned before nested objects for consistent response structure
  - Default value "Unknown" ensures field always present
  - Includes full entity enrichment: `project`, `repository`, `pull_request_user_info`, `reviewer_info`
  
- **Database Models & Relationships**
  - New model: `ProjectRegistry` with proper foreign keys and indexes
  - Unique constraint on `(project_key, repository_slug)` ensures one-to-one app mapping
  - Composite index on `(app_name, project_key, repository_slug)` for fast app-based queries
  - Updated `Project` model with `registry_entries` relationship
  - Bidirectional associations enable efficient navigation

### Changed
- **Review Service Enhancement** - App-aware filtering and enrichment
  - `list_reviews()` method now accepts optional `app_names` parameter
  - Intelligent query building:
    1. If `app_names` provided: Query registry for matching project-repo pairs
    2. Build OR conditions for all matching pairs
    3. Execute single optimized SQL query (no N+1 problem)
  - `list_reviews_with_entities()` injects `app_name` into each enriched review dict
  - Batch resolution prevents repeated database lookups
  - Cache strategy: Disabled for app-filtered queries to ensure fresh data
  
- **API Endpoint Updates** - Backward compatible enhancements
  - `GET /api/v1/reviews` now supports optional `app_names` query parameter
  - All review responses include complete entity information (no more null values)
  - Fixed eager loading: Added missing `repository` relationship with `selectinload`
  - Dual-path enrichment logic handles both ORM objects and cached dictionaries
  
- **Router Configuration** - Expanded API surface
  - New router: `project_registry` included in main API
  - Updated `src/api/v1/api.py` to register new endpoints
  - Proper tag categorization for OpenAPI documentation
  
- **Alembic Migration Fix** - Corrected Path usage in env.py
  - Fixed `Path.parent` property access (was incorrectly called as method)
  - Changed from `Path.parent(Path.parent(__file__))` to `str(Path(__file__).parent.parent)`
  - Ensures proper Python path resolution for migration scripts

### Improved
- **Performance Optimizations**
  - Batch app_name resolution reduces database round trips
  - Composite indexes enable efficient app-based filtering
  - Eager loading with `selectinload` prevents N+1 query problem
  - Strategic caching disabled for dynamic app assignments
  
- **Data Integrity** - Strong referential constraints
  - Foreign key to `project.project_key` with CASCADE delete
  - Unique constraint prevents duplicate app assignments
  - Automatic population during migration ensures no orphaned projects
  
- **Developer Experience** - Intuitive multi-project management
  - Logical application boundaries without physical table proliferation
  - Simple admin APIs for registry management
  - Clear separation between configuration (registry) and data (reviews)

### Technical Details
- **Virtual Column Pattern**: `app_name` not stored in `pull_request_review` table
- **Query-Time Resolution**: App name computed via JOIN or application logic
- **Default Behavior**: Unregistered projects → "Unknown" app
- **Auto-Registration**: Enabled on first access, configurable default
- **Multi-App Queries**: Comma-separated parameter supports unlimited apps
- **Backward Compatibility**: Existing APIs function without `app_names` parameter
- **Migration Strategy**: Existing data auto-populated to "Unknown" app during upgrade

---

## [1.2.0] - 2026-03-25

### Added
- **Enhanced Review Score Update Endpoint** - New composite key-based score update functionality
  - New `PUT /api/v1/reviews/score` endpoint for precise review score updates
  - Uses complete business key combination for record identification:
    - `project_key` - Project identifier
    - `repository_slug` - Repository slug  
    - `pull_request_id` - Pull request ID
    - `source_filename` - Source filename being reviewed (mandatory)
    - `reviewer` - Reviewer username
  - In-place score update without creating new iterations
  - Prevents cross-project and cross-repository data collisions
  - All parameters mandatory to ensure precise record targeting

- **Version Management Improvements**
  - Direct version reading from `pyproject.toml` using Python's built-in `tomllib`
  - No longer requires package installation (`pip install -e .`) for version detection
  - Works seamlessly in pure development mode with `uvicorn src.main:app --reload`
  - Single source of truth maintained in `pyproject.toml`
  - Automatic fallback to `1.0.0-dev` if file read fails

### Changed
- **SQLAlchemy Boolean Query Syntax** - Updated all boolean column comparisons
  - Changed from `column == True` to `column.is_(True)` across all service methods
  - Ensures proper SQL generation for boolean identity checks
  - Improves compatibility with nullable boolean columns
  - Applied to all `is_latest_review` queries in review service
  - Fixed "Review not found" errors caused by incorrect boolean comparison

- **API Route Ordering** - Reorganized review endpoints for correct route matching
  - Moved `/score` endpoint before parameterized routes like `/{pull_request_id}`
  - Prevents FastAPI from treating "score" as a path parameter value
  - Ensures deterministic route resolution

- **Review Service Method Signature** - Made `source_filename` mandatory
  - Changed from `source_filename: str | None` to `source_filename: str`
  - Enforces complete composite key lookup for all score updates
  - Aligns with database unique constraint requirements

### Technical Details
- **Composite Key Pattern**: Full business key ensures data integrity across multi-tenant deployments
- **Performance**: Single UPDATE query, no INSERT operations or iteration increments
- **Type Safety**: Proper SQLAlchemy `.is_()` usage for boolean comparisons
- **Development Workflow**: Simplified version management without package installation overhead

---

### Changed
- **Consolidated Review Endpoints** - Merged `POST /api/v1/reviews` and `POST /api/v1/reviews/upsert` into a single upsert endpoint
  - Removed separate `create_review` endpoint to simplify API design
  - Kept only `upsert_review` endpoint at `POST /api/v1/reviews` which handles both create and update operations
  - The endpoint now automatically detects if a review exists and creates or updates accordingly
  - Returns HTTP 201 Created for new reviews, HTTP 200 OK for updated reviews
  - Updated documentation in README.md and PROJECT_STRUCTURE.md

### Technical Details
- Single endpoint reduces API surface area and maintenance overhead
- Upsert logic handled by `ReviewService.upsert_review()` method
- Backward compatible behavior - existing clients can continue using the endpoint

---

## [1.0.1] - 2026-03-21

### Added
- **Logging System** - Comprehensive logging configuration with daily rotation and 30-day retention
  - New `src/conf/logging.yaml` for centralized logging configuration
  - New `src/utils/log.py` utility module with `setup_logging()` and `get_logger()` functions
  - Dual log files: `logs/app.log` (all INFO+ logs) and `logs/error.log` (ERROR logs only)
  - Detailed log format including timestamp, logger name, level, message, filename, and line number
  - Component-specific log levels (uvicorn, sqlalchemy, application)
  - Automatic log directory creation
  - Support for custom config paths and environment files
  - Documentation: `src/conf/LOGGING_GUIDE.md`

- **PyYAML Dependency** - Added `pyyaml>=6.0` to support YAML-based logging configuration

### Fixed
- **SQLAlchemy Model Circular Dependency** - Resolved critical startup error preventing application initialization
  - Fixed circular reference between `PullRequestReviewBase` and `User` models
  - Removed duplicate `Base` class definition in `src/models/user.py`
  - Unified all models to use single `Base` from `src/core/database.py`
  - Used string-free relationship definitions to enable lazy loading
  - Removed explicit `poolclass=QueuePool` from async engine configuration
  - Applied SQLAlchemy 2.0 compatibility fixes (using `text()` for raw SQL)

- **Pydantic v2 Compatibility** - Updated all schema validators to use Pydantic v2 syntax
  - Replaced deprecated `@validator` with `@field_validator` across all schemas
  - Fixed field name mismatch in `ReviewFilter` (`pull_request_status` instead of `status`)
  - Corrected parameter order in service layer method calls

- **Parameter Order Issues** - Fixed function signature violations in service methods
  - Ensured database session parameter comes before optional pagination parameters
  - Aligned API endpoint calls with corrected service method signatures

### Changed
- **Main Application** - Updated `src/main.py` to use new centralized logging system
  - Replaced basic logging config with `setup_logging()` from `src.utils.log`
  - Now uses `get_logger(__name__)` for consistent logger instances

---

## [1.0.0] - 2026-03-21

### Added
- Initial release of PRLedger
- Complete RESTful API for pull request code review result storage management
- User, project, repository, and review management endpoints
- Async database operations with SQLAlchemy 2.0
- Redis caching integration
- Prometheus metrics collection
- Grafana dashboard configuration
- Alembic database migration support
- Docker and docker-compose deployment configuration
- Comprehensive API documentation with OpenAPI/Swagger

---

## Version History Summary

| Version | Date | Key Changes |
|---------|------|-------------|
| 1.7.0 | 2026-04-22 | System settings, admin dashboard, session management, PR hyperlinks, diff enhancements, i18n updates |
| 1.6.0 | 2026-04-13 | Multi-reviewer review table split, assignment workflow, role delegation, release metadata alignment |
| 1.5.0 | 2026-04-08 | Vue.js frontend application, advanced review management, analytics dashboard |
| 1.4.0 | 2026-04-06 | Diff2HTML integration, score deletion, Material Design UI overhaul, cache enhancements |
| 1.3.2 | 2026-04-05 | Score architecture refactoring, review UI testing page, cache management, schema unification |
| 1.3.1 | 2026-03-31 | Multi-reviewer score support with UPSERT pattern, independent iteration tracking |
| 1.3.0 | 2026-03-29 | Project registry system, multi-app query support, virtual app_name architecture |
| 1.2.0 | 2026-03-25 | Enhanced score update endpoint, version management improvements, SQLAlchemy boolean query fixes |
| 1.0.1 | 2026-03-21 | Logging system, critical bug fixes, Pydantic v2 migration |
| 1.0.0 | 2026-03-21 | Initial release with core functionality |

## Upgrade Notes

### Breaking Changes in 1.0.1

#### 1. Logging System Integration
If you have custom logging configurations, you may need to merge them with the new centralized logging system:

```bash
# The logging system now requires PyYAML
pip install pyyaml>=6.0
```

#### 2. Database Configuration
The database connection pool configuration has changed. Update your `.env` file if needed:

```env
# Old configuration (if explicitly set)
DATABASE_POOL_CLASS=QueuePool  # No longer supported

# New behavior - automatic based on DATABASE_POOL_SIZE
DATABASE_POOL_SIZE=20  # Set to 0 to disable pooling
```

#### 3. Schema Validators
All Pydantic validators have been migrated to v2 syntax. If you have custom schemas:

```python
# Old (deprecated)
from pydantic import validator


@validator("field")
def validate_field(cls, v):
    return v


# New (required)
from pydantic import field_validator


@field_validator("field")
def validate_field(cls, v):
    return v
```

### Migration Guide

1. **Update dependencies**:
   ```bash
   pip install pyyaml>=6.0
   ```

2. **Run database migrations** (if applicable):
  ```bash
  alembic upgrade head
  ```

3. **Restart application** to pick up new logging configuration:
   ```bash
   uvicorn src.main:app --reload
   ```

4. **Verify logs** are being written correctly:
   ```bash
   tail -f logs/app.log
   tail -f logs/error.log
   ```

## Known Issues

- None at this time

## Contributors

- Core development and maintenance
- Bug fixes and feature enhancements

---

For more information about the logging system, see `src/conf/LOGGING_GUIDE.md`.

For API documentation, visit `/api/docs` when the application is running.

For deployment instructions, see `DEPLOYMENT_GUIDE.md` and `README.md`.
