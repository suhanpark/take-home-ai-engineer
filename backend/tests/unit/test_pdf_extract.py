from __future__ import annotations

from pathlib import Path

from backend.tools import pdf_extract


def test_docling_converter_is_cached(monkeypatch, tmp_path: Path) -> None:
    init_count = 0

    class FakeDocument:
        def export_to_markdown(self) -> str:
            return "enough extracted text to satisfy the length threshold"

    class FakeResult:
        document = FakeDocument()

    class FakeConverter:
        def __init__(self) -> None:
            nonlocal init_count
            init_count += 1

        def convert(self, _: str) -> FakeResult:
            return FakeResult()

    pdf_extract._get_docling_converter.cache_clear()
    monkeypatch.setattr(pdf_extract, "_get_docling_converter", pdf_extract.lru_cache(maxsize=1)(FakeConverter))

    first = tmp_path / "first.pdf"
    second = tmp_path / "second.pdf"
    first.write_text("placeholder")
    second.write_text("placeholder")

    assert pdf_extract._extract_with_docling(first).startswith("enough extracted text")
    assert pdf_extract._extract_with_docling(second).startswith("enough extracted text")
    assert init_count == 1
