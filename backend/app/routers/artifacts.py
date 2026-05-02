"""Artifact Factory routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.post("/model-card", status_code=201)
async def generate_model_card(profile_id: str, performance: dict, skip_posture: bool = False) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.post("/bias-report", status_code=201)
async def generate_bias_report(profile_id: str, performance: dict) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.post("/posture-summary", status_code=201)
async def generate_posture_summary(profile_id: str) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")
