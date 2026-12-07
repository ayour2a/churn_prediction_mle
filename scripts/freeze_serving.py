"""Pin the versions used by this environment before building the serving image."""
from importlib.metadata import version
from pathlib import Path

packages = ["fastapi", "uvicorn", "pydantic", "pandas", "numpy", "scikit-learn", "xgboost", "shap", "joblib"]
target = Path(__file__).resolve().parents[1] / "requirements-serving.txt"
target.write_text("\n".join(f"{'xgboost-cpu' if name == 'xgboost' else name}=={version(name)}" for name in packages) + "\n")
print("Recorded this environment's serving versions in", target.name)