"""Vendor Questionnaire Autocomplete routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("/questions")
async def list_questions(category: str | None = None) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.post("/autocomplete", status_code=201)
async def autocomplete_questionnaire(profile_id: str, question_ids: list[str] | None = None, inputs: dict = None) -> dict:
    """
    Draft answers for canonical questions against a customer profile.

    Phase A: delegates to src.questionnaire.autocomplete(). Persists the draft
    to questionnaire_drafts. Returns the AutocompleteReport.
    """
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.post("/autocomplete/from-document", status_code=201)
async def autocomplete_from_document(profile_id: str) -> dict:
    """
    Phase B feature: customer uploads a hospital security questionnaire as
    Word/PDF/Excel; backend extracts questions, fuzzy-matches them to
    canonical questions, and produces draft answers.
    """
    raise HTTPException(status_code=501, detail="Phase B — see roadmap")
