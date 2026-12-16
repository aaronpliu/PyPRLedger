"""Access to the configured LLM provider (OpenAI compatible).

The provider is configured once - environment variables as the fallback and the
``system_settings`` table as the override - and is shared by every server-side
caller: the browser proxy behind PageAgent and the release note summarizer. The
API key is only ever held here, so it never reaches a client.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.models.system_setting import SystemSetting
from src.utils.log import get_logger


logger = get_logger(__name__)

# Every supported provider serves the same OpenAI shaped completions resource.
COMPLETIONS_PATH = "chat/completions"

# How long one provider call may take, from the deployment's own configuration. A
# model served on site is slower than a hosted one - it is writing an answer about a
# whole release - and the caller that waits for it does so inside a request a reader
# is waiting on, so this number is the one their timeouts have to be longer than.
REQUEST_TIMEOUT_SECONDS = float(settings.LLM_REQUEST_TIMEOUT_SECONDS)

# Reaching a provider that is not there at all is a different failure from waiting for
# one that is thinking, and it is the cheap one to report: the allowance above covers
# the answer, while an unreachable host is said so quickly instead of being waited out.
CONNECT_TIMEOUT_SECONDS = 15.0

HTTP_ERROR_STATUS = 400

# A provider that is momentarily out of capacity answers 429 or 5xx, and the same
# call a moment later is often answered - the whole answer, or nothing, depending on
# how patient the reader is. Those are asked again; a 4xx (an unknown model, a bad
# key) is not, because repeating it only repeats the wait.
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})
MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 1.0
# A provider that says how long to wait is believed up to this much: beyond it the
# reader would be waiting on a request that has already been read as a failure.
MAX_RETRY_WAIT_SECONDS = 5.0


def provider_timeout(answer_seconds: float = REQUEST_TIMEOUT_SECONDS) -> httpx.Timeout:
    """The timeouts one call to the provider is made under.

    Split because the two failures are not alike: connecting is quick or it is not
    happening, writing a small request body is quick, and waiting for the answer is
    what the deployment's own allowance is for.
    """
    return httpx.Timeout(answer_seconds, connect=CONNECT_TIMEOUT_SECONDS)


# A provider message is carried into the log and into the reason a caller
# reports, so it is cut to a readable length and the credential is taken out of
# it - providers quote the API key back in an authentication error.
MAX_ERROR_CHARS = 300

# Settings keys that override the environment defaults, in the order they are
# applied by the admin UI.
BASE_SETTING_KEYS: tuple[str, ...] = (
    "llm_enabled",
    "llm_model",
    "llm_base_url",
    "llm_api_key",
)


class LlmFeature(StrEnum):
    """Features that call an LLM, each with its own overrides."""

    PAGE_AGENT = "page_agent"
    RELEASE_NOTE_SUMMARY = "release_note_summary"


LLM_FEATURES: tuple[LlmFeature, ...] = tuple(LlmFeature)


def feature_setting_keys(feature: LlmFeature) -> tuple[str, ...]:
    prefix = f"llm_{feature.value}"
    return (
        f"{prefix}_enabled",
        f"{prefix}_use_base",
        f"{prefix}_model",
        f"{prefix}_base_url",
        f"{prefix}_api_key",
        f"{prefix}_api_key_override",
    )


def all_setting_keys() -> tuple[str, ...]:
    keys = list(BASE_SETTING_KEYS)
    for feature in LLM_FEATURES:
        keys.extend(feature_setting_keys(feature))
    return tuple(keys)


def redact(text: str, secret: str) -> str:
    """``text`` with the API key taken out of it, cut to a reportable length."""
    if secret:
        text = text.replace(secret, "***")
    return " ".join(text.split())[:MAX_ERROR_CHARS]


@dataclass(frozen=True)
class Completion:
    """One answer from the provider, or why there is none.

    A pass that is optional still has to say why it produced nothing: answering
    with a plain ``None`` makes a refused call read the same as one that was
    never made, and leaves nobody anything to act on.
    """

    text: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class LlmConfig:
    """Resolved LLM provider configuration."""

    enabled: bool
    model: str
    base_url: str
    api_key: str

    @property
    def unusable_reason(self) -> str | None:
        """Why no request can be made, or ``None`` when one can.

        An API key is not required: a model served on localhost - the usual
        deployment - takes no credential, and demanding one kept the client from
        calling a provider that was configured and answering.
        """
        if not self.enabled:
            return "the LLM integration is disabled"
        if not self.base_url:
            return "no LLM base URL is configured"
        return None

    @property
    def usable(self) -> bool:
        """Whether a request can be made: enabled and addressed."""
        return self.unusable_reason is None

    def as_dict(self, *, include_key: bool = False) -> dict[str, Any]:
        """Config as a plain dict, with the API key only when asked for."""
        payload: dict[str, Any] = {
            "enabled": self.enabled,
            "model": self.model,
            "base_url": self.base_url,
        }
        if include_key:
            payload["api_key"] = self.api_key
        return payload


def env_llm_config() -> LlmConfig:
    """The deployment's environment fallback for every feature."""
    return LlmConfig(
        enabled=settings.LLM_PROXY_ENABLED,
        model=settings.LLM_DEFAULT_MODEL,
        base_url=settings.LLM_DEFAULT_BASE_URL,
        api_key=settings.LLM_DEFAULT_API_KEY,
    )


