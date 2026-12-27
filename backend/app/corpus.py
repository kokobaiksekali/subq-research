"""Penyusunan prefix korpus yang stabil untuk prompt caching SubQ."""

from __future__ import annotations

import sqlite3


def format_document(doc: sqlite3.Row | dict) -> str:
    """Format dokumen dengan penanda id, filename, dan pages yang stabil."""
    return (
        f'<document id="{doc["id"]}" filename="{doc["filename"]}" '
        f'pages="{doc["pages"]}">\n'
        f'{doc["text"]}\n'
        f"</document>"
    )


def build_corpus_prefix(conn: sqlite3.Connection, project_id: str) -> str:
    """Gabungkan dokumen proyek secara deterministik agar prefix prompt caching tidak berubah."""
    rows = conn.execute(
        "SELECT * FROM documents WHERE project_id = ? ORDER BY created_at ASC, id ASC",
        (project_id,),
    ).fetchall()
    if not rows:
        return ""
    parts = [format_document(r) for r in rows]
    return "\n\n".join(parts)


def build_system_message(system_prompt: str, corpus_prefix: str) -> str:
    """Susun system message: instruksi riset dulu, lalu korpus, agar posisinya stabil tiap turn."""
    parts: list[str] = []
    if system_prompt.strip():
        parts.append(system_prompt.strip())
    if corpus_prefix:
        parts.append(
            "# KORPUS DOKUMEN\n"
            "Berikut seluruh dokumen sumber. Setiap dokumen dibungkus "
            '<document id="..." filename="...">.</document>. '
            "Kutipan harus berasal dari teks di bawah ini.\n\n"
            + corpus_prefix
        )
    return "\n\n".join(parts)


def corpus_stats(conn: sqlite3.Connection, project_id: str) -> dict:
    row = conn.execute(
        "SELECT COUNT(*) AS count, COALESCE(SUM(chars),0) AS chars, "
        "COALESCE(SUM(estimated_tokens),0) AS estimated_tokens "
        "FROM documents WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    return {
        "documents": int(row["count"]),
        "chars": int(row["chars"]),
        "estimated_tokens": int(row["estimated_tokens"]),
    }
