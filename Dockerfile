# Small official Python image (slim = fewer packages, fewer vulnerabilities)
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# A normal user with no admin rights runs the app (not root)
RUN useradd --system --uid 10001 --no-create-home appuser

# Install the libraries first, so Docker can reuse this layer when only the code changes
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy only the app code (no tests, no .git, no secrets)
COPY app.py .

USER appuser

EXPOSE 8000

# Gunicorn: 1 worker + 4 threads, control socket off (we don't need it)
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--no-control-socket", "app:app"]
