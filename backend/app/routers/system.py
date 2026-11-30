"""Health, data statistics and local data management."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Interview, InterviewMessage, Resume
from ..schemas import DataStats
from ..services.settings_service import get_llm_config, is_llm_ready

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "db": "ok" if db_ok else "error",
        "llm_configured": is_llm_ready(get_llm_config(db)),
        "version": settings.version,
        "data_dir": str(settings.data_dir),
    }


def _dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(file.stat().st_size for file in path.rglob("*") if file.is_file())


@router.get("/data/stats", response_model=DataStats)
def data_stats(db: Session = Depends(get_db)) -> DataStats:
    db_path = settings.data_dir / "interviewlab.db"
    return DataStats(
        data_dir=str(settings.data_dir),
        database_size=db_path.stat().st_size if db_path.exists() else 0,
        uploads_size=_dir_size(settings.uploads_dir),
        interviews=db.execute(select(func.count(Interview.id))).scalar_one(),
        resumes=db.execute(select(func.count(Resume.id))).scalar_one(),
        messages=db.execute(select(func.count(InterviewMessage.id))).scalar_one(),
    )


@router.delete("/data/interviews")
def clear_interviews(db: Session = Depends(get_db)) -> dict:
    rows = db.execute(select(Interview)).scalars().all()
    for row in rows:
        db.delete(row)
    db.commit()
    return {"ok": True, "deleted": len(rows)}


@router.delete("/data/resumes")
def clear_resumes(db: Session = Depends(get_db)) -> dict:
    rows = db.execute(select(Resume)).scalars().all()
    uploads = settings.uploads_dir.resolve()
    removed_files = 0
    for row in rows:
        path = Path(row.file_path)
        try:
            if path.resolve().parent == uploads and path.exists():
                path.unlink()
                removed_files += 1
        except OSError:
            pass
        db.delete(row)
    db.commit()
    return {"ok": True, "deleted": len(rows), "files_removed": removed_files}
