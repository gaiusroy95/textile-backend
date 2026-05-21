"""Full processing pipeline orchestration."""

from __future__ import annotations

import asyncio
import logging

from app.services.ai_generation import generate_variations
from app.services.fabric_extractor import extract_fabric
from app.services.input_preprocess import normalize_input_type
from app.services.jobs import JobStatus, update_job
from app.services.layer_separation import auto_separate_layers, detect_swatch_regions
from app.services.seamless_tile import create_seamless_tile
from app.services.watermark_removal import reduce_watermark
from app.utils.storage import new_session_id, public_url, save_bytes

logger = logging.getLogger(__name__)


async def run_full_pipeline(
    job_id: str,
    image_bytes: bytes,
    *,
    input_type: str = "garment",
    prompt: str | None = None,
    remove_watermark: bool = False,
    auto_layers: bool = False,
    variation_count: int = 3,
) -> dict:
    """Execute full pipeline with progress updates on job record."""

    def progress(pct: int, msg: str) -> None:
        update_job(job_id, status=JobStatus.running.value, progress=pct, message=msg)

    try:
        progress(5, "Preparing image")
        session_id = new_session_id()
        update_job(job_id, session_id=session_id)

        data = image_bytes
        kind = normalize_input_type(input_type)

        if remove_watermark:
            progress(12, "Reducing watermark")
            data, _ = await asyncio.to_thread(reduce_watermark, data)

        save_bytes(data, session_id, "original.png")

        progress(25, "Extracting fabric pattern")
        extracted_bytes, extract_meta = await asyncio.to_thread(extract_fabric, data, kind)
        save_bytes(extracted_bytes, session_id, "extracted.png")

        progress(45, "Generating seamless tile")
        tile_bytes, preview_bytes, seamless_meta = await asyncio.to_thread(
            create_seamless_tile, extracted_bytes
        )
        save_bytes(tile_bytes, session_id, "seamless_tile.png")
        save_bytes(preview_bytes, session_id, "seamless_preview.png")

        progress(65, "Generating AI variations")
        variations_imgs, provider = await generate_variations(
            tile_bytes, prompt=prompt, count=variation_count
        )
        variation_items = []
        for i, var_bytes in enumerate(variations_imgs):
            fname = f"variation_{i + 1}.png"
            save_bytes(var_bytes, session_id, fname)
            variation_items.append(
                {
                    "index": i + 1,
                    "url": public_url(session_id, fname),
                }
            )

        layer_items = []
        if auto_layers:
            progress(82, "Separating color layers")
            if kind == "multi_swatch":
                layer_pairs, layer_meta = await asyncio.to_thread(detect_swatch_regions, data)
            else:
                layer_pairs, layer_meta = await asyncio.to_thread(
                    auto_separate_layers, extracted_bytes
                )

            for i, (layer_bytes, lmeta) in enumerate(layer_pairs):
                fname = f"layer_{i + 1}.png"
                save_bytes(layer_bytes, session_id, fname)
                layer_items.append(
                    {
                        "name": lmeta.get("name", f"Layer {i + 1}"),
                        "url": public_url(session_id, fname),
                    }
                )

        progress(100, "Complete")
        result = {
            "session_id": session_id,
            "extract": {
                "image_url": public_url(session_id, "extracted.png"),
                "metadata": extract_meta,
            },
            "seamless": {
                "tile_url": public_url(session_id, "seamless_tile.png"),
                "preview_url": public_url(session_id, "seamless_preview.png"),
                "metadata": seamless_meta,
            },
            "variations": {"provider": provider, "items": variation_items},
            "layers": layer_items,
        }
        update_job(
            job_id,
            status=JobStatus.completed.value,
            progress=100,
            message="Complete",
            result=result,
        )
        return result
    except Exception as exc:
        logger.exception("Pipeline job %s failed", job_id)
        update_job(
            job_id,
            status=JobStatus.failed.value,
            error=str(exc),
            message="Failed",
        )
        raise
