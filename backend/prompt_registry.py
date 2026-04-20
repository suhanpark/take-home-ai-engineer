from __future__ import annotations

from pathlib import Path

import yaml


PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


class PromptRegistryError(RuntimeError):
    """Raised when prompt loading or interpolation fails."""


def get(prompt_id: str, **variables: str) -> str:
    """Load and render a YAML prompt by id."""
    path = PROMPTS_DIR / f"{prompt_id}.yaml"
    if not path.exists():
        raise PromptRegistryError(f"unknown prompt id: {prompt_id}")

    payload = yaml.safe_load(path.read_text())
    required = {"id", "version", "description", "variables", "content"}
    missing = required.difference(payload)
    if missing:
        raise PromptRegistryError(f"prompt {prompt_id} missing keys: {sorted(missing)}")

    try:
        return str(payload["content"]).format(**variables)
    except KeyError as exc:
        raise PromptRegistryError(
            f"prompt {prompt_id} missing variable value for {exc.args[0]}"
        ) from exc

