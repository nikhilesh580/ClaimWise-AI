from pathlib import Path
from datetime import datetime
import shutil

root = Path.cwd()
layout = root / "app/templates/admin/layout.html"
css = root / "app/static/css/admin.css"

if not layout.exists():
    raise SystemExit("ERROR: Admin layout file not found.")

backup = root / "backups" / f"before_black_theme_{datetime.now():%Y%m%d_%H%M%S}"
backup.mkdir(parents=True, exist_ok=True)
shutil.copy2(layout, backup / "layout.html")

css.parent.mkdir(parents=True, exist_ok=True)

css.write_text(r"""
:root {
    color-scheme: dark;
    --bg: #07090d;
    --panel: #10151e;
    --panel2: #141c27;
    --border: rgba(0, 220, 210, .16);
    --cyan: #00e5d4;
    --blue: #35aaff;
    --muted: #8995a7;
    --white: #edf7ff;
}

html, body {
    background: var(--bg) !important;
    color: var(--white) !important;
}

body, button, input, select, textarea {
    font-family: Inter, "Segoe UI", sans-serif;
}

aside, nav, .sidebar {
    background: #090d13 !important;
    border-color: var(--border) !important;
}

main, .main-content, .content, .dashboard {
    background: var(--bg) !important;
}

h1, h2, h3, h4, h5, strong {
    color: var(--white);
}

p, small, label, .text-muted {
    color: var(--muted);
}

a {
    color: var(--cyan);
    transition: .25s ease;
}

a:hover {
    color: var(--blue);
}

.card, .metric-card, .stat-card, .panel,
section, .table-container {
    background: linear-gradient(145deg, #141b26, #0d121a) !important;
    border: 1px solid var(--border) !important;
    border-radius: 16px !important;
    box-shadow: 0 8px 30px rgba(0,0,0,.22);
    transition: transform .25s ease, border-color .25s ease,
                box-shadow .25s ease;
}

.card:hover, .metric-card:hover, .stat-card:hover {
    transform: translateY(-3px);
    border-color: rgba(0,229,212,.48) !important;
    box-shadow: 0 10px 35px rgba(0,229,212,.08);
}

button, .btn {
    border-radius: 10px !important;
    transition: .25s ease;
}

.btn-primary, button[type="submit"] {
    background: linear-gradient(110deg, #00bfae, #168cff) !important;
    color: #041014 !important;
    border: none !important;
    font-weight: 700;
}

.btn-primary:hover, button[type="submit"]:hover {
    box-shadow: 0 0 22px rgba(0,229,212,.28);
    transform: translateY(-1px);
}

input, select, textarea {
    background: #090e16 !important;
    color: var(--white) !important;
    border: 1px solid #263444 !important;
    border-radius: 9px !important;
}

input:focus, select:focus, textarea:focus {
    border-color: var(--cyan) !important;
    box-shadow: 0 0 0 3px rgba(0,229,212,.10) !important;
}

table {
    color: var(--white) !important;
    border-color: #263444 !important;
}

th {
    color: var(--cyan) !important;
    background: #111925 !important;
}

td, th {
    border-color: #263444 !important;
}

tr:hover td {
    background: rgba(0,229,212,.035) !important;
}

.badge {
    border: 1px solid var(--border);
}

hr {
    border-color: var(--border) !important;
}

::-webkit-scrollbar {
    width: 8px;
    height: 8px;
}

::-webkit-scrollbar-track {
    background: #080b10;
}

::-webkit-scrollbar-thumb {
    background: #263c4a;
    border-radius: 10px;
}

@media (max-width: 768px) {
    .card, .metric-card, .stat-card {
        border-radius: 12px !important;
    }
}
""".strip() + "\n", encoding="utf-8")

content = layout.read_text(encoding="utf-8")
tag = '<link rel="stylesheet" href="{{ url_for(\'static\', filename=\'css/admin.css\') }}">'

if "css/admin.css" not in content:
    if "</head>" not in content:
        raise SystemExit("ERROR: Could not find </head> in admin layout. Backup preserved.")
    content = content.replace("</head>", "    " + tag + "\n</head>", 1)
    layout.write_text(content, encoding="utf-8")

print("BLACK THEME INSTALLED")
print("Backup:", backup)
print("CSS:", css)
