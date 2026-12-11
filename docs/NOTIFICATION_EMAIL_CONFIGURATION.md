# Notification & Email Configuration Guide

This guide explains how to configure the notification system and email delivery for PyPRLedger.

---

## 📋 Overview

The notification system supports multiple delivery channels:
- ✅ **In-App Notifications** (default, always enabled)
- 📧 **Email Notifications** (SMTP first, otherwise an internal HTTP email API)
- 💬 **Slack Notifications** (planned; no sender is implemented yet)

---

## ⚙️ Configuration Settings

All settings are configured in your `.env` file. Copy from `.env.example` and customize.

### **1. Notification Settings**

```bash
# How long to keep notifications before auto-deletion (days)
NOTIFICATION_RETENTION_DAYS=30

# Enable/disable daily digest emails (future feature)
NOTIFICATION_DIGEST_ENABLED=True

# Digest frequency: daily, weekly, monthly
NOTIFICATION_DIGEST_FREQUENCY=daily

# Maximum notifications per user per day (rate limiting)
NOTIFICATION_MAX_PER_DAY=100
```

**Recommendations**:
- `NOTIFICATION_RETENTION_DAYS`: 30 days is good for most systems
- `NOTIFICATION_MAX_PER_DAY`: Adjust based on your team size and activity
  - Small team (5-10): 50-100
  - Medium team (10-50): 100-200
  - Large team (50+): 200-500

---

### **2. Email (SMTP) Configuration**

To enable email notifications, configure your SMTP server:

```bash
# SMTP Server Settings
SMTP_HOST=smtp.gmail.com          # Your SMTP server hostname
SMTP_PORT=587                     # Port (587 for TLS, 465 for SSL)
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password   # Use app password, not regular password
EMAIL_FROM=noreply@yourdomain.com
EMAIL_FROM_NAME=PyPRLedger Notifications

# Security Settings
SMTP_USE_TLS=True                 # Use TLS encryption (recommended)
SMTP_USE_SSL=False                # Use SSL instead of TLS (alternative)
EMAIL_TIMEOUT_SECONDS=10           # SMTP send timeout
```

SMTP takes priority. When `SMTP_HOST` and `EMAIL_FROM` are both set, the HTTP API below is ignored.

#### **Common SMTP Providers**

