from app.citations import (
    extract_claims,
    parse_structured_content,
    sanitize_page,
    sanitize_source,
    verify_claims,
    verify_quote,
)

CORPUS = (
    "The model scores 92.6% on RULER at 4M tokens. "
    "Cached input costs $0.005 per million tokens. "
    "Sparse attention keeps compute per token constant."
)


def test_verify_quote_exact():
    ok, reason = verify_quote("scores 92.6% on RULER", CORPUS)
    assert ok, reason


def test_verify_quote_case_and_whitespace_insensitive():
    ok, _ = verify_quote("  SCORES   92.6% on\nRULER  ", CORPUS)
    assert ok


def test_verify_quote_ellipsis():
    ok, _ = verify_quote("92.6% on RULER ... Cached input costs", CORPUS)
    assert ok


def test_verify_quote_missing():
    ok, reason = verify_quote("scores 99.9% on RULER", CORPUS)
    assert not ok
    assert "tidak ditemukan" in reason


def test_verify_quote_empty():
    ok, reason = verify_quote("", CORPUS)
    assert not ok
    assert reason == "kutipan kosong"


def test_parse_structured_content_with_code_fence():
    raw = '```json\n{"answer":"ok","claims":[],"insufficient_evidence":false,"open_questions":[]}\n```'
    data = parse_structured_content(raw)
    assert data is not None and data["answer"] == "ok"


def test_parse_structured_content_invalid():
    assert parse_structured_content("bukan json") is None
    assert parse_structured_content("[1,2,3]") is None


def test_extract_claims_and_verify():
    content = (
        '{"answer":"x","claims":['
        '{"claim":"Akurasi RULER tinggi","quote":"scores 92.6% on RULER","source":"a.pdf","page":"3"},'
        '{"claim":"Harga salah","quote":"costs $9 per million","source":"a.pdf","page":"4"}'
        '],"insufficient_evidence":false,"open_questions":[]}'
    )
    claims = extract_claims(content)
    assert len(claims) == 2
    results = verify_claims(claims, CORPUS)
    assert results[0]["verified"] is True
    assert results[1]["verified"] is False


def test_sanitize_page_keeps_numbers_only():
    assert sanitize_page("3") == "3"
    assert sanitize_page(" halaman 2 ") == "2"
    assert sanitize_page("hlm. 4") == "4"
    assert sanitize_page("1-2") == "1-2"
    assert sanitize_page("، 1 }, { ") == ""
    assert sanitize_page("insufficient_evidence") == ""
    assert sanitize_page("page") == ""
    assert sanitize_page("") == ""


def test_sanitize_source_drops_page_suffix():
    assert sanitize_source("catatan-savant.md, halaman 1") == "catatan-savant.md"
    assert sanitize_source("laporan.pdf hlm. 12") == "laporan.pdf"
    assert sanitize_source("a.pdf") == "a.pdf"


def test_extract_claims_cleans_page_and_source():
    content = (
        '{"answer":"x","claims":['
        '{"claim":"Skor tinggi","quote":"scores 92.6% on RULER",'
        '"source":"a.pdf, halaman 3","page":"، 1 }, { "}'
        '],"insufficient_evidence":false,"open_questions":[]}'
    )
    claims = extract_claims(content)
    assert claims[0]["source"] == "a.pdf"
    assert claims[0]["page"] == ""
