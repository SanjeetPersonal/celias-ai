"""Load and validate regulation records from /data/regulations/."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from pydantic import ValidationError

from .models import RegulationRecord


def data_root() -> Path:
    """The /data/regulations/ folder, anchored to this package."""
    return Path(__file__).resolve().parent.parent / "data" / "regulations"


def iter_record_files(root: Path | None = None) -> Iterator[Path]:
    """
    Yield JSON record files in /data/regulations/.

    Convention: filenames starting with `_` are treated as test fixtures
    or work-in-progress and are skipped by the loader. This lets developers
    drop scratch files into the data folder without breaking loads.
    """
    root = root or data_root()
    for p in sorted(root.glob("*.json")):
        if p.name.startswith("_"):
            continue
        yield p


def load_record(path: Path) -> RegulationRecord:
    with path.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    return RegulationRecord.model_validate(raw)


def load_all(root: Path | None = None) -> list[RegulationRecord]:
    """Load every record. Raises with a useful message if any record is invalid."""
    records: list[RegulationRecord] = []
    errors: list[tuple[Path, str]] = []
    for p in iter_record_files(root):
        try:
            records.append(load_record(p))
        except ValidationError as e:
            errors.append((p, str(e)))
        except json.JSONDecodeError as e:
            errors.append((p, f"JSON decode error: {e}"))
    if errors:
        msg_lines = ["Failed to load regulation records:"]
        for p, msg in errors:
            msg_lines.append(f"\n  {p.name}:\n    {msg}")
        raise RuntimeError("\n".join(msg_lines))
    return records


def load_all_lenient(root: Path | None = None) -> tuple[list[RegulationRecord], list[tuple[Path, str]]]:
    """Like load_all but returns (records, errors) instead of raising."""
    records: list[RegulationRecord] = []
    errors: list[tuple[Path, str]] = []
    for p in iter_record_files(root):
        try:
            records.append(load_record(p))
        except ValidationError as e:
            errors.append((p, str(e)))
        except json.JSONDecodeError as e:
            errors.append((p, f"JSON decode error: {e}"))
    return records, errors
