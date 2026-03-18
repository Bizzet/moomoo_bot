"""
Settings router: read/write .env configuration.
"""

from fastapi import APIRouter, HTTPException

from api.config_api import read_settings, write_settings
from api.schemas import SettingsResponse, SettingsUpdate

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsResponse)
async def get_settings():
    return {"sections": read_settings()}


@router.put("")
async def put_settings(body: SettingsUpdate):
    errors = write_settings(body.values)
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    return {"ok": True}
