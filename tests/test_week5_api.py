import json
import pytest
from fastapi.testclient import TestClient
from src.api.main import create_app
from src.utils.paths import PROJECT_ROOT
from src.inference_pipeline.predict import Predictor

@pytest.fixture
def customer():
    return json.loads((PROJECT_ROOT / "examples/customer.json").read_text())

def test_api_matches_python_pipeline(customer):
    expected = Predictor().predict([customer])[0]
    with TestClient(create_app()) as client:
        assert client.get("/health").json()["status"] == "ready"
        response = client.post("/predict", json=customer)
        assert response.status_code == 200
        assert response.json() == expected
        batch = client.post("/batch", json={"customers": [customer]})
        assert batch.status_code == 200 and batch.json() == [expected]

@pytest.mark.parametrize("problem", ["negative", "missing", "category", "label", "fractional_tenure", "infinity"])
def test_invalid_requests_are_rejected(customer, problem):
    if problem == "negative": customer["tenure"] = -5
    if problem == "missing": del customer["Contract"]
    if problem == "category": customer["PaymentMethod"] = "Something else"
    if problem == "label": customer["Churn"] = 1
    if problem == "fractional_tenure": customer["tenure"] = 1.5
    if problem == "infinity": customer["MonthlyCharges"] = "Infinity"
    with TestClient(create_app()) as client:
        assert client.post("/predict", json=customer).status_code == 422

def test_batch_limits_and_duplicate_ids(customer):
    with TestClient(create_app()) as client:
        for records in [[], [customer] * 2, [{**customer, "customerID": str(i)} for i in range(101)]]:
            assert client.post("/batch", json={"customers": records}).status_code == 422

def test_missing_model_prevents_startup(tmp_path):
    with pytest.raises(FileNotFoundError):
        with TestClient(create_app(tmp_path)):
            pass