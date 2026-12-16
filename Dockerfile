# The only backend image: FastAPI plus the XGBoost CPU library.
ARG PYTHON_IMAGE=python:3.12-slim
FROM ghcr.io/astral-sh/uv:0.9.9 AS uv-tool

FROM ${PYTHON_IMAGE} AS builder
COPY --from=uv-tool /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy
WORKDIR /build
# Extract only the CPU library; do not install its Python dependencies.
RUN --mount=type=cache,target=/root/.cache/uv \
    printf '%s\n' 'xgboost-cpu==3.2.0 --hash=sha256:27f1b1642815c23ee73065d5702ad24c1c1649d63e4e2f498dc7e6a961012281 --hash=sha256:78fc90c09d7a1a1603ebb3a1c341689096797160c35a996d6a096b03e20caab4 --hash=sha256:896b9e2bc52ec0921edf92ddd1cebedf47032e94992b7aca0293524d380ce6e9 --hash=sha256:9c10b1653e1a689bf4094a328144cf3633c9be0e5217a76fbdc2fde6abcb2950 --hash=sha256:bfe72e42f73d2c6870a1a8b75324d56ae86ddad9abd4dccefeb36f2c3196dd48' \
    | uv pip install --system --no-deps --require-hashes -r -
COPY scripts/export_bundle.py ./export_bundle.py
RUN python -c "from export_bundle import export_library; export_library('/export/libs')"
COPY requirements-api.txt ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv venv --no-managed-python /opt/runtime \
    && uv pip install --python /opt/runtime/bin/python --require-hashes -r requirements-api.txt

FROM ${PYTHON_IMAGE} AS api
WORKDIR /app
ENV PATH=/opt/runtime/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    CHURN_PROJECT_ROOT=/app XGBOOST_LIBRARY_PATH=/opt/xgboost/libxgboost.so \
    LD_LIBRARY_PATH=/opt/xgboost
RUN useradd --create-home appuser
COPY --from=builder /opt/runtime /opt/runtime
COPY --from=builder /export/libs /opt/xgboost
COPY deploy/model ./deploy/model
COPY src/__init__.py ./src/__init__.py
COPY src/api ./src/api
COPY src/utils ./src/utils
COPY src/inference_pipeline/__init__.py src/inference_pipeline/predict.py ./src/inference_pipeline/
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
CMD ["python", "-m", "uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
