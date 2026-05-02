"""Change Alerts routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("")
async def list_alerts(profile_id: str | None = None, days: int = 30) -> dict:
    """Alerts affecting this org's customer profiles in the last N days."""
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.post("/{alert_id}/ack")
async def ack_alert(alert_id: str) -> dict:
    """Acknowledge an alert. Records seen_at + acked_at in change_alerts_seen."""
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/upcoming-deadlines")
async def upcoming_deadlines(days: int = 90) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")
