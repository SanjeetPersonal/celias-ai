"""Load and validate disclosure templates from /data/disclosures/."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator, Optional

from pydantic import ValidationError

from .disclosure import DisclosureTemplate


def disclosure_root() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "disclosures"


def iter_template_files(root: Path | None = None) -> Iterator[Path]:
    """Filenames starting with `_` are skipped (fixture convention)."""
    root = root or disclosure_root()
    if not root.exists():
        return
    for p in sorted(root.glob("*.json")):
        if p.name.startswith("_"):
            continue
        yield p


def load_template(path: Path) -> DisclosureTemplate:
    with path.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    return DisclosureTemplate.model_validate(raw)


def load_all_templates_lenient(
    root: Path | None = None,
) -> tuple[list[DisclosureTemplate], list[tuple[Path, str]]]:
    templates: list[DisclosureTemplate] = []
    errors: list[tuple[Path, str]] = []
    for p in iter_template_files(root):
        try:
            templates.append(load_template(p))
        except ValidationError as e:
            errors.append((p, str(e)))
        except json.JSONDecodeError as e:
            errors.append((p, f"JSON decode error: {e}"))
    return templates, errors


def get_template_by_id(template_id: str) -> Optional[DisclosureTemplate]:
    templates, _ = load_all_templates_lenient()
    for t in templates:
        if t.id == template_id:
            return t
    return None
