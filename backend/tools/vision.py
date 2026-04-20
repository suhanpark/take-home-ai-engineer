from __future__ import annotations

import logging
import os
from pathlib import Path
import subprocess
from time import perf_counter

log = logging.getLogger(__name__)


def _extract_with_litellm(path: Path) -> str:
    import base64

    from litellm import completion

    if not os.getenv("HF_TOKEN"):
        raise RuntimeError("HF_TOKEN is not configured")

    encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
    model = os.getenv(
        "BYLLM_VLM_MODEL", "huggingface/Qwen/Qwen3-VL-30B-A3B-Instruct"
    )
    fallback = os.getenv(
        "BYLLM_VLM_FALLBACK", "huggingface/Qwen/Qwen3-VL-4B-Instruct"
    )
    prompt = (
        "Transcribe this claim document faithfully. Preserve structure, numbers, "
        "and note visible corrections or strike-throughs when apparent."
    )
    for current in (model, fallback):
        started = perf_counter()
        log.info("image extractor=litellm file=%s model=%s", path.name, current)
        response = completion(
            model=current,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{encoded}",
                            },
                        },
                    ],
                }
            ],
            temperature=0.0,
        )
        text = response.choices[0].message.content or ""
        if text.strip():
            log.info(
                "image extractor=litellm file=%s model=%s chars=%s elapsed_ms=%s",
                path.name,
                current,
                len(text),
                round((perf_counter() - started) * 1000, 1),
            )
            return text
    return ""


def _extract_with_tesseract(path: Path) -> str:
    started = perf_counter()
    completed = subprocess.run(
        ["tesseract", str(path), "stdout", "--psm", "6"],
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        log.warning("image extractor=tesseract file=%s returncode=%s", path.name, completed.returncode)
        return ""
    text = completed.stdout
    log.info(
        "image extractor=tesseract file=%s chars=%s elapsed_ms=%s",
        path.name,
        len(text),
        round((perf_counter() - started) * 1000, 1),
    )
    return text


def extract_image_text(path: str | Path) -> str:
    """Extract image text with VLM first and local OCR fallback."""
    image_path = Path(path)
    started = perf_counter()
    for name, extractor in (
        ("litellm", _extract_with_litellm),
        ("tesseract", _extract_with_tesseract),
    ):
        try:
            text = extractor(image_path)
        except Exception as exc:  # pragma: no cover - optional dependency path
            log.warning("image extractor %s failed for %s: %s", name, image_path.name, exc)
            continue
        if text.strip():
            log.info(
                "image extraction selected extractor=%s file=%s chars=%s elapsed_ms=%s",
                name,
                image_path.name,
                len(text),
                round((perf_counter() - started) * 1000, 1),
            )
            return text
    log.warning(
        "image extraction produced no usable text file=%s elapsed_ms=%s",
        image_path.name,
        round((perf_counter() - started) * 1000, 1),
    )
    return ""
