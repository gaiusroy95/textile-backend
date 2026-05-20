# Textile AI — optimized for Render free tier (512MB RAM)
# Uses OpenCV-only extraction (USE_REMBG=false). No model download at build time.

FROM python:3.10-slim-bookworm

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Lightweight requirements (~200MB less RAM than rembg + onnxruntime + scipy)
COPY requirements.render.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p storage

ENV HOST=0.0.0.0
ENV PORT=8000
ENV STORAGE_DIR=./storage
ENV USE_REMBG=false
ENV MAX_IMAGE_DIMENSION=640
ENV INCLUDE_BASE64=false
ENV OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:' + __import__('os').environ.get('PORT', '8000') + '/health')" || exit 1

CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