def resolve_base_llm_config(stored: Mapping[str, str]) -> LlmConfig:
    """Resolve the base LLM from stored settings over the environment fallback."""
    env = env_llm_config()
    enabled = env.enabled
    raw_enabled = stored.get("llm_enabled")
    if raw_enabled is not None and raw_enabled.strip() != "":
        enabled = raw_enabled.strip().lower() == "true"
    return LlmConfig(
        enabled=enabled,
        model=stored.get("llm_model") or env.model,
        base_url=stored.get("llm_base_url") or env.base_url,
        api_key=stored.get("llm_api_key") or env.api_key,
    )


def resolve_llm_config(
    stored: Mapping[str, str], feature: LlmFeature = LlmFeature.PAGE_AGENT
) -> LlmConfig:
    """Resolve one feature's config: feature override -> base LLM -> environment."""
    base = resolve_base_llm_config(stored)
    prefix = f"llm_{LlmFeature(feature).value}"

    enabled = base.enabled
    raw_enabled = stored.get(f"{prefix}_enabled")
    if raw_enabled is not None and raw_enabled.strip() != "":
        enabled = raw_enabled.strip().lower() == "true"

    raw_use_base = stored.get(f"{prefix}_use_base")
    use_base = (
        True
        if raw_use_base is None or raw_use_base.strip() == ""
        else raw_use_base.strip().lower() == "true"
    )
    if use_base:
        return LlmConfig(
            enabled=enabled,
            model=base.model,
            base_url=base.base_url,
            api_key=base.api_key,
        )

    model = stored.get(f"{prefix}_model") or base.model
    base_url = stored.get(f"{prefix}_base_url") or base.base_url
    raw_override = stored.get(f"{prefix}_api_key_override")
    api_key_override = raw_override is not None and raw_override.strip().lower() == "true"
    api_key = (stored.get(f"{prefix}_api_key") or "") if api_key_override else base.api_key
    return LlmConfig(enabled=enabled, model=model, base_url=base_url, api_key=api_key)


async def read_llm_setting_values(db: AsyncSession) -> dict[str, str]:
    """Read every LLM setting row without creating any missing ones."""
    result = await db.execute(
        select(SystemSetting).where(
            SystemSetting.setting_key.in_(all_setting_keys()),
            SystemSetting.is_active.is_(True),
        )
    )
    return {row.setting_key: (row.setting_value or "") for row in result.scalars().all()}


async def load_llm_config(
    db: AsyncSession, feature: LlmFeature = LlmFeature.PAGE_AGENT
) -> LlmConfig:
    """Read one feature's LLM configuration, falling back to base then environment.

    A database that cannot be read leaves the environment defaults in place, which
    is what keeps a summarization request from failing the whole notes request.
    """
    try:
        stored = await read_llm_setting_values(db)
    except Exception as e:  # noqa: BLE001 - a broken settings read must not raise
        logger.warning(
            "LLM settings could not be read - using the environment defaults",
            extra={"error": str(e)},
        )
        return env_llm_config()
    return resolve_llm_config(stored, feature)


