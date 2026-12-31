"""RouteMind FastAPI application entry point."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import get_settings
from app.connectors.base import utc_now_iso
from app.data.seed_network import seed_digital_twin
from app.database import SessionLocal, init_db
from app.routers.auth import router as auth_router
from app.routers.eval import router as eval_router
from app.routers.live import router as live_router
from app.routers.network import network_router, shipments_router
from app.routers.runs import router as runs_router
from app.schemas import HealthResponse

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_digital_twin(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Autonomous supply chain disruption & rerouting platform backed by real live hazard and marine weather feeds.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(live_router)
app.include_router(network_router)
app.include_router(shipments_router)
app.include_router(runs_router)
app.include_router(eval_router)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health_check() -> HealthResponse:
    """Verify server liveness, database connectivity, and config flags."""
    db_status = "ok"
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover
        db_status = f"error: {exc}"

    return HealthResponse(
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database=db_status,
        llm_configured=bool(settings.gemini_api_key.strip()),
        timestamp=utc_now_iso(),
    )


# Serve built React SPA automatically in single-container / production builds
_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    _assets_dir = _FRONTEND_DIST / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=_assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate = _FRONTEND_DIST / full_path
        if full_path and candidate.is_file() and _FRONTEND_DIST in candidate.resolve().parents:
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST / "index.html")
