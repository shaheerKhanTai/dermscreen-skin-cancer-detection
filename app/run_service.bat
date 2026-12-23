@echo off
REM Start the FastAPI inference service (Windows).
REM Run from the repository root. Requires the .venv with torch+fastapi installed.
setlocal
cd /d "%~dp0.."
if "%SKIN_DEVICE%"=="" set SKIN_DEVICE=cpu
if "%SKIN_MODEL_CHECKPOINT%"=="" set SKIN_MODEL_CHECKPOINT=ml\models\efficientnet_b0.pt
echo Starting inference service on http://127.0.0.1:8000 ...
.venv\Scripts\python.exe -m uvicorn app.service:app --host 127.0.0.1 --port 8000
