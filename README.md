# Telecom Customer Retention Intelligence

Customer churn puts recurring revenue and customer relationships at risk. This
project helps telecom retention teams focus their attention by turning customer
account data into churn-risk estimates and explanations they can review before
starting a retention conversation. Predictions are decision support, not
certainty about why a customer may leave.

The application combines an XGBoost model with SHAP explanations, a FastAPI
prediction service, and a Streamlit retention workspace. Teams can prepare
customer files, assess individual customers or batches, and review estimated
risk alongside the signals that raise each estimate.

## Architecture

![Project architecture](docs/architecture.png)

## How it works

1. **Prepare the data:** download the public Telco Customer Churn dataset,
   create stratified data splits, and validate customer records.
2. **Clean and prepare features:** the implemented pipeline trims text,
   normalizes charge values, removes duplicate customer IDs, encodes churn
   labels, simplifies service categories, and builds model features. It checks
   the cleaned data and feature schema before saving the training and
   evaluation datasets.
3. **Train and explain:** train and evaluate an XGBoost classifier. At
   prediction time, SHAP identifies the strongest risk-raising signals for
   each customer.
4. **Serve retention decisions:** FastAPI provides single-customer and batch
   scoring; Streamlit provides a workspace for customer files, portfolio
   review, and individual assessments.

## Run the application

### Requirements

- Python 3.10 or newer
- [uv](https://docs.astral.sh/uv/)
- Docker Desktop (for the containerized application)

### Prepare the data

From the project directory:

```powershell
uv sync --group dev
uv run python -m src.feature_pipeline.load
```

Run `notebooks/00_data_spilt.ipynb` to create the stratified train, evaluation,
and holdout splits in `data/raw/`. Then run the cleaning and feature pipeline:

```powershell
uv run python -m src.feature_pipeline.build
```

The pipeline validates incoming and cleaned training/evaluation data, learns
the categorical encoder from training data only, and writes the processed
features and serving feature artifacts. The holdout split is kept separate.

### Start the services

```powershell
docker compose up -d --build
```

- Retention workspace: http://127.0.0.1:8501
- Prediction API documentation: http://127.0.0.1:8000/docs
- API health: http://127.0.0.1:8000/health

Stop the services with:

```powershell
docker compose down
```

## Run tests

```powershell
uv run pytest
```

## Project layout

```text
configs/                 Training and pipeline configuration
data/                    Raw, split, and processed customer datasets
docs/                    Project documentation and architecture diagram
models/                  Model, encoder, and serving artifacts
notebooks/               Data exploration, feature engineering, and modeling
src/
  api/                   FastAPI application and request/response schemas
  feature_pipeline/      Data download, cleaning, validation, and features
  inference_pipeline/    XGBoost predictions and SHAP explanations
  training_pipeline/     Model training and evaluation
  ui/                    Streamlit retention workspace
tests/                   Pipeline, API, and UI tests
```

Data under `data/` is ignored by Git. Download the source data and run the
notebook split step locally to generate it.
