# PRLedger

A production-ready FastAPI + Vue 3 PR Code Review Result Storage System with MySQL, Redis, and Prometheus integration. Supports **Bitbucket Server**, **Bitbucket Cloud**, and **GitHub Enterprise** as Git providers.

## Features

- **Multi-Git Provider**: Per-project provider tracking supporting Bitbucket Server, Bitbucket Cloud, and GitHub Enterprise concurrently, with hybrid provider resolution (project registry entry → payload hint → Bitbucket Server)
- **RESTful API**: Complete REST API for managing pull request reviews, users, projects, and auto-assignment rules
- **Auto-Assignment Rules**: Configurable rules to automatically assign reviewers based on project, repository, branch, PR author, and status conditions — with priority ordering, date ranges, and enable/disable toggling
- **Multi-Reviewer System**: Support for multiple reviewers per pull request, each with independent assignments, status tracking (pending → in_progress → completed), and scoring
- **Review Scores**: File-level and PR-level scoring with configurable 0-10 scale, auto-filled descriptions, and soft-delete support
- **Role-Based Access Control** (RBAC): Hierarchical roles (viewer, reviewer, review_admin, system_admin) with global role assignments and time-limited delegation
- **Multi-Project Management**: Virtual `app_name` architecture for organizing projects into logical applications via a project registry system
- **Review Associations**: Bidirectional linking between reviews for tracking related/follow-up PRs
- **Review Pinning**: Per-user private pin/flag for marking noteworthy reviews
- **Notifications**: In-app notification system with preference management and real-time SSE (Server-Sent Events) streaming
- **Personal Access Tokens**: Token-based API authentication with expiration and scoping
- **Export**: Export review data to PDF, Excel, CSV, or JSON with `page_size=0` sentinel for full dataset export
- **Release Tooling**: Standalone release comparison (verdicts per commit against a target release) and GitHub-style release notes, both driven by the same repository coordinates and the same provider resolution as the rest of the app
- **Release Dependency Graph**: Reads what one repository ref shipped from the dependency database and draws it — the modules the application pinned to an exact version, the ranges packages declare between themselves, and the cycles a closure contains — in one consolidated call per ref
- **Confluence Publishing**: Writes a published release note to Confluence as a page, with the space and parent page resolved per repository, then its project, then the instance — each repository can also be kept out of it on its own
- **Frontend**: Vue 3 + Element Plus SPA with review listing, detail views, task assignment management, release tooling, analytics dashboards, and rule management UI
- **Database Integration**: MySQL database with SQLAlchemy ORM and Alembic migrations
- **Caching Layer**: Redis integration for improved performance
- **Monitoring & Observability**: Prometheus metrics with Grafana dashboards, opt-in OpenTelemetry tracing (FastAPI, SQLAlchemy, Redis, HTTPX spans → Jaeger), and liveness/readiness health probes (`/api/health`, `/api/health/ready`)
- **Async Operations**: Full async/await support for high concurrency
- **Docker Support**: Complete Docker Compose setup for easy deployment
- **AI-Assisted Development**: OpenSpec spec-driven development workflow with Codegraph codebase graph engine and OpenCode agent orchestration

## Project Structure

