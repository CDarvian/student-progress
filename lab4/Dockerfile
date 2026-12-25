FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/progress
COPY lab4/requirements.lock /tmp/requirements.lock
RUN python -m pip install --no-cache-dir --require-hashes -r /tmp/requirements.lock \
    && groupadd --gid 10001 progress \
    && useradd --uid 10001 --gid 10001 --no-create-home progress
COPY app ./app
COPY scripts/__init__.py scripts/bootstrap_admin.py ./scripts/
COPY lab3/__init__.py lab3/alembic.ini ./lab3/
COPY lab3/migrations ./lab3/migrations
COPY lab3/scripts/__init__.py lab3/scripts/migrate.py ./lab3/scripts/
COPY lab4/runtime.py ./lab4/runtime.py
USER 10001:10001
EXPOSE 8000
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=12 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)"]
CMD ["python", "-m", "uvicorn", "lab4.runtime:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "15", "--no-access-log"]
