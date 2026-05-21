"""
Textile AI Design Generation Platform — FastAPI Backend

Run: uvicorn main:app --reload --host 0.0.0.0 --port 8000
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.routes import export_route, extract, jobs, layers, process, seamless, variations

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()
logger.info("CORS allow_origins: %s", settings.cors_origin_list)

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Optional rembg warmup (only when USE_REMBG=true and rembg is installed)."""
    logger.info(
        "Startup: use_rembg=%s rembg_model=%s max_image_dimension=%s",
        settings.use_rembg,
        settings.rembg_model,
        settings.max_image_dimension,
    )
    if settings.use_rembg:
        from app.services.bg_removal import warmup_rembg

        await asyncio.to_thread(warmup_rembg)
    logger.info("Warmup complete")
    yield


app = FastAPI(
    title="Textile AI Design API",
    description="Textile fabric generation, layer separation, and multi-format export",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(extract.router, tags=["extract"])
app.include_router(seamless.router, tags=["seamless"])
app.include_router(variations.router, tags=["variations"])
app.include_router(export_route.router, tags=["export"])
app.include_router(jobs.router)
app.include_router(layers.router)
app.include_router(process.router)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "textile-ai-backend",
        "version": "1.0.0",
        "features": [
            "extract",
            "seamless",
            "variations",
            "auto_layer_separation",
            "watermark_removal",
            "jobs",
            "export_png_tiff_psd",
        ],
    }


@app.get("/files/{session_id}/{filename}")
async def serve_file(session_id: str, filename: str, request: Request):
    path = settings.storage_path / session_id / filename
    if not path.exists() or not path.is_file():
        from fastapi import HTTPException

        raise HTTPException(404, "File not found")
    # Explicit CORS for canvas / Fabric.js (cross-origin image → export)
    origin = request.headers.get("origin")
    headers = {}
    if origin and origin.rstrip("/") in settings.cors_origin_list:
        headers["Access-Control-Allow-Origin"] = origin.rstrip("/")
        headers["Access-Control-Allow-Credentials"] = "true"

    return FileResponse(path, media_type="image/png", headers=headers)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host=settings.host, port=settings.port, reload=True)
