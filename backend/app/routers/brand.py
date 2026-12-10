"""Public branding info for the website (no login needed: the login page shows it too).

  GET /brand           -> {"name", "has_logo", "show_name", "version"}
  GET /brand/support   -> {"phone", "whatsapp"} for the "Huduma kwa Wateja" card
  GET /brand/logo      -> the logo image (backend/brand/logo.png)
  GET /brand/favicon   -> the browser-tab icon
Change the name with APP_NAME and the pictures by replacing the PNG files - see app/core/brand.py."""
import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core.brand import brand_version, favicon_path, logo_path
from app.core.config import settings

router = APIRouter(prefix="/brand", tags=["brand"])

# The frontend asks for ?v=<version>, so a long cache is safe: a new logo gets a new version number.
_CACHE = {"Cache-Control": "public, max-age=86400"}


def _support_phone() -> str:
    return settings.SUPPORT_PHONE.strip() or "0746293922"


def _whatsapp_number(phone: str) -> str:
    """0746293922 -> 255746293922. An explicit SUPPORT_WHATSAPP always wins."""
    raw = settings.SUPPORT_WHATSAPP.strip() or phone
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("0"):
        return "255" + digits[1:]
    if digits.startswith("255"):
        return digits
    if len(digits) == 9:
        return "255" + digits
    return digits


@router.get("")
def brand_info():
    return {
        "name": settings.APP_NAME,
        "has_logo": logo_path() is not None,
        "show_name": settings.SHOW_NAME_BESIDE_LOGO,
        "version": brand_version(),
    }


@router.get("/support")
def brand_support():
    """Customer support number for the dashboard's "Huduma kwa Wateja" card.
    Public on purpose: it is the same number for everyone and contains no secret."""
    phone = _support_phone()
    return {"phone": phone, "whatsapp": _whatsapp_number(phone)}


@router.get("/logo")
def brand_logo():
    path = logo_path()
    if path is None:
        raise HTTPException(404, "No logo uploaded")
    return FileResponse(path, media_type="image/png", headers=_CACHE)


@router.get("/favicon")
def brand_favicon():
    path = favicon_path()
    if path is None:
        raise HTTPException(404, "No logo uploaded")
    return FileResponse(path, media_type="image/png", headers=_CACHE)
