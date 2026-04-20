from __future__ import annotations

import importlib.util
import os
import sys


def _check_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def main() -> int:
    """Run a lightweight stack sanity check."""
    checks = {
        "HF_TOKEN": bool(os.getenv("HF_TOKEN")),
        "GROQ_API_KEY": bool(os.getenv("GROQ_API_KEY")),
        "fastapi": _check_module("fastapi"),
        "sqlmodel": _check_module("sqlmodel"),
        "yaml": _check_module("yaml"),
        "PIL": _check_module("PIL"),
    }
    failed = [name for name, ok in checks.items() if not ok]
    for name, ok in checks.items():
        print(f"{name}: {'PASS' if ok else 'FAIL'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

