from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.routers import auth, buyers, orders, products, production, inventory, planning, scheduling, quality, shipments, procurement, costing, audit

app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description="Leather footwear order and manufacturing operations API",
)

# Development origin only. Restrict this to exact deployed frontend origins in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(buyers.router, prefix="/api/v1")
app.include_router(products.router, prefix="/api/v1")
app.include_router(orders.router, prefix="/api/v1")
app.include_router(production.router, prefix="/api/v1")
app.include_router(inventory.router, prefix="/api/v1")
app.include_router(planning.router, prefix="/api/v1")
app.include_router(scheduling.router, prefix="/api/v1")
app.include_router(quality.router, prefix="/api/v1")
app.include_router(shipments.router, prefix="/api/v1")
app.include_router(procurement.router, prefix="/api/v1")
app.include_router(costing.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")

@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "footflow-api", "version": "0.2.0"}

@app.get("/", tags=["system"])
def root():
    return {"message": "Footflow API", "docs": "/docs"}