```
PyPRLedger/
├── alembic/                      # Database migrations
│   ├── versions/                 # Migration scripts (029 total)
│   └── env.py                    # Alembic environment
├── docs/                         # Documentation
├── frontend/                     # Vue 3 + Element Plus SPA
│   └── src/
│       ├── api/                  # API client modules (reviews, users, projects, releases, etc.)
│       ├── components/           # Reusable Vue components
│       │   └── charts/           # ECharts wrappers (incl. ReleaseDependencyGraphChart)
│       ├── constants/            # Shared constants (GIT_PROVIDER_OPTIONS)
│       ├── layouts/              # Layout components (Default, Admin)
│       ├── locales/              # i18n translations (en, zh-CN, zh-TW)
│       ├── router/               # Vue Router configuration
│       ├── stores/               # Pinia stores
│       ├── utils/                # Utilities
│       │   ├── export/           # Export utilities (PDF, Excel, CSV, JSON)
│       │   └── releaseDependencyGraph.ts  # Graph model, cycle marking, depth filtering
│       └── views/                # Page views (reviews, scores, releases, admin, auth, dashboard)
├── monitoring/                   # Prometheus, Grafana, Alertmanager, Jaeger stack
├── logs/                         # Application logs
├── openspec/                     # OpenSpec spec-driven development artifacts
│   ├── changes/archive/          # Archived changes
│   ├── config.yaml               # OpenSpec configuration
│   └── specs/                    # Main specification files by capability
├── scripts/                      # Utility scripts
│   ├── release/                  # Release automation scripts
│   ├── bump_version.py           # Version management
│   ├── mock_dependency_api.py    # Serves mock dependency database responses over HTTP
│   └── validate_commit_msg.py    # Commit message validation
├── src/                          # Application source code
│   ├── api/v1/endpoints/         # API endpoint handlers
│   │   ├── audit.py              # Audit log export
│   │   ├── auth.py               # Authentication
│   │   ├── auto_task_assignment.py  # Auto-assignment rule CRUD (NEW v1.17.0)
│   │   ├── delegation.py         # Role delegation
│   │   ├── notifications.py      # Notification management
│   │   ├── personal_access_tokens.py  # PAT management
│   │   ├── project_registry.py   # Project registry
│   │   ├── projects.py           # Project endpoints
│   │   ├── rbac.py               # Role management
│   │   ├── release_dependency_graph.py  # Release dependency graph (dependency database)
│   │   ├── release_diff.py       # Release comparison, ref listing, commit check
│   │   ├── release_notes.py      # Version releases and their notes
│   │   ├── reviews.py            # Review CRUD, scores, trends, export
│   │   ├── search.py             # Global search
│   │   ├── sse.py                # SSE streaming
│   │   ├── task_assignment.py    # Manual task assignment
│   │   └── users.py              # User endpoints (git + auth)
│   ├── core/                     # Core functionality
│   │   ├── config.py             # Application configuration
│   │   ├── database.py           # Database configuration
│   │   ├── exceptions.py         # Custom exception hierarchy
│   │   ├── middleware.py         # Custom middleware
│   │   └── permissions.py        # Auth + permission dependencies
│   ├── models/                   # SQLAlchemy ORM models
│   │   ├── audit_log.py          # Audit trail
│   │   ├── auth_user.py          # System login users
│   │   ├── auto_assign_rule.py   # Auto-assignment rules (NEW v1.17.0)
│   │   ├── notification.py       # Notifications + preferences
│   │   ├── organization.py       # Organization groups
│   │   ├── personal_access_token.py  # API tokens
│   │   ├── project.py            # Projects
│   │   ├── project_registry.py   # Project-to-app mappings
│   │   ├── pull_request.py       # Reviews, assignments, scores, raw records, pins, associations
│   │   ├── rbac.py               # User role assignments
│   │   ├── repository.py         # Repositories
│   │   ├── role.py               # Roles with JSON permissions
│   │   ├── system_setting.py     # System settings
│   │   └── user.py               # Git users
│   ├── schemas/                  # Pydantic v2 schemas
│   │   ├── audit.py              # Audit log schemas
│   │   ├── auth.py               # Auth schemas
│   │   ├── auto_assign_rule.py   # Auto-assignment rule schemas (NEW v1.17.0)
│   │   ├── delegation.py         # Delegation schemas
│   │   ├── dependency_graph.py   # Dependency graph request/response schemas
│   │   ├── notification.py       # Notification schemas
│   │   ├── personal_access_token.py  # PAT schemas
│   │   ├── project.py            # Project schemas
│   │   ├── pull_request.py       # Review + score schemas
│   │   ├── rbac.py               # Role schemas
│   │   ├── release_diff.py       # Release comparison schemas
│   │   ├── release_note.py       # Version release schemas
│   │   ├── repository.py         # Repository schemas
│   │   ├── review.py             # Multi-reviewer response schemas
│   │   └── user.py               # User schemas
│   ├── services/                 # Business logic layer
│   │   ├── audit_service.py      # Audit service
│   │   ├── auth_service.py       # Authentication service
│   │   ├── auto_assign_service.py    # Auto-assignment engine (NEW v1.17.0)
│   │   ├── avatar_service.py     # Avatar upload
│   │   ├── bitbucket_service.py  # Bitbucket API integration (wrapped by git_providers)
│   │   ├── dependency_api_client.py  # Dependency database client (mockable)
│   │   ├── dependency_graph_service.py  # Consolidates a ref's graph + Redis cache
│   │   ├── entity_sync_service.py    # Auto-sync entities from Git providers
│   │   ├── git_provider_resolver.py  # Resolves a repository's provider from the registry
│   │   ├── git_providers/        # Multi-provider abstraction
│   │   │   ├── base.py           # Abstract BaseGitProvider
│   │   │   ├── bitbucket_cloud.py    # Bitbucket Cloud adapter
│   │   │   ├── bitbucket_server.py   # Bitbucket Server adapter
│   │   │   └── github_enterprise.py  # GitHub Enterprise provider
│   │   ├── multi_reviewer_service.py # Multi-reviewer assignment + notifications
│   │   ├── notification_service.py   # Notification dispatch
│   │   ├── pat_service.py        # Personal access token service
│   │   ├── project_registry_service.py  # Registry management
│   │   ├── project_service.py    # Project service
│   │   ├── rbac_service.py       # RBAC permission checking
│   │   ├── release_diff_service.py   # Release comparison + commit membership checks
│   │   ├── release_note_export.py    # Markdown export of release notes
│   │   ├── release_note_llm_service.py   # Optional AI summary pass over release notes
│   │   ├── release_note_scope_service.py # The release ref a tag is measured against
│   │   ├── release_note_service.py   # Version releases and their notes
│   │   ├── review_score_service.py    # Score management
│   │   ├── review_service.py     # Core review CRUD + listing
│   │   ├── review_validation_service.py  # Raw review validation
│   │   └── user_service.py       # User service
│   ├── utils/                    # Utilities
│   │   ├── ai_review_utils.py    # AI review ID generation
│   │   ├── log.py                # Structured logging
│   │   ├── metrics.py            # Prometheus metrics collector
│   │   ├── password.py           # Password hashing
│   │   ├── redis.py              # Redis cache client
│   │   ├── score_utils.py        # Score normalization
│   │   └── timezone.py           # Timezone utilities
│   └── main.py                   # FastAPI app factory with lifespan
├── tests/                        # Test suite
│   ├── conftest.py               # Pytest fixtures
│   ├── test_auto_assign_service.py   # Auto-assignment tests (NEW)
│   ├── test_delegation.py        # Delegation tests
│   ├── test_dependency_api_client.py     # Dependency database client tests
│   ├── test_dependency_graph_service.py  # Dependency graph consolidation tests
│   ├── test_git_provider_resolver.py     # Provider resolution tests
│   ├── test_notification_service.py  # Notification tests
│   ├── test_release_dependency_graph_endpoint.py  # Dependency graph endpoint tests
│   ├── test_release_note_scope.py    # Release scope tests
│   ├── test_review_visibility.py     # Review visibility tests
│   └── test_sse.py               # SSE tests
├── .env.example
├── .openspec.yaml                # OpenSpec CLI configuration
├── AGENTS.md                     # Agent guidelines for AI development
├── docker-compose.yml
├── Dockerfile
├── opencode.json                 # OpenCode agent configuration
├── prometheus.yml
├── pyproject.toml
├── pytest.ini
└── ruff.toml
```

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.12+ (for local development)

