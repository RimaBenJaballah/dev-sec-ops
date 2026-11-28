# Small official Python image (slim = fewer packages, fewer vulnerabilities)
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install the latest Debian security fixes (the base image can be a few days behind)
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# A normal user with no admin rights runs the app (not root).
# We switch to it by number (10001) below, so any system can check it is not root
RUN useradd --system --uid 10001 --no-create-home appuser

# Install the libraries first, so Docker can reuse this layer when only the code changes
# Then remove pip: the app doesn't need it to run, and pip carries its own
# old copies of libraries (urllib3, msgpack...) that Trivy flags
COPY requirements.txt .
RUN pip install -r requirements.txt \
    && pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.14/ensurepip

# Copy only the app code (no tests, no .git, no secrets)
COPY app.py .

USER 10001

EXPOSE 8000

# Docker checks every 30s that the app still answers on /health (uses Python, no extra tool needed)
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

# Gunicorn: 1 worker + 4 threads, control socket off (we don't need it)
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--no-control-socket", "app:app"]
