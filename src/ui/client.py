"""HTTP boundary between the Streamlit workspace and the prediction service."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import ValidationError

from src.api.schemas import Prediction


class PredictionError(Exception):
    def __init__(self, message, completed=None):
        super().__init__(message)
        self.completed = completed or []


class PredictionClient:
    def __init__(self, base_url=None, *, settings=None):
        self.base_url = (base_url or os.environ.get("CHURN_API_URL")
                         or (settings or {}).get("CHURN_API_URL")
                         or "http://127.0.0.1:8000").rstrip("/")

    def _request(self, path, payload=None, *, timeout=60):
        request = Request(
            self.base_url + path,
            data=json.dumps(payload, allow_nan=False).encode() if payload is not None else None,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST" if payload is not None else "GET",
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code == 422:
                raise PredictionError("Some customer details were rejected. Review the input values and try again.") from exc
            raise PredictionError("The assessment service could not complete this request. Please try again.") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise PredictionError("The assessment service is unavailable or took too long to respond. Please try again.") from exc
        except (ValueError, UnicodeError) as exc:
            raise PredictionError("The assessment service returned an unreadable response. Please try again.") from exc

    def health(self):
        # A free hosting instance can take about a minute to wake from idle.
        response = self._request("/health", timeout=120)
        if not isinstance(response, dict) or response.get("status") != "ready" or not response.get("model_version"):
            raise PredictionError("The assessment service is starting up. Please try again shortly.")
        return response

    @staticmethod
    def _validate(response, ids, version=None):
        try:
            predictions = [Prediction.model_validate(item).model_dump() for item in response]
            returned_ids = [item["customerID"] for item in predictions]
            if len(returned_ids) != len(ids) or set(returned_ids) != set(ids):
                raise ValueError("Customer IDs do not match")
            for item in predictions:
                if not 0 <= item["churn_probability"] <= 1 or not 0 <= item["threshold"] <= 1:
                    raise ValueError("Invalid probability")
                if item["prediction"] != int(item["churn_probability"] >= item["threshold"]):
                    raise ValueError("Invalid classification")
                if version is not None and item["model_version"] != version:
                    raise ValueError("Model changed during assessment")
        except (ValidationError, ValueError, TypeError) as exc:
            raise PredictionError("The assessment results were inconsistent. Please run the assessment again.") from exc
        by_id = {item["customerID"]: item for item in predictions}
        return [by_id[customer_id] for customer_id in ids]

    def predict(self, record):
        return self._validate([self._request("/predict", record)], [record["customerID"]])[0]

    def batch(self, records, progress=None, version=None):
        results = []
        for start in range(0, len(records), 100):
            chunk = records[start:start + 100]
            try:
                response = self._request("/batch", {"customers": chunk})
                if not isinstance(response, list):
                    raise PredictionError("The assessment service returned an unexpected response.")
                checked = self._validate(response, [row["customerID"] for row in chunk], version)
                if version is None:
                    version = checked[0]["model_version"]
                results.extend(checked)
            except PredictionError as exc:
                raise PredictionError(str(exc), completed=results) from exc
            if progress:
                progress(len(results), len(records))
        return results
