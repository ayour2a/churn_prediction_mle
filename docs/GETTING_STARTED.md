# Getting started

To **run the existing app**, follow steps 1–3 below. The serving model is included
in the repository. Training, notebooks and their larger environment are a separate
[course workflow](#training-and-notebooks).
For hosting, see the [deployment guide](DEPLOYMENT_OPTIONS.md).

## 1. Install the local app tools

You need Git, Make, [uv](https://docs.astral.sh/uv/getting-started/installation/),
and Docker with the Compose plugin. uv can install Python when needed.
The Make commands use Unix-style paths: use a Linux/WSL terminal for these steps.

**Windows:** install [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
and enable its [WSL integration](https://docs.docker.com/desktop/features/wsl/)
for Ubuntu. Run the commands below inside Ubuntu, with Docker Desktop running.
Keep the repository under your Linux home directory, such as `~/projects`.

**Ubuntu / WSL:**

```bash
sudo apt update
sudo apt install -y git curl make
curl -LsSf https://astral.sh/uv/install.sh | sh
```

On Linux without Docker Desktop, install [Docker Engine and Compose](https://docs.docker.com/engine/install/)
using Docker's instructions for your distribution. On macOS, use your Unix terminal
with Git, Make, uv and Docker Desktop installed; the tested classroom setup is Linux/WSL.

Close and reopen the terminal after installing tools. Check:

```bash
git --version
uv --version
make --version
docker compose version
```

Docker Desktop or the Docker Engine service must be running before `make start`.

## 2. Get the code and start the backend

```bash
git clone https://github.com/AbooMardiiyah/churn-prediction-mle.git
cd churn-prediction-mle
make start
```

Students using a fork should replace the repository URL with their own.
The command builds the single backend image and starts one container. It also
removes the old frontend Docker container if you used an earlier project version.
Check http://localhost:8000/health for `status: ready`, or open
http://localhost:8000/docs for the API documentation.

## 3. Start the frontend locally

From the same repository directory, after `make start` finishes:

```bash
make ui
```

This creates or reuses `.venv-ui/` with Python 3.12, installs only the UI's pinned
requirements, and runs Streamlit in this terminal. Open http://localhost:8501.
The UI sends predictions to http://127.0.0.1:8000 by default. No frontend Docker
container is needed, and you do not need `uv sync` to use the app.

Load sample customers, assess risk, then try an uploaded CSV/Excel file or the
single-customer form. Predictions require a running backend. Data preparation can
still be demonstrated with the backend stopped.

To shut down, press **Ctrl+C** in the Streamlit terminal, then run:

```bash
make stop
```

Run `make status` to check the backend. Run `make logs` in another terminal while
the UI is open if you need backend logs. `make build` only builds the image.

## Training and notebooks

This section reproduces the course. Its datasets and fitted artifacts are required
for the full test suite, but are not required to run the included app model.

1. Create the training/development environment from the repository root:

```bash
uv sync
uv run python -m ipykernel install --user --name churn-mle --display-name "Python (churn-mle)"
uv run python -m src.feature_pipeline.load
```

`uv sync` uses `pyproject.toml` and `uv.lock` to prepare `.venv/`, separately from
`.venv-ui/`. If Kaggle is unavailable, download the dataset from
[the dataset page](https://www.kaggle.com/datasets/blastchar/telco-customer-churn)
and save its CSV as `data/raw/telco_churn.csv`.

2. Open notebooks in VS Code/Jupyter and select the **Python (churn-mle)** kernel.
   Run them in order: `00_data_split`, `01_EDA_cleaning`, `02_feature_engineering`,
   `03_baseline_models`, then `04_xgboost_tuning`. Notebook 00 creates the data
   splits; notebook 04 produces the selected candidate artifacts for training.
3. Build and validate features, then train the selected model:

```bash
uv run python -m src.feature_pipeline.build
uv run python -m src.training_pipeline.train
```

4. Export that model and its fitted encoder together, then run tests:

```bash
uv run python scripts/export_bundle.py models/week5_serving deploy/model
uv run pytest
```

The export updates the four serving JSON files. The parity tests compare their
predictions and features with the fitted training artifacts. Keep the holdout
reserved for final evaluation. After exporting a changed model, `make start`
rebuilds the backend to use it; commit the JSON bundle when publishing that model.

## Update an existing checkout

Stop any previous local Streamlit process with Ctrl+C before starting another.

```bash
git pull
make start
make ui
```

For course work, also run `uv sync` when training dependencies change. To update
runtime dependencies, edit the API/UI `.in` files and run `make lock`; commit both
inputs and generated `.txt` files. See the [dependency table](../README.md#dependencies).

## Troubleshooting

| Problem | What to check |
|---|---|
| `uv` or `make` not found | Reopen the terminal; install tools inside the WSL/Linux environment where commands run |
| Docker daemon unavailable | Start Docker Desktop/Engine; on Windows check WSL integration |
| Port 8000 already in use | Check `docker ps`; stop the duplicate API before using the project container |
| Port 8501 already in use | Stop the existing Streamlit process; `make start` removes the old project frontend container |
| UI opens but scoring fails | Check `/health`, then backend logs; verify `CHURN_API_URL` if you changed it |
| Notebook cannot import `src` | Open the repository root and select the project's training kernel |
| Tests report missing data/artifacts | Complete the training/notebook workflow before running the full course suite |
| UI dependencies need a clean install | Stop Streamlit, remove only `.venv-ui/`, and run `make ui` again |
| Training environment needs a clean install | Stop notebook kernels, remove only `.venv/`, and run `uv sync` again |
