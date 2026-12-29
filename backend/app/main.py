from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.config import settings
from app.database import SessionLocal
from app.services import provider_resilience, usage_monitor

app = FastAPI(
    title=settings.APP_NAME,
    description="Merchant Bazaar API",
    version="1.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# CORS — allow frontend origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["Health"])
def health_check():
    """Liveness: process is up. AI provider states are reported, never fatal."""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "providers": provider_resilience.registry.snapshot(),
        "ai_usage_platform": usage_monitor.usage_monitor.snapshot(usage_monitor.PLATFORM_TENANT),
    }


@app.get("/api/health/ready", tags=["Health"])
def readiness_check():
    """
    Readiness: verifies the authoritative commerce database only.
    AI dependencies degrade gracefully (text/manual shopping) and therefore
    never mark the storefront unready.
    """
    db = None
    db_ok = True
    db_error = "none"
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_ok = False
        db_error = type(exc).__name__
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass

    payload = {
        "status": "ready" if db_ok else "degraded",
        "database": {"ok": db_ok, "error": db_error},
        "providers": provider_resilience.registry.snapshot(),
    }
    if not db_ok:
        return JSONResponse(status_code=503, content=payload)
    return payload


# Routers
from app.routers import auth, stores, categories, products, public, orders, admin, upload, assistant, assistant_ws, elevenlabs
app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(stores.router, prefix="/api/stores", tags=["Stores"])
app.include_router(categories.router, prefix="/api/categories", tags=["Categories"])
app.include_router(products.router, prefix="/api/products", tags=["Products"])
app.include_router(public.router, prefix="/api/public", tags=["Public Storefront"])
app.include_router(orders.router, prefix="/api/orders", tags=["Orders"])
app.include_router(admin.router, prefix="/api/admin", tags=["Super Admin"])
app.include_router(upload.router, prefix="/api/upload", tags=["Upload"])
app.include_router(assistant.router, prefix="/api/assistant", tags=["AI Salesman"])
app.include_router(elevenlabs.router, prefix="/api/assistant/elevenlabs", tags=["ElevenLabs Tools"])
app.include_router(assistant_ws.router, prefix="/ws", tags=["AI Voice Gateway"])
