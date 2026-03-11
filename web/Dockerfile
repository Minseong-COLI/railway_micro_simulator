# =============================================================
# Multi-stage Dockerfile for Railway Micro Simulator Web Service
# =============================================================

# --- Stage 1: Build frontend ---
FROM node:20-slim AS frontend-builder

WORKDIR /build/frontend
COPY web/frontend/package.json web/frontend/package-lock.json* ./
RUN npm ci --ignore-scripts 2>/dev/null || npm install
COPY web/frontend/ ./
RUN npm run build


# --- Stage 2: Python runtime ---
FROM python:3.11-slim

WORKDIR /app

# Install system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps (web backend)
COPY web/backend/pyproject.toml /app/web/backend/
RUN pip install --no-cache-dir \
    fastapi>=0.109.0 \
    "uvicorn[standard]>=0.27.0" \
    pydantic>=2.0.0

# Install simulator deps (torch CPU-only for smaller image)
COPY requirements.txt /app/
RUN pip install --no-cache-dir \
    --extra-index-url https://download.pytorch.org/whl/cpu \
    torch numpy holidayskr

# Copy simulator source & data
COPY src/ /app/src/
COPY data/ /app/data/
COPY rawdata/ /app/rawdata/
COPY main.py /app/
COPY prediction_model/ /app/prediction_model/

# Copy web backend
COPY web/backend/ /app/web/backend/

# Copy built frontend from stage 1
COPY --from=frontend-builder /build/frontend/dist /app/web/frontend/dist

# Ensure incidents directory exists
RUN mkdir -p /app/data/incidents

WORKDIR /app/web/backend

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8000

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
