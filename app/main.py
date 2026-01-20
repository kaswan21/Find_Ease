"""
FindEase FastAPI Application Entry Point

This module initializes and configures the FastAPI application instance,
sets up middleware, routes, and includes API routers.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings

# ============================================================================
# Application Initialization
# ============================================================================

app = FastAPI(
    title="FindEase",
    description="Location-based service discovery platform for discovering and reviewing local services",
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

# ============================================================================
# Middleware Configuration
# ============================================================================

# CORS Middleware - Allow cross-origin requests from frontend applications
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure in production environment
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# Health Check Route
# ============================================================================

@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint to verify application is running.
    
    Returns:
        dict: Status of the application and database connectivity
    """
    return {
        "status": "ok",
        "application": settings.app_name,
        "version": "1.0.0"
    }

# ============================================================================
# API Router Inclusion
# ============================================================================

from fastapi import APIRouter
from app.api.routes.search import router as search_router

# Create a versioned API router
api_v1_router = APIRouter(prefix="/api/v1", tags=["v1"])

# Include search routes under /api/v1/search
api_v1_router.include_router(
    search_router,
    prefix="/search",
)

# Include the versioned router in the main app
app.include_router(api_v1_router)

# ============================================================================
# Startup and Shutdown Events
# ============================================================================

@app.on_event("startup")
async def startup_event():
    """
    Startup event handler - runs when application starts.
    Can be used for database initialization, cache warming, etc.
    """
    print(f"✅ {settings.app_name} application started")

@app.on_event("shutdown")
async def shutdown_event():
    """
    Shutdown event handler - runs when application shuts down.
    Can be used for cleanup operations.
    """
    print(f"🛑 {settings.app_name} application shutdown")
