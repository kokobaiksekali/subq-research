import sqlite3

from app import config, corpus, db
from app.cost import estimate_tokens


def test_format_document():
    doc = {"id": "doc_1", "filename": "paper.pdf", "pages": 3, "text": "[page 1]\nHalo"}
    out = corpus.format_document(doc)
    assert out.startswith('<document id="doc_1" filename="paper.pdf" pages="3">')
    assert out.endswith("</document>")
    assert "[page 1]\nHalo" in out


def test_build_system_message_without_corpus():
    out = corpus.build_system_message("Kamu peneliti.", "")
    assert out == "Kamu peneliti."


def test_build_system_message_with_corpus():
    out = corpus.build_system_message("Kamu peneliti.", "<document id=\"doc_1\">x</document>")
    assert "Kamu peneliti." in out
    assert "# KORPUS DOKUMEN" in out
    assert '<document id="doc_1">x</document>' in out


def test_corpus_prefix_order_is_deterministic(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(db, "_initialized", False)
    db.init_db()
    with db.db() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, model, reasoning_effort, created_at, updated_at) "
            "VALUES ('p1','P','m','high','2026-01-01','2026-01-01')"
        )
        for did, name, created, text in [
            ("doc_b", "b.md", "2026-01-02", "BBB"),
            ("doc_a", "a.md", "2026-01-01", "AAA"),
        ]:
            conn.execute(
                "INSERT INTO documents (id, project_id, filename, mime_type, pages, chars, "
                "estimated_tokens, sha256, text, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (did, "p1", name, "text/plain", 0, len(text), estimate_tokens(text), did, text, created),
            )
        prefix = corpus.build_corpus_prefix(conn, "p1")
    assert prefix.index('id="doc_a"') < prefix.index('id="doc_b"')
    assert "AAA" in prefix and "BBB" in prefix


def test_corpus_stats(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t2.db")
    monkeypatch.setattr(db, "_initialized", False)
    db.init_db()
    with db.db() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, model, reasoning_effort, created_at, updated_at) "
            "VALUES ('p1','P','m','high','2026-01-01','2026-01-01')"
        )
        conn.execute(
            "INSERT INTO documents (id, project_id, filename, mime_type, pages, chars, "
            "estimated_tokens, sha256, text, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("d1", "p1", "a.md", "text/plain", 0, 4000, 1000, "x", "a" * 4000, "2026-01-01"),
        )
        stats = corpus.corpus_stats(conn, "p1")
    assert stats == {"documents": 1, "chars": 4000, "estimated_tokens": 1000}
