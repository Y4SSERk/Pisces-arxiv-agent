# Deploying Pisces to Azure (Azure for Students)

Pisces deploys as two Azure resources:

| Part | Azure service | Plan | Cost |
|---|---|---|---|
| Frontend (React + Vite) | **Azure Static Web Apps** | Free | $0 |
| Backend (FastAPI + LangGraph) | **Azure App Service** (Linux, Python 3.12) | F1 Free (demo) or B1 | $0 / ~$13 per month |

```
Browser ──► Static Web App (React, global CDN)
              │  HTTPS + SSE
              ▼
           App Service (FastAPI) ──► Gemini / OpenRouter APIs
              │                  ──► ArXiv API
              ▼
           /home/data  (SQLite · Qdrant · cache · logs, persistent)
```

## What makes the project Azure-ready

| File | Purpose |
|---|---|
| `backend/requirements.txt` | Pinned dependencies (exported from `uv.lock`) used by the App Service build (Oryx) |
| `backend/startup.sh` | Startup command: runs Alembic migrations, then starts uvicorn on `$PORT` |
| `DATA_DIR` setting | All runtime data (DB, cache, vectors, logs) goes to persistent `/home/data` |
| `CORS_ORIGINS` / `VITE_API_URL` | Frontend ↔ backend URLs come from config, not code |
| `frontend/public/staticwebapp.config.json` | SPA routing fallback and security headers |
| `.github/workflows/ci.yml` | CI: backend tests + frontend lint/build on every push |

---

## Prerequisites

- Azure for Students subscription (https://azure.microsoft.com/free/students)
- Azure CLI: `winget install Microsoft.AzureCLI`, then `az login`
- Gemini API key (and optionally an OpenRouter key)

Pick a unique name and keep it for all steps:

```powershell
$APP = "pisces-<yourname>"
$RG  = "pisces-rg"
$LOC = "westeurope"
```

## 1. Backend: Azure App Service

```powershell
az group create --name $RG --location $LOC

az appservice plan create --name "$APP-plan" --resource-group $RG --sku F1 --is-linux

az webapp create --name "$APP-api" --resource-group $RG --plan "$APP-plan" --runtime "PYTHON:3.12"

az webapp config set --name "$APP-api" --resource-group $RG --startup-file "bash startup.sh"

az webapp config appsettings set --name "$APP-api" --resource-group $RG --settings `
  SCM_DO_BUILD_DURING_DEPLOYMENT=true `
  DATA_DIR=/home/data `
  GEMINI_API_KEY="<your-gemini-key>" `
  OPENROUTER_API_KEY="<your-openrouter-key>" `
  CORS_ORIGINS='["https://<your-static-web-app>.azurestaticapps.net"]'
```

Deploy the `backend` folder (Oryx installs `requirements.txt` during the build):

```powershell
cd backend
az webapp up --name "$APP-api" --resource-group $RG --runtime "PYTHON:3.12"
cd ..
```

Check it: `https://<APP>-api.azurewebsites.net/health` should return `{"status":"ok"}`.

> Store API keys only in **App Settings**, never in the repo. For a production setup, move them to **Azure Key Vault** and reference them with `@Microsoft.KeyVault(...)`.

## 2. Frontend: Azure Static Web Apps

In the Azure Portal: **Create resource → Static Web App**

| Field | Value |
|---|---|
| Plan | Free |
| Source | GitHub → `Y4SSERk/Pisces-arxiv-agent`, branch `main` |
| Build preset | React (Vite) |
| App location | `frontend` |
| Output location | `dist` |

Azure commits a GitHub Actions workflow to the repo that builds and deploys on every push.
Then add the backend URL as a **build-time** variable in that workflow's build step:

```yaml
env:
  VITE_API_URL: https://<APP>-api.azurewebsites.net
```

Push, wait for the action to finish, then open the Static Web App URL.
Finally, update `CORS_ORIGINS` on the backend (step 1) with the real Static Web App URL.

## 3. Verify

- [ ] `https://<APP>-api.azurewebsites.net/health` → `{"status":"ok"}`
- [ ] The frontend loads and **History** shows no errors (CORS OK)
- [ ] A review streams live, end to end
- [ ] Logs: `az webapp log tail --name "$APP-api" --resource-group $RG`

## 4. Stop or delete it (to avoid using credit)

```powershell
# Pause the backend (keeps the configuration)
az webapp stop --name "$APP-api" --resource-group $RG

# Or delete everything when the demo is over
az group delete --name $RG --yes --no-wait
```

## Free tier (F1) limits

- 60 CPU-minutes per day, 1 GB RAM: enough for a demo (a review mostly waits on network calls)
- The app sleeps when idle; the first request takes ~20–40 s to wake up
- No "Always On": switch the plan to **B1** for continuous use:
  `az appservice plan update --name "$APP-plan" --resource-group $RG --sku B1`
