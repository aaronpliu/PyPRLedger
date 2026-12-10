# Email API provider — task plan

## 1. Configuration

- [x] 1.1 Add `SMTP_USE_TLS` and `SMTP_USE_SSL` to `Settings`; both already exist in `.env.example` and are currently dropped by `extra="ignore"`.
- [x] 1.2 Add `EMAIL_API_URL`, `EMAIL_API_TOKEN`, `EMAIL_API_MAIL_FROM`, `EMAIL_API_TIMEOUT_SECONDS`, `EMAIL_API_VERIFY_TLS`, `EMAIL_API_REQUESTED_BY`, and `EMAIL_TIMEOUT_SECONDS` to `Settings`.
- [x] 1.3 Update `.env.example` with the new fields in the same commit, including comments that SMTP takes priority over the HTTP API.
- [x] 1.4 Add tests for provider selection configuration defaults and explicit values.

## 2. Provider package

- [x] 2.1 Add `src/services/email/models.py` with `EmailAttachment` and `EmailMessage` models.
- [x] 2.2 Add `src/services/email/base.py` with the `EmailProvider` protocol and `EmailDeliveryError`.
- [x] 2.3 Add `src/services/email/api_provider.py` using `httpx.AsyncClient`, producing the exact documented `POST /generic/email` payload.
- [x] 2.4 Add `src/services/email/smtp_provider.py` using `aiosmtplib`, with STARTTLS / SSL / plain support and text + HTML alternatives.
- [x] 2.5 Add `src/services/email/factory.py` implementing SMTP-first, API-second, skip-if-none selection.
- [x] 2.6 Add bounded retry to the API provider for connection errors and `429/5xx`; no retry for `4xx` other than `429`.

## 3. Notification integration

- [x] 3.1 Add `EmailService.send(message)` as the single dispatch entry point.
- [x] 3.2 Resolve the email recipient from `User.email_address` when `NotificationCreate.channel == "email"`.
- [x] 3.3 Dispatch email from `NotificationService.create_notification()` in a background task, after the in-app row is created.
- [x] 3.4 Ensure email failure never changes the `create_notification` response or rolls back the in-app notification.
- [x] 3.5 Keep existing `channel="in_app"` call sites byte-for-byte unchanged.

## 4. Observability

- [x] 4.1 Add structured logs for provider selection, success, failure, and skip.
- [x] 4.2 Add metrics for send total, latency, and skipped sends; register them in `_init_metrics`.
- [x] 4.3 Ensure logs redact tokens, full recipient lists, bodies, and attachment content.

## 5. Tests

- [x] 5.1 Unit test SMTP-first selection when SMTP is configured.
- [x] 5.2 Unit test API selection when SMTP is absent and `EMAIL_API_URL` is set.
- [x] 5.3 Unit test skip behaviour when neither provider is configured.
- [x] 5.4 Unit test API payload fields, base64 HTML body, attachment mapping, and `requestedBy`.
- [x] 5.5 Unit test API retry and non-retry status classes with `httpx.MockTransport`.
- [x] 5.6 Unit test that notification creation still succeeds when email sending raises.
- [x] 5.7 Unit test that `channel="email"` resolves the user email address.

## 6. Documentation

- [x] 6.1 Update `docs/NOTIFICATION_EMAIL_CONFIGURATION.md` to describe SMTP-first and HTTP API fallback configuration.
- [x] 6.2 Document the third-party payload contract and the meaning of each `EMAIL_API_*` setting.
- [x] 6.3 Link this change from the notification gateway change so the future gateway knows the provider layer exists.

## 7. Verification

- [ ] 7.1 Run `ruff format --check` and `ruff check src tests`. Targeted checks on files in this change pass; full `ruff check src tests` currently reports 4 pre-existing errors in `src/services/aggregate_release_note_service.py` and `tests/test_aggregate_release_note_service.py`, untouched by this change.
- [x] 7.2 Run the full backend `pytest` suite.
- [x] 7.3 Confirm no new public API route was added.
- [x] 7.4 Confirm frontend tests are unaffected.
