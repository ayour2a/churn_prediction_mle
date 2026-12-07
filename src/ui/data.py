"""Local file handling only. This module never loads a model or calls an API."""
import csv
from io import BytesIO, StringIO
from typing import get_args

import pandas as pd
from pydantic import ValidationError

from src.api.schemas import Customer

FIELDS = list(Customer.model_fields)
MAX_ROWS = 10_000
LABELS = {
    "customerID": "Customer ID", "SeniorCitizen": "Senior citizen",
    "MultipleLines": "Multiple lines", "InternetService": "Internet service",
    "OnlineSecurity": "Online security", "OnlineBackup": "Online backup",
    "DeviceProtection": "Device protection", "TechSupport": "Tech support",
    "StreamingTV": "Streaming TV", "StreamingMovies": "Streaming movies",
    "PaperlessBilling": "Paperless billing", "PaymentMethod": "Payment method",
    "MonthlyCharges": "Monthly charges", "TotalCharges": "Total charges",
    "PhoneService": "Phone service", "tenure": "Tenure (months)",
}


def sample_customers():
    """Synthetic input records for demonstrating the upload journey; no scores."""
    records = []
    for i, tenure in enumerate([2, 18, 45, 6, 62, 27, 11, 36, 4, 53, 9, 24]):
        monthly = [79.5, 54.0, 108.7, 29.9, 89.0, 65.5][i % 6]
        records.append({
            "customerID": f"DEMO-{i + 1:03}",
            "gender": ["Female", "Male"][i % 2], "SeniorCitizen": int(i % 4 == 0),
            "Partner": ["Yes", "No"][i % 2], "Dependents": "No", "tenure": tenure,
            "PhoneService": "Yes", "MultipleLines": "Yes" if i % 3 == 0 else "No",
            "InternetService": ["Fiber optic", "DSL"][i % 2],
            "OnlineSecurity": "Yes" if i % 3 == 0 else "No", "OnlineBackup": "Yes",
            "DeviceProtection": "No", "TechSupport": "No", "StreamingTV": "Yes",
            "StreamingMovies": "No", "Contract": ["Month-to-month", "One year", "Two year"][i % 3],
            "PaperlessBilling": "Yes",
            "PaymentMethod": ["Electronic check", "Bank transfer (automatic)"][i % 2],
            "MonthlyCharges": monthly, "TotalCharges": round(monthly * tenure, 2),
        })
    return pd.DataFrame(records, columns=FIELDS)


def read_customers(content, filename, sheet=0):
    if len(content) > 20 * 1024 * 1024:
        raise ValueError("Choose a file smaller than 20 MB.")
    options = dict(dtype=str, keep_default_na=False, nrows=MAX_ROWS + 1)
    if filename.lower().endswith(".csv"):
        header = next(csv.reader(StringIO(content.decode("utf-8-sig"))), [])
        header = [column.strip() for column in header]
        if len(header) != len(set(header)):
            raise ValueError("Column names must be unique. Rename the repeated columns and try again.")
        frame = pd.read_csv(BytesIO(content), encoding="utf-8-sig", **options)
    elif filename.lower().endswith(".xlsx"):
        frame = pd.read_excel(BytesIO(content), sheet_name=sheet, engine="openpyxl", **options)
    else:
        raise ValueError("Please upload a .csv or .xlsx file.")
    if len(frame) > MAX_ROWS:
        raise ValueError(f"Please use a file with at most {MAX_ROWS:,} customers.")
    if frame.empty:
        raise ValueError("This file has no customer rows. Download the template to get started.")
    frame.columns = frame.columns.astype(str).str.strip()
    if frame.columns.duplicated().any():
        raise ValueError("Column names must be unique. Rename the repeated columns and try again.")
    return frame


def validate_customers(frame):
    """Normalize spreadsheet types, then apply the same schema as the API."""
    missing = [field for field in FIELDS if field not in frame.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    records, issues = [], []
    ids = frame["customerID"].fillna("").astype(str).str.strip()
    duplicates = ids.duplicated(keep=False) & ids.ne("")
    for position, (_, row) in enumerate(frame.iterrows()):
        record = {}
        for field, info in Customer.model_fields.items():
            value = row[field]
            if isinstance(value, str):
                value = value.strip()
            choices = get_args(info.annotation)
            if choices and isinstance(value, str):
                value = {str(choice).casefold(): choice for choice in choices}.get(value.casefold(), value)
            if field in ("SeniorCitizen", "tenure", "MonthlyCharges", "TotalCharges"):
                try:
                    number = float(value)
                    value = int(number) if field in ("SeniorCitizen", "tenure") and number.is_integer() else number
                except (ValueError, TypeError, OverflowError):
                    pass
            record[field] = value
        record["customerID"] = ids.iloc[position]
        row_issues = []
        try:
            validated = Customer.model_validate(record).model_dump()
        except ValidationError as exc:
            for error in exc.errors():
                row_issues.append((str(error["loc"][0]), error["msg"]))
        if duplicates.iloc[position]:
            row_issues.append(("customerID", "Customer ID is repeated in this file; use a unique ID."))
        for field, message in row_issues:
            issues.append({"File row": position + 2, "Customer ID": record["customerID"],
                           "Field": field, "Issue": message})
        if not row_issues:
            records.append(validated)
    return pd.DataFrame(records, columns=FIELDS), pd.DataFrame(
        issues, columns=["File row", "Customer ID", "Field", "Issue"])


def csv_download(frame):
    """Keep user-controlled spreadsheet cells from becoming formulas on export."""
    safe = frame.copy()
    for column in safe.columns:
        safe[column] = safe[column].map(
            lambda value: "'" + value if isinstance(value, str)
            and value.lstrip().startswith(("=", "+", "-", "@")) else value)
    return safe.to_csv(index=False).encode("utf-8-sig")


def excel_download(frame):
    safe = pd.read_csv(StringIO(csv_download(frame).decode("utf-8-sig")), dtype=str, keep_default_na=False)
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        safe.to_excel(writer, sheet_name="Customers", index=False)
    return buffer.getvalue()