### Using Docker Compose (Recommended)

1. Clone the repository:
```bash
git clone <repository-url>
cd PRLedger
```

2. Copy environment variables:
```bash
cp .env.example .env
```

3. Update environment variables in `.env` file

4. Start all services:
```bash
docker-compose up -d
```

5. Access the application:
- API: http://localhost:8000
- API Documentation: http://localhost:8000/api/docs
- Grafana: http://localhost:3030 (admin/admin; host port 3030 so the frontend dev server keeps 3000)
- Prometheus: http://localhost:9090
- Jaeger (when tracing is enabled): http://localhost:16686


## 💻 Local Development Setup

### 1. Clone Repository

```bash
git clone <repository-url>
cd PRLedger
```

### 2. Install uv

```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 3. Create Virtual Environment

```bash
uv venv
```

### 4. Activate Virtual Environment

```bash
source .venv/bin/activate  # On macOS/Linux
# Or on Windows:
# .venv\Scripts\activate
```

### 5. Install Dependencies

```bash
uv sync --all-extras
```

### 6. Configure Environment

```bash
cp .env.example .env
# Edit .env file with your configuration
```

### 7. Setup Database

If using MySQL locally:

```bash
mysql -u root -p
CREATE DATABASE code_review CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
EXIT;
```

### 8. Run Migrations

```bash
alembic upgrade head
```

### 9. Start Application

```bash
# Development mode with auto-reload
uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

