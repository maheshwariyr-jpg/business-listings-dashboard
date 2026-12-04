import logging

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.routers import dashboard, listings
from app.schemas import HealthStatus

MAX_REQUEST_BYTES = 2 * 1024 * 1024

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Business Listings API",
    description="Bulk import, browse and report on business listings stored in MySQL.",
    version="1.0.0",
)


@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length")
        if length is None:
            return JSONResponse({"detail": "Content-Length header is required"}, status_code=411)
        if not (length.isascii() and length.isdigit()):
            return JSONResponse({"detail": "Invalid Content-Length header"}, status_code=400)
        if int(length) > MAX_REQUEST_BYTES:
            return JSONResponse({"detail": "Request body is larger than 2 MB"}, status_code=413)
    return await call_next(request)


# Added after the size limit so that CORS headers are present on its error responses too.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(SQLAlchemyError)
def handle_database_error(request: Request, error: SQLAlchemyError):
    # Details go to the server log only; clients never see SQL or connection strings.
    logger.error("Database error on %s %s", request.method, request.url.path, exc_info=error)
    if isinstance(error, OperationalError):
        return JSONResponse({"detail": "The database is unavailable"}, status_code=503)
    return JSONResponse({"detail": "A database error occurred"}, status_code=500)


@app.get(
    "/api/health",
    response_model=HealthStatus,
    responses={503: {"model": HealthStatus}},
    tags=["Health"],
)
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Health check could not reach the database")
        return JSONResponse({"status": "error", "database": "disconnected"}, status_code=503)
    return {"status": "ok", "database": "connected"}


app.include_router(listings.router)
app.include_router(dashboard.router)
