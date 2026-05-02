"""Org administration routes — owner/admin only."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("/users")
async def list_users() -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.post("/users/invite")
async def invite_user(email: str, role: str) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.delete("/users/{user_id}")
async def remove_user(user_id: str) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/api-keys")
async def list_api_keys() -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.post("/api-keys", status_code=201)
async def create_api_key(name: str, scopes: list[str]) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.delete("/api-keys/{key_id}")
async def revoke_api_key(key_id: str) -> dict:
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")


@router.get("/audit-log/admin")
async def admin_audit_log(limit: int = 200) -> dict:
    """Admin-actions audit log: who invited whom, who created what API key, etc."""
    raise HTTPException(status_code=501, detail="Skeleton — implement in Phase A")
