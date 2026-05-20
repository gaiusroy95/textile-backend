# TextileAI — Backend API

FastAPI service for fabric extraction, seamless tiles, AI variations, and PNG export.

## Stack

- FastAPI, Uvicorn
- OpenCV, Pillow, rembg, numpy
- Optional: HuggingFace / Stability AI for variations

## Quick start

```bash
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env       # Windows: copy .env.example .env
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

API docs: http://localhost:8000/docs

## Environment variables

| Variable | Description |
|----------|-------------|
| `CORS_ORIGINS` | Frontend URL(s), comma-separated — **no trailing slash** (e.g. `https://your-app.vercel.app`) |
| `HF_API_TOKEN` | HuggingFace inference (optional) |
| `STABILITY_API_KEY` | Stability AI (optional) |
| `STORAGE_DIR` | Upload storage path (default `./storage`) |
| `PORT` | Server port (default `8000`; set by Render/Fly) |
| `MAX_IMAGE_DIMENSION` | Resize uploads before rembg (default `1280`) |
| `REMBG_MODEL` | `u2netp` (fast, cloud) or `u2net` (higher quality) |
| `INCLUDE_BASE64` | `false` on Render — use image URLs in JSON (faster) |

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/extract-fabric` | Upload image → extracted fabric PNG |
| POST | `/generate-seamless` | Seamless tile + 2×2 preview |
| POST | `/generate-variations` | Textile variations |
| POST | `/export` | Canvas PNG download |
| GET | `/health` | Health check |
| GET | `/files/{session}/{name}` | Serve stored images |

## Docker

```bash
docker build -t textile-ai-backend .
docker run -p 8000:8000 --env-file .env -v "$(pwd)/storage:/app/storage" textile-ai-backend
```

Or with compose:

```bash
cp .env.example .env
docker compose up --build
```

## Deploy (Render)

1. Push **this folder** as its own GitHub repository.
2. Render → **New Web Service** → connect repo → runtime **Docker**.
3. Set `CORS_ORIGINS` to your frontend URL.
4. Health check path: `/health`

Or use the included `render.yaml` blueprint.

## Notes

- First `rembg` run downloads U²-Net weights (~170 MB).
- Without API keys, variations use procedural demo transforms.
- Session files live under `./storage` (ephemeral on most free hosts).

## Frontend

Pair with the [TextileAI frontend](https://github.com) — set `VITE_API_URL` to this API’s public URL.