# Production mode
uv run uvicorn src.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### 10. Access Application

- **Frontend**: http://localhost:3000
- **API**: http://localhost:8000
- **Documentation**: http://localhost:8000/api/docs
- **Metrics**: http://localhost:8000/api/metrics

### 11. Initialize the Administrator

A fresh database has no `system_admin` account, so choose one of two supported bootstraps:

- **First-user bootstrap (default)**: open `/register` and create the first account; the first registered user is assigned `system_admin` automatically. Register immediately after starting on a fresh database, then manage further users from the admin panel.
- **Environment bootstrap**: before starting the backend, set `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_PASSWORD`, and optionally `INITIAL_ADMIN_EMAIL` in `.env`. The password must contain at least 8 characters with an uppercase letter, a lowercase letter, a number, and a special symbol. When no `system_admin` exists, startup creates the account and forces a password change on first login. Once a `system_admin` exists, these values are ignored.

## API Endpoints

### Reviews (`/api/v1/reviews`)

- `POST /api/v1/reviews` - Create or update a review (upsert, with auto-assignment if no reviewer specified)
- `GET /api/v1/reviews` - List reviews with filters (`page_size=0` returns all matching records)
- `GET /api/v1/reviews/{project_key}/{repository_slug}/{pull_request_id}` - Get reviews by composite key
- `PUT /api/v1/reviews/{project_key}/{repository_slug}/{pull_request_id}` - Update review
- `PATCH /api/v1/reviews/{project_key}/{repository_slug}/{pull_request_id}/status` - Update status
- `DELETE /api/v1/reviews/{project_key}/{repository_slug}/{pull_request_id}` - Soft delete review
- `POST /api/v1/reviews/{id}/pin` / `DELETE /api/v1/reviews/{id}/pin` - Pin/unpin a review
- `POST /api/v1/reviews/{id}/associate/{target_id}` / `DELETE /...` - Link/unlink reviews

Writes (`POST`, `PUT`, `PATCH`) need either a user token — `Authorization: Bearer <jwt>` or a
Personal Access Token `Bearer pat_...` — or a body signed with `WEBHOOK_SHARED_SECRET`:

```
X-Webhook-Timestamp: <unix seconds>            (accepted within ±300s)
X-Webhook-Signature: sha256=<hex HMAC-SHA256(secret, "<timestamp>." + raw body)>
```

`scripts/webhook_curl.sh POST /api/v1/reviews '<json>'` signs and sends one. A request carrying
neither is refused with 401, so a deployment that never sets the secret fails closed.
- `GET /api/v1/reviews/statistics` - Get review statistics
- `GET /api/v1/reviews/project/{project_key}` - Get reviews by project
- `GET /api/v1/reviews/reviewer/{username}` - Get reviews by reviewer
- `GET /api/v1/reviews/trends/reviewer-activity` - Reviewer activity trends
- `GET /api/v1/reviews/trends/score-trends` - Score trends
- `PUT /api/v1/reviews/score` - Upsert a review score
- `DELETE /api/v1/reviews/score/{reviewer}` - Delete a score

### Auto-Assignment Rules (`/api/v1/auto-task-assignment/rules`) — review_admin only

