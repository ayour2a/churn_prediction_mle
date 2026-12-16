"""Inference using the official XGBoost C API and standard Python.

No NumPy, Pandas, SciPy, scikit-learn, or Python XGBoost package is imported.
"""
import argparse
from array import array
from importlib.util import find_spec
import ctypes as ct
import json
import math
import os
from pathlib import Path
from threading import Lock

from src.api.schemas import Customer
from src.utils.paths import PROJECT_ROOT

BUNDLE_DIR = PROJECT_ROOT / "deploy" / "model"
ADDONS = ("OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies")
BINARY = ("Partner", "Dependents", "PhoneService", "MultipleLines", "PaperlessBilling") + ADDONS
U64 = ct.c_uint64
HANDLE = ct.c_void_p


def feature_rows(records, columns, categories):
    rows = []
    for record in records:
        values = {field: float(record[field] == "Yes") for field in BINARY}
        values.update(SeniorCitizen=float(record["SeniorCitizen"]), tenure=float(record["tenure"]),
                      MonthlyCharges=float(record["MonthlyCharges"]))
        values["is_first_year"] = float(record["tenure"] <= 12)
        values["has_internet"] = float(record["InternetService"] != "No")
        values["addon_count"] = sum(values[field] for field in ADDONS)
        values["autopay"] = float("automatic" in record["PaymentMethod"])
        services = values["PhoneService"] + values["has_internet"] + values["addon_count"]
        values["spend_per_service"] = record["MonthlyCharges"] / max(services, 1)
        for field, choices in categories.items():
            for choice in choices:
                values[f"{field}_{choice}"] = float(record[field] == choice)
        if set(values) != set(columns):
            raise ValueError("Exported feature schema does not match the serving preprocessor.")
        row = [values[column] for column in columns]
        if not all(math.isfinite(value) for value in row):
            raise ValueError("Prepared features must be finite.")
        rows.append(row)
    return rows


def find_booster_library():
    configured = os.environ.get("XGBOOST_LIBRARY_PATH")
    if configured:
        return configured
    packaged = Path("/opt/xgboost/libxgboost.so")
    if packaged.is_file():
        return packaged
    # The development/training environment already includes XGBoost. Locate its
    # library without importing its scientific Python dependencies into serving.
    spec = find_spec("xgboost")
    if spec and spec.submodule_search_locations:
        for directory in spec.submodule_search_locations:
            for candidate in (Path(directory) / "lib").glob("*xgboost*"):
                if candidate.suffix in (".so", ".dylib", ".dll"):
                    return candidate
    raise FileNotFoundError("XGBoost library not found. Use the Docker backend or the training environment.")


