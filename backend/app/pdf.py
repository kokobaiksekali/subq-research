"""Ekstraksi teks PDF dengan penanda halaman."""

from __future__ import annotations

import io


def extract_pdf_text(data: bytes) -> tuple[str, int]:
    """Return (text_with_page_markers, jumlah_halaman).

    Memakai pypdf. PDF hasil scan yang tidak punya layer teks
    akan menghasilkan teks kosong -> raise ValueError.
    """
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"PDF tidak bisa dibaca: {type(exc).__name__}") from exc

    pages = len(reader.pages)
    chunks: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:  # noqa: BLE001
            text = ""
        chunks.append(f"[page {idx}]\n{text}")

    joined = "\n\n".join(chunks).strip()
    if not joined.strip() or not any(
        (page.extract_text() or "").strip() for page in reader.pages
    ):
        raise ValueError(
            "Teks PDF kosong (kemungkinan PDF hasil scan). "
            "Gunakan OCR atau unggah lewat SubQ Files API."
        )
    return joined, pages