class LlmService:
    """One provider, one call: a chat completion, or the reason there is none."""

    def __init__(self, config: LlmConfig, timeout: float = REQUEST_TIMEOUT_SECONDS) -> None:
        self._config = config
        self._timeout = timeout

    @classmethod
    async def from_db(
        cls,
        db: AsyncSession,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
        feature: LlmFeature = LlmFeature.PAGE_AGENT,
    ) -> LlmService:
        """Build the service from the configuration stored for this feature."""
        return cls(await load_llm_config(db, feature), timeout=timeout)

    @property
    def config(self) -> LlmConfig:
        return self._config

    async def complete(self, messages: Sequence[dict[str, str]]) -> Completion:
        """Ask for one completion.

        Only what every OpenAI shaped provider takes is sent - the messages and,
        when one is configured, the model. A parameter a given model refuses
        (``temperature``, ``max_tokens``) turns a question it can answer into a
        400, and how long an answer may be is the provider's to decide.

        A provider that is busy or briefly failing is asked a couple of times more
        before its answer is taken as none: the failure that says "not now" is the
        one worth waiting out, and the pass is optional in the first place.
        """
        reason = self._config.unusable_reason
        if reason is not None:
            return Completion(error=reason)

        url = f"{self._config.base_url.rstrip('/')}/{COMPLETIONS_PATH}"
        payload: dict[str, Any] = {"messages": list(messages), "stream": False}
        if self._config.model:
            payload["model"] = self._config.model

        # Only sent when there is one: a model on localhost takes no credential,
        # and an empty `Bearer ` is something providers refuse.
        headers: dict[str, str] = {}
        if self._config.api_key:
            headers["Authorization"] = f"Bearer {self._config.api_key}"

        last_error = ""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                async with httpx.AsyncClient(timeout=provider_timeout(self._timeout)) as client:
                    response = await client.post(url, json=payload, headers=headers)
            except httpx.TimeoutException as e:
                # The answer took longer than this deployment allows: asking again
                # would spend the same wait a second time
                last_error = redact(f"{type(e).__name__}: {e}", self._config.api_key)
                logger.warning(
                    "LLM completion timed out",
                    extra={"url": url, "error": last_error, "attempt": attempt},
                )
                return Completion(error=last_error)
            except httpx.HTTPError as e:
                last_error = redact(f"{type(e).__name__}: {e}", self._config.api_key)
                logger.warning(
                    "LLM completion request failed",
                    extra={"url": url, "error": last_error, "attempt": attempt},
                )
                # An unreachable host is not a provider that is busy: there is
                # nothing to wait out, so it is reported at once
                if isinstance(e, httpx.ConnectError) or attempt == MAX_ATTEMPTS:
                    return Completion(error=last_error)
                await asyncio.sleep(self._retry_wait(attempt, None))
                continue

            # The body is what names the problem - an unknown model, a bad key, a
            # prompt longer than the model takes - so it is read before anything else.
            if response.status_code >= HTTP_ERROR_STATUS:
                body = redact(response.text, self._config.api_key)
                last_error = f"HTTP {response.status_code}: {body}"
                logger.warning(
                    "LLM completion was refused by the provider",
                    extra={
                        "url": url,
                        "status": response.status_code,
                        "body": body,
                        "attempt": attempt,
                    },
                )
                if response.status_code not in RETRYABLE_STATUS or attempt == MAX_ATTEMPTS:
                    return Completion(error=last_error)
                await asyncio.sleep(self._retry_wait(attempt, response.headers.get("retry-after")))
                continue

            return self._read_answer(response)

        return Completion(error=last_error or "the provider gave no answer")

    @staticmethod
    def _retry_wait(attempt: int, retry_after: str | None) -> float:
        """How long to wait before asking again.

        The provider's own hint is used when it gave a usable one, since that is
        what its limit is; otherwise the wait grows with each attempt.
        """
        if retry_after:
            try:
                hinted = float(retry_after.strip())
            except ValueError:
                hinted = 0.0
            if 0 < hinted <= MAX_RETRY_WAIT_SECONDS:
                return hinted
        return RETRY_BACKOFF_SECONDS * attempt

    def _read_answer(self, response: httpx.Response) -> Completion:
        """The answer in a 2xx body, or the reason there is nothing usable in it."""
        try:
            body = response.json()
        except ValueError as e:
            error = redact(response.text, self._config.api_key)
            logger.warning(
                "LLM completion returned a body that is not JSON",
                extra={"body": error, "error": str(e)},
            )
            return Completion(error=f"the response is not JSON: {error}")
        if not isinstance(body, dict):
            return Completion(error="the response is not a JSON object")

        choices = body.get("choices") or []
        if not choices:
            # a gateway that answers 200 with an error object says it here
            error = redact(
                str(body.get("error") or "the response holds no choices"), self._config.api_key
            )
            logger.warning("LLM completion returned no choices", extra={"body": error})
            return Completion(error=error)

        choice = choices[0]
        # A provider that stopped mid-answer says so here, rather than leaving the
        # caller to infer it from an answer that does not parse
        if choice.get("finish_reason") == "length":
            logger.warning("LLM completion was cut off by the provider's token limit")

        content = (choice.get("message") or {}).get("content")
        if not isinstance(content, str) or not content.strip():
            reason = redact(str(choice.get("finish_reason")), self._config.api_key)
            logger.warning(
                "LLM completion returned an empty answer", extra={"finish_reason": reason}
            )
            return Completion(error=f"the provider returned an empty answer ({reason})")
        return Completion(text=content)
