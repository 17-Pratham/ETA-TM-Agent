# SBD Smart Inbound Intelligence

Initial React/TypeScript and FastAPI foundation. The final functional specification (FS) will define the workflow and business rules.

## Prerequisites

Python 3.13 and Node.js 24 were used for this setup. Use a Node version supported by the Vite version in `frontend/package.json`. First clone the repository and enter its directory:

```powershell
git clone https://github.com/17-Pratham/ETA-TM-Agent.git
Set-Location ETA-TM-Agent
```

## Backend (PowerShell, from the project root)

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Set-Location backend
python -m uvicorn app.main:app --reload
```

If PowerShell blocks activation scripts, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` in that terminal and activate again. Alternatively, use `backend\.venv\Scripts\python.exe` directly without activation. The backend runs at `http://127.0.0.1:8000`.

## Frontend (a second PowerShell terminal, from the project root)

```powershell
Set-Location frontend
npm.cmd install
npm.cmd run dev
```

Open the URL printed by Vite. `npm.cmd` works even if PowerShell blocks `npm.ps1`.

## Checks

From `frontend`, run:

```powershell
npm.cmd run build
npm.cmd run lint
```

With the backend running, in another PowerShell terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

The endpoint returns `{"status":"ok"}`. Shipment list and detail endpoints serve synthetic data from the generated bundle; see [shipment data](docs/shipment-data.md) for regeneration, API, and proxy setup. No live external integrations are implemented.

The root requirements file also installs the Python dependency used by the spreadsheet scripts. Frontend dependencies are installed separately with npm.

The selected-shipment assistant can use Amazon Bedrock after backend-only configuration. See [assistant setup and limitations](docs/assistant.md).

For current weather and road-route demonstration evidence, see [external evidence setup and limitations](docs/external-evidence.md).

For matching rules, cutoffs and limitations of the synthetic historical summary, see [historical evidence](docs/historical-evidence.md).
