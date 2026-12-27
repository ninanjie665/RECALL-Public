"""Single-process private deployment. Public API routes stay under /api."""
from pathlib import Path

from app.main import app
from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

web = Path(__file__).resolve().parent.parent / "frontend" / "dist"
app.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")


@app.get("/favicon.svg")
def icon():
    return FileResponse(web / "favicon.svg")


@app.get("/{route:path}")
def spa(route: str):
    if route.startswith("api/"):
        raise HTTPException(404)
    return FileResponse(web / "index.html")
