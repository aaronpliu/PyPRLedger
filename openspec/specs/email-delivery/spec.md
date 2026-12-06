# Email Delivery

## Purpose

Define how PRLedger delivers outbound email through SMTP or an internal third-party HTTP email API, including provider priority, payload contract, failure isolation, and network safety.

## Requirements

### Requirement: SMTP takes priority over the HTTP email API

The system MUST select the SMTP provider when both `SMTP_HOST` and `EMAIL_FROM` are configured. The system MUST select the HTTP API provider only when SMTP is not configured and `EMAIL_API_URL` is configured. If neither is configured, the system MUST skip outbound email and log a warning.

#### Scenario: SMTP and API are both configured
- **WHEN** `SMTP_HOST`, `EMAIL_FROM`, and `EMAIL_API_URL` are set
- **THEN** the SMTP provider SHALL be selected
- **AND** the HTTP API SHALL NOT be called

#### Scenario: Only the API is configured
- **WHEN** `SMTP_HOST` is unset and `EMAIL_API_URL` is set
- **THEN** the HTTP API provider SHALL be selected

#### Scenario: No provider is configured
- **WHEN** neither SMTP nor the HTTP API is configured
- **THEN** outbound email SHALL be skipped
- **AND** the system SHALL log a warning
- **AND** no exception SHALL be raised to the caller

### Requirement: Failed SMTP delivery does not fall back to the API

The system MUST NOT retry the same email through the HTTP API after SMTP has been selected and failed.

#### Scenario: SMTP send fails
- **WHEN** the SMTP provider is selected and the send raises an error
- **THEN** the error SHALL be logged
- **AND** the HTTP API provider SHALL NOT be called

### Requirement: The HTTP provider posts the documented generic email contract

When the HTTP API provider is selected, the system MUST send a JSON POST body containing comma-separated recipients, a sender address, a subject, a base64 HTML body, `rawMailBodyFormat` equal to 1, `isMailBodyHtml` equal to true, a `Base64Attachments` array, and an optional `requestedBy` label.

#### Scenario: HTML email without attachments
- **WHEN** an email is sent through the HTTP API with no attachments
- **THEN** `recipientList` SHALL contain recipients separated by commas
- **AND** `mailBody` SHALL be the standard base64 encoding of the UTF-8 HTML body
- **AND** `rawMailBodyFormat` SHALL be `1`
- **AND** `isMailBodyHtml` SHALL be `true`
- **AND** `Base64Attachments` SHALL be an empty array

#### Scenario: Email with attachments
- **WHEN** an email is sent through the HTTP API with attachments
- **THEN** each attachment SHALL be represented by `filename` and `content`
- **AND** each `content` value SHALL be the supplied base64 content
- **AND** the provider SHALL NOT re-encode attachment content

#### Scenario: Sender override
- **WHEN** `EMAIL_API_MAIL_FROM` is configured
- **THEN** `mailFrom` SHALL use that value
- **OTHERWISE** `mailFrom` SHALL use `EMAIL_FROM`

### Requirement: Email delivery failures are isolated from notification creation

Creating a notification MUST succeed even when outbound email delivery fails, because the in-app notification is the durable floor of the notification system.

#### Scenario: API endpoint is unreachable
- **WHEN** a notification with `channel="email"` is created and the API endpoint is unreachable
- **THEN** the in-app notification row SHALL still be created
- **AND** the API response SHALL still be successful
- **AND** the failure SHALL be logged without exposing tokens or message content

#### Scenario: Email provider is skipped
- **WHEN** a notification with `channel="email"` is created and no provider is configured
- **THEN** the in-app notification row SHALL still be created
- **AND** a skip warning SHALL be logged

### Requirement: HTTP calls are bounded and safe

The HTTP API provider MUST use a configured timeout, MUST NOT follow redirects, and MUST verify TLS by default. It MAY retry connection errors and `429/5xx` responses a bounded number of times, and MUST NOT retry other `4xx` responses.

#### Scenario: Endpoint returns 500
- **WHEN** the API responds with HTTP 500
- **THEN** the provider MAY retry within the configured bound
- **AND** the final failure SHALL be logged with the status code

#### Scenario: Endpoint returns 400
- **WHEN** the API responds with HTTP 400
- **THEN** the provider SHALL NOT retry
- **AND** the failure SHALL be logged with the status code

#### Scenario: Endpoint redirects
- **WHEN** the API responds with a redirect
- **THEN** the provider SHALL treat it as a failed delivery
- **AND** SHALL NOT follow the redirect
