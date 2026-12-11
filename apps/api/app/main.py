from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Footflow API",
    version="0.1.0",
    description="Leather footwear order and manufacturing operations API",
)

# Development origin only. Restrict this to the deployed frontend origin in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "footflow-api", "version": "0.1.0"}


@app.get("/", tags=["system"])
def root():
    return {"message": "Footflow API", "docs": "/docs"}