- `POST /api/v1/auto-task-assignment/rules` — Create a rule
- `GET /api/v1/auto-task-assignment/rules` — List rules by priority
- `GET /api/v1/auto-task-assignment/rules/{id}` — Get a rule
- `PUT /api/v1/auto-task-assignment/rules/{id}` — Update a rule
- `DELETE /api/v1/auto-task-assignment/rules/{id}` — Delete a rule
- `PATCH /api/v1/auto-task-assignment/rules/{id}/toggle` — Enable/disable a rule

### Task Assignment (`/api/v1/task-assignment`) — review_admin only

- `GET /api/v1/task-assignment/` — List reviews with assignments
- `GET /api/v1/task-assignment/{id}` — Get review with assignments
- `POST /api/v1/task-assignment/{id}/assign` — Assign a reviewer
- `DELETE /api/v1/task-assignment/{id}/assign/{reviewer}` — Remove reviewer
- `PATCH /api/v1/task-assignment/assignments/{id}/status` — Update assignment status

### RBAC & Delegation (`/api/v1/`)

- `GET/POST /api/v1/roles` — List/create roles
- `GET/PUT/DELETE /api/v1/roles/{id}` — Get/update/delete role
- `POST /api/v1/users/{id}/roles` — Assign role to user
- `DELETE /api/v1/users/{id}/roles/{role_id}` — Revoke role
- `GET /api/v1/users/{id}/roles` — Get user's role assignments
- `POST /api/v1/rbac/delegations` — Delegate a role
- `PATCH /api/v1/rbac/delegations/{id}/revoke` — Revoke a delegation

### Users (`/api/v1/users/git`)

- `POST /api/v1/users/git/` — Create a git user
- `GET /api/v1/users/git/` — List git users
- `GET /api/v1/users/git/{id}` — Get git user by ID
- `PUT /api/v1/users/git/{id}` — Update git user
- `DELETE /api/v1/users/git/{id}` — Delete git user (preserves reviews via FK SET NULL)
- `GET /api/v1/users/git/reviewers` — List active reviewers
- `PATCH /api/v1/users/git/{id}/toggle-reviewer` — Toggle reviewer status

### Auth Users (`/api/v1/users/auth`)

- `GET /api/v1/users/auth/` — List auth users
- `POST /api/v1/users/auth/register` — Register new auth user
- `POST /api/v1/users/auth/login` — Login
- `POST /api/v1/users/auth/refresh` — Refresh token
- `DELETE /api/v1/users/auth/{id}` — Delete auth user (cascades roles, audit, PATs)
- `PATCH /api/v1/users/auth/{id}/activate` / `/deactivate` — Activate/deactivate
- `POST /api/v1/users/auth/{username}/avatar` / `DELETE` — Avatar management

### Projects (`/api/v1/projects`)

- `POST /api/v1/projects` — Create a project
- `GET /api/v1/projects` — List projects
- `GET /api/v1/projects/all` — Get all projects (unpaginated, for dropdowns)
- `GET /api/v1/projects/key/{project_key}` — Get project by key
- `GET /api/v1/projects/key/{project_key}/repositories` — List repos for a project
- `PUT /api/v1/projects/{id}` — Update project
- `DELETE /api/v1/projects/{id}` — Delete project
- `GET /api/v1/projects/statistics` — Project statistics

### Project Registry (`/api/v1/`)

- `GET /api/v1/apps` — List all registered applications
- `GET /api/v1/apps/{app_name}/projects` — List projects in an app
- `POST /api/v1/admin/registry/register` — Register project-repo to an app
- `PUT /api/v1/admin/registry/update` — Move project-repo to different app
- `DELETE /api/v1/admin/registry/unregister` — Remove from registry

### Notifications (`/api/v1/notifications`)

- `GET /api/v1/notifications/` — List notifications for current user
- `PATCH /api/v1/notifications/{id}/read` — Mark as read
- `POST /api/v1/notifications/read-all` — Mark all as read
- `GET /api/v1/notifications/preferences` — Get notification preferences
- `PUT /api/v1/notifications/preferences` — Update preferences

### Personal Access Tokens (`/api/v1/pat`)

