# Inference service

FastAPI wrapper around the `ml/` inference code. Loads the trained checkpoint
**once** at startup and serves predictions + Grad-CAM.

This is an **internal** service — bind it to `127.0.0.1` and let the Express API
proxy to it. Do not expose it publicly.

## Run

```powershell
# from the repo root
app\run_service.bat
# or directly
.\.venv\Scripts\python.exe -m uvicorn app.service:app --host 127.0.0.1 --port 8000
```

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | model loaded + version |
| GET | `/model/info` | architecture, classes, temperature |
| POST | `/predict` | multipart `file` (+ `explain`) → scores + gradcam |
| POST | `/gradcam` | multipart `file` → heatmap data-URI |

## Env

- `SKIN_MODEL_CHECKPOINT` — path to a `.pt` (default `ml/models/efficientnet_b0.pt`)
- `SKIN_DEVICE` — `cpu` or `cuda` (default `cpu`)

## Interactive API docs

While running: http://127.0.0.1:8000/docs
