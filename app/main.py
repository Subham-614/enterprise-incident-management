"""
FastAPI application entry point.

Registers routers, initializes the database, and configures logging.
Start with: uvicorn app.main:app --reload
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routers import incidents, engineers, dashboard

# ─── Logging Configuration ──────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ─── Lifespan ───────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Modern FastAPI lifespan event handler.
    Replaces the deprecated @app.on_event("startup") pattern.
    """
    init_db()
    logger.info("Enterprise Incident Management System started.")
    yield


# ─── Application Factory ────────────────────────────────────────────────────────

app = FastAPI(
    title="Enterprise Incident Management System",
    description=(
        "A REST API for tracking, managing, and resolving enterprise IT incidents. "
        "Features SLA tracking, engineer assignment, status workflows, and dashboard analytics."
    ),
    version="1.0.0",
    lifespan=lifespan,
    contact={
        "name": "Support Engineering",
        "email": "support@company.com",
    },
)

# Allow Streamlit (running on localhost) to communicate with the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routers ────────────────────────────────────────────────────────────────────

app.include_router(incidents.router)
app.include_router(engineers.router)
app.include_router(dashboard.router)


# ─── Global Exception Handler ───────────────────────────────────────────────────

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """
    Catch-all handler for unexpected exceptions.
    Returns a generic 500 response without exposing internal details.
    """
    logger.error("Unhandled exception on %s %s: %s", request.method, request.url, str(exc))
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )


# ─── Health Check ───────────────────────────────────────────────────────────────

@app.get("/health", tags=["Health"])
def health_check():
    """Simple health check endpoint."""
    return {"status": "healthy", "service": "Enterprise Incident Management System"}
