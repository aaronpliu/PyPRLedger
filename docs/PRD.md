# PRLedger — Product Requirements Document (PRD)

| Field | Value |
|---|---|
| **Product Name** | PRLedger (Pull Request Ledger) |
| **Document Version** | 1.1 |
| **Status** | Updated |
| **Classification** | Internal — All Teams |
| **Last Updated** | 2026-08-14 |

---

## Table of Contents

1. [Product Overview](#1-product-overview)
2. [Product Goals & Scope](#2-product-goals--scope)
3. [User Roles & Personas](#3-user-roles--personas)
4. [System Architecture](#4-system-architecture)
5. [Feature Specifications](#5-feature-specifications)
6. [Data Model](#6-data-model)
7. [API Specification](#7-api-specification)
8. [Frontend Specification](#8-frontend-specification)
9. [Non-Functional Requirements](#9-non-functional-requirements)
10. [Deployment & Infrastructure](#10-deployment--infrastructure)
11. [Glossary](#11-glossary)

---

## 1. Product Overview

### 1.1 Purpose

PRLedger is a **PR Code Review Result Storage and Management System**. It provides a centralized platform for storing, tracking, scoring, and analyzing pull request (PR) code reviews from multi-Git providers (Bitbucket Server, GitHub Enterprise). The system enables teams to manage reviewer assignments, evaluate review quality through scoring, and gain analytics insights into code review processes.

### 1.2 Problem Statement

Organizations using multiple Git providers lack a unified view of code review activities. Review data is siloed within each provider, making it difficult to:
- Track review workload distribution across teams
- Measure review quality and consistency
- Enforce review policies and assignment rules
- Generate cross-project analytics

### 1.3 Target Users

| Persona | Description |
|---|---|
| **Developer** | Submits PRs, views review results, scores reviews |
| **Reviewer** | Performs code reviews, receives assignments, submits scores |
| **Review Admin** | Manages review assignments, creates auto-assignment rules, monitors review quality |
| **System Admin** | Manages users, roles, system configuration, project registry |
| **Viewer** | Read-only access to review data and analytics |

### 1.4 Key Value Propositions

- **Multi-Git Provider Support**: Per-project provider tracking (Bitbucket Server + GitHub Enterprise concurrently)
- **Centralized Review Storage**: Single source of truth for all review data across providers
- **Multi-Reviewer Assignment**: Multiple reviewers per PR with independent status tracking
- **Configurable Auto-Assignment**: Rule-based automatic reviewer assignment with priority ordering
- **Review Scoring**: File-level and PR-level scoring with configurable 0–10 scale
- **Real-Time Notifications**: SSE-based real-time event streaming
- **Role-Based Access Control**: Hierarchical roles with resource-scoped permissions and delegation

---

## 2. Product Goals & Scope

### 2.1 In Scope

| Area | Description |
|---|---|
| Review Management | CRUD operations for PR reviews, status transitions, soft delete |
| Multi-Reviewer System | Multiple reviewers per PR, independent assignment tracking |
| Auto-Assignment Engine | Rule-based automatic reviewer assignment with conditions |
| Review Scoring | File-level and PR-level scoring, analytics |
| User Management | Git users (from providers) + Auth users (system login) + auto-binding by username |
| Project Management | Projects, repositories, project registry (virtual app grouping) |
| RBAC | Role-based access control with delegation support |
| Notifications | In-app notifications with preference management |
| Real-Time Events | SSE streaming for live review updates |
| Export | PDF, Excel, CSV, JSON export of review data |
| Search | Global search across reviews, users, projects |
| Audit Trail | Operation audit logging with CSV export |
| Monitoring | Prometheus metrics + Grafana dashboards |
| LLM Proxy | Backend proxy for AI-powered review analysis (PageAgent) |
| Frontend SPA | Vue 3 + Element Plus web application |

### 2.2 Out of Scope

- Direct Git operations (clone, push, merge) — the system stores review results, not Git data
- CI/CD pipeline integration
- Chat/messaging between reviewers
- IDE plugin integration (future consideration)

---

## 3. User Roles & Personas

### 3.1 Role Hierarchy

```
system_admin
  └── review_admin
       └── reviewer
            └── viewer
```

### 3.2 Permission Matrix

| Permission | viewer | reviewer | review_admin | system_admin |
|---|:---:|:---:|:---:|:---:|
| View reviews | ✅ | ✅ | ✅ | ✅ |
| Create/edit reviews | ❌ | ✅ | ✅ | ✅ |
| Score reviews | ❌ | ✅ | ✅ | ✅ |
| Manage task assignments | ❌ | ❌ | ✅ | ✅ |
| Create auto-assignment rules | ❌ | ❌ | ✅ | ✅ |
| Manage users (Git) | ❌ | ❌ | ❌ | ✅ |
| Manage auth users | ❌ | ❌ | ❌ | ✅ |
| Bind/unbind Git↔Auth users | ❌ | ❌ | ❌ | ✅ |
| Manage roles & permissions | ❌ | ❌ | ❌ | ✅ |
| Manage project registry | ❌ | ❌ | ❌ | ✅ |
| Manage system settings | ❌ | ❌ | ❌ | ✅ |
| Delegate roles | ❌ | ❌ | ✅ | ✅ |
| View audit logs | ❌ | ❌ | ❌ | ✅ |
| Export data | ✅ | ✅ | ✅ | ✅ |
| Manage notifications | ✅ | ✅ | ✅ | ✅ |
| Manage personal access tokens | ✅ | ✅ | ✅ | ✅ |

### 3.3 Resource Scope

Role assignments are global only. The `project` and `repository` scope values are
deprecated: they were never enforced on the read path, and new assignments no
longer accept them. Project visibility is a separate concern and is not derived
from role scope.

### 3.4 Delegation

Role holders (review_admin, system_admin) can delegate their permissions to other users for a limited time period:
- Delegations have `starts_at` / `expires_at` temporal validity
- Delegations can be scoped to specific resources
- Delegations can be revoked before expiration
- Delegation status lifecycle: `pending` → `active` → `expired` / `revoked`
- Delegations can be listed (all or per-user) and cleaned up when expired

---

## 4. System Architecture

### 4.1 High-Level Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                        Clients                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │  Vue 3 SPA   │  │  API Clients │  │  Git Providers   │   │
│  │  (Browser)   │  │  (PAT/JWT)   │  │  (Webhooks/API)  │   │
│  └──────┬───────┘  └──────┬───────┘  └────────┬─────────┘   │
└─────────┼──────────────────┼───────────────────┼─────────────┘
          │                  │                   │
┌─────────┼──────────────────┼───────────────────┼─────────────┐
│         ▼                  ▼                   ▼              │
│  ┌──────────────────────────────────────────────────────┐    │
│  │              FastAPI Application (Async)               │    │
│  │  ┌─────────┐ ┌──────────┐ ┌──────────┐ ┌─────────┐  │    │
│  │  │Endpoints│ │Middleware│ │ Services │ │  Utils  │  │    │
│  │  │  (API)  │ │(CORS,Rate│ │(Business │ │(Cache,  │  │    │
│  │  │         │ │Limit,Auth)│ │  Logic)  │ │Metrics) │  │    │
│  │  └────┬────┘ └──────────┘ └────┬─────┘ └─────────┘  │    │
│  └───────┼────────────────────────┼─────────────────────┘    │
│          │                        │                           │
│  ┌───────▼───────┐  ┌────────────▼────────┐                  │
│  │    MySQL      │  │       Redis          │                  │
│  │  (Primary DB) │  │  (Cache + PubSub)   │                  │
│  │  SQLAlchemy   │  │  SSE Broker         │                  │
│  │  2.0 Async    │  │  Rate Limiting      │                  │
│  └───────────────┘  └─────────────────────┘                  │
│                                                               │
│  ┌──────────────────────────────────────────────────────┐     │
│  │           Monitoring Stack (Standalone)               │     │
│  │  Prometheus → Grafana → AlertManager                 │     │
│  └──────────────────────────────────────────────────────┘     │
└───────────────────────────────────────────────────────────────┘
```

### 4.2 Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Backend Framework** | Python 3.12+, FastAPI | Async REST API |
| **ORM** | SQLAlchemy 2.0 (async) | Database access |
| **Database** | MySQL | Primary data store |
| **Migrations** | Alembic | Schema versioning (29 migrations) |
| **Cache** | Redis | Caching + pub/sub for SSE |
| **Validation** | Pydantic v2 | Request/response schemas |
| **Auth** | JWT (HS256) | Token-based authentication |
| **Real-Time** | SSE (Server-Sent Events) | Live event streaming |
| **Frontend** | Vue 3.4+ (Composition API) | SPA |
| **UI Framework** | Element Plus 2.x | UI components |
| **Build Tool** | Vite 5.x | Frontend bundling |
| **State** | Pinia 2.x | Frontend state management |
| **i18n** | vue-i18n | English, Simplified Chinese, Traditional Chinese |
| **Monitoring** | Prometheus + Grafana | Metrics and dashboards |
| **Containerization** | Docker + Docker Compose | Deployment |
| **Git Providers** | Bitbucket Server, GitHub Enterprise | Multi-provider abstraction |

### 4.3 Backend Layer Architecture

```
Request → Middleware → Endpoint → Service → Model/DB
              │            │          │
              │            │          └── Redis Cache
              │            │
              │            └── Pydantic Schemas (validation)
              │
              └── Rate Limit, Auth, CORS, Timing, DB Connection
```

**Key Layers:**

| Layer | Files | Responsibility |
|---|---|---|
| **API Endpoints** | `src/api/v1/endpoints/*.py` | HTTP request handling, dependency injection |
| **Core** | `src/core/*.py` | Config, database, exceptions, middleware, permissions |
| **Models** | `src/models/*.py` | SQLAlchemy ORM entities |
| **Schemas** | `src/schemas/*.py` | Pydantic request/response models |
| **Services** | `src/services/*.py` | Business logic, caching, metrics |
| **Utils** | `src/utils/*.py` | Redis, metrics, logging, password, JWT, i18n, timezone |

### 4.4 Git Provider Abstraction

```python
BaseGitProvider (Abstract)
├── BitbucketServerProvider   # Bitbucket Server / Data Center
└── GitHubEnterpriseProvider  # GitHub Enterprise
```

- Provider resolution: `get_git_provider(project)` returns the correct adapter
- Hybrid resolution: registry → payload hint → project config → default
- Each provider implements: fetch PRs, fetch diffs, sync entities
- Bitbucket Server/Data Center authentication: Bearer token (PAT) preferred over Basic auth (username + password/app password). When `BITBUCKET_SERVER_TOKEN` is set, requests use `Authorization: Bearer <token>`; otherwise fall back to Basic auth.

### 4.5 SSE Architecture

```
Redis PubSub → SSEBroker (singleton) → asyncio.Queue per client → SSE stream
                    │
                    ├── Single subscription shared across ALL clients
                    ├── In-memory fan-out per client relevance
                    ├── Auto-reconnection with exponential backoff
                    └── Auto-start/stop lifecycle (0 clients = freed Redis connection)
```

---

## 5. Feature Specifications

### 5.1 Review Management

**Description**: Core feature for storing and managing pull request code review data.

**Functional Requirements:**

| ID | Requirement | Priority |
|---|---|---|
| FR-5.1.1 | System SHALL support upsert (create-or-update) of reviews via POST | P0 |
| FR-5.1.2 | Each review is uniquely identified by `(pull_request_id, project_key, repository_slug, source_filename)` | P0 |
| FR-5.1.3 | Reviews store: PR ID, commit ID, branches, code diff, AI suggestions, status, metadata | P0 |
| FR-5.1.4 | Review status lifecycle: `draft` → `open` → `merged` / `closed`; `closed` → `open` | P0 |
| FR-5.1.5 | System SHALL support soft delete (mark as deleted, not physical removal) | P1 |
| FR-5.1.6 | System SHALL store raw incoming payloads for validation audit trail | P1 |
| FR-5.1.7 | System SHALL support review pinning (per-user private bookmarks) | P2 |
| FR-5.1.8 | System SHALL support bidirectional review associations (linking related PRs) | P2 |
| FR-5.1.9 | System SHALL support `page_size=0` sentinel for full dataset retrieval (export) | P1 |
| FR-5.1.10 | Code diff field supports MEDIUMTEXT (up to 16MB) for large diffs | P1 |
| FR-5.1.11 | AI review ID tracking for associating AI-generated suggestions | P2 |
| FR-5.1.12 | Trend endpoints: reviewer activity, score trends, good suggestions, project/repo activity | P2 |
| FR-5.1.13 | Review by status filter endpoint (`/status/{review_status}`) | P1 |
| FR-5.1.14 | Public ID (obfuscated) variants for get, pin, associate operations | P2 |
| FR-5.1.15 | Review detail SHALL display PR title and description from review metadata (styled N/A when missing) | P1 |

**Business Rules:**
- Reviews are never physically deleted (soft delete only)
- Deleting a Git user sets `pull_request_user` to NULL (preserves review history)
- Upsert matches on composite key `(pull_request_id, project_key, repository_slug, source_filename)`
- Raw incoming payloads stored in `pull_request_review_raw` table for validation audit
- Review validation: admin can view raw records, see validation summary, and retry failed records

### 5.2 Multi-Reviewer System

**Description**: Support multiple reviewers per pull request with independent tracking.

**Functional Requirements:**

| ID | Requirement | Priority |
|---|---|---|
| FR-5.2.1 | Each review can have multiple reviewer assignments | P0 |
| FR-5.2.2 | Each assignment tracks: reviewer, assigned_by, assignment_status, assignment_source, comments | P0 |
| FR-5.2.3 | Assignment status lifecycle: `assigned` → `in_progress` → `completed`; a task with no assignment is `open`, and `assignment_source` records `auto` or `manual` | P0 |
| FR-5.2.4 | Unique constraint: one assignment per (review, reviewer) pair | P0 |
| FR-5.2.5 | Manual assignment by review_admin via task assignment endpoints | P0 |
| FR-5.2.6 | Automatic assignment via auto-assignment engine when no reviewer specified | P1 |
| FR-5.2.7 | Deleting a reviewer (Git user) sets assignment's reviewer to NULL | P1 |
| FR-5.2.8 | `my-tasks` endpoint: users can view their own assigned reviews | P1 |
| FR-5.2.9 | Task assignment list supports `search_query` filter across PR ID, project key, repository slug, and reviewer username | P1 |
| FR-5.2.10 | The review list, review detail and live SSE events are scoped by repository grant alone: a reader sees every review in the repositories they are granted, whether or not they author or review that PR. `my-tasks` remains the personal view | P1 |

### 5.3 Auto-Assignment Engine

**Description**: Rule-based automatic reviewer assignment for incoming reviews.

**Functional Requirements:**

| ID | Requirement | Priority |
|---|---|---|
| FR-5.3.1 | Rules are evaluated in priority order (lower number = higher priority) | P0 |
| FR-5.3.2 | Conditions stored as JSON: `project_key`, `repository_slug`, `source_branch_prefix`, `pr_author`, `status` | P0 |
| FR-5.3.3 | Each rule specifies `assign_to` (list of git usernames) | P0 |
| FR-5.3.4 | Every username in `assign_to` is assigned: the list is the only place that says how many reviewers there are | P0 |
| FR-5.3.5 | Rules support temporal validity (`starts_at`, `expires_at`) | P1 |
| FR-5.3.6 | Rules can be enabled/disabled via toggle | P0 |
| FR-5.3.7 | First matching rule wins (evaluation stops after first match) | P0 |
| FR-5.3.8 | Only review_admin and system_admin can manage rules | P0 |

**Rule Evaluation Flow:**
```
Review Created (no reviewer)
    → Load all active, non-expired rules ordered by priority
    → Evaluate conditions against review attributes
    → First match: assign reviewers from rule's assign_to list
    → Create assignment records with status "assigned"
    → Send notifications to assigned reviewers
```

### 5.4 Review Scoring

**Description**: Quality scoring system for code reviews at file and PR level.

**Functional Requirements:**

| ID | Requirement | Priority |
|---|---|---|
| FR-5.4.1 | Scores use configurable 0–10 float scale | P0 |
| FR-5.4.2 | Support file-level scoring (specific `source_filename`) | P0 |
| FR-5.4.3 | Support PR-level scoring (`source_filename` = NULL) | P0 |
| FR-5.4.4 | Unique constraint: one score per (reviewer, PR, file) combination | P0 |
| FR-5.4.5 | Score includes: score value, description, reviewer comments | P0 |
| FR-5.4.6 | Scores support soft delete with `active` flag | P1 |
| FR-5.4.7 | Deleting a reviewer sets score's reviewer to NULL (preserves data) | P1 |
| FR-5.4.8 | Score trends endpoint for analytics over time | P2 |
| FR-5.4.9 | Score summary endpoint (aggregated stats) | P1 |
| FR-5.4.10 | Paginated score list with filters (`/scores/list`) | P1 |
| FR-5.4.11 | Batch delete scores (`/scores/batch-delete`) | P1 |

### 5.5 User Management

**Description**: Dual user model — Git users (from providers) and Auth users (system login).

#### 5.5.1 Git Users

| ID | Requirement | Priority |
|---|---|---|
| FR-5.5.1 | Git users represent external identities from Bitbucket/GitHub | P0 |
| FR-5.5.2 | Fields: user_id (business ID), username, display_name, email, active, is_reviewer | P0 |
| FR-5.5.3 | `is_reviewer` flag controls eligibility for review assignments | P0 |
| FR-5.5.4 | Toggle reviewer status endpoint | P0 |
| FR-5.5.5 | Deleting a Git user preserves reviews (FK SET NULL) | P0 |
| FR-5.5.6 | Entity sync service auto-creates/updates Git users from provider data | P1 |
| FR-5.5.6a | Git user list supports server-side pagination (`page`, `page_size`) with filters (active, is_reviewer, username partial match) | P1 |

#### 5.5.2 Auth Users

| ID | Requirement | Priority |
|---|---|---|
| FR-5.5.7 | Auth users are system login accounts with password authentication | P0 |
| FR-5.5.8 | Optional link to Git user via `user_id` FK on `auth_user` table | P0 |
| FR-5.5.9 | JWT-based authentication with access + refresh tokens | P0 |
| FR-5.5.10 | Access token expiry configurable (default 30 min) | P0 |
| FR-5.5.11 | Refresh token idle timeout (default 60 min) | P0 |
| FR-5.5.12 | `must_change_password` flag forces password change on next login | P1 |
| FR-5.5.13 | Avatar upload support (JPEG, PNG, WebP, GIF; max 5MB) | P2 |
| FR-5.5.14 | Admin can delete auth user (cascades to roles, audit, PATs; preserves Git user) | P1 |
| FR-5.5.15 | Activate/deactivate auth user accounts | P0 |

#### 5.5.3 Git User ↔ Auth User Auto-Binding

**Description**: The system maintains a bidirectional link between Git users (external identities from Bitbucket/GitHub) and Auth users (system login accounts). Binding is based on **username matching** and can occur automatically or manually, regardless of which user type was created first.

**Core Principle**: A Git user and an Auth user with the **same username** are always bound together, whether the binding happens at registration time, at review insert time, or via manual admin action.

**Functional Requirements:**

| ID | Requirement | Priority |
|---|---|---|
| FR-5.5.16 | **Auto-bind on Auth user registration**: When a new Auth user registers, the system SHALL check if a Git user with the same `username` already exists. If found, the Auth user's `user_id` FK SHALL be automatically set to that Git user's `id` | P0 |
| FR-5.5.17 | **Auto-bind on Git user creation (review insert)**: When a new Git user is auto-created during review entity sync (incoming review from Git provider), the system SHALL check if an Auth user with the same `username` already exists. If found, the Auth user's `user_id` FK SHALL be automatically set to the new Git user's `id` | P0 |
| FR-5.5.18 | **Idempotent binding**: If the Auth user already has a `user_id` set (already bound), the system SHALL NOT overwrite the existing binding — no silent re-binding | P0 |
| FR-5.5.19 | **Username uniqueness across types**: The system SHALL enforce that at most one Git user and one Auth user share the same `username`. Binding always pairs these two | P0 |
| FR-5.5.20 | **Manual bind by admin**: System admin SHALL be able to manually bind an unbound Auth user to an unbound Git user (or rebind if currently unbound) via a dedicated API endpoint | P0 |
| FR-5.5.21 | **Manual unbind by admin**: System admin SHALL be able to remove the binding (set `auth_user.user_id = NULL`) without deleting either user | P1 |
| FR-5.5.22 | **Binding visibility**: Both frontend admin views (Git user management, Auth user management) SHALL display the binding status (bound/unbound) and the linked counterpart's username | P1 |
| FR-5.5.23 | **Cascade on Git user deletion**: When a bound Git user is deleted, the Auth user's `user_id` SHALL be set to NULL (unbound), but the Auth user account SHALL remain active | P0 |
| FR-5.5.24 | **Cascade on Auth user deletion**: When a bound Auth user is deleted, the Git user SHALL remain intact (no effect on Git user) | P0 |
| FR-5.5.25 | **No duplicate username conflict**: When registering an Auth user, if a Git user with the same username exists, registration SHALL succeed (not fail with duplicate username) — the existing Git user is auto-bound | P0 |
| FR-5.5.26 | **No duplicate username conflict (reverse)**: When entity sync creates a Git user, if an Auth user with the same username exists, sync SHALL succeed (not fail) — the new Git user is auto-bound to the existing Auth user | P0 |

**Auto-Binding Flow — Auth User Registration First:**
```
Auth User registers (username="jsmith")
    → Check: does Git user with username="jsmith" exist?
    → YES: Set auth_user.user_id = git_user.id  (auto-bound)
    → NO:  auth_user.user_id remains NULL (unbound)
           → Later: Git user "jsmith" created via review sync
           → Check: does Auth user with username="jsmith" exist and unbound?
           → YES: Set auth_user.user_id = git_user.id  (auto-bound retroactively)
```

**Auto-Binding Flow — Git User Created First:**
```
Review inserted → Entity sync creates Git user (username="jsmith")
    → Check: does Auth user with username="jsmith" exist?
    → YES and unbound: Set auth_user.user_id = git_user.id  (auto-bound)
    → YES and already bound: Skip (idempotent, no overwrite)
    → NO:  Git user exists unbound
           → Later: Auth user "jsmith" registers
           → Check: does Git user with username="jsmith" exist?
           → YES: Set auth_user.user_id = git_user.id  (auto-bound retroactively)
```

**Manual Binding Flow (Admin):**
```
Admin POST /api/v1/users/binding/bind
    { auth_user_id: 5, git_user_id: 12 }
    → Validate: both users exist
    → Validate: both users are currently unbound (user_id is NULL)
    → Validate: both users share the same username
    → Set auth_user.user_id = git_user.id
    → Return 200 with updated auth user
    → Log action in audit trail
```

**Business Rules:**
- Binding is always 1:1 — one Auth user to one Git user
- Binding is based solely on username match (case-sensitive)
- Auto-binding never fails the parent operation (registration or sync succeeds even if binding fails)
- Binding failures are logged as warnings but do not block user creation
- Admin manual binding requires both users to have matching usernames
- Unbinding (manual or cascade) does not delete either user account

### 5.6 Project & Repository Management

**Description**: Organize code review data by projects and repositories.

| ID | Requirement | Priority |
|---|---|---|
| FR-5.6.1 | Projects identified by `project_key` (unique, e.g., "PROJ-A") | P0 |
| FR-5.6.2 | Repositories belong to a project, identified by `repository_slug` | P0 |
| FR-5.6.3 | Project statistics endpoint (review counts, reviewer counts) | P1 |
| FR-5.6.4 | Unpaginated project list for dropdown menus | P2 |
| FR-5.6.5 | Entity sync auto-creates projects/repos from Git provider data | P1 |
| FR-5.6.6 | Active projects filter endpoint | P1 |
| FR-5.6.7 | Project search endpoint | P1 |
| FR-5.6.8 | Top projects by review count and reviewer count | P2 |
| FR-5.6.9 | Project activate/deactivate lifecycle | P1 |
| FR-5.6.10 | Per-project counts: repositories, reviews, reviewers | P1 |
| FR-5.6.11 | Lookup by name (`/name/{project_name}`) and internal ID (`/id/{project_id}`) | P1 |

### 5.7 Project Registry (Virtual App Grouping)

**Description**: Virtual `app_name` architecture for organizing projects into logical applications without schema changes.

| ID | Requirement | Priority |
|---|---|---|
| FR-5.7.1 | Registry maps `(project_key, repository_slug)` → `app_name` | P0 |
| FR-5.7.2 | `app_name` is computed at query time (not stored in review table) | P0 |
| FR-5.7.3 | Unregistered projects auto-assign to "Unknown" app | P0 |
| FR-5.7.4 | Multi-app query support: `GET /reviews?app_names=member,tv` | P0 |
| FR-5.7.5 | Admin APIs: register, update (move), unregister project-repo pairs | P0 |
| FR-5.7.6 | List all apps with project counts | P1 |
| FR-5.7.7 | Batch resolution prevents N+1 queries | P0 |

**Query Flow:**
```
Request: GET /reviews?app_names=member,tv
    → Parse app_names list
    → Query registry: resolve (project_key, repository_slug) pairs
    → Build review query with OR conditions
    → Batch resolve app_names for results
    → Inject app_name into each response item
```

### 5.8 Authentication & Authorization

#### 5.8.1 JWT Authentication

| ID | Requirement | Priority |
|---|---|---|
| FR-5.8.1 | Login endpoint returns access_token + refresh_token | P0 |
| FR-5.8.2 | Access token sent as Bearer header | P0 |
| FR-5.8.3 | Refresh token stored in Redis session store | P0 |
| FR-5.8.4 | Token refresh endpoint rotates both tokens | P0 |
| FR-5.8.4a | Token refresh SHALL NOT extend the idle timeout — remaining Redis session TTL is preserved on rotation so the session expires after the configured idle period | P0 |
| FR-5.8.5 | Expired/invalid tokens return 401 | P0 |
| FR-5.8.5a | Logout revokes server-side refresh session | P0 |
| FR-5.8.5b | Users can view and revoke their own active sessions | P1 |
| FR-5.8.5c | Admins can list all sessions and revoke any session | P1 |
| FR-5.8.5d | Password change endpoint (old + new password) | P0 |
| FR-5.8.5e | Admin password reset with optional force-change-on-next-login | P1 |
| FR-5.8.5f | GET `/auth/me` returns current user profile info | P0 |

#### 5.8.2 Personal Access Tokens (PAT)

| ID | Requirement | Priority |
|---|---|---|
| FR-5.8.6 | Users can create PATs for API authentication | P1 |
| FR-5.8.7 | PATs have: name, token_hash, prefix, expiration | P1 |
| FR-5.8.8 | PATs can be revoked individually | P1 |
| FR-5.8.9 | Token shown only once at creation (stored as hash) | P1 |
| FR-5.8.10 | PAT authentication as alternative to JWT | P1 |

#### 5.8.3 RBAC

| ID | Requirement | Priority |
|---|---|---|
| FR-5.8.11 | Roles define permissions as JSON: `{"reviews": ["read", "create"]}` | P0 |
| FR-5.8.12 | Predefined roles: viewer, reviewer, review_admin, system_admin | P0 |
| FR-5.8.13 | Role assignments are global only; project/repository scope is deprecated | P0 |
| FR-5.8.14 | Custom roles can be created by system_admin | P1 |
| FR-5.8.15 | Permission checks at endpoint level via `Depends()` | P0 |
| FR-5.8.16 | RBAC manages runtime settings: LLM config, registration toggle, reviews page banner | P1 |

### 5.9 Notifications

| ID | Requirement | Priority |
|---|---|---|
| FR-5.9.1 | In-app notifications for review assignments, status changes | P1 |
| FR-5.9.2 | Notification types: assignment, status_change, score, mention | P1 |
| FR-5.9.3 | Priority levels: low, normal, high, urgent | P1 |
| FR-5.9.4 | Channel support: in_app, email, slack | P2 |
| FR-5.9.5 | Admin-managed system-wide notification preferences (enable/disable email per type) | P1 |
| FR-5.9.6 | Mark as read / mark all as read | P1 |
| FR-5.9.7 | Notification retention with configurable expiry (default 30 days) | P2 |
| FR-5.9.8 | Real-time delivery via SSE when client is connected | P1 |
| FR-5.9.9 | Unread count endpoint for badge display | P1 |
| FR-5.9.10 | Notification statistics (by priority, by type) | P1 |
| FR-5.9.11 | Delete individual notifications | P1 |
| FR-5.9.12 | Admin-only test notification endpoint for debugging | P2 |
| FR-5.9.13 | Administrators configure preferences per notification type | P1 |

### 5.10 Real-Time Events (SSE)

| ID | Requirement | Priority |
|---|---|---|
| FR-5.10.1 | SSE endpoint at `GET /api/v1/sse/stream` | P1 |
| FR-5.10.2 | SSE stream authenticated with a one-shot ticket from `POST /api/v1/sse/ticket` — the JWT is never placed in the URL (`?token=` only when `SSE_ALLOW_TOKEN_QUERY` is on) | P1 |
| FR-5.10.3 | Events: `review_created`, `review_updated`, `score_added` | P1 |
| FR-5.10.4 | Per-user relevance filtering by repository grant — a reader sees events for the repositories they are granted, whether or not they author or review that PR (no grants, no events) | P1 |
| FR-5.10.5 | Connection limits: 3 per user (regular), 10 per user (admin) — enforced per backend process, so multiply by worker count | P1 |
| FR-5.10.6 | Global connection limit: 2000 concurrent SSE connections per backend process | P1 |
| FR-5.10.7 | Idle timeout: 300 seconds (auto-disconnect) | P1 |
| FR-5.10.8 | Heartbeat every 30 seconds to keep connections alive | P1 |
| FR-5.10.9 | Oldest connection pruned when per-user limit exceeded | P1 |
| FR-5.10.10 | Broker auto-reconnects to Redis with exponential backoff | P1 |
| FR-5.10.11 | Personal `notification` events: creating a notification publishes it on a second Redis channel and the broker delivers it only to the addressed user's connections (matched by auth or linked git username); the notification bell refreshes on the event with the 30s poll as fallback | P2 |

### 5.11 Export

| ID | Requirement | Priority |
|---|---|---|
| FR-5.11.1 | Export reviews to PDF format | P1 |
| FR-5.11.2 | Export reviews to Excel (.xlsx) format | P1 |
| FR-5.11.3 | Export reviews to CSV format | P1 |
| FR-5.11.4 | Export reviews to JSON format | P1 |
| FR-5.11.5 | `page_size=0` returns all matching records for full export | P1 |
| FR-5.11.6 | Frontend "Export All Filtered Data" uses `page_size=0` | P1 |
| FR-5.11.7 | Audit log CSV export | P2 |

### 5.12 Global Search

| ID | Requirement | Priority |
|---|---|---|
| FR-5.12.1 | Search across reviews, users, and projects simultaneously | P1 |
| FR-5.12.2 | Filter by type: `review`, `user`, `project` | P1 |
| FR-5.12.3 | Configurable result limit per type (1–50) | P1 |
| FR-5.12.4 | Query timeout: 5 seconds (graceful degradation on timeout) | P1 |
| FR-5.12.5 | Search matches: PR ID, project key, repository slug, username, project name | P1 |

### 5.13 Audit Trail

| ID | Requirement | Priority |
|---|---|---|
| FR-5.13.1 | All mutations logged with: user, action, resource, old/new values, HTTP method/path, response status, execution time, IP, user agent | P1 |
| FR-5.13.2 | Audit logs queryable with filters (user, action, date range) | P1 |
| FR-5.13.3 | Audit logs exportable to CSV | P2 |
| FR-5.13.4 | Only system_admin can access audit logs | P1 |
| FR-5.13.5 | Audit log statistics endpoint (`/audit/stats`) | P1 |
| FR-5.13.6 | Get specific audit log entry by ID (`/audit/logs/{log_id}`) | P1 |

### 5.14 LLM Proxy (PageAgent)

| ID | Requirement | Priority |
|---|---|---|
| FR-5.14.1 | Backend proxy for AI-powered code review analysis | P2 |
| FR-5.14.2 | Configuration via RBAC settings endpoints (backed by system_settings table) | P2 |
| FR-5.14.3 | Streaming response support for LLM interactions | P2 |
| FR-5.14.4 | API key secured in backend (never exposed to frontend) | P2 |
| FR-5.14.5 | Generic proxy path (`/llm/proxy/{path}`) forwards to configured LLM provider | P2 |

### 5.15 ID Obfuscation

| ID | Requirement | Priority |
|---|---|---|
| FR-5.15.1 | Numeric IDs encoded to opaque, URL-safe strings (hashids) | P2 |
| FR-5.15.2 | Minimum 10 characters, alphanumeric | P2 |
| FR-5.15.3 | Entity-type prefixes: `rev_`, `sc_`, `usr_`, `rule_` | P2 |
| FR-5.15.4 | Deterministic encoding with configurable salt | P2 |
| FR-5.15.5 | Invalid decode returns `None` (no exceptions) | P2 |

### 5.16 Organization Hierarchy

| ID | Requirement | Priority |
|---|---|---|
| FR-5.16.1 | Support Group → Team hierarchy via self-referencing `organization_group` table | P2 |
| FR-5.16.2 | Group types: `group`, `team` | P2 |
| FR-5.16.3 | Nested groups via `parent_id` (NULL = root group) | P2 |

### 5.17 System Settings

| ID | Requirement | Priority |
|---|---|---|
| FR-5.17.1 | Key-value store for runtime configuration | P1 |
| FR-5.17.2 | Settings: LLM config, feature flags, system parameters | P1 |
| FR-5.17.3 | Only system_admin can manage settings | P1 |
| FR-5.17.4 | Settings take precedence over environment variable defaults | P1 |
| FR-5.17.5 | Each setting has: key, value, description, is_active, updated_by audit | P1 |

---

## 6. Data Model

### 6.1 Entity Relationship Overview

```
┌─────────────┐     ┌──────────────────────┐     ┌─────────────────┐
│   Project   │────<│  PullRequestReview   │>────│   Repository    │
│             │     │       Base           │     │                 │
└──────┬──────┘     └──────────┬───────────┘     └────────┬────────┘
       │                       │                           │
       │                ┌──────┴──────┐                    │
       │                │             │                    │
       │    ┌───────────▼──┐  ┌──────▼───────┐           │
       │    │  Assignment  │  │    Score     │           │
       │    │  (per        │  │  (per        │           │
       │    │  reviewer)   │  │  reviewer)   │           │
       │    └──────────────┘  └──────────────┘           │
       │                                                  │
┌──────┴──────┐     ┌──────────────────────┐              │
│   Project   │────<│  Project Registry    │              │
│  Registry   │     │  (app_name mapping)  │              │
└─────────────┘     └──────────────────────┘              │
                                                          │
┌─────────────┐     ┌──────────────────────┐              │
│  Auth User  │────<│  Role Assignment     │              │
│             │     │  (RBAC + Delegation) │              │
└──────┬──────┘     └──────────────────────┘              │
       │                                                   │
       │  user_id (FK, auto-bind by username)              │
       ├──────────────────────────────────────┐            │
       │         (0..1 ↔ 0..1 binding)        │            │
       │                                      │            │
┌──────┴──────┐     ┌──────────────────────┐  │           │
│  User (Git) │>────│  Review Base         │──┘           │
│             │     │  (FK SET NULL)       │              │
└─────────────┘     └──────────────────────┘              │
```

**Binding Relationship**: `auth_user.user_id` → `user.id` (nullable FK). Auto-set on registration or entity sync when usernames match. Admin can bind/unbind manually.

### 6.2 Database Tables

| Table | Purpose | Key Fields |
|---|---|---|
| `user` | Git users from providers | `id`, `user_id`, `username`, `display_name`, `email_address`, `active`, `is_reviewer` |
| `auth_user` | System login users | `id`, `username`, `email`, `password_hash`, `user_id` (FK→user, auto-bind by username), `is_active`, `must_change_password`, `avatar_url` |
| `project` | Code review projects | `id`, `project_id`, `project_name`, `project_key`, `project_url`, `git_provider` |
| `repository` | Repos per project | `id`, `repository_id`, `project_key` (FK), `repository_name`, `repository_slug` |
| `pull_request_review_base` | PR review records | `id`, `pull_request_id`, `project_key` (FK), `repository_slug` (FK), `source_filename`, `source_branch`, `target_branch`, `git_code_diff` (MEDIUMTEXT), `pull_request_status`, `pull_request_user` (FK→user, SET NULL), `ai_review_id` |
| `pull_request_review_assignment` | Reviewer assignments | `id`, `review_base_id` (FK), `reviewer` (FK→user, SET NULL), `assigned_by` (FK→user), `assignment_status`, `assignment_source`, `reviewer_comments` |
| `pull_request_score` | Review scores | `id`, `pull_request_id`, `project_key` (FK), `repository_slug` (FK), `source_filename`, `reviewer` (FK→user, SET NULL), `score` (Float), `score_description`, `active` |
| `pull_request_review_raw` | Raw incoming payloads | `id`, `request_payload` (JSON), `status`, `error_message`, `review_base_id` (FK) |
| `pull_request_review_association` | Review linking | `id`, `review_id` (FK), `associated_review_id` (FK), `created_by` (FK→auth_user) |
| `user_pinned_reviews` | User bookmarks | `id`, `user_id` (FK→auth_user), `review_id` (FK) |
| `pull_request_review_auto_assignment_rule` | Auto-assign rules | `id`, `name`, `priority`, `conditions` (JSON), `assign_to` (JSON), `starts_at`, `expires_at`, `is_active` |
| `project_registry` | App name mappings | `id`, `app_name`, `project_key` (FK), `repository_slug`, `description` |
| `role` | RBAC roles | `id`, `name`, `description`, `permissions` (JSON) |
| `user_role_assignment` | User-role mappings | `id`, `auth_user_id` (FK), `role_id` (FK), `resource_type`, `resource_id`, `is_delegated`, `delegator_id`, `delegation_status`, `expires_at` |
| `notification` | User notifications | `id`, `user_id` (FK→user), `type`, `title`, `message`, `is_read`, `priority`, `channel` |
| `notification_preference` | Per-user preferences | `id`, `user_id` (FK→user), `notification_type`, `channel_enabled`, `email_enabled`, `in_app_enabled`, `slack_enabled` |
| `personal_access_token` | API tokens | `id`, `auth_user_id` (FK), `name`, `token_hash`, `prefix`, `expires_at`, `is_active` |
| `audit_log` | Operation audit trail (BIGINT PK for high volume) | `id`, `auth_user_id` (FK), `action`, `resource_type`, `resource_id`, `old_values` (JSON), `new_values` (JSON), `ip_address`, `user_agent`, `request_method`, `request_path`, `response_status`, `execution_time_ms`, `error_message` |
| `system_settings` | Runtime config | `id`, `setting_key`, `setting_value`, `description`, `is_active` |
| `organization_group` | Org hierarchy (Group → Team) | `id`, `name`, `parent_id` (self-ref FK), `type` (group/team), `description` |

### 6.3 Key Design Decisions

1. **Business ID Strategy**: External IDs (`user_id`, `project_id`, `repository_id`) from Git providers are stored alongside internal auto-increment IDs. Foreign keys in review tables reference business string keys (`project_key`, `repository_slug`, `username`).

2. **Soft Delete for Reviews**: Reviews are never physically deleted. Status-based lifecycle with optional soft delete.

3. **FK SET NULL on User Deletion**: When a Git user is deleted, all related reviews, assignments, and scores survive with NULL references. This preserves historical data integrity.

4. **Virtual App Name**: The `app_name` grouping is resolved at query time via the `project_registry` table, not stored in the review table. This avoids schema proliferation.

5. **JSON Permissions**: Role permissions stored as JSON (`{"reviews": ["read", "create"]}`) for flexibility without schema changes.

6. **MEDIUMTEXT for Diffs**: Code diff field uses MySQL MEDIUMTEXT (up to 16MB) to handle large pull request diffs.

7. **Multi-Reviewer via Assignment Table**: Instead of a single reviewer column, a separate assignment table enables N reviewers per review with independent status tracking.

8. **Auto-Binding of Git Users and Auth Users**: The `auth_user.user_id` FK to the `user` (Git user) table is auto-populated when usernames match — at Auth user registration or Git user entity sync time. This ensures seamless identity linkage regardless of creation order. Admins can also bind/unbind manually.

---

## 7. API Specification

### 7.1 API Conventions

| Convention | Detail |
|---|---|
| Base URL | `/api/v1/` |
| Auth | Bearer JWT in `Authorization` header, or PAT |
| Content Type | `application/json` |
| Pagination | `page` (1-based), `page_size` (default 20, max 100, 0 = all) |
| Error Format | `{"error": "code", "message": "description", "detail": {...}}` |
| ID Obfuscation | Public IDs use prefixed hashids: `rev_abc123...` |
| Rate Limiting | 1000 requests/60 seconds (configurable) |
| API Docs | OpenAPI/Swagger at `/api/docs` (dev only) |

### 7.2 Endpoint Summary

#### Reviews (`/api/v1/reviews`)

| Method | Path | Description | Auth |
|---|---|---|---|
| POST | `/` | Create/update review (upsert) | JWT/PAT |
| POST | `/assign` | Create review with auto-assignment | JWT/PAT |
| GET | `/` | List reviews with filters | JWT/PAT |
| GET | `/{project_key}/{repo_slug}/{pr_id}` | Get reviews by composite key | JWT/PAT |
| GET | `/{review_id}` | Get review by internal ID | JWT/PAT |
| GET | `/by-public-id/{public_id}` | Get review by obfuscated public ID | JWT/PAT |
| GET | `/project/{project_key}` | Reviews by project | JWT/PAT |
| GET | `/reviewer/{username}` | Reviews by reviewer | JWT/PAT |
| GET | `/status/{review_status}` | Reviews by status | JWT/PAT |
| PUT | `/{project_key}/{repo_slug}/{pr_id}` | Update review | JWT/PAT |
| PATCH | `/{project_key}/{repo_slug}/{pr_id}/status` | Update status | JWT/PAT |
| DELETE | `/{project_key}/{repo_slug}/{pr_id}` | Soft delete | JWT/PAT |
| GET | `/statistics` | Review statistics | JWT/PAT |
| GET | `/ai-review/{ai_review_id}` | Get AI review by ID | JWT/PAT |
| POST | `/{id}/pin` | Pin a review | JWT/PAT |
| GET | `/{id}/pin` | Get pin status | JWT/PAT |
| DELETE | `/{id}/pin` | Unpin a review | JWT/PAT |
| POST | `/by-public-id/{public_id}/pin` | Pin by public ID | JWT/PAT |
| GET | `/by-public-id/{public_id}/pin` | Get pin status by public ID | JWT/PAT |
| DELETE | `/by-public-id/{public_id}/pin` | Unpin by public ID | JWT/PAT |
| POST | `/{id}/associate/{target_id}` | Link reviews | JWT/PAT |
| DELETE | `/{id}/associate/{target_id}` | Unlink reviews | JWT/PAT |
| POST | `/by-public-id/{public_id}/associate/{target_public_id}` | Link reviews by public IDs | JWT/PAT |
| DELETE | `/by-public-id/{public_id}/associate/{target_public_id}` | Unlink reviews by public IDs | JWT/PAT |
| PUT | `/score` | Upsert review score | JWT/PAT |
| GET | `/scores` | List all scores | JWT/PAT |
| GET | `/scores/summary` | Score summary (aggregated) | JWT/PAT |
| GET | `/scores/list` | Paginated score list with filters | JWT/PAT |
| GET | `/score/{reviewer}` | Get score by reviewer | JWT/PAT |
| DELETE | `/score/{reviewer}` | Delete score by reviewer | JWT/PAT |
| POST | `/scores/batch-delete` | Batch delete scores | JWT/PAT |
| GET | `/trends/reviewer-activity` | Reviewer activity trends | JWT/PAT |
| GET | `/trends/score-trends` | Score trends | JWT/PAT |
| GET | `/trends/good-suggestions` | Good suggestions trends | JWT/PAT |
| GET | `/trends/project-repo-activity` | Project/repo activity trends | JWT/PAT |
| GET | `/validation/summary` | Review validation summary | review_admin |
| GET | `/validation/raw/{raw_record_id}` | Get raw validation record | review_admin |
| POST | `/validation/retry/{raw_record_id}` | Retry failed raw record | review_admin |

#### Auto-Assignment Rules (`/api/v1/auto-task-assignment/rules`)

| Method | Path | Description | Auth |
|---|---|---|---|
| POST | `/` | Create rule | review_admin |
| GET | `/` | List rules by priority | review_admin |
| GET | `/{id}` | Get rule | review_admin |
| PUT | `/{id}` | Update rule | review_admin |
| DELETE | `/{id}` | Delete rule | review_admin |
| PATCH | `/{id}/toggle` | Enable/disable | review_admin |

#### Task Assignment (`/api/v1/task-assignment`)

| Method | Path | Description | Auth |
|---|---|---|---|
| GET | `/` | List reviews with assignments (filters incl. `search_query` across PR ID, project, repo, reviewer) | review_admin |
| GET | `/my-tasks` | List current user's assigned tasks | JWT/PAT |
| GET | `/{id}` | Get review with assignments | review_admin |
| POST | `/{id}/assign` | Assign reviewer | review_admin |
| DELETE | `/{id}/assign/{reviewer}` | Remove reviewer | review_admin |
| DELETE | `/{id}` | Delete review assignment | review_admin |
| PATCH | `/assignments/{id}/status` | Update assignment status | review_admin |

#### Authentication (`/api/v1/auth`)

| Method | Path | Description | Auth |
|---|---|---|---|
| POST | `/login` | Login (returns JWT) | Public |
| POST | `/register` | Register new user | Public |
| POST | `/refresh` | Refresh tokens | JWT |
| GET | `/me` | Get current user info | JWT |
| POST | `/change-password` | Change password | JWT |
| POST | `/logout` | Logout (revoke session) | JWT |
| GET | `/sessions/me` | List my active sessions | JWT |
| DELETE | `/sessions/me/{session_id}` | Revoke one of my sessions | JWT |

#### Auth User Management (`/api/v1/users/auth`)

| Method | Path | Description | Auth |
|---|---|---|---|
| GET | `/` | List auth users | system_admin |
| POST | `/create` | Create auth user | system_admin |
| DELETE | `/{id}` | Delete auth user | system_admin |
| PATCH | `/{id}/activate` | Activate user | system_admin |
| PATCH | `/{id}/deactivate` | Deactivate user | system_admin |
| POST | `/{username}/avatar` | Upload avatar | JWT |
| DELETE | `/{username}/avatar` | Delete avatar | JWT |
| POST | `/users/{auth_user_id}/reset-password` | Admin reset password | system_admin |
| GET | `/sessions` | List all sessions (admin) | system_admin |
| DELETE | `/sessions/{session_id}` | Revoke session (admin) | system_admin |

#### Git Users (`/api/v1/users/git`)

| Method | Path | Description | Auth |
|---|---|---|---|
| POST | `/` | Create Git user | system_admin |
| GET | `/` | List Git users (server-side pagination: `page`, `page_size`; filters: `active`, `is_reviewer`, `username`) | JWT/PAT |
| GET | `/active` | List active Git users | JWT/PAT |
| GET | `/reviewers` | List active reviewers | JWT/PAT |
| GET | `/statistics` | Git user statistics | JWT/PAT |
| GET | `/{id}` | Get by ID | JWT/PAT |
| GET | `/username/{username}` | Get by username | JWT/PAT |
| PUT | `/{id}` | Update | system_admin |
| DELETE | `/{id}` | Delete (preserves reviews) | system_admin |
| PATCH | `/{id}/toggle-reviewer` | Toggle reviewer flag | system_admin |

#### User Binding (`/api/v1/users/binding`)

| Method | Path | Description | Auth |
|---|---|---|---|
| POST | `/bind` | Manually bind Auth user ↔ Git user (by username match) | system_admin |
| POST | `/unbind` | Remove binding (set `auth_user.user_id = NULL`) | system_admin |
| GET | `/status` | Get binding status for a user (auth or git) | system_admin |

#### RBAC (`/api/v1/rbac`)

| Method | Path | Description | Auth |
|---|---|---|---|
| GET | `/roles` | List all roles | system_admin |
| POST | `/roles` | Create role | system_admin |
| GET | `/roles/{id}` | Get role | system_admin |
| PUT | `/roles/{id}` | Update role | system_admin |
| DELETE | `/roles/{id}` | Delete role | system_admin |
| POST | `/users/{id}/roles` | Assign role to user | system_admin |
| DELETE | `/users/{id}/roles/{role_id}` | Revoke role from user | system_admin |
| GET | `/users/{id}/roles` | Get user roles | system_admin |
| GET | `/settings/llm` | Get LLM proxy settings | system_admin |
| PUT | `/settings/llm` | Update LLM proxy settings | system_admin |
| GET | `/settings/registration-enabled` | Get registration toggle | system_admin |
| PUT | `/settings/registration-enabled` | Set registration toggle | system_admin |
| GET | `/settings/banner` | Get reviews page banner config | system_admin |
| PUT | `/settings/banner` | Update reviews page banner config | system_admin |

#### Role Delegations (`/api/v1/rbac/delegations`)

| Method | Path | Description | Auth |
|---|---|---|---|
| POST | `/` | Create delegation | review_admin |
| GET | `/` | List delegations | review_admin |
| GET | `/users/{user_id}` | Get delegations for user | review_admin |
| DELETE | `/{assignment_id}` | Revoke delegation | review_admin |
| POST | `/cleanup-expired` | Clean up expired delegations | system_admin |

#### Projects (`/api/v1/projects`)

| Method | Path | Description | Auth |
|---|---|---|---|
| POST | `/` | Create project | system_admin |
| GET | `/` | List projects (paginated) | JWT/PAT |
| GET | `/all` | All projects (unpaginated) | JWT/PAT |
| GET | `/active` | Active projects only | JWT/PAT |
| GET | `/search` | Search projects | JWT/PAT |
| GET | `/statistics` | Project statistics | JWT/PAT |
| GET | `/top/reviews` | Top projects by review count | JWT/PAT |
| GET | `/top/reviewers` | Top projects by reviewer count | JWT/PAT |
| GET | `/{project_id}` | Get project detail | JWT/PAT |
| GET | `/id/{project_id}` | Get project by internal ID | JWT/PAT |
| GET | `/key/{project_key}` | Get by key | JWT/PAT |
| GET | `/name/{project_name}` | Get by name | JWT/PAT |
| GET | `/key/{project_key}/repositories` | List repos | JWT/PAT |
| GET | `/{project_id}/repositories/count` | Repository count | JWT/PAT |
| GET | `/{project_id}/reviews/count` | Review count | JWT/PAT |
| GET | `/{project_id}/reviewers/count` | Reviewer count | JWT/PAT |
| PUT | `/{project_id}` | Update | system_admin |
| PATCH | `/{project_id}/activate` | Activate project | system_admin |
| PATCH | `/{project_id}/deactivate` | Deactivate project | system_admin |
| DELETE | `/{project_id}` | Delete | system_admin |

#### Project Registry (`/api/v1/project-registry`)

| Method | Path | Description | Auth |
|---|---|---|---|
| GET | `/apps` | List all apps | JWT/PAT |
| GET | `/apps/registry/all` | Full registry listing | JWT/PAT |
| GET | `/apps/{app_name}/projects` | Projects in app | JWT/PAT |
| GET | `/projects/{project_key}/{repo_slug}/app-name` | Resolve app name for project/repo | JWT/PAT |
| GET | `/admin/registry/projects` | List all registry entries (admin) | system_admin |
| POST | `/admin/registry/register` | Register to app | system_admin |
| PUT | `/admin/registry/update` | Move to different app | system_admin |
| DELETE | `/admin/registry/unregister` | Remove from registry | system_admin |

#### Notifications (`/api/v1/notifications`)

| Method | Path | Description | Auth |
|---|---|---|---|
| GET | `/` | List for current user | JWT |
| GET | `/unread-count` | Unread notification count | JWT |
| GET | `/stats` | Notification statistics | JWT |
| GET | `/items/{id}` | Get single notification | JWT |
| POST | `/items/{id}/read` | Mark as read | JWT |
| POST | `/read-all` | Mark all as read | JWT |
| DELETE | `/items/{id}` | Delete notification | JWT |
| GET | `/preferences` | Get preferences | JWT |
| PUT | `/preferences/{notification_type}` | Update preferences per type | JWT |
| POST | `/test` | Send test notification | JWT |

#### Personal Access Tokens (`/api/v1/personal-access-tokens`)

| Method | Path | Description | Auth |
|---|---|---|---|
| GET | `/` | List user's PATs | JWT |
| POST | `/` | Create PAT | JWT |
| GET | `/{token_id}` | Get token details | JWT |
| DELETE | `/{token_id}` | Revoke PAT | JWT |

#### Search & SSE & Audit & LLM

| Method | Path | Description | Auth |
|---|---|---|---|
| GET | `/search/?q={query}` | Global search | JWT/PAT |
| POST | `/sse/ticket` | Issue a one-shot SSE stream ticket | JWT |
| GET | `/sse/stream` | SSE event stream | One-shot ticket (`?ticket=`) |
| GET | `/audit/logs` | Query audit logs | system_admin |
| GET | `/audit/logs/{log_id}` | Get specific audit log | system_admin |
| GET | `/audit/stats` | Audit log statistics | system_admin |
| GET | `/audit/export` | Export audit CSV | system_admin |
| GET | `/llm/config` | Get LLM config | JWT |
| POST | `/llm/proxy/{path}` | Proxy LLM API requests | JWT |

---

## 8. Frontend Specification

### 8.1 Technology Stack

| Component | Technology |
|---|---|
| Framework | Vue 3.4+ (Composition API, `<script setup>`) |
| Build | Vite 5.x |
| Language | TypeScript 5.x (strict mode) |
| UI Library | Element Plus 2.x |
| State | Pinia 2.x |
| Router | Vue Router 4.x |
| HTTP | Axios 1.x (with interceptors) |
| i18n | vue-i18n (en, zh-CN, zh-TW) |
| Charts | ECharts (via vue-echarts) |

### 8.2 Page Map

| Route | Page | Access |
|---|---|---|
| `/login` | Login | Public |
| `/register` | Registration | Public |
| `/force-password-change` | Force password change | Authenticated |
| `/` | Dashboard (trends, recent reviews) | Authenticated |
| `/reviews` | Review list (filtering, export, pinning) | Authenticated |
| `/reviews/:id` | Review detail (code diff, AI review, scores, PR title & description from metadata) | Authenticated |
| `/task-assignment` | Task assignment management | review_admin+ |
| `/task-assignment/analytics` | Assignment analytics dashboard | review_admin+ |
| `/task-assignment/rules` | Auto-assignment rule management | review_admin+ |
| `/task-assignment/app/:appName` | App-filtered task assignment | review_admin+ |
| `/task-assignment/:id` | Task assignment detail | review_admin+ |
| `/scores` | Score list with filters | Authenticated |
| `/scores/analytics` | Score analytics dashboard | Authenticated |
| `/notifications` | Notification list | Authenticated |
| `/notifications/preferences` | Notification preferences | Authenticated |
| `/profile` | User profile | Authenticated |
| `/myadmin/` | Admin dashboard | system_admin |
| `/myadmin/system-users` | Auth user management (with Git binding status) | system_admin |
| `/myadmin/git-users` | Git user management (server-side pagination, with Auth binding status) | system_admin |
| `/myadmin/roles` | Role management | system_admin |
| `/myadmin/delegations` | Delegation management | system_admin |
| `/myadmin/audit` | Audit log viewer | system_admin |
| `/myadmin/sessions` | Session management | system_admin |
| `/myadmin/project-registry` | Project registry management | system_admin |
| `/myadmin/settings` | System settings | system_admin |
| `/myadmin/review-validation` | Raw review validation | review_admin+ |
| `/403` | Forbidden error page | Public |
| `/*` (catch-all) | Not found error page | Public |

### 8.3 Frontend Architecture

```
src/
├── api/           # Typed API service modules (Axios)
│   ├── auth.ts, reviews.ts, scores.ts, users.ts, projects.ts
│   ├── taskAssignment.ts, autoAssignRules.ts, rbac.ts
│   ├── notifications.ts, pat.ts, search.ts, audit.ts
│   ├── projectRegistry.ts, llm.ts
├── components/    # Reusable Vue components
│   ├── auth/      # Login forms, avatar
│   ├── charts/    # ECharts wrappers
│   ├── common/    # Shared UI components
│   ├── delegation/# Delegation UI
│   ├── review/    # Review-specific components
│   ├── stats/     # Statistics display
│   └── user/      # User profile components
├── composables/   # Composition API functions
│   ├── usePermission.ts    # RBAC permission checks
│   ├── useSse.ts           # SSE connection management
│   ├── useTheme.ts         # Dark/light theme
│   ├── useLanguage.ts      # i18n language switching
│   ├── useLoading.ts       # Loading state management
│   ├── useKeyboardShortcuts.ts  # Keyboard shortcuts
│   ├── usePageAgent.ts     # AI assistant integration
│   ├── usePrUrl.ts         # PR URL parsing
│   └── useTaskAssignmentAnalytics.ts  # Analytics calculations
├── layouts/       # DefaultLayout, AdminLayout
├── locales/       # en.json, zh-CN.json, zh-TW.json
├── router/        # Vue Router with navigation guards
├── stores/        # Pinia stores (auth, notifications)
├── types/         # TypeScript type definitions
├── utils/         # Utility functions
│   └── export/    # PDF, Excel, CSV, JSON export
└── views/         # Page components (27 views)
```

### 8.4 Key Frontend Features

| Feature | Description |
|---|---|
| **JWT Auth Flow** | Login → store tokens → Axios interceptor → auto-redirect on 401; refresh rotation preserves idle timeout |
| **RBAC Navigation** | Route guards check roles; forbidden → 403 page |
| **Password Enforcement** | `must_change_password` → force redirect to change page |
| **SSE Real-Time** | Auto-reconnect with exponential backoff, tab visibility recovery |
| **Export** | Client-side PDF/Excel/CSV/JSON generation from filtered data |
| **i18n** | Three languages with runtime switching |
| **Theme** | Dark/light mode toggle |
| **Keyboard Shortcuts** | Global shortcuts for common actions |
| **PageAgent** | AI-powered code review assistant (via LLM proxy) |
| **PR Metadata Display** | Review detail shows PR title & description from review metadata (N/A styled when missing) |
| **Server-Side Pagination** | Git user management and task assignment lists paginate server-side with filter-aware resets |

---

## 9. Non-Functional Requirements

### 9.1 Performance

| Requirement | Target |
|---|---|
| API response time (p95) | < 500ms |
| Database query timeout | 30 seconds |
| Search query timeout | 5 seconds |
| SSE heartbeat interval | 15 seconds |
| SSE idle timeout | 300 seconds |
| Max concurrent SSE connections | 2000 |
| Max concurrent operations | 1000 |
| Database connection pool | 20 + 10 overflow |
| Redis max connections | 100 |
| Cache TTL (reviews) | 1 hour |
| Cache TTL (projects) | 6 hours |
| Cache TTL (users) | 12 hours |

### 9.2 Security

| Requirement | Implementation |
|---|---|
| Authentication | JWT (HS256) + Personal Access Tokens |
| Password Storage | Bcrypt hashing |
| Input Validation | Pydantic v2 schemas |
| SQL Injection | SQLAlchemy ORM (parameterized queries) |
| XSS Protection | Security headers, Vue auto-escaping |
| Rate Limiting | Redis-based sliding window (1000 req/60s) |
| CORS | Configurable allowed origins |
| ID Obfuscation | Hashids with configurable salt |
| API Key Protection | LLM API keys stored in backend only |
| Secret Management | Environment variables + system_settings |

### 9.3 Reliability

| Requirement | Implementation |
|---|---|
| Redis Reconnection | Exponential backoff (1s base, 30s max) with ±20% jitter |
| SSE Broker Health | `is_healthy` property checks dispatch task |
| Auto-start/stop | Broker starts on first client, stops on last disconnect |
| Data Preservation | FK SET NULL on user deletion preserves review history |
| Raw Payload Audit | All incoming reviews stored in raw table before processing |

### 9.4 Monitoring & Observability

| Requirement | Implementation |
|---|---|
| Metrics | Prometheus client (HTTP, DB, Cache, Review, User, Project metrics) |
| Dashboards | Grafana with pre-configured code review dashboard |
| Alerting | AlertManager integration |
| Logging | Structured JSON logging with `extra` context |
| Health Checks | Docker health checks, `/api/health` endpoint |
| Audit Trail | All mutations logged with user, action, timestamp, IP |

### 9.5 Scalability

| Aspect | Design |
|---|---|
| SSE | Single Redis pubsub shared across all clients (1 connection for N users) |
| Caching | Multi-layer: in-memory (L1) + Redis (L2) |
| Database | Connection pooling, indexed queries, batch resolution |
| Async | Full async/await throughout (DB, Redis, HTTP) |
| Provider | Pluggable Git provider abstraction |

### 9.6 Internationalization

| Language | Code | Status |
|---|---|---|
| English | `en` | ✅ Complete |
| Simplified Chinese | `zh-CN` | ✅ Complete |
| Traditional Chinese | `zh-TW` | ✅ Complete |

### 9.7 Timezone Handling

- Database storage: UTC (configurable via `USE_UTC_IN_DB`)
- Application timezone: Configurable (default `Asia/Shanghai`)
- All datetime conversions handled by `src/utils/timezone.py`

---

## 10. Deployment & Infrastructure

### 10.1 Docker Compose Services

| Service | Image/Build | Port | Purpose |
|---|---|---|---|
| `api` | Custom Dockerfile | 8000 | FastAPI application |
| `mysql` | MySQL 8.0 | 3306 | Primary database |
| `redis` | Redis 7 | 6379 | Cache + pub/sub |
| `prometheus` | prom/prometheus | 9090 | Metrics collection |
| `grafana` | grafana/grafana | 3000 | Dashboard visualization |
| `alertmanager` | prom/alertmanager | 9093 | Alert routing |
| `frontend` | Custom Dockerfile + nginx | 80/443 | Vue 3 SPA |

### 10.2 Environment Configuration

Key environment variable groups:
- `DATABASE_*`: MySQL connection (host, port, user, password, name)
- `REDIS_*`: Redis connection (host, port, password, db)
- `SECRET_KEY`: JWT signing key
- `BITBUCKET_*`: Bitbucket Server (URL, user, password, token/PAT, workspace)
- `GITHUB_ENTERPRISE_*`: GitHub Enterprise (URL, token)
- `PROMETHEUS_ENABLED`: Toggle metrics
- `RATE_LIMIT_*`: Rate limiting config
- `CACHE_TTL_*`: Cache TTL config
- `SMTP_*`: Email notifications
- `SLACK_*`: Slack notifications
- `LLM_*`: LLM proxy config
- `TIMEZONE`, `USE_UTC_IN_DB`: Timezone handling

### 10.3 Database Migrations

- Tool: Alembic
- Total migrations: 29 (as of current version)
- Command: `alembic upgrade head`
- Auto-generate: `alembic revision --autogenerate -m "description"`

### 10.4 Monitoring Stack

Standalone `monitoring/` directory with independent Docker Compose:
- Prometheus scrapes API at `http://api:8000/api/metrics` (10s interval)
- Grafana pre-configured with Prometheus datasource + code review dashboard
- AlertManager for notification routing

---

## 11. Glossary

| Term | Definition |
|---|---|
| **PR** | Pull Request — a proposal to merge changes into a code repository |
| **Review** | A code review of a pull request, stored as a record in PRLedger |
| **Assignment** | A reviewer-specific task linked to a review (who reviews, status) |
| **Score** | A quality rating (0–10) given by a reviewer for a review or file |
| **Git User** | A user identity synced from an external Git provider (Bitbucket/GitHub) |
| **Auth User** | A system login account with password and JWT authentication |
| **User Binding** | The 1:1 link between a Git user and an Auth user with the same username, established automatically or manually |
| **Project** | A code project identified by `project_key` (e.g., "PROJ-A") |
| **Repository** | A code repository within a project, identified by `repository_slug` |
| **App Name** | A virtual grouping label resolved via project registry |
| **Project Registry** | A mapping table: `(project_key, repository_slug)` → `app_name` |
| **RBAC** | Role-Based Access Control |
| **Delegation** | Temporary transfer of permissions from one user to another |
| **PAT** | Personal Access Token — a long-lived API authentication token |
| **Bitbucket PAT** | Personal Access Token for Bitbucket Server/Data Center used as Bearer auth (`BITBUCKET_SERVER_TOKEN`), preferred over Basic auth |
| **Idle Timeout** | Maximum session inactivity period (default 60 min); token refresh does not extend it |
| **SSE** | Server-Sent Events — a unidirectional real-time push technology |
| **SSEBroker** | Singleton service that multiplexes 1 Redis pubsub across all SSE clients |
| **Auto-Assignment Rule** | A priority-ordered rule for automatically assigning reviewers |
| **ID Obfuscation** | Encoding numeric IDs to opaque strings using hashids |
| **PageAgent** | AI-powered code review assistant integrated via LLM proxy |
| **Upsert** | Create-or-update operation based on composite key matching |
| **Soft Delete** | Marking a record as deleted without physical removal |

---

*End of Product Requirements Document*
