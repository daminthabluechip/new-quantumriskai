# One service for a public demonstration: the API and the built frontend. Synthetic data only.

FROM node:22-slim AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# "/" makes the pages call the API on the same address they were loaded from.
RUN VITE_API_BASE_URL=/ npm run build

FROM python:3.13-slim
# Run records name the code they were made with, so the engine needs git.
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home app && mkdir /app && chown app /app
WORKDIR /app
COPY backend/requirements.txt backend/requirements-dev.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY --chown=app .gitignore ./
COPY --chown=app engine/src engine/src
COPY --chown=app backend/app backend/app
COPY --chown=app --from=frontend /build/frontend/dist frontend/dist
USER app
# A snapshot commit of exactly what is in this image. Recorded runs carry this commit, not the GitHub one.
RUN git init -q && git add -A \
    && git -c user.name=build -c user.email=build@localhost commit -q -m "image snapshot"
ENV QRAI_ENVIRONMENT=production \
    QRAI_STATIC_DIR=/app/frontend/dist \
    PYTHONDONTWRITEBYTECODE=1 \
    OPENBLAS_NUM_THREADS=1 \
    OMP_NUM_THREADS=1
WORKDIR /app/backend
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
