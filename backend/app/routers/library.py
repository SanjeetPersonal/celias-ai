"""Disclosure Library routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("/templates")
async def list_templates(
    jurisdiction: str | None = None,
    vendor_type: str | None = None,
    medium: str | None = None,
) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/templates/{template_id}")
async def get_template(template_id: str) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.post("/templates/{template_id}/render")
async def render_template(template_id: str, variant: str, values: dict) -> dict:
    """
    Render a template variant with placeholder values.

    Phase A: delegates to src.disclosure.render_template(). Returns the
    rendered text plus counsel_review_status and disclaimer_text.
    """
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/templates/for-profile/{profile_id}")
async def templates_for_profile(profile_id: str) -> dict:
    """Every disclosure template applicable to this customer profile."""
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")
