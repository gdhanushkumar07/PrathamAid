from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from google.api_core.exceptions import GoogleAPICallError
from google.auth.exceptions import DefaultCredentialsError
from starlette.concurrency import run_in_threadpool

from app.api.v1.router import router as v1_router
from app.core.config import settings
from app.db.database import get_db
from app.domain.rules.engine import load_validated_rules
from app.services.seed import seed_demo_data_if_empty


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_validated_rules()
    if settings.seed_demo_data:
        try:
            await run_in_threadpool(lambda: seed_demo_data_if_empty(get_db()))
        except Exception as exc:
            print(f"[WARNING] Startup Firestore seeding skipped: {exc}")
    yield


app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = req_id
    t0 = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Latency-Ms"] = str(max(1, int((time.perf_counter() - t0) * 1000)))
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    req_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    if isinstance(exc.detail, dict):
        code = exc.detail.get("code", "HTTP_ERROR")
        message = exc.detail.get("message", "Request failed")
    else:
        code = "HTTP_ERROR"
        message = str(exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        headers={"X-Request-ID": req_id},
        content={
            "detail": exc.detail,
            "error": {"code": code, "message": message, "request_id": req_id},
        },
    )


@app.exception_handler(GoogleAPICallError)
@app.exception_handler(DefaultCredentialsError)
async def firestore_error_handler(request: Request, exc: Exception):
    return await http_exception_handler(
        request,
        HTTPException(503, detail={"code": "FIRESTORE_UNAVAILABLE", "message": "Firestore is temporarily unavailable."}),
    )


app.include_router(v1_router, prefix=settings.api_prefix)


@app.api_route("/", methods=["GET", "HEAD"])
def root():
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@app.api_route("/healthz", methods=["GET", "HEAD"])
def healthz():
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@app.api_route("/readyz", methods=["GET", "HEAD"])
def readyz():
    get_db().state("audit")
    data, checksum = load_validated_rules()
    model_exists = (settings.model_artifact_dir / "model_bundle.pkl").exists()
    return {
        "status": "ready",
        "rules_version": data.get("version"),
        "rules_checksum": checksum,
        "ml_artifact_loaded": model_exists,
        "mode": "trained_model" if model_exists else "deterministic_safety_plus_demo_scorer",
    }
