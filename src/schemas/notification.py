"""Pydantic schemas for notification system"""

import json
from datetime import datetime

from pydantic import BaseModel, Field


NOTIFICATION_PREFERENCE_SETTING_KEY = "notification_preferences"

NOTIFICATION_PREFERENCE_TYPES: tuple[str, ...] = (
    "review_assigned",
    "review_completed",
    "delegation_expiry",
    "pat_expiry",
    "system_alert",
)

NOTIFICATION_PREFERENCE_DEFAULTS: dict[str, dict[str, bool]] = {
    "review_assigned": {
        "channel_enabled": True,
        "email_enabled": True,
        "in_app_enabled": True,
        "slack_enabled": False,
    },
    "review_completed": {
        "channel_enabled": True,
        "email_enabled": True,
        "in_app_enabled": True,
        "slack_enabled": False,
    },
    "delegation_expiry": {
        "channel_enabled": True,
        "email_enabled": True,
        "in_app_enabled": True,
        "slack_enabled": False,
    },
    "pat_expiry": {
        "channel_enabled": True,
        "email_enabled": True,
        "in_app_enabled": True,
        "slack_enabled": False,
    },
    "system_alert": {
        "channel_enabled": True,
        "email_enabled": True,
        "in_app_enabled": True,
        "slack_enabled": False,
    },
}


def default_notification_preferences() -> dict[str, dict[str, bool]]:
    """A fresh copy of the admin-managed defaults for every supported type."""
    return {key: dict(value) for key, value in NOTIFICATION_PREFERENCE_DEFAULTS.items()}


def parse_notification_preferences(raw: str) -> dict[str, dict[str, bool]]:
    """Read the stored JSON, keeping only known types and boolean flags."""
    result = default_notification_preferences()
    try:
        stored = json.loads(raw)
    except (TypeError, ValueError):
        return result
    if not isinstance(stored, dict):
        return result

    for notification_type, flags in stored.items():
        target = result.get(notification_type)
        if target is None or not isinstance(flags, dict):
            continue
        for field in target:
            value = flags.get(field)
            if isinstance(value, bool):
                target[field] = value
    return result


class NotificationBase(BaseModel):
    """Base schema for notifications"""

    type: str = Field(..., description="Notification type (e.g., review_assigned)")
    title: str = Field(..., min_length=1, max_length=255, description="Notification title")
    message: str = Field(..., min_length=1, description="Notification message content")
    related_id: str | None = Field(None, description="Related entity ID")
    related_type: str | None = Field(None, description="Related entity type")
    priority: str = Field(
        default="normal",
        pattern="^(low|normal|high|urgent)$",
        description="Notification priority level",
    )
    channel: str = Field(
        default="in_app",
        pattern="^(in_app|email|slack)$",
        description="Delivery channel",
    )


class NotificationCreate(NotificationBase):
    """Schema for creating a new notification"""

    user_id: str = Field(..., description="Target user username")


class NotificationResponse(NotificationBase):
    """Schema for notification response with full details"""

    id: int = Field(..., description="Notification ID")
    user_id: str = Field(..., description="User username")
    is_read: bool = Field(..., description="Whether notification has been read")
    created_at: datetime = Field(..., description="Creation timestamp")
    read_at: datetime | None = Field(None, description="Read timestamp")
    expires_at: datetime | None = Field(None, description="Expiration timestamp")

    model_config = {"from_attributes": True}


class NotificationListResponse(BaseModel):
    """Schema for paginated notification list response"""

    items: list[NotificationResponse] = Field(..., description="List of notifications")
    total: int = Field(..., description="Total number of notifications")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Items per page")


class NotificationStats(BaseModel):
    """Schema for notification statistics"""

    unread_count: int = Field(..., description="Number of unread notifications")
    total_count: int = Field(..., description="Total number of notifications")
    by_priority: dict[str, int] = Field(
        default_factory=dict,
        description="Count breakdown by priority level",
    )
    by_type: dict[str, int] = Field(
        default_factory=dict,
        description="Count breakdown by notification type",
    )


class AdminNotificationPreference(BaseModel):
    """Admin-managed channel switches for one notification type"""

    channel_enabled: bool = True
    email_enabled: bool = True
    in_app_enabled: bool = True
    slack_enabled: bool = False


class AdminNotificationPreferencesUpdate(BaseModel):
    """Replace the system-wide notification preferences"""

    preferences: dict[str, AdminNotificationPreference]


class MarkAsReadRequest(BaseModel):
    """Schema for marking notification as read"""

    pass  # No body needed, just POST to endpoint


class TestNotificationRequest(BaseModel):
    """Schema for sending test notification"""

    type: str = Field(default="test", description="Test notification type")
    title: str = Field(default="Test Notification", description="Test notification title")
    message: str = Field(default="This is a test notification", description="Test message")
    priority: str = Field(default="normal", description="Test notification priority")
    channel: str = Field(
        default="in_app",
        pattern="^(in_app|email|slack)$",
        description="Test notification delivery channel",
    )
