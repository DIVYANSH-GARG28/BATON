import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.enums import UserRole
from app.models.identity import OrganizationMembership, User, UserSession

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_PERMISSIONS: dict[UserRole, set[str]] = {
    UserRole.PLATFORM_ADMIN: {
        "org:read",
        "org:manage",
        "battery:read",
        "battery:write",
        "handover:initiate",
        "handover:acknowledge",
        "handover:approve_high_risk",
        "incident:read",
        "incident:write",
        "incident:resolve",
        "reconciliation:write",
        "investigation:run",
        "investigation:approve",
    },
    UserRole.ORG_ADMIN: {
        "org:read",
        "org:manage",
        "battery:read",
        "battery:write",
        "handover:initiate",
        "handover:acknowledge",
        "handover:approve_high_risk",
        "incident:read",
        "incident:write",
        "incident:resolve",
        "reconciliation:write",
        "investigation:run",
        "investigation:approve",
    },
    UserRole.STATION_MANAGER: {
        "org:read",
        "battery:read",
        "battery:write",
        "handover:initiate",
        "handover:acknowledge",
        "handover:approve_high_risk",
        "incident:read",
        "incident:write",
        "reconciliation:write",
    },
    UserRole.STATION_OPERATOR: {
        "org:read",
        "battery:read",
        "handover:initiate",
        "handover:acknowledge",
        "incident:read",
        "incident:write",
        "reconciliation:write",
    },
    UserRole.FLEET_MANAGER: {
        "org:read",
        "battery:read",
        "handover:initiate",
        "handover:acknowledge",
        "incident:read",
        "incident:write",
    },
    UserRole.DRIVER: {
        "org:read",
        "battery:read",
        "handover:initiate",
        "handover:acknowledge",
        "incident:read",
    },
    UserRole.INVESTIGATION_MANAGER: {
        "org:read",
        "battery:read",
        "incident:read",
        "incident:write",
        "incident:resolve",
        "investigation:run",
        "investigation:approve",
    },
}


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession


@dataclass(frozen=True)
class OrgContext:
    user: User
    session: UserSession
    organization_id: uuid.UUID
    membership: OrganizationMembership
    permissions: set[str]


def get_current_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    try:
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
    except (ValueError, KeyError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token")

    session = db.scalar(select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user_id))
    now = datetime.now(timezone.utc)
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or revoked",
        )

    user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User inactive or not found",
        )

    return AuthContext(user=user, session=session)


def get_org_context(
    x_organization_id: uuid.UUID | None = Header(default=None, alias="X-Organization-Id"),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> OrgContext:
    if x_organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Organization-Id header is required",
        )

    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == x_organization_id,
            OrganizationMembership.user_id == auth.user.id,
            OrganizationMembership.is_active.is_(True),
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active membership for this organisation",
        )

    perms = ROLE_PERMISSIONS.get(membership.role, set())
    return OrgContext(
        user=auth.user,
        session=auth.session,
        organization_id=x_organization_id,
        membership=membership,
        permissions=perms,
    )


def require_permission(permission: str):
    def _dependency(org_ctx: OrgContext = Depends(get_org_context)) -> OrgContext:
        if permission not in org_ctx.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission}",
            )
        return org_ctx

    return _dependency
