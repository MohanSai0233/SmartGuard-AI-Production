# SmartGuard-AI

SmartGuard-AI is a PPE monitoring application with a React/Vite dashboard,
a FastAPI service, YOLO model assets, PPE compliance analysis, and optional
offline video/edge workers.

## Project layout

```text
ai/                         PPE and restricted-zone helpers, model files
backend/                    FastAPI app, auth, settings, alerts, workers
data/                       SQLite database, sample images/videos, uploads
frontend/                   React/Vite application
outputs/                    Generated annotated media and web results
scripts/diagnostics/         Optional model and pipeline tools
tests/                      Automated unit and API authentication tests
references/                 SH17 dataset reference material
api.py                      Backwards-compatible API import for uvicorn
create_user.py               Backwards-compatible account creation command
```

## Run locally

From the repository root, activate the Python environment, install backend
dependencies if needed, provision an account, and start the API:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python create_user.py operator@example.com
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000 --reload
```

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). Vite proxies API and
processed-video requests to the local backend. The root `api.py` and
`create_user.py` remain as compatibility launchers.

Run automated tests from the repository root:

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Optional diagnostics are run as modules from the repository root, for example:

```powershell
python -m scripts.diagnostics.inspect_model
```

For authentication configuration and cloud deployment limitations, see
[AUTH_SETUP.md](AUTH_SETUP.md).
