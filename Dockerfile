# ─────────────────────────────────────────────────────────────────────────────
# Stage 1: base image with Python + preinstalled PyTorch
# Use build-arg PYTORCH_BASE to choose an available pytorch/pytorch tag.
# Example overrides:
#   docker compose build --build-arg PYTORCH_BASE=pytorch/pytorch:2.4.0-cpu --no-cache api
ARG PYTORCH_BASE=pytorch/pytorch:2.4.0-cuda12.1-cudnn9-runtime
FROM ${PYTORCH_BASE} AS base

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/chatbot_platform

# Keep minimal apt packages (runtime image usually contains many tools)
RUN apt-get update \
  && apt-get install -y --no-install-recommends \
    libssl-dev \
    libffi-dev \
    ca-certificates \
  && rm -rf /var/lib/apt/lists/*

RUN pip install --upgrade pip setuptools wheel

WORKDIR /app

# Copy project requirements
COPY ./chatbot_platform/requirements.txt ./chatbot_platform/requirements.txt

# Install Python dependencies (use retries/timeouts)
RUN pip install --no-cache-dir --retries 5 --timeout 300 -r ./chatbot_platform/requirements.txt

# Optional build-time verification of torch (will fail build if version too low)
# If your code requires torch >= 2.4 change PYTORCH_BASE at build time to a tag that has >=2.4
# RUN python - <<'PY'\nimport sys\ntry:\n    import torch\n    v = tuple(int(x) for x in torch.__version__.split('.')[:2])\n    print('Found torch', torch.__version__)\n    if v < (2,4):\n        print('Torch too old', torch.__version__)\n        sys.exit(1)\nexcept Exception as e:\n    print('Torch import failed:', e)\n    sys.exit(1)\nPY

# Copy project files
COPY . .

# ─────────────────────────────────────────────────────────────────────────────
# Stage 2: API image (preserve two-stage structure)
# ─────────────────────────────────────────────────────────────────────────────
FROM base AS api
ENV PYTHONPATH=/app/chatbot_platform
WORKDIR /app
COPY --from=base /app /app

EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
