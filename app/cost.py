"""Perhitungan token & biaya SubQ Savant."""

from __future__ import annotations

import math
from typing import Any

from . import config


def estimate_tokens(text: str) -> int:
    """Perkiraan kasar jumlah token (heuristik ~4 karakter per token).

    Dipakai hanya untuk tampilan/estimasi sebelum request;
    angka resmi diambil dari usage API.
    """
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def compute_cost_usd(
    prompt_tokens: int,
    cached_tokens: int,
    completion_tokens: int,
) -> float:
    """Biaya USD = input non-cache + input cache + output."""
    prompt_tokens = max(0, int(prompt_tokens or 0))
    cached_tokens = max(0, min(int(cached_tokens or 0), prompt_tokens))
    completion_tokens = max(0, int(completion_tokens or 0))
    uncached = prompt_tokens - cached_tokens
    cost = (
        uncached / 1_000_000 * config.PRICE_INPUT_PER_M
        + cached_tokens / 1_000_000 * config.PRICE_CACHED_INPUT_PER_M
        + completion_tokens / 1_000_000 * config.PRICE_OUTPUT_PER_M
    )
    return round(cost, 8)


def usage_to_cost(usage: dict[str, Any] | None) -> dict[str, Any]:
    """Normalisasi objek usage SubQ menjadi ringkasan + biaya."""
    if not usage:
        return {
            "prompt_tokens": 0,
            "cached_tokens": 0,
            "completion_tokens": 0,
            "reasoning_tokens": 0,
            "total_tokens": 0,
            "cost_usd": 0.0,
        }
    prompt = int(usage.get("prompt_tokens") or 0)
    cached = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    reasoning = int(
        (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
    )
    total = int(usage.get("total_tokens") or (prompt + completion))
    return {
        "prompt_tokens": prompt,
        "cached_tokens": cached,
        "completion_tokens": completion,
        "reasoning_tokens": reasoning,
        "total_tokens": total,
        "cost_usd": compute_cost_usd(prompt, cached, completion),
    }
