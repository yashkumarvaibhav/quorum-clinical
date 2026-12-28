FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
WORKDIR /app
ENV UV_CONCURRENT_INSTALLS=1 UV_CONCURRENT_DOWNLOADS=2 UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml uv.lock ./
RUN pip install --disable-pip-version-check --no-cache-dir uv==0.12.15 && \
    uv sync --no-cache --frozen --no-dev --no-install-project && \
    useradd --no-create-home --uid 10001 --home-dir /tmp --shell /usr/sbin/nologin quorum
COPY quorum/ quorum/
USER 10001:10001
ENV QUORUM_HOME=/state/home HOME=/tmp PATH=/app/.venv/bin:$PATH
ENTRYPOINT ["python","-m","quorum.public"]
