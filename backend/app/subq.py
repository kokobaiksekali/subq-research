"""Klien tipis untuk SubQ API."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx
from fastapi import HTTPException, Request

from . import config

CHAT_URL = f"{config.SUBQ_BASE_URL}/chat/completions"
MODELS_URL = f"{config.SUBQ_BASE_URL}/models"

ALLOWED_EFFORTS = ("low", "high", "max")


def api_key_from_request(request: Request) -> str:
    """Ambil API key dari header klien, fallback ke env SUBQ_API_KEY.

    Urutan: X-SubQ-Api-Key -> Authorization: Bearer ... -> env.
    Key tidak pernah di-log atau dikembalikan di error.
    """
    key = request.headers.get("x-subq-api-key", "").strip()
    if not key:
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            key = auth[7:].strip()
    if not key:
        key = os.environ.get("SUBQ_API_KEY", "").strip()
    if not key:
        raise HTTPException(
            status_code=400,
            detail=(
                "API key SubQ belum ada. Kirim header X-SubQ-Api-Key, "
                "atau set SUBQ_API_KEY di environment/.env."
            ),
        )
    return key


def headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def timeout() -> httpx.Timeout:
    return httpx.Timeout(
        connect=config.HTTP_CONNECT_TIMEOUT,
        read=config.HTTP_READ_TIMEOUT,
        write=config.HTTP_WRITE_TIMEOUT,
        pool=config.HTTP_CONNECT_TIMEOUT,
    )


def error_message(status: int, body: str | bytes | None) -> str:
    """Ambil pesan error SubQ tanpa membocorkan header/API key."""
    raw = body.decode("utf-8", errors="replace") if isinstance(body, bytes) else (body or "")
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        data = None
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or ""
            code = err.get("code") or ""
            etype = err.get("type") or ""
            parts = [p for p in (msg, code, etype) if p]
            if parts:
                return f"SubQ API error {status}: " + " | ".join(parts)
        if isinstance(err, str) and err:
            return f"SubQ API error {status}: {err}"
        if data.get("detail"):
            return f"SubQ API error {status}: {data['detail']}"
    return f"SubQ API error {status}: {raw[:500]}"


async def fetch_models(api_key: str) -> list[dict[str, Any]]:
    try:
        async with httpx.AsyncClient(timeout=timeout()) as client:
            resp = await client.get(MODELS_URL, headers=headers(api_key))
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Gagal menghubungi SubQ: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        raise HTTPException(resp.status_code, error_message(resp.status_code, resp.content))
    data = resp.json()
    return data.get("data", [])


async def chat_non_stream(api_key: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=timeout()) as client:
            resp = await client.post(CHAT_URL, headers=headers(api_key), json=payload)
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Gagal menghubungi SubQ: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        raise HTTPException(resp.status_code, error_message(resp.status_code, resp.content))
    return resp.json()
