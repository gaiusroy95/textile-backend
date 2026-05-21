# TextileAI — Backend API

FastAPI service for fabric extraction, seamless tiles, AI variations, layer separation, async jobs, and multi-format export (PNG / TIFF CMYK / PSD).

## Stack

- FastAPI, Uvicorn
- OpenCV, Pillow, numpy
- Optional: **rembg** (local / high-RAM hosts only)
- Optional: HuggingFace / Stability AI for variations

## Install

### Local (full quality, with rembg)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Render / 512MB RAM (OpenCV-only, no rembg)

The **Dockerfile** uses `requirements.render.txt` and `USE_REMBG=false` so the service stays under 512MB.

On Render, set:

```env
USE_REMBG=false
MAX_IMAGE_DIMENSION=640
INCLUDE_BASE64=false
CORS_ORIGINS=https://your-frontend.vercel.app
```

## Environment variables

| Variable | Description |
|----------|-------------|
| `CORS_ORIGINS` | Frontend URL(s), comma-separated — **no trailing slash** |
| `USE_REMBG` | `true` = rembg AI background removal; `false` = OpenCV only (**required for 512MB**) |
| `MAX_IMAGE_DIMENSION` | `640` on Render; `1280` locally |
| `REMBG_MODEL` | `u2netp` or `u2net` (only if `USE_REMBG=true`) |
| `INCLUDE_BASE64` | `false` on Render — use `image_url` in responses |
| `HF_API_TOKEN` | HuggingFace inference (optional) |
| `PORT` | Set by Render automatically |

## Memory (Render free tier)

| Setup | Typical RAM |
|-------|-------------|
| `USE_REMBG=false` + Docker | ~200–350 MB |
| `USE_REMBG=true` + rembg/onnx | **600MB+** → OOM on 512MB plan |

Do **not** install `rembg` on Render unless you upgrade to **1GB+ RAM**.

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/jobs/pipeline` | Full async pipeline (extract → seamless → variations → optional layers) |
| GET | `/jobs/{job_id}` | Poll job status and result |
| POST | `/extract-fabric` | Upload image → extracted fabric PNG (`input_type` form field) |
| POST | `/generate-seamless` | Seamless tile + 2×2 preview |
| POST | `/generate-variations` | Textile variations |
| POST | `/layers/auto-separate` | K-means color layers or multi-swatch detection |
| POST | `/process/remove-watermark` | Corner watermark reduction |
| POST | `/export` | `format=png\|tiff\|psd`, `dpi`, optional `layer_names` JSON for PSD |
| GET | `/health` | Health check + feature list |
| GET | `/files/{session}/{name}` | Serve stored images |

## Docker

```bash
docker build -t textile-ai-backend .
docker run -p 8000:8000 --env-file .env -v "$(pwd)/storage:/app/storage" textile-ai-backend
```

## Deploy (Render)

1. Push this repo to GitHub.
2. Render → **Web Service** → **Docker**.
3. Use env vars above (`USE_REMBG=false` is critical).
4. Health check: `/health`

## Frontend

Set `VITE_API_URL` to this API’s public URL on Vercel.
