"""
RBAC enforcement — role + scope decorators.

Phase A: implement require_role() and require_scope() as FastAPI dependencies
that read from request.state and raise 403 on mismatch.
"""

from __future__ import annotations

from enum import Enum


class Role(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    COMPLIANCE = "compliance"
    ENGINEERING = "engineering"
    VIEWER = "viewer"


class Scope(str, Enum):
    POSTURE_READ = "posture:read"
    POSTURE_WRITE = "posture:write"
    DISCLOSURE_RENDER = "disclosure:render"
    QUESTIONNAIRE_AUTOCOMPLETE = "questionnaire:autocomplete"
    AUDIT_LOG_APPEND = "audit-log:append"
    AUDIT_LOG_VERIFY = "audit-log:verify"
    AUDIT_LOG_EXPORT = "audit-log:export"
    ARTIFACTS_GENERATE = "artifacts:generate"
    PROFILES_WRITE = "profiles:write"
    ADMIN = "admin"


def require_role(*allowed: Role):
    """FastAPI dependency factory. Phase A: implement."""
    raise NotImplementedError("Phase A — see backend/README.md")


def require_scope(*required: Scope):
    """FastAPI dependency factory. Phase A: implement."""
    raise NotImplementedError("Phase A — see backend/README.md")
