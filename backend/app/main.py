"""Backend API SubQ Research.

Ringkasan endpoint:
- GET  /api/health
- GET  /api/models                          (proxy GET /v1/models SubQ)
- POST /api/projects
- GET  /api/projects
- GET  /api/projects/{project_id}
- PATCH /api/projects/{project_id}
- DELETE /api/projects/{project_id}
- POST /api/projects/{project_id}/documents        (multipart file)
- POST /api/projects/{project_id}/documents/text   (JSON {filename, text})
- GET  /api/projects/{project_id}/documents
- GET  /api/projects/{project_id}/documents/{doc_id}
- DELETE /api/projects/{project_id}/documents/{doc_id}
- GET  /api/projects/{project_id}/corpus
- POST /api/projects/{project_id}/sessions
- GET  /api/projects/{project_id}/sessions
- GET  /api/projects/{project_id}/usage
- GET  /api/sessions/{session_id}
- GET  /api/sessions/{session_id}/messages
- DELETE /api/sessions/{session_id}
- POST /api/sessions/{session_id}/chat       (SSE stream atau JSON)
- GET  /api/sessions/{session_id}/usage
- GET  /api/sessions/{session_id}/export
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import httpx
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse

from . import citations as citations_mod
from . import config, corpus as corpus_mod, db, pdf as pdf_mod, subq
from .cost import estimate_tokens, usage_to_cost
from .schemas import (
    ChatRequest,
    ProjectCreate,
    ProjectUpdate,
    SessionCreate,
    TextDocumentCreate,
)

MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MB
_PAGE_MARKER_RE = re.compile(r"^\[page \d+\]$", re.MULTILINE)

RESEARCH_RESPONSE_FORMAT: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "research_answer",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "answer": {
                    "type": "string",
                    "description": "Ringkasan jawaban riset secara langsung.",
                },
                "claims": {
                    "type": "array",
                    "description": "Daftar klaim beserta bukti dari korpus.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "claim": {"type": "string"},
                            "quote": {
                                "type": "string",
                                "description": "Kutipan verbatim singkat dari dokumen.",
                            },
                            "source": {
                                "type": "string",
                                "description": "Nama file atau id dokumen.",
                            },
                            "page": {
                                "type": "string",
                                "description": "Nomor halaman/section, string kosong bila tidak ada.",
                            },
                        },
                        "required": ["claim", "quote", "source", "page"],
                        "additionalProperties": False,
                    },
                },
                "insufficient_evidence": {
                    "type": "boolean",
                    "description": "true bila korpus tidak cukup untuk menjawab.",
                },
                "open_questions": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["answer", "claims", "insufficient_evidence", "open_questions"],
            "additionalProperties": False,
        },
    },
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title=config.APP_NAME,
    version=config.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _get_project_or_404(conn, project_id: str):
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Project tidak ditemukan")
    return row


def _get_session_or_404(conn, session_id: str):
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Session tidak ditemukan")
    return row


def _get_document_or_404(conn, project_id: str, doc_id: str):
    row = conn.execute(
        "SELECT * FROM documents WHERE id = ? AND project_id = ?", (doc_id, project_id)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Dokumen tidak ditemukan")
    return row


def _doc_meta(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "filename": row["filename"],
        "mime_type": row["mime_type"],
        "pages": row["pages"],
        "chars": row["chars"],
        "estimated_tokens": row["estimated_tokens"],
        "sha256": row["sha256"],
        "created_at": row["created_at"],
    }


def _usage_totals(conn, where_sql: str, params: tuple) -> dict[str, Any]:
    row = conn.execute(
        f"SELECT COALESCE(SUM(prompt_tokens),0) AS prompt_tokens, "
        f"COALESCE(SUM(cached_tokens),0) AS cached_tokens, "
        f"COALESCE(SUM(completion_tokens),0) AS completion_tokens, "
        f"COALESCE(SUM(reasoning_tokens),0) AS reasoning_tokens, "
        f"COALESCE(SUM(total_tokens),0) AS total_tokens, "
        f"COALESCE(SUM(cost_usd),0) AS cost_usd, "
        f"COUNT(*) AS requests "
        f"FROM messages WHERE role = 'assistant' AND {where_sql}",
        params,
    ).fetchone()
    out = dict(row)
    out["cost_usd"] = round(float(out["cost_usd"]), 8)
    return out


def _next_seq(conn, session_id: str) -> int:
    row = conn.execute(
        "SELECT COALESCE(MAX(seq), 0) AS m FROM messages WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    return int(row["m"]) + 1


def _save_user_message(conn, session_id: str, content: str) -> str:
    mid = db.new_id("msg")
    conn.execute(
        "INSERT INTO messages (id, session_id, seq, role, content, created_at) "
        "VALUES (?, ?, ?, 'user', ?, ?)",
        (mid, session_id, _next_seq(conn, session_id), content, db.now_iso()),
    )
    return mid


def _save_assistant_message(
    conn,
    session_id: str,
    content: str,
    reasoning: str | None,
    model: str,
    finish_reason: str | None,
    usage_summary: dict[str, Any],
    raw_usage: dict | None,
    corpus_prefix: str,
) -> tuple[str, list[dict[str, Any]]]:
    mid = db.new_id("msg")
    now = db.now_iso()
    conn.execute(
        "INSERT INTO messages (id, session_id, seq, role, content, reasoning, model, "
        "finish_reason, prompt_tokens, cached_tokens, completion_tokens, reasoning_tokens, "
        "total_tokens, cost_usd, raw_usage, created_at) "
        "VALUES (?, ?, ?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            mid,
            session_id,
            _next_seq(conn, session_id),
            content,
            reasoning,
            model,
            finish_reason,
            usage_summary["prompt_tokens"],
            usage_summary["cached_tokens"],
            usage_summary["completion_tokens"],
            usage_summary["reasoning_tokens"],
            usage_summary["total_tokens"],
            usage_summary["cost_usd"],
            json.dumps(raw_usage) if raw_usage is not None else None,
            now,
        ),
    )

    claims = citations_mod.extract_claims(content)
    verified = citations_mod.verify_claims(claims, corpus_prefix) if claims else []
    for v in verified:
        conn.execute(
            "INSERT INTO citations (id, message_id, claim, quote, source, page, verified, reason, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                db.new_id("cit"),
                mid,
                v["claim"],
                v["quote"],
                v["source"],
                v["page"],
                1 if v["verified"] else 0,
                v["reason"],
                now,
            ),
        )
    return mid, verified


def _build_messages(conn, project, session, question: str, include_history: bool) -> list[dict]:
    corpus_prefix = corpus_mod.build_corpus_prefix(conn, project["id"])
    system_content = corpus_mod.build_system_message(
        project["system_prompt"], corpus_prefix
    )
    messages: list[dict] = []
    if system_content.strip():
        messages.append({"role": "system", "content": system_content})
    if include_history:
        rows = conn.execute(
            "SELECT role, content, reasoning FROM messages "
            "WHERE session_id = ? ORDER BY seq ASC",
            (session["id"],),
        ).fetchall()
        for row in rows:
            item: dict[str, Any] = {"role": row["role"], "content": row["content"]}
            # SubQ: reasoning assistant (string terenkripsi "rt1....") wajib
            # dikirim balik apa adanya agar model meneruskan penalarannya.
            if row["role"] == "assistant" and row["reasoning"]:
                item["reasoning"] = row["reasoning"]
            messages.append(item)
    messages.append({"role": "user", "content": question})
    return messages


def _build_payload(project, session, body: ChatRequest, messages: list[dict]) -> dict:
    effort = body.reasoning_effort or project["reasoning_effort"]
    if effort not in subq.ALLOWED_EFFORTS:
        effort = config.DEFAULT_REASONING_EFFORT

    payload: dict[str, Any] = {
        "model": body.model or project["model"] or config.DEFAULT_MODEL,
        "messages": messages,
        "prompt_cache_key": session["id"],
        "metadata": {
            "project_id": project["id"],
            "session_id": session["id"],
        },
        "reasoning_effort": effort,
    }
    # PENTING: jangan pernah mengirim temperature selain 1, dan jangan
    # reasoning_effort="none" (keduanya ditolak SubQ dengan 400).
    if body.max_tokens is not None:
        payload["max_tokens"] = body.max_tokens
    if body.structured:
        payload["response_format"] = RESEARCH_RESPONSE_FORMAT
    if body.stream:
        payload["stream"] = True
        payload["stream_options"] = {"include_usage": True}
    return payload


# ---------------------------------------------------------------------------
# Health & models
# ---------------------------------------------------------------------------


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": config.APP_NAME,
        "version": config.APP_VERSION,
        "default_model": config.DEFAULT_MODEL,
        "default_reasoning_effort": config.DEFAULT_REASONING_EFFORT,
        "env_api_key_configured": bool(
            __import__("os").environ.get("SUBQ_API_KEY", "").strip()
        ),
        "db_path": str(config.DB_PATH),
    }


@app.get("/api/models")
async def list_models(request: Request) -> dict[str, Any]:
    api_key = subq.api_key_from_request(request)
    models = await subq.fetch_models(api_key)
    return {"object": "list", "data": models}


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


@app.post("/api/projects", status_code=201)
def create_project(body: ProjectCreate) -> dict[str, Any]:
    pid = db.new_id("prj")
    now = db.now_iso()
    model = body.model or config.DEFAULT_MODEL
    effort = body.reasoning_effort or config.DEFAULT_REASONING_EFFORT
    with db.db() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, system_prompt, model, reasoning_effort, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (pid, body.name, body.system_prompt, model, effort, now, now),
        )
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
    return dict(row)


@app.get("/api/projects")
def list_projects() -> list[dict[str, Any]]:
    with db.db() as conn:
        rows = conn.execute(
            "SELECT * FROM projects ORDER BY updated_at DESC, created_at DESC"
        ).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["corpus"] = corpus_mod.corpus_stats(conn, row["id"])
            item["usage"] = _usage_totals(
                conn, "session_id IN (SELECT id FROM sessions WHERE project_id = ?)", (row["id"],)
            )
            out.append(item)
    return out


@app.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    with db.db() as conn:
        row = _get_project_or_404(conn, project_id)
        item = dict(row)
        item["corpus"] = corpus_mod.corpus_stats(conn, project_id)
        item["usage"] = _usage_totals(
            conn, "session_id IN (SELECT id FROM sessions WHERE project_id = ?)", (project_id,)
        )
    return item


@app.patch("/api/projects/{project_id}")
def update_project(project_id: str, body: ProjectUpdate) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    for field in ("name", "system_prompt", "model", "reasoning_effort"):
        value = getattr(body, field)
        if value is not None:
            updates[field] = value
    with db.db() as conn:
        _get_project_or_404(conn, project_id)
        if updates:
            updates["updated_at"] = db.now_iso()
            sets = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(
                f"UPDATE projects SET {sets} WHERE id = ?",
                (*updates.values(), project_id),
            )
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return dict(row)


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str) -> dict[str, Any]:
    with db.db() as conn:
        _get_project_or_404(conn, project_id)
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return {"deleted": True, "id": project_id}


# ---------------------------------------------------------------------------
# Documents / corpus
# ---------------------------------------------------------------------------


def _count_pages(text: str) -> int:
    return len(_PAGE_MARKER_RE.findall(text))


def _store_document(
    project_id: str,
    filename: str,
    mime_type: str,
    text: str,
    pages: int,
) -> dict[str, Any]:
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    with db.db() as conn:
        _get_project_or_404(conn, project_id)
        existing = conn.execute(
            "SELECT id FROM documents WHERE project_id = ? AND sha256 = ?",
            (project_id, sha),
        ).fetchone()
        if existing is not None:
            raise HTTPException(
                409,
                {
                    "message": "Dokumen identik sudah ada di proyek ini",
                    "document_id": existing["id"],
                },
            )
        did = db.new_id("doc")
        now = db.now_iso()
        conn.execute(
            "INSERT INTO documents (id, project_id, filename, mime_type, pages, chars, "
            "estimated_tokens, sha256, text, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                did,
                project_id,
                filename,
                mime_type,
                pages,
                len(text),
                estimate_tokens(text),
                sha,
                text,
                now,
            ),
        )
        conn.execute(
            "UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id)
        )
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (did,)).fetchone()
    return {**_doc_meta(row), "duplicate": False}


@app.post("/api/projects/{project_id}/documents", status_code=201)
async def upload_document(project_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File terlalu besar (maks 100 MB)")
    filename = file.filename or "upload.txt"
    mime = (file.content_type or "").lower()
    if filename.lower().endswith(".pdf") or mime == "application/pdf":
        try:
            text, pages = pdf_mod.extract_pdf_text(raw)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return _store_document(project_id, filename, "application/pdf", text, pages)

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            400,
            "File bukan teks UTF-8. Format yang didukung saat ini: PDF, TXT, MD, CSV, JSON.",
        ) from exc
    if not text.strip():
        raise HTTPException(400, "File kosong")
    return _store_document(
        project_id, filename, mime or "text/plain", text, _count_pages(text)
    )


@app.post("/api/projects/{project_id}/documents/text", status_code=201)
def upload_document_text(project_id: str, body: TextDocumentCreate) -> dict[str, Any]:
    if not body.text.strip():
        raise HTTPException(400, "Teks kosong")
    return _store_document(
        project_id,
        body.filename,
        "text/plain",
        body.text,
        _count_pages(body.text),
    )


@app.get("/api/projects/{project_id}/documents")
def list_documents(project_id: str) -> dict[str, Any]:
    with db.db() as conn:
        _get_project_or_404(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM documents WHERE project_id = ? ORDER BY created_at ASC, id ASC",
            (project_id,),
        ).fetchall()
        docs = [_doc_meta(r) for r in rows]
        stats = corpus_mod.corpus_stats(conn, project_id)
    return {"documents": docs, **stats}


@app.get("/api/projects/{project_id}/documents/{doc_id}")
def get_document(
    project_id: str, doc_id: str, include_text: bool = False
) -> dict[str, Any]:
    with db.db() as conn:
        row = _get_document_or_404(conn, project_id, doc_id)
        out = _doc_meta(row)
        if include_text:
            out["text"] = row["text"]
    return out


@app.delete("/api/projects/{project_id}/documents/{doc_id}")
def delete_document(project_id: str, doc_id: str) -> dict[str, Any]:
    with db.db() as conn:
        _get_document_or_404(conn, project_id, doc_id)
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        conn.execute(
            "UPDATE projects SET updated_at = ? WHERE id = ?", (db.now_iso(), project_id)
        )
    return {"deleted": True, "id": doc_id}


@app.get("/api/projects/{project_id}/corpus")
def get_corpus(project_id: str, include_text: bool = False) -> dict[str, Any]:
    with db.db() as conn:
        _get_project_or_404(conn, project_id)
        prefix = corpus_mod.build_corpus_prefix(conn, project_id)
        stats = corpus_mod.corpus_stats(conn, project_id)
    out: dict[str, Any] = {
        "documents": stats["documents"],
        "chars": len(prefix),
        "estimated_tokens": estimate_tokens(prefix),
    }
    if include_text:
        out["text"] = prefix
    return out


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------


@app.post("/api/projects/{project_id}/sessions", status_code=201)
def create_session(project_id: str, body: SessionCreate | None = None) -> dict[str, Any]:
    sid = db.new_id("ses")
    now = db.now_iso()
    title = (body.title if body else "") or ""
    with db.db() as conn:
        _get_project_or_404(conn, project_id)
        conn.execute(
            "INSERT INTO sessions (id, project_id, title, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (sid, project_id, title, now, now),
        )
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
        out = dict(row)
        out["usage"] = _usage_totals(conn, "session_id = ?", (sid,))
    return out


@app.get("/api/projects/{project_id}/sessions")
def list_sessions(project_id: str) -> list[dict[str, Any]]:
    with db.db() as conn:
        _get_project_or_404(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM sessions WHERE project_id = ? ORDER BY updated_at DESC",
            (project_id,),
        ).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["usage"] = _usage_totals(conn, "session_id = ?", (row["id"],))
            item["messages"] = conn.execute(
                "SELECT COUNT(*) AS c FROM messages WHERE session_id = ?", (row["id"],)
            ).fetchone()["c"]
            out.append(item)
    return out


@app.get("/api/sessions/{session_id}")
def get_session(session_id: str) -> dict[str, Any]:
    with db.db() as conn:
        row = _get_session_or_404(conn, session_id)
        out = dict(row)
        out["usage"] = _usage_totals(conn, "session_id = ?", (session_id,))
        out["messages"] = conn.execute(
            "SELECT COUNT(*) AS c FROM messages WHERE session_id = ?", (session_id,)
        ).fetchone()["c"]
    return out


@app.get("/api/sessions/{session_id}/messages")
def list_messages(session_id: str) -> list[dict[str, Any]]:
    with db.db() as conn:
        _get_session_or_404(conn, session_id)
        rows = conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY seq ASC", (session_id,)
        ).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            if item["role"] == "assistant":
                cites = conn.execute(
                    "SELECT * FROM citations WHERE message_id = ? ORDER BY rowid ASC",
                    (item["id"],),
                ).fetchall()
                item["citations"] = [
                    {**dict(c), "verified": bool(c["verified"])} for c in cites
                ]
            out.append(item)
    return out


@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str) -> dict[str, Any]:
    with db.db() as conn:
        _get_session_or_404(conn, session_id)
        conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    return {"deleted": True, "id": session_id}


@app.get("/api/sessions/{session_id}/usage")
def session_usage(session_id: str) -> dict[str, Any]:
    with db.db() as conn:
        _get_session_or_404(conn, session_id)
        return _usage_totals(conn, "session_id = ?", (session_id,))


@app.get("/api/projects/{project_id}/usage")
def project_usage(project_id: str) -> dict[str, Any]:
    with db.db() as conn:
        _get_project_or_404(conn, project_id)
        return _usage_totals(
            conn,
            "session_id IN (SELECT id FROM sessions WHERE project_id = ?)",
            (project_id,),
        )


@app.get("/api/sessions/{session_id}/export")
def export_session(session_id: str) -> PlainTextResponse:
    """Ekspor seluruh percakapan sebagai Markdown."""
    with db.db() as conn:
        session = _get_session_or_404(conn, session_id)
        project = _get_project_or_404(conn, session["project_id"])
        rows = conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY seq ASC", (session_id,)
        ).fetchall()
        lines = [
            f"# {session['title'] or 'Riset'}",
            "",
            f"- Project: {project['name']}",
            f"- Session: {session['id']}",
            f"- Model: {project['model']}",
            f"- Dibuat: {session['created_at']}",
            "",
        ]
        for row in rows:
            if row["role"] == "user":
                lines += ["## Pertanyaan", "", row["content"], ""]
                continue
            lines += ["## Jawaban", "", row["content"], ""]
            if row["role"] == "assistant":
                lines.append(
                    f"_Token: prompt={row['prompt_tokens']} "
                    f"(cached={row['cached_tokens']}), "
                    f"completion={row['completion_tokens']} "
                    f"(reasoning={row['reasoning_tokens']}), "
                    f"biaya=${row['cost_usd']:.6f}_"
                )
                lines.append("")
                cites = conn.execute(
                    "SELECT * FROM citations WHERE message_id = ?", (row["id"],)
                ).fetchall()
                if cites:
                    lines += ["| Klaim | Kutipan | Sumber | Halaman | Terverifikasi |", "|---|---|---|---|---|"]
                    for c in cites:
                        lines.append(
                            f"| {c['claim']} | {c['quote']} | {c['source']} | "
                            f"{c['page']} | {'ya' if c['verified'] else 'TIDAK'} |"
                        )
                    lines.append("")
    return PlainTextResponse(
        "\n".join(lines), media_type="text/markdown; charset=utf-8"
    )


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------


async def _stream_subq(
    api_key: str,
    payload: dict[str, Any],
    session_id: str,
    question: str,
    corpus_prefix: str,
) -> AsyncIterator[str]:
    """Teruskan SSE SubQ apa adanya sambil mengakumulasi content/usage.

    Event tambahan sebelum [DONE]:
        event: meta
        data: {"message_id": ..., "usage": ..., "citations": [...]}
    """
    client = httpx.AsyncClient(timeout=subq.timeout())
    try:
        try:
            stream_cm = client.stream(
                "POST", subq.CHAT_URL, headers=subq.headers(api_key), json=payload
            )
            resp = await stream_cm.__aenter__()
        except httpx.HTTPError as exc:
            yield "event: error\ndata: " + json.dumps(
                {"status": 502, "message": f"Gagal menghubungi SubQ: {type(exc).__name__}"}
            ) + "\n\n"
            return

        try:
            if resp.status_code >= 400:
                raw = await resp.aread()
                yield "event: error\ndata: " + json.dumps(
                    {
                        "status": resp.status_code,
                        "message": subq.error_message(resp.status_code, raw),
                    }
                ) + "\n\n"
                return

            with db.db() as conn:
                _save_user_message(conn, session_id, question)

            content_parts: list[str] = []
            reasoning_parts: list[str] = []
            usage: dict[str, Any] | None = None
            finish_reason: str | None = None

            try:
                async for line in resp.aiter_lines():
                    if line.startswith("data:"):
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                        except (json.JSONDecodeError, ValueError):
                            chunk = None
                        if isinstance(chunk, dict):
                            if chunk.get("usage"):
                                usage = chunk["usage"]
                            choices = chunk.get("choices") or []
                            if choices:
                                c0 = choices[0]
                                if c0.get("finish_reason"):
                                    finish_reason = c0["finish_reason"]
                                delta = c0.get("delta") or {}
                                if delta.get("content"):
                                    content_parts.append(delta["content"])
                                if delta.get("reasoning"):
                                    reasoning_parts.append(delta["reasoning"])
                    yield line + "\n"
            finally:
                content = "".join(content_parts)
                reasoning = "".join(reasoning_parts) or None
                usage_summary = usage_to_cost(usage)
                with db.db() as conn:
                    message_id, verified = _save_assistant_message(
                        conn,
                        session_id,
                        content,
                        reasoning,
                        payload["model"],
                        finish_reason,
                        usage_summary,
                        usage,
                        corpus_prefix,
                    )
                    conn.execute(
                        "UPDATE sessions SET updated_at = ? WHERE id = ?",
                        (db.now_iso(), session_id),
                    )

            meta = {
                "message_id": message_id,
                "usage": usage_summary,
                "citations": verified,
                "model": payload["model"],
            }
            yield "event: meta\ndata: " + json.dumps(meta) + "\n\n"
            yield "data: [DONE]\n\n"
        finally:
            await stream_cm.__aexit__(None, None, None)
    finally:
        await client.aclose()


@app.post("/api/sessions/{session_id}/chat")
async def chat(session_id: str, body: ChatRequest, request: Request):
    api_key = subq.api_key_from_request(request)

    with db.db() as conn:
        session = _get_session_or_404(conn, session_id)
        project = _get_project_or_404(conn, session["project_id"])
        corpus_prefix = corpus_mod.build_corpus_prefix(conn, project["id"])
        messages = _build_messages(
            conn, project, session, body.question, body.include_history
        )

    payload = _build_payload(project, session, body, messages)

    if not body.stream:
        data = await subq.chat_non_stream(api_key, payload)
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        content = msg.get("content") or ""
        reasoning = msg.get("reasoning")
        finish_reason = choice.get("finish_reason")
        usage = data.get("usage")
        usage_summary = usage_to_cost(usage)

        with db.db() as conn:
            _save_user_message(conn, session_id, body.question)
            message_id, verified = _save_assistant_message(
                conn,
                session_id,
                content,
                reasoning,
                payload["model"],
                finish_reason,
                usage_summary,
                usage,
                corpus_prefix,
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?",
                (db.now_iso(), session_id),
            )
            saved = conn.execute(
                "SELECT * FROM messages WHERE id = ?", (message_id,)
            ).fetchone()

        out = dict(saved)
        out["citations"] = verified
        return {
            "message": out,
            "citations": verified,
            "usage": usage_summary,
        }

    return StreamingResponse(
        _stream_subq(api_key, payload, session_id, body.question, corpus_prefix),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
