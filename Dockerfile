# Textile AI — FastAPI backend (OpenCV + rembg)
# Build:  docker build -t textile-ai-backend .
# Run:    docker run -p 8000:8000 --env-file .env textile-ai-backend

FROM python:3.10-slim-bookworm

WORKDIR /app

# Native libs for opencv-python-headless and onnxruntime (rembg)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p storage

ENV HOST=0.0.0.0
ENV PORT=8000
ENV STORAGE_DIR=./storage

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:' + __import__('os').environ.get('PORT', '8000') + '/health')" || exit 1

CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