- `POST /api/v1/pat/create` — Create a new PAT
- `GET /api/v1/pat/` — List user's PATs
- `DELETE /api/v1/pat/{id}` — Revoke a PAT

### Search & SSE

- `GET /api/v1/search?q={query}` — Global search across reviews, scores, and users
- `POST /api/v1/sse/ticket` — One-shot ticket (60s, single use) that authenticates the stream
- `GET /api/v1/sse/stream?ticket={ticket}` — SSE stream for real-time review notifications

### Audit

- `GET /api/v1/audit/logs` — Query audit logs (paginated, filterable)
- `GET /api/v1/audit/export` — Export audit logs to CSV

### Releases (`/api/v1/release`) — standalone release tooling

- `POST /api/v1/release/diff/compare` — Compare two release versions
- `POST /api/v1/release/diff/refs` — List tags and branches of a repository
- `POST /api/v1/release/diff/check` — Check commits against a target release
- `POST /api/v1/release/dependency-graph/read` — Read the dependency graph of one ref (consolidated from the dependency database, cached per ref)
- `GET /api/v1/release/notes` — List the releases of a repository
- `POST /api/v1/release/notes` — Draft or publish a version release
- `GET /api/v1/release/notes/{note_id}` — Get one version release
- `PUT /api/v1/release/notes/{note_id}` — Update a version release
- `DELETE /api/v1/release/notes/{note_id}` — Delete a version release
- `POST /api/v1/release/notes/preview` — Draft release notes for a version
- `POST /api/v1/release/notes/export` — Export the notes of one or more releases as markdown
- `POST /api/v1/release/notes/import` — Import the releases of a repository from the git provider
- `POST /api/v1/release/notes/{note_id}/push` — Publish a release on the git provider

## Frontend

A Vue 3 + Element Plus SPA is available in `frontend/`.

### Running the Frontend

```bash
cd frontend
npm install
npm run dev
```

The dev server listens on `http://localhost:3001` by default (`VITE_DEV_PORT`) and proxies `VITE_API_BASE_URL` to `http://127.0.0.1:9097` (`VITE_API_PROXY_TARGET`) — both overridable in `frontend/.env`.

### Frontend Pages

| Route | Page | Access |
|---|---|---|
| `/` | Dashboard with trend charts and recent reviews | Authenticated users |
| `/reviews` | Review list with filtering, export, pinning | Authenticated users |
| `/reviews/:id` | Review detail with code diff, AI review, scores | Authenticated users |
| `/task-assignment` | Task assignment management | review_admin |
| `/task-assignment/rules` | Auto-assignment rule management | review_admin |
| `/task-assignment/analytics` | Assignment analytics dashboard | review_admin |
| `/scores` | Score list with filters | Authenticated users |
| `/scores/analytics` | Score analytics dashboard | Authenticated users |
| `/releases` | Release comparison — check a release against a ref, per-commit verdicts | Authenticated users |
| `/releases/notes` | Release notes (GitHub Releases style): draft, export/import, publish | Authenticated users |
| `/releases/dependency-graph` | Release dependency graph of one repository ref | Authenticated users |
| `/notifications` | Notification list and preferences | Authenticated users |
| `/profile` | User profile | Authenticated users |
| `/myadmin/*` | System administration panel | system_admin |

## Configuration

### Environment Variables

See `.env.example` for all available environment variables.

Key configuration options:
- `DATABASE_*`: MySQL database configuration
- `REDIS_*`: Redis cache configuration
- `TIMEZONE`: Application timezone (default: Asia/Shanghai)
- `USE_UTC_IN_DB`: Store datetime in UTC in database (default: True, recommended)
- `BITBUCKET_SERVER_*`: Bitbucket Server/Data Center URL, credentials, and PAT
- `BITBUCKET_CLOUD_*`: Bitbucket Cloud API URL, credentials, and workspace suggestions
- `GITHUB_ENTERPRISE_URL`: GitHub Enterprise base URL (e.g., `https://github.example.com`)
- `GITHUB_ENTERPRISE_TOKEN`: GitHub Enterprise personal access token
- `DEPENDENCY_API_*`: Dependency database (base URL, token, release path). `DEPENDENCY_API_MOCK` (default `True`) answers from canned data, so the Release Dependency Graph works before the database is reachable
- `PROMETHEUS_ENABLED`: Enable/disable Prometheus metrics
- `RATE_LIMIT_*`: Rate limiting configuration
- `CACHE_TTL_*`: Cache TTL settings (includes `CACHE_TTL_DEPENDENCY_GRAPH`)

