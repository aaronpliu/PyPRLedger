"""LLM Proxy API endpoints - secure backend proxy for PageAgent"""

from __future__ import annotations

import json
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import Response, StreamingResponse

from src.core.database import get_db_session
from src.core.permissions import get_current_user_with_token
from src.models.auth_user import AuthUser
from src.services.llm_service import LlmFeature, load_llm_config, provider_timeout
from src.utils.log import get_logger


logger = get_logger(__name__)

router = APIRouter(prefix="/llm")


async def _get_llm_config(
    db: AsyncSession, feature: LlmFeature = LlmFeature.PAGE_AGENT
) -> dict:
    """Read one feature's effective LLM configuration from settings and env.

    Args:
        db: Database session
        feature: Feature whose effective configuration is requested

    Returns:
        Dict with enabled, model, base_url, api_key keys
    """
    return (await load_llm_config(db, feature)).as_dict(include_key=True)


@router.get(
    "/config",
    response_model=dict,
    summary="Get LLM proxy configuration",
    description=(
        "Returns the effective LLM configuration for one feature (without the API key). "
        "Requires authentication."
    ),
)
async def get_llm_config(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    feature: LlmFeature = LlmFeature.PAGE_AGENT,
) -> dict:
    """Return one feature's LLM config for frontend initialization (api_key excluded)."""
    config = await _get_llm_config(db, feature)
    return {
        "enabled": config["enabled"],
        "model": config["model"],
        "base_url": config["base_url"],
    }


@router.post(
    "/proxy/{path:path}",
    summary="Proxy LLM API requests",
    description=(
        "Proxies requests to the configured LLM provider with the server-side API key. "
        "Requires authentication: the caller's JWT is verified here and never forwarded."
    ),
)
async def llm_proxy(
    path: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
):
    """Proxy any LLM API request path (e.g., chat/completions) to the configured provider.

    Authentication is mandatory: without it this endpoint would be an open proxy
    that spends the configured provider quota for anyone who can reach it.
    """
    config = await _get_llm_config(db, LlmFeature.PAGE_AGENT)

    if not config["enabled"] or not config["base_url"]:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM proxy is not configured or disabled",
        )

    # Read the request body
    body = await request.body()

    # Build the target URL
    target_url = f"{config['base_url'].rstrip('/')}/{path.lstrip('/')}"

    # Forward headers (excluding host and content-length which httpx handles)
    headers = {
        "Content-Type": request.headers.get("Content-Type", "application/json"),
    }
    if config["api_key"]:
        headers["Authorization"] = f"Bearer {config['api_key']}"

    # Check if the request expects streaming
    is_stream = False
    if body:
        try:
            payload = json.loads(body)
            is_stream = payload.get("stream", False)
        except (json.JSONDecodeError, ValueError):
            pass

    try:
        # The same allowance as the summarizer makes its calls under: a model served
        # on site answers in its own time, and this is the one place that number is
        # configured.
        async with httpx.AsyncClient(timeout=provider_timeout()) as client:
            if is_stream:
                # Proxy as SSE streaming response
                req = client.build_request("POST", target_url, headers=headers, content=body)
                response = await client.send(req, stream=True)

                async def _stream_response():
                    async for chunk in response.aiter_bytes():
                        yield chunk

                return StreamingResponse(
                    _stream_response(),
                    media_type=response.headers.get("content-type", "text/event-stream"),
                    headers={
                        "Cache-Control": "no-cache",
                        "Connection": "keep-alive",
                        "X-Accel-Buffering": "no",
                    },
                )
            else:
                # Proxy as regular JSON response
                response = await client.post(target_url, headers=headers, content=body)
                return Response(
                    content=response.content,
                    status_code=response.status_code,
                    media_type=response.headers.get("content-type", "application/json"),
                )
    except httpx.RequestError as e:
        logger.error(
            "LLM proxy request failed",
            extra={"path": path, "target_url": target_url, "error": str(e)},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"LLM proxy request failed: {str(e)}",
        )
