"""Password hashing utilities using bcrypt"""

from __future__ import annotations

import re

import bcrypt


PASSWORD_MIN_LENGTH = 8
_PASSWORD_UPPERCASE = re.compile(r"[A-Z]")
_PASSWORD_LOWERCASE = re.compile(r"[a-z]")
_PASSWORD_DIGIT = re.compile(r"[0-9]")
_PASSWORD_SPECIAL = re.compile(r"[^A-Za-z0-9\s]")

PASSWORD_POLICY_MESSAGE = (
    "Password must be at least 8 characters long and include at least one uppercase "
    "letter, one lowercase letter, one number, and one special symbol"
)


def validate_password_strength(password: str) -> str:
    """Validate a password against the system password policy.

    Args:
        password: Plain text password to validate

    Returns:
        The validated password

    Raises:
        ValueError: If the password does not meet the policy requirements
    """
    if (
        len(password) < PASSWORD_MIN_LENGTH
        or not _PASSWORD_UPPERCASE.search(password)
        or not _PASSWORD_LOWERCASE.search(password)
        or not _PASSWORD_DIGIT.search(password)
        or not _PASSWORD_SPECIAL.search(password)
    ):
        raise ValueError(PASSWORD_POLICY_MESSAGE)
    return password


def hash_password(password: str) -> str:
    """Hash a password using bcrypt

    Args:
        password: Plain text password

    Returns:
        Hashed password string
    """
    # Generate salt and hash password
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash

    Args:
        plain_password: Plain text password to verify
        hashed_password: Hashed password to check against

    Returns:
        True if password matches, False otherwise
    """
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False
