# DermScreen — Skin Lesion Classification (Research Prototype)

A full-stack, research-oriented skin lesion classifier trained on **HAM10000**
(7 diagnostic classes), with explainable predictions (Grad-CAM), an honest
evaluation dashboard, and user accounts with prediction history.

> ⚠️ **Not a medical device.** Academic prototype only. It does not diagnose.
> Always consult a qualified dermatologist about any skin lesion.

## Architecture

```
Browser (HTML + Tailwind + vanilla JS + Chart.js)
   │  same-origin fetch
   ▼
Express API (Node) ── JWT auth, Multer upload, Zod validation
   │                 │
   │                 ▼
   │            PostgreSQL (users, model_versions, predictions)
   ▼
FastAPI inference service (Python + PyTorch)  ← internal only
   ▼
EfficientNet-B0 / ResNet50 checkpoint (ml/models/*.pt)
```

The image is **never persisted** — only the derived per-class scores are stored.

## Repository layout

| Path | Purpose |
|---|---|
| `ml/` | Python ML package: data, models, training, evaluation, inference |
| `app/service.py` | FastAPI inference service (loads model once) |
| `backend/` | Express API + static frontend |
| `backend/public/` | Tailwind/vanilla-JS pages |
| `backend/src/db/migrations/` | PostgreSQL schema |
| `notebooks/` | EDA + Colab GPU training notebook |
| `datasets/` | HAM10000 (gitignored, ~5 GB) |

## Prerequisites

- Python 3.11+ with `torch`, `torchvision`, `fastapi`, `uvicorn` (see `app/requirements.txt`)
- Node.js 20+
- PostgreSQL 14+

## 1. Configure

```powershell
cd backend
Copy-Item .env.example .env
# edit .env: set JWT_SECRET and your PostgreSQL credentials
```

## 2. Create the database + schema

```powershell
# create the DB (once)
& "C:\Program Files\PostgreSQL\18\bin\psql" -U postgres -c "CREATE DATABASE skin_cancer;"
# apply migrations
npm run migrate
```

## 3. Train a model (or use the bundled checkpoint)

The repo ships `ml/models/efficientnet_b0.pt`. To train better:

```powershell
# dataset integrity audit (re-runnable; writes integrity_report.json)
.\.venv\Scripts\python.exe -m ml.integrity

# local CPU (slow) — or use notebooks/train_gpu_colab.ipynb on a GPU
.\.venv\Scripts\python.exe -m ml.train --arch efficientnet_b0 --epochs 8 --unfreeze
```

Register its metrics for the dashboard:

```powershell
cd backend
node scripts/register_model.js enet_head_8ep   # your run-name
```

## 4. Run the services (two terminals)

```powershell
# Terminal 1 — inference service (internal)
app\run_service.bat

# Terminal 2 — API + frontend
cd backend
npm start
```

Open **http://localhost:4000** → create an account → **Analyze**.

## Configuration (backend/.env)

| Var | Meaning |
|---|---|
| `DATABASE_URL` or `PG*` | PostgreSQL connection |
| `JWT_SECRET` | signing key for auth tokens |
| `ML_SERVICE_URL` | internal FastAPI address (default `http://127.0.0.1:8000`) |
| `MAX_UPLOAD_MB` | upload size cap (default 10) |

## Honest, current limitations

- Trained on dermatoscopic images, predominantly light skin — may not generalise.
- The bundled checkpoint is a **frozen-backbone baseline** (test macro-F1 ≈ 0.37).
  Full fine-tuning on GPU (see the Colab notebook) is the path to better scores.
- Rare classes (`df`, `vasc`) are poorly learned.
- Grad-CAM is an approximate explanation, not proof of correct reasoning.

## API (summary)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | – | create account |
| POST | `/api/auth/login` | – | get JWT |
| GET | `/api/auth/me` | JWT | current user |
| POST | `/api/predictions` | JWT | upload image → prediction |
| GET | `/api/predictions/history` | JWT | paginated history |
| GET | `/api/predictions/stats` | JWT | per-user aggregates |
| GET | `/api/predictions/:id` | JWT | one prediction |
| GET | `/api/health` | – | API + DB + ML liveness |
| GET | `/api/health/model` | – | model metadata |
| GET | `/api/health/model/metrics` | – | active model metrics |
