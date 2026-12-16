"""Streamlit frontend: run make ui from the repository root; the API runs in Docker."""
from io import BytesIO
from pathlib import Path
import sys
from typing import get_args

# Cloud can launch this nested script without putting the repository on sys.path.
PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd
import streamlit as st

from src.api.schemas import Customer
from src.ui.client import PredictionClient, PredictionError
from src.ui.data import (
    FIELDS, LABELS, csv_download, excel_download, read_customers,
    sample_customers, validate_customers,
)

st.set_page_config(page_title="Retain · Customer retention", page_icon="◒", layout="wide")
st.markdown(f"<style>{Path(__file__).with_name('styles.css').read_text()}</style>", unsafe_allow_html=True)

PAGES = ["Overview", "Upload customers", "Single customer"]


def prediction_client():
    try:
        settings = {"CHURN_API_URL": st.secrets.get("CHURN_API_URL")}
    except FileNotFoundError:
        settings = {}
    return PredictionClient(settings=settings)


def navigate(page):
    st.session_state.page = page


def set_workspace(frame, name, sample=False):
    ready, issues = validate_customers(frame)
    st.session_state.workspace = {"raw": frame, "ready": ready, "issues": issues,
                                  "name": name, "sample": sample, "predictions": {}}


def load_sample():
    set_workspace(sample_customers(), "Sample customers", sample=True)


def clear_workspace():
    st.session_state.pop("workspace", None)
    st.session_state.pop("single_record", None)
    st.session_state.pop("single_prediction", None)
    st.session_state.upload_key = st.session_state.get("upload_key", 0) + 1


def title(kicker, heading, description):
    st.markdown(f'<div class="eyebrow">{kicker}</div>', unsafe_allow_html=True)
    st.title(heading)
    st.markdown(f'<p class="intro">{description}</p>', unsafe_allow_html=True)


def pending_result():
    st.markdown('<div class="empty-result"><div class="score">—</div>'
                '<strong>Awaiting assessment</strong><p>Assess this customer to see churn risk '
                'and the signals behind the estimate.</p></div>', unsafe_allow_html=True)


def table(frame, **kwargs):
    st.dataframe(frame.rename(columns=LABELS), hide_index=True, width="stretch", **kwargs)


def assess_workspace():
    current = st.session_state.workspace
    current.pop("assessment_error", None)
    progress = st.progress(0.0, text="Assessing customer risk…")
    try:
        client = prediction_client()
        version = client.health()["model_version"]
        saved = current.setdefault("predictions", {})
        if any(result["model_version"] != version for result in saved.values()):
            saved.clear()
        pending = [record for record in current["ready"].to_dict("records") if record["customerID"] not in saved]
        results = client.batch(pending, version=version,
                               progress=lambda done, total: progress.progress(done / total, text=f"Assessed {done:,} of {total:,} customers"))
        saved.update({result["customerID"]: result for result in results})
    except PredictionError as exc:
        current.setdefault("predictions", {}).update({result["customerID"]: result for result in exc.completed})
        current["assessment_error"] = str(exc)
    finally:
        progress.empty()
    st.rerun()


def scored_customers(current):
    frame = current["ready"].copy()
    results = current.get("predictions", {})
    for field in ("churn_probability", "prediction", "threshold", "model_version"):
        frame[field] = frame.customerID.map(lambda customer_id: results.get(customer_id, {}).get(field))
    frame["Assessment"] = frame.prediction.map({1: "Priority for review", 0: "Below threshold"}).fillna("Not assessed")
    return frame


def prediction_panel(result):
    if result is None:
        pending_result()
        return
    st.caption(f"Customer · {result['customerID']}")
    st.metric("Estimated churn risk", f"{result['churn_probability']:.1%}")
    if result["prediction"]:
        st.warning("Priority for retention review")
    else:
        st.success("Below the review threshold")
    st.caption(f"Review threshold: {result['threshold']:.0%}")
    st.markdown("**Signals raising this estimate**")
    if not result["top_risk_factors"]:
        st.caption("No risk-raising signals were returned for this customer.")
    for factor in result["top_risk_factors"]:
        name, value = factor["feature"], factor["value"]
        for field in ("Contract", "InternetService", "PaymentMethod"):
            if name.startswith(field + "_"):
                name = f"{LABELS.get(field, field)} {'is' if value else 'is not'} {name[len(field) + 1:]}"
                break
        else:
            label = LABELS.get(name, name.replace("_", " ").capitalize())
            name = f"{label}: {value:g}"
        st.write("• " + name)
    st.caption("These signals explain the model's estimate; they do not establish why a customer will leave.")
    with st.expander("Assessment details"):
        st.write("Model version: " + result["model_version"])


