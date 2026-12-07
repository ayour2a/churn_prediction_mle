"""The disconnected UI can prepare real inputs without importing the model/API app."""
import pandas as pd
import pytest

from src.ui.data import csv_download, read_customers, sample_customers, validate_customers


def test_csv_preserves_leading_zero_ids_and_normalizes_spreadsheet_integers():
    source = sample_customers().head(1).astype(object)
    source.loc[0, "customerID"] = "000123"
    source.loc[0, "tenure"] = "12.0"
    source.loc[0, "Partner"] = " yes "
    frame = read_customers(source.to_csv(index=False).encode(), "customers.csv")
    ready, issues = validate_customers(frame)
    assert issues.empty
    assert ready.iloc[0].customerID == "000123"
    assert ready.iloc[0].tenure == 12
    assert ready.iloc[0].Partner == "Yes"


def test_duplicates_are_rejected_across_entire_file():
    source = sample_customers()
    source.loc[11, "customerID"] = " " + source.loc[0, "customerID"] + " "
    ready, issues = validate_customers(source)
    assert len(ready) == 10
    assert set(issues["File row"]) == {2, 13}


@pytest.mark.parametrize("field,value", [
    ("tenure", "1.5"), ("tenure", "-1"), ("MonthlyCharges", "Infinity"),
    ("Contract", "Unknown"), ("customerID", "  "), ("TotalCharges", ""),
])
def test_invalid_records_report_field_and_original_row(field, value):
    source = sample_customers().head(1).astype(object)
    source.loc[0, field] = value
    ready, issues = validate_customers(source)
    assert ready.empty
    assert issues.iloc[0]["Field"] == field
    assert issues.iloc[0]["File row"] == 2


def test_extra_columns_and_labels_are_not_in_prepared_payload():
    source = sample_customers()
    source["Churn"] = "Yes"
    source["Internal note"] = "Call next week"
    ready, issues = validate_customers(source)
    assert len(ready) == 12 and issues.empty
    assert "Churn" not in ready and "Internal note" not in ready
    assert "churn_probability" not in ready


def test_missing_columns_and_empty_files_have_readable_errors():
    with pytest.raises(ValueError, match="Missing required columns: Contract"):
        validate_customers(sample_customers().drop(columns="Contract"))
    with pytest.raises(ValueError, match="no customer rows"):
        read_customers(b"customerID,Contract\n", "customers.csv")


def test_download_prevents_spreadsheet_formula_execution():
    result = csv_download(pd.DataFrame({"customerID": ["=1+1", "000123"]})).decode("utf-8-sig")
    assert "'=1+1" in result
    assert "000123" in result


def test_repeated_csv_headers_are_rejected_before_pandas_renames_them():
    with pytest.raises(ValueError, match="Column names must be unique"):
        read_customers(b"customerID,Contract,Contract\n001,One year,Two year\n", "customers.csv")
