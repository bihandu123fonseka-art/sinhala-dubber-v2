# Sinhala Dubber Backend - Docker Image for Hugging Face Spaces
# Build from the repository root:
#   docker build -f backend/huggingface-spaces/Dockerfile -t sinhala-dubber-backend .
FROM python:3.12-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive \
    HF_HOME=/data/cache \
    TRANSFORMERS_CACHE=/data/cache \
    MODEL_CACHE_DIR=/data/models \
    MODEL_TIER=minimal

# Install system dependencies
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsndfile1 \
    git \
    wget \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first for better Docker caching
COPY backend/huggingface-spaces/requirements.txt .

# Upgrade pip and install Python dependencies
RUN pip3 install --no-cache-dir --upgrade pip setuptools wheel && \
    pip3 install --no-cache-dir -r requirements.txt

# Copy application code
COPY backend/huggingface-spaces/app.py .
COPY backend/huggingface-spaces/config.yaml .
COPY backend/shared/ ./shared/

# Create directories for models and cache
RUN mkdir -p /data/models /data/cache /data/logs && \
    chmod -R 777 /data

# Expose port
EXPOSE 7860

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD curl -f http://localhost:7860/health || exit 1

# Run the application
CMD ["python", "app.py"]