import pytest
from pydantic import ValidationError

from src.schemas.auth import (
    AdminPasswordResetRequest,
    ChangePasswordRequest,
    RegisterRequest,
)
from src.schemas.user import UserCreate
from src.utils.password import PASSWORD_POLICY_MESSAGE, validate_password_strength


@pytest.mark.parametrize(
    "password",
    ["StrongPass1!", "Abcdef1@", "Zz9#aaaa"],
)
def test_validate_password_strength_accepts_compliant_passwords(password: str) -> None:
    assert validate_password_strength(password) == password


@pytest.mark.parametrize(
    ("password", "reason"),
    [
        ("Aa1!aaa", "too short"),
        ("aaaaaaaa1!", "no uppercase"),
        ("AAAAAAAA1!", "no lowercase"),
        ("Aaaaaaa!", "no number"),
        ("Aaaaaaa1", "no special symbol"),
        ("Aaaaaaa 1", "whitespace is not a special symbol"),
    ],
)
def test_validate_password_strength_rejects_non_compliant_passwords(
    password: str, reason: str
) -> None:
    with pytest.raises(ValueError, match=PASSWORD_POLICY_MESSAGE):
        validate_password_strength(password)


def test_register_request_enforces_password_policy() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(username="alice", email="alice@example.com", password="weakpass1")
    request = RegisterRequest(username="alice", email="alice@example.com", password="StrongPass1!")
    assert request.password == "StrongPass1!"


def test_change_password_request_enforces_password_policy() -> None:
    with pytest.raises(ValidationError):
        ChangePasswordRequest(old_password="OldPass1!", new_password="NoSpecial1")
    request = ChangePasswordRequest(old_password="OldPass1!", new_password="StrongPass1!")
    assert request.new_password == "StrongPass1!"


def test_admin_password_reset_request_enforces_password_policy() -> None:
    with pytest.raises(ValidationError):
        AdminPasswordResetRequest(new_password="nouppercase1!")
    request = AdminPasswordResetRequest(new_password="StrongPass1!")
    assert request.new_password == "StrongPass1!"


def test_user_create_enforces_password_policy() -> None:
    with pytest.raises(ValidationError):
        UserCreate(
            user_id=1,
            username="john_doe",
            display_name="John Doe",
            email_address="john@example.com",
            password="lowercase1!",
        )
    user = UserCreate(
        user_id=1,
        username="john_doe",
        display_name="John Doe",
        email_address="john@example.com",
        password="StrongPass1!",
    )
    assert user.password == "StrongPass1!"
