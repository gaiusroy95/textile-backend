"""Async job API for long-running pipelines."""

import asyncio
import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.services.jobs import create_job, get_job
from app.services.pipeline import run_full_pipeline

router = APIRouter(prefix="/jobs", tags=["jobs"])
logger = logging.getLogger(__name__)


class JobCreateResponse(BaseModel):
    job_id: str
    status: str


@router.post("/pipeline", response_model=JobCreateResponse)
async def start_pipeline_job(
    file: UploadFile = File(...),
    input_type: str = Form("garment"),
    prompt: str | None = Form(None),
    remove_watermark: bool = Form(False),
    auto_layers: bool = Form(True),
    variation_count: int = Form(3),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(400, "File must be an image")

    data = await file.read()
    if not data:
        raise HTTPException(400, "Empty file")

    job = create_job(
        "full_pipeline",
        meta={
            "input_type": input_type,
            "remove_watermark": remove_watermark,
            "auto_layers": auto_layers,
        },
    )

    asyncio.create_task(
        run_full_pipeline(
            job["job_id"],
            data,
            input_type=input_type,
            prompt=prompt,
            remove_watermark=remove_watermark,
            auto_layers=auto_layers,
            variation_count=min(variation_count, 6),
        )
    )

    return JobCreateResponse(job_id=job["job_id"], status=job["status"])


@router.get("/{job_id}")
async def get_job_status(job_id: str):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return job
