"""FastAPI application entry point."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# config import must come first (sets sys.path for simulator)
import app.config  # noqa: F401

from app.routers import static_data, simulation, results, incidents, stream

app = FastAPI(
    title="Micro Simulator Web API",
    description="Railway micro simulator REST API",
    version="0.1.0",
)

# CORS for Vite dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(static_data.router)
app.include_router(simulation.router)
app.include_router(results.router)
app.include_router(incidents.router)
app.include_router(stream.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


# Serve frontend static files (production build)
_DIST_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

if _DIST_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=str(_DIST_DIR / "assets")), name="static-assets")

    @app.get("/{full_path:path}")
    async def spa_fallback(full_path: str):
        """Serve index.html for all non-API routes (SPA fallback)."""
        file_path = _DIST_DIR / full_path
        if file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(_DIST_DIR / "index.html"))
