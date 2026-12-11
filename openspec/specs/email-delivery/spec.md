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
- **THEN** the notification row SHALL be created with `channel="in_app"`
- **AND** no outbound attempt SHALL be made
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

### Requirement: The gateway call is an administrator-edited document

The HTTP email call's URL, method, headers, JSON body and timeout MUST be stored as a system setting and MUST be editable at runtime. The environment MUST supply the defaults, the token a header placeholder reads, and the sender identity. A saved document MUST win field by field over the environment.

#### Scenario: A saved call document is used
- **WHEN** an administrator saves a document with a new url, method, headers and payload
- **THEN** subsequent deliveries SHALL use those values
- **AND** no code change or restart SHALL be required

#### Scenario: The saved document omits a field
- **WHEN** the saved document omits `url` or `timeout_seconds`
- **THEN** `EMAIL_API_URL` and `EMAIL_API_TIMEOUT_SECONDS` SHALL supply them
- **AND** the API response SHALL show the resolved value

#### Scenario: The saved document is removed
- **WHEN** the saved document is deleted
- **THEN** every field SHALL follow the environment again
- **AND** the deletion SHALL NOT write a copy of the current defaults

#### Scenario: A malformed document is saved
- **WHEN** the url is not http(s), the method is not POST/PUT/PATCH, a header name is unusable, a body placeholder is unknown or malformed, or the timeout is outside 1-60 seconds
- **THEN** the save SHALL be rejected
- **AND** the stored document SHALL be left untouched

#### Scenario: The token stays out of storage and responses
- **WHEN** a header contains `{{token}}`
- **THEN** its value SHALL be `EMAIL_API_TOKEN` at send time
- **AND** the token SHALL NOT appear in the stored document or any API response

### Requirement: The JSON body is filled from a closed placeholder set

The body MUST use only the documented placeholders. A value that is exactly one placeholder MUST keep the placeholder's native type; a placeholder embedded in a longer string MUST be substituted as text.

#### Scenario: A list-valued placeholder
- **WHEN** `Base64Attachments` is `{{attachments_json}}`
- **THEN** the posted value SHALL be a JSON array

#### Scenario: Message content cannot introduce a placeholder
- **WHEN** a notification's title or message contains placeholder syntax
- **THEN** it SHALL be sent as text
- **AND** SHALL NOT be expanded

### Requirement: Only a deliverable email is stored as email

When a notification requests email, the system MUST store it with `channel="email"` only if the type's email switch is enabled, the recipient has an address, and at least one provider is configured. Otherwise the notification MUST still be created and MUST be stored with `channel="in_app"`. All five supported notification types MUST request email.

#### Scenario: The type's email switch is off
- **WHEN** a `review_assigned` notification requests email and the switch is disabled
- **THEN** the notification SHALL be created with `channel="in_app"`
- **AND** no outbound email SHALL be attempted

#### Scenario: The recipient has no address
- **WHEN** the recipient has no usable address
- **THEN** the notification SHALL be stored with `channel="in_app"`

#### Scenario: No provider is configured
- **WHEN** neither SMTP nor the HTTP API is configured
- **THEN** the notification SHALL be stored with `channel="in_app"`
- **AND** no outbound attempt SHALL be made

#### Scenario: A deliverable email
- **WHEN** the switch is enabled, the recipient has an address, and a provider is configured
- **THEN** the notification SHALL be stored with `channel="email"`
- **AND** delivery SHALL remain asynchronous and SHALL NOT block the caller

### Requirement: Each scenario's email carries that scenario's facts

Every notification type MUST send a subject and message of its own, and MUST list the facts a reader acts on under the message, in both the HTML and the plain-text part. The admin test action MUST wait for the delivery attempt and report its outcome, because a background task that fails would otherwise leave the action claiming a delivery that never happened.

#### Scenario: Review assignment
- **WHEN** a reviewer is assigned to a pull request
- **THEN** the email SHALL name the pull request, project, repository and reviewer
- **AND** the same facts SHALL appear in the plain-text part

#### Scenario: Delegation expiry
- **WHEN** a delegation nears or passes its expiry
- **THEN** the email SHALL name the role, the counterparty and the expiry time

#### Scenario: The admin test action fails to deliver
- **WHEN** the provider rejects the message
- **THEN** the response SHALL report `email_status="failed"` with the provider's answer
- **AND** the notification SHALL still be created

#### Scenario: The admin test action cannot attempt delivery
- **WHEN** no provider is configured, the address is missing, or the type's switch is off
- **THEN** the response SHALL report `email_status="skipped"` with the reason
- **AND** the notification SHALL be stored with `channel="in_app"`
