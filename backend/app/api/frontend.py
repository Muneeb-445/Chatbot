"""Serves the built React app from frontend/dist."""

import mimetypes

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import PROJECT_ROOT

DIST_DIR = PROJECT_ROOT / "frontend" / "dist"

_ALL_METHODS = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"]
_NOT_BUILT = (
    "The web app is not built yet. Run these commands, then reload this page:\n\n"
    "cd frontend\nnpm install\nnpm run build\n"
)

# Some Windows computers have another type registered, and browsers then refuse to run the file
mimetypes.add_type("text/javascript", ".js")


class _Assets(StaticFiles):
    """Files whose names change with their content, so browsers can keep them."""

    async def check_config(self) -> None:
        """Without a build, an asset is a normal 404 and not a server error."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


def register_frontend(application: FastAPI) -> None:
    """Add the web app. Call this after all API routes: it answers every other address."""
    application.mount("/assets", _Assets(directory=DIST_DIR / "assets", check_dir=False))

    @application.api_route("/api/{path:path}", methods=_ALL_METHODS, include_in_schema=False)
    def unknown_api_address(path: str):
        raise HTTPException(status_code=404, detail="Not Found")

    @application.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def serve_page(path: str):
        """React shows the page, so every page address gets the same index.html."""
        index = DIST_DIR / "index.html"
        if not index.is_file():
            return PlainTextResponse(_NOT_BUILT, status_code=503)
        # Compared with the names in the folder, so no address can reach a file outside it
        file = next((f for f in DIST_DIR.iterdir() if f.name == path and f.is_file()), None)
        if file is None and "." in path.rsplit("/", 1)[-1]:
            raise HTTPException(status_code=404, detail="Not Found")
        # Always checked again, so a new build is used at once
        return FileResponse(file or index, headers={"Cache-Control": "no-cache"})
