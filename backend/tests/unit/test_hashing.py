from __future__ import annotations

from pathlib import Path

from backend.tools.hashing import hash_file


def test_hash_file_is_stable(tmp_path: Path) -> None:
    path = tmp_path / "sample.txt"
    path.write_text("hello")

    assert hash_file(path) == hash_file(path)


def test_hash_file_changes_with_content(tmp_path: Path) -> None:
    one = tmp_path / "one.txt"
    two = tmp_path / "two.txt"
    one.write_text("hello")
    two.write_text("goodbye")

    assert hash_file(one) != hash_file(two)

