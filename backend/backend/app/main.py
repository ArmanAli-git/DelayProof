import logging
import os
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db, check_db_connection
from app.routes import delay, certificate, verification, stations
from app.schemas import HealthResponse, ProjectStatusResponse
from app.services.pdf_service import ensure_certificates_dir

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("transport-delay-backend")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.
    Initializes database tables on startup and ensures certificate storage directory exists.
    """
    logger.info("Starting Smart Transport Delay Verification & Certificate System Backend...")
    # Automatically create database tables if they do not exist
    init_db()
    # Ensure generated certificates storage directory exists
    ensure_certificates_dir()
    yield
    logger.info("Shutting down backend...")



# Initialize FastAPI Application
app = FastAPI(
    title="Smart Transport Delay Verification & Certificate System",
    description=(
        "Backend API for verifying public transport delays, issuing verifiable digital "
        "delay certificates, and providing quick QR/code verification."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS Middleware (enables seamless frontend integration during hackathon)
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global Error Handling
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    Handle Pydantic validation errors and return HTTP 400 with descriptive error message.
    """
    error_messages = []
    for err in exc.errors():
        loc = " -> ".join([str(l) for l in err.get("loc", []) if l != "body"])
        msg = err.get("msg", "")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        error_messages.append(f"{loc}: {msg}" if loc else msg)

    detail_str = "; ".join(error_messages) if error_messages else "Invalid request data."
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": detail_str},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """
    Ensure HTTPExceptions (such as 400 Bad Request, 404 Not Found) return clean JSON responses.
    """
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled server error on {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "InternalServerError",
            "message": "An unexpected error occurred. Please try again later.",
            "path": request.url.path,
        },
    )


# ----------------------------------------------
# Root & Health Endpoints
# ----------------------------------------------

@app.get(
    "/",
    response_model=ProjectStatusResponse,
    tags=["System"],
    summary="Project status and entry point",
)
def root():
    """
    Returns general project metadata, status, and API documentation URL.
    """
    return {
        "project": "Smart Transport Delay Verification & Certificate System",
        "status": "running",
        "version": "1.0.0",
        "docs": "/docs",
    }


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"],
    summary="Health check",
)
def health_check():
    """
    Returns standard service health status and PostgreSQL database connection state.
    """
    db_connected = check_db_connection()
    return {
        "status": "ok",
        "database": "connected" if db_connected else "disconnected",
        "timestamp": datetime.now(timezone.utc),
    }


# ----------------------------------------------------
# Register Feature Routers
# Available under /api and root prefixes for maximum hackathon flexibility
# ----------------------------------------------------

# Include routes under /api (e.g. /api/check-delay, /api/delays, /api/certificates, /api/verify)
app.include_router(delay.router, prefix="/api")
app.include_router(certificate.router, prefix="/api")
app.include_router(verification.router, prefix="/api")
app.include_router(stations.router, prefix="/api")
