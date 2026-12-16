import json
from io import BytesIO
from urllib.error import URLError

import pytest

from src.ui import client
from src.ui.client import PredictionClient, PredictionError


def result(customer_id, version="test-v1"):
    return {"customerID": customer_id, "churn_probability": 0.72, "prediction": 1,
            "threshold": 0.5, "model_version": version, "top_risk_factors": [],
            "explanation_base_log_odds": 0.0, "explanation_score_log_odds": 0.94}


def test_single_prediction_posts_to_predict(monkeypatch):
    def send(request, timeout):
        assert request.full_url == "http://api:8000/predict"
        assert request.method == "POST" and timeout == 60
        assert json.loads(request.data) == {"customerID": "001"}
        return BytesIO(json.dumps(result("001")).encode())
    monkeypatch.setattr(client, "urlopen", send)
    assert PredictionClient("http://api:8000").predict({"customerID": "001"}) == result("001")


def test_batch_chunks_at_100_and_matches_responses_by_id(monkeypatch):
    sizes, progress = [], []
    def send(request, timeout):
        assert request.full_url.endswith("/batch")
        records = json.loads(request.data)["customers"]
        sizes.append(len(records))
        return BytesIO(json.dumps([result(row["customerID"]) for row in reversed(records)]).encode())
    monkeypatch.setattr(client, "urlopen", send)
    records = [{"customerID": f"{i:04}"} for i in range(205)]
    results = PredictionClient().batch(records, progress=lambda done, total: progress.append((done, total)))
    assert sizes == [100, 100, 5]
    assert [row["customerID"] for row in results] == [row["customerID"] for row in records]
    assert progress[-1] == (205, 205)


def test_failed_batch_keeps_completed_results(monkeypatch):
    calls = 0
    def send(request, timeout):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise URLError("connection reset")
        records = json.loads(request.data)["customers"]
        return BytesIO(json.dumps([result(row["customerID"]) for row in records]).encode())
    monkeypatch.setattr(client, "urlopen", send)
    with pytest.raises(PredictionError, match="unavailable") as caught:
        PredictionClient().batch([{"customerID": str(i)} for i in range(101)])
    assert len(caught.value.completed) == 100


@pytest.mark.parametrize("change", [
    {"customerID": "wrong-customer"}, {"churn_probability": float("nan")},
    {"prediction": 0}, {"model_version": "different-version"},
])
def test_inconsistent_results_are_rejected(change):
    response = {**result("001"), **change}
    with pytest.raises(PredictionError, match="inconsistent"):
        PredictionClient._validate([response], ["001"], version="test-v1")


def test_health_uses_readiness_endpoint(monkeypatch):
    def send(request, timeout):
        assert request.full_url.endswith("/health") and request.method == "GET"
        assert timeout == 120
        return BytesIO(b'{"status":"ready","model_version":"test-v1"}')
    monkeypatch.setattr(client, "urlopen", send)
    assert PredictionClient().health()["model_version"] == "test-v1"


def test_cloud_settings_and_local_environment_select_same_client_configuration(monkeypatch):
    monkeypatch.delenv("CHURN_API_URL", raising=False)
    settings = {"CHURN_API_URL": "https://churn-example.onrender.com/"}
    assert PredictionClient(settings=settings).base_url == "https://churn-example.onrender.com"
    assert PredictionClient().base_url == "http://127.0.0.1:8000"
    monkeypatch.setenv("CHURN_API_URL", "http://api:8000")
    assert PredictionClient(settings=settings).base_url == "http://api:8000"
    assert PredictionClient("https://explicit.example", settings=settings).base_url == "https://explicit.example"
