import uuid
from pydantic import BaseModel

from app.models.enums import UserRole


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class MembershipInfo(BaseModel):
    organization_id: uuid.UUID
    role: UserRole
    is_active: bool


class MeResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    memberships: list[MembershipInfo]
