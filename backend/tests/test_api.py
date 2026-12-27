import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, db, main, subq

DOC_TEXT = (
    "[page 1]\n"
    "SubQ Savant scores 92.6% on RULER at 4M tokens. "
    "Cached input costs $0.005 per million tokens.\n"
)

STRUCTURED_CONTENT = json.dumps(
    {
        "answer": "Savant mendapat 92.6% pada RULER di 4M token.",
        "claims": [
            {
                "claim": "Akurasi RULER 92.6% di 4M token",
                "quote": "scores 92.6% on RULER at 4M tokens",
                "source": "paper.md",
                "page": "1",
            },
            {
                "claim": "Harga cached salah",
                "quote": "costs $99 per million tokens",
                "source": "paper.md",
                "page": "1",
            },
        ],
        "insufficient_evidence": False,
        "open_questions": [],
    }
)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(db, "_initialized", False)
    monkeypatch.delenv("SUBQ_API_KEY", raising=False)
    with TestClient(main.app) as c:
        yield c


@pytest.fixture()
def project_id(client):
    r = client.post(
        "/api/projects",
        json={
            "name": "Riset Uji",
            "system_prompt": "Kamu peneliti yang hanya memakai korpus.",
        },
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    r = client.post(
        f"/api/projects/{pid}/documents/text",
        json={"filename": "paper.md", "text": DOC_TEXT},
    )
    assert r.status_code == 201, r.text
    return pid


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["env_api_key_configured"] is False


def test_requires_api_key(client, project_id):
    r = client.post(f"/api/projects/{project_id}/sessions", json={})
    sid = r.json()["id"]
    r = client.post(f"/api/sessions/{sid}/chat", json={"question": "Halo", "stream": False})
    assert r.status_code == 400


def test_models_uses_header_key(client, monkeypatch):
    captured = {}

    async def fake_fetch_models(api_key):
        captured["key"] = api_key
        return [{"id": "subq-savant-1.4"}]

    monkeypatch.setattr(subq, "fetch_models", fake_fetch_models)
    r = client.get("/api/models", headers={"X-SubQ-Api-Key": "sk-test-123"})
    assert r.status_code == 200
    assert r.json()["data"][0]["id"] == "subq-savant-1.4"
    assert captured["key"] == "sk-test-123"


def test_document_upload_dedupe_and_corpus(client, project_id):
    r = client.post(
        f"/api/projects/{project_id}/documents/text",
        json={"filename": "paper.md", "text": DOC_TEXT},
    )
    assert r.status_code == 409

    r = client.get(f"/api/projects/{project_id}/documents")
    body = r.json()
    assert body["document_count"] == 1
    assert len(body["documents"]) == 1
    assert body["documents"][0]["filename"] == "paper.md"
    assert body["estimated_tokens"] > 0

    r = client.get(f"/api/projects/{project_id}/corpus")
    assert r.status_code == 200
    assert "text" not in r.json()
    r = client.get(f"/api/projects/{project_id}/corpus?include_text=true")
    assert "SubQ Savant scores 92.6%" in r.json()["text"]


def test_chat_non_stream_and_citations(client, project_id, monkeypatch):
    payloads = []

    async def fake_chat(api_key, payload):
        payloads.append(payload)
        return {
            "id": "chatcmpl-test",
            "model": payload["model"],
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": STRUCTURED_CONTENT,
                        "reasoning": "rt1.test_reasoning",
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 500,
                "completion_tokens": 120,
                "total_tokens": 620,
                "prompt_tokens_details": {"cached_tokens": 400},
                "completion_tokens_details": {"reasoning_tokens": 80},
            },
        }

    monkeypatch.setattr(subq, "chat_non_stream", fake_chat)

    sid = client.post(f"/api/projects/{project_id}/sessions", json={"title": "Sesi 1"}).json()["id"]
    r = client.post(
        f"/api/sessions/{sid}/chat",
        headers={"X-SubQ-Api-Key": "sk-test-123"},
        json={"question": "Berapa skor RULER?", "stream": False, "structured": True},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["message"]["role"] == "assistant"
    assert body["usage"]["prompt_tokens"] == 500
    assert body["usage"]["cached_tokens"] == 400
    assert body["usage"]["reasoning_tokens"] == 80
    assert len(body["citations"]) == 2
    assert body["citations"][0]["verified"] is True
    assert body["citations"][1]["verified"] is False

    sent = payloads[0]
    assert sent["prompt_cache_key"] == sid
    assert sent["reasoning_effort"] == "high"
    assert "temperature" not in sent
    assert sent["response_format"]["type"] == "json_schema"
    assert sent["messages"][0]["role"] == "system"
    assert "# KORPUS DOKUMEN" in sent["messages"][0]["content"]
    assert sent["messages"][-1] == {"role": "user", "content": "Berapa skor RULER?"}

    # Turn kedua harus membawa reasoning assistant apa adanya.
    r = client.post(
        f"/api/sessions/{sid}/chat",
        headers={"X-SubQ-Api-Key": "sk-test-123"},
        json={"question": "Ulangi singkat", "stream": False},
    )
    assert r.status_code == 200, r.text
    sent2 = payloads[1]
    assistant_msgs = [m for m in sent2["messages"] if m["role"] == "assistant"]
    assert len(assistant_msgs) == 1
    assert assistant_msgs[0]["reasoning"] == "rt1.test_reasoning"

    msgs = client.get(f"/api/sessions/{sid}/messages").json()
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert msgs[1]["citations"][0]["verified"] is True

    usage = client.get(f"/api/sessions/{sid}/usage").json()
    assert usage["requests"] == 2
    assert usage["prompt_tokens"] == 1000

    export = client.get(f"/api/sessions/{sid}/export")
    assert export.status_code == 200
    assert "## Pertanyaan" in export.text
    assert "## Jawaban" in export.text


def test_chat_stream_passthrough(client, project_id, monkeypatch):
    chunks = [
        {
            "id": "chatcmpl-s",
            "object": "chat.completion.chunk",
            "choices": [
                {"index": 0, "delta": {"reasoning": "rt1.streamed"}, "finish_reason": None}
            ],
        },
        {
            "id": "chatcmpl-s",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {"content": "Halo"}, "finish_reason": None}],
        },
        {
            "id": "chatcmpl-s",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        },
        {
            "id": "chatcmpl-s",
            "object": "chat.completion.chunk",
            "choices": [],
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 20,
                "total_tokens": 120,
                "prompt_tokens_details": {"cached_tokens": 50},
                "completion_tokens_details": {"reasoning_tokens": 10},
            },
        },
    ]
    sse = "".join("data: " + json.dumps(c) + "\n\n" for c in chunks) + "data: [DONE]\n\n"
    captured = {}

    async def handler(request):
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, content=sse.encode()
        )

    real_client = httpx.AsyncClient

    def make_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(main.httpx, "AsyncClient", make_client)

    sid = client.post(f"/api/projects/{project_id}/sessions", json={}).json()["id"]
    r = client.post(
        f"/api/sessions/{sid}/chat",
        headers={"X-SubQ-Api-Key": "sk-test-123"},
        json={"question": "Halo?", "stream": True},
    )
    assert r.status_code == 200, r.text
    text = r.text
    assert '"content": "Halo"' in text or '"content":"Halo"' in text
    assert "event: meta" in text
    assert text.rstrip().endswith("data: [DONE]")

    sent = captured["body"]
    assert sent["stream"] is True
    assert sent["stream_options"] == {"include_usage": True}
    assert sent["prompt_cache_key"] == sid

    msgs = client.get(f"/api/sessions/{sid}/messages").json()
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[1]["content"] == "Halo"
    assert msgs[1]["reasoning"] == "rt1.streamed"
    assert msgs[1]["cached_tokens"] == 50
    assert msgs[1]["cost_usd"] > 0


