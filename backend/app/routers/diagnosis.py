"""Plant-disease diagnosis endpoints (image & video upload)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Diagnosis, User
from app.schemas import DiagnosisOut
from app.services import vision_service

router = APIRouter(prefix="/api/diagnosis", tags=["diagnosis"])

MAX_BYTES = 25 * 1024 * 1024  # 25 MB


@router.post("", response_model=DiagnosisOut)
async def create_diagnosis(
    file: UploadFile = File(...),
    crop_hint: str | None = Form(None),
    subject: str = Form("plant"),
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 25MB)")

    subject = "animal" if subject.lower().startswith("anim") else "plant"
    content_type = (file.content_type or "").lower()
    media_type = "video" if content_type.startswith("video") else "image"

    result = vision_service.diagnose(data, media_type, crop_hint, subject)

    record = Diagnosis(
        user_id=current.id,
        media_type=media_type,
        subject=subject,
        crop_hint=crop_hint,
        disease_name=result["disease_name"],
        confidence=result["confidence"],
        cause=result["cause"],
        immediate_solution=result["immediate_solution"],
        prevention_strategies=json.dumps(result["prevention_strategies"]),
        raw={**(result.get("evidence") or {}), "detector": result.get("detector"),
             "model": result.get("model")},
        thumbnail=result.get("thumbnail"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _to_out(record, result)


def _to_out(r: Diagnosis, live: dict | None = None) -> DiagnosisOut:
    raw = r.raw or {}
    return DiagnosisOut(
        id=r.id,
        media_type=r.media_type,
        subject=r.subject or "plant",
        crop_hint=r.crop_hint,
        disease_name=r.disease_name,
        cause=r.cause,
        immediate_solution=r.immediate_solution,
        prevention_strategies=r.prevention_list(),
        confidence=r.confidence,
        detector=(live or {}).get("detector") or raw.get("detector"),
        model=(live or {}).get("model") or raw.get("model") or raw.get("cv_model"),
        thumbnail=r.thumbnail,
        created_at=r.created_at,
    )


@router.get("/history", response_model=list[DiagnosisOut])
def history(
    current: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    records = (
        db.query(Diagnosis)
        .filter(Diagnosis.user_id == current.id)
        .order_by(Diagnosis.created_at.desc())
        .limit(50)
        .all()
    )
    return [_to_out(r) for r in records]


@router.get("/{diagnosis_id}", response_model=DiagnosisOut)
def get_diagnosis(
    diagnosis_id: int,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = (
        db.query(Diagnosis)
        .filter(Diagnosis.id == diagnosis_id, Diagnosis.user_id == current.id)
        .first()
    )
    if not r:
        raise HTTPException(status_code=404, detail="Diagnosis not found")
    return _to_out(r)


@router.delete("/{diagnosis_id}", status_code=204)
def delete_diagnosis(
    diagnosis_id: int,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = (
        db.query(Diagnosis)
        .filter(Diagnosis.id == diagnosis_id, Diagnosis.user_id == current.id)
        .first()
    )
    if not r:
        raise HTTPException(status_code=404, detail="Diagnosis not found")
    db.delete(r)
    db.commit()
