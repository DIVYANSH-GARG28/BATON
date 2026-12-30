import os
import uuid
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import hash_password
from app.models import Organization, OrganizationMembership, Station, User
from app.models.enums import UserRole

engine = create_engine(settings.database_url)
with Session(engine) as db:
    org = Organization(name="E2E Org", slug=f"e2e-{uuid.uuid4().hex[:8]}")
    user = User(
        email=os.environ["E2E_EMAIL"],
        full_name="E2E Admin",
        password_hash=hash_password(os.environ["E2E_PASSWORD"]),
    )
    db.add_all([org, user])
    db.flush()
    db.add(
        OrganizationMembership(
            organization_id=org.id, user_id=user.id, role=UserRole.ORG_ADMIN, is_active=True
        )
    )
    db.add(Station(organization_id=org.id, code=f"E2E-{uuid.uuid4().hex[:4]}", name="E2E Hub"))
    db.commit()
