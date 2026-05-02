"""Load and validate customer profiles from /data/profiles/."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator, Optional

from pydantic import ValidationError

from .profile import CustomerProfile


def profile_root() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "profiles"


def iter_profile_files(root: Path | None = None) -> Iterator[Path]:
    """
    Yield JSON profile files. Filenames starting with `_` are treated as
    fixtures and skipped (same convention as the regulation loader).
    """
    root = root or profile_root()
    for p in sorted(root.glob("*.json")):
        if p.name.startswith("_"):
            continue
        yield p


def load_profile(path: Path) -> CustomerProfile:
    with path.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    return CustomerProfile.model_validate(raw)


def load_all_profiles_lenient(
    root: Path | None = None,
) -> tuple[list[CustomerProfile], list[tuple[Path, str]]]:
    profiles: list[CustomerProfile] = []
    errors: list[tuple[Path, str]] = []
    for p in iter_profile_files(root):
        try:
            profiles.append(load_profile(p))
        except ValidationError as e:
            errors.append((p, str(e)))
        except json.JSONDecodeError as e:
            errors.append((p, f"JSON decode error: {e}"))
    return profiles, errors


def get_profile_by_id(profile_id: str) -> Optional[CustomerProfile]:
    profiles, _ = load_all_profiles_lenient()
    for p in profiles:
        if p.id == profile_id:
            return p
    return None
