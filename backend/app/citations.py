"""Ekstraksi & verifikasi kutipan dari output terstruktur."""

from __future__ import annotations

import json
import re
from typing import Any

_WS_RE = re.compile(r"\s+")


def normalize(text: str) -> str:
    return _WS_RE.sub(" ", (text or "")).strip().casefold()


def verify_quote(quote: str, corpus_text: str) -> tuple[bool, str]:
    """Cek apakah `quote` benar-benar ada di teks korpus.

    - Normalisasi spasi & case.
    - Jika kutipan memakai elipsis ("..." atau "…"), semua segmen
      harus ditemukan berurutan.
    """
    q = normalize(quote)
    if not q:
        return False, "kutipan kosong"
    corpus = normalize(corpus_text)
    if not corpus:
        return False, "korpus kosong"
    if q in corpus:
        return True, "exact (case-insensitive, whitespace-normalized)"

    segments = [seg.strip() for seg in re.split(r"\.\.\.|…", quote or "") if seg.strip()]
    if len(segments) > 1:
        pos = 0
        for seg in segments:
            norm_seg = normalize(seg)
            found = corpus.find(norm_seg, pos)
            if found == -1:
                return False, f"segmen kutipan tidak ditemukan: {norm_seg[:60]}"
            pos = found + len(norm_seg)
        return True, "semua segmen ditemukan berurutan"

    return False, "kutipan tidak ditemukan di korpus"


def parse_structured_content(content: str) -> dict[str, Any] | None:
    """Parse JSON dari content. Return None jika bukan JSON valid."""
    if not content:
        return None
    text = content.strip()
    # Toleransi kalau model membungkus JSON dengan code fence.
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def extract_claims(content: str) -> list[dict[str, str]]:
    """Ambil daftar klaim dari output JSON: answer.claims[].

    Setiap klaim diharapkan punya: claim, quote, source, page.
    """
    data = parse_structured_content(content)
    if not data:
        return []
    claims = data.get("claims")
    if not isinstance(claims, list):
        return []
    out: list[dict[str, str]] = []
    for item in claims:
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "claim": str(item.get("claim") or ""),
                "quote": str(item.get("quote") or ""),
                "source": str(item.get("source") or ""),
                "page": str(item.get("page") or ""),
            }
        )
    return out


def verify_claims(claims: list[dict[str, str]], corpus_text: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for c in claims:
        verified, reason = verify_quote(c["quote"], corpus_text)
        results.append({**c, "verified": verified, "reason": reason})
    return results
