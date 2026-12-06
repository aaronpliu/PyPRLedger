## Why

The project documents SMTP settings in `.env.example`, but no code sends email today. `NotificationService.create_notification()` only writes the in-app notification row, invalidates Redis cache, and publishes an SSE refresh. Every business call site still passes `channel="in_app"`.

The deployment target is an intranet. Operators may not have an SMTP relay, but they do have a third-party HTTP endpoint that accepts a generic email payload. We need a second delivery provider that can use that endpoint when SMTP is not configured, without changing every notification caller.

Today's concrete gaps:

| Observation | Where |
|---|---|
| SMTP settings exist but have no consumer | `.env.example:194-204`, `src/core/config.py:438-444` |
| `SMTP_USE_TLS` / `SMTP_USE_SSL` are documented but absent from `Settings`; `extra="ignore"` drops them silently | `.env.example:203-204`, `src/core/config.py:10-12` |
| No email sender exists in `src/` | no `aiosmtplib`, `EmailMessage`, or outbound email client usage |
| `httpx` is already available for the HTTP provider | `pyproject.toml` |

## What Changes

- Add an email provider abstraction with two concrete providers: SMTP and HTTP API.
- Select SMTP when SMTP is configured; otherwise select the HTTP API provider when its endpoint is configured; otherwise skip outbound email with a warning.
- Keep SMTP as the priority. Do **not** fall back from a failed SMTP send to HTTP API in this change, to avoid duplicate or conflicting delivery.
- Make the HTTP provider post the documented payload to `POST /generic/email`, including base64 HTML body, base64 attachments, and optional `requestedBy`.
- Wire email dispatch into `NotificationService.create_notification()` when `channel="email"`, resolving the target user's address from `User.email_address`.
- Add configuration for the HTTP endpoint, token, timeout, TLS verification, sender override, and audit label.
- Add unit tests with mocked transports for provider selection, payload shape, failure isolation, and no-provider behaviour.
- Correct the SMTP TLS settings drift and update the email configuration documentation.

## Capabilities

### New Capabilities

- `email-delivery`: how an outbound email is selected, encoded, and delivered through SMTP or the configured internal HTTP email API, including provider priority and failure isolation.

### Modified Capabilities

<!-- None: no capability under openspec/specs/ covers outbound email today. -->

## Impact

- **Configuration**: new `EMAIL_API_*` fields in `src/core/config.py` and `.env.example`; existing `SMTP_USE_TLS` / `SMTP_USE_SSL` added to `Settings`.
- **Dependencies**: add `aiosmtplib` for the SMTP provider; `httpx` is already present.
- **Services**: new provider package under `src/services/email/`; `NotificationService` gains a non-blocking email dispatch path for `channel="email"`.
- **Database**: no schema change. `Notification.channel` already accepts `email`.
- **API surface**: no new public endpoint. The API referenced by this change is the third-party email service the backend calls.
- **Metrics/logging**: counters for provider selection, success, failure, and skip; structured logs with recipient domain and notification type but no secrets or email bodies.
- **Documentation**: update `docs/NOTIFICATION_EMAIL_CONFIGURATION.md` so it describes the real behaviour.
