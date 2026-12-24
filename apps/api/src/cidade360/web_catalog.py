"""Explicit same-origin catalog assets; no directory or user-file serving."""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter(include_in_schema=False)
WEB = Path(__file__).with_name("web")
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cache-Control": "no-store",
}


@router.get("/")
def catalog_page():
    return FileResponse(WEB / "index.html", media_type="text/html", headers=HEADERS)


@router.get("/catalog/catalog.css")
def catalog_style():
    return FileResponse(WEB / "catalog.css", media_type="text/css", headers=HEADERS)


@router.get("/catalog/catalog.js")
def catalog_script():
    return FileResponse(WEB / "catalog.js", media_type="application/javascript", headers=HEADERS)
