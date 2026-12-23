# How DermScreen works — a guided walkthrough

This document is for *you*, the developer. It explains each layer of the system,
why it exists, and how the pieces talk to each other, so you can defend the design
in a viva or job interview.

---

## 1. The big picture

```
        ┌─────────────────────────────────────────────┐
        │  Browser: HTML + Tailwind + vanilla JS       │
        │  (predict.html, dashboard.html, …)           │
        └───────────────┬─────────────────────────────┘
                        │  fetch('/api/...')  (same origin → no CORS pain)
                        ▼
        ┌─────────────────────────────────────────────┐
        │  Express API (Node)                          │
        │  • JWT auth (bcrypt-hashed passwords)        │
        │  • Multer upload, Zod validation             │
        │  • talks to PostgreSQL (pg, parameterized)   │
        │  • proxies image bytes → FastAPI             │
        │  • serves the static frontend                │
        └───────┬───────────────────────────┬─────────┘
                │                           │
                ▼                           ▼
    ┌────────────────────┐      ┌───────────────────────────┐
    │ PostgreSQL         │      │ FastAPI + PyTorch (internal)│
    │ users              │      │ • loads model ONCE          │
    │ model_versions     │      │ • preprocess → model → scores│
    │ predictions        │      │ • Grad-CAM heatmap          │
    └────────────────────┘      └───────────────────────────┘
```

Why three processes instead of one?
- **Separation of concerns.** Node is great at HTTP, auth, SQL, uploads. Python
  is required for PyTorch. Mixing them in one runtime is fragile.
- **Never run PyTorch inside Node.** There is no mature, production-grade bridge;
  the whole ML ecosystem is Python.
- **The Python service stays internal.** It holds model weights and does heavy
  compute; only Express is public.

---

## 2. The ML pipeline (the heart)

### Data (`ml/data.py`)
- `datasets/processed/splits.csv` already lists each image and its `train`/`val`/`test`
  split, built with a **lesion-disjoint** strategy: every image of a given lesion
  (`lesion_id`) lives in exactly one split. This prevents the model from "memorising"
  a lesion it has seen in training and then scoring it on the test set.
- Class order is fixed: `nv, mel, bkl, bcc, akiec, vasc, df`. The index a model
  outputs must always map back to the same label — that mapping lives in one place
  (`ml/config.py`) and is saved inside every checkpoint.
- Images → tensor → ImageNet normalisation. Training adds augmentation (crop, flips,
  rotation, colour jitter) so the model doesn't overfit the exact training pixels.

### Model (`ml/model.py`)
- **Transfer learning:** start from an ImageNet-pretrained EfficientNet-B0 (or
  ResNet50), throw away the 1000-class head, add a fresh 7-class linear head.
- **Frozen vs unfrozen:** frozen trains only the head (fast, weaker); unfreezing
  fine-tunes the whole network (slow, stronger). The code supports both.

### Training (`ml/train.py`)
- **Class imbalance:** HAM10000 is ~67% `nv`. Weighted cross-entropy (and an optional
  Focal Loss) gives rare classes more influence.
- **Optimiser:** AdamW with a **discriminative learning rate** — gentle on the
  pretrained backbone, full on the new head.
- **Schedule:** linear warm-up then cosine decay.
- **Early stopping + best-by-macro-F1 checkpointing.** We save the model at its best
  *macro-F1* epoch, not the last one, because accuracy is misleading under imbalance.
- **Temperature calibration:** after training we fit one scalar `T` on the validation
  set so the reported confidence is closer to the true probability. Saved in the
  checkpoint and applied at inference.

### Evaluation (`ml/evaluate.py`)
- Accuracy (for reference only), **macro-F1** (treats all classes equally),
  per-class precision/recall/**specificity**, one-vs-rest **ROC-AUC**, and a
  confusion matrix.
- **Malignant-as-a-group recall**: of all truly malignant lesions, how many did we
  flag as *any* malignant class? This is the clinically costly miss and is reported
  separately from single-class metrics.

### Inference (`ml/predict.py`)
- Loads a checkpoint, preprocesses with the *same* transforms as eval, runs the
  model, applies temperature, softmaxes → 7 probabilities.
- Decides an `urgency`: high malignant probability → "malignant-suspected"; low top
  confidence → "uncertain" (abstain, refer to a dermatologist); else "likely-benign".
- **Grad-CAM**: hooks the last conv block, backprops from the predicted class, and
  produces a coarse heatmap of which spatial regions mattered, overlaid on the image.

---

## 3. The FastAPI service (`app/service.py`)
- Loads the model **once** in a `lifespan` handler — not per request.
- Validates uploads by **decoding the bytes** (a fake `.jpg` fails), enforces a size
  cap, converts to RGB.
- Returns JSON: `top_class`, `confidence`, `scores` (all 7), `ranked`, `malignant_prob`,
  `abstain`, `urgency`, and an optional base64 Grad-CAM image.

---

## 4. The Express API (`backend/`)
```
src/
  app.js                wires middleware + routes
  server.js             starts the listener
  config.js             reads env, fails loud on missing secrets
  db/pool.js            pg Pool + query() + withTransaction()
  db/migrations/        versioned .sql (run with `npm run migrate`)
  middleware/           auth (JWT), upload (multer), error handling, static
  routes/               authRoutes, predictionRoutes, healthRoutes
  services/             authService, predictionService, mlClient
  utils/errors.js       typed AppError → safe HTTP status
```
- **Parameterized SQL everywhere** (`$1, $2, …`) — no string concatenation, so no SQL
  injection.
- **Images are never stored.** We forward bytes to FastAPI, get scores, and persist
  only the scores. This is a privacy-conscious default for a medical-adjacent app.
- **Auth:** passwords hashed with bcrypt (12 rounds); login returns a signed JWT the
  browser sends as `Authorization: Bearer …`. Every prediction is scoped to `user_id`.

### Database schema (`001_init.sql`)
- `users` — accounts.
- `model_versions` — one row per trained model, with metrics in JSONB and a partial
  unique index guaranteeing **at most one active model**.
- `predictions` — one row per analysis: scores (JSONB), confidence, urgency, model
  version FK, user FK. Indexed by `(user_id, created_at)` for fast history.

---

## 5. The request flow for one prediction

1. User drops an image in `predict.html`.
2. JS `FormData` → `POST /api/predictions` with the JWT.
3. Express validates auth, runs Multer (memory storage, 10 MB cap), and Zod-checks input.
4. `predictionService` calls `mlClient.predictImage` → `POST http://127.0.0.1:8000/predict`.
5. FastAPI decodes, preprocesses, runs the model + Grad-CAM, returns JSON.
6. Express inserts a `predictions` row (scores only) and returns the full result.
7. Browser renders the class chart + Grad-CAM + urgency banner.

The image bytes die in memory; the database holds only the derived scores.

---

## 6. Why the reported numbers are what they are

The bundled checkpoint is a **short frozen-backbone baseline**. With a frozen
backbone the model cannot adapt its features to dermatology, so macro-F1 is modest
(~0.37) even though melanoma recall is decent. The path to good performance is
**full fine-tuning on a GPU** (see `notebooks/train_gpu_colab.ipynb`). The whole
point of the honest metrics dashboard is that we show real numbers, including the
unflattering ones.
