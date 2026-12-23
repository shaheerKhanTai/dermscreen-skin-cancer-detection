#!/usr/bin/env bash
# Waits for EfficientNet training to finish, then:
#   1. backs up the old checkpoint
#   2. promotes the new best checkpoint to ml/models/efficientnet_b0.pt
#   3. regenerates full metrics (val+test) via evaluate_checkpoint
#   4. registers the model in PostgreSQL (active)
#   5. restarts the FastAPI inference service so the app serves the new model
# Logs everything to ml/training/post_training.log
set -uo pipefail

ROOT="/c/Users/USert/Desktop/Skin Cancer Classifier"
cd "$ROOT" || exit 1
LOG="$ROOT/ml/training/post_training.log"
TRAIN_LOG="$ROOT/ml/training/enet_head_8ep.log"
RUN="enet_head_8ep"
PY="$ROOT/.venv/Scripts/python.exe"

log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }

log "watcher started; waiting for '$RUN' training to finish..."

# Wait until the DONE line appears (train.py prints it last) or process gone.
for i in $(seq 1 720); do   # up to 12h at 60s
  if grep -q "^DONE" "$TRAIN_LOG" 2>/dev/null; then
    log "detected DONE in training log."
    break
  fi
  sleep 60
done

if ! grep -q "^DONE" "$TRAIN_LOG" 2>/dev/null; then
  log "ERROR: training did not report DONE within the wait window. Aborting."
  exit 2
fi

# small settle delay for file flush
sleep 3

NEW_CKPT="$ROOT/ml/models/$RUN.pt"
FINAL_CKPT="$ROOT/ml/models/efficientnet_b0.pt"

if [ ! -f "$NEW_CKPT" ]; then
  log "ERROR: expected checkpoint not found: $NEW_CKPT"
  exit 3
fi

# 1. backup old
if [ -f "$FINAL_CKPT" ]; then
  cp "$FINAL_CKPT" "$ROOT/ml/models/efficientnet_b0.backup-$(date +%Y%m%d).pt"
  log "backed up previous checkpoint."
fi

# 2. promote
cp "$NEW_CKPT" "$FINAL_CKPT"
log "promoted $RUN.pt -> efficientnet_b0.pt"

# 3. regenerate full metrics from the promoted checkpoint
log "regenerating metrics (val+test)..."
"$PY" -m ml.evaluate_checkpoint "$FINAL_CKPT" --run-name "$RUN" >>"$LOG" 2>&1
if [ $? -ne 0 ]; then log "WARN: evaluate_checkpoint failed; using training-time metrics."; fi

# 4. register in Postgres
log "registering model version in PostgreSQL..."
( cd "$ROOT/backend" && node scripts/register_model.js "$RUN" >>"$LOG" 2>&1 )
if [ $? -ne 0 ]; then log "ERROR: register_model failed."; else log "model registered (active)."; fi

# 5. restart FastAPI service
log "restarting inference service..."
PID=$(netstat -ano 2>/dev/null | grep ":8000" | grep LISTENING | awk '{print $NF}' | head -1)
if [ -n "${PID:-}" ]; then taskkill //F //PID "$PID" >/dev/null 2>&1; fi
sleep 2
cd "$ROOT" || exit 1
SKIN_MODEL_CHECKPOINT="ml/models/efficientnet_b0.pt" \
  nohup "$PY" -m uvicorn app.service:app --host 127.0.0.1 --port 8000 >"$ROOT/ml/training/fastapi.log" 2>&1 &
sleep 12
HEALTH=$(curl -s -m 8 http://127.0.0.1:8000/health || echo "unreachable")
log "health after restart: $HEALTH"

log "POST-TRAINING PIPELINE COMPLETE."
