import json
import shutil

import joblib
import pandas as pd
import pytest
from sklearn.preprocessing import OneHotEncoder

from src.utils.paths import PROJECT_ROOT


@pytest.fixture(scope="session")
def serving_encoder():
    bundle = PROJECT_ROOT / "deploy" / "model"
    exported = json.loads((bundle / "encoder.json").read_text())
    categories = exported["categories"]
    encoder = OneHotEncoder(
        categories=[categories[name] for name in categories],
        handle_unknown="ignore",
        sparse_output=False,
    )
    encoder.fit(pd.DataFrame({name: [values[0]] for name, values in categories.items()}))
    return encoder


@pytest.fixture(scope="session")
def training_bundle(tmp_path_factory, serving_encoder):
    source = PROJECT_ROOT / "deploy" / "model"
    bundle = tmp_path_factory.mktemp("training-bundle")
    for filename in ("model.json", "metadata.json", "feature_columns.json"):
        shutil.copyfile(source / filename, bundle / filename)
    joblib.dump(serving_encoder, bundle / "encoder.joblib")
    return bundle
