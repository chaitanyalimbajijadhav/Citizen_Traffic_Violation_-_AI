import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.citizens import router as citizens_router
from app.api.evidence import router as evidence_router
from app.api.health import router as health_router
from app.api.processing import router as processing_router
from app.api.review import router as review_router
from app.api.violations import router as violations_router
from app.core.config import settings

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    application = FastAPI(
        title="AI Smart Traffic Violation Backend",
        version="2.0.0",
        description="Citizen reporting and administrative review APIs.",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
    )

    application.include_router(health_router, prefix="/api", tags=["Health"])
    application.include_router(auth_router, prefix="/api/auth", tags=["Authentication"])
    application.include_router(citizens_router, prefix="/api/citizens", tags=["Citizens"])
    application.include_router(violations_router, prefix="/api", tags=["Violations"])
    application.include_router(evidence_router, prefix="/api/evidence", tags=["Evidence"])
    application.include_router(admin_router, prefix="/api/admin", tags=["Admin"])
    application.include_router(review_router, prefix="/api/reviews", tags=["Reviews"])
    application.include_router(processing_router, prefix="/api/processing", tags=["Processing"])

    @application.get("/", tags=["Health"])
    def root():
        return {"message": "AI Smart Traffic Violation Backend is running"}

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request,
        exc: RequestValidationError,
    ):
        errors = [
            {"location": error["loc"], "message": error["msg"]}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": errors})

    @application.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled backend error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    return application


app = create_app()