class Booster:
    def __init__(self, model_path, columns, library_path=None):
        path = library_path or find_booster_library()
        self.lib = ct.CDLL(str(path))
        self.lock = Lock()
        self.handle = HANDLE()
        signatures = {
            "XGBoosterCreate": [ct.POINTER(HANDLE), U64, ct.POINTER(HANDLE)],
            "XGBoosterLoadModel": [HANDLE, ct.c_char_p],
            "XGBoosterSetParam": [HANDLE, ct.c_char_p, ct.c_char_p],
            "XGBoosterFree": [HANDLE],
            "XGDMatrixFree": [HANDLE],
            "XGDMatrixCreateFromMat_omp": [ct.POINTER(ct.c_float), U64, U64, ct.c_float, ct.POINTER(HANDLE), ct.c_int],
            "XGDMatrixSetStrFeatureInfo": [HANDLE, ct.c_char_p, ct.POINTER(ct.c_char_p), U64],
            "XGBoosterGetStrFeatureInfo": [HANDLE, ct.c_char_p, ct.POINTER(U64), ct.POINTER(ct.POINTER(ct.c_char_p))],
            "XGBoosterPredictFromDMatrix": [HANDLE, HANDLE, ct.c_char_p, ct.POINTER(ct.POINTER(U64)),
                                           ct.POINTER(U64), ct.POINTER(ct.POINTER(ct.c_float))],
        }
        for name, args in signatures.items():
            function = getattr(self.lib, name)
            function.argtypes, function.restype = args, ct.c_int
        self.lib.XGBGetLastError.restype = ct.c_char_p
        self._check(self.lib.XGBoosterCreate(None, 0, ct.byref(self.handle)))
        try:
            self._check(self.lib.XGBoosterLoadModel(self.handle, os.fsencode(model_path)))
            self._check(self.lib.XGBoosterSetParam(self.handle, b"nthread", b"2"))
            count, names = U64(), ct.POINTER(ct.c_char_p)()
            self._check(self.lib.XGBoosterGetStrFeatureInfo(self.handle, b"feature_name", ct.byref(count), ct.byref(names)))
            if [names[i].decode() for i in range(count.value)] != list(columns):
                raise ValueError("Saved model feature order does not match the manifest.")
        except BaseException:
            self.close()
            raise
        self.columns = list(columns)

    def _check(self, status):
        if status:
            raise RuntimeError(self.lib.XGBGetLastError().decode())

    def _predict(self, matrix, kind):
        shape, dimensions, output = ct.POINTER(U64)(), U64(), ct.POINTER(ct.c_float)()
        config = json.dumps({"type": kind, "training": False, "iteration_begin": 0,
                             "iteration_end": 0, "strict_shape": True}).encode()
        self._check(self.lib.XGBoosterPredictFromDMatrix(self.handle, matrix, config,
                    ct.byref(shape), ct.byref(dimensions), ct.byref(output)))
        length = math.prod(shape[i] for i in range(dimensions.value))
        return [float(output[i]) for i in range(length)]

    def predict(self, rows):
        data = array("f", (value for row in rows for value in row))
        buffer = (ct.c_float * len(data)).from_buffer(data)
        matrix = HANDLE()
        with self.lock:
            self._check(self.lib.XGDMatrixCreateFromMat_omp(buffer, len(rows), len(self.columns),
                        ct.c_float(math.nan), ct.byref(matrix), 2))
            try:
                names = (ct.c_char_p * len(self.columns))(*(name.encode() for name in self.columns))
                self._check(self.lib.XGDMatrixSetStrFeatureInfo(matrix, b"feature_name", names, len(names)))
                probabilities = self._predict(matrix, 0)
                contributions = self._predict(matrix, 2)
            finally:
                self._check(self.lib.XGDMatrixFree(matrix))
        width = len(self.columns) + 1
        if len(probabilities) != len(rows) or len(contributions) != len(rows) * width:
            raise ValueError("This runtime supports binary churn models only.")
        return probabilities, [contributions[i:i + width] for i in range(0, len(contributions), width)]

    def close(self):
        if getattr(self, "handle", None):
            self.lib.XGBoosterFree(self.handle)
            self.handle = HANDLE()

    def __del__(self):
        self.close()


class Predictor:
    def __init__(self, bundle_dir=BUNDLE_DIR, library_path=None):
        bundle_dir = Path(bundle_dir)
        self.metadata = json.loads((bundle_dir / "metadata.json").read_text())
        self.columns = json.loads((bundle_dir / "feature_columns.json").read_text())
        encoder = json.loads((bundle_dir / "encoder.json").read_text())
        if encoder.get("format_version") != 1:
            raise ValueError("Unsupported encoder export format.")
        self.categories = encoder["categories"]
        self.model = Booster(bundle_dir / "model.json", self.columns, library_path)

    def predict(self, records):
        if not 1 <= len(records) <= 100:
            raise ValueError("Supply between 1 and 100 customers.")
        records = [Customer.model_validate(record).model_dump() for record in records]
        ids = [record["customerID"] for record in records]
        if len(set(ids)) != len(ids):
            raise ValueError("Customer IDs must be unique within the request.")
        rows = feature_rows(records, self.columns, self.categories)
        probabilities, explanations = self.model.predict(rows)
        results = []
        for record, row, probability, explanation in zip(records, rows, probabilities, explanations):
            contributions, base = explanation[:-1], explanation[-1]
            raw = math.fsum(explanation)
            if not math.isclose(1 / (1 + math.exp(-raw)), probability, abs_tol=1e-5):
                raise ValueError("Model explanation does not match its prediction.")
            order = sorted(range(len(contributions)), key=lambda index: (contributions[index], index), reverse=True)
            factors = [{"feature": self.columns[index], "value": row[index], "shap_log_odds": contributions[index]}
                       for index in order if contributions[index] > 0][:3]
            threshold = self.metadata["threshold"]
            results.append({"customerID": record["customerID"], "churn_probability": probability,
                "prediction": int(probability >= threshold), "threshold": threshold,
                "model_version": self.metadata["model_version"], "top_risk_factors": factors,
                "explanation_base_log_odds": base, "explanation_score_log_odds": raw})
        return results


def main():
    parser = argparse.ArgumentParser(description="Score raw customer details using saved artifacts.")
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    data = json.loads(args.input.read_text())
    if isinstance(data, dict) and "customers" in data:
        records = data["customers"]
    else:
        records = data if isinstance(data, list) else [data]
    print(json.dumps(Predictor().predict(records), indent=2))

if __name__ == "__main__":
    main()
