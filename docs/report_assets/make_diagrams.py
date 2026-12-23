"""Generate report diagrams (use case, architecture, flowchart, sitemap)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Ellipse, FancyArrowPatch, Circle
from pathlib import Path

OUT = Path(__file__).resolve().parent
OUT.mkdir(exist_ok=True)

INK = "#0b0b0b"; MUTED = "#52514e"; LINE = "#94a3b8"
TEAL = "#0f766e"; TEAL_L = "#ccfbf1"; BLUE = "#1d4ed8"; BLUE_L = "#dbeafe"
AMBER = "#b45309"; AMBER_L = "#fef3c7"; PURPLE = "#5b21b6"; PURPLE_L = "#ede9fe"
GREY_L = "#f1f5f9"; RED = "#b91c1c"; RED_L = "#fee2e2"

def box(ax, x, y, w, h, title, lines=None, fc=GREY_L, ec=LINE, title_color=INK, fs=10.5, lfs=8.8, lw=1.4):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.02",
                                fc=fc, ec=ec, lw=lw, zorder=2))
    if lines:
        ax.text(x + w/2, y + h - 0.03, title, ha="center", va="top", fontsize=fs,
                fontweight="bold", color=title_color, zorder=3)
        ax.text(x + w/2, y + h - 0.115, "\n".join(lines), ha="center", va="top",
                fontsize=lfs, color=MUTED, zorder=3, linespacing=1.35)
    else:
        ax.text(x + w/2, y + h/2, title, ha="center", va="center", fontsize=fs,
                fontweight="bold", color=title_color, zorder=3)

def arrow(ax, p1, p2, label=None, color=LINE, style="-|>", lw=1.6, rad=0.0, ls="-",
          label_offset=(0, 0.02), fs=8.3, ha="center", va="center"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=13, lw=lw, color=color,
                                 connectionstyle=f"arc3,rad={rad}", linestyle=ls, zorder=4))
    if label:
        mx, my = (p1[0]+p2[0])/2 + label_offset[0], (p1[1]+p2[1])/2 + label_offset[1]
        ax.text(mx, my, label, ha=ha, va=va, fontsize=fs, color=MUTED, zorder=5,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.92))

def stick(ax, x, y, name, color=INK):
    ax.add_patch(Circle((x, y+0.10), 0.022, fc="white", ec=color, lw=1.6, zorder=5))
    ax.plot([x, x], [y+0.078, y+0.01], color=color, lw=1.6, zorder=5)
    ax.plot([x-0.045, x+0.045], [y+0.055, y+0.055], color=color, lw=1.6, zorder=5)
    ax.plot([x, x-0.035], [y+0.01, y-0.055], color=color, lw=1.6, zorder=5)
    ax.plot([x, x+0.035], [y+0.01, y-0.055], color=color, lw=1.6, zorder=5)
    ax.text(x, y-0.085, name, ha="center", va="top", fontsize=9.3, color=INK, fontweight="bold")

def canvas(w=11, h=6.6):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    fig.patch.set_facecolor("white")
    return fig, ax

# =====================================================================
# Figure 3.1 — Use case diagram (clean: actors left, use cases right)
# =====================================================================
fig, ax = canvas(11.8, 7.6)
ax.add_patch(FancyBboxPatch((0.28, 0.05), 0.70, 0.90, boxstyle="round,pad=0.008,rounding_size=0.02",
                            fc="#f8fafc", ec=TEAL, lw=1.8, zorder=1))
ax.text(0.63, 0.935, "DermScreen Web Application", ha="center", va="center", fontsize=12.5,
        fontweight="bold", color=TEAL, zorder=3)

def uc(x, y, w, h, text, fc=TEAL_L, ec=TEAL, fs=9.4):
    ax.add_patch(Ellipse((x, y), w, h, fc=fc, ec=ec, lw=1.4, zorder=3))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=INK, zorder=4, linespacing=1.15)

# Left use-case column
uc(0.52, 0.83, 0.30, 0.08, "Register account")
uc(0.52, 0.70, 0.30, 0.08, "Sign in")
uc(0.52, 0.52, 0.38, 0.10, "Analyze skin-lesion image\n(upload → 7-class prediction)")
uc(0.52, 0.33, 0.34, 0.085, "View prediction history\n& statistics")
uc(0.52, 0.17, 0.34, 0.085, "View model performance\ndashboard")
uc(0.52, 0.075, 0.34, 0.072, "Browse dataset & about pages", fs=8.9)

# Right use-case column (same boundary)
uc(0.84, 0.52, 0.20, 0.10, "View Grad-CAM\nexplanation", fc="#e0f2fe", ec=BLUE, fs=9.0)
uc(0.84, 0.17, 0.20, 0.085, "Check system\nhealth status", fc="#f3e8ff", ec=PURPLE, fs=9.0)

# include arrow Analyze -> Grad-CAM
arrow(ax, (0.71, 0.52), (0.74, 0.52), color=BLUE, ls="--", lw=1.4)
ax.text(0.725, 0.555, "«include»", ha="center", fontsize=7.4, color=BLUE)

# actors on far left
stick(ax, 0.07, 0.78, "Visitor")
stick(ax, 0.07, 0.50, "Registered\nUser")
stick(ax, 0.07, 0.20, "Instructor /\nEvaluator")

# link lines: route to the LEFT edge of each ellipse only, without crossing ovals
# Visitor -> register, sign in, dashboard, dataset/about, health
for (ey) in [0.83, 0.70]:
    ax.plot([0.125, 0.37], [0.83, ey], color=LINE, lw=1.1, zorder=2)
ax.plot([0.125, 0.35], [0.83, 0.17], color=LINE, lw=1.0, zorder=1)
ax.plot([0.125, 0.35], [0.83, 0.065], color=LINE, lw=1.0, zorder=1)
ax.plot([0.125, 0.74], [0.83, 0.17], color=LINE, lw=1.0, zorder=1)
# Registered user -> analyze, history
ax.plot([0.125, 0.33], [0.55, 0.52], color=LINE, lw=1.1, zorder=2)
ax.plot([0.125, 0.35], [0.55, 0.33], color=LINE, lw=1.1, zorder=2)
# Instructor -> dashboard, health
ax.plot([0.125, 0.35], [0.25, 0.17], color=LINE, lw=1.1, zorder=2)
ax.plot([0.125, 0.74], [0.25, 0.17], color=LINE, lw=1.1, zorder=2)

ax.text(0.63, 0.012, "Public use cases work without an account; analysis and history require a signed-in user.",
        ha="center", fontsize=8.0, color=MUTED, style="italic")
ax.set_ylim(-0.02, 1.0)
fig.savefig(OUT / "fig_use_case.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# =====================================================================
# Figure 4.1 — System architecture (no overflowing titles)
# =====================================================================
fig, ax = canvas(12.4, 7.8)

box(ax, 0.03, 0.63, 0.30, 0.30, "Browser (client)",
    ["HTML5 + Tailwind CSS", "vanilla JavaScript + Chart.js",
     "Home · Analyze · History · Performance", "Dataset · About · Login / Register"],
    fc=BLUE_L, ec=BLUE, title_color=BLUE, fs=11)

box(ax, 0.40, 0.50, 0.34, 0.43, "Express API  (Node.js, :4000)",
    ["JWT authentication (bcrypt hashes)", "Multer upload — memory, ≤ 10 MB",
     "Zod input validation", "helmet · CORS · rate limiting",
     "serves the static frontend", "proxies image bytes to the ML service"],
    fc=TEAL_L, ec=TEAL, title_color=TEAL, fs=11)

box(ax, 0.80, 0.50, 0.17, 0.43, "PostgreSQL\n(:5432)",
    ["users", "model_versions", "predictions", "(scores only —", "no images)"],
    fc=AMBER_L, ec=AMBER, title_color=AMBER, fs=10.5)

box(ax, 0.40, 0.10, 0.34, 0.31, "FastAPI inference service",
    ["Python · PyTorch · 127.0.0.1:8000 (internal)", "decode & validate image by content",
     "224×224 + ImageNet normalisation", "EfficientNet-B0 → temperature softmax",
     "urgency / abstention · Grad-CAM"],
    fc=PURPLE_L, ec=PURPLE, title_color=PURPLE, fs=11)

box(ax, 0.80, 0.10, 0.17, 0.31, "Model\ncheckpoint",
    ["ml/models/", "enet_head_8ep.pt", "EfficientNet-B0", "T = 0.706"],
    fc=GREY_L, ec=MUTED, title_color=INK, fs=10.5)

arrow(ax, (0.335, 0.78), (0.40, 0.78), color=BLUE, lw=1.8)
ax.text(0.367, 0.815, "fetch\n/api/*", ha="center", va="bottom", fontsize=7.8, color=BLUE)
arrow(ax, (0.40, 0.60), (0.335, 0.70), color=BLUE, lw=1.4, rad=-0.15)
ax.text(0.305, 0.60, "JSON / HTML", ha="center", fontsize=7.8, color=BLUE)

arrow(ax, (0.745, 0.68), (0.80, 0.68), color=AMBER, lw=1.8)
ax.text(0.772, 0.715, "SQL", ha="center", va="bottom", fontsize=7.8, color=AMBER)

arrow(ax, (0.55, 0.50), (0.55, 0.41), color=PURPLE, lw=1.8)
arrow(ax, (0.60, 0.41), (0.60, 0.50), color=PURPLE, lw=1.4)
ax.text(0.62, 0.455, "POST /predict (multipart, 15 s timeout)", ha="left", va="center",
        fontsize=7.8, color=PURPLE)

arrow(ax, (0.745, 0.26), (0.80, 0.26), color=MUTED, lw=1.6)
ax.text(0.772, 0.295, "loads once", ha="center", va="bottom", fontsize=7.8, color=MUTED)

ax.text(0.5, 0.025, "Only Express is exposed to the browser; the Python inference service stays bound to localhost.",
        ha="center", fontsize=8.3, color=MUTED, style="italic")
fig.savefig(OUT / "fig_architecture.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# =====================================================================
# Figure 4.2 — Flowchart of the prediction request
# =====================================================================
fig, ax = canvas(11.8, 8.8)
steps = [
    ("1. User selects a lesion image (predict.html)", BLUE_L, BLUE),
    ("2. Frontend checks MIME type and size (≤ 10 MB)", BLUE_L, BLUE),
    ("3. POST /api/predictions — FormData + Bearer JWT", TEAL_L, TEAL),
    ("4. Express: verify JWT → Multer (memory) → Zod", TEAL_L, TEAL),
    ("5. mlClient → POST 127.0.0.1:8000/predict (15 s timeout)", TEAL_L, TEAL),
    ("6. FastAPI: decode bytes, allow JPEG / PNG / WEBP / BMP", PURPLE_L, PURPLE),
    ("7. Preprocess 224×224 + ImageNet normalisation", PURPLE_L, PURPLE),
    ("8. EfficientNet-B0 → logits → temperature softmax (T = 0.706)", PURPLE_L, PURPLE),
    ("9. Urgency: malignant ≥ 0.50 → flagged; confidence < 0.55 → abstain", AMBER_L, AMBER),
    ("10. Grad-CAM heatmap (if explain=true) → base64 PNG", PURPLE_L, PURPLE),
    ("11. Express stores row (scores only, no image) in PostgreSQL", AMBER_L, AMBER),
    ("12. UI renders class, confidence, urgency banner, chart, heatmap", BLUE_L, BLUE),
]
y0, y1 = 0.965, 0.035
n = len(steps); h = 0.054; gap = (y0 - y1 - n*h) / (n-1)
x, w = 0.12, 0.76
for i, (t, fc, ec) in enumerate(steps):
    y = y0 - h - i*(h+gap)
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.012",
                                fc=fc, ec=ec, lw=1.3, zorder=2))
    ax.text(x+w/2, y+h/2, t, ha="center", va="center", fontsize=9.3, color=INK, zorder=3)
    if i < n-1:
        arrow(ax, (x+w/2, y), (x+w/2, y-gap), color=LINE, lw=1.4)
ax.text(0.895, y0 - h - 3*(h+gap) - h/2, "401 if token invalid", fontsize=7.6, color=TEAL, va="center")
ax.text(0.895, y0 - h - 5*(h+gap) - h/2, "413 / 415 / 400\non bad upload", fontsize=7.6, color=PURPLE, va="center")
ax.text(0.03, y0 - h - 8*(h+gap) - h/2, "abstain when\ntop conf < 0.55", fontsize=7.4, color=AMBER, va="center", ha="left")
ax.set_xlim(-0.02, 1.02)
fig.savefig(OUT / "fig_flowchart.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# =====================================================================
# Figure 4.3 — Sitemap
# =====================================================================
fig, ax = canvas(12.0, 7.0)
box(ax, 0.40, 0.88, 0.20, 0.09, "DermScreen", fc=TEAL, ec=TEAL, title_color="white", fs=12)

ax.text(0.03, 0.74, "Public pages  (no account needed)", fontsize=10, fontweight="bold", color=BLUE)
pub = [("Home\nindex.html", 0.03), ("Performance\ndashboard.html", 0.17),
       ("Dataset\ndataset.html", 0.31), ("About\nabout.html", 0.45)]
for name, xx in pub:
    box(ax, xx, 0.58, 0.125, 0.11, name, fc=BLUE_L, ec=BLUE, fs=9.2)
    arrow(ax, (0.50, 0.88), (xx+0.0625, 0.69), color=LINE, lw=1.0)

ax.text(0.61, 0.74, "Account pages", fontsize=10, fontweight="bold", color=MUTED)
auth_pages = [("Sign in\nlogin.html", 0.62), ("Create account\nregister.html", 0.77)]
for name, xx in auth_pages:
    box(ax, xx, 0.58, 0.125, 0.11, name, fc=GREY_L, ec=MUTED, fs=9.2)
    arrow(ax, (0.50, 0.88), (xx+0.0625, 0.69), color=LINE, lw=1.0)

ax.text(0.03, 0.43, "Authenticated pages  (valid JWT required)", fontsize=10, fontweight="bold", color=TEAL)
priv = [("Analyze\npredict.html", 0.10), ("History\nhistory.html", 0.30)]
for name, xx in priv:
    box(ax, xx, 0.24, 0.155, 0.11, name, fc=TEAL_L, ec=TEAL, fs=9.6)
    arrow(ax, (0.50, 0.58), (xx+0.0775, 0.35), color=TEAL, lw=1.3)
arrow(ax, (0.6825, 0.58), (0.255, 0.30), color=MUTED, lw=1.2, ls="--")
ax.text(0.66, 0.455, "after sign-in → Analyze", fontsize=7.8, color=MUTED, ha="center")
ax.text(0.5, 0.10, "All pages share the same top navigation (common.js) and are served by Express on :4000.",
        ha="center", fontsize=8.3, color=MUTED, style="italic")
fig.savefig(OUT / "fig_sitemap.png", bbox_inches="tight", facecolor="white")
plt.close(fig)
print("diagrams written to", OUT)
