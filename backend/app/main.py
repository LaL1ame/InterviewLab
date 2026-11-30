"""FastAPI application factory."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import update
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import PROJECT_ROOT, settings
from .database import SessionLocal, init_db
from .models import Interview
from .routers import dashboard, interviews, resumes, settings as settings_router, system

logger = logging.getLogger("interviewlab")


class SPAStaticFiles(StaticFiles):
    """Serve the built Vue app, falling back to index.html for client routes."""

    async def get_response(self, path: str, scope):  # type: ignore[override]
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404:
                return await super().get_response("index.html", scope)
            raise


def _reset_stale_processing() -> None:
    with SessionLocal() as db:
        db.execute(
            update(Interview)
            .where(Interview.is_processing.is_(True))
            .values(is_processing=False)
        )
        db.commit()


def create_app() -> FastAPI:
    settings.ensure_dirs()
    init_db()
    _reset_stale_processing()

    app = FastAPI(
        title="InterviewLab",
        version=settings.version,
        description="本地 AI 模拟面试系统",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(system.router)
    app.include_router(settings_router.router)
    app.include_router(resumes.router)
    app.include_router(interviews.router)
    app.include_router(dashboard.router)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = []
        for error in exc.errors():
            location = ".".join(str(part) for part in error.get("loc", []) if part != "body")
            details.append(
                {"field": location or "body", "message": str(error.get("msg", "参数不合法"))}
            )
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "请求参数不合法。",
                    "details": details[:10],
                }
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        detail = exc.detail
        if isinstance(detail, dict) and "message" in detail:
            content = {
                "error": {
                    "code": str(detail.get("code", "HTTP_ERROR")),
                    "message": str(detail["message"]),
                }
            }
        else:
            content = {"error": {"code": "HTTP_ERROR", "message": str(detail)}}
        return JSONResponse(status_code=exc.status_code, content=content)

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "服务器内部错误,请查看后端日志。",
                }
            },
        )

    # HTTPException is handled by Starlette itself and its detail is returned
    # verbatim; our routers always pass {"code", "message"} dicts, and the
    # frontend understands both shapes.

    @app.get("/api")
    def api_root() -> dict:
        return {"name": settings.app_name, "version": settings.version}

    dist = PROJECT_ROOT / "frontend" / "dist"
    if (dist / "index.html").exists():
        app.mount("/", SPAStaticFiles(directory=str(dist), html=True), name="frontend")

    return app


app = create_app()
