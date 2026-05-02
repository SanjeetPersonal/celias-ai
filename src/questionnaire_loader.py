"""Load and validate questionnaire questions from /data/questionnaire/."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator, Optional

from pydantic import ValidationError

from .questionnaire import QuestionnaireQuestion


def questionnaire_root() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "questionnaire"


def iter_question_files(root: Path | None = None) -> Iterator[Path]:
    """Filenames starting with `_` are skipped."""
    root = root or questionnaire_root()
    if not root.exists():
        return
    for p in sorted(root.glob("*.json")):
        if p.name.startswith("_"):
            continue
        yield p


def load_question(path: Path) -> QuestionnaireQuestion:
    with path.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    return QuestionnaireQuestion.model_validate(raw)


def load_all_questions_lenient(
    root: Path | None = None,
) -> tuple[list[QuestionnaireQuestion], list[tuple[Path, str]]]:
    questions: list[QuestionnaireQuestion] = []
    errors: list[tuple[Path, str]] = []
    for p in iter_question_files(root):
        try:
            questions.append(load_question(p))
        except ValidationError as e:
            errors.append((p, str(e)))
        except json.JSONDecodeError as e:
            errors.append((p, f"JSON decode error: {e}"))
    return questions, errors


def get_question_by_id(question_id: str) -> Optional[QuestionnaireQuestion]:
    questions, _ = load_all_questions_lenient()
    for q in questions:
        if q.id == question_id:
            return q
    return None
