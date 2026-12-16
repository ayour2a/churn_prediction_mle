# Deploy with Render and Streamlit

Use one GitHub repository and branch `main` for both services:
**Render runs the Docker backend; Streamlit Community Cloud runs the frontend.**
No frontend Docker image is needed. Students should use their own repository/fork.

## 1. Deploy the backend using render.yaml

1. Push the latest code, including `render.yaml`, `Dockerfile`, API requirements,
   and all four JSON files in `deploy/model/`, to GitHub.
2. Sign in to [Render](https://dashboard.render.com/) and allow access to the repo.
3. Select **New > Blueprint**, connect the repository, choose **main**, and use
   **render.yaml** as the Blueprint path. If a Blueprint already exists, sync it
   instead of creating a second backend.
4. Review the single `churn-api` service and deploy. The YAML already sets Docker,
   `./Dockerfile`, the Free plan, `PORT=8000`, and health-check path `/health`.
5. When the service is live, copy its public HTTPS URL. Open that URL with `/health`
   added and confirm `status: ready`. Open `/docs` and test `/predict` using
   [examples/customer.json](../examples/customer.json).

Keep the copied **base URL**, for example `https://churn-api-xxxx.onrender.com`.
The backend root page can return 404; `/health` and `/docs` are the check URLs.
Our API needs no database or separate model upload: the serving JSON is in the image.

## 2. Deploy the frontend on Streamlit

1. Sign in at [Streamlit Community Cloud](https://share.streamlit.io/) and connect
   GitHub repository access when prompted, even if you signed in through GitHub.
2. Select **Create app**, choose your existing repository, and enter:

| Setting | Value |
|---|---|
| Repository | `AbooMardiiyah/churn-prediction-mle`, or your student's fork |
| Branch | `main` |
| Main file | `src/ui/app.py` |

3. For a new deployment, choose **Python 3.12** under Advanced settings before
   deploying. Streamlit uses the adjacent `src/ui/requirements.txt` for UI packages.
4. Deploy. If the page has already opened automatically, continue below to connect
   it to the backend; keep the existing working app.

The entrypoint includes the fix for importing the shared `src` package. Use the
latest `main` branch if an older deployment reports `No module named 'src'`.

## 3. Connect the frontend to Render

1. Confirm the Render base URL plus `/health` returns `status: ready`.
2. In the Streamlit workspace, open **the app's ⋮ menu > Settings > Secrets**.
3. Add this setting, replacing the example with your actual Render base URL:

```toml
CHURN_API_URL = "https://churn-api-xxxx.onrender.com"
```

4. Click **Save**, then use the app's **⋮ > Reboot** option and confirm.
5. Open the frontend, select **Explore sample data**, then **Assess customer risk**.
   Confirm scores appear. Also test a single customer, CSV/Excel upload and downloads.

Use only the public HTTPS base address in the setting: no `/health`, `/docs`,
`:8000`, `localhost` or Docker service name. Keep other existing secrets intact;
never commit `.streamlit/secrets.toml` to GitHub. Requests are server-to-server,
so this setup needs no browser CORS changes.

Share the **Streamlit URL** with students. The Render URL serves the API.

## Updates and quick checks

- Push app changes to `main`; the connected platforms can pick them up automatically.
  Keep Render settings in `render.yaml` and the frontend URL setting in Secrets.
- If the backend address changes, update `CHURN_API_URL`, save and reboot Streamlit.
- If scoring fails, check Render `/health` first, then the saved URL and Cloud logs.
- Free Render services sleep after 15 idle minutes and may take about a minute to
  wake. Open `/health` before a class demonstration.

For local startup and training, see [Getting started](GETTING_STARTED.md).
For reducing the backend image, see [the student assistant instructions](SMALL_BACKEND_IMAGE.md).

Official references, checked 2026-12-13:
[Render Blueprints](https://render.com/docs/infrastructure-as-code),
[Streamlit deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy),
[Streamlit settings and Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/app-settings),
[Streamlit reboot](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/reboot-your-app),
[Render free services](https://render.com/docs/free).
