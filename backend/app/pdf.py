"""Ekstraksi teks PDF dengan penanda halaman."""

from __future__ import annotations

import io


def extract_pdf_text(data: bytes) -> tuple[str, int]:
    """Ekstrak teks PDF dengan penanda [page N]; raise ValueError bila tidak ada teks."""
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"PDF tidak bisa dibaca: {type(exc).__name__}") from exc

    chunks: list[str] = []
    has_text = False
    for idx, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:  # noqa: BLE001
            text = ""
        has_text = has_text or bool(text.strip())
        chunks.append(f"[page {idx}]\n{text}")

    if not has_text:
        raise ValueError(
            "Teks PDF kosong (kemungkinan PDF hasil scan). "
            "Gunakan OCR atau unggah lewat SubQ Files API."
        )
    return "\n\n".join(chunks).strip(), len(reader.pages)
