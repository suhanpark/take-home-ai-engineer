from __future__ import annotations

from functools import lru_cache
import logging
from pathlib import Path
import subprocess
from time import perf_counter

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_docling_converter():
    from docling.document_converter import DocumentConverter

    log.info("initializing shared docling converter")
    return DocumentConverter()


def _extract_with_docling(path: Path) -> str:
    started = perf_counter()
    converter = _get_docling_converter()
    result = converter.convert(str(path))
    text = result.document.export_to_markdown()
    log.info(
        "pdf extractor=docling file=%s chars=%s elapsed_ms=%s",
        path.name,
        len(text),
        round((perf_counter() - started) * 1000, 1),
    )
    return text


def _extract_with_pdfplumber(path: Path) -> str:
    import pdfplumber

    started = perf_counter()
    pages: list[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if text.strip():
                pages.append(text)
    text = "\n\n".join(pages)
    log.info(
        "pdf extractor=pdfplumber file=%s chars=%s elapsed_ms=%s",
        path.name,
        len(text),
        round((perf_counter() - started) * 1000, 1),
    )
    return text


def _extract_with_pdftotext(path: Path) -> str:
    started = perf_counter()
    completed = subprocess.run(
        ["pdftotext", str(path), "-"],
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        log.warning("pdf extractor=pdftotext file=%s returncode=%s", path.name, completed.returncode)
        return ""
    text = completed.stdout
    log.info(
        "pdf extractor=pdftotext file=%s chars=%s elapsed_ms=%s",
        path.name,
        len(text),
        round((perf_counter() - started) * 1000, 1),
    )
    return text


def extract_pdf_text(path: str | Path) -> str:
    """Extract PDF text with docling first, pdfplumber second, CLI fallback last."""
    pdf_path = Path(path)
    started = perf_counter()
    extractors = (
        ("docling", _extract_with_docling),
        ("pdfplumber", _extract_with_pdfplumber),
        ("pdftotext", _extract_with_pdftotext),
    )
    for name, extractor in extractors:
        try:
            text = extractor(pdf_path)
        except Exception as exc:  # pragma: no cover - optional dependency path
            log.warning("pdf extractor %s failed for %s: %s", name, pdf_path.name, exc)
            continue
        if len(text.strip()) >= 40:
            log.info(
                "pdf extraction selected extractor=%s file=%s chars=%s elapsed_ms=%s",
                name,
                pdf_path.name,
                len(text),
                round((perf_counter() - started) * 1000, 1),
            )
            return text
    log.warning(
        "pdf extraction produced no usable text file=%s elapsed_ms=%s",
        pdf_path.name,
        round((perf_counter() - started) * 1000, 1),
    )
    return ""
