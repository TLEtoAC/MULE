# --- Stage 1: Build base with Python -----------------------------------------
FROM python:3.11-slim AS base

# System dependencies needed for building packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# --- Stage 2: Install Python dependencies -------------------------------------
FROM base AS deps

COPY backend/requirements.txt /tmp/requirements.txt
COPY SAR/requirements.txt /tmp/sar-requirements.txt

# Install PyTorch (CPU-only for smaller image; swap index URL for GPU if needed)
RUN pip install --upgrade pip && \
    pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir torch_geometric && \
    pip install --no-cache-dir -r /tmp/requirements.txt -r /tmp/sar-requirements.txt && \
    pip install --no-cache-dir gunicorn

# --- Stage 3: Final runtime image ---------------------------------------------
FROM deps AS runtime

WORKDIR /app

# Copy the entire project root so server.py can access CSV data files
COPY . /app

EXPOSE 5001

ENV FLASK_ENV=production
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
    CMD curl -f http://localhost:5001/health || exit 1

# Keep in-memory job state in one process. Threads handle concurrent requests.
CMD ["gunicorn", "--bind", "0.0.0.0:5001", "--workers", "1", "--threads", "4", "--timeout", "300", "backend.server:app"]