with st.sidebar:
    st.markdown('<div class="brand">retain<span>◎</span></div>'
                '<div class="brand-sub">CUSTOMER INTELLIGENCE</div>', unsafe_allow_html=True)
    st.radio("Workspace navigation", PAGES, key="page", label_visibility="collapsed")
    st.divider()
    st.button("Load sample customers", on_click=load_sample, width="stretch")
    st.button("Clear workspace", on_click=clear_workspace, width="stretch")

workspace = st.session_state.get("workspace")


def overview():
    title("YOUR RETENTION WORKSPACE", "Every customer is worth understanding.",
          "Prepare your customer portfolio, explore account information, and get ready for a more focused retention conversation.")
    if not workspace:
        st.markdown('<div class="hero"><div class="eyebrow">START WITH YOUR CUSTOMERS</div>'
                    '<h2>Good retention starts<br>with a clearer picture.</h2>'
                    '<p>Bring a customer spreadsheet into one workspace. Check the details, '
                    'explore your portfolio, and prepare customers for assessment.</p></div>', unsafe_allow_html=True)
        left, right, _ = st.columns([1.3, 1.3, 3])
        left.button("Upload customer file", type="primary", on_click=navigate, args=("Upload customers",), width="stretch")
        right.button("Explore sample data", on_click=load_sample, width="stretch")
        for column, number, heading, text in zip(st.columns(3), ["01", "02", "03"],
                ["Bring your data", "Check the details", "Understand the risk"],
                ["Upload CSV or Excel customer records.", "Review the file and resolve data issues.", "Assess risk and review customer insights."]):
            column.markdown(f'<div class="step"><span>{number}</span><strong>{heading}</strong><span>{text}</span></div>', unsafe_allow_html=True)
        st.divider()
        st.subheader("Your portfolio will appear here")
        st.caption("Load the sample or upload a customer file to begin. No customer data has been loaded.")
        return

    raw, ready, issues = workspace["raw"], workspace["ready"], workspace["issues"]
    st.caption(f"{'SAMPLE DATA' if workspace['sample'] else 'UPLOADED FILE'} · {workspace['name']}")
    results = workspace.get("predictions", {})
    mean_risk = sum(result["churn_probability"] for result in results.values()) / len(results) if results else None
    priority = sum(result["prediction"] for result in results.values()) if results else None
    for column, label, value in zip(st.columns(4),
            ["Customers loaded", "Customers assessed", "Average churn risk", "Priority customers"],
            [f"{len(raw):,}", f"{len(results):,}", f"{mean_risk:.1%}" if mean_risk is not None else "—", f"{priority:,}" if priority is not None else "—"]):
        column.metric(label, value)
    st.caption(f"{len(ready):,} valid customers · Risk summaries cover the {len(results):,} assessed customers.")
    if workspace.get("assessment_error"):
        st.error(workspace["assessment_error"] + " Completed results are preserved. Try again to assess the remaining customers.")
    if not issues.empty:
        st.warning(f"{issues['File row'].nunique()} customer rows need attention. Open Upload customers to review the issues.")
    if not ready.empty:
        first, second = st.columns([1, 1], gap="large")
        with first, st.container(border=True):
            st.subheader("A snapshot of your portfolio")
            st.caption("Contract mix · valid records in this workspace")
            counts = ready["Contract"].value_counts().rename_axis("Contract").to_frame("Customers")
            st.bar_chart(counts, color="#168773", horizontal=True, height=210)
        with second, st.container(border=True):
            st.subheader("Focus your next conversation")
            st.write("Assess your portfolio to identify customers for retention review and understand the signals behind each estimate.")
            if st.button("Assess customer risk", type="primary", key="overview_assess"):
                assess_workspace()
            st.caption(f"{len(results):,} of {len(ready):,} valid customers assessed")
    st.subheader("Customer portfolio")
    search, contract, assessment = st.columns([2, 1, 1])
    query = search.text_input("Search customer ID", placeholder="Find a customer…")
    contracts = contract.multiselect("Contract", ["Month-to-month", "One year", "Two year"])
    status = assessment.selectbox("Assessment", ["All customers", "Priority for review", "Below threshold", "Not assessed"])
    filtered = scored_customers(workspace)
    if query:
        filtered = filtered[filtered.customerID.str.contains(query, case=False, regex=False)]
    if contracts:
        filtered = filtered[filtered.Contract.isin(contracts)]
    if status != "All customers":
        filtered = filtered[filtered.Assessment.eq(status)]
    filtered = filtered.sort_values("churn_probability", ascending=False, na_position="last")
    columns = ["customerID", "Contract", "tenure", "InternetService", "MonthlyCharges"]
    display = filtered[columns].copy()
    display["Churn risk (%)"] = (filtered.churn_probability * 100).round(1)
    display["Assessment"] = filtered.Assessment
    table(display, height=320)
    st.caption(f"{len(filtered):,} of {len(ready):,} valid customers shown. Amounts use the currency of your source data.")
    if not filtered.empty:
        with st.expander("View a customer's information"):
            selected = st.selectbox("Customer", filtered.customerID.tolist())
            profile, result = st.columns([2, 1])
            with profile:
                table(filtered.loc[filtered.customerID.eq(selected)].T.reset_index().rename(columns={"index": "Field", filtered.loc[filtered.customerID.eq(selected)].index[0]: "Value"}).astype(str))
            with result:
                prediction_panel(results.get(selected))
        exported = filtered.drop(columns=["prediction"]).copy()
        st.download_button("Download customer results", csv_download(exported), "customer_results.csv", "text/csv")


