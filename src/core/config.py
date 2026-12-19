from functools import lru_cache

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration class"""

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Basic project information
    PROJECT_NAME: str = "Pull Request Code Review Result Storage System"
    API_V1_STR: str = "/api/v1"

    # Environment configuration
    ENV: str = Field(default="development")
    DEBUG: bool = Field(default=False)
    LOG_LEVEL: str = Field(default="INFO")

    # Timezone configuration
    TIMEZONE: str = Field(
        default="Asia/Shanghai", description="Application timezone (e.g., Asia/Shanghai, UTC)"
    )
    USE_UTC_IN_DB: bool = Field(
        default=False,
        description="Store datetime in UTC in database. Set to False when MySQL is configured with local timezone (e.g., +08:00)",
    )

    # Database configuration
    DATABASE_HOST: str = Field(default="localhost")
    DATABASE_PORT: int = Field(default=3306)
    DATABASE_USER: str = Field(default="root")
    DATABASE_PASSWORD: str = Field(default="")
    DATABASE_NAME: str = Field(default="code_review")
    DATABASE_POOL_SIZE: int = Field(default=20)
    DATABASE_MAX_OVERFLOW: int = Field(default=10)
    DATABASE_POOL_TIMEOUT: int = Field(default=30)
    DATABASE_POOL_RECYCLE: int = Field(default=60)

    # LLM Proxy configuration (fallback defaults, system_settings takes precedence)
    LLM_PROXY_ENABLED: bool = Field(default=False)
    LLM_DEFAULT_MODEL: str = Field(default="")
    LLM_DEFAULT_BASE_URL: str = Field(default="")
    LLM_DEFAULT_API_KEY: str = Field(default="")
    LLM_REQUEST_TIMEOUT_SECONDS: int = Field(
        default=120,
        description=(
            "How long one call to the LLM provider may take. A model served on site "
            "writes its answer for a whole release more slowly than a hosted one, and "
            "the release note summarizer waits for that answer inside the request the "
            "reader is waiting on - so this is the number the caller's own timeout has "
            "to be longer than, and an operator knows their own model."
        ),
    )

    @property
    def database_url(self) -> str:
        """Get database connection URL"""
        return f"mysql+aiomysql://{self.DATABASE_USER}:{self.DATABASE_PASSWORD}@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"

    # Redis configuration
    REDIS_HOST: str = Field(default="localhost")
    REDIS_PORT: int = Field(default=6379)
    REDIS_PASSWORD: str | None = Field(default=None)
    REDIS_DB: int = Field(default=0)
    REDIS_MAX_CONNECTIONS: int = Field(default=100)
    REDIS_PUBSUB_MAX_CONNECTIONS: int = Field(
        default=10,
        description="Pubsub pool for SSE broker — only needs 1 connection (shared across all clients)",
    )

    @property
    def redis_url(self) -> str:
        """Get Redis connection URL"""
        password_part = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{password_part}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # Redis cache TTL settings (seconds)
    CACHE_TTL_REVIEWS: int = Field(default=3600)
    CACHE_TTL_PROJECTS: int = Field(default=21600)
    CACHE_TTL_USERS: int = Field(default=43200)
    CACHE_TTL_STATS: int = Field(default=3600)
    CACHE_TTL_RELEASE_DIFF: int = Field(
        default=300, description="Cache TTL (seconds) for release diff / commit check results"
    )
    CACHE_TTL_RELEASE_REFS: int = Field(
        default=60,
        description=(
            "Cache TTL (seconds) for the release ref (tag / branch) suggestions. Kept short "
            "because tags are created on the git side at any time; an explicit refresh "
            "(refresh=true) always bypasses the cache."
        ),
    )
    RELEASE_REFS_MAX_LIMIT: int = Field(
        default=2000,
        description=(
            "Most refs one listing may carry, per kind (tags, branches). A ref picker has to "
            "search a complete list to be able to offer every release, so the provider is "
            "paged to its own last page rather than to a small page: this is the safety "
            "ceiling for a repository holding thousands of tags, and a response that reaches "
            "it reports the repository's own count so the UI can say the list was cut."
        ),
    )

    CACHE_TTL_DEPENDENCY_GRAPH: int = Field(
        default=3600,
        description=(
            "Cache TTL (seconds) for a consolidated dependency graph. The graph of one ref "
            "only moves when the dependency database is rebuilt for that ref."
        ),
    )

    # Dependency database - the system of record for what an application shipped
    APP_DIFF_MAX_PACKAGE_COMPARISONS: int = Field(
        default=6,
        description=(
            "Most dependency comparisons one adjacent pair of releases carries in the first "
            "response. Each one asks the git provider for the commits between two versions of "
            "a package, and a release that moved thirty of them would make thirty of those "
            "calls before the page could be drawn. So a pair answers with its first few - the "
            "downgrades first - and reports the rest as not compared *yet*, which the page "
            "asks for afterwards in batches (POST /release/apps/diff/packages)."
        ),
    )
    APP_DIFF_MAX_TOTAL_PACKAGE_COMPARISONS: int = Field(
        default=90,
        description=(
            "Most dependency comparisons one App Diff page runs automatically: the ones the "
            "first response carries plus the ones the page asks for afterwards. Past it the "
            "remaining packages stay uncompared until a reader asks for them explicitly, so a "
            "comparison of several releases cannot become an unbounded run of provider calls. "
            "The allowance left rides along with the response, so the page knows when to stop."
        ),
    )
    APP_DIFF_PACKAGE_COMPARISONS_CEILING: int = Field(
        default=50,
        description=(
            "Most comparisons one adjacent pair may be asked to carry, however deep a request "
            "asks to read. The two settings above are the defaults a request that asks for "
            "nothing gets; this is the most one that asks for everything gets, because those "
            "numbers decide how many provider calls a page makes. A request above the ceiling "
            "is answered with the ceiling rather than refused - it is a performance dial, not "
            "a correctness one - and the effective numbers ride back with the response."
        ),
    )
    APP_DIFF_PAGE_COMPARISONS_CEILING: int = Field(
        default=300,
        description=(
            "Most comparisons one App Diff page may be asked to run in total. The per-pair "
            "ceiling bounds one pair; this bounds the page, which is what a deeper reading "
            "actually spends - three releases are two pairs, each of them with dozens of "
            "packages. Same rule: over it is answered with the ceiling, never an error."
        ),
    )
    APP_DIFF_PACKAGE_COMPARISON_BATCH_SIZE: int = Field(
        default=8,
        description=(
            "How many deferred package comparisons the page is told to ask for at a time. It "
            "rides back with the response, so the batches a page reads are paced by this "
            "setting rather than by a number compiled into the page."
        ),
    )
    DEPENDENCY_API_BASE_URL: str = Field(
        default="", description="Base URL of the dependency database API"
    )
    DEPENDENCY_API_TOKEN: str = Field(
        default="", description="Bearer token for the dependency database API"
    )
    DEPENDENCY_API_MOCK: bool = Field(
        default=True,
        description=(
            "Answer from canned dependency data instead of calling the database. Point "
            "DEPENDENCY_API_BASE_URL at the real service and turn this off to switch over."
        ),
    )
    DEPENDENCY_API_RELEASE_PATH: str = Field(
        default="/appBuildDependencies",
        description=(
            "Path returning one application ref: the modules it declared with their "
            "exact versions, and what every package the database knows declared for its own"
        ),
    )

    # Security configuration
    SECRET_KEY: str = Field(default="development-secret-key-change-in-production")
    ALGORITHM: str = "HS256"
    SSE_ALLOW_TOKEN_QUERY: bool = Field(
        default=False,
        description=(
            "Accept ?token=<JWT> on the SSE stream for clients that cannot use "
            "the ticket flow. Off by default: a token in the URL is written to "
            "browser history and proxy access logs."
        ),
    )
    WEBHOOK_SHARED_SECRET: str = Field(
        default="",
        description=(
            "Shared secret git providers use to sign review write requests "
            "(X-Webhook-Signature over 'timestamp.body'). When empty, write "
            "endpoints require a user token instead of a signature."
        ),
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30)
    REFRESH_TOKEN_IDLE_TIMEOUT_MINUTES: int = Field(default=60)
    ACCESS_TOKEN_REFRESH_THRESHOLD_SECONDS: int = Field(default=60)
    LOGIN_MAX_FAILED_ATTEMPTS: int = Field(
        default=5,
        description=(
            "Consecutive failed logins for one username before it is locked. "
            "Counted in Redis, so it survives across API workers."
        ),
    )
    LOGIN_LOCKOUT_MINUTES: int = Field(
        default=15,
        description="How long a locked username stays blocked after too many failed logins.",
    )
    INITIAL_ADMIN_USERNAME: str = Field(
        default="",
        description=(
            "Optional bootstrap system_admin username. When set together with "
            "INITIAL_ADMIN_PASSWORD and no system_admin exists, startup creates "
            "the account and forces a password change on first login."
        ),
    )
    INITIAL_ADMIN_PASSWORD: str = Field(
        default="",
        description=(
            "Bootstrap password for INITIAL_ADMIN_USERNAME. Must satisfy the "
            "password policy (8+ chars, uppercase, lowercase, number, special symbol)."
        ),
    )
    INITIAL_ADMIN_EMAIL: str = Field(
        default="",
        description="Optional email address for the environment-initialized system_admin.",
    )

    # CORS configuration
    BACKEND_CORS_ORIGINS: str = Field(
        default="http://localhost:63342,http://127.0.0.1:63342",  # Allow JetBrains IDE preview and development origins
    )

    @computed_field
    @property
    def backend_cors_origins_list(self) -> list[str]:
        """Parse CORS origins from comma-separated string to list"""
        if isinstance(self.BACKEND_CORS_ORIGINS, str):
            # Handle wildcard for development
            if self.BACKEND_CORS_ORIGINS == "*":
                return ["*"]
            return [origin.strip() for origin in self.BACKEND_CORS_ORIGINS.split(",")]
        # Fallback: should not happen given the field type, but handle gracefully
        return []

    # API rate limiting configuration
    RATE_LIMIT_ENABLED: bool = Field(default=True)
    RATE_LIMIT_MAX_REQUESTS: int = Field(default=1000)
    RATE_LIMIT_PERIOD_SECONDS: int = Field(default=60)

    # Concurrency control configuration
    MAX_CONCURRENT_OPERATIONS: int = Field(default=1000)
    DB_QUERY_TIMEOUT: int = Field(default=30)

    # Prometheus monitoring configuration
    PROMETHEUS_ENABLED: bool = Field(default=True)
    PROMETHEUS_METRICS_PATH: str = Field(default="/api/metrics")

    # Distributed tracing (OpenTelemetry). Opt-in: with OTEL_ENABLED=false the
    # app starts exactly as before; when true, spans export over OTLP and the
    # monitoring extra must be installed (src.core.tracing degrades to a
    # warning when the packages are missing).
    OTEL_ENABLED: bool = Field(default=False)
    OTEL_SERVICE_NAME: str = Field(default="prledger-backend")
    OTEL_EXPORTER_OTLP_ENDPOINT: str = Field(
        default="http://localhost:4318/v1/traces",
        description="OTLP/HTTP spans endpoint (the Jaeger all-in-one collects on 4318)",
    )

    # Pagination defaults
    DEFAULT_PAGE_SIZE: int = Field(default=20)
    MAX_PAGE_SIZE: int = Field(default=100)

    # Git configuration
    GIT_MAX_DIFF_SIZE: int = Field(default=1048576)
    GIT_MAX_FILES_IN_PR: int = Field(default=100)

    # Code review configuration
    REVIEW_MIN_SCORE: int = Field(default=0)
    REVIEW_MAX_SCORE: int = Field(default=10)

    # Bitbucket API configuration
    BITBUCKET_SERVER_URL: str = Field(
        default="http://localhost:7990", description="Bitbucket Server/Data Center base URL"
    )
    BITBUCKET_SERVER_USER: str | None = Field(
        default=None,
        description="Bitbucket Server/Data Center username for Basic authentication",
    )
    BITBUCKET_SERVER_PASSWORD: str | None = Field(
        default=None,
        description=(
            "Bitbucket Server/Data Center password or app password for Basic authentication"
        ),
    )
    BITBUCKET_SERVER_TOKEN: str | None = Field(
        default=None,
        description=(
            "Bitbucket Server/Data Center Personal Access Token (PAT). When set, it is "
            "preferred over BITBUCKET_SERVER_USER/BITBUCKET_SERVER_PASSWORD and sent as a "
            "Bearer token. PATs exist on Server/Data Center only, not on Cloud."
        ),
    )
    BITBUCKET_CLOUD_API_URL: str = Field(
        default="https://api.bitbucket.org/2.0",
        description="Bitbucket Cloud (bitbucket.org) REST API 2.0 base URL",
    )
    BITBUCKET_CLOUD_TOKEN: str | None = Field(
        default=None,
        description=(
            "Bitbucket Cloud access token (OAuth2 / workspace access token). When set it "
            "is sent as a Bearer token, otherwise BITBUCKET_CLOUD_USER + app password "
            "(Basic auth) is used."
        ),
    )
    BITBUCKET_CLOUD_USER: str | None = Field(
        default=None,
        description=(
            "Bitbucket Cloud username (Atlassian account). Falls back to "
            "BITBUCKET_SERVER_USER when unset - set it explicitly to use Server and Cloud "
            "side by side."
        ),
    )
    BITBUCKET_CLOUD_APP_PASSWORD: str | None = Field(
        default=None,
        description=(
            "Bitbucket Cloud app password. Falls back to BITBUCKET_SERVER_PASSWORD when "
            "unset - set it explicitly to use Server and Cloud side by side."
        ),
    )
    BITBUCKET_CLOUD_WORKSPACES: str = Field(
        default="",
        description=(
            "Comma separated Bitbucket Cloud workspaces offered as suggestions in the UI. "
            "Used together with the workspaces discovered through the API and the ones "
            "already stored locally."
        ),
    )

    # GitHub Enterprise API configuration
    GITHUB_ENTERPRISE_URL: str | None = Field(
        default=None,
        description="GitHub Enterprise base URL (e.g., https://github.example.com)",
    )
    GITHUB_ENTERPRISE_TOKEN: str | None = Field(
        default=None,
        description="GitHub Enterprise personal access token or app token",
    )

    # Confluence sync configuration
    #
    # Publishing a release can also write it to Confluence as a page. The whole
    # integration is an addition rather than a dependency: with the base URL or
    # the credentials unset, nothing is configured and no code path reaches
    # Confluence, so the release flow behaves exactly as it did before. The
    # enabled flag is a second gate, so the sync can be switched off without
    # clearing the credentials.
    #
    # The names carry the edition, as the Bitbucket ones do: this client speaks the
    # Server/Data Center API, so everything it reads is CONFLUENCE_SERVER_*. A Cloud
    # edition would be a CONFLUENCE_CLOUD_* sibling of these rather than a change
    # to them.
    CONFLUENCE_SERVER_BASE_URL: str | None = Field(
        default=None,
        description="Confluence Server/Data Center base URL (e.g., https://confluence.example.com)",
    )
    CONFLUENCE_SERVER_TOKEN: str | None = Field(
        default=None,
        description=(
            "Confluence Server/Data Center Personal Access Token (7.9+). When set it is "
            "preferred over CONFLUENCE_SERVER_USERNAME/CONFLUENCE_SERVER_PASSWORD and sent "
            "as a Bearer token. PATs exist on Server/Data Center only, not on Cloud."
        ),
    )
    CONFLUENCE_SERVER_USERNAME: str | None = Field(
        default=None,
        description="Confluence Server/Data Center username for Basic authentication",
    )
    CONFLUENCE_SERVER_PASSWORD: str | None = Field(
        default=None,
        description="Confluence Server/Data Center password for Basic authentication",
    )
    CONFLUENCE_SERVER_SPACE_KEY: str | None = Field(
        default=None, description="Space key the release pages are written to"
    )
    CONFLUENCE_SERVER_PARENT_PAGE_ID: str | None = Field(
        default=None,
        description=(
            "Optional id of the page the release pages are created under. Without it "
            "they are created at the root of the space."
        ),
    )
    CONFLUENCE_SERVER_SYNC_ENABLED: bool = Field(
        default=False,
        description=(
            "Whether publishing a release also writes it to Confluence. Off by default: "
            "the release flow must not depend on a third party system being reachable."
        ),
    )
    CONFLUENCE_SERVER_VERIFY_SSL: bool = Field(
        default=True,
        description=(
            "Whether to verify the Confluence TLS certificate. Enterprise instances "
            "often sit behind an internal CA, which is why this can be turned off."
        ),
    )
    CONFLUENCE_SERVER_TIMEOUT_SECONDS: float = Field(
        default=15.0, description="Timeout for a single Confluence request"
    )

    OUTBOUND_TLS_VERIFY: bool = Field(
        default=True,
        description=(
            "Verify TLS certificates on outbound calls to git providers and the "
            "dependency API. Turn it off only for on-premise servers that serve a "
            "self-signed certificate; leaving it off exposes tokens to interception."
        ),
    )

    # Review status constants
    REVIEW_STATUS_OPEN: str = "open"
    REVIEW_STATUS_MERGED: str = "merged"
    REVIEW_STATUS_CLOSED: str = "closed"
    REVIEW_STATUS_DRAFT: str = "draft"

    @property
    def review_statuses(self) -> list[str]:
        """All valid review statuses"""
        return [
            self.REVIEW_STATUS_OPEN,
            self.REVIEW_STATUS_MERGED,
            self.REVIEW_STATUS_CLOSED,
            self.REVIEW_STATUS_DRAFT,
        ]

    # Task processing configuration
    TASK_QUEUE_ENABLED: bool = Field(default=True)
    MAX_RETRIES: int = Field(default=3)

    # Notification configuration
    NOTIFICATION_RETENTION_DAYS: int = Field(default=30)
    NOTIFICATION_DIGEST_ENABLED: bool = Field(default=True)
    NOTIFICATION_DIGEST_FREQUENCY: str = Field(default="daily")
    NOTIFICATION_MAX_PER_DAY: int = Field(default=100)

    # Email configuration
    SMTP_HOST: str | None = Field(default=None)
    SMTP_PORT: int = Field(default=587)
    SMTP_USERNAME: str | None = Field(default=None)
    SMTP_PASSWORD: str | None = Field(default=None)
    SMTP_USE_TLS: bool = Field(default=True)
    SMTP_USE_SSL: bool = Field(default=False)
    EMAIL_FROM: str | None = Field(default=None)
    EMAIL_FROM_NAME: str = Field(default="PyPRLedger Notifications")
    EMAIL_TIMEOUT_SECONDS: float = Field(default=10.0, gt=0)
    EMAIL_API_URL: str | None = Field(default=None)
    EMAIL_API_TOKEN: str | None = Field(default=None)
    EMAIL_API_MAIL_FROM: str | None = Field(default=None)
    EMAIL_API_TIMEOUT_SECONDS: float = Field(default=10.0, gt=0)
    EMAIL_API_VERIFY_TLS: bool = Field(default=True)
    EMAIL_API_REQUESTED_BY: str = Field(default="PyPRLedger")

    # Slack integration (optional)
    SLACK_WEBHOOK_URL: str | None = Field(default=None)
    SLACK_ENABLED: bool = Field(default=False)

    # JIRA integration - release notes link the ticket keys found in commit messages
    JIRA_BASE_URL: str | None = Field(
        default=None,
        description=(
            "Base URL of the JIRA instance, e.g. https://your-domain.atlassian.net (no "
            "trailing slash needed). Ticket keys in generated release notes then link to "
            "{JIRA_BASE_URL}/browse/{KEY-123}. Leave empty to keep them as plain text."
        ),
    )
    JIRA_PROJECT_KEYS: str = Field(
        default="",
        description=(
            "Optional comma separated allowlist of JIRA project keys to link, e.g. "
            "'PRL,AI'. Empty links every PROJECT-123 shaped key of a commit message."
        ),
    )

    # Avatar upload configuration
    AVATAR_UPLOAD_DIR: str = Field(default="uploads/avatars")
    MAX_AVATAR_SIZE: int = Field(default=5 * 1024 * 1024)  # 5MB
    ALLOWED_AVATAR_TYPES: set = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    AVATAR_BASE_URL: str = Field(default="/api/v1/users/avatars")

    # ID obfuscation configuration
    ID_OBFUSCATOR_SALT: str = Field(
        default="change-me-in-production",
        description="Secret salt for hashids ID obfuscation. Must be set to a unique random value in production.",
    )

    # API Documentation visibility configuration
    ENABLE_API_DOCS: bool = Field(
        default=True,
        description="Enable API documentation in development. Always disabled in production for security.",
    )

    @model_validator(mode="after")
    def validate_production_hardening(self) -> "Settings":
        """Refuse to start a production instance that still carries dev defaults.

        A known SECRET_KEY lets anyone forge a JWT for any user, and a wildcard
        CORS origin with credentials allows every site to call the API on the
        reader's behalf. Failing fast beats a log line nobody reads.
        """
        if self.ENV.strip().lower() != "production":
            return self

        problems: list[str] = []
        if (
            self.SECRET_KEY == "development-secret-key-change-in-production"
            or len(self.SECRET_KEY) < 32
        ):
            problems.append("SECRET_KEY must be a unique random value of at least 32 characters")
        if "*" in self.backend_cors_origins_list:
            problems.append(
                "BACKEND_CORS_ORIGINS must not contain '*' when credentials are allowed"
            )
        if self.DEBUG:
            problems.append("DEBUG must be False")
        if self.ID_OBFUSCATOR_SALT == "change-me-in-production":
            problems.append("ID_OBFUSCATOR_SALT must be a unique random value")

        if problems:
            raise ValueError(
                "Insecure production configuration - refusing to start:\n  - "
                + "\n  - ".join(problems)
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Get singleton configuration instance"""
    return Settings()


settings = get_settings()
