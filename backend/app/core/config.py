from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings

# Resolve project root: in Docker /app contains rules/ directly; locally rules/ is in parent of backend/
BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR if (BACKEND_DIR / "rules").exists() else BACKEND_DIR.parent


class Settings(BaseSettings):
    app_name: str = "PrathamAid OPD Triage API"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"
    firestore_project: str = ""
    seed_demo_data: bool = False
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "https://pratham-aid.vercel.app",
    ]
    model_artifact_dir: Path = PROJECT_ROOT / "ml" / "artifacts"
    rules_path: Path = PROJECT_ROOT / "rules" / "v1" / "rules.yaml"
    rules_schema_path: Path = PROJECT_ROOT / "rules" / "v1" / "schema.json"
    lexicon_path: Path = PROJECT_ROOT / "lexicon" / "v1" / "red_flags.yaml"
    negations_path: Path = PROJECT_ROOT / "lexicon" / "v1" / "negations.yaml"
    thresholds_path: Path = PROJECT_ROOT / "config" / "thresholds.yaml"
    cost_matrix_path: Path = PROJECT_ROOT / "config" / "cost_matrix.yaml"
    hospital_name: str = "Govt. General Hospital — OPD Block A"
    shift_name: str = "Shift A (08:00–14:00)"


settings = Settings()


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
