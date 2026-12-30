from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.permissions import AuthContext, get_current_auth
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    verify_password,
)
from app.models.identity import OrganizationMembership, User, UserSession
from app.schemas.auth import LoginRequest, MeResponse, MembershipInfo, RefreshRequest, TokenResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/demo-bootstrap")
def demo_bootstrap(db: Session = Depends(get_db)) -> dict:
    """Staging-only helper to initialize schema & demo@baton.in on Neon."""
    if settings.app_env == "production":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Disabled in production")

    from app.core.database import Base, engine
    from app.core.security import hash_password
    from app.models import Organization, OrganizationMembership, Station, User
    from app.models.enums import UserRole

    Base.metadata.create_all(bind=engine)
    existing = db.scalar(select(User).where(User.email == "demo@baton.in"))
    if existing is None:
        org = Organization(name="BATON Demo Org", slug="baton-demo-org", is_demo=True)
        user = User(
            email="demo@baton.in",
            full_name="Demo Admin",
            password_hash=hash_password("DemoPassword123!"),
        )
        db.add_all([org, user])
        db.flush()
        db.add(
            OrganizationMembership(
                organization_id=org.id,
                user_id=user.id,
                role=UserRole.ORG_ADMIN,
                is_active=True,
            )
        )
        st = Station(organization_id=org.id, code="BLR-HUB-01", name="Bengaluru Hub 1")
        db.add(st)
        db.flush()

        from app.models.custody import Battery, CustodyRecord
        from app.models.enums import CustodyStatus, HolderType

        for idx in (1, 2):
            bat = Battery(
                organization_id=org.id,
                serial_number=f"BAT-DEMO-00{idx}",
                qr_code=f"QR-DEMO-00{idx}",
                battery_type="LFP_48V",
                is_demo=True,
            )
            db.add(bat)
            db.flush()
            cust = CustodyRecord(
                battery_id=bat.id,
                holder_type=HolderType.STATION,
                holder_station_id=st.id,
                accountable_org_id=org.id,
                status=CustodyStatus.ACTIVE,
            )
            db.add(cust)
            db.flush()
            bat.current_custody_id = cust.id
        db.commit()
    return {"status": "ready"}


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    raw_refresh = generate_refresh_token()
    session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_refresh_token(raw_refresh),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    response.set_cookie(
        key="baton_refresh_token",
        value=raw_refresh,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 86400,
    )
    access_token = create_access_token(user_id=user.id, session_id=session.id)
    return TokenResponse(access_token=access_token, refresh_token=raw_refresh)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    token_hash = hash_refresh_token(payload.refresh_token)
    session = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == token_hash))
    now = datetime.now(timezone.utc)
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user = db.scalar(select(User).where(User.id == session.user_id, User.is_active.is_(True)))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")

    # Rotate refresh token
    new_raw_refresh = generate_refresh_token()
    session.refresh_token_hash = hash_refresh_token(new_raw_refresh)
    session.expires_at = now + timedelta(days=settings.refresh_token_expire_days)
    db.commit()

    access_token = create_access_token(user_id=user.id, session_id=session.id)
    return TokenResponse(access_token=access_token, refresh_token=new_raw_refresh)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> None:
    auth.session.revoked_at = datetime.now(timezone.utc)
    db.commit()
    response.delete_cookie("baton_refresh_token")


@router.get("/me", response_model=MeResponse)
def get_me(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)) -> MeResponse:
    memberships = db.scalars(
        select(OrganizationMembership).where(OrganizationMembership.user_id == auth.user.id)
    ).all()
    return MeResponse(
        id=auth.user.id,
        email=auth.user.email,
        full_name=auth.user.full_name,
        memberships=[
            MembershipInfo(
                organization_id=m.organization_id,
                role=m.role,
                is_active=m.is_active,
            )
            for m in memberships
        ],
    )
