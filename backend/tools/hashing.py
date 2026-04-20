from __future__ import annotations

from hashlib import sha256
from pathlib import Path


def hash_file(path: str | Path) -> str:
    """Return the SHA256 hash of file bytes."""
    file_path = Path(path)
    digest = sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()

