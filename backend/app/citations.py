"""Ekstraksi & verifikasi kutipan dari output terstruktur."""

from __future__ import annotations

import json
import re
from typing import Any

_WS_RE = re.compile(r"\s+")
_PAGE_RE = re.compile(
    r"^\s*(?:halaman|hlm\.?|p\.|page)?\s*(\d{1,4})\s*(?:[-\u2013]\s*(\d{1,4}))?\s*$",
    re.IGNORECASE,
)
_SOURCE_PAGE_SUFFIX_RE = re.compile(
    r"[,;]?\s*(?:halaman|hlm\.?|p\.|page)\s*\d+\s*$", re.IGNORECASE
)


def normalize(text: str) -> str:
    return _WS_RE.sub(" ", (text or "")).strip().casefold()


def sanitize_page(value: str) -> str:
    """Simpan hanya nomor/rentang halaman; buang artefak output model."""
    match = _PAGE_RE.match(str(value or ""))
    if match is None:
        return ""
    start, end = match.group(1), match.group(2)
    return f"{start}-{end}" if end else start


def sanitize_source(value: str) -> str:
    """Buang akhiran 'halaman N' di nama sumber supaya tidak dobel dengan page."""
    text = _WS_RE.sub(" ", str(value or "")).strip()
    cleaned = _SOURCE_PAGE_SUFFIX_RE.sub("", text).strip(" ,;")
    return cleaned or text


def verify_quote(quote: str, corpus_text: str) -> tuple[bool, str]:
    """Cek kutipan ada di korpus (case/whitespace-insensitive; elipsis ... didukung)."""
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
    """Ambil daftar claims[] dari output JSON terstruktur."""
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
                "source": sanitize_source(str(item.get("source") or "")),
                "page": sanitize_page(str(item.get("page") or "")),
            }
        )
    return out


def verify_claims(claims: list[dict[str, str]], corpus_text: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for c in claims:
        verified, reason = verify_quote(c["quote"], corpus_text)
        results.append({**c, "verified": verified, "reason": reason})
    return results
