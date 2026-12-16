# Churn Prediction

A telecom customer retention app with CSV/Excel uploads, an individual customer
form, churn predictions, model explanations, filters, and result downloads.
Notebooks, feature engineering, training code and validation reports remain in this
repository for the course.
The course follows the production-ready ML approach from The Neural Maze.

There is **one backend and one frontend**:

| Component | Local use | Cloud deployment |
|---|---|---|
| FastAPI backend | One Docker container | Render, using the same `Dockerfile` |
| Streamlit frontend | Local Python process | Streamlit Community Cloud |

The frontend calls the backend over HTTP. There is no frontend Docker image.

## Run the app locally

Install **Git, uv, Docker with Compose, and Make** first. See the
[setup guide](docs/GETTING_STARTED.md) for installation and Windows/WSL instructions.
The commands below run from the repository root in a Linux/WSL shell.

```bash
git clone https://github.com/AbooMardiiyah/churn-prediction-mle.git
cd churn-prediction-mle
make start
make ui
```

`make start` builds and starts the backend in the background. `make ui` prepares
`.venv-ui/`, installs the pinned UI dependencies, and runs Streamlit in your terminal.
You can run these commands in the same terminal, in order.
The included model in `deploy/model/` lets you try the app without downloading the
training dataset, running notebooks, or installing the training environment.

- Frontend: **http://localhost:8501**
- API documentation: **http://localhost:8000/docs**
- Backend readiness: **http://localhost:8000/health**

Stop Streamlit with **Ctrl+C**, then run **`make stop`** to stop the backend.
Starting the UI alone still allows data preparation; predictions require the API.

## Use the workspace

1. Select **Explore sample data**, upload `.csv`/`.xlsx`, or enter one customer.
2. Review validation issues. Templates contain the 20 required input columns:
   customer ID plus 19 customer attributes.
3. Assess customer risk. The backend creates the 29 model features and returns
   real predictions and their risk-raising signals.
4. Filter the portfolio, inspect a customer, and download results.

Uploads support up to 20 MB and 10,000 rows. Larger assessments use API batches of
up to 100 customers. If a later batch fails, completed results remain available
and retrying scores the remaining customers. Sample input records are synthetic;
their scores come from the actual model. **Clear workspace** removes session data.

## Commands

| Command | Action |
|---|---|
| `make` | Show help without starting anything |
| `make start` | Build/start the backend; remove an old frontend Docker container if present |
| `make ui` | Install UI dependencies and run Streamlit locally; Ctrl+C stops it |
| `make stop` | Stop the backend |
| `make build` | Build the backend without starting it |
| `make status` | Show backend container status |
| `make logs` | Follow backend logs; Ctrl+C exits the log viewer |
| `make lock` | Regenerate API and UI pinned requirements from their inputs |

There is one `Dockerfile`, one `compose.yaml`, and one serving implementation:
[`src/inference_pipeline/predict.py`](src/inference_pipeline/predict.py).
The backend uses XGBoost's CPU library directly, including its feature contributions.
Its image measured about **217 MB on Linux x86-64 with Python 3.12**. It excludes
Streamlit, scientific Python packages, notebooks, datasets and training tools.
Image storage and running RAM are separate measurements.

For students: [instructions to give your assistant to shrink the backend image](docs/SMALL_BACKEND_IMAGE.md).

## Dependencies

| Environment | Editable inputs | Pinned installation file |
|---|---|---|
| API | `requirements-api.in` | `requirements-api.txt` |
| Streamlit | `src/ui/requirements.in` | `src/ui/requirements.txt` |
| Training/development | `pyproject.toml` | `uv.lock` |

The `.in` files list direct dependencies. Generated `.txt` files include exact
versions and hashes; edit the inputs and run `make lock` to update them together.
The Docker builder separately pins the XGBoost CPU wheel and its accepted hashes
in `Dockerfile`, extracts its shared libraries, and leaves build tools outside the
final image. The UI uses `.venv-ui/`; training uses `.venv/`.

## Deploy from the same repository

Follow the [deployment guide](docs/DEPLOYMENT_OPTIONS.md): deploy the backend on
Render first, then the frontend on Streamlit Community Cloud. Set `CHURN_API_URL`
in Streamlit Secrets to the backend's public HTTPS URL. Both services use the same
GitHub repository and branch with different entrypoints and dependencies.

For an existing Render service, its Dockerfile path must be **`./Dockerfile`**.

## Training and notebooks

Follow [Training and notebooks](docs/GETTING_STARTED.md#training-and-notebooks)
for `uv sync`, notebook setup, data download, feature engineering, model training,
export and tests. Full course tests require the local datasets and fitted artifacts
created by that workflow. The Docker API and Streamlit environment stay separate.

## Repository layout

```text
churn-prediction-mle/
├── Dockerfile                 # Only the backend
├── compose.yaml               # Local backend service
├── render.yaml                # Render backend configuration
├── deploy/model/              # Four serving JSON files
├── docs/                      # Setup and cloud deployment instructions
├── notebooks/                 # Course notebooks 00–04
├── reports/                   # Validation reports
├── data/                      # Local datasets, ignored by Git
├── models/                    # Training and feature artifacts
├── src/
│   ├── api/                   # Request schemas and endpoints
│   ├── feature_pipeline/      # Validation and feature engineering
│   ├── training_pipeline/     # Training and evaluation
│   ├── inference_pipeline/    # One serving implementation
│   ├── ui/                    # Streamlit app and its requirements
│   └── utils/                 # Project paths
├── scripts/                   # Serving export and requirement generation
├── tests/                     # Inference, API, UI and pipeline checks
└── pyproject.toml / uv.lock   # Training/development dependencies
```

Keep customer files, local environments, caches and secrets out of Git. The
`.streamlit/secrets.toml` file is ignored; use the Cloud dashboard for hosted values.
Reserve the holdout for final evaluation. Notebook work moves into `src/` when it
becomes part of the application or a reproducible pipeline.
