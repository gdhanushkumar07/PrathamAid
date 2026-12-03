from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as v1_router
from app.core.config import settings
from app.db.database import Base, SessionLocal, engine
from app.domain.rules.engine import load_validated_rules
from app.services.seed import seed_demo_data_if_empty


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    load_validated_rules()
    with SessionLocal() as db:
        seed_demo_data_if_empty(db)
    yield


app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(v1_router, prefix=settings.api_prefix)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@app.get("/readyz")
def readyz():
    data, checksum = load_validated_rules()
    model_exists = (settings.model_artifact_dir / "model_bundle.pkl").exists()
    return {
        "status": "ready",
        "rules_version": data.get("version"),
        "rules_checksum": checksum,
        "ml_artifact_loaded": model_exists,
        "mode": "trained_model" if model_exists else "deterministic_safety_plus_demo_scorer",
    }
