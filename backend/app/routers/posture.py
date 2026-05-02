"""Posture Engine routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.post("/runs", status_code=201)
async def run_posture(profile_id: str) -> dict:
    """
    Run the Posture Engine against a customer profile.

    Phase A: delegates to src.posture.assess_posture(), persists the run to
    posture_runs, returns the rendered report.

    Returns:
        PostureReport JSON. X-Celias-Counsel-Review-Pending: true header set
        if any matched record is pending-outside-counsel.
    """
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/runs/{run_id}")
async def get_posture_run(run_id: str) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/runs")
async def list_posture_runs(profile_id: str | None = None, limit: int = 50) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")
