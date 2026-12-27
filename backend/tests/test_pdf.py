import io

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.pdf import extract_pdf_text


def make_pdf(text: str | None) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=200)
    if text is not None:
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_extract_pdf_text_returns_page_markers_and_text():
    text, pages = extract_pdf_text(make_pdf("Hello PDF"))
    assert pages == 1
    assert text == "[page 1]\nHello PDF"


def test_extract_pdf_text_rejects_pdf_without_text_layer():
    with pytest.raises(ValueError, match="Teks PDF kosong"):
        extract_pdf_text(make_pdf(None))


def test_extract_pdf_text_rejects_invalid_bytes():
    with pytest.raises(ValueError, match="PDF tidak bisa dibaca"):
        extract_pdf_text(b"not a pdf")
