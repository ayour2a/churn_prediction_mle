# Reduce the backend Docker image

Give the instructions below to your AI assistant. This approach is for this
XGBoost project. The original backend was **approximately 1 GB**, before any
slimming. The final image measured **217 MB** on Linux x86-64 with Python 3.12.
Measure your result; image size is different from running RAM.

## Instructions for the assistant

1. Inspect the Dockerfile, installed packages and model artifacts. Keep notebooks,
   reports, training code, `pyproject.toml` and `uv.lock` in the repository, outside
   the serving image.
2. Export the trained model and fitted encoder into four JSON files under
   `deploy/model/`: `model.json`, `encoder.json`, `feature_columns.json`, and
   `metadata.json`. Preserve fitted categories, feature order, threshold and version.
   Use [scripts/export_bundle.py](../scripts/export_bundle.py) as the reference.
3. Keep one serving implementation in
   [src/inference_pipeline/predict.py](../src/inference_pipeline/predict.py).
   Reproduce the same preprocessing in standard Python, including all 29 features.
   Use `ctypes` to call the official XGBoost C API for probabilities and exact
   TreeSHAP contributions. Preserve `/health`, `/predict`, `/batch` and their schemas.
4. After switching serving to the C API, exclude the Python XGBoost package,
   NumPy, Pandas, SciPy, scikit-learn, Joblib, SHAP, Numba and LLVM from runtime.
   Keep these dependencies in the training environment where needed.
5. Use one multi-stage [Dockerfile](../Dockerfile) based on `python:3.12-slim`.
   In the builder, install the pinned `xgboost-cpu` wheel with `--no-deps` and hash
   verification. Extract `libxgboost.so` and its bundled OpenMP library; copy both
   into the final image and configure `XGBOOST_LIBRARY_PATH` and `LD_LIBRARY_PATH`.
6. Install only the API requirements into a separate environment. Keep editable
   inputs in `requirements-api.in`; generate pinned, hashed `requirements-api.txt`.
   Use uv and its cache in the builder; copy the installed environment into the
   final image. uv speeds installation; it does not remove runtime dependencies.
7. Copy only API/inference code, path utilities, the four JSON files and native
   libraries into the final stage. Keep downloads, caches and build tools in the
   builder. Use `.dockerignore` to exclude Git, datasets, local environments and
   secrets. Retain the non-root user, port 8000 and `/health` check.
8. Keep a single backend in `compose.yaml` and the same Dockerfile in `render.yaml`.
   Run Streamlit locally or on Community Cloud with its own UI requirements.
9. Check parity against the fitted training model: exact feature values, probabilities
   within `1e-7`, and contributions within `1e-6`. Also check single/batch results,
   validation, explanations and concurrent requests. Use training/evaluation data;
   reserve the holdout for final evaluation. See [the inference tests](../tests/test_inference.py).
10. Build without restarting existing apps. Report measured image size, excluded
    packages and validation results. Keep one final backend implementation.

## Commands after implementing the changes

Run from the repository root after the course's training artifacts exist:

```bash
uv run python scripts/export_bundle.py models/week5_serving deploy/model
uv run pytest tests/test_inference.py tests/test_week5_api.py
make build
docker system df -v
```

For deployment, follow [Render and Streamlit setup](DEPLOYMENT_OPTIONS.md).

References: [Docker multi-stage builds](https://docs.docker.com/build/building/multi-stage/),
[XGBoost C API](https://xgboost.readthedocs.io/en/release_3.2.0/c.html).
