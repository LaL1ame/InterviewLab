"""Resume upload / listing / deletion."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Resume
from ..schemas import ResumeOut
from ..services.resume_parser import ResumeParseError, extract_text, sanitize_filename

router = APIRouter(prefix="/api/resumes", tags=["resumes"])

CHUNK = 1024 * 1024


def _out(resume: Resume, *, full: bool = False) -> ResumeOut:
    text = resume.extracted_text or ""
    return ResumeOut(
        id=resume.id,
        file_name=resume.file_name,
        file_size=resume.file_size,
        char_count=len(text),
        created_at=resume.created_at,
        extracted_text=text if full else "",
        preview=text[:280],
    )


@router.post("/upload", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...), db: Session = Depends(get_db)
) -> ResumeOut:
    filename = sanitize_filename(file.filename or "")
    suffix = Path(filename).suffix.lower()
    if suffix not in {".pdf", ".txt", ".md", ".markdown"}:
        raise HTTPException(
            status_code=415,
            detail={
                "code": "UNSUPPORTED_TYPE",
                "message": "仅支持 PDF、TXT、Markdown 格式的简历文件。",
            },
        )

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail={
                    "code": "FILE_TOO_LARGE",
                    "message": f"文件超过 {settings.max_upload_bytes // (1024 * 1024)} MiB 限制。",
                },
            )
        chunks.append(chunk)
    if total == 0:
        raise HTTPException(
            status_code=422,
            detail={"code": "EMPTY_FILE", "message": "上传的文件为空。"},
        )
    data = b"".join(chunks)

    try:
        clean_name, text = extract_text(filename, data)
    except ResumeParseError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "RESUME_PARSE_FAILED", "message": str(exc)},
        ) from exc

    stored_name = f"{uuid.uuid4().hex}{suffix}"
    path = settings.uploads_dir / stored_name
    path.write_bytes(data)

    resume = Resume(
        file_name=clean_name,
        file_path=str(path),
        file_size=total,
        extracted_text=text,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return _out(resume, full=True)


@router.get("", response_model=list[ResumeOut])
def list_resumes(db: Session = Depends(get_db)) -> list[ResumeOut]:
    rows = (
        db.execute(select(Resume).order_by(Resume.created_at.desc(), Resume.id.desc()))
        .scalars()
        .all()
    )
    return [_out(row) for row in rows]


@router.get("/{resume_id}", response_model=ResumeOut)
def get_resume(resume_id: int, db: Session = Depends(get_db)) -> ResumeOut:
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "RESUME_NOT_FOUND", "message": "简历不存在或已被删除。"},
        )
    return _out(resume, full=True)


@router.delete("/{resume_id}")
def delete_resume(resume_id: int, db: Session = Depends(get_db)) -> dict:
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "RESUME_NOT_FOUND", "message": "简历不存在或已被删除。"},
        )
    path = Path(resume.file_path)
    uploads = settings.uploads_dir.resolve()
    try:
        if path.resolve().parent == uploads and path.exists():
            path.unlink()
    except OSError:
        pass
    db.delete(resume)
    db.commit()
    return {"ok": True}