**Gmail**:
```bash
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USE_TLS=True
SMTP_USE_SSL=False
```
⚠️ **Important**: You must use an [App Password](https://myaccount.google.com/apppasswords), not your regular password.

**Outlook/Office 365**:
```bash
SMTP_HOST=smtp.office365.com
SMTP_PORT=587
SMTP_USE_TLS=True
SMTP_USE_SSL=False
```

**AWS SES**:
```bash
SMTP_HOST=email-smtp.us-east-1.amazonaws.com
SMTP_PORT=587
SMTP_USE_TLS=True
SMTP_USE_SSL=False
```

**SendGrid**:
```bash
SMTP_HOST=smtp.sendgrid.net
SMTP_PORT=587
SMTP_USERNAME=apikey              # Literally "apikey"
SMTP_PASSWORD=your_sendgrid_api_key
SMTP_USE_TLS=True
SMTP_USE_SSL=False
```

**Custom SMTP Server**:
```bash
SMTP_HOST=mail.yourcompany.com
SMTP_PORT=587
SMTP_USERNAME=notifications@yourcompany.com
SMTP_PASSWORD=your_password
SMTP_USE_TLS=True
SMTP_USE_SSL=False
```

---

### **3. Slack Integration** (planned, not implemented)

No Slack sender exists yet, so the settings in this section are reserved and
deliver nothing. The steps below are the intended setup, kept for when the
sender lands.

To enable Slack notifications, create a webhook:

```bash
# Slack Webhook URL (from Slack Incoming Webhooks app)
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR_SLACK_WEBHOOK_URL

# Enable/disable Slack notifications
SLACK_ENABLED=True
```

#### **Setup Steps**:

1. **Create Incoming Webhook**:
   - Go to [Slack API Apps](https://api.slack.com/apps)
   - Click "Create New App" → "From scratch"
   - Name it "PyPRLedger Notifications"
   - Select your workspace

2. **Activate Incoming Webhooks**:
   - Go to "Incoming Webhooks" in sidebar
   - Toggle "Activate Incoming Webhooks" to On
   - Click "Add New Webhook to Workspace"
   - Select the channel where notifications should go
   - Copy the webhook URL

3. **Configure in .env**:
   ```bash
   SLACK_WEBHOOK_URL=<paste the URL here>
   SLACK_ENABLED=True
   ```

---

### **3. HTTP Email API Configuration**

When SMTP is not configured, PyPRLedger can send email through an internal third-party API. Configure:

```bash
EMAIL_API_URL=https://mail-gateway.internal/generic/email
EMAIL_API_TOKEN=optional-bearer-token
EMAIL_API_MAIL_FROM=no_reply@x.com
EMAIL_API_TIMEOUT_SECONDS=10
EMAIL_API_VERIFY_TLS=True
EMAIL_API_REQUESTED_BY=PyPRLedger
```

The variables above are the **defaults and the secret**. The call itself is a
system setting, because the gateway is third-party: its address, its method, its
auth header and its field names change on its own schedule, and following that
change should be an edit rather than a release.

A fresh installation makes exactly the call earlier versions hardcoded:

```json
{
  "url": "https://mail-gateway.internal/generic/email",
  "method": "POST",
  "headers": {
    "Content-Type": "application/json",
    "Authorization": "Bearer {{token}}"
  },
  "payload": {
    "recipientList": "{{to}}",
    "mailFrom": "{{from}}",
    "subject": "{{subject}}",
    "mailBody": "{{html_base64}}",
    "rawMailBodyFormat": 1,
    "isMailBodyHtml": true,
    "Base64Attachments": "{{attachments_json}}",
    "requestedBy": "{{requested_by}}"
  },
  "timeout_seconds": 10
}
```

Edit it in Administration → System Settings → Notification Preferences → Email
delivery, or through `GET/PUT /api/v1/rbac/settings/email-delivery` (requires
`manage settings`). The response always shows the resolved document, so a field
left out is visible at the value the environment gives it.

**The document is sparse.** Omitted fields fall back to the environment:
`url` → `EMAIL_API_URL`, `method` → `POST`, `headers` → `Content-Type` plus
`Authorization: Bearer {{token}}` when a token is set, `payload` → the built-in
body, `timeout_seconds` → `EMAIL_API_TIMEOUT_SECONDS`. `headers` is the whole
set when defined: define it and the default `Authorization` is gone, so a vendor
that wants `X-Api-Key` instead is a header edit.

### Who owns which value now

| Variable | Role |
|---|---|
| `EMAIL_API_TOKEN` | Still the secret. `{{token}}` reads it; it is never stored in the setting nor returned by the API. |
| `EMAIL_API_URL` | The default `url`, used while the document does not set one. |
| `EMAIL_API_TIMEOUT_SECONDS` | The default `timeout_seconds`. |
| `EMAIL_API_MAIL_FROM`, `EMAIL_FROM`, `EMAIL_FROM_NAME` | Sender identity behind `{{from}}` and `{{from_name}}`; not part of the call document. |
| `EMAIL_API_REQUESTED_BY` | Fallback for `{{requested_by}}` when a notification names no type. |
| `EMAIL_API_VERIFY_TLS` | Transport safety, deliberately not editable from the page. |

Nothing has to be removed from `.env`: a container that has never opened the
page makes exactly the call those variables describe, and they remain the
fallback if a saved document is unusable.

The stored document wins wherever it sets a field, which is the one behaviour to
keep in mind: once `url` is saved, changing `EMAIL_API_URL` no longer affects
delivery until that field is cleared. **Restore environment defaults** (the
button, or `DELETE /api/v1/rbac/settings/email-delivery`) deletes the row, so
every field follows the environment again - it does not write a copy of the
current defaults into the database, which would pin today's values.

`{{token}}` in a header is replaced with `EMAIL_API_TOKEN` when the mail is sent;
the token itself never appears in the setting or in the API response.

Body placeholders are a closed set:

| Placeholder | Value |
|---|---|
| `{{to}}` | recipients joined with a comma, no space |
| `{{to_list_json}}` | recipients as a JSON array |
| `{{subject}}` | subject line |
| `{{html}}` / `{{html_base64}}` | HTML body, raw or base64 |
| `{{text}}` / `{{text_base64}}` | text body, raw or base64 |
| `{{from}}` / `{{from_name}}` | sender address and display name |
| `{{requested_by}}` | the notification type that asked for the mail |
| `{{attachments_json}}` | attachments as `[{"filename": ..., "content": ...}]` |

A value that is exactly one placeholder keeps the placeholder's type, so
`"Base64Attachments": "{{attachments_json}}"` posts an array; inside a longer
string the value is substituted as text. Keys are literal - a dynamic field
*name* is not something a template can produce.

Validation happens when saving: a body that is not an object, an unknown or
malformed placeholder, a URL that is not http(s), a method other than
POST/PUT/PATCH, an unusable header name, a header placeholder other than
`{{token}}`, or a timeout outside 1-60 seconds is a 400, and the stored document
is left untouched. A stored document that becomes unusable (hand-edited, or
naming a placeholder a later version retired) falls back to the built-in body
instead of failing a delivery in the background.

If `EMAIL_API_MAIL_FROM` is empty, `EMAIL_FROM` is used. Redirects are not followed, TLS verification is on by default, and failed SMTP delivery does not fall back to the API.

---

## 🔧 Testing Configuration

### **Test Email Delivery**

Use the application's own provider selection, so the result reflects the SMTP-first / API-second rule:

```bash
uv run python - <<'PY'
import asyncio

from src.services.email.models import EmailMessage
from src.services.email.service import EmailService


async def main():
    result = await EmailService().send(
        EmailMessage(
            recipients=["test@example.com"],
            subject="Test Email from PyPRLedger",
            html_body="<p>SMTP or API configuration is working.</p>",
            text_body="SMTP or API configuration is working.",
        )
    )
    print(result)


asyncio.run(main())
PY
```

### **Test Slack Webhook**

```bash
curl -X POST -H 'Content-type: application/json' \
  --data '{"text":"Test notification from PyPRLedger!"}' \
  $SLACK_WEBHOOK_URL
```

If successful, you'll see the message in your Slack channel.

---

## 📊 Current Status

| Feature | Status | Notes |
|---------|--------|-------|
| In-App Notifications | ✅ Working | Default, no config needed |
| Email Notifications | ✅ Working | SMTP first, otherwise configured HTTP API |
| Slack Notifications | ⏳ Planned | No sender yet; `SLACK_*` settings are reserved |
| Daily Digest | ⏳ Planned | Future enhancement |
| Browser Push | ⏳ Planned | Future enhancement |

---

## 🚀 Enabling Email Notifications

Email notifications are sent when a notification is created with `channel="email"`. Delivery uses this order:

1. SMTP when `SMTP_HOST` and `EMAIL_FROM` are both set.
2. HTTP API when SMTP is not configured and `EMAIL_API_URL` is set.
3. No outbound delivery when neither is configured; a warning is logged.

An email that is disabled by the admin preference for its type, that has no
address to go to, or that has no configured provider is still written as a
notification: it is stored and returned with `channel="in_app"`, and the
created-notification metric counts `in_app`. The record therefore reports the
channel that actually reached the user, never a delivery that was refused.

All five notification types request email, each with its own subject and body:

| Type | Subject | Facts listed in the body |
|---|---|---|
| `review_assigned` | `New Review Assigned: PR #<id>` | Pull request, project, repository, reviewer, assigned by |
| `review_completed` | `Review Completed: PR #<id>` | Pull request, project, repository, completed by |
| `delegation_expiry` | `Delegation expiring/expired: <role>` | Role, delegatee or delegator, expiry time |
| `pat_expiry` | `Personal access token expiring` | Token name, expiry time, days remaining |
| `system_alert` | `AI review failed: PR #<id>` | Pull request, project, repository, failed record |

The body is the notification's message followed by those facts as a list, in
both the HTML and the plain-text part. A caller passes them as
`email_details` on `NotificationCreate`; a type that omits them still sends its
subject and message.

Turning off a type's email switch does not remove the in-app record; it only
stops the mail.

Email delivery runs in a background task, so a slow or unreachable provider never blocks the request that created the notification. The in-app notification is still written first.

### "Send Test Email" said it worked, but no mail arrived

The admin test action waits for the answer instead of scheduling it, and the
response says what happened:

```json
{ "id": 123, "channel": "email", "email_status": "failed",
  "email_detail": "email API returned status 400" }
```

- `sent` - the provider accepted the message; `email_detail` carries its status.
- `skipped` - nothing was attempted: `the email switch for this type is off`,
  `the recipient has no email address`, or `no email provider is configured`.
  The notification row is stored as `channel="in_app"`.
- `failed` - the provider refused or was unreachable; `email_detail` is its
  answer. The row still says `email` because delivery was attempted.

The same three skip reasons and every delivery failure are logged by
`src.services.notification_service` and `src.services.email.service`:

```bash
grep -E "Email notification skipped|Email delivery (failed|completed)" logs/app.log
```

A 4xx from the gateway is not retried and is not visible in the UI of a normal
notification - only the test action reports it - so check that the saved call
document matches the gateway: a SendGrid URL with the built-in
`recipientList`/`mailFrom` body is rejected, and the reverse is equally true.

**Note**: Failed SMTP delivery does not automatically retry through the HTTP API. Configure only the intended production path, or both with the understanding that SMTP has priority.

---

## 🔒 Security Best Practices

### **SMTP Credentials**
- ✅ Use environment variables (`.env` file)
- ✅ Never commit `.env` to version control
- ✅ Use app passwords, not main account passwords
- ✅ Rotate passwords regularly
- ❌ Don't hardcode credentials in code

### **Slack Webhooks**
- ✅ Keep webhook URLs secret
- ✅ Use dedicated channels for notifications
- ✅ Regularly rotate webhooks if compromised
- ❌ Don't share webhook URLs publicly

---

## 🐛 Troubleshooting

### **Email Not Sending**

**Problem**: "Connection refused" or "Timeout"
```bash
# Check if SMTP server is reachable
telnet smtp.gmail.com 587

# Verify firewall isn't blocking
nc -zv smtp.gmail.com 587
```

**Problem**: "Authentication failed"
- Double-check username/password
- For Gmail, ensure you're using an [App Password](https://myaccount.google.com/apppasswords)
- Verify 2FA is enabled (required for Gmail app passwords)

**Problem**: "TLS/SSL error"
- Try switching between TLS and SSL
- Check if your SMTP server requires specific security settings

### **Slack Not Receiving Messages**

**Problem**: Webhook returns error
```bash
# Test webhook manually
curl -X POST -H 'Content-type: application/json' \
  --data '{"text":"Test"}' \
  https://hooks.slack.com/services/YOUR_SLACK_WEBHOOK_URL
```

**Problem**: Messages not appearing in channel
- Verify webhook is added to the correct channel
- Check if channel still exists
- Ensure bot has permission to post

---

## 📝 Example Configurations

### **Development (Local)**
```bash
# No email/Slack - just in-app notifications
SMTP_HOST=
SLACK_ENABLED=False
```

### **Staging**
```bash
# Test email with Mailhog or similar
SMTP_HOST=localhost
SMTP_PORT=1025
EMAIL_FROM=test@staging.example.com
SLACK_ENABLED=False
```

### **Production**
```bash
# Full email integration (Slack settings are reserved until a sender exists)
NOTIFICATION_RETENTION_DAYS=90
NOTIFICATION_MAX_PER_DAY=200

SMTP_HOST=smtp.sendgrid.net
SMTP_PORT=587
SMTP_USERNAME=apikey
SMTP_PASSWORD=SG.xxxxxxxxxxxxx
EMAIL_FROM=noreply@yourcompany.com
EMAIL_FROM_NAME=Your Company PR Ledger
SMTP_USE_TLS=True

SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR_SLACK_WEBHOOK_URL
SLACK_ENABLED=True
```

---

## 🔗 Related Documentation

- [Phase 4 Implementation Report](./PHASE4_COMPLETE_IMPLEMENTATION_REPORT.md)
- [Notification API Documentation](../src/api/v1/endpoints/notifications.py)
- [Configuration Reference](../src/core/config.py)

---

## ❓ Need Help?

If you encounter issues:
1. Check backend logs: `docker-compose logs -f api | grep -i notification`
2. Verify environment variables are loaded: `echo $SMTP_HOST`
3. Test with the debug scripts provided above
4. Review the troubleshooting section

---

**Last Updated**: May 2026  
**Version**: Phase 4 - Notification System