def test_chat_stream_upstream_error(client, project_id, monkeypatch):
    async def handler(request):
        return httpx.Response(
            400,
            headers={"content-type": "application/json"},
            content=json.dumps(
                {"error": {"message": "bad param", "type": "invalid_request_error", "code": "unsupported_value"}}
            ).encode(),
        )

    real_client = httpx.AsyncClient

    def make_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(main.httpx, "AsyncClient", make_client)

    sid = client.post(f"/api/projects/{project_id}/sessions", json={}).json()["id"]
    r = client.post(
        f"/api/sessions/{sid}/chat",
        headers={"X-SubQ-Api-Key": "sk-test-123"},
        json={"question": "Halo?", "stream": True},
    )
    assert r.status_code == 200
    assert "event: error" in r.text
    assert "unsupported_value" in r.text

    msgs = client.get(f"/api/sessions/{sid}/messages").json()
    assert msgs == []


def test_credentials_are_not_leaked(client, project_id, monkeypatch):
    SECRET = "sk-proj-SUPERSECRETVALUE123"
    captured = {}

    async def fake_fetch_models(api_key):
        captured["key"] = api_key
        raise main.HTTPException(401, "SubQ API error 401: invalid_api_key")

    monkeypatch.setattr(subq, "fetch_models", fake_fetch_models)
    r = client.get("/api/models", headers={"X-SubQ-Api-Key": SECRET})
    assert r.status_code == 401
    assert SECRET not in r.text
    assert captured["key"] == SECRET