#### Upgrading from 1.24.x or earlier

`BITBUCKET_USER`, `BITBUCKET_PASSWORD`, and `BITBUCKET_TOKEN` are now `BITBUCKET_SERVER_USER`, `BITBUCKET_SERVER_PASSWORD`, and `BITBUCKET_SERVER_TOKEN`. The old names are no longer read, so update `.env` **before** deploying — otherwise Bitbucket Server requests fail with 401. `BITBUCKET_CLOUD` and `BITBUCKET_DEFAULT_WORKSPACE` were removed: the provider is decided per repository.

### Git Provider Resolution

Which provider a repository is read with is decided per repository, never globally:

1. The `project_registry` entry for `(project_key, repository_slug)` — authoritative
2. The `git_provider` field of the request payload — for repositories not yet registered
3. Fallback: `bitbucket_server`

Bitbucket Cloud additionally needs the workspace holding the repository; when a request omits `workspace_slug`, the repository's project key is used.

### Timezone Configuration

The application supports configurable timezones:
- **Database Storage**: By default, all datetime values are stored in UTC (`USE_UTC_IN_DB=True`)
- **Application Display**: Datetime values are converted to the configured timezone (`TIMEZONE=Asia/Shanghai`)
- **MySQL Configuration**: When using Docker, MySQL is configured with `--default-time-zone='+08:00'`

This ensures consistent datetime handling across different deployment environments while allowing users to view times in their local timezone.

## Database

The system uses MySQL with the following tables:

| Table | Purpose |
|---|---|
| `user` | Git users (Bitbucket Server / GitHub Enterprise) |
| `auth_user` | System login users with password auth |
| `project` | Code review projects |
| `repository` | Code repositories per project |
| `pull_request_review_base` | Pull request review records |
| `pull_request_review_assignment` | Reviewer assignments with status tracking |
| `pull_request_score` | Review scores (file-level and PR-level) |
| `pull_request_review_raw` | Raw incoming review payloads (validation audit) |
| `pull_request_review_association` | Bidirectional review linking |
| `user_pinned_reviews` | Per-user review pinning |
| `pull_request_review_auto_assignment_rule` | Auto-assignment rule definitions |
| `project_registry` | Project-to-application mappings with Git provider tracking |
| `role` | RBAC roles with JSON permissions |
| `user_role_assignment` | User-to-role assignments (global scope only) |
| `notification` | In-app notifications |
| `notification_preference` | Per-user notification channel preferences |
| `personal_access_token` | API authentication tokens |
| `audit_log` | Audit trail for operations |
| `system_settings` | Key-value system configuration |
| `organization_group` | Organization hierarchy (groups/teams) |

The Release Dependency Graph is **not** stored locally: it is consolidated per request from the external dependency database, with the answer cached in Redis. `project_registry` is what maps a repository to the application that database knows.

### Running Migrations

```bash
alembic upgrade head
```

### Creating a New Migration

```bash
alembic revision --autogenerate -m "description"
```

## Monitoring

The monitoring stack (Prometheus + Grafana + Alertmanager + Jaeger) deploys from
`monitoring/docker-compose.yml`:

```bash
cd monitoring && docker compose up -d
```

### Prometheus Metrics

The system exposes the following metrics:
- HTTP request metrics
- Review metrics
- User metrics
- Project metrics
- Cache metrics
- Database metrics
- System metrics

Access metrics at: `http://localhost:8000/api/metrics` (path set by `PROMETHEUS_METRICS_PATH`)

### Health Checks

Two probes with distinct jobs:

