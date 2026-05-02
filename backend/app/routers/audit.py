"""Tamper-Evident Audit Log routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.post("/append", status_code=201)
async def append_entry(entry: dict) -> dict:
    """
    Append a new entry to this org's audit log chain.

    Phase A: delegates to src.audit_log.AuditLog.append(). Sequence number
    and hash chain managed in audit_log_chain_metadata.
    """
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/verify")
async def verify_chain() -> dict:
    """Walk the chain and confirm integrity. Returns ChainVerification."""
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/export")
async def export_chain(start: int | None = None, end: int | None = None) -> dict:
    """Signed bundle suitable for delivery to regulators or auditors."""
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/entries")
async def list_entries(limit: int = 100, before: str | None = None) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")
