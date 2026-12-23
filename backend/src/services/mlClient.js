import { config } from '../config.js';
import { upstream, AppError } from '../utils/errors.js';

/**
 * Thin client for the internal FastAPI inference service.
 * Uses Node's built-in fetch + AbortController for a hard timeout.
 */
export async function predictImage(buffer, { filename, mimetype, explain = true }) {
  const form = new FormData();
  form.append('file', new Blob([buffer], { type: mimetype }), filename || 'upload.jpg');
  form.append('explain', String(explain));

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), config.ml.timeoutMs);

  let res;
  try {
    res = await fetch(`${config.ml.url}/predict`, {
      method: 'POST',
      body: form,
      signal: controller.signal,
    });
  } catch (err) {
    if (err.name === 'AbortError') {
      throw upstream('Inference service timed out');
    }
    throw upstream('Inference service unavailable');
  } finally {
    clearTimeout(timer);
  }

  if (!res.ok) {
    // Propagate machine-readable reason but not internal detail.
    let detail = 'Inference failed';
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      /* ignore parse errors */
    }
    const passthrough = [400, 413, 415];
    throw new AppError(passthrough.includes(res.status) ? res.status : 502, detail);
  }

  return res.json();
}

export async function mlHealth() {
  try {
    const res = await fetch(`${config.ml.url}/health`, {
      signal: AbortSignal.timeout(3000),
    });
    if (!res.ok) return { ok: false, status: res.status };
    return { ok: true, ...(await res.json()) };
  } catch {
    return { ok: false, status: 'unreachable' };
  }
}

export async function mlModelInfo() {
  const res = await fetch(`${config.ml.url}/model/info`, {
    signal: AbortSignal.timeout(3000),
  });
  if (!res.ok) throw upstream('Inference service unavailable');
  return res.json();
}
