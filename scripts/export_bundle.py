"""Export serving JSON from fitted training artifacts or extract the XGBoost CPU library."""
import argparse
from importlib.metadata import distribution
import json
from pathlib import Path
import shutil

def export_bundle(source, destination):
    import joblib  # Export-time dependency; extracting the CPU library is stdlib-only.
    source, destination = Path(source), Path(destination)
    encoder = joblib.load(source / "encoder.joblib")
    if (encoder.drop is not None or encoder.min_frequency is not None
            or encoder.max_categories is not None or encoder.handle_unknown != "ignore"):
        raise ValueError("Export supports the current fixed-category, no-drop encoder only.")
    destination.mkdir(parents=True, exist_ok=True)
    for filename in ("model.json", "metadata.json", "feature_columns.json"):
        shutil.copyfile(source / filename, destination / filename)
    config = {
        "format_version": 1,
        "categories": {name: values.tolist() for name, values in
                       zip(encoder.feature_names_in_.tolist(), encoder.categories_)},
    }
    (destination / "encoder.json").write_text(json.dumps(config, indent=2) + "\n")


def export_library(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    package = distribution("xgboost-cpu")
    shutil.copyfile(package.locate_file("xgboost/lib/libxgboost.so"), destination / "libxgboost.so")
    # Linux wheels bundle an OpenMP library with a hashed SONAME. Keep that exact ABI.
    for member in package.files or []:
        if str(member).startswith("xgboost_cpu.libs/") and ".so" in member.name:
            shutil.copyfile(package.locate_file(member), destination / member.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--library-dir", type=Path)
    args = parser.parse_args()
    export_bundle(args.source, args.destination)
    if args.library_dir:
        export_library(args.library_dir)