| Endpoint | Job | Behaviour |
|---|---|---|
| `GET /api/health` | Liveness | The process answers; dependencies are not consulted |
| `GET /api/health/ready` | Readiness | Probes MySQL (`SELECT 1`) and Redis (`PING`), 3s timeout each; answers 503 naming the failing component when either is down |

Point the load balancer or orchestrator at `/api/health/ready`, not at liveness.

### Distributed Tracing (OpenTelemetry)

Opt-in. With `OTEL_ENABLED=true` (and the `monitoring` extra installed), every
request becomes a server span with SQLAlchemy queries, Redis calls, and Git
provider HTTPX calls as children, so a slow release diff reads hop by hop.
Health and metrics probes are excluded, and every log line carries its trace
and span ids for jumping from a slow request in the logs to its span view.

```bash
uv sync --extra monitoring
cd monitoring && docker compose up -d jaeger
```

```dotenv
OTEL_ENABLED=True
OTEL_SERVICE_NAME=prledger-backend
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318/v1/traces
```

View spans at `http://localhost:16686`. With the stack in the podman VM,
use `http://192.168.64.2:16686` and point the export endpoint at
`http://192.168.64.2:4318/v1/traces`.

### Grafana Dashboards

Grafana is pre-configured with:
- Prometheus data source
- Code review dashboard

Access Grafana at: `http://localhost:3030` (admin/admin); Alertmanager listens
on `http://localhost:9093`.

## AI-Assisted Development

This project uses **OpenSpec** + **Codegraph** + **OpenCode** for AI-assisted development:

- **OpenSpec**: Spec-driven development with structured change artifacts (proposal → design → specs → tasks)
- **Codegraph**: Semantic codebase graph engine for AI context awareness
- **OpenCode**: Agent orchestration platform with specialized agents (coordinator, sde, qa, devops, etc.)

Workflow commands (via OpenCode):
- `/opsx-explore` — Investigate problems and explore ideas
- `/opsx-propose` — Create a change proposal with all artifacts
- `/opsx-apply` — Implement tasks from a change
- `/opsx-sync` — Sync delta specs to main specs
- `/opsx-archive` — Archive a completed change

See `AGENTS.md` for detailed agent guidelines.

## Testing

```bash
# Run all tests
pytest -v

# Run with coverage
pytest --cov=src

# Run specific test file
pytest tests/test_auto_assign_service.py -v
```

## Deployment

### Production Deployment

1. Update environment variables for production
2. Build and deploy using Docker Compose:
```bash
docker-compose -f docker-compose.yml up -d
```

3. Configure nginx reverse proxy (optional)
4. Set up SSL certificates
5. Configure backup strategy

## Performance Optimization

- Connection pooling for database and Redis
- Multi-layer caching strategy
- Async operations throughout
- Database query optimization
- Request rate limiting

## Security

- Input validation with Pydantic
- SQL injection prevention with SQLAlchemy ORM
- XSS protection with security headers
- Rate limiting to prevent abuse
- CORS configuration
- Password hashing (when implemented)

## Troubleshooting

### Database Connection Issues

Check MySQL is running:
```bash
docker-compose ps mysql
docker-compose logs mysql
```

### Redis Connection Issues

Check Redis is running:
```bash
docker-compose ps redis
docker-compose logs redis
```

### Application Not Starting

Check application logs:
```bash
docker-compose logs api
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests
5. Submit a pull request

## License

MIT License

## Support

For issues and questions, please open an issue on GitHub.

## Documentation

Additional documentation is available in the [`docs/`](docs/) directory:

- **[Deployment Guide](docs/DEPLOYMENT_GUIDE.md)** - Production deployment instructions
- **[Project Structure](docs/PROJECT_STRUCTURE.md)** - Detailed codebase overview
- **[System Design](docs/FastAPI_code_review_system_design.md)** - Architecture documentation
- **[Dependency API Contract](docs/DEPENDENCY_API_CONTRACT.md)** - Interface for the third-party dependency database
- **[Confluence Publishing](docs/CONFLUENCE_RELEASE_SYNC.md)** - Enabling Confluence publishing and where each repository's releases go
- **[Versioning Guide](docs/VERSIONING.md)** - Version management instructions
