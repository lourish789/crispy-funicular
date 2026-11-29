"""Morning brief + farm weather endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.services import briefing_service, weather_service

router = APIRouter(prefix="/api", tags=["briefing"])


@router.get("/briefing")
def morning_briefing(
    refresh: bool = False,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Personalised daily brief: weather, spray window, key headlines, today's tasks."""
    return briefing_service.get_briefing(db, current, refresh=refresh)


@router.get("/weather")
def weather(
    location: str | None = None,
    current: User = Depends(get_current_user),
):
    loc = location or current.location or current.country
    if not loc:
        raise HTTPException(status_code=400, detail="Add a location to your profile first.")
    data = weather_service.get_weather(loc)
    if not data:
        raise HTTPException(status_code=503, detail="Weather is unavailable for that location.")
    return data
