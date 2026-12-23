/**
 * End-to-end smoke test for the running stack. Assumes:
 *   - FastAPI on :8000, Express on :4000, PostgreSQL migrated.
 * Usage: node scripts/e2e_test.js [image-path]
 * Creates a throwaway user, uploads an image, checks history + stats.
 */
import 'dotenv/config';

const API = process.env.E2E_API || 'http://localhost:4000';
const imgPath = process.argv[2];

function fail(msg) { console.error('✗', msg); process.exit(1); }
function ok(msg) { console.log('✓', msg); }

async function main() {
  // 1. health (DB + ML)
  const health = await fetch(`${API}/api/health`).then((r) => r.json());
  if (health.status !== 'ok') fail(`health degraded: ${JSON.stringify(health)}`);
  ok(`health ok (db=${health.db}, ml=${health.ml.status})`);

  // 2. register a unique user
  const email = `e2e_${Date.now()}@example.com`;
  const reg = await fetch(`${API}/api/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password: 'password123', displayName: 'E2E' }),
  }).then((r) => r.json());
  if (!reg.token) fail(`register failed: ${JSON.stringify(reg)}`);
  ok(`registered ${email}`);
  const auth = { Authorization: `Bearer ${reg.token}` };

  // 3. prediction (needs an image file path)
  if (!imgPath) {
    console.log('… no image path given; skipping upload (pass one as an argument)');
  } else {
    const { readFile } = await import('node:fs/promises');
    const buf = await readFile(imgPath);
    const fd = new FormData();
    fd.append('image', new Blob([buf], { type: 'image/jpeg' }), 'lesion.jpg');
    fd.append('explain', 'true');
    const pred = await fetch(`${API}/api/predictions`, {
      method: 'POST', headers: auth, body: fd,
    }).then((r) => r.json());
    if (!pred.id) fail(`prediction failed: ${JSON.stringify(pred)}`);
    ok(`prediction ${pred.id}: ${pred.top_class} (${(pred.confidence * 100).toFixed(1)}%) + gradcam=${!!pred.gradcam}`);
  }

  // 4. history + stats
  const hist = await fetch(`${API}/api/predictions/history`, { headers: auth }).then((r) => r.json());
  ok(`history total=${hist.total}`);
  const stats = await fetch(`${API}/api/predictions/stats`, { headers: auth }).then((r) => r.json());
  ok(`stats total=${stats.total} avgConf=${stats.avg_confidence}`);

  console.log('\nAll checks passed.');
}

main().catch((e) => fail(e.message));
