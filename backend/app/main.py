from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings

from app.api.v1.auth import router as auth_router
from app.api.v1.batteries import router as batteries_router
from app.api.v1.demo import router as demo_router
from app.api.v1.evidence import router as evidence_router
from app.api.v1.gaps import router as gaps_router
from app.api.v1.handovers import router as handovers_router
from app.api.v1.incidents import router as incidents_router
from app.api.v1.investigations import router as investigations_router
from app.api.v1.reconciliations import router as reconciliations_router
from app.api.v1.stations import router as stations_router
from app.core.database import check_db_health

app = FastAPI(
    title="BATON 2.0 API",
    version="0.1.0",
    description="Battery Accountability & Transfer Operations Network",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

app.include_router(auth_router)
app.include_router(batteries_router)
app.include_router(demo_router)
app.include_router(handovers_router)
app.include_router(incidents_router)
app.include_router(evidence_router)
app.include_router(reconciliations_router)
app.include_router(stations_router)
app.include_router(gaps_router)
app.include_router(investigations_router)


@app.get("/health")
def health_check() -> JSONResponse:
    ok, error = check_db_health()
    if ok:
        return JSONResponse(status_code=200, content={"status": "ok", "database": "connected"})
    return JSONResponse(
        status_code=503,
        content={"status": "degraded", "database": "unavailable", "detail": error},
    )
