// Shared frontend helpers: auth, API wrapper, nav, formatting.

export const CLASSES = ['nv', 'mel', 'bkl', 'bcc', 'akiec', 'vasc', 'df'];
export const CLASS_META = {
  nv:    { name: 'Melanocytic nevus', short: 'Nevus', color: '#3b82f6' },
  mel:   { name: 'Melanoma', short: 'Melanoma', color: '#dc2626' },
  bkl:   { name: 'Benign keratosis', short: 'Benign keratosis', color: '#f59e0b' },
  bcc:   { name: 'Basal cell carcinoma', short: 'BCC', color: '#b91c1c' },
  akiec: { name: 'Actinic keratosis', short: 'AKIEC', color: '#ea580c' },
  vasc:  { name: 'Vascular lesion', short: 'Vascular', color: '#8b5cf6' },
  df:    { name: 'Dermatofibroma', short: 'Dermatofibroma', color: '#0d9488' },
};

const TOKEN_KEY = 'skc_token';
const USER_KEY = 'skc_user';

function tokenIsValid(token) {
  try {
    const b64 = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    const payload = JSON.parse(atob(b64 + '='.repeat((4 - b64.length % 4) % 4)));
    return typeof payload.exp !== 'number' || payload.exp * 1000 > Date.now();
  } catch {
    return false;
  }
}

export const auth = {
  get token() { return localStorage.getItem(TOKEN_KEY); },
  get user() {
    try { return JSON.parse(localStorage.getItem(USER_KEY) || 'null'); } catch { return null; }
  },
  set({ token, user }) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
  isLoggedIn() { const t = this.token; return Boolean(t) && tokenIsValid(t); },
};

/** Fetch wrapper adding JSON + Bearer token; throws Error(message) on non-2xx. */
export async function api(path, { method = 'GET', body, headers = {}, isForm = false } = {}) {
  const h = { ...headers };
  if (auth.token) h['Authorization'] = `Bearer ${auth.token}`;
  if (!isForm && body) h['Content-Type'] = 'application/json';

  const res = await fetch(`/api${path}`, {
    method,
    headers: h,
    body: isForm ? body : body ? JSON.stringify(body) : undefined,
  });

  const text = await res.text();
  const data = text ? JSON.parse(text) : {};
  if (!res.ok) {
    // Session expired or invalid: clear it and send the user back to sign in.
    if (res.status === 401 && !path.startsWith('/auth/') && auth.token) {
      auth.clear();
      const next = encodeURIComponent(location.pathname.split('/').pop() + location.search);
      location.replace(`login.html?next=${next}`);
    }
    const err = new Error(data.error || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

/** Render the shared top navigation into #nav, highlighting the active page. */
export function mountNav(active) {
  const el = document.getElementById('nav');
  if (!el) return;
  const links = [
    ['index.html', 'Home'],
    ['predict.html', 'Analyze'],
    ['history.html', 'History'],
    ['dashboard.html', 'Performance'],
    ['dataset.html', 'Dataset'],
    ['about.html', 'About'],
  ];
  if (auth.token && !auth.isLoggedIn()) auth.clear();
  const user = auth.isLoggedIn() ? auth.user : null;
  el.innerHTML = `
    <header class="bg-white/90 backdrop-blur border-b border-slate-200 sticky top-0 z-40">
      <div class="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
        <a href="index.html" class="flex items-center gap-2 font-semibold text-slate-800">
          <span class="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-white">✚</span>
          <span>Derm<span class="text-teal-600">Screen</span></span>
        </a>
        <nav class="hidden md:flex items-center gap-1 text-sm">
          ${links.map(([href, label]) => `
            <a href="${href}"
               class="px-3 py-2 rounded-lg ${href === active
                 ? 'bg-teal-50 text-teal-700 font-semibold'
                 : 'text-slate-600 hover:bg-slate-100'}">${label}</a>`).join('')}
        </nav>
        <div class="flex items-center gap-2 text-sm">
          ${user
            ? `<span class="hidden sm:inline text-slate-500">${escapeHtml(user.displayName || user.email)}</span>
               <button id="logoutBtn" class="px-3 py-2 rounded-lg text-slate-600 hover:bg-slate-100">Sign out</button>`
            : `<a href="login.html" class="px-3 py-2 rounded-lg text-slate-600 hover:bg-slate-100">Sign in</a>
               <a href="register.html" class="px-3 py-2 rounded-lg bg-teal-600 text-white hover:bg-teal-700">Create account</a>`}
        </div>
      </div>
    </header>`;
  const btn = document.getElementById('logoutBtn');
  if (btn) btn.onclick = () => { auth.clear(); location.href = 'index.html'; };
}

export function requireLogin() {
  if (!auth.isLoggedIn()) {
    const next = encodeURIComponent(location.pathname.split('/').pop() + location.search);
    location.href = `login.html?next=${next}`;
    return false;
  }
  return true;
}

export function escapeHtml(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

export const pct = (v) => `${(v * 100).toFixed(1)}%`;

export function urgencyBadge(urgency) {
  const map = {
    'malignant-suspected': ['bg-red-50 text-red-700 ring-red-200', 'Possible malignant lesion'],
    uncertain: ['bg-amber-50 text-amber-700 ring-amber-200', 'Low confidence'],
    'likely-benign': ['bg-green-50 text-green-700 ring-green-200', 'Low concern'],
  };
  const [cls, label] = map[urgency] || ['bg-slate-100 text-slate-600', 'Unknown'];
  return `<span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium ring-1 ${cls}">${label}</span>`;
}
