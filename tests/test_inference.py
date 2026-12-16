"""Check the sole serving implementation against fitted training artifacts."""
import json
import subprocess
import sys

import joblib
import numpy as np
import pandas as pd
import pytest
from xgboost import DMatrix, XGBClassifier

from scripts.export_bundle import export_bundle
from src.api.schemas import Customer, Prediction
from src.feature_pipeline.preprocess import clean, transform_features
from src.inference_pipeline.predict import BUNDLE_DIR, Predictor, feature_rows
from src.utils.paths import RAW_DIR, PROJECT_ROOT


@pytest.fixture(scope="module")
def trained(training_bundle):
    model = XGBClassifier()
    model.load_model(training_bundle / "model.json")
    return {"bundle": training_bundle, "model": model,
            "encoder": joblib.load(training_bundle / "encoder.joblib"),
            "columns": json.loads((training_bundle / "feature_columns.json").read_text())}


@pytest.fixture(scope="module")
def predictor():
    result = Predictor()
    yield result
    result.model.close()


@pytest.mark.parametrize("partition", ["train", "eval"])
def test_all_development_features_probabilities_and_contributions_match(trained, predictor, partition):
    frame = clean(pd.read_csv(RAW_DIR / f"{partition}.csv")).drop(columns="Churn")
    records = [Customer.model_validate(record).model_dump() for record in frame.to_dict("records")]
    expected = transform_features(frame, trained["encoder"], trained["columns"])
    rows = feature_rows(records, predictor.columns, predictor.categories)
    np.testing.assert_allclose(rows, expected.to_numpy(dtype=float), atol=0, rtol=0)
    for start in range(0, len(records), 100):
        end = min(start + 100, len(records))
        probabilities, contributions = predictor.model.predict(rows[start:end])
        features = expected.iloc[start:end]
        expected_probability = trained["model"].predict_proba(features)[:, 1]
        expected_contributions = trained["model"].get_booster().predict(DMatrix(features), pred_contribs=True)
        np.testing.assert_allclose(probabilities, expected_probability, atol=1e-7, rtol=0)
        threshold = predictor.metadata["threshold"]
        np.testing.assert_array_equal(np.asarray(probabilities) >= threshold, expected_probability >= threshold)
        np.testing.assert_allclose(contributions, expected_contributions, atol=1e-6, rtol=0)


def test_prediction_response_matches_trained_model(trained, predictor):
    records = json.loads((PROJECT_ROOT / "examples/batch.json").read_text())["customers"]
    features = transform_features(clean(pd.DataFrame(records)), trained["encoder"], trained["columns"])
    probabilities = trained["model"].predict_proba(features)[:, 1]
    explanations = trained["model"].get_booster().predict(DMatrix(features), pred_contribs=True)
    for record, result, probability, explanation in zip(records, predictor.predict(records), probabilities, explanations):
        Prediction.model_validate(result)
        assert result["customerID"] == record["customerID"]
        assert result["model_version"] == predictor.metadata["model_version"]
        assert result["churn_probability"] == pytest.approx(float(probability), abs=1e-7)
        assert result["prediction"] == int(probability >= result["threshold"])
        assert result["explanation_base_log_odds"] == pytest.approx(float(explanation[-1]), abs=1e-6)
        assert result["explanation_score_log_odds"] == pytest.approx(float(explanation.sum()), abs=1e-6)
        assert len(result["top_risk_factors"]) <= 3
        for factor in result["top_risk_factors"]:
            index = trained["columns"].index(factor["feature"])
            assert factor["shap_log_odds"] > 0
            assert factor["shap_log_odds"] == pytest.approx(float(explanation[index]), abs=1e-6)


def test_rejects_duplicate_ids_and_invalid_numeric_input(predictor):
    record = json.loads((PROJECT_ROOT / "examples/customer.json").read_text())
    with pytest.raises(ValueError, match="unique"):
        predictor.predict([record, record])
    with pytest.raises(ValueError):
        predictor.predict([{**record, "MonthlyCharges": float("nan")}])


def test_deployment_json_bundle_matches_fitted_source(tmp_path, trained):
    export_bundle(trained["bundle"], tmp_path)
    for filename in ("model.json", "encoder.json", "metadata.json", "feature_columns.json"):
        assert json.loads((BUNDLE_DIR / filename).read_text()) == json.loads((tmp_path / filename).read_text())


def test_contributions_match_shap_on_evaluation_customers(trained, predictor):
    shap = pytest.importorskip("shap")  # Training/test dependency only.
    customers = clean(pd.read_csv(RAW_DIR / "eval.csv").head(100))
    features = transform_features(customers, trained["encoder"], trained["columns"])
    expected = shap.TreeExplainer(trained["model"], model_output="raw",
        feature_perturbation="tree_path_dependent")(features)
    rows = feature_rows(customers.to_dict("records"), predictor.columns, predictor.categories)
    probabilities, actual = predictor.model.predict(rows)
    actual = np.asarray(actual)
    np.testing.assert_allclose(actual[:, :-1], expected.values, atol=1e-6)
    np.testing.assert_allclose(actual[:, -1], expected.base_values, atol=1e-6)
    np.testing.assert_allclose(1 / (1 + np.exp(-actual.sum(axis=1))), probabilities, atol=1e-5)


def test_command_line_uses_the_same_serving_model(predictor):
    result = subprocess.run([sys.executable, "-m", "src.inference_pipeline.predict", "examples/customer.json"],
        cwd=PROJECT_ROOT, check=True, capture_output=True, text=True)
    record = json.loads((PROJECT_ROOT / "examples/customer.json").read_text())
    assert json.loads(result.stdout) == predictor.predict([record])
