from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .auth import ensure_demo_admin_user
from .config import get_settings
from .database import close_db_clients, ensure_indexes
from .routers import (
    academic,
    auth,
    constraints,
    dashboard,
    demo,
    electives,
    exports,
    facilities,
    shifts,
    subjects,
    teachers,
    timetable,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("timetable.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        ensure_indexes()
        ensure_demo_admin_user()
        logger.info("Database indexes and demo admin verified.")
    except Exception as exc:
        logger.warning("Startup DB initialization warning: %s", exc)
    yield
    close_db_clients()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Intelligent College Timetable Generator & Management System",
        version="1.0.0",
        description="Department-wide OR-Tools CP-SAT College Timetable Management API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router)
    app.include_router(dashboard.router)
    app.include_router(academic.router)
    app.include_router(subjects.router)
    app.include_router(teachers.router)
    app.include_router(facilities.router)
    app.include_router(shifts.router)
    app.include_router(electives.router)
    app.include_router(constraints.router)
    app.include_router(timetable.router)
    app.include_router(exports.router)
    app.include_router(demo.router)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": f"Server error: {type(exc).__name__}: {exc}"},
        )

    @app.get("/api/health")
    def health():
        return {"status": "ok", "service": "college-timetable-api"}

    return app


app = create_app()
