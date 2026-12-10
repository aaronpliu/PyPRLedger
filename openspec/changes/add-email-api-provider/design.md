## Context

Email is currently configuration without implementation. `.env.example` documents SMTP, but `src/core/config.py` declares only the fields consumed by nothing, and `NotificationService.create_notification()` never sends anything beyond the in-app row. `SMTP_USE_TLS` / `SMTP_USE_SSL` are in `.env.example` but not in `Settings`, so Pydantic drops them silently.

The deployment often sits inside an intranet where SMTP may be unavailable. A third-party email API is reachable instead. The API accepts a flat JSON body with comma-separated recipients, a base64 HTML body, and base64 attachments. The change must support that API without forcing every notification caller to know which provider is active.

## Goals / Non-Goals

**Goals:**

- Give the backend a single, testable email sending abstraction.
- Use SMTP when configured, otherwise use the HTTP API when configured.
- Keep existing in-app notification behaviour unchanged.
- Make email failures non-fatal to the request that raised the notification.
- Produce a payload matching the documented third-party contract exactly.
- Keep secrets and message content out of logs and error reports.

**Non-Goals:**

- Building the full notification gateway/outbox from `add-notification-gateway`.
- Adding a public endpoint that lets arbitrary callers send arbitrary email.
- Automatic fallback after a failed SMTP send.
- Admin UI for editing email endpoints.
- HTML template authoring beyond converting the existing notification title/message into a simple HTML body.

## Decisions

### D1 - Provider selection is configuration-driven

Provider selection lives in one factory:

```text
if SMTP_HOST is set and EMAIL_FROM is set:
    SMTP provider
elif EMAIL_API_URL is set:
    HTTP API provider
else:
    no provider
```

SMTP requires `SMTP_HOST` and `EMAIL_FROM`. Credentials are optional because internal relays may allow unauthenticated submission. The API provider requires `EMAIL_API_URL`; a token is optional because the endpoint may be protected by network policy instead.

If no provider is configured, the service logs a warning and returns a skipped result. It does not raise and it does not pretend delivery succeeded.

### D2 - No fallback on SMTP failure

If SMTP is configured and fails, the send fails. The HTTP provider is not tried as a fallback. This avoids duplicate delivery when SMTP accepted the message but the response was lost, and it keeps failure diagnosis unambiguous.

A later change may add configurable fallback semantics with idempotency keys.

### D3 - HTTP payload matches the third-party contract

The API provider sends:

```json
{
  "recipientList": "a@x.com,b@y.com",
  "mailFrom": "no_reply@x.com",
  "subject": "...",
  "mailBody": "<base64 HTML>",
  "rawMailBodyFormat": 1,
  "isMailBodyHtml": true,
  "Base64Attachments": [
    { "filename": "...", "content": "<base64>" }
  ],
  "requestedBy": "..."
}
```

Rules:

- `recipientList` is comma-separated with no spaces added.
- `mailFrom` uses `EMAIL_API_MAIL_FROM` when set, otherwise `EMAIL_FROM`.
- `mailBody` is standard base64 of UTF-8 HTML.
- Attachment `content` is supplied as base64 by the caller; the provider does not re-encode it.
- `rawMailBodyFormat` is always `1`.
- `isMailBodyHtml` is always `true`.
- `requestedBy` uses `EMAIL_API_REQUESTED_BY` when set.

### D4 - SMTP provider uses `aiosmtplib`

The SMTP provider builds a MIME message with a plain-text alternative and HTML body. It supports:

- STARTTLS when `SMTP_USE_TLS=True`
- implicit SSL when `SMTP_USE_SSL=True`
- optional username/password authentication
- timeout from `EMAIL_TIMEOUT_SECONDS`

`aiosmtplib` is added as a direct dependency.

### D5 - Notification service integration is narrow

`NotificationService.create_notification()` keeps its existing in-app write first. When `notification_data.channel == "email"`, it resolves the target `User` by username, reads `email_address`, builds an email message from `title` and `message`, and dispatches through the provider.

Dispatch happens in a background task so a slow external API never delays the request. The in-app row and response are unaffected by email delivery failure.

External recipients and subscriptions remain out of scope; they belong to the notification gateway change.

### D6 - Failure isolation and observability

Provider errors are caught and logged with structured `extra` fields: provider, notification type, recipient domain, and bounded error text. No token, email address list body, base64 body, or attachment content is logged.

Metrics are added for:

- `email_send_total{provider,status}`
- `email_send_latency_seconds{provider}`
- `email_send_skipped_total`

Metrics are registered in the existing `_init_metrics` path to avoid duplicate Prometheus registration.

### D7 - HTTP safety

The API provider uses `httpx.AsyncClient` with:

- configurable timeout
- redirect following disabled
- TLS verification on by default
- bounded retry for connection errors and `429/5xx`
- no response body logging beyond a short status excerpt

The URL is operator-configured environment data, not user input.

## Risks / Trade-offs

- **Background task lifetime**: a process restart can lose an in-flight send. This is acceptable for this small change; durable outbox is the larger gateway change.
- **SMTP dependency**: adding `aiosmtplib` increases the dependency surface, but is required for real SMTP priority.
- **No fallback on SMTP failure**: deliberate, to avoid duplicate mail. Operators must configure only one path at a time.
- **Simple HTML body**: sufficient for notification messages, not a full templating system.
