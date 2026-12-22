# Backend: the FastAPI server (API only; the frontend image serves the web app).
# Build context: the repo root.
FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app/backend app/backend
COPY docs/beta docs/beta
# What is built: the menu hides NOT-BUILT screens only when the server can read this file.
COPY docs/feature_status.csv docs/MUST_TRACEABILITY.md docs/
COPY tools tools
RUN useradd -r -u 10001 beta && mkdir -p /data/state && chown beta /data/state
USER beta
EXPOSE 8000
COPY deploy/backend/serve.py ./serve.py
CMD ["python", "serve.py"]