def upload_customers():
    title("BUILD YOUR CUSTOMER PORTFOLIO", "Bring your customers into focus.",
          "Upload a spreadsheet, preview the records, and check that everything is ready for assessment.")
    upload, guide = st.columns([2, 1], gap="large")
    with guide, st.container(border=True):
        st.subheader("A good file starts here")
        st.write("One customer per row. Use the template's column names and keep customer IDs as text to preserve leading zeros.")
        st.caption("CSV or Excel (.xlsx) · up to 20 MB · 10,000 rows")
        sample = sample_customers().head(3)
        st.download_button("Download CSV template", csv_download(sample), "customer_template.csv", "text/csv", width="stretch")
        st.download_button("Download Excel template", excel_download(sample), "customer_template.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
        with st.expander("Required customer information"):
            st.write(", ".join(FIELDS))
        st.caption("Customer details are sent for prediction only when you choose to assess them.")
    with upload:
        file = st.file_uploader("Customer file", type=["csv", "xlsx"], key=f"upload_{st.session_state.get('upload_key', 0)}")
        if file:
            try:
                content = file.getvalue()
                if len(content) > 20 * 1024 * 1024:
                    raise ValueError("Choose a file smaller than 20 MB.")
                sheet = 0
                if file.name.lower().endswith(".xlsx"):
                    with pd.ExcelFile(BytesIO(content), engine="openpyxl") as book:
                        sheet = st.selectbox("Worksheet", book.sheet_names)
                frame = read_customers(content, file.name, sheet)
                st.caption(f"{len(frame):,} customers · {len(frame.columns)} columns")
                table(frame.head(8))
                extras = [field for field in frame.columns if field not in FIELDS]
                if extras:
                    st.info("These columns will be excluded from assessment: " + ", ".join(extras))
                if st.button("Check customer data", type="primary", width="stretch"):
                    set_workspace(frame, file.name)
                    st.success("File checked. Review the results below.")
            except (ValueError, OSError, ImportError) as exc:
                st.error(f"Could not prepare this file: {exc}")
                return
        else:
            st.info("Drop your customer file above, or use the sample customers from the sidebar.")
    current = st.session_state.get("workspace")
    if not current:
        return
    st.divider()
    st.subheader("Data readiness")
    st.caption(f"Checked dataset: {current['name']}")
    ready, issues = current["ready"], current["issues"]
    for column, label, value in zip(st.columns(3), ["Rows checked", "Valid customers", "Rows to fix"],
            [len(current["raw"]), len(ready), issues["File row"].nunique()]):
        column.metric(label, f"{value:,}")
    if not issues.empty:
        st.warning("Fix the listed rows and upload the corrected file. Invalid records are excluded from the prepared portfolio.")
        table(issues)
        st.download_button("Download issues", csv_download(issues), "customer_data_issues.csv", "text/csv")
    else:
        st.success("All customer records match the required format.")
    if current.get("assessment_error"):
        st.error(current["assessment_error"] + " Completed results are preserved; retry to continue.")
    st.caption(f"{len(current.get('predictions', {})):,} of {len(ready):,} valid customers assessed")
    left, right = st.columns(2)
    left.button("View prepared portfolio", on_click=navigate, args=("Overview",), width="stretch", disabled=ready.empty)
    if right.button("Assess customer risk", key="upload_assess", type="primary", width="stretch", disabled=ready.empty):
        assess_workspace()


def single_customer():
    title("ONE CUSTOMER, A CLOSER LOOK", "Start a customer conversation.",
          "Review an individual customer's details and understand their estimated churn risk.")
    form_column, result_column = st.columns([2, 1], gap="large")
    with form_column, st.form("customer_form"):
        record = {}
        defaults = sample_customers().iloc[0].to_dict()
        groups = {
            "Account details": ["customerID", "gender", "SeniorCitizen", "Partner", "Dependents", "tenure"],
            "Services": ["PhoneService", "MultipleLines", "InternetService", "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies"],
            "Contract & billing": ["Contract", "PaperlessBilling", "PaymentMethod", "MonthlyCharges", "TotalCharges"],
        }
        for heading, fields in groups.items():
            st.subheader(heading)
            columns = st.columns(2)
            for index, field in enumerate(fields):
                with columns[index % 2]:
                    label = LABELS.get(field, field)
                    choices = list(get_args(Customer.model_fields[field].annotation))
                    if choices:
                        record[field] = st.selectbox(label, choices, index=choices.index(defaults[field]))
                    elif field in ("SeniorCitizen", "tenure"):
                        record[field] = st.number_input(label, min_value=0, max_value=1 if field == "SeniorCitizen" else None,
                                                       value=int(defaults[field]), step=1)
                    elif field in ("MonthlyCharges", "TotalCharges"):
                        record[field] = st.number_input(label, min_value=0.0, value=float(defaults[field]), step=0.5)
                    else:
                        record[field] = st.text_input(label, value="", placeholder="e.g. CUSTOMER-001")
        submitted = st.form_submit_button("Prepare & assess customer", type="primary", width="stretch")
    with result_column:
        with st.container(border=True):
            st.subheader("Customer assessment")
            if submitted:
                st.session_state.pop("single_record", None)
                st.session_state.pop("single_prediction", None)
                ready, issues = validate_customers(pd.DataFrame([record]))
                if not issues.empty:
                    st.error("Please correct the customer details before continuing.")
                    table(issues[["Field", "Issue"]])
                else:
                    st.session_state.single_record = ready
                    try:
                        with st.spinner("Assessing customer…"):
                            st.session_state.single_prediction = prediction_client().predict(ready.iloc[0].to_dict())
                    except PredictionError as exc:
                        st.error(str(exc))
            prediction_panel(st.session_state.get("single_prediction"))
            if "single_prediction" in st.session_state:
                result = st.session_state.single_prediction
                export = st.session_state.single_record.assign(
                    churn_probability=result["churn_probability"], prediction=result["prediction"],
                    threshold=result["threshold"], model_version=result["model_version"])
                st.download_button("Download assessment", csv_download(export), "customer_assessment.csv", "text/csv", width="stretch")
            if "single_record" in st.session_state:
                st.download_button("Download prepared customer", csv_download(st.session_state.single_record),
                                   "prepared_customer.csv", "text/csv", width="stretch")
        st.caption("The form starts with example service values. Review every field before preparing a real customer.")


if st.session_state.page == "Overview":
    overview()
elif st.session_state.page == "Upload customers":
    upload_customers()
else:
    single_customer()

st.markdown('<div class="footnote">RETAIN · CUSTOMER RETENTION WORKSPACE &nbsp; / &nbsp; '
            'Customer insights for more focused retention conversations</div>', unsafe_allow_html=True)
